"""Controlled launch-intent and one-shot guard admission fixtures."""

import fcntl
import json
import os
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path
from contextlib import closing
from dataclasses import replace

from peach.launch_guard import LaunchGuard
from peach.supervisor import (
    Controller, LaunchIntent, LaunchRegistry, OwnershipError, ProcessIdentity,
)
from peach.workspace import WorkspaceError, WorktreeIdentity


class LaunchOwnershipTests(unittest.TestCase):
    """Exercise durable ownership without launching a role process."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.workspace = root / "workspace"
        self.workspace.mkdir()
        subprocess.run(["git", "init", "-q", str(self.workspace)], check=True)
        registry = root / "registry"
        registry.mkdir(mode=0o700)
        self.registry = LaunchRegistry(registry)
        self.identity = ProcessIdentity("host", "boot-a", 12, "start-a")
        self.intent = LaunchIntent("attempt", "scope", "coder", "fresh", "checkpoint")

    def prepare(self):
        """Create an intent, register its guard, and issue its permit."""
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace, self.identity)
        self.addCleanup(guard.close)
        guard.register(controller)
        return controller, guard, controller.issue_permit(self.intent.attempt)

    def test_duplicate_alias_and_durable_intent_block(self) -> None:
        alias = self.workspace.parent / "alias"
        alias.symlink_to(self.workspace, target_is_directory=True)
        controller = self.registry.acquire(self.workspace)
        with self.assertRaises(OwnershipError):
            self.registry.acquire(alias)
        controller.record_intent(self.intent)
        controller.close()
        with self.assertRaises(OwnershipError):
            LaunchRegistry(self.registry.directory).acquire(alias)

    def test_stale_revoked_and_replayed_permits(self) -> None:
        controller, guard, token = self.prepare()
        with self.assertRaises(OwnershipError):
            guard.admit_fixture("old", lambda: self.fail("launched"))
        controller.revoke(self.intent.attempt)
        with self.assertRaises(OwnershipError):
            guard.admit_fixture(token, lambda: self.fail("launched"))
        controller.close()
        with self.assertRaises(OwnershipError):
            self.registry.acquire(self.workspace)

    def test_permit_is_one_shot_and_identity_bound(self) -> None:
        controller, guard, token = self.prepare()
        for identity in (ProcessIdentity("other", "boot-a", 12, "start-a"),
                         ProcessIdentity("host", "boot-b", 12, "start-a"),
                         ProcessIdentity("host", "boot-a", 13, "start-a"),
                         ProcessIdentity("host", "boot-a", 12, "start-b")):
            with self.subTest(identity=identity), self.assertRaises(OwnershipError):
                LaunchGuard(self.registry, self.intent, controller.workspace, identity).admit_fixture(
                    token, lambda: self.fail("wrong guard"))
        self.assertEqual(guard.admit_fixture(token, lambda: "admitted"), "admitted")
        with self.assertRaises(OwnershipError):
            guard.admit_fixture(token, lambda: self.fail("replayed"))

    def test_process_ownership_is_bound_and_durable(self) -> None:
        _, guard, token = self.prepare()
        with self.assertRaises(OwnershipError):
            guard.record_process(self.identity, 12, 12)
        guard.admit_fixture(token, lambda: None)
        process = ProcessIdentity("host", "boot-a", 42, "start-process")
        with self.assertRaises(ValueError):
            guard.record_process(ProcessIdentity("host", "old-boot", 42,
                                                 "start-process"), 40, 41)
        guard.record_process(process, 40, 41)
        with self.registry._connect() as db:
            row = db.execute("SELECT process FROM intents WHERE attempt=?",
                             ("attempt",)).fetchone()
        self.assertEqual(json.loads(row[0]), {
            "identity": {"host": "host", "boot": "boot-a", "pid": 42,
                         "start_time": "start-process"},
            "containment": "scope", "process_group": 40, "session": 41,
        })
        with self.assertRaises(OwnershipError):
            guard.record_process(process, 40, 41)

    def test_action_failure_consumes_permit(self) -> None:
        _, guard, token = self.prepare()
        def fail():
            raise RuntimeError("uncertain action")
        with self.assertRaises(RuntimeError):
            guard.admit_fixture(token, fail)
        with self.assertRaises(OwnershipError):
            guard.admit_fixture(token, lambda: None)

    def test_revoke_serializes_with_admission(self) -> None:
        controller, guard, token = self.prepare()
        entered = threading.Event()
        release = threading.Event()
        result = []
        def action():
            entered.set()
            self.assertTrue(release.wait(5))
        def admit():
            guard.admit_fixture(token, action)
        def revoke():
            try:
                controller.revoke("attempt")
            except OwnershipError:
                result.append("consumed")
        runner = threading.Thread(target=admit)
        runner.start()
        self.assertTrue(entered.wait(5))
        fencer = threading.Thread(target=revoke)
        fencer.start()
        release.set()
        runner.join(5)
        fencer.join(5)
        self.assertFalse(runner.is_alive())
        self.assertFalse(fencer.is_alive())
        self.assertEqual(result, ["consumed"])

    def test_controller_close_waits_for_inflight_mutator(self) -> None:
        controller = self.registry.acquire(self.workspace)
        entered = threading.Event()
        release = threading.Event()
        closed = threading.Event()
        original_verify = WorktreeIdentity.verify

        def pause_verify(identity):
            original_verify(identity)
            if identity == controller.workspace:
                entered.set()
                self.assertTrue(release.wait(5))

        outcome = []

        def record():
            try:
                controller.record_intent(self.intent)
                outcome.append("recorded")
            except BaseException as exc:
                outcome.append(exc)

        def close():
            controller.close()
            closed.set()

        with patch.object(WorktreeIdentity, "verify", pause_verify):
            writer = threading.Thread(target=record)
            writer.start()
            self.assertTrue(entered.wait(5))
            closer = threading.Thread(target=close)
            closer.start()
            self.assertFalse(closed.wait(0.05))
            release.set()
            writer.join(5)
            closer.join(5)
        self.assertEqual(outcome, ["recorded"])
        self.assertTrue(closed.is_set())
        with self.assertRaises(OwnershipError):
            controller.revoke(self.intent.attempt)

    def _assert_close_waits_for_mutator(self, controller, mutator) -> None:
        """Require close to wait for a controller operation already in flight."""
        entered = threading.Event()
        release = threading.Event()
        closed = threading.Event()
        outcome = []
        original_verify = WorktreeIdentity.verify

        def pause_verify(identity):
            original_verify(identity)
            if identity == controller.workspace and not entered.is_set():
                entered.set()
                self.assertTrue(release.wait(5))

        def run_mutator():
            try:
                mutator()
                outcome.append("completed")
            except BaseException as exc:
                outcome.append(exc)

        with patch.object(WorktreeIdentity, "verify", pause_verify):
            worker = threading.Thread(target=run_mutator)
            worker.start()
            self.assertTrue(entered.wait(5))
            closer = threading.Thread(target=lambda: (controller.close(), closed.set()))
            closer.start()
            self.assertFalse(closed.wait(0.05))
            release.set()
            worker.join(5)
            closer.join(5)
        self.assertEqual(outcome, ["completed"])
        self.assertTrue(closed.is_set())

    def test_controller_close_waits_for_permit_issue(self) -> None:
        controller = self.registry.acquire(self.workspace)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace,
                            self.identity)
        guard.register(controller)
        self.addCleanup(guard.close)
        self._assert_close_waits_for_mutator(
            controller, lambda: controller.issue_permit(self.intent.attempt)
        )
        with self.assertRaises(OwnershipError):
            controller.issue_permit(self.intent.attempt)

    def test_controller_close_waits_for_permit_revocation(self) -> None:
        controller, _, _ = self.prepare()
        self._assert_close_waits_for_mutator(
            controller, lambda: controller.revoke(self.intent.attempt)
        )
        with self.assertRaises(OwnershipError):
            controller.revoke(self.intent.attempt)

    def test_guard_retains_workspace_and_common_locks_after_controller_close(self) -> None:
        controller, guard, token = self.prepare()
        common = os.open(controller.workspace.common_dir.path,
                         os.O_DIRECTORY | os.O_NOFOLLOW)
        self.addCleanup(os.close, common)
        controller.close()
        self.assertEqual(guard.admit_fixture(token, lambda: "still-owned"),
                         "still-owned")
        with self.assertRaises(BlockingIOError):
            fcntl.flock(common, fcntl.LOCK_EX | fcntl.LOCK_NB)
        guard.close()
        fcntl.flock(common, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_workspace_replacement_after_sql_admission_blocks_action(self) -> None:
        controller, guard, token = self.prepare()
        original_verify = WorktreeIdentity.verify
        replaced = False
        action_calls = []

        def replace_after_verify(identity):
            nonlocal replaced
            original_verify(identity)
            if identity == guard.workspace and not replaced:
                replaced = True
                moved = self.workspace.parent / "race-moved"
                self.workspace.rename(moved)
                self.workspace.mkdir()
                subprocess.run(["git", "init", "-q", str(self.workspace)], check=True)

        with patch.object(WorktreeIdentity, "verify", replace_after_verify):
            with self.assertRaises((WorkspaceError, OSError)):
                guard.admit_fixture(token, lambda: action_calls.append("ran"))
        self.assertEqual(action_calls, [])
        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?", ("attempt",)
            ).fetchone()[0]
        self.assertIn(state, ("issued", "consumed"))
        controller.close()

    def test_workspace_replacement_during_action_is_detected_afterward(self) -> None:
        _, guard, token = self.prepare()

        def replace_workspace():
            moved = self.workspace.parent / "action-moved"
            self.workspace.rename(moved)
            self.workspace.mkdir()
            subprocess.run(["git", "init", "-q", str(self.workspace)], check=True)
            return "action-ran"

        with self.assertRaises((WorkspaceError, OSError)):
            guard.admit_fixture(token, replace_workspace)

    def test_full_intent_and_workspace_binding_at_each_stage(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        wrong_workspace = self.workspace.parent / "other"
        wrong_workspace.mkdir()
        subprocess.run(["git", "init", "-q", str(wrong_workspace)], check=True)
        wrong_identity = WorktreeIdentity.inspect(wrong_workspace)
        variants = [replace(self.intent, **{field: "wrong"})
                    for field in ("attempt", "containment", "role", "mode", "checkpoint")]
        for intent in variants:
            with self.subTest(stage="register", intent=intent), self.assertRaises(OwnershipError):
                LaunchGuard(self.registry, intent, controller.workspace, self.identity).register(controller)
        with self.assertRaises(OwnershipError):
            LaunchGuard(self.registry, self.intent, wrong_identity, self.identity).register(controller)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace, self.identity)
        self.addCleanup(guard.close)
        guard.register(controller)
        token = controller.issue_permit(self.intent.attempt)
        for intent in variants:
            bad = LaunchGuard(self.registry, intent, controller.workspace, self.identity)
            with self.subTest(stage="admit", intent=intent), self.assertRaises(OwnershipError):
                bad.admit_fixture(token, lambda: self.fail("incorrect intent admitted"))
        with self.assertRaises(OwnershipError):
            LaunchGuard(self.registry, self.intent, wrong_identity, self.identity).admit_fixture(
                token, lambda: self.fail("incorrect workspace admitted"))
        guard.admit_fixture(token, lambda: None)
        for intent in variants:
            with self.subTest(stage="record", intent=intent), self.assertRaises(OwnershipError):
                LaunchGuard(self.registry, intent, controller.workspace, self.identity).record_process(
                    self.identity, 12, 12)
        with self.assertRaises(OwnershipError):
            LaunchGuard(self.registry, self.intent, wrong_identity, self.identity).record_process(
                self.identity, 12, 12)
        guard.record_process(self.identity, 12, 12)

    def test_containment_identity_is_unique_across_workspaces(self) -> None:
        first = self.registry.acquire(self.workspace)
        first.record_intent(self.intent)
        first.close()
        other = self.workspace.parent / "other"
        other.mkdir()
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        with self.registry.acquire(other) as second:
            with self.assertRaises(OwnershipError):
                second.record_intent(replace(self.intent, attempt="other-attempt"))

    def test_revoke_rejects_moved_or_replaced_workspace(self) -> None:
        controller, guard, token = self.prepare()
        moved = self.workspace.parent / "moved"
        self.workspace.rename(moved)
        self.workspace.mkdir()
        subprocess.run(["git", "init", "-q", str(self.workspace)], check=True)
        with self.assertRaises((WorkspaceError, OSError)):
            controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            state = db.execute("SELECT permit_state FROM intents").fetchone()[0]
        self.assertEqual(state, "issued")
        with self.assertRaises((WorkspaceError, OSError)):
            guard.admit_fixture(token, lambda: self.fail("moved workspace admitted"))

    def test_sibling_worktrees_share_common_git_lock_and_unresolved_intent(self) -> None:
        subprocess.run(["git", "-C", str(self.workspace), "-c", "user.name=Fixture",
                        "-c", "user.email=fixture@example.test", "commit", "-q",
                        "--allow-empty", "-m", "fixture"], check=True)
        sibling = self.workspace.parent / "sibling"
        subprocess.run(["git", "-C", str(self.workspace), "worktree", "add", "-q",
                        "--detach", str(sibling)], check=True)
        first = self.registry.acquire(self.workspace)
        self.addCleanup(first.close)
        with self.assertRaises(OwnershipError):
            self.registry.acquire(sibling)
        first.record_intent(self.intent)
        first.close()
        with self.assertRaises(OwnershipError):
            self.registry.acquire(sibling)

    def test_common_git_lock_interoperates_with_workspace_lock(self) -> None:
        common = WorktreeIdentity.inspect(self.workspace).common_dir.path
        descriptor = os.open(common, os.O_DIRECTORY | os.O_NOFOLLOW)
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with self.assertRaises(OwnershipError):
            self.registry.acquire(self.workspace)
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        with self.registry.acquire(self.workspace):
            with self.assertRaises(BlockingIOError):
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_close_releases_workspace_before_common_git_lock(self) -> None:
        controller = self.registry.acquire(self.workspace)
        close_entered = threading.Event()
        continue_close = threading.Event()
        original_release = Controller._release_workspace_lock
        sibling_result = []

        def pause_after_workspace_unlock(instance):
            original_release(instance)
            if instance is controller:
                close_entered.set()
                self.assertTrue(continue_close.wait(5))

        def acquire_sibling():
            try:
                self.registry.acquire(self.workspace).close()
                sibling_result.append("acquired")
            except OwnershipError:
                sibling_result.append("blocked")

        with patch.object(Controller, "_release_workspace_lock",
                          pause_after_workspace_unlock):
            closer = threading.Thread(target=controller.close)
            closer.start()
            self.assertTrue(close_entered.wait(5))
            sibling = threading.Thread(target=acquire_sibling)
            sibling.start()
            sibling.join(5)
            self.assertFalse(sibling.is_alive())
            self.assertEqual(sibling_result, ["blocked"])
            continue_close.set()
            closer.join(5)
        self.assertFalse(closer.is_alive())
        with self.registry.acquire(self.workspace):
            pass

    def test_incompatible_existing_registry_schema_is_rejected(self) -> None:
        registry = self.registry.directory.parent / "old-registry"
        registry.mkdir(mode=0o700)
        database = registry / "ownership.sqlite3"
        with closing(sqlite3.connect(database)) as db:
            db.execute("CREATE TABLE intents (attempt TEXT PRIMARY KEY)")
            db.commit()
        with self.assertRaises(OwnershipError):
            LaunchRegistry(registry)

    def test_invalid_process_identity(self) -> None:
        for pid in (0, -1, True):
            with self.subTest(pid=pid), self.assertRaises(ValueError):
                ProcessIdentity("host", "boot", pid, "start")


if __name__ == "__main__":
    unittest.main()
