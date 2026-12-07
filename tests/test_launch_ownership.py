"""Controlled launch-intent and one-shot guard admission fixtures."""

import fcntl
import hashlib
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path
from contextlib import closing
from dataclasses import asdict, replace

from peach.launch_guard import LaunchGuard
from peach.supervisor import (
    ContainmentBinding, Controller, LaunchIntent, LaunchRegistry,
    OwnershipError, ProcessIdentity, _parse_permit_binding_snapshot,
    workspace_values,
)
from peach.workspace import WorkspaceError, WorktreeIdentity


class FixtureLaunchGuard(LaunchGuard):
    """Test-only guard supporting callback admission and process fixtures."""

    def __init__(self, registry, intent, workspace, identity):
        super().__init__(registry, intent, workspace, identity)

    def record_process(self, identity: ProcessIdentity, process_group: int,
                       session: int) -> None:
        """Persist fixture process ownership after admission, without signaling it.

        The identity must include the observed host, boot, PID and start time.
        A record alone does not establish containment or authorize recovery.
        """
        if (not isinstance(identity, ProcessIdentity)
                or identity.host != self.identity.host
                or identity.boot != self.identity.boot
                or type(process_group) is not int or process_group <= 0
                or type(session) is not int or session <= 0):
            raise ValueError("Invalid process ownership evidence")
        document = json.dumps(
            {"identity": asdict(identity), "containment": self.intent.containment,
             "process_group": process_group,
             "session": session}, sort_keys=True
        )
        with self._lifecycle_lock:
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                result = db.execute(
                    "UPDATE intents SET process=? WHERE " + self._WHERE_BINDING +
                    "AND guard=? AND permit_state='consumed' AND process IS NULL",
                    (document, *self._binding(),
                     json.dumps(asdict(self.identity), sort_keys=True)),
                )
                if result.rowcount != 1:
                    raise OwnershipError("Process ownership cannot be recorded")
                self._binding()
                db.commit()
            self._binding()

    def admit_fixture(self, permit, action):
        """Exercise one-shot permit fencing around a disposable test callback."""
        with self._lifecycle_lock:
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                binding = self._binding()
                guard = json.dumps(asdict(self.identity), sort_keys=True)
                evidence = db.execute(
                    "SELECT unit, expected_cgroup, reported_cgroup, host, boot, "
                    "sandbox_identity, permit_binding, revoked_from, "
                    "revocation_anomaly "
                    "FROM intents WHERE "
                    + self._WHERE_BINDING
                    + "AND guard=? AND permit=? AND permit_state='issued' "
                    + "AND revoked_from IS NULL AND revocation_anomaly IS NULL",
                    (*binding, guard, permit),
                ).fetchone()
                if evidence is None:
                    db.rollback()
                    raise OwnershipError("Stale or invalid launch permit")
                try:
                    (unit, expected_cgroup, reported_cgroup, host, boot,
                     sandbox_identity, permit_binding, revoked_from,
                     revocation_anomaly) = evidence
                    if (unit is None or expected_cgroup is None
                            or reported_cgroup is None or host is None
                            or boot is None or sandbox_identity is None
                            or not sandbox_identity.startswith("fixture:")
                            or revoked_from is not None
                            or revocation_anomaly is not None
                            or reported_cgroup != expected_cgroup):
                        raise ValueError("Incomplete fixture containment evidence")
                    if not isinstance(permit_binding, str):
                        raise ValueError("Missing fixture permit binding snapshot")
                    snapshot = _parse_permit_binding_snapshot(permit_binding)
                    snapshot_keys = {
                        "unit", "expected_cgroup", "reported_cgroup",
                        "host", "boot", "sandbox_identity",
                    }
                    if (not isinstance(snapshot, dict)
                            or set(snapshot) != snapshot_keys):
                        raise ValueError("Malformed fixture permit binding snapshot")
                    if snapshot != {
                            "unit": unit,
                            "expected_cgroup": expected_cgroup,
                            "reported_cgroup": reported_cgroup,
                            "host": host,
                            "boot": boot,
                            "sandbox_identity": sandbox_identity,
                    }:
                        raise ValueError("Fixture containment evidence changed after issuance")
                    ContainmentBinding(
                        unit,
                        expected_cgroup,
                        host,
                        boot,
                        sandbox_identity,
                        reported_cgroup,
                    )
                    current = ProcessIdentity.current()
                    if host != current.host or boot != current.boot:
                        raise ValueError("Fixture containment host or boot changed")
                except (RecursionError, ValueError, TypeError,
                        OwnershipError) as exc:
                    db.rollback()
                    raise OwnershipError(
                        "Fixture containment evidence changed or is incomplete"
                    ) from exc
                result = db.execute(
                    "UPDATE intents SET permit_state='consumed', permit=NULL WHERE "
                    + self._WHERE_BINDING
                    + "AND guard=? AND permit=? AND permit_state='issued' "
                    + "AND revoked_from IS NULL AND revocation_anomaly IS NULL",
                    (*binding, guard, permit),
                )
                if result.rowcount != 1:
                    db.rollback()
                    raise OwnershipError("Stale or invalid launch permit")
                self._binding()
                db.commit()
            self._binding()
            try:
                result = action()
            except BaseException:
                try:
                    self._binding()
                except Exception as identity_error:
                    raise OwnershipError(
                        "Workspace identity changed during failed fixture action"
                    ) from identity_error
                raise
            self._binding()
            return result


def fixture_bind_containment(controller: Controller, attempt: str,
                             binding: ContainmentBinding) -> None:
    """Persist synthetic containment evidence under the test lifecycle lock."""
    with controller._lifecycle_lock:
        controller._require_open()
        controller.workspace.verify()
        if not binding.sandbox_identity.startswith("fixture:"):
            raise OwnershipError("Only fixture sandbox identities may bind")
        if binding.reported_cgroup is not None:
            raise OwnershipError("Containment binding already reports a cgroup")
        current = ProcessIdentity.current()
        if binding.host != current.host or binding.boot != current.boot:
            raise OwnershipError("Containment binding host or boot does not match")
        with controller.registry._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            controller.workspace.verify()
            result = db.execute(
                "UPDATE intents SET unit=?, expected_cgroup=?, "
                "reported_cgroup=NULL, host=?, boot=?, sandbox_identity=? "
                "WHERE attempt=? AND root_path=? AND root_device=? "
                "AND root_inode=? AND git_path=? AND git_device=? "
                "AND git_inode=? AND common_path=? AND common_device=? "
                "AND common_inode=? AND guard IS NOT NULL "
                "AND permit_state='pending' AND revocation_anomaly IS NULL "
                "AND unit IS NULL "
                "AND expected_cgroup IS NULL AND reported_cgroup IS NULL "
                "AND host IS NULL AND boot IS NULL "
                "AND sandbox_identity IS NULL",
                (binding.unit, binding.expected_cgroup, binding.host,
                 binding.boot, binding.sandbox_identity, attempt,
                 *workspace_values(controller.workspace)),
            )
            if result.rowcount != 1:
                db.rollback()
                raise OwnershipError("Containment binding is invalid or permit started")
            controller.workspace.verify()
            db.commit()


def fixture_report_containment(controller: Controller, attempt: str,
                               reported_cgroup: str) -> None:
    """Record synthetic systemd cgroup evidence for a fixture attempt."""
    with controller._lifecycle_lock:
        controller._require_open()
        controller.workspace.verify()
        if (not isinstance(reported_cgroup, str)
                or not reported_cgroup.startswith("/")
                or ".." in Path(reported_cgroup).parts
                or "\n" in reported_cgroup):
            raise OwnershipError("Reported cgroup is invalid")
        with controller.registry._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT unit, expected_cgroup, host, boot, sandbox_identity "
                "FROM intents WHERE attempt=? AND root_path=? "
                "AND root_device=? AND root_inode=? AND git_path=? "
                "AND git_device=? AND git_inode=? AND common_path=? "
                "AND common_device=? AND common_inode=? "
                "AND guard IS NOT NULL AND permit_state='pending' "
                "AND revocation_anomaly IS NULL",
                (attempt, *workspace_values(controller.workspace)),
            ).fetchone()
            if row is None:
                db.rollback()
                raise OwnershipError("Containment binding cannot be reported")
            unit, expected_cgroup, host, boot, sandbox_identity = row
            if (unit is None or expected_cgroup is None or host is None
                    or boot is None or sandbox_identity is None):
                db.rollback()
                raise OwnershipError("Containment binding is incomplete")
            if not sandbox_identity.startswith("fixture:"):
                db.rollback()
                raise OwnershipError("Only fixture containment reports may be recorded")
            if reported_cgroup != expected_cgroup:
                db.rollback()
                raise OwnershipError("Reported cgroup differs from expected cgroup")
            current = ProcessIdentity.current()
            if host != current.host or boot != current.boot:
                db.rollback()
                raise OwnershipError("Containment binding host or boot changed")
            result = db.execute(
                "UPDATE intents SET reported_cgroup=? "
                "WHERE attempt=? AND unit=? AND expected_cgroup=? "
                "AND host=? AND boot=? AND sandbox_identity=? "
                "AND permit_state='pending' AND reported_cgroup IS NULL",
                (reported_cgroup, attempt, unit, expected_cgroup,
                 host, boot, sandbox_identity),
            )
            if result.rowcount != 1:
                db.rollback()
                raise OwnershipError("Containment report could not be persisted")
            controller.workspace.verify()
            db.commit()


def fixture_issue_permit(controller: Controller, attempt: str) -> str:
    """Issue a synthetic permit while holding the test controller lifecycle lock."""
    with controller._lifecycle_lock:
        controller._require_open()
        controller.workspace.verify()
        token = secrets.token_hex(32)
        with controller.registry._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            controller.workspace.verify()
            row = db.execute(
                "SELECT unit, expected_cgroup, reported_cgroup, host, boot, "
                "sandbox_identity, permit, permit_binding, revoked_from, "
                "revocation_anomaly "
                "FROM intents WHERE attempt=? "
                "AND root_path=? AND root_device=? AND root_inode=? "
                "AND git_path=? AND git_device=? AND git_inode=? "
                "AND common_path=? AND common_device=? AND common_inode=? "
                "AND guard IS NOT NULL AND permit_state='pending'",
                (attempt, *workspace_values(controller.workspace)),
            ).fetchone()
            if row is None:
                db.rollback()
                raise OwnershipError("Guard absent or permit already issued")
            (unit, expected_cgroup, reported_cgroup, host, boot,
             sandbox_identity, existing_permit,
             existing_permit_binding, revoked_from, revocation_anomaly) = row
            if (unit is None or expected_cgroup is None
                    or reported_cgroup is None or host is None
                    or boot is None or sandbox_identity is None):
                db.rollback()
                raise OwnershipError("Exact containment binding is incomplete")
            if existing_permit is not None or existing_permit_binding is not None:
                db.rollback()
                raise OwnershipError(
                    "Unexpected existing fixture permit or permit binding")
            if revoked_from is not None:
                db.rollback()
                raise OwnershipError(
                    "Unexpected existing fixture revocation origin")
            if revocation_anomaly is not None:
                db.rollback()
                raise OwnershipError(
                    "Unexpected existing fixture revocation anomaly")
            if not sandbox_identity.startswith("fixture:"):
                db.rollback()
                raise OwnershipError("Only fixture permits may be issued")
            if reported_cgroup != expected_cgroup:
                db.rollback()
                raise OwnershipError("Reported cgroup differs from expected cgroup")
            current = ProcessIdentity.current()
            if host != current.host or boot != current.boot:
                db.rollback()
                raise OwnershipError("Containment binding host or boot changed")
            snapshot = json.dumps({
                "unit": unit,
                "expected_cgroup": expected_cgroup,
                "reported_cgroup": reported_cgroup,
                "host": host,
                "boot": boot,
                "sandbox_identity": sandbox_identity,
            }, sort_keys=True)
            result = db.execute(
                "UPDATE intents SET permit=?, permit_state='issued', "
                "permit_binding=?, revoked_from=NULL WHERE "
                "attempt=? AND root_path=? AND root_device=? AND root_inode=? "
                "AND git_path=? AND git_device=? AND git_inode=? "
                "AND common_path=? AND common_device=? AND common_inode=? "
                "AND guard IS NOT NULL AND permit_state='pending' "
                "AND permit IS NULL AND permit_binding IS NULL "
                "AND revocation_anomaly IS NULL AND revoked_from IS NULL "
                "AND unit=? AND expected_cgroup=? "
                "AND reported_cgroup=? AND host=? AND boot=? "
                "AND sandbox_identity=?",
                (token, snapshot, attempt, *workspace_values(controller.workspace),
                 unit, expected_cgroup, reported_cgroup, host, boot,
                 sandbox_identity),
            )
            if result.rowcount != 1:
                db.rollback()
                raise OwnershipError("Guard absent or permit already issued")
            controller.workspace.verify()
            db.commit()
        return token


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
        self.identity = ProcessIdentity.current()
        self.intent = LaunchIntent(
            run_id="run",
            attempt="attempt",
            containment="scope",
            role="coder",
            mode="fresh",
            checkpoint="checkpoint",
        )

    def fixture_binding(self) -> ContainmentBinding:
        """Build exact synthetic containment evidence for ownership fixtures."""
        current = ProcessIdentity.current()
        return ContainmentBinding(
            "peach-attempt.scope",
            "/sys/fs/cgroup/peach/attempt",
            current.host,
            current.boot,
            "fixture:no-product-sandbox",
        )

    def bind_fixture_containment(self, controller: Controller) -> ContainmentBinding:
        """Publish and report synthetic cgroup evidence before a fixture permit."""
        binding = self.fixture_binding()
        fixture_bind_containment(controller, self.intent.attempt, binding)
        fixture_report_containment(
            controller,
            self.intent.attempt, binding.expected_cgroup)
        return binding

    def prepare(self):
        """Create an intent, register its guard, and issue its permit."""
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        guard = FixtureLaunchGuard(self.registry, self.intent, controller.workspace, self.identity)
        self.addCleanup(guard.close)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        return controller, guard, fixture_issue_permit(
            controller, self.intent.attempt)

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

    def test_registry_database_replacement_is_rejected_without_redirecting_write(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)

        replacement_directory = self.workspace.parent / "replacement-registry"
        replacement_directory.mkdir(mode=0o700)
        replacement = LaunchRegistry(replacement_directory)
        self.addCleanup(replacement.close)
        staged = self.registry.directory / "replacement.sqlite3"
        staged.write_bytes(replacement.database.read_bytes())
        staged.chmod(0o600)
        preserved = self.registry.directory / "preserved.sqlite3"
        self.registry.database.replace(preserved)
        staged.replace(self.registry.database)

        next_intent = replace(self.intent, attempt="replacement-write",
                              containment="replacement-scope")
        with self.assertRaisesRegex(OwnershipError, "database identity changed"):
            controller.record_intent(next_intent)

        with closing(sqlite3.connect(preserved)) as db:
            attempts = db.execute("SELECT attempt FROM intents").fetchall()
        with closing(sqlite3.connect(self.registry.database)) as db:
            replacement_attempts = db.execute(
                "SELECT attempt FROM intents").fetchall()
        self.assertEqual(attempts, [(self.intent.attempt,)])
        self.assertEqual(replacement_attempts, [])
        controller.close()
        self.registry.close()
        replacement.close()
        with self.assertRaisesRegex(
                OwnershipError, "differs from its authority record"):
            LaunchRegistry(self.registry.directory)

    def test_midtransaction_database_replacement_rolls_back_and_blocks_reopen(self) -> None:
        controller, _, _ = self.prepare()

        replacement_directory = self.workspace.parent / "midtransaction-registry"
        replacement_directory.mkdir(mode=0o700)
        replacement = LaunchRegistry(replacement_directory)
        self.addCleanup(replacement.close)
        staged = self.registry.directory / "midtransaction.sqlite3"
        staged.write_bytes(replacement.database.read_bytes())
        staged.chmod(0o600)
        preserved = self.registry.directory / "preserved-midtransaction.sqlite3"
        original_binding_check = controller._verify_mutation_binding
        binding_checks = 0

        def replace_before_commit() -> None:
            nonlocal binding_checks
            original_binding_check()
            binding_checks += 1
            if binding_checks == 3:
                self.registry.database.replace(preserved)
                staged.replace(self.registry.database)

        controller._verify_mutation_binding = replace_before_commit
        with self.assertRaisesRegex(
                OwnershipError, "database identity changed"):
            controller.revoke(self.intent.attempt)

        with closing(sqlite3.connect(preserved)) as db:
            preserved_attempts = db.execute(
                "SELECT attempt FROM intents ORDER BY attempt",
            ).fetchall()
        with closing(sqlite3.connect(self.registry.database)) as db:
            replacement_attempts = db.execute(
                "SELECT attempt FROM intents",
            ).fetchall()
        with closing(sqlite3.connect(preserved)) as db:
            preserved_state = db.execute(
                "SELECT permit_state, permit FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(preserved_attempts, [(self.intent.attempt,)])
        self.assertEqual(preserved_state[0], "issued")
        self.assertIsNotNone(preserved_state[1])
        self.assertEqual(replacement_attempts, [])

        controller.close()
        self.registry.close()
        replacement.close()
        with self.assertRaisesRegex(
                OwnershipError, "differs from its authority record"):
            LaunchRegistry(self.registry.directory)

    def test_registry_database_mode_change_is_rejected(self) -> None:
        original_mode = self.registry.database.stat().st_mode & 0o777
        self.registry.database.chmod(0o644)
        try:
            with self.assertRaisesRegex(OwnershipError, "database file is not private"):
                with self.registry._connect():
                    self.fail("database mode change was accepted")
        finally:
            self.registry.database.chmod(original_mode)

    def test_registry_schema_change_is_rejected_on_next_transaction(self) -> None:
        with closing(sqlite3.connect(self.registry.database)) as db:
            db.execute("ALTER TABLE intents ADD COLUMN unexpected TEXT")
            db.commit()

        with self.assertRaisesRegex(OwnershipError, "schema does not match"):
            with self.registry._connect():
                self.fail("runtime schema change was accepted")

    def test_registry_connection_and_cursor_cannot_escape_context(self) -> None:
        with self.registry._connect() as db:
            cursor = db.execute("SELECT 1")

        with self.assertRaisesRegex(OwnershipError, "outside its transaction"):
            db.execute("SELECT 1")
        with self.assertRaisesRegex(OwnershipError, "outside its transaction"):
            cursor.fetchone()

    def test_wrong_thread_rollback_does_not_cancel_owner_transaction(self) -> None:
        with self.registry._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            errors = []

            def try_rollback() -> None:
                try:
                    db.rollback()
                except OwnershipError as exc:
                    errors.append(str(exc))

            worker = threading.Thread(target=try_rollback)
            worker.start()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [
                "Launch registry handle is outside its transaction",
            ])
            self.assertTrue(db.in_transaction)
            self.assertEqual(db.execute("SELECT 1").fetchone(), (1,))
            db.commit()
            self.assertFalse(db.in_transaction)

    def test_active_registry_handle_rejects_forked_and_double_forked_use(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        original_payload = json.dumps(asdict(self.intent), sort_keys=True)

        for double_fork in (False, True):
            read_fd, write_fd = os.pipe()
            with self.registry._connect() as db:
                db.execute("BEGIN")
                cursor = db.execute("SELECT attempt FROM intents")
                child = os.fork()
                if child == 0:
                    os.close(read_fd)
                    if double_fork:
                        grandchild = os.fork()
                        if grandchild != 0:
                            os._exit(0)
                    results = []
                    operations = (
                        ("execute", lambda: db.execute(
                            "UPDATE intents SET payload='forked-write' "
                            "WHERE attempt=?", (self.intent.attempt,))),
                        ("commit", db.commit),
                        ("rollback", db.rollback),
                        ("cursor", cursor.fetchone),
                    )
                    for name, operation in operations:
                        try:
                            operation()
                        except OwnershipError:
                            results.append((name, "rejected"))
                        except BaseException as exc:
                            results.append((name, type(exc).__name__))
                        else:
                            results.append((name, "accepted"))
                    os.write(write_fd, (json.dumps(results) + "\n").encode())
                    os._exit(0 if all(result[1] == "rejected"
                                      for result in results) else 1)

                os.close(write_fd)
                _, status = os.waitpid(child, 0)
                with os.fdopen(read_fd, "rb") as stream:
                    results = json.loads(stream.readline())
            self.assertTrue(os.WIFEXITED(status))
            self.assertEqual(os.WEXITSTATUS(status), 0)
            self.assertEqual(results, [
                ["execute", "rejected"], ["commit", "rejected"],
                ["rollback", "rejected"], ["cursor", "rejected"],
            ])

        with self.registry._connect() as db:
            payload = db.execute(
                "SELECT payload FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(payload, original_payload)

    def test_cross_registry_guard_registration_is_rejected(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        other_directory = self.workspace.parent / "other-registry"
        other_directory.mkdir(mode=0o700)
        other_registry = LaunchRegistry(other_directory)
        guard = FixtureLaunchGuard(
            other_registry, self.intent, controller.workspace, self.identity,
        )
        self.addCleanup(guard.close)

        with self.assertRaisesRegex(OwnershipError, "registries differ"):
            guard.register(controller)
        with self.registry._connect() as db:
            registered = db.execute(
                "SELECT guard FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        with other_registry._connect() as db:
            rows = db.execute("SELECT attempt FROM intents").fetchall()
        self.assertIsNone(registered)
        self.assertEqual(rows, [])

    def test_unlocked_guard_descriptors_block_fixture_callback(self) -> None:
        controller, guard, token = self.prepare()
        fcntl.flock(guard._workspace_fd, fcntl.LOCK_UN)
        fcntl.flock(guard._common_fd, fcntl.LOCK_UN)
        callback_calls = []

        with self.assertRaisesRegex(OwnershipError, "no longer holds"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))

        self.assertEqual(callback_calls, [])
        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(state, "issued")

    def test_lock_path_replacement_during_verification_blocks_intent_write(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        replacement_fds = []
        original_verify = LaunchRegistry._verify_exclusive_flock
        replaced = False

        def close_replacement_fds() -> None:
            for descriptor in replacement_fds:
                os.close(descriptor)

        self.addCleanup(close_replacement_fds)

        def replace_then_verify(fd, path, flags, description, expected_identity):
            nonlocal replaced
            if description == "workspace" and not replaced:
                replaced = True
                path.unlink()
                replacement_fd = os.open(
                    path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600,
                )
                replacement_fds.append(replacement_fd)
                fcntl.flock(replacement_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return original_verify(fd, path, flags, description, expected_identity)

        with patch.object(LaunchRegistry, "_verify_exclusive_flock",
                          staticmethod(replace_then_verify)):
            with self.assertRaisesRegex(OwnershipError, "identity changed"):
                controller.record_intent(self.intent)

        with self.registry._connect() as db:
            rows = db.execute("SELECT attempt FROM intents").fetchall()
        self.assertEqual(rows, [])

    def test_record_intent_rechecks_lock_after_initial_validation(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        original_verify = self.registry._verify_controller_acquisition
        lock_path = self.registry.directory / (
            hashlib.sha256(os.fsencode(controller.workspace.root.path)).hexdigest()
            + ".lock"
        )
        replacement_fds = []
        replaced = False

        def close_replacement_fds() -> None:
            for descriptor in replacement_fds:
                os.close(descriptor)

        self.addCleanup(close_replacement_fds)

        def verify_then_replace(*args):
            nonlocal replaced
            result = original_verify(*args)
            if not replaced:
                replaced = True
                lock_path.rename(lock_path.with_name(lock_path.name + ".old"))
                descriptor = os.open(
                    lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600,
                )
                replacement_fds.append(descriptor)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return result

        self.registry._verify_controller_acquisition = verify_then_replace
        try:
            with self.assertRaisesRegex(OwnershipError, "lock file identity changed"):
                controller.record_intent(self.intent)
        finally:
            self.registry._verify_controller_acquisition = original_verify

        with self.registry._connect() as db:
            rows = db.execute("SELECT attempt FROM intents").fetchall()
        self.assertEqual(rows, [])

    def test_postcommit_lock_loss_raises_and_keeps_intent_unresolved(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        original_verify = self.registry._verify_controller_acquisition
        lock_path = self.registry.directory / (
            hashlib.sha256(os.fsencode(controller.workspace.root.path)).hexdigest()
            + ".lock"
        )
        replacement_fds = []
        verification_count = 0

        def close_replacement_fds() -> None:
            for descriptor in replacement_fds:
                os.close(descriptor)

        self.addCleanup(close_replacement_fds)

        def verify_then_replace_on_commit_check(*args):
            nonlocal verification_count
            result = original_verify(*args)
            verification_count += 1
            if verification_count == 4:
                lock_path.rename(lock_path.with_name(lock_path.name + ".old"))
                descriptor = os.open(
                    lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600,
                )
                replacement_fds.append(descriptor)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return result

        self.registry._verify_controller_acquisition = (
            verify_then_replace_on_commit_check
        )
        try:
            with self.assertRaisesRegex(OwnershipError, "lock file identity changed"):
                controller.record_intent(self.intent)
        finally:
            self.registry._verify_controller_acquisition = original_verify

        with self.registry._connect() as db:
            row = db.execute(
                "SELECT permit_state, permit FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(row, ("pending", None))

    def test_postcommit_workspace_loss_raises_and_keeps_intent_unresolved(self) -> None:
        source = self.workspace.parent / "workspace-source"
        linked_workspace = self.workspace.parent / "workspace-linked"
        source.mkdir()
        subprocess.run(["git", "init", "-q", str(source)], check=True)
        subprocess.run(
            ["git", "-C", str(source), "-c", "user.name=Test",
             "-c", "user.email=test@example.invalid", "commit", "--allow-empty",
             "-m", "initial"],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(source), "worktree", "add", "-q",
             str(linked_workspace), "HEAD"],
            check=True,
        )
        controller = self.registry.acquire(linked_workspace)
        self.addCleanup(controller.close)
        original_binding_check = controller._verify_mutation_binding
        binding_checks = 0
        moved_workspace = linked_workspace.with_name("workspace-linked-moved")

        def replace_after_commit_check() -> None:
            nonlocal binding_checks
            original_binding_check()
            binding_checks += 1
            if binding_checks == 3:
                linked_workspace.rename(moved_workspace)
                linked_workspace.mkdir()
                subprocess.run(
                    ["git", "init", "-q", str(linked_workspace)], check=True,
                )

        controller._verify_mutation_binding = replace_after_commit_check
        with self.assertRaisesRegex(
                WorkspaceError, "Recorded worktree identity changed"):
            controller.record_intent(self.intent)

        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(state, "pending")

    def test_postcommit_revoke_workspace_loss_keeps_revocation_evidence(self) -> None:
        source = self.workspace.parent / "revoke-workspace-source"
        linked_workspace = self.workspace.parent / "revoke-workspace-linked"
        source.mkdir()
        subprocess.run(["git", "init", "-q", str(source)], check=True)
        subprocess.run(
            ["git", "-C", str(source), "-c", "user.name=Test",
             "-c", "user.email=test@example.invalid", "commit", "--allow-empty",
             "-m", "initial"],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(source), "worktree", "add", "-q",
             str(linked_workspace), "HEAD"],
            check=True,
        )
        controller = self.registry.acquire(linked_workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        guard = FixtureLaunchGuard(
            self.registry, self.intent, controller.workspace, self.identity,
        )
        self.addCleanup(guard.close)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        fixture_issue_permit(controller, self.intent.attempt)

        original_binding_check = controller._verify_mutation_binding
        binding_checks = 0
        moved_workspace = linked_workspace.with_name(
            "revoke-workspace-linked-moved",
        )

        def replace_before_commit() -> None:
            nonlocal binding_checks
            original_binding_check()
            binding_checks += 1
            if binding_checks == 3:
                linked_workspace.rename(moved_workspace)
                linked_workspace.mkdir()
                subprocess.run(
                    ["git", "init", "-q", str(linked_workspace)], check=True,
                )

        controller._verify_mutation_binding = replace_before_commit
        with self.assertRaisesRegex(
                WorkspaceError, "Recorded worktree identity changed"):
            controller.revoke(self.intent.attempt)

        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from FROM intents "
                "WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual((state, permit, revoked_from), ("revoked", None, "issued"))

    def test_revoke_lock_loss_before_mutation_rolls_back(self) -> None:
        controller, _, _ = self.prepare()
        original_verify = self.registry._verify_controller_acquisition
        lock_path = self.registry.directory / (
            hashlib.sha256(os.fsencode(controller.workspace.root.path)).hexdigest()
            + ".lock"
        )
        replacement_fds = []
        replaced = False

        def close_replacement_fds() -> None:
            for descriptor in replacement_fds:
                os.close(descriptor)

        self.addCleanup(close_replacement_fds)

        def verify_then_replace(*args):
            nonlocal replaced
            result = original_verify(*args)
            if not replaced:
                replaced = True
                lock_path.rename(lock_path.with_name(lock_path.name + ".old"))
                descriptor = os.open(
                    lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600,
                )
                replacement_fds.append(descriptor)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return result

        self.registry._verify_controller_acquisition = verify_then_replace
        try:
            with self.assertRaisesRegex(OwnershipError, "lock file identity changed"):
                controller.revoke(self.intent.attempt)
        finally:
            self.registry._verify_controller_acquisition = original_verify

        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(state, "issued")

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

    def test_fixture_admission_rejects_changed_containment_evidence(self) -> None:
        controller, guard, token = self.prepare()
        callback_calls = []
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET reported_cgroup=? WHERE attempt=?",
                ("/sys/fs/cgroup/peach/changed", self.intent.attempt),
            )
        with self.assertRaisesRegex(
                OwnershipError, "Fixture containment evidence changed"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])
        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(state, "issued")

    def test_fixture_admission_rejects_duplicate_snapshot_keys(self) -> None:
        controller, guard, token = self.prepare()
        callback_calls = []
        duplicate = (
            '{"unit":"peach-attempt.scope","unit":"peach-attempt.scope",'
            '"expected_cgroup":"/sys/fs/cgroup/peach/attempt",'
            '"reported_cgroup":"/sys/fs/cgroup/peach/attempt",'
            '"host":"host","boot":"boot-a",'
            '"sandbox_identity":"fixture:no-product-sandbox"}'
        )
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_binding=? WHERE attempt=?",
                (duplicate, self.intent.attempt),
            )
        with self.assertRaisesRegex(
                OwnershipError, "Fixture containment evidence changed"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])
        with self.registry._connect() as db:
            state, permit, permit_binding = db.execute(
                "SELECT permit_state, permit, permit_binding "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "issued")
        self.assertEqual(permit, token)
        self.assertEqual(permit_binding, duplicate)

    def test_fixture_admission_rejects_revocation_origin(self) -> None:
        controller, guard, token = self.prepare()
        callback_calls = []
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET revoked_from=? WHERE attempt=?",
                ("pending", self.intent.attempt),
            )
        with self.assertRaisesRegex(
                OwnershipError, "Stale or invalid launch permit"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])
        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "issued")
        self.assertEqual(permit, token)
        self.assertEqual(revoked_from, "pending")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)

    def test_recovery_revokes_permit_with_original_guard_still_alive(self) -> None:
        controller, guard, token = self.prepare()
        controller.close()
        reopened = LaunchRegistry(self.registry.directory)
        reopened.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        reopened.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        observation = reopened.observe_unresolved(self.intent.attempt)
        self.assertEqual(observation.permit_state, "revoked")
        self.assertEqual(observation.revoked_from, "issued")
        self.assertIsNotNone(observation.binding)
        self.assertIsNotNone(observation.permit_binding)
        self.assertEqual(observation.binding.unit, "peach-attempt.scope")
        self.assertFalse(observation.reattachment_allowed)
        with self.assertRaisesRegex(
                OwnershipError, "Production reattachment is disabled"):
            reopened.authorize_reattachment(
                self.intent.attempt, self.workspace)
        with self.assertRaises(OwnershipError):
            guard.admit_fixture(token, lambda: self.fail("revoked guard launched"))
        guard.close()
        with self.assertRaisesRegex(OwnershipError, "unresolved"):
            reopened.acquire(self.workspace)

    def test_recovery_postcommit_workspace_loss_preserves_revocation(self) -> None:
        controller, guard, _ = self.prepare()
        controller.close()
        guard.close()
        reopened = LaunchRegistry(self.registry.directory)
        self.addCleanup(reopened.close)
        original_verify = WorktreeIdentity.verify
        verify_calls = 0
        moved_workspace = self.workspace.with_name("workspace-before-recovery-replace")

        def replace_after_precommit_verify(identity) -> None:
            nonlocal verify_calls
            original_verify(identity)
            verify_calls += 1
            if verify_calls == 2:
                self.workspace.rename(moved_workspace)
                self.workspace.mkdir()
                subprocess.run(
                    ["git", "init", "-q", str(self.workspace)], check=True,
                )

        with patch.object(WorktreeIdentity, "verify", replace_after_precommit_verify):
            with self.assertRaisesRegex(
                    WorkspaceError, "Recorded worktree identity changed"):
                reopened.revoke_unconsumed_on_recovery(
                    self.intent.attempt, self.workspace,
                )

        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from FROM intents "
                "WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual((state, permit, revoked_from), ("revoked", None, "issued"))

    def test_controller_revocation_preserves_inconsistent_origin(self) -> None:
        controller, guard, token = self.prepare()
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET revoked_from=? WHERE attempt=?",
                ("pending", self.intent.attempt),
            )
        controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertEqual(revoked_from, "pending")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)

    def test_recovery_revocation_preserves_inconsistent_origin(self) -> None:
        controller, guard, token = self.prepare()
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET revoked_from=? WHERE attempt=?",
                ("pending", self.intent.attempt),
            )
        controller.close()
        reopened = LaunchRegistry(self.registry.directory)
        reopened.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertEqual(revoked_from, "pending")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            reopened.observe_unresolved(self.intent.attempt)

    def test_revocation_marks_origin_that_matches_corrupt_issued_state(self) -> None:
        for recovery in (False, True):
            with self.subTest(recovery=recovery):
                controller, _, _ = self.prepare()
                with self.registry._connect() as db:
                    db.execute(
                        "UPDATE intents SET revoked_from='issued' WHERE attempt=?",
                        (self.intent.attempt,),
                    )
                if recovery:
                    controller.close()
                    registry = LaunchRegistry(self.registry.directory)
                    registry.revoke_unconsumed_on_recovery(
                        self.intent.attempt, self.workspace)
                else:
                    registry = self.registry
                    controller.revoke(self.intent.attempt)
                with self.registry._connect() as db:
                    state, permit, origin, anomaly = db.execute(
                        "SELECT permit_state, permit, revoked_from, "
                        "revocation_anomaly FROM intents WHERE attempt=?",
                        (self.intent.attempt,),
                    ).fetchone()
                self.assertEqual(state, "revoked")
                self.assertIsNone(permit)
                self.assertEqual(origin, "issued")
                self.assertIn("preexisting-revocation-origin", anomaly)
                with self.assertRaisesRegex(
                        OwnershipError, "Invalid ownership evidence"):
                    registry.observe_unresolved(self.intent.attempt)
                self.doCleanups()
                self.setUp()

    def test_repeated_revocation_rejects_invalid_snapshot_without_changes(self) -> None:
        for recovery in (False, True):
            with self.subTest(recovery=recovery):
                controller, _, _ = self.prepare()
                if recovery:
                    controller.close()
                    registry = LaunchRegistry(self.registry.directory)
                    registry.revoke_unconsumed_on_recovery(
                        self.intent.attempt, self.workspace)
                else:
                    registry = self.registry
                    controller.revoke(self.intent.attempt)
                with self.registry._connect() as db:
                    db.execute(
                        "UPDATE intents SET permit_binding=? WHERE attempt=?",
                        ("{malformed", self.intent.attempt),
                    )
                with self.assertRaisesRegex(OwnershipError, "inconsistent"):
                    if recovery:
                        registry.revoke_unconsumed_on_recovery(
                            self.intent.attempt, self.workspace)
                    else:
                        controller.revoke(self.intent.attempt)
                with self.registry._connect() as db:
                    state, permit, snapshot, origin, anomaly = db.execute(
                        "SELECT permit_state, permit, permit_binding, "
                        "revoked_from, revocation_anomaly "
                        "FROM intents WHERE attempt=?",
                        (self.intent.attempt,),
                    ).fetchone()
                self.assertEqual(state, "revoked")
                self.assertIsNone(permit)
                self.assertEqual(snapshot, "{malformed")
                self.assertEqual(origin, "issued")
                self.assertIsNone(anomaly)
                with self.assertRaisesRegex(
                        OwnershipError, "Invalid ownership evidence"):
                    registry.observe_unresolved(self.intent.attempt)
                self.doCleanups()
                self.setUp()

    def test_recovery_revocation_fences_corrupt_pending_permit_and_preserves_evidence(
            self) -> None:
        controller, guard, token = self.prepare()
        stale_snapshot = '{"stale":"fixture evidence"}'
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_state='pending', permit_binding=? "
                "WHERE attempt=?",
                (stale_snapshot, self.intent.attempt),
            )
        controller.close()
        reopened = LaunchRegistry(self.registry.directory)
        reopened.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        with self.registry._connect() as db:
            state, permit, snapshot, origin, anomaly = db.execute(
                "SELECT permit_state, permit, permit_binding, revoked_from, "
                "revocation_anomaly FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertEqual(snapshot, stale_snapshot)
        self.assertEqual(origin, "pending")
        self.assertIn("pending-record-had-permit", anomaly)
        self.assertIn("pending-record-had-permit-snapshot", anomaly)
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            reopened.observe_unresolved(self.intent.attempt)
        with self.assertRaises(OwnershipError):
            guard.admit_fixture(token, lambda: self.fail("corrupt permit admitted"))

    def test_partial_containment_binding_observation_is_unresolved(self) -> None:
        controller, _, _ = self.prepare()
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET expected_cgroup=NULL, reported_cgroup=NULL, "
                "host=NULL, boot=NULL, sandbox_identity=NULL "
                "WHERE attempt=?",
                (self.intent.attempt,),
            )
        with self.assertRaisesRegex(OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)
        controller.close()

    def test_recovery_never_revokes_a_consumed_permit(self) -> None:
        controller, guard, token = self.prepare()
        guard.admit_fixture(token, lambda: None)
        controller.close()
        with self.assertRaisesRegex(OwnershipError, "cannot be revoked"):
            self.registry.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        observation = self.registry.observe_unresolved(self.intent.attempt)
        self.assertEqual(observation.permit_state, "consumed")
        self.assertIsNotNone(observation.permit_binding)

    def test_recovery_reports_admission_that_won_the_race(self) -> None:
        controller, guard, token = self.prepare()
        entered = threading.Event()
        release = threading.Event()

        def action() -> None:
            entered.set()
            self.assertTrue(release.wait(5))

        worker = threading.Thread(target=guard.admit_fixture, args=(token, action))
        worker.start()
        try:
            self.assertTrue(entered.wait(5))
            controller.close()
            with self.assertRaisesRegex(OwnershipError, "cannot be revoked"):
                self.registry.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        finally:
            release.set()
            worker.join(timeout=5)
        self.assertFalse(worker.is_alive())

    def test_recovery_rejects_different_workspace(self) -> None:
        _, guard, token = self.prepare()
        other = self.workspace.parent / "other"
        other.mkdir()
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        with self.assertRaisesRegex(OwnershipError, "does not match"):
            self.registry.revoke_unconsumed_on_recovery(self.intent.attempt, other)
        self.assertEqual(guard.admit_fixture(token, lambda: "admitted"), "admitted")

    def test_repeated_controller_revocation_rejects_retainted_permit(self) -> None:
        controller, guard, token = self.prepare()
        controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit=? WHERE attempt=?",
                (token, self.intent.attempt),
            )
        with self.assertRaisesRegex(
                OwnershipError, "Attempt cannot be fenced"):
            controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertEqual(permit, token)
        self.assertEqual(revoked_from, "issued")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)

    def test_repeated_recovery_revocation_rejects_retainted_permit(self) -> None:
        controller, guard, token = self.prepare()
        controller.close()
        reopened = LaunchRegistry(self.registry.directory)
        reopened.revoke_unconsumed_on_recovery(self.intent.attempt, self.workspace)
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit=? WHERE attempt=?",
                (token, self.intent.attempt),
            )
        with self.assertRaisesRegex(
                OwnershipError, "Attempt cannot be revoked"):
            reopened.revoke_unconsumed_on_recovery(
                self.intent.attempt, self.workspace)
        with self.registry._connect() as db:
            state, permit, revoked_from = db.execute(
                "SELECT permit_state, permit, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertEqual(permit, token)
        self.assertEqual(revoked_from, "issued")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            reopened.observe_unresolved(self.intent.attempt)

    def test_permit_is_one_shot_and_identity_bound(self) -> None:
        controller, guard, token = self.prepare()
        for identity in (replace(self.identity, host="other"),
                         replace(self.identity, boot="other-boot"),
                         replace(self.identity, pid=self.identity.pid + 1),
                         replace(self.identity, start_time="other-start")):
            with self.subTest(identity=identity), self.assertRaises(OwnershipError):
                FixtureLaunchGuard(self.registry, self.intent, controller.workspace, identity).admit_fixture(
                    token, lambda: self.fail("wrong guard"))
        self.assertEqual(guard.admit_fixture(token, lambda: "admitted"), "admitted")
        with self.assertRaises(OwnershipError):
            guard.admit_fixture(token, lambda: self.fail("replayed"))

    def test_process_ownership_is_bound_and_durable(self) -> None:
        _, guard, token = self.prepare()
        with self.assertRaises(OwnershipError):
            guard.record_process(self.identity, 12, 12)
        guard.admit_fixture(token, lambda: None)
        process = ProcessIdentity(
            self.identity.host, self.identity.boot, 42, "start-process")
        with self.assertRaises(ValueError):
            guard.record_process(ProcessIdentity(
                self.identity.host, "old-boot", 42, "start-process"), 40, 41)
        guard.record_process(process, 40, 41)
        with self.registry._connect() as db:
            row = db.execute("SELECT process FROM intents WHERE attempt=?",
                             ("attempt",)).fetchone()
        self.assertEqual(json.loads(row[0]), {
            "identity": asdict(process),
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

    def test_production_scope_launch_fails_closed_without_isolated_broker(self) -> None:
        controller, guard, token = self.prepare()
        with self.assertRaisesRegex(OwnershipError, "isolated system service broker"):
            guard.launch_scoped(token, ["/usr/bin/true"], "peach-attempt.scope")
        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(state, "issued")

    def test_inherited_guard_cannot_register_or_close_after_fork(self) -> None:
        controller = self.registry.acquire(self.workspace)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace)
        read_fd, write_fd = os.pipe()
        child = os.fork()
        if child == 0:
            os.close(read_fd)
            results = []
            for label, action in (
                    ("register", lambda: guard.register(controller)),
                    ("close", guard.close)):
                try:
                    action()
                except OwnershipError:
                    results.append((label, "rejected"))
                except BaseException as exc:
                    results.append((label, type(exc).__name__))
                else:
                    results.append((label, "accepted"))
            os.write(write_fd, (json.dumps(results) + "\n").encode("ascii"))
            os._exit(0 if all(result[1] == "rejected" for result in results)
                     else 1)
        os.close(write_fd)
        with os.fdopen(read_fd, "rb") as stream:
            report = stream.readline()
        _, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)
        self.assertEqual(json.loads(report), [
            ["register", "rejected"], ["close", "rejected"],
        ])

        guard.register(controller)
        self.assertEqual(guard._binding()[0], self.intent.attempt)
        guard.close()
        controller.close()

    def test_forked_controllers_cannot_mutate_or_release_parent_state(self) -> None:
        controller, guard, permit = self.prepare()
        unregistered_guard = LaunchGuard(
            self.registry, self.intent, controller.workspace)
        fork_intent = replace(
            self.intent, attempt="forked-attempt", containment="forked-scope")
        self.assertEqual(controller.owner_identity, ProcessIdentity.current())
        with self.assertRaises(AttributeError):
            controller.owner_identity = ProcessIdentity.current()

        def probe_controller(label: str, report_fd: int) -> None:
            results = []
            operations = (
                ("revoke", lambda: controller.revoke(self.intent.attempt)),
                ("record", lambda: controller.record_intent(fork_intent)),
                ("register", lambda: controller.register_guard(
                    unregistered_guard)),
                ("issue", lambda: controller.issue_permit(self.intent.attempt)),
                ("construct_empty", lambda: Controller(
                    self.registry, controller.workspace, -1, -1,
                    ProcessIdentity.current())),
                ("construct_inherited", lambda: Controller(
                    self.registry, controller.workspace, controller._lock_fd,
                    controller._common_fd, ProcessIdentity.current())),
                ("close", controller.close),
            )
            for name, operation in operations:
                try:
                    operation()
                except OwnershipError:
                    results.append((name, "rejected"))
                except BaseException as exc:
                    results.append((name, type(exc).__name__))
                else:
                    results.append((name, "accepted"))
            payload = {"process": label, "operations": results}
            os.write(report_fd, (json.dumps(payload) + "\n").encode("ascii"))

        read_fd, write_fd = os.pipe()
        child = os.fork()
        if child == 0:
            os.close(read_fd)
            probe_controller("fork-child", write_fd)
            grandchild = os.fork()
            if grandchild != 0:
                os._exit(0)
            probe_controller("double-fork-grandchild", write_fd)
            os._exit(0)

        os.close(write_fd)
        with os.fdopen(read_fd, "rb") as stream:
            reports = [json.loads(line) for line in stream]
        _, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)
        self.assertEqual({report["process"] for report in reports}, {
            "fork-child", "double-fork-grandchild",
        })
        for report in reports:
            self.assertEqual(report["operations"], [
                ["revoke", "rejected"],
                ["record", "rejected"],
                ["register", "rejected"],
                ["issue", "rejected"],
                ["construct_empty", "rejected"],
                ["construct_inherited", "rejected"],
                ["close", "rejected"],
            ])
        self.assertEqual(guard._binding()[0], self.intent.attempt)
        with self.registry._connect() as db:
            state, stored_permit, stored_guard = db.execute(
                "SELECT permit_state, permit, guard FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
            child_attempt = db.execute(
                "SELECT 1 FROM intents WHERE attempt=?",
                (fork_intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "issued")
        self.assertEqual(stored_permit, permit)
        self.assertEqual(stored_guard, json.dumps(
            asdict(guard.identity), sort_keys=True))
        self.assertIsNone(child_attempt)
        controller._require_open()
        guard.close()
        controller.close()

    def test_controller_requires_acquisition_capability_and_owned_locks(self) -> None:
        controller = self.registry.acquire(self.workspace)
        owner = ProcessIdentity.current()
        other_registry_dir = self.workspace.parent / "other-registry"
        other_registry_dir.mkdir(mode=0o700)
        other_registry = LaunchRegistry(other_registry_dir)
        other_workspace = self.workspace.parent / "other-workspace"
        other_workspace.mkdir()
        subprocess.run(["git", "init", "-q", str(other_workspace)], check=True)
        other_identity = WorktreeIdentity.inspect(other_workspace)

        constructor_inputs = (
            (self.registry, controller.workspace, -1, -1),
            (other_registry, controller.workspace, -1, -1),
            (self.registry, other_identity, -1, -1),
            (self.registry, controller.workspace,
             controller._lock_fd, controller._common_fd),
        )
        for registry, workspace, lock_fd, common_fd in constructor_inputs:
            with self.subTest(registry=registry is self.registry,
                              workspace=workspace == controller.workspace,
                              lock_fd=lock_fd):
                with self.assertRaisesRegex(
                        OwnershipError, "LaunchRegistry.acquire"):
                    Controller(registry, workspace, lock_fd, common_fd, owner)
        with self.assertRaisesRegex(OwnershipError, "LaunchRegistry.acquire"):
            Controller(
                self.registry, controller.workspace, controller._lock_fd,
                controller._common_fd, owner, _acquisition=object())
        with self.assertRaisesRegex(OwnershipError, "LaunchRegistry.acquire"):
            Controller(
                self.registry, controller.workspace, controller._lock_fd,
                controller._common_fd, owner,
                _acquisition=controller._acquisition_proof)

        original_workspace = controller.workspace
        controller.workspace = other_identity
        with self.assertRaises(OwnershipError):
            controller.record_intent(self.intent)
        controller.workspace = original_workspace

        original_registry = controller.registry
        controller.registry = other_registry
        with self.assertRaises(OwnershipError):
            controller.record_intent(self.intent)
        controller.registry = original_registry

        original_lock_fd = controller._lock_fd
        controller._lock_fd = -1
        with self.assertRaises(OwnershipError):
            controller.record_intent(self.intent)
        controller._lock_fd = original_lock_fd

        for descriptor_name in ("_lock_fd", "_common_fd"):
            descriptor = getattr(controller, descriptor_name)
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            try:
                with self.assertRaises(OwnershipError):
                    controller.record_intent(self.intent)
            finally:
                fcntl.flock(
                    descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with self.registry._connect() as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone())
        controller.close()

    def test_forked_and_double_forked_guards_cannot_launch_as_parent(self) -> None:
        controller = self.registry.acquire(self.workspace)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        token = fixture_issue_permit(controller, self.intent.attempt)

        def probe_inherited_guard(label: str, report_fd: int) -> None:
            outcomes = []
            for operation, action in (
                    ("binding", guard._binding),
                    ("launch", lambda: guard.launch_scoped(
                        token, ["/usr/bin/true"], "peach-attempt.scope")),
                    ("close", guard.close)):
                try:
                    action()
                except OwnershipError:
                    outcomes.append((operation, "rejected"))
                except BaseException as exc:
                    outcomes.append((operation, type(exc).__name__))
                else:
                    outcomes.append((operation, "accepted"))
            record = {"process": label, "operations": outcomes}
            os.write(report_fd, (json.dumps(record) + "\n").encode("ascii"))

        read_fd, write_fd = os.pipe()
        child = os.fork()
        if child == 0:
            os.close(read_fd)
            probe_inherited_guard("fork-child", write_fd)
            grandchild = os.fork()
            if grandchild != 0:
                os._exit(0)
            probe_inherited_guard("double-fork-grandchild", write_fd)
            os._exit(0)

        os.close(write_fd)
        with os.fdopen(read_fd, "rb") as stream:
            reports = [json.loads(line) for line in stream]
        _, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)
        self.assertEqual({report["process"] for report in reports}, {
            "fork-child", "double-fork-grandchild",
        })
        for report in reports:
            self.assertEqual(report["operations"], [
                ["binding", "rejected"],
                ["launch", "rejected"],
                ["close", "rejected"],
            ])
        self.assertEqual(guard._binding()[0], self.intent.attempt)
        with self.registry._connect() as db:
            state, stored_permit = db.execute(
                "SELECT permit_state, permit FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "issued")
        self.assertEqual(stored_permit, token)
        guard.close()
        controller.close()

    def test_guard_lock_descriptors_are_closed_across_reexec(self) -> None:
        controller = self.registry.acquire(self.workspace)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace)
        guard.register(controller)
        descriptor_numbers = (guard._workspace_fd, guard._common_fd)
        self.assertTrue(all(not os.get_inheritable(fd)
                            for fd in descriptor_numbers))

        child = os.fork()
        if child == 0:
            code = (
                "import os, sys\n"
                "for value in sys.argv[1:]:\n"
                "    try:\n"
                "        os.fstat(int(value))\n"
                "    except OSError:\n"
                "        continue\n"
                "    raise SystemExit(41)\n"
            )
            os.execv(sys.executable, [
                sys.executable, "-c", code,
                *(str(fd) for fd in descriptor_numbers),
            ])
        _, status = os.waitpid(child, 0)
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)
        self.assertEqual(guard._binding()[0], self.intent.attempt)
        guard.close()
        controller.close()

    def test_deep_snapshot_observation_and_admission_fail_closed(self) -> None:
        controller, guard, token = self.prepare()
        deep_snapshot = '{"value":' + "[" * 1000 + "0" + "]" * 1000 + "}"
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_binding=? WHERE attempt=?",
                (deep_snapshot, self.intent.attempt),
            )

        with self.assertRaisesRegex(OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)
        callback_calls = []
        with self.assertRaisesRegex(
                OwnershipError, "Fixture containment evidence changed"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])
        with self.registry._connect() as db:
            state, permit = db.execute(
                "SELECT permit_state, permit FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "issued")
        self.assertEqual(permit, token)

        controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            state, permit, retained, anomaly = db.execute(
                "SELECT permit_state, permit, permit_binding, "
                "revocation_anomaly FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertEqual(retained, deep_snapshot)
        self.assertIn("issued-record-had-invalid-snapshot", anomaly)
        with self.assertRaisesRegex(OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)
        guard.close()
        controller.close()

    def test_permit_snapshot_parser_bounds_size_and_nesting(self) -> None:
        binding = self.fixture_binding()
        valid = json.dumps({
            "unit": binding.unit,
            "expected_cgroup": binding.expected_cgroup,
            "reported_cgroup": binding.expected_cgroup,
            "host": binding.host,
            "boot": binding.boot,
            "sandbox_identity": binding.sandbox_identity,
        }, sort_keys=True)
        invalid_snapshots = (
            valid + " " * 20_000,
            '{"value":' + "[" * 1000 + "0" + "]" * 1000 + "}",
        )
        for snapshot in invalid_snapshots:
            with self.subTest(length=len(snapshot)):
                with self.assertRaises(ValueError):
                    _parse_permit_binding_snapshot(snapshot)

    def test_recovery_revocation_fences_deep_snapshot(self) -> None:
        controller, _, _ = self.prepare()
        deep_snapshot = '{"value":' + "[" * 1000 + "0" + "]" * 1000 + "}"
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_binding=? WHERE attempt=?",
                (deep_snapshot, self.intent.attempt),
            )
        controller.close()
        reopened = LaunchRegistry(self.registry.directory)
        reopened.revoke_unconsumed_on_recovery(
            self.intent.attempt, self.workspace)
        with self.registry._connect() as db:
            state, permit, retained, anomaly = db.execute(
                "SELECT permit_state, permit, permit_binding, "
                "revocation_anomaly FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertEqual(retained, deep_snapshot)
        self.assertIn("issued-record-had-invalid-snapshot", anomaly)
        with self.assertRaisesRegex(OwnershipError, "Invalid ownership evidence"):
            reopened.observe_unresolved(self.intent.attempt)

    def test_permit_requires_complete_containment_binding(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        guard = LaunchGuard(
            self.registry, self.intent, controller.workspace)
        self.addCleanup(guard.close)
        guard.register(controller)
        with self.assertRaisesRegex(OwnershipError, "Exact containment binding"):
            fixture_issue_permit(controller, self.intent.attempt)
        with self.assertRaisesRegex(
                OwnershipError, "Production permit issuance is disabled"):
            controller.issue_permit(self.intent.attempt)

        binding = self.fixture_binding()
        fixture_bind_containment(controller, self.intent.attempt, binding)
        with self.assertRaisesRegex(OwnershipError, "differs"):
            fixture_report_containment(
                controller,
                self.intent.attempt, "/sys/fs/cgroup/peach/other")
        fixture_report_containment(
            controller,
            self.intent.attempt, binding.expected_cgroup)
        permit = fixture_issue_permit(controller, self.intent.attempt)
        self.assertTrue(permit)

    def test_fixture_issuance_preserves_existing_permit_snapshot(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        guard = LaunchGuard(
            self.registry, self.intent, controller.workspace)
        self.addCleanup(guard.close)
        guard.register(controller)
        binding = self.fixture_binding()
        fixture_bind_containment(controller, self.intent.attempt, binding)
        fixture_report_containment(
            controller, self.intent.attempt, binding.expected_cgroup)

        stale = json.dumps({
            "unit": "peach-stale.scope",
            "expected_cgroup": "/sys/fs/cgroup/peach/stale",
            "reported_cgroup": "/sys/fs/cgroup/peach/stale",
            "host": "host",
            "boot": "boot-a",
            "sandbox_identity": "fixture:stale",
        }, sort_keys=True)
        for existing in ("{malformed", stale):
            with self.subTest(existing=existing):
                with self.registry._connect() as db:
                    db.execute(
                        "UPDATE intents SET permit=NULL, permit_binding=? "
                        "WHERE attempt=?",
                        (existing, self.intent.attempt),
                    )
                with self.assertRaisesRegex(
                        OwnershipError,
                        "Unexpected existing fixture permit or permit binding"):
                    fixture_issue_permit(controller, self.intent.attempt)
                with self.registry._connect() as db:
                    state, permit, permit_binding = db.execute(
                        "SELECT permit_state, permit, permit_binding "
                        "FROM intents WHERE attempt=?",
                        (self.intent.attempt,),
                    ).fetchone()
                self.assertEqual(state, "pending")
                self.assertIsNone(permit)
                self.assertEqual(permit_binding, existing)
                with self.assertRaisesRegex(
                        OwnershipError, "Invalid ownership evidence"):
                    self.registry.observe_unresolved(self.intent.attempt)

    def test_recovery_observation_rejects_invalid_issued_snapshot(self) -> None:
        controller, guard, token = self.prepare()
        with self.registry._connect() as db:
            original = db.execute(
                "SELECT permit_binding FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        mismatched = json.dumps({
            "unit": "peach-attempt.scope",
            "expected_cgroup": "/sys/fs/cgroup/peach/changed",
            "reported_cgroup": "/sys/fs/cgroup/peach/changed",
            "host": "host",
            "boot": "boot-a",
            "sandbox_identity": "fixture:no-product-sandbox",
        }, sort_keys=True)
        callback_calls = []
        for snapshot in (None, "{malformed", mismatched):
            with self.subTest(snapshot=snapshot):
                with self.registry._connect() as db:
                    db.execute(
                        "UPDATE intents SET permit_binding=? WHERE attempt=?",
                        (snapshot, self.intent.attempt),
                    )
                with self.assertRaisesRegex(
                        OwnershipError, "Invalid ownership evidence"):
                    self.registry.observe_unresolved(self.intent.attempt)
                with self.assertRaisesRegex(
                        OwnershipError,
                        "Fixture containment evidence changed or is incomplete"):
                    guard.admit_fixture(
                        token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_binding=? WHERE attempt=?",
                (original, self.intent.attempt),
            )
        controller.close()

    def test_revoked_issued_permit_retains_missing_snapshot_evidence(self) -> None:
        controller, guard, token = self.prepare()
        callback_calls = []
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_binding=NULL WHERE attempt=?",
                (self.intent.attempt,),
            )
        controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            state, permit, permit_binding, revoked_from = db.execute(
                "SELECT permit_state, permit, permit_binding, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertIsNone(permit_binding)
        self.assertEqual(revoked_from, "issued")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)
        with self.assertRaisesRegex(
                OwnershipError, "Stale or invalid launch permit"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])

    def test_revoked_issued_permit_retains_malformed_snapshot_evidence(self) -> None:
        controller, guard, token = self.prepare()
        callback_calls = []
        with self.registry._connect() as db:
            db.execute(
                "UPDATE intents SET permit_binding=? WHERE attempt=?",
                ("{malformed", self.intent.attempt),
            )
        controller.revoke(self.intent.attempt)
        with self.registry._connect() as db:
            state, permit, permit_binding, revoked_from = db.execute(
                "SELECT permit_state, permit, permit_binding, revoked_from "
                "FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()
        self.assertEqual(state, "revoked")
        self.assertIsNone(permit)
        self.assertEqual(permit_binding, "{malformed")
        self.assertEqual(revoked_from, "issued")
        with self.assertRaisesRegex(
                OwnershipError, "Invalid ownership evidence"):
            self.registry.observe_unresolved(self.intent.attempt)
        with self.assertRaisesRegex(
                OwnershipError, "Stale or invalid launch permit"):
            guard.admit_fixture(token, lambda: callback_calls.append("ran"))
        self.assertEqual(callback_calls, [])

    def test_containment_binding_cannot_be_rebound_or_replayed(self) -> None:
        controller, guard, token = self.prepare()
        binding = self.fixture_binding()
        with self.assertRaisesRegex(OwnershipError, "invalid or permit started"):
            fixture_bind_containment(controller, self.intent.attempt, binding)
        with self.assertRaisesRegex(OwnershipError, "cannot be reported"):
            fixture_report_containment(
                controller,
                self.intent.attempt, binding.expected_cgroup)
        with self.assertRaisesRegex(OwnershipError, "isolated system service broker"):
            guard.launch_scoped(token, ["/usr/bin/true"], "peach-attempt.scope")

    def test_denied_production_launch_preserves_work_and_blocks_next_writer(self) -> None:
        controller = self.registry.acquire(self.workspace)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        permit = fixture_issue_permit(controller, self.intent.attempt)
        retained = self.workspace / "retained-work.txt"
        retained.write_text("partial work", encoding="utf-8")
        real_popen = subprocess.Popen

        def reject_role_command(command, *args, **kwargs):
            if command == ["/usr/bin/true"]:
                raise AssertionError("unexpected role launch")
            return real_popen(command, *args, **kwargs)

        with patch("subprocess.Popen", side_effect=reject_role_command):
            with self.assertRaises(OwnershipError):
                guard.launch_scoped(permit, ["/usr/bin/true"], "peach-attempt.scope")
        guard.close()
        controller.close()
        self.assertEqual(retained.read_text(encoding="utf-8"), "partial work")
        with self.assertRaisesRegex(OwnershipError, "unresolved"):
            self.registry.acquire(self.workspace)

    def test_nonfixture_guard_identity_must_match_current_process(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        with self.assertRaisesRegex(OwnershipError, "current process"):
            LaunchGuard(self.registry, self.intent, controller.workspace,
                        ProcessIdentity("another-host", "another-boot", 42, "start"))

    def test_production_guard_has_no_callback_admission_api(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        guard = LaunchGuard(self.registry, self.intent, controller.workspace)
        self.addCleanup(guard.close)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        permit = fixture_issue_permit(controller, self.intent.attempt)
        with self.assertRaises(AttributeError):
            guard.identity = ProcessIdentity.current()
        self.assertFalse(hasattr(guard, "admit_fixture"))
        self.assertFalse(hasattr(guard, "record_process"))
        self.assertFalse(hasattr(controller, "bind_fixture_containment"))
        self.assertFalse(hasattr(controller, "report_fixture_containment"))
        self.assertFalse(hasattr(controller, "issue_fixture_permit"))
        with self.registry._connect() as db:
            state = db.execute(
                "SELECT permit_state FROM intents WHERE attempt=?",
                (self.intent.attempt,),
            ).fetchone()[0]
        self.assertTrue(permit)
        self.assertEqual(state, "issued")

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
        guard = FixtureLaunchGuard(self.registry, self.intent, controller.workspace,
                            self.identity)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        self.addCleanup(guard.close)
        self._assert_close_waits_for_mutator(
            controller,
            lambda: fixture_issue_permit(controller, self.intent.attempt),
        )
        with self.assertRaises(OwnershipError):
            fixture_issue_permit(controller, self.intent.attempt)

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
            with self.assertRaises((WorkspaceError, OSError, OwnershipError)):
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
        with self.assertRaisesRegex(ValueError, "run_id"):
            replace(self.intent, run_id="bad\nrun")
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        controller.record_intent(self.intent)
        wrong_workspace = self.workspace.parent / "other"
        wrong_workspace.mkdir()
        subprocess.run(["git", "init", "-q", str(wrong_workspace)], check=True)
        wrong_identity = WorktreeIdentity.inspect(wrong_workspace)
        variants = [
            replace(self.intent, **{field: "wrong"})
            for field in ("run_id", "attempt", "containment", "mode", "checkpoint")
        ]
        variants.append(replace(self.intent, role="reviewer"))
        for intent in variants:
            with self.subTest(stage="register", intent=intent), self.assertRaises(OwnershipError):
                FixtureLaunchGuard(self.registry, intent, controller.workspace, self.identity).register(controller)
        with self.assertRaises(OwnershipError):
            FixtureLaunchGuard(self.registry, self.intent, wrong_identity, self.identity).register(controller)
        guard = FixtureLaunchGuard(self.registry, self.intent, controller.workspace, self.identity)
        self.addCleanup(guard.close)
        guard.register(controller)
        self.bind_fixture_containment(controller)
        token = fixture_issue_permit(controller, self.intent.attempt)
        for intent in variants:
            bad = FixtureLaunchGuard(self.registry, intent, controller.workspace, self.identity)
            with self.subTest(stage="admit", intent=intent), self.assertRaises(OwnershipError):
                bad.admit_fixture(token, lambda: self.fail("incorrect intent admitted"))
        with self.assertRaises(OwnershipError):
            FixtureLaunchGuard(self.registry, self.intent, wrong_identity, self.identity).admit_fixture(
                token, lambda: self.fail("incorrect workspace admitted"))
        guard.admit_fixture(token, lambda: None)
        for intent in variants:
            with self.subTest(stage="record", intent=intent), self.assertRaises(OwnershipError):
                FixtureLaunchGuard(self.registry, intent, controller.workspace, self.identity).record_process(
                    self.identity, 12, 12)
        with self.assertRaises(OwnershipError):
            FixtureLaunchGuard(self.registry, self.intent, wrong_identity, self.identity).record_process(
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
        with self.assertRaises((OwnershipError, WorkspaceError, OSError)):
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

    def test_controller_close_retries_after_partial_descriptor_release(self) -> None:
        controller = self.registry.acquire(self.workspace)
        self.addCleanup(controller.close)
        original_release = Controller._release_common_lock
        calls = 0

        def fail_once(instance):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError("injected close failure")
            return original_release(instance)

        with patch.object(Controller, "_release_common_lock", fail_once):
            with self.assertRaisesRegex(OSError, "injected close failure"):
                controller.close()
            self.assertFalse(controller._closed)
            self.assertTrue(controller._closing)
            self.assertEqual(controller._lock_fd, -1)
            self.assertGreaterEqual(controller._common_fd, 0)

            controller.close()

        self.assertTrue(controller._closed)
        self.assertFalse(controller._closing)
        self.assertEqual(controller._common_fd, -1)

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
