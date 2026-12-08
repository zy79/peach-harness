"""Seal exact managed-worktree bytes for authorized review and test views.

Candidate seals bind the approved base, Git index and managed-worktree
identity to an exact caller-authorized path scope and ordered file manifest.
The file contents and seal document are stored in the private
content-addressed artifact store. Materialized views are newly created
directories populated only from those stored bytes.

This module expects a trusted caller to select the authorized uses when
sealing. It does not itself launch reviewers or tests, or provide their
operating-system permission boundary. It uses the common Git-directory lock
to coordinate with PEACH workspace writers; callers must establish a quiet
checkpoint for writers that do not use that lock. The caller must protect the
destination parent and the view until the consumer has finished. A pathname
cannot retain an inode identity against a writer after the final check.
Candidate Git commands disable global and external attribute sources through
the isolated Git invocation in the workspace module.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

from .artifacts import ArtifactStore
from .workspace import (
    ManagedWorkspace,
    WorktreeIdentity,
    WorkspaceError,
    _check_attributes,
    _check_mounts,
    _git,
    _locked,
)


CandidateUse = Literal["review", "test"]
_ALLOWED_USES = frozenset({"review", "test"})
_SEAL_FORMAT = "peach-candidate-seal-1"
_QUARANTINE_FORMAT = "peach-candidate-quarantine-1"
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_BASE_COMMIT_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_CHUNK_SIZE = 1024 * 1024


class CandidateError(ValueError):
    """Candidate scope, seal, or materialization could not be verified."""


class CandidateBlockedFileError(CandidateError):
    """The workspace contains a file type or mode the seal cannot represent."""


class CandidateAuthorizationError(CandidateError):
    """The seal does not authorize the requested review or test use."""


class CandidateWorkspaceMismatchError(CandidateError):
    """The caller supplied a different managed workspace from the seal."""


class CandidateQuarantinedError(CandidateError):
    """The candidate was quarantined after its source manifest changed."""


class CandidateMaterializationError(CandidateError):
    """A complete, verified candidate view could not be produced."""


@dataclass(frozen=True)
class CandidateFile:
    """One ordinary file entry in a sealed candidate manifest.

    ``digest`` identifies the exact bytes in ``ArtifactStore``. ``executable``
    preserves the source file's supported executable mode for materialized
    views; other permission bits are intentionally not part of this contract.
    """

    path: str
    digest: str
    size: int
    executable: bool


@dataclass(frozen=True)
class CandidateSeal:
    """Public summary of a seal, including its exact workspace identity.

    ``workspace_identity_digest`` is derived from the canonical root, Git
    directory and common-directory paths and inode identities persisted in the
    seal. Evaluation records retain the same digest for historical replay.
    """

    digest: str
    base_commit: str
    index_digest: str
    included_paths: tuple[str, ...]
    authorized_uses: tuple[CandidateUse, ...]
    files: tuple[CandidateFile, ...]
    workspace_identity_digest: str


@dataclass(frozen=True)
class MaterializedCandidate:
    """A fully populated view made from one seal for one authorized use."""

    path: Path
    candidate_digest: str
    use: CandidateUse


@dataclass(frozen=True)
class _CapturedFile:
    """Bytes and supported mode captured from one stable ordinary file."""

    content: bytes
    executable: bool
    metadata: tuple[int, ...]

    @property
    def digest(self) -> str:
        """Return the SHA-256 of the exact captured file bytes."""
        return hashlib.sha256(self.content).hexdigest()


_SourceObservation = tuple[
    dict[str, object],
    tuple[tuple[int, ...], ...],
    _CapturedFile,
    _CapturedFile,
    tuple[str, tuple[int, ...]],
    dict[str, _CapturedFile],
    dict[str, object],
]


def _stable_metadata(metadata: os.stat_result) -> tuple[int, ...]:
    """Return fields that reveal replacement or in-place file mutation."""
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


def _path_text(parent: str, name: str) -> str:
    """Validate and join one filesystem name as a portable manifest path."""
    if name in {"", ".", "..", ".git"}:
        raise CandidateBlockedFileError(
            f"Workspace contains a reserved candidate path: {name!r}"
        )
    path = f"{parent}/{name}" if parent else name
    if "\\" in path or "\x00" in path:
        raise CandidateBlockedFileError(
            f"Workspace path is not portable: {path!r}"
        )
    try:
        path.encode("utf-8")
    except UnicodeEncodeError as error:
        raise CandidateBlockedFileError(
            "Workspace path is not valid UTF-8"
        ) from error
    return path


def _read_file(directory_fd: int, name: str, path: str) -> _CapturedFile:
    """Read a stable, single-link regular file without following links."""
    before = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise CandidateBlockedFileError(
            f"Unsupported workspace file type at {path!r}"
        )
    if before.st_nlink != 1:
        raise CandidateBlockedFileError(
            f"Hard-linked workspace files are unsupported: {path!r}"
        )
    permissions = stat.S_IMODE(before.st_mode)
    if permissions & (stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX):
        raise CandidateBlockedFileError(
            f"Unsupported special permission bits at {path!r}"
        )

    descriptor = os.open(name, _READ_FLAGS, dir_fd=directory_fd)
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
            or _stable_metadata(opened) != _stable_metadata(before)
        ):
            raise CandidateError(
                f"Workspace file changed while opening: {path!r}"
            )
        chunks = []
        while chunk := os.read(descriptor, _CHUNK_SIZE):
            chunks.append(chunk)
        finished = os.fstat(descriptor)
        current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if (
            _stable_metadata(finished) != _stable_metadata(opened)
            or _stable_metadata(current) != _stable_metadata(before)
        ):
            raise CandidateError(
                f"Workspace file changed while reading: {path!r}"
            )
        return _CapturedFile(
            b"".join(chunks),
            bool(permissions & 0o111),
            _stable_metadata(finished),
        )
    finally:
        os.close(descriptor)


def _scan_directory(
    directory_fd: int,
    relative_directory: str,
    files: dict[str, _CapturedFile],
    included_paths: frozenset[str],
    scope_prefixes: frozenset[str],
    *,
    strict: bool = False,
) -> None:
    """Walk by directory descriptors and reject links and special files."""
    before = os.fstat(directory_fd)
    if not stat.S_ISDIR(before.st_mode):
        raise CandidateError("Workspace directory changed during capture")

    with os.scandir(directory_fd) as entries:
        for entry in entries:
            name = entry.name
            # The root .git marker is managed-worktree control metadata. It is
            # omitted from both review and test views; nested Git metadata is
            # not a supported candidate input.
            if not relative_directory and name == ".git":
                if strict:
                    raise CandidateMaterializationError(
                        "Unexpected Git metadata in materialized view"
                    )
                continue
            if relative_directory and name == ".git":
                raise CandidateBlockedFileError(
                    "Nested Git metadata is unsupported"
                )
            path = (
                f"{relative_directory}/{name}"
                if relative_directory
                else name
            )
            if path not in scope_prefixes:
                # Unselected entries are intentionally not opened or read.
                if strict:
                    raise CandidateMaterializationError(
                        f"Unexpected entry in materialized view: {path!r}"
                    )
                continue
            path = _path_text(relative_directory, name)
            metadata = entry.stat(follow_symlinks=False)
            if path in included_paths:
                if not stat.S_ISREG(metadata.st_mode):
                    raise CandidateBlockedFileError(
                        "Authorized candidate input is not a regular file: "
                        f"{path!r}"
                    )
                files[path] = _read_file(directory_fd, name, path)
            elif stat.S_ISDIR(metadata.st_mode):
                child_fd = os.open(name, _DIRECTORY_FLAGS, dir_fd=directory_fd)
                try:
                    opened = os.fstat(child_fd)
                    if _stable_metadata(opened) != _stable_metadata(metadata):
                        raise CandidateError(
                            "Workspace directory changed while opening: "
                            f"{path!r}"
                        )
                    _scan_directory(
                        child_fd,
                        path,
                        files,
                        included_paths,
                        scope_prefixes,
                        strict=strict,
                    )
                    finished = os.fstat(child_fd)
                    current = os.stat(
                        name, dir_fd=directory_fd, follow_symlinks=False
                    )
                    if (
                        _stable_metadata(finished) != _stable_metadata(opened)
                        or _stable_metadata(current)
                        != _stable_metadata(metadata)
                    ):
                        raise CandidateError(
                            "Workspace directory changed while reading: "
                            f"{path!r}"
                        )
                finally:
                    os.close(child_fd)
            else:
                raise CandidateBlockedFileError(
                    "Authorized path is blocked by a non-directory: "
                    f"{path!r}"
                )

    if _stable_metadata(os.fstat(directory_fd)) != _stable_metadata(before):
        raise CandidateError(
            "Workspace directory changed during capture: "
            f"{relative_directory or '.'}"
        )


def _scope_prefixes(included_paths: tuple[str, ...]) -> frozenset[str]:
    """Return every path prefix needed to capture an exact input scope."""
    prefixes = set()
    for path in included_paths:
        parts = path.split("/")
        prefixes.update(
            "/".join(parts[:index]) for index in range(1, len(parts) + 1)
        )
    return frozenset(prefixes)


def _scan_workspace(
    workspace: ManagedWorkspace,
    included_paths: tuple[str, ...],
) -> dict[str, _CapturedFile]:
    """Capture only the caller-authorized paths under a managed worktree."""
    root = workspace.identity.root
    descriptor = os.open(root.path, _DIRECTORY_FLAGS)
    try:
        opened = os.fstat(descriptor)
        if (opened.st_dev, opened.st_ino) != (root.device, root.inode):
            raise CandidateError("Managed workspace root identity changed")
        files: dict[str, _CapturedFile] = {}
        selected = frozenset(included_paths)
        _scan_directory(
            descriptor,
            "",
            files,
            selected,
            _scope_prefixes(included_paths),
        )
        finished = os.fstat(descriptor)
        if _stable_metadata(finished) != _stable_metadata(opened):
            raise CandidateError(
                "Managed workspace root changed during capture"
            )
        return files
    finally:
        os.close(descriptor)


def _index_snapshot(
    workspace: ManagedWorkspace,
) -> tuple[str, tuple[int, ...]]:
    """Hash and identify the stable managed-worktree index without links."""
    identity = workspace.identity.git_dir
    directory_fd = os.open(identity.path, _DIRECTORY_FLAGS)
    try:
        directory_metadata = os.fstat(directory_fd)
        if (directory_metadata.st_dev, directory_metadata.st_ino) != (
            identity.device,
            identity.inode,
        ):
            raise CandidateError("Managed Git directory identity changed")
        descriptor = os.open("index", _READ_FLAGS, dir_fd=directory_fd)
        try:
            opened = os.fstat(descriptor)
            if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
                raise CandidateError("Managed Git index is not a regular file")
            chunks = []
            while chunk := os.read(descriptor, _CHUNK_SIZE):
                chunks.append(chunk)
            finished = os.fstat(descriptor)
            current = os.stat(
                "index", dir_fd=directory_fd, follow_symlinks=False
            )
            if (
                _stable_metadata(finished) != _stable_metadata(opened)
                or _stable_metadata(current) != _stable_metadata(opened)
            ):
                raise CandidateError("Managed Git index changed while reading")
            return (
                hashlib.sha256(b"".join(chunks)).hexdigest(),
                _stable_metadata(finished),
            )
        finally:
            os.close(descriptor)
    finally:
        os.close(directory_fd)


def _source_observation(
    workspace: ManagedWorkspace,
    included_paths: tuple[str, ...],
) -> _SourceObservation:
    """Observe workspace identity, index and manifest as one stable phase.

    The identity is checked before and after reading the index and selected
    files. Captured file and index metadata is retained so a change restored
    to the same bytes during publication is still visible through ctime.
    """
    try:
        workspace.verify()
        identity_before = WorktreeIdentity.inspect(
            workspace.identity.root.path
        )
        if identity_before != workspace.identity:
            raise CandidateError("Managed workspace identity changed")
        head_before, marker_before, workspace_before = _workspace_metadata(
            workspace
        )
        policy_before = _policy_snapshot(workspace, included_paths)
        index = _index_snapshot(workspace)
        _check_candidate_scope(workspace, included_paths)
        policy_after = _policy_snapshot(workspace, included_paths)
        manifest = _scan_workspace(workspace, included_paths)
        _check_candidate_scope(workspace, included_paths)
        head_after, marker_after, workspace_after = _workspace_metadata(
            workspace
        )
        workspace.verify()
        identity_after = WorktreeIdentity.inspect(
            workspace.identity.root.path
        )
    except WorkspaceError as error:
        raise CandidateError(
            "Managed workspace changed during source observation"
        ) from error
    if (
        identity_after != identity_before
        or workspace_after != workspace_before
        or head_after != head_before
        or marker_after != marker_before
        or policy_after != policy_before
    ):
        raise CandidateError("Managed workspace changed during observation")
    return (
        _workspace_document(workspace),
        workspace_after,
        head_after,
        marker_after,
        index,
        manifest,
        policy_after,
    )


def _workspace_metadata(
    workspace: ManagedWorkspace,
) -> tuple[_CapturedFile, _CapturedFile, tuple[tuple[int, ...], ...]]:
    """Capture HEAD, the linked-worktree marker and directory metadata."""
    directories = (
        workspace.identity.root,
        workspace.identity.git_dir,
        workspace.identity.common_dir,
    )
    metadata = []
    for identity in directories:
        descriptor = os.open(identity.path, _DIRECTORY_FLAGS)
        try:
            observed = os.fstat(descriptor)
            if (observed.st_dev, observed.st_ino) != (
                identity.device,
                identity.inode,
            ):
                raise CandidateError("Managed workspace identity changed")
            metadata.append(_stable_metadata(observed))
        finally:
            os.close(descriptor)

    git_descriptor = os.open(
        workspace.identity.git_dir.path, _DIRECTORY_FLAGS
    )
    try:
        head = _read_file(git_descriptor, "HEAD", "Git HEAD")
    finally:
        os.close(git_descriptor)
    root_descriptor = os.open(workspace.identity.root.path, _DIRECTORY_FLAGS)
    try:
        marker = _read_file(root_descriptor, ".git", "worktree .git marker")
    finally:
        os.close(root_descriptor)
    return head, marker, tuple(metadata)


def _policy_snapshot(
    workspace: ManagedWorkspace, included_paths: tuple[str, ...]
) -> dict[str, object]:
    """Capture applicable Git policy files and their directory identities.

    Missing files and directories are recorded along with their nearest
    existing parent, so creation and removal also change the observation.
    File metadata catches in-place changes even if bytes are restored.
    """
    root = workspace.identity.root.path
    paths = {root / ".gitattributes", root / ".gitmodules"}
    for name in included_paths:
        parent = Path(name).parent
        while parent != Path("."):
            paths.add(root / parent / ".gitattributes")
            parent = parent.parent
    for identity in (
        workspace.identity.git_dir, workspace.identity.common_dir
    ):
        paths.update({
            identity.path / "info" / "attributes",
            identity.path / "config",
            identity.path / "config.worktree",
        })

    observations: dict[str, object] = {}
    for path in sorted(paths):
        # Start at an admitted root and open each component without following
        # symlinks. Keep directory metadata for missing-policy detection.
        roots = (workspace.identity.git_dir.path,
                 workspace.identity.common_dir.path, root)
        anchor = max(
            (base for base in roots if path.is_relative_to(base)),
            key=lambda base: len(base.parts),
        )
        parts = path.relative_to(anchor).parts
        fd = os.open(anchor, _DIRECTORY_FLAGS)
        directories = []
        try:
            for part in parts[:-1]:
                directories.append(_stable_metadata(os.fstat(fd)))
                try:
                    child = os.open(part, _DIRECTORY_FLAGS, dir_fd=fd)
                except FileNotFoundError:
                    observations[os.fspath(path)] = (tuple(directories), None)
                    break
                os.close(fd)
                fd = child
            else:
                directories.append(_stable_metadata(os.fstat(fd)))
                try:
                    captured = _read_file(fd, parts[-1], os.fspath(path))
                except FileNotFoundError:
                    captured = None
                observations[os.fspath(path)] = (tuple(directories), captured)
        finally:
            os.close(fd)
    return observations


def _check_candidate_scope(
    workspace: ManagedWorkspace, included_paths: tuple[str, ...]
) -> None:
    """Reject Git conversions and gitlinks affecting selected file paths.

    The workspace Git helper explicitly disables system, global, and external
    attributes. Repository and worktree policy remains active and is captured
    in the paired policy snapshots.
    """
    root = workspace.identity.root.path
    _check_attributes(root, {path: ("100644", "") for path in included_paths})
    index = _git(root, "ls-files", "--stage", "-z")
    base = _git(root, "ls-tree", "-r", "-z", workspace.base_commit)
    for record in index.split(b"\0") + base.split(b"\0"):
        if not record.startswith(b"160000 "):
            continue
        try:
            path = os.fsdecode(record.split(b"\t", 1)[1])
        except IndexError as error:
            raise CandidateError(
                "Malformed Git entry for candidate scope"
            ) from error
        if any(
            name == path or name.startswith(path + "/")
            for name in included_paths
        ):
            raise CandidateBlockedFileError(
                f"Gitlink is unsupported in candidate scope: {path!r}"
            )


def _workspace_document(workspace: ManagedWorkspace) -> dict[str, object]:
    """Serialize the managed root and Git-directory identities."""
    identity = workspace.identity
    return {
        "root": {
            "path": os.fspath(identity.root.path),
            "device": identity.root.device,
            "inode": identity.root.inode,
        },
        "git_dir": {
            "path": os.fspath(identity.git_dir.path),
            "device": identity.git_dir.device,
            "inode": identity.git_dir.inode,
        },
        "common_dir": {
            "path": os.fspath(identity.common_dir.path),
            "device": identity.common_dir.device,
            "inode": identity.common_dir.inode,
        },
    }


def workspace_identity_digest(workspace: ManagedWorkspace) -> str:
    """Return the SHA-256 of a canonical managed-workspace identity record.

    Args:
        workspace: The admitted managed linked worktree.

    Returns:
        A lowercase SHA-256 digest of its root and Git-directory identities.

    Raises:
        TypeError: If ``workspace`` is not a managed workspace.
    """
    if not isinstance(workspace, ManagedWorkspace):
        raise TypeError("Expected a ManagedWorkspace")
    return hashlib.sha256(_json_bytes(_workspace_document(workspace))).hexdigest()


def _json_bytes(value: object) -> bytes:
    """Encode a deterministic UTF-8 JSON artifact."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _validate_path(path: object) -> str:
    """Validate a stored path before it reaches a filesystem operation."""
    if (
        not isinstance(path, str)
        or not path
        or path.startswith("/")
        or "\x00" in path
    ):
        raise CandidateError("Invalid path in candidate manifest")
    parts = path.split("/")
    if any(part in {"", ".", "..", ".git"} for part in parts):
        raise CandidateError(f"Unsafe path in candidate manifest: {path!r}")
    if "\\" in path:
        raise CandidateError(
            f"Non-portable path in candidate manifest: {path!r}"
        )
    try:
        path.encode("utf-8")
    except UnicodeEncodeError as error:
        raise CandidateError(
            "Invalid UTF-8 path in candidate manifest"
        ) from error
    return path


def _parse_seal(
    store: ArtifactStore, digest: str
) -> tuple[CandidateSeal, dict[str, object]]:
    """Load and validate the immutable seal and all referenced file blobs."""
    if not isinstance(digest, str) or not _DIGEST_RE.fullmatch(digest):
        raise CandidateError("Expected a lowercase SHA-256 candidate digest")
    try:
        encoded = store.read(digest)
    except FileNotFoundError as error:
        raise CandidateError(f"Candidate seal is missing: {digest}") from error
    try:
        document = json.loads(encoded)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise CandidateError("Candidate seal is not valid JSON") from error
    if (
        not isinstance(document, dict)
        or document.get("format") != _SEAL_FORMAT
        or not isinstance(document.get("workspace"), dict)
        or not isinstance(document.get("base_commit"), str)
        or not _BASE_COMMIT_RE.fullmatch(document["base_commit"])
        or not isinstance(document.get("index_digest"), str)
        or not _DIGEST_RE.fullmatch(document["index_digest"])
        or not isinstance(document.get("authorized_uses"), list)
        or not isinstance(document.get("included_paths"), list)
        or not isinstance(document.get("manifest"), list)
    ):
        raise CandidateError("Candidate seal has an invalid structure")
    if _json_bytes(document) != encoded:
        raise CandidateError("Candidate seal is not canonically encoded")

    uses = document["authorized_uses"]
    if (
        not uses
        or any(
            not isinstance(use, str) or use not in _ALLOWED_USES
            for use in uses
        )
        or uses != sorted(set(uses))
    ):
        raise CandidateError("Candidate seal has invalid authorized uses")

    included_paths = document["included_paths"]
    if (
        not included_paths
        or any(not isinstance(path, str) for path in included_paths)
        or included_paths != sorted(set(included_paths))
    ):
        raise CandidateError("Candidate seal has an invalid input scope")
    included_set = set()
    prior_scope_path = None
    for path in included_paths:
        _validate_path(path)
        if prior_scope_path is not None and path.startswith(
            prior_scope_path + "/"
        ):
            raise CandidateError("Candidate scope paths cannot overlap")
        included_set.add(path)
        prior_scope_path = path

    parsed_files = []
    prior_path = None
    for entry in document["manifest"]:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"path", "digest", "size", "mode"}
        ):
            raise CandidateError(
                "Candidate seal has an invalid manifest entry"
            )
        path = _validate_path(entry["path"])
        file_digest = entry["digest"]
        size = entry["size"]
        mode = entry["mode"]
        if (
            (prior_path is not None and path <= prior_path)
            or not isinstance(file_digest, str)
            or not _DIGEST_RE.fullmatch(file_digest)
            or not isinstance(size, int)
            or isinstance(size, bool)
            or size < 0
            or not isinstance(mode, str)
            or mode not in {"100644", "100755"}
            or path not in included_set
        ):
            raise CandidateError(
                "Candidate seal has an invalid manifest entry"
            )
        if len(store.read(file_digest)) != size:
            raise CandidateError(
                f"Sealed file size differs for {path!r}"
            )
        parsed_files.append(
            CandidateFile(path, file_digest, size, mode == "100755")
        )
        prior_path = path

    _validate_workspace_document(document["workspace"])
    seal = CandidateSeal(
        digest,
        document["base_commit"],
        document["index_digest"],
        tuple(included_paths),
        tuple(uses),
        tuple(parsed_files),
        hashlib.sha256(_json_bytes(document["workspace"])).hexdigest(),
    )
    return seal, document


def _validate_workspace_document(document: dict[str, object]) -> None:
    """Reject malformed or non-canonical persisted workspace identity data."""
    if set(document) != {"root", "git_dir", "common_dir"}:
        raise CandidateError("Candidate seal has invalid workspace identity")
    for name in ("root", "git_dir", "common_dir"):
        identity = document[name]
        if (
            not isinstance(identity, dict)
            or set(identity) != {"path", "device", "inode"}
            or not isinstance(identity["path"], str)
            or not Path(identity["path"]).is_absolute()
            or not isinstance(identity["device"], int)
            or isinstance(identity["device"], bool)
            or not isinstance(identity["inode"], int)
            or isinstance(identity["inode"], bool)
            or identity["device"] < 0
            or identity["inode"] <= 0
        ):
            raise CandidateError(
                "Candidate seal has invalid workspace identity"
            )


def _quarantine_marker(candidate_digest: str) -> bytes:
    """Return deterministic, durable evidence that this seal is quarantined."""
    return _json_bytes(
        {"format": _QUARANTINE_FORMAT, "candidate": candidate_digest}
    )


def _ensure_not_quarantined(
    store: ArtifactStore, candidate_digest: str
) -> None:
    """Reject a candidate whose deterministic quarantine record is present."""
    marker = _quarantine_marker(candidate_digest)
    marker_digest = hashlib.sha256(marker).hexdigest()
    try:
        observed = store.read(marker_digest)
    except FileNotFoundError:
        return
    if observed != marker:
        # The content-addressed store normally catches this first. Keep this
        # check explicit because quarantine state is an admission decision.
        raise CandidateError("Candidate quarantine record is inconsistent")
    raise CandidateQuarantinedError(
        f"Candidate {candidate_digest} is quarantined"
    )


def _persist_quarantine(store: ArtifactStore, candidate_digest: str) -> None:
    """Persist a deterministic marker before reporting manifest drift."""
    marker = _quarantine_marker(candidate_digest)
    marker_digest = store.publish(marker)
    if marker_digest != hashlib.sha256(marker).hexdigest():
        raise CandidateError("Could not persist candidate quarantine")


def _seal_candidate_snapshot(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    selected_paths: tuple[str, ...],
    uses: tuple[CandidateUse, ...],
) -> CandidateSeal:
    """Capture and publish while the caller holds the common Git lock."""
    try:
        workspace.verify()
    except WorkspaceError as error:
        raise CandidateWorkspaceMismatchError(
            "Managed workspace identity could not be verified"
        ) from error

    first_observation = _source_observation(workspace, selected_paths)
    second_observation = _source_observation(workspace, selected_paths)
    if first_observation != second_observation:
        raise CandidateError("Workspace changed during candidate capture")
    first = first_observation[5]

    # The capture pair proves a stable initial read. Observe it again directly
    # before publication so any intervening drift is rejected as well.
    before_blobs = _source_observation(workspace, selected_paths)
    if before_blobs != second_observation:
        raise CandidateError(
            "Workspace changed before candidate blob publication"
        )

    manifest = []
    for path in sorted(first):
        captured = first[path]
        file_digest = store.publish(captured.content)
        manifest.append(
            {
                "path": path,
                "digest": file_digest,
                "size": len(captured.content),
                "mode": "100755" if captured.executable else "100644",
            }
        )

    # Blob publication can take time and can overlap an uncoordinated writer.
    # Do not create a candidate seal unless the source still matches the
    # exact observations whose bytes were just published.
    after_blobs = _source_observation(workspace, selected_paths)
    if after_blobs != before_blobs:
        raise CandidateError(
            "Workspace changed during candidate blob publication"
        )

    document = {
        "format": _SEAL_FORMAT,
        "base_commit": workspace.base_commit,
        "index_digest": before_blobs[4][0],
        "workspace": _workspace_document(workspace),
        "included_paths": list(selected_paths),
        "authorized_uses": list(uses),
        "manifest": manifest,
    }
    digest = store.publish(_json_bytes(document))

    # The seal artifact itself is a publication boundary too. If drift raced
    # that atomic write, make the resulting digest unusable before returning.
    try:
        after_seal = _source_observation(workspace, selected_paths)
    except (CandidateError, OSError, WorkspaceError) as error:
        _persist_quarantine(store, digest)
        raise CandidateQuarantinedError(
            "Candidate source changed while publishing its seal"
        ) from error
    if after_seal != after_blobs:
        _persist_quarantine(store, digest)
        raise CandidateQuarantinedError(
            "Candidate source changed while publishing its seal"
        )
    _ensure_not_quarantined(store, digest)
    seal, _ = _parse_seal(store, digest)
    return seal


def seal_candidate(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    *,
    included_paths: Iterable[str],
    authorized_uses: Iterable[CandidateUse],
) -> CandidateSeal:
    """Seal a stable managed-worktree snapshot for explicitly allowed uses.

    The trusted caller supplies the exact input paths and the authorized
    subset of ``review`` and ``test``. Other workspace content is not read or
    materialized. Listed paths may be absent to represent candidate deletions.
    Symlinks, hard links, special files, special permission bits, nested Git
    metadata, and non-UTF-8 selected paths fail closed. Two observations of
    the authorized scope must match before the seal is published. The common
    Git-directory lock coordinates with PEACH workspace writers; callers must
    establish a quiet checkpoint for uncoordinated writers.

    The approved base commit, index bytes and workspace inode identities are
    bound into the seal digest so an index or checkout change starts a distinct
    candidate.
    """
    if not isinstance(workspace, ManagedWorkspace):
        raise TypeError("Expected a ManagedWorkspace")
    if isinstance(included_paths, (str, bytes)):
        raise CandidateError("Included paths must be a collection")
    supplied_paths = tuple(included_paths)
    if any(not isinstance(path, str) for path in supplied_paths):
        raise CandidateError("Included paths must be text values")
    selected_paths = tuple(sorted(set(supplied_paths)))
    if not selected_paths:
        raise CandidateError(
            "Candidate input scope must include at least one path"
        )
    previous = None
    for path in selected_paths:
        _validate_path(path)
        if previous is not None and path.startswith(previous + "/"):
            raise CandidateError("Candidate scope paths cannot overlap")
        previous = path
    if isinstance(authorized_uses, (str, bytes)):
        raise CandidateAuthorizationError(
            "Authorized uses must be a collection"
        )
    supplied_uses = tuple(authorized_uses)
    if any(not isinstance(use, str) for use in supplied_uses):
        raise CandidateAuthorizationError(
            "Authorized uses must be text values"
        )
    uses = tuple(sorted(set(supplied_uses)))
    if not uses or any(use not in _ALLOWED_USES for use in uses):
        raise CandidateAuthorizationError(
            "Authorize at least one supported use: review or test"
        )
    if not _BASE_COMMIT_RE.fullmatch(workspace.base_commit):
        raise CandidateError("Managed workspace has an invalid base commit")
    with _locked(workspace.identity):
        return _seal_candidate_snapshot(
            store,
            workspace,
            selected_paths,
            uses,
        )


def load_candidate_seal(store: ArtifactStore, digest: str) -> CandidateSeal:
    """Load an admitted seal and verify its manifest and every file blob.

    Quarantined candidates are never returned as usable seals, including when
    historical workflow records are replayed without the original worktree.
    """
    seal, _ = _parse_seal(store, digest)
    _ensure_not_quarantined(store, digest)
    return seal


def _check_workspace_binding(
    document: dict[str, object], workspace: ManagedWorkspace
) -> None:
    """Require the caller's exact recorded managed-worktree identity."""
    if not isinstance(workspace, ManagedWorkspace):
        raise TypeError("Expected a ManagedWorkspace")
    if (
        document["base_commit"] != workspace.base_commit
        or document["workspace"] != _workspace_document(workspace)
    ):
        raise CandidateWorkspaceMismatchError(
            "Candidate seal belongs to a different managed workspace"
        )


def _verify_source(
    store: ArtifactStore,
    candidate_digest: str,
    document: dict[str, object],
    workspace: ManagedWorkspace,
) -> _SourceObservation:
    """Take matching pre/post observations or durably quarantine the seal.

    Candidate callers first establish a quiet checkpoint. These paired
    observations catch a writer that starts or finishes during verification;
    materialization also invokes this function again after writing the view.
    """
    try:
        paths = tuple(document["included_paths"])
        first = _source_observation(workspace, paths)
        second = _source_observation(workspace, paths)
    except (WorkspaceError, CandidateError, OSError) as error:
        _persist_quarantine(store, candidate_digest)
        raise CandidateQuarantinedError(
            f"Candidate {candidate_digest} source could not be verified"
        ) from error

    if first != second:
        _persist_quarantine(store, candidate_digest)
        raise CandidateQuarantinedError(
            f"Candidate {candidate_digest} source changed during verification"
        )

    if second[4][0] != document["index_digest"]:
        _persist_quarantine(store, candidate_digest)
        raise CandidateQuarantinedError(
            f"Candidate {candidate_digest} source index changed"
        )

    expected = {
        entry["path"]: (
            entry["digest"],
            entry["size"],
            entry["mode"] == "100755",
        )
        for entry in document["manifest"]
    }
    observed = {
        path: (captured.digest, len(captured.content), captured.executable)
        for path, captured in second[5].items()
    }
    if observed != expected:
        _persist_quarantine(store, candidate_digest)
        raise CandidateQuarantinedError(
            f"Candidate {candidate_digest} source manifest changed"
        )
    return second


def verify_candidate(
    store: ArtifactStore,
    candidate_digest: str,
    workspace: ManagedWorkspace,
) -> CandidateSeal:
    """Verify a seal against its source and quarantine material drift.

    Quarantine is recorded as a deterministic artifact in the same private
    store. Restoring the original worktree bytes does not clear that record.
    A wrong workspace argument is rejected without quarantining the valid
    seal, because it does not prove source drift. Paired observations run
    under the common Git-directory lock for cooperating workspace writers.
    """
    with candidate_transaction_lock(store, candidate_digest, workspace) as recheck:
        return recheck()


@contextmanager
def candidate_transaction_lock(
    store: ArtifactStore,
    candidate_digest: str,
    workspace: ManagedWorkspace,
) -> Iterator[Callable[[], CandidateSeal]]:
    """Hold the common Git lock and yield a repeatable candidate check.

    Callers that publish a decision use the returned check immediately before
    their durable state transition. PEACH workspace writers share this lock;
    uncoordinated source changes are detected by paired observations.

    Args:
        store: The private content-addressed artifact store.
        candidate_digest: The exact candidate seal being admitted.
        workspace: The worktree identity recorded by that seal.

    Yields:
        A callable that rechecks quarantine, workspace identity and source bytes.

    Raises:
        CandidateError: If the seal is invalid, quarantined or has drifted.
        WorkspaceError: If the managed worktree cannot be locked or reopened.
    """
    seal, document = _parse_seal(store, candidate_digest)
    _check_workspace_binding(document, workspace)
    with _locked(workspace.identity):
        def recheck() -> CandidateSeal:
            """Verify quarantine, identity and source while the lock is held."""
            try:
                workspace.verify()
            except WorkspaceError as error:
                raise CandidateWorkspaceMismatchError(
                    "Managed workspace identity could not be verified"
                ) from error
            _ensure_not_quarantined(store, candidate_digest)
            _verify_source(store, candidate_digest, document, workspace)
            _ensure_not_quarantined(store, candidate_digest)
            return seal

        recheck()
        yield recheck


def _overlaps(first: Path, second: Path) -> bool:
    """Return whether two canonical directories are equal or nested."""
    return (
        first == second
        or first.is_relative_to(second)
        or second.is_relative_to(first)
    )


def _protected_worktree_paths(
    workspace: ManagedWorkspace,
) -> tuple[Path, ...]:
    """Return every registered checkout and Git metadata directory.

    Candidate views must remain outside all worktrees registered in the same
    repository, including the primary checkout and linked-worktree metadata.
    Each listed checkout is re-inspected so a stale or malformed registration
    fails closed before a view directory is created.
    """
    fields = _git(
        workspace.identity.root.path,
        "worktree",
        "list",
        "--porcelain",
        "-z",
    ).split(b"\0")
    protected: set[Path] = set()
    selected_root_seen = False
    for field in fields:
        if not field.startswith(b"worktree "):
            continue
        root = Path(os.fsdecode(field.removeprefix(b"worktree ")))
        identity = WorktreeIdentity.inspect(root)
        if identity.common_dir != workspace.identity.common_dir:
            raise CandidateMaterializationError(
                "Registered worktree uses another common Git directory"
            )
        if identity.root.path == workspace.identity.root.path:
            selected_root_seen = True
        protected.update(
            {
                identity.root.path,
                identity.git_dir.path,
                identity.common_dir.path,
            }
        )
    if not selected_root_seen:
        raise CandidateMaterializationError(
            "Managed workspace is absent from the registered worktree list"
        )
    return tuple(sorted(protected))


def _check_materialization_destination(
    target: Path,
    workspace: ManagedWorkspace,
    store: ArtifactStore,
) -> None:
    """Reject protected paths, storage overlap, and mount aliases."""
    # ArtifactStore keeps its root internal; this same-package check prevents
    # a view from entering the immutable evidence directory.
    artifact_root = Path(store._directory).resolve(strict=True)
    protected = set(_protected_worktree_paths(workspace))
    protected.add(artifact_root)
    for path in protected:
        if _overlaps(target, path):
            raise CandidateMaterializationError(
                f"Materialized view overlaps protected path: {path}"
            )
    try:
        _check_mounts(target, isolated=True)
    except (WorkspaceError, OSError) as error:
        raise CandidateMaterializationError(
            f"Materialization destination has an unsafe mount route: {target}"
        ) from error


def _check_destination_parent(parent: Path, parent_fd: int) -> None:
    """Require a trusted parent route and compare it to the held descriptor.

    Other users must not be able to replace an ancestor or create names in
    the view parent. Sticky directories owned by the filesystem root's owner,
    such as /tmp, are allowed as ancestors. A same-user writer still needs to
    respect the caller's quiet-checkpoint and protected-consumption contract.
    """
    descriptor = os.open("/", _DIRECTORY_FLAGS)
    try:
        trusted_owners = {os.fstat(descriptor).st_uid, os.geteuid()}
        for part in parent.parts[1:]:
            metadata = os.fstat(descriptor)
            if metadata.st_uid not in trusted_owners or (
                metadata.st_mode & 0o022
                and not metadata.st_mode & stat.S_ISVTX
            ):
                raise CandidateMaterializationError(
                    "Materialization parent has an untrusted ancestor"
                )
            child = os.open(part, _DIRECTORY_FLAGS, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        metadata = os.fstat(descriptor)
        held = os.fstat(parent_fd)
        if (
            metadata.st_uid != os.geteuid()
            or metadata.st_mode & 0o022
            or (metadata.st_dev, metadata.st_ino) != (held.st_dev, held.st_ino)
        ):
            raise CandidateMaterializationError(
                "Materialization parent is not private or changed identity"
            )
    except OSError as error:
        raise CandidateMaterializationError(
            "Could not verify materialization parent"
        ) from error
    finally:
        os.close(descriptor)


def _verify_materialized_path_identity(
    target: Path,
    parent_fd: int,
    root_fd: int,
) -> None:
    """Require the returned path and reserved name to identify ``root_fd``.

    The directory descriptor pins the verified view while it is populated.
    Reopening both the absolute result path and the name relative to the held
    parent catches a rename-and-replacement race before the path is returned.
    """
    expected_root = os.fstat(root_fd)
    expected_parent = os.fstat(parent_fd)
    opened_descriptors = []
    try:
        path_parent_fd = os.open(target.parent, _DIRECTORY_FLAGS)
        opened_descriptors.append(path_parent_fd)
        path_parent = os.fstat(path_parent_fd)
        if (path_parent.st_dev, path_parent.st_ino) != (
            expected_parent.st_dev,
            expected_parent.st_ino,
        ):
            raise CandidateMaterializationError(
                "Materialization parent path changed before return"
            )

        path_root_fd = os.open(target, _DIRECTORY_FLAGS)
        opened_descriptors.append(path_root_fd)
        path_root = os.fstat(path_root_fd)
        if (path_root.st_dev, path_root.st_ino) != (
            expected_root.st_dev,
            expected_root.st_ino,
        ):
            raise CandidateMaterializationError(
                "Materialized view path changed before return"
            )

        named_root_fd = os.open(
            target.name, _DIRECTORY_FLAGS, dir_fd=parent_fd
        )
        opened_descriptors.append(named_root_fd)
        named_root = os.fstat(named_root_fd)
        if (named_root.st_dev, named_root.st_ino) != (
            expected_root.st_dev,
            expected_root.st_ino,
        ):
            raise CandidateMaterializationError(
                "Reserved materialized view name changed before return"
            )
    except OSError as error:
        raise CandidateMaterializationError(
            "Could not verify materialized view path before return"
        ) from error
    finally:
        for descriptor in opened_descriptors:
            os.close(descriptor)


def _final_path_admission(target: Path, parent_fd: int, root_fd: int) -> None:
    """Match the public pathname to the held parent and view descriptors.

    The caller compares source and quarantine observations around this check
    and keeps the parent and view protected through subsequent consumption.
    """
    opened = []
    try:
        path_parent_fd = os.open(target.parent, _DIRECTORY_FLAGS)
        opened.append(path_parent_fd)
        path_root_fd = os.open(target, _DIRECTORY_FLAGS)
        opened.append(path_root_fd)
        named_root_fd = os.open(
            target.name, _DIRECTORY_FLAGS, dir_fd=parent_fd
        )
        opened.append(named_root_fd)
        for left, right in (
            (path_parent_fd, parent_fd),
            (path_root_fd, root_fd),
            (named_root_fd, root_fd),
        ):
            actual = os.fstat(left)
            expected = os.fstat(right)
            if (actual.st_dev, actual.st_ino) != (
                expected.st_dev, expected.st_ino
            ):
                raise CandidateMaterializationError(
                    "Materialized view path changed before return"
                )
    except OSError as error:
        raise CandidateMaterializationError(
            "Could not verify final materialized view path"
        ) from error
    finally:
        for descriptor in opened:
            os.close(descriptor)


def _create_relative_directory(
    root_fd: int,
    parts: tuple[str, ...],
    created: set[tuple[str, ...]],
) -> int:
    """Create and open one manifest parent using no-follow descriptors."""
    current = os.dup(root_fd)
    prefix: tuple[str, ...] = ()
    try:
        for part in parts:
            prefix += (part,)
            if prefix not in created:
                os.mkdir(part, 0o700, dir_fd=current)
                created.add(prefix)
            child = os.open(part, _DIRECTORY_FLAGS, dir_fd=current)
            os.close(current)
            current = child
        return current
    except BaseException:
        os.close(current)
        raise


def _write_all(descriptor: int, content: bytes) -> None:
    """Write every byte or fail explicitly on an unexpected short write."""
    remaining = memoryview(content)
    while remaining:
        written = os.write(descriptor, remaining)
        if written <= 0:
            raise OSError("Candidate materialization made no write progress")
        remaining = remaining[written:]


def _materialize_files(
    store: ArtifactStore,
    root_fd: int,
    files: tuple[CandidateFile, ...],
) -> None:
    """Write manifest files exclusively beneath a new private view root."""
    created_directories: set[tuple[str, ...]] = set()
    for entry in files:
        parts = tuple(entry.path.split("/"))
        parent_fd = (
            os.dup(root_fd)
            if len(parts) == 1
            else _create_relative_directory(
                root_fd, parts[:-1], created_directories
            )
        )
        try:
            content = store.read(entry.digest)
            if len(content) != entry.size:
                raise CandidateError(
                    f"Sealed file size differs for {entry.path!r}"
                )
            descriptor = os.open(
                parts[-1],
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o755 if entry.executable else 0o644,
                dir_fd=parent_fd,
            )
            try:
                os.fchmod(
                    descriptor, 0o755 if entry.executable else 0o644
                )
                _write_all(descriptor, content)
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    os.fsync(root_fd)


def _verify_materialized_view(
    root_fd: int, files: tuple[CandidateFile, ...]
) -> None:
    """Re-read a view and require its exact file bytes and modes."""
    observed: dict[str, _CapturedFile] = {}
    included_paths = tuple(entry.path for entry in files)
    _scan_directory(
        root_fd,
        "",
        observed,
        frozenset(included_paths),
        _scope_prefixes(included_paths),
        strict=True,
    )
    expected = {
        entry.path: (entry.digest, entry.size, entry.executable)
        for entry in files
    }
    actual = {
        path: (captured.digest, len(captured.content), captured.executable)
        for path, captured in observed.items()
    }
    if actual != expected:
        raise CandidateMaterializationError(
            "Materialized view does not match the sealed manifest"
        )


def _materialize_candidate_locked(
    store: ArtifactStore,
    candidate_digest: str,
    workspace: ManagedWorkspace,
    seal: CandidateSeal,
    document: dict[str, object],
    destination: Path,
    use: CandidateUse,
) -> MaterializedCandidate:
    """Materialize under the common Git lock after validating its source."""
    _ensure_not_quarantined(store, candidate_digest)
    _verify_source(store, candidate_digest, document, workspace)
    _ensure_not_quarantined(store, candidate_digest)

    target = Path(os.path.abspath(destination))
    if not target.name:
        raise CandidateMaterializationError(
            "Materialized view needs a named destination directory"
        )
    parent = target.parent
    if not parent.is_dir() or parent != parent.resolve(strict=True):
        raise CandidateMaterializationError(
            "Materialization parent must be an existing canonical directory"
        )
    _check_materialization_destination(target, workspace, store)

    parent_metadata = parent.stat()
    parent_fd = os.open(parent, _DIRECTORY_FLAGS)
    try:
        opened_parent = os.fstat(parent_fd)
        if (opened_parent.st_dev, opened_parent.st_ino) != (
            parent_metadata.st_dev,
            parent_metadata.st_ino,
        ):
            raise CandidateMaterializationError(
                "Materialization parent changed while opening"
            )
        _check_destination_parent(parent, parent_fd)
        try:
            os.stat(target.name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise CandidateMaterializationError(
                "Materialization destination already exists"
            )
        try:
            os.mkdir(target.name, 0o700, dir_fd=parent_fd)
        except FileExistsError as error:
            raise CandidateMaterializationError(
                "Materialization destination already exists"
            ) from error
        except OSError as error:
            raise CandidateMaterializationError(
                "Could not reserve materialization destination"
            ) from error
        try:
            root_fd = os.open(
                target.name, _DIRECTORY_FLAGS, dir_fd=parent_fd
            )
        except OSError as error:
            raise CandidateMaterializationError(
                "Could not open reserved materialization destination"
            ) from error
        try:
            # Recheck after reserving the name to catch a worktree or mount
            # change that raced with the initial destination preflight.
            _check_materialization_destination(target, workspace, store)
            _materialize_files(store, root_fd, seal.files)
            _verify_materialized_view(root_fd, seal.files)
            _verify_source(store, candidate_digest, document, workspace)
            _ensure_not_quarantined(store, candidate_digest)
            os.fsync(parent_fd)

            # Recheck admission and the public path only after source and view
            # verification. Internal quarantine writers share this lock.
            _ensure_not_quarantined(store, candidate_digest)
            _check_materialization_destination(target, workspace, store)
            _verify_materialized_path_identity(target, parent_fd, root_fd)
            _verify_source(store, candidate_digest, document, workspace)
            _ensure_not_quarantined(store, candidate_digest)
            _check_materialization_destination(target, workspace, store)
            _verify_materialized_path_identity(target, parent_fd, root_fd)
            # A bounded pair brackets the held-descriptor admission with
            # source and quarantine observations. A restored source change
            # is detected by the captured file and policy metadata.
            prior: _SourceObservation | None = None
            for _ in range(2):
                before = _verify_source(
                    store, candidate_digest, document, workspace
                )
                if prior is not None and before != prior:
                    _persist_quarantine(store, candidate_digest)
                    raise CandidateQuarantinedError(
                        f"Candidate {candidate_digest} changed between "
                        "final admissions"
                    )
                _ensure_not_quarantined(store, candidate_digest)
                _check_materialization_destination(target, workspace, store)
                _final_path_admission(target, parent_fd, root_fd)
                _verify_materialized_view(root_fd, seal.files)
                after = _verify_source(
                    store, candidate_digest, document, workspace
                )
                _ensure_not_quarantined(store, candidate_digest)
                if before != after:
                    _persist_quarantine(store, candidate_digest)
                    raise CandidateQuarantinedError(
                        f"Candidate {candidate_digest} changed during "
                        "final admission"
                    )
                prior = after
            _check_materialization_destination(target, workspace, store)
            _verify_materialized_path_identity(target, parent_fd, root_fd)
            after_path = _verify_source(
                store, candidate_digest, document, workspace
            )
            _ensure_not_quarantined(store, candidate_digest)
            if after_path != prior:
                _persist_quarantine(store, candidate_digest)
                raise CandidateQuarantinedError(
                    f"Candidate {candidate_digest} changed during "
                    "final pathname verification"
                )
            _check_materialization_destination(target, workspace, store)
            _check_destination_parent(parent, parent_fd)
            _final_path_admission(target, parent_fd, root_fd)
            return MaterializedCandidate(target, candidate_digest, use)
        finally:
            os.close(root_fd)
    finally:
        os.close(parent_fd)

def materialize_candidate(
    store: ArtifactStore,
    candidate_digest: str,
    workspace: ManagedWorkspace,
    destination: Path,
    *,
    use: CandidateUse,
) -> MaterializedCandidate:
    """Create a verified view from sealed bytes for an authorized purpose.

    The destination must not exist and must be outside every registered
    worktree, Git metadata directory, artifact store, and ambiguous mount
    route. The common Git-directory lock serializes this operation with
    cooperating PEACH workspace writers. The caller must also establish a
    quiet checkpoint for uncoordinated writers and protect the destination
    parent and view throughout admission and consumption. The destination
    parent must be owned by the effective user and not writable by other
    users; its ancestors must have trusted ownership and permissions.
    These checks cannot exclude a writer with the same user identity.
    Paired observations
    run before and after materialization so observed drift quarantines the
    candidate. Partial output is retained at the requested private destination
    if an I/O failure occurs so callers can reconcile it rather than guessing
    that it is disposable.
    """
    if not isinstance(use, str) or use not in _ALLOWED_USES:
        raise CandidateAuthorizationError(
            f"Unsupported candidate use: {use!r}"
        )
    seal, document = _parse_seal(store, candidate_digest)
    _ensure_not_quarantined(store, candidate_digest)
    _check_workspace_binding(document, workspace)
    if use not in seal.authorized_uses:
        raise CandidateAuthorizationError(
            f"Candidate seal does not authorize {use!r} use"
        )
    with _locked(workspace.identity):
        _ensure_not_quarantined(store, candidate_digest)
        return _materialize_candidate_locked(
            store,
            candidate_digest,
            workspace,
            seal,
            document,
            destination,
            use,
        )
