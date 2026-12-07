"""Durable launch ownership records and conservative Linux observations.

A single private registry must be shared by all cooperating controllers. This
module does not start processes or qualify containment. Unresolved records
deliberately remain blocking after a controller closes.
"""

import fcntl
import hashlib
import json
import os
import re
import secrets
import sqlite3
import stat
import threading
from contextlib import contextmanager
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from .workspace import WorktreeIdentity

RoleName = Literal["coder", "reviewer"]
RoleInput = Literal["coder", "coding", "reviewer", "review"]
_ROLE_ALIASES: dict[str, RoleName] = {
    "coder": "coder",
    "coding": "coder",
    "reviewer": "reviewer",
    "review": "reviewer",
}


def normalize_role(role: str) -> RoleName:
    """Normalize existing coding/review labels to the shared role vocabulary."""
    if not isinstance(role, str) or role not in _ROLE_ALIASES:
        raise ValueError("role must identify the coder or reviewer")
    return _ROLE_ALIASES[role]


class OwnershipError(RuntimeError):
    """Launch ownership cannot be established or verified."""


@dataclass(frozen=True)
class ProcessIdentity:
    """A process identity scoped to a host and boot, including PID reuse proof."""

    host: str
    boot: str
    pid: int
    start_time: str

    def __post_init__(self) -> None:
        """Reject incomplete and ambiguous identities."""
        if (not isinstance(self.host, str) or not self.host.strip()
                or not isinstance(self.boot, str) or not self.boot.strip()
                or type(self.pid) is not int or self.pid <= 0
                or not isinstance(self.start_time, str)
                or not self.start_time.strip()):
            raise ValueError("Invalid process identity")

    @classmethod
    def current(cls) -> "ProcessIdentity":
        """Derive this process identity from trusted Linux host/boot proc data."""
        try:
            host = Path("/etc/machine-id").read_text(encoding="ascii").strip()
            boot = Path("/proc/sys/kernel/random/boot_id").read_text(
                encoding="ascii").strip()
            stat_line = Path(f"/proc/{os.getpid()}/stat").read_text(
                encoding="ascii")
            end = stat_line.rfind(")")
            fields = stat_line[end + 1:].split() if end >= 0 else []
            if not host or not boot or len(fields) < 20 or not fields[19].isdigit():
                raise OwnershipError("Current process identity is unavailable")
            return cls(host, boot, os.getpid(), fields[19])
        except (OSError, UnicodeError) as exc:
            raise OwnershipError("Current process identity is unavailable") from exc


def _verify_current_process_identity(identity: object) -> ProcessIdentity:
    """Require a saved identity to match the complete current process identity."""
    if not isinstance(identity, ProcessIdentity):
        raise OwnershipError("Guard has no valid process identity")
    current = ProcessIdentity.current()
    if current != identity:
        raise OwnershipError(
            "Guard identity differs from the current process; inherited "
            "guard objects cannot be used"
        )
    return current


@dataclass(frozen=True)
class ProcessObservation:
    """Read-only recovery evidence; it never authorizes another launch.

    ``status`` is matching, absent, replaced, different_host, different_boot,
    or unknown. Even absence cannot prove that detached descendants exited.
    """

    identity: ProcessIdentity
    status: str


@dataclass(frozen=True)
class ContainmentBinding:
    """Exact launch binding that must be present before permit issuance."""

    unit: str
    expected_cgroup: str
    host: str
    boot: str
    sandbox_identity: str
    reported_cgroup: str | None = None

    def __post_init__(self) -> None:
        """Reject incomplete or ambiguous containment identity fields."""
        if (not isinstance(self.unit, str) or not re.fullmatch(
                r"peach-[A-Za-z0-9_.@:-]+\.scope", self.unit)):
            raise ValueError("Invalid owned systemd scope")
        if (not isinstance(self.expected_cgroup, str)
                or not self.expected_cgroup.startswith("/")
                or ".." in Path(self.expected_cgroup).parts
                or "\n" in self.expected_cgroup):
            raise ValueError("Invalid expected cgroup")
        if (not isinstance(self.host, str) or not self.host.strip()
                or not isinstance(self.boot, str) or not self.boot.strip()
                or not isinstance(self.sandbox_identity, str)
                or not self.sandbox_identity.strip()):
            raise ValueError("Invalid containment host, boot or sandbox identity")
        if self.reported_cgroup is not None:
            if (not isinstance(self.reported_cgroup, str)
                    or not self.reported_cgroup.startswith("/")
                    or ".." in Path(self.reported_cgroup).parts
                    or "\n" in self.reported_cgroup):
                raise ValueError("Invalid reported cgroup")
            if self.reported_cgroup != self.expected_cgroup:
                raise ValueError("Reported cgroup differs from the expected cgroup")


@dataclass(frozen=True)
class RecoveryObservation:
    """Unresolved registry facts, which do not grant admission or clearance."""

    attempt: str
    permit_state: str
    guard: ProcessObservation | None
    process: ProcessObservation | None
    binding: ContainmentBinding | None
    permit_binding: dict[str, str] | None = None
    revoked_from: str | None = None
    revocation_anomaly: str | None = None
    reattachment_allowed: bool = False


_PERMIT_BINDING_KEYS = frozenset({
    "unit",
    "expected_cgroup",
    "reported_cgroup",
    "host",
    "boot",
    "sandbox_identity",
})
_MAX_PERMIT_BINDING_SNAPSHOT_CHARS = 16_384
_MAX_PERMIT_BINDING_JSON_DEPTH = 1


def _reject_duplicate_permit_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON keys instead of allowing last-value semantics."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate permit binding snapshot key")
        result[key] = value
    return result


def _parse_permit_binding_snapshot(value: object) -> dict[str, str]:
    """Parse and type-check a durable fixture permit binding snapshot."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing permit binding snapshot")
    if len(value) > _MAX_PERMIT_BINDING_SNAPSHOT_CHARS:
        raise ValueError("Permit binding snapshot exceeds the size limit")
    _validate_permit_binding_json_depth(value)
    try:
        snapshot = json.loads(
            value,
            object_pairs_hook=_reject_duplicate_permit_keys,
        )
    except RecursionError as exc:
        raise ValueError("Permit binding snapshot exceeds parser limits") from exc
    if (not isinstance(snapshot, dict)
            or frozenset(snapshot) != _PERMIT_BINDING_KEYS):
        raise ValueError("Malformed permit binding snapshot")
    if any(not isinstance(field_value, str) or not field_value.strip()
           for field_value in snapshot.values()):
        raise ValueError("Malformed permit binding snapshot fields")
    return snapshot


def _validate_permit_binding_json_depth(value: str) -> None:
    """Reject nested JSON before invoking the recursive standard-library parser."""
    depth = 0
    in_string = False
    escaped = False
    for character in value:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > _MAX_PERMIT_BINDING_JSON_DEPTH:
                raise ValueError("Nested permit binding JSON is not allowed")
        elif character in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("Malformed permit binding JSON nesting")
    if in_string or depth != 0:
        raise ValueError("Malformed permit binding JSON nesting")


def _validate_snapshot_binding(
        snapshot_text: object, unit: object, expected_cgroup: object,
        reported_cgroup: object, host: object, boot: object,
        sandbox_identity: object) -> dict[str, str]:
    """Parse a snapshot and require it to match the complete stored binding."""
    snapshot = _parse_permit_binding_snapshot(snapshot_text)
    binding = ContainmentBinding(
        unit, expected_cgroup, host, boot, sandbox_identity, reported_cgroup,
    )
    expected = {
        "unit": binding.unit,
        "expected_cgroup": binding.expected_cgroup,
        "reported_cgroup": binding.reported_cgroup,
        "host": binding.host,
        "boot": binding.boot,
        "sandbox_identity": binding.sandbox_identity,
    }
    if snapshot != expected:
        raise ValueError("Permit binding snapshot mismatch")
    return snapshot


def _revocation_anomaly(
        state: str, permit: object, permit_binding: object,
        revoked_from: object, existing_anomaly: object,
        unit: object, expected_cgroup: object, reported_cgroup: object,
        host: object, boot: object, sandbox_identity: object) -> str | None:
    """Describe inconsistent pre-revocation evidence without normalizing it."""
    reasons: list[str] = []
    if existing_anomaly is not None:
        reasons.append("preexisting-revocation-anomaly")
    if revoked_from is not None:
        reasons.append("preexisting-revocation-origin")
    if state == "pending":
        if permit is not None:
            reasons.append("pending-record-had-permit")
        if permit_binding is not None:
            reasons.append("pending-record-had-permit-snapshot")
        if not _containment_fields_are_consistent(
                unit, expected_cgroup, reported_cgroup, host, boot,
                sandbox_identity):
            reasons.append("pending-record-had-incomplete-containment")
    elif state == "issued":
        if not isinstance(permit, str) or not permit:
            reasons.append("issued-record-had-invalid-permit")
        try:
            _validate_snapshot_binding(
                permit_binding, unit, expected_cgroup, reported_cgroup,
                host, boot, sandbox_identity,
            )
        except (RecursionError, TypeError, ValueError, OwnershipError):
            reasons.append("issued-record-had-invalid-snapshot")
    return ";".join(reasons) or None


def _containment_fields_are_consistent(
        unit: object, expected_cgroup: object, reported_cgroup: object,
        host: object, boot: object, sandbox_identity: object) -> bool:
    """Accept either no binding or a structurally valid containment binding."""
    fields = (unit, expected_cgroup, host, boot, sandbox_identity)
    if all(value is None for value in fields):
        return reported_cgroup is None
    if any(value is None for value in fields):
        return False
    try:
        ContainmentBinding(
            unit, expected_cgroup, host, boot, sandbox_identity,
            reported_cgroup,
        )
    except (TypeError, ValueError):
        return False
    return True


def _revoked_record_is_consistent(
        permit: object, permit_binding: object, revoked_from: object,
        revocation_anomaly: object, unit: object, expected_cgroup: object,
        reported_cgroup: object, host: object, boot: object,
        sandbox_identity: object) -> bool:
    """Return whether an already-revoked record satisfies its state contract."""
    if (permit is not None or revocation_anomaly is not None
            or revoked_from not in {"pending", "issued"}):
        return False
    if revoked_from == "pending":
        return (permit_binding is None
                and _containment_fields_are_consistent(
                    unit, expected_cgroup, reported_cgroup, host, boot,
                    sandbox_identity))
    try:
        _validate_snapshot_binding(
            permit_binding, unit, expected_cgroup, reported_cgroup,
            host, boot, sandbox_identity,
        )
    except (RecursionError, TypeError, ValueError, OwnershipError):
        return False
    return True


def observe_process(identity: ProcessIdentity) -> ProcessObservation:
    """Compare a recorded identity with Linux host, boot and PID evidence.

    The host binding is /etc/machine-id, the boot binding is Linux boot_id,
    and start_time is field 22 of /proc/PID/stat in clock ticks. Missing or
    unreadable host evidence and malformed process data produce unknown. No
    PID is signaled and this observation cannot establish scope quiescence.
    """
    try:
        host = Path("/etc/machine-id").read_text(encoding="ascii").strip()
        boot = Path("/proc/sys/kernel/random/boot_id").read_text(
            encoding="ascii").strip()
        if not host or not boot:
            return ProcessObservation(identity, "unknown")
        if host != identity.host:
            return ProcessObservation(identity, "different_host")
        if boot != identity.boot:
            return ProcessObservation(identity, "different_boot")
        try:
            stat_line = Path(f"/proc/{identity.pid}/stat").read_text(
                encoding="ascii")
        except FileNotFoundError:
            return ProcessObservation(identity, "absent")
        # comm is parenthesized and can itself contain spaces or parentheses.
        end = stat_line.rfind(")")
        if end < 0 or not stat_line.startswith(f"{identity.pid} ("):
            return ProcessObservation(identity, "unknown")
        fields = stat_line[end + 1:].split()
        if len(fields) < 20 or not fields[19].isdigit():
            return ProcessObservation(identity, "unknown")
        status = "matching" if fields[19] == identity.start_time else "replaced"
        return ProcessObservation(identity, status)
    except (OSError, UnicodeError):
        return ProcessObservation(identity, "unknown")


@dataclass(frozen=True)
class LaunchIntent:
    """Immutable run/attempt request and its preassigned containment scope."""

    run_id: str
    attempt: str
    containment: str
    role: RoleInput
    mode: str
    checkpoint: str

    def __post_init__(self) -> None:
        """Require a run binding and canonicalize its role before persistence."""
        if any(not isinstance(value, str) or not value.strip()
               for value in asdict(self).values()):
            raise ValueError("Invalid launch intent")
        for field in ("run_id", "attempt"):
            identity = getattr(self, field)
            if (len(identity) > 256
                    or any(not character.isprintable() for character in identity)):
                raise ValueError(f"Invalid launch {field} identity")
        object.__setattr__(self, "role", normalize_role(self.role))


def workspace_values(workspace: WorktreeIdentity) -> tuple[object, ...]:
    """Serialize the complete workspace identity for durable comparisons."""
    return tuple(value for directory in (workspace.root, workspace.git_dir,
                                          workspace.common_dir)
                 for value in (str(directory.path), directory.device, directory.inode))


_SCHEMA = (
    ("attempt", "TEXT", 0, None, 1),
    ("root_path", "TEXT", 1, None, 0),
    ("root_device", "INTEGER", 1, None, 0),
    ("root_inode", "INTEGER", 1, None, 0),
    ("git_path", "TEXT", 1, None, 0),
    ("git_device", "INTEGER", 1, None, 0),
    ("git_inode", "INTEGER", 1, None, 0),
    ("common_path", "TEXT", 1, None, 0),
    ("common_device", "INTEGER", 1, None, 0),
    ("common_inode", "INTEGER", 1, None, 0),
    ("containment", "TEXT", 1, None, 0),
    ("payload", "TEXT", 1, None, 0),
    ("guard", "TEXT", 0, None, 0),
    ("permit", "TEXT", 0, None, 0),
    ("permit_state", "TEXT", 1, None, 0),
    ("process", "TEXT", 0, None, 0),
    ("unit", "TEXT", 0, None, 0),
    ("expected_cgroup", "TEXT", 0, None, 0),
    ("reported_cgroup", "TEXT", 0, None, 0),
    ("host", "TEXT", 0, None, 0),
    ("boot", "TEXT", 0, None, 0),
    ("sandbox_identity", "TEXT", 0, None, 0),
    ("permit_binding", "TEXT", 0, None, 0),
    ("revoked_from", "TEXT", 0, None, 0),
    ("revocation_anomaly", "TEXT", 0, None, 0),
)


@dataclass(frozen=True)
class _ControllerAcquisition:
    """One-shot proof that a registry acquisition obtained both exact locks."""

    registry: "LaunchRegistry"
    workspace: WorktreeIdentity
    owner_identity: ProcessIdentity
    lock_fd: int
    common_fd: int
    lock_device: int
    lock_inode: int
    common_device: int
    common_inode: int


class _RegistryCursor:
    """Cursor view that is valid only during its registry transaction."""

    def __init__(self, connection: "_RegistryConnection",
                 cursor: sqlite3.Cursor) -> None:
        self._connection = connection
        self._cursor = cursor

    @property
    def rowcount(self) -> int:
        self._connection._require_active()
        return self._cursor.rowcount

    def fetchone(self) -> tuple[object, ...] | None:
        """Fetch one row while the owning registry context remains active."""
        self._connection._require_active()
        return self._cursor.fetchone()

    def fetchall(self) -> list[tuple[object, ...]]:
        """Fetch all rows while the owning registry context remains active."""
        self._connection._require_active()
        return self._cursor.fetchall()

    def __iter__(self) -> "_RegistryCursor":
        self._connection._require_active()
        return self

    def __next__(self) -> tuple[object, ...]:
        self._connection._require_active()
        return next(self._cursor)


class _RegistryConnection:
    """Transaction-scoped view of a registry's persistent SQLite handle."""

    def __init__(self, registry: "LaunchRegistry",
                 connection: sqlite3.Connection, generation: int,
                 thread_id: int, owner_identity: ProcessIdentity) -> None:
        self._registry = registry
        self._connection = connection
        self._generation = generation
        self._thread_id = thread_id
        self._owner_identity = owner_identity

    def _require_active(self) -> None:
        """Reject use of a connection or cursor after its context exits."""
        self._require_process_active()
        try:
            self._registry._verify_registry_storage()
        except sqlite3.Error as exc:
            raise OwnershipError("Launch registry schema is invalid") from exc

    def _require_process_active(self) -> None:
        """Validate handle ownership without requiring storage paths to exist."""
        if os.getpid() != self._owner_identity.pid:
            raise OwnershipError("Launch registry handle was inherited across fork")
        current = _verify_current_process_identity(self._owner_identity)
        if current != self._registry._owner_identity:
            raise OwnershipError("Launch registry process binding changed")
        if (not self._registry._connection_active
                or self._registry._connection_generation != self._generation
                or threading.get_ident() != self._thread_id):
            raise OwnershipError("Launch registry handle is outside its transaction")

    @property
    def in_transaction(self) -> bool:
        """Expose the active SQLite transaction state to registry internals."""
        self._require_process_active()
        return self._connection.in_transaction

    def execute(self, sql: str,
                parameters: tuple[object, ...] = ()) -> _RegistryCursor:
        """Execute one statement and return a scoped cursor view."""
        self._require_active()
        return _RegistryCursor(self, self._connection.execute(sql, parameters))

    def commit(self) -> None:
        """Commit the active SQLite transaction."""
        self._require_active()
        self._connection.commit()

    def rollback(self) -> None:
        """Roll back from the owner thread, including on storage-binding loss."""
        # Check process, transaction generation and owner thread outside the
        # storage-error fallback. A rejected caller must never cancel the
        # transaction owned by another thread or an exited context.
        self._require_process_active()
        try:
            self._registry._verify_registry_storage()
        except OwnershipError:
            # A valid owner may need to clear the pinned connection after its
            # pathname or schema binding is lost. Rollback grants no authority.
            if self._connection.in_transaction:
                self._connection.rollback()
            raise
        self._connection.rollback()


class LaunchRegistry:
    """Private local registry shared by fixture controllers and guards.

    The directory must already exist, be owned by the current user, and be
    inaccessible to other users. Callers must protect it from role processes.
    This fixture protocol is not a production launcher or trust authority.
    """

    def __init__(self, directory: Path) -> None:
        """Open or initialize a registry in an existing private directory."""
        self.directory = Path(directory).resolve(strict=True)
        info = self.directory.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077):
            raise OwnershipError("Registry directory is not private")
        self.database = self.directory / "ownership.sqlite3"
        self.authority = self.directory / "ownership.authority"
        self._owner_identity = ProcessIdentity.current()
        self._directory_identity = (info.st_dev, info.st_ino)
        self._database_identity: tuple[int, int] | None = None
        self._authority_identity: tuple[int, int] | None = None
        self._authority_token: str | None = None
        self._authority_record: dict[str, object] | None = None
        self._database_created = False
        self._database_connection: sqlite3.Connection | None = None
        self._database_lock = threading.RLock()
        self._connection_active = False
        self._connection_generation = 0
        self._metadata_ready = False
        self._schema_ready = False
        self._acquisition_lock = threading.Lock()
        self._pending_acquisitions: dict[object, _ControllerAcquisition] = {}
        try:
            self._initialize_registry_authority()
            # Keep one connection for this registry object's lifetime. The
            # durable authority record also prevents reopen on a replacement DB.
            self._database_connection = sqlite3.connect(
                self.database, timeout=10, isolation_level=None,
                check_same_thread=False,
            )
            self._database_connection.execute("PRAGMA synchronous=FULL")
            self._verify_registry_storage()
            with self._connect() as db:
                metadata_exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' "
                    "AND name='registry_metadata'",
                ).fetchone() is not None
                if self._database_created:
                    if metadata_exists:
                        raise OwnershipError(
                            "New registry database already contains metadata")
                    db.execute(
                        "CREATE TABLE registry_metadata "
                        "(registry_token TEXT PRIMARY KEY NOT NULL)"
                    )
                    db.execute(
                        "INSERT INTO registry_metadata(registry_token) VALUES (?)",
                        (self._authority_token,),
                    )
                else:
                    if not metadata_exists:
                        raise OwnershipError(
                            "Existing registry database lacks authority metadata")
                    metadata = db.execute(
                        "SELECT registry_token FROM registry_metadata",
                    ).fetchall()
                    if metadata != [(self._authority_token,)]:
                        raise OwnershipError(
                            "Registry database authority token does not match")
                self._metadata_ready = True
                db.execute("""CREATE TABLE IF NOT EXISTS intents (
                attempt TEXT PRIMARY KEY, root_path TEXT NOT NULL,
                root_device INTEGER NOT NULL, root_inode INTEGER NOT NULL,
                git_path TEXT NOT NULL, git_device INTEGER NOT NULL,
                git_inode INTEGER NOT NULL, common_path TEXT NOT NULL,
                common_device INTEGER NOT NULL, common_inode INTEGER NOT NULL,
                containment TEXT NOT NULL UNIQUE, payload TEXT NOT NULL,
                guard TEXT, permit TEXT, permit_state TEXT NOT NULL, process TEXT,
                unit TEXT, expected_cgroup TEXT, reported_cgroup TEXT,
                host TEXT, boot TEXT, sandbox_identity TEXT, permit_binding TEXT,
                revoked_from TEXT, revocation_anomaly TEXT
            )""")
                self._verify_schema(db)
            self._schema_ready = True
        except OwnershipError:
            if self._database_connection is not None:
                self._database_connection.close()
                self._database_connection = None
            raise
        except (sqlite3.Error, OSError) as exc:
            if self._database_connection is not None:
                self._database_connection.close()
                self._database_connection = None
            raise OwnershipError("Launch registry schema is invalid") from exc

    def _initialize_registry_authority(self) -> None:
        """Create or verify a durable sidecar binding this directory to its DB."""
        try:
            database_path_info = self.database.lstat()
        except FileNotFoundError:
            database_path_info = None
        try:
            authority_path_info = self.authority.lstat()
        except FileNotFoundError:
            authority_path_info = None

        if database_path_info is None and authority_path_info is None:
            self._create_registry_authority()
            return
        if database_path_info is None or authority_path_info is None:
            raise OwnershipError(
                "Registry database and authority record must be present together"
            )

        database_fd = authority_fd = -1
        try:
            directory_fd = os.open(
                self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            )
            try:
                directory_info = os.fstat(directory_fd)
                if ((directory_info.st_dev, directory_info.st_ino)
                        != self._directory_identity):
                    raise OwnershipError("Launch registry directory identity changed")
                database_fd = os.open(
                    "ownership.sqlite3", os.O_RDWR | os.O_NOFOLLOW,
                    dir_fd=directory_fd,
                )
                authority_fd = os.open(
                    "ownership.authority", os.O_RDONLY | os.O_NOFOLLOW,
                    dir_fd=directory_fd,
                )
            finally:
                os.close(directory_fd)
            database_info = os.fstat(database_fd)
            authority_info = os.fstat(authority_fd)
            self._validate_private_file(database_info, "database")
            self._validate_private_file(authority_info, "authority")
            record = self._read_authority_record(authority_fd)
        except OSError as exc:
            raise OwnershipError("Registry authority files are unavailable") from exc
        finally:
            if database_fd >= 0:
                os.close(database_fd)
            if authority_fd >= 0:
                os.close(authority_fd)

        self._database_identity = (database_info.st_dev, database_info.st_ino)
        self._authority_identity = (authority_info.st_dev, authority_info.st_ino)
        self._validate_authority_record(record)
        if ((record["directory_device"], record["directory_inode"])
                != self._directory_identity):
            raise OwnershipError("Registry authority directory binding changed")
        if ((record["database_device"], record["database_inode"])
                != self._database_identity):
            raise OwnershipError("Registry database differs from its authority record")
        if ((record["authority_device"], record["authority_inode"])
                != self._authority_identity):
            raise OwnershipError("Registry authority file identity changed")
        self._authority_record = record
        self._authority_token = record["token"]

    def _create_registry_authority(self) -> None:
        """Create fresh database and authority files without following symlinks."""
        try:
            database_fd = os.open(
                self.database,
                os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW,
                0o600,
            )
        except OSError as exc:
            raise OwnershipError("Could not create registry database") from exc
        authority_fd = -1
        try:
            os.fchmod(database_fd, 0o600)
            database_info = os.fstat(database_fd)
            self._validate_private_file(database_info, "database")
            authority_token = secrets.token_hex(32)
            authority_fd = os.open(
                self.authority,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                0o600,
            )
            os.fchmod(authority_fd, 0o600)
            authority_info = os.fstat(authority_fd)
            self._validate_private_file(authority_info, "authority")
            record: dict[str, object] = {
                "format": "peach-registry-authority-v1",
                "directory_device": self._directory_identity[0],
                "directory_inode": self._directory_identity[1],
                "database_device": database_info.st_dev,
                "database_inode": database_info.st_ino,
                "authority_device": authority_info.st_dev,
                "authority_inode": authority_info.st_ino,
                "token": authority_token,
            }
            contents = json.dumps(record, sort_keys=True,
                                  separators=(",", ":")).encode("ascii") + b"\n"
            view = memoryview(contents)
            while view:
                written = os.write(authority_fd, view)
                if written <= 0:
                    raise OSError("Short write while creating registry authority")
                view = view[written:]
            os.fsync(authority_fd)
            directory_fd = os.open(
                self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            )
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            self._database_identity = (database_info.st_dev, database_info.st_ino)
            self._authority_identity = (authority_info.st_dev, authority_info.st_ino)
            self._authority_token = authority_token
            self._authority_record = record
            self._database_created = True
        except BaseException:
            if authority_fd >= 0:
                os.close(authority_fd)
            os.close(database_fd)
            raise
        else:
            os.close(authority_fd)
            os.close(database_fd)

    @staticmethod
    def _validate_private_file(info: os.stat_result, description: str) -> None:
        """Require a regular current-user file with owner read/write only."""
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise OwnershipError(f"Registry {description} file is not private")

    def _verify_authority_metadata(self, db: sqlite3.Connection) -> None:
        """Require the database metadata row to match the durable authority."""
        rows = db.execute("PRAGMA table_info(registry_metadata)").fetchall()
        expected = (("registry_token", "TEXT", 1, None, 1),)
        actual = tuple((row[1], row[2].upper(), row[3], row[4], row[5])
                       for row in rows)
        if actual != expected:
            raise OwnershipError("Registry authority metadata schema changed")
        metadata = db.execute(
            "SELECT registry_token FROM registry_metadata",
        ).fetchall()
        if metadata != [(self._authority_token,)]:
            raise OwnershipError("Registry database authority token changed")
        if db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' "
                "AND tbl_name='registry_metadata' LIMIT 1").fetchone():
            raise OwnershipError("Registry authority metadata has a trigger")

    @staticmethod
    def _read_authority_record(descriptor: int) -> dict[str, object]:
        """Read a bounded, duplicate-free authority document from its open fd."""
        try:
            os.lseek(descriptor, 0, os.SEEK_SET)
            chunks = bytearray()
            while len(chunks) <= 4096:
                chunk = os.read(descriptor, min(1024, 4097 - len(chunks)))
                if not chunk:
                    break
                chunks.extend(chunk)
            if len(chunks) > 4096:
                raise ValueError("Authority record is too large")

            def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
                result: dict[str, object] = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError("Authority record has duplicate keys")
                    result[key] = value
                return result

            record = json.loads(
                chunks.decode("ascii"), object_pairs_hook=reject_duplicates,
            )
        except (UnicodeError, json.JSONDecodeError, OSError, RecursionError,
                ValueError) as exc:
            raise OwnershipError("Registry authority record is malformed") from exc
        if not isinstance(record, dict):
            raise OwnershipError("Registry authority record is malformed")
        return record

    @staticmethod
    def _validate_authority_record(record: dict[str, object]) -> None:
        """Validate exact authority fields and primitive types."""
        expected = {
            "format", "directory_device", "directory_inode", "database_device",
            "database_inode", "authority_device", "authority_inode", "token",
        }
        if (set(record) != expected
                or record["format"] != "peach-registry-authority-v1"
                or any(type(record[key]) is not int or record[key] < 0
                       for key in expected - {"format", "token"})
                or any(record[key] == 0 for key in (
                    "directory_inode", "database_inode", "authority_inode"))
                or not isinstance(record["token"], str)
                or re.fullmatch(r"[0-9a-f]{64}", record["token"]) is None):
            raise OwnershipError("Registry authority record is invalid")

    @staticmethod
    def _verify_schema(db: sqlite3.Connection | _RegistryConnection) -> None:
        """Reject a stale or partial table instead of failing on later queries."""
        rows = db.execute("PRAGMA table_info(intents)").fetchall()
        actual = tuple((row[1], row[2].upper(), row[3], row[4], row[5])
                       for row in rows)
        if actual != _SCHEMA:
            raise OwnershipError("Launch registry schema does not match this version")
        unique_indexes = set()
        for index in db.execute("PRAGMA index_list(intents)"):
            if index[2]:
                columns = tuple(row[0] for row in db.execute(
                    "SELECT name FROM pragma_index_info(?)", (index[1],)))
                unique_indexes.add((index[3], columns))
        if unique_indexes != {("pk", ("attempt",)),
                              ("u", ("containment",))}:
            raise OwnershipError("Launch registry uniqueness constraints differ")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' "
                       "AND tbl_name='intents' LIMIT 1").fetchone():
            raise OwnershipError("Launch registry table has unexpected triggers")

    @contextmanager
    def _connect(self) -> Iterator[_RegistryConnection]:
        """Serialize access to the pinned database and recheck its identity."""
        with self._database_lock:
            _verify_current_process_identity(self._owner_identity)
            self._verify_registry_storage()
            db = self._database_connection
            if db is None:
                raise OwnershipError("Launch registry connection is closed")
            if self._connection_active:
                raise OwnershipError("Nested launch registry transactions are invalid")
            self._connection_active = True
            try:
                self._connection_generation += 1
                if self._schema_ready:
                    try:
                        self._verify_schema(db)
                    except sqlite3.Error as exc:
                        raise OwnershipError(
                            "Launch registry schema is invalid") from exc
                scoped_connection = _RegistryConnection(
                    self, db, self._connection_generation, threading.get_ident(),
                    self._owner_identity,
                )
                yield scoped_connection
            finally:
                try:
                    if db.in_transaction:
                        db.rollback()
                    self._verify_registry_storage()
                    if self._schema_ready:
                        try:
                            self._verify_schema(db)
                        except sqlite3.Error as exc:
                            raise OwnershipError(
                                "Launch registry schema is invalid") from exc
                finally:
                    self._connection_active = False

    def _verify_registry_storage(self) -> None:
        """Reject changes to pinned registry files, authority, metadata or schema.

        The sidecar is a durable substitution detector. Because it shares the
        current user's private directory, it is not an authority against a
        malicious same-UID process that can replace both files.
        """
        _verify_current_process_identity(self._owner_identity)
        directory_fd = database_fd = authority_fd = -1
        try:
            directory_fd = os.open(
                self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            )
            directory_info = os.fstat(directory_fd)
            database_fd = os.open(
                "ownership.sqlite3", os.O_RDWR | os.O_NOFOLLOW,
                dir_fd=directory_fd,
            )
            authority_fd = os.open(
                "ownership.authority", os.O_RDONLY | os.O_NOFOLLOW,
                dir_fd=directory_fd,
            )
            database_info = os.fstat(database_fd)
            authority_info = os.fstat(authority_fd)
            authority_record = self._read_authority_record(authority_fd)
            if (not stat.S_ISDIR(directory_info.st_mode)
                    or directory_info.st_uid != os.geteuid()
                    or directory_info.st_mode & 0o077
                    or (directory_info.st_dev, directory_info.st_ino)
                    != self._directory_identity):
                raise OwnershipError("Launch registry directory identity changed")
            self._validate_private_file(database_info, "database")
            self._validate_private_file(authority_info, "authority")
            if (self._database_identity is None
                    or (database_info.st_dev, database_info.st_ino)
                    != self._database_identity):
                raise OwnershipError("Launch registry database identity changed")
            if (self._authority_identity is None
                    or (authority_info.st_dev, authority_info.st_ino)
                    != self._authority_identity):
                raise OwnershipError("Launch registry authority identity changed")
            self._validate_authority_record(authority_record)
            if (authority_record != self._authority_record
                    or authority_record["directory_device"]
                    != self._directory_identity[0]
                    or authority_record["directory_inode"]
                    != self._directory_identity[1]
                    or authority_record["database_device"] != database_info.st_dev
                    or authority_record["database_inode"] != database_info.st_ino
                    or authority_record["authority_device"] != authority_info.st_dev
                    or authority_record["authority_inode"] != authority_info.st_ino
                    or authority_record["token"] != self._authority_token):
                raise OwnershipError("Registry authority binding changed")
            if self._database_connection is not None:
                if self._metadata_ready:
                    self._verify_authority_metadata(self._database_connection)
                if self._schema_ready:
                    self._verify_schema(self._database_connection)
        except OSError as exc:
            raise OwnershipError("Launch registry storage is unavailable") from exc
        except sqlite3.Error as exc:
            raise OwnershipError("Launch registry schema is invalid") from exc
        finally:
            for descriptor in (authority_fd, database_fd, directory_fd):
                if descriptor >= 0:
                    os.close(descriptor)

    def close(self) -> None:
        """Close the pinned database after all registry operations have ended."""
        _verify_current_process_identity(self._owner_identity)
        with self._database_lock:
            if self._connection_active:
                raise OwnershipError("Cannot close an active launch registry")
            connection = self._database_connection
            if connection is not None:
                connection.close()
                self._database_connection = None

    def __del__(self) -> None:
        """Release the SQLite handle when an unused registry is collected."""
        connection = getattr(self, "_database_connection", None)
        if connection is not None:
            try:
                connection.close()
            except sqlite3.Error:
                # Destructors cannot report cleanup failures to their caller.
                pass

    def _verify_controller_lock_descriptors(
            self, workspace: WorktreeIdentity, lock_fd: int, common_fd: int,
            expected: _ControllerAcquisition | None = None
            ) -> tuple[int, int, int, int]:
        """Verify exact lock paths, descriptors, and exclusive flock ownership."""
        if (type(lock_fd) is not int or lock_fd < 0
                or type(common_fd) is not int or common_fd < 0):
            raise OwnershipError("Controller lock descriptors are invalid")
        lock_path = self.directory / (
            hashlib.sha256(os.fsencode(workspace.root.path)).hexdigest() + ".lock")
        common_path = workspace.common_dir.path
        try:
            lock_path_stat = os.stat(lock_path, follow_symlinks=False)
            lock_fd_stat = os.fstat(lock_fd)
            common_path_stat = os.stat(common_path, follow_symlinks=False)
            common_fd_stat = os.fstat(common_fd)
        except OSError as exc:
            raise OwnershipError("Controller lock descriptors are unavailable") from exc
        lock_identity = (lock_fd_stat.st_dev, lock_fd_stat.st_ino)
        common_identity = (common_fd_stat.st_dev, common_fd_stat.st_ino)
        if (not stat.S_ISREG(lock_path_stat.st_mode)
                or lock_path_stat.st_uid != os.geteuid()
                or lock_path_stat.st_mode & 0o077
                or lock_identity != (lock_path_stat.st_dev, lock_path_stat.st_ino)):
            raise OwnershipError("Controller lock file identity changed")
        if (not stat.S_ISDIR(common_path_stat.st_mode)
                or common_identity != (common_path_stat.st_dev, common_path_stat.st_ino)
                or common_identity != (workspace.common_dir.device,
                                       workspace.common_dir.inode)):
            raise OwnershipError("Controller common-directory identity changed")
        if expected is not None and (
                expected.registry is not self
                or expected.workspace != workspace
                or expected.lock_fd != lock_fd
                or expected.common_fd != common_fd
                or expected.lock_device != lock_identity[0]
                or expected.lock_inode != lock_identity[1]
                or expected.common_device != common_identity[0]
                or expected.common_inode != common_identity[1]):
            raise OwnershipError("Controller acquisition binding changed")
        self._verify_exclusive_flock(
            lock_fd, lock_path, os.O_RDWR | os.O_NOFOLLOW, "workspace",
            lock_identity,
        )
        self._verify_exclusive_flock(
            common_fd, common_path, os.O_DIRECTORY | os.O_NOFOLLOW,
            "common Git", common_identity,
        )
        self._verify_path_identity(lock_path, lock_identity, "workspace lock")
        self._verify_path_identity(common_path, common_identity,
                                   "common Git directory")
        return (*lock_identity, *common_identity)

    @staticmethod
    def _verify_exclusive_flock(fd: int, path: Path, flags: int,
                                description: str,
                                expected_identity: tuple[int, int]) -> None:
        """Prove the path and probe descriptor match the locked inode."""
        try:
            probe_fd = os.open(path, flags)
        except OSError as exc:
            raise OwnershipError(
                f"Could not verify the {description} lock") from exc
        try:
            held_info = os.fstat(fd)
            probe_info = os.fstat(probe_fd)
            expected = (expected_identity[0], expected_identity[1])
            if ((held_info.st_dev, held_info.st_ino) != expected
                    or (probe_info.st_dev, probe_info.st_ino) != expected):
                raise OwnershipError(f"The {description} lock identity changed")
            try:
                fcntl.flock(probe_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                try:
                    # A blocked independent open plus success on the controller's
                    # open-file description proves that this descriptor owns it.
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise OwnershipError(
                        f"Controller does not own the {description} lock"
                    ) from exc
            else:
                fcntl.flock(probe_fd, fcntl.LOCK_UN)
                raise OwnershipError(
                    f"Controller no longer holds the {description} lock"
                )
        except OSError as exc:
            raise OwnershipError(
                f"Could not verify the {description} lock") from exc
        finally:
            os.close(probe_fd)
        LaunchRegistry._verify_path_identity(path, expected, description)
        try:
            held_after = os.fstat(fd)
        except OSError as exc:
            raise OwnershipError(
                f"The {description} lock descriptor is unavailable") from exc
        if (held_after.st_dev, held_after.st_ino) != expected:
            raise OwnershipError(f"The {description} lock identity changed")

    @staticmethod
    def _verify_path_identity(path: Path, expected: tuple[int, int],
                              description: str) -> None:
        """Require a lock path to still name its pinned descriptor inode."""
        try:
            info = os.stat(path, follow_symlinks=False)
        except OSError as exc:
            raise OwnershipError(f"The {description} path is unavailable") from exc
        if (info.st_dev, info.st_ino) != (expected[0], expected[1]):
            raise OwnershipError(f"The {description} identity changed")

    def _verify_guard_lock_descriptors(
            self, proof: _ControllerAcquisition,
            workspace: WorktreeIdentity, lock_fd: int, common_fd: int,
            owner_identity: ProcessIdentity) -> None:
        """Verify duplicated guard descriptors still own the acquired locks."""
        if (proof.registry is not self or proof.workspace != workspace
                or proof.owner_identity != owner_identity):
            raise OwnershipError("Guard acquisition binding changed")
        try:
            lock_info = os.fstat(lock_fd)
            common_info = os.fstat(common_fd)
        except OSError as exc:
            raise OwnershipError("Guard lock descriptors are unavailable") from exc
        lock_identity = (lock_info.st_dev, lock_info.st_ino)
        common_identity = (common_info.st_dev, common_info.st_ino)
        if (lock_identity != (proof.lock_device, proof.lock_inode)
                or common_identity != (proof.common_device, proof.common_inode)
                or common_identity != (workspace.common_dir.device,
                                       workspace.common_dir.inode)):
            raise OwnershipError("Guard lock descriptor identity changed")
        lock_path = self.directory / (
            hashlib.sha256(os.fsencode(workspace.root.path)).hexdigest() + ".lock")
        try:
            lock_path_info = os.stat(lock_path, follow_symlinks=False)
            common_path_info = os.stat(workspace.common_dir.path,
                                       follow_symlinks=False)
        except OSError as exc:
            raise OwnershipError("Guard lock path is unavailable") from exc
        if (not stat.S_ISREG(lock_path_info.st_mode)
                or lock_path_info.st_uid != os.geteuid()
                or lock_path_info.st_mode & 0o077
                or (lock_path_info.st_dev, lock_path_info.st_ino)
                != lock_identity):
            raise OwnershipError("Guard workspace lock path changed")
        if (not stat.S_ISDIR(common_path_info.st_mode)
                or (common_path_info.st_dev, common_path_info.st_ino)
                != common_identity):
            raise OwnershipError("Guard common-Git directory changed")
        self._verify_exclusive_flock(
            lock_fd, lock_path, os.O_RDWR | os.O_NOFOLLOW,
            "workspace", lock_identity,
        )
        self._verify_exclusive_flock(
            common_fd, workspace.common_dir.path,
            os.O_DIRECTORY | os.O_NOFOLLOW, "common Git", common_identity,
        )

    def _consume_controller_acquisition(
            self, capability: object | None) -> _ControllerAcquisition:
        """Consume a private, one-use capability minted only by ``acquire``."""
        try:
            with self._acquisition_lock:
                proof = self._pending_acquisitions.pop(capability, None)
        except TypeError as exc:
            raise OwnershipError("Controller acquisition capability is invalid") from exc
        if proof is None:
            raise OwnershipError(
                "Controller must be constructed through LaunchRegistry.acquire"
            )
        return proof

    def _verify_controller_acquisition(
            self, proof: _ControllerAcquisition, workspace: WorktreeIdentity,
            lock_fd: int, common_fd: int,
            owner_identity: ProcessIdentity) -> None:
        """Recheck capability bindings and both locks before controller work."""
        if (proof.registry is not self or proof.workspace != workspace
                or proof.owner_identity != owner_identity):
            raise OwnershipError("Controller acquisition binding changed")
        self._verify_controller_lock_descriptors(
            workspace, lock_fd, common_fd, proof)

    def _verify_controller_descriptor_handles(
            self, proof: _ControllerAcquisition, lock_fd: int,
            common_fd: int, *, allow_released: bool = False) -> None:
        """Verify original descriptor numbers and inodes before releasing locks."""
        if proof.registry is not self:
            raise OwnershipError("Controller acquisition belongs to another registry")
        descriptors = (
            (lock_fd, proof.lock_fd, proof.lock_device, proof.lock_inode),
            (common_fd, proof.common_fd, proof.common_device, proof.common_inode),
        )
        for descriptor, expected_fd, device, inode in descriptors:
            if allow_released and descriptor == -1:
                continue
            if type(descriptor) is not int or descriptor != expected_fd:
                raise OwnershipError("Controller lock descriptor was replaced")
            try:
                info = os.fstat(descriptor)
            except OSError as exc:
                raise OwnershipError("Controller lock descriptor is unavailable") from exc
            if (info.st_dev, info.st_ino) != (device, inode):
                raise OwnershipError("Controller lock descriptor identity changed")

    def acquire(self, workspace: Path) -> "Controller":
        """Acquire the stable workspace controller lock, resolving symlinks.

        The same canonical worktree and Git identity are rechecked after lock
        acquisition; ambiguous mount aliases are rejected by workspace inspection.
        """
        identity = WorktreeIdentity.inspect(Path(workspace).resolve(strict=True))
        key = hashlib.sha256(os.fsencode(identity.root.path)).hexdigest()
        fd = os.open(self.directory / (key + ".lock"),
                     os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        common_fd = -1
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise OwnershipError("Workspace already has a controller") from exc
            # Match workspace._locked: serialize against other PEACH Git operations
            # on the common directory, including sibling linked worktrees.
            common_fd = os.open(identity.common_dir.path, os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                fcntl.flock(common_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise OwnershipError("Common Git directory is already locked") from exc
            common_stat = os.fstat(common_fd)
            if (common_stat.st_dev, common_stat.st_ino) != (
                    identity.common_dir.device, identity.common_dir.inode):
                raise OwnershipError("Common Git directory changed before locking")
            identity.verify()
            with self._connect() as db:
                row = db.execute(
                    "SELECT attempt FROM intents WHERE root_path=? OR "
                    "(root_device=? AND root_inode=?) OR git_path=? OR "
                    "(git_device=? AND git_inode=?) OR common_path=? OR "
                    "(common_device=? AND common_inode=?) LIMIT 1",
                    (str(identity.root.path), identity.root.device,
                     identity.root.inode, str(identity.git_dir.path),
                     identity.git_dir.device, identity.git_dir.inode,
                     str(identity.common_dir.path), identity.common_dir.device,
                     identity.common_dir.inode),
                ).fetchone()
            if row:
                raise OwnershipError("Workspace has an unresolved launch intent")
            process_identity = ProcessIdentity.current()
            lock_device, lock_inode, common_device, common_inode = (
                self._verify_controller_lock_descriptors(
                    identity, fd, common_fd))
            proof = _ControllerAcquisition(
                self, identity, process_identity, fd, common_fd,
                lock_device, lock_inode, common_device, common_inode,
            )
            capability = object()
            with self._acquisition_lock:
                self._pending_acquisitions[capability] = proof
            return Controller(
                self, identity, fd, common_fd, process_identity,
                _acquisition=capability,
            )
        except BaseException:
            if common_fd >= 0:
                os.close(common_fd)
            os.close(fd)
            raise

    def observe_unresolved(self, attempt: str) -> RecoveryObservation:
        """Inspect a durable attempt without changing its ownership or permit.

        This is diagnostic evidence after controller restart, not a complete
        recovery protocol. Invalid records fail closed and an unresolved row
        continues to block admission even when its recorded PID is absent.
        """
        with self._connect() as db:
            row = db.execute(
                "SELECT permit_state, permit, guard, process, containment, unit, "
                "expected_cgroup, reported_cgroup, host, boot, sandbox_identity, "
                "permit_binding, revoked_from, revocation_anomaly "
                "FROM intents "
                "WHERE attempt=?", (attempt,)).fetchone()
        if row is None:
            raise OwnershipError("Unknown launch intent")
        (permit_state, permit, guard_text, process_text, containment, unit,
         expected_cgroup, reported_cgroup, host, boot,
         sandbox_identity, permit_binding_text, revoked_from,
         revocation_anomaly) = row
        if permit_state not in {"pending", "issued", "revoked", "consumed"}:
            raise OwnershipError("Invalid permit state")
        try:
            if revocation_anomaly is not None:
                raise ValueError("Record retains a revocation anomaly")
            if permit_state == "pending":
                if permit is not None or permit_binding_text is not None:
                    raise ValueError("Pending permit has issued permit evidence")
                if revoked_from is not None:
                    raise ValueError("Pending permit retains revocation origin")
            elif permit_state == "issued":
                if not isinstance(permit, str) or not permit:
                    raise ValueError("Issued permit is missing")
                if revoked_from is not None:
                    raise ValueError("Issued permit retains revocation origin")
            elif permit_state == "consumed":
                if permit is not None:
                    raise ValueError("Consumed permit retained")
                if revoked_from is not None:
                    raise ValueError("Consumed permit retains revocation origin")
            else:
                if permit is not None:
                    raise ValueError("Revoked permit retained")
            guard = None
            if guard_text is not None:
                guard = observe_process(ProcessIdentity(**json.loads(guard_text)))
            process = None
            if process_text is not None:
                data = json.loads(process_text)
                if (not isinstance(data, dict) or set(data) != {
                        "identity", "containment", "process_group", "session"}
                        or data["containment"] != containment
                        or type(data["process_group"]) is not int
                        or data["process_group"] <= 0
                        or type(data["session"]) is not int
                        or data["session"] <= 0):
                    raise ValueError("Invalid process record")
                process = observe_process(ProcessIdentity(**data["identity"]))
            binding_fields = (unit, expected_cgroup, host, boot, sandbox_identity)
            if (all(value is None for value in binding_fields)
                    and reported_cgroup is None):
                binding = None
            elif any(value is None for value in binding_fields):
                raise ValueError("Partial containment binding")
            else:
                binding = ContainmentBinding(
                    unit, expected_cgroup, host, boot, sandbox_identity,
                    reported_cgroup,
                )
            permit_snapshot = None
            if permit_binding_text is not None:
                permit_snapshot = _validate_snapshot_binding(
                    permit_binding_text, unit, expected_cgroup,
                    reported_cgroup, host, boot, sandbox_identity,
                )
            if permit_state == "issued" and permit_snapshot is None:
                raise ValueError("Issued permit has no binding snapshot")
            if permit_state == "consumed" and permit_snapshot is None:
                raise ValueError("Consumed permit has no binding snapshot")
            if permit_state == "revoked":
                if not _revoked_record_is_consistent(
                        permit, permit_binding_text, revoked_from,
                        revocation_anomaly, unit, expected_cgroup,
                        reported_cgroup, host, boot, sandbox_identity):
                    raise ValueError("Revoked permit record is inconsistent")
        except (RecursionError, ValueError, TypeError, KeyError,
                json.JSONDecodeError) as exc:
            raise OwnershipError("Invalid ownership evidence") from exc
        return RecoveryObservation(
            attempt,
            permit_state,
            guard,
            process,
            binding,
            permit_snapshot,
            revoked_from,
            revocation_anomaly,
            False,
        )

    def revoke_unconsumed_on_recovery(self, attempt: str, workspace: Path) -> None:
        """Durably revoke a pending permit without clearing the unresolved intent.

        A surviving guard can still hold the workspace locks after its controller
        has crashed, so recovery cannot require those locks to revoke a permit.
        The same SQLite write transaction serializes this update with admission.
        The full workspace identity must still match the recorded attempt.

        This only revokes the permit; it does not prove the guard or its unit
        stopped, authorize reattachment, or make the workspace safe to reuse.
        Callers must control access to the registry and reconcile those facts.
        A consumed or malformed state is left unchanged and raises OwnershipError.
        """
        identity = WorktreeIdentity.inspect(Path(workspace).resolve(strict=True))
        try:
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                identity.verify()
                row = db.execute(
                    "SELECT permit_state, permit, permit_binding, revoked_from, "
                    "revocation_anomaly, unit, expected_cgroup, reported_cgroup, "
                    "host, boot, sandbox_identity "
                    "FROM intents WHERE attempt=? "
                    "AND root_path=? AND root_device=? AND root_inode=? "
                    "AND git_path=? AND git_device=? AND git_inode=? "
                    "AND common_path=? AND common_device=? AND common_inode=?",
                    (attempt, *workspace_values(identity)),
                ).fetchone()
                if row is None:
                    raise OwnershipError("Recovery attempt or workspace does not match")
                (state, permit, permit_binding, existing_revoked_from,
                 existing_anomaly, unit, expected_cgroup, reported_cgroup,
                 host, boot, sandbox_identity) = row
                if state in {"consumed"} or state not in {
                        "pending", "issued", "revoked"}:
                    raise OwnershipError("Attempt cannot be revoked during recovery")
                if state == "revoked":
                    if not _revoked_record_is_consistent(
                            permit, permit_binding, existing_revoked_from,
                            existing_anomaly, unit, expected_cgroup,
                            reported_cgroup, host, boot, sandbox_identity):
                        raise OwnershipError(
                            "Attempt cannot be revoked: revoked record is inconsistent"
                        )
                else:
                    anomaly = _revocation_anomaly(
                        state, permit, permit_binding, existing_revoked_from,
                        existing_anomaly, unit, expected_cgroup,
                        reported_cgroup, host, boot, sandbox_identity,
                    )
                    revoked_from = (state if existing_revoked_from is None
                                    else existing_revoked_from)
                    result = db.execute(
                        "UPDATE intents SET permit=NULL, permit_state='revoked', "
                        "revoked_from=?, revocation_anomaly=? WHERE "
                        "attempt=? AND permit_state=? AND revoked_from IS ? "
                        "AND permit IS ? AND permit_binding IS ? "
                        "AND revocation_anomaly IS ? AND root_path=? "
                        "AND root_device=? AND root_inode=? AND git_path=? "
                        "AND git_device=? AND git_inode=? AND common_path=? "
                        "AND common_device=? AND common_inode=?",
                        (revoked_from, anomaly, attempt, state,
                         existing_revoked_from, permit, permit_binding,
                         existing_anomaly, *workspace_values(identity)),
                    )
                    if result.rowcount != 1:
                        db.rollback()
                        raise OwnershipError(
                            "Recovery attempt changed while being revoked"
                        )
                identity.verify()
                db.commit()
                # The committed revoked state is durable evidence even if the
                # workspace changes in the commit window. Detect that drift
                # before reporting recovery success; do not attempt to undo it.
                identity.verify()
        except (sqlite3.Error, OSError) as exc:
            raise OwnershipError("Could not durably revoke recovery permit") from exc

    def authorize_reattachment(self, attempt: str,
                               workspace: Path) -> None:
        """Deny production reattachment until exact recovery is implemented."""
        del workspace
        raise OwnershipError(
            f"Production reattachment is disabled for unresolved attempt {attempt}"
        )


class Controller:
    """Exclusive fixture controller; closing never clears durable ownership."""

    def __init__(self, registry: LaunchRegistry, workspace: WorktreeIdentity,
                 lock_fd: int, common_fd: int,
                 owner_identity: ProcessIdentity, *,
                 _acquisition: object | None = None) -> None:
        """Create a controller only from a live registry acquisition token.

        Direct construction without the one-use token minted inside
        ``LaunchRegistry.acquire`` is rejected. The token binds the registry,
        workspace, process identity, descriptor numbers, and locked inodes.
        """
        if type(registry) is not LaunchRegistry:
            raise OwnershipError("Controller requires a native LaunchRegistry")
        proof = registry._consume_controller_acquisition(_acquisition)
        if (proof.workspace != workspace or proof.owner_identity != owner_identity
                or proof.lock_fd != lock_fd or proof.common_fd != common_fd):
            raise OwnershipError("Controller acquisition binding changed")
        _verify_current_process_identity(owner_identity)
        registry._verify_controller_acquisition(
            proof, workspace, lock_fd, common_fd, owner_identity)
        self.registry = registry
        self.workspace = workspace
        self._lock_fd = lock_fd
        self._common_fd = common_fd
        self._owner_identity = owner_identity
        self._acquisition_proof = proof
        self._lifecycle_lock = threading.RLock()
        self._closing = False
        self._closed = False

    @property
    def owner_identity(self) -> ProcessIdentity:
        """Return the process identity bound when this controller was acquired."""
        return self._owner_identity

    def _require_open(self) -> None:
        """Reject inherited-process use and operations after close."""
        _verify_current_process_identity(self.owner_identity)
        if self._closed or self._closing:
            raise OwnershipError("Controller is closed")
        self.registry._verify_controller_acquisition(
            self._acquisition_proof, self.workspace, self._lock_fd,
            self._common_fd, self.owner_identity)

    def _verify_mutation_binding(self) -> None:
        """Recheck process, workspace, descriptors, paths, and flocks in flight."""
        self._require_open()
        self.workspace.verify()

    @contextmanager
    def _mutation_transaction(self, db: _RegistryConnection) -> Iterator[None]:
        """Fence a controller mutation before commit and after rollback/commit."""
        db.execute("BEGIN IMMEDIATE")
        committed = False
        try:
            self._verify_mutation_binding()
            yield
            self._verify_mutation_binding()
            db.commit()
            committed = True
            # Recheck workspace and lock state before reporting success. This
            # detects post-commit drift but cannot make SQLite and filesystem
            # ownership one atomic authority; product qualification remains
            # gated on a protected authority and reconciliation protocol.
            self._verify_mutation_binding()
        except BaseException:
            if not committed:
                if db.in_transaction:
                    db.rollback()
                self._require_open()
            raise

    def close(self) -> None:
        """Release the controller lock without resolving the launch intent."""
        _verify_current_process_identity(self.owner_identity)
        with self._lifecycle_lock:
            _verify_current_process_identity(self.owner_identity)
            if self._closed:
                return
            self._acquisition_proof.registry._verify_controller_descriptor_handles(
                self._acquisition_proof, self._lock_fd, self._common_fd,
                allow_released=True)
            # Mark closing so no new mutations begin. Keep close retryable if
            # releasing the second descriptor raises after the first succeeds.
            self._closing = True
            self._release_workspace_lock()
            self._release_common_lock()
            self._closed = True
            self._closing = False

    def _release_workspace_lock(self) -> None:
        """Release this controller's workspace lock descriptor."""
        _verify_current_process_identity(self.owner_identity)
        if self._lock_fd >= 0:
            self._acquisition_proof.registry._verify_controller_descriptor_handles(
                self._acquisition_proof, self._lock_fd, -1, allow_released=True)
            os.close(self._lock_fd)
            self._lock_fd = -1

    def _release_common_lock(self) -> None:
        """Release this controller's common-Git lock descriptor."""
        _verify_current_process_identity(self.owner_identity)
        if self._common_fd >= 0:
            self._acquisition_proof.registry._verify_controller_descriptor_handles(
                self._acquisition_proof, -1, self._common_fd, allow_released=True)
            os.close(self._common_fd)
            self._common_fd = -1

    def register_guard(self, guard: object) -> None:
        """Register a guard and transfer lock references under lifecycle lock."""
        _verify_current_process_identity(self.owner_identity)
        if getattr(guard, "registry", None) is not self.registry:
            raise OwnershipError("Guard and controller registries differ")
        register = getattr(guard, "_register_from_controller", None)
        if register is None:
            raise OwnershipError("Invalid launch guard")
        _verify_current_process_identity(getattr(guard, "identity", None))
        with self._lifecycle_lock:
            self._require_open()
            register(self)

    def __enter__(self) -> "Controller":
        _verify_current_process_identity(self.owner_identity)
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def record_intent(self, intent: LaunchIntent) -> None:
        """Persist one intent before creating a guard or issuing a permit."""
        _verify_current_process_identity(self.owner_identity)
        with self._lifecycle_lock:
            self._require_open()
            self.workspace.verify()
            w = self.workspace
            with self.registry._connect() as db:
                with self._mutation_transaction(db):
                    conflict = db.execute(
                        "SELECT 1 FROM intents WHERE attempt=? OR root_path=? OR "
                        "(root_device=? AND root_inode=?) OR git_path=? OR "
                        "(git_device=? AND git_inode=?) OR common_path=? OR "
                        "(common_device=? AND common_inode=?) OR containment=?",
                        (intent.attempt, str(w.root.path), w.root.device,
                         w.root.inode, str(w.git_dir.path), w.git_dir.device,
                         w.git_dir.inode, str(w.common_dir.path),
                         w.common_dir.device, w.common_dir.inode, intent.containment),
                    ).fetchone()
                    if conflict:
                        raise OwnershipError("Conflicting unresolved intent")
                    self._verify_mutation_binding()
                    db.execute(
                        "INSERT INTO intents "
                        "(attempt, root_path, root_device, root_inode, git_path, "
                        "git_device, git_inode, common_path, common_device, "
                        "common_inode, containment, payload, guard, permit, "
                        "permit_state, process, unit, expected_cgroup, "
                        "reported_cgroup, host, boot, sandbox_identity, "
                        "permit_binding, revoked_from, revocation_anomaly) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                        "NULL, NULL, 'pending', NULL, NULL, NULL, NULL, NULL, "
                        "NULL, NULL, NULL, NULL, NULL)",
                        (intent.attempt, str(w.root.path), w.root.device,
                         w.root.inode, str(w.git_dir.path), w.git_dir.device,
                         w.git_dir.inode, str(w.common_dir.path), w.common_dir.device,
                         w.common_dir.inode, intent.containment,
                         json.dumps(asdict(intent), sort_keys=True)),
                    )

    def issue_permit(self, attempt: str) -> str:
        """Deny production permit issuance until a qualified authority exists."""
        del attempt
        _verify_current_process_identity(self.owner_identity)
        with self._lifecycle_lock:
            self._require_open()
            raise OwnershipError(
                "Production permit issuance is disabled: containment has not "
                "been independently qualified"
            )

    def revoke(self, attempt: str) -> None:
        """Fence an unconsumed permit under the guard's admission protocol."""
        _verify_current_process_identity(self.owner_identity)
        with self._lifecycle_lock:
            self._require_open()
            self.workspace.verify()
            with self.registry._connect() as db:
                with self._mutation_transaction(db):
                    row = db.execute(
                        "SELECT permit_state, permit, permit_binding, revoked_from, "
                        "revocation_anomaly, unit, expected_cgroup, "
                        "reported_cgroup, host, boot, sandbox_identity FROM intents "
                        "WHERE attempt=? AND root_path=? AND root_device=? "
                        "AND root_inode=? AND git_path=? AND git_device=? "
                        "AND git_inode=? AND common_path=? AND common_device=? "
                        "AND common_inode=?",
                        (attempt, *workspace_values(self.workspace)),
                    ).fetchone()
                    if row is None:
                        raise OwnershipError("Attempt cannot be fenced")
                    (state, permit, permit_binding, existing_revoked_from,
                     existing_anomaly, unit, expected_cgroup, reported_cgroup,
                     host, boot, sandbox_identity) = row
                    if state in {"pending", "issued"}:
                        anomaly = _revocation_anomaly(
                            state, permit, permit_binding, existing_revoked_from,
                            existing_anomaly, unit, expected_cgroup,
                            reported_cgroup, host, boot, sandbox_identity,
                        )
                        revoked_from = (state if existing_revoked_from is None
                                        else existing_revoked_from)
                        self._verify_mutation_binding()
                        result = db.execute(
                            "UPDATE intents SET permit_state='revoked', permit=NULL, "
                            "revoked_from=?, revocation_anomaly=? WHERE "
                            "attempt=? AND permit_state=? AND revoked_from IS ? "
                            "AND permit IS ? AND permit_binding IS ? "
                            "AND revocation_anomaly IS ? AND root_path=? "
                            "AND root_device=? AND root_inode=? AND git_path=? "
                            "AND git_device=? AND git_inode=? AND common_path=? "
                            "AND common_device=? AND common_inode=?",
                            (revoked_from, anomaly, attempt, state,
                             existing_revoked_from, permit, permit_binding,
                             existing_anomaly, *workspace_values(self.workspace)),
                        )
                        if result.rowcount != 1:
                            raise OwnershipError("Attempt cannot be fenced")
                    elif state == "revoked":
                        if not _revoked_record_is_consistent(
                                permit, permit_binding, existing_revoked_from,
                                existing_anomaly, unit, expected_cgroup,
                                reported_cgroup, host, boot, sandbox_identity):
                            raise OwnershipError(
                                "Attempt cannot be fenced: revoked record is inconsistent"
                            )
                    else:
                        raise OwnershipError("Attempt cannot be fenced")
