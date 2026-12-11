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
from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType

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


_SCHEMA_VERSION = 3
_VFS_NAME = b"peach-anchored-v1"
_RUN_PLAN_BINDING_FORMAT = "peach-run-plan-binding-1"
_HELD_RUN_STAGES = frozenset(
    {
        "paused",
        "waiting",
        "waiting_for_owner",
        "blocked",
        "stopped",
        "failed",
        "resumable",
    }
)
_ACTIVE_RESUME_STAGES = frozenset(
    {
        "ready",
        "implementing",
        "self_review",
        "testing",
        "evaluating",
        "reviewed",
        "fix_required",
        "step_accepted",
    }
)
_DECISION_LIFECYCLE_TRANSITIONS = MappingProxyType(
    {
        "coder_attempt_started": (
            "implementing",
            frozenset({"ready", "fix_required", "step_accepted"}),
        ),
        "coder_handback": ("self_review", frozenset({"implementing"})),
        "coder_handback_reused": ("self_review", frozenset({"ready"})),
        "self_review_clear": ("testing", frozenset({"self_review"})),
        "self_review_findings": ("fix_required", frozenset({"self_review"})),
        "checks_passed": ("ready", frozenset({"testing"})),
        "checks_failed": ("fix_required", frozenset({"testing"})),
        "repair_context_saved": (
            "fix_required",
            frozenset({"fix_required"}),
        ),
        "handover_confirmed": (
            "step_accepted",
            frozenset({"step_accepted"}),
        ),
        "plan_final_checks_failed": (
            "step_accepted",
            frozenset({"step_accepted"}),
        ),
        "plan_final_checks_passed": (
            "step_accepted",
            frozenset({"step_accepted"}),
        ),
        "evaluation_started": (
            "evaluating",
            frozenset({"ready", "fix_required", "step_accepted"}),
        ),
        "review_recorded": ("reviewed", frozenset({"evaluating", "reviewed"})),
        "coder_dispute_submitted": ("reviewed", frozenset({"reviewed"})),
        "dispute_review_recorded": ("reviewed", frozenset({"reviewed"})),
        "step_rejected": ("fix_required", frozenset({"evaluating", "reviewed"})),
        "step_accepted_pass": ("step_accepted", frozenset({"reviewed"})),
        "step_accepted_by_owner": ("step_accepted", frozenset({"reviewed"})),
    }
)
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
            "open",
            "delete",
            "access",
            "full_path",
            "dlopen",
            "dlerror",
            "dlsym",
            "dlclose",
            "randomness",
            "sleep",
            "current_time",
            "last_error",
            "current_time64",
            "set_syscall",
            "get_syscall",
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
            ctypes.POINTER(_SqliteVfs),
            ctypes.c_int,
        ]
        library.sqlite3_vfs_register.restype = ctypes.c_int
        library.sqlite3_uri_parameter.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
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
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
        )
        full_type = ctypes.CFUNCTYPE(
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_void_p,
        )
        original_open = open_type(vfs.open)

        @open_type
        def open_no_follow(vfs_ptr, name, file_ptr, flags, out_flags):
            result = original_open(
                vfs_ptr, name, file_ptr, flags | 0x01000000, out_flags
            )
            if result != 0 or not flags & 0x00000100:
                return result
            opened = ctypes.cast(file_ptr, ctypes.POINTER(_UnixSqliteFile)).contents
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
                if (expected.st_dev, expected.st_ino) != (actual.st_dev, actual.st_ino):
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
                or not re.fullmatch(rb"/proc/self/fd/[0-9]+/state\.sqlite3", name)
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
                        "state.sqlite3",
                        os.O_RDWR | os.O_CREAT | os.O_EXCL,
                        0o600,
                        dir_fd=root,
                    )
                    try:
                        other_fd = os.open(
                            "other.sqlite3",
                            os.O_RDWR | os.O_CREAT | os.O_EXCL,
                            0o600,
                            dir_fd=root,
                        )
                        try:
                            uri = (
                                f"file:/proc/self/fd/{root}/state.sqlite3"
                                f"?mode=rw&vfs={_VFS_NAME.decode('ascii')}"
                                f"&peach_fd="
                            )
                            with closing(
                                sqlite3.connect(uri + str(database_fd), uri=True)
                            ):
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
            library,
            vfs,
            original_open,
            open_no_follow,
            anchored_full_path,
        )


_TERMINAL_RUN_STAGES = frozenset({"completed", "ended", "cancelled", "terminated"})
_TERMINAL_RUN_EVENTS = frozenset(
    {
        "run_completed",
        "run_ended",
        "run_cancelled",
        "run_terminated",
    }
)


def _reject_duplicate_json_keys(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    """Reject JSON objects that repeat a key instead of keeping its last value.

    Run-start evidence decides whether final-report validation is mandatory,
    so duplicate keys must not make that decision parser-dependent.
    """
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key}")
        result[key] = value
    return result


def _reject_nonstandard_json_constant(value: str) -> None:
    """Reject NaN and infinities, which Python accepts outside standard JSON."""
    raise ValueError(f"Nonstandard JSON constant: {value}")


def _read_run_start_bindings(
    artifacts: ArtifactStore,
    references: Sequence[str],
) -> tuple[tuple[str, bytes, dict[str, object]], ...]:
    """Strictly scan every run-start reference and retain plan bindings.

    Completion and public report replay must inspect the same complete set of
    references. Otherwise an unreadable extra reference or a binding hidden
    beside ordinary metadata could make the two boundaries disagree.

    Args:
        artifacts: The artifact store attached to the run lifecycle.
        references: All evidence digests on the canonical ``run_started``
            event, in their recorded order.

    Returns:
        Each plan-binding digest, its exact bytes, and its parsed object.
        Readable non-binding values are checked and discarded as they are
        scanned, so large metadata artifacts do not accumulate in memory.

    Raises:
        RunLifecycleConflictError: A reference is unavailable, malformed,
            duplicated-key, nonstandard JSON, or too deeply nested to parse.
    """
    binding_records: list[tuple[str, bytes, dict[str, object]]] = []
    for reference in references:
        try:
            encoded = artifacts.read(reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunLifecycleConflictError(
                "A run-start evidence reference is unavailable; completion "
                "cannot determine whether a final report is required"
            ) from error
        try:
            document = json.loads(
                encoded,
                object_pairs_hook=_reject_duplicate_json_keys,
                parse_constant=_reject_nonstandard_json_constant,
            )
        except (RecursionError, TypeError, ValueError) as error:
            raise RunLifecycleConflictError(
                "A run-start evidence reference is corrupt; completion "
                "cannot determine whether a final report is required"
            ) from error
        if (
            isinstance(document, dict)
            and document.get("format") == _RUN_PLAN_BINDING_FORMAT
        ):
            binding_records.append((reference, encoded, document))
    return tuple(binding_records)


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


def _require_canonical_stage(stage: str) -> str:
    """Require lifecycle stages to be trimmed lowercase strings."""
    if not isinstance(stage, str) or not stage or stage != stage.strip().lower():
        raise RunLifecycleConflictError(
            "Lifecycle stages must be canonical lowercase strings"
        )
    return stage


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


@dataclass(frozen=True)
class _PlanCompletionAuthorization:
    """In-process Runner capability for one locked plan-completion commit."""

    store_secret: object
    run_id: str
    expected_version: int
    actor: str
    report_digest: str
    verify_live_state: Callable[[], None]


@dataclass(frozen=True)
class _FinalCheckAuthorization:
    """In-process Runner capability for one durable successful final check."""

    store_secret: object
    run_id: str
    expected_version: int
    actor: str
    attempt_id: str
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
        self._directory_finalizer = weakref.finalize(self, os.close, self._directory_fd)
        # Open the root first so a later path substitution cannot redirect
        # database creation or validation to a different directory.
        descriptor = os.open(
            "state.sqlite3",
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
            0o600,
            dir_fd=self._directory_fd,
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
        self._plan_completion_secret = object()
        self._final_check_secret = object()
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
        stage = _require_canonical_stage(row["stage"])
        return RunState(
            run_id=row["run_id"],
            version=row["version"],
            stage=stage,
            ended=bool(row["ended"]),
            ended_at=row["ended_at"],
            resumable=bool(row["resumable"]),
        )

    def _was_legacy_completed_run_migrated(self, run_id: str) -> bool:
        """Return whether v1 migration preserved this completion as legacy.

        A migrated completion remains visible in lifecycle state for
        compatibility. Its report can load only when public validation also
        finds matching accepted-step events in the retained audit history.
        """
        with self._connect() as database:
            row = database.execute(
                "SELECT 1 FROM legacy_unverified_completions WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        return row is not None

    def audit_events(self, run_id: str) -> tuple[AuditEvent, ...]:
        """Read committed events in version order, or an empty tuple.

        Raises:
            RunLifecycleConflictError: If retained evidence JSON is malformed,
                non-standard, or not a list of string references.
        """
        with self._connect() as database:
            rows = database.execute(
                "SELECT * FROM audit_events WHERE run_id = ? ORDER BY version",
                (run_id,),
            ).fetchall()
        events = []
        for row in rows:
            fields = dict(row)
            # SQLite stores references as JSON; expose an immutable tuple.
            try:
                evidence = json.loads(
                    fields["evidence"],
                    object_pairs_hook=_reject_duplicate_json_keys,
                    parse_constant=_reject_nonstandard_json_constant,
                )
            except (RecursionError, TypeError, ValueError) as error:
                raise RunLifecycleConflictError(
                    "Audit event evidence JSON is malformed"
                ) from error
            if not isinstance(evidence, list) or any(
                not isinstance(reference, str) for reference in evidence
            ):
                raise RunLifecycleConflictError(
                    "Audit event evidence must be a list of references"
                )
            fields["evidence"] = tuple(evidence)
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

    def _register_raw_artifact_record(self, record: dict[str, object]) -> None:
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
                "SELECT run_id, attempt_id FROM raw_artifacts WHERE digest = ?",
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

    def _register_raw_copy_record(self, record: dict[str, object]) -> None:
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
                or existing["status"] not in {"pending", "complete", "rollback_pending"}
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched lifecycle metadata for managed copy {copy_id}"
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
            isinstance(value, str) for value in (status, digest, run_id, timestamp)
        ):
            raise RawEvidenceMismatchError("Invalid raw cleanup evidence")
        with self._connect() as database, database:
            database.execute("BEGIN IMMEDIATE")
            if status == "pending":
                database.execute(
                    "UPDATE raw_artifacts SET expired = 1 WHERE digest = ?",
                    (digest,),
                )
                copy_ids = record.get("copy_ids", ())
                if isinstance(copy_ids, tuple) and copy_ids:
                    database.execute(
                        "UPDATE raw_copies SET status = 'pending_cleanup' "
                        "WHERE copy_id IN "
                        "(" + ",".join("?" for _ in copy_ids) + ")",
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
                raise RawEvidenceMismatchError(f"Unknown raw cleanup status: {status}")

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
        _completion_authorization: _PlanCompletionAuthorization | None = None,
    ) -> AuditEvent:
        """Durably end a run and start the 30-day raw-log boundary.

        Reopening or replaying the same end timestamp is idempotent. A later
        conflicting timestamp raises ``StateConflictError`` instead of
        rewriting the durable run history.
        """
        stage = _require_canonical_stage(stage)
        if stage not in _TERMINAL_RUN_STAGES:
            raise RunLifecycleConflictError(
                f"Run end stage must be terminal: {stage!r}"
            )
        if ended_at is not None and end_time is not None:
            raise ValueError("Use one of ended_at or end_time")
        supplied = end_time if end_time is not None else ended_at
        normalized = utc_timestamp(supplied)
        evidence = tuple(evidence)
        normalized_end = parse_utc_timestamp(normalized)
        if normalized_end > datetime.now(UTC):
            raise InvalidRunEndTimeError(
                f"Run end time cannot be in the future: {normalized}"
            )
        state = self.get_state(run_id)
        if state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        history = self.audit_events(run_id)
        self._validate_lifecycle_source(run_id, state, history, actor)
        self._validate_completed_run_report(
            run_id,
            actor,
            stage,
            evidence,
            state=state,
            history=history,
        )

        if state.ended:
            with self.artifacts.lifecycle_lock() as registry:
                state = self.get_state(run_id)
                if state is None:
                    raise RunNotFoundError(f"Run does not exist: {run_id}")
                if state.ended:
                    if state.ended_at is None:
                        raise InvalidRunEndTimeError(
                            f"Ended run {run_id} has no end time"
                        )
                    existing = utc_timestamp(state.ended_at)
                    parsed_existing = parse_utc_timestamp(existing)
                    if parsed_existing > datetime.now(UTC):
                        raise InvalidRunEndTimeError(
                            f"Ended run {run_id} has a future end time: {existing}"
                        )
                    if supplied is not None and existing != normalized:
                        raise StateConflictError(
                            f"Run {run_id} already ended at {existing}"
                        )
                    history = self.audit_events(run_id)
                    self._validate_lifecycle_source(run_id, state, history, actor)
                    event = history[-1]
                    if event.event_type != "run_ended":
                        raise StateConflictError(
                            f"Run {run_id} is ended without a final run_ended event"
                        )
                    if event.stage != stage:
                        raise StateConflictError(
                            f"Run {run_id} already ended at stage {event.stage!r}"
                        )
                    if expected_version is not None and expected_version != (
                        event.version - 1
                    ):
                        raise StateConflictError(
                            f"Run {run_id} ended from version {event.version - 1}, "
                            f"not {expected_version}"
                        )
                    if command_id is not None and event.command_id != command_id:
                        raise StateConflictError(
                            f"Run {run_id} was ended by another command"
                        )
                    if event.evidence != evidence:
                        raise StateConflictError(
                            f"Run {run_id} end retry evidence differs from its "
                            "committed transition"
                        )
                    self._sync_lifecycle_from_state_locked(registry, run_id, state)
                    return event
        version = state.version if expected_version is None else expected_version

        stable_command = (
            command_id if command_id is not None else f"end-run:{run_id}:{normalized}"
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
            _completion_authorization=_completion_authorization,
        )

    def _authorize_plan_completion(
        self,
        run_id: str,
        *,
        expected_version: int,
        actor: str,
        report_digest: str,
        verify_live_state: Callable[[], None],
    ) -> _PlanCompletionAuthorization:
        """Issue a store-local capability after validating a live report.

        The capability is private to this open StateStore instance and binds
        the exact run version, actor, report and Runner-owned live-state check.
        It is used only by the completed-plan transition path; the latter
        invokes the callback after SQLite has verified its write version and
        evidence, immediately before the state and audit rows are committed.
        """
        if not callable(verify_live_state):
            raise TypeError("A live-state completion validator is required")
        if (
            not isinstance(report_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", report_digest) is None
        ):
            raise RunLifecycleConflictError("A sealed completion report is required")
        state = self.get_state(run_id)
        if state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        if state.ended or state.version != expected_version:
            raise StateConflictError(
                f"Run {run_id} changed before plan-completion authorization"
            )
        history = self.audit_events(run_id)
        self._validate_lifecycle_source(run_id, state, history, actor)
        plan_bound = self._validate_completed_run_report(
            run_id,
            actor,
            "completed",
            (report_digest,),
            state=state,
            history=history,
        )
        if not plan_bound:
            raise RunLifecycleConflictError(
                "A Runner plan-completion authorization requires a plan-bound run"
            )
        return _PlanCompletionAuthorization(
            self._plan_completion_secret,
            run_id,
            expected_version,
            actor,
            report_digest,
            verify_live_state,
        )

    def _authorize_final_check_attempt(
        self,
        run_id: str,
        *,
        expected_version: int,
        actor: str,
        attempt_id: str,
        evidence: Sequence[str],
    ) -> _FinalCheckAuthorization:
        """Issue a capability for the Runner's validated final-check result."""
        if not isinstance(attempt_id, str) or not attempt_id.strip():
            raise RunLifecycleConflictError("A final check attempt ID is required")
        references = tuple(evidence)
        if not references or any(
            not isinstance(reference, str)
            or re.fullmatch(r"[0-9a-f]{64}", reference) is None
            for reference in references
        ):
            raise RunLifecycleConflictError("Final check evidence is incomplete")
        state = self.get_state(run_id)
        if (
            state is None
            or state.ended
            or state.stage != "step_accepted"
            or state.version != expected_version
        ):
            raise StateConflictError(
                f"Run {run_id} changed before final-check authorization"
            )
        history = self.audit_events(run_id)
        self._validate_lifecycle_source(run_id, state, history, actor)
        for reference in references:
            self.artifacts.verify(reference, run_id=run_id, attempt_id=attempt_id)
        return _FinalCheckAuthorization(
            self._final_check_secret,
            run_id,
            expected_version,
            actor,
            attempt_id,
            references,
        )

    def _final_check_commit_guard(
        self,
        authorization: _FinalCheckAuthorization | None,
        *,
        run_id: str,
        expected_version: int,
        stage: str,
        actor: str,
        attempt_id: str | None,
        evidence: tuple[str, ...],
    ) -> Callable[[], None]:
        """Require a Runner capability matching the exact check audit event."""
        if (
            not isinstance(authorization, _FinalCheckAuthorization)
            or authorization.store_secret is not self._final_check_secret
            or authorization.run_id != run_id
            or authorization.expected_version != expected_version
            or authorization.actor != actor
            or authorization.attempt_id != attempt_id
            or authorization.evidence != evidence
            or stage != "step_accepted"
        ):
            raise RunLifecycleConflictError(
                "A successful final-check event requires current Runner authorization"
            )
        return lambda: None

    def _validate_completed_run_report(
        self,
        run_id: str,
        actor: str,
        stage: str,
        evidence: Sequence[str],
        *,
        state: RunState | None = None,
        history: tuple[AuditEvent, ...] | None = None,
    ) -> bool:
        """Replay required completion reports and return whether scope is bound."""
        if stage != "completed":
            return False
        current_state = state if state is not None else self.get_state(run_id)
        if current_state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        current_history = history if history is not None else self.audit_events(run_id)
        if current_history and actor != current_history[0].actor:
            # Preserve the terminal transaction's established actor failure
            # before doing more expensive report replay.
            return False
        accepted_events = tuple(
            event
            for event in current_history
            if event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
        )
        plan_bound_run = False
        if (
            current_history
            and current_history[0].event_type == "run_started"
            and current_history[0].evidence
        ):
            binding_records = _read_run_start_bindings(
                self.artifacts, current_history[0].evidence
            )
            if len(binding_records) > 1:
                raise RunLifecycleConflictError(
                    "Run-start evidence contains multiple plan bindings"
                )
            plan_bound_run = bool(binding_records)
        if stage == "completed" and (accepted_events or plan_bound_run):
            if len(evidence) != 1:
                raise RunLifecycleConflictError(
                    "A plan-bound run or run with accepted steps requires one "
                    "sealed final report before completion"
                )
            # Import lazily to keep the report and decision layers from forming
            # a module-import cycle with StateStore.
            from .report import (
                FinalReportError,
                validate_final_report_for_completion,
            )

            try:
                validate_final_report_for_completion(
                    self.artifacts,
                    self,
                    evidence[0],
                    run_id=run_id,
                    events=current_history,
                    run_state=current_state,
                )
            except FinalReportError as error:
                raise RunLifecycleConflictError(
                    "A run cannot complete without a report matching its full "
                    "accepted plan history"
                ) from error
            return True
        return False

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

    @staticmethod
    def _validate_lifecycle_source(
        run_id: str,
        state: RunState,
        history: tuple[AuditEvent, ...],
        actor: str,
    ) -> None:
        """Require a consistent event history and the original runner identity."""
        if (
            not history
            or history[0].event_type != "run_started"
            or history[0].version != 1
            or history[-1].version != state.version
            or history[-1].stage != state.stage
            or any(
                not isinstance(event.stage, str)
                or event.stage != event.stage.strip().lower()
                for event in history
            )
        ):
            raise RunLifecycleConflictError(
                f"Run {run_id} has an inconsistent lifecycle history"
            )
        if actor != history[0].actor:
            raise RunLifecycleConflictError(
                f"Lifecycle actor must match run_started actor {history[0].actor!r}"
            )
        latest = history[-1]
        terminal_history = (
            latest.stage in _TERMINAL_RUN_STAGES
            or latest.event_type in _TERMINAL_RUN_EVENTS
        )
        if state.ended:
            try:
                ended_at = (
                    parse_utc_timestamp(state.ended_at)
                    if state.ended_at is not None
                    else None
                )
            except InvalidRunEndTimeError as error:
                raise RunLifecycleConflictError(
                    f"Ended run {run_id} has an invalid authoritative end time"
                ) from error
            if (
                ended_at is None
                or ended_at > datetime.now(UTC)
                or state.resumable
                or not terminal_history
                or latest.event_type != "run_ended"
                or latest.stage not in _TERMINAL_RUN_STAGES
                or latest.timestamp != ended_at.isoformat()
                or state.ended_at != ended_at.isoformat()
            ):
                raise RunLifecycleConflictError(
                    f"Ended run {run_id} has contradictory lifecycle history"
                )
        elif state.ended_at is not None or not state.resumable or terminal_history:
            raise RunLifecycleConflictError(
                f"Active run {run_id} has contradictory lifecycle history"
            )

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
        """Move a run into a held stage without reopening an ended run.

        This is a pause/checkpoint operation only. Active stages can be
        restored only through :meth:`resume_run`, which verifies the current
        held state and commits a distinct active-resume transition.
        """
        stage = _require_canonical_stage(stage)
        if stage not in _HELD_RUN_STAGES:
            raise RunLifecycleConflictError(
                "A resumable checkpoint must use a held lifecycle stage"
            )
        evidence = tuple(evidence)
        state = self.get_state(run_id)
        if state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        self._validate_lifecycle_source(run_id, state, self.audit_events(run_id), actor)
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
                history = self.audit_events(run_id)
                self._validate_lifecycle_source(run_id, state, history, actor)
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
                    for event in reversed(history):
                        if (
                            event.event_type == "run_resumed"
                            and event.stage == stage
                            and event.version == state.version
                        ):
                            retry_version = (
                                event.version - 1
                                if expected_version is None
                                else expected_version
                            )
                            retry_command = (
                                command_id
                                if command_id is not None
                                else f"resume-run:{run_id}:{retry_version + 1}"
                            )
                            if (
                                retry_version == event.version - 1
                                and event.actor == actor
                                and event.command_id == retry_command
                                and event.evidence == evidence
                            ):
                                return event
                            raise StateConflictError(
                                f"Run {run_id} pause retry differs from its "
                                "committed transition"
                            )
                version = (
                    state.version if expected_version is None else expected_version
                )
        stable_command = (
            command_id
            if command_id is not None
            else f"resume-run:{run_id}:{version + 1}"
        )
        with self.artifacts.lifecycle_lock() as registry:
            self._sync_lifecycle_from_state_locked(registry, run_id)
            return self._transition_impl(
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
                _lifecycle_registry=registry,
                _held_pause_authorized=True,
            )

    def replace_held_checkpoint(
        self,
        run_id: str,
        *,
        expected_version: int,
        command_id: str,
        actor: str,
        evidence: Sequence[str],
    ) -> AuditEvent:
        """Append a replacement checkpoint while keeping a run held.

        This narrow lifecycle operation records newly verified reconciliation
        evidence, such as a plan-drift preview, without briefly making the
        run active. It is valid only for the exact current held state and
        appends another held ``run_resumed`` event so recovery gates can bind
        future decisions to the replacement checkpoint.
        """
        if type(expected_version) is not int or expected_version < 1:
            raise StateConflictError("Expected held checkpoint version is invalid")
        state = self.get_state(run_id)
        if (
            state is None
            or state.ended
            or not state.resumable
            or state.stage not in _HELD_RUN_STAGES
            or state.version != expected_version
        ):
            raise RunLifecycleConflictError(
                f"Run {run_id} has no matching held checkpoint to replace"
            )
        with self.artifacts.lifecycle_lock() as registry:
            self._sync_lifecycle_from_state_locked(registry, run_id)
            state = self.get_state(run_id)
            history = self.audit_events(run_id)
            if (
                state is None
                or state.ended
                or not state.resumable
                or state.version != expected_version
                or not history
                or history[0].event_type != "run_started"
                or history[0].actor != actor
                or history[-1].event_type != "run_resumed"
                or history[-1].stage != state.stage
                or history[-1].version != state.version
            ):
                raise RunLifecycleConflictError(
                    f"Run {run_id} held checkpoint history is not replaceable"
                )
            return self._transition_impl(
                run_id,
                expected_version=expected_version,
                stage=state.stage,
                command_id=command_id,
                actor=actor,
                event_type="run_resumed",
                evidence=evidence,
                ended=False,
                ended_at=None,
                resumable=True,
                _lifecycle_registry=registry,
                _held_pause_authorized=True,
            )

    def resume_run(
        self,
        run_id: str,
        *,
        expected_version: int,
        stage: str = "ready",
        command_id: str,
        actor: str = "runner",
        evidence: Sequence[str] = (),
    ) -> AuditEvent:
        """Persist a distinct transition from a held stage to active work.

        Resume requires the exact state version and an existing non-ended run
        currently in a held lifecycle stage. The target must equal the exact
        active stage persisted immediately before the held checkpoint. The
        resulting ``run_resumed`` event records that stage, so decision gates
        can distinguish a real resume from a resumable pause marker.

        Args:
            run_id: The run whose held state is being resumed.
            expected_version: The state version observed before resuming.
            stage: Active stage to restore after the durable resume event.
            command_id: Unique idempotency key for this resume transition.
            actor: Authenticated runner responsible for the resume.
            evidence: Optional durable evidence references for the transition.

        Returns:
            The committed ``run_resumed`` audit event.

        Raises:
            RunNotFoundError: If the run does not exist.
            RunLifecycleConflictError: If the run is ended, not held, or the
                requested stage differs from the persisted checkpoint.
            StateConflictError: If the state version changed before resuming.
        """
        stage = _require_canonical_stage(stage)
        state = self.get_state(run_id)
        if state is None:
            raise RunNotFoundError(f"Run does not exist: {run_id}")
        if state.version != expected_version:
            raise StateConflictError(
                f"Run {run_id} is at version {state.version}, "
                f"expected {expected_version}"
            )
        if state.ended:
            raise RunLifecycleConflictError(f"Ended run {run_id} cannot be resumed")
        if state.stage not in _HELD_RUN_STAGES:
            raise RunLifecycleConflictError(f"Run {run_id} is not in a held stage")
        if stage not in _ACTIVE_RESUME_STAGES:
            raise RunLifecycleConflictError(
                f"Resume target is not an active decision stage: {stage}"
            )
        with self.artifacts.lifecycle_lock() as registry:
            self._sync_lifecycle_from_state_locked(registry, run_id)
            history = self.audit_events(run_id)
            if (
                not history
                or history[0].event_type != "run_started"
                or history[-1].version != state.version
                or history[-1].stage != state.stage
            ):
                raise RunLifecycleConflictError(
                    "Run history does not match the held resume checkpoint"
                )
            if actor != history[0].actor:
                raise RunLifecycleConflictError(
                    "Only the configured runner may resume this run"
                )
            checkpoint_stage = next(
                (
                    event.stage
                    for event in reversed(history)
                    if event.stage in _ACTIVE_RESUME_STAGES
                ),
                None,
            )
            if stage != checkpoint_stage:
                raise RunLifecycleConflictError(
                    "Resume target does not match the persisted held checkpoint"
                )
            return self._transition_impl(
                run_id,
                expected_version=expected_version,
                stage=stage,
                command_id=command_id,
                actor=actor,
                event_type="run_resumed",
                evidence=evidence,
                ended=False,
                resumable=True,
                _lifecycle_registry=registry,
                _active_resume_authorized=True,
            )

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
        before_commit: Callable[[], None] | None = None,
        _completion_authorization: _PlanCompletionAuthorization | None = None,
        _final_check_authorization: _FinalCheckAuthorization | None = None,
    ) -> AuditEvent:
        """Commit a transition, optionally validating external state in SQLite.

        ``before_commit`` runs after version and evidence checks while the
        SQLite write transaction is open. Raising from it rolls back the state
        and audit event together.
        """
        if before_commit is not None and not callable(before_commit):
            raise TypeError("before_commit must be callable")
        stage = _require_canonical_stage(stage)
        normalized_stage = stage
        final_check_commit_guard: Callable[[], None] | None = None
        if event_type == "plan_final_checks_passed":
            final_check_commit_guard = self._final_check_commit_guard(
                _final_check_authorization,
                run_id=run_id,
                expected_version=expected_version,
                stage=stage,
                actor=actor,
                attempt_id=attempt_id,
                evidence=tuple(evidence),
            )
        elif _final_check_authorization is not None:
            raise RunLifecycleConflictError(
                "Final-check authorization applies only to a successful final check"
            )
        if event_type == "run_resumed" and normalized_stage in _ACTIVE_RESUME_STAGES:
            raise RunLifecycleConflictError(
                "Use resume_run to restore an active lifecycle stage"
            )
        if event_type == "run_resumed" and normalized_stage in _HELD_RUN_STAGES:
            raise RunLifecycleConflictError(
                "Use mark_run_resumable to record a held checkpoint"
            )
        if (
            event_type == "run_resumed"
            and normalized_stage not in _ACTIVE_RESUME_STAGES
        ):
            raise RunLifecycleConflictError(
                "A resume event must target an active stage or held checkpoint"
            )
        terminal_stage = normalized_stage in {
            "completed",
            "ended",
            "cancelled",
            "terminated",
        }
        if terminal_stage and event_type != "run_ended":
            raise RunLifecycleConflictError(
                "Terminal lifecycle stages must use the run_ended event"
            )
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
                completion_live_check: Callable[[], None] | None = None
                completion_report_check: Callable[[], None] | None = None
                if event_type == "run_ended" and normalized_stage == "completed":
                    state = self.get_state(run_id)
                    if state is None:
                        raise RunNotFoundError(f"Run does not exist: {run_id}")
                    history = self.audit_events(run_id)
                    plan_bound = self._validate_completed_run_report(
                        run_id,
                        actor,
                        normalized_stage,
                        evidence,
                        state=state,
                        history=history,
                    )
                    if plan_bound:
                        completion_live_check = self._completion_live_check(
                            _completion_authorization,
                            run_id=run_id,
                            expected_version=expected_version,
                            actor=actor,
                            evidence=evidence,
                        )
                        from .report import _load_final_report_document

                        completion_time = (
                            utc_timestamp(ended_at)
                            if ended_at is not None
                            else utc_timestamp()
                        )
                        try:
                            report = _load_final_report_document(
                                self.artifacts, evidence[0]
                            )
                        except ValueError as error:
                            raise RunLifecycleConflictError(
                                "A plan-bound completion report is unavailable"
                            ) from error
                        if report["completed_at"] != completion_time:
                            raise RunLifecycleConflictError(
                                "The report timestamp must match the terminal end time"
                            )

                        def revalidate_completion_report() -> None:
                            """Replay all report evidence at the SQLite boundary."""
                            self._validate_completed_run_report(
                                run_id,
                                actor,
                                normalized_stage,
                                evidence,
                                state=state,
                                history=history,
                            )
                            latest_report = _load_final_report_document(
                                self.artifacts, evidence[0]
                            )
                            if latest_report["completed_at"] != completion_time:
                                raise RunLifecycleConflictError(
                                    "The report timestamp changed before completion"
                                )

                        completion_report_check = revalidate_completion_report

                def validate_before_commit() -> None:
                    """Recheck caller and Runner proofs at the SQL boundary."""
                    if before_commit is not None:
                        before_commit()
                    if completion_live_check is not None:
                        completion_live_check()
                    if completion_report_check is not None:
                        completion_report_check()
                    if final_check_commit_guard is not None:
                        final_check_commit_guard()

                guarded_before_commit = (
                    validate_before_commit
                    if before_commit is not None
                    or completion_live_check is not None
                    or completion_report_check is not None
                    or final_check_commit_guard is not None
                    else None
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
                    before_commit=guarded_before_commit,
                    _lifecycle_registry=registry,
                )
        effective_before_commit = before_commit
        if final_check_commit_guard is not None:
            prior_before_commit = effective_before_commit

            def validate_final_check_before_commit() -> None:
                """Recheck the store-local final-check capability before write."""
                if prior_before_commit is not None:
                    prior_before_commit()
                final_check_commit_guard()

            effective_before_commit = validate_final_check_before_commit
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
            before_commit=effective_before_commit,
            _lifecycle_registry=None,
        )

    def _completion_live_check(
        self,
        authorization: _PlanCompletionAuthorization | None,
        *,
        run_id: str,
        expected_version: int,
        actor: str,
        evidence: Sequence[str],
    ) -> Callable[[], None]:
        """Require a capability matching this exact report transition."""
        if (
            not isinstance(authorization, _PlanCompletionAuthorization)
            or authorization.store_secret is not self._plan_completion_secret
            or authorization.run_id != run_id
            or authorization.expected_version != expected_version
            or authorization.actor != actor
            or len(evidence) != 1
            or authorization.report_digest != evidence[0]
            or not callable(authorization.verify_live_state)
        ):
            raise RunLifecycleConflictError(
                "A plan-bound run requires current Runner authorization to complete"
            )
        return authorization.verify_live_state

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
                and sidecar["stage"] == authoritative.stage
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
        before_commit: Callable[[], None] | None = None,
        _lifecycle_registry: dict[str, object] | None = None,
        _active_resume_authorized: bool = False,
        _held_pause_authorized: bool = False,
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
            raise ValueError("Run, stage, command, actor and event type are required")
        if before_commit is not None and not callable(before_commit):
            raise TypeError("before_commit must be callable")
        digests = tuple(evidence)
        stage = _require_canonical_stage(stage)
        normalized_stage = stage
        active_resume = (
            event_type == "run_resumed" and normalized_stage in _ACTIVE_RESUME_STAGES
        )
        held_pause = (
            event_type == "run_resumed" and normalized_stage in _HELD_RUN_STAGES
        )
        if event_type == "run_resumed" and not (active_resume or held_pause):
            raise RunLifecycleConflictError(
                "A resume event must target an active stage or held checkpoint"
            )
        if active_resume != _active_resume_authorized:
            raise RunLifecycleConflictError(
                "Active resume transitions must use StateStore.resume_run"
            )
        if held_pause != _held_pause_authorized:
            raise RunLifecycleConflictError(
                "Held checkpoints must use StateStore.mark_run_resumable"
            )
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
            ended is not None or ended_at is not None or resumable is not None
        )
        sync_lifecycle = lifecycle_changed or terminal_stage or resumable_stage
        lifecycle_ended = ended
        lifecycle_resumable = resumable
        lifecycle_ended_at = utc_timestamp(ended_at) if ended_at is not None else None
        if lifecycle_ended_at is not None:
            parsed_lifecycle_end = parse_utc_timestamp(lifecycle_ended_at)
            if parsed_lifecycle_end > datetime.now(UTC):
                raise InvalidRunEndTimeError(
                    f"Run end time cannot be in the future: {lifecycle_ended_at}"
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
        if event_type == "run_ended" and lifecycle_ended_at is None:
            raise InvalidRunEndTimeError(
                f"Run end event for {run_id} requires an authoritative timestamp"
            )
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
            current_stage = (
                _require_canonical_stage(current["stage"])
                if current is not None
                else None
            )
            if event_type == "run_ended":
                history = database.execute(
                    """SELECT version, stage, event_type, actor
                       FROM audit_events WHERE run_id = ? ORDER BY version""",
                    (run_id,),
                ).fetchall()
                if (
                    current is None
                    or bool(current["ended"])
                    or not history
                    or history[0]["version"] != 1
                    or history[0]["event_type"] != "run_started"
                    or tuple(row["version"] for row in history)
                    != tuple(range(1, len(history) + 1))
                    or history[-1]["version"] != current["version"]
                    or history[-1]["stage"] != current_stage
                    or current_stage in _TERMINAL_RUN_STAGES
                    or history[-1]["event_type"] in _TERMINAL_RUN_EVENTS
                ):
                    raise RunLifecycleConflictError(
                        f"Run {run_id} cannot end from an ended or inconsistent state"
                    )
                for row in history:
                    _require_canonical_stage(row["stage"])
                if actor != history[0]["actor"]:
                    raise RunLifecycleConflictError(
                        "Run end actor must match the durable run_started actor"
                    )
            if held_pause:
                history = database.execute(
                    """SELECT version, stage, event_type, actor
                       FROM audit_events WHERE run_id = ? ORDER BY version""",
                    (run_id,),
                ).fetchall()
                if (
                    current is None
                    or not history
                    or history[0]["version"] != 1
                    or history[0]["event_type"] != "run_started"
                    or tuple(row["version"] for row in history)
                    != tuple(range(1, len(history) + 1))
                    or history[-1]["version"] != current["version"]
                    or history[-1]["stage"] != current_stage
                ):
                    raise RunLifecycleConflictError(
                        f"Run {run_id} cannot pause from inconsistent history"
                    )
                for row in history:
                    _require_canonical_stage(row["stage"])
                if actor != history[0]["actor"]:
                    raise RunLifecycleConflictError(
                        "Pause actor must match the durable run_started actor"
                    )
            if current is not None and bool(current["ended"]) and not terminal_stage:
                raise RunLifecycleConflictError(
                    f"Ended run {run_id} must remain in a terminal stage"
                )
            if version != expected_version:
                raise StateConflictError(
                    f"Run {run_id} is at version {version}, expected {expected_version}"
                )
            decision_transition = _DECISION_LIFECYCLE_TRANSITIONS.get(event_type)
            if decision_transition is not None:
                expected_stage, allowed_sources = decision_transition
                if (
                    normalized_stage != expected_stage
                    or current_stage not in allowed_sources
                ):
                    raise RunLifecycleConflictError(
                        f"Decision event {event_type!r} cannot transition from "
                        f"{current_stage!r} to {normalized_stage!r}"
                    )
            if _active_resume_authorized and (
                current is None or current_stage not in _HELD_RUN_STAGES
            ):
                raise RunLifecycleConflictError(
                    "An active resume must follow a held lifecycle stage"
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
            if before_commit is not None:
                before_commit()

            event = AuditEvent(
                run_id=run_id,
                version=version + 1,
                stage=stage,
                command_id=command_id,
                actor=actor,
                event_type=event_type,
                timestamp=(
                    lifecycle_ended_at
                    if event_type == "run_ended"
                    else datetime.now(UTC).isoformat()
                ),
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
                    event.run_id,
                    event.version,
                    event.stage,
                    event.command_id,
                    event.actor,
                    event.event_type,
                    event.timestamp,
                    event.attempt_id,
                    json.dumps(event.evidence),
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
            "state.sqlite3",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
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
            if version == 2:
                with database:
                    database.execute("BEGIN IMMEDIATE")
                    version = database.execute(version_query).fetchone()[0]
                    if version == 2:
                        self._migrate_schema_v2(database)
                        version = _SCHEMA_VERSION
            if version != _SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported state schema version {version}")

    @staticmethod
    def _create_legacy_completion_table(database: sqlite3.Connection) -> None:
        """Create provenance storage for pre-report completed runs."""
        database.execute(
            """CREATE TABLE IF NOT EXISTS legacy_unverified_completions (
                run_id TEXT PRIMARY KEY NOT NULL
                    REFERENCES run_state (run_id),
                migrated_from INTEGER NOT NULL CHECK (migrated_from = 1)
            )"""
        )

    def _migrate_schema_v2(self, database: sqlite3.Connection) -> None:
        """Add legacy-completion provenance in schema version three."""
        self._create_legacy_completion_table(database)
        database.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    def _migrate_schema_v1(self, database: sqlite3.Connection) -> None:
        """Replay-safe migration from state schema version one."""
        columns = {
            row["name"] for row in database.execute("PRAGMA table_info(run_state)")
        }
        if "ended" not in columns:
            database.execute(
                """ALTER TABLE run_state
                   ADD COLUMN ended INTEGER NOT NULL DEFAULT 0
                   CHECK (ended IN (0, 1))"""
            )
        if "ended_at" not in columns:
            database.execute("ALTER TABLE run_state ADD COLUMN ended_at TEXT")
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
        self._create_legacy_completion_table(database)
        run_rows = database.execute(
            "SELECT run_id, version, stage FROM run_state"
        ).fetchall()
        for run_row in run_rows:
            run_id = run_row["run_id"]
            run_version = run_row["version"]
            current_stage = _require_canonical_stage(run_row["stage"])

            event_rows = database.execute(
                """SELECT version, stage, event_type, timestamp, actor
                   FROM audit_events
                   WHERE run_id = ?
                   ORDER BY version DESC""",
                (run_id,),
            ).fetchall()
            for event_row in event_rows:
                _require_canonical_stage(event_row["stage"])
            terminal_event_rows = [
                event_row
                for event_row in event_rows
                if (
                    event_row["stage"] in _TERMINAL_RUN_STAGES
                    or event_row["event_type"] in _TERMINAL_RUN_EVENTS
                )
            ]
            terminal = current_stage in _TERMINAL_RUN_STAGES
            if terminal or terminal_event_rows:
                if len(terminal_event_rows) != 1:
                    raise RunLifecycleConflictError(
                        f"Run {run_id} requires exactly one terminal audit event"
                    )
                authoritative = terminal_event_rows[0]
                event_stage = authoritative["stage"]
                event_type = authoritative["event_type"]
                expected_stage = {
                    "run_completed": "completed",
                    "run_ended": event_stage,
                    "run_cancelled": "cancelled",
                    "run_terminated": "terminated",
                }.get(event_type)
                if (
                    expected_stage not in _TERMINAL_RUN_STAGES
                    or event_stage != expected_stage
                    or current_stage != expected_stage
                    or authoritative["version"] != run_version
                    or not event_rows
                    or event_rows[0]["version"] != run_version
                    or tuple(row["version"] for row in reversed(event_rows))
                    != tuple(range(1, run_version + 1))
                ):
                    raise RunLifecycleConflictError(
                        f"Run {run_id} has inconsistent terminal audit evidence"
                    )
                start_events = [
                    row for row in event_rows if row["event_type"] == "run_started"
                ]
                if (
                    len(start_events) != 1
                    or start_events[0]["version"] != 1
                    or start_events[0]["stage"] != "ready"
                    or not start_events[0]["actor"]
                    or authoritative["actor"] != start_events[0]["actor"]
                ):
                    raise RunLifecycleConflictError(
                        f"Run {run_id} has inconsistent terminal actor history"
                    )
                try:
                    parsed_end = parse_utc_timestamp(authoritative["timestamp"])
                except InvalidRunEndTimeError as error:
                    raise InvalidRunEndTimeError(
                        f"Run {run_id} has no trustworthy terminal timestamp"
                    ) from error
                if parsed_end > datetime.now(UTC):
                    raise InvalidRunEndTimeError(
                        f"Run {run_id} has a future terminal timestamp"
                    )
                normalized_end = parsed_end.isoformat()
                migration_stage = expected_stage
                if migration_stage == "completed":
                    # Preserve the historical lifecycle state, but keep its
                    # completion from serving as current report authorization.
                    database.execute(
                        """INSERT OR IGNORE INTO legacy_unverified_completions
                           (run_id, migrated_from) VALUES (?, 1)""",
                        (run_id,),
                    )
                database.execute(
                    """UPDATE audit_events
                       SET stage = ?, event_type = 'run_ended', timestamp = ?
                       WHERE run_id = ? AND version = ?""",
                    (
                        migration_stage,
                        normalized_end,
                        run_id,
                        authoritative["version"],
                    ),
                )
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
        """Create version three inside the caller's transaction."""
        existing = database.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone()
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
        self._create_legacy_completion_table(database)
        # Store the version in the same transaction as the schema creation.
        database.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
