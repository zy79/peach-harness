"""Focused tests for exact candidate sealing and materialization (IP-03A)."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from peach import candidate as candidate_module
from peach.artifacts import ArtifactIntegrityError, ArtifactStore
from peach.candidate import (
    CandidateAuthorizationError,
    CandidateBlockedFileError,
    CandidateError,
    CandidateMaterializationError,
    CandidateQuarantinedError,
    CandidateSeal,
    CandidateWorkspaceMismatchError,
    load_candidate_seal,
    materialize_candidate,
    seal_candidate,
    verify_candidate,
)
from peach.workspace import WorktreeIdentity, WorkspaceError, create_worktree


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "candidate_seal_20261205"


def git(root: Path, *arguments: str) -> bytes:
    """Run deterministic local Git plumbing in a disposable fixture repo."""
    result = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "user.name=Candidate Fixture",
            "-c",
            "user.email=candidate-fixture@example.invalid",
            "-C",
            os.fspath(root),
            *arguments,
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
    )
    return result.stdout


def file_snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    """Return exact relative file bytes and executable-mode bits."""
    files = {}
    for path in root.rglob("*"):
        if path == root / ".git":
            continue
        if path.is_dir():
            continue
        relative = path.relative_to(root).as_posix()
        metadata = path.stat()
        files[relative] = (
            path.read_bytes(),
            0o755 if stat.S_IMODE(metadata.st_mode) & 0o111 else 0o644,
        )
    return files


class CandidateSealTests(unittest.TestCase):
    """Exercise seals against real isolated worktrees and byte fixtures."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.base_paths = tuple(
            sorted(
                path.relative_to(FIXTURE).as_posix()
                for path in FIXTURE.rglob("*")
                if path.is_file()
            )
        )
        self.primary = self.directory / "primary"
        shutil.copytree(FIXTURE, self.primary)
        git(self.primary, "init", "-q", "-b", "main")
        git(self.primary, "add", ".")
        git(self.primary, "commit", "-qm", "Candidate fixture base")
        self.base_commit = (
            git(self.primary, "rev-parse", "HEAD").decode().strip()
        )
        primary_identity = WorktreeIdentity.inspect(self.primary)
        self.workspace = create_worktree(
            primary_identity,
            self.directory / "managed",
            self.base_commit,
        )
        self.artifact_directory = self.directory / "artifacts"
        self.store = ArtifactStore(self.artifact_directory)

    def _seal(
        self,
        uses: tuple[str, ...] = ("review", "test"),
        included_paths: tuple[str, ...] | None = None,
    ) -> CandidateSeal:
        """Seal the current worktree for the requested fixture uses."""
        return seal_candidate(
            self.store,
            self.workspace,
            included_paths=(
                self.base_paths if included_paths is None else included_paths
            ),
            authorized_uses=uses,
        )

    def test_review_and_test_views_reproduce_identical_sealed_bytes(
        self,
    ) -> None:
        """Both authorized purposes receive the same complete source tree."""
        deleted = self.workspace.identity.root.path / "README.txt"
        deleted.unlink()
        changed = self.workspace.identity.root.path / "src" / "calculation.py"
        changed.write_bytes(
            b"def total(values):\n    return sum(values) + 1\n"
        )
        added = self.workspace.identity.root.path / "new" / "input.bin"
        added.parent.mkdir()
        added.write_bytes(b"\x00untracked\xff\n")

        expected = file_snapshot(self.workspace.identity.root.path)
        seal = self._seal(included_paths=self.base_paths + ("new/input.bin",))
        review = materialize_candidate(
            self.store,
            seal.digest,
            self.workspace,
            self.directory / "review-view",
            use="review",
        )
        test = materialize_candidate(
            self.store,
            seal.digest,
            self.workspace,
            self.directory / "test-view",
            use="test",
        )

        self.assertEqual(review.candidate_digest, test.candidate_digest)
        self.assertEqual(review.use, "review")
        self.assertEqual(test.use, "test")
        self.assertEqual(file_snapshot(review.path), expected)
        self.assertEqual(file_snapshot(test.path), expected)
        self.assertFalse((review.path / ".git").exists())
        self.assertEqual(seal.base_commit, self.base_commit)
        self.assertEqual(
            seal.included_paths,
            tuple(sorted(self.base_paths + ("new/input.bin",))),
        )
        self.assertEqual(
            [entry.path for entry in seal.files],
            sorted(expected),
        )
        binary = next(
            entry for entry in seal.files if entry.path == "assets/payload.bin"
        )
        self.assertEqual(
            self.store.read(binary.digest),
            bytes([0, 1, 10, 13, 127, 128, 255]),
        )

    def test_seal_binds_executable_mode_and_requires_authorized_use(
        self,
    ) -> None:
        """Mode changes produce new identities and use policy is enforced."""
        initial = self._seal(("review",))
        script = self.workspace.identity.root.path / "tools" / "run_fixture.sh"
        os.chmod(script, 0o644)
        changed_mode = self._seal(("review",))
        self.assertNotEqual(initial.digest, changed_mode.digest)

        destination = self.directory / "unauthorized-test-view"
        with self.assertRaises(CandidateAuthorizationError):
            materialize_candidate(
                self.store,
                initial.digest,
                self.workspace,
                destination,
                use="test",
            )
        self.assertFalse(destination.exists())

    def test_symlinks_special_files_and_hard_links_are_rejected(self) -> None:
        """Unqualified file types fail before a seal can be issued."""
        root = self.workspace.identity.root.path
        link = root / "linked-input"
        link.symlink_to("README.txt")
        with self.assertRaises(CandidateBlockedFileError):
            self._seal(included_paths=self.base_paths + ("linked-input",))

        link.unlink()
        fifo = root / "pipe-input"
        os.mkfifo(fifo)
        with self.assertRaises(CandidateBlockedFileError):
            self._seal(included_paths=self.base_paths + ("pipe-input",))

        fifo.unlink()
        hard_link = root / "linked-by-inode"
        os.link(root / "README.txt", hard_link)
        with self.assertRaisesRegex(CandidateBlockedFileError, "Hard-linked"):
            self._seal(included_paths=self.base_paths + ("linked-by-inode",))

    def test_unselected_workspace_content_is_not_materialized_or_read_as_input(
        self,
    ) -> None:
        """Exact included paths isolate excluded files from both consumers."""
        root = self.workspace.identity.root.path
        excluded = root / ".private-input"
        excluded.write_bytes(b"not part of the authorized input\n")
        selected = ("src/calculation.py",)
        seal = self._seal(included_paths=selected)

        excluded.write_bytes(b"changed excluded content\n")
        verify_candidate(self.store, seal.digest, self.workspace)
        review = materialize_candidate(
            self.store,
            seal.digest,
            self.workspace,
            self.directory / "scoped-review-view",
            use="review",
        )
        self.assertEqual(
            [
                path.relative_to(review.path).as_posix()
                for path in review.path.rglob("*")
                if path.is_file()
            ],
            list(selected),
        )
        self.assertFalse((review.path / ".private-input").exists())

    def test_changed_manifest_is_quarantined_even_after_source_restore(
        self,
    ) -> None:
        """Drift stays quarantined after the source is restored."""
        seal = self._seal()
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original = source.read_bytes()
        source.write_bytes(original + b"\n# changed after seal\n")

        with self.assertRaisesRegex(
            CandidateQuarantinedError, "manifest changed"
        ):
            verify_candidate(self.store, seal.digest, self.workspace)

        source.write_bytes(original)
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)
        with self.assertRaises(CandidateQuarantinedError):
            materialize_candidate(
                self.store,
                seal.digest,
                self.workspace,
                self.directory / "quarantined-view",
                use="review",
            )
        self.assertFalse((self.directory / "quarantined-view").exists())

    def test_changed_git_index_quarantines_the_candidate(self) -> None:
        """Staged state is bound even when worktree bytes remain the same."""
        seal = self._seal()
        index_path = self.workspace.identity.git_dir.path / "index"
        original_index = index_path.read_bytes()
        git(
            self.workspace.identity.root.path,
            "add",
            "src/calculation.py",
        )

        with self.assertRaisesRegex(
            CandidateQuarantinedError, "index changed"
        ):
            verify_candidate(self.store, seal.digest, self.workspace)

        index_path.write_bytes(original_index)
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)

    def test_executable_mode_drift_is_quarantined_after_mode_restore(
        self,
    ) -> None:
        """Changing and restoring an included executable leaves quarantine."""
        seal = self._seal()
        script = self.workspace.identity.root.path / "tools" / "run_fixture.sh"
        os.chmod(script, 0o644)

        with self.assertRaisesRegex(
            CandidateQuarantinedError, "manifest changed"
        ):
            verify_candidate(self.store, seal.digest, self.workspace)

        os.chmod(script, 0o755)
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)

    def test_unchanged_candidate_seals_repeat_deterministically(self) -> None:
        """Stable source, scope, and policy produce the same seal digest."""
        first = self._seal()
        second = self._seal()
        self.assertEqual(first.digest, second.digest)

    def test_seal_verify_and_materialize_use_the_common_git_lock(self) -> None:
        """All source observations coordinate with PEACH workspace writers."""
        original_lock = candidate_module._locked
        acquired = []

        @contextmanager
        def track_lock(identity):
            """Record the identity while retaining the real advisory lock."""
            acquired.append(identity)
            with original_lock(identity):
                yield

        with patch.object(candidate_module, "_locked", side_effect=track_lock):
            seal = self._seal()
            verify_candidate(self.store, seal.digest, self.workspace)
            materialize_candidate(
                self.store,
                seal.digest,
                self.workspace,
                self.directory / "locked-view",
                use="review",
            )

        self.assertEqual(acquired, [self.workspace.identity] * 3)

    def test_wrong_workspace_does_not_quarantine_the_correct_candidate(
        self,
    ) -> None:
        """A caller mistake is rejected without poisoning the original seal."""
        seal = self._seal()
        other = create_worktree(
            WorktreeIdentity.inspect(self.primary),
            self.directory / "other-managed",
            self.base_commit,
        )

        with self.assertRaises(CandidateWorkspaceMismatchError):
            verify_candidate(self.store, seal.digest, other)
        verify_candidate(self.store, seal.digest, self.workspace)

    def test_materialization_rejects_all_registered_worktree_paths(
        self,
    ) -> None:
        """A view cannot be created inside the primary checkout or Git dir."""
        seal = self._seal()
        other = create_worktree(
            WorktreeIdentity.inspect(self.primary),
            self.directory / "another-managed",
            self.base_commit,
        )
        destinations = (
            self.primary / "candidate-review-view",
            self.primary / ".git" / "candidate-review-view",
            self.workspace.identity.git_dir.path / "candidate-review-view",
            other.identity.root.path / "candidate-review-view",
            self.artifact_directory / "candidate-review-view",
        )
        for destination in destinations:
            with self.subTest(destination=destination):
                with self.assertRaises(CandidateMaterializationError):
                    materialize_candidate(
                        self.store,
                        seal.digest,
                        self.workspace,
                        destination,
                        use="review",
                    )
                self.assertFalse(destination.exists())

    def test_materialization_fails_closed_on_mount_alias_check(self) -> None:
        """The destination is checked against the workspace mount table."""
        seal = self._seal()
        destination = self.directory / "mount-alias-view"
        with patch.object(
            candidate_module,
            "_check_mounts",
            side_effect=WorkspaceError("synthetic bind-mount alias"),
        ) as check_mounts:
            with self.assertRaises(CandidateMaterializationError):
                materialize_candidate(
                    self.store,
                    seal.digest,
                    self.workspace,
                    destination,
                    use="review",
                )
        self.assertEqual(check_mounts.call_count, 1)
        check_mounts.assert_called_once_with(destination, isolated=True)
        self.assertFalse(destination.exists())

    def test_strict_view_verification_rejects_a_root_git_entry(self) -> None:
        """Injected Git metadata invalidates the materialized view."""
        seal = self._seal()
        original = candidate_module._materialize_files

        def add_git_directory(store, root_fd, files) -> None:
            """Add an unexpected control directory after writing files."""
            original(store, root_fd, files)
            os.mkdir(".git", 0o700, dir_fd=root_fd)
            git_fd = os.open(
                ".git",
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=root_fd,
            )
            try:
                descriptor = os.open(
                    "injected",
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                    0o600,
                    dir_fd=git_fd,
                )
                os.close(descriptor)
            finally:
                os.close(git_fd)

        with patch.object(
            candidate_module,
            "_materialize_files",
            side_effect=add_git_directory,
        ):
            with self.assertRaisesRegex(
                CandidateMaterializationError, "Git metadata"
            ):
                materialize_candidate(
                    self.store,
                    seal.digest,
                    self.workspace,
                    self.directory / "git-injected-view",
                    use="review",
                )

    def test_capture_race_does_not_publish_a_seal(self) -> None:
        """A source mutation between the two capture scans fails closed."""
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original_bytes = source.read_bytes()
        scan = candidate_module._scan_workspace
        calls = 0

        def mutate_after_first_scan(workspace, included_paths):
            """Change one authorized input between snapshot observations."""
            nonlocal calls
            observed = scan(workspace, included_paths)
            calls += 1
            if calls == 1:
                source.write_bytes(original_bytes + b"\n# race\n")
            return observed

        with patch.object(
            candidate_module,
            "_scan_workspace",
            side_effect=mutate_after_first_scan,
        ):
            with self.assertRaises(CandidateError):
                self._seal()

    def test_blob_publication_drift_aborts_before_publishing_a_seal(
        self,
    ) -> None:
        """A writer during blob publication prevents a candidate seal."""
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original_bytes = source.read_bytes()
        publish = self.store.publish
        published: list[bytes] = []
        mutated = False

        def publish_then_mutate(data: bytes) -> str:
            """Change an authorized file immediately after a blob write."""
            nonlocal mutated
            published.append(data)
            digest = publish(data)
            if not mutated:
                mutated = True
                source.write_bytes(original_bytes + b"\n# publish race\n")
            return digest

        with patch.object(
            self.store, "publish", side_effect=publish_then_mutate
        ):
            with self.assertRaisesRegex(CandidateError, "blob publication"):
                self._seal()

        source.write_bytes(original_bytes)
        published_seals = []
        for data in published:
            try:
                document = json.loads(data)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            if (
                isinstance(document, dict)
                and document.get("format") == candidate_module._SEAL_FORMAT
            ):
                published_seals.append(data)
        self.assertEqual(published_seals, [])

    def test_drift_during_seal_publication_quarantines_digest(self) -> None:
        """A race at the seal write is quarantined before returning."""
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original_bytes = source.read_bytes()
        publish = self.store.publish
        seal_digests = []

        def publish_then_mutate(data: bytes) -> str:
            """Change the source as soon as the seal artifact is stored."""
            digest = publish(data)
            try:
                document = json.loads(data)
            except (json.JSONDecodeError, UnicodeDecodeError):
                document = None
            if (
                isinstance(document, dict)
                and document.get("format") == candidate_module._SEAL_FORMAT
            ):
                seal_digests.append(digest)
                source.write_bytes(original_bytes + b"\n# seal race\n")
            return digest

        with patch.object(
            self.store, "publish", side_effect=publish_then_mutate
        ):
            with self.assertRaisesRegex(
                CandidateQuarantinedError, "publishing its seal"
            ):
                self._seal()

        self.assertEqual(len(seal_digests), 1)
        source.write_bytes(original_bytes)
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal_digests[0], self.workspace)

    def test_verify_race_quarantines_even_if_source_is_restored(self) -> None:
        """Pre/post observations detect changes that cross a scan boundary."""
        seal = self._seal()
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original_bytes = source.read_bytes()
        scan = candidate_module._scan_workspace
        calls = 0

        def mutate_after_first_scan(workspace, included_paths):
            """Change the source after the first verification observation."""
            nonlocal calls
            observed = scan(workspace, included_paths)
            calls += 1
            if calls == 1:
                source.write_bytes(original_bytes + b"\n# race\n")
            elif calls == 2:
                source.write_bytes(original_bytes)
            return observed

        with patch.object(
            candidate_module,
            "_scan_workspace",
            side_effect=mutate_after_first_scan,
        ):
            with self.assertRaisesRegex(
                CandidateQuarantinedError, "changed during verification"
            ):
                verify_candidate(self.store, seal.digest, self.workspace)

        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)

    def test_source_drift_during_materialization_is_quarantined(self) -> None:
        """A changed workspace after view writing blocks the returned view."""
        seal = self._seal()
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original_bytes = source.read_bytes()
        materialize_files = candidate_module._materialize_files

        def write_then_mutate(store, root_fd, files) -> None:
            """Change a source after copying the exact sealed file bytes."""
            materialize_files(store, root_fd, files)
            source.write_bytes(original_bytes + b"\n# changed mid-view\n")

        destination = self.directory / "source-race-view"
        with patch.object(
            candidate_module,
            "_materialize_files",
            side_effect=write_then_mutate,
        ):
            with self.assertRaises(CandidateQuarantinedError):
                materialize_candidate(
                    self.store,
                    seal.digest,
                    self.workspace,
                    destination,
                    use="review",
                )

        source.write_bytes(original_bytes)
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)

    def test_quarantine_added_after_preflight_blocks_locked_admission(
        self,
    ) -> None:
        """A marker added while acquiring the lock blocks both entry points."""
        original_lock = candidate_module._locked
        operations = (
            ("verify", ("review",)),
            ("materialize", ("review", "test")),
        )
        for operation, uses in operations:
            with self.subTest(operation=operation):
                seal = self._seal(uses)

                @contextmanager
                def add_marker_inside_lock(identity):
                    """Persist quarantine between preflight and admission."""
                    with original_lock(identity):
                        self.store.publish(
                            candidate_module._quarantine_marker(seal.digest)
                        )
                        yield

                with (
                    patch.object(
                        candidate_module,
                        "_locked",
                        side_effect=add_marker_inside_lock,
                    ),
                    patch.object(candidate_module, "_verify_source") as verify,
                ):
                    with self.assertRaises(CandidateQuarantinedError):
                        if operation == "verify":
                            verify_candidate(
                                self.store, seal.digest, self.workspace
                            )
                        else:
                            materialize_candidate(
                                self.store,
                                seal.digest,
                                self.workspace,
                                self.directory / "quarantine-race-view",
                                use="review",
                            )
                verify.assert_not_called()

    def test_quarantine_added_during_view_verification_blocks_return(
        self,
    ) -> None:
        """A late marker is checked after source and view verification."""
        seal = self._seal()
        verify_view = candidate_module._verify_materialized_view

        def verify_then_quarantine(root_fd, files) -> None:
            """Persist a marker after the materialized bytes were checked."""
            verify_view(root_fd, files)
            self.store.publish(
                candidate_module._quarantine_marker(seal.digest)
            )

        destination = self.directory / "late-quarantine-view"
        with patch.object(
            candidate_module,
            "_verify_materialized_view",
            side_effect=verify_then_quarantine,
        ):
            with self.assertRaises(CandidateQuarantinedError):
                materialize_candidate(
                    self.store,
                    seal.digest,
                    self.workspace,
                    destination,
                    use="review",
                )

    def test_materialized_destination_replacement_is_detected(self) -> None:
        """A pathname replacement cannot substitute unsealed view bytes."""
        seal = self._seal()
        verify_view = candidate_module._verify_materialized_view
        destination = self.directory / "replaced-view"
        original_path = self.directory / "verified-view-inode"

        def verify_then_replace(root_fd, files) -> None:
            """Swap the path after descriptor-based verification."""
            verify_view(root_fd, files)
            destination.rename(original_path)
            destination.mkdir(mode=0o700)
            (destination / "injected.txt").write_bytes(b"unsealed bytes")

        with patch.object(
            candidate_module,
            "_verify_materialized_view",
            side_effect=verify_then_replace,
        ):
            with self.assertRaisesRegex(
                CandidateMaterializationError, "path changed before return"
            ):
                materialize_candidate(
                    self.store,
                    seal.digest,
                    self.workspace,
                    destination,
                    use="review",
                )

        self.assertEqual(
            (destination / "injected.txt").read_bytes(), b"unsealed bytes"
        )

    def test_tampered_seal_and_file_blob_are_rejected(self) -> None:
        """Integrity checks cover both seals and referenced file bytes."""
        seal = self._seal()
        seal_path = self.artifact_directory / seal.digest
        seal_path.write_bytes(b"tampered seal")
        with self.assertRaises(ArtifactIntegrityError):
            load_candidate_seal(self.store, seal.digest)

        blob_directory = self.directory / "blob-artifacts"
        blob_store = ArtifactStore(blob_directory)
        fresh = seal_candidate(
            blob_store,
            self.workspace,
            included_paths=self.base_paths,
            authorized_uses=("review", "test"),
        )
        entry = fresh.files[0]
        blob_path = blob_directory / entry.digest
        blob_path.write_bytes(b"tampered file blob")
        with self.assertRaises(ArtifactIntegrityError):
            load_candidate_seal(blob_store, fresh.digest)

    def test_input_paths_reject_traversal_nul_and_overlapping_scope(
        self,
    ) -> None:
        """Scope validation rejects unsafe names before touching the tree."""
        unsafe_paths = (
            "../outside",
            "/absolute/path",
            ".git/config",
            "nested/.git/config",
            "back\\slash",
            "nul\x00name",
        )
        for path in unsafe_paths:
            with self.subTest(path=path):
                with self.assertRaises(CandidateError):
                    self._seal(included_paths=(path,))

        with self.assertRaisesRegex(CandidateError, "overlap"):
            self._seal(
                included_paths=("src", "src/calculation.py")
            )

    def test_parser_rejects_nul_in_a_stored_scope_path(self) -> None:
        """A forged but hash-valid seal cannot carry an embedded NUL path."""
        seal = self._seal()
        document = json.loads(self.store.read(seal.digest))
        document["included_paths"] = ["nul\x00name"]
        forged = json.dumps(
            document,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")
        digest = self.store.publish(forged)

        with self.assertRaisesRegex(CandidateError, "path"):
            load_candidate_seal(self.store, digest)

    def test_marker_drift_during_publication_is_detected(self) -> None:
        """Restoring the linked-worktree marker cannot conceal a race."""
        marker = self.workspace.identity.root.path / ".git"
        original = marker.read_bytes()
        publish = self.store.publish
        for phase in ("blob", "seal"):
            with self.subTest(phase=phase):
                seal_digests = []
                changed = False

                def publish_and_restore(data: bytes) -> str:
                    nonlocal changed
                    digest = publish(data)
                    try:
                        document = json.loads(data)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        document = None
                    is_seal = isinstance(document, dict) and document.get(
                        "format"
                    ) == candidate_module._SEAL_FORMAT
                    if not changed and (is_seal if phase == "seal" else True):
                        changed = True
                        if is_seal:
                            seal_digests.append(digest)
                        marker.write_bytes(b"gitdir: /invalid\n")
                        marker.write_bytes(original)
                    return digest

                with patch.object(self.store, "publish", publish_and_restore):
                    with self.assertRaises(CandidateError):
                        self._seal()
                if phase == "seal":
                    self.assertEqual(len(seal_digests), 1)
                    with self.assertRaises(CandidateQuarantinedError):
                        verify_candidate(
                            self.store, seal_digests[0], self.workspace
                        )

    def test_restored_control_drift_during_verification_quarantines(
        self,
    ) -> None:
        """Restoring HEAD or the marker during a scan leaves quarantine."""
        controls = (
            self.workspace.identity.git_dir.path / "HEAD",
            self.workspace.identity.root.path / ".git",
        )
        for index, control in enumerate(controls):
            with self.subTest(control=control.name):
                seal = self._seal(("review",) if index == 0 else ("test",))
                original = control.read_bytes()
                scan = candidate_module._scan_workspace
                changed = False

                def scan_with_drift(workspace, paths):
                    nonlocal changed
                    result = scan(workspace, paths)
                    if not changed:
                        changed = True
                        control.write_bytes(b"temporary drift\n")
                        control.write_bytes(original)
                    return result

                with patch.object(
                    candidate_module, "_scan_workspace", scan_with_drift
                ):
                    with self.assertRaises(CandidateQuarantinedError):
                        verify_candidate(
                            self.store, seal.digest, self.workspace
                        )
                with self.assertRaises(CandidateQuarantinedError):
                    verify_candidate(self.store, seal.digest, self.workspace)

    def test_quarantine_during_final_path_check_blocks_return(self) -> None:
        """A marker during final inode verification blocks the view."""
        seal = self._seal()
        check = candidate_module._verify_materialized_path_identity

        def check_then_quarantine(target, parent_fd, root_fd):
            check(target, parent_fd, root_fd)
            self.store.publish(
                candidate_module._quarantine_marker(seal.digest)
            )

        with patch.object(
            candidate_module,
            "_verify_materialized_path_identity",
            check_then_quarantine,
        ):
            with self.assertRaises(CandidateQuarantinedError):
                materialize_candidate(
                    self.store, seal.digest, self.workspace,
                    self.directory / "final-marker-view", use="review"
                )

    def test_nested_git_and_filter_attributes_block_candidate(self) -> None:
        """Nested checkouts and selected conversion paths fail closed."""
        root = self.workspace.identity.root.path
        nested = root / "nested"
        nested.mkdir()
        (nested / ".git").write_text("gitdir: elsewhere\n")
        (nested / "payload.txt").write_text("payload\n")
        with self.assertRaises(CandidateBlockedFileError):
            self._seal(included_paths=("nested/payload.txt",))

        (root / ".gitattributes").write_text("src/*.py filter=fixture\n")
        with self.assertRaises(CandidateError):
            self._seal(included_paths=("src/calculation.py",))

    def test_new_filter_attribute_quarantines_existing_seal(self) -> None:
        """Attribute changes are checked during later source verification."""
        seal = self._seal()
        root = self.workspace.identity.root.path
        (root / ".gitattributes").write_text("src/*.py filter=fixture\n")
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)
        (root / ".gitattributes").unlink()
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)

    def test_indexed_gitlink_blocks_selected_descendant(self) -> None:
        """A selected path under a Git index gitlink is unsupported."""
        root = self.workspace.identity.root.path
        git(
            root, "update-index", "--add", "--cacheinfo",
            f"160000,{self.base_commit},nested",
        )
        nested = root / "nested"
        nested.mkdir()
        (nested / "payload.txt").write_text("payload\n")
        with self.assertRaisesRegex(CandidateBlockedFileError, "Gitlink"):
            self._seal(included_paths=("nested/payload.txt",))

    def test_destination_created_during_reservation_is_reported(self) -> None:
        """The mkdir race reports the candidate API error and preserves it."""
        seal = self._seal()
        destination = self.directory / "reservation-race"
        mkdir = candidate_module.os.mkdir

        def reserve_first(path, mode=0o777, *, dir_fd=None):
            if path == destination.name:
                mkdir(path, mode, dir_fd=dir_fd)
            return mkdir(path, mode, dir_fd=dir_fd)

        with patch.object(candidate_module.os, "mkdir", reserve_first):
            with self.assertRaises(CandidateMaterializationError):
                materialize_candidate(
                    self.store, seal.digest, self.workspace,
                    destination, use="review"
                )
        self.assertTrue(destination.is_dir())

    def test_existing_destination_is_a_materialization_error(self) -> None:
        """Directories, symlinks, and files at the target are preserved."""
        seal = self._seal()
        for kind in ("directory", "file", "symlink"):
            with self.subTest(kind=kind):
                target = self.directory / f"existing-{kind}"
                if kind == "directory":
                    target.mkdir()
                elif kind == "file":
                    target.write_bytes(b"existing")
                else:
                    target.symlink_to("missing-target")
                with self.assertRaises(CandidateMaterializationError):
                    materialize_candidate(
                        self.store, seal.digest, self.workspace,
                        target, use="review"
                    )

    def test_restored_policy_drift_fails_capture_and_verification(
        self,
    ) -> None:
        """Changes restored during a scan remain visible in policy metadata."""
        root = self.workspace.identity.root.path
        paths = (
            root / ".gitattributes",
            root / "src" / ".gitattributes",
            root / ".gitmodules",
            self.workspace.identity.common_dir.path / "info" / "attributes",
        )
        original_store = self.store
        self.addCleanup(setattr, self, "store", original_store)
        for index, policy in enumerate(paths):
            with self.subTest(policy=policy):
                self.store = ArtifactStore(self.directory / f"policy-{index}")
                original = b"src/*.py text=unset\n"
                policy.write_bytes(original)
                scan = candidate_module._scan_workspace
                changed = False

                def scan_then_restore(workspace, scope):
                    nonlocal changed
                    result = scan(workspace, scope)
                    if not changed:
                        changed = True
                        policy.write_bytes(b"src/*.py filter=fixture\n")
                        policy.write_bytes(original)
                    return result

                with patch.object(
                    candidate_module, "_scan_workspace", scan_then_restore
                ):
                    with self.assertRaises(CandidateError):
                        self._seal(included_paths=("src/calculation.py",))
                seal = self._seal(included_paths=("src/calculation.py",))
                changed = False
                with patch.object(
                    candidate_module, "_scan_workspace", scan_then_restore
                ):
                    with self.assertRaises(CandidateQuarantinedError):
                        verify_candidate(
                            self.store, seal.digest, self.workspace
                        )
                policy.unlink()

    def test_resealing_a_quarantined_digest_fails(self) -> None:
        """Restoring original bytes cannot issue the quarantined seal again."""
        seal = self._seal()
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original = source.read_bytes()
        source.write_bytes(original + b"changed")
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)
        source.write_bytes(original)
        with self.assertRaises(CandidateQuarantinedError):
            self._seal()

    def test_restored_policy_drift_during_publication_is_rejected(
        self,
    ) -> None:
        """Policy drift across either publication boundary is detected."""
        policy = self.workspace.identity.root.path / ".gitattributes"
        original = b"src/*.py text=unset\n"
        policy.write_bytes(original)
        publish = self.store.publish
        for phase in ("blob", "seal"):
            with self.subTest(phase=phase):
                changed = False
                seal_digests = []

                def publish_and_restore(data: bytes) -> str:
                    nonlocal changed
                    digest = publish(data)
                    try:
                        document = json.loads(data)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        document = None
                    is_seal = isinstance(document, dict) and document.get(
                        "format"
                    ) == candidate_module._SEAL_FORMAT
                    if not changed and (is_seal if phase == "seal" else True):
                        changed = True
                        if is_seal:
                            seal_digests.append(digest)
                        policy.write_bytes(b"src/*.py filter=fixture\n")
                        policy.write_bytes(original)
                    return digest

                with patch.object(self.store, "publish", publish_and_restore):
                    with self.assertRaises(CandidateError):
                        self._seal(included_paths=("src/calculation.py",))
                if phase == "seal":
                    self.assertEqual(len(seal_digests), 1)
                    with self.assertRaises(CandidateQuarantinedError):
                        verify_candidate(
                            self.store, seal_digests[0], self.workspace
                        )

    def test_hash_valid_seal_with_wrong_blob_size_is_rejected(self) -> None:
        """A valid seal hash cannot authorize inconsistent file lengths."""
        seal = self._seal()
        document = json.loads(self.store.read(seal.digest))
        document["manifest"][0]["size"] += 1
        digest = self.store.publish(candidate_module._json_bytes(document))
        with self.assertRaisesRegex(CandidateError, "size differs"):
            load_candidate_seal(self.store, digest)

    def test_source_change_during_path_check_quarantines(self) -> None:
        """Source drift during path verification causes quarantine."""
        seal = self._seal()
        source = self.workspace.identity.root.path / "src" / "calculation.py"
        original = source.read_bytes()
        check = candidate_module._verify_materialized_path_identity

        def check_then_change(target, parent_fd, root_fd):
            check(target, parent_fd, root_fd)
            source.write_bytes(original + b"drift")

        with patch.object(
            candidate_module, "_verify_materialized_path_identity",
            check_then_change,
        ):
            with self.assertRaises(CandidateQuarantinedError):
                materialize_candidate(
                    self.store, seal.digest, self.workspace,
                    self.directory / "path-source-race", use="review",
                )
        source.write_bytes(original)
        with self.assertRaises(CandidateQuarantinedError):
            verify_candidate(self.store, seal.digest, self.workspace)

    def test_destination_replaced_after_path_check_is_rejected(self) -> None:
        """The final recheck detects replacement after an earlier check."""
        seal = self._seal()
        destination = self.directory / "late-replacement"
        check = candidate_module._verify_materialized_path_identity
        changed = False

        def check_then_replace(target, parent_fd, root_fd):
            nonlocal changed
            check(target, parent_fd, root_fd)
            if not changed:
                changed = True
                destination.rename(self.directory / "old-view")
                destination.mkdir()
                (destination / "injected.txt").write_bytes(b"unsealed")

        with patch.object(
            candidate_module, "_verify_materialized_path_identity",
            check_then_replace,
        ):
            with self.assertRaises(CandidateMaterializationError):
                materialize_candidate(
                    self.store, seal.digest, self.workspace,
                    destination, use="review",
                )

    def test_reserved_directory_replaced_before_open_reports_error(
        self,
    ) -> None:
        """Replacement with a symlink maps open failure to the public error."""
        seal = self._seal()
        destination = self.directory / "open-race"
        mkdir = candidate_module.os.mkdir

        def replace_after_mkdir(path, mode=0o777, *, dir_fd=None):
            mkdir(path, mode, dir_fd=dir_fd)
            if path == destination.name:
                destination.rmdir()
                destination.symlink_to(self.directory / "missing")

        with patch.object(candidate_module.os, "mkdir", replace_after_mkdir):
            with self.assertRaises(CandidateMaterializationError):
                materialize_candidate(
                    self.store, seal.digest, self.workspace,
                    destination, use="review",
                )

    def test_external_attributes_are_disabled_for_candidate_git(self) -> None:
        """Candidate checks ignore configured external attributes."""
        root = self.workspace.identity.root.path
        external = self.directory / "external-attributes"
        external.write_text("src/*.py filter=fixture\n")
        git(root, "config", "core.attributesFile", os.fspath(external))
        raw = git(root, "check-attr", "filter", "--", "src/calculation.py")
        self.assertIn(b"filter: fixture", raw)
        isolated = candidate_module._git(
            root, "check-attr", "filter", "--", "src/calculation.py"
        )
        self.assertIn(b"filter: unspecified", isolated)
        scan = candidate_module._scan_workspace

        def scan_with_external_drift(workspace, paths):
            external.write_text("src/*.py text=unset\n")
            result = scan(workspace, paths)
            external.write_text("src/*.py filter=fixture\n")
            return result

        with patch.object(
            candidate_module, "_scan_workspace", scan_with_external_drift
        ):
            seal = self._seal(included_paths=("src/calculation.py",))
        verify_candidate(self.store, seal.digest, self.workspace)
        view = materialize_candidate(
            self.store, seal.digest, self.workspace,
            self.directory / "external-attributes-view", use="review",
        )
        self.assertEqual(
            (view.path / "src" / "calculation.py").read_bytes(),
            (root / "src" / "calculation.py").read_bytes(),
        )

    def test_second_path_check_races_fail_final_admission(self) -> None:
        """Changes just after the second path check still block admission."""
        for case in ("destination", "source"):
            with self.subTest(case=case):
                seal = self._seal(("review",) if case == "source" else
                                  ("review", "test"))
                root = self.workspace.identity.root.path
                source = root / "src" / "calculation.py"
                original = source.read_bytes()
                destination = self.directory / f"second-check-{case}"
                check = candidate_module._verify_materialized_path_identity
                calls = 0

                def check_then_change(target, parent_fd, root_fd):
                    nonlocal calls
                    check(target, parent_fd, root_fd)
                    calls += 1
                    if calls == 2 and case == "destination":
                        destination.rename(self.directory / "old-second-view")
                        destination.mkdir()
                        (destination / "injected").write_bytes(b"unsealed")
                    elif calls == 2:
                        source.write_bytes(original + b"drift")

                with patch.object(
                    candidate_module, "_verify_materialized_path_identity",
                    check_then_change,
                ):
                    error = (CandidateMaterializationError if
                             case == "destination" else
                             CandidateQuarantinedError)
                    with self.assertRaises(error):
                        materialize_candidate(
                            self.store, seal.digest, self.workspace,
                            destination, use="review",
                        )
                self.assertEqual(calls, 2)
                if case == "source":
                    source.write_bytes(original)
                    with self.assertRaises(CandidateQuarantinedError):
                        verify_candidate(
                            self.store, seal.digest, self.workspace
                        )

    def test_final_admission_detects_source_quarantine_and_path_races(
        self,
    ) -> None:
        """Detect changes immediately after either held-descriptor check."""
        original_store = self.store
        self.addCleanup(setattr, self, "store", original_store)
        for case in ("quarantine", "source", "restored", "destination"):
            for trigger in (1, 2):
                with self.subTest(case=case, admission=trigger):
                    self.store = ArtifactStore(
                        self.directory / f"final-store-{case}-{trigger}"
                    )
                    seal = self._seal()
                    source = (
                        self.workspace.identity.root.path
                        / "src" / "calculation.py"
                    )
                    original = source.read_bytes()
                    destination = self.directory / f"final-{case}-{trigger}"
                    check = candidate_module._final_path_admission
                    calls = 0

                    def check_then_change(target, parent_fd, root_fd):
                        nonlocal calls
                        check(target, parent_fd, root_fd)
                        calls += 1
                        if calls != trigger:
                            return
                        if case == "quarantine":
                            self.store.publish(
                                candidate_module._quarantine_marker(
                                    seal.digest
                                )
                            )
                        elif case == "destination":
                            destination.rename(
                                self.directory / f"old-{case}-{trigger}"
                            )
                            destination.mkdir()
                            (destination / "injected").write_bytes(b"unsealed")
                        else:
                            source.write_bytes(original + b"drift")
                            if case == "restored":
                                source.write_bytes(original)

                    with patch.object(
                        candidate_module, "_final_path_admission",
                        check_then_change,
                    ):
                        expected = (
                            CandidateMaterializationError
                            if case == "destination"
                            else CandidateQuarantinedError
                        )
                        with self.assertRaises(expected):
                            materialize_candidate(
                                self.store, seal.digest, self.workspace,
                                destination, use="review",
                            )
                    self.assertEqual(calls, trigger)
                    if case in ("source", "restored"):
                        source.write_bytes(original)
                        with self.assertRaises(CandidateQuarantinedError):
                            verify_candidate(
                                self.store, seal.digest, self.workspace
                            )

    def test_post_loop_path_check_detects_all_reported_races(self) -> None:
        """Changes after the third path identity check block the view."""
        original_store = self.store
        self.addCleanup(setattr, self, "store", original_store)
        for case in ("quarantine", "source", "restored", "destination"):
            with self.subTest(case=case):
                self.store = ArtifactStore(self.directory / f"third-{case}")
                seal = self._seal()
                source = (
                    self.workspace.identity.root.path
                    / "src" / "calculation.py"
                )
                original = source.read_bytes()
                target = self.directory / f"third-view-{case}"
                check = candidate_module._verify_materialized_path_identity
                calls = 0

                def check_then_change(path, parent_fd, root_fd):
                    nonlocal calls
                    check(path, parent_fd, root_fd)
                    calls += 1
                    if calls != 3:
                        return
                    if case == "quarantine":
                        self.store.publish(
                            candidate_module._quarantine_marker(seal.digest)
                        )
                    elif case == "destination":
                        target.rename(self.directory / "third-old-view")
                        target.mkdir()
                        (target / "injected").write_bytes(b"unsealed")
                    else:
                        source.write_bytes(original + b"drift")
                        if case == "restored":
                            source.write_bytes(original)

                with patch.object(
                    candidate_module, "_verify_materialized_path_identity",
                    check_then_change,
                ):
                    expected = (
                        CandidateMaterializationError
                        if case == "destination"
                        else CandidateQuarantinedError
                    )
                    with self.assertRaises(expected):
                        materialize_candidate(
                            self.store, seal.digest, self.workspace,
                            target, use="review",
                        )
                self.assertEqual(calls, 3)
                if case in ("source", "restored"):
                    source.write_bytes(original)
                    with self.assertRaises(CandidateQuarantinedError):
                        verify_candidate(
                            self.store, seal.digest, self.workspace
                        )

    def test_view_parent_must_exclude_other_writers(self) -> None:
        """Reject other-writable parents and unsafe ancestors before mkdir."""
        seal = self._seal()
        for kind in ("parent", "ancestor"):
            with self.subTest(kind=kind):
                outer = self.directory / f"unsafe-{kind}"
                outer.mkdir()
                parent = outer
                if kind == "ancestor":
                    parent = outer / "parent"
                    parent.mkdir()
                os.chmod(outer, 0o777)
                self.addCleanup(os.chmod, outer, 0o700)
                target = parent / "view"
                with self.assertRaises(CandidateMaterializationError):
                    materialize_candidate(
                        self.store, seal.digest, self.workspace,
                        target, use="review",
                    )
                self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
