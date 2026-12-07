"""Conservative recovery observations using isolated, owned processes."""

import json
import os
import re
import secrets
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from peach.launch_guard import LaunchGuard
from peach.supervisor import (
    ContainmentBinding, LaunchIntent, LaunchRegistry, OwnershipError,
    ProcessIdentity, observe_process,
)


@dataclass
class HostScopeProbe:
    """A systemd user scope used to observe and cancel one owned command.

    Scope control must remain outside the role process. The implementation
    requires a working user systemd manager and cgroup v2; unsupported hosts
    fail closed instead of falling back to a process group.
    """

    unit: str
    process: subprocess.Popen[bytes]
    cgroup: Path

    @staticmethod
    def _unit_properties(unit: str) -> dict[str, str]:
        """Read unit state from systemd; failed or malformed reads are unknown."""
        try:
            result = subprocess.run(
                ["systemctl", "--user", "show", "--property=LoadState",
                 "--property=ActiveState", "--property=SubState",
                 "--property=ControlGroup", unit],
                check=True, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OwnershipError("Cannot verify owned systemd unit") from exc
        properties = {}
        for line in result.stdout.splitlines():
            name, separator, value = line.partition("=")
            if not separator or name in properties:
                raise OwnershipError("systemd returned malformed scope state")
            properties[name] = value
        if set(properties) != {"LoadState", "ActiveState", "SubState", "ControlGroup"}:
            raise OwnershipError("systemd returned incomplete scope state")
        return {"load": properties["LoadState"],
                "active": properties["ActiveState"],
                "sub": properties["SubState"],
                "cgroup": properties["ControlGroup"]}

    @staticmethod
    def _kill_unit(unit: str, timeout: float = 10) -> None:
        """Stop only the exact validated unit and require an inactive result."""
        if not re.fullmatch(r"peach-[A-Za-z0-9_.@:-]+\.scope", unit):
            raise OwnershipError("Invalid owned systemd unit")
        def is_gone(properties: dict[str, str]) -> bool:
            return (properties["load"] == "not-found"
                    and properties["active"] == "inactive"
                    and properties["sub"] == "dead" and not properties["cgroup"])

        try:
            kill = subprocess.run(
                ["systemctl", "--user", "kill", "--kill-whom=all",
                 "--signal=SIGKILL", unit], check=False, timeout=5,
                capture_output=True, text=True)
            properties = HostScopeProbe._unit_properties(unit)
            if kill.returncode and is_gone(properties):
                return
            if kill.returncode:
                raise OwnershipError("systemd could not kill the owned scope")
            stopped = subprocess.run(
                ["systemctl", "--user", "stop", unit], check=False,
                timeout=timeout, capture_output=True, text=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OwnershipError("Could not stop owned systemd scope") from exc
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            properties = HostScopeProbe._unit_properties(unit)
            if is_gone(properties):
                return
            if (properties["load"] == "loaded"
                    and properties["active"] == "inactive"
                    and properties["sub"] == "dead" and not properties["cgroup"]):
                try:
                    reset = subprocess.run(
                        ["systemctl", "--user", "reset-failed", unit],
                        check=False, capture_output=True, text=True, timeout=5)
                except (OSError, subprocess.SubprocessError) as exc:
                    raise OwnershipError("Could not reset transient unit state") from exc
                if reset.returncode:
                    raise OwnershipError("Could not remove inactive transient unit")
            time.sleep(0.05)
        if stopped.returncode:
            raise OwnershipError("systemd stop failed and unit remains loaded")
        raise OwnershipError("Owned systemd unit did not become inactive")

    @classmethod
    def start(cls, command: list[str], unit: str) -> "HostScopeProbe":
        """Start a disposable test command in a nondelegated user scope.

        This private probe primitive is not a production launch API. User
        scopes share the controller UID and bus and must never host role work.
        """
        if (not command or not re.fullmatch(r"peach-[A-Za-z0-9_.@:-]+\.scope", unit)
                or shutil.which("systemd-run") is None
                or shutil.which("systemctl") is None):
            raise OwnershipError("Ubuntu systemd scope is unavailable")
        controllers = Path("/sys/fs/cgroup/cgroup.controllers")
        if not controllers.is_file():
            raise OwnershipError("Writable cgroup v2 is unavailable")
        argv = ["systemd-run", "--user", "--scope", "--unit", unit,
                "--property=Delegate=no", "--"] + command
        process = subprocess.Popen(argv, start_new_session=True)
        try:
            deadline = time.monotonic() + 10
            relative = ""
            while time.monotonic() < deadline and process.poll() is None:
                result = subprocess.run(
                    ["systemctl", "--user", "show", "--property=ControlGroup",
                     "--value", unit], check=True, capture_output=True, text=True,
                    timeout=5)
                relative = result.stdout.strip()
                if relative:
                    break
                time.sleep(0.05)
            if not relative.startswith("/") or ".." in Path(relative).parts:
                raise OwnershipError("systemd returned an invalid scope path")
            cgroup = Path("/sys/fs/cgroup") / relative.lstrip("/")
            if not cgroup.is_dir() or not (cgroup / "cgroup.procs").is_file():
                raise OwnershipError("systemd scope has no observable cgroup")
            return cls(unit, process, cgroup)
        except (OSError, subprocess.SubprocessError, OwnershipError) as exc:
            cleanup_error = None
            try:
                cls._kill_unit(unit)
            except (OSError, subprocess.SubprocessError, OwnershipError) as cleanup_exc:
                cleanup_error = cleanup_exc
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            error = OwnershipError("Could not verify systemd scope assignment")
            if cleanup_error is not None:
                raise error from cleanup_error
            raise error from exc

    def members(self) -> tuple[int, ...]:
        """Return all PIDs in this cgroup subtree; unreadable scope is unknown."""
        properties = self._unit_properties(self.unit)
        if (properties["load"] not in {"loaded", "not-found"}
                or properties["active"] not in {
                    "active", "activating", "deactivating", "inactive"}):
            raise OwnershipError("Owned systemd scope state is uncertain")
        unit_active = properties["active"] in {
            "active", "activating", "deactivating"}
        if unit_active:
            if not properties["cgroup"].startswith("/"):
                raise OwnershipError("Active scope has no exact ControlGroup")
            expected = Path("/sys/fs/cgroup") / properties["cgroup"].lstrip("/")
            if expected != self.cgroup:
                raise OwnershipError("Owned systemd scope cgroup identity changed")
        elif (properties["load"] != "not-found"
              or properties["active"] != "inactive"
              or properties["sub"] != "dead" or properties["cgroup"]):
            raise OwnershipError("Inactive scope state does not prove quiescence")
        if not self.cgroup.exists():
            if (not unit_active and properties["load"] == "not-found"
                    and properties["active"] == "inactive" and properties["sub"] == "dead"
                    and not properties["cgroup"]):
                return ()
            raise OwnershipError("Owned systemd scope cgroup is unavailable")
        if not unit_active:
            raise OwnershipError("Inactive scope retains an unexpected cgroup")
        return self._read_members(self.cgroup)

    @staticmethod
    def _read_members(cgroup: Path) -> tuple[int, ...]:
        """Read every cgroup.procs file, rejecting any missing/unreadable node."""
        members: set[int] = set()
        try:
            pending = [cgroup]
            while pending:
                path = pending.pop()
                procs = path / "cgroup.procs"
                if not procs.is_file():
                    raise OwnershipError("Owned cgroup member list is missing")
                members.update(int(value) for value in procs.read_text().split())
                with os.scandir(path) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(Path(entry.path))
        except (OSError, ValueError) as exc:
            raise OwnershipError("Cannot verify owned cgroup membership") from exc
        return tuple(sorted(members))

    def cancel(self, timeout: float = 10) -> None:
        """Kill every process in the owned scope and wait for confirmed exit."""
        self._kill_unit(self.unit, timeout)
        try:
            self.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise OwnershipError("Owned scope did not terminate") from exc
        if self.members():
            raise OwnershipError("Owned scope still contains processes")

def current_identity(pid: int) -> ProcessIdentity:
    """Read the real Linux identity of an owned test process."""
    stat_line = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    start = stat_line[stat_line.rfind(")") + 1:].split()[19]
    return ProcessIdentity(
        Path("/etc/machine-id").read_text(encoding="ascii").strip(),
        Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip(),
        pid, start,
    )


class SupervisorObservationTests(unittest.TestCase):
    """Observations never turn an unresolved record into launch authority."""

    def test_owned_child_exit_and_reused_identity(self) -> None:
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(process.wait)
        self.addCleanup(lambda: process.poll() is None and process.kill())
        identity = current_identity(process.pid)
        self.assertEqual(observe_process(identity).status, "matching")
        reused = ProcessIdentity(identity.host, identity.boot, identity.pid,
                                 str(int(identity.start_time) + 1))
        self.assertEqual(observe_process(reused).status, "replaced")
        process.terminate()
        process.wait(timeout=5)
        self.assertEqual(observe_process(identity).status, "absent")

    def test_restart_observation_keeps_unresolved_intent_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            workspace.mkdir()
            subprocess.run(["git", "init", "-q", str(workspace)], check=True)
            private = root / "registry"
            private.mkdir(mode=0o700)
            registry = LaunchRegistry(private)
            intent = LaunchIntent(
                run_id="run",
                attempt="attempt",
                containment="scope",
                role="coder",
                mode="fresh",
                checkpoint="checkpoint",
            )
            controller = registry.acquire(workspace)
            controller.record_intent(intent)
            identity = current_identity(os.getpid())
            guard = LaunchGuard(registry, intent, controller.workspace, identity)
            guard.register(controller)
            binding = ContainmentBinding(
                "peach-attempt.scope",
                "/sys/fs/cgroup/peach/attempt",
                identity.host,
                identity.boot,
                "fixture:no-product-sandbox",
            )
            permit = secrets.token_hex(32)
            with controller._lifecycle_lock:
                with registry._connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    bound = db.execute(
                        "UPDATE intents SET unit=?, expected_cgroup=?, "
                        "reported_cgroup=?, host=?, boot=?, sandbox_identity=? "
                        "WHERE attempt=? AND guard IS NOT NULL "
                        "AND permit_state='pending'",
                        (binding.unit, binding.expected_cgroup,
                         binding.expected_cgroup, binding.host, binding.boot,
                         binding.sandbox_identity, intent.attempt),
                    )
                    if bound.rowcount != 1:
                        db.rollback()
                        raise OwnershipError("Fixture binding was not recorded")
                    snapshot = json.dumps({
                        "unit": binding.unit,
                        "expected_cgroup": binding.expected_cgroup,
                        "reported_cgroup": binding.reported_cgroup or
                                           binding.expected_cgroup,
                        "host": binding.host,
                        "boot": binding.boot,
                        "sandbox_identity": binding.sandbox_identity,
                    }, sort_keys=True)
                    issued = db.execute(
                        "UPDATE intents SET permit=?, permit_state='issued', "
                        "permit_binding=? "
                        "WHERE attempt=? AND guard IS NOT NULL "
                        "AND permit_state='pending' "
                        "AND unit=? AND expected_cgroup=? "
                        "AND reported_cgroup=? AND host=? AND boot=? "
                        "AND sandbox_identity=?",
                        (permit, snapshot, intent.attempt, binding.unit,
                         binding.expected_cgroup, binding.expected_cgroup,
                         binding.host, binding.boot, binding.sandbox_identity),
                    )
                    if issued.rowcount != 1:
                        db.rollback()
                        raise OwnershipError("Fixture permit was not issued")
                    db.commit()
            with registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                result = db.execute(
                    "UPDATE intents SET permit_state='consumed', permit=NULL "
                    "WHERE attempt=? AND permit=? AND permit_state='issued'",
                    (intent.attempt, permit),
                )
                self.assertEqual(result.rowcount, 1)
                db.commit()
            # Supply a fixture record; product process recording is not yet implemented.
            with registry._connect() as db:
                db.execute(
                    "UPDATE intents SET process=? WHERE attempt=?",
                    (json.dumps({"identity": asdict(identity),
                                 "containment": intent.containment,
                                 "process_group": os.getpgrp(),
                                 "session": os.getsid(0)}), intent.attempt),
                )
                db.commit()
            guard.close()
            controller.close()
            reopened = LaunchRegistry(private)
            report = reopened.observe_unresolved(intent.attempt)
            self.assertEqual(report.permit_state, "consumed")
            self.assertIsNotNone(report.permit_binding)
            self.assertEqual(report.guard.status, "matching")
            self.assertEqual(report.process.status, "matching")
            with self.assertRaises(OwnershipError):
                reopened.acquire(workspace)

    def test_boot_change_and_unreadable_evidence_do_not_signal(self) -> None:
        identity = current_identity(os.getpid())
        old = ProcessIdentity(identity.host, "old-boot", identity.pid,
                              identity.start_time)
        with patch("os.kill", side_effect=AssertionError("unexpected signal")):
            self.assertEqual(observe_process(old).status, "different_boot")
            with patch.object(Path, "read_text", side_effect=PermissionError):
                self.assertEqual(observe_process(identity).status, "unknown")

    def test_current_identity_io_failure_is_normalized(self) -> None:
        with patch.object(Path, "read_text", side_effect=PermissionError):
            with self.assertRaisesRegex(OwnershipError, "Current process identity"):
                ProcessIdentity.current()

    def test_stop_failure_is_accepted_only_after_exact_unit_is_gone(self) -> None:
        loaded = {"load": "loaded", "active": "active", "sub": "running",
                  "cgroup": "/user.slice/peach-test.scope"}
        gone = {"load": "not-found", "active": "inactive", "sub": "dead",
                "cgroup": ""}
        run_results = [Mock(returncode=0), Mock(returncode=1)]
        with patch.object(HostScopeProbe, "_unit_properties",
                          side_effect=[loaded, gone]), \
                patch("subprocess.run",
                      side_effect=run_results) as run:
            HostScopeProbe._kill_unit("peach-test.scope")
        self.assertEqual(run.call_count, 2)

    def test_reset_failed_error_is_normalized(self) -> None:
        inactive_loaded = {"load": "loaded", "active": "inactive", "sub": "dead",
                           "cgroup": ""}
        with patch.object(HostScopeProbe, "_unit_properties",
                          return_value=inactive_loaded), \
                patch("subprocess.run",
                      side_effect=[Mock(returncode=0), Mock(returncode=0),
                                   Mock(returncode=1)]):
            with self.assertRaisesRegex(OwnershipError, "remove inactive transient"):
                HostScopeProbe._kill_unit("peach-test.scope")

    def test_start_verification_failure_cleans_exact_unit_and_frontend(self) -> None:
        unit = "peach-test.scope"
        not_found = (
            "LoadState=not-found\nActiveState=inactive\n"
            "SubState=dead\nControlGroup=\n"
        )
        completed = [
            subprocess.CompletedProcess([], 0, stdout="/bad/path\n", stderr=""),
            subprocess.CompletedProcess([], 0, stdout="", stderr=""),
            subprocess.CompletedProcess([], 0, stdout=not_found, stderr=""),
            subprocess.CompletedProcess([], 1, stdout="", stderr="already gone"),
            subprocess.CompletedProcess([], 0, stdout=not_found, stderr=""),
        ]
        frontend = Mock()
        frontend.poll.return_value = None
        with patch("shutil.which", return_value="/usr/bin/systemd-run"), \
                patch.object(Path, "is_file", return_value=True), \
                patch.object(Path, "is_dir", return_value=False), \
                patch("subprocess.Popen", return_value=frontend), \
                patch("subprocess.run", side_effect=completed) as run:
            with self.assertRaisesRegex(OwnershipError, "verify systemd scope"):
                HostScopeProbe.start(["/usr/bin/true"], unit)
        self.assertTrue(any(call.args[0][-1] == unit for call in run.call_args_list))
        frontend.terminate.assert_called_once()
        frontend.wait.assert_called_once()

    def test_detached_writer_remains_visible_in_scope_subtree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            child = root / "detached-child"
            child.mkdir()
            (root / "cgroup.procs").write_text("")
            (child / "cgroup.procs").write_text("43210\n")
            self.assertEqual(HostScopeProbe._read_members(root), (43210,))

    def test_scope_membership_read_failure_is_uncertain(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "cgroup.procs").write_text("not-a-pid")
            with self.assertRaises(OwnershipError):
                HostScopeProbe._read_members(root)

    def test_missing_and_unreadable_membership_are_uncertain(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(OwnershipError):
                HostScopeProbe._read_members(root)
            (root / "cgroup.procs").write_text("")
            with patch.object(Path, "read_text", side_effect=PermissionError):
                with self.assertRaises(OwnershipError):
                    HostScopeProbe._read_members(root)

    def test_uncertain_unit_state_does_not_prove_empty(self) -> None:
        scope = HostScopeProbe("peach-test.scope", Mock(), Path("/unused"))
        state = {"load": "error", "active": "unknown", "sub": "unknown",
                 "cgroup": ""}
        with patch.object(HostScopeProbe, "_unit_properties", return_value=state):
            with self.assertRaises(OwnershipError):
                scope.members()

    @unittest.skipUnless(
        shutil.which("systemd-run") and shutil.which("systemctl"),
        "systemd user manager is unavailable",
    )
    def test_host_scope_tracks_and_cancels_detached_child(self) -> None:
        available = subprocess.run(
            ["systemctl", "--user", "show-environment"],
            capture_output=True, timeout=5,
        )
        if available.returncode:
            self.skipTest("systemd user manager is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "child.pid"
            child_code = (
                "import subprocess,sys; "
                "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'], "
                "start_new_session=True, stdout=subprocess.DEVNULL, "
                "stderr=subprocess.DEVNULL); "
                "open(sys.argv[1],'w').write(str(p.pid)); "
                "import time; time.sleep(60)"
            )
            unit = f"peach-test-{os.getpid()}-{time.time_ns()}.scope"
            scope = HostScopeProbe.start(
                [sys.executable, "-c", child_code, str(pid_file)], unit)
            self.addCleanup(lambda: scope.cancel(timeout=5)
                            if scope.process.poll() is None else None)
            deadline = time.monotonic() + 5
            while not pid_file.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(pid_file.exists(), "scope command did not start child")
            child_pid = int(pid_file.read_text())
            child_identity = current_identity(child_pid)
            self.assertIn(child_pid, scope.members())
            scope.cancel(timeout=5)
            self.assertEqual(scope.members(), ())
            self.assertEqual(observe_process(child_identity).status,
                             "absent")


if __name__ == "__main__":
    unittest.main()
