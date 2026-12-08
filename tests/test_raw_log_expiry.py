"""Tests for raw-log lifecycle, expiry and replay-safe cleanup."""

import json
import hashlib
import os
import sqlite3
import shutil
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from peach import artifacts as artifacts_module
from peach import decisions as decisions_module
from peach.artifacts import (
    ArtifactIntegrityError,
    ArtifactStore,
    InvalidRunEndTimeError,
    RawEvidenceMismatchError,
    RawLogCleanupError,
    RawLogExpiredError,
    RawLogRegistryError,
    RawLogUnavailableError,
)
from peach.state import (
    DuplicateCommandError,
    RunLifecycleConflictError,
    RunState,
    StateConflictError,
    StateStore,
)


class RawLogExpiryTests(unittest.TestCase):
    """Exercise active, ended and resumable raw-log lifecycle contracts."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "control"
        self.database = self.directory / "state.sqlite3"
        self.artifact_directory = self.directory / "artifacts"
        self.store = StateStore(self.directory)

    def _start_run(self, run_id: str = "run-1") -> None:
        self.store.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor="runner",
            event_type="run_started",
        )

    def _publish_raw(
        self,
        data: bytes = b"private raw log",
        *,
        run_id: str = "run-1",
        attempt_id: str = "attempt-1",
        published_at: datetime | None = None,
    ) -> str:
        if published_at is None:
            published_at = datetime.now(UTC) - timedelta(days=32)
        with patch.object(artifacts_module, "utc_now", return_value=published_at):
            return self.store.publish_raw(
                data,
                run_id,
                attempt_id=attempt_id,
                role="coder",
                stream="stdout",
            )

    def test_direct_transition_retry_repairs_failed_lifecycle_mirror(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        self.store.artifacts.set_run_lifecycle(
            "run-1", ended=False, resumable=True, stage="ready"
        )
        kwargs = dict(
            run_id="run-1",
            expected_version=1,
            stage="paused",
            command_id="direct-pause",
            actor="owner",
            event_type="paused",
        )
        with patch.object(
            self.store.artifacts,
            "_write_registry",
            side_effect=OSError("mirror write failed"),
        ):
            with self.assertRaisesRegex(OSError, "mirror write failed"):
                self.store.transition(**kwargs)
        with self.assertRaises(DuplicateCommandError):
            self.store.transition(**kwargs)
        self.assertEqual(self.store.get_state("run-1").stage, "paused")
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())

    def test_duplicate_reader_closes_descriptor_when_fdopen_fails(self) -> None:
        descriptor = os.open(self.database, os.O_RDONLY)
        self.addCleanup(os.close, descriptor)
        original_dup = os.dup
        opened: list[int] = []

        def tracked_dup(source: int) -> int:
            duplicate = original_dup(source)
            opened.append(duplicate)
            return duplicate

        with patch.object(artifacts_module.os, "dup", side_effect=tracked_dup):
            with patch.object(artifacts_module.os, "fdopen", side_effect=OSError):
                with self.assertRaises(OSError):
                    with artifacts_module._duplicate_reader(descriptor):
                        self.fail("fdopen should fail")
        self.assertEqual(len(opened), 1)
        with self.assertRaises(OSError):
            os.fstat(opened[0])

    def test_copy_fdopen_failure_closes_staging_and_existing_descriptors(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "fdopen-copy.raw"
        original = os.fdopen
        failed: list[int] = []

        def fail_selected(descriptor, mode="r", *args, **kwargs):
            target = os.readlink(f"/proc/self/fd/{descriptor}")
            if (mode == "wb" and ".raw-copy-" in target) or (
                mode == "rb" and target == str(destination)
            ):
                failed.append(descriptor)
                raise OSError("injected fdopen failure")
            return original(descriptor, mode, *args, **kwargs)

        with patch.object(artifacts_module.os, "fdopen", side_effect=fail_selected):
            with self.assertRaises(RawLogCleanupError):
                self.store.copy_raw(digest, destination, run_id="run-1")
        with self.assertRaises(OSError):
            os.fstat(failed.pop())
        self.store.copy_raw(digest, destination, run_id="run-1")
        with patch.object(artifacts_module.os, "fdopen", side_effect=fail_selected):
            with self.assertRaises(RawLogCleanupError):
                self.store.copy_raw(digest, destination, run_id="run-1")
        with self.assertRaises(OSError):
            os.fstat(failed.pop())

    def test_cleanup_removes_expired_pending_raw_staging(self) -> None:
        self._start_run()
        data = b"interrupted pending raw"
        digest = hashlib.sha256(data).hexdigest()
        with patch.object(
            artifacts_module,
            "utc_now",
            return_value=datetime.now(UTC) - timedelta(days=32),
        ):
            with patch.object(
                self.store.artifacts,
                "_publish_digest_bytes",
                side_effect=OSError("interrupted"),
            ):
                with self.assertRaises(OSError):
                    self.store.publish_raw(data, "run-1")
        staging = self.artifact_directory / f".writing-{digest}-interrupted"
        staging.write_bytes(data[:5])
        staging.chmod(0o600)
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertFalse(staging.exists())
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
        with closing(sqlite3.connect(self.database)) as database:
            count = database.execute(
                "SELECT COUNT(*) FROM raw_artifacts WHERE digest = ?", (digest,)
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_cleanup_replays_expired_pending_raw_with_sqlite_record(self) -> None:
        self._start_run()
        data = b"pending after sqlite registration"
        digest = hashlib.sha256(data).hexdigest()
        original = self.store.artifacts._write_registry
        writes = 0

        def fail_final(registry):
            nonlocal writes
            writes += 1
            if writes == 2:
                raise OSError("injected final sidecar failure")
            original(registry)

        with patch.object(
            artifacts_module,
            "utc_now",
            return_value=datetime.now(UTC) - timedelta(days=32),
        ):
            with patch.object(self.store.artifacts, "_write_registry", fail_final):
                with self.assertRaises(OSError):
                    self.store.publish_raw(data, "run-1")
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
        self.assertFalse((self.artifact_directory / digest).exists())
        with closing(sqlite3.connect(self.database)) as database:
            row = database.execute(
                "SELECT expired, removed_at FROM raw_artifacts WHERE digest=?",
                (digest,),
            ).fetchone()
        self.assertEqual(row[0], 1)
        self.assertIsNotNone(row[1])

    def test_publication_after_run_end_blocks_reads_and_cleanup(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=1))
        published = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET published_at=? WHERE digest=?",
                (published, digest),
            )
        path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(path.read_text())
        registry["records"][digest]["published_at"] = published
        path.write_text(json.dumps(registry))
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_expired_cleanup_removes_incomplete_raw_staging_bytes(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        staging = self.artifact_directory / f".writing-{digest}-interrupted"
        staging.write_bytes(b"partial private raw")
        staging.chmod(0o600)
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertFalse(staging.exists())
        self.assertFalse((self.artifact_directory / digest).exists())

    def test_expired_cleanup_removes_attributed_copy_staging_bytes(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        registry_path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text())
        copy_id = next(iter(registry["copies"]))
        staging = copy_path.parent / f".raw-copy-{copy_id}-interrupted"
        staging.write_bytes(b"partial copy")
        staging.chmod(0o600)
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertFalse(staging.exists())
        self.assertFalse(copy_path.exists())

    def test_completed_cleanup_replays_leftover_staging_without_new_audit(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        registry_path = self.artifact_directory / ".raw-log-registry.json"
        copy_id = next(iter(json.loads(registry_path.read_text())["copies"]))
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        events = self.store.audit_events("run-1")
        raw_stage = self.artifact_directory / f".writing-{digest}-old"
        copy_stage = copy_path.parent / f".raw-copy-{copy_id}-old"
        for path in (raw_stage, copy_stage):
            path.write_bytes(b"old private staging")
            path.chmod(0o600)
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
        self.assertFalse(raw_stage.exists())
        self.assertFalse(copy_stage.exists())
        self.assertEqual(self.store.audit_events("run-1"), events)

    def test_completed_cleanup_tolerates_removed_copy_parent(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        copy_path.parent.rmdir()
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())

    def test_cleanup_reconciles_copy_marked_removed_but_still_present(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        copy_path.write_bytes(b"private raw log")
        copy_path.chmod(0o600)
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
        self.assertFalse(copy_path.exists())

    def test_expired_cleanup_removes_unambiguous_legacy_copy_staging(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        staging = copy_path.parent / (".raw-copy-" + "a" * 32)
        staging.write_bytes(b"legacy partial copy")
        staging.chmod(0o600)
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertFalse(staging.exists())
        self.assertFalse(copy_path.exists())
        self.assertFalse((self.artifact_directory / digest).exists())

    def test_legacy_copy_staging_blocks_cleanup_if_parent_has_active_copy(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        self._start_run("run-2")
        active_digest = self._publish_raw(b"active", run_id="run-2")
        active_copy = self.store.copy_raw(active_digest, run_id="run-2")
        staging = copy_path.parent / (".raw-copy-" + "a" * 32)
        staging.write_bytes(b"ambiguous partial copy")
        staging.chmod(0o600)
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        with self.assertRaises(RawLogCleanupError):
            self.store.cleanup_expired_raw_logs()
        self.assertTrue(staging.exists())
        self.assertTrue(active_copy.exists())
        self.assertTrue(copy_path.exists())

    def test_pending_standalone_publication_requires_valid_metadata(self) -> None:
        standalone = ArtifactStore(self.directory / "pending-standalone")
        standalone.set_run_lifecycle(
            "run-1", stage="active", ended=False, resumable=True
        )
        data = b"pending standalone bytes"
        digest = hashlib.sha256(data).hexdigest()
        registry_path = self.directory / "pending-standalone" / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text())
        pending = {
            "digest": digest,
            "run_id": "run-1",
            "attempt_id": None,
            "role": None,
            "stream": None,
            "expired": False,
            "removed_at": None,
            "publication_pending": True,
        }
        for published in (None, (datetime.now(UTC) + timedelta(days=1)).isoformat()):
            with self.subTest(published=published):
                if published is not None:
                    pending["published_at"] = published
                registry["records"][digest] = pending
                registry_path.write_text(json.dumps(registry))
                with self.assertRaises(RawEvidenceMismatchError):
                    standalone.publish_raw(data, "run-1")
                self.assertFalse((registry_path.parent / digest).exists())

    def test_sidecar_ahead_cleanup_is_rejected(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        timestamp = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET expired=1 WHERE digest=?", (digest,)
            )
            database.execute(
                "UPDATE raw_copies SET status='pending_cleanup' WHERE digest=?",
                (digest,),
            )
            database.execute(
                "INSERT INTO raw_cleanup (digest,run_id,status,timestamp) VALUES (?,?,'pending',?)",
                (digest, "run-1", timestamp),
            )
        registry_path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text())
        registry["records"][digest].update(
            expired=True, expired_at=timestamp, removed_at=timestamp
        )
        registry_path.write_text(json.dumps(registry))
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_stale_sidecar_cleanup_timestamp_is_not_repaired(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        newer = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
        older = (datetime.now(UTC) - timedelta(minutes=2)).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET expired=1 WHERE digest=?", (digest,)
            )
            database.execute(
                "UPDATE raw_copies SET status='pending_cleanup' WHERE digest=?",
                (digest,),
            )
            database.execute(
                "INSERT INTO raw_cleanup (digest,run_id,status,timestamp) "
                "VALUES (?,?,'pending',?)",
                (digest, "run-1", newer),
            )
        path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(path.read_text())
        registry["records"][digest].update(expired=True, expired_at=older)
        path.write_text(json.dumps(registry))
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()
        self.assertEqual(
            json.loads(path.read_text())["records"][digest]["expired_at"], older
        )
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_cleanup_rejects_timestamp_before_retention_boundary(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        ended = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=ended)
        premature = (ended + timedelta(days=29)).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET expired=1 WHERE digest=?", (digest,)
            )
            database.execute(
                "UPDATE raw_copies SET status='pending_cleanup' WHERE digest=?",
                (digest,),
            )
            database.execute(
                "INSERT INTO raw_cleanup (digest,run_id,status,timestamp) "
                "VALUES (?,?,'pending',?)",
                (digest, "run-1", premature),
            )
        path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(path.read_text())
        registry["records"][digest].update(expired=True, expired_at=premature)
        path.write_text(json.dumps(registry))
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_copy_sidecar_cleanup_fields_must_match_sqlite(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        self.store.copy_raw(digest, run_id="run-1")
        self.store.end_run("run-1", ended_at=datetime.now(UTC) - timedelta(days=31))
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(path.read_text())
        copy_record = next(iter(registry["copies"].values()))
        copy_record["cleanup_status"] = "pending"
        copy_record["cleanup_timestamp"] = copy_record["removed_at"]
        path.write_text(json.dumps(registry))
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()

    def test_sidecar_ahead_copy_publication_is_rejected(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(digest, run_id="run-1")
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_copies SET status='pending' WHERE digest=?",
                (digest,),
            )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.copy_raw(digest, run_id="run-1")
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_active_run_raw_reads_copies_and_reopen_preserve_data(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        event = self.store.transition(
            "run-1",
            expected_version=1,
            stage="review",
            command_id="raw-evidence",
            actor="runner",
            event_type="evidence_published",
            attempt_id="attempt-1",
            evidence=(digest,),
        )

        copy_path = self.artifact_directory / "active-copy.raw"
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        self.assertEqual(
            self.store.copy_raw(
                digest,
                copy_path,
                run_id="run-1",
                attempt_id="attempt-1",
            ),
            copy_path,
        )
        self.assertEqual(copy_path.read_bytes(), b"private raw log")
        self.assertEqual(
            self.store.copy_raw(
                digest,
                copy_path,
                run_id="run-1",
                attempt_id="attempt-1",
            ),
            copy_path,
        )

        reopened = StateStore(self.directory)
        self.assertEqual(
            reopened.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        self.assertEqual(reopened.audit_events("run-1")[-1], event)

    def test_resumable_run_data_survives_reopen(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        self.store.mark_run_resumable("run-1", stage="paused")

        reopened = StateStore(self.directory)
        self.assertTrue(reopened.get_state("run-1").resumable)
        self.assertEqual(
            reopened.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        self.assertTrue(copy_path.exists())
        self.assertEqual(copy_path.read_bytes(), b"private raw log")
        self.assertEqual(reopened.cleanup_expired_raw_logs(), ())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_ended_run_expires_at_30_days_and_cleanup_is_duplicate_safe(
        self,
    ) -> None:
        ended_at = datetime.now(UTC) - timedelta(days=30)
        cleanup_now = ended_at + timedelta(days=30)
        self._start_run()
        digest = self._publish_raw(published_at=ended_at - timedelta(days=1))
        event = self.store.transition(
            "run-1",
            expected_version=1,
            stage="review",
            command_id="audit-evidence",
            actor="runner",
            event_type="evidence_published",
            attempt_id="attempt-1",
            evidence=(digest,),
        )
        copy_path = self.artifact_directory / "expired-copy.raw"
        with patch.object(
            artifacts_module,
            "utc_now",
            return_value=ended_at - timedelta(hours=1),
        ):
            self.store.copy_raw(
                digest,
                copy_path,
                run_id="run-1",
                attempt_id="attempt-1",
            )
        self.store.end_run("run-1", ended_at=ended_at)
        state = self.store.get_state("run-1")
        self.assertIsInstance(state, RunState)
        self.assertTrue(state.ended)
        self.assertFalse(state.resumable)
        self.assertEqual(state.end_time, ended_at.isoformat())

        for _ in range(2):
            with self.assertRaises(RawLogExpiredError):
                self.store.read_raw(digest, "run-1", "attempt-1")
            with self.assertRaises(RawLogExpiredError):
                self.store.copy_raw(
                    digest,
                    copy_path,
                    run_id="run-1",
                    attempt_id="attempt-1",
                )

        removed = self.store.cleanup_expired_raw_logs(cleanup_now)
        self.assertEqual(removed, (digest,))
        self.assertFalse((self.artifact_directory / digest).exists())
        self.assertFalse(copy_path.exists())
        self.assertEqual(self.store.cleanup_expired_raw_logs(cleanup_now), ())

        reopened = StateStore(self.directory)
        history = reopened.audit_events("run-1")
        self.assertIn(event, history)
        self.assertEqual(history[-1].evidence, ())
        self.assertEqual(reopened.get_state("run-1").stage, "completed")
        with self.assertRaises(RawLogExpiredError):
            reopened.read_raw(digest, "run-1", "attempt-1")

    def test_logs_remain_available_before_30_day_boundary(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        ended_at = datetime.now(UTC) - timedelta(days=29)
        before_expiry = datetime.now(UTC) - timedelta(minutes=1)
        self.store.end_run("run-1", ended_at=ended_at)

        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        copy_path = self.artifact_directory / "before-expiry.raw"
        self.store.copy_raw(
            digest,
            copy_path,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        self.assertEqual(self.store.cleanup_expired_raw_logs(before_expiry), ())
        self.assertTrue((self.artifact_directory / digest).exists())
        self.assertTrue(copy_path.exists())

    def test_expiry_boundary_is_exact_for_reads_copies_and_cleanup(
        self,
    ) -> None:
        self._start_run()
        published_at = datetime.now(UTC) - timedelta(days=31)
        with patch.object(
            artifacts_module,
            "utc_now",
            return_value=published_at,
        ):
            digest = self._publish_raw()
        ended_at = published_at + timedelta(seconds=1)
        boundary = ended_at + timedelta(days=30)
        just_before = boundary - timedelta(microseconds=1)
        self.store.end_run("run-1", ended_at=ended_at)

        with patch.object(artifacts_module, "utc_now", return_value=just_before):
            self.assertEqual(
                self.store.read_raw(digest, "run-1", "attempt-1"),
                b"private raw log",
            )
            copy_path = self.store.copy_raw(
                digest,
                run_id="run-1",
                attempt_id="attempt-1",
            )
            self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
            self.assertTrue((self.artifact_directory / digest).exists())
            self.assertTrue(copy_path.exists())

        with patch.object(artifacts_module, "utc_now", return_value=boundary):
            with self.assertRaises(RawLogExpiredError):
                self.store.read_raw(digest, "run-1", "attempt-1")
            with self.assertRaises(RawLogExpiredError):
                self.store.copy_raw(
                    digest,
                    copy_path,
                    run_id="run-1",
                    attempt_id="attempt-1",
                )
            self.assertEqual(
                self.store.cleanup_expired_raw_logs(),
                (digest,),
            )
        self.assertFalse((self.artifact_directory / digest).exists())
        self.assertFalse(copy_path.exists())

    def test_ended_run_rejects_new_raw_publication_and_registration(
        self,
    ) -> None:
        self._start_run()
        self.store.end_run(
            "run-1",
            ended_at=datetime.now(UTC) - timedelta(days=1),
        )

        data = b"raw bytes after end"
        digest = hashlib.sha256(data).hexdigest()
        with self.assertRaises(RunLifecycleConflictError):
            self.store.publish_raw(data, "run-1", attempt_id="attempt-1")
        self.assertFalse((self.artifact_directory / digest).exists())

        self.store.artifacts.publish(data)
        with self.assertRaises(RunLifecycleConflictError):
            self.store.register_raw_artifact(
                digest,
                "run-1",
                attempt_id="attempt-1",
            )
        with closing(sqlite3.connect(self.database)) as database:
            row = database.execute(
                "SELECT 1 FROM raw_artifacts WHERE digest = ?",
                (digest,),
            ).fetchone()
        self.assertIsNone(row)

    def test_raw_registration_write_failure_is_retryable(self) -> None:
        self._start_run()
        original_write = self.store.artifacts._write_registry
        write_calls = 0

        def fail_final_registry_write(
            registry: dict[str, object],
        ) -> None:
            nonlocal write_calls
            write_calls += 1
            if write_calls == 2:
                raise OSError("injected sidecar completion failure")
            original_write(registry)

        self.store.artifacts._write_registry = fail_final_registry_write
        data = b"retry raw registration"
        digest = hashlib.sha256(data).hexdigest()
        with self.assertRaisesRegex(OSError, "injected"):
            self.store.publish_raw(
                data,
                "run-1",
                attempt_id="attempt-retry",
                role="coder",
                stream="stdout",
            )
        self.store.artifacts._write_registry = original_write

        self.assertTrue((self.artifact_directory / digest).exists())
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-1", "attempt-retry")
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()

        self.assertEqual(
            self.store.publish_raw(
                data,
                "run-1",
                attempt_id=None,
            ),
            digest,
        )
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-retry"),
            data,
        )
        with closing(sqlite3.connect(self.database)) as database:
            row = database.execute(
                "SELECT attempt_id, role, stream FROM raw_artifacts WHERE digest = ?",
                (digest,),
            ).fetchone()
        self.assertEqual(tuple(row), ("attempt-retry", "coder", "stdout"))

    def test_interrupted_raw_byte_publication_replays_pending_intent(
        self,
    ) -> None:
        self._start_run()
        original_publish = self.store.artifacts._publish_digest_bytes

        def fail_byte_publication(data: bytes, digest: str) -> str:
            raise OSError("injected raw byte publication failure")

        self.store.artifacts._publish_digest_bytes = fail_byte_publication
        data = b"retry raw bytes"
        digest = hashlib.sha256(data).hexdigest()
        with self.assertRaisesRegex(OSError, "injected"):
            self.store.publish_raw(data, "run-1", attempt_id="attempt-retry")
        self.store.artifacts._publish_digest_bytes = original_publish

        self.assertFalse((self.artifact_directory / digest).exists())
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-1", "attempt-retry")
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()

        self.assertEqual(
            self.store.publish_raw(data, "run-1", attempt_id="attempt-retry"),
            digest,
        )
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-retry"),
            data,
        )

    def test_interrupted_hard_link_publication_replays_and_expires(self) -> None:
        self._start_run()
        data = b"hard-link interrupted raw bytes"
        digest = hashlib.sha256(data).hexdigest()
        original_sync = self.store.artifacts._sync_root_directory

        def interrupt_after_link() -> None:
            published = self.artifact_directory / digest
            staged_links = tuple(self.artifact_directory.glob(f".writing-{digest}-*"))
            if published.exists() and staged_links:
                raise OSError("injected interruption after os.link")
            original_sync()

        with patch.object(
            artifacts_module,
            "utc_now",
            return_value=datetime.now(UTC) - timedelta(days=32),
        ):
            with patch.object(
                self.store.artifacts,
                "_sync_root_directory",
                side_effect=interrupt_after_link,
            ):
                with self.assertRaisesRegex(OSError, "after os.link"):
                    self.store.publish_raw(
                        data,
                        "run-1",
                        attempt_id="attempt-hard-link",
                    )

        published = self.artifact_directory / digest
        self.assertTrue(published.exists())
        self.assertEqual(published.stat().st_nlink, 2)
        self.assertEqual(
            self.store.publish_raw(
                data,
                "run-1",
                attempt_id="attempt-hard-link",
            ),
            digest,
        )
        self.assertEqual(published.stat().st_nlink, 1)

        self.store.end_run(
            "run-1",
            ended_at=datetime.now(UTC) - timedelta(days=31),
        )
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertFalse(published.exists())

    def test_external_hard_link_blocks_raw_read_and_cleanup(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        published = self.artifact_directory / digest
        external_link = self.directory / "external-hard-link.raw"
        external_link.parent.mkdir(mode=0o700, exist_ok=True)
        external_link.hardlink_to(published)

        with self.assertRaises(ArtifactIntegrityError):
            self.store.read_raw(digest, "run-1", "attempt-1")

        self.store.end_run(
            "run-1",
            ended_at=datetime.now(UTC) - timedelta(days=31),
        )
        with self.assertRaises(RawLogCleanupError):
            self.store.cleanup_expired_raw_logs()
        self.assertTrue(published.exists())

        external_link.unlink()
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertFalse(published.exists())

    def test_raw_replay_rejects_publication_metadata_drift(self) -> None:
        self._start_run()
        data = b"raw metadata replay"
        digest = hashlib.sha256(data).hexdigest()
        original_write = self.store.artifacts._write_registry
        write_calls = 0

        def fail_after_sqlite_registration(
            registry: dict[str, object],
        ) -> None:
            nonlocal write_calls
            write_calls += 1
            if write_calls == 2:
                raise OSError("injected final raw sidecar failure")
            original_write(registry)

        self.store.artifacts._write_registry = fail_after_sqlite_registration
        try:
            with self.assertRaisesRegex(OSError, "sidecar failure"):
                self.store.publish_raw(
                    data,
                    "run-1",
                    attempt_id="attempt-metadata",
                )
        finally:
            self.store.artifacts._write_registry = original_write

        registry_path = self.artifact_directory / ".raw-log-registry.json"
        original_registry = json.loads(registry_path.read_text(encoding="utf-8"))
        mutations = (
            {"published_at": "2026-12-01T00:00:00+00:00"},
            {"expired": True},
            {
                "expired": True,
                "removed_at": "2026-12-01T00:00:00+00:00",
            },
        )
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                registry = json.loads(json.dumps(original_registry))
                registry["records"][digest].update(mutation)
                registry_path.write_text(
                    json.dumps(
                        registry,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    encoding="utf-8",
                )
                with self.assertRaises(RawEvidenceMismatchError):
                    self.store.publish_raw(
                        data,
                        "run-1",
                        attempt_id="attempt-metadata",
                    )

        registry = json.loads(json.dumps(original_registry))
        del registry["records"][digest]["removed_at"]
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.publish_raw(
                data,
                "run-1",
                attempt_id="attempt-metadata",
            )

    def test_copy_retry_preserves_created_at_after_sidecar_interruption(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "retry-copy.raw"
        original_write = self.store.artifacts._write_registry
        write_calls = 0

        def fail_final_copy_sidecar(
            registry: dict[str, object],
        ) -> None:
            nonlocal write_calls
            write_calls += 1
            if write_calls == 2:
                raise OSError("injected final copy sidecar failure")
            original_write(registry)

        self.store.artifacts._write_registry = fail_final_copy_sidecar
        try:
            with self.assertRaisesRegex(OSError, "copy sidecar failure"):
                self.store.copy_raw(
                    digest,
                    destination,
                    run_id="run-1",
                    attempt_id="attempt-1",
                )
        finally:
            self.store.artifacts._write_registry = original_write

        with closing(sqlite3.connect(self.database)) as database:
            created_at_before = database.execute(
                "SELECT created_at FROM raw_copies WHERE digest = ?",
                (digest,),
            ).fetchone()[0]
        self.assertEqual(
            self.store.copy_raw(
                digest,
                destination,
                run_id="run-1",
                attempt_id="attempt-1",
            ),
            destination,
        )
        with closing(sqlite3.connect(self.database)) as database:
            created_at_after = database.execute(
                "SELECT created_at FROM raw_copies WHERE digest = ?",
                (digest,),
            ).fetchone()[0]
        registry = json.loads(
            (self.artifact_directory / ".raw-log-registry.json").read_text(
                encoding="utf-8"
            )
        )
        copy_record = next(iter(registry["copies"].values()))
        self.assertEqual(created_at_after, created_at_before)
        self.assertEqual(copy_record["created_at"], created_at_before)
        self.assertEqual(copy_record["status"], "complete")

    def test_register_raw_write_failure_is_retryable(self) -> None:
        self._start_run()
        digest = self.store.artifacts.publish(b"retry raw registration")
        original_write = self.store.artifacts._write_registry
        write_calls = 0

        def fail_final_registry_write(
            registry: dict[str, object],
        ) -> None:
            nonlocal write_calls
            write_calls += 1
            if write_calls == 2:
                raise OSError("injected sidecar completion failure")
            original_write(registry)

        self.store.artifacts._write_registry = fail_final_registry_write
        with self.assertRaisesRegex(OSError, "injected"):
            self.store.register_raw_artifact(
                digest,
                "run-1",
                attempt_id="attempt-register",
            )
        self.store.artifacts._write_registry = original_write

        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-1", "attempt-register")
        self.assertEqual(
            self.store.register_raw_artifact(
                digest,
                "run-1",
                attempt_id=None,
            ),
            digest,
        )
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-register"),
            b"retry raw registration",
        )

    def test_end_run_retry_repairs_failed_lifecycle_mirror(self) -> None:
        self._start_run()
        self.store.mark_run_resumable("run-1", stage="paused")
        digest = self._publish_raw()
        old_end = datetime.now(UTC) - timedelta(days=31)
        original_write = self.store.artifacts._write_registry
        write_calls = 0

        def fail_lifecycle_mirror_once(
            registry: dict[str, object],
        ) -> None:
            nonlocal write_calls
            write_calls += 1
            if write_calls == 1:
                raise OSError("injected lifecycle mirror failure")
            original_write(registry)

        self.store.artifacts._write_registry = fail_lifecycle_mirror_once
        with self.assertRaisesRegex(OSError, "injected"):
            self.store.end_run("run-1", ended_at=old_end)
        self.store.artifacts._write_registry = original_write

        event = self.store.end_run("run-1", ended_at=old_end)
        self.assertEqual(event.event_type, "run_ended")
        self.assertEqual(self.store.cleanup_expired_raw_logs(), (digest,))
        self.assertIn(event, self.store.audit_events("run-1"))
        self.assertFalse((self.artifact_directory / digest).exists())

    def test_resumable_retry_repairs_failed_lifecycle_mirror(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        original_write = self.store.artifacts._write_registry
        write_calls = 0

        def fail_lifecycle_mirror_once(
            registry: dict[str, object],
        ) -> None:
            nonlocal write_calls
            write_calls += 1
            if write_calls == 2:
                raise OSError("injected lifecycle mirror failure")
            original_write(registry)

        self.store.artifacts._write_registry = fail_lifecycle_mirror_once
        with self.assertRaisesRegex(OSError, "injected"):
            self.store.mark_run_resumable("run-1", stage="paused")
        self.store.artifacts._write_registry = original_write

        event = self.store.mark_run_resumable("run-1", stage="paused")
        self.assertEqual(event.event_type, "run_resumed")
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )

    def test_resumable_idempotency_requires_an_exact_retry(self) -> None:
        """Pause retries must match the version, actor, command, and evidence."""

        self._start_run()
        paused = self.store.mark_run_resumable(
            "run-1",
            expected_version=1,
            stage="paused",
            command_id="pause-exact-retry",
            actor="runner",
        )

        self.assertEqual(
            self.store.mark_run_resumable(
                "run-1",
                expected_version=1,
                stage="paused",
                command_id="pause-exact-retry",
                actor="runner",
            ),
            paused,
        )
        with self.assertRaises(StateConflictError):
            self.store.mark_run_resumable(
                "run-1",
                expected_version=999,
                stage="paused",
                command_id="pause-exact-retry",
                actor="runner",
            )
        with self.assertRaises(RunLifecycleConflictError):
            self.store.mark_run_resumable(
                "run-1",
                expected_version=1,
                stage="paused",
                command_id="pause-exact-retry",
                actor="runner:attacker",
            )
        with self.assertRaises(StateConflictError):
            self.store.mark_run_resumable(
                "run-1",
                expected_version=1,
                stage="paused",
                command_id="different-pause-command",
                actor="runner",
            )
        with self.assertRaises(StateConflictError):
            self.store.mark_run_resumable(
                "run-1",
                expected_version=1,
                stage="paused",
                command_id="pause-exact-retry",
                actor="runner",
                evidence=("0" * 64,),
            )

        self.assertEqual(self.store.get_state("run-1").version, paused.version)
        self.assertEqual(self.store.audit_events("run-1")[-1], paused)

    def test_standalone_artifact_store_rejects_unknown_run(self) -> None:
        standalone = ArtifactStore(self.directory / "standalone-artifacts")
        data = b"unknown standalone run"
        digest = hashlib.sha256(data).hexdigest()

        with self.assertRaises(RawEvidenceMismatchError):
            standalone.publish_raw(data, "missing-run")

        self.assertFalse((self.directory / "standalone-artifacts" / digest).exists())

    def test_missing_and_malformed_end_times_block_cleanup_and_reads(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE run_state SET stage = 'completed', ended = 1, "
                "ended_at = NULL, "
                "resumable = 0 WHERE run_id = 'run-1'"
            )
            database.commit()

        reopened = StateStore(self.directory)
        with self.assertRaises(InvalidRunEndTimeError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(InvalidRunEndTimeError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE run_state SET ended_at = 'not-an-iso-time' "
                "WHERE run_id = 'run-1'"
            )
            database.commit()
        reopened = StateStore(self.directory)
        with self.assertRaises(InvalidRunEndTimeError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(InvalidRunEndTimeError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE run_state SET stage = 'ready', ended = 0, "
                "ended_at = NULL, "
                "resumable = 1 WHERE run_id = 'run-1'"
            )
            database.commit()
        reopened = StateStore(self.directory)
        self.assertEqual(
            reopened.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        self.assertEqual(reopened.cleanup_expired_raw_logs(), ())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_future_run_end_time_is_invalid_and_cannot_trigger_cleanup(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        future = datetime.now(UTC) + timedelta(days=1)
        with self.assertRaises(InvalidRunEndTimeError):
            self.store.end_run("run-1", ended_at=future)
        state = self.store.get_state("run-1")
        self.assertFalse(state.ended)
        self.assertTrue(state.resumable)
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )
        self.assertEqual(self.store.cleanup_expired_raw_logs(), ())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_future_end_time_is_rejected_at_recording(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        future = datetime.now(UTC) + timedelta(days=1)

        with self.assertRaises(InvalidRunEndTimeError):
            self.store.end_run("run-1", ended_at=future)

        state = self.store.get_state("run-1")
        self.assertFalse(state.ended)
        self.assertTrue(state.resumable)
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )

    def test_future_cleanup_time_cannot_trigger_early_deletion(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        end_at = datetime.now(UTC) - timedelta(days=5)
        self.store.end_run("run-1", ended_at=end_at)
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )

        future_cleanup = end_at + timedelta(days=30)
        with self.assertRaises(InvalidRunEndTimeError):
            self.store.cleanup_expired_raw_logs(future_cleanup)

        self.assertTrue((self.artifact_directory / digest).exists())
        self.assertTrue(copy_path.exists())
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )

    def test_future_cleanup_and_removal_metadata_blocks_replay_deletion(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        self.store.end_run(
            "run-1",
            ended_at=datetime.now(UTC) - timedelta(days=31),
        )
        future = (datetime.now(UTC) + timedelta(days=365)).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET expired = 1, removed_at = ? WHERE digest = ?",
                (future, digest),
            )
            database.execute(
                "INSERT INTO raw_cleanup (digest, run_id, status, timestamp) "
                "VALUES (?, 'run-1', 'removed', ?) "
                "ON CONFLICT(digest) DO UPDATE SET status = 'removed', "
                "timestamp = excluded.timestamp",
                (digest, future),
            )
            database.execute(
                "UPDATE raw_copies SET status = 'removed', removed_at = ? "
                "WHERE digest = ?",
                (future, digest),
            )

        registry_path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry["records"][digest].update(
            {
                "expired": True,
                "expired_at": future,
                "removed_at": future,
            }
        )
        copy_record = next(iter(registry["copies"].values()))
        copy_record.update({"status": "removed", "removed_at": future})
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )

        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.artifacts._iter_raw_copies(now=datetime.now(UTC))
        self.assertTrue((self.artifact_directory / digest).exists())
        self.assertTrue(copy_path.exists())

        past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET expired = 1, removed_at = NULL "
                "WHERE digest = ?",
                (digest,),
            )
            database.execute(
                "UPDATE raw_cleanup SET status = 'pending', timestamp = ? "
                "WHERE digest = ?",
                (future, digest),
            )
            database.execute(
                "UPDATE raw_copies SET status = 'pending_cleanup', "
                "removed_at = NULL WHERE digest = ?",
                (digest,),
            )
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry["records"][digest].update(
            {
                "expired": True,
                "expired_at": past,
                "removed_at": None,
            }
        )
        copy_record.update({"status": "pending_cleanup", "removed_at": None})
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())
        self.assertTrue(copy_path.exists())

    def test_ended_run_cannot_become_resumable_after_expiry(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        old_end = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=old_end)

        with self.assertRaises(RunLifecycleConflictError):
            self.store.mark_run_resumable("run-1")
        with self.assertRaises(RunLifecycleConflictError):
            self.store.transition(
                "run-1",
                expected_version=2,
                stage="paused",
                command_id="direct-resume-attempt",
                actor="runner",
                event_type="run_resumed",
                resumable=True,
            )

        reopened = StateStore(self.directory)
        state = reopened.get_state("run-1")
        self.assertTrue(state.ended)
        self.assertFalse(state.resumable)
        self.assertIsNotNone(state.ended_at)
        with self.assertRaises(RawLogExpiredError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawLogExpiredError):
            reopened.copy_raw(
                digest,
                run_id="run-1",
                attempt_id="attempt-1",
            )

        removed = reopened.cleanup_expired_raw_logs()
        self.assertEqual(removed, (digest,))
        self.assertFalse((self.artifact_directory / digest).exists())
        self.assertFalse(copy_path.exists())

    def test_contradictory_ended_resumable_flags_fail_closed(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        self.store.end_run(
            "run-1",
            ended_at=datetime.now(UTC) - timedelta(days=31),
        )
        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE run_state SET resumable = 1 WHERE run_id = 'run-1'"
            )
            database.commit()

        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.copy_raw(
                digest,
                run_id="run-1",
                attempt_id="attempt-1",
            )
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE run_state SET resumable = 1, ended = 1, "
                "ended_at = NULL WHERE run_id = 'run-1'"
            )
            database.commit()
        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-1")

    def test_end_run_and_direct_transitions_require_terminal_stages(self) -> None:
        self._start_run()
        with self.assertRaises(RunLifecycleConflictError):
            self.store.end_run("run-1", stage="review")
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "canonical lowercase strings"
        ):
            self.store.end_run("run-1", stage=" COMPLETED ")
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "must use the run_ended event"
        ):
            self.store.transition(
                "run-1",
                expected_version=1,
                stage="completed",
                command_id="generic-terminal-event",
                actor="runner",
                event_type="advanced",
            )

        state = self.store.get_state("run-1")
        self.assertFalse(state.ended)
        self.assertEqual(state.stage, "ready")

        ended = self.store.end_run("run-1")
        self.assertEqual(self.store.get_state("run-1").ended_at, ended.timestamp)
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "ended or inconsistent state"
        ):
            self.store.transition(
                "run-1",
                expected_version=2,
                stage="cancelled",
                command_id="second-terminal-event",
                actor="runner",
                event_type="run_ended",
            )
        with self.assertRaises(RunLifecycleConflictError):
            self.store.transition(
                "run-1",
                expected_version=2,
                stage="review",
                command_id="ended-run-nonterminal-stage",
                actor="runner",
                event_type="review_started",
            )
        ended_state = self.store.get_state("run-1")
        self.assertTrue(ended_state.ended)
        self.assertFalse(ended_state.resumable)
        self.assertEqual(ended_state.stage, "completed")

    def test_end_run_requires_original_actor_and_exact_idempotent_request(self) -> None:
        """End retries retain the original actor, stage, time, and version."""

        self._start_run()
        end_time = datetime.now(UTC) - timedelta(seconds=1)
        with self.assertRaisesRegex(RunLifecycleConflictError, "run_started actor"):
            self.store.end_run(
                "run-1",
                ended_at=end_time,
                expected_version=1,
                command_id="foreign-run-end",
                actor="runner:attacker",
            )
        self.assertEqual(self.store.get_state("run-1").version, 1)
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "durable run_started actor"
        ):
            self.store.transition(
                "run-1",
                expected_version=1,
                stage="completed",
                command_id="direct-foreign-run-end",
                actor="runner:attacker",
                event_type="run_ended",
                ended=True,
                ended_at=end_time,
                resumable=False,
            )
        self.assertEqual(self.store.get_state("run-1").version, 1)

        end_evidence = self.store.artifacts.publish(b"durable end evidence")
        ended = self.store.end_run(
            "run-1",
            ended_at=end_time,
            expected_version=1,
            stage="completed",
            command_id="accepted-run-end",
            actor="runner",
            evidence=(end_evidence,),
        )
        self.assertEqual(self.store.get_state("run-1").ended_at, ended.timestamp)
        retried = self.store.end_run(
            "run-1",
            ended_at=end_time,
            expected_version=1,
            stage="completed",
            command_id="accepted-run-end",
            actor="runner",
            evidence=(end_evidence,),
        )
        self.assertEqual(retried, ended)
        other_evidence = self.store.artifacts.publish(b"different end evidence")
        with self.assertRaisesRegex(StateConflictError, "retry evidence differs"):
            self.store.end_run(
                "run-1",
                ended_at=end_time,
                expected_version=1,
                stage="completed",
                command_id="accepted-run-end",
                actor="runner",
                evidence=(other_evidence,),
            )

        with self.assertRaisesRegex(StateConflictError, "already ended at stage"):
            self.store.end_run(
                "run-1",
                ended_at=end_time,
                expected_version=1,
                stage="cancelled",
                command_id="accepted-run-end",
                actor="runner",
            )
        with self.assertRaisesRegex(StateConflictError, "ended from version"):
            self.store.end_run(
                "run-1",
                ended_at=end_time,
                expected_version=2,
                stage="completed",
                command_id="accepted-run-end",
                actor="runner",
            )
        with self.assertRaisesRegex(StateConflictError, "already ended at"):
            self.store.end_run(
                "run-1",
                ended_at=end_time - timedelta(seconds=1),
                expected_version=1,
                stage="completed",
                command_id="accepted-run-end",
                actor="runner",
            )

    def test_sidecar_digest_must_match_lookup_key_and_sqlite(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        registry_path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry["records"][digest]["digest"] = "f" * 64
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )

        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()

        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        del registry["records"][digest]["digest"]
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()

    def test_managed_copy_sidecar_id_must_match_lookup_and_sqlite(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        old_end = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=old_end)

        registry_path = self.artifact_directory / ".raw-log-registry.json"
        original_registry = json.loads(registry_path.read_text(encoding="utf-8"))
        copy_id = next(iter(original_registry["copies"]))
        metadata_mutations = (
            {"created_at": "2026-12-01T00:00:00+00:00"},
            {"status": "tampered"},
            {
                "status": "removed",
                "removed_at": "2026-12-01T00:00:00+00:00",
            },
        )
        for mutation in metadata_mutations:
            with self.subTest(mutation=mutation):
                registry = json.loads(json.dumps(original_registry))
                registry["copies"][copy_id].update(mutation)
                registry_path.write_text(
                    json.dumps(
                        registry,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    encoding="utf-8",
                )
                reopened = StateStore(self.directory)
                with self.assertRaises(RawEvidenceMismatchError):
                    reopened.cleanup_expired_raw_logs()
                self.assertTrue(copy_path.exists())
                self.assertTrue((self.artifact_directory / digest).exists())

        registry = json.loads(json.dumps(original_registry))
        copy_record = registry["copies"][copy_id]
        copy_record["copy_id"] = "f" * 64
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )

        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())

        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        del registry["copies"][copy_id]["copy_id"]
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_attempt_evidence_must_exist_in_both_sql_and_sidecar(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        ended_at = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=ended_at)

        registry_path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))

        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE raw_artifacts SET attempt_id = NULL WHERE digest = ?",
                (digest,),
            )
            database.commit()
        registry["records"][digest]["attempt_id"] = "attempt-a"
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )

        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-a")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()

        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE raw_artifacts SET attempt_id = 'attempt-a' WHERE digest = ?",
                (digest,),
            )
            database.commit()
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry["records"][digest]["attempt_id"] = None
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )

        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-a")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_supplied_attempt_is_rejected_when_record_has_no_attempt(self) -> None:
        self._start_run()
        digest = self.store.publish_raw(b"attempt-less raw", "run-1")

        self.assertEqual(
            self.store.read_raw(digest, "run-1"),
            b"attempt-less raw",
        )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-1", "bogus-attempt")
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.artifacts.verify(
                digest,
                run_id="run-1",
                attempt_id="bogus-attempt",
            )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.copy_raw(
                digest,
                run_id="run-1",
                attempt_id="bogus-attempt",
            )

    def test_inconsistent_cleanup_evidence_blocks_active_raw_data(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        timestamp = datetime.now(UTC).isoformat()
        with closing(sqlite3.connect(self.database)) as database, database:
            database.execute(
                "UPDATE raw_artifacts SET expired = 1 WHERE digest = ?",
                (digest,),
            )
            database.execute(
                "INSERT INTO raw_cleanup (digest, run_id, status, timestamp) "
                "VALUES (?, 'run-1', 'pending', ?)",
                (digest, timestamp),
            )

        registry_path = self.artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry["records"][digest]["expired"] = True
        registry["records"][digest]["expired_at"] = timestamp
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        reopened = StateStore(self.directory)

        with self.assertRaises(RawLogExpiredError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_date_only_and_naive_end_times_are_rejected(self) -> None:
        self._start_run()
        digest = self._publish_raw()

        with self.assertRaises(InvalidRunEndTimeError):
            self.store.end_run("run-1", ended_at="2026-12-03")
        with self.assertRaises(InvalidRunEndTimeError):
            self.store.end_run(
                "run-1",
                ended_at=datetime(2026, 12, 3, 12),
            )
        with self.assertRaises(InvalidRunEndTimeError):
            self.store.cleanup_expired_raw_logs("2026-12-03")

        self.store.end_run(
            "run-1",
            ended_at="2026-12-03T12:00:00+00:00",
        )
        state = self.store.get_state("run-1")
        self.assertEqual(
            state.ended_at,
            "2026-12-03T12:00:00+00:00",
        )
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_completed_stage_rejects_resumable_lifecycle_flags(self) -> None:
        self._start_run()
        digest = self._publish_raw()

        with self.assertRaises(RunLifecycleConflictError):
            self.store.transition(
                "run-1",
                expected_version=1,
                stage="completed",
                command_id="completed-resumable",
                actor="runner",
                event_type="run_completed",
                resumable=True,
            )

        with self.assertRaises(RunLifecycleConflictError):
            self.store.transition(
                "run-1",
                expected_version=1,
                stage="completed",
                command_id="completed-not-ended",
                actor="runner",
                event_type="run_completed",
                ended=False,
            )
        with self.assertRaises(RunLifecycleConflictError):
            self.store.transition(
                "run-1",
                expected_version=1,
                stage="paused",
                command_id="paused-ended",
                actor="runner",
                event_type="run_paused",
                ended=True,
                ended_at=datetime.now(UTC),
            )

        state = self.store.get_state("run-1")
        self.assertFalse(state.ended)
        self.assertTrue(state.resumable)
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-1"),
            b"private raw log",
        )

    def test_standalone_lifecycle_setter_is_terminal_and_immutable(
        self,
    ) -> None:
        standalone_directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(standalone_directory, ignore_errors=True))
        standalone = ArtifactStore(standalone_directory / "artifacts")
        standalone.set_run_lifecycle(
            "standalone-run",
            ended=False,
            ended_at=None,
            resumable=True,
            stage="active",
        )
        with patch.object(
            artifacts_module,
            "utc_now",
            return_value=datetime.now(UTC) - timedelta(days=32),
        ):
            digest = standalone.publish_raw(
                b"standalone raw log",
                "standalone-run",
                attempt_id="standalone-attempt",
            )
        old_end = datetime.now(UTC) - timedelta(days=31)
        with self.assertRaises(RunLifecycleConflictError):
            standalone.set_run_lifecycle(
                "standalone-run",
                ended=True,
                ended_at=old_end.isoformat(),
                resumable=False,
                stage="review",
            )
        standalone.set_run_lifecycle(
            "standalone-run",
            ended=True,
            ended_at=old_end.isoformat(),
            resumable=False,
            stage="completed",
        )

        with self.assertRaises(RawLogExpiredError):
            standalone.read_raw(
                digest,
                "standalone-run",
                "standalone-attempt",
            )

        with self.assertRaises(RunLifecycleConflictError):
            standalone.set_run_lifecycle(
                "standalone-run",
                ended=False,
                ended_at=None,
                resumable=True,
                stage="paused",
            )
        with self.assertRaises(RunLifecycleConflictError):
            standalone.set_run_lifecycle(
                "standalone-run",
                ended=True,
                ended_at=(old_end + timedelta(days=1)).isoformat(),
                resumable=False,
                stage="completed",
            )
        with self.assertRaises(RunLifecycleConflictError):
            standalone.set_run_lifecycle(
                "standalone-run",
                ended=True,
                ended_at=old_end.isoformat(),
                resumable=False,
                stage="paused",
            )

        reopened = ArtifactStore(standalone_directory / "artifacts")
        with self.assertRaises(RawLogExpiredError):
            reopened.read_raw(
                digest,
                "standalone-run",
                "standalone-attempt",
            )

    def test_standalone_malformed_end_timestamp_fails_closed(self) -> None:
        standalone_directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(standalone_directory, ignore_errors=True))
        artifact_directory = standalone_directory / "artifacts"
        standalone = ArtifactStore(artifact_directory)
        standalone.set_run_lifecycle(
            "standalone-run",
            ended=False,
            ended_at=None,
            resumable=True,
            stage="active",
        )
        digest = standalone.publish_raw(b"standalone bytes", "standalone-run")

        registry_path = artifact_directory / ".raw-log-registry.json"
        original_registry = json.loads(registry_path.read_text(encoding="utf-8"))
        for field, value in (("ended_at", 12345), ("stage", 12345)):
            with self.subTest(field=field):
                expected_error = (
                    InvalidRunEndTimeError
                    if field == "ended_at"
                    else RawLogRegistryError
                )
                cleanup_error = (
                    RawEvidenceMismatchError
                    if field == "ended_at"
                    else RawLogRegistryError
                )
                registry = json.loads(json.dumps(original_registry))
                registry["runs"]["standalone-run"][field] = value
                registry_path.write_text(
                    json.dumps(
                        registry,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    encoding="utf-8",
                )

                reopened = ArtifactStore(artifact_directory)
                with self.assertRaises(expected_error):
                    reopened.read_raw(digest, "standalone-run")
                with self.assertRaises(cleanup_error):
                    reopened.cleanup_expired_raw_logs()
        self.assertTrue((artifact_directory / digest).exists())

    def test_standalone_cleanup_rejects_missing_raw_metadata(self) -> None:
        standalone_directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(standalone_directory, ignore_errors=True))
        artifact_directory = standalone_directory / "artifacts"
        standalone = ArtifactStore(artifact_directory)
        standalone.set_run_lifecycle(
            "standalone-run",
            ended=False,
            ended_at=None,
            resumable=True,
            stage="active",
        )
        data = b"standalone cleanup evidence"
        digest = standalone.publish_raw(data, "standalone-run")
        standalone.set_run_lifecycle(
            "standalone-run",
            ended=True,
            ended_at=(datetime.now(UTC) - timedelta(days=31)).isoformat(),
            resumable=False,
            stage="completed",
        )

        registry_path = artifact_directory / ".raw-log-registry.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        del registry["records"][digest]["published_at"]
        registry_path.write_text(
            json.dumps(registry, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )

        reopened = ArtifactStore(artifact_directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((artifact_directory / digest).exists())

    def test_live_artifact_root_symlink_cannot_substitute_registry_or_bytes(
        self,
    ) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        artifact_directory = base / "artifacts"
        moved_artifact_directory = base / "original-artifacts"
        external_directory = base / "external-artifacts"

        live_store = ArtifactStore(artifact_directory)
        live_store.set_run_lifecycle(
            "run-1",
            ended=False,
            ended_at=None,
            resumable=True,
            stage="active",
        )
        original_data = b"original root bytes"
        original_digest = live_store.publish_raw(original_data, "run-1")

        external_store = ArtifactStore(external_directory)
        external_store.set_run_lifecycle(
            "run-1",
            ended=False,
            ended_at=None,
            resumable=True,
            stage="active",
        )
        external_data = b"substituted root bytes"
        external_digest = external_store.publish_raw(
            external_data,
            "run-1",
        )

        artifact_directory.rename(moved_artifact_directory)
        artifact_directory.symlink_to(
            external_directory,
            target_is_directory=True,
        )

        self.assertEqual(
            live_store.read_raw(original_digest, "run-1"),
            original_data,
        )
        with self.assertRaises(RawLogUnavailableError):
            live_store.read_raw(external_digest, "run-1")

    def test_registry_load_reads_opened_inode_after_path_swap(self) -> None:
        standalone_directory = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(standalone_directory, ignore_errors=True))
        artifact_directory = standalone_directory / "artifacts"
        standalone = ArtifactStore(artifact_directory)
        standalone.set_run_lifecycle(
            "known-run",
            ended=False,
            ended_at=None,
            resumable=True,
            stage="active",
        )
        registry_path = artifact_directory / ".raw-log-registry.json"
        saved_registry = artifact_directory / ".registry-original.json"
        attacker_registry = standalone_directory / "attacker-registry.json"
        attacker_registry.write_text(
            json.dumps(
                {
                    "format": "peach-raw-log-registry-1",
                    "records": {},
                    "copies": {},
                    "runs": {
                        "race-run": {
                            "ended": False,
                            "ended_at": None,
                            "resumable": True,
                            "stage": "active",
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        attacker_registry.chmod(0o600)
        original_open = artifacts_module.os.open
        swapped = False

        def open_then_swap(
            path: str | bytes | Path,
            flags: int,
            *args: object,
            **kwargs: object,
        ) -> int:
            nonlocal swapped
            descriptor = original_open(path, flags, *args, **kwargs)
            if (
                path == ".raw-log-registry.json"
                and kwargs.get("dir_fd") == standalone._directory_fd
                and not swapped
            ):
                registry_path.replace(saved_registry)
                registry_path.symlink_to(attacker_registry)
                swapped = True
            return descriptor

        try:
            with patch.object(
                artifacts_module.os,
                "open",
                side_effect=open_then_swap,
            ):
                loaded = standalone._load_registry()
            self.assertTrue(swapped)
            self.assertIn("known-run", loaded["runs"])
            self.assertNotIn("race-run", loaded["runs"])
        finally:
            if registry_path.is_symlink():
                registry_path.unlink()
            if saved_registry.exists():
                saved_registry.replace(registry_path)

    def test_managed_copy_parent_mount_change_is_rejected(self) -> None:
        copies_directory = self.store.artifacts._ensure_managed_destination(None)
        calls = 0

        def different_mount(descriptor: int) -> int:
            nonlocal calls
            calls += 1
            if calls == 1:
                return 10
            return 11

        with patch.object(
            self.store.artifacts,
            "_mount_id_for_descriptor",
            side_effect=different_mount,
        ):
            with self.assertRaises(RawLogCleanupError):
                self.store.artifacts._open_managed_destination_directory(
                    copies_directory / "nested" / "copy.raw"
                )

    def test_cleanup_interruption_replays_pending_copy_and_raw_deletion(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.artifact_directory / "interrupted-copy.raw"
        self.store.copy_raw(
            digest,
            copy_path,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        old_end = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=old_end)

        original_unlink = artifacts_module.os.unlink
        interrupted = False

        def unlink_then_interrupt(
            path: str | bytes | Path,
            *args: object,
            **kwargs: object,
        ) -> None:
            nonlocal interrupted
            if not interrupted:
                interrupted = True
                raise PermissionError("injected cleanup interruption")
            if kwargs:
                original_unlink(path, **kwargs)
            else:
                original_unlink(path)

        artifacts_module.os.unlink = unlink_then_interrupt
        try:
            with self.assertRaises(RawLogCleanupError):
                self.store.cleanup_expired_raw_logs()
        finally:
            artifacts_module.os.unlink = original_unlink

        reopened = StateStore(self.directory)
        self.assertTrue(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())
        removed = reopened.cleanup_expired_raw_logs()
        self.assertEqual(removed, (digest,))
        self.assertFalse(copy_path.exists())
        self.assertFalse((self.artifact_directory / digest).exists())
        self.assertEqual(reopened.cleanup_expired_raw_logs(), ())

    def test_managed_parent_open_failure_closes_descriptor_once(self) -> None:
        destination = self.artifact_directory / "missing-parent" / "copy.raw"
        original_close = artifacts_module.os.close
        close_calls: list[int] = []

        def close_once(descriptor: int) -> None:
            close_calls.append(descriptor)
            original_close(descriptor)

        artifacts_module.os.close = close_once
        try:
            with self.assertRaises(RawLogCleanupError):
                self.store.artifacts._open_managed_destination_directory(destination)
        finally:
            artifacts_module.os.close = original_close

        self.assertEqual(len(close_calls), 1)

    def test_registry_unlock_error_still_closes_descriptor(self) -> None:
        original_flock = artifacts_module.fcntl.flock
        close_calls: list[int] = []
        original_close = artifacts_module.os.close

        def flock_unlock_then_error(
            descriptor: int,
            operation: int,
        ) -> None:
            if operation == artifacts_module.fcntl.LOCK_UN:
                raise PermissionError("injected unlock error")
            original_flock(descriptor, operation)

        def close_once(descriptor: int) -> None:
            close_calls.append(descriptor)
            original_close(descriptor)

        artifacts_module.fcntl.flock = flock_unlock_then_error
        artifacts_module.os.close = close_once
        try:
            with self.assertRaises(PermissionError):
                with self.store.artifacts.lifecycle_lock():
                    pass
        finally:
            artifacts_module.fcntl.flock = original_flock
            artifacts_module.os.close = original_close

        self.assertEqual(len(close_calls), 1)

    def test_publish_does_not_add_raw_bytes_during_expired_cleanup(
        self,
    ) -> None:
        self._start_run()
        old_digest = self._publish_raw(b"old raw log")
        old_end = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=old_end)

        snapshot_started = threading.Event()
        release_snapshot = threading.Event()
        original_iter = self.store.artifacts._iter_raw_records

        def paused_iter(
            *,
            now: datetime | None = None,
            cleanup: bool = False,
        ) -> list[dict[str, object]]:
            records = original_iter(now=now, cleanup=cleanup)
            snapshot_started.set()
            if not release_snapshot.wait(timeout=5):
                raise TimeoutError("cleanup snapshot was not released")
            return records

        self.store.artifacts._iter_raw_records = paused_iter

        cleanup_results: list[tuple[str, ...]] = []
        cleanup_errors: list[BaseException] = []
        publish_errors: list[BaseException] = []

        def run_cleanup() -> None:
            try:
                cleanup_results.append(self.store.cleanup_expired_raw_logs())
            except BaseException as error:
                cleanup_errors.append(error)

        def publish_late_raw() -> None:
            try:
                self.store.publish_raw(
                    b"late raw log",
                    "run-1",
                    attempt_id="attempt-late",
                )
            except BaseException as error:
                publish_errors.append(error)

        cleanup_thread = threading.Thread(target=run_cleanup)
        publisher_thread: threading.Thread | None = None
        cleanup_thread.start()
        try:
            self.assertTrue(snapshot_started.wait(timeout=5))
            publisher_thread = threading.Thread(target=publish_late_raw)
            publisher_thread.start()
            publisher_thread.join(timeout=0.1)
            self.assertTrue(publisher_thread.is_alive())
            release_snapshot.set()
            cleanup_thread.join(timeout=5)
            publisher_thread.join(timeout=5)
        finally:
            release_snapshot.set()
            self.store.artifacts._iter_raw_records = original_iter

        self.assertFalse(cleanup_thread.is_alive())
        self.assertFalse(publisher_thread.is_alive())
        self.assertEqual(cleanup_errors, [])
        self.assertEqual(cleanup_results, [(old_digest,)])
        self.assertEqual(len(publish_errors), 1)
        self.assertIsInstance(publish_errors[0], RawLogExpiredError)

        late_digest = hashlib.sha256(b"late raw log").hexdigest()
        self.assertFalse((self.artifact_directory / old_digest).exists())
        self.assertFalse((self.artifact_directory / late_digest).exists())

    def test_cleanup_rejects_replaced_copy_parent_symlink(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        old_end = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=old_end)

        copy_directory = copy_path.parent
        relocated_directory = copy_directory.with_name("copies-away")
        copy_directory.rename(relocated_directory)

        external_directory = self.directory / "external"
        external_directory.mkdir(mode=0o700)
        external_directory.chmod(0o700)
        external_file = external_directory / copy_path.name
        external_file.write_bytes(b"unrelated external private file")
        external_file.chmod(0o600)
        copy_directory.symlink_to(external_directory, target_is_directory=True)

        with self.assertRaises(RawLogCleanupError):
            self.store.cleanup_expired_raw_logs()

        self.assertTrue(external_file.exists())
        self.assertEqual(
            external_file.read_bytes(),
            b"unrelated external private file",
        )
        self.assertTrue((self.artifact_directory / digest).exists())

        copy_directory.unlink()
        relocated_directory.rename(copy_directory)
        removed = StateStore(self.directory).cleanup_expired_raw_logs()
        self.assertEqual(removed, (digest,))
        self.assertFalse(copy_path.exists())
        self.assertFalse((self.artifact_directory / digest).exists())

    def test_cleanup_retries_after_copy_and_raw_unlink_interruptions(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.store.copy_raw(
            digest,
            run_id="run-1",
            attempt_id="attempt-1",
        )
        old_end = datetime.now(UTC) - timedelta(days=31)
        self.store.end_run("run-1", ended_at=old_end)

        original_unlink = artifacts_module.os.unlink
        copy_unlinked = False

        def unlink_copy_after_success(
            path: str | bytes | Path,
            *args: object,
            **kwargs: object,
        ) -> None:
            nonlocal copy_unlinked
            if not copy_unlinked:
                copy_unlinked = True
                if kwargs:
                    original_unlink(path, **kwargs)
                else:
                    original_unlink(path)
                raise PermissionError("interruption after copy unlink")
            if kwargs:
                original_unlink(path, **kwargs)
            else:
                original_unlink(path)

        artifacts_module.os.unlink = unlink_copy_after_success
        try:
            with self.assertRaises(RawLogCleanupError):
                self.store.cleanup_expired_raw_logs()
        finally:
            artifacts_module.os.unlink = original_unlink

        reopened = StateStore(self.directory)
        self.assertFalse(copy_path.exists())
        self.assertTrue((self.artifact_directory / digest).exists())
        partial_history = reopened.audit_events("run-1")
        self.assertGreaterEqual(len(partial_history), 2)
        self.assertEqual(partial_history[0].evidence, ())
        self.assertEqual(partial_history[-1].evidence, ())

        original_unlink = artifacts_module.os.unlink
        raw_unlinked = False

        def unlink_raw_after_success(
            path: str | bytes | Path,
            *args: object,
            **kwargs: object,
        ) -> None:
            nonlocal raw_unlinked
            if not raw_unlinked:
                raw_unlinked = True
                if kwargs:
                    original_unlink(path, **kwargs)
                else:
                    original_unlink(path)
                raise PermissionError("interruption after raw unlink")
            if kwargs:
                original_unlink(path, **kwargs)
            else:
                original_unlink(path)

        artifacts_module.os.unlink = unlink_raw_after_success
        try:
            with self.assertRaises(RawLogCleanupError):
                reopened.cleanup_expired_raw_logs()
        finally:
            artifacts_module.os.unlink = original_unlink

        final = StateStore(self.directory)
        self.assertFalse((self.artifact_directory / digest).exists())
        final_history = final.audit_events("run-1")
        self.assertGreaterEqual(len(final_history), 2)
        self.assertTrue(any(event.event_type == "run_ended" for event in final_history))
        removed = final.cleanup_expired_raw_logs()
        self.assertEqual(removed, (digest,))
        self.assertEqual(final.cleanup_expired_raw_logs(), ())
        with self.assertRaises(RawLogExpiredError):
            final.read_raw(digest, "run-1", "attempt-1")

    def test_audit_records_and_state_remain_after_raw_bytes_are_removed(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        audit_event = self.store.transition(
            "run-1",
            expected_version=1,
            stage="review",
            command_id="evidence-before-expiry",
            actor="runner",
            event_type="evidence_published",
            attempt_id="attempt-1",
            evidence=(digest,),
        )
        old_end = datetime.now(UTC) - timedelta(days=31)
        ended_event = self.store.end_run("run-1", ended_at=old_end)

        removed = self.store.cleanup_expired_raw_logs()
        reopened = StateStore(self.directory)
        self.assertEqual(removed, (digest,))
        history = reopened.audit_events("run-1")
        self.assertIn(audit_event, history)
        self.assertIn(ended_event, history)
        self.assertEqual(history[1].evidence, (digest,))
        self.assertEqual(reopened.get_state("run-1").ended, True)
        self.assertFalse(reopened.get_state("run-1").resumable)
        with self.assertRaises(RawLogExpiredError):
            reopened.read_raw(digest, "run-1", "attempt-1")

    def test_stale_and_mismatched_run_attempt_evidence_is_blocked(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.publish_raw(
                b"unknown-run raw log",
                "run-missing",
                attempt_id="attempt-missing",
            )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-other", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.read_raw(digest, "run-1", "attempt-other")

        with self.assertRaises(RawEvidenceMismatchError):
            self.store.transition(
                "run-2",
                expected_version=0,
                stage="ready",
                command_id="wrong-run-evidence",
                actor="runner",
                event_type="evidence_published",
                evidence=(digest,),
            )
        self.assertIsNone(self.store.get_state("run-2"))

        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "UPDATE raw_artifacts SET run_id = 'run-stale' WHERE digest = ?",
                (digest,),
            )
            database.commit()
        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-1")

    def test_missing_sql_raw_record_is_not_reconstructed_from_sidecar(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        with closing(sqlite3.connect(self.database)) as database:
            database.execute(
                "DELETE FROM raw_artifacts WHERE digest = ?",
                (digest,),
            )
            database.commit()

        reopened = StateStore(self.directory)
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.read_raw(digest, "run-1", "attempt-1")
        with self.assertRaises(RawEvidenceMismatchError):
            reopened.cleanup_expired_raw_logs()
        self.assertTrue((self.artifact_directory / digest).exists())

    def test_publication_retry_preserves_existing_attempt_metadata(
        self,
    ) -> None:
        self._start_run()
        digest = self.store.publish_raw(
            b"retryable raw log",
            "run-1",
            attempt_id="attempt-a",
            role="coder",
            stream="stdout",
        )
        retried = self.store.publish_raw(
            b"retryable raw log",
            "run-1",
            attempt_id=None,
        )
        self.assertEqual(retried, digest)
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-a"),
            b"retryable raw log",
        )

        registered = self.store.register_raw_artifact(
            digest,
            "run-1",
            attempt_id=None,
        )
        self.assertEqual(registered, digest)
        self.assertEqual(
            self.store.read_raw(digest, "run-1", "attempt-a"),
            b"retryable raw log",
        )

        with self.assertRaises(RawEvidenceMismatchError):
            self.store.publish_raw(
                b"retryable raw log",
                "run-1",
                attempt_id="attempt-b",
            )
        with self.assertRaises(RawEvidenceMismatchError):
            self.store.register_raw_artifact(
                digest,
                "run-1",
                attempt_id="attempt-b",
            )

    def test_copy_publication_is_serialized_with_end_and_cleanup(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        copy_path = self.artifact_directory / "raced-copy.raw"
        replace_started = threading.Event()
        release_replace = threading.Event()
        original_replace = artifacts_module.os.replace
        copy_errors: list[BaseException] = []
        end_errors: list[BaseException] = []

        def replace_and_pause(
            source: str | bytes | Path,
            destination: str | bytes | Path,
            *args: object,
            **kwargs: object,
        ) -> None:
            if str(destination) == copy_path.name:
                replace_started.set()
                if not release_replace.wait(timeout=5):
                    raise TimeoutError("copy publication was not released")
            if kwargs:
                original_replace(source, destination, *args, **kwargs)
            else:
                original_replace(source, destination)

        def publish_copy() -> None:
            try:
                self.store.copy_raw(
                    digest,
                    copy_path,
                    run_id="run-1",
                    attempt_id="attempt-1",
                )
            except BaseException as error:
                copy_errors.append(error)

        def end_run() -> None:
            try:
                self.store.end_run(
                    "run-1",
                    ended_at=datetime.now(UTC) - timedelta(days=31),
                )
            except BaseException as error:
                end_errors.append(error)

        artifacts_module.os.replace = replace_and_pause
        copy_thread = threading.Thread(target=publish_copy)
        copy_thread.start()
        try:
            self.assertTrue(replace_started.wait(timeout=5))
            end_thread = threading.Thread(target=end_run)
            end_thread.start()
            release_replace.set()
            copy_thread.join(timeout=5)
            end_thread.join(timeout=5)
        finally:
            artifacts_module.os.replace = original_replace
            release_replace.set()

        self.assertFalse(copy_thread.is_alive())
        self.assertFalse(end_thread.is_alive())
        self.assertEqual(copy_errors, [])
        self.assertEqual(end_errors, [])

        removed = self.store.cleanup_expired_raw_logs()
        self.assertEqual(removed, (digest,))
        self.assertFalse(copy_path.exists())
        self.assertFalse((self.artifact_directory / digest).exists())

    def test_copy_publication_rechecks_destination_after_replace(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "substituted-copy.raw"
        outside = self.directory / "outside-copy.raw"
        outside.write_bytes(b"external target remains intact")
        original_replace = artifacts_module.os.replace
        swapped = False

        def replace_then_substitute(
            source: str | bytes | Path,
            target: str | bytes | Path,
            *args: object,
            **kwargs: object,
        ) -> None:
            nonlocal swapped
            original_replace(source, target, *args, **kwargs)
            if target == destination.name and isinstance(kwargs.get("dst_dir_fd"), int):
                artifacts_module.os.unlink(
                    target,
                    dir_fd=kwargs["dst_dir_fd"],
                )
                artifacts_module.os.symlink(
                    str(outside),
                    target,
                    dir_fd=kwargs["dst_dir_fd"],
                )
                swapped = True

        with patch.object(
            artifacts_module.os,
            "replace",
            side_effect=replace_then_substitute,
        ):
            with self.assertRaises(RawLogCleanupError):
                self.store.copy_raw(
                    digest,
                    destination,
                    run_id="run-1",
                    attempt_id="attempt-1",
                )

        self.assertTrue(swapped)
        self.assertTrue(destination.is_symlink())
        self.assertEqual(outside.read_bytes(), b"external target remains intact")
        with closing(sqlite3.connect(self.database)) as database:
            copy_status = database.execute(
                "SELECT status FROM raw_copies WHERE digest = ?",
                (digest,),
            ).fetchone()[0]
        registry = json.loads(
            (self.artifact_directory / ".raw-log-registry.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(copy_status, "pending")
        self.assertEqual(
            next(iter(registry["copies"].values()))["status"],
            "pending",
        )

    def test_copy_rechecks_destination_after_first_verification(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "swapped-after-verify.raw"
        outside = self.directory / "external-after-verify"
        outside.write_bytes(b"external")
        original = self.store.artifacts._verify_managed_copy_at
        calls = 0

        def swap_after_verify(*args, **kwargs):
            nonlocal calls
            result = original(*args, **kwargs)
            calls += 1
            if calls == 1:
                destination.unlink()
                destination.symlink_to(outside)
            return result

        with patch.object(
            self.store.artifacts,
            "_verify_managed_copy_at",
            side_effect=swap_after_verify,
        ):
            with self.assertRaises(RawLogCleanupError):
                self.store.copy_raw(digest, destination, run_id="run-1")
        self.assertEqual(outside.read_bytes(), b"external")
        with closing(sqlite3.connect(self.database)) as database:
            status = database.execute(
                "SELECT status FROM raw_copies WHERE digest=?", (digest,)
            ).fetchone()[0]
        self.assertEqual(status, "pending")

    def test_copy_substitution_after_second_verification_rolls_back(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "second-verification.raw"
        outside = self.directory / "outside-second-verification"
        outside.write_bytes(b"external")
        original = self.store.artifacts._verify_managed_copy_at
        calls = 0

        def substitute(*args, **kwargs):
            nonlocal calls
            result = original(*args, **kwargs)
            calls += 1
            if calls == 2:
                destination.unlink()
                destination.symlink_to(outside)
            return result

        with patch.object(
            self.store.artifacts, "_verify_managed_copy_at", side_effect=substitute
        ):
            with self.assertRaises(RawLogCleanupError):
                self.store.copy_raw(digest, destination, run_id="run-1")
        with closing(sqlite3.connect(self.database)) as database:
            status = database.execute(
                "SELECT status FROM raw_copies WHERE digest=?", (digest,)
            ).fetchone()[0]
        registry = json.loads(
            (self.artifact_directory / ".raw-log-registry.json").read_text()
        )
        self.assertEqual(status, "pending")
        self.assertEqual(next(iter(registry["copies"].values()))["status"], "pending")
        self.assertEqual(outside.read_bytes(), b"external")

    def test_copy_substitution_after_sqlite_completion_rolls_back(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "after-sqlite-copy.raw"
        outside = self.directory / "outside-after-sqlite"
        outside.write_bytes(b"outside")
        original = self.store.artifacts._raw_copy_register_callback
        assert original is not None

        def substitute(record):
            original(record)
            if record["status"] == "complete":
                destination.unlink()
                destination.symlink_to(outside)

        with patch.object(
            self.store.artifacts, "_raw_copy_register_callback", substitute
        ):
            with self.assertRaises(RawLogCleanupError):
                self.store.copy_raw(digest, destination, run_id="run-1")
        with closing(sqlite3.connect(self.database)) as database:
            status = database.execute(
                "SELECT status FROM raw_copies WHERE digest=?", (digest,)
            ).fetchone()[0]
        registry = json.loads(
            (self.artifact_directory / ".raw-log-registry.json").read_text()
        )
        self.assertEqual(status, "pending")
        self.assertEqual(next(iter(registry["copies"].values()))["status"], "pending")
        self.assertEqual(outside.read_bytes(), b"outside")

    def test_failed_rollback_sidecar_write_replays_copy_intent(self) -> None:
        self._start_run()
        digest = self._publish_raw()
        destination = self.artifact_directory / "rollback-interrupted.raw"
        original_verify = self.store.artifacts._verify_managed_copy_at
        original_write = self.store.artifacts._write_registry
        verify_count = 0
        complete_written = False

        def fail_after_complete(*args, **kwargs):
            nonlocal verify_count
            result = original_verify(*args, **kwargs)
            verify_count += 1
            if verify_count == 4:
                raise RawLogCleanupError("injected post-completion failure")
            return result

        def fail_pending_write(registry):
            nonlocal complete_written
            copies = registry["copies"]
            record = next(iter(copies.values())) if copies else None
            if record and record.get("status") == "complete":
                complete_written = True
            elif complete_written and record and record.get("status") == "pending":
                raise OSError("injected rollback sidecar failure")
            original_write(registry)

        with patch.object(
            self.store.artifacts, "_verify_managed_copy_at", fail_after_complete
        ):
            with patch.object(
                self.store.artifacts, "_write_registry", fail_pending_write
            ):
                with self.assertRaisesRegex(OSError, "rollback sidecar"):
                    self.store.copy_raw(digest, destination, run_id="run-1")
        with closing(sqlite3.connect(self.database)) as database:
            status = database.execute(
                "SELECT status FROM raw_copies WHERE digest=?", (digest,)
            ).fetchone()[0]
        registry = json.loads(
            (self.artifact_directory / ".raw-log-registry.json").read_text()
        )
        record = next(iter(registry["copies"].values()))
        self.assertEqual(status, "rollback_pending")
        self.assertEqual(record["status"], "complete")
        self.assertTrue(record["completion_pending"])
        self.assertEqual(
            self.store.copy_raw(digest, destination, run_id="run-1"), destination
        )
        self.assertEqual(destination.read_bytes(), b"private raw log")

    def test_copy_retry_and_expiry_recover_interrupted_complete_reset(self) -> None:
        for recover_by_cleanup in (False, True):
            with self.subTest(recover_by_cleanup=recover_by_cleanup):
                run_id = f"reset-{recover_by_cleanup}"
                self._start_run(run_id)
                digest = self._publish_raw(
                    f"raw-{recover_by_cleanup}".encode(), run_id=run_id
                )
                destination = (
                    self.artifact_directory / f"reset-{recover_by_cleanup}.raw"
                )
                self.store.copy_raw(digest, destination, run_id=run_id)
                with patch.object(
                    self.store.artifacts,
                    "_write_registry",
                    side_effect=OSError("interrupted pending sidecar"),
                ):
                    with self.assertRaises(OSError):
                        self.store.copy_raw(digest, destination, run_id=run_id)
                with closing(sqlite3.connect(self.database)) as database:
                    status = database.execute(
                        "SELECT status FROM raw_copies WHERE digest=?", (digest,)
                    ).fetchone()[0]
                self.assertEqual(status, "rollback_pending")
                if recover_by_cleanup:
                    self.store.end_run(
                        run_id, ended_at=datetime.now(UTC) - timedelta(days=31)
                    )
                    self.assertIn(digest, self.store.cleanup_expired_raw_logs())
                    self.assertFalse(destination.exists())
                else:
                    self.assertEqual(
                        self.store.copy_raw(digest, destination, run_id=run_id),
                        destination,
                    )

    def test_standalone_store_rejects_directory_swap_before_open(self) -> None:
        target = self.directory / "standalone-victim"
        target.mkdir(mode=0o700)
        moved = self.directory / "standalone-original"
        original_open = os.open
        swapped = False

        def swap(path, flags, *args, **kwargs):
            nonlocal swapped
            if path == target.name and kwargs.get("dir_fd") is not None:
                target.rename(moved)
                target.mkdir(mode=0o700)
                swapped = True
            return original_open(path, flags, *args, **kwargs)

        with patch.object(artifacts_module.os, "open", side_effect=swap):
            with self.assertRaises(PermissionError):
                ArtifactStore(target)
        self.assertTrue(swapped)
        self.assertEqual(list(target.iterdir()), [])
        self.assertEqual(list(moved.iterdir()), [])

    def test_standalone_copy_completion_marker_recovers_failed_rollback(self) -> None:
        standalone = ArtifactStore(self.directory / "standalone-copy-recovery")
        standalone.set_run_lifecycle("run", ended=False, resumable=True, stage="active")
        digest = standalone.publish_raw(b"standalone copy", "run")
        destination = self.directory / "standalone-copy-recovery" / "copy.raw"
        original_verify = standalone._verify_managed_copy_at
        original_write = standalone._write_registry
        calls = 0
        completed = False

        def fail_after_complete(*args, **kwargs):
            nonlocal calls
            result = original_verify(*args, **kwargs)
            calls += 1
            if calls == 4:
                raise RawLogCleanupError("injected post-completion failure")
            return result

        def fail_rollback(registry):
            nonlocal completed
            copies = registry["copies"]
            record = next(iter(copies.values())) if copies else None
            if record and record.get("status") == "complete":
                completed = True
            elif completed and record and record.get("status") == "pending":
                raise OSError("injected rollback failure")
            original_write(registry)

        with patch.object(standalone, "_verify_managed_copy_at", fail_after_complete):
            with patch.object(standalone, "_write_registry", fail_rollback):
                with self.assertRaisesRegex(OSError, "rollback failure"):
                    standalone.copy_raw(digest, destination, run_id="run")
        self.assertEqual(
            standalone.copy_raw(digest, destination, run_id="run"), destination
        )
        self.assertEqual(destination.read_bytes(), b"standalone copy")

    def test_missing_tampered_and_tampered_registry_artifacts_fail_explicitly(
        self,
    ) -> None:
        self._start_run()
        digest = self._publish_raw()
        published = self.artifact_directory / digest
        published.write_bytes(b"different bytes")
        with self.assertRaises(ArtifactIntegrityError):
            self.store.read_raw(digest, "run-1", "attempt-1")

        published.unlink()
        with self.assertRaises(RawLogUnavailableError):
            self.store.read_raw(digest, "run-1", "attempt-1")

        registry = self.artifact_directory / ".raw-log-registry.json"
        if registry.exists():
            registry.write_text("{not-json", encoding="utf-8")
        if registry.exists():
            reopened = StateStore(self.directory)
            with self.assertRaises(RawLogRegistryError):
                reopened.read_raw(digest, "run-1", "attempt-1")

    def test_schema_v1_migrates_resumable_runs_without_losing_history(
        self,
    ) -> None:
        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-1', 1, 'paused');
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-1', 1, 'paused', 'legacy-start', 'runner',
                    'run_paused', '2026-12-03T00:00:00+00:00',
                    NULL, '[]'
                );
                PRAGMA user_version = 1;
                """
            )

        reopened = StateStore(migration_directory)
        state = reopened.get_state("run-1")
        self.assertEqual(state.stage, "paused")
        self.assertFalse(state.ended)
        self.assertTrue(state.resumable)
        self.assertIsNone(state.ended_at)
        self.assertEqual(reopened.audit_events("run-1")[0].command_id, "legacy-start")

    def test_schema_v1_restored_lifecycle_replay_rejects_invalid_timestamps(
        self,
    ) -> None:
        """Migration preserves history while decision replay rejects bad times."""

        timestamps = (
            "not-a-time",
            (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        )
        for index, timestamp in enumerate(timestamps):
            with self.subTest(timestamp=timestamp):
                with tempfile.TemporaryDirectory() as temporary:
                    migration_directory = Path(temporary) / "control"
                    migration_directory.mkdir(mode=0o700)
                    migration_database = migration_directory / "state.sqlite3"
                    migration_database.touch(mode=0o600)
                    with closing(sqlite3.connect(migration_database)) as database:
                        database.executescript(
                            """
                            CREATE TABLE run_state (
                                run_id TEXT PRIMARY KEY NOT NULL,
                                version INTEGER NOT NULL CHECK (version > 0),
                                stage TEXT NOT NULL
                            );
                            CREATE TABLE audit_events (
                                run_id TEXT NOT NULL
                                    REFERENCES run_state (run_id),
                                version INTEGER NOT NULL
                                    CHECK (version > 0),
                                stage TEXT NOT NULL,
                                command_id TEXT NOT NULL UNIQUE,
                                actor TEXT NOT NULL,
                                event_type TEXT NOT NULL,
                                timestamp TEXT NOT NULL,
                                attempt_id TEXT,
                                evidence TEXT NOT NULL,
                                PRIMARY KEY (run_id, version)
                            );
                            INSERT INTO run_state (run_id, version, stage)
                            VALUES ('run-1', 1, 'ready');
                            PRAGMA user_version = 1;
                            """
                        )
                        with database:
                            database.execute(
                                """INSERT INTO audit_events (
                                    run_id, version, stage, command_id, actor,
                                    event_type, timestamp, attempt_id, evidence
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                (
                                    "run-1",
                                    1,
                                    "ready",
                                    f"legacy-start-{index}",
                                    "runner",
                                    "run_started",
                                    timestamp,
                                    None,
                                    "[]",
                                ),
                            )

                    reopened = StateStore(migration_directory)
                    restored_events = reopened.audit_events("run-1")
                    self.assertEqual(restored_events[0].event_type, "run_started")
                    with self.assertRaisesRegex(
                        decisions_module.StaleDecisionError, "timestamp"
                    ):
                        decisions_module._validate_decision_lifecycle(
                            restored_events, "run-1", "runner"
                        )

    def test_schema_v1_terminal_stage_without_audit_rows_rejects_migration(
        self,
    ) -> None:
        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-no-audit', 1, 'completed');
                PRAGMA user_version = 1;
                """
            )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "exactly one terminal audit event"
        ):
            StateStore(migration_directory)
        with closing(sqlite3.connect(migration_database)) as database:
            self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertNotIn(
                "ended",
                {row[1] for row in database.execute("PRAGMA table_info(run_state)")},
            )

    def test_schema_v1_terminal_event_after_end_rejects_migration(
        self,
    ) -> None:
        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-terminal', 2, 'paused');
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-terminal', 1, 'completed', 'legacy-complete',
                    'runner', 'run_completed',
                    '2026-11-01T12:00:00+00:00', NULL, '[]'
                );
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-terminal', 2, 'paused', 'legacy-pause',
                    'runner', 'run_paused',
                    '2026-12-01T12:00:00+00:00', NULL, '[]'
                );
                PRAGMA user_version = 1;
                """
            )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "inconsistent terminal audit evidence"
        ):
            StateStore(migration_directory)

    def test_schema_v1_multiple_terminal_events_reject_migration(
        self,
    ) -> None:
        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-ambiguous', 2, 'completed');
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-ambiguous', 1, 'completed', 'legacy-complete-1',
                    'runner', 'run_completed',
                    '2026-10-01T12:00:00+00:00', NULL, '[]'
                );
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-ambiguous', 2, 'completed', 'legacy-complete-2',
                    'runner', 'run_completed', 'not-a-time',
                    NULL, '[]'
                );
                PRAGMA user_version = 1;
                """
            )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "exactly one terminal audit event"
        ):
            StateStore(migration_directory)

    def test_schema_v1_rejects_contradictory_terminal_evidence(self) -> None:
        """Reject mismatched stage, actor, and timestamp migration evidence."""

        cases = (
            (
                "run_cancelled",
                "completed",
                "completed",
                "runner",
                "2026-11-01T12:00:00+00:00",
                RunLifecycleConflictError,
                "inconsistent terminal audit evidence",
            ),
            (
                "run_completed",
                "completed",
                "completed",
                "runner:attacker",
                "2026-11-01T12:00:00+00:00",
                RunLifecycleConflictError,
                "inconsistent terminal actor history",
            ),
            (
                "run_completed",
                "completed",
                "completed",
                "runner",
                (datetime.now(UTC) + timedelta(days=1)).isoformat(),
                InvalidRunEndTimeError,
                "future terminal timestamp",
            ),
        )
        for index, (
            event_type,
            event_stage,
            state_stage,
            end_actor,
            end_timestamp,
            error_type,
            error_message,
        ) in enumerate(cases):
            with self.subTest(event_type=event_type, end_actor=end_actor):
                temporary = tempfile.TemporaryDirectory()
                self.addCleanup(temporary.cleanup)
                migration_directory = Path(temporary.name) / "control"
                migration_directory.mkdir(mode=0o700)
                migration_database = migration_directory / "state.sqlite3"
                migration_database.touch(mode=0o600)
                with closing(sqlite3.connect(migration_database)) as database:
                    database.executescript(
                        """
                        CREATE TABLE run_state (
                            run_id TEXT PRIMARY KEY NOT NULL,
                            version INTEGER NOT NULL CHECK (version > 0),
                            stage TEXT NOT NULL
                        );
                        CREATE TABLE audit_events (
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
                        );
                        """
                    )
                    run_id = f"run-contradictory-{index}"
                    database.execute(
                        "INSERT INTO run_state VALUES (?, 2, ?)",
                        (run_id, state_stage),
                    )
                    database.execute(
                        """INSERT INTO audit_events VALUES (
                            ?, 1, 'ready', ?, 'runner', 'run_started',
                            '2026-11-01T11:00:00+00:00', NULL, '[]'
                        )""",
                        (run_id, f"start-{index}"),
                    )
                    database.execute(
                        """INSERT INTO audit_events VALUES (
                            ?, 2, ?, ?, ?, ?, ?, NULL, '[]'
                        )""",
                        (
                            run_id,
                            event_stage,
                            f"end-{index}",
                            end_actor,
                            event_type,
                            end_timestamp,
                        ),
                    )
                    database.execute("PRAGMA user_version = 1")
                    database.commit()

                with self.assertRaisesRegex(error_type, error_message):
                    StateStore(migration_directory)

    def test_schema_v1_migrates_terminal_audit_end_time(self) -> None:
        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-completed', 2, 'completed');
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-completed', 1, 'ready', 'legacy-start',
                    'runner', 'run_started',
                    '2026-11-01T11:00:00+00:00', NULL, '[]'
                );
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-completed', 2, 'completed', 'legacy-complete',
                    'runner', 'run_completed',
                    '2026-11-01T12:00:00+00:00', NULL, '[]'
                );
                PRAGMA user_version = 1;
                """
            )

        reopened = StateStore(migration_directory)
        state = reopened.get_state("run-completed")
        self.assertTrue(state.ended)
        self.assertFalse(state.resumable)
        self.assertEqual(
            state.ended_at,
            "2026-11-01T12:00:00+00:00",
        )
        with self.assertRaises(RawLogExpiredError):
            reopened.publish_raw(
                b"migrated completed raw",
                "run-completed",
                attempt_id="attempt-completed",
            )
        removed = reopened.cleanup_expired_raw_logs()
        self.assertEqual(removed, ())
        events = reopened.audit_events("run-completed")
        self.assertEqual(events[-1].command_id, "legacy-complete")
        self.assertEqual(events[-1].event_type, "run_ended")
        decisions_module._validate_decision_lifecycle(events, "run-completed", "runner")

    def test_schema_v1_terminal_without_trustworthy_time_rejects_migration(
        self,
    ) -> None:
        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-blocked', 2, 'completed');
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-blocked', 1, 'ready', 'legacy-start',
                    'runner', 'run_started',
                    '2026-11-01T11:00:00+00:00', NULL, '[]'
                );
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-blocked', 2, 'completed', 'legacy-complete',
                    'runner', 'run_completed', 'not-a-time',
                    NULL, '[]'
                );
                PRAGMA user_version = 1;
                """
            )

        with self.assertRaisesRegex(
            InvalidRunEndTimeError, "trustworthy terminal timestamp"
        ):
            StateStore(migration_directory)
        with closing(sqlite3.connect(migration_database)) as database:
            self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_schema_v1_migration_rejects_noncanonical_stage_values(self) -> None:
        """Migration preserves malformed evidence for explicit repair."""

        migration_temp = tempfile.TemporaryDirectory()
        self.addCleanup(migration_temp.cleanup)
        migration_directory = Path(migration_temp.name) / "control"
        migration_directory.mkdir(mode=0o700)
        migration_database = migration_directory / "state.sqlite3"
        migration_database.touch(mode=0o600)
        with closing(sqlite3.connect(migration_database)) as database:
            database.executescript(
                """
                CREATE TABLE run_state (
                    run_id TEXT PRIMARY KEY NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    stage TEXT NOT NULL
                );
                CREATE TABLE audit_events (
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
                );
                INSERT INTO run_state (run_id, version, stage)
                VALUES ('run-malformed', 1, ' READY ');
                INSERT INTO audit_events (
                    run_id, version, stage, command_id, actor,
                    event_type, timestamp, attempt_id, evidence
                ) VALUES (
                    'run-malformed', 1, ' READY ', 'legacy-start',
                    'runner', 'run_started',
                    '2026-11-01T12:00:00+00:00', NULL, '[]'
                );
                PRAGMA user_version = 1;
                """
            )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "canonical lowercase strings"
        ):
            StateStore(migration_directory)
        with closing(sqlite3.connect(migration_database)) as database:
            self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(
                database.execute(
                    "SELECT stage FROM run_state WHERE run_id = 'run-malformed'"
                ).fetchone()[0],
                " READY ",
            )

    def test_primary_checkout_identity_and_status_are_unchanged(self) -> None:
        root = Path(__file__).resolve().parents[1]
        before_status = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "status",
                "--porcelain=v1",
                "--untracked-files=all",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        before_head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

        self._start_run()
        digest = self._publish_raw()
        copy_path = self.artifact_directory / "disposable.raw"
        self.store.copy_raw(digest, copy_path, run_id="run-1")
        self.store.end_run(
            "run-1",
            ended_at=datetime.now(UTC) - timedelta(days=31),
        )
        self.store.cleanup_expired_raw_logs()

        after_status = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "status",
                "--porcelain=v1",
                "--untracked-files=all",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        after_head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        self.assertEqual(after_status, before_status)
        self.assertEqual(after_head, before_head)


if __name__ == "__main__":
    unittest.main()
