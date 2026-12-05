"""Exercise workspace admission and sealed bootstrap import using local Git.

Every fixture, owner decision, object database and worktree lives under a
temporary directory. The checkout containing PEACH is never a Git target.
"""

import json
import os
import subprocess
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from peach import workspace as workspace_module
from peach.artifacts import ArtifactIntegrityError, ArtifactStore
from peach.workspace import (
    BootstrapApproval,
    BootstrapFile,
    DirectoryIdentity,
    ManagedWorkspace,
    WorkspaceError,
    WorktreeIdentity,
    apply_bootstrap_delta,
    create_worktree,
    seal_bootstrap_approval,
    seal_bootstrap_delta,
)


def git(root: Path, *args: str) -> bytes:
    """Run Git in a disposable fixture with synthetic identity and no hooks."""
    return subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-C",
            root,
            *args,
        ],
        env={
            "PATH": os.defpath,
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_OPTIONAL_LOCKS": "0",
        },
        capture_output=True,
        check=True,
    ).stdout


class WorkspaceTests(unittest.TestCase):
    """Cover the workspace boundary using real Git indexes and registrations."""

    def setUp(self) -> None:
        """Create two base revisions and leave the primary dirty at the newer one."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.primary = self.directory / "primary"
        self.primary.mkdir()
        git(self.primary, "init", "-q", "-b", "main")
        (self.primary / ".gitignore").write_bytes(b"*.ignored\n")
        (self.primary / "tool").write_bytes(b"base tool\n")
        (self.primary / "obsolete").write_bytes(b"base obsolete\n")
        git(self.primary, "add", ".")
        git(self.primary, "commit", "-qm", "Disposable approved base")
        self.base = git(self.primary, "rev-parse", "HEAD").decode().strip()

        (self.primary / "later").write_bytes(b"later commit\n")
        git(self.primary, "add", "later")
        git(self.primary, "commit", "-qm", "Disposable later revision")
        (self.primary / "tool").write_bytes(b"staged tool\n")
        git(self.primary, "add", "tool")
        (self.primary / "tool").write_bytes(b"unstaged tool\n")
        (self.primary / "untracked").write_bytes(b"private fixture\n")
        (self.primary / "local.ignored").write_bytes(b"ignored fixture\n")
        self.source = WorktreeIdentity.inspect(self.primary)
        self.destination = self.directory / "managed"
        self.store = ArtifactStore(self.directory / "artifacts")

    def create(self) -> ManagedWorkspace:
        """Authorize only this fixture destination and its earlier commit."""
        return create_worktree(self.source, self.destination, self.base)

    def seal(self, changes: dict[str, BootstrapFile | None]) -> str:
        """Seal selected fixture bytes with their source evidence reference."""
        return seal_bootstrap_delta(
            self.store, self.base, "fixture-acceptance", changes
        )

    def approve(
        self, target: ManagedWorkspace, digest: str, *paths: str
    ) -> BootstrapApproval:
        """Issue a test-only owner decision for one target, seal and exact scope."""
        decision_digest = seal_bootstrap_approval(
            self.store,
            "fixture-owner-decision",
            target,
            digest,
            tuple(paths),
        )
        return BootstrapApproval(
            "fixture-owner-decision",
            decision_digest,
            target,
            digest,
            tuple(paths),
        )

    def primary_snapshot(self) -> tuple:
        """Record the primary refs, exact index, status and all fixture bytes."""
        return (
            git(self.primary, "show-ref", "--head"),
            git(self.primary, "status", "--porcelain=v1", "-z", "--ignored"),
            (self.primary / ".git/index").read_bytes(),
            {
                p.name: (p.read_bytes(), p.stat().st_mode)
                for p in self.primary.iterdir()
                if p.name != ".git"
            },
        )

    def test_create_and_import_preserve_dirty_primary_and_record_result(
        self,
    ) -> None:
        """Import selected working bytes while preserving staged and private data."""
        before = self.primary_snapshot()
        workspace = self.create()
        self.assertEqual(
            workspace.identity, WorktreeIdentity.inspect(self.destination)
        )
        self.assertNotEqual(workspace.identity.git_dir, self.source.git_dir)
        self.assertEqual(workspace.identity.common_dir, self.source.common_dir)
        self.assertEqual(
            {p.name for p in self.destination.iterdir()},
            {".git", ".gitignore", "tool", "obsolete"},
        )
        self.assertEqual(
            (self.destination / "tool").read_bytes(), b"base tool\n"
        )

        changes = {
            "tool": BootstrapFile((self.primary / "tool").read_bytes(), True),
            "nested/bytes.ignored": BootstrapFile(b"\x00\xff"),
            "obsolete": None,
        }
        digest = self.seal(changes)
        # The import must use the previously sealed bytes.
        (self.primary / "tool").write_bytes(b"later unstaged edit\n")
        current = self.primary_snapshot()
        self.assertEqual(before[:3], current[:3])
        approval = self.approve(workspace, digest, *changes)
        receipt = apply_bootstrap_delta(workspace, self.store, approval)
        self.assertEqual(self.primary_snapshot(), current)
        self.assertEqual(
            (self.destination / "tool").read_bytes(), b"unstaged tool\n"
        )
        self.assertTrue((self.destination / "tool").stat().st_mode & 0o100)
        self.assertFalse((self.destination / "obsolete").exists())
        self.assertEqual(
            (self.destination / "nested/bytes.ignored").read_bytes(),
            b"\x00\xff",
        )
        self.assertEqual(
            git(self.destination, "diff", "--cached", "--name-only"), b""
        )
        provenance = json.loads(self.store.read(receipt))
        self.assertEqual(provenance["decision"], approval.decision_id)
        self.assertEqual(
            provenance["decision_seal"], approval.decision_digest
        )
        self.assertEqual(provenance["delta"], digest)
        self.assertEqual(provenance["base"], self.base)
        self.assertEqual(provenance["source"], "fixture-acceptance")
        self.assertEqual(
            provenance["workspace"]["root"]["path"], str(self.destination)
        )
        self.assertEqual(
            set(provenance["manifest"]),
            {".gitignore", "nested/bytes.ignored", "tool"},
        )
        tool_oid = (
            git(self.destination, "hash-object", "--no-filters", "tool")
            .decode()
            .strip()
        )
        self.assertEqual(provenance["manifest"]["tool"], ["100755", tool_oid])
        self.assertEqual(
            apply_bootstrap_delta(workspace, self.store, approval), receipt
        )

    def test_file_to_directory_bootstrap_delta_is_supported(self) -> None:
        """Apply an exact sealed rename represented as deletion and addition."""
        target = self.create()
        changes = {
            "obsolete": None,
            "obsolete/child": BootstrapFile(b"replacement\n"),
        }
        digest = self.seal(changes)
        apply_bootstrap_delta(
            target, self.store, self.approve(target, digest, *changes)
        )
        self.assertTrue((self.destination / "obsolete").is_dir())
        self.assertEqual(
            (self.destination / "obsolete/child").read_bytes(),
            b"replacement\n",
        )

    def test_root_aliases_and_copied_git_pointer_are_rejected(self) -> None:
        """Git discovery succeeds at aliases that must not admit another writer."""
        workspace = self.create()
        alias = self.directory / "alias"
        alias.symlink_to(self.destination, target_is_directory=True)
        nested = self.destination / "nested"
        nested.mkdir()
        copied = self.directory / "copied"
        copied.mkdir()
        (copied / ".git").write_bytes((self.destination / ".git").read_bytes())
        for root in (alias, nested, nested / "..", copied):
            with self.subTest(root=root), self.assertRaises(WorkspaceError):
                WorktreeIdentity.inspect(root)
        workspace.verify()

    def test_bind_mount_alias_is_rejected_when_mount_access_exists(
        self,
    ) -> None:
        """Bind-mounted primary routes must not admit as a managed workspace."""
        if os.geteuid() != 0:
            self.skipTest("bind-mount fixture needs root mount capability")
        alias = self.directory / "bind-alias"
        alias.mkdir()
        mounted = subprocess.run(
            ["mount", "--bind", str(self.primary), str(alias)],
            capture_output=True,
        )
        if mounted.returncode != 0:
            self.skipTest("bind-mount capability is unavailable")
        try:
            with self.assertRaises(WorkspaceError):
                DirectoryIdentity.inspect(alias)
        finally:
            subprocess.run(["umount", str(alias)], capture_output=True)

    def test_synthetic_mountinfo_aliases_fail_closed_without_root(
        self,
    ) -> None:
        """Exercise mount alias detection with controlled mountinfo records."""
        root_mount = b"36 25 8:1 / / rw - ext4 /dev/root rw"
        alias_mount = b"37 25 8:1 /primary /alias rw - ext4 /dev/root rw"

        with patch.object(
            workspace_module.Path,
            "read_bytes",
            return_value=b"\n".join((root_mount, alias_mount)),
        ):
            with self.assertRaisesRegex(
                WorkspaceError, "Ambiguous mount alias"
            ):
                workspace_module._check_mounts(
                    Path("/alias/workspace")
                )

        nested_mount = (
            b"38 25 8:1 / /managed/workspace/mnt rw - ext4 /dev/root rw"
        )
        with patch.object(
            workspace_module.Path,
            "read_bytes",
            return_value=b"\n".join((root_mount, nested_mount)),
        ):
            with self.assertRaisesRegex(
                WorkspaceError, "Mount within managed workspace"
            ):
                workspace_module._check_mounts(
                    Path("/managed/workspace"), isolated=True
                )

        exact_mount = (
            b"39 25 8:1 /workspace /workspace rw - ext4 /dev/root rw"
        )
        with patch.object(
            workspace_module.Path,
            "read_bytes",
            return_value=b"\n".join((root_mount, exact_mount)),
        ):
            workspace_module._check_mounts(Path("/workspace"))

    def test_replaced_root_at_same_path_blocks_use(self) -> None:
        """A copied pointer and identical spelling cannot revive an old root ID."""
        target = self.create()
        self.destination.rename(self.directory / "preserved")
        self.destination.mkdir()
        (self.destination / ".git").write_bytes(
            (self.directory / "preserved/.git").read_bytes()
        )
        with self.assertRaisesRegex(WorkspaceError, "identity changed"):
            target.verify()

    def test_invalid_base_and_unsafe_destinations_do_not_touch_primary(
        self,
    ) -> None:
        """Reject moving refs, blob IDs, nested checkouts and existing paths."""
        before = self.primary_snapshot()
        for ref in (
            "HEAD",
            self.base[:10],
            git(self.primary, "rev-parse", "HEAD:tool").decode().strip(),
        ):
            with self.subTest(ref=ref), self.assertRaises(WorkspaceError):
                create_worktree(self.source, self.destination, ref)
            self.assertFalse(self.destination.exists())

        alias = self.directory / "primary link"
        alias.symlink_to(self.primary, target_is_directory=True)
        for destination in (self.primary, self.primary / "new", alias / "new"):
            with (
                self.subTest(destination=destination),
                self.assertRaises(WorkspaceError),
            ):
                create_worktree(self.source, destination, self.base)
        self.destination.mkdir()
        (self.destination / "mine").write_text("existing")
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertEqual((self.destination / "mine").read_text(), "existing")
        self.assertEqual(self.primary_snapshot(), before)

    def test_linked_worktree_is_rejected_as_create_source(self) -> None:
        """Only the primary checkout may create a managed linked worktree."""
        target = self.create()
        sibling = self.directory / "sibling"
        with self.assertRaisesRegex(
            WorkspaceError, "primary checkout"
        ):
            create_worktree(target.identity, sibling, self.base)
        self.assertFalse(sibling.exists())

    def test_parent_git_environment_cannot_redirect_workspace_operations(
        self,
    ) -> None:
        """A caller launched by Git may inherit pointers to the primary index."""
        before = self.primary_snapshot()
        with patch.dict(
            os.environ,
            {
                "GIT_DIR": str(self.primary / ".git"),
                "GIT_INDEX_FILE": str(self.primary / ".git/index"),
                "GIT_WORK_TREE": str(self.primary),
            },
        ):
            target = self.create()
            digest = self.seal({"tool": BootstrapFile(b"managed")})
            apply_bootstrap_delta(
                target, self.store, self.approve(target, digest, "tool")
            )
        self.assertEqual((self.destination / "tool").read_bytes(), b"managed")
        self.assertEqual(self.primary_snapshot(), before)

    def test_approval_binds_workspace_base_digest_and_exact_scope(
        self,
    ) -> None:
        """Possessing sealed data cannot authorize extra paths or a different target."""
        workspace = self.create()
        sibling = create_worktree(
            self.source, self.directory / "sibling", self.base
        )
        changes = {"a": BootstrapFile(b"a"), "b": BootstrapFile(b"b")}
        digest = self.seal(changes)
        other = seal_bootstrap_delta(self.store, "0" * 40, "fixture", changes)
        approved = self.approve(workspace, digest, *changes)
        for approval in (
            None,
            replace(approved, decision_id=" "),
            replace(approved, decision_id="unsealed-owner-decision"),
            replace(approved, workspace=sibling),
            replace(approved, paths=("a",)),
            replace(approved, paths=("a", "b", "c")),
            replace(approved, paths=("a", "a", "b")),
            replace(approved, delta_digest=other),
        ):
            with (
                self.subTest(approval=approval),
                self.assertRaises(WorkspaceError),
            ):
                apply_bootstrap_delta(workspace, self.store, approval)
            self.assertFalse((self.destination / "a").exists())
        primary = ManagedWorkspace(self.source, self.base)
        with self.assertRaises(WorkspaceError):
            apply_bootstrap_delta(
                primary, self.store, replace(approved, workspace=primary)
            )

    def test_missing_or_tampered_approval_seal_is_not_authority(
        self,
    ) -> None:
        """A missing or changed owner seal cannot authorize a valid delta."""
        target = self.create()
        digest = self.seal({"a": BootstrapFile(b"approved")})
        approval = self.approve(target, digest, "a")
        seal = self.directory / "artifacts" / approval.decision_digest
        seal.write_bytes(b"changed seal")
        with self.assertRaises(ArtifactIntegrityError):
            apply_bootstrap_delta(target, self.store, approval)
        seal.unlink()
        with self.assertRaises(FileNotFoundError):
            apply_bootstrap_delta(target, self.store, approval)
        self.assertFalse((self.destination / "a").exists())

    def test_missing_or_tampered_seals_fail_before_first_write(self) -> None:
        """Validate every blob, even if an earlier path could already be written."""
        target = self.create()
        digest = self.seal(
            {"a": BootstrapFile(b"first"), "z": BootstrapFile(b"last")}
        )
        approval = self.approve(target, digest, "a", "z")
        manifest = json.loads(self.store.read(digest))
        artifacts = self.directory / "artifacts"
        blob = artifacts / manifest["files"]["z"]["digest"]
        blob.write_bytes(b"tampered")
        with self.assertRaises(ArtifactIntegrityError):
            apply_bootstrap_delta(target, self.store, approval)
        blob.unlink()
        with self.assertRaises(FileNotFoundError):
            apply_bootstrap_delta(target, self.store, approval)
        (artifacts / digest).write_bytes(b"changed manifest")
        with self.assertRaises(ArtifactIntegrityError):
            apply_bootstrap_delta(target, self.store, approval)
        self.assertFalse((self.destination / "a").exists())

    def test_unsafe_manifest_paths_block_even_with_matching_decision(
        self,
    ) -> None:
        """Treat a stored manifest as input, including when a packager misbehaves."""
        target = self.create()
        digest = self.seal({"safe": BootstrapFile(b"data")})
        original = json.loads(self.store.read(digest))
        for path in (
            "../escape",
            "/absolute",
            "bad/./path",
            "a//b",
            ".git/config",
            "nested/.Git/index",
            "bad\0path",
        ):
            with self.subTest(path=path):
                manifest = {
                    **original,
                    "files": {path: original["files"]["safe"]},
                }
                raw = json.dumps(
                    manifest, sort_keys=True, separators=(",", ":")
                ).encode()
                sealed = self.store.publish(raw)
                decision = {
                    "format": "peach-bootstrap-approval-1",
                    "decision": "fixture-owner-decision",
                    "base": target.base_commit,
                    "workspace": asdict(target.identity),
                    "delta": sealed,
                    "paths": [path],
                }
                decision_raw = json.dumps(
                    decision,
                    sort_keys=True,
                    separators=(",", ":"),
                    default=os.fspath,
                ).encode()
                decision_digest = self.store.publish(decision_raw)
                approval = BootstrapApproval(
                    "fixture-owner-decision",
                    decision_digest,
                    target,
                    sealed,
                    (path,),
                )
                with self.assertRaisesRegex(
                    WorkspaceError, "Unsafe bootstrap path"
                ):
                    apply_bootstrap_delta(target, self.store, approval)
        self.assertFalse((self.directory / "escape").exists())
        self.assertEqual(git(self.destination, "status", "--porcelain"), b"")

    def test_detects_index_and_worktree_drift_including_ignored_files(
        self,
    ) -> None:
        """Block even when working bytes match the base but the index differs."""
        target = self.create()
        digest = self.seal({"new": BootstrapFile(b"approved")})
        approval = self.approve(target, digest, "new")
        tool = self.destination / "tool"
        tool.write_bytes(b"staged edit")
        git(self.destination, "add", "tool")
        staged = (target.identity.git_dir.path / "index").read_bytes()
        tool.write_bytes(b"base tool\n")
        with self.assertRaises(WorkspaceError):
            apply_bootstrap_delta(target, self.store, approval)
        self.assertEqual(
            (target.identity.git_dir.path / "index").read_bytes(), staged
        )
        git(self.destination, "restore", "--staged", "tool")
        git(self.destination, "update-index", "--skip-worktree", "tool")
        with self.assertRaises(WorkspaceError):
            apply_bootstrap_delta(target, self.store, approval)
        git(self.destination, "update-index", "--no-skip-worktree", "tool")
        for path in (
            tool,
            self.destination / "mine",
            self.destination / "local.ignored",
        ):
            with self.subTest(path=path):
                path.write_bytes(b"existing dirt")
                with self.assertRaises(WorkspaceError):
                    apply_bootstrap_delta(target, self.store, approval)
                self.assertEqual(path.read_bytes(), b"existing dirt")
                if path == tool:
                    path.write_bytes(b"base tool\n")
                else:
                    path.unlink()
        self.assertFalse((self.destination / "new").exists())

    def test_linked_inputs_cannot_redirect_import_into_primary(self) -> None:
        """Reject a directory symlink or hard-linked target even with base bytes."""
        target = self.create()
        before = self.primary_snapshot()
        digest = self.seal({"sub/tool": BootstrapFile(b"changed")})
        approval = self.approve(target, digest, "sub/tool")
        alias = self.destination / "sub"
        alias.symlink_to(self.primary, target_is_directory=True)
        with self.assertRaises(WorkspaceError):
            apply_bootstrap_delta(target, self.store, approval)
        alias.unlink()
        target_file = self.destination / "obsolete"
        target_file.unlink()
        os.link(self.primary / "obsolete", target_file)
        with self.assertRaises(WorkspaceError):
            apply_bootstrap_delta(target, self.store, approval)
        self.assertEqual(self.primary_snapshot(), before)

    def test_base_and_branch_are_rechecked_at_import(self) -> None:
        """A worktree at a new commit or attached branch is no longer admitted."""
        target = self.create()
        digest = self.seal({"tool": BootstrapFile(b"changed")})
        approval = self.approve(target, digest, "tool")
        git(self.destination, "switch", "-qc", "fixture-branch")
        with self.assertRaisesRegex(WorkspaceError, "detached"):
            apply_bootstrap_delta(target, self.store, approval)
        git(self.destination, "switch", "--detach", "main")
        with self.assertRaisesRegex(WorkspaceError, "approved base"):
            apply_bootstrap_delta(target, self.store, approval)

    def test_partial_import_is_preserved_and_retry_blocks(self) -> None:
        """Reopening after a failed second write leaves the first effect visible."""
        target = self.create()
        digest = self.seal(
            {"a": BootstrapFile(b"one"), "b": BootstrapFile(b"two")}
        )
        approval = self.approve(target, digest, "a", "b")
        real_replace = os.replace

        def interrupted(source: str, destination: str, **options: int) -> None:
            """Fail after staging the second file and before publishing it."""
            if Path(destination).name == "b":
                raise OSError("simulated interruption")
            real_replace(source, destination, **options)

        with patch.object(workspace_module.os, "replace", interrupted):
            with self.assertRaisesRegex(OSError, "interruption"):
                apply_bootstrap_delta(target, self.store, approval)
        reopened = ManagedWorkspace(
            WorktreeIdentity.inspect(self.destination), self.base
        )
        with self.assertRaises(WorkspaceError):
            apply_bootstrap_delta(reopened, self.store, approval)
        self.assertEqual((self.destination / "a").read_bytes(), b"one")
        self.assertFalse((self.destination / "b").exists())

    def test_exact_result_recovery_rechecks_index_and_git_attributes(
        self,
    ) -> None:
        """An exact file result cannot bypass changed index or attribute rules."""
        target = self.create()
        digest = self.seal(
            {
                "tool": BootstrapFile(b"approved tool\n"),
                ".gitattributes": BootstrapFile(b"tool text=unset\n"),
            }
        )
        approval = self.approve(target, digest, "tool", ".gitattributes")
        apply_bootstrap_delta(target, self.store, approval)

        git(self.destination, "add", "tool")
        with self.assertRaisesRegex(WorkspaceError, "index"):
            apply_bootstrap_delta(target, self.store, approval)
        git(self.destination, "restore", "--staged", "tool")

        info_directory = target.identity.common_dir.path / "info"
        info_directory.mkdir(exist_ok=True)
        info_attributes = info_directory / "attributes"
        info_attributes.write_text("tool filter=fixture\n")
        with self.assertRaisesRegex(
            WorkspaceError, "Unqualified Git attribute"
        ):
            apply_bootstrap_delta(target, self.store, approval)

    def test_executable_mode_drift_blocks_exact_result_retry(self) -> None:
        """A changed executable mode is material drift, not a repeatable import."""
        target = self.create()
        digest = self.seal(
            {"tool": BootstrapFile(b"approved executable\n", True)}
        )
        approval = self.approve(target, digest, "tool")
        apply_bootstrap_delta(target, self.store, approval)
        (self.destination / "tool").chmod(0o644)
        with self.assertRaisesRegex(WorkspaceError, "mode differs"):
            apply_bootstrap_delta(target, self.store, approval)

    def test_added_or_changed_gitattributes_are_checked_before_write(
        self,
    ) -> None:
        """Sealed attribute changes fail closed instead of activating filters."""
        target = self.create()
        digest = self.seal(
            {".gitattributes": BootstrapFile(b"tool filter=fixture\n")}
        )
        approval = self.approve(target, digest, ".gitattributes")
        with self.assertRaisesRegex(
            WorkspaceError, "Unqualified Git attribute"
        ):
            apply_bootstrap_delta(target, self.store, approval)
        self.assertFalse((self.destination / ".gitattributes").exists())

        (self.primary / ".gitattributes").write_text("tool text=unset\n")
        git(self.primary, "add", ".gitattributes")
        git(self.primary, "commit", "-qm", "Safe fixture attributes")
        commit = git(self.primary, "rev-parse", "HEAD").decode().strip()
        changed = create_worktree(
            self.source, self.directory / "changed", commit
        )
        digest = seal_bootstrap_delta(
            self.store,
            commit,
            "fixture-acceptance",
            {".gitattributes": BootstrapFile(b"tool filter=fixture\n")},
        )
        approval = self.approve(
            changed, digest, ".gitattributes"
        )
        with self.assertRaisesRegex(
            WorkspaceError, "Unqualified Git attribute"
        ):
            apply_bootstrap_delta(changed, self.store, approval)
        self.assertEqual(
            (self.directory / "changed/.gitattributes").read_text(),
            "tool text=unset\n",
        )

    def test_deleted_gitattributes_can_be_sealed_and_applied(
        self,
    ) -> None:
        """A scoped deletion removes the file while keeping the base clean."""
        (self.primary / ".gitattributes").write_text("tool text=unset\n")
        git(self.primary, "add", ".gitattributes")
        git(self.primary, "commit", "-qm", "Disposable safe attributes")
        commit = git(self.primary, "rev-parse", "HEAD").decode().strip()
        target = create_worktree(
            self.source, self.destination, commit
        )
        digest = seal_bootstrap_delta(
            self.store,
            commit,
            "fixture-acceptance",
            {".gitattributes": None},
        )
        approval = self.approve(target, digest, ".gitattributes")
        apply_bootstrap_delta(target, self.store, approval)
        self.assertFalse((self.destination / ".gitattributes").exists())

    def test_unqualified_filter_and_symlink_bases_fail_closed(self) -> None:
        """Check base entries and checkout attributes before materializing files."""
        (self.primary / ".gitattributes").write_text("tool filter=fixture\n")
        git(self.primary, "add", ".gitattributes")
        git(self.primary, "commit", "-qm", "Fixture filter attribute")
        commit = git(self.primary, "rev-parse", "HEAD").decode().strip()
        with self.assertRaisesRegex(
            WorkspaceError, "Unqualified Git attribute"
        ):
            create_worktree(self.source, self.destination, commit)
        self.assertFalse((self.destination / "tool").exists())
        with self.assertRaises(WorkspaceError):
            create_worktree(self.source, self.destination, commit)
        (self.primary / "link").symlink_to("../elsewhere")
        git(self.primary, "add", "link")
        git(self.primary, "commit", "-qm", "Fixture unsupported link")
        commit = git(self.primary, "rev-parse", "HEAD").decode().strip()
        with self.assertRaisesRegex(WorkspaceError, "Unsupported base entry"):
            create_worktree(self.source, self.directory / "other", commit)
