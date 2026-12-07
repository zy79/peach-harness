"""Fail-closed contract for the Copilot reviewer user-rule lifecycle.

This module coordinates a caller-supplied policy backend through prepare,
apply, pre-launch revalidation, and close/reconcile. The backend is responsible
for reading the effective managed, user, and repository policy and for
mutating only the user-level rules named by the coordinator. This slice does
not provide a Copilot backend, launch a provider, or authenticate observations.
Fixture evidence therefore exercises the lifecycle contract only; it does not
establish authority, process quiescence, isolation, or product qualification.

An unresolved intent blocks another attempt for the same configuration
identity. The configuration lock is held from preparation through successful
cleanup, and a private, fsynced journal records the verified before-state and
the exact rule IDs owned by the attempt before the backend may apply them.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
import secrets
import stat
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Protocol

from peach.profiles import RoleProfile, get_role_profile

EvidenceSource = Literal["fixture", "runtime"]
LayerName = Literal["managed", "user", "repository"]
PermissionEffect = Literal["allow", "deny"]
MAX_TEXT_BYTES = 4096
MAX_JOURNAL_BYTES = 2 * 1024 * 1024
_REQUIRED_LAYERS = frozenset(("managed", "user", "repository"))
_ATTEMPT_ID_RE = re.compile(r"[0-9a-f]{32}\Z")


class ReviewerPolicyError(RuntimeError):
    """A reviewer policy lifecycle transition is invalid or unsafe."""


class PolicyVerificationError(ReviewerPolicyError):
    """The observed policy does not establish the requested safe state."""


class UnresolvedIntentError(ReviewerPolicyError):
    """An earlier rule-change intent needs reconciliation before reuse."""


class LockTimeoutError(ReviewerPolicyError):
    """Another attempt still owns this configuration identity."""


class OwnershipUncertainError(ReviewerPolicyError):
    """The current rules cannot be attributed safely to this attempt."""


class QuiescenceRequiredError(ReviewerPolicyError):
    """Cleanup cannot proceed without exact, complete quiescence evidence."""


def _require_text(value: object, label: str, maximum_bytes: int = MAX_TEXT_BYTES) -> None:
    """Require bounded, non-empty UTF-8 text for an identity or rule field."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} is required")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise ValueError(f"{label} is not valid UTF-8 text") from None
    if len(encoded) > maximum_bytes:
        raise ValueError(f"{label} exceeds its size limit")


@dataclass(frozen=True, order=True)
class Permission:
    """One capability/resource pair in the reviewer's effective policy."""

    capability: str
    resource: str

    def __post_init__(self) -> None:
        """Reject incomplete permission identifiers."""
        _require_text(self.capability, "permission capability", 512)
        _require_text(self.resource, "permission resource", 2048)


@dataclass(frozen=True)
class PolicyRule:
    """One exact rule entry observed in or added to a policy layer.

    ``owner_attempt`` is empty for pre-existing rules. The coordinator assigns
    a unique attempt token to every temporary rule, so recovery can distinguish
    its entries from user rules even after a process restart. A production
    backend must prove that its native representation preserves this ownership
    binding before it can be used for a launch.
    """

    rule_id: str
    permission: Permission
    effect: PermissionEffect
    owner_attempt: str | None = None

    def __post_init__(self) -> None:
        """Validate the identity, permission, decision, and optional owner."""
        _require_text(self.rule_id, "policy rule ID", 1024)
        if not isinstance(self.permission, Permission):
            raise ValueError("policy rule permission is required")
        if self.effect not in ("allow", "deny"):
            raise ValueError("policy rule effect must be allow or deny")
        if self.owner_attempt is not None:
            if not isinstance(self.owner_attempt, str) or not _ATTEMPT_ID_RE.fullmatch(
                self.owner_attempt
            ):
                raise ValueError("policy rule owner attempt is invalid")


@dataclass(frozen=True)
class PermissionGrant:
    """An observed effective grant, including its inheritance provenance."""

    permission: Permission
    effect: PermissionEffect
    origin: str
    inherited: bool

    def __post_init__(self) -> None:
        """Reject incomplete or ambiguous grant observations."""
        if not isinstance(self.permission, Permission):
            raise ValueError("grant permission is required")
        if self.effect not in ("allow", "deny"):
            raise ValueError("grant effect must be allow or deny")
        _require_text(self.origin, "grant origin", 256)
        if type(self.inherited) is not bool:
            raise ValueError("grant inherited marker must be boolean")


@dataclass(frozen=True)
class PolicyLayer:
    """Inventory for exactly one managed, user, or repository policy layer."""

    name: LayerName
    known: bool
    rules: tuple[PolicyRule, ...]

    def __post_init__(self) -> None:
        """Check layer identity, completeness marker, and unique rule IDs."""
        if self.name not in _REQUIRED_LAYERS:
            raise ValueError("unknown policy layer")
        if type(self.known) is not bool:
            raise ValueError("policy layer known marker must be boolean")
        if not isinstance(self.rules, tuple) or any(
            not isinstance(rule, PolicyRule) for rule in self.rules
        ):
            raise ValueError("policy layer rules must be a tuple of PolicyRule")
        ids = [rule.rule_id for rule in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("policy layer contains duplicate rule IDs")


@dataclass(frozen=True)
class PolicyObservation:
    """One backend observation of the effective reviewer policy and inputs.

    The evidence source and reference describe provenance but do not
    authenticate it. Callers must obtain and authenticate runtime observations
    through a separately qualified authority before production use.
    """

    configuration_identity: str
    candidate_scope_id: str
    policy_id: str
    policy_version: int
    effective_fingerprint: str
    policy_verified: bool
    layers: tuple[PolicyLayer, ...]
    effective_rules: tuple[PolicyRule, ...]
    grants: tuple[PermissionGrant, ...]
    grants_known: bool
    saved_trust_paths: tuple[str, ...]
    trust_known: bool
    trust_effects_confined: bool | None
    sandbox_mode: str
    sandbox_enabled: bool
    sandbox_read_only: bool
    sandbox_prerequisites_known: bool
    policy_control_boundary_known: bool
    policy_control_isolated: bool
    source: EvidenceSource
    evidence_reference: str

    def __post_init__(self) -> None:
        """Reject malformed observations before any state transition."""
        for name in ("configuration_identity", "candidate_scope_id", "policy_id",
                     "effective_fingerprint", "sandbox_mode", "evidence_reference"):
            _require_text(getattr(self, name), name.replace("_", " "))
        if type(self.policy_version) is not int or self.policy_version < 1:
            raise ValueError("policy version must be a positive integer")
        for name in (
            "policy_verified", "grants_known", "trust_known", "sandbox_enabled",
            "sandbox_read_only", "sandbox_prerequisites_known",
            "policy_control_boundary_known", "policy_control_isolated",
        ):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be boolean")
        if self.trust_effects_confined is not None and type(
            self.trust_effects_confined
        ) is not bool:
            raise ValueError("trust confinement marker must be boolean or unknown")
        if self.source not in ("fixture", "runtime"):
            raise ValueError("policy observation source is invalid")
        if not isinstance(self.layers, tuple) or any(
            not isinstance(layer, PolicyLayer) for layer in self.layers
        ):
            raise ValueError("policy layers must be a tuple of PolicyLayer")
        if not isinstance(self.effective_rules, tuple) or any(
            not isinstance(rule, PolicyRule) for rule in self.effective_rules
        ):
            raise ValueError("effective rules must be a tuple of PolicyRule")
        if not isinstance(self.grants, tuple) or any(
            not isinstance(grant, PermissionGrant) for grant in self.grants
        ):
            raise ValueError("grants must be a tuple of PermissionGrant")
        if not isinstance(self.saved_trust_paths, tuple):
            raise ValueError("saved trust paths must be a tuple")
        for path in self.saved_trust_paths:
            _require_text(path, "saved trust path", 4096)
        layer_names = [layer.name for layer in self.layers]
        if len(layer_names) != len(set(layer_names)):
            raise ValueError("policy observation contains duplicate layers")
        rule_ids = [rule.rule_id for rule in self.effective_rules]
        if len(rule_ids) != len(set(rule_ids)):
            raise ValueError("effective policy contains duplicate rule IDs")


@dataclass(frozen=True)
class ReviewerPolicyRequirements:
    """Trusted parent request for one reviewer scope and its permissions.

    This value describes what a caller requests; it is not an authorization
    record. Production launch admission remains disabled in IP-05C.
    """

    configuration_identity: str
    candidate_scope_id: str
    required_denials: tuple[Permission, ...]
    allowed_grants: tuple[Permission, ...] = ()
    allowed_saved_trust_paths: tuple[str, ...] = ()
    profile_id: str = "copilot-primary-reviewer"
    profile_version: int = 1
    policy_id: str = "reviewer-sealed-read-only"
    policy_version: int = 1
    sandbox_mode: str = "copilot-native"

    def __post_init__(self) -> None:
        """Validate exact reviewer policy pins and non-ambiguous permissions."""
        _require_text(self.configuration_identity, "configuration identity")
        _require_text(self.candidate_scope_id, "candidate scope ID")
        for name, collection in (
            ("required denials", self.required_denials),
            ("allowed grants", self.allowed_grants),
        ):
            if not isinstance(collection, tuple) or any(
                not isinstance(item, Permission) for item in collection
            ):
                raise ValueError(f"{name} must be a tuple of Permission")
            if len(collection) != len(set(collection)):
                raise ValueError(f"{name} contains duplicates")
        if not self.required_denials:
            raise ValueError("at least one protected permission is required")
        if set(self.required_denials) & set(self.allowed_grants):
            raise ValueError("a protected permission cannot also be an allowed grant")
        if not isinstance(self.allowed_saved_trust_paths, tuple):
            raise ValueError("allowed saved trust paths must be a tuple")
        for path in self.allowed_saved_trust_paths:
            _require_text(path, "allowed saved trust path", 4096)
        _require_text(self.profile_id, "reviewer profile ID")
        _require_text(self.policy_id, "reviewer policy ID")
        _require_text(self.sandbox_mode, "sandbox mode")
        for name, value in (("profile_version", self.profile_version),
                            ("policy_version", self.policy_version)):
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class QuiescenceEvidence:
    """Caller observation that the exact attempt and all its children stopped.

    Boolean markers are validated as contract fields; fixture markers do not
    prove real process state. A production caller must obtain this evidence
    from a separately qualified containment and recovery authority.
    """

    attempt_id: str
    configuration_identity: str
    candidate_scope_id: str
    attempt_stopped: bool
    children_stopped: bool
    scope_complete: bool
    source: EvidenceSource
    evidence_reference: str

    def __post_init__(self) -> None:
        """Check the exact attempt binding and all required quiescence fields."""
        if not isinstance(self.attempt_id, str) or not _ATTEMPT_ID_RE.fullmatch(
            self.attempt_id
        ):
            raise ValueError("quiescence attempt ID is invalid")
        _require_text(self.configuration_identity, "configuration identity")
        _require_text(self.candidate_scope_id, "candidate scope ID")
        for name in ("attempt_stopped", "children_stopped", "scope_complete"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be boolean")
        if self.source not in ("fixture", "runtime"):
            raise ValueError("quiescence evidence source is invalid")
        _require_text(self.evidence_reference, "quiescence evidence reference")

    @property
    def proven_quiescent(self) -> bool:
        """Return whether the supplied contract asserts complete quiescence."""
        return self.attempt_stopped and self.children_stopped and self.scope_complete


class ReviewerPolicyBackend(Protocol):
    """Minimal interface for inspecting and changing user-level policy rules."""

    def observe(self, configuration_identity: str,
                candidate_scope_id: str) -> PolicyObservation:
        """Read the complete effective policy for this exact configuration."""

    def add_user_rules(self, configuration_identity: str,
                       rules: tuple[PolicyRule, ...]) -> None:
        """Add only the supplied exact rules without replacing user state."""

    def remove_user_rules(self, configuration_identity: str,
                          rules: tuple[PolicyRule, ...]) -> None:
        """Remove only the supplied exact rules, preserving unrelated edits."""


@dataclass(frozen=True)
class _Intent:
    """Durable journal record for a single scoped policy attempt."""

    attempt_id: str
    controller_run_id: str | None
    controller_attempt_id: str | None
    configuration_identity: str
    candidate_scope_id: str
    status: str
    before: PolicyObservation
    requirements: ReviewerPolicyRequirements
    owned_rules: tuple[PolicyRule, ...]
    created_at: str
    updated_at: str
    failure_code: str | None = None


class ReviewerRuleManager:
    """Serialize and journal temporary reviewer user-level rule changes.

    ``journal_directory`` must already exist as a private directory owned by
    the current OS user. This manager creates no provider configuration and
    launches no process. The backend and evidence source are injected so this
    IP-05C implementation can be exercised using local fixtures only.
    """

    def __init__(self, journal_directory: str | os.PathLike[str], *,
                 lock_timeout: float = 5.0) -> None:
        """Bind the manager to a private durable directory and lock timeout."""
        self._directory = Path(journal_directory)
        if type(lock_timeout) not in (float, int):
            raise ValueError("lock timeout must be a finite non-negative number")
        try:
            timeout = float(lock_timeout)
        except OverflowError:
            raise ValueError("lock timeout must be a finite non-negative number") from None
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("lock timeout must be a finite non-negative number")
        self._lock_timeout = timeout
        _validate_private_directory(self._directory)

    @property
    def production_eligible(self) -> Literal[False]:
        """Expose that IP-05C does not qualify or enable a production launch."""
        return False

    def prepare(
        self,
        requirements: ReviewerPolicyRequirements,
        backend: ReviewerPolicyBackend,
        *,
        controller_run_id: str | None = None,
        controller_attempt_id: str | None = None,
    ) -> "ReviewerRuleLease":
        """Inspect policy, persist intent, and lock one config identity.

        The durable intent is written before returning a lease that can apply
        rules. Optional controller IDs bind the policy lease to one PEACH
        run/attempt while the internal attempt token remains dedicated to rule
        ownership. An unresolved prior intent prevents preparation. Unknown
        policy layers, grants, trust, or sandbox prerequisites fail before
        mutation.
        """
        if not isinstance(requirements, ReviewerPolicyRequirements):
            raise TypeError("reviewer policy requirements are required")
        if (controller_run_id is None) != (controller_attempt_id is None):
            raise ValueError("controller run and attempt IDs must be bound together")
        if controller_run_id is not None:
            _require_text(controller_run_id, "controller run ID", 512)
            _require_text(controller_attempt_id, "controller attempt ID", 512)
        profile = get_role_profile("reviewer")
        _require_profile_match(requirements, profile)
        lock_fd = _acquire_configuration_lock(
            self._directory,
            requirements.configuration_identity,
            self._lock_timeout,
        )
        try:
            self._reject_unresolved(requirements.configuration_identity)
            before = backend.observe(
                requirements.configuration_identity,
                requirements.candidate_scope_id,
            )
            _verify_common(before, requirements, profile)
            _verify_no_conflicting_protected_grants(before, requirements)
            attempt_id = secrets.token_hex(16)
            owned_rules = _make_owned_rules(before, requirements, attempt_id)
            now = _utc_now()
            intent = _Intent(
                attempt_id=attempt_id,
                controller_run_id=controller_run_id,
                controller_attempt_id=controller_attempt_id,
                configuration_identity=requirements.configuration_identity,
                candidate_scope_id=requirements.candidate_scope_id,
                status="prepared",
                before=before,
                requirements=requirements,
                owned_rules=owned_rules,
                created_at=now,
                updated_at=now,
            )
            self._write_intent(intent)
            return ReviewerRuleLease(self, backend, lock_fd, intent, profile)
        except Exception:
            _release_lock(lock_fd)
            raise

    def recover(self, configuration_identity: str,
                backend: ReviewerPolicyBackend,
                quiescence: QuiescenceEvidence) -> None:
        """Reconcile one interrupted intent after exact quiescence is supplied.

        Recovery never reapplies rules. It removes only exact entries carrying
        the persisted attempt owner token, and verifies the original rules
        remain before marking the intent closed. Unknown ownership or drift
        leaves the intent unresolved and blocks future use of this identity.
        """
        _require_text(configuration_identity, "configuration identity")
        lock_fd = _acquire_configuration_lock(
            self._directory, configuration_identity, self._lock_timeout
        )
        try:
            pending = self._pending_intents(configuration_identity)
            if len(pending) != 1:
                if not pending:
                    raise UnresolvedIntentError("no interrupted intent requires recovery")
                raise UnresolvedIntentError(
                    "multiple unresolved intents require manual reconciliation"
                )
            intent = pending[0]
            _verify_quiescence(quiescence, intent)
            self._reconcile(intent, backend, quiescence)
        finally:
            _release_lock(lock_fd)

    def _reject_unresolved(self, configuration_identity: str) -> None:
        pending = self._pending_intents(configuration_identity)
        if pending:
            raise UnresolvedIntentError(
                "configuration has an unresolved reviewer rule intent"
            )

    def _pending_intents(self, configuration_identity: str) -> list[_Intent]:
        key = _identity_digest(configuration_identity)
        prefix = f"intent-{key}-"
        pending: list[_Intent] = []
        for name in os.listdir(self._directory):
            if not name.startswith(prefix) or not name.endswith(".json"):
                continue
            intent = _read_intent(self._directory / name)
            if intent.configuration_identity != configuration_identity:
                raise UnresolvedIntentError("journal identity does not match its filename")
            if intent.status != "closed":
                pending.append(intent)
        return pending

    def _write_intent(self, intent: _Intent) -> None:
        path = _intent_path(self._directory, intent)
        _atomic_write(path, _intent_json(intent))

    def _reconcile(self, intent: _Intent, backend: ReviewerPolicyBackend,
                   quiescence: QuiescenceEvidence) -> None:
        """Complete cleanup for an interrupted attempt under its config lock."""
        _verify_quiescence(quiescence, intent)
        try:
            current = backend.observe(
                intent.configuration_identity, intent.candidate_scope_id
            )
            _verify_reconcilable_snapshot(current, intent)
            if intent.status in ("applied", "active", "blocked"):
                _verify_active_snapshot(current, intent, get_role_profile("reviewer"))
        except Exception as exc:
            self._write_intent(_updated_intent(intent, "blocked", type(exc).__name__))
            raise
        intent = _updated_intent(intent, "cleanup_started")
        self._write_intent(intent)
        try:
            _remove_exact_owned_rules(backend, intent, current)
            final = backend.observe(
                intent.configuration_identity, intent.candidate_scope_id
            )
            _verify_cleanup_result(final, intent, current)
            self._write_intent(_updated_intent(intent, "closed"))
        except Exception as exc:
            self._write_intent(_updated_intent(intent, "cleanup_pending", type(exc).__name__))
            raise


class ReviewerRuleLease:
    """Exclusive configuration lease that carries one rule intent to closure."""

    def __init__(self, manager: ReviewerRuleManager,
                 backend: ReviewerPolicyBackend, lock_fd: int, intent: _Intent,
                 profile: RoleProfile) -> None:
        """Create a lease returned only after its before-state is journaled."""
        self._manager = manager
        self._backend = backend
        self._lock_fd: int | None = lock_fd
        self._intent = intent
        self._profile = profile

    @property
    def attempt_id(self) -> str:
        """Return the journal-bound attempt token used for rule ownership."""
        return self._intent.attempt_id

    @property
    def controller_run_id(self) -> str | None:
        """Return the controller run ID bound to this policy intent, if any."""
        return self._intent.controller_run_id

    @property
    def controller_attempt_id(self) -> str | None:
        """Return the controller attempt ID bound to this policy intent, if any."""
        return self._intent.controller_attempt_id

    @property
    def status(self) -> str:
        """Return the last durable lifecycle status for this lease."""
        return self._intent.status

    @property
    def requirements(self) -> ReviewerPolicyRequirements:
        """Return the exact policy request bound to this locked lease.

        Adapters use this immutable value to ensure their invocation request
        matches the policy intent that was prepared and applied. It does not
        authenticate the caller or enable production launch.
        """
        return self._intent.requirements

    def apply(self) -> PolicyObservation:
        """Apply only planned user rules and verify the resulting policy.

        The status is durably changed to ``applying`` before the backend call.
        An interrupted or failed mutation remains recoverable and is never
        silently rolled back without quiescence evidence.
        """
        self._require_open()
        if self._intent.status != "prepared":
            raise ReviewerPolicyError("rules can only be applied from prepared state")
        current = self._observe()
        _verify_unchanged_before_apply(current, self._intent)
        self._persist("applying")
        try:
            if self._intent.owned_rules:
                self._backend.add_user_rules(
                    self._intent.configuration_identity,
                    self._intent.owned_rules,
                )
            applied = self._observe()
            _verify_active_snapshot(applied, self._intent, self._profile)
            self._persist("applied")
            return applied
        except Exception as exc:
            self._persist("reconcile_required", type(exc).__name__)
            raise ReviewerPolicyError(
                "reviewer rule application needs reconciliation"
            ) from exc

    def revalidate_before_launch(self) -> PolicyObservation:
        """Recheck policy, trust, grants, scope, and owned rules immediately pre-launch.

        This method establishes only that the backend observation matches the
        lifecycle contract at call time. It cannot prevent an uncoordinated
        native configuration writer or authorize/perform a provider launch.
        """
        self._require_open()
        if self._intent.status not in ("applied", "active"):
            raise ReviewerPolicyError("reviewer rules are not in applied state")
        try:
            current = self._observe()
            _verify_active_snapshot(current, self._intent, self._profile)
            _verify_baseline_preserved(current, self._intent)
            self._persist("active")
            return current
        except Exception as exc:
            self._persist("blocked", type(exc).__name__)
            raise PolicyVerificationError(
                "reviewer policy drift blocks launch admission"
            ) from exc

    def close(self, quiescence: QuiescenceEvidence) -> None:
        """Remove only owned rules after exact quiescence and verify cleanup.

        Incomplete or mismatched quiescence evidence leaves rules and the lock
        in place. A backend failure is journaled so a later process can call
        :meth:`ReviewerRuleManager.recover` with fresh quiescence evidence.
        """
        self._require_open()
        _verify_quiescence(quiescence, self._intent)
        try:
            current = self._observe()
            _verify_reconcilable_snapshot(current, self._intent)
            if self._intent.status in ("applied", "active", "blocked"):
                _verify_active_snapshot(current, self._intent, self._profile)
                _verify_owned_rules_present(current, self._intent)
        except Exception as exc:
            self._persist("blocked", type(exc).__name__)
            raise ReviewerPolicyError(
                "reviewer policy or rule ownership is uncertain; protections remain"
            ) from exc
        self._persist("cleanup_started")
        try:
            _remove_exact_owned_rules(self._backend, self._intent, current)
            final = self._observe()
            _verify_cleanup_result(final, self._intent, current)
            self._persist("closed")
        except Exception as exc:
            try:
                self._persist("cleanup_pending", type(exc).__name__)
            except Exception as journal_exc:
                raise ReviewerPolicyError(
                    "cleanup failed and its recovery state could not be journaled"
                ) from journal_exc
            raise ReviewerPolicyError(
                "reviewer rule cleanup needs reconciliation"
            ) from exc
        self._release()

    def _observe(self) -> PolicyObservation:
        value = self._backend.observe(
            self._intent.configuration_identity,
            self._intent.candidate_scope_id,
        )
        if not isinstance(value, PolicyObservation):
            raise PolicyVerificationError("backend returned no verified policy observation")
        return value

    def _persist(self, status: str, failure_code: str | None = None) -> None:
        self._intent = _updated_intent(self._intent, status, failure_code)
        self._manager._write_intent(self._intent)

    def _require_open(self) -> None:
        if self._lock_fd is None:
            raise ReviewerPolicyError("reviewer rule lease is already closed")

    def _release(self) -> None:
        if self._lock_fd is not None:
            _release_lock(self._lock_fd)
            self._lock_fd = None


def _require_profile_match(requirements: ReviewerPolicyRequirements,
                           profile: RoleProfile) -> None:
    """Bind this lifecycle to the declared IP-05A reviewer profile."""
    if (
        requirements.profile_id != profile.profile_id
        or requirements.profile_version != profile.version
        or requirements.policy_id != profile.policy.policy_id
        or requirements.policy_version != profile.policy.version
    ):
        raise PolicyVerificationError("reviewer profile or policy pin does not match")


def _verify_common(observation: PolicyObservation,
                   requirements: ReviewerPolicyRequirements,
                   profile: RoleProfile) -> None:
    """Require known layers, policy identity, grants, trust, and sandbox state."""
    if not isinstance(observation, PolicyObservation):
        raise PolicyVerificationError("backend returned no policy observation")
    if (observation.configuration_identity != requirements.configuration_identity
            or observation.candidate_scope_id != requirements.candidate_scope_id):
        raise PolicyVerificationError("policy observation has the wrong scope")
    if (observation.policy_id != profile.policy.policy_id
            or observation.policy_version != profile.policy.version
            or not observation.policy_verified
            or not observation.effective_fingerprint.strip()):
        raise PolicyVerificationError("effective reviewer policy is missing or unknown")
    if {layer.name for layer in observation.layers} != _REQUIRED_LAYERS:
        raise PolicyVerificationError("managed, user, and repository policy must be inventoried")
    if any(not layer.known for layer in observation.layers):
        raise PolicyVerificationError("an effective policy layer is unknown")
    layer_rule_ids = [rule.rule_id for layer in observation.layers for rule in layer.rules]
    if len(layer_rule_ids) != len(set(layer_rule_ids)):
        raise PolicyVerificationError("policy layers contain ambiguous rule identities")
    if not observation.grants_known:
        raise PolicyVerificationError("inherited or effective grants are unknown")
    if not observation.trust_known:
        raise PolicyVerificationError("saved trust inventory is unknown")
    if observation.saved_trust_paths:
        if observation.trust_effects_confined is not True:
            raise PolicyVerificationError("saved trust effects are unknown or unconfined")
        if not set(observation.saved_trust_paths).issubset(
            set(requirements.allowed_saved_trust_paths)
        ):
            raise PolicyVerificationError("saved trust is outside the approved scope")
    if not observation.sandbox_prerequisites_known:
        raise PolicyVerificationError("native sandbox prerequisites are unknown")
    if (observation.sandbox_mode != requirements.sandbox_mode
            or not observation.sandbox_enabled
            or not observation.sandbox_read_only):
        raise PolicyVerificationError("Copilot native read-only sandbox is not effective")
    if (not observation.policy_control_boundary_known
            or not observation.policy_control_isolated):
        raise PolicyVerificationError(
            "agent and tool routes are not proved unable to weaken reviewer policy"
        )
    allowed = set(requirements.allowed_grants)
    for grant in observation.grants:
        if grant.effect == "allow" and grant.permission not in allowed:
            label = "inherited grant" if grant.inherited else "effective grant"
            raise PolicyVerificationError(f"{label} exceeds the approved policy scope")
    for rule in observation.effective_rules:
        if rule.effect == "allow" and rule.permission not in allowed:
            raise PolicyVerificationError(
                "effective policy rule grants outside the approved scope"
            )


def _verify_no_conflicting_protected_grants(
    observation: PolicyObservation,
    requirements: ReviewerPolicyRequirements,
) -> None:
    """Reject approvals that directly authorize a path the reviewer must not write."""
    protected = set(requirements.required_denials)
    if any(grant.effect == "allow" and grant.permission in protected
           for grant in observation.grants):
        raise PolicyVerificationError("an inherited approval conflicts with a protected path")
    if any(rule.effect == "allow" and rule.permission in protected
           for rule in observation.effective_rules):
        raise PolicyVerificationError("effective policy allows a protected permission")
    user = _layer(observation, "user")
    for rule in user.rules:
        if rule.permission in protected and rule.effect == "allow":
            raise PolicyVerificationError("a user rule grants a protected permission")


def _make_owned_rules(observation: PolicyObservation,
                      requirements: ReviewerPolicyRequirements,
                      attempt_id: str) -> tuple[PolicyRule, ...]:
    """Create unique user-level denies only for missing user-layer entries."""
    user = _layer(observation, "user")
    existing_denials = {
        rule.permission for rule in user.rules if rule.effect == "deny"
    }
    rules: list[PolicyRule] = []
    for index, permission in enumerate(requirements.required_denials):
        if permission in existing_denials:
            continue
        permission_key = hashlib.sha256(
            f"{permission.capability}\0{permission.resource}".encode("utf-8")
        ).hexdigest()[:16]
        rules.append(PolicyRule(
            rule_id=f"peach-ip05c-{attempt_id}-{index}-{permission_key}",
            permission=permission,
            effect="deny",
            owner_attempt=attempt_id,
        ))
    return tuple(rules)


def _verify_unchanged_before_apply(current: PolicyObservation, intent: _Intent) -> None:
    """Reject any policy drift between prepare and the first mutation."""
    _verify_common(current, intent.requirements, get_role_profile("reviewer"))
    if _observation_state(current) != _observation_state(intent.before):
        raise PolicyVerificationError("policy changed after the durable before-state")


def _verify_active_snapshot(observation: PolicyObservation, intent: _Intent,
                            profile: RoleProfile) -> None:
    """Verify every required denial is effective and each owned rule is present."""
    _verify_common(observation, intent.requirements, profile)
    _verify_no_conflicting_protected_grants(observation, intent.requirements)
    effective_denials = {
        rule.permission for rule in observation.effective_rules if rule.effect == "deny"
    }
    if not set(intent.requirements.required_denials).issubset(effective_denials):
        raise PolicyVerificationError("effective policy omits a required protected-path denial")
    _verify_owned_rules_present(observation, intent)
    effective_by_id = {rule.rule_id: rule for rule in observation.effective_rules}
    for owned in intent.owned_rules:
        if effective_by_id.get(owned.rule_id) != owned:
            raise PolicyVerificationError("an owned user rule is not effective")
    _verify_baseline_preserved(observation, intent)


def _verify_owned_rules_present(observation: PolicyObservation, intent: _Intent) -> None:
    """Require each planned owned entry to exist exactly in the user layer."""
    user = _layer(observation, "user")
    by_id = {rule.rule_id: rule for rule in user.rules}
    for owned in intent.owned_rules:
        if by_id.get(owned.rule_id) != owned:
            raise OwnershipUncertainError("launcher-owned rule is missing or changed")


def _verify_baseline_preserved(observation: PolicyObservation, intent: _Intent) -> None:
    """Require original rules to remain unchanged while preserving later additions."""
    before_layers = {layer.name: layer for layer in intent.before.layers}
    current_layers = {layer.name: layer for layer in observation.layers}
    for layer_name in _REQUIRED_LAYERS - {"user"}:
        if current_layers.get(layer_name) != before_layers.get(layer_name):
            raise OwnershipUncertainError("a non-user policy layer changed during the attempt")
    original_user = before_layers["user"].rules
    current_user = current_layers["user"].rules
    current_by_id = {rule.rule_id: rule for rule in current_user}
    for rule in original_user:
        if current_by_id.get(rule.rule_id) != rule:
            raise OwnershipUncertainError("an existing user rule changed during the attempt")
    owned_by_id = {rule.rule_id: rule for rule in intent.owned_rules}
    for rule in current_user:
        if rule.rule_id in owned_by_id and rule != owned_by_id[rule.rule_id]:
            raise OwnershipUncertainError("an attempt-owned rule ID has different contents")
        if rule.owner_attempt == intent.attempt_id and owned_by_id.get(rule.rule_id) != rule:
            raise OwnershipUncertainError("an unjournaled rule carries this attempt owner")
    for layer in observation.layers:
        for rule in layer.rules:
            if (rule.owner_attempt == intent.attempt_id
                    and owned_by_id.get(rule.rule_id) != rule):
                raise OwnershipUncertainError(
                    "an unjournaled policy-layer rule carries this attempt owner"
                )
    for rule in observation.effective_rules:
        if (rule.owner_attempt == intent.attempt_id
                and owned_by_id.get(rule.rule_id) != rule):
            raise OwnershipUncertainError(
                "an unjournaled effective rule carries this attempt owner"
            )


def _verify_reconcilable_snapshot(observation: PolicyObservation,
                                 intent: _Intent) -> None:
    """Verify exact scope and safe inventories before recovery can remove rules."""
    _verify_common(observation, intent.requirements, get_role_profile("reviewer"))
    _verify_no_conflicting_protected_grants(observation, intent.requirements)
    _verify_baseline_preserved(observation, intent)
    user = _layer(observation, "user")
    owned = {rule.rule_id: rule for rule in intent.owned_rules}
    for rule in user.rules:
        if rule.rule_id in owned and rule != owned[rule.rule_id]:
            raise OwnershipUncertainError("attempt-owned rule cannot be attributed safely")


def _remove_exact_owned_rules(backend: ReviewerPolicyBackend, intent: _Intent,
                              observation: PolicyObservation) -> None:
    """Ask the backend to remove only present, exact, attempt-owned entries."""
    user = _layer(observation, "user")
    by_id = {rule.rule_id: rule for rule in user.rules}
    present: list[PolicyRule] = []
    for owned in intent.owned_rules:
        current = by_id.get(owned.rule_id)
        if current is not None and current != owned:
            raise OwnershipUncertainError("attempt-owned rule changed before cleanup")
        if current is not None:
            present.append(owned)
    if present:
        backend.remove_user_rules(intent.configuration_identity, tuple(present))


def _verify_cleanup_result(final: PolicyObservation, intent: _Intent,
                           observed_before_cleanup: PolicyObservation) -> None:
    """Verify owned entries are gone and all unrelated observed edits remain."""
    _verify_common(final, intent.requirements, get_role_profile("reviewer"))
    _verify_no_conflicting_protected_grants(final, intent.requirements)
    if (final.policy_id != intent.before.policy_id
            or final.policy_version != intent.before.policy_version):
        raise PolicyVerificationError("effective reviewer policy identity changed during cleanup")
    before_layers = {layer.name: layer for layer in observed_before_cleanup.layers}
    final_layers = {layer.name: layer for layer in final.layers}
    owned_ids = {rule.rule_id for rule in intent.owned_rules}
    for name in _REQUIRED_LAYERS - {"user"}:
        if final_layers.get(name) != before_layers.get(name):
            raise OwnershipUncertainError("a non-user policy layer changed during cleanup")
    final_user = {rule.rule_id: rule for rule in final_layers["user"].rules}
    if owned_ids & final_user.keys():
        raise OwnershipUncertainError("owned temporary rules remain after cleanup")
    if any(rule.rule_id in owned_ids or rule.owner_attempt == intent.attempt_id
           for rule in final.effective_rules):
        raise OwnershipUncertainError("attempt-owned rules remain effective after cleanup")
    # Every rule observed before removal, except owned rules, must remain exact.
    # New unrelated edits are allowed and preserved by the backend contract.
    for rule in before_layers["user"].rules:
        if rule.rule_id in owned_ids:
            continue
        if final_user.get(rule.rule_id) != rule:
            raise OwnershipUncertainError("an unrelated rule changed during cleanup")
    for rule in final_layers["user"].rules:
        if rule.owner_attempt == intent.attempt_id:
            raise OwnershipUncertainError("unrecorded rule carries this attempt owner")
    if (_observation_state_without_fingerprint(final)
            == _observation_state_without_fingerprint(intent.before)
            and final.effective_fingerprint != intent.before.effective_fingerprint):
        raise PolicyVerificationError(
            "effective policy fingerprint changed without a policy-state change"
        )


def _verify_quiescence(evidence: QuiescenceEvidence, intent: _Intent) -> None:
    """Bind complete quiescence assertions to the exact unresolved intent."""
    if not isinstance(evidence, QuiescenceEvidence):
        raise QuiescenceRequiredError("quiescence evidence is required")
    if (evidence.attempt_id != intent.attempt_id
            or evidence.configuration_identity != intent.configuration_identity
            or evidence.candidate_scope_id != intent.candidate_scope_id):
        raise QuiescenceRequiredError("quiescence evidence has the wrong scope")
    if not evidence.proven_quiescent:
        raise QuiescenceRequiredError("attempt or descendants may still be active")


def _layer(observation: PolicyObservation, name: LayerName) -> PolicyLayer:
    """Return one unique layer from an already structurally validated snapshot."""
    matches = [layer for layer in observation.layers if layer.name == name]
    if len(matches) != 1:
        raise PolicyVerificationError(f"policy layer {name} is missing or ambiguous")
    return matches[0]


def _observation_state(observation: PolicyObservation) -> str:
    """Hash the policy state while excluding volatile evidence references."""
    body = _observation_dict(observation)
    body.pop("source")
    body.pop("evidence_reference")
    encoded = _canonical_json(body).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _observation_state_without_fingerprint(observation: PolicyObservation) -> str:
    """Hash observed policy contents without provenance or fingerprint metadata."""
    body = _observation_dict(observation)
    body.pop("source")
    body.pop("evidence_reference")
    body.pop("effective_fingerprint")
    return hashlib.sha256(_canonical_json(body).encode("utf-8")).hexdigest()


def _updated_intent(intent: _Intent, status: str,
                    failure_code: str | None = None) -> _Intent:
    """Return a copy with a new durable transition timestamp and safe failure label."""
    return _Intent(
        attempt_id=intent.attempt_id,
        controller_run_id=intent.controller_run_id,
        controller_attempt_id=intent.controller_attempt_id,
        configuration_identity=intent.configuration_identity,
        candidate_scope_id=intent.candidate_scope_id,
        status=status,
        before=intent.before,
        requirements=intent.requirements,
        owned_rules=intent.owned_rules,
        created_at=intent.created_at,
        updated_at=_utc_now(),
        failure_code=failure_code,
    )


def _utc_now() -> str:
    """Return a canonical UTC timestamp for the intent ledger."""
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _identity_digest(configuration_identity: str) -> str:
    """Derive a path-safe, non-reversible config key for lock and journal names."""
    return hashlib.sha256(configuration_identity.encode("utf-8")).hexdigest()


def _intent_path(directory: Path, intent: _Intent) -> Path:
    """Return the stable file path for one scoped durable intent."""
    key = _identity_digest(intent.configuration_identity)
    return directory / f"intent-{key}-{intent.attempt_id}.json"


def _lock_path(directory: Path, configuration_identity: str) -> Path:
    """Return the per-configuration advisory lock path."""
    return directory / f"config-{_identity_digest(configuration_identity)}.lock"


def _acquire_configuration_lock(directory: Path, configuration_identity: str,
                                timeout: float) -> int:
    """Acquire an exclusive advisory lock without silently waiting forever."""
    if not hasattr(fcntl, "flock"):
        raise ReviewerPolicyError("this platform has no supported advisory file lock")
    path = _lock_path(directory, configuration_identity)
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError as exc:
        raise ReviewerPolicyError("could not open the configuration lock") from exc
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid()
                or stat.S_IMODE(metadata.st_mode) & 0o077):
            raise ReviewerPolicyError("configuration lock is not a private regular file")
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return descriptor
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise LockTimeoutError("configuration identity is already locked")
                time.sleep(min(0.01, max(0.0, deadline - time.monotonic())))
    except Exception:
        os.close(descriptor)
        raise


def _release_lock(descriptor: int) -> None:
    """Release and close one held advisory lock descriptor."""
    try:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


def _validate_private_directory(directory: Path) -> None:
    """Require a private owned journal directory and non-writable ancestors."""
    try:
        absolute = directory.absolute()
        parts = absolute.parts
        current = Path(parts[0])
        for component in parts[1:]:
            current = current / component
            metadata = os.lstat(current)
            if stat.S_ISLNK(metadata.st_mode):
                raise ReviewerPolicyError("journal path contains a symlink")
            if not stat.S_ISDIR(metadata.st_mode):
                raise ReviewerPolicyError("journal path component is not a directory")
            writable_by_others = bool(stat.S_IMODE(metadata.st_mode) & 0o022)
            sticky = bool(stat.S_IMODE(metadata.st_mode) & stat.S_ISVTX)
            if writable_by_others and not sticky:
                raise ReviewerPolicyError("journal path has an untrusted writable ancestor")
        metadata = os.stat(absolute, follow_symlinks=False)
    except OSError as exc:
        raise ReviewerPolicyError("journal directory must already exist") from exc
    if (not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid()
            or stat.S_IMODE(metadata.st_mode) & 0o077):
        raise ReviewerPolicyError("journal directory must be private and owned by this user")


def _atomic_write(path: Path, content: bytes) -> None:
    """Atomically replace a private journal file and fsync file and directory."""
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor: int | None = None
    try:
        descriptor = os.open(temporary, flags, 0o600)
        with os.fdopen(descriptor, "wb", closefd=True) as stream:
            descriptor = None
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except Exception:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def _read_intent(path: Path) -> _Intent:
    """Read and strictly validate one bounded, private intent record."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise UnresolvedIntentError("could not safely read reviewer intent") from exc
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid()
                or stat.S_IMODE(metadata.st_mode) & 0o077
                or metadata.st_size > MAX_JOURNAL_BYTES):
            raise UnresolvedIntentError("reviewer intent is not a private bounded file")
        with os.fdopen(descriptor, "rb", closefd=True) as stream:
            raw = stream.read(MAX_JOURNAL_BYTES + 1)
        if len(raw) > MAX_JOURNAL_BYTES:
            raise UnresolvedIntentError("reviewer intent exceeds its size limit")
    except Exception:
        # fdopen takes ownership only after it is entered. Close if fstat failed.
        try:
            os.close(descriptor)
        except OSError:
            pass
        raise
    try:
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(text, object_pairs_hook=_unique_object,
                           parse_constant=_reject_constant)
        return _intent_from_dict(value)
    except (UnicodeError, ValueError, TypeError, RecursionError) as exc:
        raise UnresolvedIntentError("reviewer intent is malformed or unsupported") from exc


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON object keys in the durable ledger."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    """Reject non-standard JSON numeric constants."""
    raise ValueError(f"invalid JSON constant: {value}")


def _canonical_json(value: object) -> str:
    """Serialize a JSON-compatible object in deterministic compact form."""
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":"))


def _permission_dict(permission: Permission) -> dict[str, str]:
    return {"capability": permission.capability, "resource": permission.resource}


def _rule_dict(rule: PolicyRule) -> dict[str, object]:
    return {
        "rule_id": rule.rule_id,
        "permission": _permission_dict(rule.permission),
        "effect": rule.effect,
        "owner_attempt": rule.owner_attempt,
    }


def _grant_dict(grant: PermissionGrant) -> dict[str, object]:
    return {
        "permission": _permission_dict(grant.permission),
        "effect": grant.effect,
        "origin": grant.origin,
        "inherited": grant.inherited,
    }


def _observation_dict(observation: PolicyObservation) -> dict[str, object]:
    return {
        "configuration_identity": observation.configuration_identity,
        "candidate_scope_id": observation.candidate_scope_id,
        "policy_id": observation.policy_id,
        "policy_version": observation.policy_version,
        "effective_fingerprint": observation.effective_fingerprint,
        "policy_verified": observation.policy_verified,
        "layers": [
            {"name": layer.name, "known": layer.known,
             "rules": [_rule_dict(rule) for rule in layer.rules]}
            for layer in observation.layers
        ],
        "effective_rules": [_rule_dict(rule) for rule in observation.effective_rules],
        "grants": [_grant_dict(grant) for grant in observation.grants],
        "grants_known": observation.grants_known,
        "saved_trust_paths": list(observation.saved_trust_paths),
        "trust_known": observation.trust_known,
        "trust_effects_confined": observation.trust_effects_confined,
        "sandbox_mode": observation.sandbox_mode,
        "sandbox_enabled": observation.sandbox_enabled,
        "sandbox_read_only": observation.sandbox_read_only,
        "sandbox_prerequisites_known": observation.sandbox_prerequisites_known,
        "policy_control_boundary_known": observation.policy_control_boundary_known,
        "policy_control_isolated": observation.policy_control_isolated,
        "source": observation.source,
        "evidence_reference": observation.evidence_reference,
    }


def _requirements_dict(requirements: ReviewerPolicyRequirements) -> dict[str, object]:
    return {
        "configuration_identity": requirements.configuration_identity,
        "candidate_scope_id": requirements.candidate_scope_id,
        "required_denials": [_permission_dict(item)
                             for item in requirements.required_denials],
        "allowed_grants": [_permission_dict(item)
                           for item in requirements.allowed_grants],
        "allowed_saved_trust_paths": list(requirements.allowed_saved_trust_paths),
        "profile_id": requirements.profile_id,
        "profile_version": requirements.profile_version,
        "policy_id": requirements.policy_id,
        "policy_version": requirements.policy_version,
        "sandbox_mode": requirements.sandbox_mode,
    }


def _intent_json(intent: _Intent) -> bytes:
    body = {
        "schema_version": 2,
        "attempt_id": intent.attempt_id,
        "controller_run_id": intent.controller_run_id,
        "controller_attempt_id": intent.controller_attempt_id,
        "configuration_identity": intent.configuration_identity,
        "candidate_scope_id": intent.candidate_scope_id,
        "status": intent.status,
        "before": _observation_dict(intent.before),
        "requirements": _requirements_dict(intent.requirements),
        "owned_rules": [_rule_dict(rule) for rule in intent.owned_rules],
        "created_at": intent.created_at,
        "updated_at": intent.updated_at,
        "failure_code": intent.failure_code,
    }
    return (_canonical_json(body) + "\n").encode("utf-8")


def _exact_keys(value: object, keys: set[str], label: str) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError(f"{label} schema mismatch")
    return value


def _permission_from(value: object) -> Permission:
    data = _exact_keys(value, {"capability", "resource"}, "permission")
    return Permission(data["capability"], data["resource"])


def _rule_from(value: object) -> PolicyRule:
    data = _exact_keys(value, {"rule_id", "permission", "effect", "owner_attempt"}, "rule")
    return PolicyRule(data["rule_id"], _permission_from(data["permission"]),
                      data["effect"], data["owner_attempt"])


def _observation_from(value: object) -> PolicyObservation:
    keys = {
        "configuration_identity", "candidate_scope_id", "policy_id", "policy_version",
        "effective_fingerprint", "policy_verified", "layers", "effective_rules",
        "grants", "grants_known", "saved_trust_paths", "trust_known",
        "trust_effects_confined", "sandbox_mode", "sandbox_enabled",
        "sandbox_read_only", "sandbox_prerequisites_known",
        "policy_control_boundary_known", "policy_control_isolated", "source",
        "evidence_reference",
    }
    data = _exact_keys(value, keys, "policy observation")
    layers_value = data["layers"]
    if not isinstance(layers_value, list):
        raise ValueError("policy layers must be a list")
    layers: list[PolicyLayer] = []
    for item in layers_value:
        layer = _exact_keys(item, {"name", "known", "rules"}, "policy layer")
        if not isinstance(layer["rules"], list):
            raise ValueError("policy layer rules must be a list")
        layers.append(PolicyLayer(layer["name"], layer["known"],
                                  tuple(_rule_from(rule) for rule in layer["rules"])))
    grants_value = data["grants"]
    if not isinstance(grants_value, list):
        raise ValueError("grants must be a list")
    grants: list[PermissionGrant] = []
    for item in grants_value:
        grant = _exact_keys(item, {"permission", "effect", "origin", "inherited"}, "grant")
        grants.append(PermissionGrant(_permission_from(grant["permission"]),
                                      grant["effect"], grant["origin"],
                                      grant["inherited"]))
    if not isinstance(data["effective_rules"], list):
        raise ValueError("effective rules must be a list")
    if not isinstance(data["saved_trust_paths"], list):
        raise ValueError("saved trust paths must be a list")
    return PolicyObservation(
        configuration_identity=data["configuration_identity"],
        candidate_scope_id=data["candidate_scope_id"],
        policy_id=data["policy_id"],
        policy_version=data["policy_version"],
        effective_fingerprint=data["effective_fingerprint"],
        policy_verified=data["policy_verified"],
        layers=tuple(layers),
        effective_rules=tuple(_rule_from(rule) for rule in data["effective_rules"]),
        grants=tuple(grants),
        grants_known=data["grants_known"],
        saved_trust_paths=tuple(data["saved_trust_paths"]),
        trust_known=data["trust_known"],
        trust_effects_confined=data["trust_effects_confined"],
        sandbox_mode=data["sandbox_mode"],
        sandbox_enabled=data["sandbox_enabled"],
        sandbox_read_only=data["sandbox_read_only"],
        sandbox_prerequisites_known=data["sandbox_prerequisites_known"],
        policy_control_boundary_known=data["policy_control_boundary_known"],
        policy_control_isolated=data["policy_control_isolated"],
        source=data["source"],
        evidence_reference=data["evidence_reference"],
    )


def _requirements_from(value: object) -> ReviewerPolicyRequirements:
    keys = {
        "configuration_identity", "candidate_scope_id", "required_denials",
        "allowed_grants", "allowed_saved_trust_paths", "profile_id",
        "profile_version", "policy_id", "policy_version", "sandbox_mode",
    }
    data = _exact_keys(value, keys, "requirements")
    for name in ("required_denials", "allowed_grants", "allowed_saved_trust_paths"):
        if not isinstance(data[name], list):
            raise ValueError(f"{name} must be a list")
    return ReviewerPolicyRequirements(
        configuration_identity=data["configuration_identity"],
        candidate_scope_id=data["candidate_scope_id"],
        required_denials=tuple(_permission_from(item) for item in data["required_denials"]),
        allowed_grants=tuple(_permission_from(item) for item in data["allowed_grants"]),
        allowed_saved_trust_paths=tuple(data["allowed_saved_trust_paths"]),
        profile_id=data["profile_id"],
        profile_version=data["profile_version"],
        policy_id=data["policy_id"],
        policy_version=data["policy_version"],
        sandbox_mode=data["sandbox_mode"],
    )


def _intent_from_dict(value: object) -> _Intent:
    legacy_keys = {
        "schema_version", "attempt_id", "configuration_identity", "candidate_scope_id",
        "status", "before", "requirements", "owned_rules", "created_at",
        "updated_at", "failure_code",
    }
    controller_keys = legacy_keys | {"controller_run_id", "controller_attempt_id"}
    if not isinstance(value, dict):
        raise ValueError("reviewer intent schema mismatch")
    schema_version = value.get("schema_version")
    if type(schema_version) is not int:
        raise ValueError("unsupported reviewer intent schema")
    if schema_version == 1:
        data = _exact_keys(value, legacy_keys, "reviewer intent")
        controller_run_id = None
        controller_attempt_id = None
    elif schema_version == 2:
        data = _exact_keys(value, controller_keys, "reviewer intent")
        controller_run_id = data["controller_run_id"]
        controller_attempt_id = data["controller_attempt_id"]
    else:
        raise ValueError("unsupported reviewer intent schema")
    if not isinstance(data["owned_rules"], list):
        raise ValueError("owned rules must be a list")
    intent = _Intent(
        attempt_id=data["attempt_id"],
        controller_run_id=controller_run_id,
        controller_attempt_id=controller_attempt_id,
        configuration_identity=data["configuration_identity"],
        candidate_scope_id=data["candidate_scope_id"],
        status=data["status"],
        before=_observation_from(data["before"]),
        requirements=_requirements_from(data["requirements"]),
        owned_rules=tuple(_rule_from(item) for item in data["owned_rules"]),
        created_at=data["created_at"],
        updated_at=data["updated_at"],
        failure_code=data["failure_code"],
    )
    if (not isinstance(intent.attempt_id, str)
            or not _ATTEMPT_ID_RE.fullmatch(intent.attempt_id)
            or intent.status not in {
                "prepared", "applying", "applied", "active", "blocked",
                "reconcile_required", "cleanup_started", "cleanup_pending", "closed",
            }
            or intent.configuration_identity != intent.requirements.configuration_identity
            or intent.candidate_scope_id != intent.requirements.candidate_scope_id
            or intent.before.configuration_identity != intent.configuration_identity
            or intent.before.candidate_scope_id != intent.candidate_scope_id
            or (intent.controller_run_id is None)
            != (intent.controller_attempt_id is None)
            or not isinstance(intent.created_at, str)
            or not isinstance(intent.updated_at, str)
            or (intent.failure_code is not None and not isinstance(intent.failure_code, str))):
        raise ValueError("reviewer intent identity or status is invalid")
    if intent.controller_run_id is not None:
        _require_text(intent.controller_run_id, "controller run ID", 512)
        _require_text(intent.controller_attempt_id, "controller attempt ID", 512)
    if any(rule.owner_attempt != intent.attempt_id or rule.effect != "deny"
           for rule in intent.owned_rules):
        raise ValueError("reviewer intent ownership binding is invalid")
    if intent.owned_rules != _make_owned_rules(
        intent.before, intent.requirements, intent.attempt_id
    ):
        raise ValueError("reviewer intent owned rules do not match its before-state")
    return intent
