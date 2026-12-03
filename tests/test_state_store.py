"""Tests for atomic workflow state and private artifact publication."""

import hashlib
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from textwrap import dedent

from peach.artifacts import ArtifactIntegrityError
from peach.state import (
    DuplicateCommandError,
    RunState,
    StateConflictError,
    StateStore,
)


class StateStoreTests(unittest.TestCase):
    """Exercise store behavior against disposable databases and directories."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "control"
        self.database = self.directory / "state.sqlite3"
        self.artifact_directory = self.directory / "artifacts"
        self.store = StateStore(self.directory)

    def _start_run(self) -> None:
        self.store.transition(
            "run-1",
            expected_version=0,
            stage="ready",
            command_id="start",
            actor="owner",
            event_type="run_started",
        )

    def _change_stage(
        self, *, expected_version: int = 1, evidence: tuple[str, ...] = ()
    ) -> None:
        self.store.transition(
            "run-1",
            expected_version=expected_version,
            stage="review",
            command_id="advance",
            actor="runner",
            event_type="advanced",
            evidence=evidence,
        )

    def _run_interrupted_child(self, script: str) -> None:
        child = subprocess.run(
            [sys.executable, "-c", dedent(script), str(self.directory)],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(child.returncode, 73, child.stderr)

    def test_transition_and_audit_survive_reopening(self) -> None:
        self._start_run()
        content = b"example evidence"
        digest = self.store.artifacts.publish(content)
        event = self.store.transition(
            "run-1",
            expected_version=1,
            stage="review",
            command_id="advance",
            actor="runner",
            event_type="advanced",
            attempt_id="attempt-1",
            evidence=(digest,),
        )

        reopened = StateStore(self.directory)
        self.assertEqual(
            reopened.get_state("run-1"), RunState("run-1", 2, "review")
        )
        history = reopened.audit_events("run-1")
        self.assertEqual([entry.version for entry in history], [1, 2])
        self.assertEqual(history[-1], event)
        self.assertEqual(event.attempt_id, "attempt-1")
        self.assertEqual(event.evidence, (digest,))
        self.assertEqual(datetime.fromisoformat(event.timestamp).tzinfo, UTC)
        self.assertEqual(reopened.artifacts.read(digest), content)

    def test_either_write_failure_rolls_back_and_allows_retry(self) -> None:
        self._start_run()
        previous = self.store.audit_events("run-1")
        for operation in ("UPDATE ON run_state", "INSERT ON audit_events"):
            with self.subTest(operation=operation):
                with (
                    closing(sqlite3.connect(self.database)) as database,
                    database,
                ):
                    database.execute(
                        f"""CREATE TRIGGER fail_write AFTER {operation}
                        BEGIN
                            SELECT RAISE(ABORT, 'injected write failure');
                        END"""
                    )
                with self.assertRaisesRegex(
                    sqlite3.IntegrityError, "injected"
                ):
                    self._change_stage()
                reopened = StateStore(self.directory)
                self.assertEqual(
                    reopened.get_state("run-1"), RunState("run-1", 1, "ready")
                )
                self.assertEqual(reopened.audit_events("run-1"), previous)
                with (
                    closing(sqlite3.connect(self.database)) as database,
                    database,
                ):
                    database.execute("DROP TRIGGER fail_write")

        self._change_stage()
        self.assertEqual(
            self.store.get_state("run-1"), RunState("run-1", 2, "review")
        )
        self.assertEqual(len(self.store.audit_events("run-1")), 2)

    def test_process_exit_between_sqlite_writes_rolls_back(self) -> None:
        self._start_run()
        previous = self.store.audit_events("run-1")
        self._run_interrupted_child("""
            import os
            import sqlite3
            import sys
            from pathlib import Path
            from peach.state import StateStore

            connect = sqlite3.connect

            def exit_at_audit_insert(statement):
                if statement.startswith("INSERT INTO audit_events"):
                    os._exit(73)

            def traced_connect(*args, **kwargs):
                database = connect(*args, **kwargs)
                database.set_trace_callback(exit_at_audit_insert)
                return database

            sqlite3.connect = traced_connect
            StateStore(Path(sys.argv[1])).transition(
                "run-1", expected_version=1, stage="review",
                command_id="advance",
                actor="runner", event_type="advanced",
            )
        """)

        self.store = StateStore(self.directory)
        self.assertEqual(
            self.store.get_state("run-1"), RunState("run-1", 1, "ready")
        )
        self.assertEqual(self.store.audit_events("run-1"), previous)
        self._change_stage()
        self.assertEqual(len(self.store.audit_events("run-1")), 2)

    def test_duplicate_command_rejected_across_runs_and_reopen(self) -> None:
        self._start_run()
        self._change_stage()
        previous = self.store.audit_events("run-1")
        self.store = StateStore(self.directory)
        with self.assertRaisesRegex(DuplicateCommandError, "advance"):
            self._change_stage()
        with self.assertRaisesRegex(DuplicateCommandError, "start"):
            self.store.transition(
                "run-2",
                expected_version=0,
                stage="ready",
                command_id="start",
                actor="owner",
                event_type="run_started",
            )
        self.assertEqual(
            self.store.get_state("run-1"), RunState("run-1", 2, "review")
        )
        self.assertEqual(self.store.audit_events("run-1"), previous)
        self.assertIsNone(self.store.get_state("run-2"))
        self.assertEqual(self.store.audit_events("run-2"), ())

    def test_stale_version_leaves_command_available_for_retry(self) -> None:
        self._start_run()
        with self.assertRaises(StateConflictError):
            self._change_stage(expected_version=0)
        self.assertEqual(len(self.store.audit_events("run-1")), 1)
        self._change_stage()
        self.assertEqual(len(self.store.audit_events("run-1")), 2)

    def test_reopen_rejects_unknown_schema_version(self) -> None:
        self._start_run()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute("PRAGMA user_version = 2")
        with self.assertRaisesRegex(RuntimeError, "Unsupported state schema"):
            StateStore(self.directory)
        with closing(sqlite3.connect(self.database)) as database:
            version = database.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, 2)

    def test_interrupted_staging_is_unpublished_and_retryable(self) -> None:
        self._start_run()
        content = b"example evidence"
        digest = hashlib.sha256(content).hexdigest()
        self._run_interrupted_child("""
            import os
            import sys
            from pathlib import Path
            from peach import artifacts
            from peach.state import StateStore

            temporary_file = artifacts.tempfile.NamedTemporaryFile

            def interrupted_file(*args, **kwargs):
                staged = temporary_file(*args, **kwargs)
                write = staged.write

                def write_prefix_then_exit(data):
                    write(data[:4])
                    staged.flush()
                    os.fsync(staged.fileno())
                    os._exit(73)

                staged.write = write_prefix_then_exit
                return staged

            artifacts.tempfile.NamedTemporaryFile = interrupted_file
            store = StateStore(Path(sys.argv[1]))
            store.artifacts.publish(b"example evidence")
        """)

        self.store = StateStore(self.directory)
        (staged,) = self.artifact_directory.iterdir()
        self.assertTrue(staged.name.startswith(f".writing-{digest}-"))
        self.assertEqual(stat.S_IMODE(staged.stat().st_mode), 0o600)
        self.assertEqual(staged.read_bytes(), content[:4])
        with self.assertRaises(FileNotFoundError):
            self.store.artifacts.read(digest)
        with self.assertRaises(ValueError):
            self.store.artifacts.read(staged.name)
        with self.assertRaises(FileNotFoundError):
            self._change_stage(evidence=(digest,))
        self.assertEqual(len(self.store.audit_events("run-1")), 1)

        self.assertEqual(self.store.artifacts.publish(content), digest)
        self.assertEqual(self.store.artifacts.publish(content), digest)
        self._change_stage(evidence=(digest,))
        self.assertEqual(self.store.artifacts.read(digest), content)
        self.assertEqual(
            set(self.artifact_directory.iterdir()),
            {staged, self.artifact_directory / digest},
        )
        self.assertEqual(staged.read_bytes(), content[:4])

    def test_retry_after_link_reuses_verified_file(self) -> None:
        content = b"example evidence"
        digest = hashlib.sha256(content).hexdigest()
        self._run_interrupted_child("""
            import os
            import sys
            from pathlib import Path
            from peach.state import StateStore

            link = os.link

            def link_then_exit(source, destination):
                link(source, destination)
                os._exit(73)

            os.link = link_then_exit
            store = StateStore(Path(sys.argv[1]))
            store.artifacts.publish(b"example evidence")
        """)

        reopened = StateStore(self.directory)
        published = self.artifact_directory / digest
        inode = published.stat().st_ino
        self.assertEqual(reopened.artifacts.publish(content), digest)
        self.assertEqual(reopened.artifacts.read(digest), content)
        self.assertEqual(published.stat().st_ino, inode)

    def test_tampered_artifact_blocks_read_reuse_and_transition(self) -> None:
        self._start_run()
        content = b"example evidence"
        digest = self.store.artifacts.publish(content)
        (self.artifact_directory / digest).write_bytes(b"different bytes")

        with self.assertRaises(ArtifactIntegrityError):
            self.store.artifacts.read(digest)
        with self.assertRaises(ArtifactIntegrityError):
            self.store.artifacts.publish(content)
        with self.assertRaises(ArtifactIntegrityError):
            self._change_stage(evidence=(digest,))
        self.assertEqual(
            self.store.get_state("run-1"), RunState("run-1", 1, "ready")
        )
        self.assertEqual(len(self.store.audit_events("run-1")), 1)

    def test_storage_and_published_files_are_private(self) -> None:
        content = b"example evidence"
        digest = self.store.artifacts.publish(content)
        published = self.artifact_directory / digest
        for path, mode in (
            (self.directory, 0o700),
            (self.artifact_directory, 0o700),
            (self.database, 0o600),
            (published, 0o600),
        ):
            with self.subTest(path=path):
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)

        published.chmod(0o644)
        with self.assertRaises(PermissionError):
            self.store.artifacts.read(digest)
        self.artifact_directory.chmod(0o755)
        with self.assertRaises(PermissionError):
            StateStore(self.directory)

    def test_digest_reads_reject_traversal_and_symlinks(self) -> None:
        digest = hashlib.sha256(b"example evidence").hexdigest()
        (self.artifact_directory / digest).symlink_to(self.database)
        with self.assertRaises(OSError):
            self.store.artifacts.read(digest)
        with self.assertRaises(ValueError):
            self.store.artifacts.read("../state.sqlite3")
