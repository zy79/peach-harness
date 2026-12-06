"""Durable launch ownership records for controlled IP-04A fixtures.

A single private registry must be shared by all cooperating controllers. This
module does not start processes, reconcile attempts, or qualify containment.
Unresolved records deliberately remain blocking after a controller closes.
"""

import fcntl
import hashlib
import json
import os
import secrets
import sqlite3
import stat
import threading
from contextlib import contextmanager
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

from .workspace import WorktreeIdentity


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


@dataclass(frozen=True)
class LaunchIntent:
    """Immutable fixture launch request and its preassigned containment scope."""

    attempt: str
    containment: str
    role: str
    mode: str
    checkpoint: str

    def __post_init__(self) -> None:
        """Require all intent bindings to be nonempty strings."""
        if any(not isinstance(value, str) or not value.strip()
               for value in asdict(self).values()):
            raise ValueError("Invalid launch intent")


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
)


class LaunchRegistry:
    """Private local registry shared by fixture controllers and guards.

    The directory must already exist, be owned by the current user, and be
    inaccessible to other users. Callers must protect it from role processes.
    This fixture protocol is not a production launcher or trust authority.
    """

    def __init__(self, directory: Path) -> None:
        """Open or initialize a registry in an existing private directory."""
        self.directory = Path(directory).resolve(strict=True)
        info = self.directory.stat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077):
            raise OwnershipError("Registry directory is not private")
        self.database = self.directory / "ownership.sqlite3"
        try:
            with self._connect() as db:
                db.execute("""CREATE TABLE IF NOT EXISTS intents (
                attempt TEXT PRIMARY KEY, root_path TEXT NOT NULL,
                root_device INTEGER NOT NULL, root_inode INTEGER NOT NULL,
                git_path TEXT NOT NULL, git_device INTEGER NOT NULL,
                git_inode INTEGER NOT NULL, common_path TEXT NOT NULL,
                common_device INTEGER NOT NULL, common_inode INTEGER NOT NULL,
                containment TEXT NOT NULL UNIQUE, payload TEXT NOT NULL,
                guard TEXT, permit TEXT, permit_state TEXT NOT NULL, process TEXT
            )""")
                self._verify_schema(db)
        except (sqlite3.Error, OSError) as exc:
            raise OwnershipError("Launch registry schema is invalid") from exc

    @staticmethod
    def _verify_schema(db: sqlite3.Connection) -> None:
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
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Connect with durable transactions and close the handle on exit."""
        db = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            yield db
        finally:
            db.close()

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
            return Controller(self, identity, fd, common_fd)
        except BaseException:
            if common_fd >= 0:
                os.close(common_fd)
            os.close(fd)
            raise


class Controller:
    """Exclusive fixture controller; closing never clears durable ownership."""

    def __init__(self, registry: LaunchRegistry, workspace: WorktreeIdentity,
                 lock_fd: int, common_fd: int) -> None:
        self.registry = registry
        self.workspace = workspace
        self._lock_fd = lock_fd
        self._common_fd = common_fd
        self._lifecycle_lock = threading.RLock()
        self._closed = False

    def _require_open(self) -> None:
        """Reject operations after close while called under the lifecycle lock."""
        if self._closed:
            raise OwnershipError("Controller is closed")

    def close(self) -> None:
        """Release the controller lock without resolving the launch intent."""
        with self._lifecycle_lock:
            if self._closed:
                return
            # Publish the closed state before unlocking either descriptor.
            self._closed = True
            self._release_workspace_lock()
            self._release_common_lock()

    def _release_workspace_lock(self) -> None:
        """Release this controller's workspace lock descriptor."""
        if self._lock_fd >= 0:
            os.close(self._lock_fd)
            self._lock_fd = -1

    def _release_common_lock(self) -> None:
        """Release this controller's common-Git lock descriptor."""
        if self._common_fd >= 0:
            os.close(self._common_fd)
            self._common_fd = -1

    def register_guard(self, guard: object) -> None:
        """Register a guard and transfer lock references under lifecycle lock."""
        with self._lifecycle_lock:
            self._require_open()
            register = getattr(guard, "_register_from_controller", None)
            if register is None:
                raise OwnershipError("Invalid launch guard")
            register(self)

    def __enter__(self) -> "Controller":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def record_intent(self, intent: LaunchIntent) -> None:
        """Persist one intent before creating a guard or issuing a permit."""
        with self._lifecycle_lock:
            self._require_open()
            self.workspace.verify()
            w = self.workspace
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                try:
                    self.workspace.verify()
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
                    db.execute("INSERT INTO intents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                               "NULL, NULL, 'pending', NULL)",
                               (intent.attempt, str(w.root.path), w.root.device,
                                w.root.inode, str(w.git_dir.path), w.git_dir.device,
                                w.git_dir.inode, str(w.common_dir.path), w.common_dir.device,
                                w.common_dir.inode, intent.containment,
                                json.dumps(asdict(intent), sort_keys=True)))
                    self.workspace.verify()
                    db.commit()
                except BaseException:
                    db.rollback()
                    raise

    def issue_permit(self, attempt: str) -> str:
        """Issue one unpredictable permit after the guard has registered."""
        with self._lifecycle_lock:
            self._require_open()
            self.workspace.verify()
            token = secrets.token_hex(32)
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                self.workspace.verify()
                result = db.execute(
                    "UPDATE intents SET permit=?, permit_state='issued' WHERE "
                    "attempt=? AND root_path=? AND root_device=? AND root_inode=? "
                    "AND git_path=? AND git_device=? AND git_inode=? "
                    "AND common_path=? AND common_device=? AND common_inode=? "
                    "AND guard IS NOT NULL AND permit_state='pending'",
                    (token, attempt, *workspace_values(self.workspace)),
                )
                if result.rowcount != 1:
                    raise OwnershipError("Guard absent or permit already issued")
                self.workspace.verify()
                db.commit()
            return token

    def revoke(self, attempt: str) -> None:
        """Fence an unconsumed permit under the guard's admission protocol."""
        with self._lifecycle_lock:
            self._require_open()
            self.workspace.verify()
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                self.workspace.verify()
                result = db.execute(
                    "UPDATE intents SET permit_state='revoked', permit=NULL WHERE "
                    "attempt=? AND root_path=? AND root_device=? AND root_inode=? "
                    "AND git_path=? AND git_device=? AND git_inode=? "
                    "AND common_path=? AND common_device=? AND common_inode=? "
                    "AND permit_state IN ('pending', 'issued')",
                    (attempt, *workspace_values(self.workspace)),
                )
                if result.rowcount != 1:
                    raise OwnershipError("Attempt cannot be fenced")
                self.workspace.verify()
                db.commit()
