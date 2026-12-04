"""Persist workflow state and the audit events that explain its changes.

Each run has one current-state row and an ordered history of events. A
transition updates both in one SQLite transaction, so reopening the store
after a failure cannot expose just one half of the change.
"""

import ctypes
import _sqlite3
import json
import os
import re
import sqlite3
import stat
import tempfile
import threading
import weakref
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .artifacts import (
    ArtifactStore,
    InvalidRunEndTimeError,
    RawEvidenceMismatchError,
    RunLifecycleConflictError,
    RunLifecycle,
    parse_utc_timestamp,
    utc_timestamp,
    _open_private_directory,
    _require_private,
)


_SCHEMA_VERSION = 2
_VFS_NAME = b"peach-anchored-v1"
_vfs_lock = threading.Lock()
_anchored_vfs: object | None = None


class _SqliteVfs(ctypes.Structure):
    """SQLite VFS version-three layout for the platform VFS wrapper."""

    _fields_ = [
        ("version", ctypes.c_int),
        ("file_size", ctypes.c_int),
        ("max_path", ctypes.c_int),
        ("next", ctypes.c_void_p),
        ("name", ctypes.c_char_p),
        ("app_data", ctypes.c_void_p),
    ] + [
        (name, ctypes.c_void_p)
        for name in (
            "open", "delete", "access", "full_path", "dlopen", "dlerror",
            "dlsym", "dlclose", "randomness", "sleep", "current_time",
            "last_error", "current_time64", "set_syscall", "get_syscall",
            "next_syscall",
        )
    ]


class _UnixSqliteFile(ctypes.Structure):
    """Initial fields of SQLite's Linux unix VFS file object."""

    _fields_ = [
        ("methods", ctypes.c_void_p),
        ("vfs", ctypes.c_void_p),
        ("inode", ctypes.c_void_p),
        ("descriptor", ctypes.c_int),
    ]


class _SqliteIoMethods(ctypes.Structure):
    """Initial SQLite I/O methods needed to close a rejected open."""

    _fields_ = [("version", ctypes.c_int), ("close", ctypes.c_void_p)]


def _register_anchored_vfs() -> None:
    """Register a Linux SQLite VFS that preserves descriptor-relative paths.

    SQLite's default VFS canonicalizes /proc/self/fd paths. This wrapper
    retains that path for the database and journal and requires no-follow
    opens in the underlying VFS. The retained callbacks must outlive every
    connection using the registered VFS.
    """
    global _anchored_vfs
    with _vfs_lock:
        if _anchored_vfs is not None:
            return
        library = ctypes.CDLL(_sqlite3.__file__)
        library.sqlite3_vfs_find.argtypes = [ctypes.c_char_p]
        library.sqlite3_vfs_find.restype = ctypes.POINTER(_SqliteVfs)
        library.sqlite3_vfs_register.argtypes = [
            ctypes.POINTER(_SqliteVfs), ctypes.c_int
        ]
        library.sqlite3_vfs_register.restype = ctypes.c_int
        library.sqlite3_uri_parameter.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p
        ]
        library.sqlite3_uri_parameter.restype = ctypes.c_char_p
        base = library.sqlite3_vfs_find(None)
        if (
            not base
            or base.contents.version != 3
            or base.contents.name != b"unix"
            or base.contents.file_size < ctypes.sizeof(_UnixSqliteFile)
        ):
            raise RuntimeError("Unsupported SQLite VFS version")
        vfs = _SqliteVfs.from_buffer_copy(base.contents)
        vfs.name = _VFS_NAME
        vfs.next = None
        open_type = ctypes.CFUNCTYPE(
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
        )
        full_type = ctypes.CFUNCTYPE(
            ctypes.c_int, ctypes.c_void_p, ctypes.c_char_p,
            ctypes.c_int, ctypes.c_void_p,
        )
        original_open = open_type(vfs.open)

        @open_type
        def open_no_follow(vfs_ptr, name, file_ptr, flags, out_flags):
            result = original_open(
                vfs_ptr, name, file_ptr, flags | 0x01000000, out_flags
            )
            if result != 0 or not flags & 0x00000100:
                return result
            opened = ctypes.cast(
                file_ptr, ctypes.POINTER(_UnixSqliteFile)
            ).contents
            pinned = library.sqlite3_uri_parameter(name, b"peach_fd")
            try:
                if (
                    opened.vfs != vfs_ptr
                    or pinned is None
                    or not re.fullmatch(rb"[0-9]+", pinned)
                ):
                    raise ValueError("Invalid SQLite database file")
                expected = os.fstat(int(pinned))
                actual = os.fstat(opened.descriptor)
                if (expected.st_dev, expected.st_ino) != (
                    actual.st_dev, actual.st_ino
                ):
                    raise ValueError("SQLite opened a different database")
            except (OSError, ValueError):
                methods = ctypes.cast(
                    opened.methods, ctypes.POINTER(_SqliteIoMethods)
                ).contents
                close_file = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)(
                    methods.close
                )
                close_file(file_ptr)
                opened.methods = None
                return 14  # SQLITE_CANTOPEN
            return result

        @full_type
        def anchored_full_path(vfs_ptr, name, size, output):
            if (
                name is None
                or not re.fullmatch(
                    rb"/proc/self/fd/[0-9]+/state\.sqlite3", name
                )
                or len(name) + 1 > size
            ):
                return 14  # SQLITE_CANTOPEN
            ctypes.memmove(output, name, len(name) + 1)
            return 0

        vfs.open = ctypes.cast(open_no_follow, ctypes.c_void_p).value
        vfs.full_path = ctypes.cast(anchored_full_path, ctypes.c_void_p).value
        if library.sqlite3_vfs_register(ctypes.byref(vfs), 0) != 0:
            raise RuntimeError("Could not register anchored SQLite VFS")
        # The unix file object is not part of SQLite's public ABI. Qualify
        # the actual loaded library before use: matching descriptors must open
        # and a different inode must be rejected. Every subsequent open repeats
        # the inode comparison in the callback.
        library.sqlite3_vfs_unregister.argtypes = [ctypes.POINTER(_SqliteVfs)]
        library.sqlite3_vfs_unregister.restype = ctypes.c_int
        try:
            with tempfile.TemporaryDirectory(prefix="peach-vfs-") as directory:
                root = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    database_fd = os.open(
                        "state.sqlite3", os.O_RDWR | os.O_CREAT | os.O_EXCL,
                        0o600, dir_fd=root,
                    )
                    try:
                        other_fd = os.open(
                            "other.sqlite3", os.O_RDWR | os.O_CREAT | os.O_EXCL,
                            0o600, dir_fd=root,
                        )
                        try:
                            uri = (
                                f"file:/proc/self/fd/{root}/state.sqlite3"
                                f"?mode=rw&vfs={_VFS_NAME.decode('ascii')}"
                                f"&peach_fd="
                            )
                            with closing(sqlite3.connect(
                                uri + str(database_fd), uri=True
                            )):
                                pass
                            try:
                                unexpected = sqlite3.connect(
                                    uri + str(other_fd), uri=True
                                )
                            except sqlite3.Error:
                                pass
                            else:
                                unexpected.close()
                                raise RuntimeError(
                                    "SQLite VFS accepted a mismatched inode"
                                )
                        finally:
                            os.close(other_fd)
                    finally:
                        os.close(database_fd)
                finally:
                    os.close(root)
        except BaseException:
            library.sqlite3_vfs_unregister(ctypes.byref(vfs))
            raise
        _anchored_vfs = (
            library, vfs, original_open, open_no_follow, anchored_full_path
        )


_TERMINAL_RUN_STAGES = frozenset(
    {"completed", "ended", "cancelled", "terminated"}
)
_TERMINAL_RUN_EVENTS = frozenset(
    {
        "run_completed",
        "run_ended",
        "run_cancelled",
        "run_terminated",
    }
)


class DuplicateCommandError(ValueError):
    """A committed event already uses the requested command ID."""


class StateConflictError(ValueError):
    """The workflow is no longer at the expected state version."""


class RunNotFoundError(ValueError):
    """The requested run does not exist in the durable state store."""


# Lifecycle-specific names are public at the state boundary as well.
RunEndTimeError = InvalidRunEndTimeError
RunEvidenceMismatchError = RawEvidenceMismatchError
StaleRunEvidenceError = RawEvidenceMismatchError
EndedRunConflictError = RunLifecycleConflictError


@dataclass(frozen=True)
class RunState:
    """The current stage and version for a persisted run.

    The version starts at one and advances once per committed transition.
    Callers use it to detect changes made since they last read the run.

    ``ended_at`` is present only for a durably ended run. ``resumable`` stays
    true for active, paused and stopped runs whose recovery data must remain
    protected.
    """

    run_id: str
    version: int
    stage: str
    ended: bool = False
    ended_at: str | None = None
    resumable: bool = True

    @property
    def end_time(self) -> str | None:
        """Return the durable run end timestamp when one exists."""
        return self.ended_at

    @property
    def is_resumable(self) -> bool:
        """Return whether the run must be protected as resumable data."""
        return self.resumable


@dataclass(frozen=True)
class AuditEvent:
    """A committed transition with evidence references and a UTC timestamp.

    The version identifies the resulting state within the run. Evidence
    contains SHA-256 digests of artifacts in the same store.
    """

    run_id: str
    version: int
    stage: str
    command_id: str
    actor: str
    event_type: str
    timestamp: str
    attempt_id: str | None
    evidence: tuple[str, ...]


class StateStore:
    """Keep workflow state and artifacts in a dedicated private directory.

    The parent directory must exist and be trusted. The store creates its
    database and artifact directory as needed and checks their privacy.
    Each operation opens its own SQLite connection, allowing a new instance
    to reopen the same durable state after interruption.
    """

    def __init__(self, directory: Path) -> None:
        """Open or initialize the store at ``directory``."""
        directory, self._directory_fd = _open_private_directory(directory)
        self._database = directory / "state.sqlite3"
        self._directory_finalizer = weakref.finalize(
            self, os.close, self._directory_fd
        )
        # Open the root first so a later path substitution cannot redirect
        # database creation or validation to a different directory.
        descriptor = os.open(
            "state.sqlite3", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
            0o600, dir_fd=self._directory_fd,
        )
        try:
            root_metadata = os.fstat(self._directory_fd)
            _require_private(directory, root_metadata)
            metadata = os.fstat(descriptor)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise PermissionError(f"Invalid state database: {self._database}")
            _require_private(self._database, metadata)
            self._database_identity = (metadata.st_dev, metadata.st_ino)
        finally:
            os.close(descriptor)
        self._initialize()
        self.artifacts = ArtifactStore(
            directory / "artifacts", parent_fd=self._directory_fd
        )
        self.artifacts.bind_lifecycle(
            lifecycle_resolver=self._resolve_run_lifecycle,
            run_lifecycle_list_resolver=self._list_run_lifecycles,
            raw_record_resolver=self._get_raw_record,
            raw_list_resolver=self._list_raw_artifacts,
            raw_copy_list_resolver=self._list_raw_copies,
            raw_register_callback=self._register_raw_artifact_record,
            raw_copy_register_callback=self._register_raw_copy_record,
            cleanup_record_callback=self._record_raw_cleanup,
        )

    def get_state(self, run_id: str) -> RunState | None:
        """Read the latest committed state, if the run exists."""
        with self._connect() as database:
            row = database.execute(
                "SELECT run_id, version, stage, ended, ended_at, resumable "
                "FROM run_state "
                "WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        return RunState(
            run_id=row["run_id"],
            version=row["version"],
            stage=row["stage"],
            ended=bool(row["ended"]),
            ended_at=row["ended_at"],
            resumable=bool(row["resumable"]),
        )

    def audit_events(self, run_id: str) -> tuple[AuditEvent, ...]:
        """Read committed events in version order, or an empty tuple."""
        with self._connect() as database:
            rows = database.execute(
                "SELECT * FROM audit_events WHERE run_id = ? ORDER BY version",
                (run_id,),
            ).fetchall()
        events = []
        for row in rows:
            fields = dict(row)
            # SQLite stores references as JSON; expose an immutable tuple.
            fields["evidence"] = tuple(json.loads(fields["evidence"]))
            events.append(AuditEvent(**fields))
        return tuple(events)

    def get_run_lifecycle(self, run_id: str) -> RunLifecycle | None:
        """Read the authoritative end and resumability facts for a run."""
        state = self.get_state(run_id)
        if state is None:
            return None
        return RunLifecycle(
            run_id=state.run_id,
            ended=state.ended,
            ended_at=state.ended_at,
            resumable=state.resumable,
            stage=state.stage,
        )

    def _list_run_lifecycles(self) -> list[dict[str, object]]:
        """List authoritative lifecycle facts for cleanup reconciliation."""
        with self._connect() as database:
            rows = database.execute(
                """SELECT run_id, stage, ended, ended_at, resumable
                   FROM run_state ORDER BY run_id"""
            ).fetchall()
        return [
            {
                "run_id": row["run_id"],
                "stage": row["stage"],
                "ended": bool(row["ended"]),
                "ended_at": row["ended_at"],
                "resumable": bool(row["resumable"]),
            }
            for row in rows
        ]

    def get_run_end_time(self, run_id: str) -> str | None:
        """Return a run's normalized UTC end timestamp, if one exists."""
        state = self.get_state(run_id)
        return state.ended_at if state is not None else None

    def _resolve_run_lifecycle(
        self, run_id: str
    ) -> dict[str, object] | RunLifecycle | None:
        """Resolve lifecycle facts for ArtifactStore callbacks."""
        lifecycle = self.get_run_lifecycle(run_id)
        if lifecycle is not None:
            return lifecycle
        # Raw evidence can never make an unknown run appear resumable. This
        # prevents stale or fabricated evidence from manufacturing lifecycle
        # authority before the run has a durable state row.
        return {
            "run_id": run_id,
            "unknown": True,
        }

    def _get_raw_record(self, digest: str) -> dict[str, object] | None:
        """Read one durable raw-log record for ArtifactStore enforcement."""
        with self._connect() as database:
            row = database.execute(
                """SELECT raw_artifacts.digest, raw_artifacts.run_id,
                          raw_artifacts.attempt_id, raw_artifacts.role,
                          raw_artifacts.stream, raw_artifacts.published_at,
                          raw_artifacts.expired, raw_artifacts.removed_at,
                          cleanup.status AS cleanup_status,
                          cleanup.timestamp AS cleanup_timestamp
                   FROM raw_artifacts
                   LEFT JOIN raw_cleanup AS cleanup
                     ON cleanup.digest = raw_artifacts.digest
                   WHERE raw_artifacts.digest = ?""",
                (digest,),
            ).fetchone()
        if row is None:
            return None
        return {
            "digest": row["digest"],
            "run_id": row["run_id"],
            "attempt_id": row["attempt_id"],
            "role": row["role"],
            "stream": row["stream"],
            "published_at": row["published_at"],
            "expired": bool(row["expired"]),
            "removed_at": row["removed_at"],
            "cleanup_status": row["cleanup_status"],
            "cleanup_timestamp": row["cleanup_timestamp"],
        }

    def _list_raw_artifacts(self) -> list[dict[str, object]]:
        """List durable raw-log records for replay-safe reconciliation."""
        with self._connect() as database:
            rows = database.execute(
                """SELECT raw_artifacts.digest, raw_artifacts.run_id,
                          raw_artifacts.attempt_id, raw_artifacts.role,
                          raw_artifacts.stream, raw_artifacts.published_at,
                          raw_artifacts.expired, raw_artifacts.removed_at,
                          cleanup.status AS cleanup_status,
                          cleanup.timestamp AS cleanup_timestamp
                   FROM raw_artifacts
                   LEFT JOIN raw_cleanup AS cleanup
                     ON cleanup.digest = raw_artifacts.digest
                   ORDER BY raw_artifacts.digest"""
            ).fetchall()
        return [
            {
                "digest": row["digest"],
                "run_id": row["run_id"],
                "attempt_id": row["attempt_id"],
                "role": row["role"],
                "stream": row["stream"],
                "published_at": row["published_at"],
                "expired": bool(row["expired"]),
                "removed_at": row["removed_at"],
                "cleanup_status": row["cleanup_status"],
                "cleanup_timestamp": row["cleanup_timestamp"],
            }
            for row in rows
        ]

    def _register_raw_artifact_record(
        self, record: dict[str, object]
    ) -> None:
        """Atomically register or replay-verify raw-log evidence."""
        digest = record.get("digest")
        run_id = record.get("run_id")
        if not isinstance(digest, str) or not isinstance(run_id, str):
            raise RawEvidenceMismatchError("Invalid raw-log evidence")
        attempt_id = record.get("attempt_id")
        if attempt_id is not None and not isinstance(attempt_id, str):
            raise RawEvidenceMismatchError("Invalid raw-log attempt evidence")
        role = record.get("role")
        stream = record.get("stream")
        published_at = record.get("published_at")
        if not isinstance(published_at, str):
            published_at = utc_timestamp()
        with self._connect() as database, database:
            database.execute("BEGIN IMMEDIATE")
            existing = database.execute(
                "SELECT run_id, attempt_id FROM raw_artifacts "
                "WHERE digest = ?",
                (digest,),
            ).fetchone()
            if existing is not None:
                if existing["run_id"] != run_id:
                    raise RawEvidenceMismatchError(
                        f"Raw log {digest} belongs to another run"
                    )
                if (
                    attempt_id is not None
                    and existing["attempt_id"] is not None
                    and attempt_id != existing["attempt_id"]
                ):
                    raise RawEvidenceMismatchError(
                        f"Raw log {digest} belongs to another attempt"
                    )
            database.execute(
                """INSERT INTO raw_artifacts (
                    digest, run_id, attempt_id, role, stream,
                    published_at, expired, removed_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, NULL)
                ON CONFLICT(digest) DO UPDATE SET
                    run_id = excluded.run_id,
                    attempt_id = CASE
                        WHEN raw_artifacts.attempt_id IS NULL
                        THEN excluded.attempt_id
                        ELSE raw_artifacts.attempt_id
                    END,
                    role = CASE
                        WHEN raw_artifacts.role IS NULL
                        THEN excluded.role
                        ELSE raw_artifacts.role
                    END,
                    stream = CASE
                        WHEN raw_artifacts.stream IS NULL
                        THEN excluded.stream
                        ELSE raw_artifacts.stream
                    END""",
                (
                    digest,
                    run_id,
                    attempt_id,
                    role if isinstance(role, str) else None,
                    stream if isinstance(stream, str) else None,
                    published_at,
                ),
            )

    def _list_raw_copies(self) -> list[dict[str, object]]:
        """List durable managed-copy records for replay reconciliation."""
        with self._connect() as database:
            rows = database.execute(
                """SELECT raw_copies.copy_id, raw_copies.digest,
                          raw_copies.run_id, raw_copies.destination,
                          raw_copies.status, raw_copies.created_at,
                          raw_copies.removed_at,
                          cleanup.status AS cleanup_status,
                          cleanup.timestamp AS cleanup_timestamp
                   FROM raw_copies
                   LEFT JOIN raw_cleanup AS cleanup
                     ON cleanup.digest = raw_copies.digest
                   ORDER BY raw_copies.copy_id"""
            ).fetchall()
        return [
            {
                "copy_id": row["copy_id"],
                "digest": row["digest"],
                "run_id": row["run_id"],
                "destination": row["destination"],
                "status": row["status"],
                "created_at": row["created_at"],
                "removed_at": row["removed_at"],
                "cleanup_status": row["cleanup_status"],
                "cleanup_timestamp": row["cleanup_timestamp"],
            }
            for row in rows
        ]

    def _register_raw_copy_record(
        self, record: dict[str, object]
    ) -> None:
        """Durably record a pending or completed managed raw copy."""
        copy_id = record.get("copy_id")
        digest = record.get("digest")
        run_id = record.get("run_id")
        destination = record.get("destination")
        status = record.get("status")
        created_at = record.get("created_at")
        removed_at = record.get("removed_at")
        if not all(
            isinstance(value, str)
            for value in (
                copy_id,
                digest,
                run_id,
                destination,
                status,
                created_at,
            )
        ):
            raise RawEvidenceMismatchError("Invalid managed raw copy evidence")
        if status not in {"pending", "complete", "rollback_pending"}:
            raise RawEvidenceMismatchError(
                f"Invalid publication status for managed copy {copy_id}"
            )
        if removed_at is not None:
            raise RawEvidenceMismatchError(
                f"Cannot republish removed managed copy {copy_id}"
            )
        try:
            parse_utc_timestamp(created_at)
        except InvalidRunEndTimeError as error:
            raise RawEvidenceMismatchError(
                f"Invalid creation time for managed raw copy {copy_id}"
            ) from error
        with self._connect() as database, database:
            database.execute("BEGIN IMMEDIATE")
            existing = database.execute(
                "SELECT digest, run_id, destination, status, created_at, "
                "removed_at FROM raw_copies "
                "WHERE copy_id = ?",
                (copy_id,),
            ).fetchone()
            if existing is not None and (
                existing["digest"] != digest
                or existing["run_id"] != run_id
                or existing["destination"] != destination
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched evidence for managed raw copy {copy_id}"
                )
            if existing is not None and (
                existing["created_at"] != created_at
                or existing["removed_at"] is not None
                or existing["status"] not in {
                    "pending", "complete", "rollback_pending"
                }
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched lifecycle metadata for managed copy "
                    f"{copy_id}"
                )
            database.execute(
                """INSERT INTO raw_copies (
                    copy_id, digest, run_id, destination, status,
                    created_at, removed_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL)
                ON CONFLICT(copy_id) DO UPDATE SET
                    status = excluded.status""",
                (
                    copy_id,
                    digest,
                    run_id,
                    destination,
                    status,
                    created_at,
                ),
            )

    def _record_raw_cleanup(self, record: dict[str, object]) -> None:
        """Record cleanup intent and replay state in the audit store."""
        status = record.get("status")
        digest = record.get("digest")
        run_id = record.get("run_id")
        timestamp = record.get("timestamp")
        if not all(
            isinstance(value, str)
            for value in (status, digest, run_id, timestamp)
        ):
            raise RawEvidenceMismatchError("Invalid raw cleanup evidence")
        with self._connect() as database, database:
            database.execute("BEGIN IMMEDIATE")
            if status == "pending":
                database.execute(
                    "UPDATE raw_artifacts SET expired = 1 "
                    "WHERE digest = ?",
                    (digest,),
                )
                copy_ids = record.get("copy_ids", ())
                if isinstance(copy_ids, tuple) and copy_ids:
                    database.execute(
                        "UPDATE raw_copies SET status = 'pending_cleanup' "
                        "WHERE copy_id IN "
                        "("
                        + ",".join("?" for _ in copy_ids)
                        + ")",
                        tuple(copy_ids),
                    )
                database.execute(
                    """INSERT INTO raw_cleanup (
                        digest, run_id, status, timestamp
                    ) VALUES (?, ?, 'pending', ?)
                    ON CONFLICT(digest) DO UPDATE SET
                        status = 'pending',
                        timestamp = excluded.timestamp,
                        run_id = excluded.run_id""",
                    (digest, run_id, timestamp),
                )
            elif status == "copy_removed":
                copy_id = record.get("copy_id")
                if isinstance(copy_id, str):
                    database.execute(
                        "UPDATE raw_copies SET status = 'removed', "
                        "removed_at = ? WHERE copy_id = ?",
                        (timestamp, copy_id),
                    )
            elif status == "removed":
                database.execute(
                    "UPDATE raw_artifacts SET expired = 1, removed_at = ? "
                    "WHERE digest = ?",
                    (timestamp, digest),
                )
                database.execute(
                    """INSERT INTO raw_cleanup (
                        digest, run_id, status, timestamp
                    ) VALUES (?, ?, 'removed', ?)
                    ON CONFLICT(digest) DO UPDATE SET
                        status = 'removed',
                        timestamp = excluded.timestamp,
                        run_id = excluded.run_id""",
                    (digest, run_id, timestamp),
                )
            else:
                raise RawEvidenceMismatchError(
                    f"Unknown raw cleanup status: {status}"
                )

    def publish_raw(
        self,
        data: bytes,
        run_id: str,
        *,
        attempt_id: str | None = None,
        role: str | None = None,
        stream: str | None = None,
    ) -> str:
        """Publish raw log bytes and record their run evidence."""
        return self.artifacts.publish_raw(
            data,
            run_id,
            attempt_id=attempt_id,
            role=role,
            stream=stream,
        )

    publish_raw_log = publish_raw

    def register_raw_artifact(
        self,
        digest: str,
        run_id: str,
        *,
        attempt_id: str | None = None,
        role: str | None = None,
        stream: str | None = None,
    ) -> str:
        """Register a published artifact as run-bound raw-log evidence."""
        return self.artifacts.register_raw(
            digest,
            run_id,
            attempt_id=attempt_id,
            role=role,
            stream=stream,
        )

    register_raw_log = register_raw_artifact

    def read_raw(
        self,
        digest: str,
        run_id: str | None = None,
        attempt_id: str | None = None,
    ) -> bytes:
        """Read raw log bytes under lifecycle and evidence enforcement."""
        return self.artifacts.read_raw(
            digest,
            run_id=run_id,
            attempt_id=attempt_id,
        )

    read_raw_log = read_raw

    def copy_raw(
        self,
        digest: str,
        destination: Path | str | None = None,
        run_id: str | None = None,
        attempt_id: str | None = None,
    ) -> Path:
        """Create a private managed copy of an accessible raw log."""
        return self.artifacts.copy_raw(
            digest,
            destination,
            run_id=run_id,
            attempt_id=attempt_id,
        )

    copy_raw_log = copy_raw

    def cleanup_expired_raw_logs(
        self,
        now: object | None = None,
    ) -> tuple[str, ...]:
        """Replay cleanup and remove raw logs past 30 days after run end."""
        return self.artifacts.cleanup_expired_raw_logs(now)

    purge_expired_raw_logs = cleanup_expired_raw_logs
    expire_raw_logs = cleanup_expired_raw_logs

    def end_run(
        self,
        run_id: str,
        ended_at: datetime | str | None = None,
        *,
        end_time: datetime | str | None = None,
        expected_version: int | None = None,
        stage: str = "completed",
        command_id: str | None = None,
        actor: str = "runner",
        evidence: Sequence[str] = (),
    ) -> AuditEvent:
        """Durably end a run and start the 30-day raw-log boundary.

        Reopening or replaying the same end timestamp is idempotent. A later
        conflicting timestamp raises ``StateConflictError`` instead of
        rewriting the durable run history.
        """
        if (
            not isinstance(stage, str)
            or stage.strip().lower() not in _TERMINAL_RUN_STAGES
        ):
            raise RunLifecycleConflictError(
                f"Run end stage must be terminal: {stage!r}"
            )
        if ended_at is not None and end_time is not None:
            raise ValueError("Use one of ended_at or end_time")
        supplied = end_time if end_time is not None else ended_at
        normalized = utc_timestamp(supplied)
        normalized_end = parse_utc_timestamp(normalized)
        if normalized_end > datetime.now(UTC):
            raise InvalidRunEndTimeError(
                f"Run end time cannot be in the future: {normalized}"
            )
        state = self.get_state(run_id)
        if state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        if state.ended:
            with self.artifacts.lifecycle_lock() as registry:
                state = self.get_state(run_id)
                if state is None:
                    raise RunNotFoundError(f"Run does not exist: {run_id}")
                if state.ended:
                    self._sync_lifecycle_from_state_locked(
                        registry,
                        run_id,
                        state,
                    )
                    if state.ended_at is None:
                        raise InvalidRunEndTimeError(
                            f"Ended run {run_id} has no end time"
                        )
                    existing = utc_timestamp(state.ended_at)
                    parsed_existing = parse_utc_timestamp(existing)
                    if parsed_existing > datetime.now(UTC):
                        raise InvalidRunEndTimeError(
                            f"Ended run {run_id} has a future end time: "
                            f"{existing}"
                        )
                    if supplied is not None and existing != normalized:
                        raise StateConflictError(
                            f"Run {run_id} already ended at {existing}"
                        )
                    history = self.audit_events(run_id)
                    for event in reversed(history):
                        if event.event_type == "run_ended":
                            return event
                    raise StateConflictError(
                        f"Run {run_id} is ended without its audit event"
                    )
        version = state.version if expected_version is None else expected_version

        stable_command = (
            command_id
            if command_id is not None
            else f"end-run:{run_id}:{normalized}"
        )
        return self.transition(
            run_id,
            expected_version=version,
            stage=stage,
            command_id=stable_command,
            actor=actor,
            event_type="run_ended",
            evidence=evidence,
            ended=True,
            ended_at=normalized,
            resumable=False,
        )

    close_run = end_run
    mark_run_ended = end_run
    mark_run_complete = end_run

    def set_run_end_time(
        self,
        run_id: str,
        ended_at: datetime | str,
        **kwargs: object,
    ) -> AuditEvent:
        """Set an explicit normalized run end time as a run-ended transition."""
        return self.end_run(run_id, ended_at=ended_at, **kwargs)

    record_run_end = set_run_end_time

    def mark_run_resumable(
        self,
        run_id: str,
        *,
        expected_version: int | None = None,
        stage: str = "paused",
        command_id: str | None = None,
        actor: str = "runner",
        evidence: Sequence[str] = (),
    ) -> AuditEvent:
        """Mark an active run resumable without reopening an ended run."""
        state = self.get_state(run_id)
        if state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        if state.ended:
            raise RunLifecycleConflictError(
                f"Ended run {run_id} cannot become resumable"
            )
        version = state.version if expected_version is None else expected_version
        if state.resumable and not state.ended:
            with self.artifacts.lifecycle_lock() as registry:
                state = self.get_state(run_id)
                if state is None:
                    raise RunNotFoundError(f"Run does not exist: {run_id}")
                if state.ended:
                    raise RunLifecycleConflictError(
                        f"Ended run {run_id} cannot become resumable"
                    )
                if state.resumable:
                    self._sync_lifecycle_from_state_locked(
                        registry,
                        run_id,
                        state,
                    )
                    history = self.audit_events(run_id)
                    for event in reversed(history):
                        if event.event_type == "run_resumed":
                            return event
                version = (
                    state.version
                    if expected_version is None
                    else expected_version
                )
        stable_command = (
            command_id
            if command_id is not None
            else f"resume-run:{run_id}:{version + 1}"
        )
        return self.transition(
            run_id,
            expected_version=version,
            stage=stage,
            command_id=stable_command,
            actor=actor,
            event_type="run_resumed",
            evidence=evidence,
            ended=False,
            ended_at=None,
            resumable=True,
        )

    resume_run = mark_run_resumable
    pause_run = mark_run_resumable
    mark_run_stopped = mark_run_resumable

    def transition(
        self,
        run_id: str,
        *,
        expected_version: int,
        stage: str,
        command_id: str,
        actor: str,
        event_type: str,
        attempt_id: str | None = None,
        evidence: Sequence[str] = (),
        ended: bool | None = None,
        ended_at: datetime | str | None = None,
        resumable: bool | None = None,
    ) -> AuditEvent:
        """Commit a transition, optionally under the lifecycle/copy lock."""
        normalized_stage = stage.strip().lower()
        terminal_stage = normalized_stage in {
            "completed",
            "ended",
            "cancelled",
            "terminated",
        }
        resumable_stage = normalized_stage in {
            "paused",
            "waiting",
            "waiting_for_owner",
            "blocked",
            "stopped",
            "resumable",
            "failed",
        }
        lifecycle_change = (
            ended is not None
            or ended_at is not None
            or resumable is not None
            or terminal_stage
            or resumable_stage
        )
        if lifecycle_change:
            with self.artifacts.lifecycle_lock() as registry:
                self._sync_lifecycle_from_state_locked(registry, run_id)
                return self._transition_impl(
                    run_id,
                    expected_version=expected_version,
                    stage=stage,
                    command_id=command_id,
                    actor=actor,
                    event_type=event_type,
                    attempt_id=attempt_id,
                    evidence=evidence,
                    ended=ended,
                    ended_at=ended_at,
                    resumable=resumable,
                    _lifecycle_registry=registry,
                )
        return self._transition_impl(
            run_id,
            expected_version=expected_version,
            stage=stage,
            command_id=command_id,
            actor=actor,
            event_type=event_type,
            attempt_id=attempt_id,
            evidence=evidence,
            ended=ended,
            ended_at=ended_at,
            resumable=resumable,
            _lifecycle_registry=None,
        )

    def _sync_lifecycle_from_state_locked(
        self,
        registry: dict[str, object],
        run_id: str,
        state: RunState | None = None,
    ) -> None:
        """Repair the private lifecycle mirror from authoritative SQLite.

        Lifecycle state and its audit event commit together in SQLite. The
        JSON registry is a secondary replay index, so an interrupted mirror
        write is repaired before an idempotent retry or another transition.
        """
        authoritative = state if state is not None else self.get_state(run_id)
        if authoritative is None:
            return
        runs = registry.get("runs")
        if not isinstance(runs, dict):
            raise RawEvidenceMismatchError("Invalid raw-log run registry")
        sidecar = runs.get(run_id)
        if isinstance(sidecar, dict):
            if (
                sidecar.get("ended") == authoritative.ended
                and sidecar.get("ended_at") == authoritative.ended_at
                and sidecar.get("resumable") == authoritative.resumable
                and isinstance(sidecar.get("stage"), str)
                and sidecar["stage"].strip().lower()
                == authoritative.stage.strip().lower()
            ):
                return
        self.artifacts.set_run_lifecycle_locked(
            registry,
            run_id,
            ended=authoritative.ended,
            ended_at=authoritative.ended_at,
            resumable=authoritative.resumable,
            stage=authoritative.stage,
        )

    def _transition_impl(
        self,
        run_id: str,
        *,
        expected_version: int,
        stage: str,
        command_id: str,
        actor: str,
        event_type: str,
        attempt_id: str | None = None,
        evidence: Sequence[str] = (),
        ended: bool | None = None,
        ended_at: datetime | str | None = None,
        resumable: bool | None = None,
        _lifecycle_registry: dict[str, object] | None = None,
    ) -> AuditEvent:
        """Commit a state change and event. Version zero creates a run.

        ``expected_version`` is the version the caller last observed. Use
        zero for a new run. A stale version raises ``StateConflictError``.
        Command IDs are unique across runs, and an already committed command
        raises ``DuplicateCommandError``. Each evidence reference must be a
        verified digest in this store's published artifacts.

        The returned event describes the newly committed state. A failure
        during either database write rolls back both the state and event.
        """
        if expected_version < 0:
            raise ValueError("Expected state version must be nonnegative")
        if not all((run_id, stage, command_id, actor, event_type)):
            raise ValueError(
                "Run, stage, command, actor and event type are required"
            )
        digests = tuple(evidence)
        normalized_stage = stage.strip().lower()
        terminal_stage = normalized_stage in {
            "completed",
            "ended",
            "cancelled",
            "terminated",
        }
        resumable_stage = normalized_stage in {
            "paused",
            "waiting",
            "waiting_for_owner",
            "blocked",
            "stopped",
            "resumable",
            "failed",
        }
        if ended is True and not terminal_stage:
            raise RunLifecycleConflictError(
                f"Ended lifecycle requires a terminal stage: {stage}"
            )
        if ended_at is not None and not terminal_stage:
            raise RunLifecycleConflictError(
                f"End timestamp requires a terminal stage: {stage}"
            )
        if terminal_stage and (ended is False or resumable is True):
            raise RunLifecycleConflictError(
                f"Terminal stage {stage} contradicts resumable lifecycle flags"
            )
        if resumable_stage and (ended is True or ended_at is not None):
            raise RunLifecycleConflictError(
                f"Resumable stage {stage} contradicts ended lifecycle flags"
            )
        if resumable_stage and resumable is False:
            raise RunLifecycleConflictError(
                f"Resumable stage {stage} contradicts resumable=False"
            )
        lifecycle_changed = (
            ended is not None
            or ended_at is not None
            or resumable is not None
        )
        sync_lifecycle = lifecycle_changed or terminal_stage or resumable_stage
        lifecycle_ended = ended
        lifecycle_resumable = resumable
        lifecycle_ended_at = (
            utc_timestamp(ended_at) if ended_at is not None else None
        )
        if lifecycle_ended_at is not None:
            parsed_lifecycle_end = parse_utc_timestamp(lifecycle_ended_at)
            if parsed_lifecycle_end > datetime.now(UTC):
                raise InvalidRunEndTimeError(
                    f"Run end time cannot be in the future: "
                    f"{lifecycle_ended_at}"
                )
        if ended_at is not None:
            lifecycle_ended = True
            if resumable is None:
                lifecycle_resumable = False
        elif ended is True and lifecycle_ended_at is None:
            lifecycle_ended_at = utc_timestamp()
            if resumable is None:
                lifecycle_resumable = False
        elif ended is False:
            lifecycle_ended_at = None
            if resumable is None:
                lifecycle_resumable = True
        elif resumable is True:
            lifecycle_ended = False
            lifecycle_ended_at = None
        elif terminal_stage:
            lifecycle_ended = True
            lifecycle_ended_at = utc_timestamp()
            lifecycle_resumable = False
        elif resumable_stage:
            lifecycle_ended = False
            lifecycle_ended_at = None
            lifecycle_resumable = True
        with self._connect() as database, database:
            # Acquire the write reservation before checking the command and
            # version, so another writer cannot change them between checks.
            database.execute("BEGIN IMMEDIATE")
            duplicate = database.execute(
                "SELECT 1 FROM audit_events WHERE command_id = ?",
                (command_id,),
            ).fetchone()
            if duplicate is not None:
                raise DuplicateCommandError(f"Command committed: {command_id}")
            current = database.execute(
                """SELECT version, ended, ended_at, resumable, stage
                   FROM run_state WHERE run_id = ?""",
                (run_id,),
            ).fetchone()
            version = current["version"] if current is not None else 0
            if (
                current is not None
                and bool(current["ended"])
                and not terminal_stage
            ):
                raise RunLifecycleConflictError(
                    f"Ended run {run_id} must remain in a terminal stage"
                )
            if version != expected_version:
                raise StateConflictError(
                    f"Run {run_id} is at version {version}, "
                    f"expected {expected_version}"
                )
            if sync_lifecycle and current is not None:
                current_ended = bool(current["ended"])
                if current_ended and not terminal_stage:
                    raise RunLifecycleConflictError(
                        f"Ended run {run_id} must remain in a terminal stage"
                    )
                if lifecycle_ended is False or lifecycle_resumable is True:
                    if current_ended:
                        raise RunLifecycleConflictError(
                            f"Ended run {run_id} cannot become resumable"
                        )
                if lifecycle_ended is True and current_ended:
                    existing_end = current["ended_at"]
                    if ended_at is not None:
                        if existing_end is not None:
                            try:
                                existing_normalized = utc_timestamp(existing_end)
                            except InvalidRunEndTimeError:
                                raise
                            if existing_normalized != lifecycle_ended_at:
                                raise StateConflictError(
                                    f"Run {run_id} already ended at "
                                    f"{existing_normalized}"
                                )
                    elif existing_end is not None:
                        lifecycle_ended_at = utc_timestamp(existing_end)

                effective_ended = (
                    bool(lifecycle_ended)
                    if lifecycle_ended is not None
                    else current_ended
                )
                effective_resumable = (
                    bool(lifecycle_resumable)
                    if lifecycle_resumable is not None
                    else bool(current["resumable"])
                )
                effective_end = lifecycle_ended_at
                if not effective_ended and effective_resumable:
                    if effective_end is not None:
                        raise RawEvidenceMismatchError(
                            f"Active run {run_id} has a stale end time"
                        )
                elif effective_ended:
                    if effective_resumable:
                        raise RunLifecycleConflictError(
                            f"Run {run_id} is both ended and resumable"
                        )
                    if effective_end is None:
                        if current_ended and current["ended_at"] is not None:
                            effective_end = utc_timestamp(current["ended_at"])
                        else:
                            raise InvalidRunEndTimeError(
                                f"Ended run {run_id} has no end time"
                            )
                else:
                    raise RawEvidenceMismatchError(
                        f"Run {run_id} is neither active nor resumable"
                    )
            elif sync_lifecycle and current is None:
                effective_ended = bool(lifecycle_ended)
                effective_resumable = bool(lifecycle_resumable)
                if effective_ended:
                    if effective_resumable:
                        raise RunLifecycleConflictError(
                            f"Run {run_id} is both ended and resumable"
                        )
                    if lifecycle_ended_at is None:
                        raise InvalidRunEndTimeError(
                            f"Ended run {run_id} has no end time"
                        )
                elif not effective_resumable:
                    raise RawEvidenceMismatchError(
                        f"Run {run_id} is neither active nor resumable"
                    )
            # A committed event must reference published, verified bytes.
            for digest in digests:
                self.artifacts.verify(
                    digest,
                    run_id=run_id,
                    attempt_id=attempt_id,
                )

            event = AuditEvent(
                run_id=run_id,
                version=version + 1,
                stage=stage,
                command_id=command_id,
                actor=actor,
                event_type=event_type,
                timestamp=datetime.now(UTC).isoformat(),
                attempt_id=attempt_id,
                evidence=digests,
            )
            # Both writes remain in the transaction until the context exits.
            # Any exception causes SQLite to roll back the complete transition.
            if current is None:
                new_ended = bool(lifecycle_ended)
                new_resumable = (
                    bool(lifecycle_resumable)
                    if lifecycle_resumable is not None
                    else True
                )
                database.execute(
                    """INSERT INTO run_state (
                        run_id, version, stage, ended, ended_at, resumable
                    ) VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        event.run_id,
                        event.version,
                        event.stage,
                        int(new_ended),
                        lifecycle_ended_at if new_ended else None,
                        int(new_resumable),
                    ),
                )
            else:
                if lifecycle_ended is None:
                    new_ended = bool(current["ended"])
                else:
                    new_ended = bool(lifecycle_ended)
                if lifecycle_resumable is None:
                    new_resumable = bool(current["resumable"])
                else:
                    new_resumable = bool(lifecycle_resumable)
                if new_ended:
                    new_ended_at = lifecycle_ended_at or current["ended_at"]
                    if new_ended_at is None:
                        new_ended_at = utc_timestamp()
                    new_resumable = False
                else:
                    new_ended_at = None
                database.execute(
                    """UPDATE run_state
                       SET version = ?, stage = ?, ended = ?, ended_at = ?,
                           resumable = ?
                       WHERE run_id = ?""",
                    (
                        event.version,
                        event.stage,
                        int(new_ended),
                        new_ended_at,
                        int(new_resumable),
                        event.run_id,
                    ),
                )
            database.execute(
                """INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor, event_type,
                    timestamp, attempt_id, evidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event.run_id, event.version, event.stage, event.command_id,
                    event.actor, event.event_type, event.timestamp,
                    event.attempt_id, json.dumps(event.evidence),
                ),
            )
        committed_state = self.get_state(run_id)
        if sync_lifecycle and committed_state is not None:
            lifecycle_args = {
                "ended": committed_state.ended,
                "ended_at": committed_state.ended_at,
                "resumable": committed_state.resumable,
                "stage": committed_state.stage,
            }
            if _lifecycle_registry is not None:
                self.artifacts.set_run_lifecycle_locked(
                    _lifecycle_registry,
                    run_id,
                    **lifecycle_args,
                )
            else:
                self.artifacts.set_run_lifecycle(
                    run_id,
                    **lifecycle_args,
                )
        return event

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open an existing database with explicit transaction control."""
        _register_anchored_vfs()
        descriptor = os.open(
            "state.sqlite3", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=self._directory_fd,
        )
        try:
            metadata = os.fstat(descriptor)
            if (
                not stat.S_ISREG(metadata.st_mode)
                or metadata.st_nlink != 1
                or (metadata.st_dev, metadata.st_ino) != self._database_identity
            ):
                raise PermissionError(f"Invalid state database: {self._database}")
            _require_private(self._database, metadata)
            uri = (
                f"file:/proc/self/fd/{self._directory_fd}/state.sqlite3"
                f"?mode=rw&vfs={_VFS_NAME.decode('ascii')}"
                f"&peach_fd={descriptor}"
            )
            connection = sqlite3.connect(uri, uri=True, isolation_level=None)
            with closing(connection) as database:
                database.row_factory = sqlite3.Row
                opened_path = database.execute("PRAGMA database_list").fetchone()[2]
                opened_metadata = os.stat(opened_path, follow_symlinks=False)
                if (opened_metadata.st_dev, opened_metadata.st_ino) != (
                    self._database_identity
                ):
                    raise PermissionError(
                        f"State database changed during opening: {self._database}"
                    )
                database.execute("PRAGMA synchronous = EXTRA")
                database.execute("PRAGMA foreign_keys = ON")
                yield database
        finally:
            os.close(descriptor)

    def _initialize(self) -> None:
        """Create the initial schema or reject an unsupported version."""
        with self._connect() as database:
            version_query = "PRAGMA user_version"
            version = database.execute(version_query).fetchone()[0]
            if version == 0:
                with database:
                    database.execute("BEGIN IMMEDIATE")
                    # Another initializer may have created the schema while
                    # this connection waited for the write reservation.
                    version = database.execute(version_query).fetchone()[0]
                    if version == 0:
                        self._create_schema(database)
                        version = _SCHEMA_VERSION
            if version == 1:
                with database:
                    database.execute("BEGIN IMMEDIATE")
                    version = database.execute(version_query).fetchone()[0]
                    if version == 1:
                        self._migrate_schema_v1(database)
                        version = _SCHEMA_VERSION
            if version != _SCHEMA_VERSION:
                raise RuntimeError(
                    f"Unsupported state schema version {version}"
                )

    def _migrate_schema_v1(self, database: sqlite3.Connection) -> None:
        """Replay-safe migration from state schema version one."""
        columns = {
            row["name"]
            for row in database.execute("PRAGMA table_info(run_state)")
        }
        if "ended" not in columns:
            database.execute(
                """ALTER TABLE run_state
                   ADD COLUMN ended INTEGER NOT NULL DEFAULT 0
                   CHECK (ended IN (0, 1))"""
            )
        if "ended_at" not in columns:
            database.execute(
                "ALTER TABLE run_state ADD COLUMN ended_at TEXT"
            )
        if "resumable" not in columns:
            database.execute(
                """ALTER TABLE run_state
                   ADD COLUMN resumable INTEGER NOT NULL DEFAULT 1
                   CHECK (resumable IN (0, 1))"""
            )
        database.execute(
            """CREATE TABLE IF NOT EXISTS raw_artifacts (
                digest TEXT PRIMARY KEY NOT NULL,
                run_id TEXT NOT NULL,
                attempt_id TEXT,
                role TEXT,
                stream TEXT,
                published_at TEXT NOT NULL,
                expired INTEGER NOT NULL DEFAULT 0
                    CHECK (expired IN (0, 1)),
                removed_at TEXT
            )"""
        )
        database.execute(
            """CREATE TABLE IF NOT EXISTS raw_copies (
                copy_id TEXT PRIMARY KEY NOT NULL,
                digest TEXT NOT NULL,
                run_id TEXT NOT NULL,
                destination TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                removed_at TEXT
            )"""
        )
        database.execute(
            """CREATE TABLE IF NOT EXISTS raw_cleanup (
                digest TEXT PRIMARY KEY NOT NULL,
                run_id TEXT NOT NULL,
                status TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )"""
        )
        run_rows = database.execute(
            "SELECT run_id, stage FROM run_state"
        ).fetchall()
        for run_row in run_rows:
            run_id = run_row["run_id"]
            current_stage = str(run_row["stage"]).strip().lower()
            terminal = current_stage in _TERMINAL_RUN_STAGES

            event_rows = database.execute(
                """SELECT stage, event_type, timestamp
                   FROM audit_events
                   WHERE run_id = ?
                   ORDER BY version DESC""",
                (run_id,),
            ).fetchall()
            terminal_event_rows: list[sqlite3.Row] = []
            latest_event_is_terminal = False
            if event_rows:
                latest_event = event_rows[0]
                latest_stage = str(latest_event["stage"]).strip().lower()
                latest_event_type = str(
                    latest_event["event_type"]
                ).strip().lower()
                latest_event_is_terminal = (
                    latest_stage in _TERMINAL_RUN_STAGES
                    or latest_event_type in _TERMINAL_RUN_EVENTS
                )
                terminal = terminal or latest_event_is_terminal

                terminal_event_rows = [
                    event_row
                    for event_row in event_rows
                    if (
                        str(event_row["stage"]).strip().lower()
                        in _TERMINAL_RUN_STAGES
                        or str(event_row["event_type"]).strip().lower()
                        in _TERMINAL_RUN_EVENTS
                    )
                ]
                if terminal_event_rows:
                    terminal = True

            normalized_end: str | None = None
            migration_stage = current_stage
            if terminal:
                if terminal_event_rows:
                    authoritative = terminal_event_rows[0]
                    event_stage = str(
                        authoritative["stage"]
                    ).strip().lower()
                    event_type = str(
                        authoritative["event_type"]
                    ).strip().lower()
                    if event_stage in _TERMINAL_RUN_STAGES:
                        migration_stage = event_stage
                    else:
                        migration_stage = {
                            "run_completed": "completed",
                            "run_ended": "ended",
                            "run_cancelled": "cancelled",
                            "run_terminated": "terminated",
                        }.get(event_type, "completed")
                    timestamp = authoritative["timestamp"]
                    if isinstance(timestamp, str) and timestamp:
                        try:
                            parsed = parse_utc_timestamp(timestamp)
                        except InvalidRunEndTimeError:
                            parsed = None
                        if parsed is not None:
                            if parsed > datetime.now(UTC):
                                parsed = None
                            else:
                                normalized_end = parsed.isoformat()
                elif current_stage in _TERMINAL_RUN_STAGES:
                    migration_stage = current_stage
                database.execute(
                    """UPDATE run_state
                       SET stage = ?, ended = 1, ended_at = ?,
                           resumable = 0
                       WHERE run_id = ?""",
                    (migration_stage, normalized_end, run_id),
                )
            else:
                database.execute(
                    """UPDATE run_state
                       SET ended = 0, ended_at = NULL, resumable = 1
                       WHERE run_id = ?""",
                    (run_id,),
                )
        database.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    def _create_schema(self, database: sqlite3.Connection) -> None:
        """Create version two inside the caller's transaction."""
        existing = database.execute(
            "SELECT 1 FROM sqlite_schema LIMIT 1"
        ).fetchone()
        if existing is not None:
            raise RuntimeError("Cannot initialize nonempty unversioned state")
        # The current state is separate from the ordered event history.
        database.execute(
            """CREATE TABLE run_state (
                run_id TEXT PRIMARY KEY NOT NULL,
                version INTEGER NOT NULL CHECK (version > 0),
                stage TEXT NOT NULL,
                ended INTEGER NOT NULL DEFAULT 0 CHECK (ended IN (0, 1)),
                ended_at TEXT,
                resumable INTEGER NOT NULL DEFAULT 1
                    CHECK (resumable IN (0, 1))
            )"""
        )
        database.execute(
            """CREATE TABLE audit_events (
                run_id TEXT NOT NULL REFERENCES run_state (run_id),
                version INTEGER NOT NULL CHECK (version > 0),
                stage TEXT NOT NULL,
                command_id TEXT NOT NULL UNIQUE,
                actor TEXT NOT NULL,
                event_type TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                attempt_id TEXT,
                evidence TEXT NOT NULL,
                PRIMARY KEY (run_id, version)
            )"""
        )
        database.execute(
            """CREATE TABLE raw_artifacts (
                digest TEXT PRIMARY KEY NOT NULL,
                run_id TEXT NOT NULL,
                attempt_id TEXT,
                role TEXT,
                stream TEXT,
                published_at TEXT NOT NULL,
                expired INTEGER NOT NULL DEFAULT 0
                    CHECK (expired IN (0, 1)),
                removed_at TEXT
            )"""
        )
        database.execute(
            """CREATE TABLE raw_copies (
                copy_id TEXT PRIMARY KEY NOT NULL,
                digest TEXT NOT NULL,
                run_id TEXT NOT NULL,
                destination TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                removed_at TEXT
            )"""
        )
        database.execute(
            """CREATE TABLE raw_cleanup (
                digest TEXT PRIMARY KEY NOT NULL,
                run_id TEXT NOT NULL,
                status TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )"""
        )
        # Store the version in the same transaction as the schema creation.
        database.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
