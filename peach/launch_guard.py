"""Controlled guard admission for IP-04A; no host containment is provided."""

import json
import os
import threading
from dataclasses import asdict
from typing import TYPE_CHECKING, Callable, TypeVar

from .supervisor import (
    LaunchIntent, LaunchRegistry, OwnershipError, ProcessIdentity, workspace_values,
)
from .workspace import WorktreeIdentity

if TYPE_CHECKING:
    from .supervisor import Controller

T = TypeVar("T")


class LaunchGuard:
    """Bind an intent to a guard identity and consume its one-shot permit."""

    def __init__(self, registry: LaunchRegistry, intent: LaunchIntent,
                 workspace: WorktreeIdentity, identity: ProcessIdentity) -> None:
        """Bind the expected full intent, workspace and guard identity."""
        self.registry = registry
        self.intent = intent
        self.workspace = workspace
        self.identity = identity
        self._lifecycle_lock = threading.RLock()
        self._workspace_fd = -1
        self._common_fd = -1
        self._closed = False

    def _binding(self) -> tuple[object, ...]:
        """Verify lock ownership and return the full persisted intent binding."""
        if self._closed or self._workspace_fd < 0 or self._common_fd < 0:
            raise OwnershipError("Guard does not own the launch locks")
        self.workspace.verify()
        os.fstat(self._workspace_fd)
        common = os.fstat(self._common_fd)
        if (common.st_dev, common.st_ino) != (
                self.workspace.common_dir.device,
                self.workspace.common_dir.inode):
            raise OwnershipError("Guard common-Git lock identity changed")
        return (self.intent.attempt, *workspace_values(self.workspace),
                self.intent.containment, json.dumps(asdict(self.intent), sort_keys=True))

    _WHERE_BINDING = (
        "attempt=? AND root_path=? AND root_device=? AND root_inode=? "
        "AND git_path=? AND git_device=? AND git_inode=? "
        "AND common_path=? AND common_device=? AND common_inode=? "
        "AND containment=? AND payload=? "
    )

    def register(self, controller: "Controller") -> None:
        """Register through the owning controller and retain both lock handles."""
        controller.register_guard(self)

    def _register_from_controller(self, controller: "Controller") -> None:
        """Register while controller and guard lifecycle locks prevent close."""
        with self._lifecycle_lock:
            self._register_locked(controller)

    def _register_locked(self, controller: "Controller") -> None:
        """Perform the registration while this guard lifecycle lock is held."""
        if self._closed or self._workspace_fd >= 0:
            raise OwnershipError("Guard is already registered or closed")
        if controller.workspace != self.workspace:
            raise OwnershipError("Guard workspace differs from its controller")
        workspace_fd = os.dup(controller._lock_fd)
        try:
            common_fd = os.dup(controller._common_fd)
        except BaseException:
            os.close(workspace_fd)
            raise
        try:
            self.workspace.verify()
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                result = db.execute(
                    "UPDATE intents SET guard=? WHERE " + self._WHERE_BINDING +
                    "AND guard IS NULL AND permit_state='pending'",
                    (json.dumps(asdict(self.identity), sort_keys=True),
                     *self._binding_with_fds(workspace_fd, common_fd)),
                )
                if result.rowcount != 1:
                    raise OwnershipError("Guard cannot register for this intent")
                self.workspace.verify()
                db.commit()
            self.workspace.verify()
            with self._lifecycle_lock:
                if self._closed or self._workspace_fd >= 0:
                    raise OwnershipError("Guard is already registered or closed")
                self._workspace_fd = workspace_fd
                self._common_fd = common_fd
        except BaseException:
            os.close(workspace_fd)
            os.close(common_fd)
            raise

    def _binding_with_fds(self, workspace_fd: int,
                          common_fd: int) -> tuple[object, ...]:
        """Validate identity against duplicated descriptors during registration."""
        self.workspace.verify()
        common = os.fstat(common_fd)
        if (common.st_dev, common.st_ino) != (
                self.workspace.common_dir.device,
                self.workspace.common_dir.inode):
            raise OwnershipError("Guard common-Git lock identity changed")
        os.fstat(workspace_fd)
        return (self.intent.attempt, *workspace_values(self.workspace),
                self.intent.containment, json.dumps(asdict(self.intent), sort_keys=True))

    def close(self) -> None:
        """Release guard-owned locks after marking this guard closed."""
        with self._lifecycle_lock:
            if self._closed:
                return
            self._closed = True
            if self._workspace_fd >= 0:
                os.close(self._workspace_fd)
                self._workspace_fd = -1
            if self._common_fd >= 0:
                os.close(self._common_fd)
                self._common_fd = -1

    def admit_fixture(self, permit: str, action: Callable[[], T]) -> T:
        """Consume a permit durably before performing a controlled fixture action.

        Admission and revocation are serialized in one transaction. A crash or
        failed action still consumes the permit because its effects are unknown.
        This callback is solely for controlled fixtures, not actual process launch.
        """
        with self._lifecycle_lock:
            with self.registry._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                guard = json.dumps(asdict(self.identity), sort_keys=True)
                result = db.execute(
                    "UPDATE intents SET permit_state='consumed', permit=NULL WHERE " +
                    self._WHERE_BINDING +
                    "AND guard=? AND permit=? AND permit_state='issued'",
                    (*self._binding(), guard, permit),
                )
                if result.rowcount != 1:
                    db.rollback()
                    raise OwnershipError("Stale or invalid launch permit")
                self._binding()
                db.commit()
            self._binding()
            try:
                result_value = action()
            except BaseException:
                try:
                    self._binding()
                except Exception as identity_error:
                    raise OwnershipError(
                        "Workspace identity changed during failed fixture action"
                    ) from identity_error
                raise
            self._binding()
            return result_value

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
