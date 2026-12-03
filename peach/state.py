"""Persist workflow state and the audit events that explain its changes.

Each run has one current-state row and an ordered history of events. A
transition updates both in one SQLite transaction, so reopening the store
after a failure cannot expose just one half of the change.
"""

import json
import os
import sqlite3
import stat
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .artifacts import ArtifactStore, _private_directory, _require_private


_SCHEMA_VERSION = 1


class DuplicateCommandError(ValueError):
    """A committed event already uses the requested command ID."""


class StateConflictError(ValueError):
    """The workflow is no longer at the expected state version."""


@dataclass(frozen=True)
class RunState:
    """The current stage and version for a persisted run.

    The version starts at one and advances once per committed transition.
    Callers use it to detect changes made since they last read the run.
    """

    run_id: str
    version: int
    stage: str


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
        directory = _private_directory(directory)
        self._database = directory / "state.sqlite3"
        # Set owner-only permissions before SQLite opens the database.
        try:
            descriptor = os.open(
                self._database, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
            )
        except FileExistsError:
            pass  # The existing file is checked before SQLite opens it.
        else:
            os.close(descriptor)
        metadata = self._database.lstat()
        # Reject symlinks and hard-linked databases before opening the store.
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise PermissionError(f"Invalid state database: {self._database}")
        _require_private(self._database, metadata)
        self._initialize()
        self.artifacts = ArtifactStore(directory / "artifacts")

    def get_state(self, run_id: str) -> RunState | None:
        """Read the latest committed state, if the run exists."""
        with self._connect() as database:
            row = database.execute(
                "SELECT run_id, version, stage FROM run_state "
                "WHERE run_id = ?",
                (run_id,),
            ).fetchone()
        return RunState(**row) if row is not None else None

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
                "SELECT version FROM run_state WHERE run_id = ?", (run_id,)
            ).fetchone()
            version = current["version"] if current is not None else 0
            if version != expected_version:
                raise StateConflictError(
                    f"Run {run_id} is at version {version}, "
                    f"expected {expected_version}"
                )
            # A committed event must reference published, verified bytes.
            for digest in digests:
                self.artifacts.verify(digest)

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
                database.execute(
                    "INSERT INTO run_state (version, stage, run_id) "
                    "VALUES (?, ?, ?)",
                    (event.version, event.stage, event.run_id),
                )
            else:
                database.execute(
                    "UPDATE run_state SET version = ?, stage = ? "
                    "WHERE run_id = ?",
                    (event.version, event.stage, event.run_id),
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
        return event

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open an existing database with explicit transaction control."""
        uri = f"{self._database.as_uri()}?mode=rw"
        connection = sqlite3.connect(uri, uri=True, isolation_level=None)
        with closing(connection) as database:
            database.row_factory = sqlite3.Row
            # Apply durability and foreign-key settings to every connection.
            database.execute("PRAGMA synchronous = EXTRA")
            database.execute("PRAGMA foreign_keys = ON")
            yield database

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
            if version != _SCHEMA_VERSION:
                raise RuntimeError(
                    f"Unsupported state schema version {version}"
                )

    def _create_schema(self, database: sqlite3.Connection) -> None:
        """Create version one inside the caller's transaction."""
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
                stage TEXT NOT NULL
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
        # Store the version in the same transaction as the schema creation.
        database.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
