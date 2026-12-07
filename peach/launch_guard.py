"""Controlled guard admission for IP-04A; no host containment is provided."""

import json
import os
import threading
from dataclasses import asdict
from typing import TYPE_CHECKING

from .supervisor import (
    LaunchIntent, LaunchRegistry, OwnershipError, ProcessIdentity, RoleName,
    _verify_current_process_identity, workspace_values,
)
from .streams import RoleOutput, StreamStatus
from .workspace import WorktreeIdentity

if TYPE_CHECKING:
    from .supervisor import Controller

class LaunchGuard:
    """Bind an intent to a guard identity and consume its one-shot permit."""

    def __init__(self, registry: LaunchRegistry, intent: LaunchIntent,
                 workspace: WorktreeIdentity,
                 identity: ProcessIdentity | None = None) -> None:
        """Bind the intent to this process and reject caller identity spoofing."""
        self.registry = registry
        self.intent = intent
        self.workspace = workspace
        current = ProcessIdentity.current()
        if identity is not None and identity != current:
            raise OwnershipError("Guard identity does not match the current process")
        self._identity = current if identity is None else identity
        self._lifecycle_lock = threading.RLock()
        self._workspace_fd = -1
        self._common_fd = -1
        self._acquisition_proof = None
        self._closing = False
        self._closed = False

    def _binding(self) -> tuple[object, ...]:
        """Verify lock ownership and return the full persisted intent binding."""
        _verify_current_process_identity(self.identity)
        if (self._closed or self._closing or self._workspace_fd < 0
                or self._common_fd < 0 or self._acquisition_proof is None):
            raise OwnershipError("Guard does not own the launch locks")
        self.workspace.verify()
        self.registry._verify_guard_lock_descriptors(
            self._acquisition_proof, self.workspace, self._workspace_fd,
            self._common_fd, self.identity,
        )
        return (self.intent.attempt, *workspace_values(self.workspace),
                self.intent.containment, json.dumps(asdict(self.intent), sort_keys=True))

    @property
    def identity(self) -> ProcessIdentity:
        """Return the constructor-bound guard process identity."""
        return self._identity

    _WHERE_BINDING = (
        "attempt=? AND root_path=? AND root_device=? AND root_inode=? "
        "AND git_path=? AND git_device=? AND git_inode=? "
        "AND common_path=? AND common_device=? AND common_inode=? "
        "AND containment=? AND payload=? "
    )

    def register(self, controller: "Controller") -> None:
        """Register through the owning controller and retain both lock handles."""
        _verify_current_process_identity(self.identity)
        controller.register_guard(self)

    def _register_from_controller(self, controller: "Controller") -> None:
        """Register while controller and guard lifecycle locks prevent close."""
        _verify_current_process_identity(self.identity)
        with self._lifecycle_lock:
            _verify_current_process_identity(self.identity)
            self._register_locked(controller)

    def _register_locked(self, controller: "Controller") -> None:
        """Perform the registration while this guard lifecycle lock is held."""
        _verify_current_process_identity(self.identity)
        if self._closed or self._closing or self._workspace_fd >= 0:
            raise OwnershipError("Guard is already registered or closed")
        if (controller.registry is not self.registry
                or controller.workspace != self.workspace
                or controller.owner_identity != self.identity):
            raise OwnershipError("Guard workspace differs from its controller")
        controller._require_open()
        proof = controller._acquisition_proof
        workspace_fd = os.dup(controller._lock_fd)
        try:
            os.set_inheritable(workspace_fd, False)
            common_fd = os.dup(controller._common_fd)
        except BaseException:
            os.close(workspace_fd)
            raise
        try:
            os.set_inheritable(common_fd, False)
        except BaseException:
            os.close(workspace_fd)
            os.close(common_fd)
            raise
        try:
            _verify_current_process_identity(self.identity)
            self.workspace.verify()
            self.registry._verify_guard_lock_descriptors(
                proof, self.workspace, workspace_fd, common_fd, self.identity,
            )
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                result = db.execute(
                    "UPDATE intents SET guard=? WHERE " + self._WHERE_BINDING +
                    "AND guard IS NULL AND permit_state='pending'",
                    (json.dumps(asdict(self.identity), sort_keys=True),
                     *self._binding_with_fds(workspace_fd, common_fd, proof)),
                )
                if result.rowcount != 1:
                    raise OwnershipError("Guard cannot register for this intent")
                self.workspace.verify()
                db.commit()
            self.workspace.verify()
            self.registry._verify_guard_lock_descriptors(
                proof, self.workspace, workspace_fd, common_fd, self.identity,
            )
            with self._lifecycle_lock:
                if self._closed or self._workspace_fd >= 0:
                    raise OwnershipError("Guard is already registered or closed")
                self._workspace_fd = workspace_fd
                self._common_fd = common_fd
                self._acquisition_proof = proof
        except BaseException:
            os.close(workspace_fd)
            os.close(common_fd)
            raise

    def _binding_with_fds(self, workspace_fd: int, common_fd: int,
                          proof: object) -> tuple[object, ...]:
        """Validate identity against duplicated descriptors during registration."""
        _verify_current_process_identity(self.identity)
        self.workspace.verify()
        self.registry._verify_guard_lock_descriptors(
            proof, self.workspace, workspace_fd, common_fd, self.identity,
        )
        return (self.intent.attempt, *workspace_values(self.workspace),
                self.intent.containment, json.dumps(asdict(self.intent), sort_keys=True))

    def close(self) -> None:
        """Release guard-owned locks after marking this guard closed."""
        _verify_current_process_identity(self.identity)
        with self._lifecycle_lock:
            _verify_current_process_identity(self.identity)
            if self._closed:
                return
            proof = self._acquisition_proof
            if proof is not None:
                self._verify_descriptors(proof)
            self._closing = True
            if self._workspace_fd >= 0:
                os.close(self._workspace_fd)
                self._workspace_fd = -1
            if self._common_fd >= 0:
                os.close(self._common_fd)
                self._common_fd = -1
            self._closed = True
            self._closing = False

    def _verify_descriptors(self, proof: object) -> None:
        """Reject closing a descriptor number that no longer names our lock."""
        for descriptor, device, inode in (
                (self._workspace_fd, proof.lock_device, proof.lock_inode),
                (self._common_fd, proof.common_device, proof.common_inode)):
            if descriptor < 0:
                continue
            try:
                info = os.fstat(descriptor)
            except OSError as exc:
                raise OwnershipError("Guard lock descriptor is unavailable") from exc
            if (info.st_dev, info.st_ino) != (device, inode):
                raise OwnershipError("Guard lock descriptor identity changed")

    def launch_scoped(self, permit: str, command: list[str], unit: str) -> None:
        """Fail closed until a distinct-identity production broker is installed.

        A user scope launched from this process runs under the controller's UID
        and exposes the same user systemd manager and registry. Consuming the
        permit would create an untracked writer on this host, so this method
        deliberately performs no mutation or process launch.
        """
        _verify_current_process_identity(self.identity)
        if not command or not isinstance(unit, str) or not unit.strip():
            raise OwnershipError("Invalid production launch command or unit")
        with self._lifecycle_lock:
            _verify_current_process_identity(self.identity)
            if self._closed or self._workspace_fd < 0 or self._common_fd < 0:
                raise OwnershipError("Guard does not own the launch locks")
            binding = self._binding()
            guard = json.dumps(asdict(self.identity), sort_keys=True)
            with self.registry._connect() as db:
                row = db.execute(
                    "SELECT permit, permit_state, unit, expected_cgroup, "
                    "reported_cgroup, host, boot, sandbox_identity "
                    "FROM intents WHERE " + self._WHERE_BINDING
                    + "AND guard=?",
                    (*binding, guard),
                ).fetchone()
            _verify_current_process_identity(self.identity)
        if row is None:
            raise OwnershipError("Exact containment binding is unknown")
        (issued_permit, state, bound_unit, expected_cgroup,
         reported_cgroup, host, boot, sandbox_identity) = row
        if (state != "issued" or issued_permit != permit
                or bound_unit is None or expected_cgroup is None
                or reported_cgroup is None or host is None
                or boot is None or sandbox_identity is None):
            raise OwnershipError("Exact containment binding or permit is incomplete")
        if sandbox_identity.startswith("fixture:"):
            raise OwnershipError(
                "Fixture containment cannot launch production: isolated system "
                "service broker and durable scope recovery are not configured"
            )
        if bound_unit != unit:
            raise OwnershipError("Launch unit differs from the exact binding")
        if reported_cgroup != expected_cgroup:
            raise OwnershipError("Reported cgroup differs from the exact binding")
        current = _verify_current_process_identity(self.identity)
        if host != current.host or boot != current.boot:
            raise OwnershipError("Containment binding host or boot changed")
        raise OwnershipError(
            "Production launch is disabled: isolated system service broker "
            "and durable scope recovery are not configured"
        )

    def request_cancel(self, *, run_id: str, attempt_id: str,
                       role: RoleName) -> None:
        """Fail closed on cancellation until exact production scope control exists.

        Streams route cancellation through this guard-owned interface so an
        observer cannot signal a PID or process group directly. The guard first
        verifies its exact registered attempt and role. No current production
        containment action is qualified, so a matching request is rejected
        without sending a signal; the caller must retain the checkpoint for
        reconciliation.
        """
        _verify_current_process_identity(self.identity)
        if run_id != self.intent.run_id:
            raise OwnershipError("Cancellation run differs from guard ownership")
        if attempt_id != self.intent.attempt:
            raise OwnershipError("Cancellation attempt differs from guard ownership")
        if role != self.intent.role:
            raise OwnershipError("Cancellation role differs from guard ownership")
        with self._lifecycle_lock:
            _verify_current_process_identity(self.identity)
            self._binding()
            raise OwnershipError(
                "Attempt cancellation is disabled: qualified production "
                "containment control is unavailable"
            )

    def require_complete_output(self, output: RoleOutput) -> StreamStatus:
        """Gate output evidence through this registered attempt owner.

        The stream spool must match this guard's exact attempt and role, and
        the guard must still own its registered workspace locks. Incomplete
        output propagates ``IncompleteStreamEvidenceError`` so a caller cannot
        use this ownership boundary to advance that attempt's result.
        """
        if not isinstance(output, RoleOutput):
            raise TypeError("Output evidence must be a RoleOutput spool")
        if (output.run_id != self.intent.run_id
                or output.attempt_id != self.intent.attempt
                or output.role != self.intent.role):
            raise OwnershipError(
                "Output evidence differs from guard attempt ownership"
            )
        with self._lifecycle_lock:
            _verify_current_process_identity(self.identity)
            self._binding()
            return output.require_complete_output()
