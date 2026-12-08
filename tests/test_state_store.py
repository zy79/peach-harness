"""Tests for atomic workflow state and private artifact publication."""

import hashlib
import os
import shutil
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
from unittest.mock import patch

from peach.artifacts import ArtifactIntegrityError
from peach.state import (
    DuplicateCommandError,
    RunState,
    RunLifecycleConflictError,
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
        self.assertEqual(reopened.get_state("run-1"), RunState("run-1", 2, "review"))
        history = reopened.audit_events("run-1")
        self.assertEqual([entry.version for entry in history], [1, 2])
        self.assertEqual(history[-1], event)
        self.assertEqual(event.attempt_id, "attempt-1")
        self.assertEqual(event.evidence, (digest,))
        self.assertEqual(datetime.fromisoformat(event.timestamp).tzinfo, UTC)
        self.assertEqual(reopened.artifacts.read(digest), content)

    def test_noncanonical_persisted_stage_blocks_reads_and_transitions(self) -> None:
        """A damaged state mirror is rejected without stage normalization."""

        self._start_run()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE run_state SET stage = ' READY ' WHERE run_id = 'run-1'"
            )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "canonical lowercase strings"
        ):
            self.store.get_state("run-1")
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "canonical lowercase strings"
        ):
            self.store.transition(
                "run-1",
                expected_version=1,
                stage="review",
                command_id="reject-malformed-current-stage",
                actor="runner",
                event_type="advanced",
            )
        self.assertEqual(len(self.store.audit_events("run-1")), 1)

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
                with self.assertRaisesRegex(sqlite3.IntegrityError, "injected"):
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
        self.assertEqual(self.store.get_state("run-1"), RunState("run-1", 2, "review"))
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
        self.assertEqual(self.store.get_state("run-1"), RunState("run-1", 1, "ready"))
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
        self.assertEqual(self.store.get_state("run-1"), RunState("run-1", 2, "review"))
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

    def test_transition_rejects_noncanonical_stage(self) -> None:
        """State persistence retains only trimmed lowercase stage names."""

        self._start_run()
        for stage in ("PAUSED", " review"):
            with self.subTest(stage=stage):
                with self.assertRaisesRegex(
                    RunLifecycleConflictError, "canonical lowercase"
                ):
                    self.store.transition(
                        "run-1",
                        expected_version=1,
                        stage=stage,
                        command_id=f"noncanonical-{stage!r}",
                        actor="runner",
                        event_type="advanced",
                    )
        self.assertEqual(self.store.get_state("run-1").version, 1)
        self.assertEqual(len(self.store.audit_events("run-1")), 1)

    def test_reopen_rejects_unknown_schema_version(self) -> None:
        self._start_run()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute("PRAGMA user_version = 3")
        with self.assertRaisesRegex(RuntimeError, "Unsupported state schema"):
            StateStore(self.directory)
        with closing(sqlite3.connect(self.database)) as database:
            version = database.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, 3)

    def test_live_store_rejects_database_symlink_substitution(self) -> None:
        self._start_run()
        other = self.directory.parent / "other.sqlite3"
        with closing(sqlite3.connect(other)) as database:
            database.execute("CREATE TABLE replacement (value TEXT)")
        self.database.rename(self.directory / "original.sqlite3")
        self.database.symlink_to(other)
        with self.assertRaises(OSError):
            self.store.get_state("run-1")

    def test_database_symlink_swap_during_sqlite_open_is_rejected(self) -> None:
        self._start_run()
        external = self.directory.parent / "external.sqlite3"
        with closing(sqlite3.connect(external)) as database:
            database.execute("CREATE TABLE unrelated (value TEXT)")
        original_connect = sqlite3.connect
        original_path = self.directory / "original.sqlite3"

        def substitute_during_open(*args, **kwargs):
            self.database.rename(original_path)
            self.database.symlink_to(external)
            try:
                return original_connect(*args, **kwargs)
            finally:
                self.database.unlink()
                original_path.rename(self.database)

        with patch("peach.state.sqlite3.connect", side_effect=substitute_during_open):
            with self.assertRaises((OSError, sqlite3.Error)):
                self.store.get_state("run-1")
        self.assertEqual(self.store.get_state("run-1").stage, "ready")

    def test_database_regular_file_swap_during_open_is_rejected(self) -> None:
        self._start_run()
        external = self.directory.parent / "external.sqlite3"
        shutil.copyfile(self.database, external)
        external.chmod(0o600)
        with closing(sqlite3.connect(external)) as database, database:
            database.execute("UPDATE run_state SET stage='substituted'")
        original_connect = sqlite3.connect
        original_path = self.directory / "original.sqlite3"

        def substitute_during_open(*args, **kwargs):
            self.database.rename(original_path)
            external.rename(self.database)
            try:
                return original_connect(*args, **kwargs)
            finally:
                self.database.rename(external)
                original_path.rename(self.database)

        with patch("peach.state.sqlite3.connect", side_effect=substitute_during_open):
            with self.assertRaises(sqlite3.OperationalError):
                self.store.get_state("run-1")
        self.assertEqual(self.store.get_state("run-1").stage, "ready")

    def test_vfs_qualification_rejects_mismatched_inode_acceptance(self) -> None:
        script = dedent("""
            import sqlite3
            from peach import state

            original = sqlite3.connect
            first_fd = None

            def accept_wrong_inode(database_uri, *args, **kwargs):
                global first_fd
                prefix, supplied_fd = database_uri.rsplit("&peach_fd=", 1)
                if first_fd is None:
                    first_fd = supplied_fd
                return original(prefix + "&peach_fd=" + first_fd, *args, **kwargs)

            sqlite3.connect = accept_wrong_inode
            try:
                state._register_anchored_vfs()
            except RuntimeError as error:
                if "mismatched inode" in str(error):
                    raise SystemExit(0)
            raise SystemExit(1)
        """)
        child = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(child.returncode, 0, child.stderr)

    def test_anchored_vfs_rejects_actual_mismatched_descriptor(self) -> None:
        other = self.directory / "other.sqlite3"
        other.write_bytes(b"")
        other.chmod(0o600)
        descriptor = os.open(other, os.O_RDONLY | os.O_NOFOLLOW)
        self.addCleanup(os.close, descriptor)
        uri = (
            f"file:/proc/self/fd/{self.store._directory_fd}/state.sqlite3"
            f"?mode=rw&vfs=peach-anchored-v1&peach_fd={descriptor}"
        )
        with self.assertRaises(sqlite3.OperationalError):
            sqlite3.connect(uri, uri=True)

    def test_database_and_journal_remain_anchored_after_directory_swap(self) -> None:
        self._start_run()
        moved = self.directory.parent / "moved-control"
        external = self.directory.parent / "external-control"
        external.mkdir(mode=0o700)
        self.directory.rename(moved)
        self.directory.symlink_to(external, target_is_directory=True)
        with self.store._connect() as database:
            database.execute("BEGIN IMMEDIATE")
            database.execute("UPDATE run_state SET stage='review' WHERE run_id='run-1'")
            self.assertTrue((moved / "state.sqlite3-journal").exists())
            self.assertFalse((external / "state.sqlite3-journal").exists())
            database.commit()
        self.assertEqual(self.store.get_state("run-1").stage, "review")
        self.assertEqual(list(external.iterdir()), [])

    def test_initialization_anchors_artifacts_to_opened_control_root(self) -> None:
        control = self.directory.parent / "new-control"
        moved = self.directory.parent / "moved-new-control"
        original_initialize = StateStore._initialize

        def replace_after_initialize(store):
            original_initialize(store)
            control.rename(moved)
            control.mkdir(mode=0o700)

        with patch.object(StateStore, "_initialize", replace_after_initialize):
            store = StateStore(control)
        digest = store.artifacts.publish(b"anchored initialization")
        self.assertTrue((moved / "artifacts" / digest).exists())
        self.assertFalse((control / "artifacts").exists())

    def test_control_replacement_between_stat_and_open_is_rejected(self) -> None:
        control = self.directory.parent / "victim-control"
        control.mkdir(mode=0o700)
        moved = self.directory.parent / "victim-original"
        original_open = os.open
        swapped = False

        def replace_before_open(path, flags, *args, **kwargs):
            nonlocal swapped
            if path == control.name and kwargs.get("dir_fd") is not None:
                control.rename(moved)
                control.mkdir(mode=0o700)
                swapped = True
            return original_open(path, flags, *args, **kwargs)

        with patch("peach.artifacts.os.open", side_effect=replace_before_open):
            with self.assertRaises(PermissionError):
                StateStore(control)
        self.assertTrue(swapped)
        self.assertFalse((control / "state.sqlite3").exists())
        self.assertFalse((moved / "state.sqlite3").exists())

    def test_sqlite_journal_symlink_cannot_modify_external_file(self) -> None:
        self._start_run()
        external = self.directory.parent / "external-journal"
        external.write_bytes(b"external journal must remain unchanged")
        journal = self.directory / "state.sqlite3-journal"
        journal.symlink_to(external)
        try:
            self._change_stage()
        except sqlite3.Error:
            pass
        self.assertEqual(
            external.read_bytes(), b"external journal must remain unchanged"
        )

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

            fdopen = artifacts.os.fdopen

            def interrupted_file(descriptor, mode="r", *args, **kwargs):
                staged = fdopen(descriptor, mode, *args, **kwargs)
                if mode != "wb":
                    return staged
                write = staged.write

                def write_prefix_then_exit(data):
                    write(data[:4])
                    staged.flush()
                    os.fsync(staged.fileno())
                    os._exit(73)

                staged.write = write_prefix_then_exit
                return staged

            artifacts.os.fdopen = interrupted_file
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

            def link_then_exit(source, destination, *args, **kwargs):
                link(source, destination, *args, **kwargs)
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
        self.assertEqual(self.store.get_state("run-1"), RunState("run-1", 1, "ready"))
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
