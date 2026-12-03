"""Private, content-addressed storage for sealed workflow artifacts.

Published artifacts are named by the SHA-256 digest of their bytes. A
separate staging name keeps an interrupted write from appearing published.
"""

import hashlib
import os
import re
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO


class ArtifactIntegrityError(ValueError):
    """A published artifact does not match its SHA-256 digest."""


def _require_private(path: Path, metadata: os.stat_result) -> None:
    """Require ownership by the current user and no group or other access."""
    if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
        raise PermissionError(
            f"Storage must be private and owned by the current user: {path}"
        )


def _sync_directory(directory: Path) -> None:
    """Ask the filesystem to persist changes to directory entries."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(directory, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _private_directory(directory: Path) -> Path:
    """Create or check a private directory under an existing trusted parent."""
    directory = directory.absolute()
    directory.mkdir(mode=0o700, exist_ok=True)
    metadata = directory.lstat()
    if not stat.S_ISDIR(metadata.st_mode):
        raise PermissionError(f"Storage must be a real directory: {directory}")
    _require_private(directory, metadata)
    _sync_directory(directory.parent)
    return directory


class ArtifactStore:
    """Store sealed bytes in a private directory with a trusted parent.

    Publication requires local filesystem support for hard links and
    directory syncing. Staging files are retained after interruption so a
    later reconciliation can examine them.
    """

    def __init__(self, directory: Path) -> None:
        """Open or create the private artifact directory."""
        self._directory = _private_directory(directory)

    def publish(self, data: bytes) -> str:
        """Seal bytes atomically and return their SHA-256 digest.

        Retrying with the same bytes reuses a verified publication or makes a
        new one. Interrupted staging files remain private for reconciliation.
        If an existing artifact has the expected name but different bytes,
        ``ArtifactIntegrityError`` is raised rather than replacing it.
        """
        if not isinstance(data, bytes):
            raise TypeError("Artifact data must be bytes")
        digest = hashlib.sha256(data).hexdigest()
        try:
            self.verify(digest)
        except FileNotFoundError:
            pass  # A first publication has no digest entry yet.
        else:
            return digest

        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=self._directory,
            prefix=f".writing-{digest}-",
            delete=False,
        ) as staged:
            # Persist the digest-bearing staging entry before writing its body.
            _sync_directory(self._directory)
            staged.write(data)
            staged.flush()
            # Publish only after the complete staged body has been synced.
            os.fsync(staged.fileno())

        try:
            # A hard link creates the digest name atomically and never replaces
            # an existing publication. Both names point to the complete file.
            os.link(staged.name, self._directory / digest)
        except FileExistsError:
            # Another publisher may have won the race; verify its bytes.
            self.verify(digest)
        else:
            _sync_directory(self._directory)
        # Once published, removing the staging name leaves the digest name.
        Path(staged.name).unlink()
        return digest

    def read(self, digest: str) -> bytes:
        """Return published bytes after checking they match ``digest``.

        Missing files raise ``FileNotFoundError`` and changed bytes raise
        ``ArtifactIntegrityError``.
        """
        with self._open_published(digest) as artifact:
            data = artifact.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ArtifactIntegrityError(f"Artifact digest mismatch: {digest}")
        return data

    def verify(self, digest: str) -> None:
        """Check content and sync the directory before recording a reference.

        Hashing through the file object avoids loading the full artifact into
        memory. Missing or changed content raises an exception.
        """
        with self._open_published(digest) as artifact:
            actual = hashlib.file_digest(artifact, "sha256").hexdigest()
        if actual != digest:
            raise ArtifactIntegrityError(f"Artifact digest mismatch: {digest}")
        _sync_directory(self._directory)

    @contextmanager
    def _open_published(self, digest: str) -> Iterator[BinaryIO]:
        """Open a private digest-named file without following links."""
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Expected a lowercase SHA-256 artifact digest")
        path = self._directory / digest
        # NONBLOCK prevents opening an unexpected special file from hanging;
        # the file type and permissions are checked on the opened descriptor.
        with open(
            path,
            "rb",
            opener=lambda name, flags: os.open(
                name, flags | os.O_NOFOLLOW | os.O_NONBLOCK
            ),
        ) as artifact:
            metadata = os.fstat(artifact.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                raise PermissionError(
                    f"Artifact is not a regular file: {path}"
                )
            _require_private(path, metadata)
            yield artifact
