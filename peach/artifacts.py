"""Private, content-addressed storage for sealed workflow artifacts.

Published artifacts are named by the SHA-256 digest of their bytes. A
separate staging name keeps an interrupted write from appearing published.
"""

import hashlib
import json
import os
import re
import secrets
import stat
import threading
import weakref
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import BinaryIO, Callable

try:
    import fcntl
except ImportError:  # pragma: no cover - PEACH targets local Unix hosts
    fcntl = None


class ArtifactIntegrityError(ValueError):
    """A published artifact does not match its SHA-256 digest."""


class RawLogExpiredError(PermissionError):
    """A raw log is past the 30-day post-end retention boundary."""


class RawLogUnavailableError(FileNotFoundError):
    """A raw log record or its published bytes are unavailable."""


class InvalidRunEndTimeError(ValueError):
    """A run's durable end time is missing or cannot be parsed as UTC."""


class RawEvidenceMismatchError(ValueError):
    """Raw-log evidence belongs to another run or attempt."""


class RawLogRegistryError(RuntimeError):
    """A private raw-log or managed-copy registry cannot be trusted."""


class RawLogCleanupError(RuntimeError):
    """Expired raw-log cleanup could not be completed safely."""


class RunLifecycleConflictError(ValueError):
    """A lifecycle mutation would reopen or contradict a terminal run."""


# Explicit aliases keep lifecycle names readable at state and artifact boundaries.
RawArtifactExpiredError = RawLogExpiredError
ExpiredRawLogError = RawLogExpiredError
RunEndTimeError = InvalidRunEndTimeError
RunEvidenceMismatchError = RawEvidenceMismatchError
StaleRunEvidenceError = RawEvidenceMismatchError
RawArtifactMissingError = RawLogUnavailableError
RawLogCopyError = RawLogCleanupError


RAW_LOG_RETENTION_DAYS = 30
_RAW_REGISTRY_FORMAT = "peach-raw-log-registry-1"
_ISO_TIMESTAMP_WITH_ZONE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}"
    r"(?::\d{2}(?:\.\d{1,6})?)?"
    r"(?:Z|[+-]\d{2}:?\d{2})$"
)


@dataclass(frozen=True)
class RunLifecycle:
    """Durable run lifecycle facts used to protect and expire raw logs.

    ``ended`` is separate from ``resumable``: a paused or stopped run can
    remain resumable without an end timestamp, while a completed run has a
    validated UTC end timestamp and cannot be considered resumable.
    """

    run_id: str
    ended: bool = False
    ended_at: str | None = None
    resumable: bool = True
    stage: str = "active"

    @property
    def end_time(self) -> str | None:
        """Return the UTC end timestamp under a plan/readability alias."""
        return self.ended_at

    @property
    def is_resumable(self) -> bool:
        """Return whether the run's recovery state must remain protected."""
        return self.resumable


def utc_now() -> datetime:
    """Return the current timezone-aware UTC instant."""
    return datetime.now(UTC)


def utc_timestamp(value: datetime | str | None = None) -> str:
    """Normalize a datetime or ISO-8601 text value to a UTC timestamp.

    String inputs require an explicit UTC offset or ``Z`` suffix. Naive
    datetimes and date-only strings are rejected rather than guessed as UTC.
    Invalid text, booleans and unsupported values raise
    ``InvalidRunEndTimeError`` so cleanup never guesses about an end boundary.
    """
    if value is None:
        parsed = utc_now()
    elif isinstance(value, datetime):
        parsed = value
        if parsed.tzinfo is None:
            raise InvalidRunEndTimeError(
                f"Run end time must include a UTC offset: {value}"
            )
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise InvalidRunEndTimeError("Run end time is missing")
        if not _ISO_TIMESTAMP_WITH_ZONE_RE.fullmatch(text):
            raise InvalidRunEndTimeError(
                f"Run end time must include a time and UTC offset: {value}"
            )
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except (TypeError, ValueError) as error:
            raise InvalidRunEndTimeError(
                f"Invalid run end time: {value}"
            ) from error
        if parsed.tzinfo is None:
            raise InvalidRunEndTimeError(
                f"Run end time must include a UTC offset: {value}"
            )
    else:
        raise InvalidRunEndTimeError(
            f"Invalid run end time type: {type(value).__name__}"
        )
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise InvalidRunEndTimeError(
            f"Run end time must include a UTC offset: {value}"
        )
    return parsed.astimezone(UTC).isoformat()


def parse_utc_timestamp(value: str | datetime) -> datetime:
    """Parse a UTC timestamp and reject missing or malformed values."""
    normalized = utc_timestamp(value)
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise InvalidRunEndTimeError(f"Run end time has no UTC offset: {value}")
    return parsed.astimezone(UTC)


def _require_private(path: Path, metadata: os.stat_result) -> None:
    """Require ownership by the current user and no group or other access."""
    if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
        raise PermissionError(
            f"Storage must be private and owned by the current user: {path}"
        )


@contextmanager
def _duplicate_reader(descriptor: int) -> Iterator[BinaryIO]:
    """Read through a duplicate, including when wrapping the descriptor fails."""
    duplicate = os.dup(descriptor)
    try:
        reader = os.fdopen(duplicate, "rb")
        duplicate = -1
        with reader:
            yield reader
    finally:
        if duplicate >= 0:
            os.close(duplicate)


def _open_private_directory(directory: Path) -> tuple[Path, int]:
    """Create and open a private directory relative to its trusted parent."""
    directory = directory.absolute()
    parent = os.open(
        directory.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    )
    try:
        try:
            os.mkdir(directory.name, 0o700, dir_fd=parent)
        except FileExistsError:
            pass
        metadata = os.stat(directory.name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISDIR(metadata.st_mode):
            raise PermissionError(f"Storage must be a real directory: {directory}")
        _require_private(directory, metadata)
        descriptor = os.open(
            directory.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            dir_fd=parent,
        )
        try:
            opened = os.fstat(descriptor)
            if (opened.st_dev, opened.st_ino) != (metadata.st_dev, metadata.st_ino):
                raise PermissionError(f"Storage directory changed: {directory}")
            _require_private(directory, opened)
            os.fsync(parent)
            return directory, descriptor
        except BaseException:
            os.close(descriptor)
            raise
    finally:
        os.close(parent)


class ArtifactStore:
    """Store sealed bytes in a private directory with a trusted parent.

    Publication requires local filesystem support for hard links and
    directory syncing. Staging files are retained after interruption so a
    later reconciliation can examine them. Raw-log lifecycle metadata is kept
    in the private SQLite-backed state store when present, with an atomic
    private JSON registry as the replay and interruption recovery view.
    """

    def __init__(self, directory: Path, *, parent_fd: int | None = None) -> None:
        """Open or create the private artifact directory."""
        if parent_fd is None:
            self._directory, root_descriptor = _open_private_directory(directory)
        else:
            self._directory = directory.absolute()
            try:
                os.mkdir(directory.name, 0o700, dir_fd=parent_fd)
            except FileExistsError:
                pass
            try:
                root_descriptor = os.open(
                    directory.name,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                    dir_fd=parent_fd,
                )
            except OSError as error:
                raise PermissionError(
                    f"Could not safely open artifact directory: "
                    f"{self._directory}"
                ) from error
        try:
            root_metadata = os.fstat(root_descriptor)
            if not stat.S_ISDIR(root_metadata.st_mode):
                raise PermissionError(
                    f"Artifact storage must be a directory: "
                    f"{self._directory}"
                )
            _require_private(self._directory, root_metadata)
        except BaseException:
            os.close(root_descriptor)
            raise
        self._directory_fd = root_descriptor
        self._directory_finalizer = weakref.finalize(
            self,
            os.close,
            root_descriptor,
        )
        self._registry_path = self._directory / ".raw-log-registry.json"
        self._registry_lock_path = self._directory / ".raw-log-registry.lock"
        self._lifecycle_rlock = threading.RLock()
        self._lifecycle_resolver: (
            Callable[[str], RunLifecycle | dict[str, object] | None] | None
        ) = None

        self._raw_record_resolver: (
            Callable[[str], dict[str, object] | None] | None
        ) = None
        self._raw_list_resolver: (
            Callable[[], list[dict[str, object]]] | None
        ) = None
        self._raw_copy_list_resolver: (
            Callable[[], list[dict[str, object]]] | None
        ) = None
        self._run_lifecycle_list_resolver: (
            Callable[[], list[dict[str, object]]] | None
        ) = None
        self._raw_register_callback: (
            Callable[[dict[str, object]], None] | None
        ) = None
        self._raw_copy_register_callback: (
            Callable[[dict[str, object]], None] | None
        ) = None
        self._cleanup_record_callback: (
            Callable[[dict[str, object]], None] | None
        ) = None

    def _sync_root_directory(self) -> None:
        """Persist directory entries through the retained root descriptor."""
        os.fsync(self._directory_fd)

    def bind_lifecycle(
        self,
        *,
        lifecycle_resolver: Callable[
            [str], RunLifecycle | dict[str, object] | None
        ] | None = None,
        raw_record_resolver: (
            Callable[[str], dict[str, object] | None] | None
        ) = None,
        raw_list_resolver: (
            Callable[[], list[dict[str, object]]] | None
        ) = None,
        raw_copy_list_resolver: (
            Callable[[], list[dict[str, object]]] | None
        ) = None,
        run_lifecycle_list_resolver: (
            Callable[[], list[dict[str, object]]] | None
        ) = None,
        raw_register_callback: (
            Callable[[dict[str, object]], None] | None
        ) = None,
        raw_copy_register_callback: (
            Callable[[dict[str, object]], None] | None
        ) = None,
        cleanup_record_callback: (
            Callable[[dict[str, object]], None] | None
        ) = None,
    ) -> None:
        """Bind durable run, raw-record and cleanup callbacks.

        StateStore uses this binding to keep lifecycle decisions authoritative
        in SQLite. ArtifactStore also works standalone through its private
        JSON registry.
        """
        self._lifecycle_resolver = lifecycle_resolver
        self._raw_record_resolver = raw_record_resolver
        self._raw_list_resolver = raw_list_resolver
        self._raw_copy_list_resolver = raw_copy_list_resolver
        self._run_lifecycle_list_resolver = run_lifecycle_list_resolver
        self._raw_register_callback = raw_register_callback
        self._raw_copy_register_callback = raw_copy_register_callback
        self._cleanup_record_callback = cleanup_record_callback

    @staticmethod
    def _empty_registry() -> dict[str, object]:
        """Return a new empty raw-log registry."""
        return {
            "format": _RAW_REGISTRY_FORMAT,
            "records": {},
            "copies": {},
            "runs": {},
        }

    def _load_registry(self) -> dict[str, object]:
        """Load and validate the private replay registry."""
        try:
            descriptor = os.open(
                ".raw-log-registry.json",
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=self._directory_fd,
            )
        except FileNotFoundError:
            return self._empty_registry()
        except OSError as error:
            raise RawLogRegistryError(
                f"Could not safely open raw-log registry: "
                f"{self._registry_path}"
            ) from error
        try:
            metadata = os.fstat(descriptor)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise RawLogRegistryError(
                    f"Invalid raw-log registry: {self._registry_path}"
                )
            _require_private(self._registry_path, metadata)
            with _duplicate_reader(descriptor) as registry_file:
                raw = registry_file.read()
        except OSError as error:
            raise RawLogRegistryError(
                f"Could not read raw-log registry: {self._registry_path}"
            ) from error
        finally:
            os.close(descriptor)
        try:
            registry = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise RawLogRegistryError(
                f"Invalid raw-log registry JSON: {self._registry_path}"
            ) from error
        if (
            not isinstance(registry, dict)
            or registry.get("format") != _RAW_REGISTRY_FORMAT
            or not isinstance(registry.get("records"), dict)
            or not isinstance(registry.get("copies"), dict)
            or not isinstance(registry.get("runs"), dict)
        ):
            raise RawLogRegistryError(
                f"Invalid raw-log registry structure: {self._registry_path}"
            )
        return registry

    @contextmanager
    def _registry_lock(self) -> Iterator[dict[str, object]]:
        """Serialize atomic registry updates and replay reconciliation."""
        try:
            descriptor = os.open(
                ".raw-log-registry.lock",
                os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
                0o600,
                dir_fd=self._directory_fd,
            )
        except OSError as error:
            raise RawLogRegistryError(
                f"Could not open raw-log registry lock: "
                f"{self._registry_lock_path}"
            ) from error
        try:
            try:
                metadata = os.fstat(descriptor)
                if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                    raise RawLogRegistryError(
                        f"Invalid raw-log registry lock: "
                        f"{self._registry_lock_path}"
                    )
                _require_private(self._registry_lock_path, metadata)
                if fcntl is not None:
                    fcntl.flock(descriptor, fcntl.LOCK_EX)
                yield self._load_registry()
            finally:
                if fcntl is not None:
                    fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def _write_registry(self, registry: dict[str, object]) -> None:
        """Atomically persist and fsync a private registry update."""
        encoded = json.dumps(
            registry, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        staged_name = f".raw-registry-{secrets.token_hex(16)}"
        self._sync_root_directory()
        descriptor = os.open(
            staged_name,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW,
            0o600,
            dir_fd=self._directory_fd,
        )
        try:
            staged_file = os.fdopen(descriptor, "wb")
            descriptor = -1
            with staged_file:
                staged_file.write(encoded)
                staged_file.flush()
                os.fsync(staged_file.fileno())
        except BaseException as error:
            if descriptor >= 0:
                os.close(descriptor)
            try:
                os.unlink(staged_name, dir_fd=self._directory_fd)
            except FileNotFoundError:
                pass
            if not isinstance(error, OSError):
                raise
            raise RawLogRegistryError(
                f"Could not persist raw-log registry: {self._registry_path}"
            ) from error
        try:
            os.replace(
                staged_name,
                ".raw-log-registry.json",
                src_dir_fd=self._directory_fd,
                dst_dir_fd=self._directory_fd,
            )
        except OSError as error:
            try:
                os.unlink(staged_name, dir_fd=self._directory_fd)
            except FileNotFoundError:
                pass
            raise RawLogRegistryError(
                f"Could not persist raw-log registry: {self._registry_path}"
            ) from error
        self._sync_root_directory()

    def _update_registry(
        self,
        mutate: Callable[[dict[str, object]], None],
    ) -> dict[str, object]:
        """Load, mutate and atomically persist a registry under one lock."""
        with self._registry_lock() as registry:
            mutate(registry)
            self._write_registry(registry)
            return registry

    @contextmanager
    def lifecycle_lock(self) -> Iterator[dict[str, object]]:
        """Serialize lifecycle transitions, copy publication and cleanup."""
        with self._lifecycle_rlock:
            with self._registry_lock() as registry:
                yield registry

    def _normalize_run_lifecycle(
        self, run_id: str
    ) -> RunLifecycle:
        """Resolve lifecycle facts from SQLite or the private registry."""
        lifecycle = (
            self._lifecycle_resolver(run_id)
            if self._lifecycle_resolver is not None
            else None
        )
        if isinstance(lifecycle, RunLifecycle):
            return lifecycle
        if isinstance(lifecycle, dict):
            if lifecycle.get("unknown") is True:
                raise RawEvidenceMismatchError(
                    f"No durable lifecycle exists for run {run_id}"
                )
            lifecycle_run_id = lifecycle.get("run_id")
            if (
                not isinstance(lifecycle_run_id, str)
                or lifecycle_run_id != run_id
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched lifecycle evidence for run {run_id}"
                )
            ended_value = lifecycle.get("ended", False)
            resumable_value = lifecycle.get("resumable", True)
            ended_at_value = lifecycle.get("ended_at")
            stage_value = lifecycle.get("stage", "active")
            if not isinstance(ended_value, bool):
                raise RawLogRegistryError(
                    f"Invalid ended lifecycle value for run {run_id}"
                )
            if not isinstance(resumable_value, bool):
                raise RawLogRegistryError(
                    f"Invalid resumable lifecycle value for run {run_id}"
                )
            if ended_at_value is not None and not isinstance(
                ended_at_value,
                str,
            ):
                raise InvalidRunEndTimeError(
                    f"Invalid end time value for run {run_id}"
                )
            if not isinstance(stage_value, str):
                raise RawLogRegistryError(
                    f"Invalid lifecycle stage for run {run_id}"
                )
            return RunLifecycle(
                run_id=lifecycle_run_id,
                ended=ended_value,
                ended_at=ended_at_value,
                resumable=resumable_value,
                stage=stage_value,
            )

        registry = self._load_registry()
        runs = registry["runs"]
        if not isinstance(runs, dict):
            raise RawLogRegistryError("Invalid raw-log run registry")
        sidecar = runs.get(run_id)
        if isinstance(sidecar, dict):
            ended_value = sidecar.get("ended", False)
            resumable_value = sidecar.get("resumable", True)
            ended_at_value = sidecar.get("ended_at")
            stage_value = sidecar.get("stage", "active")
            if not isinstance(ended_value, bool):
                raise RawLogRegistryError(
                    f"Invalid ended lifecycle value for run {run_id}"
                )
            if not isinstance(resumable_value, bool):
                raise RawLogRegistryError(
                    f"Invalid resumable lifecycle value for run {run_id}"
                )
            if ended_at_value is not None and not isinstance(
                ended_at_value,
                str,
            ):
                raise InvalidRunEndTimeError(
                    f"Invalid end time value for run {run_id}"
                )
            if not isinstance(stage_value, str):
                raise RawLogRegistryError(
                    f"Invalid lifecycle stage for run {run_id}"
                )
            return RunLifecycle(
                run_id=run_id,
                ended=ended_value,
                ended_at=ended_at_value,
                resumable=resumable_value,
                stage=stage_value,
            )
        raise RawEvidenceMismatchError(
            f"No durable lifecycle exists for run {run_id}"
        )

    def _iter_run_lifecycles(self) -> list[RunLifecycle]:
        """Return reconciled lifecycle facts for cleanup and replay checks."""
        lifecycles: dict[str, RunLifecycle] = {}
        authoritative = self._run_lifecycle_list_resolver is not None

        if authoritative:
            for record in self._run_lifecycle_list_resolver():
                run_id = record.get("run_id")
                if not isinstance(run_id, str) or not run_id:
                    raise RawEvidenceMismatchError(
                        "Invalid lifecycle run evidence"
                    )
                ended = record.get("ended")
                resumable = record.get("resumable")
                if not isinstance(ended, bool) or not isinstance(resumable, bool):
                    raise RawLogRegistryError(
                        f"Invalid lifecycle flags for run {run_id}"
                    )
                ended_at = record.get("ended_at")
                if ended_at is not None and not isinstance(ended_at, str):
                    raise RawEvidenceMismatchError(
                        f"Invalid end time evidence for run {run_id}"
                    )
                stage = record.get("stage")
                if not isinstance(stage, str):
                    raise RawLogRegistryError(
                        f"Invalid lifecycle stage for run {run_id}"
                    )
                lifecycles[run_id] = RunLifecycle(
                    run_id=run_id,
                    ended=ended,
                    ended_at=ended_at,
                    resumable=resumable,
                    stage=stage,
                )

        registry = self._load_registry()
        runs = registry["runs"]
        if not isinstance(runs, dict):
            raise RawLogRegistryError("Invalid raw-log run registry")
        for run_id, record in runs.items():
            if not isinstance(run_id, str) or not isinstance(record, dict):
                raise RawLogRegistryError("Invalid sidecar run lifecycle")
            ended = record.get("ended")
            resumable = record.get("resumable")
            if not isinstance(ended, bool) or not isinstance(resumable, bool):
                raise RawLogRegistryError(
                    f"Invalid sidecar lifecycle flags for run {run_id}"
                )
            ended_at = record.get("ended_at")
            if ended_at is not None and not isinstance(ended_at, str):
                raise RawEvidenceMismatchError(
                    f"Invalid sidecar end time for run {run_id}"
                )
            stage = record.get("stage")
            if not isinstance(stage, str):
                raise RawLogRegistryError(
                    f"Invalid sidecar lifecycle stage for run {run_id}"
                )
            sidecar_lifecycle = RunLifecycle(
                run_id=run_id,
                ended=ended,
                ended_at=ended_at,
                resumable=resumable,
                stage=stage,
            )
            callback_lifecycle = lifecycles.get(run_id)
            if callback_lifecycle is not None:
                if (
                    callback_lifecycle.ended != sidecar_lifecycle.ended
                    or callback_lifecycle.ended_at
                    != sidecar_lifecycle.ended_at
                    or callback_lifecycle.resumable
                    != sidecar_lifecycle.resumable
                    or callback_lifecycle.stage.strip().lower()
                    != sidecar_lifecycle.stage.strip().lower()
                ):
                    raise RawEvidenceMismatchError(
                        f"Mismatched lifecycle evidence for run {run_id}"
                    )
            elif authoritative:
                # Sidecar-only lifecycle is stale or orphaned when SQLite
                # lifecycle evidence is authoritative.
                raise RawEvidenceMismatchError(
                    f"Missing authoritative lifecycle evidence for run "
                    f"{run_id}"
                )
            else:
                lifecycles[run_id] = sidecar_lifecycle

        return [lifecycles[run_id] for run_id in sorted(lifecycles)]

    def _validate_run_lifecycle(
        self,
        lifecycle: RunLifecycle,
        run_id: str,
        *,
        now: datetime | None = None,
    ) -> datetime | None:
        """Validate one run lifecycle and return its end time when terminal.

        A run is either resumable with no end timestamp or ended and
        non-resumable with a valid UTC end timestamp. Contradictory flags
        block raw access and cleanup fail-closed.
        """
        if lifecycle.run_id != run_id:
            raise RawEvidenceMismatchError(
                f"Mismatched lifecycle evidence for run {run_id}"
            )
        normalized_stage = lifecycle.stage.strip().lower()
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
        if terminal_stage:
            if not lifecycle.ended or lifecycle.resumable:
                raise RawEvidenceMismatchError(
                    f"Terminal stage contradicts lifecycle for run {run_id}"
                )
        if resumable_stage:
            if lifecycle.ended or lifecycle.ended_at is not None:
                raise RawEvidenceMismatchError(
                    f"Resumable stage contradicts lifecycle for run {run_id}"
                )
        if lifecycle.ended and not terminal_stage:
            raise RawEvidenceMismatchError(
                f"Ended run {run_id} has a nonterminal stage"
            )
        if lifecycle.ended and lifecycle.resumable:
            raise RawEvidenceMismatchError(
                f"Run {run_id} is both ended and resumable"
            )
        if lifecycle.ended:
            if lifecycle.ended_at is None:
                raise InvalidRunEndTimeError(
                    f"Ended run {run_id} has no end time"
                )
            ended_at = parse_utc_timestamp(lifecycle.ended_at)
            if now is not None and ended_at > now:
                raise InvalidRunEndTimeError(
                    f"Run {run_id} has an end time in the future"
                )
            return ended_at
        if lifecycle.ended_at is not None:
            raise RawEvidenceMismatchError(
                f"Active or resumable run {run_id} has a stale end time"
            )
        if not lifecycle.resumable:
            raise RawEvidenceMismatchError(
                f"Run {run_id} is neither active nor resumable"
            )
        return None

    def _validate_raw_publication_lifecycle(
        self,
        lifecycle: RunLifecycle,
        run_id: str,
        *,
        now: datetime | None = None,
    ) -> None:
        """Reject expired or invalid runs before publishing raw bytes."""
        current = now or utc_now()
        ended_at = self._validate_run_lifecycle(
            lifecycle,
            run_id,
            now=current,
        )
        if ended_at is not None:
            expiry = ended_at + timedelta(days=RAW_LOG_RETENTION_DAYS)
            if current >= expiry:
                raise RawLogExpiredError(
                    f"Run {run_id} expired at {expiry.isoformat()}"
                )
            raise RunLifecycleConflictError(
                f"Ended run {run_id} cannot accept new raw evidence"
            )

    def _prepare_raw_registration(
        self,
        registry: dict[str, object],
        digest: str,
        run_id: str,
        *,
        attempt_id: str | None,
        role: str | None,
        stream: str | None,
    ) -> dict[str, object]:
        """Build retry-stable evidence and recognize pending publication.

        The pending marker is durable before the SQLite callback. If a process
        stops after that callback, a retry can finish the same registration.
        Ordinary reads and cleanup reject pending records until both stores
        have been reconciled.
        """
        for field, value in (
            ("attempt ID", attempt_id),
            ("role", role),
            ("stream", stream),
        ):
            if value is not None and not isinstance(value, str):
                raise RawEvidenceMismatchError(
                    f"Invalid raw-log {field} for {digest}"
                )
        records = registry["records"]
        if not isinstance(records, dict):
            raise RawLogRegistryError("Invalid raw-log record registry")
        sidecar_record = records.get(digest)
        existing: dict[str, object] | None = None

        if sidecar_record is not None:
            if not isinstance(sidecar_record, dict):
                raise RawLogRegistryError(
                    f"Invalid raw-log record entry for {digest}"
                )
            if sidecar_record.get("digest") != digest:
                raise RawEvidenceMismatchError(
                    f"Mismatched sidecar digest for raw log {digest}"
                )
            pending = sidecar_record.get("publication_pending", False)
            if not isinstance(pending, bool):
                raise RawEvidenceMismatchError(
                    f"Invalid raw registration state for {digest}"
                )
            if pending:
                self._validate_raw_record_metadata(
                    digest, sidecar_record, "sidecar"
                )
                existing = dict(sidecar_record)
                callback_record = (
                    self._raw_record_resolver(digest)
                    if self._raw_record_resolver is not None
                    else None
                )
                if callback_record is not None:
                    self._validate_raw_record_pair(
                        digest,
                        existing,
                        callback_record,
                    )
            else:
                registered = self._get_raw_record(digest)
                if registered is not None:
                    existing = dict(registered)
        else:
            # A SQLite-only row remains a mismatch. It is never rebuilt from
            # database evidence after the sidecar is missing.
            registered = self._get_raw_record(digest)
            if registered is not None:
                existing = dict(registered)

        if existing is not None:
            if existing.get("expired") is True or existing.get("removed_at"):
                raise RawLogExpiredError(
                    f"Raw log {digest} was already expired or removed"
                )
            if existing.get("run_id") != run_id:
                raise RawEvidenceMismatchError(
                    f"Raw log {digest} belongs to another run"
                )
            existing_attempt = existing.get("attempt_id")
            if attempt_id is not None and attempt_id != existing_attempt:
                raise RawEvidenceMismatchError(
                    f"Raw log {digest} belongs to another attempt"
                )
            for field, requested in (("role", role), ("stream", stream)):
                recorded = existing.get(field)
                if (
                    requested is not None
                    and recorded is not None
                    and requested != recorded
                ):
                    raise RawEvidenceMismatchError(
                        f"Raw log {digest} has different {field} evidence"
                    )
            if attempt_id is None:
                attempt_id = (
                    existing_attempt
                    if isinstance(existing_attempt, str)
                    else None
                )
            if role is None:
                role = (
                    existing.get("role")
                    if isinstance(existing.get("role"), str)
                    else None
                )
            if stream is None:
                stream = (
                    existing.get("stream")
                    if isinstance(existing.get("stream"), str)
                    else None
                )
            published_at = existing.get("published_at")
        else:
            published_at = None

        record = dict(existing) if existing is not None else {}
        record.update({
            "digest": digest,
            "run_id": run_id,
            "attempt_id": attempt_id,
            "role": role,
            "stream": stream,
            "published_at": (
                published_at if isinstance(published_at, str)
                else utc_timestamp()
            ),
            "expired": False,
            "removed_at": None,
            "publication_pending": True,
        })
        return record

    def _commit_raw_registration(
        self,
        registry: dict[str, object],
        record: dict[str, object],
    ) -> None:
        """Persist registration intent, then SQLite and final sidecar state."""
        self._write_pending_raw_registration(registry, record)
        self._finish_raw_registration(registry, record)

    def _write_pending_raw_registration(
        self,
        registry: dict[str, object],
        record: dict[str, object],
    ) -> None:
        """Durably record intent before publishing bytes or SQLite evidence."""
        records = registry["records"]
        if not isinstance(records, dict):
            raise RawLogRegistryError("Invalid raw-log record registry")
        digest = record.get("digest")
        if not isinstance(digest, str):
            raise RawEvidenceMismatchError("Invalid raw-log digest")

        pending_record = dict(record)
        pending_record["publication_pending"] = True
        records[digest] = pending_record
        self._write_registry(registry)

    def _finish_raw_registration(
        self,
        registry: dict[str, object],
        record: dict[str, object],
    ) -> None:
        """Register a durable pending intent and publish completion."""
        records = registry["records"]
        if not isinstance(records, dict):
            raise RawLogRegistryError("Invalid raw-log record registry")
        digest = record.get("digest")
        if not isinstance(digest, str):
            raise RawEvidenceMismatchError("Invalid raw-log digest")

        durable_record = dict(record)
        durable_record.pop("publication_pending", None)
        if self._raw_register_callback is not None:
            self._raw_register_callback(durable_record)

        records[digest] = durable_record
        self._write_registry(registry)

    @staticmethod
    def _validate_raw_record_pair(
        digest: str,
        sidecar_record: dict[str, object],
        callback_record: dict[str, object],
        *,
        allow_cleanup_replay: bool = False,
        now: datetime | None = None,
    ) -> bool:
        """Reconcile SQLite and sidecar raw evidence exactly.

        During cleanup replay, SQLite cleanup state may be one durable step
        ahead of the sidecar. Only those known pending/removed transitions are
        repaired, and callers receive whether the sidecar changed.
        """
        current = now or utc_now()
        ArtifactStore._validate_raw_record_metadata(
            digest,
            sidecar_record,
            "sidecar",
            now=current,
        )
        ArtifactStore._validate_raw_record_metadata(
            digest,
            callback_record,
            "SQLite",
            now=current,
        )
        for record, source in (
            (sidecar_record, "sidecar"),
            (callback_record, "SQLite"),
        ):
            if record.get("digest") != digest:
                raise RawEvidenceMismatchError(
                    f"Mismatched {source} digest for raw log {digest}"
                )
        for field in (
            "run_id",
            "attempt_id",
            "role",
            "stream",
            "published_at",
        ):
            if sidecar_record.get(field) != callback_record.get(field):
                raise RawEvidenceMismatchError(
                    f"Mismatched {field} evidence for raw log {digest}"
                )
        cleanup_status = callback_record.get("cleanup_status")
        cleanup_timestamp = callback_record.get("cleanup_timestamp")
        if cleanup_status is None:
            if (
                callback_record.get("expired") is not False
                or callback_record.get("removed_at") is not None
                or sidecar_record.get("expired")
                != callback_record.get("expired")
                or sidecar_record.get("removed_at")
                != callback_record.get("removed_at")
                or sidecar_record.get("expired_at") is not None
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched cleanup evidence for raw log {digest}"
                )
            return False

        if cleanup_status not in {"pending", "removed"}:
            raise RawEvidenceMismatchError(
                f"Invalid cleanup state for raw log {digest}"
            )
        if not isinstance(cleanup_timestamp, str):
            raise RawEvidenceMismatchError(
                f"Invalid cleanup timestamp for raw log {digest}"
            )
        try:
            parsed_cleanup = parse_utc_timestamp(cleanup_timestamp)
        except InvalidRunEndTimeError as error:
            raise RawEvidenceMismatchError(
                f"Invalid cleanup timestamp for raw log {digest}"
            ) from error
        if parsed_cleanup > current:
            raise RawEvidenceMismatchError(
                f"Future cleanup timestamp for raw log {digest}"
            )
        callback_removed_at = callback_record.get("removed_at")
        if (
            callback_record.get("expired") is not True
            or (
                cleanup_status == "pending"
                and callback_removed_at is not None
            )
            or (
                cleanup_status == "removed"
                and callback_removed_at != cleanup_timestamp
            )
        ):
            raise RawEvidenceMismatchError(
                f"Invalid SQLite cleanup state for raw log {digest}"
            )
        matches_cleanup = (
            sidecar_record.get("expired") is True
            and sidecar_record.get("removed_at") == callback_removed_at
            and sidecar_record.get("expired_at") == cleanup_timestamp
        )
        if matches_cleanup:
            return False
        if not allow_cleanup_replay:
            raise RawEvidenceMismatchError(
                f"Mismatched cleanup evidence for raw log {digest}"
            )
        if sidecar_record.get("removed_at") is not None:
            raise RawEvidenceMismatchError(
                f"Sidecar cleanup evidence is ahead for raw log {digest}"
            )
        if sidecar_record.get("expired") is True and (
            sidecar_record.get("expired_at") != cleanup_timestamp
        ):
            raise RawEvidenceMismatchError(
                f"Mismatched cleanup timestamp for raw log {digest}"
            )
        sidecar_record["expired"] = True
        sidecar_record["removed_at"] = callback_removed_at
        sidecar_record["expired_at"] = cleanup_timestamp
        return True

    @staticmethod
    def _validate_raw_record_metadata(
        digest: str,
        record: dict[str, object],
        source: str,
        *,
        now: datetime | None = None,
    ) -> None:
        """Validate immutable raw metadata and cleanup-state field types."""
        current = now or utc_now()
        required_fields = {
            "digest",
            "run_id",
            "attempt_id",
            "role",
            "stream",
            "published_at",
            "expired",
            "removed_at",
        }
        if not required_fields.issubset(record):
            raise RawEvidenceMismatchError(
                f"Incomplete {source} evidence for raw log {digest}"
            )
        if record.get("digest") != digest:
            raise RawEvidenceMismatchError(
                f"Mismatched {source} digest for raw log {digest}"
            )
        run_id = record.get("run_id")
        if not isinstance(run_id, str) or not run_id:
            raise RawEvidenceMismatchError(
                f"Invalid {source} run evidence for raw log {digest}"
            )
        for field in ("attempt_id", "role", "stream"):
            value = record.get(field)
            if value is not None and not isinstance(value, str):
                raise RawEvidenceMismatchError(
                    f"Invalid {source} {field} for raw log {digest}"
                )
        published_at = record.get("published_at")
        if not isinstance(published_at, str):
            raise RawEvidenceMismatchError(
                f"Invalid {source} publication time for raw log {digest}"
            )
        try:
            parsed_published = parse_utc_timestamp(published_at)
        except InvalidRunEndTimeError as error:
            raise RawEvidenceMismatchError(
                f"Invalid {source} publication time for raw log {digest}"
            ) from error
        if parsed_published > current:
            raise RawEvidenceMismatchError(
                f"Future {source} publication time for raw log {digest}"
            )
        expired = record.get("expired")
        if not isinstance(expired, bool):
            raise RawEvidenceMismatchError(
                f"Invalid {source} cleanup state for raw log {digest}"
            )
        expired_at = record.get("expired_at")
        if expired_at is not None:
            if not isinstance(expired_at, str) or not expired:
                raise RawEvidenceMismatchError(
                    f"Invalid {source} expiry time for raw log {digest}"
                )
            try:
                parsed_expired = parse_utc_timestamp(expired_at)
            except InvalidRunEndTimeError as error:
                raise RawEvidenceMismatchError(
                    f"Invalid {source} expiry time for raw log {digest}"
                ) from error
            if parsed_expired > current:
                raise RawEvidenceMismatchError(
                    f"Future {source} expiry time for raw log {digest}"
                )
        removed_at = record.get("removed_at")
        if removed_at is not None:
            if not isinstance(removed_at, str):
                raise RawEvidenceMismatchError(
                    f"Invalid {source} removal time for raw log {digest}"
                )
            try:
                parsed_removed = parse_utc_timestamp(removed_at)
            except InvalidRunEndTimeError as error:
                raise RawEvidenceMismatchError(
                    f"Invalid {source} removal time for raw log {digest}"
                ) from error
            if parsed_removed > current:
                raise RawEvidenceMismatchError(
                    f"Future {source} removal time for raw log {digest}"
                )
            if not expired:
                raise RawEvidenceMismatchError(
                    f"Removed {source} raw log {digest} is not expired"
                )

    def _get_raw_record(
        self,
        digest: str,
        *,
        now: datetime | None = None,
    ) -> dict[str, object] | None:
        """Get the authoritative raw-record metadata for a digest."""
        current = now or utc_now()
        callback_record = (
            self._raw_record_resolver(digest)
            if self._raw_record_resolver is not None
            else None
        )
        registry = self._load_registry()
        records = registry["records"]
        if not isinstance(records, dict):
            raise RawLogRegistryError("Invalid raw-log record registry")
        sidecar_record = records.get(digest)
        if isinstance(sidecar_record, dict):
            if sidecar_record.get("digest") != digest:
                raise RawEvidenceMismatchError(
                    f"Mismatched sidecar digest for raw log {digest}"
                )
            pending = sidecar_record.get("publication_pending", False)
            if not isinstance(pending, bool):
                raise RawEvidenceMismatchError(
                    f"Invalid raw registration state for {digest}"
                )
            if pending:
                raise RawEvidenceMismatchError(
                    f"Raw registration is pending for raw log {digest}"
                )
            self._validate_raw_record_metadata(
                digest,
                sidecar_record,
                "sidecar",
                now=current,
            )
        if self._raw_record_resolver is not None:
            if callback_record is None:
                if isinstance(sidecar_record, dict):
                    raise RawEvidenceMismatchError(
                        f"Missing authoritative SQLite record for raw log "
                        f"{digest}"
                    )
                return None
            if not isinstance(sidecar_record, dict):
                raise RawEvidenceMismatchError(
                    f"Missing sidecar evidence for raw log {digest}"
                )
            if callback_record.get("digest") != digest:
                raise RawEvidenceMismatchError(
                    f"Mismatched SQLite digest for raw log {digest}"
                )
            callback_run = callback_record.get("run_id")
            if not isinstance(callback_run, str) or not callback_run:
                raise RawEvidenceMismatchError(
                    f"Invalid run evidence for raw log {digest}"
                )
            self._validate_raw_record_pair(
                digest,
                sidecar_record,
                callback_record,
                now=current,
            )
            return callback_record
        return sidecar_record if isinstance(sidecar_record, dict) else None

    def _iter_raw_records(
        self,
        *,
        now: datetime | None = None,
        cleanup: bool = False,
    ) -> list[dict[str, object]]:
        """Return reconciled raw records from SQLite and private registry."""
        current = now or utc_now()
        records: dict[str, dict[str, object]] = {}
        authoritative = self._raw_list_resolver is not None
        if authoritative:
            for record in self._raw_list_resolver():
                digest = record.get("digest")
                if isinstance(digest, str):
                    records[digest] = dict(record)
        registry = self._load_registry()
        side_records = registry["records"]
        if not isinstance(side_records, dict):
            raise RawLogRegistryError("Invalid raw-log record registry")
        repaired_cleanup_metadata = False
        for digest, record in side_records.items():
            if not isinstance(digest, str) or not isinstance(record, dict):
                raise RawLogRegistryError("Invalid raw-log record entry")
            if record.get("digest") != digest:
                raise RawEvidenceMismatchError(
                    f"Mismatched sidecar digest for raw log {digest}"
                )
            pending = record.get("publication_pending", False)
            if not isinstance(pending, bool):
                raise RawEvidenceMismatchError(
                    f"Invalid raw registration state for {digest}"
                )
            self._validate_raw_record_metadata(
                digest,
                record,
                "sidecar",
                now=current,
            )
            if cleanup:
                run_id = str(record["run_id"])
                ended_at = self._validate_run_lifecycle(
                    self._normalize_run_lifecycle(run_id), run_id, now=current
                )
                boundary = (
                    ended_at + timedelta(days=RAW_LOG_RETENTION_DAYS)
                    if ended_at is not None else None
                )
                self._validate_cleanup_boundary(digest, record, boundary)
                if digest in records:
                    self._validate_cleanup_boundary(
                        digest, records[digest], boundary
                    )
            if pending:
                run_id = record.get("run_id")
                if not isinstance(run_id, str):
                    raise RawEvidenceMismatchError("Invalid pending run")
                ended_at = self._validate_run_lifecycle(
                    self._normalize_run_lifecycle(run_id), run_id, now=current
                )
                if (
                    not cleanup or ended_at is None
                    or current < ended_at + timedelta(days=RAW_LOG_RETENTION_DAYS)
                ):
                    raise RawEvidenceMismatchError(
                        f"Raw registration is pending for raw log {digest}"
                    )
            callback_record = records.get(digest)
            if callback_record is not None:
                repaired_cleanup_metadata |= self._validate_raw_record_pair(
                    digest,
                    record,
                    callback_record,
                    allow_cleanup_replay=True,
                    now=current,
                )
            else:
                if authoritative:
                    if pending and cleanup:
                        records[digest] = dict(record, _pending_without_sqlite=True)
                        continue
                    raise RawEvidenceMismatchError(
                        f"Missing authoritative SQLite record for raw log "
                        f"{digest}"
                    )
                records[digest] = dict(record)
        if authoritative:
            for digest in records:
                if digest not in side_records:
                    raise RawEvidenceMismatchError(
                        f"Missing sidecar evidence for raw log {digest}"
                    )
        if repaired_cleanup_metadata:
            self._write_registry(registry)
        return [records[digest] for digest in sorted(records)]

    def _iter_raw_copies(
        self,
        *,
        now: datetime | None = None,
        boundaries: dict[str, datetime | None] | None = None,
    ) -> list[dict[str, object]]:
        """Return reconciled managed-copy records from SQLite and registry."""
        current = now or utc_now()
        copies: dict[str, dict[str, object]] = {}
        authoritative = self._raw_copy_list_resolver is not None
        if authoritative:
            for copy_record in self._raw_copy_list_resolver():
                copy_id = copy_record.get("copy_id")
                if isinstance(copy_id, str):
                    copies[copy_id] = dict(copy_record)
        registry = self._load_registry()
        side_copies = registry["copies"]
        if not isinstance(side_copies, dict):
            raise RawLogRegistryError("Invalid managed-copy registry")
        repaired_copy_state = False
        pending_rollbacks: list[dict[str, object]] = []
        for copy_id, copy_record in side_copies.items():
            if not isinstance(copy_id, str) or not isinstance(copy_record, dict):
                raise RawLogRegistryError("Invalid managed-copy record")
            if copy_record.get("copy_id") != copy_id:
                raise RawEvidenceMismatchError(
                    f"Mismatched sidecar copy ID for managed raw copy "
                    f"{copy_id}"
                )
            callback_record = copies.get(copy_id)
            if boundaries is not None:
                digest = copy_record.get("digest")
                if not isinstance(digest, str) or digest not in boundaries:
                    raise RawEvidenceMismatchError(
                        f"Missing raw evidence for managed copy {copy_id}"
                    )
                self._validate_cleanup_boundary(
                    copy_id, copy_record, boundaries[digest]
                )
                if callback_record is not None:
                    self._validate_cleanup_boundary(
                        copy_id, callback_record, boundaries[digest]
                    )
            if callback_record is not None:
                if callback_record.get("copy_id") != copy_id:
                    raise RawEvidenceMismatchError(
                        f"Mismatched SQLite copy ID for managed raw copy "
                        f"{copy_id}"
                    )
                for field in (
                    "digest",
                    "run_id",
                    "destination",
                    "created_at",
                ):
                    if callback_record.get(field) != copy_record.get(field):
                        raise RawEvidenceMismatchError(
                            f"Mismatched {field} evidence for managed copy "
                            f"{copy_id}"
                        )
                self._validate_copy_record_metadata(
                    copy_id,
                    copy_record,
                    "sidecar",
                    now=current,
                )
                self._validate_copy_record_metadata(
                    copy_id,
                    callback_record,
                    "SQLite",
                    now=current,
                )
                database_status = callback_record.get("status")
                sidecar_status = copy_record.get("status")
                database_removed_at = callback_record.get("removed_at")
                sidecar_removed_at = copy_record.get("removed_at")
                cleanup_status = callback_record.get("cleanup_status")
                cleanup_timestamp = callback_record.get(
                    "cleanup_timestamp"
                )
                if (
                    "cleanup_status" in copy_record
                    or "cleanup_timestamp" in copy_record
                ) and (
                    "cleanup_status" not in copy_record
                    or "cleanup_timestamp" not in copy_record
                    or copy_record["cleanup_status"] != cleanup_status
                    or copy_record["cleanup_timestamp"] != cleanup_timestamp
                ):
                    raise RawEvidenceMismatchError(
                        f"Mismatched cleanup evidence for managed copy {copy_id}"
                    )
                if database_status == "rollback_pending":
                    if (
                        cleanup_status is not None
                        or sidecar_status not in {"pending", "complete"}
                        or copy_record.get("removed_at") is not None
                        or callback_record.get("removed_at") is not None
                        or self._raw_copy_register_callback is None
                    ):
                        raise RawEvidenceMismatchError(
                            f"Invalid rollback evidence for managed copy {copy_id}"
                        )
                    copy_record["status"] = "pending"
                    copy_record.pop("completion_pending", None)
                    copies[copy_id] = dict(callback_record, status="pending")
                    pending_rollbacks.append(copies[copy_id])
                    repaired_copy_state = True
                    continue
                if database_status == "removed":
                    if (
                        cleanup_status not in {"pending", "removed"}
                        or not isinstance(cleanup_timestamp, str)
                        or database_removed_at != cleanup_timestamp
                    ):
                        raise RawEvidenceMismatchError(
                            f"Invalid SQLite removal evidence for managed "
                            f"copy {copy_id}"
                        )
                elif database_status == "pending_cleanup":
                    if cleanup_status != "pending":
                        raise RawEvidenceMismatchError(
                            f"Invalid pending cleanup evidence for managed "
                            f"copy {copy_id}"
                        )
                elif cleanup_status is not None:
                    raise RawEvidenceMismatchError(
                        f"Unexpected cleanup record for managed copy "
                        f"{copy_id}"
                    )
                if (
                    database_status != sidecar_status
                    or database_removed_at != sidecar_removed_at
                ):
                    publication_replay = (
                        cleanup_status is None
                        and database_status == "complete"
                        and sidecar_status == "pending"
                    )
                    cleanup_replay = (
                        cleanup_status in {"pending", "removed"}
                        and database_status in {
                            "pending_cleanup",
                            "removed",
                        }
                        and sidecar_status in {"pending", "complete", "pending_cleanup"}
                        and sidecar_removed_at is None
                    )
                    if not (publication_replay or cleanup_replay):
                        raise RawEvidenceMismatchError(
                            f"Mismatched lifecycle metadata for managed copy "
                            f"{copy_id}"
                        )
                    if database_status == "removed":
                        cleanup_timestamp = callback_record.get(
                            "cleanup_timestamp"
                        )
                        if (
                            not isinstance(cleanup_timestamp, str)
                            or database_removed_at != cleanup_timestamp
                        ):
                            raise RawEvidenceMismatchError(
                                f"Invalid removal time for managed copy "
                                f"{copy_id}"
                            )
                    copy_record["status"] = database_status
                    copy_record["removed_at"] = database_removed_at
                    repaired_copy_state = True
            else:
                if authoritative:
                    raise RawEvidenceMismatchError(
                        f"Missing authoritative SQLite record for managed "
                        f"raw copy {copy_id}"
                    )
                if (
                    "cleanup_status" in copy_record
                    or "cleanup_timestamp" in copy_record
                ):
                    raise RawEvidenceMismatchError(
                        f"Unexpected sidecar cleanup fields for managed copy "
                        f"{copy_id}"
                    )
                self._validate_copy_record_metadata(
                    copy_id,
                    copy_record,
                    "sidecar",
                    now=current,
                )
                if copy_record.get("completion_pending") is True:
                    copy_record["status"] = "pending"
                    copy_record.pop("completion_pending", None)
                    repaired_copy_state = True
                copies[copy_id] = dict(copy_record)
        if authoritative:
            for copy_id in copies:
                if copy_id not in side_copies:
                    raise RawEvidenceMismatchError(
                        f"Missing sidecar evidence for managed raw copy "
                        f"{copy_id}"
                    )
        if repaired_copy_state:
            self._write_registry(registry)
        for pending_record in pending_rollbacks:
            if self._raw_copy_register_callback is None:
                raise RawEvidenceMismatchError("Missing copy recovery callback")
            self._raw_copy_register_callback(pending_record)
        return [copies[copy_id] for copy_id in sorted(copies)]

    @staticmethod
    def _validate_cleanup_boundary(
        identity: str,
        record: dict[str, object],
        boundary: datetime | None,
    ) -> None:
        """Reject cleanup evidence recorded before the retention boundary."""
        for field in ("expired_at", "removed_at", "cleanup_timestamp"):
            value = record.get(field)
            if value is None:
                continue
            if not isinstance(value, str):
                raise RawEvidenceMismatchError(
                    f"Invalid {field} for {identity}"
                )
            try:
                parsed = parse_utc_timestamp(value)
            except InvalidRunEndTimeError as error:
                raise RawEvidenceMismatchError(
                    f"Invalid {field} for {identity}"
                ) from error
            if boundary is None or parsed < boundary:
                raise RawEvidenceMismatchError(
                    f"Cleanup evidence precedes expiry for {identity}"
                )

    @staticmethod
    def _validate_copy_record_metadata(
        copy_id: str,
        record: dict[str, object],
        source: str,
        *,
        now: datetime | None = None,
    ) -> None:
        """Validate managed-copy status and lifecycle timestamp fields."""
        current = now or utc_now()
        if "completion_pending" in record and not isinstance(
            record["completion_pending"], bool
        ):
            raise RawEvidenceMismatchError(
                f"Invalid completion intent for managed copy {copy_id}"
            )
        required_fields = {
            "copy_id",
            "digest",
            "run_id",
            "destination",
            "status",
            "created_at",
            "removed_at",
        }
        if not required_fields.issubset(record):
            raise RawEvidenceMismatchError(
                f"Incomplete {source} evidence for managed copy {copy_id}"
            )
        if record.get("copy_id") != copy_id:
            raise RawEvidenceMismatchError(
                f"Mismatched {source} copy ID for managed copy {copy_id}"
            )
        if not all(
            isinstance(record.get(field), str) and record.get(field)
            for field in ("digest", "run_id", "destination")
        ):
            raise RawEvidenceMismatchError(
                f"Invalid {source} identity for managed copy {copy_id}"
            )
        status = record.get("status")
        valid_statuses = {"pending", "complete", "pending_cleanup", "removed"}
        if source == "SQLite":
            valid_statuses.add("rollback_pending")
        if status not in valid_statuses:
            raise RawEvidenceMismatchError(
                f"Invalid {source} status for managed copy {copy_id}"
            )
        created_at = record.get("created_at")
        if not isinstance(created_at, str):
            raise RawEvidenceMismatchError(
                f"Invalid {source} creation time for managed copy {copy_id}"
            )
        try:
            parsed_created = parse_utc_timestamp(created_at)
        except InvalidRunEndTimeError as error:
            raise RawEvidenceMismatchError(
                f"Invalid {source} creation time for managed copy {copy_id}"
            ) from error
        if parsed_created > current:
            raise RawEvidenceMismatchError(
                f"Future {source} creation time for managed copy {copy_id}"
            )
        removed_at = record.get("removed_at")
        if removed_at is not None:
            if not isinstance(removed_at, str):
                raise RawEvidenceMismatchError(
                    f"Invalid {source} removal time for managed copy "
                    f"{copy_id}"
                )
            try:
                parsed_removed = parse_utc_timestamp(removed_at)
            except InvalidRunEndTimeError as error:
                raise RawEvidenceMismatchError(
                    f"Invalid {source} removal time for managed copy "
                    f"{copy_id}"
                ) from error
            if parsed_removed > current:
                raise RawEvidenceMismatchError(
                    f"Future {source} removal time for managed copy "
                    f"{copy_id}"
                )
            if status != "removed":
                raise RawEvidenceMismatchError(
                    f"Unremoved {source} copy {copy_id} has a removal time"
                )
        elif status == "removed":
            raise RawEvidenceMismatchError(
                f"Removed {source} copy {copy_id} has no removal time"
            )
        cleanup_status = record.get("cleanup_status")
        cleanup_timestamp = record.get("cleanup_timestamp")
        if cleanup_status is not None:
            if cleanup_status not in {"pending", "removed"} or not isinstance(
                cleanup_timestamp,
                str,
            ):
                raise RawEvidenceMismatchError(
                    f"Invalid {source} cleanup timestamp for managed copy "
                    f"{copy_id}"
                )
        if cleanup_timestamp is not None:
            if not isinstance(cleanup_timestamp, str):
                raise RawEvidenceMismatchError(
                    f"Invalid {source} cleanup timestamp for managed copy "
                    f"{copy_id}"
                )
            try:
                parsed_cleanup = parse_utc_timestamp(cleanup_timestamp)
            except InvalidRunEndTimeError as error:
                raise RawEvidenceMismatchError(
                    f"Invalid {source} cleanup timestamp for managed copy "
                    f"{copy_id}"
                ) from error
            if parsed_cleanup > current:
                raise RawEvidenceMismatchError(
                    f"Future {source} cleanup timestamp for managed copy "
                    f"{copy_id}"
                )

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
        self._remove_stale_staging_links(digest)
        try:
            self.verify(digest)
        except FileNotFoundError:
            return self._publish_digest_bytes(data, digest)
        else:
            return digest

    def _remove_stale_staging_links(self, digest: str) -> None:
        """Remove only staging hard links to a verified digest inode.

        A process may stop after linking the digest name but before unlinking
        its staging name. On replay, remove those exact same-inode names so
        the published artifact returns to the required single-link state.
        Other files sharing the staging prefix are never removed.
        """
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Expected a lowercase SHA-256 artifact digest")
        root = Path(os.path.abspath(self._directory))
        try:
            root_descriptor = os.dup(self._directory_fd)
        except OSError as error:
            raise RawLogCleanupError(
                f"Could not open artifact directory safely: {root}"
            ) from error
        try:
            root_metadata = os.fstat(root_descriptor)
            _require_private(root, root_metadata)
            try:
                artifact_descriptor = os.open(
                    digest,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=root_descriptor,
                )
            except FileNotFoundError:
                return
            except OSError as error:
                raise RawLogCleanupError(
                    f"Published artifact is unsafe or inaccessible: "
                    f"{root / digest}"
                ) from error
            try:
                artifact_metadata = os.fstat(artifact_descriptor)
                if not stat.S_ISREG(artifact_metadata.st_mode):
                    raise RawLogCleanupError(
                        f"Published artifact is not a regular file: "
                        f"{root / digest}"
                    )
                _require_private(root / digest, artifact_metadata)
                with _duplicate_reader(artifact_descriptor) as artifact:
                    actual = hashlib.file_digest(
                        artifact,
                        "sha256",
                    ).hexdigest()
                if actual != digest:
                    raise ArtifactIntegrityError(
                        f"Artifact digest mismatch: {digest}"
                    )

                prefix = f".writing-{digest}-"
                removed_staging_name = False
                for name in os.listdir(root_descriptor):
                    if not name.startswith(prefix):
                        continue
                    try:
                        staging_descriptor = os.open(
                            name,
                            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                            dir_fd=root_descriptor,
                        )
                    except FileNotFoundError:
                        continue
                    except OSError as error:
                        raise RawLogCleanupError(
                            f"Could not safely inspect staging entry: "
                            f"{root / name}"
                        ) from error
                    try:
                        staging_metadata = os.fstat(staging_descriptor)
                        if not stat.S_ISREG(staging_metadata.st_mode):
                            continue
                        if (
                            staging_metadata.st_dev
                            != artifact_metadata.st_dev
                            or staging_metadata.st_ino
                            != artifact_metadata.st_ino
                        ):
                            continue
                        _require_private(root / name, staging_metadata)
                        try:
                            os.unlink(name, dir_fd=root_descriptor)
                        except FileNotFoundError:
                            continue
                        except OSError as error:
                            raise RawLogCleanupError(
                                f"Could not remove stale staging link: "
                                f"{root / name}"
                            ) from error
                        removed_staging_name = True
                    finally:
                        os.close(staging_descriptor)
                if removed_staging_name:
                    os.fsync(root_descriptor)
                final_metadata = os.fstat(artifact_descriptor)
                if final_metadata.st_nlink != 1:
                    raise RawLogCleanupError(
                        f"Published artifact has unexpected hard links: "
                        f"{root / digest}"
                    )
            finally:
                os.close(artifact_descriptor)
        finally:
            os.close(root_descriptor)

    def _publish_digest_bytes(self, data: bytes, digest: str) -> str:
        """Atomically publish bytes without consulting raw evidence state."""
        if hashlib.sha256(data).hexdigest() != digest:
            raise ArtifactIntegrityError(
                f"Data does not match requested artifact digest: {digest}"
            )
        self._remove_stale_staging_links(digest)
        try:
            self._verify_published_digest(digest)
        except FileNotFoundError:
            pass
        else:
            return digest

        staged_name = f".writing-{digest}-{secrets.token_hex(16)}"
        # Persist the digest-bearing staging entry before writing its body.
        self._sync_root_directory()
        staged_descriptor = os.open(
            staged_name,
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW,
            0o600,
            dir_fd=self._directory_fd,
        )
        try:
            staged_file = os.fdopen(staged_descriptor, "wb")
            staged_descriptor = -1
            with staged_file:
                staged_file.write(data)
                staged_file.flush()
                # Publish only after the complete staged body has been synced.
                os.fsync(staged_file.fileno())
        except BaseException:
            if staged_descriptor >= 0:
                os.close(staged_descriptor)
            raise

        try:
            # A hard link creates the digest name atomically and never replaces
            # an existing publication. Both names point to the complete file.
            os.link(
                staged_name,
                digest,
                src_dir_fd=self._directory_fd,
                dst_dir_fd=self._directory_fd,
                follow_symlinks=False,
            )
        except FileExistsError:
            # Another publisher may have won the race; verify its bytes.
            self._remove_stale_staging_links(digest)
            self._verify_published_digest(digest)
        else:
            self._sync_root_directory()
        # Reconcile the exact staging hard link(s) after publication. This is
        # replay-safe if a prior attempt stopped before this point.
        self._remove_stale_staging_links(digest)
        return digest

    def publish_raw(
        self,
        data: bytes,
        run_id: str,
        *,
        attempt_id: str | None = None,
        role: str | None = None,
        stream: str | None = None,
    ) -> str:
        """Publish a raw log and bind it to run and attempt evidence.

        Raw registration is replay-safe: a retry reuses the same digest and
        verifies that the run and attempt identity have not changed.
        """
        if not isinstance(run_id, str) or not run_id:
            raise ValueError("Raw log run ID is required")
        if not isinstance(data, bytes):
            raise TypeError("Artifact data must be bytes")
        with self.lifecycle_lock() as registry:
            lifecycle = self._normalize_run_lifecycle(run_id)
            self._validate_raw_publication_lifecycle(
                lifecycle,
                run_id,
                now=utc_now(),
            )
            digest = hashlib.sha256(data).hexdigest()
            record = self._prepare_raw_registration(
                registry,
                digest,
                run_id,
                attempt_id=attempt_id,
                role=role,
                stream=stream,
            )
            self._write_pending_raw_registration(registry, record)
            self._publish_digest_bytes(data, digest)
            self._finish_raw_registration(registry, record)
            return digest

    def register_raw(
        self,
        digest: str,
        run_id: str,
        *,
        attempt_id: str | None = None,
        role: str | None = None,
        stream: str | None = None,
    ) -> str:
        """Bind an already-published digest as raw-log evidence."""
        with self.lifecycle_lock() as registry:
            lifecycle = self._normalize_run_lifecycle(run_id)
            self._validate_raw_publication_lifecycle(
                lifecycle,
                run_id,
                now=utc_now(),
            )
            record = self._prepare_raw_registration(
                registry,
                digest,
                run_id,
                attempt_id=attempt_id,
                role=role,
                stream=stream,
            )
            self._verify_published_digest(digest)
            self._commit_raw_registration(registry, record)
            return digest

    publish_raw_log = publish_raw
    register_raw_artifact = register_raw
    publish_raw_artifact = publish_raw

    def set_run_lifecycle(
        self,
        run_id: str,
        *,
        ended: bool,
        ended_at: str | None = None,
        resumable: bool,
        stage: str = "active",
    ) -> None:
        """Update private replay metadata alongside the authoritative lifecycle."""
        def update(registry: dict[str, object]) -> None:
            self._set_run_lifecycle_in_registry(
                registry,
                run_id,
                ended=ended,
                ended_at=ended_at,
                resumable=resumable,
                stage=stage,
            )

        self._update_registry(update)

    def _set_run_lifecycle_in_registry(
        self,
        registry: dict[str, object],
        run_id: str,
        *,
        ended: bool,
        ended_at: str | None,
        resumable: bool,
        stage: str,
    ) -> None:
        """Validate and mutate lifecycle metadata without nested locking."""
        if not isinstance(run_id, str) or not run_id:
            raise ValueError("Run ID is required")
        if not isinstance(ended, bool) or not isinstance(resumable, bool):
            raise RunLifecycleConflictError(
                f"Invalid lifecycle flags for run {run_id}"
            )
        if not isinstance(stage, str):
            raise RunLifecycleConflictError(
                f"Invalid lifecycle stage for run {run_id}"
            )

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
        if terminal_stage:
            if not ended or resumable:
                raise RunLifecycleConflictError(
                    f"Terminal stage contradicts lifecycle for run {run_id}"
                )
        if ended and not terminal_stage:
            raise RunLifecycleConflictError(
                f"Ended run {run_id} requires a terminal stage"
            )
        if resumable_stage:
            if ended or ended_at is not None:
                raise RunLifecycleConflictError(
                    f"Resumable stage contradicts lifecycle for run {run_id}"
                )
        if ended and resumable:
            raise RunLifecycleConflictError(
                f"Run {run_id} is both ended and resumable"
            )
        if ended:
            if ended_at is None:
                raise InvalidRunEndTimeError(
                    f"Ended run {run_id} has no end time"
                )
            normalized_end = utc_timestamp(ended_at)
            parsed_end = parse_utc_timestamp(normalized_end)
            if parsed_end > utc_now():
                raise InvalidRunEndTimeError(
                    f"Run end time cannot be in the future: "
                    f"{normalized_end}"
                )
        else:
            if ended_at is not None:
                raise RawEvidenceMismatchError(
                    f"Active or resumable run {run_id} has a stale end time"
                )
            if not resumable:
                raise RawEvidenceMismatchError(
                    f"Run {run_id} is neither active nor resumable"
                )
            normalized_end = None

        runs = registry["runs"]
        if not isinstance(runs, dict):
            raise RawLogRegistryError("Invalid raw-log run registry")
        existing = runs.get(run_id)
        if isinstance(existing, dict):
            existing_ended = existing.get("ended", False)
            existing_resumable = existing.get("resumable", True)
            existing_end = existing.get("ended_at")
            if not isinstance(existing_ended, bool):
                raise RawLogRegistryError(
                    f"Invalid existing lifecycle for run {run_id}"
                )
            if not isinstance(existing_resumable, bool):
                raise RawLogRegistryError(
                    f"Invalid existing lifecycle for run {run_id}"
                )
            if existing_ended:
                if not ended or resumable:
                    raise RunLifecycleConflictError(
                        f"Ended run {run_id} cannot become resumable"
                    )
                if not isinstance(existing_end, str) or not existing_end:
                    raise InvalidRunEndTimeError(
                        f"Ended run {run_id} has no end time"
                    )
                existing_normalized = utc_timestamp(existing_end)
                if normalized_end != existing_normalized:
                    raise RunLifecycleConflictError(
                        f"Run {run_id} already ended at "
                        f"{existing_normalized}"
                    )

        runs[run_id] = {
            "ended": ended,
            "ended_at": normalized_end,
            "resumable": resumable,
            "stage": stage,
        }

    def set_run_lifecycle_locked(
        self,
        registry: dict[str, object],
        run_id: str,
        *,
        ended: bool,
        ended_at: str | None,
        resumable: bool,
        stage: str,
    ) -> None:
        """Mutate lifecycle metadata while holding the lifecycle lock."""
        self._set_run_lifecycle_in_registry(
            registry,
            run_id,
            ended=ended,
            ended_at=ended_at,
            resumable=resumable,
            stage=stage,
        )
        self._write_registry(registry)

    mark_run_lifecycle = set_run_lifecycle

    def _check_raw_access(
        self,
        digest: str,
        *,
        run_id: str | None = None,
        attempt_id: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, object] | None:
        """Fail closed if a raw log is mismatched, invalid or expired."""
        current = now or utc_now()
        record = self._get_raw_record(digest, now=current)
        if record is None:
            return None
        if record.get("expired") is True or record.get("removed_at") is not None:
            raise RawLogExpiredError(
                f"Raw log {digest} has durable expired or removed evidence"
            )
        record_run = record.get("run_id")
        if not isinstance(record_run, str) or not record_run:
            raise RawEvidenceMismatchError(
                f"Invalid run evidence for raw log {digest}"
            )
        if run_id is not None and run_id != record_run:
            raise RawEvidenceMismatchError(
                f"Raw log {digest} belongs to run {record_run}, not {run_id}"
            )
        record_attempt = record.get("attempt_id")
        if attempt_id is not None and attempt_id != record_attempt:
            raise RawEvidenceMismatchError(
                f"Raw log {digest} belongs to another attempt"
            )

        lifecycle = self._normalize_run_lifecycle(record_run)
        if lifecycle.run_id != record_run:
            raise RawEvidenceMismatchError(
                f"Mismatched lifecycle evidence for raw log {digest}"
            )
        ended_at = self._validate_run_lifecycle(
            lifecycle,
            record_run,
            now=current,
        )
        if ended_at is not None:
            if parse_utc_timestamp(str(record["published_at"])) > ended_at:
                raise RawEvidenceMismatchError(
                    f"Raw log {digest} was published after run end"
                )
            expiry = ended_at + timedelta(days=RAW_LOG_RETENTION_DAYS)
            if current >= expiry:
                raise RawLogExpiredError(
                    f"Raw log {digest} expired "
                    f"{expiry.isoformat()}"
                )
        return record

    def read_raw(
        self,
        digest: str,
        run_id: str | None = None,
        attempt_id: str | None = None,
    ) -> bytes:
        """Return an active/resumable raw log or explicitly reject it."""
        record = self._get_raw_record(digest)
        if record is None:
            raise RawLogUnavailableError(
                f"No raw-log record exists for artifact {digest}"
            )
        return self.read(
            digest,
            run_id=run_id,
            attempt_id=attempt_id,
        )

    read_raw_log = read_raw
    read_managed_raw = read_raw

    def read(
        self,
        digest: str,
        run_id: str | None = None,
        attempt_id: str | None = None,
    ) -> bytes:
        """Return published bytes after checking they match ``digest``.

        Missing files raise ``FileNotFoundError`` and changed bytes raise
        ``ArtifactIntegrityError``. Registered raw logs additionally enforce
        run, attempt, resumability and the 30-day post-end boundary.
        """
        record = self._check_raw_access(
            digest,
            run_id=run_id,
            attempt_id=attempt_id,
        )
        try:
            with self._open_published(digest) as artifact:
                data = artifact.read()
        except FileNotFoundError as error:
            if record is not None:
                raise RawLogUnavailableError(
                    f"Raw log bytes are missing: {digest}"
                ) from error
            raise
        if hashlib.sha256(data).hexdigest() != digest:
            raise ArtifactIntegrityError(f"Artifact digest mismatch: {digest}")
        if record is not None:
            return data
        return data

    def verify(
        self,
        digest: str,
        run_id: str | None = None,
        attempt_id: str | None = None,
    ) -> None:
        """Check content and sync the directory before recording a reference.

        Hashing through the file object avoids loading the full artifact into
        memory. Raw-log expiry and run evidence are checked before evidence
        is accepted by a transition.
        """
        record = self._check_raw_access(
            digest,
            run_id=run_id,
            attempt_id=attempt_id,
        )
        try:
            with self._open_published(digest) as artifact:
                actual = hashlib.file_digest(
                    artifact, "sha256"
                ).hexdigest()
        except FileNotFoundError as error:
            if record is not None:
                raise RawLogUnavailableError(
                    f"Raw log bytes are missing: {digest}"
                ) from error
            raise
        if actual != digest:
            raise ArtifactIntegrityError(f"Artifact digest mismatch: {digest}")
        self._sync_root_directory()

    def _verify_published_digest(self, digest: str) -> None:
        """Verify already-published bytes without trusting raw metadata.

        Raw registration uses this after it has validated lifecycle and
        registration intent. A pending sidecar must not be treated as usable
        evidence by the ordinary raw-access path during replay.
        """
        with self._open_published(digest) as artifact:
            actual = hashlib.file_digest(artifact, "sha256").hexdigest()
        if actual != digest:
            raise ArtifactIntegrityError(f"Artifact digest mismatch: {digest}")
        self._sync_root_directory()

    @staticmethod
    def _mount_id_for_descriptor(descriptor: int) -> int:
        """Return the Linux mount ID for an opened directory or file."""
        fdinfo = Path(f"/proc/self/fdinfo/{descriptor}")
        try:
            lines = fdinfo.read_text(encoding="ascii").splitlines()
        except OSError as error:
            raise RawLogCleanupError(
                f"Could not inspect mount identity for descriptor {descriptor}"
            ) from error
        for line in lines:
            if line.startswith("mnt_id:"):
                try:
                    return int(line.split(":", 1)[1].strip())
                except ValueError as error:
                    raise RawLogCleanupError(
                        f"Invalid mount identity for descriptor {descriptor}"
                    ) from error
        raise RawLogCleanupError(
            f"No mount identity for descriptor {descriptor}"
        )

    def _ensure_managed_destination(self, destination: Path | None) -> Path:
        """Resolve and validate a private destination using safe descriptors."""
        root = Path(os.path.abspath(self._directory))
        directory_destination = destination is None
        if destination is None:
            resolved = root / "copies"
        else:
            supplied = (
                destination
                if destination.is_absolute()
                else root / destination
            )
            resolved = Path(os.path.abspath(supplied))
            try:
                resolved.relative_to(root)
            except ValueError as error:
                raise PermissionError(
                    "Managed raw copies must remain inside the private "
                    f"artifact directory: {root}"
                ) from error

        if resolved == root:
            raise PermissionError("Managed raw copy cannot replace the store")

        if directory_destination:
            parent_descriptor, name, _ = (
                self._open_managed_destination_directory(
                    resolved,
                    create_parents=True,
                )
            )
            try:
                flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                try:
                    target_descriptor = os.open(
                        name,
                        flags,
                        dir_fd=parent_descriptor,
                    )
                except FileNotFoundError:
                    try:
                        os.mkdir(name, 0o700, dir_fd=parent_descriptor)
                    except FileExistsError:
                        pass
                    target_descriptor = os.open(
                        name,
                        flags,
                        dir_fd=parent_descriptor,
                    )
                try:
                    metadata = os.fstat(target_descriptor)
                    _require_private(resolved, metadata)
                    if (
                        self._mount_id_for_descriptor(target_descriptor)
                        != self._mount_id_for_descriptor(parent_descriptor)
                    ):
                        raise RawLogCleanupError(
                            f"Managed-copy directory crosses a mount: "
                            f"{resolved}"
                        )
                finally:
                    os.close(target_descriptor)
            finally:
                os.close(parent_descriptor)
            return resolved

        parent_descriptor, name, _ = self._open_managed_destination_directory(
            resolved,
            create_parents=True,
        )
        try:
            try:
                target_descriptor = os.open(
                    name,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=parent_descriptor,
                )
            except FileNotFoundError:
                return resolved
            except OSError as error:
                raise RawLogCleanupError(
                    f"Managed raw copy is unsafe or inaccessible: {resolved}"
                ) from error
            try:
                metadata = os.fstat(target_descriptor)
                if not stat.S_ISREG(metadata.st_mode):
                    raise RawLogCleanupError(
                        f"Managed raw copy is not a regular file: {resolved}"
                    )
                if metadata.st_nlink != 1:
                    raise RawLogCleanupError(
                        f"Managed raw copy has unexpected links: {resolved}"
                    )
                _require_private(resolved, metadata)
                if (
                    self._mount_id_for_descriptor(target_descriptor)
                    != self._mount_id_for_descriptor(parent_descriptor)
                ):
                    raise RawLogCleanupError(
                        f"Managed raw copy crosses a mount: {resolved}"
                    )
            finally:
                os.close(target_descriptor)
        finally:
            os.close(parent_descriptor)
        return resolved

    def _open_managed_destination_directory(
        self,
        destination: Path,
        *,
        create_parents: bool = False,
    ) -> tuple[int, str, Path]:
        """Open the exact private parent directory without following symlinks."""
        root = Path(os.path.abspath(self._directory))
        path = Path(os.path.abspath(destination))
        try:
            relative = path.relative_to(root)
        except ValueError as error:
            raise PermissionError(
                "Managed raw copies must remain inside the private "
                f"artifact directory: {root}"
            ) from error
        if len(relative.parts) < 1:
            raise PermissionError(
                f"Managed raw copy path is not a file: {path}"
            )
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        try:
            directory_descriptor = os.dup(self._directory_fd)
        except OSError as error:
            raise RawLogCleanupError(
                f"Could not open artifact directory safely: {root}"
            ) from error
        try:
            root_metadata = os.fstat(directory_descriptor)
            _require_private(root, root_metadata)
            root_mount_id = self._mount_id_for_descriptor(
                directory_descriptor
            )
            for component in relative.parts[:-1]:
                if component in ("", ".", ".."):
                    raise RawLogCleanupError(
                        f"Invalid managed-copy parent: {path}"
                    )
                try:
                    next_descriptor = os.open(
                        component,
                        flags,
                        dir_fd=directory_descriptor,
                    )
                except FileNotFoundError as error:
                    if not create_parents:
                        raise RawLogCleanupError(
                            f"Managed-copy parent does not exist: "
                            f"{path.parent}"
                        ) from error
                    try:
                        os.mkdir(
                            component,
                            0o700,
                            dir_fd=directory_descriptor,
                        )
                    except FileExistsError:
                        pass
                    next_descriptor = os.open(
                        component,
                        flags,
                        dir_fd=directory_descriptor,
                    )
                except OSError as error:
                    raise RawLogCleanupError(
                        f"Managed-copy parent is unsafe or inaccessible: "
                        f"{path.parent}"
                    ) from error
                try:
                    metadata = os.fstat(next_descriptor)
                    if not stat.S_ISDIR(metadata.st_mode):
                        raise RawLogCleanupError(
                            f"Managed-copy parent is not a directory: "
                            f"{path.parent}"
                        )
                    _require_private(path.parent, metadata)
                    if (
                        self._mount_id_for_descriptor(next_descriptor)
                        != root_mount_id
                    ):
                        raise RawLogCleanupError(
                            f"Managed-copy parent crosses a mount: "
                            f"{path.parent}"
                        )
                except BaseException:
                    os.close(next_descriptor)
                    raise
                old_descriptor = directory_descriptor
                directory_descriptor = next_descriptor
                os.close(old_descriptor)
            return directory_descriptor, relative.parts[-1], path
        except BaseException:
            try:
                os.close(directory_descriptor)
            except OSError:
                pass
            raise

    def _verify_managed_copy_at(
        self,
        parent_descriptor: int,
        name: str,
        destination: Path,
        digest: str,
        expected: bytes,
    ) -> tuple[int, int]:
        """Verify the published copy through its opened parent descriptor."""
        try:
            descriptor = os.open(
                name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=parent_descriptor,
            )
        except OSError as error:
            raise RawLogCleanupError(
                f"Could not safely reopen managed raw copy: {destination}"
            ) from error
        try:
            metadata = os.fstat(descriptor)
            if not stat.S_ISREG(metadata.st_mode):
                raise RawLogCleanupError(
                    f"Managed raw copy is not a regular file: {destination}"
                )
            if metadata.st_nlink != 1:
                raise RawLogCleanupError(
                    f"Managed raw copy has unexpected links: {destination}"
                )
            _require_private(destination, metadata)
            if self._mount_id_for_descriptor(descriptor) != (
                self._mount_id_for_descriptor(parent_descriptor)
            ):
                raise RawLogCleanupError(
                    f"Managed raw copy crosses a mount: {destination}"
                )
            with _duplicate_reader(descriptor) as copy_file:
                copied_data = copy_file.read()
        finally:
            os.close(descriptor)
        if hashlib.sha256(copied_data).hexdigest() != digest:
            raise ArtifactIntegrityError(
                f"Managed copy digest mismatch: {destination}"
            )
        if copied_data != expected:
            raise ArtifactIntegrityError(
                f"Managed copy bytes mismatch: {destination}"
            )
        return metadata.st_dev, metadata.st_ino

    def copy_raw(
        self,
        digest: str,
        destination: Path | str | None = None,
        run_id: str | None = None,
        attempt_id: str | None = None,
    ) -> Path:
        """Copy raw bytes while holding the lifecycle/copy/cleanup lock."""
        with self.lifecycle_lock() as registry:
            return self._copy_raw_locked(
                digest,
                destination,
                run_id,
                attempt_id,
                registry,
            )

    def _copy_raw_locked(
        self,
        digest: str,
        destination: Path | str | None,
        run_id: str | None,
        attempt_id: str | None,
        registry: dict[str, object],
    ) -> Path:
        """Copy raw bytes to a private managed location when still accessible.

        Copies outside the private artifact directory are rejected. Repeated
        copies reuse the same private destination and registry record.
        """
        record = self._check_raw_access(
            digest,
            run_id=run_id,
            attempt_id=attempt_id,
        )
        if record is None:
            raise RawLogUnavailableError(
                f"No raw-log record exists for artifact {digest}"
            )
        data = self.read(
            digest,
            run_id=run_id,
            attempt_id=attempt_id,
        )
        destination_path = self._ensure_managed_destination(
            None if destination is None else Path(destination)
        )
        if destination is None:
            copy_id = hashlib.sha256(
                (
                    f"{digest}\0"
                    f"{record.get('run_id', '')}\0"
                    f"{destination_path}\0"
                ).encode("utf-8")
            ).hexdigest()
            destination_path = destination_path / f"{copy_id}.raw"
            self._ensure_managed_destination(destination_path)
        else:
            copy_id = hashlib.sha256(
                (
                    f"{digest}\0"
                    f"{record.get('run_id', '')}\0"
                    f"{destination_path}\0"
                ).encode("utf-8")
            ).hexdigest()

        copies = registry["copies"]
        if not isinstance(copies, dict):
            raise RawLogRegistryError("Invalid managed-copy registry")
        sidecar_copy = copies.get(copy_id)
        if sidecar_copy is not None and not isinstance(sidecar_copy, dict):
            raise RawLogRegistryError(
                f"Invalid managed-copy record for {copy_id}"
            )
        database_copy = None
        if self._raw_copy_list_resolver is not None:
            for candidate in self._raw_copy_list_resolver():
                if candidate.get("copy_id") == copy_id:
                    database_copy = candidate
                    break
        if sidecar_copy is not None:
            if (
                sidecar_copy.get("copy_id") != copy_id
                or sidecar_copy.get("digest") != digest
                or sidecar_copy.get("run_id") != record.get("run_id")
                or sidecar_copy.get("destination") != str(destination_path)
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched sidecar evidence for managed copy {copy_id}"
                )
            self._validate_copy_record_metadata(
                copy_id,
                sidecar_copy,
                "sidecar",
            )
            if (
                self._raw_copy_list_resolver is not None
                and database_copy is None
            ):
                raise RawEvidenceMismatchError(
                    f"Missing authoritative SQLite record for managed copy "
                    f"{copy_id}"
                )
        if database_copy is not None:
            if (
                database_copy.get("copy_id") != copy_id
                or database_copy.get("digest") != digest
                or database_copy.get("run_id") != record.get("run_id")
                or database_copy.get("destination") != str(destination_path)
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched SQLite evidence for managed copy {copy_id}"
                )
            self._validate_copy_record_metadata(
                copy_id,
                database_copy,
                "SQLite",
            )
            if database_copy.get("status") not in {
                "pending", "complete", "rollback_pending"
            }:
                raise RawEvidenceMismatchError(
                    f"Managed copy {copy_id} is not publishable"
                )
        if (
            self._raw_copy_list_resolver is not None
            and database_copy is not None
            and sidecar_copy is None
            and database_copy.get("status") != "pending"
        ):
            raise RawEvidenceMismatchError(
                f"Missing sidecar evidence for managed copy {copy_id}"
            )
        if sidecar_copy is not None and database_copy is not None:
            if sidecar_copy.get("created_at") != database_copy.get("created_at"):
                raise RawEvidenceMismatchError(
                    f"Mismatched creation time for managed copy {copy_id}"
                )
            if (
                "cleanup_status" in sidecar_copy
                or "cleanup_timestamp" in sidecar_copy
            ) and (
                "cleanup_status" not in sidecar_copy
                or "cleanup_timestamp" not in sidecar_copy
                or sidecar_copy["cleanup_status"] != database_copy.get("cleanup_status")
                or sidecar_copy["cleanup_timestamp"] != database_copy.get("cleanup_timestamp")
            ):
                raise RawEvidenceMismatchError(
                    f"Mismatched cleanup evidence for managed copy {copy_id}"
                )
            if database_copy.get("status") == "rollback_pending":
                if sidecar_copy.get("status") not in {"pending", "complete"}:
                    raise RawEvidenceMismatchError(
                        f"Invalid rollback evidence for managed copy {copy_id}"
                    )
                recovered = dict(sidecar_copy, status="pending")
                recovered.pop("completion_pending", None)
                copies[copy_id] = recovered
                self._write_registry(registry)
                if self._raw_copy_register_callback is None:
                    raise RawEvidenceMismatchError("Missing copy recovery callback")
                self._raw_copy_register_callback(recovered)
                sidecar_copy = recovered
                database_copy = dict(database_copy, status="pending")
            if (
                sidecar_copy.get("status") not in {"pending", "complete"}
                or database_copy.get("status") not in {"pending", "complete"}
                or sidecar_copy.get("removed_at") is not None
                or database_copy.get("removed_at") is not None
            ):
                raise RawEvidenceMismatchError(
                    f"Managed copy {copy_id} is not publishable"
                )
            if (
                sidecar_copy.get("status") == "complete"
                and database_copy.get("status") == "pending"
            ):
                raise RawEvidenceMismatchError(
                    f"Sidecar publication is ahead for managed copy {copy_id}"
                )
        if (
            sidecar_copy is not None
            and database_copy is None
            and sidecar_copy.get("completion_pending") is True
        ):
            recovered = dict(sidecar_copy, status="pending")
            recovered.pop("completion_pending", None)
            copies[copy_id] = recovered
            self._write_registry(registry)
            sidecar_copy = recovered
        existing_copy = sidecar_copy or database_copy
        if existing_copy is not None:
            created_at = existing_copy.get("created_at")
            if not isinstance(created_at, str):
                raise RawEvidenceMismatchError(
                    f"Invalid creation time for managed copy {copy_id}"
                )
            try:
                parse_utc_timestamp(created_at)
            except InvalidRunEndTimeError as error:
                raise RawEvidenceMismatchError(
                    f"Invalid creation time for managed copy {copy_id}"
                ) from error
            if existing_copy.get("removed_at") is not None:
                raise RawEvidenceMismatchError(
                    f"Managed copy {copy_id} has already been removed"
                )
        else:
            created_at = utc_timestamp()

        copy_record = {
            "copy_id": copy_id,
            "digest": digest,
            "run_id": str(record["run_id"]),
            "destination": str(destination_path),
            "status": "pending",
            "created_at": created_at,
            "removed_at": None,
        }
        resetting_complete = (
            database_copy is not None
            and database_copy.get("status") == "complete"
        )
        if self._raw_copy_register_callback is not None:
            self._raw_copy_register_callback(
                dict(copy_record, status="rollback_pending")
                if resetting_complete else copy_record
            )

        def register_copy(registry: dict[str, object]) -> None:
            copies = registry["copies"]
            if not isinstance(copies, dict):
                raise RawLogRegistryError("Invalid managed-copy registry")
            copies[copy_id] = copy_record

        register_copy(registry)
        self._write_registry(registry)
        if resetting_complete and self._raw_copy_register_callback is not None:
            self._raw_copy_register_callback(copy_record)

        try:
            parent_descriptor, name, resolved_destination = (
                self._open_managed_destination_directory(destination_path)
            )
        except (PermissionError, RawLogCleanupError):
            raise
        try:
            try:
                destination_descriptor = os.open(
                    name,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=parent_descriptor,
                )
            except FileNotFoundError:
                staging_name = f".raw-copy-{copy_id}-{secrets.token_hex(16)}"
                try:
                    staging_descriptor = os.open(
                        staging_name,
                        os.O_WRONLY
                        | os.O_CREAT
                        | os.O_EXCL
                        | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=parent_descriptor,
                    )
                except OSError as error:
                    raise RawLogCleanupError(
                        f"Could not create managed raw copy: "
                        f"{resolved_destination}"
                    ) from error
                try:
                    staged_file = os.fdopen(staging_descriptor, "wb")
                    staging_descriptor = -1
                    with staged_file as staged:
                        staged.write(data)
                        staged.flush()
                        os.fsync(staged.fileno())
                except OSError as error:
                    try:
                        os.unlink(
                            staging_name,
                            dir_fd=parent_descriptor,
                        )
                    except FileNotFoundError:
                        pass
                    raise RawLogCleanupError(
                        f"Could not write managed raw copy: "
                        f"{resolved_destination}"
                    ) from error
                finally:
                    if staging_descriptor >= 0:
                        os.close(staging_descriptor)
                try:
                    os.replace(
                        staging_name,
                        name,
                        src_dir_fd=parent_descriptor,
                        dst_dir_fd=parent_descriptor,
                    )
                except OSError as error:
                    try:
                        os.unlink(
                            staging_name,
                            dir_fd=parent_descriptor,
                        )
                    except FileNotFoundError:
                        pass
                    raise RawLogCleanupError(
                        f"Could not publish managed raw copy: "
                        f"{resolved_destination}"
                    ) from error
                os.fsync(parent_descriptor)
            else:
                destination_open = True
                try:
                    metadata = os.fstat(destination_descriptor)
                    if not stat.S_ISREG(metadata.st_mode):
                        raise PermissionError(
                            "Managed raw copy is not a regular file: "
                            f"{resolved_destination}"
                        )
                    if metadata.st_nlink != 1:
                        raise PermissionError(
                            "Managed raw copy has unexpected links: "
                            f"{resolved_destination}"
                        )
                    _require_private(resolved_destination, metadata)
                    existing_file = os.fdopen(destination_descriptor, "rb")
                    destination_open = False
                    with existing_file as existing_copy:
                        existing = existing_copy.read()
                except OSError as error:
                    raise RawLogCleanupError(
                        f"Could not read managed raw copy: "
                        f"{resolved_destination}"
                    ) from error
                finally:
                    if destination_open:
                        os.close(destination_descriptor)
                if hashlib.sha256(existing).hexdigest() != digest:
                    raise ArtifactIntegrityError(
                        f"Managed copy digest mismatch: "
                        f"{resolved_destination}"
                    )
                if existing != data:
                    raise ArtifactIntegrityError(
                        f"Managed copy bytes mismatch: "
                        f"{resolved_destination}"
                    )
            verified_inode = self._verify_managed_copy_at(
                parent_descriptor,
                name,
                resolved_destination,
                digest,
                data,
            )
            try:
                held_descriptor = os.open(
                    name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=parent_descriptor,
                )
            except OSError as error:
                raise RawLogCleanupError(
                    f"Could not retain managed copy: {destination_path}"
                ) from error
            try:
                held = os.fstat(held_descriptor)
                if (held.st_dev, held.st_ino) != verified_inode:
                    raise RawEvidenceMismatchError(
                        f"Managed copy changed during publication: {destination_path}"
                    )
                pending_record = dict(copy_record)
                complete_record = dict(
                    copy_record, status="complete", completion_pending=True
                )
                completion_attempted = False
                try:
                    final_inode = self._verify_managed_copy_at(
                        parent_descriptor, name, resolved_destination, digest, data
                    )
                    if final_inode != verified_inode:
                        raise RawEvidenceMismatchError(
                            f"Managed copy changed during publication: {destination_path}"
                        )
                    completion_attempted = True
                    if self._raw_copy_register_callback is not None:
                        self._raw_copy_register_callback(complete_record)
                    after_inode = self._verify_managed_copy_at(
                        parent_descriptor, name, resolved_destination, digest, data
                    )
                    held_after = os.fstat(held_descriptor)
                    if (
                        after_inode != verified_inode
                        or held_after.st_nlink != 1
                    ):
                        raise RawEvidenceMismatchError(
                            f"Managed copy changed during completion: {destination_path}"
                        )
                    copies[copy_id] = complete_record
                    self._write_registry(registry)
                    after_inode = self._verify_managed_copy_at(
                        parent_descriptor, name, resolved_destination, digest, data
                    )
                    if after_inode != verified_inode:
                        raise RawEvidenceMismatchError(
                            f"Managed copy changed after completion: {destination_path}"
                        )
                    complete_record.pop("completion_pending", None)
                    copies[copy_id] = complete_record
                    self._write_registry(registry)
                except BaseException:
                    if completion_attempted:
                        if self._raw_copy_register_callback is not None:
                            rollback_record = dict(
                                pending_record, status="rollback_pending"
                            )
                            self._raw_copy_register_callback(rollback_record)
                        copies[copy_id] = pending_record
                        self._write_registry(registry)
                        if self._raw_copy_register_callback is not None:
                            self._raw_copy_register_callback(pending_record)
                    raise
            finally:
                os.close(held_descriptor)
        finally:
            os.close(parent_descriptor)
        return destination_path

    copy = copy_raw
    copy_raw_log = copy_raw
    copy_managed_raw = copy_raw

    def _unlink_managed_copy(
        self, destination: str, copy_id: str | None = None,
        *, remove_legacy: bool = False, staging_only: bool = False,
    ) -> None:
        """Unlink one exact private managed-copy path."""
        path = Path(os.path.abspath(destination))
        root = Path(os.path.abspath(self._directory))
        try:
            relative = path.relative_to(root)
        except ValueError as error:
            raise RawLogCleanupError(
                f"Refusing to unlink unmanaged copy path: {path}"
            ) from error
        if not relative.parts:
            raise RawLogCleanupError(
                f"Managed raw copy path has no destination name: {path}"
            )
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        opened: list[int] = []
        try:
            root_descriptor = os.dup(self._directory_fd)
        except OSError as error:
            raise RawLogCleanupError(
                f"Could not open private artifact directory safely: {root}"
            ) from error
        opened.append(root_descriptor)
        directory_descriptor = root_descriptor
        try:
            root_metadata = os.fstat(root_descriptor)
            if not stat.S_ISDIR(root_metadata.st_mode):
                raise RawLogCleanupError(
                    f"Artifact directory is not a directory: {root}"
                )
            _require_private(root, root_metadata)
            root_mount_id = self._mount_id_for_descriptor(root_descriptor)

            parent_parts = relative.parts[:-1]
            current = root
            for component in parent_parts:
                if component in ("", ".", ".."):
                    raise RawLogCleanupError(
                        f"Invalid managed-copy parent: {path}"
                    )
                current = current / component
                try:
                    next_descriptor = os.open(
                        component,
                        flags,
                        dir_fd=directory_descriptor,
                    )
                except FileNotFoundError:
                    return
                except OSError as error:
                    raise RawLogCleanupError(
                        f"Managed-copy parent is unsafe or inaccessible: "
                        f"{current}"
                    ) from error
                opened.append(next_descriptor)
                directory_descriptor = next_descriptor
                metadata = os.fstat(next_descriptor)
                if not stat.S_ISDIR(metadata.st_mode):
                    raise RawLogCleanupError(
                        f"Managed-copy parent is not a directory: {current}"
                    )
                _require_private(current, metadata)
                if self._mount_id_for_descriptor(next_descriptor) != (
                    root_mount_id
                ):
                    raise RawLogCleanupError(
                        f"Managed-copy parent crosses a mount: {current}"
                    )

            name = relative.parts[-1]
            if copy_id is not None:
                if not re.fullmatch(r"[0-9a-f]{64}", copy_id):
                    raise RawEvidenceMismatchError("Invalid managed copy ID")
                prefix = f".raw-copy-{copy_id}-"
                for staging_name in os.listdir(directory_descriptor):
                    legacy = bool(re.fullmatch(r"\.raw-copy-[0-9a-f]{32}", staging_name))
                    if not staging_name.startswith(prefix) and not (
                        remove_legacy and legacy
                    ):
                        continue
                    try:
                        staged = os.open(
                            staging_name,
                            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                            dir_fd=directory_descriptor,
                        )
                    except FileNotFoundError:
                        continue
                    except OSError as error:
                        raise RawLogCleanupError(
                            f"Unsafe managed copy staging entry: {staging_name}"
                        ) from error
                    try:
                        metadata = os.fstat(staged)
                        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                            raise RawLogCleanupError(
                                f"Unsafe managed copy staging entry: {staging_name}"
                            )
                        _require_private(path.parent / staging_name, metadata)
                        if self._mount_id_for_descriptor(staged) != root_mount_id:
                            raise RawLogCleanupError(
                                f"Managed copy staging crosses a mount: {staging_name}"
                            )
                        os.unlink(staging_name, dir_fd=directory_descriptor)
                    finally:
                        os.close(staged)
                os.fsync(directory_descriptor)
            if staging_only:
                return
            try:
                destination_descriptor = os.open(
                    name,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=directory_descriptor,
                )
            except FileNotFoundError:
                return
            except OSError as error:
                raise RawLogCleanupError(
                    f"Managed raw copy is unsafe or inaccessible: {path}"
                ) from error
            try:
                metadata = os.fstat(destination_descriptor)
                if not stat.S_ISREG(metadata.st_mode):
                    raise RawLogCleanupError(
                        f"Managed raw copy is not a regular file: {path}"
                    )
                if metadata.st_nlink != 1:
                    raise RawLogCleanupError(
                        f"Managed raw copy has unexpected links: {path}"
                    )
                _require_private(path, metadata)
                if self._mount_id_for_descriptor(
                    destination_descriptor
                ) != root_mount_id:
                    raise RawLogCleanupError(
                        f"Managed raw copy crosses a mount: {path}"
                    )
            finally:
                os.close(destination_descriptor)

            try:
                os.unlink(name, dir_fd=directory_descriptor)
            except FileNotFoundError:
                return
            except OSError as error:
                raise RawLogCleanupError(
                    f"Could not unlink managed raw copy: {path}"
                ) from error
            os.fsync(directory_descriptor)
        finally:
            for descriptor in reversed(opened):
                os.close(descriptor)

    def _unlink_expired_raw_staging(self, digest: str) -> None:
        """Remove incomplete staging files for one expired raw digest."""
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise RawEvidenceMismatchError(
                f"Invalid raw artifact digest: {digest}"
            )
        self._remove_stale_staging_links(digest)
        # Incomplete writes are separate inodes, so link reconciliation alone
        # cannot remove their retained raw bytes after the run has expired.
        prefix = f".writing-{digest}-"
        for name in os.listdir(self._directory_fd):
            if not name.startswith(prefix):
                continue
            try:
                descriptor = os.open(
                    name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=self._directory_fd,
                )
            except FileNotFoundError:
                continue
            except OSError as error:
                raise RawLogCleanupError(
                    f"Could not inspect raw staging entry: {name}"
                ) from error
            try:
                metadata = os.fstat(descriptor)
                if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                    raise RawLogCleanupError(
                        f"Unsafe raw staging entry: {name}"
                    )
                _require_private(self._directory / name, metadata)
                os.unlink(name, dir_fd=self._directory_fd)
            finally:
                os.close(descriptor)
        self._sync_root_directory()

    def _unlink_managed_raw(self, digest: str) -> None:
        """Unlink one exact digest-named raw artifact after expiry."""
        self._unlink_expired_raw_staging(digest)
        root = Path(os.path.abspath(self._directory))
        try:
            root_descriptor = os.dup(self._directory_fd)
        except OSError as error:
            raise RawLogCleanupError(
                f"Could not open artifact directory safely: {root}"
            ) from error
        try:
            metadata = os.fstat(root_descriptor)
            _require_private(root, metadata)
            try:
                artifact_descriptor = os.open(
                    digest,
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=root_descriptor,
                )
            except FileNotFoundError:
                return
            except OSError as error:
                raise RawLogCleanupError(
                    f"Expired raw artifact is unsafe or inaccessible: "
                    f"{root / digest}"
                ) from error
            try:
                artifact_metadata = os.fstat(artifact_descriptor)
                if not stat.S_ISREG(artifact_metadata.st_mode):
                    raise RawLogCleanupError(
                        f"Expired raw artifact is not a regular file: "
                        f"{root / digest}"
                    )
                if artifact_metadata.st_nlink != 1:
                    raise RawLogCleanupError(
                        f"Expired raw artifact has unexpected links: "
                        f"{root / digest}"
                    )
                _require_private(root / digest, artifact_metadata)
            finally:
                os.close(artifact_descriptor)

            try:
                os.unlink(digest, dir_fd=root_descriptor)
            except FileNotFoundError:
                return
            except OSError as error:
                raise RawLogCleanupError(
                    f"Could not unlink expired raw artifact: "
                    f"{root / digest}"
                ) from error
            os.fsync(root_descriptor)
        finally:
            os.close(root_descriptor)

    def cleanup_expired_raw_logs(
        self,
        now: datetime | str | None = None,
    ) -> tuple[str, ...]:
        """Serialize cleanup behind the lifecycle/copy lock."""
        with self.lifecycle_lock() as registry:
            return self._cleanup_expired_raw_logs_locked(registry, now)

    def _cleanup_expired_raw_logs_locked(
        self,
        registry: dict[str, object],
        now: datetime | str | None = None,
    ) -> tuple[str, ...]:
        """Remove expired raw bytes and private copies, preserving audit state.

        The method validates every candidate before its first deletion.
        Missing/invalid end times and mismatched evidence block cleanup.
        Pending cleanup intent is recorded before deletion and replayed after
        interruption, making repeated cleanup idempotent.
        """
        # Production cleanup never accepts a caller-controlled future clock.
        # A past supplied value is accepted only as a test seam and can never
        # advance the retained boundary beyond the trusted system clock.
        current = utc_now()
        if now is not None:
            if isinstance(now, datetime):
                if now.tzinfo is None or now.utcoffset() is None:
                    raise InvalidRunEndTimeError(
                        "Cleanup timestamp must include a UTC offset"
                    )
                supplied = now.astimezone(UTC)
            elif isinstance(now, str):
                supplied = parse_utc_timestamp(now)
            else:
                raise InvalidRunEndTimeError(
                    f"Invalid cleanup timestamp type: {type(now).__name__}"
                )
            if supplied > current:
                raise InvalidRunEndTimeError(
                    f"Cleanup timestamp cannot be in the future: "
                    f"{supplied.isoformat()}"
                )

        for lifecycle in self._iter_run_lifecycles():
            self._validate_run_lifecycle(
                lifecycle,
                lifecycle.run_id,
                now=current,
            )

        records = self._iter_raw_records(now=current, cleanup=True)
        candidates: dict[str, dict[str, object]] = {}
        expired_digests: set[str] = set()
        boundaries: dict[str, datetime | None] = {}
        for record in records:
            digest = record.get("digest")
            run_id = record.get("run_id")
            if not isinstance(digest, str) or not re.fullmatch(
                r"[0-9a-f]{64}", digest
            ):
                raise RawEvidenceMismatchError("Invalid raw artifact digest")
            if not isinstance(run_id, str) or not run_id:
                raise RawEvidenceMismatchError(
                    f"Raw artifact {digest} has invalid run evidence"
                )
            lifecycle = self._normalize_run_lifecycle(run_id)
            ended_at = self._validate_run_lifecycle(
                lifecycle,
                run_id,
                now=current,
            )
            boundaries[digest] = (
                ended_at + timedelta(days=RAW_LOG_RETENTION_DAYS)
                if ended_at is not None else None
            )
            if (
                ended_at is not None
                and parse_utc_timestamp(str(record["published_at"])) > ended_at
            ):
                raise RawEvidenceMismatchError(
                    f"Raw log {digest} was published after run end"
                )
            cleanup_status = record.get("cleanup_status")
            if cleanup_status is not None:
                expiry = (
                    ended_at + timedelta(days=RAW_LOG_RETENTION_DAYS)
                    if ended_at is not None
                    else None
                )
                if expiry is None or current < expiry:
                    raise RawEvidenceMismatchError(
                        f"Raw log {digest} has cleanup state before expiry"
                    )
            if ended_at is not None:
                expiry = ended_at + timedelta(
                    days=RAW_LOG_RETENTION_DAYS
                )
                if current >= expiry:
                    expired_digests.add(digest)
                    if record.get("removed_at") is None:
                        candidates[digest] = record
                continue
            if (
                record.get("expired") is True
                or record.get("removed_at") is not None
            ):
                raise RawEvidenceMismatchError(
                    f"Active or resumable run {run_id} has expired raw "
                    f"evidence {digest}"
                )

        copy_records = self._iter_raw_copies(now=current, boundaries=boundaries)
        # Reconciliation may have durably repaired the registry while the
        # lifecycle lock was held; continue from that repaired snapshot.
        refreshed_registry = self._load_registry()
        registry.clear()
        registry.update(refreshed_registry)
        raw_run_by_digest = {
            str(record["digest"]): str(record["run_id"])
            for record in records
            if isinstance(record.get("digest"), str)
            and isinstance(record.get("run_id"), str)
        }
        candidate_copy_ids: dict[str, list[dict[str, object]]] = {}
        for copy_record in copy_records:
            digest = copy_record.get("digest")
            run_id = copy_record.get("run_id")
            destination = copy_record.get("destination")
            if not isinstance(digest, str) or not isinstance(run_id, str):
                raise RawEvidenceMismatchError(
                    "Invalid managed raw copy evidence"
                )
            if raw_run_by_digest.get(digest) != run_id:
                raise RawEvidenceMismatchError(
                    f"Managed raw copy belongs to mismatched run evidence: "
                    f"{digest}"
                )
            if not isinstance(destination, str) or not destination:
                raise RawEvidenceMismatchError(
                    f"Managed raw copy has no destination: {digest}"
                )
            if digest in candidates:
                if copy_record.get("removed_at") is None:
                    candidate_copy_ids.setdefault(digest, []).append(copy_record)

        # Legacy names lack copy IDs. A directory is eligible only when all
        # its registered copies belong to expired runs; otherwise an anonymous
        # staging file could contain protected bytes from another run.
        protected_parents = {
            Path(str(copy["destination"])).parent
            for copy in copy_records
            if copy.get("digest") not in expired_digests
        }
        expired_copies = [
            copy for copy in copy_records
            if copy.get("digest") in expired_digests
        ]
        for copy_record in expired_copies:
            try:
                parent, _, destination = (
                    self._open_managed_destination_directory(
                        Path(str(copy_record["destination"]))
                    )
                )
            except RawLogCleanupError as error:
                if isinstance(error.__cause__, FileNotFoundError):
                    continue
                raise
            try:
                if destination.parent in protected_parents and any(
                    re.fullmatch(r"\.raw-copy-[0-9a-f]{32}", name)
                    for name in os.listdir(parent)
                ):
                    raise RawLogCleanupError(
                        f"Unattributed legacy copy staging in {destination.parent}"
                    )
            finally:
                os.close(parent)

        # A previous version could mark the raw artifact removed while
        # leaving staging bytes behind. Replay their cleanup without changing
        # completed audit records or reporting a second raw removal.
        for digest in sorted(expired_digests - candidates.keys()):
            self._unlink_expired_raw_staging(digest)
            for copy_record in expired_copies:
                if copy_record.get("digest") == digest:
                    self._unlink_managed_copy(
                        str(copy_record["destination"]),
                        str(copy_record["copy_id"]),
                        remove_legacy=True,
                    )

        removed: list[str] = []
        for digest in sorted(candidates):
            record = candidates[digest]
            if record.get("_pending_without_sqlite") is True:
                self._unlink_managed_raw(digest)
                records_map = registry.get("records")
                if not isinstance(records_map, dict):
                    raise RawLogRegistryError("Invalid raw-log record registry")
                records_map.pop(digest, None)
                self._write_registry(registry)
                removed.append(digest)
                continue
            timestamp = record.get("cleanup_timestamp")
            if timestamp is None:
                timestamp = record.get("expired_at") or utc_timestamp(current)
            if not isinstance(timestamp, str):
                raise RawEvidenceMismatchError("Invalid cleanup timestamp")
            run_id = str(record["run_id"])
            copy_ids = [
                str(copy_record["copy_id"])
                for copy_record in candidate_copy_ids.get(digest, [])
                if isinstance(copy_record.get("copy_id"), str)
            ]

            if self._cleanup_record_callback is not None:
                self._cleanup_record_callback({
                    "digest": digest,
                    "run_id": run_id,
                    "status": "pending",
                    "timestamp": timestamp,
                    "copy_ids": tuple(copy_ids),
                })

            def mark_pending(registry: dict[str, object]) -> None:
                records_map = registry["records"]
                if not isinstance(records_map, dict):
                    raise RawLogRegistryError(
                        "Invalid raw-log record registry"
                    )
                side_record = records_map.get(digest)
                if isinstance(side_record, dict):
                    side_record = dict(side_record)
                else:
                    side_record = dict(record)
                side_record["expired"] = True
                side_record["expired_at"] = timestamp
                side_record.pop("publication_pending", None)
                records_map[digest] = side_record
                copies_map = registry["copies"]
                if not isinstance(copies_map, dict):
                    raise RawLogRegistryError(
                        "Invalid managed-copy registry"
                    )
                for copy_record in candidate_copy_ids.get(digest, []):
                    copy_id = copy_record.get("copy_id")
                    if isinstance(copy_id, str):
                        side_copy = copies_map.get(copy_id)
                        if isinstance(side_copy, dict):
                            side_copy = dict(side_copy)
                        else:
                            side_copy = dict(copy_record)
                        side_copy["status"] = "pending_cleanup"
                        side_copy.pop("completion_pending", None)
                        copies_map[copy_id] = side_copy

            mark_pending(registry)
            self._write_registry(registry)

            for copy_record in expired_copies:
                if (
                    copy_record.get("digest") == digest
                    and copy_record.get("removed_at") is not None
                ):
                    self._unlink_managed_copy(
                        str(copy_record["destination"]),
                        str(copy_record["copy_id"]),
                        remove_legacy=True,
                    )

            for copy_record in candidate_copy_ids.get(digest, []):
                destination = copy_record.get("destination")
                copy_id = copy_record.get("copy_id")
                if not isinstance(destination, str):
                    raise RawEvidenceMismatchError(
                        f"Managed raw copy has invalid destination: {digest}"
                    )
                if not isinstance(copy_id, str):
                    raise RawEvidenceMismatchError("Invalid managed copy ID")
                self._unlink_managed_copy(
                    destination, copy_id, remove_legacy=True
                )
                if self._cleanup_record_callback is not None:
                    self._cleanup_record_callback({
                        "digest": digest,
                        "run_id": run_id,
                        "status": "copy_removed",
                        "timestamp": timestamp,
                        "copy_id": copy_id,
                    })

                def mark_copy_removed(
                    registry: dict[str, object],
                    current_copy_id: object = copy_id,
                ) -> None:
                    copies_map = registry["copies"]
                    if not isinstance(copies_map, dict):
                        raise RawLogRegistryError(
                            "Invalid managed-copy registry"
                        )
                    if isinstance(current_copy_id, str):
                        side_copy = copies_map.get(current_copy_id)
                        if isinstance(side_copy, dict):
                            side_copy = dict(side_copy)
                            side_copy["status"] = "removed"
                            side_copy["removed_at"] = timestamp
                            copies_map[current_copy_id] = side_copy

                mark_copy_removed(registry)
                self._write_registry(registry)

            self._unlink_managed_raw(digest)

            if self._cleanup_record_callback is not None:
                self._cleanup_record_callback({
                    "digest": digest,
                    "run_id": run_id,
                    "status": "removed",
                    "timestamp": timestamp,
                    "copy_ids": tuple(copy_ids),
                })

            def mark_removed(registry: dict[str, object]) -> None:
                records_map = registry["records"]
                if not isinstance(records_map, dict):
                    raise RawLogRegistryError(
                        "Invalid raw-log record registry"
                    )
                side_record = records_map.get(digest)
                if isinstance(side_record, dict):
                    side_record = dict(side_record)
                else:
                    side_record = dict(record)
                side_record["expired"] = True
                side_record["removed_at"] = timestamp
                records_map[digest] = side_record

            mark_removed(registry)
            self._write_registry(registry)
            removed.append(digest)

        return tuple(removed)

    expire_raw_logs = cleanup_expired_raw_logs
    purge_expired_raw_logs = cleanup_expired_raw_logs
    delete_expired_raw_logs = cleanup_expired_raw_logs
    cleanup_expired_raw = cleanup_expired_raw_logs

    @contextmanager
    def _open_published(self, digest: str) -> Iterator[BinaryIO]:
        """Open a private digest-named file without following links."""
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Expected a lowercase SHA-256 artifact digest")
        path = self._directory / digest
        # NONBLOCK prevents opening an unexpected special file from hanging;
        # the file type and permissions are checked on the opened descriptor.
        descriptor = os.open(
            digest,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=self._directory_fd,
        )
        try:
            artifact_file = os.fdopen(descriptor, "rb")
            descriptor = -1
            with artifact_file as artifact:
                metadata = os.fstat(artifact.fileno())
                if not stat.S_ISREG(metadata.st_mode):
                    raise PermissionError(
                        f"Artifact is not a regular file: {path}"
                    )
                if metadata.st_nlink != 1:
                    raise ArtifactIntegrityError(
                        f"Artifact has unexpected hard links: {path}"
                    )
                _require_private(path, metadata)
                yield artifact
        finally:
            if descriptor >= 0:
                os.close(descriptor)
