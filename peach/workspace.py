"""Create isolated Git worktrees and import explicitly approved bootstrap files.

The trusted caller supplies the owner's selected primary identity, destination
and full base commit. Imports additionally require a decision binding the
managed identity to an exact private artifact and path set. The source of the
bytes is recorded at seal time. A dirty primary is never the import target.

These operations assume a quiescent checkout on a local Linux filesystem.
PEACH serializes its own Git/worktree mutations on the common Git directory.
After an interrupted operation, existing destinations and non-base contents
are preserved for reconciliation. This module handles ordinary file blobs
and their Git executable bit. Links, submodules and checkout conversions
need separate qualification before they can be used as bootstrap inputs.
"""

import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from .artifacts import ArtifactStore


class WorkspaceError(ValueError):
    """Workspace identity, scope or on-disk state could not be verified."""


def _mount_path(field: bytes) -> Path:
    """Decode a kernel mountinfo path, including escaped spaces and slashes."""
    unescaped = re.sub(
        rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), field
    )
    return Path(os.fsdecode(unescaped))


def _check_mounts(path: Path, *, isolated: bool = False) -> None:
    """Reject alternate mount names and mounts embedded in a managed tree.

    realpath resolves symlinks but cannot see a bind mount of a primary
    subdirectory under an otherwise unrelated destination. Mountinfo maps
    each visible mount point to its root within the underlying filesystem.
    Two routes to the same filesystem location make admission ambiguous.
    """
    mounts = []
    for line in Path("/proc/self/mountinfo").read_bytes().splitlines():
        device, fs_root, point = line.split(b" ", 5)[2:5]
        mount_point = _mount_path(point)
        if isolated and path in mount_point.parents:
            raise WorkspaceError(
                f"Mount within managed workspace: {mount_point}"
            )
        mounts.append((device, _mount_path(fs_root), mount_point))
    enclosing = [mount for mount in mounts if path.is_relative_to(mount[2])]
    device, fs_root, point = max(enclosing, key=lambda m: len(m[2].parts))
    location = fs_root / path.relative_to(point)
    for other_device, other_root, other_point in mounts:
        if other_device == device and location.is_relative_to(other_root):
            if other_point / location.relative_to(other_root) != path:
                raise WorkspaceError(f"Ambiguous mount alias: {path}")


def _git(
    root: Path, *arguments: str, data: bytes = b"", index: Path | None = None
) -> bytes:
    """Run local Git plumbing without inherited repository overrides or hooks."""
    result = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.sparseCheckout=false",
            "-c",
            "core.autocrlf=false",
            "-c",
            "core.attributesFile=/dev/null",
            "-C",
            root,
            *arguments,
        ],
        env={
            "PATH": os.defpath,
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ATTR_NOSYSTEM": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_ALLOW_PROTOCOL": "",
            "GIT_TERMINAL_PROMPT": "0",
            **({"GIT_INDEX_FILE": os.fspath(index)} if index else {}),
        },
        input=data,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        detail = os.fsdecode(result.stderr).strip()
        raise WorkspaceError(f"git {arguments[0]} failed in {root}: {detail}")
    return result.stdout


@dataclass(frozen=True)
class DirectoryIdentity:
    """A canonical absolute directory name and its local filesystem identity."""

    path: Path
    device: int
    inode: int

    @classmethod
    def inspect(cls, path: Path) -> "DirectoryIdentity":
        """Require an existing directory with no symlink or traversal alias."""
        if path != path.resolve(strict=True):
            raise WorkspaceError(f"Expected a canonical directory: {path}")
        _check_mounts(path)
        metadata = path.stat()
        if not stat.S_ISDIR(metadata.st_mode):
            raise WorkspaceError(f"Expected a directory: {path}")
        return cls(path, metadata.st_dev, metadata.st_ino)


@dataclass(frozen=True)
class WorktreeIdentity:
    """The checkout root, per-worktree Git directory and common repository.

    Sibling worktrees share only the common identity. All three path and
    inode pairs must still agree when reopening a previously admitted root.
    """

    root: DirectoryIdentity
    git_dir: DirectoryIdentity
    common_dir: DirectoryIdentity

    @classmethod
    def inspect(cls, root: Path) -> "WorktreeIdentity":
        """Identify a conventional primary or a registered linked checkout.

        Git discovery alone can accept a subdirectory or a copied .git file.
        Require the exact root and the admin directory's return pointer.
        """
        directory = DirectoryIdentity.inspect(root)
        raw = _git(
            root,
            "rev-parse",
            "--path-format=absolute",
            "--show-toplevel",
            "--absolute-git-dir",
            "--git-common-dir",
        )
        paths = raw.removesuffix(b"\n").split(b"\n")
        if len(paths) != 3 or Path(os.fsdecode(paths[0])) != root:
            raise WorkspaceError(
                f"Expected the exact Git worktree root: {root}"
            )
        git_dir, common = (
            DirectoryIdentity.inspect(Path(os.fsdecode(path)))
            for path in paths[1:]
        )
        marker = root / ".git"
        if git_dir == common:
            if git_dir.path != marker:
                raise WorkspaceError(
                    "Primary Git directory does not match root"
                )
        elif (
            not stat.S_ISREG(marker.lstat().st_mode)
            or git_dir.path.parent != common.path / "worktrees"
            or (git_dir.path / "gitdir").read_bytes()
            != os.fsencode(marker) + b"\n"
        ):
            raise WorkspaceError(
                f"Linked worktree registration mismatch: {root}"
            )
        return cls(directory, git_dir, common)

    def verify(self) -> None:
        """Raise if the recorded root or either Git directory has changed."""
        if self.inspect(self.root.path) != self:
            raise WorkspaceError("Recorded worktree identity changed")


@contextmanager
def _locked(identity: WorktreeIdentity) -> Iterator[None]:
    """Serialize cooperating writers, then recheck the identity under lock."""
    fd = os.open(identity.common_dir.path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        metadata = os.fstat(fd)
        if (metadata.st_dev, metadata.st_ino) != (
            identity.common_dir.device,
            identity.common_dir.inode,
        ):
            raise WorkspaceError("Common Git directory changed before locking")
        identity.verify()
        yield
    finally:
        os.close(fd)


@dataclass(frozen=True)
class ManagedWorkspace:
    """Identity and approved base of a detached, dedicated linked checkout."""

    identity: WorktreeIdentity
    base_commit: str

    def verify(self) -> None:
        """Recheck the registered checkout, detached HEAD and approved commit."""
        self.identity.verify()
        root = self.identity.root.path
        if (
            self.identity.git_dir == self.identity.common_dir
            or _git(root, "rev-parse", "--symbolic-full-name", "HEAD")
            != b"HEAD\n"
            or _git(root, "rev-parse", "HEAD")
            != self.base_commit.encode() + b"\n"
        ):
            raise WorkspaceError(
                "Expected a detached linked worktree at the approved base"
            )
        _check_location(root, root, registered=True)


def _check_path(name: str) -> None:
    """Require an exact relative file path outside Git's reserved directories."""
    if (
        not isinstance(name, str)
        or "\x00" in name
        or any(
            part.lower() in {"", ".", "..", ".git"} for part in name.split("/")
        )
    ):
        raise WorkspaceError(f"Unsafe bootstrap path: {name!r}")


def _check_commit(commit: str) -> None:
    """Require a full Git object name so a moving ref cannot select the base."""
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit):
        raise WorkspaceError("Expected a full approved Git commit ID")


# Git records one executable bit for ordinary blobs. The object ID includes
# the Git blob header and uses the repository's SHA-1 or SHA-256 format.
_Tree = dict[str, tuple[str, str]]


def _base_tree(root: Path, commit: str) -> _Tree:
    """Read the base commit's raw paths, modes and object IDs without checkout."""
    _check_commit(commit)
    resolved = _git(root, "rev-parse", "--verify", f"{commit}^{{commit}}")
    if resolved != commit.encode() + b"\n":
        raise WorkspaceError("Approved base must identify a commit")
    tree = {}
    for record in _git(root, "ls-tree", "-rz", commit).split(b"\0")[:-1]:
        header, path = record.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = os.fsdecode(path)
        _check_path(name)
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise WorkspaceError(f"Unsupported base entry {mode}: {name!r}")
        tree[name] = (mode, oid)
    return tree


def _check_attributes(
    root: Path,
    tree: _Tree,
    *,
    cached: bool = False,
    git_dir: Path | None = None,
    index: Path | None = None,
) -> None:
    """Block paths subject to a filter or an unqualified checkout conversion."""
    repository = (
        [f"--git-dir={git_dir}", f"--work-tree={root}"] if git_dir else []
    )
    raw = _git(
        root,
        *repository,
        "check-attr",
        *(["--cached"] if cached else []),
        "-z",
        "--stdin",
        "--all",
        data=b"".join(os.fsencode(name) + b"\0" for name in tree),
        index=index,
    )
    fields = raw.split(b"\0")[:-1]
    for offset in range(0, len(fields), 3):
        path, attribute, value = fields[offset : offset + 3]
        if attribute in {b"filter", b"working-tree-encoding", b"eol"} or (
            attribute in {b"text", b"crlf", b"ident"} and value != b"unset"
        ):
            raise WorkspaceError(
                f"Unqualified Git attribute {os.fsdecode(attribute)} "
                f"on {os.fsdecode(path)!r}"
            )


def _blob_hash(size: int, oid_length: int):
    """Initialize a Git blob hash with the raw file size and object format."""
    digest = hashlib.new("sha1" if oid_length == 40 else "sha256")
    digest.update(f"blob {size}\0".encode("ascii"))
    return digest


def _directories(tree: _Tree) -> set[Path]:
    """Derive the implicit directories of Git's file manifest, including '.'."""
    return {parent for name in tree for parent in Path(name).parents} | {
        Path(".")
    }


def _file_metadata(metadata: os.stat_result) -> tuple[int, ...]:
    """Return stable file fields used to detect in-place replacement or drift."""
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_nlink,
        metadata.st_mode,
        metadata.st_size,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _verify_files(identity: DirectoryIdentity, tree: _Tree) -> None:
    """Compare all materialized files, including ignored paths, to the manifest.

    Read ordinary single-link files only, and check executable modes from the
    filesystem. Git status could hide ignored, filtered or assume-unchanged
    content. Unknown files are reported before reading any of their bytes.
    """
    root = identity.path
    seen = set()
    directories = _directories(tree)
    pending = [root]
    while pending:
        directory = pending.pop()
        for path in directory.iterdir():
            if path == root / ".git":
                continue
            metadata = path.lstat()
            if stat.S_ISDIR(metadata.st_mode):
                if path.relative_to(root) not in directories:
                    raise WorkspaceError(
                        f"Unexpected workspace directory: {path}"
                    )
                pending.append(path)
                continue
            name = path.relative_to(root).as_posix()
            if (
                name not in tree
                or not stat.S_ISREG(metadata.st_mode)
                or metadata.st_nlink != 1
            ):
                raise WorkspaceError(f"Unexpected workspace entry: {name!r}")
            mode, oid = tree[name]
            expected_mode = 0o755 if mode == "100755" else 0o644
            if stat.S_IFMT(metadata.st_mode) != stat.S_IFREG:
                raise WorkspaceError(
                    f"Workspace file type differs: {name!r}"
                )
            if stat.S_IMODE(metadata.st_mode) != expected_mode:
                raise WorkspaceError(
                    f"Workspace file mode differs: {name!r}"
                )
            digest = _blob_hash(metadata.st_size, len(oid))
            parent_fd, file_name = _open_parent(
                identity, name, create=False
            )
            try:
                descriptor = os.open(
                    file_name,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=parent_fd,
                )
            finally:
                os.close(parent_fd)
            with os.fdopen(descriptor, "rb") as stream:
                opened = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(opened.st_mode)
                    or opened.st_nlink != 1
                    or opened.st_ino != metadata.st_ino
                    or opened.st_dev != metadata.st_dev
                    or stat.S_IMODE(opened.st_mode)
                    != expected_mode
                    or opened.st_size != metadata.st_size
                    or opened.st_uid != metadata.st_uid
                    or opened.st_gid != metadata.st_gid
                ):
                    raise WorkspaceError(
                        f"Workspace file changed during verification: {name!r}"
                    )
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                finished = os.fstat(stream.fileno())
                if _file_metadata(finished) != _file_metadata(opened):
                    raise WorkspaceError(
                        f"Workspace file changed during verification: {name!r}"
                    )
            final = path.lstat()
            if _file_metadata(final) != _file_metadata(metadata):
                raise WorkspaceError(
                    f"Workspace file changed during verification: {name!r}"
                )
            if digest.hexdigest() != oid:
                raise WorkspaceError(f"Workspace file differs: {name!r}")
            seen.add(name)
    if missing := tree.keys() - seen:
        raise WorkspaceError(f"Missing workspace files: {sorted(missing)!r}")


def _verify_index(root: Path, base_tree: _Tree) -> None:
    """Require ordinary stage-zero base entries, including their index flags."""
    expected = {
        f"H {mode} {oid} 0\t".encode() + os.fsencode(name)
        for name, (mode, oid) in base_tree.items()
    }
    records = _git(root, "ls-files", "--stage", "-v", "-z").split(b"\0")[:-1]
    if set(records) != expected:
        raise WorkspaceError("Workspace index differs from the approved base")


def _check_location(repository: Path, path: Path, *, registered: bool) -> None:
    """Require an isolated path, registered exactly once when reopening it."""
    _check_mounts(path, isolated=True)
    if (
        path != path.resolve()
        or ".git" in path.parts
        or any(
            (p / ".git").is_file() or (p / ".git/HEAD").is_file()
            for p in path.parents
        )
    ):
        raise WorkspaceError("Destination aliases or lies inside a checkout")
    fields = _git(repository, "worktree", "list", "--porcelain", "-z")
    matches = 0
    for field in fields.split(b"\0"):
        if field.startswith(b"worktree "):
            named = Path(os.fsdecode(field.removeprefix(b"worktree ")))
            if named == path:
                matches += 1
                continue
            other = named.resolve()
            if path.is_relative_to(other) or other.is_relative_to(path):
                raise WorkspaceError(
                    "Destination overlaps a registered worktree"
                )
    if matches != int(registered):
        raise WorkspaceError("Unexpected worktree registration at destination")


def create_worktree(
    primary: WorktreeIdentity, destination: Path, base_commit: str
) -> ManagedWorkspace:
    """Create a detached worktree at the caller's approved, unused destination.

    The parent must exist outside all checkouts. Only the base tree is used,
    regardless of the primary's branch, index or working files. Creation
    reserves a fresh directory. On failure, inspect any partial destination
    before authorizing another attempt.
    """
    with _locked(primary):
        if primary.git_dir != primary.common_dir:
            raise WorkspaceError("Expected the primary checkout as the source")
        root = primary.root.path
        DirectoryIdentity.inspect(destination.parent)
        _check_location(root, destination, registered=False)
        tree = _base_tree(root, base_commit)
        destination.mkdir(mode=0o700)
        # Register without checkout. Reading raw objects below keeps hooks
        # and repository-defined checkout drivers out of the write path.
        _git(
            root,
            "worktree",
            "add",
            "--detach",
            "--no-checkout",
            "--",
            os.fspath(destination),
            base_commit,
        )
        identity = WorktreeIdentity.inspect(destination)
        if identity.common_dir != primary.common_dir:
            raise WorkspaceError(
                "Created worktree belongs to a different repository"
            )
        workspace = ManagedWorkspace(identity, base_commit)
        workspace.verify()
        _git(destination, "read-tree", base_commit)
        _check_attributes(destination, tree, cached=True)
        for name, (mode, oid) in tree.items():
            content = _git(destination, "cat-file", "blob", oid)
            _write_file(identity.root, name, content, mode == "100755")
        _verify_index(destination, tree)
        _verify_files(identity.root, tree)
        _sync_directories(identity.root, _directories(tree))
        return workspace


@dataclass(frozen=True)
class BootstrapFile:
    """The exact working-file bytes and executable bit supplied by the caller."""

    content: bytes
    executable: bool = False


def _json_bytes(value: object) -> bytes:
    """Use a deterministic JSON representation for private evidence artifacts."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), default=os.fspath
    ).encode()


def seal_bootstrap_delta(
    store: ArtifactStore,
    base_commit: str,
    source: str,
    changes: Mapping[str, BootstrapFile | None],
) -> str:
    """Seal selected pre-existing content and return its manifest digest.

    The trusted packager supplies a source evidence reference and chosen file
    bytes. A None entry means deletion relative to the base commit. This
    operation never scans the primary or grants permission to import.
    """
    _check_commit(base_commit)
    if not source.strip() or not changes:
        raise WorkspaceError(
            "A bootstrap delta needs provenance and selected paths"
        )
    entries = {}
    for path, change in changes.items():
        _check_path(path)
        entries[path] = (
            None
            if change is None
            else {
                "digest": store.publish(change.content),
                "mode": "100755" if change.executable else "100644",
            }
        )
    return store.publish(
        _json_bytes(
            {
                "format": "peach-bootstrap-1",
                "base": base_commit,
                "source": source,
                "files": entries,
            }
        )
    )


def seal_bootstrap_approval(
    store: ArtifactStore,
    decision_id: str,
    workspace: ManagedWorkspace,
    delta_digest: str,
    paths: tuple[str, ...],
) -> str:
    """Seal an owner-decision reference against one exact bootstrap scope.

    The trusted owner-decision caller supplies the durable decision identifier.
    The private record binds it to the managed identity, approved base and
    exact delta manifest. The caller still must ensure that the external owner
    decision itself is authentic; this seal prevents arbitrary delta possession
    from becoming permission.
    """
    if not isinstance(workspace, ManagedWorkspace):
        raise WorkspaceError("Expected a managed workspace")
    if not decision_id.strip():
        raise WorkspaceError("An owner decision needs an identifier")
    if not isinstance(paths, tuple) or not paths:
        raise WorkspaceError("An owner decision needs exact bootstrap paths")
    for path in paths:
        _check_path(path)
    if len(set(paths)) != len(paths):
        raise WorkspaceError("Owner decision paths must be unique")
    store.verify(delta_digest)
    return store.publish(
        _json_bytes(
            {
                "format": "peach-bootstrap-approval-1",
                "decision": decision_id,
                "base": workspace.base_commit,
                "workspace": asdict(workspace.identity),
                "delta": delta_digest,
                "paths": paths,
            }
        )
    )


@dataclass(frozen=True)
class BootstrapApproval:
    """An explicit, sealed decision supplied by the trusted owner-decision caller.

    Bind the decision reference and private seal to the exact target, base,
    sealed digest and file names. Possession of a delta by itself grants no
    write permission.
    """

    decision_id: str
    decision_digest: str
    workspace: ManagedWorkspace
    delta_digest: str
    paths: tuple[str, ...]


def _open_parent(
    identity: DirectoryIdentity, name: str, *, create: bool
) -> tuple[int, str]:
    """Open a file's parent without following any path symlink.

    Each component is opened relative to a verified directory descriptor.
    The caller owns the returned descriptor and must close it.
    """
    _check_path(name)
    root_fd = os.open(
        identity.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    )
    metadata = os.fstat(root_fd)
    if (metadata.st_dev, metadata.st_ino) != (identity.device, identity.inode):
        os.close(root_fd)
        raise WorkspaceError("Workspace root changed while opening a file")
    parts = name.split("/")
    current_fd = root_fd
    try:
        for part in parts[:-1]:
            if create:
                try:
                    os.mkdir(part, mode=0o755, dir_fd=current_fd)
                except FileExistsError:
                    pass
            next_fd = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=current_fd,
            )
            if current_fd != root_fd:
                os.close(current_fd)
            current_fd = next_fd
    except BaseException:
        if current_fd != root_fd:
            os.close(current_fd)
        os.close(root_fd)
        raise
    if current_fd != root_fd:
        os.close(root_fd)
    return current_fd, parts[-1]


def _write_file(
    identity: DirectoryIdentity,
    name: str,
    content: bytes,
    executable: bool,
) -> None:
    """Atomically write a regular file below a verified root directory.

    Parent components use directory-relative opens with no symlink following.
    A failed write leaves its private staging file for later reconciliation.
    """
    parent_fd, file_name = _open_parent(identity, name, create=True)
    staged_name = f".peach-writing-{secrets.token_hex(16)}"
    try:
        descriptor = os.open(
            staged_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=parent_fd,
        )
        with os.fdopen(descriptor, "wb") as staged:
            staged.write(content)
            staged.flush()
            os.fchmod(staged.fileno(), 0o755 if executable else 0o644)
            os.fsync(staged.fileno())
        os.replace(
            staged_name,
            file_name,
            src_dir_fd=parent_fd,
            dst_dir_fd=parent_fd,
        )
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def _remove_file(identity: DirectoryIdentity, name: str) -> None:
    """Remove one approved file by name under a symlink-free parent handle."""
    parent_fd, file_name = _open_parent(identity, name, create=False)
    try:
        os.unlink(file_name, dir_fd=parent_fd)
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def _remove_directory(identity: DirectoryIdentity, name: str) -> None:
    """Remove one now-empty directory without resolving a mutable path alias."""
    parent_fd, directory_name = _open_parent(identity, name, create=False)
    try:
        os.rmdir(directory_name, dir_fd=parent_fd)
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def _sync_directories(
    identity: DirectoryIdentity, directories: set[Path]
) -> None:
    """Sync the managed root and each manifest directory through safe handles."""
    for directory in sorted(directories, key=lambda item: len(item.parts)):
        name = directory.as_posix()
        if name == ".":
            descriptor = os.open(
                identity.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
        else:
            parent_fd, leaf = _open_parent(identity, name, create=False)
            try:
                descriptor = os.open(
                    leaf,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                    dir_fd=parent_fd,
                )
            finally:
                os.close(parent_fd)
        try:
            metadata = os.fstat(descriptor)
            if directory == Path(".") and (
                metadata.st_dev,
                metadata.st_ino,
            ) != (identity.device, identity.inode):
                raise WorkspaceError("Workspace root changed during sync")
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _verify_bootstrap_approval(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    approval: BootstrapApproval,
) -> None:
    """Verify that a private decision seal exactly binds this import request."""
    if (
        not isinstance(approval, BootstrapApproval)
        or not approval.decision_id.strip()
        or not approval.decision_digest.strip()
        or approval.workspace != workspace
    ):
        raise WorkspaceError("Missing or mismatched bootstrap approval")
    raw = store.read(approval.decision_digest)
    try:
        decision = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise WorkspaceError("Invalid sealed bootstrap approval") from error
    if (
        not isinstance(decision, dict)
        or _json_bytes(decision) != raw
        or decision.keys()
        != {
            "format",
            "decision",
            "base",
            "workspace",
            "delta",
            "paths",
        }
        or decision["format"] != "peach-bootstrap-approval-1"
        or decision["decision"] != approval.decision_id
        or decision["base"] != workspace.base_commit
        or decision["delta"] != approval.delta_digest
        or not isinstance(decision["workspace"], dict)
        or _json_bytes(decision["workspace"])
        != _json_bytes(asdict(workspace.identity))
        or not isinstance(decision["paths"], list)
        or tuple(decision["paths"]) != approval.paths
        or not approval.paths
        or len(set(approval.paths)) != len(approval.paths)
    ):
        raise WorkspaceError("Invalid or mismatched sealed bootstrap approval")
    for path in approval.paths:
        _check_path(path)


def _prepare_delta(
    store: ArtifactStore, approval: BootstrapApproval, tree: _Tree
) -> tuple[str, _Tree, dict[str, bytes | None]]:
    """Validate the complete approved manifest and resolve every sealed file.

    Return the source reference, expected result and imported bytes. Derive
    the result from the approved base and independently verified content, so
    an omitted path or failed write can be detected after materialization.
    """
    base = approval.workspace.base_commit
    raw = store.read(approval.delta_digest)
    try:
        delta = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise WorkspaceError("Invalid sealed bootstrap manifest") from error
    if (
        not isinstance(delta, dict)
        or _json_bytes(delta) != raw
        or delta.keys() != {"format", "base", "source", "files"}
        or delta["format"] != "peach-bootstrap-1"
        or delta["base"] != base
        or not isinstance(delta["source"], str)
        or not delta["source"].strip()
    ):
        raise WorkspaceError("Invalid bootstrap manifest or base")
    files = delta["files"]
    if (
        not isinstance(files, dict)
        or not files
        or sorted(files) != sorted(approval.paths)
    ):
        raise WorkspaceError("Bootstrap paths differ from the approved scope")

    result = tree.copy()
    contents: dict[str, bytes | None] = {}
    for name, entry in files.items():
        _check_path(name)
        if entry is None:
            if name not in tree:
                raise WorkspaceError(
                    f"Deletion absent from the base: {name!r}"
                )
            del result[name]
            contents[name] = None
            continue
        if (
            not isinstance(entry, dict)
            or entry.keys() != {"mode", "digest"}
            or entry["mode"] not in ("100644", "100755")
            or not isinstance(entry["digest"], str)
        ):
            raise WorkspaceError(f"Invalid bootstrap file entry: {name!r}")
        content = store.read(entry["digest"])
        digest = _blob_hash(len(content), len(base))
        digest.update(content)
        result[name] = (entry["mode"], digest.hexdigest())
        contents[name] = content

    for directory in _directories(result):
        if directory.as_posix() in result:
            raise WorkspaceError(f"Overlapping bootstrap paths: {directory}")
    return delta["source"], result, contents


def _publish_import_receipt(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    approval: BootstrapApproval,
    source: str,
    manifest: _Tree,
) -> str:
    """Seal the verified import, its owner decision and destination identity."""
    return store.publish(
        _json_bytes(
            {
                "decision": approval.decision_id,
                "decision_seal": approval.decision_digest,
                "delta": approval.delta_digest,
                "base": workspace.base_commit,
                "source": source,
                "manifest": manifest,
                "workspace": asdict(workspace.identity),
            }
        )
    )


def _check_result_attributes(
    workspace: ManagedWorkspace,
    result: _Tree,
    contents: dict[str, bytes | None],
) -> None:
    """Check the proposed checkout rules before changing the workspace.

    When an attributes file itself changes, let Git evaluate the resulting
    rules in private scratch. The empty scratch index prevents fallback to
    deleted base attributes. Repository-level attributes still apply.
    """
    root = workspace.identity.root.path
    if not any(Path(name).name == ".gitattributes" for name in contents):
        _check_attributes(root, result)
        return
    with tempfile.TemporaryDirectory() as scratch:
        preview = Path(scratch) / "tree"
        preview.mkdir()
        for name in result:
            if Path(name).name == ".gitattributes":
                content = contents.get(name)
                if content is None:
                    content = (root / name).read_bytes()
                path = preview / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        _check_attributes(
            preview,
            result,
            git_dir=workspace.identity.git_dir.path,
            index=Path(scratch) / "index",
        )


def apply_bootstrap_delta(
    workspace: ManagedWorkspace,
    store: ArtifactStore,
    approval: BootstrapApproval,
) -> str:
    """Apply the authorized delta to a verified base and seal its provenance.

    Return the private receipt digest after rechecking the resulting file
    manifest. Validate the entire scope and all content before the first
    write. The target index stays at the base. A changed index, partial
    import or unrelated file blocks a retry and preserves the evidence.
    """
    _verify_bootstrap_approval(store, workspace, approval)
    with _locked(workspace.identity):
        workspace.verify()
        root = workspace.identity.root.path
        base = workspace.base_commit
        tree = _base_tree(root, base)
        source, result, contents = _prepare_delta(store, approval, tree)
        _verify_index(root, tree)
        try:
            _verify_files(workspace.identity.root, tree)
        except WorkspaceError:
            # A crash after the last file rename but before publishing the
            # receipt is recoverable only when every approved output matches.
            _verify_index(root, tree)
            _check_result_attributes(workspace, result, contents)
            try:
                _verify_files(workspace.identity.root, result)
            except WorkspaceError as result_error:
                raise result_error
            return _publish_import_receipt(
                store, workspace, approval, source, result
            )
        _check_result_attributes(workspace, result, contents)

        # Remove approved deletions and their now-empty directories first.
        # This also permits an explicitly scoped file-to-directory change.
        for name, content in contents.items():
            if content is None:
                _remove_file(workspace.identity.root, name)
        obsolete = _directories(tree) - _directories(result)
        for directory in sorted(
            obsolete, key=lambda p: len(p.parts), reverse=True
        ):
            _remove_directory(workspace.identity.root, directory.as_posix())
        for name, content in contents.items():
            if content is not None:
                _write_file(
                    workspace.identity.root,
                    name,
                    content,
                    result[name][0] == "100755",
                )

        workspace.verify()
        _verify_index(root, tree)
        _verify_files(workspace.identity.root, result)
        _sync_directories(workspace.identity.root, _directories(result))
        # The delta records the pre-existing source content. This separate
        # receipt records what was verified at the destination. Both can be
        # referenced by a StateStore transition without copying project data.
        return _publish_import_receipt(
            store, workspace, approval, source, result
        )
