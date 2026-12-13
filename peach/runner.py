"""Coordinate candidate-bound implementation, review, and acceptance stages.

The runner owns stage ordering and durable lifecycle transitions. Provider
launch, test execution, and human evidence remain behind qualified ports; the
default product registries intentionally fail closed until those authorities
are registered. This module never starts a process by itself.
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict, dataclass, replace as dataclass_replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Callable, Literal, NoReturn, Protocol, TypeVar, cast

from .artifacts import ArtifactStore, utc_timestamp
from .checks import CheckContractConfirmationError, load_check_contracts
from .candidate import (
    CandidateError,
    candidate_transaction_lock,
    inspect_candidate_seal,
    load_candidate_seal,
    verify_candidate,
    workspace_identity_digest,
)
from .decisions import (
    AcceptanceBlockedError,
    AcceptancePolicy,
    ApprovalDecision,
    CriterionDecision,
    CriterionEvidenceAuthority,
    CumulativeChecksAuthority,
    DecisionError,
    EvaluationBinding,
    HumanResponseAuthority,
    OwnerOverride,
    RejectionFeedback,
    RuntimeReviewAuthority,
    StaleDecisionError,
    StepDecisionResult,
    _DECISION_FIELDS,
    _LEGACY_DECISION_FIELDS,
    _RECORD_FORMAT,
    _accepted_steps,
    _event_step_id,
    _evaluation_binding,
    _human_response_bundle,
    _validate_binding,
    _validate_decision_lifecycle,
    _validate_rejection,
    _verify_persisted_human_responses,
    decide_step,
    load_accepted_step_result,
    record_evaluation,
    record_review,
    validate_persisted_cumulative_checks,
    verify_final_cumulative_checks,
)
from .plan import (
    ConfirmedPlan,
    PlanItem,
    PlanReconciliationRequired,
    PlanSourceChangedError,
    lock_confirmed_plan_source,
    load_confirmed_plan,
    load_confirmed_plan_record,
)
from .report import (
    FinalReportError,
    FinalReportReplayError,
    _event_attempt_roles,
    _handover_event_after_acceptance,
    _register_attempt_role,
    _validate_accepted_step_coder_lifecycle,
    build_final_check_attempt_document,
    build_final_report_document,
    load_final_check_attempt,
    seal_final_check_attempt,
    seal_final_report,
    validate_final_report_for_completion,
    validate_run_plan_binding,
)
from .review import (
    FindingDisposition,
    FindingDispositionEvidence,
    ReviewBinding,
    ReviewExpectation,
    ReviewEnvelope,
    ReviewProtocolError,
    VerifiedReview,
    _read_disposition_evidence,
    _read_stored_review,
    load_review_history,
    load_verified_review,
    publish_finding_disposition_evidence,
)
from .sessions import (
    HandoverPacket,
    HandoverReceipt,
    SessionContractError,
    SessionEvidence,
    SessionScope,
    validate_native_session_id,
    verify_handover_receipt,
)
from .state import (
    AuditEvent,
    RunLifecycleConflictError,
    RunState,
    StateConflictError,
    StateStore,
)
from .workspace import ManagedWorkspace, WorkspaceError


_DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
_RUN_PLAN_BINDING_FORMAT = "peach-run-plan-binding-1"
_RUN_PLAN_BINDING_FIELDS = {
    "format",
    "run_id",
    "plan_digest",
    "execution_revision",
    "check_contract_digest",
    "workspace_identity_digest",
}
_RUNNER_CHECKPOINT_FORMAT = "peach-runner-checkpoint-5"
_PREVIOUS_RUNNER_CHECKPOINT_FORMAT = "peach-runner-checkpoint-4"
_OLDER_RUNNER_CHECKPOINT_FORMAT = "peach-runner-checkpoint-3"
_LEGACY_RUNNER_CHECKPOINT_FORMAT = "peach-runner-checkpoint-2"
_OLDEST_RUNNER_CHECKPOINT_FORMAT = "peach-runner-checkpoint-1"
_HELD_RECOVERY_STAGES = frozenset(
    {
        "paused",
        "waiting",
        "waiting_for_owner",
        "blocked",
        "stopped",
        "failed",
        "resumable",
    }
)
_RUNNER_CHECKPOINT_FIELDS = {
    "format",
    "run_id",
    "step_id",
    "active_stage",
    "command_id",
    "attempt_id",
    "coder_attempt_id",
    "coder_session_id",
    "reviewer_session_id",
    "candidate_digest",
    "finding_ids",
    "evidence_references",
    "reason",
    "created_at",
    "repair_context",
    "repair_context_reference",
    "failure_category",
    "failure_type",
    "failure_code",
    "provider_status",
    "output_state",
    "failure_evidence_reference",
    "plan_digest",
    "execution_revision",
    "check_contract_digest",
    "workspace_identity_digest",
    "coder_scope",
    "handover_scope",
    "next_step_id",
}
_PREVIOUS_RUNNER_CHECKPOINT_FIELDS = _RUNNER_CHECKPOINT_FIELDS - {
    "next_step_id",
}
_OLDER_RUNNER_CHECKPOINT_FIELDS = _PREVIOUS_RUNNER_CHECKPOINT_FIELDS - {
    "handover_scope",
}
_LEGACY_RUNNER_CHECKPOINT_FIELDS = _OLDER_RUNNER_CHECKPOINT_FIELDS - {
    "coder_attempt_id",
}
_OLDEST_RUNNER_CHECKPOINT_FIELDS = _LEGACY_RUNNER_CHECKPOINT_FIELDS - {
    "plan_digest",
    "execution_revision",
    "check_contract_digest",
    "workspace_identity_digest",
    "coder_scope",
}
_MAX_REPAIR_ATTEMPTS = 100
_MAX_REVIEW_ATTEMPTS = 100
_Result = TypeVar("_Result")


class RunnerError(RuntimeError):
    """A workflow stage cannot safely continue or advance."""


class RunnerBlockedError(RunnerError):
    """A required handback, authority, or evidence gate is unavailable."""


class ProviderOutputError(RunnerBlockedError):
    """A role returned no usable result or a structurally invalid result."""

    def __init__(
        self,
        role: str,
        *,
        output_state: Literal["not_returned", "malformed"],
        evidence_reference: str | None = None,
    ) -> None:
        """Expose bounded classification fields without retaining raw output."""
        self.output_state = output_state
        self.error_code = f"{output_state}_{role}"
        detail = (
            "returned no result"
            if output_state == "not_returned"
            else "returned an invalid result"
        )
        super().__init__(f"The {role} provider {detail}")
        self.evidence_reference = evidence_reference


class ReusedCoderSessionError(RunnerBlockedError):
    """A preflight selected a coder session already used by an accepted step."""

    def __init__(
        self, native_session_id: str, evidence_reference: str | None = None
    ) -> None:
        """Retain the rejected identity in the bounded recovery checkpoint."""
        super().__init__("A new plan step requires a fresh coder session")
        self.coder_session_id = native_session_id
        self.error_code = "reused_coder_session"
        self.evidence_reference = evidence_reference


class ReusedReviewerSessionError(RunnerBlockedError):
    """A reviewer preflight selected a session already used in this run."""

    def __init__(self, native_session_id: str, evidence_reference: str) -> None:
        """Retain the rejected identity and evidence for reconciliation."""
        super().__init__("Each independent review round requires a fresh session")
        self.native_session_id = native_session_id
        self.error_code = "reused_reviewer_session"
        self.evidence_reference = evidence_reference


class ReconciliationRequired(RunnerBlockedError):
    """An attempt has uncertain effects and requires explicit reconciliation."""

    def __init__(self, message: str, checkpoint_digest: str) -> None:
        """Retain the durable checkpoint reference for the operator."""
        super().__init__(message)
        self.checkpoint_digest = checkpoint_digest


class RecoveryAuthorizationError(RunnerBlockedError):
    """The configured human authority rejected a recovery response."""


class ConcurrentRunError(RunnerError):
    """Another call is already advancing this runner instance."""


AttemptRole = Literal["coder", "reviewer", "test", "handover"]
SelfReviewVerdict = Literal["clear", "findings", "blocked"]
ContinuationPhase = Literal["fix", "handover"]
RecoveryAction = Literal["retry", "switch", "replace"]


@dataclass(frozen=True)
class RecoveryAuthorization:
    """Authenticated operator choice for one exact held runner checkpoint."""

    action: RecoveryAction
    actor: str
    checkpoint_digest: str
    rationale: str
    evidence_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Reject incomplete or malformed recovery responses."""
        if self.action not in {"retry", "switch", "replace"}:
            raise RunnerBlockedError("Unknown recovery action")
        _require_text(self.actor, "Recovery actor")
        _require_digest(self.checkpoint_digest, "Recovery checkpoint digest")
        _require_text(self.rationale, "Recovery rationale")
        if not isinstance(self.evidence_references, tuple) or any(
            not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None
            for value in self.evidence_references
        ):
            raise RunnerBlockedError("Recovery evidence references are invalid")
        if len(self.evidence_references) != len(set(self.evidence_references)):
            raise RunnerBlockedError("Recovery evidence references must be unique")


class AttemptLease(Protocol):
    """Evidence that one external role attempt owns its exclusive boundary."""

    def verify_quiescent(self) -> None:
        """Require the role process and its owned descendants to have exited."""


class AttemptCoordinator(Protocol):
    """Acquire qualified single-attempt ownership for one external operation."""

    def claim(
        self,
        run_id: str,
        step_id: str,
        role: AttemptRole,
        attempt_id: str,
    ) -> AbstractContextManager[AttemptLease]:
        """Return an exclusive lease; failure must prevent the operation."""


class RecoveryDecisionAuthority(Protocol):
    """Authenticate current and replayed operator recovery decisions.

    A qualified implementation binds the current OS principal, configured
    human authority, exact held checkpoint, request, selected coder scope,
    action, and rationale. It must also establish process quiescence and
    reconcile uncertain external effects before authorizing a retry or switch.
    A destination verifier checks the current project provider allowlist,
    coder-role profile qualification, and billing authority for the exact
    destination scope. It may receive no prior scope when Owner-authorized
    replacement is repairing an older checkpoint without a recoverable scope.
    Current and persisted decision attestations bind that result.
    """

    identity: str

    def verify_switch_destination(
        self,
        artifacts: ArtifactStore,
        policy: AcceptancePolicy,
        request: StepRunRequest,
        previous_scope: SessionScope | None,
    ) -> bool:
        """Verify allowlist, coder qualification, and billing for the destination."""

    def verify_current_decision(
        self,
        artifacts: ArtifactStore,
        policy: AcceptancePolicy,
        request: StepRunRequest,
        decision: RecoveryAuthorization,
        checkpoint: dict[str, object],
    ) -> str:
        """Persist and return an attestation for this exact current response."""

    def verify_persisted_decision(
        self,
        artifacts: ArtifactStore,
        policy: AcceptancePolicy,
        request: StepRunRequest,
        decision_record: dict[str, object],
        attestation_reference: str,
    ) -> bool:
        """Revalidate a retained recovery-decision attestation."""


@dataclass(frozen=True)
class StepRunRequest:
    """Exact, owner-confirmed inputs for one runner step.

    The plan and workspace digests bind all later candidate, check, review,
    acceptance, and handover evidence. ``next_step_id`` and
    ``handover_scope`` are both absent only for a final step.
    """

    run_id: str
    step_id: str
    plan_digest: str
    execution_revision: str
    check_contract_digest: str
    workspace_identity_digest: str
    implementation_prompt: str
    reviewer_prompt: str
    coder_scope: SessionScope
    next_step_id: str | None = None
    handover_scope: SessionScope | None = None
    max_fix_attempts: int = 3
    max_review_attempts: int = 3

    def __post_init__(self) -> None:
        """Reject incomplete scope and unbounded retry requests."""
        for name in ("run_id", "step_id", "execution_revision"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name.replace('_', ' ').title()} is required")
        for name in (
            "plan_digest",
            "check_contract_digest",
            "workspace_identity_digest",
        ):
            if (
                not isinstance(getattr(self, name), str)
                or _DIGEST_RE.fullmatch(getattr(self, name)) is None
            ):
                raise ValueError(f"{name.replace('_', ' ').title()} is invalid")
        for name in ("implementation_prompt", "reviewer_prompt"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name.replace('_', ' ').title()} is required")
        if not isinstance(self.coder_scope, SessionScope):
            raise ValueError("The coder session scope is required")
        if (self.next_step_id is None) != (self.handover_scope is None):
            raise ValueError("A next step and handover scope must be supplied together")
        if self.next_step_id is not None and (
            not isinstance(self.next_step_id, str) or not self.next_step_id.strip()
        ):
            raise ValueError("The next step ID must be non-empty text")
        if self.handover_scope is not None and not isinstance(
            self.handover_scope, SessionScope
        ):
            raise ValueError("The handover recipient scope is invalid")
        for name in ("max_fix_attempts", "max_review_attempts"):
            count = getattr(self, name)
            if type(count) is not int or not 1 <= count <= (
                _MAX_REPAIR_ATTEMPTS
                if name == "max_fix_attempts"
                else _MAX_REVIEW_ATTEMPTS
            ):
                raise ValueError(f"{name.replace('_', ' ').title()} is out of range")


@dataclass(frozen=True)
class CoderHandback:
    """Candidate and session identity returned after an implementation turn."""

    attempt_id: str
    session: SessionEvidence
    candidate_digest: str
    evidence_reference: str

    def __post_init__(self) -> None:
        """Require exact attempt, session, candidate, and retained evidence IDs."""
        _require_text(self.attempt_id, "coder attempt ID")
        if not isinstance(self.session, SessionEvidence) or not self.session.verified:
            raise RunnerBlockedError("A verified coder session handback is required")
        _require_digest(self.candidate_digest, "Candidate digest")
        _require_digest(self.evidence_reference, "Coder handback evidence reference")


@dataclass(frozen=True)
class CoderAttemptResult:
    """Coder handback paired with the prelaunch session evidence it used."""

    handback: CoderHandback
    session_preflight_reference: str

    def __post_init__(self) -> None:
        """Require a valid handback and retained preflight digest."""
        if not isinstance(self.handback, CoderHandback):
            raise RunnerBlockedError("Coder attempt result is malformed")
        _require_digest(
            self.session_preflight_reference,
            "Coder session preflight reference",
        )


@dataclass(frozen=True)
class CoderFindingDispute:
    """Evidence submitted by the coder to dispute one review finding."""

    finding_id: str
    origin_review_digest: str
    rationale: str
    evidence_reference: str

    def __post_init__(self) -> None:
        """Require exact finding identity and retained dispute evidence."""
        _require_text(self.finding_id, "Disputed finding ID")
        _require_digest(self.origin_review_digest, "Origin review digest")
        _require_text(self.rationale, "Coder dispute rationale")
        _require_digest(self.evidence_reference, "Coder dispute evidence reference")


@dataclass(frozen=True)
class SelfReviewHandback:
    """Same-session self-review result bound to one coder handback."""

    attempt_id: str
    coder_attempt_id: str
    coder_session_id: str
    candidate_digest: str
    verdict: SelfReviewVerdict
    finding_ids: tuple[str, ...]
    evidence_reference: str
    finding_details: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Reject incomplete, contradictory, or cross-candidate self-reviews."""
        for name in ("attempt_id", "coder_attempt_id", "coder_session_id"):
            _require_text(getattr(self, name), f"Self-review {name}")
        _require_digest(self.candidate_digest, "Self-review candidate digest")
        _require_digest(self.evidence_reference, "Self-review evidence reference")
        if self.verdict not in {"clear", "findings", "blocked"}:
            raise RunnerBlockedError("Unknown self-review verdict")
        if not isinstance(self.finding_ids, tuple) or not isinstance(
            self.finding_details, tuple
        ):
            raise RunnerBlockedError("Self-review findings must be immutable tuples")
        for value in self.finding_ids:
            _require_text(value, "Self-review finding ID")
        if len(self.finding_ids) != len(set(self.finding_ids)):
            raise RunnerBlockedError("Self-review finding IDs must be unique")
        for value in self.finding_details:
            _require_text(value, "Self-review finding detail")
        if len(self.finding_details) != len(self.finding_ids):
            raise RunnerBlockedError(
                "Self-review finding details must match the finding IDs"
            )
        if (self.verdict == "clear") != (not self.finding_ids):
            raise RunnerBlockedError("Self-review verdict contradicts its findings")


@dataclass(frozen=True)
class CheckHandback:
    """Cumulative check result bound to the prepared evaluation and candidate."""

    attempt_id: str
    evaluation_id: str
    candidate_digest: str
    passed: bool
    evidence_references: tuple[str, ...]

    def __post_init__(self) -> None:
        """Require a complete, non-empty evidence set for check execution."""
        _require_text(self.attempt_id, "Check attempt ID")
        _require_text(self.evaluation_id, "Check evaluation ID")
        _require_digest(self.candidate_digest, "Check candidate digest")
        if type(self.passed) is not bool:
            raise RunnerBlockedError("Check result must be boolean")
        if (
            not isinstance(self.evidence_references, tuple)
            or not self.evidence_references
            or any(
                not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None
                for value in self.evidence_references
            )
        ):
            raise RunnerBlockedError("Check evidence references are incomplete")
        if len(self.evidence_references) != len(set(self.evidence_references)):
            raise RunnerBlockedError("Check evidence references must be unique")


@dataclass(frozen=True)
class AcceptanceEvidence:
    """Qualified decision authorities and responses for one current review."""

    action: Literal["accept_pass", "accept_by_owner", "reject", "dispute"]
    actor: str
    cumulative_authority: CumulativeChecksAuthority | None = None
    runtime_authority: RuntimeReviewAuthority | None = None
    human_authority: HumanResponseAuthority | None = None
    criterion_authority: CriterionEvidenceAuthority | None = None
    criterion_decisions: tuple[CriterionDecision, ...] = ()
    approvals: tuple[ApprovalDecision, ...] = ()
    owner_override: OwnerOverride | None = None
    rejection: RejectionFeedback | None = None
    disputes: tuple[CoderFindingDispute, ...] = ()

    def __post_init__(self) -> None:
        """Require only the response fields permitted by the selected action."""
        if self.action not in {
            "accept_pass",
            "accept_by_owner",
            "reject",
            "dispute",
        }:
            raise RunnerBlockedError("Unknown acceptance action")
        _require_text(self.actor, "Acceptance actor")
        if not isinstance(self.criterion_decisions, tuple) or not isinstance(
            self.approvals, tuple
        ):
            raise RunnerBlockedError("Acceptance evidence collections must be tuples")
        if not isinstance(self.disputes, tuple) or any(
            not isinstance(value, CoderFindingDispute) for value in self.disputes
        ):
            raise RunnerBlockedError("Coder disputes must be immutable evidence")
        if self.action == "dispute":
            if not self.disputes or len(
                {value.finding_id for value in self.disputes}
            ) != len(self.disputes):
                raise RunnerBlockedError("A dispute response needs unique findings")
            if (
                any(
                    value is not None
                    for value in (
                        self.cumulative_authority,
                        self.runtime_authority,
                        self.human_authority,
                        self.criterion_authority,
                        self.owner_override,
                        self.rejection,
                    )
                )
                or self.criterion_decisions
                or self.approvals
            ):
                raise RunnerBlockedError("A dispute cannot carry acceptance evidence")
        elif self.action == "reject":
            if (
                self.rejection is None
                or self.rejection.actor != self.actor
                or self.human_authority is None
            ):
                raise RunnerBlockedError("A rejection response is required")
            if (
                any(
                    value is not None
                    for value in (
                        self.cumulative_authority,
                        self.runtime_authority,
                        self.criterion_authority,
                        self.owner_override,
                    )
                )
                or self.criterion_decisions
                or self.approvals
                or self.disputes
            ):
                raise RunnerBlockedError("Rejection cannot carry acceptance evidence")
        else:
            if any(
                value is None
                for value in (
                    self.cumulative_authority,
                    self.runtime_authority,
                    self.human_authority,
                    self.criterion_authority,
                )
            ):
                raise RunnerBlockedError("Acceptance authorities are incomplete")
            if self.rejection is not None:
                raise RunnerBlockedError("Acceptance cannot carry rejection feedback")
            if self.disputes:
                raise RunnerBlockedError("Acceptance cannot carry coder disputes")
        if self.action == "accept_pass" and self.owner_override is not None:
            raise RunnerBlockedError("Ordinary PASS cannot carry an Owner override")
        if self.action == "accept_by_owner" and self.owner_override is None:
            raise RunnerBlockedError("Owner acceptance requires an explicit override")


@dataclass(frozen=True)
class HandoverOutput:
    """Read-scoped context and receiver acknowledgment returned by an adapter."""

    packet: HandoverPacket
    receipt: HandoverReceipt | None


class RunnerServices(Protocol):
    """Qualified adapters and check/decision evidence sources used by Runner."""

    def prepare_implementation_session(
        self, request: StepRunRequest, attempt_id: str
    ) -> SessionEvidence:
        """Resolve a verified session and scope without starting a coding turn."""

    def prepare_coder_continuation(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        phase: ContinuationPhase,
        attempt_id: str,
    ) -> SessionEvidence:
        """Verify the exact saved coder session and checkpoint before continuation."""

    def implement(
        self,
        request: StepRunRequest,
        attempt_id: str,
        session: SessionEvidence,
    ) -> CoderHandback:
        """Run implementation in the exact session selected during preflight."""

    def self_review(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        attempt_id: str,
    ) -> SelfReviewHandback:
        """Run coder self-review in the handback's exact native session."""

    def repair(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        finding_ids: tuple[str, ...],
        repair_context: tuple[str, ...],
        session: SessionEvidence,
        attempt_id: str,
    ) -> CoderHandback:
        """Repair in the exact coder session using retained findings and feedback."""

    def prepare_evaluation(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        policy: AcceptancePolicy,
    ) -> EvaluationBinding:
        """Prepare a unique candidate-bound evaluation without persisting it."""

    def run_checks(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        attempt_id: str,
    ) -> CheckHandback:
        """Run all required cumulative checks against the exact candidate."""

    def review(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        reviewer_session: SessionEvidence,
        previous_reviews: tuple[VerifiedReview, ...],
        prior_dispositions: tuple[FindingDisposition, ...],
        dispute_assessments: tuple[FindingDispositionEvidence, ...],
        attempt_id: str,
    ) -> VerifiedReview:
        """Run one fresh independent reviewer attempt for this evaluation."""

    def prepare_reviewer_session(
        self,
        request: StepRunRequest,
        attempt_id: str,
        excluded_session_ids: frozenset[str],
    ) -> SessionEvidence:
        """Select a fresh reviewer session without starting a review turn."""

    def dispute_review(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        origin_review: VerifiedReview,
        disputes: tuple[CoderFindingDispute, ...],
        reviewer_session: SessionEvidence,
        attempt_id: str,
    ) -> tuple[FindingDispositionEvidence, ...]:
        """Independently assess the submitted findings without changing code."""

    def acceptance_evidence(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        checks: CheckHandback,
        review: VerifiedReview,
    ) -> AcceptanceEvidence:
        """Return currently qualified authorities and authenticated responses."""

    def review_authority(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        review: VerifiedReview,
    ) -> RuntimeReviewAuthority:
        """Return the qualified provenance verifier for one exact review."""

    def handover(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        decision: StepDecisionResult,
        session: SessionEvidence,
        attempt_id: str,
    ) -> HandoverOutput:
        """Deliver a read-scoped handover and return the exact acknowledgment."""


@dataclass(frozen=True)
class StepRunResult:
    """Durable result for one accepted step and its verified handover.

    ``replayed`` is true when this call returned an existing accepted record
    after a restart and launched no new role attempts. Attempt counts describe
    work performed by this invocation.
    """

    binding: EvaluationBinding
    review: VerifiedReview
    decision: StepDecisionResult
    handover_digest: str | None
    receipt_digest: str | None
    review_count: int
    repair_count: int
    replayed: bool = False


@dataclass(frozen=True)
class PlanCompletionResult:
    """Sealed final report and terminal event for a fully accepted plan."""

    report_digest: str
    event: AuditEvent
    replayed: bool = False


@dataclass(frozen=True)
class RunnerCheckpoint:
    """Immutable recovery context saved before a run enters a held stage."""

    format: str
    run_id: str
    step_id: str
    active_stage: str
    command_id: str
    attempt_id: str | None
    coder_attempt_id: str | None
    coder_session_id: str | None
    reviewer_session_id: str | None
    candidate_digest: str | None
    finding_ids: tuple[str, ...]
    evidence_references: tuple[str, ...]
    reason: str
    created_at: str
    repair_context: tuple[str, ...] = ()
    repair_context_reference: str | None = None
    failure_category: str | None = None
    failure_type: str | None = None
    failure_code: str | None = None
    provider_status: str | int | None = None
    output_state: str | None = None
    failure_evidence_reference: str | None = None
    plan_digest: str = ""
    execution_revision: str = ""
    check_contract_digest: str = ""
    workspace_identity_digest: str = ""
    coder_scope: SessionScope | None = None
    handover_scope: SessionScope | None = None
    next_step_id: str | None = None


@dataclass(frozen=True)
class _AuthorizedResume:
    """Verified metadata used to admit exactly one recovered ready run."""

    action: RecoveryAction
    checkpoint_digest: str
    coder_session_id: str | None
    candidate_digest: str | None
    finding_ids: tuple[str, ...]
    evidence_references: tuple[str, ...]
    repair_context: tuple[str, ...]
    repair_context_reference: str | None
    active_stage: str
    attempt_id: str | None = None
    coder_scope: SessionScope | None = None
    handback_evidence_reference: str | None = None
    handback_binding_reference: str | None = None
    handback: CoderHandback | None = None
    handover_attempt_id: str | None = None
    previous_reviews: tuple[VerifiedReview, ...] = ()
    prior_dispositions: tuple[FindingDisposition, ...] = ()


_RejectedRepairContext = tuple[
    tuple[str, ...],
    tuple[str, ...],
    str,
    str,
    str,
    tuple[str, ...],
    str,
    tuple[VerifiedReview, ...],
    tuple[FindingDisposition, ...],
]


@dataclass(frozen=True)
class _RetainedHandoverAttempt:
    """Durable packet and receipt outputs from an uncommitted handover."""

    attempt_id: str
    preflight_reference: str
    packet_digest: str
    receipt_digest: str
    attempt_record_reference: str | None
    output: HandoverOutput


def _require_text(value: object, label: str) -> None:
    """Require a bounded, non-empty text value at a workflow boundary."""
    if not isinstance(value, str) or not value.strip():
        raise RunnerBlockedError(f"{label} is required")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise RunnerBlockedError(f"{label} is not valid UTF-8") from None
    if len(encoded) > 4096:
        raise RunnerBlockedError(f"{label} exceeds its size limit")


def _require_digest(value: object, label: str) -> None:
    """Require one lowercase SHA-256 reference."""
    if not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None:
        raise RunnerBlockedError(f"{label} is invalid")


def _canonical_json(value: object) -> bytes:
    """Encode finite JSON deterministically for content-addressed evidence."""
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as error:
        raise RunnerBlockedError("Workflow evidence is not canonical JSON") from error


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate keys while reading persisted runner evidence."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> object:
    """Reject non-standard numeric values in persisted runner evidence."""
    raise ValueError(f"Invalid JSON constant: {value}")


def _json_object(data: bytes, label: str) -> dict[str, object]:
    """Parse one canonical JSON object without duplicate keys or constants."""
    try:
        document = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )
    except (UnicodeError, ValueError, TypeError, RecursionError) as error:
        raise RunnerBlockedError(f"{label} is malformed JSON") from error
    if not isinstance(document, dict) or _canonical_json(document) != data:
        raise RunnerBlockedError(f"{label} is not a canonical JSON object")
    return document


def _safe_failure_token(value: object) -> str | None:
    """Keep only short, provider-safe identifiers in a durable checkpoint."""
    if not isinstance(value, str) or not value or len(value) > 128:
        return None
    if re.fullmatch(r"[A-Za-z0-9_.:-]+", value) is None:
        return None
    return value


def _failure_metadata(error: BaseException) -> dict[str, str | int | None]:
    """Extract bounded error identifiers without persisting exception text."""
    error_type = _safe_failure_token(type(error).__name__) or "UnknownError"
    attributes = vars(error) if hasattr(error, "__dict__") else {}
    raw_code = attributes.get("error_code", attributes.get("code"))
    code = _safe_failure_token(raw_code)
    raw_status = attributes.get("provider_status", attributes.get("status_code"))
    if (type(raw_status) is int and 100 <= raw_status <= 599) or (
        isinstance(raw_status, str)
        and len(raw_status) == 3
        and raw_status.isdigit()
        and 100 <= int(raw_status) <= 599
    ):
        status: str | int | None = int(raw_status)
    else:
        status = _safe_failure_token(raw_status)
    raw_output = attributes.get("output_state")
    output_state = (
        raw_output
        if isinstance(raw_output, str)
        and raw_output in {"not_returned", "partial", "malformed", "unknown"}
        else "unknown"
    )
    name = error_type.casefold()
    code_name = (code or "").casefold()
    status_name = str(status).casefold() if status is not None else ""
    if isinstance(error, TimeoutError) or "timeout" in name:
        category = "timeout"
    elif output_state == "malformed" or "invalid_json" in code_name:
        category = "malformed_provider_output"
    elif output_state == "not_returned":
        category = "missing_provider_output"
    elif (
        status == 429
        or status_name == "429"
        or "quota" in name
        or "quota" in code_name
        or "rate_limit" in code_name
        or status_name == "quota_exceeded"
    ):
        category = "provider_quota_or_rate_limit"
    elif status_name.isdigit() and status_name.startswith("5"):
        category = "provider_server_error"
    else:
        category = "role_operation_error"
    raw_reference = attributes.get("evidence_reference")
    evidence_reference = (
        raw_reference
        if isinstance(raw_reference, str) and _DIGEST_RE.fullmatch(raw_reference)
        else None
    )
    return {
        "failure_category": category,
        "failure_type": error_type,
        "failure_code": code,
        "provider_status": status,
        "output_state": output_state,
        "failure_evidence_reference": evidence_reference,
    }


class Runner:
    """Advance a single step through self-review, tests, review, and handover.

    The runner is synchronous by design: it never starts another operation
    before the active attempt lease confirms quiescence. Every result is
    candidate-bound and all decision persistence goes through
    ``decisions.py``. Product execution remains unavailable unless the caller
    supplies independently qualified adapters, authorities, and an attempt
    coordinator.
    """

    def __init__(
        self,
        state: StateStore,
        workspace: ManagedWorkspace,
        policy: AcceptancePolicy,
        services: RunnerServices,
        attempt_coordinator: AttemptCoordinator,
        recovery_authority: RecoveryDecisionAuthority | None = None,
    ) -> None:
        """Bind runner state, workspace, policy, providers, and recovery authority."""
        if not isinstance(state, StateStore):
            raise TypeError("Runner requires a StateStore")
        if state.artifacts is None:
            raise TypeError("Runner state has no ArtifactStore")
        if not isinstance(workspace, ManagedWorkspace):
            raise TypeError("Runner requires a ManagedWorkspace")
        if not isinstance(policy, AcceptancePolicy):
            raise TypeError("Runner requires an AcceptancePolicy")
        if services is None or attempt_coordinator is None:
            raise TypeError("Runner adapters and attempt coordination are required")
        self.state = state
        self.artifacts: ArtifactStore = state.artifacts
        self.workspace = workspace
        self.policy = policy
        self.services = services
        self.attempt_coordinator = attempt_coordinator
        self.recovery_authority = recovery_authority
        self._run_lock = threading.Lock()

    def resume_after_reconciliation(
        self,
        request: StepRunRequest,
        decision: RecoveryAuthorization,
        *,
        expected_version: int,
        command_id: str,
    ) -> AuditEvent:
        """Authorize a held-run resume under the Runner's single-run lock."""
        if not self._run_lock.acquire(blocking=False):
            raise ConcurrentRunError("This Runner already has an active operation")
        try:
            return self._commit_recovery_resume(
                request,
                decision,
                expected_version=expected_version,
                command_id=command_id,
            )
        finally:
            self._run_lock.release()

    def _commit_recovery_resume(
        self,
        request: StepRunRequest,
        decision: RecoveryAuthorization,
        *,
        expected_version: int,
        command_id: str,
    ) -> AuditEvent:
        """Resume one held run after authenticating its exact recovery choice.

        The authority must prove the human response and that any prior process
        is quiescent and external effects have been reconciled. The runner
        binds the resulting lifecycle event to the checkpoint, request, plan,
        workspace, and candidate. An unauthenticated ``StateStore.resume_run``
        event is not sufficient to dispatch work.
        """
        if not isinstance(request, StepRunRequest):
            raise TypeError("A StepRunRequest is required")
        if not isinstance(decision, RecoveryAuthorization):
            raise TypeError("A RecoveryAuthorization is required")
        _require_text(command_id, "Recovery command ID")
        if type(expected_version) is not int or expected_version < 1:
            raise RunnerBlockedError("Recovery state version is invalid")
        authority = self.recovery_authority
        if authority is None or authority.identity != self.policy.human_authority_id:
            raise RunnerBlockedError("A qualified recovery authority is required")

        current = self.state.get_state(request.run_id)
        events = self.state.audit_events(request.run_id)
        if (
            current is None
            or current.ended
            or not current.resumable
            or current.version != expected_version
            or current.stage
            not in {
                "paused",
                "waiting",
                "waiting_for_owner",
                "blocked",
                "stopped",
                "failed",
                "resumable",
            }
        ):
            raise RunnerBlockedError("Run has no active held checkpoint")
        if (
            not events
            or events[0].run_id != request.run_id
            or events[0].event_type != "run_started"
            or events[0].actor != self.policy.runner_id
            or events[-1].event_type != "run_resumed"
            or events[-1].stage != current.stage
            or events[-1].version != current.version
        ):
            raise RunnerBlockedError("Run history has no canonical held checkpoint")
        held_event = events[-1]
        if not held_event.evidence:
            raise RunnerBlockedError("Held checkpoint has no recovery evidence")
        checkpoint_digest = held_event.evidence[0]
        if decision.checkpoint_digest != checkpoint_digest:
            raise RunnerBlockedError("Recovery decision names another checkpoint")
        checkpoint = self._load_recovery_checkpoint(checkpoint_digest)
        self._verify_held_checkpoint_evidence(
            held_event,
            checkpoint_digest,
            checkpoint,
        )
        try:
            self._verify_recovery_checkpoint_request(request, checkpoint)
        except PlanReconciliationRequired as error:
            raise self._pause_for_recovery_plan_drift(
                request,
                error,
                checkpoint,
                checkpoint_digest=checkpoint_digest,
                prior_evidence_references=held_event.evidence,
            ) from error
        self._validate_recovery_action(request, decision, checkpoint)
        if checkpoint["active_stage"] not in {
            "ready",
            "fix_required",
            "step_accepted",
        }:
            raise RunnerBlockedError(
                "This Runner cannot safely restart the retained active stage"
            )
        if decision.checkpoint_digest in decision.evidence_references:
            raise RunnerBlockedError(
                "Recovery evidence must not alias the checkpoint reference"
            )

        candidate_digest = checkpoint.get("candidate_digest")
        if candidate_digest is not None and not isinstance(candidate_digest, str):
            raise RunnerBlockedError(
                "Recovery checkpoint candidate binding is malformed"
            )
        candidate_lock = (
            candidate_transaction_lock(self.artifacts, candidate_digest, self.workspace)
            if isinstance(candidate_digest, str)
            else nullcontext(lambda: None)
        )
        confirmed = self._assert_plan_source(request)
        try:
            with lock_confirmed_plan_source(confirmed) as verify_plan:
                with candidate_lock as verify_candidate:
                    # Keep both source locks across the authority callback and
                    # the resume transition. The authority is an external
                    # boundary and may itself expose plan or candidate drift.
                    verify_plan()
                    verify_candidate()
                    self.workspace.verify()
                    try:
                        attestation_reference = authority.verify_current_decision(
                            self.artifacts,
                            self.policy,
                            request,
                            decision,
                            checkpoint,
                        )
                    except RecoveryAuthorizationError as error:
                        raise RunnerBlockedError(
                            "Recovery authority rejected the operator decision"
                        ) from error
                    _require_digest(
                        attestation_reference, "Recovery authority attestation"
                    )
                    try:
                        self.artifacts.verify(attestation_reference)
                        for evidence_reference in decision.evidence_references:
                            self.artifacts.verify(evidence_reference)
                    except (OSError, RuntimeError, TypeError, ValueError) as error:
                        raise RunnerBlockedError(
                            "Recovery authority attestation is unavailable"
                        ) from error

                    decision_record = {
                        "format": "peach-runner-recovery-decision-1",
                        "checkpoint_digest": checkpoint_digest,
                        "request_digest": self._recovery_request_digest(request),
                        "action": decision.action,
                        "actor": decision.actor,
                        "rationale": decision.rationale,
                        "authority_id": authority.identity,
                        "attestation_reference": attestation_reference,
                        "evidence_references": decision.evidence_references,
                    }
                    decision_reference = self.artifacts.publish(
                        _canonical_json(decision_record)
                    )
                    structural_references = {
                        checkpoint_digest,
                        decision_reference,
                        attestation_reference,
                    }
                    if len(
                        structural_references
                    ) != 3 or structural_references.intersection(
                        decision.evidence_references
                    ):
                        raise RunnerBlockedError(
                            "Recovery evidence references alias decision bindings"
                        )

                    # Recheck immediately before the durable state change. The
                    # held locks exclude cooperating writers until resume_run
                    # has committed its audit and lifecycle records.
                    verify_plan()
                    verify_candidate()
                    self.workspace.verify()
                    return self.state.resume_run(
                        request.run_id,
                        expected_version=expected_version,
                        stage=str(checkpoint["active_stage"]),
                        command_id=command_id,
                        actor=self.policy.runner_id,
                        evidence=tuple(
                            dict.fromkeys(
                                (
                                    checkpoint_digest,
                                    decision_reference,
                                    attestation_reference,
                                    *decision.evidence_references,
                                )
                            )
                        ),
                    )
        except (PlanSourceChangedError, CandidateError, WorkspaceError) as error:
            raise RunnerBlockedError(
                "Recovery plan or candidate changed before resume committed"
            ) from error

    def complete_plan(self, request: StepRunRequest) -> PlanCompletionResult:
        """Seal the whole-plan report before recording terminal completion.

        The last step must already have an accepted decision. Completion then
        replays every accepted result, verifies the final candidate and plan
        source under their shared locks, seals the source-item report, and
        commits a ``run_ended(stage="completed")`` event referencing it.
        Repeating a successful call returns the existing verified report.
        """
        if not isinstance(request, StepRunRequest):
            raise TypeError("A StepRunRequest is required")
        if not self._run_lock.acquire(blocking=False):
            raise ConcurrentRunError("This Runner already has an active step")
        try:
            (
                accepted_replay,
                _prior_coder_session_ids,
                _prior_reviewer_session_ids,
                confirmed,
                _pending_handover_recovery,
            ) = self._validate_step_request(request)
            if not accepted_replay:
                raise RunnerBlockedError(
                    "Every confirmed plan step must be accepted before completion"
                )
            items = confirmed.mapping.dispatchable_items
            if (
                not items
                or request.step_id != items[-1].id
                or request.next_step_id is not None
                or request.handover_scope is not None
            ):
                raise RunnerBlockedError(
                    "Plan completion must use the accepted final-step request"
                )

            current = self.state.get_state(request.run_id)
            if current is None:
                raise RunnerBlockedError("The completed run state is unavailable")
            events = self.state.audit_events(request.run_id)
            if current.ended:
                if (
                    current.stage != "completed"
                    or not events
                    or events[-1].event_type != "run_ended"
                    or len(events[-1].evidence) != 1
                ):
                    raise RunnerBlockedError(
                        "The run ended without a verifiable completed-plan report"
                    )
                report_digest = events[-1].evidence[0]
                try:
                    validate_final_report_for_completion(
                        self.artifacts,
                        self.state,
                        report_digest,
                        run_id=request.run_id,
                        events=events,
                        run_state=current,
                    )
                except FinalReportError as error:
                    raise RunnerBlockedError(
                        "The retained final workflow report cannot be verified"
                    ) from error
                return PlanCompletionResult(
                    report_digest=report_digest,
                    event=events[-1],
                    replayed=True,
                )

            accepted_results = self._load_final_step_results(request, confirmed, items)
            final_candidate_digest = accepted_results[-1][0].candidate_digest
            self._assert_candidate_digest(final_candidate_digest)

            try:
                with lock_confirmed_plan_source(confirmed) as verify_plan:
                    with candidate_transaction_lock(
                        self.artifacts, final_candidate_digest, self.workspace
                    ) as verify_candidate:
                        verify_plan()
                        verify_candidate()
                        self.workspace.verify()
                        accepted_results = self._load_final_step_results(
                            request, confirmed, items
                        )
                        if (
                            accepted_results[-1][0].candidate_digest
                            != final_candidate_digest
                        ):
                            raise RunnerBlockedError(
                                "The accepted final candidate changed during completion"
                            )
                        final_binding, final_review, final_decision = accepted_results[
                            -1
                        ]
                        completion_handback, completion_handback_event = (
                            self._load_final_accepted_handback(
                                request,
                                final_binding,
                                final_review,
                                self.state.audit_events(request.run_id),
                            )
                        )
                        verify_candidate()
                        completion_binding = dataclass_replace(
                            final_binding,
                            evaluation_id=f"final-plan:{uuid.uuid4()}",
                        )
                        completion_attempt_id = str(uuid.uuid4())
                        checks = self._invoke(
                            request,
                            "test",
                            completion_attempt_id,
                            lambda: self.services.run_checks(
                                request,
                                completion_handback,
                                completion_binding,
                                completion_attempt_id,
                            ),
                            handback=completion_handback,
                            finding_ids=(),
                            additional_evidence_references=(
                                completion_binding.candidate_digest,
                                final_decision.record_digest,
                                final_review.digest,
                            ),
                            candidate_recheck=verify_candidate,
                        )
                        try:
                            self._verify_checks(completion_binding, checks)
                            if checks.attempt_id != completion_attempt_id:
                                raise RunnerBlockedError(
                                    "Final check handback belongs to another attempt"
                                )
                            for reference in checks.evidence_references:
                                self.artifacts.verify(reference)
                            if not checks.passed:
                                raise RunnerBlockedError(
                                    "Final whole-plan cumulative checks did not pass"
                                )
                        except RunnerBlockedError as error:
                            self._record_final_check_failure(
                                request,
                                completion_binding,
                                completion_attempt_id,
                                final_handback=completion_handback,
                                final_review=final_review,
                                final_decision=final_decision,
                                check_result=checks,
                                failure=error,
                            )
                            raise
                        except (OSError, RuntimeError, TypeError, ValueError) as error:
                            failure = RunnerBlockedError(
                                "Final check evidence is unavailable"
                            )
                            self._record_final_check_failure(
                                request,
                                completion_binding,
                                completion_attempt_id,
                                final_handback=completion_handback,
                                final_review=final_review,
                                final_decision=final_decision,
                                check_result=checks,
                                failure=failure,
                            )
                            raise failure from error
                        try:
                            completion_check_evidence = verify_final_cumulative_checks(
                                self.artifacts,
                                self.workspace,
                                completion_binding,
                                confirmed,
                                tuple(item.id for item in items[:-1]),
                                final_decision,
                            )
                        except DecisionError as error:
                            failure = RunnerBlockedError(
                                "Final cumulative receipts could not be verified"
                            )
                            self._record_final_check_failure(
                                request,
                                completion_binding,
                                completion_attempt_id,
                                final_handback=completion_handback,
                                final_review=final_review,
                                final_decision=final_decision,
                                check_result=checks,
                                failure=failure,
                            )
                            raise failure from error
                        verify_candidate()
                        self.workspace.verify()
                        verify_plan()
                        verify_candidate()
                        final_check_attempt = build_final_check_attempt_document(
                            request.run_id,
                            checks.attempt_id,
                            completion_binding,
                            completion_check_evidence,
                            checks.evidence_references,
                            completion_handback_event.evidence,
                            completion_handback_event.version,
                        )
                        try:
                            final_check_attempt_reference = seal_final_check_attempt(
                                self.artifacts, final_check_attempt
                            )
                        except FinalReportError as error:
                            raise RunnerBlockedError(
                                "Final check attempt could not be sealed"
                            ) from error
                        current = self.state.get_state(request.run_id)
                        if current is None or current.ended:
                            raise RunnerBlockedError(
                                "Run lifecycle changed before final check evidence"
                            )
                        final_check_event_evidence = (
                            final_check_attempt_reference,
                            *checks.evidence_references,
                        )
                        final_check_authorization = (
                            self.state._authorize_final_check_attempt(
                                request.run_id,
                                expected_version=current.version,
                                actor=self.policy.runner_id,
                                attempt_id=checks.attempt_id,
                                evidence=final_check_event_evidence,
                            )
                        )
                        self.state.transition(
                            request.run_id,
                            expected_version=current.version,
                            stage="step_accepted",
                            command_id=self._command_id(
                                request, "plan_final_checks_passed"
                            ),
                            actor=self.policy.runner_id,
                            event_type="plan_final_checks_passed",
                            attempt_id=checks.attempt_id,
                            evidence=final_check_event_evidence,
                            _final_check_authorization=final_check_authorization,
                        )
                        completed_at = utc_timestamp()
                        document = build_final_report_document(
                            self.artifacts,
                            confirmed,
                            request.run_id,
                            accepted_results,
                            completion_checks=completion_check_evidence,
                            completion_check_attempt_id=checks.attempt_id,
                            completion_check_attempt_reference=(
                                final_check_attempt_reference
                            ),
                            completion_check_evidence_references=(
                                checks.evidence_references
                            ),
                            completed_at=completed_at,
                        )
                        try:
                            report_digest = seal_final_report(
                                self.artifacts, document, state=self.state
                            )
                        except FinalReportReplayError as error:
                            raise RunnerBlockedError(
                                "Sealed final workflow report failed replay validation"
                            ) from error
                        except FinalReportError as error:
                            raise RunnerBlockedError(
                                "Final workflow report could not be sealed"
                            ) from error
                        current = self.state.get_state(request.run_id)
                        if current is None or current.ended:
                            raise RunnerBlockedError(
                                "Run lifecycle changed during final report sealing"
                            )
                        events = self.state.audit_events(request.run_id)
                        try:
                            validate_final_report_for_completion(
                                self.artifacts,
                                self.state,
                                report_digest,
                                run_id=request.run_id,
                                events=events,
                                run_state=current,
                            )
                        except FinalReportError as error:
                            raise RunnerBlockedError(
                                "Sealed final workflow report failed replay validation"
                            ) from error
                        verify_plan()
                        verify_candidate()

                        def verify_completion_inputs() -> None:
                            """Recheck the locked inputs immediately before commit."""
                            verify_plan()
                            verify_candidate()
                            self.workspace.verify()

                        completion_authorization = (
                            self.state._authorize_plan_completion(
                                request.run_id,
                                expected_version=current.version,
                                actor=self.policy.runner_id,
                                report_digest=report_digest,
                                verify_live_state=verify_completion_inputs,
                            )
                        )
                        event = self.state.end_run(
                            request.run_id,
                            expected_version=current.version,
                            stage="completed",
                            command_id=(
                                f"runner:{request.run_id}:plan_complete:"
                                f"{confirmed.artifact_digest}"
                            ),
                            actor=self.policy.runner_id,
                            evidence=(report_digest,),
                            ended_at=completed_at,
                            _completion_authorization=completion_authorization,
                        )
            except RunnerBlockedError:
                raise
            except (
                CandidateError,
                OSError,
                PlanSourceChangedError,
                ValueError,
            ) as error:
                raise RunnerBlockedError(
                    "Final workflow validation could not be completed safely"
                ) from error
            return PlanCompletionResult(report_digest=report_digest, event=event)
        finally:
            self._run_lock.release()

    def _load_final_step_results(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan,
        items: tuple[PlanItem, ...],
    ) -> tuple[tuple[EvaluationBinding, VerifiedReview, StepDecisionResult], ...]:
        """Replay the exact accepted decision, review, and binding for every step."""
        results: list[tuple[EvaluationBinding, VerifiedReview, StepDecisionResult]] = []
        try:
            for item in items:
                result = load_accepted_step_result(
                    self.artifacts,
                    self.state,
                    run_id=request.run_id,
                    step_id=item.id,
                    plan_digest=confirmed.artifact_digest,
                    runner_id=self.policy.runner_id,
                )
                results.append(result)
        except (DecisionError, PlanReconciliationRequired) as error:
            raise RunnerBlockedError(
                "Accepted plan history cannot be replayed for final reporting"
            ) from error
        if not results:
            raise RunnerBlockedError("The confirmed plan has no accepted steps")
        return tuple(results)

    def _load_final_accepted_handback(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        review: VerifiedReview,
        events: tuple[AuditEvent, ...],
    ) -> tuple[CoderHandback, AuditEvent]:
        """Recover the handback and exact audit event used by final checks."""
        review_events = [
            index
            for index, event in enumerate(events)
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == review.digest
        ]
        if len(review_events) != 1:
            raise RunnerBlockedError(
                "The accepted final review has no unique recorded history"
            )
        review_index = review_events[0]
        coder_session_id = review.envelope.binding.coder_session_id
        for event in reversed(events[:review_index]):
            if (
                event.event_type != "coder_handback"
                or self._event_step_id(event) != binding.step_id
                or len(event.evidence) != 3
                or event.evidence[1] != binding.candidate_digest
            ):
                continue
            try:
                session_id, _scope, candidate_digest, _preflight = (
                    self._coder_session_binding(event)
                )
            except RunnerBlockedError:
                continue
            if (
                session_id == coder_session_id
                and candidate_digest == binding.candidate_digest
            ):
                handback, _preflight_reference = self._recovery_handback_from_event(
                    request, event
                )
                return handback, event
        raise RunnerBlockedError(
            "The accepted final review's candidate handback is unavailable"
        )

    def _record_final_check_failure(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        attempt_id: str,
        *,
        final_handback: CoderHandback,
        final_review: VerifiedReview,
        final_decision: StepDecisionResult,
        check_result: object,
        failure: BaseException,
    ) -> AuditEvent:
        """Persist a failed final check attempt without changing acceptance."""
        check_evidence = (
            check_result.evidence_references
            if isinstance(check_result, CheckHandback)
            else ()
        )
        failure_reference = self.artifacts.publish(
            _canonical_json(
                {
                    "format": "peach-final-check-failure-1",
                    "binding": asdict(binding),
                    "attempt_id": attempt_id,
                    "failure_type": type(failure).__name__,
                    "evidence_references": list(check_evidence),
                }
            )
        )
        current = self.state.get_state(request.run_id)
        if current is None or current.ended or current.stage != "step_accepted":
            raise RunnerBlockedError(
                "Run lifecycle changed before final check failure was recorded"
            )
        return self.state.transition(
            request.run_id,
            expected_version=current.version,
            stage="step_accepted",
            command_id=self._command_id(request, "plan_final_checks_failed"),
            actor=self.policy.runner_id,
            event_type="plan_final_checks_failed",
            attempt_id=attempt_id,
            evidence=(
                failure_reference,
                final_handback.evidence_reference,
                final_handback.candidate_digest,
                final_decision.record_digest,
                final_review.digest,
            ),
        )

    def run_step(self, request: StepRunRequest) -> StepRunResult:
        """Execute one bounded step and stop after its acceptance handover.

        Coder self-review is required after the first implementation and each
        repair. Test failure and review rejection route back to the same coder
        session. A missing or invalid response pauses the run with a retained
        reconciliation checkpoint instead of advancing.
        """
        if not isinstance(request, StepRunRequest):
            raise TypeError("A StepRunRequest is required")
        if request.run_id == "" or request.step_id == "":
            raise RunnerBlockedError("Run and step identity are required")
        if not self._run_lock.acquire(blocking=False):
            raise ConcurrentRunError("This Runner already has an active step")
        handback: CoderHandback | None = None
        finding_ids: tuple[str, ...] = ()
        evidence: tuple[str, ...] = ()
        recovery_evidence_references: tuple[str, ...] = ()
        repair_context: tuple[str, ...] = ()
        repair_context_reference: str | None = None
        accepted_candidate_digest: str | None = None
        accepted_candidate_evidence: tuple[str, ...] = ()
        pending_handover_recovery = False
        request_validated = False

        def retain_recovery_evidence(references: tuple[str, ...]) -> tuple[str, ...]:
            """Keep active-resume lineage when stage evidence is replaced."""
            if not recovery_evidence_references:
                return references
            return tuple(dict.fromkeys((*recovery_evidence_references, *references)))

        try:
            (
                accepted_replay,
                prior_coder_session_ids,
                prior_reviewer_session_ids,
                confirmed,
                pending_handover_recovery,
            ) = self._validate_step_request(request)
            request_validated = True
            if not accepted_replay:
                (
                    accepted_candidate_digest,
                    accepted_candidate_evidence,
                ) = self._assert_accepted_prefix_candidate(request)
            if not pending_handover_recovery:
                self.workspace.verify()
            recovery = self._ensure_run_started(request, confirmed)
            if recovery is not None:
                handback = recovery.handback
                finding_ids = recovery.finding_ids
                evidence = recovery.evidence_references
                recovery_evidence_references = recovery.evidence_references
                repair_context = recovery.repair_context
                repair_context_reference = recovery.repair_context_reference
                if recovery.candidate_digest is not None:
                    if (
                        accepted_candidate_digest is not None
                        and accepted_candidate_digest != recovery.candidate_digest
                    ):
                        raise RunnerBlockedError(
                            "Recovery candidate differs from the accepted prefix"
                        )
                    accepted_candidate_digest = recovery.candidate_digest
                    accepted_candidate_evidence = tuple(
                        dict.fromkeys((*accepted_candidate_evidence, *evidence))
                    )
                if recovery.action in {"switch", "replace"}:
                    if recovery.coder_session_id is not None:
                        prior_coder_session_ids = prior_coder_session_ids | frozenset(
                            {recovery.coder_session_id}
                        )
            if accepted_replay:
                return self._replay_accepted_final_step(request)
            if pending_handover_recovery:
                if (
                    recovery is None
                    or recovery.active_stage != "step_accepted"
                    or recovery.action != "retry"
                    or recovery.handback is None
                ):
                    raise RunnerBlockedError(
                        "Accepted handover retry lacks an authenticated recovery"
                    )
                return self._resume_accepted_handover(
                    request,
                    confirmed,
                    recovery,
                )
            repair_count = 0
            review_count = 0
            previous_reviews: list[VerifiedReview] = []
            prior_dispositions: tuple[FindingDisposition, ...] = ()
            dispute_assessments: list[FindingDispositionEvidence] = []
            if recovery is not None and recovery.previous_reviews:
                previous_reviews = list(recovery.previous_reviews)
                prior_dispositions = recovery.prior_dispositions
            seen_failure_states = self._load_no_progress_history(
                request,
                allow_prior_coder_scope=(
                    recovery is not None and recovery.action in {"switch", "replace"}
                ),
            )
            resume_ready_candidate = (
                recovery is not None
                and recovery.active_stage == "ready"
                and recovery.action == "retry"
                and handback is not None
            )
            allow_recovery_scope_change = (
                recovery is not None
                and recovery.active_stage in {"fix_required", "ready"}
                and recovery.action in {"switch", "replace"}
                and handback is not None
            )

            while True:
                if handback is None:
                    coder_request = request
                    if (
                        recovery is not None
                        and recovery.active_stage == "ready"
                        and recovery.repair_context
                    ):
                        context = "\n".join(
                            f"- {item}" for item in recovery.repair_context
                        )
                        coder_request = dataclass_replace(
                            request,
                            implementation_prompt=(
                                f"{request.implementation_prompt}\n\n"
                                "Authorized recovery handover context:\n"
                                f"{context}"
                            ),
                        )
                    coder_result = self._coder_attempt(
                        coder_request,
                        "implement",
                        None,
                        finding_ids,
                        repair_context,
                        prior_coder_session_ids=prior_coder_session_ids,
                        prior_reviewer_session_ids=prior_reviewer_session_ids,
                        accepted_candidate_digest=accepted_candidate_digest,
                        accepted_candidate_evidence=accepted_candidate_evidence,
                        repair_context_reference=repair_context_reference,
                        prior_evidence_references=tuple(
                            dict.fromkeys((*accepted_candidate_evidence, *evidence))
                        ),
                        expected_session_id=(
                            recovery.coder_session_id
                            if recovery is not None and recovery.action == "retry"
                            else None
                        ),
                    )
                else:
                    if resume_ready_candidate:
                        # A ready candidate has already passed self-review and
                        # checks. Recovery revalidates those gates below; it
                        # must not enter the repair branch or mutate the seal.
                        coder_result = None
                    else:
                        if repair_count >= request.max_fix_attempts:
                            raise self._pause(
                                request,
                                reason="The bounded repair limit was reached",
                                handback=handback,
                                finding_ids=finding_ids,
                                evidence_references=evidence,
                                repair_context=repair_context,
                                repair_context_reference=repair_context_reference,
                            )
                        repair_count += 1
                        coder_result = self._coder_attempt(
                            request,
                            "repair",
                            handback,
                            finding_ids,
                            repair_context,
                            prior_coder_session_ids=prior_coder_session_ids,
                            prior_reviewer_session_ids=prior_reviewer_session_ids,
                            repair_context_reference=repair_context_reference,
                            prior_evidence_references=evidence,
                            allow_coder_scope_change=(allow_recovery_scope_change),
                        )

                candidate_handback = (
                    coder_result.handback if coder_result is not None else handback
                )
                if not isinstance(candidate_handback, CoderHandback):
                    raise RunnerBlockedError("Recovery has no verified coder handback")
                if coder_result is None:
                    if recovery is None or recovery.handback_binding_reference is None:
                        raise RunnerBlockedError(
                            "Ready recovery has no verified coder binding"
                        )
                    coder_binding_digest = recovery.handback_binding_reference
                else:
                    coder_binding_digest = self._verify_handback(
                        request,
                        candidate_handback,
                        coder_result.session_preflight_reference,
                    )
                # Keep the previous sealed candidate in the checkpoint until
                # a replacement or repair handback passes all binding checks.
                handback = candidate_handback
                evidence = retain_recovery_evidence(
                    (
                        handback.evidence_reference,
                        handback.candidate_digest,
                    )
                )
                if resume_ready_candidate:
                    resume_ready_candidate = False
                if allow_recovery_scope_change and coder_result is not None:
                    allow_recovery_scope_change = False
                if handback.session.native_session_id in prior_coder_session_ids:
                    raise RunnerBlockedError(
                        "A new plan step requires a fresh coder session"
                    )
                self._transition(
                    request,
                    stage="self_review",
                    event_type=(
                        "coder_handback_reused"
                        if recovery is not None
                        and recovery.active_stage == "ready"
                        and recovery.action == "retry"
                        and coder_result is None
                        else "coder_handback"
                    ),
                    attempt_id=handback.attempt_id,
                    evidence=(
                        handback.evidence_reference,
                        handback.candidate_digest,
                        coder_binding_digest,
                    ),
                )
                self._assert_candidate(handback)
                self_review_attempt = str(uuid.uuid4())
                self_review = self._invoke(
                    request,
                    "coder",
                    self_review_attempt,
                    lambda: self.services.self_review(
                        request,
                        handback,
                        self_review_attempt,
                    ),
                    handback=handback,
                    finding_ids=finding_ids,
                    repair_context=repair_context,
                    repair_context_reference=repair_context_reference,
                    additional_evidence_references=evidence,
                )
                if isinstance(self_review, SelfReviewHandback):
                    evidence = retain_recovery_evidence(
                        (
                            handback.evidence_reference,
                            self_review.evidence_reference,
                        )
                    )
                self._verify_self_review(handback, self_review, self_review_attempt)
                self.artifacts.verify(self_review.evidence_reference)
                # A self-review provider can accidentally mutate the worktree
                # while inspecting it. Reject that candidate before tests run.
                self._assert_candidate(handback)
                evidence = retain_recovery_evidence(
                    (handback.evidence_reference, self_review.evidence_reference)
                )
                if self_review.verdict == "blocked":
                    blocked_finding_ids, blocked_context = self._merge_repair_context(
                        finding_ids,
                        repair_context,
                        self_review.finding_ids,
                        self_review.finding_details,
                    )
                    blocked_context_reference = self._persist_repair_context(
                        request,
                        handback,
                        coder_binding_digest,
                        trigger="self_review_blocked",
                        trigger_attempt_id=self_review.attempt_id,
                        finding_ids=blocked_finding_ids,
                        repair_context=blocked_context,
                        evidence_references=tuple(
                            dict.fromkeys(
                                (
                                    *evidence,
                                    *(
                                        (repair_context_reference,)
                                        if repair_context_reference is not None
                                        else ()
                                    ),
                                )
                            )
                        ),
                    )
                    raise self._pause(
                        request,
                        reason="Coder self-review is blocked",
                        handback=handback,
                        finding_ids=blocked_finding_ids,
                        evidence_references=evidence,
                        held_stage="waiting_for_owner",
                        repair_context=blocked_context,
                        repair_context_reference=blocked_context_reference,
                    )
                if self_review.verdict == "findings":
                    finding_ids, repair_context = self._merge_repair_context(
                        finding_ids,
                        repair_context,
                        self_review.finding_ids,
                        self_review.finding_details,
                    )
                    context_evidence = tuple(
                        dict.fromkeys(
                            (
                                *evidence,
                                *(
                                    (repair_context_reference,)
                                    if repair_context_reference is not None
                                    else ()
                                ),
                            )
                        )
                    )
                    repair_context_reference = self._persist_repair_context(
                        request,
                        handback,
                        coder_binding_digest,
                        trigger="self_review_findings",
                        trigger_attempt_id=self_review.attempt_id,
                        finding_ids=finding_ids,
                        repair_context=repair_context,
                        evidence_references=context_evidence,
                    )
                    self._transition(
                        request,
                        stage="fix_required",
                        event_type="self_review_findings",
                        attempt_id=self_review.attempt_id,
                        evidence=(*context_evidence, repair_context_reference),
                    )
                    if self._repeated_failure_state(
                        seen_failure_states,
                        handback.candidate_digest,
                        finding_ids,
                    ):
                        raise self._pause(
                            request,
                            reason=(
                                "Repeated no-progress coder finding state: "
                                + ", ".join(finding_ids)
                            ),
                            handback=handback,
                            finding_ids=finding_ids,
                            evidence_references=evidence,
                            held_stage="waiting_for_owner",
                            repair_context=repair_context,
                            repair_context_reference=repair_context_reference,
                        )
                    continue

                self_review_record_reference = self.artifacts.publish(
                    _canonical_json(
                        {
                            "format": "peach-self-review-handback-1",
                            "run_id": request.run_id,
                            "step_id": request.step_id,
                            "attempt_id": self_review.attempt_id,
                            "coder_attempt_id": self_review.coder_attempt_id,
                            "coder_session_id": self_review.coder_session_id,
                            "candidate_digest": self_review.candidate_digest,
                            "verdict": self_review.verdict,
                            "finding_ids": list(self_review.finding_ids),
                            "evidence_reference": self_review.evidence_reference,
                            "handback_evidence_reference": (
                                handback.evidence_reference
                            ),
                        }
                    )
                )
                self.artifacts.verify(self_review_record_reference)
                evidence = retain_recovery_evidence(
                    (
                        handback.evidence_reference,
                        self_review.evidence_reference,
                        self_review_record_reference,
                    )
                )
                self._transition(
                    request,
                    stage="testing",
                    event_type="self_review_clear",
                    attempt_id=self_review.attempt_id,
                    evidence=evidence,
                )
                binding = self.services.prepare_evaluation(
                    request,
                    handback,
                    self.policy,
                )
                self._verify_evaluation_binding(request, handback, binding)
                # Evaluation preparation is an adapter boundary. Verify that
                # it did not change the sealed worktree before launching tests.
                self._assert_candidate(handback)
                test_attempt = str(uuid.uuid4())
                checks = self._invoke(
                    request,
                    "test",
                    test_attempt,
                    lambda: self.services.run_checks(
                        request,
                        handback,
                        binding,
                        test_attempt,
                    ),
                    handback=handback,
                    finding_ids=finding_ids,
                    repair_context=repair_context,
                    repair_context_reference=repair_context_reference,
                    additional_evidence_references=evidence,
                )
                if isinstance(checks, CheckHandback):
                    evidence = retain_recovery_evidence(
                        (
                            handback.evidence_reference,
                            *checks.evidence_references,
                        )
                    )
                self._verify_checks(binding, checks)
                if checks.attempt_id != test_attempt:
                    raise RunnerBlockedError("Test handback belongs to another attempt")
                for reference in checks.evidence_references:
                    self.artifacts.verify(reference)
                self._assert_candidate(handback)
                evidence = retain_recovery_evidence(
                    tuple(
                        dict.fromkeys(
                            (
                                handback.evidence_reference,
                                self_review.evidence_reference,
                                *checks.evidence_references,
                                self_review_record_reference,
                            )
                        )
                    )
                )
                if not checks.passed:
                    finding_ids, repair_context = self._merge_repair_context(
                        finding_ids,
                        repair_context,
                        ("required-checks-failed",),
                        (
                            "Required cumulative checks failed; inspect their retained output.",
                            *checks.evidence_references,
                        ),
                    )
                    context_evidence = tuple(
                        dict.fromkeys(
                            (
                                *evidence,
                                *(
                                    (repair_context_reference,)
                                    if repair_context_reference is not None
                                    else ()
                                ),
                            )
                        )
                    )
                    repair_context_reference = self._persist_repair_context(
                        request,
                        handback,
                        coder_binding_digest,
                        trigger="checks_failed",
                        trigger_attempt_id=test_attempt,
                        finding_ids=finding_ids,
                        repair_context=repair_context,
                        evidence_references=context_evidence,
                    )
                    self._transition(
                        request,
                        stage="fix_required",
                        event_type="checks_failed",
                        attempt_id=test_attempt,
                        evidence=(*context_evidence, repair_context_reference),
                    )
                    if self._repeated_failure_state(
                        seen_failure_states,
                        handback.candidate_digest,
                        finding_ids,
                    ):
                        raise self._pause(
                            request,
                            reason=(
                                "Repeated no-progress check state: "
                                + ", ".join(finding_ids)
                            ),
                            handback=handback,
                            finding_ids=finding_ids,
                            evidence_references=evidence,
                            held_stage="waiting_for_owner",
                            repair_context=repair_context,
                            repair_context_reference=repair_context_reference,
                        )
                    continue
                check_record_reference = self.artifacts.publish(
                    _canonical_json(
                        {
                            "format": "peach-check-handback-1",
                            "run_id": request.run_id,
                            "step_id": request.step_id,
                            "attempt_id": checks.attempt_id,
                            "evaluation_binding": asdict(binding),
                            "passed": checks.passed,
                            "evidence_references": list(checks.evidence_references),
                            "handback_evidence_reference": (
                                handback.evidence_reference
                            ),
                            "coder_attempt_id": handback.attempt_id,
                            "coder_session_id": handback.session.native_session_id,
                            "self_review_attempt_id": self_review.attempt_id,
                            "self_review_verdict": self_review.verdict,
                            "self_review_evidence_reference": (
                                self_review.evidence_reference
                            ),
                            "self_review_record_reference": (
                                self_review_record_reference
                            ),
                        }
                    )
                )
                self.artifacts.verify(check_record_reference)
                checks_event_evidence = (
                    handback.evidence_reference,
                    self_review.evidence_reference,
                    *checks.evidence_references,
                    self_review_record_reference,
                    check_record_reference,
                )
                evidence = retain_recovery_evidence(
                    tuple(dict.fromkeys(checks_event_evidence))
                )
                self._transition(
                    request,
                    stage="ready",
                    event_type="checks_passed",
                    attempt_id=test_attempt,
                    evidence=checks_event_evidence,
                )
                if review_count >= request.max_review_attempts:
                    raise self._pause(
                        request,
                        reason="The bounded independent-review limit was reached",
                        handback=handback,
                        finding_ids=finding_ids,
                        evidence_references=evidence,
                        repair_context=repair_context,
                        repair_context_reference=repair_context_reference,
                    )
                self._commit_with_plan_drift_guard(
                    request,
                    lambda: record_evaluation(
                        self.artifacts,
                        self.state,
                        self.workspace,
                        binding,
                        self.policy,
                        expected_version=self._version(request),
                        command_id=self._command_id(request, "evaluation"),
                        actor=self.policy.runner_id,
                    ),
                    handback=handback,
                    finding_ids=finding_ids,
                    evidence_references=evidence,
                    attempt_id=test_attempt,
                    coder_session_id=handback.session.native_session_id,
                    repair_context=repair_context,
                    repair_context_reference=repair_context_reference,
                )
                review_count += 1
                review_attempt = str(uuid.uuid4())
                excluded_reviewer_sessions = (
                    self._reviewer_session_exclusions(
                        prior_reviewer_session_ids,
                        previous_reviews,
                        prior_dispositions,
                    )
                    | prior_coder_session_ids
                    | frozenset(
                        item.binding.reviewer_session_id for item in dispute_assessments
                    )
                    | frozenset({handback.session.native_session_id})
                )
                selected_reviewer_session: SessionEvidence | None = None

                def review_with_fresh_session() -> VerifiedReview:
                    """Preflight a new reviewer session, then run the review."""
                    nonlocal selected_reviewer_session
                    selected_reviewer_session = self._prepare_reviewer_session(
                        request,
                        review_attempt,
                        excluded_reviewer_sessions,
                    )
                    self._assert_candidate(handback)
                    self._assert_plan_source(request)
                    return self.services.review(
                        request,
                        handback,
                        binding,
                        selected_reviewer_session,
                        tuple(previous_reviews),
                        prior_dispositions,
                        tuple(dispute_assessments),
                        review_attempt,
                    )

                review = self._invoke(
                    request,
                    "reviewer",
                    review_attempt,
                    review_with_fresh_session,
                    handback=handback,
                    finding_ids=finding_ids,
                    repair_context=repair_context,
                    repair_context_reference=repair_context_reference,
                    preflight_reference=lambda: (
                        selected_reviewer_session.evidence_reference
                        if selected_reviewer_session is not None
                        else None
                    ),
                    current_coder_session_id=lambda: handback.session.native_session_id,
                    current_reviewer_session_id=lambda: (
                        selected_reviewer_session.native_session_id
                        if selected_reviewer_session is not None
                        else None
                    ),
                    additional_evidence_references=(
                        *evidence,
                        *(item.digest for item in previous_reviews),
                        *(item.evidence_reference for item in prior_dispositions),
                        *(
                            item.supporting_evidence_reference
                            for item in dispute_assessments
                        ),
                    ),
                )
                if type(review) is VerifiedReview:
                    evidence = retain_recovery_evidence(
                        tuple(dict.fromkeys((*evidence, review.digest)))
                    )
                self._verify_review(
                    request,
                    handback,
                    binding,
                    review,
                    selected_reviewer_session,
                    excluded_reviewer_sessions,
                    previous_reviews,
                    review_attempt,
                )
                review_authority = self.services.review_authority(
                    request,
                    binding,
                    review,
                )
                self._assert_plan_source(request)
                if review_authority is None:
                    raise RunnerBlockedError(
                        "A qualified reviewer provenance authority is required"
                    )
                review_event = self._commit_with_plan_drift_guard(
                    request,
                    lambda: record_review(
                        self.artifacts,
                        self.state,
                        self.workspace,
                        binding,
                        self.policy,
                        review,
                        runtime_authority=review_authority,
                        expected_version=self._version(request),
                        command_id=self._command_id(request, "review_recorded"),
                    ),
                    handback=handback,
                    finding_ids=finding_ids,
                    evidence_references=(
                        *evidence,
                        review.digest,
                        *(
                            (selected_reviewer_session.evidence_reference,)
                            if selected_reviewer_session is not None
                            else ()
                        ),
                        *(item.digest for item in previous_reviews),
                        *(item.evidence_reference for item in prior_dispositions),
                        *(
                            item.supporting_evidence_reference
                            for item in dispute_assessments
                        ),
                    ),
                    attempt_id=review.envelope.binding.attempt_id,
                    coder_session_id=handback.session.native_session_id,
                    reviewer_session_id=review.envelope.binding.reviewer_session_id,
                    repair_context=repair_context,
                    repair_context_reference=repair_context_reference,
                )
                evidence = retain_recovery_evidence(
                    tuple(dict.fromkeys((*evidence, *review_event.evidence)))
                )
                previous_reviews.append(review)
                prior_dispositions = review.envelope.prior_dispositions
                review_no_progress = self._repeated_failure_state(
                    seen_failure_states,
                    handback.candidate_digest,
                    tuple(finding.finding_id for finding in review.envelope.findings),
                )
                evidence = retain_recovery_evidence(
                    tuple(dict.fromkeys((*evidence, review.digest)))
                )
                while True:
                    decision_evidence = self.services.acceptance_evidence(
                        request,
                        binding,
                        checks,
                        review,
                    )
                    self._assert_plan_source(request)
                    self._verify_acceptance_evidence(
                        request,
                        handback,
                        binding,
                        checks,
                        review,
                        decision_evidence,
                        previous_reviews,
                    )
                    if decision_evidence.action != "dispute":
                        break
                    submission_reference = self._persist_coder_dispute_submission(
                        request,
                        handback,
                        binding,
                        review,
                        decision_evidence,
                    )
                    self._transition(
                        request,
                        stage="reviewed",
                        event_type="coder_dispute_submitted",
                        attempt_id=handback.attempt_id,
                        evidence=(submission_reference,),
                    )
                    if review_no_progress:
                        raise self._pause(
                            request,
                            reason=(
                                "Repeated no-progress independent review state: "
                                + ", ".join(
                                    finding.finding_id
                                    for finding in review.envelope.findings
                                )
                            ),
                            handback=handback,
                            finding_ids=tuple(
                                finding.finding_id
                                for finding in review.envelope.findings
                            ),
                            evidence_references=(
                                *evidence,
                                submission_reference,
                                *(
                                    dispute.evidence_reference
                                    for dispute in decision_evidence.disputes
                                ),
                            ),
                            held_stage="waiting_for_owner",
                            repair_context=repair_context,
                            repair_context_reference=repair_context_reference,
                        )
                    if review_count + 2 > request.max_review_attempts:
                        raise self._pause(
                            request,
                            reason=(
                                "The bounded review limit cannot accommodate "
                                "independent dispute review and fresh follow-up"
                            ),
                            handback=handback,
                            finding_ids=tuple(
                                finding.finding_id
                                for finding in review.envelope.findings
                            ),
                            evidence_references=(
                                *evidence,
                                submission_reference,
                                *(
                                    dispute.evidence_reference
                                    for dispute in decision_evidence.disputes
                                ),
                            ),
                            held_stage="waiting_for_owner",
                            repair_context=repair_context,
                            repair_context_reference=repair_context_reference,
                        )
                    (
                        review,
                        prior_dispositions,
                        new_assessments,
                        followup_evidence,
                    ) = self._run_dispute_cycle(
                        request,
                        handback,
                        binding,
                        review,
                        decision_evidence.disputes,
                        tuple(previous_reviews),
                        prior_dispositions,
                        tuple(dispute_assessments),
                        prior_coder_session_ids,
                        prior_reviewer_session_ids,
                        repair_context,
                        repair_context_reference,
                        submission_reference,
                        evidence,
                    )
                    review_count += 2
                    dispute_assessments.extend(new_assessments)
                    previous_reviews.append(review)
                    prior_dispositions = review.envelope.prior_dispositions
                    evidence = retain_recovery_evidence(followup_evidence)
                    review_no_progress = self._repeated_failure_state(
                        seen_failure_states,
                        handback.candidate_digest,
                        tuple(
                            finding.finding_id for finding in review.envelope.findings
                        ),
                    )
                decision = self._commit_with_plan_drift_guard(
                    request,
                    lambda: decide_step(
                        self.artifacts,
                        self.state,
                        self.workspace,
                        binding,
                        self.policy,
                        expected_version=self._version(request),
                        command_id=self._command_id(
                            request,
                            {
                                "accept_pass": "step_accepted_pass",
                                "accept_by_owner": "step_accepted_by_owner",
                                "reject": "step_rejected",
                            }[decision_evidence.action],
                        ),
                        action=decision_evidence.action,
                        actor=decision_evidence.actor,
                        cumulative_authority=decision_evidence.cumulative_authority,
                        runtime_authority=decision_evidence.runtime_authority,
                        human_authority=decision_evidence.human_authority,
                        criterion_authority=decision_evidence.criterion_authority,
                        review=(
                            None if decision_evidence.action == "reject" else review
                        ),
                        criterion_decisions=decision_evidence.criterion_decisions,
                        approvals=decision_evidence.approvals,
                        owner_override=decision_evidence.owner_override,
                        rejection=decision_evidence.rejection,
                    ),
                    handback=handback,
                    finding_ids=tuple(
                        finding.finding_id for finding in review.envelope.findings
                    ),
                    evidence_references=(
                        *evidence,
                        review.digest,
                        *self._acceptance_evidence_references(decision_evidence),
                    ),
                    attempt_id=review.envelope.binding.attempt_id,
                    coder_session_id=handback.session.native_session_id,
                    reviewer_session_id=review.envelope.binding.reviewer_session_id,
                    repair_context=repair_context,
                    repair_context_reference=repair_context_reference,
                )
                if decision.action == "reject":
                    review_finding_ids = tuple(
                        finding.finding_id for finding in review.envelope.findings
                    )
                    review_context = tuple(
                        f"{finding.finding_id}: {finding.summary}\n{finding.details}"
                        for finding in review.envelope.findings
                    )
                    finding_ids, repair_context = self._merge_repair_context(
                        finding_ids,
                        repair_context,
                        review_finding_ids,
                        review_context,
                    )
                    if decision_evidence.rejection is not None:
                        finding_ids, repair_context = self._merge_repair_context(
                            finding_ids,
                            repair_context,
                            (),
                            (
                                "Owner rejection rationale: "
                                + decision_evidence.rejection.rationale,
                                "Owner repair feedback: "
                                + decision_evidence.rejection.feedback,
                            ),
                        )
                    repair_evidence = tuple(
                        dict.fromkeys(
                            (
                                *evidence,
                                *decision.event.evidence,
                                *(
                                    (repair_context_reference,)
                                    if repair_context_reference is not None
                                    else ()
                                ),
                            )
                        )
                    )
                    repair_context_reference = self._persist_repair_context(
                        request,
                        handback,
                        coder_binding_digest,
                        trigger="repair_context_saved",
                        trigger_attempt_id=handback.attempt_id,
                        finding_ids=finding_ids,
                        repair_context=repair_context,
                        evidence_references=repair_evidence,
                    )
                    self._transition(
                        request,
                        stage="fix_required",
                        event_type="repair_context_saved",
                        attempt_id=handback.attempt_id,
                        evidence=(*repair_evidence, repair_context_reference),
                    )
                    if review_no_progress:
                        raise self._pause(
                            request,
                            reason=(
                                "Repeated no-progress independent review state: "
                                + ", ".join(review_finding_ids)
                            ),
                            handback=handback,
                            finding_ids=finding_ids,
                            evidence_references=repair_evidence,
                            held_stage="waiting_for_owner",
                            repair_context=repair_context,
                            repair_context_reference=repair_context_reference,
                        )
                    continue
                handover_digest, receipt_digest = self._handover(
                    request,
                    handback,
                    decision,
                    evidence_references=(
                        *evidence,
                        decision.record_digest,
                        *decision.event.evidence,
                    ),
                )
                return StepRunResult(
                    binding=binding,
                    review=review,
                    decision=decision,
                    handover_digest=handover_digest,
                    receipt_digest=receipt_digest,
                    review_count=review_count,
                    repair_count=repair_count,
                )
        except ReconciliationRequired:
            raise
        except PlanReconciliationRequired as error:
            raise self._pause_for_plan_drift(
                request,
                error,
                handback=handback,
                finding_ids=finding_ids,
                evidence_references=evidence,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
            ) from error
        except BaseException as error:
            if not request_validated:
                raise
            current = self.state.get_state(request.run_id)
            if current is None or current.stage in {
                "paused",
                "waiting",
                "waiting_for_owner",
                "blocked",
                "stopped",
                "failed",
                "resumable",
            }:
                raise
            checkpoint = self._pause(
                request,
                reason=(
                    "Runner stopped before a verified stage handback "
                    f"({type(error).__name__})"
                ),
                handback=handback if isinstance(handback, CoderHandback) else None,
                finding_ids=finding_ids,
                evidence_references=evidence,
                failure=error,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
            )
            raise checkpoint from error
        finally:
            self._run_lock.release()

    def _ensure_run_started(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan | None = None,
    ) -> _AuthorizedResume | None:
        """Create the canonical run start or require the current active run."""
        current = self.state.get_state(request.run_id)
        if current is None:
            binding_reference = self.artifacts.publish(
                _canonical_json(
                    {
                        "format": _RUN_PLAN_BINDING_FORMAT,
                        "run_id": request.run_id,
                        "plan_digest": request.plan_digest,
                        "execution_revision": request.execution_revision,
                        "check_contract_digest": request.check_contract_digest,
                        "workspace_identity_digest": request.workspace_identity_digest,
                    }
                )
            )
            self.state.transition(
                request.run_id,
                expected_version=0,
                stage="ready",
                command_id=self._command_id(request, "run-start"),
                actor=self.policy.runner_id,
                event_type="run_started",
                evidence=(binding_reference,),
            )
            return None
        events = self.state.audit_events(request.run_id)
        if (
            current.ended
            or not events
            or events[0].event_type != "run_started"
            or events[0].actor != self.policy.runner_id
        ):
            raise RunnerBlockedError("Run state is ended or not owned by this runner")
        if confirmed is not None:
            # Request validation can race with another Runner creating the
            # first run-start event. Recheck the binding at this transition
            # boundary before any role is dispatched.
            self._verify_run_plan_binding(request, confirmed, events)
        if current.stage in {
            "paused",
            "waiting",
            "waiting_for_owner",
            "blocked",
            "stopped",
            "failed",
            "resumable",
        }:
            raise RunnerBlockedError("A held run must be explicitly reconciled first")
        if current.stage == "ready":
            if len(events) == 1 and events[0].event_type == "run_started":
                return None
            if not (
                len(events) >= 2
                and events[-2].event_type == "run_resumed"
                and events[-2].stage
                in {
                    "paused",
                    "waiting",
                    "waiting_for_owner",
                    "blocked",
                    "stopped",
                    "failed",
                    "resumable",
                }
                and events[-1].event_type == "run_resumed"
                and events[-1].stage == "ready"
            ):
                self._pause_ready_history(request, events)
            try:
                recovery = self._load_authorized_active_resume(
                    request,
                    events,
                    active_stage="ready",
                )
            except RunnerBlockedError as error:
                self._rehold_unverified_active_resume(
                    request,
                    events,
                    active_stage="ready",
                    cause=error,
                )
                raise
            if recovery.coder_session_id is not None and (
                recovery.action == "retry" or recovery.candidate_digest is not None
            ):
                handback = self._load_recovery_handback(request, events, recovery)
                return dataclass_replace(recovery, handback=handback)
            return recovery
        if current.stage == "fix_required":
            if (
                events
                and events[-1].event_type == "run_resumed"
                and events[-1].stage == "fix_required"
            ):
                try:
                    recovery = self._load_authorized_active_resume(
                        request,
                        events,
                        active_stage="fix_required",
                    )
                except RunnerBlockedError as error:
                    self._rehold_unverified_active_resume(
                        request,
                        events,
                        active_stage="fix_required",
                        cause=error,
                    )
                    raise
                handback = self._load_recovery_handback(request, events, recovery)
                return dataclass_replace(recovery, handback=handback)
            repair_event_index = next(
                (
                    index
                    for index in range(len(events) - 1, -1, -1)
                    if events[index].event_type
                    in {
                        "step_accepted_pass",
                        "step_accepted_by_owner",
                        "handover_confirmed",
                    }
                ),
                0,
            )
            repair_events = events[repair_event_index + 1 :]
            retained_evidence = tuple(
                dict.fromkeys(
                    reference
                    for event in repair_events
                    for reference in event.evidence
                    if _DIGEST_RE.fullmatch(reference) is not None
                )
            )
            repair_context: tuple[str, ...] = ()
            repair_context_reference: str | None = None
            finding_ids: tuple[str, ...] = ()
            coder_session_id: str | None = None
            coder_scope: SessionScope | None = None
            candidate_digest: str | None = None
            retained_handback: CoderHandback | None = None
            repair_event = next(
                (
                    event
                    for event in reversed(repair_events)
                    if event.event_type
                    in {
                        "self_review_findings",
                        "checks_failed",
                        "step_rejected",
                        "repair_context_saved",
                    }
                ),
                events[-1],
            )
            context_reference: str | None = None
            if repair_event.event_type == "step_rejected":
                try:
                    (
                        finding_ids,
                        repair_context,
                        coder_session_id,
                        candidate_digest,
                        repair_context_reference,
                        repair_evidence,
                        repair_attempt_id,
                    ) = self._rebuild_rejected_repair_context(
                        request,
                        repair_event,
                        repair_events,
                    )
                    self._transition(
                        request,
                        stage="fix_required",
                        event_type="repair_context_saved",
                        attempt_id=repair_attempt_id,
                        evidence=(*repair_evidence, repair_context_reference),
                    )
                    events = self.state.audit_events(request.run_id)
                    repair_events = events[repair_event_index + 1 :]
                    retained_evidence = tuple(
                        dict.fromkeys(
                            reference
                            for event in repair_events
                            for reference in event.evidence
                            if _DIGEST_RE.fullmatch(reference) is not None
                        )
                    )
                    repair_event = events[-1]
                    context_reference = repair_context_reference
                except (RunnerBlockedError, DecisionError) as error:
                    raise self._pause(
                        request,
                        reason="Rejected-step repair context requires reconciliation",
                        handback=None,
                        finding_ids=(),
                        evidence_references=retained_evidence,
                        attempt_id=repair_event.attempt_id,
                        held_stage="blocked",
                    ) from error
            if repair_event.event_type in {
                "self_review_findings",
                "checks_failed",
                "repair_context_saved",
            }:
                context_reference = (
                    repair_event.evidence[-1] if repair_event.evidence else None
                )
            if context_reference is not None:
                try:
                    (
                        finding_ids,
                        repair_context,
                        repair_context_reference,
                        coder_session_id,
                        candidate_digest,
                    ) = self._load_repair_context(
                        request,
                        repair_event,
                        repair_events,
                        context_reference,
                    )
                except RunnerBlockedError as error:
                    raise self._pause(
                        request,
                        reason="Persisted repair context requires manual reconciliation",
                        handback=None,
                        finding_ids=(),
                        evidence_references=retained_evidence,
                        attempt_id=repair_event.attempt_id,
                        held_stage="blocked",
                    ) from error
            if (
                coder_session_id is None
                or candidate_digest is None
                or coder_scope is None
            ):
                coder_handbacks = [
                    event
                    for event in repair_events
                    if event.event_type == "coder_handback"
                    and self._event_step_id(event) == request.step_id
                ]
                if coder_handbacks:
                    try:
                        retained_handback, _ = self._recovery_handback_from_event(
                            request, coder_handbacks[-1]
                        )
                        bound_session_id, bound_scope, bound_candidate, _ = (
                            self._coder_session_binding(coder_handbacks[-1])
                        )
                        if (
                            coder_session_id is not None
                            and coder_session_id != bound_session_id
                        ) or (
                            candidate_digest is not None
                            and candidate_digest != bound_candidate
                        ):
                            raise RunnerBlockedError(
                                "Recovery context differs from its coder handback"
                            )
                        coder_session_id = bound_session_id
                        coder_scope = bound_scope
                        candidate_digest = bound_candidate
                        self._assert_candidate_digest(bound_candidate)
                    except RunnerBlockedError:
                        # Keep the full event references below so explicit
                        # reconciliation can inspect a broken session binding.
                        coder_session_id = None
                        candidate_digest = None
                        coder_scope = None
                        retained_handback = None
            raise self._pause(
                request,
                reason="An active repair requires explicit recovery",
                handback=retained_handback,
                finding_ids=finding_ids,
                evidence_references=retained_evidence,
                attempt_id=repair_event.attempt_id,
                held_stage="blocked",
                coder_session_id=coder_session_id,
                coder_scope=coder_scope,
                candidate_digest=candidate_digest,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
            )
        if current.stage == "step_accepted":
            if events and events[-1].event_type == "handover_confirmed":
                return None
            if (
                request.next_step_id is None
                and events
                and events[-1].event_type
                in {"step_accepted_pass", "step_accepted_by_owner"}
                and self._event_step_id(events[-1]) == request.step_id
            ):
                # A final accepted step has no handover to resume. Keep its
                # existing read-only replay route ahead of interruption
                # handling for the new post-acceptance handover stage.
                return None
            if (
                len(events) >= 3
                and events[-1].event_type == "run_resumed"
                and events[-1].stage == "step_accepted"
            ):
                try:
                    recovery = self._load_authorized_active_resume(
                        request,
                        events,
                        active_stage="step_accepted",
                    )
                except RunnerBlockedError as error:
                    self._rehold_unverified_active_resume(
                        request,
                        events,
                        active_stage="step_accepted",
                        cause=error,
                    )
                    raise
                handback = self._load_recovery_handback(request, events, recovery)
                return dataclass_replace(recovery, handback=handback)
            self._pause_interrupted_active_stage(request, "step_accepted", events)
        if current.stage not in {"ready", "fix_required"}:
            self._pause_interrupted_active_stage(request, current.stage, events)
        if current.stage != "step_accepted":
            raise RunnerBlockedError(
                "An interrupted active stage must be reconciled before continuing"
            )

    def _recovery_handback_from_event(
        self,
        request: StepRunRequest,
        event: AuditEvent,
    ) -> tuple[CoderHandback, str]:
        """Rebuild one handback only from its exact session binding and preflight."""
        if (
            event.event_type != "coder_handback"
            or self._event_step_id(event) != request.step_id
            or event.attempt_id is None
            or len(event.evidence) != 3
        ):
            raise RunnerBlockedError("Retained coder handback is incomplete")
        session_id, scope, candidate_digest, preflight_reference = (
            self._coder_session_binding(event)
        )
        preflight = self._verify_session_preflight_reference(
            preflight_reference,
            request_run_id=request.run_id,
            request_step_id=request.step_id,
            attempt_id=event.attempt_id,
            session_id=session_id,
            scope=scope,
            allowed_phases={"implementation", "fix"},
        )
        evidence_reference = event.evidence[0]
        source_reference = preflight["evidence_reference"]
        if (
            preflight["verified"] is not True
            or preflight["source"] not in {"fixture", "runtime"}
            or not isinstance(source_reference, str)
        ):
            raise RunnerBlockedError("Retained coder session preflight is incomplete")
        try:
            self.artifacts.verify(evidence_reference)
            self.artifacts.verify(source_reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Retained coder evidence is unavailable"
            ) from error
        handback = CoderHandback(
            attempt_id=event.attempt_id,
            session=SessionEvidence(
                native_session_id=session_id,
                scope=scope,
                verified=True,
                source=cast(Literal["fixture", "runtime"], preflight["source"]),
                evidence_reference=source_reference,
            ),
            candidate_digest=candidate_digest,
            evidence_reference=evidence_reference,
        )
        return handback, event.evidence[2]

    def _pause_ready_history(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
    ) -> None:
        """Hold a completed ready candidate for explicit recovery after restart."""
        check_event = events[-1]
        if (
            check_event.event_type != "checks_passed"
            or check_event.stage != "ready"
            or self._event_step_id(check_event) != request.step_id
            or len(check_event.evidence) < 3
        ):
            self._pause_interrupted_active_stage(request, "ready", events)
        check_index = len(events) - 1
        self_review_event = next(
            (
                event
                for event in reversed(events[:check_index])
                if event.event_type == "self_review_clear"
                and self._event_step_id(event) == request.step_id
            ),
            None,
        )
        handback_event = next(
            (
                event
                for event in reversed(events[:check_index])
                if event.event_type == "coder_handback"
                and self._event_step_id(event) == request.step_id
            ),
            None,
        )
        if (
            self_review_event is None
            or handback_event is None
            or not self_review_event.evidence
            or self_review_event.evidence[0] != check_event.evidence[0]
            or self_review_event.evidence[0] != handback_event.evidence[0]
        ):
            self._pause_interrupted_active_stage(request, "ready", events)
        handback, binding_reference = self._recovery_handback_from_event(
            request, handback_event
        )
        if (
            check_event.evidence[0] != handback.evidence_reference
            or binding_reference not in handback_event.evidence
        ):
            self._pause_interrupted_active_stage(request, "ready", events)
        for reference in dict.fromkeys(
            (
                *handback_event.evidence,
                *self_review_event.evidence,
                *check_event.evidence,
            )
        ):
            if reference == handback.candidate_digest:
                continue
            try:
                self.artifacts.verify(reference)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise self._pause_interrupted_active_stage(
                    request,
                    "ready",
                    events,
                    cause=error,
                ) from error
        try:
            self._assert_candidate_digest(handback.candidate_digest)
        except RunnerBlockedError as error:
            raise self._pause_interrupted_active_stage(
                request,
                "ready",
                events,
                cause=error,
            ) from error
        raise self._pause(
            request,
            reason="A completed ready stage requires explicit restart reconciliation",
            handback=handback,
            finding_ids=(),
            evidence_references=tuple(
                dict.fromkeys(
                    (
                        *handback_event.evidence,
                        *self_review_event.evidence,
                        *check_event.evidence,
                    )
                )
            ),
            attempt_id=check_event.attempt_id,
            coder_scope=handback.session.scope,
        )

    def _pause_interrupted_active_stage(
        self,
        request: StepRunRequest,
        active_stage: str,
        events: tuple[AuditEvent, ...],
        *,
        cause: BaseException | None = None,
    ) -> ReconciliationRequired:
        """Persist the latest verifiable attempt context without dispatching it."""
        step_events = tuple(
            event for event in events if self._event_step_id(event) == request.step_id
        )
        evidence_references = tuple(
            dict.fromkeys(
                reference
                for event in step_events
                for reference in event.evidence
                if _DIGEST_RE.fullmatch(reference) is not None
            )
        )
        handback: CoderHandback | None = None
        handback_event = next(
            (
                event
                for event in reversed(step_events)
                if event.event_type == "coder_handback"
            ),
            None,
        )
        if handback_event is not None:
            try:
                handback, _ = self._recovery_handback_from_event(
                    request, handback_event
                )
            except RunnerBlockedError:
                # The checkpoint still retains every digest-linked event even
                # when the latest handback cannot be safely reconstructed.
                handback = None
        repair_event = next(
            (
                event
                for event in reversed(step_events)
                if event.event_type
                in {
                    "self_review_findings",
                    "checks_failed",
                    "repair_context_saved",
                }
                and event.evidence
            ),
            None,
        )
        finding_ids: tuple[str, ...] = ()
        repair_context: tuple[str, ...] = ()
        repair_context_reference: str | None = None
        if repair_event is not None:
            repair_context_reference = repair_event.evidence[-1]
            try:
                (
                    finding_ids,
                    repair_context,
                    repair_context_reference,
                    _,
                    _,
                ) = self._load_repair_context(
                    request,
                    repair_event,
                    step_events,
                    repair_context_reference,
                    allow_prior_coder_scope=True,
                )
            except RunnerBlockedError:
                repair_context_reference = None
        if active_stage == "step_accepted":
            # The latest stage event normally belongs to review or checks. A
            # post-acceptance checkpoint reserves a distinct handover attempt
            # instead of reusing another role's attempt identity.
            checkpoint_attempt_id = str(uuid.uuid4())
        else:
            checkpoint_attempt_id = next(
                (
                    event.attempt_id
                    for event in reversed(step_events)
                    if event.attempt_id
                ),
                None,
            )
        raise self._pause(
            request,
            reason=(
                f"Interrupted active stage {active_stage} requires manual reconciliation"
                if cause is None
                else f"Interrupted active stage {active_stage} could not be verified"
            ),
            handback=handback,
            finding_ids=finding_ids,
            evidence_references=evidence_references,
            attempt_id=checkpoint_attempt_id,
            held_stage="blocked",
            failure=cause,
            coder_session_id=(
                handback.session.native_session_id if handback is not None else None
            ),
            candidate_digest=(
                handback.candidate_digest if handback is not None else None
            ),
            coder_scope=(handback.session.scope if handback is not None else None),
            repair_context=repair_context,
            repair_context_reference=repair_context_reference,
        )

    def _rehold_unverified_active_resume(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
        *,
        active_stage: str,
        cause: RunnerBlockedError,
    ) -> None:
        """Return an unauthenticated active resume to its original held state.

        A caller can use the low-level StateStore API to record a resume event,
        but that event alone cannot authorize dispatch. Re-hold the run with
        the original checkpoint and evidence so rejecting that event cannot
        replace retained findings or repair context with an empty checkpoint.
        """
        if len(events) < 3:
            return
        held_event, resume_event = events[-2:]
        held_stages = {
            "paused",
            "waiting",
            "waiting_for_owner",
            "blocked",
            "stopped",
            "failed",
            "resumable",
        }
        if (
            held_event.event_type != "run_resumed"
            or held_event.stage not in held_stages
            or held_event.actor != self.policy.runner_id
            or not held_event.evidence
            or resume_event.event_type != "run_resumed"
            or resume_event.stage != active_stage
            or resume_event.actor != self.policy.runner_id
        ):
            return
        checkpoint_digest = held_event.evidence[0]
        try:
            self.artifacts.verify(checkpoint_digest)
        except (OSError, RuntimeError, TypeError, ValueError):
            return
        current = self.state.get_state(request.run_id)
        if (
            current is None
            or current.ended
            or current.stage != active_stage
            or resume_event.run_id != request.run_id
            or held_event.run_id != request.run_id
        ):
            return
        try:
            self.state.mark_run_resumable(
                request.run_id,
                expected_version=current.version,
                stage=held_event.stage,
                command_id=self._command_id(request, "rehold-unverified-resume"),
                actor=self.policy.runner_id,
                evidence=held_event.evidence,
            )
        except (RunLifecycleConflictError, StateConflictError, RunnerError):
            raise cause
        raise ReconciliationRequired(
            "Unverified active resume returned to its original held checkpoint",
            checkpoint_digest,
        ) from cause

    def _load_recovery_checkpoint(self, digest: str) -> dict[str, object]:
        """Load current or safely upgradeable legacy checkpoint evidence."""
        try:
            self.artifacts.verify(digest)
            data = self.artifacts.read(digest)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Runner recovery checkpoint evidence is unavailable"
            ) from error
        checkpoint = _json_object(data, "Runner recovery checkpoint")
        if (
            checkpoint.get("format") == _RUNNER_CHECKPOINT_FORMAT
            and set(checkpoint) == _RUNNER_CHECKPOINT_FIELDS
        ):
            pass
        elif (
            checkpoint.get("format") == _PREVIOUS_RUNNER_CHECKPOINT_FORMAT
            and set(checkpoint) == _PREVIOUS_RUNNER_CHECKPOINT_FIELDS
        ):
            # Version 4 retained the recipient but predates explicit target
            # binding. Other recovery stages can still use it; accepted-stage
            # retries fail closed without a retained next-step ID.
            checkpoint["next_step_id"] = None
        elif (
            checkpoint.get("format") == _OLDER_RUNNER_CHECKPOINT_FORMAT
            and set(checkpoint) == _OLDER_RUNNER_CHECKPOINT_FIELDS
        ):
            checkpoint["handover_scope"] = None
            checkpoint["next_step_id"] = None
        elif (
            checkpoint.get("format") == _LEGACY_RUNNER_CHECKPOINT_FORMAT
            and set(checkpoint) == _LEGACY_RUNNER_CHECKPOINT_FIELDS
        ):
            scope, coder_attempt_id = self._derive_checkpoint_coder_binding(checkpoint)
            if (
                checkpoint["coder_scope"] is not None
                and scope != checkpoint["coder_scope"]
            ):
                raise RunnerBlockedError(
                    "Previous checkpoint scope differs from verified coder history"
                )
            checkpoint["coder_attempt_id"] = coder_attempt_id
            checkpoint["handover_scope"] = None
            checkpoint["next_step_id"] = None
        elif (
            checkpoint.get("format") == _OLDEST_RUNNER_CHECKPOINT_FORMAT
            and set(checkpoint) == _OLDEST_RUNNER_CHECKPOINT_FIELDS
        ):
            legacy_run_id = checkpoint.get("run_id")
            if not isinstance(legacy_run_id, str) or not legacy_run_id:
                raise RunnerBlockedError("Legacy checkpoint has no run identity")
            events = self.state.audit_events(legacy_run_id)
            if (
                not events
                or events[0].event_type != "run_started"
                or len(events[0].evidence) != 1
            ):
                raise RunnerBlockedError(
                    "Legacy checkpoint cannot recover its run-plan binding"
                )
            binding = self._read_runner_record(
                events[0].evidence[0],
                label="Run plan binding",
                expected_format=_RUN_PLAN_BINDING_FORMAT,
                expected_fields=_RUN_PLAN_BINDING_FIELDS,
            )
            if binding["run_id"] != legacy_run_id:
                raise RunnerBlockedError(
                    "Legacy checkpoint differs from its run-plan binding"
                )
            scope, coder_attempt_id = self._derive_checkpoint_coder_binding(checkpoint)
            checkpoint.update(
                {
                    "plan_digest": binding["plan_digest"],
                    "execution_revision": binding["execution_revision"],
                    "check_contract_digest": binding["check_contract_digest"],
                    "workspace_identity_digest": binding["workspace_identity_digest"],
                    "coder_scope": scope,
                    "coder_attempt_id": coder_attempt_id,
                    "handover_scope": None,
                    "next_step_id": None,
                }
            )
        else:
            raise RunnerBlockedError(
                "Runner recovery checkpoint has an unsupported format"
            )
        for field in (
            "run_id",
            "step_id",
            "active_stage",
            "command_id",
            "reason",
            "created_at",
            "execution_revision",
        ):
            if not isinstance(checkpoint[field], str) or not checkpoint[field]:
                raise RunnerBlockedError(
                    f"Runner recovery checkpoint {field} is invalid"
                )
        for field in (
            "plan_digest",
            "check_contract_digest",
            "workspace_identity_digest",
        ):
            _require_digest(checkpoint[field], f"Recovery checkpoint {field}")
        for field in ("finding_ids", "evidence_references", "repair_context"):
            value = checkpoint[field]
            if not isinstance(value, list) or any(
                not isinstance(item, str) or not item for item in value
            ):
                raise RunnerBlockedError(
                    f"Runner recovery checkpoint {field} is invalid"
                )
        for reference in cast(list[str], checkpoint["evidence_references"]):
            _require_digest(reference, "Recovery checkpoint evidence reference")
        for field in ("candidate_digest", "repair_context_reference"):
            value = checkpoint[field]
            if value is not None:
                _require_digest(value, f"Recovery checkpoint {field}")
        coder_session_id = checkpoint["coder_session_id"]
        reviewer_session_id = checkpoint["reviewer_session_id"]
        for label, session_id in (
            ("coder", coder_session_id),
            ("reviewer", reviewer_session_id),
        ):
            if session_id is not None:
                try:
                    validate_native_session_id(session_id)
                except SessionContractError as error:
                    raise RunnerBlockedError(
                        f"Runner recovery checkpoint {label} session is invalid"
                    ) from error
        scope = checkpoint["coder_scope"]
        if scope is not None:
            self._decode_session_scope(scope, "Runner recovery checkpoint")
        handover_scope = checkpoint["handover_scope"]
        if handover_scope is not None:
            self._decode_session_scope(
                handover_scope, "Runner recovery checkpoint handover"
            )
        coder_attempt_id = checkpoint["coder_attempt_id"]
        if coder_attempt_id is not None:
            _require_text(coder_attempt_id, "Recovery checkpoint coder attempt")
        attempt_id = checkpoint["attempt_id"]
        if attempt_id is not None:
            _require_text(attempt_id, "Recovery checkpoint attempt")
        next_step_id = checkpoint["next_step_id"]
        if next_step_id is not None:
            _require_text(next_step_id, "Recovery checkpoint next step")
        return checkpoint

    def _derive_checkpoint_coder_binding(
        self,
        checkpoint: dict[str, object],
    ) -> tuple[dict[str, object] | None, str | None]:
        """Recover legacy coder scope and attempt only from verified history."""
        session_id = checkpoint.get("coder_session_id")
        candidate_digest = checkpoint.get("candidate_digest")
        if session_id is None or candidate_digest is None:
            return checkpoint.get("coder_scope"), None
        run_id = checkpoint.get("run_id")
        step_id = checkpoint.get("step_id")
        expected_coder_attempt_id = checkpoint.get("coder_attempt_id")
        retained_evidence = checkpoint.get("evidence_references")
        if (
            not isinstance(run_id, str)
            or not isinstance(step_id, str)
            or not isinstance(retained_evidence, list)
        ):
            raise RunnerBlockedError("Legacy checkpoint has incomplete coder bindings")
        events = self.state.audit_events(run_id)
        matches: list[tuple[AuditEvent, SessionScope]] = []
        for event in events:
            if (
                event.event_type != "coder_handback"
                or self._event_step_id(event) != step_id
                or event.attempt_id is None
            ):
                continue
            try:
                bound_session_id, scope, bound_candidate, preflight_reference = (
                    self._coder_session_binding(event)
                )
            except RunnerBlockedError:
                continue
            if (
                bound_session_id != session_id
                or bound_candidate != candidate_digest
                or event.evidence[0] not in retained_evidence
            ):
                continue
            preflight = self._verify_session_preflight_reference(
                preflight_reference,
                request_run_id=run_id,
                request_step_id=step_id,
                attempt_id=event.attempt_id,
                session_id=bound_session_id,
                scope=scope,
                allowed_phases={"implementation", "fix"},
            )
            if preflight["verified"] is not True:
                continue
            matches.append((event, scope))
        if not matches:
            raise RunnerBlockedError(
                "Legacy checkpoint cannot recover its coder scope from verified history"
            )
        exact_attempt_matches = [
            match
            for match in matches
            if match[0].attempt_id == expected_coder_attempt_id
        ]
        if expected_coder_attempt_id is not None and len(exact_attempt_matches) == 1:
            matches = exact_attempt_matches
        elif len(matches) != 1:
            raise RunnerBlockedError("Legacy checkpoint coder history is ambiguous")
        event, scope = matches[0]
        if checkpoint.get("coder_scope") is not None and checkpoint[
            "coder_scope"
        ] != asdict(scope):
            raise RunnerBlockedError(
                "Legacy checkpoint scope differs from verified coder history"
            )
        return asdict(scope), event.attempt_id

    def _verify_recovery_checkpoint_request(
        self,
        request: StepRunRequest,
        checkpoint: dict[str, object],
    ) -> None:
        """Reopen plan, workspace, candidate, and request bindings before resume."""
        if any(
            checkpoint[field] != getattr(request, request_field)
            for field, request_field in (
                ("run_id", "run_id"),
                ("step_id", "step_id"),
                ("plan_digest", "plan_digest"),
                ("execution_revision", "execution_revision"),
                ("check_contract_digest", "check_contract_digest"),
                ("workspace_identity_digest", "workspace_identity_digest"),
            )
        ):
            raise RunnerBlockedError(
                "Recovery request differs from the retained checkpoint binding"
            )
        if checkpoint["active_stage"] == "step_accepted":
            expected_handover_scope = (
                asdict(request.handover_scope)
                if request.handover_scope is not None
                else None
            )
            if (
                expected_handover_scope is None
                or checkpoint["handover_scope"] != expected_handover_scope
                or checkpoint["next_step_id"] != request.next_step_id
            ):
                raise RunnerBlockedError(
                    "Accepted handover retry changed or lacks its target binding"
                )
        try:
            confirmed = load_confirmed_plan(self.artifacts, request.plan_digest)
            contract_plan_digest, contracts = load_check_contracts(
                self.artifacts, request.check_contract_digest
            )
            self.workspace.verify()
        except PlanReconciliationRequired:
            raise
        except (OSError, TypeError, ValueError, WorkspaceError) as error:
            raise RunnerBlockedError(
                "Recovery plan, contracts, or workspace cannot be revalidated"
            ) from error
        if (
            confirmed.execution_revision != request.execution_revision
            or not self._plan_digest_in_lineage(confirmed, contract_plan_digest)
            or not any(contract.step_id == request.step_id for contract in contracts)
        ):
            raise RunnerBlockedError(
                "Recovery plan or check contract no longer matches the checkpoint"
            )
        if checkpoint["active_stage"] == "step_accepted":
            items = confirmed.mapping.dispatchable_items
            step_indexes = [
                index for index, item in enumerate(items) if item.id == request.step_id
            ]
            if len(step_indexes) != 1:
                raise RunnerBlockedError(
                    "Accepted recovery step is not uniquely mapped in the plan"
                )
            next_index = step_indexes[0] + 1
            expected_next_step_id = (
                items[next_index].id if next_index < len(items) else None
            )
            if (
                expected_next_step_id is None
                or request.next_step_id != expected_next_step_id
                or checkpoint["next_step_id"] != expected_next_step_id
            ):
                raise RunnerBlockedError(
                    "Accepted handover target differs from the confirmed plan"
                )
        events = self.state.audit_events(request.run_id)
        self._verify_run_plan_binding(request, confirmed, events)
        candidate_digest = checkpoint["candidate_digest"]
        if isinstance(candidate_digest, str):
            self._assert_candidate_digest(candidate_digest)

    def _validate_recovery_action(
        self,
        request: StepRunRequest,
        decision: RecoveryAuthorization,
        checkpoint: dict[str, object],
    ) -> None:
        """Require retry, switch, and replacement to match retained session facts."""
        coder_session_id = checkpoint["coder_session_id"]
        scope_value = checkpoint["coder_scope"]
        candidate_digest = checkpoint["candidate_digest"]
        if decision.action == "replace" and decision.actor != self.policy.owner_id:
            raise RunnerBlockedError(
                "Coder session replacement requires explicit Owner confirmation"
            )
        active_stage = checkpoint["active_stage"]
        if active_stage == "step_accepted" and decision.action != "retry":
            raise RunnerBlockedError(
                "Accepted handover recovery must retry the retained session"
            )
        if (
            active_stage == "ready"
            and candidate_digest is not None
            and decision.action in {"switch", "replace"}
            and (coder_session_id is None or scope_value is None)
        ):
            raise RunnerBlockedError(
                "Ready candidate switching requires its retained coder session and scope"
            )
        if checkpoint["active_stage"] == "fix_required" and (
            coder_session_id is None or candidate_digest is None
        ):
            raise RunnerBlockedError(
                "Fix recovery requires the retained coder session and candidate"
            )
        previous_scope = (
            self._decode_session_scope(scope_value, "Runner recovery checkpoint")
            if scope_value is not None
            else None
        )
        if coder_session_id is None:
            if decision.action == "replace":
                raise RunnerBlockedError(
                    "Coder replacement requires a retained coder session"
                )
            if previous_scope is None:
                raise RunnerBlockedError(
                    "Recovery cannot verify the intended pre-dispatch coder scope"
                )
            if decision.action == "retry":
                if request.coder_scope != previous_scope:
                    raise RunnerBlockedError(
                        "Retry must retain the exact coder scope from the checkpoint"
                    )
            elif decision.action == "switch":
                if (
                    request.coder_scope.profile_id == previous_scope.profile_id
                    and request.coder_scope.profile_version
                    == previous_scope.profile_version
                ):
                    raise RunnerBlockedError(
                        "A switched coder request must select a different profile version"
                    )
                self._verify_recovery_destination(request, previous_scope)
            return
        if previous_scope is None:
            if decision.action == "replace" and decision.actor == self.policy.owner_id:
                self._verify_recovery_destination(request, previous_scope)
                return
            raise RunnerBlockedError(
                "Recovery cannot verify the retained coder profile and scope"
            )
        if decision.action == "retry":
            if request.coder_scope != previous_scope:
                raise RunnerBlockedError(
                    "Retry must retain the exact coder scope from the checkpoint"
                )
        elif decision.action == "switch":
            if (
                request.coder_scope.profile_id == previous_scope.profile_id
                and request.coder_scope.profile_version
                == previous_scope.profile_version
            ):
                raise RunnerBlockedError(
                    "A switched coder request must select a different profile version"
                )
            self._verify_recovery_destination(request, previous_scope)
        elif decision.action == "replace":
            self._verify_recovery_destination(request, previous_scope)

    def _verify_recovery_destination(
        self,
        request: StepRunRequest,
        previous_scope: SessionScope | None,
    ) -> None:
        """Fail closed unless the authority qualifies the recovery destination."""
        authority = self.recovery_authority
        verifier = getattr(authority, "verify_switch_destination", None)
        if not callable(verifier):
            raise RunnerBlockedError(
                "A qualified provider/profile/billing destination verifier is required"
            )
        try:
            qualified = verifier(
                self.artifacts,
                self.policy,
                request,
                previous_scope,
            )
        except RecoveryAuthorizationError as error:
            raise RunnerBlockedError(
                "Recovery destination failed qualification"
            ) from error
        if qualified is not True:
            raise RunnerBlockedError("Recovery destination failed qualification")

    @staticmethod
    def _recovery_request_digest(request: StepRunRequest) -> str:
        """Return a digest binding every immutable field of a recovery request."""
        return sha256(_canonical_json(asdict(request))).hexdigest()

    def _load_recovery_handback(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
        recovery: _AuthorizedResume,
    ) -> CoderHandback:
        """Rebuild the exact retained coder handback for an authorized retry."""
        if recovery.coder_session_id is None or recovery.candidate_digest is None:
            raise RunnerBlockedError(
                "Repair retry has no retained coder session and candidate"
            )
        if (
            recovery.attempt_id is None
            or recovery.coder_scope is None
            or recovery.handback_evidence_reference is None
            or recovery.handback_binding_reference is None
            or recovery.handback_evidence_reference not in recovery.evidence_references
        ):
            raise RunnerBlockedError(
                "Recovery checkpoint does not bind the exact coder handback"
            )
        for event in reversed(events):
            if (
                event.event_type != "coder_handback"
                or self._event_step_id(event) != request.step_id
                or len(event.evidence) != 3
                or event.evidence[0] != recovery.handback_evidence_reference
                or event.evidence[2] != recovery.handback_binding_reference
            ):
                continue
            session_id, scope, candidate_digest, preflight_reference = (
                self._coder_session_binding(event)
            )
            if (
                session_id != recovery.coder_session_id
                or scope != recovery.coder_scope
                or candidate_digest != recovery.candidate_digest
                or event.attempt_id != recovery.attempt_id
            ):
                raise RunnerBlockedError(
                    "Retained coder handback differs from checkpoint attempt or scope"
                )
            preflight = self._verify_session_preflight_reference(
                preflight_reference,
                request_run_id=request.run_id,
                request_step_id=request.step_id,
                attempt_id=event.attempt_id,
                session_id=session_id,
                scope=scope,
                allowed_phases={"implementation", "fix"},
            )
            source_reference = preflight["evidence_reference"]
            if (
                preflight["verified"] is not True
                or preflight["source"] not in {"fixture", "runtime"}
                or not isinstance(source_reference, str)
            ):
                raise RunnerBlockedError(
                    "Retained coder session preflight is incomplete"
                )
            try:
                self.artifacts.verify(source_reference)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise RunnerBlockedError(
                    "Retained coder session evidence is unavailable"
                ) from error
            self._assert_candidate_digest(candidate_digest)
            return CoderHandback(
                attempt_id=event.attempt_id,
                session=SessionEvidence(
                    native_session_id=session_id,
                    scope=scope,
                    verified=True,
                    source=cast(Literal["fixture", "runtime"], preflight["source"]),
                    evidence_reference=source_reference,
                ),
                candidate_digest=candidate_digest,
                evidence_reference=event.evidence[0],
            )
        raise RunnerBlockedError(
            "No retained coder handback matches the recovery checkpoint"
        )

    def _find_checkpoint_handback_reference(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
        checkpoint: dict[str, object],
    ) -> tuple[str, str] | None:
        """Find one event handback bound to all retained checkpoint identities."""
        session_id = checkpoint["coder_session_id"]
        candidate_digest = checkpoint["candidate_digest"]
        attempt_id = checkpoint["coder_attempt_id"]
        scope_value = checkpoint["coder_scope"]
        evidence_references = checkpoint["evidence_references"]
        if session_id is None and candidate_digest is None:
            return None
        if (
            not isinstance(session_id, str)
            or not isinstance(candidate_digest, str)
            or not isinstance(attempt_id, str)
            or not isinstance(scope_value, dict)
            or not isinstance(evidence_references, list)
        ):
            raise RunnerBlockedError(
                "Recovery checkpoint does not fully bind its coder handback"
            )
        expected_scope = self._decode_session_scope(
            scope_value, "Runner recovery checkpoint"
        )
        matches: set[tuple[str, str]] = set()
        for event in events:
            if (
                event.event_type != "coder_handback"
                or self._event_step_id(event) != request.step_id
                or event.attempt_id != attempt_id
                or len(event.evidence) != 3
                or event.evidence[0] not in evidence_references
            ):
                continue
            bound_session, bound_scope, bound_candidate, _ = (
                self._coder_session_binding(event)
            )
            if (
                bound_session == session_id
                and bound_scope == expected_scope
                and bound_candidate == candidate_digest
            ):
                matches.add((event.evidence[0], event.evidence[2]))
        if len(matches) != 1:
            raise RunnerBlockedError(
                "Recovery checkpoint does not identify one exact coder handback"
            )
        return next(iter(matches))

    def _load_authorized_active_resume(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
        *,
        active_stage: str,
    ) -> _AuthorizedResume:
        """Verify authority, checkpoint, and dependencies before active dispatch."""
        authority = self.recovery_authority
        if authority is None or authority.identity != self.policy.human_authority_id:
            raise RunnerBlockedError("A qualified recovery authority is required")
        if len(events) < 3:
            raise RunnerBlockedError(
                "A ready resume lacks an authorized recovery checkpoint"
            )
        held_event, resume_event = events[-2:]
        if (
            held_event.event_type != "run_resumed"
            or held_event.stage not in _HELD_RECOVERY_STAGES
            or resume_event.event_type != "run_resumed"
            or resume_event.stage != active_stage
            or resume_event.actor != self.policy.runner_id
            or len(resume_event.evidence) < 3
            or len(set(resume_event.evidence)) != len(resume_event.evidence)
        ):
            raise RunnerBlockedError(
                "Active resume does not follow a canonical held checkpoint"
            )
        checkpoint_digest = held_event.evidence[0] if held_event.evidence else None
        if (
            not isinstance(checkpoint_digest, str)
            or resume_event.evidence[0] != checkpoint_digest
        ):
            raise RunnerBlockedError(
                "Active resume is not bound to the held checkpoint"
            )
        checkpoint = self._load_recovery_checkpoint(checkpoint_digest)
        self._verify_held_checkpoint_evidence(
            held_event,
            checkpoint_digest,
            checkpoint,
        )
        if checkpoint["active_stage"] != active_stage:
            raise RunnerBlockedError(
                "Active resume does not match the checkpoint active stage"
            )
        # Authenticate the complete active-resume proof before the plan-drift
        # branch can copy its evidence into a replacement checkpoint.
        decision_reference = resume_event.evidence[1]
        decision_record = self._read_runner_record(
            decision_reference,
            label="Recovery decision",
            expected_format="peach-runner-recovery-decision-1",
            expected_fields={
                "format",
                "checkpoint_digest",
                "request_digest",
                "action",
                "actor",
                "rationale",
                "authority_id",
                "attestation_reference",
                "evidence_references",
            },
        )
        attestation_reference = decision_record["attestation_reference"]
        evidence_references = decision_record["evidence_references"]
        if (
            not isinstance(attestation_reference, str)
            or _DIGEST_RE.fullmatch(attestation_reference) is None
            or resume_event.evidence[2] != attestation_reference
            or decision_record["checkpoint_digest"] != checkpoint_digest
            or decision_record["request_digest"]
            != self._recovery_request_digest(request)
            or decision_record["authority_id"] != authority.identity
            or not isinstance(evidence_references, list)
            or any(
                not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None
                for value in evidence_references
            )
            or len(evidence_references) != len(set(evidence_references))
            or tuple(resume_event.evidence[3:]) != tuple(evidence_references)
        ):
            raise RunnerBlockedError(
                "Recovery decision differs from the active resume event"
            )
        try:
            for evidence_reference in evidence_references:
                self.artifacts.verify(evidence_reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Active resume decision evidence is unavailable"
            ) from error
        decision = RecoveryAuthorization(
            action=cast(RecoveryAction, decision_record["action"]),
            actor=cast(str, decision_record["actor"]),
            checkpoint_digest=checkpoint_digest,
            rationale=cast(str, decision_record["rationale"]),
            evidence_references=tuple(evidence_references),
        )
        try:
            verified = authority.verify_persisted_decision(
                self.artifacts,
                self.policy,
                request,
                decision_record,
                attestation_reference,
            )
        except RecoveryAuthorizationError as error:
            raise RunnerBlockedError(
                "Persisted recovery authority proof is invalid"
            ) from error
        if verified is not True:
            raise RunnerBlockedError("Persisted recovery authority proof is invalid")
        try:
            self._verify_recovery_checkpoint_request(request, checkpoint)
        except PlanReconciliationRequired as error:
            raise self._pause_for_recovery_plan_drift(
                request,
                error,
                checkpoint,
                checkpoint_digest=checkpoint_digest,
                prior_evidence_references=(
                    *held_event.evidence,
                    *resume_event.evidence,
                ),
            ) from error
        self._validate_recovery_action(request, decision, checkpoint)
        rejected_repair = None
        if active_stage == "fix_required":
            rejected_repair = self._verify_fix_recovery_context(
                request,
                events,
                checkpoint,
                action=decision.action,
            )
        handback_bindings = self._find_checkpoint_handback_reference(
            request, events, checkpoint
        )
        if rejected_repair is not None:
            (
                finding_ids,
                repair_context,
                coder_session_id,
                candidate_digest,
                context_reference,
                repair_evidence,
                source_attempt_id,
                _,
                _,
            ) = rejected_repair
            self._transition(
                request,
                stage="fix_required",
                event_type="repair_context_saved",
                attempt_id=source_attempt_id,
                evidence=(*repair_evidence, context_reference),
            )
            events = self.state.audit_events(request.run_id)
            # The handback references above were authenticated against the
            # pre-transition history. The appended repair event cannot change
            # their identity, and subsequent loading sees the complete chain.
        repair_context = tuple(cast(list[str], checkpoint["repair_context"]))
        if rejected_repair is not None:
            repair_context = rejected_repair[1]
        if active_stage == "ready" and decision.action in {"switch", "replace"}:
            previous_scope = checkpoint["coder_scope"]
            handover_context = [
                (
                    "Authorized recovery handover: "
                    f"{decision.action} by {decision.actor}; "
                    f"reason: {decision.rationale}"
                ),
                (
                    "Original task binding: "
                    f"run={request.run_id}; step={request.step_id}; "
                    f"plan={request.plan_digest}; "
                    f"revision={request.execution_revision}; "
                    f"checks={request.check_contract_digest}; "
                    f"workspace={request.workspace_identity_digest}"
                ),
            ]
            if checkpoint["candidate_digest"] is not None:
                handover_context.extend(
                    (
                        (
                            "Retain the exact ready candidate and predecessor "
                            "session: "
                            f"candidate={checkpoint['candidate_digest']}; "
                            f"session={checkpoint['coder_session_id']}; "
                            "scope="
                            f"{_canonical_json(previous_scope).decode('utf-8')}"
                        ),
                        (
                            "Continue from the retained candidate using the "
                            "request's original task and acceptance criteria. "
                            "Preserve all edits, findings, pending obligations, "
                            "and audit lineage; revalidate before any new review."
                        ),
                    )
                )
            else:
                handover_context.extend(
                    (
                        (
                            "Pre-dispatch recovery has no sealed candidate. "
                            f"Prior selected scope: "
                            f"{_canonical_json(previous_scope).decode('utf-8')}"
                        ),
                        (
                            "Inspect the current workspace and checkpoint "
                            "evidence before continuing. Preserve any existing "
                            "edits, findings, pending obligations, and audit "
                            "lineage; revalidate before review."
                        ),
                    )
                )
            repair_context = tuple(
                dict.fromkeys(
                    (
                        *repair_context,
                        *handover_context,
                    )
                )
            )
        return _AuthorizedResume(
            action=decision.action,
            checkpoint_digest=checkpoint_digest,
            coder_session_id=cast(str | None, checkpoint["coder_session_id"]),
            candidate_digest=cast(str | None, checkpoint["candidate_digest"]),
            finding_ids=(
                rejected_repair[0]
                if rejected_repair is not None
                else tuple(cast(list[str], checkpoint["finding_ids"]))
            ),
            evidence_references=tuple(
                dict.fromkeys(
                    (
                        checkpoint_digest,
                        *cast(list[str], checkpoint["evidence_references"]),
                        *held_event.evidence,
                        *resume_event.evidence,
                        *decision.evidence_references,
                        *(rejected_repair[5] if rejected_repair is not None else ()),
                        *((rejected_repair[4],) if rejected_repair is not None else ()),
                    )
                )
            ),
            repair_context=repair_context,
            repair_context_reference=(
                rejected_repair[4]
                if rejected_repair is not None
                else cast(str | None, checkpoint["repair_context_reference"])
            ),
            active_stage=active_stage,
            attempt_id=cast(str | None, checkpoint["coder_attempt_id"]),
            coder_scope=(
                self._decode_session_scope(
                    checkpoint["coder_scope"], "Runner recovery checkpoint"
                )
                if checkpoint["coder_scope"] is not None
                else None
            ),
            handback_evidence_reference=(
                handback_bindings[0] if handback_bindings is not None else None
            ),
            handback_binding_reference=(
                handback_bindings[1] if handback_bindings is not None else None
            ),
            handover_attempt_id=(
                cast(str | None, checkpoint["attempt_id"])
                if active_stage == "step_accepted"
                and checkpoint["attempt_id"] != checkpoint["coder_attempt_id"]
                else None
            ),
            previous_reviews=(
                rejected_repair[7] if rejected_repair is not None else ()
            ),
            prior_dispositions=(
                rejected_repair[8] if rejected_repair is not None else ()
            ),
        )

    def _verify_fix_recovery_context(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
        checkpoint: dict[str, object],
        *,
        action: RecoveryAction,
    ) -> _RejectedRepairContext | None:
        """Rebuild fix instructions from their original event and coder binding."""
        context_reference = checkpoint["repair_context_reference"]
        coder_attempt_id = checkpoint["coder_attempt_id"]
        source_events = events[:-2]
        trigger_events = [
            event
            for event in source_events
            if event.event_type
            in {
                "self_review_findings",
                "checks_failed",
                "repair_context_saved",
            }
            and self._event_step_id(event) == request.step_id
        ]
        rejection_events = [
            event
            for event in source_events
            if event.event_type == "step_rejected"
            and self._event_step_id(event) == request.step_id
        ]
        if rejection_events and (
            not trigger_events
            or rejection_events[-1].version > trigger_events[-1].version
        ):
            rejection_event = rejection_events[-1]
            rejected_repair = self._rebuild_rejected_repair_context(
                request,
                rejection_event,
                tuple(
                    event
                    for event in source_events
                    if event.version < rejection_event.version
                ),
            )
            (
                _,
                _,
                session_id,
                candidate_digest,
                _,
                _,
                attempt_id,
                _,
                _,
            ) = rejected_repair
            if (
                session_id != checkpoint["coder_session_id"]
                or candidate_digest != checkpoint["candidate_digest"]
                or attempt_id != checkpoint["coder_attempt_id"]
            ):
                raise RunnerBlockedError(
                    "Rejected-step recovery differs from its held coder binding"
                )
            return rejected_repair
        if (
            not isinstance(context_reference, str)
            or not isinstance(coder_attempt_id, str)
            or not coder_attempt_id
            or len(events) < 3
        ):
            raise RunnerBlockedError(
                "Fix recovery has no complete repair-context handoff"
            )
        if (
            not trigger_events
            or not trigger_events[-1].evidence
            or trigger_events[-1].evidence[-1] != context_reference
        ):
            raise RunnerBlockedError(
                "Fix recovery does not use the latest repair-context event"
            )
        self._verify_repair_context_chain(request, source_events)
        try:
            (
                finding_ids,
                repair_context,
                loaded_reference,
                coder_session_id,
                candidate_digest,
            ) = self._load_repair_context(
                request,
                trigger_events[-1],
                source_events,
                context_reference,
                allow_prior_coder_scope=action in {"switch", "replace"},
                expected_attempt_id=coder_attempt_id,
            )
        except (OSError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Fix recovery repair context cannot be loaded"
            ) from error
        if (
            loaded_reference != context_reference
            or list(finding_ids) != checkpoint["finding_ids"]
            or list(repair_context) != checkpoint["repair_context"]
            or coder_session_id != checkpoint["coder_session_id"]
            or candidate_digest != checkpoint["candidate_digest"]
        ):
            raise RunnerBlockedError(
                "Fix recovery context differs from its authenticated handoff"
            )
        return None

    def _verify_repair_context_chain(
        self,
        request: StepRunRequest,
        events: tuple[AuditEvent, ...],
    ) -> None:
        """Verify ordered repair contexts before an authorized coder retry.

        Live recovery must enforce the same obligation accumulation as public
        completion replay. Otherwise a valid latest context could hide an
        earlier finding or instruction before the next implementation turn.
        """
        fix_required = False
        context_reference: str | None = None
        pending_source: AuditEvent | None = None
        pending_context: dict[str, object] | None = None
        pending_unconsumed = False
        attempt_starts: dict[str, AuditEvent] = {}
        handback_attempt_ids: set[str] = set()
        for index, event in enumerate(events):
            if self._event_step_id(event) != request.step_id:
                continue
            if event.event_type == "coder_attempt_started":
                attempt_id = event.attempt_id
                if (
                    not isinstance(attempt_id, str)
                    or not attempt_id.strip()
                    or attempt_id in attempt_starts
                ):
                    raise RunnerBlockedError(
                        "Repair history has a missing or reused coder attempt start"
                    )
                attempt_starts[attempt_id] = event
                if fix_required and (
                    context_reference is None
                    or event.evidence.count(context_reference) != 1
                    or pending_source is None
                    or not pending_source.evidence
                    or event.evidence.count(pending_source.evidence[0]) != 1
                ):
                    raise RunnerBlockedError(
                        "Repair attempt start does not retain its triggering context"
                    )
                pending_unconsumed = False
                continue
            if event.event_type == "coder_handback":
                attempt_id = event.attempt_id
                if not isinstance(attempt_id, str) or not attempt_id.strip():
                    raise RunnerBlockedError(
                        "Repair handback has no preceding unique coder attempt start"
                    )
                attempt_start = attempt_starts.get(attempt_id)
                if (
                    attempt_start is None
                    or attempt_start.version >= event.version
                    or attempt_id in handback_attempt_ids
                ):
                    raise RunnerBlockedError(
                        "Repair handback has no preceding unique coder attempt start"
                    )
                handback_attempt_ids.add(attempt_id)
                continue
            if event.event_type in {
                "self_review_findings",
                "checks_failed",
                "repair_context_saved",
            }:
                if not event.evidence:
                    raise RunnerBlockedError(
                        "Repair-stage event has no retained context"
                    )
                _, _, loaded_reference, _, _ = self._load_repair_context(
                    request,
                    event,
                    events[:index],
                    event.evidence[-1],
                    allow_prior_coder_scope=True,
                )
                context = self._read_repair_context_record(loaded_reference)
                coder_attempt_id = context["coder_attempt_id"]
                source_events = [
                    prior
                    for prior in events[:index]
                    if prior.event_type == "coder_handback"
                    and prior.attempt_id == coder_attempt_id
                    and self._event_step_id(prior) == request.step_id
                ]
                # _load_repair_context() has already required one unique prior
                # source event. Reuse that verified identity for chain ordering.
                if len(source_events) != 1:
                    raise RunnerBlockedError(
                        "Repair context has no unique prior coder handback"
                    )
                source = source_events[0]
                if pending_context is not None and (
                    context_reference not in event.evidence[:-1]
                    or not set(pending_context["finding_ids"]).issubset(
                        context["finding_ids"]
                    )
                    or not set(pending_context["repair_context"]).issubset(
                        context["repair_context"]
                    )
                    or (pending_unconsumed and source != pending_source)
                ):
                    raise RunnerBlockedError(
                        "Successive repair contexts do not retain prior obligations"
                    )
                pending_source = source
                pending_context = context
                pending_unconsumed = True
                context_reference = event.evidence[-1]
                fix_required = True
            elif event.event_type == "step_rejected":
                fix_required = True
                pending_source = None
                pending_unconsumed = False

    def _verify_held_checkpoint_evidence(
        self,
        held_event: AuditEvent,
        checkpoint_digest: str,
        checkpoint: dict[str, object],
    ) -> None:
        """Require a held event to retain the checkpoint's exact evidence list."""
        references = checkpoint["evidence_references"]
        if (
            not isinstance(references, list)
            or any(
                not isinstance(reference, str)
                or _DIGEST_RE.fullmatch(reference) is None
                for reference in references
            )
            or len(references) != len(set(references))
            or tuple(held_event.evidence) != (checkpoint_digest, *references)
        ):
            raise RunnerBlockedError(
                "Held checkpoint evidence differs from its persisted record"
            )
        try:
            for reference in references:
                self.artifacts.verify(reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Held checkpoint evidence is unavailable"
            ) from error

    def _validate_step_request(
        self, request: StepRunRequest
    ) -> tuple[bool, frozenset[str], frozenset[str], ConfirmedPlan, bool]:
        """Validate the request and return previously used role sessions."""
        if (
            workspace_identity_digest(self.workspace)
            != request.workspace_identity_digest
        ):
            raise RunnerBlockedError(
                "Requested workspace identity differs from the managed workspace"
            )
        if request.coder_scope.workspace_identity != request.workspace_identity_digest:
            raise RunnerBlockedError("Coder session scope names another workspace")
        if (
            request.handover_scope is not None
            and request.handover_scope.workspace_identity
            != request.workspace_identity_digest
        ):
            raise RunnerBlockedError("Handover recipient scope names another workspace")
        try:
            confirmed = load_confirmed_plan(self.artifacts, request.plan_digest)
        except PlanReconciliationRequired as error:
            raise self._pause_for_plan_drift(
                request,
                error,
                handback=None,
                finding_ids=(),
                evidence_references=(),
            ) from error
        except (OSError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Confirmed plan requires reconciliation before implementation"
            ) from error
        if confirmed.execution_revision != request.execution_revision:
            raise RunnerBlockedError("Requested plan execution revision is stale")
        try:
            item = confirmed.mapping.item(request.step_id)
        except KeyError as error:
            raise RunnerBlockedError(
                "Requested step is absent from the confirmed plan"
            ) from error
        if not item.dispatchable:
            raise RunnerBlockedError("Requested plan item is not dispatchable")
        try:
            contract_plan_digest, contracts = load_check_contracts(
                self.artifacts,
                request.check_contract_digest,
            )
        except (
            CheckContractConfirmationError,
            OSError,
            TypeError,
            ValueError,
        ) as error:
            raise RunnerBlockedError(
                "Confirmed check contracts are unavailable"
            ) from error
        if (
            not self._plan_digest_in_lineage(confirmed, request.plan_digest)
            or not self._plan_digest_in_lineage(confirmed, contract_plan_digest)
            or not any(contract.step_id == request.step_id for contract in contracts)
        ):
            raise RunnerBlockedError(
                "The requested step has no applicable check contract for its plan"
            )
        current = self.state.get_state(request.run_id)
        events = self.state.audit_events(request.run_id) if current is not None else ()
        if current is not None:
            self._verify_run_plan_binding(request, confirmed, events)
        if current is None:
            accepted_steps: tuple[str, ...] = ()
        else:
            try:
                accepted_steps = _accepted_steps(
                    self.artifacts,
                    events,
                    request.plan_digest,
                    confirmed,
                    runner_id=self.policy.runner_id,
                    run_state=current,
                    preserve_plan_drift=True,
                )
            except PlanReconciliationRequired as error:
                raise self._pause_for_plan_drift(
                    request,
                    error,
                    handback=None,
                    finding_ids=(),
                    evidence_references=(),
                ) from error
            except DecisionError as error:
                raise RunnerBlockedError(
                    "Run history cannot authorize another plan step"
                ) from error
        items = confirmed.mapping.dispatchable_items
        prior_coder_session_ids: frozenset[str] = frozenset()
        prior_reviewer_session_ids: frozenset[str] = frozenset()
        pending_handover_recovery = self._has_pending_accepted_handover(
            request,
            confirmed,
            current,
            events,
            accepted_steps,
        )
        if current is not None:
            (
                prior_coder_session_ids,
                prior_reviewer_session_ids,
            ) = self._verify_handover_history(
                request,
                confirmed,
                events,
                allow_pending_handover_step=(
                    request.step_id if pending_handover_recovery else None
                ),
            )
        if pending_handover_recovery:
            return (
                False,
                prior_coder_session_ids,
                prior_reviewer_session_ids,
                confirmed,
                True,
            )
        if len(accepted_steps) >= len(items):
            if (
                accepted_steps == tuple(item.id for item in items)
                and request.step_id == items[-1].id
                and request.next_step_id is None
            ):
                return (
                    True,
                    prior_coder_session_ids,
                    prior_reviewer_session_ids,
                    confirmed,
                    False,
                )
            raise RunnerBlockedError("The confirmed plan has no unresolved step")
        step_index = len(accepted_steps)
        expected_step = items[step_index].id
        if request.step_id != expected_step:
            raise RunnerBlockedError(
                "Requested step is not the next unresolved confirmed plan step"
            )
        next_index = step_index + 1
        expected_next_step = items[next_index].id if next_index < len(items) else None
        if request.next_step_id != expected_next_step:
            raise RunnerBlockedError(
                "Requested handover does not match the next confirmed plan step"
            )
        return (
            False,
            prior_coder_session_ids,
            prior_reviewer_session_ids,
            confirmed,
            False,
        )

    def _has_pending_accepted_handover(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan,
        current: RunState | None,
        events: tuple[AuditEvent, ...],
        accepted_steps: tuple[str, ...],
    ) -> bool:
        """Recognize only the current accepted step's incomplete handover."""
        if (
            current is None
            or current.ended
            or not accepted_steps
            or accepted_steps[-1] != request.step_id
        ):
            return False
        items = confirmed.mapping.dispatchable_items
        accepted_index = len(accepted_steps) - 1
        next_index = accepted_index + 1
        if next_index >= len(items) or request.next_step_id != items[next_index].id:
            return False
        accepted_events = [
            (index, event)
            for index, event in enumerate(events)
            if event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
            and self._event_step_id(event) == request.step_id
        ]
        if len(accepted_events) != 1:
            return False
        accepted_event_index, accepted_event = accepted_events[0]
        binding, _document = self._accepted_event_binding(accepted_event)
        if (
            binding.plan_digest != request.plan_digest
            or binding.execution_revision != request.execution_revision
            or binding.check_contract_digest != request.check_contract_digest
            or binding.workspace_identity_digest != request.workspace_identity_digest
            or binding.step_id != request.step_id
        ):
            return False
        if (
            accepted_event_index + 1 < len(events)
            and events[accepted_event_index + 1].event_type == "handover_confirmed"
        ):
            return False
        if any(
            event.event_type == "handover_confirmed"
            and self._event_step_id(event) == request.step_id
            for event in events[accepted_event_index + 1 :]
        ):
            return False

        if current.stage == "step_accepted":
            if (
                events
                and events[-1].event_type == "run_resumed"
                and events[-1].stage == "step_accepted"
            ):
                held_event = events[-2] if len(events) >= 2 else None
                return self._held_handover_checkpoint_matches(
                    request,
                    binding.candidate_digest,
                    held_event,
                )
            # A process can stop after acceptance and before beginning the
            # handover. _ensure_run_started() will first create a held
            # checkpoint; no handover work is admitted on this path.
            return accepted_event_index == len(events) - 1

        if current.stage not in _HELD_RECOVERY_STAGES or not events:
            return False
        held_event = events[-1]
        if (
            held_event.event_type != "run_resumed"
            or held_event.stage != current.stage
            or held_event.version != current.version
        ):
            return False
        return self._held_handover_checkpoint_matches(
            request,
            binding.candidate_digest,
            held_event,
        )

    def _held_handover_checkpoint_matches(
        self,
        request: StepRunRequest,
        accepted_candidate_digest: str,
        held_event: AuditEvent | None,
    ) -> bool:
        """Confirm a held record points at this accepted handover boundary."""
        if (
            held_event is None
            or held_event.event_type != "run_resumed"
            or not held_event.evidence
        ):
            return False
        checkpoint_digest = held_event.evidence[0]
        try:
            checkpoint = self._load_recovery_checkpoint(checkpoint_digest)
            self._verify_held_checkpoint_evidence(
                held_event,
                checkpoint_digest,
                checkpoint,
            )
        except RunnerBlockedError:
            return False
        return (
            checkpoint["run_id"] == request.run_id
            and checkpoint["step_id"] == request.step_id
            and checkpoint["active_stage"] == "step_accepted"
            and checkpoint["candidate_digest"] == accepted_candidate_digest
            and accepted_candidate_digest in checkpoint["evidence_references"]
        )

    def _plan_digest_in_lineage(self, confirmed: ConfirmedPlan, digest: str) -> bool:
        """Check that a plan record is an ancestor of this execution revision."""
        current = confirmed
        seen: set[str] = set()
        while True:
            if current.execution_revision != confirmed.execution_revision:
                return False
            artifact_digest = current.artifact_digest
            if artifact_digest == digest:
                return True
            if artifact_digest in seen:
                return False
            seen.add(artifact_digest)
            previous_digest = current.previous_record_digest
            if previous_digest is None:
                return False
            try:
                current = load_confirmed_plan_record(self.artifacts, previous_digest)
            except (KeyError, OSError, TypeError, ValueError):
                return False

    def _verify_run_plan_binding(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan,
        events: tuple[AuditEvent, ...],
    ) -> None:
        """Require a request to match its run's immutable plan contract.

        A legacy or incomplete ``run_started`` event cannot be safely rebound
        to whichever plan a later caller supplies. Presentation-only records
        remain valid when they descend from the bound plan without changing
        the execution revision.
        """
        if not events or events[0].event_type != "run_started":
            raise RunnerBlockedError("Run history has no canonical start event")
        if len(events[0].evidence) != 1:
            raise RunnerBlockedError(
                "Run start has no unique confirmed-plan binding; explicit "
                "reconciliation is required"
            )
        try:
            validate_run_plan_binding(
                self.artifacts,
                request.run_id,
                confirmed,
                events,
                check_contract_digest=request.check_contract_digest,
                workspace_identity_digest=request.workspace_identity_digest,
            )
        except FinalReportError as error:
            raise RunnerBlockedError(
                "The request differs from the confirmed plan contract bound to this run"
            ) from error

    def _read_runner_record(
        self,
        digest: str,
        *,
        label: str,
        expected_format: str,
        expected_fields: set[str],
    ) -> dict[str, object]:
        """Verify and decode one exact canonical runner artifact."""
        try:
            self.artifacts.verify(digest)
            data = self.artifacts.read(digest)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(f"{label} evidence is unavailable") from error
        document = _json_object(data, label)
        if (
            set(document) != expected_fields
            or document.get("format") != expected_format
        ):
            raise RunnerBlockedError(f"{label} evidence has an unsupported format")
        return document

    def _decode_session_scope(self, value: object, label: str) -> SessionScope:
        """Decode one complete durable session scope."""
        fields = set(SessionScope.__dataclass_fields__)
        if not isinstance(value, dict) or set(value) != fields:
            raise RunnerBlockedError(f"{label} scope evidence is incomplete")
        try:
            return SessionScope(**value)
        except (SessionContractError, TypeError, ValueError) as error:
            raise RunnerBlockedError(f"{label} scope evidence is invalid") from error

    def _coder_session_binding(
        self, event: AuditEvent
    ) -> tuple[str, SessionScope, str, str]:
        """Reload the session, preflight, and candidate for one coder handback."""
        if event.event_type != "coder_handback" or len(event.evidence) != 3:
            raise RunnerBlockedError("Coder handback omits its session binding")
        try:
            self.artifacts.verify(event.evidence[0])
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Coder handback evidence is unavailable"
            ) from error
        document = self._read_runner_record(
            event.evidence[2],
            label="Coder session binding",
            expected_format="peach-coder-session-binding-2",
            expected_fields={
                "format",
                "run_id",
                "step_id",
                "attempt_id",
                "candidate_digest",
                "handback_evidence_reference",
                "session_preflight_reference",
                "session_preflight_phase",
                "native_session_id",
                "scope",
            },
        )
        scope = self._decode_session_scope(document["scope"], "Coder session")
        session_id = document["native_session_id"]
        candidate_digest = document["candidate_digest"]
        preflight_reference = document["session_preflight_reference"]
        if (
            document["run_id"] != event.run_id
            or document["step_id"] != self._event_step_id(event)
            or document["attempt_id"] != event.attempt_id
            or document["handback_evidence_reference"] != event.evidence[0]
            or candidate_digest != event.evidence[1]
            or not isinstance(preflight_reference, str)
            or not isinstance(session_id, str)
            or scope.workspace_identity == ""
            or not isinstance(candidate_digest, str)
            or _DIGEST_RE.fullmatch(candidate_digest) is None
        ):
            raise RunnerBlockedError("Coder session binding differs from its event")
        _require_text(session_id, "Coder native session ID")
        if not isinstance(document["attempt_id"], str):
            raise RunnerBlockedError("Coder preflight attempt identity is malformed")
        preflight_document = self._verify_session_preflight_reference(
            preflight_reference,
            request_run_id=event.run_id,
            request_step_id=self._event_step_id(event) or "",
            attempt_id=document["attempt_id"],
            session_id=session_id,
            scope=scope,
            allowed_phases={"implementation", "fix"},
        )
        if preflight_document["phase"] != document["session_preflight_phase"]:
            raise RunnerBlockedError("Coder session preflight phase differs")
        return session_id, scope, candidate_digest, preflight_reference

    def _persist_repair_context(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        coder_binding_reference: str,
        *,
        trigger: str,
        trigger_attempt_id: str,
        finding_ids: tuple[str, ...],
        repair_context: tuple[str, ...],
        evidence_references: tuple[str, ...],
    ) -> str:
        """Persist exact same-session repair inputs before entering fix_required."""
        return self._persist_repair_context_record(
            request,
            coder_attempt_id=handback.attempt_id,
            coder_session_id=handback.session.native_session_id,
            candidate_digest=handback.candidate_digest,
            coder_binding_reference=coder_binding_reference,
            trigger=trigger,
            trigger_attempt_id=trigger_attempt_id,
            finding_ids=finding_ids,
            repair_context=repair_context,
            evidence_references=evidence_references,
        )

    @staticmethod
    def _merge_repair_context(
        existing_finding_ids: tuple[str, ...],
        existing_context: tuple[str, ...],
        new_finding_ids: tuple[str, ...],
        new_context: tuple[str, ...],
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Retain earlier repair obligations while adding newly observed ones."""
        return (
            tuple(dict.fromkeys((*existing_finding_ids, *new_finding_ids))),
            tuple(dict.fromkeys((*existing_context, *new_context))),
        )

    def _load_no_progress_history(
        self,
        request: StepRunRequest,
        *,
        allow_prior_coder_scope: bool = False,
    ) -> set[tuple[str, tuple[str, ...]]]:
        """Rebuild prior candidate/finding states from this step's audit trail.

        A verified switch or Owner-confirmed replacement may select a new
        coder scope. In that case, historical repair records remain valid when
        they match their own persisted handback, even though they differ from
        the newly authorized scope.
        """
        events = self.state.audit_events(request.run_id)
        states: set[tuple[str, tuple[str, ...]]] = set()
        for event in events:
            if self._event_step_id(event) != request.step_id:
                continue
            if event.event_type == "review_recorded":
                if len(event.evidence) != 2:
                    raise RunnerBlockedError("Review history has incomplete evidence")
                try:
                    envelope = _read_stored_review(self.artifacts, event.evidence[0])
                except (ReviewProtocolError, OSError, TypeError, ValueError) as error:
                    raise RunnerBlockedError("Review history is unavailable") from error
                finding_ids = tuple(finding.finding_id for finding in envelope.findings)
                if finding_ids:
                    states.add(
                        (envelope.binding.candidate_digest, tuple(sorted(finding_ids)))
                    )
                continue
            if (
                event.event_type
                not in {
                    "self_review_findings",
                    "checks_failed",
                    "repair_context_saved",
                }
                or not event.evidence
            ):
                continue
            try:
                finding_ids, _, _, _, candidate_digest = self._load_repair_context(
                    request,
                    event,
                    events,
                    event.evidence[-1],
                    allow_prior_coder_scope=allow_prior_coder_scope,
                )
            except RunnerBlockedError as error:
                raise RunnerBlockedError(
                    "Recorded failure state cannot be used for loop detection"
                ) from error
            if finding_ids:
                states.add((candidate_digest, tuple(sorted(finding_ids))))
        return states

    @staticmethod
    def _repeated_failure_state(
        states: set[tuple[str, tuple[str, ...]]],
        candidate_digest: str,
        finding_ids: tuple[str, ...],
    ) -> bool:
        """Record one finding identity set and report an unchanged repeat."""
        if not finding_ids:
            return False
        identity = (candidate_digest, tuple(sorted(set(finding_ids))))
        repeated = identity in states
        states.add(identity)
        return repeated

    def _persist_repair_context_record(
        self,
        request: StepRunRequest,
        *,
        coder_attempt_id: str,
        coder_session_id: str,
        candidate_digest: str,
        coder_binding_reference: str,
        trigger: str,
        trigger_attempt_id: str,
        finding_ids: tuple[str, ...],
        repair_context: tuple[str, ...],
        evidence_references: tuple[str, ...],
    ) -> str:
        """Publish repair inputs bound to one retained coder attempt."""
        _require_text(coder_attempt_id, "Coder attempt ID")
        _require_text(coder_session_id, "Coder native session ID")
        _require_digest(candidate_digest, "Repair candidate digest")
        _require_text(trigger, "Repair context trigger")
        _require_text(trigger_attempt_id, "Repair trigger attempt ID")
        if len(finding_ids) > 256 or len(repair_context) > 256:
            raise RunnerBlockedError("Repair context exceeds its item limit")
        for value in finding_ids:
            _require_text(value, "Repair finding ID")
        for value in repair_context:
            _require_text(value, "Repair context item")
        for reference in evidence_references:
            _require_digest(reference, "Repair evidence reference")
        _require_digest(coder_binding_reference, "Coder binding reference")
        self.artifacts.verify(coder_binding_reference)
        for reference in evidence_references:
            try:
                self.artifacts.verify(reference)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise RunnerBlockedError(
                    "Repair context evidence is unavailable"
                ) from error
        record = {
            "format": "peach-runner-repair-context-2",
            "run_id": request.run_id,
            "step_id": request.step_id,
            "coder_attempt_id": coder_attempt_id,
            "coder_session_id": coder_session_id,
            "candidate_digest": candidate_digest,
            "coder_binding_reference": coder_binding_reference,
            "trigger": trigger,
            "trigger_attempt_id": trigger_attempt_id,
            "finding_ids": finding_ids,
            "repair_context": repair_context,
            "evidence_references": tuple(dict.fromkeys(evidence_references)),
        }
        encoded = _canonical_json(record)
        if len(encoded) > 1_048_576:
            raise RunnerBlockedError("Repair context exceeds its size limit")
        return self.artifacts.publish(encoded)

    def _rebuild_rejected_repair_context(
        self,
        request: StepRunRequest,
        rejection_event: AuditEvent,
        repair_events: tuple[AuditEvent, ...],
    ) -> _RejectedRepairContext:
        """Rebuild repair inputs from the authenticated rejection and review."""
        if (
            rejection_event.event_type != "step_rejected"
            or not rejection_event.evidence
        ):
            raise RunnerBlockedError("Rejected-step evidence is unavailable")
        try:
            document = self._read_runner_record(
                rejection_event.evidence[0],
                label="Rejected-step decision",
                expected_format=_RECORD_FORMAT,
                expected_fields=set(_DECISION_FIELDS),
            )
        except RunnerBlockedError:
            document = self._read_runner_record(
                rejection_event.evidence[0],
                label="Rejected-step decision",
                expected_format="peach-step-decision-2",
                expected_fields=set(_LEGACY_DECISION_FIELDS),
            )
        raw_binding = document.get("binding")
        if not isinstance(raw_binding, dict) or set(raw_binding) != set(
            EvaluationBinding.__dataclass_fields__
        ):
            raise RunnerBlockedError("Rejected-step binding is malformed")
        try:
            binding = EvaluationBinding(**raw_binding)
        except (TypeError, ValueError) as error:
            raise RunnerBlockedError("Rejected-step binding is invalid") from error
        if (
            document.get("action") != "reject"
            or binding.run_id != request.run_id
            or binding.step_id != request.step_id
            or binding.plan_digest != request.plan_digest
            or binding.execution_revision != request.execution_revision
            or binding.check_contract_digest != request.check_contract_digest
            or binding.workspace_identity_digest != request.workspace_identity_digest
            or document.get("actor") != rejection_event.actor
            or rejection_event.run_id != request.run_id
            or self._event_step_id(rejection_event) != request.step_id
            or rejection_event.stage != "fix_required"
        ):
            raise RunnerBlockedError("Rejected-step decision differs from the request")
        try:
            evaluation_events = [
                event
                for event in repair_events
                if event.event_type == "evaluation_started"
                and event.run_id == binding.run_id
                and event.version < rejection_event.version
                and _evaluation_binding(self.artifacts, event).evaluation_id
                == binding.evaluation_id
            ]
        except (DecisionError, OSError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Rejected-step evaluation history is invalid"
            ) from error
        if (
            len(evaluation_events) != 1
            or _evaluation_binding(self.artifacts, evaluation_events[0]) != binding
        ):
            raise RunnerBlockedError(
                "Rejected-step decision has no unique matching evaluation"
            )

        raw_rejection = document.get("rejection")
        raw_evidence_references = document.get("evidence_references")
        if (
            not isinstance(raw_rejection, dict)
            or set(raw_rejection) != set(RejectionFeedback.__dataclass_fields__)
            or not isinstance(raw_evidence_references, list)
            or any(not isinstance(value, str) for value in raw_evidence_references)
            or len(raw_evidence_references) != len(set(raw_evidence_references))
            or rejection_event.evidence
            != (rejection_event.evidence[0], *raw_evidence_references)
            or document.get("review_digest") is not None
            or document.get("cumulative_attestation_digest") is not None
            or document.get("criterion_decisions") != []
            or document.get("criterion_verifier_id") is not None
            or document.get("criterion_attestation_reference") is not None
            or document.get("approvals") != []
            or document.get("owner_override") is not None
        ):
            raise RunnerBlockedError("Rejected-step decision evidence is malformed")
        raw_rejection = dict(raw_rejection)
        rejection_evidence = raw_rejection.get("evidence_references")
        if not isinstance(rejection_evidence, list) or any(
            not isinstance(value, str) for value in rejection_evidence
        ):
            raise RunnerBlockedError("Rejection evidence references are malformed")
        raw_rejection["evidence_references"] = tuple(rejection_evidence)
        try:
            rejection = RejectionFeedback(**raw_rejection)
            _validate_binding(binding, self.policy)
            if rejection.actor != document.get("actor"):
                raise DecisionError("Rejection actor differs from its decision")
            _validate_rejection(self.artifacts, self.policy, binding, rejection)
            human_responses = _human_response_bundle(
                action="reject",
                criterion_decisions=(),
                approvals=(),
                owner_override=None,
                rejection=rejection,
            )
            human_attestation_reference = document.get(
                "human_response_attestation_reference"
            )
            expected_references = tuple(
                dict.fromkeys(
                    (
                        rejection.authority_reference,
                        *rejection.evidence_references,
                        *(
                            (human_attestation_reference,)
                            if human_attestation_reference is not None
                            else ()
                        ),
                    )
                )
            )
            if tuple(raw_evidence_references) != expected_references:
                raise DecisionError("Rejection evidence set is incomplete or unordered")
            _verify_persisted_human_responses(
                self.artifacts,
                binding,
                self.policy,
                "reject",
                human_responses,
                human_attestation_reference,
                tuple(raw_evidence_references),
            )
        except (DecisionError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Rejected-step decision history is invalid"
            ) from error
        rationale = raw_rejection.get("rationale")
        feedback = raw_rejection.get("feedback")
        _require_text(rationale, "Owner rejection rationale")
        _require_text(feedback, "Owner repair feedback")

        source_events = [
            event
            for event in repair_events
            if event.event_type == "coder_handback"
            and event.version < rejection_event.version
            and self._event_step_id(event) == request.step_id
        ]
        if not source_events:
            raise RunnerBlockedError("Rejected step has no retained coder handback")
        try:
            self._verify_repair_context_chain(request, repair_events)
        except RunnerBlockedError as error:
            raise RunnerBlockedError(
                "Rejected-step repair history is malformed"
            ) from error
        source_event = source_events[-1]
        session_id, source_scope, candidate_digest, _ = self._coder_session_binding(
            source_event
        )
        if (
            candidate_digest != binding.candidate_digest
            or source_scope.workspace_identity != request.workspace_identity_digest
        ):
            raise RunnerBlockedError("Rejected-step coder binding is stale")
        try:
            self._assert_candidate_digest(candidate_digest)
        except RunnerBlockedError as error:
            raise RunnerBlockedError(
                "Rejected-step candidate seal is unavailable or stale"
            ) from error

        review_events: list[tuple[AuditEvent, ReviewBinding, str, int]] = []
        for event in repair_events:
            if (
                event.event_type != "review_recorded"
                or event.version >= rejection_event.version
                or len(event.evidence) != 2
            ):
                continue
            try:
                envelope = _read_stored_review(self.artifacts, event.evidence[0])
            except (ReviewProtocolError, OSError, TypeError, ValueError) as error:
                raise RunnerBlockedError(
                    "Rejected-step review history is unavailable"
                ) from error
            if (
                envelope.binding.run_id == request.run_id
                and envelope.binding.step_id == request.step_id
            ):
                review_events.append(
                    (
                        event,
                        envelope.binding,
                        envelope.reviewer_profile_id,
                        envelope.reviewer_profile_version,
                    )
                )
        if not review_events:
            raise RunnerBlockedError("Rejected step has no retained review")
        (
            review_event,
            retained_review_binding,
            reviewer_profile_id,
            reviewer_profile_version,
        ) = review_events[-1]
        if len(review_event.evidence) != 2:
            raise RunnerBlockedError("Rejected-step review event is malformed")
        review_binding = ReviewBinding(
            run_id=binding.run_id,
            step_id=binding.step_id,
            plan_digest=binding.plan_digest,
            candidate_digest=binding.candidate_digest,
            evaluation_id=binding.evaluation_id,
            attempt_id=retained_review_binding.attempt_id,
            coder_session_id=session_id,
            reviewer_session_id=retained_review_binding.reviewer_session_id,
        )
        if (
            retained_review_binding != review_binding
            or review_event.actor != review_binding.reviewer_session_id
            or review_event.attempt_id != review_binding.attempt_id
        ):
            raise RunnerBlockedError("Rejected-step review binds another evaluation")
        prior_review_digests = tuple(
            event.evidence[0] for event, _, _, _ in review_events[:-1]
        )
        try:
            prior_reviews = load_review_history(
                self.artifacts,
                prior_review_digests,
                review_binding,
                allow_presentation_lineage=True,
            )
            prior_finding_ids = tuple(
                dict.fromkeys(
                    finding.finding_id
                    for prior_review in prior_reviews
                    for finding in prior_review.envelope.findings
                )
            )
            review = load_verified_review(
                self.artifacts,
                review_event.evidence[0],
                ReviewExpectation(
                    binding=review_binding,
                    reviewer_profile_id=reviewer_profile_id,
                    reviewer_profile_version=reviewer_profile_version,
                    prior_finding_ids=prior_finding_ids,
                    prior_review_digests=prior_review_digests,
                ),
                allow_presentation_lineage=True,
            )
        except (ReviewProtocolError, OSError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Rejected-step review history requires reconciliation"
            ) from error
        if review.digest != review_event.evidence[0]:
            raise RunnerBlockedError("Rejected-step review chain is incomplete")
        if review.envelope.binding != review_binding:
            raise RunnerBlockedError("Rejected-step review binds another evaluation")

        finding_ids: tuple[str, ...] = ()
        repair_context: tuple[str, ...] = ()
        earlier_evidence: tuple[str, ...] = ()
        context_events = [
            event
            for event in repair_events
            if event.version < rejection_event.version
            and event.event_type
            in {"self_review_findings", "checks_failed", "repair_context_saved"}
            and event.evidence
        ]
        for context_event in context_events:
            previous_ids, previous_context, context_ref, _, _ = (
                self._load_repair_context(
                    request,
                    context_event,
                    repair_events,
                    context_event.evidence[-1],
                    allow_prior_coder_scope=True,
                )
            )
            finding_ids, repair_context = self._merge_repair_context(
                finding_ids,
                repair_context,
                previous_ids,
                previous_context,
            )
            earlier_evidence = tuple(
                dict.fromkeys((*earlier_evidence, *context_event.evidence, context_ref))
            )
        finding_ids, repair_context = self._merge_repair_context(
            finding_ids,
            repair_context,
            tuple(finding.finding_id for finding in review.envelope.findings),
            tuple(
                f"{finding.finding_id}: {finding.summary}\n{finding.details}"
                for finding in review.envelope.findings
            ),
        )
        _, repair_context = self._merge_repair_context(
            finding_ids,
            repair_context,
            (),
            (
                f"Owner rejection rationale: {rationale}",
                f"Owner repair feedback: {feedback}",
            ),
        )
        evidence_references = tuple(
            dict.fromkeys(
                (
                    *earlier_evidence,
                    *source_event.evidence,
                    *review_event.evidence,
                    *rejection_event.evidence,
                )
            )
        )
        if len(source_event.evidence) != 3:
            raise RunnerBlockedError("Rejected-step coder binding is malformed")
        context_reference = self._persist_repair_context_record(
            request,
            coder_attempt_id=source_event.attempt_id or "",
            coder_session_id=session_id,
            candidate_digest=candidate_digest,
            coder_binding_reference=source_event.evidence[2],
            trigger="repair_context_saved",
            trigger_attempt_id=source_event.attempt_id or "",
            finding_ids=finding_ids,
            repair_context=repair_context,
            evidence_references=evidence_references,
        )
        review_history = (*prior_reviews, review)
        return (
            finding_ids,
            repair_context,
            session_id,
            candidate_digest,
            context_reference,
            evidence_references,
            source_event.attempt_id or "",
            review_history,
            review.envelope.prior_dispositions,
        )

    def _load_repair_context(
        self,
        request: StepRunRequest,
        event: AuditEvent,
        repair_events: tuple[AuditEvent, ...],
        context_reference: str,
        *,
        allow_prior_coder_scope: bool = False,
        expected_attempt_id: str | None = None,
    ) -> tuple[tuple[str, ...], tuple[str, ...], str, str, str]:
        """Verify repair context and its coder binding before checkpointing."""
        if event.event_type not in {
            "self_review_findings",
            "checks_failed",
            "repair_context_saved",
        }:
            raise RunnerBlockedError("Repair context has an unsupported trigger event")
        if (
            event.run_id != request.run_id
            or not event.evidence
            or event.evidence[-1] != context_reference
        ):
            raise RunnerBlockedError("Repair context reference differs from its event")
        document = self._read_repair_context_record(context_reference)
        step_id = self._event_step_id(event)
        binding_reference = document.get("coder_binding_reference")
        attempt_id = document.get("coder_attempt_id")
        source_events = [
            prior
            for prior in repair_events
            if prior.event_type == "coder_handback"
            and prior.attempt_id == attempt_id
            and self._event_step_id(prior) == step_id
        ]
        if (
            document.get("run_id") != event.run_id
            or document.get("step_id") != step_id
            or document.get("trigger") != event.event_type
            or not isinstance(event.attempt_id, str)
            or not event.attempt_id.strip()
            or document.get("trigger_attempt_id") != event.attempt_id
            or (expected_attempt_id is not None and attempt_id != expected_attempt_id)
            or not isinstance(binding_reference, str)
            or len(source_events) != 1
            or source_events[0].version >= event.version
        ):
            raise RunnerBlockedError("Repair context is not bound to its event")
        source_event = source_events[0]
        session_id, source_scope, candidate_digest, _ = self._coder_session_binding(
            source_event
        )
        if (
            len(source_event.evidence) != 3
            or source_event.evidence[2] != binding_reference
            or document.get("coder_session_id") != session_id
            or document.get("candidate_digest") != candidate_digest
            or (source_scope != request.coder_scope and not allow_prior_coder_scope)
        ):
            raise RunnerBlockedError("Repair context differs from its coder handback")
        finding_ids = document.get("finding_ids")
        repair_context = document.get("repair_context")
        evidence_references = document.get("evidence_references")
        if (
            not isinstance(finding_ids, list)
            or len(finding_ids) > 256
            or any(
                not isinstance(value, str) or not value.strip() for value in finding_ids
            )
            or not isinstance(repair_context, list)
            or len(repair_context) > 256
            or any(
                not isinstance(value, str) or not value.strip()
                for value in repair_context
            )
            or not isinstance(evidence_references, list)
            or any(
                not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None
                for value in evidence_references
            )
            or len(evidence_references) != len(set(evidence_references))
            or tuple(evidence_references) != event.evidence[:-1]
        ):
            raise RunnerBlockedError("Repair context fields are malformed")
        if (event.event_type == "self_review_findings" and not finding_ids) or (
            event.event_type == "checks_failed"
            and "required-checks-failed" not in finding_ids
        ):
            raise RunnerBlockedError("Repair context omits its triggering finding")
        if (
            event.event_type == "repair_context_saved"
            and event.attempt_id != source_event.attempt_id
        ):
            raise RunnerBlockedError("Saved repair context names another coder attempt")
        for value in finding_ids:
            _require_text(value, "Retained repair finding ID")
        if len(finding_ids) != len(set(finding_ids)):
            raise RunnerBlockedError("Retained repair finding IDs are duplicated")
        for value in repair_context:
            _require_text(value, "Retained repair context item")
        for reference in evidence_references:
            try:
                self.artifacts.verify(reference)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise RunnerBlockedError(
                    "Retained repair evidence is unavailable"
                ) from error
        return (
            tuple(finding_ids),
            tuple(repair_context),
            context_reference,
            session_id,
            candidate_digest,
        )

    def _read_repair_context_record(self, reference: str) -> dict[str, object]:
        """Read one exact repair-context record with a bound trigger attempt."""
        return self._read_runner_record(
            reference,
            label="Repair context",
            expected_format="peach-runner-repair-context-2",
            expected_fields={
                "format",
                "run_id",
                "step_id",
                "coder_attempt_id",
                "coder_session_id",
                "candidate_digest",
                "coder_binding_reference",
                "trigger",
                "trigger_attempt_id",
                "finding_ids",
                "repair_context",
                "evidence_references",
            },
        )

    @staticmethod
    def _event_step_id(event: AuditEvent) -> str | None:
        """Read the step identity from a runner-owned command key."""
        return _event_step_id(event)

    def _accepted_event_binding(
        self, event: AuditEvent
    ) -> tuple[EvaluationBinding, dict[str, object]]:
        """Load the validated decision binding behind one accepted event."""
        if (
            event.event_type not in {"step_accepted_pass", "step_accepted_by_owner"}
            or not event.evidence
        ):
            raise RunnerBlockedError("Accepted-step event has no decision record")
        try:
            self.artifacts.verify(event.evidence[0])
            document = _json_object(
                self.artifacts.read(event.evidence[0]), "Accepted decision"
            )
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Accepted decision evidence is unavailable"
            ) from error
        if document.get("format") not in {
            "peach-step-decision-2",
            "peach-step-decision-3",
        }:
            raise RunnerBlockedError(
                "Accepted decision evidence has an unsupported format"
            )
        raw_binding = document.get("binding")
        if not isinstance(raw_binding, dict) or set(raw_binding) != set(
            EvaluationBinding.__dataclass_fields__
        ):
            raise RunnerBlockedError("Accepted decision binding is malformed")
        try:
            binding = EvaluationBinding(**raw_binding)
        except (TypeError, ValueError) as error:
            raise RunnerBlockedError("Accepted decision binding is invalid") from error
        return binding, document

    def _verify_handover_history(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan,
        events: tuple[AuditEvent, ...],
        *,
        allow_pending_handover_step: str | None = None,
    ) -> tuple[frozenset[str], frozenset[str]]:
        """Reopen handovers and enforce attempt and session uniqueness."""
        items = confirmed.mapping.dispatchable_items
        step_indexes = {item.id: index for index, item in enumerate(items)}
        accepted_events = [
            (index, event)
            for index, event in enumerate(events)
            if event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
        ]
        handled_handover_indexes: set[int] = set()
        accepted_session_steps: dict[str, str] = {}
        reviewer_session_ids: set[str] = set()
        dispute_reviewer_session_ids: set[str] = set()
        dismissed_finding_session_ids: set[str] = set()
        review_envelopes: dict[str, ReviewEnvelope] = {}
        review_event_by_digest: dict[str, AuditEvent] = {}
        dispute_submissions: dict[str, set[str]] = {}
        review_attempt_ids: set[str] = set()
        dispute_attempt_ids: set[str] = set()
        attempt_roles = _event_attempt_roles(
            events,
            error_type=RunnerBlockedError,
        )

        def register_attempt(attempt_id: str, role: str) -> None:
            """Add retained receipt attempts to the shared event-role registry."""
            _register_attempt_role(
                attempt_roles,
                attempt_id,
                role,
                error_type=RunnerBlockedError,
            )

        for event in events:
            if event.event_type not in {
                "plan_final_checks_passed",
                "plan_final_checks_failed",
            }:
                continue
            if event.attempt_id is None:
                raise RunnerBlockedError(
                    "Final plan-check history has no attempt identity"
                )
            if event.event_type != "plan_final_checks_passed":
                continue
            if not event.evidence:
                raise RunnerBlockedError(
                    "Passing final plan checks have no retained attempt record"
                )
            try:
                final_check_record = load_final_check_attempt(
                    self.artifacts, event.evidence[0]
                )
            except FinalReportError as error:
                raise RunnerBlockedError(
                    "Passing final plan-check attempt is unavailable"
                ) from error
            if (
                final_check_record["run_id"] != request.run_id
                or final_check_record["attempt_id"] != event.attempt_id
            ):
                raise RunnerBlockedError(
                    "Final plan-check event differs from its attempt record"
                )
            for cumulative_attempt_id in final_check_record["cumulative_attempt_ids"]:
                register_attempt(
                    cumulative_attempt_id,
                    "cumulative-check-receipt",
                )

        try:
            _validate_decision_lifecycle(
                events,
                request.run_id,
                self.policy.runner_id,
            )
        except DecisionError as error:
            raise RunnerBlockedError("Run lifecycle history is invalid") from error

        for event in events:
            if event.event_type == "review_recorded":
                if len(event.evidence) != 2:
                    raise RunnerBlockedError("Review history has incomplete evidence")
                try:
                    envelope = _read_stored_review(self.artifacts, event.evidence[0])
                except (ReviewProtocolError, OSError, TypeError, ValueError) as error:
                    raise RunnerBlockedError("Review history is unavailable") from error
                binding = envelope.binding
                if (
                    binding.run_id != request.run_id
                    or self._event_step_id(event) != binding.step_id
                    or event.actor != binding.reviewer_session_id
                    or event.attempt_id != binding.attempt_id
                ):
                    raise RunnerBlockedError(
                        "Review history identity differs from its event"
                    )
                if binding.reviewer_session_id in reviewer_session_ids:
                    raise RunnerBlockedError(
                        "An independent reviewer session is reused within the run"
                    )
                reviewer_session_ids.add(binding.reviewer_session_id)
                if binding.attempt_id in review_attempt_ids:
                    raise RunnerBlockedError(
                        "A review attempt is reused within the run"
                    )
                review_attempt_ids.add(binding.attempt_id)
                review_envelopes[event.evidence[0]] = envelope
                review_event_by_digest[event.evidence[0]] = event
                dismissed_finding_session_ids.update(
                    disposition.reviewer_session_id
                    for disposition in envelope.prior_dispositions
                    if disposition.status == "dismissed"
                )
                continue

            if event.event_type == "coder_dispute_submitted":
                if len(event.evidence) != 1 or event.attempt_id is None:
                    raise RunnerBlockedError("Coder dispute audit is incomplete")
                document = self._read_runner_record(
                    event.evidence[0],
                    label="Coder dispute submission",
                    expected_format="peach-coder-dispute-submission-1",
                    expected_fields={
                        "format",
                        "run_id",
                        "step_id",
                        "evaluation_id",
                        "candidate_digest",
                        "coder_attempt_id",
                        "coder_session_id",
                        "review_digest",
                        "disputes",
                    },
                )
                disputes = document["disputes"]
                review_digest = document["review_digest"]
                if not isinstance(document["step_id"], str) or not isinstance(
                    review_digest, str
                ):
                    raise RunnerBlockedError("Coder dispute fields are malformed")
                review_event = review_event_by_digest.get(review_digest)
                envelope = review_envelopes.get(review_digest)
                if (
                    event.actor != self.policy.runner_id
                    or self._event_step_id(event) != document["step_id"]
                    or document["run_id"] != request.run_id
                    or document["step_id"] not in step_indexes
                    or document["coder_attempt_id"] != event.attempt_id
                    or not isinstance(disputes, list)
                    or not disputes
                    or review_event is None
                    or envelope is None
                    or review_event.version >= event.version
                    or envelope.binding.evaluation_id != document["evaluation_id"]
                    or envelope.binding.candidate_digest != document["candidate_digest"]
                    or envelope.binding.coder_session_id != document["coder_session_id"]
                ):
                    raise RunnerBlockedError("Coder dispute differs from its review")
                source_handback = next(
                    (
                        prior
                        for prior in reversed(events)
                        if prior.event_type == "coder_handback"
                        and prior.attempt_id == event.attempt_id
                        and prior.version < event.version
                        and self._event_step_id(prior) == document["step_id"]
                    ),
                    None,
                )
                if source_handback is None:
                    raise RunnerBlockedError("Coder dispute has no exact handback")
                session_id, _, candidate_digest, _ = self._coder_session_binding(
                    source_handback
                )
                if (
                    session_id != document["coder_session_id"]
                    or candidate_digest != document["candidate_digest"]
                ):
                    raise RunnerBlockedError("Coder dispute names another session")
                finding_map = {
                    finding.finding_id: finding for finding in envelope.findings
                }
                ids: set[str] = set()
                for raw_dispute in disputes:
                    if not isinstance(raw_dispute, dict):
                        raise RunnerBlockedError("Coder dispute entry is malformed")
                    try:
                        dispute = CoderFindingDispute(**raw_dispute)
                    except (TypeError, RunnerBlockedError) as error:
                        raise RunnerBlockedError(
                            "Coder dispute entry is malformed"
                        ) from error
                    if (
                        dispute.finding_id not in finding_map
                        or dispute.finding_id in ids
                    ):
                        raise RunnerBlockedError(
                            "Coder dispute names a missing or duplicate finding"
                        )
                    first_origin_digest = next(
                        (
                            digest
                            for digest, prior_envelope in review_envelopes.items()
                            if prior_envelope.binding.step_id == document["step_id"]
                            and any(
                                finding.finding_id == dispute.finding_id
                                for finding in prior_envelope.findings
                            )
                        ),
                        None,
                    )
                    if dispute.origin_review_digest != first_origin_digest:
                        raise RunnerBlockedError(
                            "Coder dispute does not retain its finding origin"
                        )
                    ids.add(dispute.finding_id)
                    self.artifacts.verify(dispute.evidence_reference)
                dispute_submissions[event.evidence[0]] = ids
                continue

            if event.event_type == "dispute_review_recorded":
                if len(event.evidence) != 1 or event.attempt_id is None:
                    raise RunnerBlockedError("Dispute review audit is incomplete")
                document = self._read_runner_record(
                    event.evidence[0],
                    label="Dispute review result",
                    expected_format="peach-dispute-review-result-1",
                    expected_fields={
                        "format",
                        "run_id",
                        "step_id",
                        "evaluation_id",
                        "candidate_digest",
                        "plan_digest",
                        "origin_review_digest",
                        "attempt_id",
                        "reviewer_session_id",
                        "submission_reference",
                        "disputed_finding_ids",
                        "disposition_evidence_references",
                    },
                )
                submission_ref = document["submission_reference"]
                submitted_ids = dispute_submissions.get(submission_ref)
                raw_ids = document["disputed_finding_ids"]
                references = document["disposition_evidence_references"]
                reviewer_session = document["reviewer_session_id"]
                if (
                    not isinstance(document["step_id"], str)
                    or not isinstance(submission_ref, str)
                    or not isinstance(raw_ids, list)
                    or any(not isinstance(value, str) for value in raw_ids)
                    or event.actor != self.policy.runner_id
                    or self._event_step_id(event) != document["step_id"]
                    or document["run_id"] != request.run_id
                    or document["step_id"] not in step_indexes
                    or document["attempt_id"] != event.attempt_id
                    or not isinstance(reviewer_session, str)
                    or not isinstance(references, list)
                    or not references
                    or submitted_ids is None
                    or set(raw_ids) != submitted_ids
                    or len(raw_ids) != len(set(raw_ids))
                    or len(references) != len(raw_ids)
                    or reviewer_session in dispute_reviewer_session_ids
                    or event.attempt_id in review_attempt_ids
                    or event.attempt_id in dispute_attempt_ids
                ):
                    raise RunnerBlockedError(
                        "Dispute review differs from its submission"
                    )
                origin_review_digest = document["origin_review_digest"]
                if not isinstance(origin_review_digest, str):
                    raise RunnerBlockedError("Dispute review origin is malformed")
                origin_envelope = review_envelopes.get(origin_review_digest)
                if (
                    origin_envelope is None
                    or origin_envelope.binding.run_id != request.run_id
                    or origin_envelope.binding.step_id != document["step_id"]
                    or origin_envelope.binding.evaluation_id
                    != document["evaluation_id"]
                    or origin_envelope.binding.candidate_digest
                    != document["candidate_digest"]
                ):
                    raise RunnerBlockedError("Dispute review origin is unavailable")
                evidence_ids: set[str] = set()
                for reference in references:
                    try:
                        assessment = _read_disposition_evidence(
                            self.artifacts, reference
                        )
                    except (
                        ReviewProtocolError,
                        OSError,
                        TypeError,
                        ValueError,
                    ) as error:
                        raise RunnerBlockedError(
                            "Dispute disposition evidence is unavailable"
                        ) from error
                    assessment_binding = assessment.binding
                    origin_event = review_event_by_digest.get(
                        assessment.origin_review_digest
                    )
                    origin = review_envelopes.get(assessment.origin_review_digest)
                    if (
                        origin is None
                        or origin_event is None
                        or origin_event.version >= event.version
                        or assessment.finding_id
                        not in {finding.finding_id for finding in origin.findings}
                        or assessment.finding_id in evidence_ids
                        or assessment.status not in {"dismissed", "open"}
                        or assessment.binding.attempt_id != event.attempt_id
                        or assessment.binding.reviewer_session_id != reviewer_session
                        or assessment.binding.run_id != request.run_id
                        or assessment.binding.step_id != document["step_id"]
                        or assessment.binding.plan_digest != document["plan_digest"]
                        or assessment.finding_id not in submitted_ids
                    ):
                        raise RunnerBlockedError(
                            "Dispute disposition binding is inconsistent"
                        )
                    if assessment.status == "dismissed" and (
                        assessment_binding.candidate_digest
                        != origin.binding.candidate_digest
                        or assessment_binding.evaluation_id
                        != origin.binding.evaluation_id
                        or assessment_binding.coder_session_id
                        != origin.binding.coder_session_id
                    ):
                        raise RunnerBlockedError(
                            "Dismissal differs from the finding origin"
                        )
                    if assessment.status == "open" and (
                        assessment_binding.candidate_digest
                        != document["candidate_digest"]
                        or assessment_binding.evaluation_id != document["evaluation_id"]
                        or assessment_binding.coder_session_id
                        != origin_envelope.binding.coder_session_id
                    ):
                        raise RunnerBlockedError(
                            "Open dispute assessment differs from its review"
                        )
                    evidence_ids.add(assessment.finding_id)
                if evidence_ids != submitted_ids:
                    raise RunnerBlockedError(
                        "Dispute review omitted a submitted finding"
                    )
                dispute_reviewer_session_ids.add(reviewer_session)
                dispute_attempt_ids.add(event.attempt_id)
        for accepted_index, accepted_event in accepted_events:
            binding, accepted_document = self._accepted_event_binding(accepted_event)
            step_index = step_indexes.get(binding.step_id)
            if step_index is None:
                raise RunnerBlockedError("Accepted step is outside the confirmed plan")
            source_handbacks = [
                event
                for event in events[:accepted_index]
                if event.event_type == "coder_handback"
                and self._event_step_id(event) == binding.step_id
            ]
            if not source_handbacks:
                raise RunnerBlockedError("Accepted step has no retained coder session")
            source_session_id, source_scope, source_candidate, _ = (
                self._coder_session_binding(source_handbacks[-1])
            )
            source_coder_attempt_id = source_handbacks[-1].attempt_id
            if source_coder_attempt_id is None:
                raise RunnerBlockedError(
                    "Accepted coder handback has no attempt identifier"
                )
            review_digest = accepted_document.get("review_digest")
            accepted_review_event = (
                review_event_by_digest.get(review_digest)
                if isinstance(review_digest, str)
                else None
            )
            if (
                accepted_review_event is None
                or accepted_review_event.attempt_id is None
            ):
                raise RunnerBlockedError(
                    "Accepted review has no retained attempt identity"
                )
            review_index = accepted_review_event.version - 1
            review_envelope = review_envelopes.get(review_digest)
            if review_envelope is None:
                raise RunnerBlockedError("Accepted review has no retained envelope")

            if step_index == 0:
                lifecycle_start_index = 0
            else:
                previous_step_id = items[step_index - 1].id
                prior_handovers = [
                    index
                    for index, event in enumerate(events[:review_index])
                    if event.event_type == "handover_confirmed"
                    and self._event_step_id(event) == previous_step_id
                ]
                if len(prior_handovers) != 1:
                    raise RunnerBlockedError(
                        "Accepted step has no unique prior handover boundary"
                    )
                lifecycle_start_index = prior_handovers[0] + 1

            evaluation_indexes: list[int] = []
            for index in range(lifecycle_start_index, review_index):
                event = events[index]
                if event.event_type != "evaluation_started":
                    continue
                try:
                    event_binding = _evaluation_binding(self.artifacts, event)
                except DecisionError as error:
                    raise RunnerBlockedError(
                        "Accepted evaluation lifecycle is malformed"
                    ) from error
                if event_binding == binding:
                    evaluation_indexes.append(index)
            if len(evaluation_indexes) != 1:
                raise RunnerBlockedError(
                    "Accepted step has no unique evaluation lifecycle"
                )
            try:
                lifecycle = _validate_accepted_step_coder_lifecycle(
                    self.artifacts,
                    events,
                    start_index=lifecycle_start_index,
                    evaluation_index=evaluation_indexes[0],
                    review_index=review_index,
                    binding=binding,
                    review=review_envelope,
                )
            except FinalReportError as error:
                raise RunnerBlockedError(
                    "Accepted coder lifecycle is invalid"
                ) from error

            attestation_reference = accepted_document.get(
                "cumulative_attestation_digest"
            )
            if not isinstance(attestation_reference, str):
                raise RunnerBlockedError(
                    "Accepted decision has no cumulative-check attestation"
                )
            try:
                cumulative_checks = validate_persisted_cumulative_checks(
                    self.artifacts,
                    binding,
                    confirmed,
                    tuple(item.id for item in items[:step_index]),
                    attestation_reference,
                    (),
                    accepted_evidence_references=tuple(
                        accepted_document.get("evidence_references", ())
                    ),
                    check_event_evidence_references=(
                        lifecycle.check_evidence_references
                    ),
                    audit_attempt_ids=tuple(
                        event.attempt_id
                        for event in events
                        if event.attempt_id is not None
                    ),
                )
            except (
                AcceptanceBlockedError,
                DecisionError,
                OSError,
                RuntimeError,
                TypeError,
                ValueError,
            ) as error:
                raise RunnerBlockedError(
                    "Accepted cumulative check receipts cannot be reproduced"
                ) from error
            for receipt_attempt_id in cumulative_checks["attempt_ids"]:
                if not isinstance(receipt_attempt_id, str):
                    raise RunnerBlockedError(
                        "Cumulative check receipt attempt identity is malformed"
                    )
                register_attempt(
                    receipt_attempt_id,
                    "cumulative-check-receipt",
                )

            handback_event = source_handbacks[-1]
            handback_index = handback_event.version - 1
            latest_handback_action = handback_index
            for index in range(handback_index + 1, review_index):
                event = events[index]
                if (
                    event.event_type == "coder_handback_reused"
                    and event.attempt_id == source_coder_attempt_id
                    and self._event_step_id(event) == binding.step_id
                    and event.evidence == handback_event.evidence
                ):
                    latest_handback_action = index

            self_review_events = [
                event
                for event in events[latest_handback_action + 1 : review_index]
                if event.event_type == "self_review_clear"
                and self._event_step_id(event) == binding.step_id
                and handback_event.evidence
                and handback_event.evidence[0] in event.evidence
            ]
            if self_review_events:
                self_review_event = self_review_events[-1]
                if self_review_event.attempt_id is None:
                    raise RunnerBlockedError(
                        "Accepted self-review has no retained attempt identity"
                    )
                self_review_record_reference = (
                    self_review_event.evidence[-1]
                    if self_review_event.evidence
                    else None
                )
                if self_review_record_reference is not None:
                    checks_events = [
                        event
                        for event in events[self_review_event.version : review_index]
                        if event.event_type == "checks_passed"
                        and self._event_step_id(event) == binding.step_id
                        and self_review_record_reference in event.evidence
                    ]
                    if checks_events:
                        checks_event = checks_events[-1]
                        if checks_event.attempt_id is None:
                            raise RunnerBlockedError(
                                "Accepted checks have no retained attempt identity"
                            )
            prior_step = accepted_session_steps.get(source_session_id)
            if prior_step is not None and prior_step != binding.step_id:
                raise RunnerBlockedError(
                    "An accepted plan reuses a native coder session across steps"
                )
            accepted_session_steps[source_session_id] = binding.step_id
            if (
                source_candidate != binding.candidate_digest
                or source_scope.workspace_identity != binding.workspace_identity_digest
            ):
                raise RunnerBlockedError(
                    "Accepted candidate differs from its retained coder handback"
                )
            if (
                binding.step_id == request.step_id
                and source_scope != request.coder_scope
            ):
                raise RunnerBlockedError(
                    "Final accepted coder scope differs from the replay request"
                )

            next_index = step_index + 1
            if next_index >= len(items):
                if (
                    accepted_index + 1 < len(events)
                    and events[accepted_index + 1].event_type == "handover_confirmed"
                ):
                    raise RunnerBlockedError("A final step must not have a handover")
                continue

            next_step_id = items[next_index].id
            next_acceptance = next(
                (
                    index
                    for index, event in accepted_events
                    if index > accepted_index
                    and self._accepted_event_binding(event)[0].step_id == next_step_id
                ),
                None,
            )
            if next_step_id == request.step_id:
                recipient_scope = request.coder_scope
            elif (
                binding.step_id == request.step_id
                and request.next_step_id == next_step_id
                and request.handover_scope is not None
            ):
                recipient_scope = request.handover_scope
            else:
                next_handbacks_before_acceptance = [
                    event
                    for event in events[accepted_index + 1 : next_acceptance]
                    if event.event_type == "coder_handback"
                    and self._event_step_id(event) == next_step_id
                ]
                if not next_handbacks_before_acceptance:
                    raise RunnerBlockedError(
                        "The next coder handback for a retained handover is missing"
                    )
                recipient_scope = self._coder_session_binding(
                    next_handbacks_before_acceptance[0]
                )[1]
            try:
                handover_index = _handover_event_after_acceptance(
                    self.artifacts,
                    events,
                    accepted_event,
                    binding,
                    runner_id=self.policy.runner_id,
                    coder_attempt_id=source_coder_attempt_id,
                    coder_session_id=source_session_id,
                    coder_scope=source_scope,
                    policy=self.policy,
                    next_step_id=next_step_id,
                    recipient_scope=recipient_scope,
                    allow_pending=(binding.step_id == allow_pending_handover_step),
                )
            except FinalReportError as error:
                raise RunnerBlockedError(
                    "Accepted handover recovery history is invalid"
                ) from error
            if handover_index is None:
                continue
            if next_step_id != request.step_id and next_acceptance is not None:
                next_handbacks = [
                    event
                    for event in events[handover_index + 1 : next_acceptance]
                    if event.event_type == "coder_handback"
                    and self._event_step_id(event) == next_step_id
                ]
                if (
                    not next_handbacks
                    or self._coder_session_binding(next_handbacks[0])[1]
                    != recipient_scope
                ):
                    raise RunnerBlockedError(
                        "The next coder handback differs from its handover"
                    )
            recovered_handover = any(
                event.event_type == "run_resumed" and event.stage == "step_accepted"
                for event in events[accepted_index + 1 : handover_index]
            )
            self._verify_handover_event(
                request,
                confirmed,
                accepted_event,
                binding,
                source_session_id,
                source_scope,
                items[next_index].id,
                recipient_scope,
                events[handover_index],
                require_attempt_record=recovered_handover,
            )
            handled_handover_indexes.add(handover_index)

        for index, event in enumerate(events):
            if (
                event.event_type == "handover_confirmed"
                and index not in handled_handover_indexes
            ):
                raise RunnerBlockedError(
                    "Handover event is not bound to its accepted step"
                )
        accepted_coder_sessions = frozenset(accepted_session_steps)
        if accepted_coder_sessions & (
            reviewer_session_ids
            | dispute_reviewer_session_ids
            | dismissed_finding_session_ids
        ):
            raise RunnerBlockedError("Coder and reviewer sessions are not independent")
        if reviewer_session_ids & dismissed_finding_session_ids:
            raise RunnerBlockedError("A dispute reviewer session was reused")
        if reviewer_session_ids & dispute_reviewer_session_ids:
            raise RunnerBlockedError("A dispute reviewer session was reused")
        if dismissed_finding_session_ids - dispute_reviewer_session_ids:
            raise RunnerBlockedError(
                "A dismissal has no retained independent dispute review"
            )
        return (
            accepted_coder_sessions,
            frozenset(
                reviewer_session_ids
                | dispute_reviewer_session_ids
                | dismissed_finding_session_ids
            ),
        )

    def _verify_handover_event(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan,
        accepted_event: AuditEvent,
        binding: EvaluationBinding,
        source_session_id: str,
        source_scope: SessionScope,
        next_step_id: str,
        recipient_scope: SessionScope,
        handover_event: AuditEvent,
        *,
        require_attempt_record: bool = False,
    ) -> None:
        """Verify packet, receipt, and every accepted-step handover binding."""
        if (
            handover_event.run_id != request.run_id
            or handover_event.event_type != "handover_confirmed"
            or handover_event.actor != self.policy.runner_id
            or handover_event.stage != "step_accepted"
            or self._event_step_id(handover_event) != binding.step_id
            or (
                len(handover_event.evidence) != 5
                if require_attempt_record
                else len(handover_event.evidence) not in {4, 5}
            )
            or handover_event.evidence[2] != binding.candidate_digest
            or handover_event.attempt_id is None
        ):
            raise RunnerBlockedError("Handover event has incomplete evidence")
        self._verify_session_preflight_reference(
            handover_event.evidence[3],
            request_run_id=request.run_id,
            request_step_id=binding.step_id,
            attempt_id=handover_event.attempt_id,
            session_id=source_session_id,
            scope=source_scope,
            allowed_phases={"handover"},
        )
        packet_document = self._read_runner_record(
            handover_event.evidence[0],
            label="Handover packet",
            expected_format="peach-handover-packet-1",
            expected_fields={"format", "packet"},
        )
        receipt_document = self._read_runner_record(
            handover_event.evidence[1],
            label="Handover receipt",
            expected_format="peach-handover-receipt-1",
            expected_fields={"format", "receipt"},
        )
        raw_packet = packet_document.get("packet")
        raw_receipt = receipt_document.get("receipt")
        packet_fields = set(HandoverPacket.__dataclass_fields__)
        receipt_fields = set(HandoverReceipt.__dataclass_fields__)
        if (
            not isinstance(raw_packet, dict)
            or set(raw_packet) != packet_fields
            or not isinstance(raw_receipt, dict)
            or set(raw_receipt) != receipt_fields
        ):
            raise RunnerBlockedError("Handover packet or receipt is malformed")
        packet_data = dict(raw_packet)
        receipt_data = dict(raw_receipt)
        packet_data["source_scope"] = self._decode_session_scope(
            packet_data["source_scope"], "Handover source"
        )
        packet_data["recipient_scope"] = self._decode_session_scope(
            packet_data["recipient_scope"], "Handover recipient"
        )
        receipt_data["recipient_scope"] = self._decode_session_scope(
            receipt_data["recipient_scope"], "Receipt recipient"
        )
        try:
            packet = HandoverPacket(**packet_data)
            receipt = HandoverReceipt(**receipt_data)
            verify_handover_receipt(packet, receipt, recipient_scope)
            self.artifacts.verify(receipt.evidence_reference)
        except (SessionContractError, TypeError, ValueError, OSError) as error:
            raise RunnerBlockedError("Retained handover receipt is invalid") from error
        if (
            packet.candidate_digest != binding.candidate_digest
            or packet.source_session_id != source_session_id
            or packet.source_scope != source_scope
            or packet.recipient_scope != recipient_scope
        ):
            raise RunnerBlockedError("Handover scopes or candidate are stale")
        payload = _json_object(packet.payload_json.encode("utf-8"), "Handover payload")
        expected_payload = {
            "run_id": binding.run_id,
            "source_step_id": binding.step_id,
            "next_step_id": next_step_id,
            "plan_digest": binding.plan_digest,
            "candidate_digest": binding.candidate_digest,
            "decision_digest": accepted_event.evidence[0],
        }
        if not self._plan_digest_in_lineage(confirmed, binding.plan_digest) or any(
            payload.get(name) != value for name, value in expected_payload.items()
        ):
            raise RunnerBlockedError("Handover payload differs from its acceptance")
        if len(handover_event.evidence) == 5:
            attempt_record = self._read_runner_record(
                handover_event.evidence[4],
                label="Handover attempt record",
                expected_format="peach-runner-handover-attempt-1",
                expected_fields={
                    "format",
                    "run_id",
                    "step_id",
                    "attempt_id",
                    "plan_digest",
                    "execution_revision",
                    "workspace_identity_digest",
                    "decision_digest",
                    "candidate_digest",
                    "source_session_id",
                    "source_scope",
                    "recipient_scope",
                    "preflight_reference",
                    "packet_digest",
                    "receipt_digest",
                },
            )
            if (
                attempt_record["run_id"] != request.run_id
                or attempt_record["step_id"] != binding.step_id
                or attempt_record["attempt_id"] != handover_event.attempt_id
                or attempt_record["plan_digest"] != binding.plan_digest
                or attempt_record["execution_revision"] != binding.execution_revision
                or attempt_record["workspace_identity_digest"]
                != binding.workspace_identity_digest
                or attempt_record["decision_digest"] != accepted_event.evidence[0]
                or attempt_record["candidate_digest"] != binding.candidate_digest
                or attempt_record["source_session_id"] != source_session_id
                or attempt_record["source_scope"] != asdict(source_scope)
                or attempt_record["recipient_scope"] != asdict(recipient_scope)
                or attempt_record["preflight_reference"] != handover_event.evidence[3]
                or attempt_record["packet_digest"] != handover_event.evidence[0]
                or attempt_record["receipt_digest"] != handover_event.evidence[1]
            ):
                raise RunnerBlockedError(
                    "Handover attempt record differs from its commit event"
                )

    def _load_retained_handover_attempt(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        decision: StepDecisionResult,
        handback: CoderHandback,
        checkpoint: dict[str, object],
    ) -> _RetainedHandoverAttempt | None:
        """Reopen exact published output when only handover commit needs retry."""
        attempt_id = checkpoint["attempt_id"]
        evidence_references = checkpoint["evidence_references"]
        if not isinstance(attempt_id, str) or not isinstance(evidence_references, list):
            raise RunnerBlockedError("Handover checkpoint bindings are malformed")

        matching_references: list[str] = []
        packet_references: list[str] = []
        receipt_references: list[str] = []
        preflight_references: list[str] = []
        for reference in evidence_references:
            if (
                not isinstance(reference, str)
                or _DIGEST_RE.fullmatch(reference) is None
            ):
                raise RunnerBlockedError("Handover checkpoint evidence is malformed")
            try:
                content = self.artifacts.read(reference)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise RunnerBlockedError(
                    "Handover checkpoint evidence is unavailable"
                ) from error
            try:
                document = json.loads(content)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if (
                isinstance(document, dict)
                and document.get("format") == "peach-runner-handover-attempt-1"
                and document.get("attempt_id") == attempt_id
            ):
                matching_references.append(reference)
            elif (
                isinstance(document, dict)
                and document.get("format") == "peach-handover-packet-1"
            ):
                packet_references.append(reference)
            elif (
                isinstance(document, dict)
                and document.get("format") == "peach-handover-receipt-1"
            ):
                receipt_references.append(reference)
            elif (
                isinstance(document, dict)
                and document.get("format") == "peach-runner-session-preflight-1"
                and document.get("run_id") == request.run_id
                and document.get("step_id") == request.step_id
                and document.get("attempt_id") == attempt_id
                and document.get("phase") == "handover"
            ):
                preflight_references.append(reference)

        if len(matching_references) > 1:
            raise RunnerBlockedError(
                "Handover checkpoint has ambiguous retained attempt records"
            )
        if matching_references:
            attempt_record_reference: str | None = matching_references[0]
            attempt_record = self._read_runner_record(
                attempt_record_reference,
                label="Retained handover attempt",
                expected_format="peach-runner-handover-attempt-1",
                expected_fields={
                    "format",
                    "run_id",
                    "step_id",
                    "attempt_id",
                    "plan_digest",
                    "execution_revision",
                    "workspace_identity_digest",
                    "decision_digest",
                    "candidate_digest",
                    "source_session_id",
                    "source_scope",
                    "recipient_scope",
                    "preflight_reference",
                    "packet_digest",
                    "receipt_digest",
                },
            )
            preflight_reference = attempt_record["preflight_reference"]
            packet_digest = attempt_record["packet_digest"]
            receipt_digest = attempt_record["receipt_digest"]
            if (
                attempt_record["run_id"] != request.run_id
                or attempt_record["step_id"] != request.step_id
                or attempt_record["plan_digest"] != binding.plan_digest
                or attempt_record["execution_revision"] != binding.execution_revision
                or attempt_record["workspace_identity_digest"]
                != binding.workspace_identity_digest
                or attempt_record["decision_digest"] != decision.record_digest
                or attempt_record["candidate_digest"] != binding.candidate_digest
                or attempt_record["source_session_id"]
                != handback.session.native_session_id
                or attempt_record["source_scope"] != asdict(handback.session.scope)
                or attempt_record["recipient_scope"] != asdict(request.handover_scope)
                or not isinstance(preflight_reference, str)
                or not isinstance(packet_digest, str)
                or not isinstance(receipt_digest, str)
                or any(
                    reference not in evidence_references
                    for reference in (
                        attempt_record_reference,
                        preflight_reference,
                        packet_digest,
                        receipt_digest,
                    )
                )
            ):
                raise RunnerBlockedError(
                    "Retained handover attempt differs from accepted decision bindings"
                )
        else:
            # A packet without a matching receiver receipt is not a complete
            # retained handover. Keep the established retry behavior for that
            # case; only a complete packet/receipt pair can prove that the
            # provider returned and let us rebuild a missing attempt envelope.
            if not packet_references or not receipt_references:
                return None
            if (
                len(packet_references) != 1
                or len(receipt_references) != 1
                or len(preflight_references) != 1
            ):
                raise RunnerBlockedError(
                    "Retained handover outputs have no unique attempt bindings"
                )
            # The packet and receipt are durable proof that the provider
            # returned. Reconstruct the missing envelope from those records;
            # never call the provider again just because envelope publication
            # failed after output retention.
            attempt_record_reference = None
            preflight_reference = preflight_references[0]
            packet_digest = packet_references[0]
            receipt_digest = receipt_references[0]

        self._verify_session_preflight_reference(
            preflight_reference,
            request_run_id=request.run_id,
            request_step_id=request.step_id,
            attempt_id=attempt_id,
            session_id=handback.session.native_session_id,
            scope=handback.session.scope,
            allowed_phases={"handover"},
        )
        packet_document = self._read_runner_record(
            packet_digest,
            label="Retained handover packet",
            expected_format="peach-handover-packet-1",
            expected_fields={"format", "packet"},
        )
        receipt_document = self._read_runner_record(
            receipt_digest,
            label="Retained handover receipt",
            expected_format="peach-handover-receipt-1",
            expected_fields={"format", "receipt"},
        )
        raw_packet = packet_document["packet"]
        raw_receipt = receipt_document["receipt"]
        if (
            not isinstance(raw_packet, dict)
            or set(raw_packet) != set(HandoverPacket.__dataclass_fields__)
            or not isinstance(raw_receipt, dict)
            or set(raw_receipt) != set(HandoverReceipt.__dataclass_fields__)
        ):
            raise RunnerBlockedError("Retained handover output is malformed")
        packet_data = dict(raw_packet)
        packet_data["source_scope"] = self._decode_session_scope(
            packet_data["source_scope"], "Retained handover source"
        )
        packet_data["recipient_scope"] = self._decode_session_scope(
            packet_data["recipient_scope"], "Retained handover recipient"
        )
        receipt_data = dict(raw_receipt)
        receipt_data["recipient_scope"] = self._decode_session_scope(
            receipt_data["recipient_scope"], "Retained receipt recipient"
        )
        try:
            packet = HandoverPacket(**packet_data)
            receipt = HandoverReceipt(**receipt_data)
            verify_handover_receipt(packet, receipt, request.handover_scope)
            self.artifacts.verify(receipt.evidence_reference)
        except (
            SessionContractError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise RunnerBlockedError("Retained handover receipt is invalid") from error
        payload = _json_object(packet.payload_json.encode("utf-8"), "Handover payload")
        expected_payload = {
            "run_id": request.run_id,
            "source_step_id": request.step_id,
            "next_step_id": request.next_step_id,
            "plan_digest": request.plan_digest,
            "candidate_digest": binding.candidate_digest,
            "decision_digest": decision.record_digest,
        }
        if (
            packet.source_session_id != handback.session.native_session_id
            or packet.source_scope != handback.session.scope
            or packet.recipient_scope != request.handover_scope
            or packet.candidate_digest != binding.candidate_digest
            or any(
                payload.get(name) != value for name, value in expected_payload.items()
            )
        ):
            raise RunnerBlockedError(
                "Retained handover packet differs from the accepted decision"
            )
        return _RetainedHandoverAttempt(
            attempt_id=attempt_id,
            preflight_reference=preflight_reference,
            packet_digest=packet_digest,
            receipt_digest=receipt_digest,
            attempt_record_reference=attempt_record_reference,
            output=HandoverOutput(packet=packet, receipt=receipt),
        )

    def _resume_accepted_handover(
        self,
        request: StepRunRequest,
        confirmed: ConfirmedPlan,
        recovery: _AuthorizedResume,
    ) -> StepRunResult:
        """Finish one authorized handover without repeating accepted work."""
        if (
            recovery.active_stage != "step_accepted"
            or recovery.action != "retry"
            or recovery.handback is None
        ):
            raise RunnerBlockedError("Accepted handover recovery is incomplete")
        try:
            binding, review, decision = load_accepted_step_result(
                self.artifacts,
                self.state,
                run_id=request.run_id,
                step_id=request.step_id,
                plan_digest=request.plan_digest,
                runner_id=self.policy.runner_id,
            )
        except PlanReconciliationRequired as error:
            raise self._pause_for_plan_drift(
                request,
                error,
                handback=recovery.handback,
                finding_ids=(),
                evidence_references=recovery.evidence_references,
                attempt_id=recovery.attempt_id,
            ) from error
        except DecisionError as error:
            raise RunnerBlockedError(
                "Accepted handover cannot replay its decision"
            ) from error
        if (
            binding.step_id != request.step_id
            or binding.execution_revision != request.execution_revision
            or binding.check_contract_digest != request.check_contract_digest
            or binding.workspace_identity_digest != request.workspace_identity_digest
            or not self._plan_digest_in_lineage(confirmed, binding.plan_digest)
        ):
            raise RunnerBlockedError(
                "Accepted handover differs from the recovery request"
            )

        handback, _handback_event = self._load_final_accepted_handback(
            request,
            binding,
            review,
            self.state.audit_events(request.run_id),
        )
        if (
            handback.attempt_id != recovery.handback.attempt_id
            or handback.candidate_digest != recovery.handback.candidate_digest
            or handback.session != recovery.handback.session
            or binding.candidate_digest != handback.candidate_digest
            or recovery.candidate_digest != binding.candidate_digest
        ):
            raise RunnerBlockedError(
                "Accepted handover recovery differs from its retained handback"
            )
        checkpoint = self._load_recovery_checkpoint(recovery.checkpoint_digest)
        if (
            checkpoint["active_stage"] != "step_accepted"
            or checkpoint["run_id"] != request.run_id
            or checkpoint["step_id"] != request.step_id
            or checkpoint["candidate_digest"] != binding.candidate_digest
        ):
            raise RunnerBlockedError(
                "Accepted handover checkpoint differs from the decision"
            )
        retained_attempt = self._load_retained_handover_attempt(
            request,
            binding,
            decision,
            handback,
            checkpoint,
        )
        handover_digest, receipt_digest = self._handover(
            request,
            handback,
            decision,
            evidence_references=tuple(
                dict.fromkeys(
                    (
                        *recovery.evidence_references,
                        binding.candidate_digest,
                        review.digest,
                        decision.record_digest,
                        *decision.event.evidence,
                    )
                )
            ),
            retained_attempt=retained_attempt,
            attempt_id_override=recovery.handover_attempt_id,
        )
        if handover_digest is None or receipt_digest is None:
            raise RunnerBlockedError(
                "Accepted handover recovery did not retain its receipt"
            )
        return StepRunResult(
            binding=binding,
            review=review,
            decision=decision,
            handover_digest=handover_digest,
            receipt_digest=receipt_digest,
            review_count=0,
            repair_count=0,
            replayed=True,
        )

    def _replay_accepted_final_step(self, request: StepRunRequest) -> StepRunResult:
        """Return an existing final acceptance without launching any role."""
        try:
            binding, review, decision = load_accepted_step_result(
                self.artifacts,
                self.state,
                run_id=request.run_id,
                step_id=request.step_id,
                plan_digest=request.plan_digest,
                runner_id=self.policy.runner_id,
            )
        except PlanReconciliationRequired as error:
            raise self._pause_for_plan_drift(
                request,
                error,
                handback=None,
                finding_ids=(),
                evidence_references=(),
            ) from error
        except DecisionError as error:
            raise RunnerBlockedError(
                "The final accepted step cannot be safely replayed"
            ) from error
        if (
            binding.execution_revision != request.execution_revision
            or binding.check_contract_digest != request.check_contract_digest
            or binding.workspace_identity_digest != request.workspace_identity_digest
            or binding.step_id != request.step_id
        ):
            raise RunnerBlockedError(
                "The retained acceptance differs from the final-step request"
            )
        try:
            self._assert_candidate_digest(binding.candidate_digest)
        except RunnerBlockedError as error:
            raise self._pause(
                request,
                reason=(
                    "The final accepted candidate no longer matches its "
                    "managed workspace"
                ),
                handback=None,
                finding_ids=(),
                evidence_references=(
                    binding.candidate_digest,
                    review.digest,
                    decision.record_digest,
                    *decision.event.evidence,
                ),
                coder_session_id=review.envelope.binding.coder_session_id,
                candidate_digest=binding.candidate_digest,
                failure=error,
                held_stage="blocked",
            ) from error
        return StepRunResult(
            binding=binding,
            review=review,
            decision=decision,
            handover_digest=None,
            receipt_digest=None,
            review_count=0,
            repair_count=0,
            replayed=True,
        )

    def _coder_attempt(
        self,
        request: StepRunRequest,
        mode: Literal["implement", "repair"],
        previous: CoderHandback | None,
        finding_ids: tuple[str, ...],
        repair_context: tuple[str, ...],
        *,
        prior_coder_session_ids: frozenset[str] = frozenset(),
        prior_reviewer_session_ids: frozenset[str] = frozenset(),
        accepted_candidate_digest: str | None = None,
        accepted_candidate_evidence: tuple[str, ...] = (),
        repair_context_reference: str | None = None,
        prior_evidence_references: tuple[str, ...] = (),
        expected_session_id: str | None = None,
        allow_coder_scope_change: bool = False,
    ) -> CoderAttemptResult:
        """Run one fresh or same-session coder turn and persist its start."""
        attempt_id = str(uuid.uuid4())
        self._transition(
            request,
            stage="implementing",
            event_type="coder_attempt_started",
            attempt_id=attempt_id,
            evidence=tuple(
                dict.fromkeys(
                    (
                        *(
                            (previous.evidence_reference,)
                            if previous is not None
                            else ()
                        ),
                        *prior_evidence_references,
                        *(
                            (repair_context_reference,)
                            if repair_context_reference
                            else ()
                        ),
                    )
                )
            ),
        )

        selected_session: SessionEvidence | None = None
        selected_preflight_reference: str | None = None

        def implement_in_fresh_session() -> CoderHandback:
            """Preflight the selected session before any implementation call."""
            nonlocal selected_session, selected_preflight_reference
            selected_session = self.services.prepare_implementation_session(
                request, attempt_id
            )
            selected_preflight_reference = self._persist_session_preflight(
                request,
                selected_session,
                attempt_id=attempt_id,
                phase="implementation",
                expected_session_id=expected_session_id,
                expected_scope=request.coder_scope,
            )
            native_session_id = selected_session.native_session_id
            if (
                native_session_id in prior_coder_session_ids
                or native_session_id in prior_reviewer_session_ids
            ):
                raise ReusedCoderSessionError(
                    native_session_id,
                    selected_session.evidence_reference,
                )
            if accepted_candidate_digest is not None:
                # Session selection is non-launching but still an adapter
                # boundary. Fence its side effects before implementation starts.
                self._assert_candidate_digest(accepted_candidate_digest)
            self._assert_plan_source(request)
            handback = self.services.implement(request, attempt_id, selected_session)
            if handback is None:
                raise ProviderOutputError("coder_handback", output_state="not_returned")
            if not isinstance(handback, CoderHandback):
                raise ProviderOutputError("coder_handback", output_state="malformed")
            try:
                _require_text(handback.attempt_id, "Coder attempt ID")
            except RunnerBlockedError as error:
                raise ProviderOutputError(
                    "coder_handback",
                    output_state="malformed",
                    evidence_reference=handback.evidence_reference,
                ) from error
            if handback.attempt_id != attempt_id:
                raise ProviderOutputError(
                    "coder_handback",
                    output_state="malformed",
                    evidence_reference=handback.evidence_reference,
                )
            if (
                handback.session.native_session_id != native_session_id
                or handback.session.scope != selected_session.scope
                or handback.session.verified != selected_session.verified
                or handback.session.source != selected_session.source
            ):
                raise ProviderOutputError(
                    "coder_handback",
                    output_state="malformed",
                    evidence_reference=handback.evidence_reference,
                )
            return handback

        if previous is None:
            operation = implement_in_fresh_session
        elif allow_coder_scope_change:

            def repair_in_replacement_session() -> CoderHandback:
                """Repair retained work after a verified scope change."""
                nonlocal selected_session, selected_preflight_reference
                selected_session = self.services.prepare_implementation_session(
                    request, attempt_id
                )
                selected_preflight_reference = self._persist_session_preflight(
                    request,
                    selected_session,
                    attempt_id=attempt_id,
                    phase="fix",
                    expected_session_id=None,
                    expected_scope=request.coder_scope,
                )
                if (
                    selected_session.native_session_id in prior_coder_session_ids
                    or selected_session.native_session_id in prior_reviewer_session_ids
                ):
                    raise ReusedCoderSessionError(
                        selected_session.native_session_id,
                        selected_session.evidence_reference,
                    )
                # The previous candidate and repair packet remain the exact
                # input until the new session has passed preflight.
                self._assert_candidate(previous)
                self._assert_plan_source(request)
                return self.services.repair(
                    request,
                    previous,
                    finding_ids,
                    repair_context,
                    selected_session,
                    attempt_id,
                )

            operation = repair_in_replacement_session
        else:

            def repair_in_existing_session() -> CoderHandback:
                """Repair the retained candidate in the same coder session."""
                nonlocal selected_session, selected_preflight_reference
                selected_session = self.services.prepare_coder_continuation(
                    request,
                    previous,
                    "fix",
                    attempt_id,
                )
                selected_preflight_reference = self._persist_session_preflight(
                    request,
                    selected_session,
                    attempt_id=attempt_id,
                    phase="fix",
                    expected_session_id=previous.session.native_session_id,
                    expected_scope=previous.session.scope,
                )
                self._assert_candidate(previous)
                self._assert_plan_source(request)
                return self.services.repair(
                    request,
                    previous,
                    finding_ids,
                    repair_context,
                    selected_session,
                    attempt_id,
                )

            operation = repair_in_existing_session
        handback = self._invoke(
            request,
            "coder",
            attempt_id,
            operation,
            handback=previous,
            finding_ids=finding_ids,
            preflight_reference=lambda: selected_preflight_reference,
            current_coder_session_id=(
                lambda: (
                    selected_session.native_session_id
                    if isinstance(selected_session, SessionEvidence)
                    else None
                )
            ),
            candidate_digest=(accepted_candidate_digest if previous is None else None),
            repair_context=repair_context,
            repair_context_reference=(
                repair_context_reference if previous is not None else None
            ),
            additional_evidence_references=prior_evidence_references,
        )
        if handback is None:
            raise ProviderOutputError("coder_handback", output_state="not_returned")
        if not isinstance(handback, CoderHandback):
            raise ProviderOutputError("coder_handback", output_state="malformed")
        try:
            _require_text(handback.attempt_id, "Coder attempt ID")
        except RunnerBlockedError as error:
            raise ProviderOutputError(
                "coder_handback",
                output_state="malformed",
                evidence_reference=handback.evidence_reference,
            ) from error
        if handback.attempt_id != attempt_id:
            raise ProviderOutputError(
                "coder_handback",
                output_state="malformed",
                evidence_reference=handback.evidence_reference,
            )
        if (
            previous is not None
            and not allow_coder_scope_change
            and (
                handback.session.native_session_id != previous.session.native_session_id
                or handback.session.scope != previous.session.scope
            )
        ):
            raise ProviderOutputError(
                "coder_repair_handback",
                output_state="malformed",
                evidence_reference=handback.evidence_reference,
            )
        if (
            selected_session is None
            or handback.session.native_session_id != selected_session.native_session_id
            or handback.session.scope != selected_session.scope
            or handback.session.verified != selected_session.verified
            or handback.session.source != selected_session.source
            or selected_preflight_reference is None
        ):
            raise ProviderOutputError(
                "coder_session_preflight", output_state="malformed"
            )
        return CoderAttemptResult(handback, selected_preflight_reference)

    def _invoke(
        self,
        request: StepRunRequest,
        role: AttemptRole,
        attempt_id: str,
        operation: Callable[[], _Result],
        *,
        handback: CoderHandback | None,
        finding_ids: tuple[str, ...],
        repair_context: tuple[str, ...] = (),
        repair_context_reference: str | None = None,
        preflight_reference: Callable[[], str | None] | None = None,
        current_coder_session_id: Callable[[], str | None] | None = None,
        current_reviewer_session_id: Callable[[], str | None] | None = None,
        candidate_digest: str | None = None,
        additional_evidence_references: tuple[str, ...] = (),
        candidate_recheck: Callable[[], None] | None = None,
        plan_drift_evidence: Callable[[object], tuple[str, ...]] | None = None,
    ) -> _Result:
        """Run one serialized operation and checkpoint uncertain exits.

        The confirmed plan source is checked inside the attempt boundary before
        the operation and again after the adapter is quiescent. Operations with
        session preflight also recheck immediately after selection and before
        launching their external role.
        """
        no_result = object()
        result: object = no_result
        try:
            with self.attempt_coordinator.claim(
                request.run_id,
                request.step_id,
                role,
                attempt_id,
            ) as lease:
                self._assert_plan_source(request)
                if handback is not None:
                    # Lease acquisition is an adapter boundary too: a
                    # coordinator may observe or mutate the workspace while
                    # establishing ownership. Recheck the input seal before
                    # any role operation, including self-review and tests.
                    if candidate_recheck is None:
                        self._assert_candidate(handback)
                    else:
                        candidate_recheck()
                result = operation()
                lease.verify_quiescent()
                self._assert_plan_source(request)
                if handback is not None and candidate_recheck is not None:
                    candidate_recheck()
                return cast(_Result, result)
        except PlanReconciliationRequired as error:
            selected_preflight_reference = (
                preflight_reference() if preflight_reference is not None else None
            )
            evidence_references = list(additional_evidence_references)
            if handback is not None:
                evidence_references.extend(
                    (handback.evidence_reference, handback.candidate_digest)
                )
            if candidate_digest is not None:
                evidence_references.append(candidate_digest)
            if repair_context_reference is not None:
                evidence_references.append(repair_context_reference)
                evidence_references.extend(
                    self._repair_context_evidence_references(repair_context_reference)
                )
            if isinstance(selected_preflight_reference, str):
                evidence_references.append(selected_preflight_reference)
            output_references = (
                plan_drift_evidence(result)
                if plan_drift_evidence is not None
                else self._verified_attempt_output_evidence(result)
            )
            evidence_references.extend(output_references)
            output_handback = result if isinstance(result, CoderHandback) else handback
            output_candidate_digest = (
                result.candidate_digest
                if isinstance(result, CoderHandback)
                else (
                    candidate_digest
                    if candidate_digest is not None
                    else (handback.candidate_digest if handback is not None else None)
                )
            )
            coder_session_id = (
                output_handback.session.native_session_id
                if output_handback is not None
                else (
                    current_coder_session_id()
                    if current_coder_session_id is not None
                    else None
                )
            )
            reviewer_session_id = (
                current_reviewer_session_id()
                if current_reviewer_session_id is not None
                else None
            )
            raise self._pause_for_plan_drift(
                request,
                error,
                handback=output_handback,
                finding_ids=finding_ids,
                evidence_references=tuple(evidence_references),
                attempt_id=attempt_id,
                coder_session_id=coder_session_id,
                reviewer_session_id=reviewer_session_id,
                candidate_digest=output_candidate_digest,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
            ) from error
        except BaseException as error:
            # A failed provider or child process can leave unknown writes. Keep
            # the durable checkpoint even for interruption signals, then let
            # recovery decide whether the attempt may be retried.
            failure = _failure_metadata(error)
            failure_reference = failure["failure_evidence_reference"]
            failure_references: tuple[str, ...] = ()
            if isinstance(failure_reference, str):
                try:
                    self.artifacts.verify(failure_reference)
                except (OSError, RuntimeError, TypeError, ValueError):
                    failure["failure_evidence_reference"] = None
                else:
                    failure_references = (failure_reference,)
            selected_preflight_reference = (
                preflight_reference() if preflight_reference is not None else None
            )
            if isinstance(selected_preflight_reference, str):
                try:
                    self.artifacts.verify(selected_preflight_reference)
                except (OSError, RuntimeError, TypeError, ValueError):
                    selected_preflight_reference = None
                else:
                    failure_references = tuple(
                        dict.fromkeys(
                            (*failure_references, selected_preflight_reference)
                        )
                    )
            reviewer_session_id = (
                error.native_session_id
                if isinstance(error, ReusedReviewerSessionError)
                else None
            )
            if (
                reviewer_session_id is None
                and role == "reviewer"
                and current_reviewer_session_id is not None
            ):
                selected_reviewer_session_id = current_reviewer_session_id()
                if selected_reviewer_session_id is not None:
                    try:
                        reviewer_session_id = validate_native_session_id(
                            selected_reviewer_session_id
                        )
                    except SessionContractError:
                        # Keep the original provider failure as the cause; an
                        # invalid selected identity cannot be retained as fact.
                        reviewer_session_id = None
            raise self._pause(
                request,
                reason=f"{role} attempt {attempt_id} ended uncertainly",
                handback=handback,
                finding_ids=finding_ids,
                evidence_references=tuple(
                    dict.fromkeys(
                        (
                            *((handback.evidence_reference,) if handback else ()),
                            *((handback.candidate_digest,) if handback else ()),
                            *((candidate_digest,) if candidate_digest else ()),
                            *failure_references,
                            *additional_evidence_references,
                        )
                    )
                ),
                attempt_id=attempt_id,
                held_stage="blocked",
                failure_metadata=failure,
                coder_session_id=(
                    error.coder_session_id
                    if isinstance(error, ReusedCoderSessionError)
                    else (
                        current_coder_session_id()
                        if current_coder_session_id is not None
                        else None
                    )
                ),
                reviewer_session_id=reviewer_session_id,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
                candidate_digest=(
                    handback.candidate_digest
                    if handback is not None
                    else candidate_digest
                ),
            ) from error

    def _attempt_output_evidence(self, result: object) -> tuple[str, ...]:
        """Return durable evidence references already present in an adapter result."""
        references: list[str] = []
        if isinstance(result, CoderHandback):
            references.extend((result.evidence_reference, result.candidate_digest))
        elif isinstance(result, SelfReviewHandback):
            references.append(result.evidence_reference)
        elif isinstance(result, CheckHandback):
            references.extend(result.evidence_references)
        elif isinstance(result, VerifiedReview):
            references.append(result.digest)
        elif isinstance(result, HandoverOutput):
            if isinstance(result.packet, HandoverPacket):
                references.append(
                    self.artifacts.publish(
                        _canonical_json(
                            {
                                "format": "peach-handover-packet-1",
                                "packet": asdict(result.packet),
                            }
                        )
                    )
                )
            if isinstance(result.receipt, HandoverReceipt):
                references.append(result.receipt.evidence_reference)
                references.append(
                    self.artifacts.publish(
                        _canonical_json(
                            {
                                "format": "peach-handover-receipt-1",
                                "receipt": asdict(result.receipt),
                            }
                        )
                    )
                )
        elif isinstance(result, tuple):
            references.extend(
                item.supporting_evidence_reference
                for item in result
                if isinstance(item, FindingDispositionEvidence)
            )
        return tuple(
            dict.fromkeys(
                reference
                for reference in references
                if isinstance(reference, str)
                and _DIGEST_RE.fullmatch(reference) is not None
            )
        )

    def _verified_evidence_references(
        self, references: tuple[str, ...]
    ) -> tuple[str, ...]:
        """Return unique artifact references whose bytes are present and valid.

        Checkpoint transitions verify every evidence digest before changing run
        state. Adapter-provided references and checkpoint fields must be
        checked before they reach that durable boundary, so an unavailable
        reference cannot replace a more useful source-linked checkpoint with
        a generic artifact error.
        """
        verified: list[str] = []
        for reference in references:
            if (
                not isinstance(reference, str)
                or _DIGEST_RE.fullmatch(reference) is None
            ):
                continue
            try:
                self.artifacts.verify(reference)
            except (OSError, RuntimeError, TypeError, ValueError):
                continue
            verified.append(reference)
        return tuple(dict.fromkeys(verified))

    def _verified_checkpoint_candidate_digest(
        self, request: StepRunRequest, candidate_digest: str | None
    ) -> str | None:
        """Return a complete candidate seal bound to this request's workspace.

        Checkpoint evidence can include ordinary artifacts whose bytes are
        available in the artifact store. That availability alone does not
        establish candidate identity. Reopen the seal and check its authorized
        uses and workspace identity before retaining it. Do not require source
        freshness here: a held checkpoint must preserve the last sealed
        candidate when workspace drift is the reason for pausing. Active use
        still rechecks freshness before a role can inspect or modify the tree.
        """
        if (
            not isinstance(candidate_digest, str)
            or _DIGEST_RE.fullmatch(candidate_digest) is None
        ):
            return None
        try:
            seal = inspect_candidate_seal(self.artifacts, candidate_digest)
            workspace_digest = workspace_identity_digest(self.workspace)
            if (
                not {"review", "test"}.issubset(seal.authorized_uses)
                or seal.workspace_identity_digest != workspace_digest
                or workspace_digest != request.workspace_identity_digest
            ):
                return None
        except (
            CandidateError,
            WorkspaceError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ):
            # An invalid candidate must not prevent preservation of other
            # verified checkpoint lineage. The candidate claim is omitted.
            return None
        return candidate_digest

    def _verified_attempt_output_evidence(self, result: object) -> tuple[str, ...]:
        """Return only adapter-output references verified in the artifact store.

        Keep output extraction separate from reference verification so the
        same verifier can protect later checkpoint construction when a
        handback is passed through more than one runner boundary.
        """
        return self._verified_evidence_references(self._attempt_output_evidence(result))

    def _commit_with_plan_drift_guard(
        self,
        request: StepRunRequest,
        operation: Callable[[], _Result],
        *,
        handback: CoderHandback,
        finding_ids: tuple[str, ...],
        evidence_references: tuple[str, ...],
        attempt_id: str,
        coder_session_id: str,
        reviewer_session_id: str | None = None,
        repair_context: tuple[str, ...] = (),
        repair_context_reference: str | None = None,
    ) -> _Result:
        """Translate commit-time plan races into source-linked checkpoints.

        Decision APIs lock and recheck the confirmed plan while committing.
        If that final recheck detects drift it raises ``StaleDecisionError``;
        reconcile the source again here so genuine plan changes retain their
        structured preview and all evidence already available to the runner.
        When that error directly wraps a plan-source race, retry the operation
        once so a proven presentation-only update can be carried forward by
        the decision API. Other stale-decision causes keep the ordinary error
        path, and a repeated race remains blocked after source reconciliation.
        """

        def pause_for_plan_drift(
            drift: PlanReconciliationRequired,
            cause: StaleDecisionError,
        ) -> NoReturn:
            """Retain the current handback and evidence with source drift."""
            raise self._pause_for_plan_drift(
                request,
                drift,
                handback=handback,
                finding_ids=finding_ids,
                evidence_references=tuple(
                    dict.fromkeys(
                        (
                            handback.evidence_reference,
                            handback.candidate_digest,
                            *evidence_references,
                            *(
                                (repair_context_reference,)
                                if repair_context_reference is not None
                                else ()
                            ),
                            *(
                                self._repair_context_evidence_references(
                                    repair_context_reference
                                )
                                if repair_context_reference is not None
                                else ()
                            ),
                        )
                    )
                ),
                attempt_id=attempt_id,
                coder_session_id=coder_session_id,
                reviewer_session_id=reviewer_session_id,
                candidate_digest=handback.candidate_digest,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
            ) from cause

        try:
            return operation()
        except StaleDecisionError as error:
            if isinstance(error.__cause__, PlanSourceChangedError):
                try:
                    return operation()
                except StaleDecisionError as retry_error:
                    try:
                        self._assert_plan_source(request)
                    except PlanReconciliationRequired as drift:
                        pause_for_plan_drift(drift, retry_error)
                    raise
            try:
                self._assert_plan_source(request)
            except PlanReconciliationRequired as drift:
                pause_for_plan_drift(drift, error)
            raise

    @staticmethod
    def _acceptance_evidence_references(
        evidence: AcceptanceEvidence,
    ) -> tuple[str, ...]:
        """Collect durable evidence already supplied for a pending decision."""
        references: list[str] = []
        cumulative = evidence.cumulative_authority
        if cumulative is not None:
            for name in ("attestation_reference", "qualification_reference"):
                reference = getattr(cumulative, name, None)
                if isinstance(reference, str):
                    references.append(reference)
            receipts = getattr(cumulative, "receipts", ())
            if isinstance(receipts, tuple):
                references.extend(
                    receipt.receipt_digest
                    for receipt in receipts
                    if isinstance(getattr(receipt, "receipt_digest", None), str)
                )
        for decision in evidence.criterion_decisions:
            references.extend(decision.evidence_references)
        for approval in evidence.approvals:
            references.extend(
                (approval.authority_reference, *approval.evidence_references)
            )
        if evidence.owner_override is not None:
            references.extend(evidence.owner_override.evidence_references)
        if evidence.rejection is not None:
            references.extend(
                (
                    evidence.rejection.authority_reference,
                    *evidence.rejection.evidence_references,
                )
            )
        references.extend(item.evidence_reference for item in evidence.disputes)
        return tuple(
            dict.fromkeys(
                reference
                for reference in references
                if isinstance(reference, str)
                and _DIGEST_RE.fullmatch(reference) is not None
            )
        )

    def _repair_context_evidence_references(self, reference: str) -> tuple[str, ...]:
        """Reopen every prior evidence link retained by a repair context."""
        document = self._read_repair_context_record(reference)
        values = document.get("evidence_references")
        if (
            not isinstance(values, list)
            or any(
                not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None
                for value in values
            )
            or len(values) != len(set(values))
        ):
            raise RunnerBlockedError("Retained repair evidence references are invalid")
        for value in values:
            try:
                self.artifacts.verify(value)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise RunnerBlockedError(
                    "Retained repair evidence is unavailable"
                ) from error
        return tuple(values)

    def _persist_session_preflight(
        self,
        request: StepRunRequest,
        session: SessionEvidence,
        *,
        attempt_id: str,
        phase: Literal["implementation", "fix", "handover"],
        expected_session_id: str | None,
        expected_scope: SessionScope,
    ) -> str:
        """Validate and retain the exact session selection before a role turn."""
        if not isinstance(session, SessionEvidence):
            raise ProviderOutputError(
                "coder_session_preflight", output_state="malformed"
            )
        requested_id = expected_session_id or session.native_session_id
        try:
            session.require_exact(requested_id, expected_scope)
        except SessionContractError as error:
            raise ProviderOutputError(
                "coder_session_preflight",
                output_state="malformed",
                evidence_reference=session.evidence_reference,
            ) from error
        if session.scope.workspace_identity != request.workspace_identity_digest:
            raise ProviderOutputError(
                "coder_session_preflight",
                output_state="malformed",
                evidence_reference=session.evidence_reference,
            )
        try:
            self.artifacts.verify(session.evidence_reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise ProviderOutputError(
                "coder_session_preflight", output_state="malformed"
            ) from error
        return self.artifacts.publish(
            _canonical_json(
                {
                    "format": "peach-runner-session-preflight-1",
                    "run_id": request.run_id,
                    "step_id": request.step_id,
                    "attempt_id": attempt_id,
                    "phase": phase,
                    "native_session_id": session.native_session_id,
                    "scope": asdict(session.scope),
                    "verified": session.verified,
                    "source": session.source,
                    "evidence_reference": session.evidence_reference,
                }
            )
        )

    def _verify_session_preflight_reference(
        self,
        reference: str,
        *,
        request_run_id: str,
        request_step_id: str,
        attempt_id: str,
        session_id: str,
        scope: SessionScope,
        allowed_phases: set[str],
    ) -> dict[str, object]:
        """Reload and cross-check one persisted prelaunch session observation."""
        document = self._read_runner_record(
            reference,
            label="Session preflight",
            expected_format="peach-runner-session-preflight-1",
            expected_fields={
                "format",
                "run_id",
                "step_id",
                "attempt_id",
                "phase",
                "native_session_id",
                "scope",
                "verified",
                "source",
                "evidence_reference",
            },
        )
        preflight_scope = self._decode_session_scope(
            document["scope"], "Session preflight"
        )
        source_reference = document["evidence_reference"]
        if (
            document["run_id"] != request_run_id
            or document["step_id"] != request_step_id
            or document["attempt_id"] != attempt_id
            or document["phase"] not in allowed_phases
            or document["native_session_id"] != session_id
            or preflight_scope != scope
            or document["verified"] is not True
            or document["source"] not in {"fixture", "runtime"}
            or not isinstance(source_reference, str)
        ):
            raise RunnerBlockedError("Session preflight differs from its role turn")
        try:
            self.artifacts.verify(source_reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise RunnerBlockedError(
                "Session preflight source evidence is unavailable"
            ) from error
        return document

    def _verify_handback(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        session_preflight_reference: str,
    ) -> str:
        """Verify and retain the candidate, session, preflight, and handback."""
        if handback is None:
            raise ProviderOutputError("coder_handback", output_state="not_returned")
        if not isinstance(handback, CoderHandback):
            raise ProviderOutputError("coder_handback", output_state="malformed")
        if handback.session.scope != request.coder_scope:
            raise ProviderOutputError("coder_handback", output_state="malformed")
        if not handback.session.verified:
            raise ProviderOutputError("coder_handback", output_state="malformed")
        self.artifacts.verify(handback.evidence_reference)
        self._assert_candidate(handback)
        preflight = self._verify_session_preflight_reference(
            session_preflight_reference,
            request_run_id=request.run_id,
            request_step_id=request.step_id,
            attempt_id=handback.attempt_id,
            session_id=handback.session.native_session_id,
            scope=handback.session.scope,
            allowed_phases={"implementation", "fix"},
        )
        return self.artifacts.publish(
            _canonical_json(
                {
                    "format": "peach-coder-session-binding-2",
                    "run_id": request.run_id,
                    "step_id": request.step_id,
                    "attempt_id": handback.attempt_id,
                    "candidate_digest": handback.candidate_digest,
                    "handback_evidence_reference": handback.evidence_reference,
                    "session_preflight_reference": session_preflight_reference,
                    "session_preflight_phase": preflight["phase"],
                    "native_session_id": handback.session.native_session_id,
                    "scope": asdict(handback.session.scope),
                }
            )
        )

    def _assert_plan_source(self, request: StepRunRequest) -> ConfirmedPlan:
        """Reconcile the authoritative plan source and preserve its revision."""
        confirmed = load_confirmed_plan(self.artifacts, request.plan_digest)
        if confirmed.execution_revision != request.execution_revision:
            raise RunnerBlockedError("Requested plan execution revision is stale")
        return confirmed

    def _assert_candidate_digest(self, candidate_digest: str) -> None:
        """Reopen a candidate seal and verify its current managed-workspace binding."""
        try:
            seal = load_candidate_seal(self.artifacts, candidate_digest)
            if not {"review", "test"}.issubset(seal.authorized_uses):
                raise RunnerBlockedError(
                    "Candidate is not authorized for review and test"
                )
            if seal.workspace_identity_digest != workspace_identity_digest(
                self.workspace
            ):
                raise RunnerBlockedError("Candidate belongs to another workspace")
            verify_candidate(self.artifacts, candidate_digest, self.workspace)
        except (CandidateError, WorkspaceError, OSError, TypeError) as error:
            raise RunnerBlockedError("Current candidate verification failed") from error

    def _assert_candidate(self, handback: CoderHandback) -> None:
        """Reopen the handback seal and verify its managed-workspace binding."""
        self._assert_candidate_digest(handback.candidate_digest)

    def _assert_accepted_prefix_candidate(
        self, request: StepRunRequest
    ) -> tuple[str | None, tuple[str, ...]]:
        """Verify the accepted prefix and retain its seal and transition evidence."""
        events = self.state.audit_events(request.run_id)
        accepted_indexes = [
            index
            for index, event in enumerate(events)
            if event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
        ]
        if not accepted_indexes:
            return None, ()

        accepted_index = accepted_indexes[-1]
        accepted_event = events[accepted_index]
        binding, _ = self._accepted_event_binding(accepted_event)
        evidence_references = list(accepted_event.evidence)
        handover_event = next(
            (
                event
                for event in events[accepted_index + 1 :]
                if event.event_type == "handover_confirmed"
                and self._event_step_id(event) == binding.step_id
            ),
            None,
        )
        if handover_event is not None:
            evidence_references.extend(handover_event.evidence)
        evidence_references.append(binding.candidate_digest)
        try:
            self._assert_candidate_digest(binding.candidate_digest)
        except RunnerBlockedError as error:
            raise self._pause(
                request,
                reason=(
                    "The latest accepted candidate no longer matches its "
                    "managed workspace before next-step dispatch"
                ),
                handback=None,
                finding_ids=(),
                evidence_references=tuple(dict.fromkeys(evidence_references)),
                candidate_digest=binding.candidate_digest,
                failure=error,
                held_stage="blocked",
            ) from error
        return binding.candidate_digest, tuple(dict.fromkeys(evidence_references))

    def _verify_self_review(
        self,
        handback: CoderHandback,
        review: SelfReviewHandback,
        attempt_id: str,
    ) -> None:
        """Require self-review to match the latest same-session candidate."""
        if review is None:
            raise ProviderOutputError("self_review", output_state="not_returned")
        if not isinstance(review, SelfReviewHandback):
            raise ProviderOutputError("self_review", output_state="malformed")
        if (
            review.coder_attempt_id != handback.attempt_id
            or review.attempt_id != attempt_id
            or review.coder_session_id != handback.session.native_session_id
            or review.candidate_digest != handback.candidate_digest
        ):
            raise ProviderOutputError("self_review", output_state="malformed")

    def _verify_evaluation_binding(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
    ) -> None:
        """Bind the prepared evaluation to the confirmed step and candidate."""
        current_workspace_digest = workspace_identity_digest(self.workspace)
        if not isinstance(binding, EvaluationBinding) or (
            binding.run_id != request.run_id
            or binding.step_id != request.step_id
            or binding.plan_digest != request.plan_digest
            or binding.execution_revision != request.execution_revision
            or binding.check_contract_digest != request.check_contract_digest
            or binding.candidate_digest != handback.candidate_digest
            or binding.policy_digest != self.policy.digest
            or binding.workspace_identity_digest != request.workspace_identity_digest
            or binding.workspace_identity_digest != current_workspace_digest
        ):
            raise RunnerBlockedError(
                "Evaluation binding differs from the step candidate"
            )

    @staticmethod
    def _verify_checks(binding: EvaluationBinding, checks: CheckHandback) -> None:
        """Require cumulative checks to match the prepared evaluation exactly."""
        if checks is None:
            raise ProviderOutputError("check_handback", output_state="not_returned")
        if not isinstance(checks, CheckHandback):
            raise ProviderOutputError("check_handback", output_state="malformed")
        if (
            checks.evaluation_id != binding.evaluation_id
            or checks.candidate_digest != binding.candidate_digest
        ):
            raise ProviderOutputError("check_handback", output_state="malformed")

    def _verify_review(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        review: VerifiedReview,
        selected_session: SessionEvidence,
        excluded_session_ids: frozenset[str],
        previous_reviews: list[VerifiedReview],
        attempt_id: str,
    ) -> None:
        """Require a fresh reviewer session and an exact review binding."""
        if review is None:
            raise ProviderOutputError("review", output_state="not_returned")
        if type(review) is not VerifiedReview:
            raise ProviderOutputError("review", output_state="malformed")
        if not isinstance(selected_session, SessionEvidence):
            raise ProviderOutputError(
                "reviewer_session_preflight", output_state="malformed"
            )
        envelope = review.envelope
        review_binding = envelope.binding
        if (
            review_binding.run_id != request.run_id
            or review_binding.step_id != request.step_id
            or review_binding.plan_digest != request.plan_digest
            or review_binding.candidate_digest != handback.candidate_digest
            or review_binding.evaluation_id != binding.evaluation_id
            or review_binding.attempt_id != attempt_id
            or review_binding.coder_session_id != handback.session.native_session_id
            or envelope.reviewer_profile_id != self.policy.reviewer_profile_id
            or envelope.reviewer_profile_version != self.policy.reviewer_profile_version
            or review_binding.reviewer_session_id != selected_session.native_session_id
            or selected_session.scope.workspace_identity
            != request.workspace_identity_digest
            or selected_session.scope.profile_id != self.policy.reviewer_profile_id
            or selected_session.scope.profile_version
            != self.policy.reviewer_profile_version
            or review_binding.reviewer_session_id == handback.session.native_session_id
            or review_binding.reviewer_session_id in excluded_session_ids
        ):
            raise ProviderOutputError("review", output_state="malformed")
        if any(
            old.envelope.binding.reviewer_session_id
            == review_binding.reviewer_session_id
            or old.envelope.binding.attempt_id == review_binding.attempt_id
            for old in previous_reviews
        ):
            raise ProviderOutputError("review", output_state="malformed")
        if envelope.prior_review_digests != tuple(
            item.digest for item in previous_reviews
        ):
            raise ProviderOutputError("review", output_state="malformed")

    def _prepare_reviewer_session(
        self,
        request: StepRunRequest,
        attempt_id: str,
        excluded_session_ids: frozenset[str],
    ) -> SessionEvidence:
        """Preflight a fresh reviewer identity before launching its role turn."""
        selected = self.services.prepare_reviewer_session(
            request,
            attempt_id,
            excluded_session_ids,
        )
        if not isinstance(selected, SessionEvidence):
            raise ProviderOutputError(
                "reviewer_session_preflight", output_state="malformed"
            )
        try:
            selected.require_exact(selected.native_session_id, selected.scope)
        except SessionContractError as error:
            raise ProviderOutputError(
                "reviewer_session_preflight",
                output_state="malformed",
                evidence_reference=selected.evidence_reference,
            ) from error
        if (
            selected.scope.workspace_identity != request.workspace_identity_digest
            or selected.scope.profile_id != self.policy.reviewer_profile_id
            or selected.scope.profile_version != self.policy.reviewer_profile_version
        ):
            raise ProviderOutputError(
                "reviewer_session_preflight",
                output_state="malformed",
                evidence_reference=selected.evidence_reference,
            )
        try:
            self.artifacts.verify(selected.evidence_reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise ProviderOutputError(
                "reviewer_session_preflight", output_state="malformed"
            ) from error
        if selected.native_session_id in excluded_session_ids:
            raise ReusedReviewerSessionError(
                selected.native_session_id,
                selected.evidence_reference,
            )
        return selected

    @staticmethod
    def _reviewer_session_exclusions(
        prior_session_ids: frozenset[str],
        previous_reviews: list[VerifiedReview],
        prior_dispositions: tuple[FindingDisposition, ...],
    ) -> frozenset[str]:
        """Collect every normal or dispute reviewer session already in use."""
        used = set(prior_session_ids)
        used.update(
            review.envelope.binding.reviewer_session_id for review in previous_reviews
        )
        used.update(
            disposition.reviewer_session_id
            for disposition in prior_dispositions
            if disposition.status == "dismissed"
        )
        return frozenset(used)

    def _verify_acceptance_evidence(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        checks: CheckHandback,
        review: VerifiedReview,
        evidence: AcceptanceEvidence,
        previous_reviews: list[VerifiedReview],
    ) -> None:
        """Require each response to match the exact coder and review evidence."""
        if evidence is None:
            raise ProviderOutputError(
                "acceptance_evidence", output_state="not_returned"
            )
        if not isinstance(evidence, AcceptanceEvidence):
            raise ProviderOutputError("acceptance_evidence", output_state="malformed")
        if evidence.action == "accept_pass" and (
            review.envelope.verdict != "PASS" or review.envelope.findings
        ):
            raise RunnerBlockedError("Ordinary acceptance requires a clean review")
        if evidence.action == "accept_by_owner" and (
            evidence.owner_override is None
            or evidence.actor != evidence.owner_override.actor
        ):
            raise RunnerBlockedError("Owner override actor differs from the response")
        if evidence.action == "dispute":
            if review.envelope.verdict != "FAIL" or evidence.actor != (
                handback.session.native_session_id
            ):
                raise RunnerBlockedError(
                    "Only the current coder may dispute a verified FAIL review"
                )
            active_findings = {
                finding.finding_id for finding in review.envelope.findings
            }
            origins: dict[str, VerifiedReview] = {}
            for prior in (*previous_reviews, review):
                for finding in prior.envelope.findings:
                    origins.setdefault(finding.finding_id, prior)
            for dispute in evidence.disputes:
                origin = origins.get(dispute.finding_id)
                if (
                    dispute.finding_id not in active_findings
                    or origin is None
                    or dispute.origin_review_digest != origin.digest
                ):
                    raise RunnerBlockedError(
                        "Coder dispute differs from its active originating finding"
                    )
                try:
                    self.artifacts.verify(dispute.evidence_reference)
                except (OSError, RuntimeError, TypeError, ValueError) as error:
                    raise RunnerBlockedError(
                        "Coder dispute supporting evidence is unavailable"
                    ) from error
        if checks.evaluation_id != binding.evaluation_id:
            raise RunnerBlockedError("Acceptance checks are stale")

    def _persist_coder_dispute_submission(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        review: VerifiedReview,
        response: AcceptanceEvidence,
    ) -> str:
        """Retain the coder's exact dispute response before reviewer dispatch."""
        if response.action != "dispute":
            raise RunnerBlockedError("A coder dispute response is required")
        for dispute in response.disputes:
            self.artifacts.verify(dispute.evidence_reference)
        return self.artifacts.publish(
            _canonical_json(
                {
                    "format": "peach-coder-dispute-submission-1",
                    "run_id": request.run_id,
                    "step_id": request.step_id,
                    "evaluation_id": binding.evaluation_id,
                    "candidate_digest": handback.candidate_digest,
                    "coder_attempt_id": handback.attempt_id,
                    "coder_session_id": handback.session.native_session_id,
                    "review_digest": review.digest,
                    "disputes": tuple(asdict(item) for item in response.disputes),
                }
            )
        )

    def _run_dispute_cycle(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        origin_review: VerifiedReview,
        disputes: tuple[CoderFindingDispute, ...],
        previous_reviews: tuple[VerifiedReview, ...],
        prior_dispositions: tuple[FindingDisposition, ...],
        earlier_dispute_assessments: tuple[FindingDispositionEvidence, ...],
        prior_coder_session_ids: frozenset[str],
        prior_reviewer_session_ids: frozenset[str],
        repair_context: tuple[str, ...],
        repair_context_reference: str | None,
        submission_reference: str,
        retained_evidence: tuple[str, ...],
    ) -> tuple[
        VerifiedReview,
        tuple[FindingDisposition, ...],
        tuple[FindingDispositionEvidence, ...],
        tuple[str, ...],
    ]:
        """Run one fresh dispute review and one fresh normal follow-up review."""
        dispute_attempt = str(uuid.uuid4())
        used_reviewer_sessions = (
            self._reviewer_session_exclusions(
                prior_reviewer_session_ids,
                list(previous_reviews),
                prior_dispositions,
            )
            | prior_coder_session_ids
            | frozenset(
                assessment.binding.reviewer_session_id
                for assessment in earlier_dispute_assessments
            )
            | frozenset({handback.session.native_session_id})
        )
        selected_dispute_session: SessionEvidence | None = None

        def run_dispute_review() -> tuple[FindingDispositionEvidence, ...]:
            """Preflight an independent session before assessing the dispute."""
            nonlocal selected_dispute_session
            selected_dispute_session = self._prepare_reviewer_session(
                request,
                dispute_attempt,
                used_reviewer_sessions,
            )
            self._assert_candidate(handback)
            self._assert_plan_source(request)
            return self.services.dispute_review(
                request,
                handback,
                binding,
                origin_review,
                disputes,
                selected_dispute_session,
                dispute_attempt,
            )

        raw_assessments = self._invoke(
            request,
            "reviewer",
            dispute_attempt,
            run_dispute_review,
            handback=handback,
            finding_ids=tuple(item.finding_id for item in disputes),
            repair_context=repair_context,
            repair_context_reference=repair_context_reference,
            preflight_reference=lambda: (
                selected_dispute_session.evidence_reference
                if selected_dispute_session is not None
                else None
            ),
            current_coder_session_id=lambda: handback.session.native_session_id,
            current_reviewer_session_id=lambda: (
                selected_dispute_session.native_session_id
                if selected_dispute_session is not None
                else None
            ),
            additional_evidence_references=(
                *retained_evidence,
                submission_reference,
                *(item.evidence_reference for item in disputes),
            ),
        )
        try:
            self._assert_candidate(handback)
        except RunnerBlockedError as error:
            raise self._pause(
                request,
                reason=(
                    "Candidate changed during independent dispute review; "
                    "reconcile before publishing dispositions or starting "
                    "the follow-up review"
                ),
                handback=handback,
                finding_ids=tuple(item.finding_id for item in disputes),
                evidence_references=tuple(
                    dict.fromkeys(
                        (
                            *retained_evidence,
                            origin_review.digest,
                            submission_reference,
                            *(item.evidence_reference for item in disputes),
                            handback.candidate_digest,
                            handback.evidence_reference,
                            selected_dispute_session.evidence_reference,
                        )
                    )
                ),
                attempt_id=dispute_attempt,
                reviewer_session_id=selected_dispute_session.native_session_id,
                repair_context=repair_context,
                repair_context_reference=repair_context_reference,
                failure=error,
                held_stage="blocked",
            ) from error
        if (
            selected_dispute_session is None
            or not isinstance(raw_assessments, tuple)
            or len(raw_assessments) != len(disputes)
        ):
            raise ProviderOutputError("dispute_review", output_state="malformed")

        origin_by_id: dict[str, VerifiedReview] = {}
        for prior in previous_reviews:
            for finding in prior.envelope.findings:
                origin_by_id.setdefault(finding.finding_id, prior)
        for finding in origin_review.envelope.findings:
            origin_by_id.setdefault(finding.finding_id, origin_review)

        published: list[tuple[FindingDispositionEvidence, str]] = []
        expected_ids = {item.finding_id for item in disputes}
        actual_ids: set[str] = set()
        for assessment in raw_assessments:
            if not isinstance(assessment, FindingDispositionEvidence):
                raise ProviderOutputError("dispute_review", output_state="malformed")
            origin = origin_by_id.get(assessment.finding_id)
            expected_origin_digest = origin.digest if origin is not None else None
            assessment_binding = assessment.binding
            origin_binding = origin.envelope.binding if origin is not None else None
            common_valid = (
                assessment.finding_id in expected_ids
                and assessment.finding_id not in actual_ids
                and assessment.status in {"dismissed", "open"}
                and assessment.origin_review_digest == expected_origin_digest
                and assessment_binding.run_id == request.run_id
                and assessment_binding.step_id == request.step_id
                and assessment_binding.plan_digest == binding.plan_digest
                and assessment_binding.attempt_id == dispute_attempt
                and assessment_binding.reviewer_session_id
                == selected_dispute_session.native_session_id
            )
            status_binding_valid = False
            if origin_binding is not None and assessment.status == "dismissed":
                status_binding_valid = (
                    assessment_binding.candidate_digest
                    == origin_binding.candidate_digest
                    and assessment_binding.evaluation_id == origin_binding.evaluation_id
                    and assessment_binding.coder_session_id
                    == origin_binding.coder_session_id
                )
            elif assessment.status == "open":
                status_binding_valid = (
                    assessment_binding.candidate_digest == handback.candidate_digest
                    and assessment_binding.evaluation_id == binding.evaluation_id
                    and assessment_binding.coder_session_id
                    == handback.session.native_session_id
                )
            if not common_valid or not status_binding_valid:
                raise ProviderOutputError("dispute_review", output_state="malformed")
            try:
                reference = publish_finding_disposition_evidence(
                    self.artifacts, assessment
                )
            except (ReviewProtocolError, OSError, TypeError, ValueError) as error:
                raise ProviderOutputError(
                    "dispute_review", output_state="malformed"
                ) from error
            actual_ids.add(assessment.finding_id)
            published.append((assessment, reference))
        if actual_ids != expected_ids:
            raise ProviderOutputError("dispute_review", output_state="malformed")

        assessment_references = tuple(reference for _, reference in published)
        assessment_record = self.artifacts.publish(
            _canonical_json(
                {
                    "format": "peach-dispute-review-result-1",
                    "run_id": request.run_id,
                    "step_id": request.step_id,
                    "evaluation_id": binding.evaluation_id,
                    "candidate_digest": handback.candidate_digest,
                    "plan_digest": binding.plan_digest,
                    "origin_review_digest": origin_review.digest,
                    "attempt_id": dispute_attempt,
                    "reviewer_session_id": selected_dispute_session.native_session_id,
                    "submission_reference": submission_reference,
                    "disputed_finding_ids": tuple(item.finding_id for item in disputes),
                    "disposition_evidence_references": assessment_references,
                }
            )
        )
        self._assert_plan_source(request)
        self._transition(
            request,
            stage="reviewed",
            event_type="dispute_review_recorded",
            attempt_id=dispute_attempt,
            evidence=(assessment_record,),
        )

        disposition_by_id = {item.finding_id: item for item in prior_dispositions}
        new_assessments = tuple(item for item, _ in published)
        for assessment, reference in published:
            if assessment.status == "dismissed":
                disposition_by_id[assessment.finding_id] = FindingDisposition(
                    finding_id=assessment.finding_id,
                    status="dismissed",
                    evidence_reference=reference,
                    rationale=assessment.rationale,
                    reviewer_session_id=assessment.binding.reviewer_session_id,
                )
        ordered_finding_ids = tuple(
            dict.fromkeys(
                finding.finding_id
                for prior in previous_reviews
                for finding in prior.envelope.findings
            )
        )
        updated_dispositions = tuple(
            disposition_by_id[finding_id]
            for finding_id in ordered_finding_ids
            if finding_id in disposition_by_id
        )

        review_attempt = str(uuid.uuid4())
        excluded_followup_sessions = (
            self._reviewer_session_exclusions(
                prior_reviewer_session_ids,
                list(previous_reviews),
                updated_dispositions,
            )
            | prior_coder_session_ids
            | frozenset(
                item.binding.reviewer_session_id
                for item in (*earlier_dispute_assessments, *new_assessments)
            )
            | frozenset({handback.session.native_session_id})
        )
        selected_followup_session: SessionEvidence | None = None

        def run_followup_review() -> VerifiedReview:
            """Preflight a different reviewer before the required clean check."""
            nonlocal selected_followup_session
            selected_followup_session = self._prepare_reviewer_session(
                request,
                review_attempt,
                excluded_followup_sessions,
            )
            self._assert_candidate(handback)
            self._assert_plan_source(request)
            return self.services.review(
                request,
                handback,
                binding,
                selected_followup_session,
                previous_reviews,
                updated_dispositions,
                (*earlier_dispute_assessments, *new_assessments),
                review_attempt,
            )

        followup_review = self._invoke(
            request,
            "reviewer",
            review_attempt,
            run_followup_review,
            handback=handback,
            finding_ids=tuple(
                finding.finding_id for finding in origin_review.envelope.findings
            ),
            repair_context=repair_context,
            repair_context_reference=repair_context_reference,
            preflight_reference=lambda: (
                selected_followup_session.evidence_reference
                if selected_followup_session is not None
                else None
            ),
            current_coder_session_id=lambda: handback.session.native_session_id,
            current_reviewer_session_id=lambda: (
                selected_followup_session.native_session_id
                if selected_followup_session is not None
                else None
            ),
            additional_evidence_references=(
                *retained_evidence,
                assessment_record,
                *assessment_references,
            ),
        )
        self._verify_review(
            request,
            handback,
            binding,
            followup_review,
            selected_followup_session,
            excluded_followup_sessions,
            list(previous_reviews),
            review_attempt,
        )
        review_authority = self.services.review_authority(
            request,
            binding,
            followup_review,
        )
        self._assert_plan_source(request)
        if review_authority is None:
            raise RunnerBlockedError(
                "A qualified reviewer provenance authority is required"
            )
        review_event = self._commit_with_plan_drift_guard(
            request,
            lambda: record_review(
                self.artifacts,
                self.state,
                self.workspace,
                binding,
                self.policy,
                followup_review,
                runtime_authority=review_authority,
                expected_version=self._version(request),
                command_id=self._command_id(request, "review_recorded"),
            ),
            handback=handback,
            finding_ids=tuple(
                finding.finding_id for finding in origin_review.envelope.findings
            ),
            evidence_references=(
                *retained_evidence,
                assessment_record,
                *assessment_references,
                followup_review.digest,
                *(
                    (selected_followup_session.evidence_reference,)
                    if selected_followup_session is not None
                    else ()
                ),
            ),
            attempt_id=followup_review.envelope.binding.attempt_id,
            coder_session_id=handback.session.native_session_id,
            reviewer_session_id=followup_review.envelope.binding.reviewer_session_id,
            repair_context=repair_context,
            repair_context_reference=repair_context_reference,
        )
        return (
            followup_review,
            updated_dispositions,
            new_assessments,
            (
                *retained_evidence,
                assessment_record,
                *assessment_references,
                followup_review.digest,
                *review_event.evidence,
            ),
        )

    def _handover(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        decision: StepDecisionResult,
        *,
        evidence_references: tuple[str, ...],
        retained_attempt: _RetainedHandoverAttempt | None = None,
        attempt_id_override: str | None = None,
    ) -> tuple[str | None, str | None]:
        """Verify and durably retain the exact next-step handover receipt."""
        confirmed = load_confirmed_plan(self.artifacts, request.plan_digest)
        items = confirmed.mapping.dispatchable_items
        next_index = len(decision.accepted_steps)
        expected_next_step = items[next_index].id if next_index < len(items) else None
        if request.next_step_id != expected_next_step:
            raise RunnerBlockedError(
                "Requested handover does not match the next confirmed plan step"
            )
        if expected_next_step is None:
            return None, None
        if request.handover_scope is None:
            raise RunnerBlockedError("The next-step handover scope is missing")
        attempt_id = (
            retained_attempt.attempt_id
            if retained_attempt is not None
            else attempt_id_override or str(uuid.uuid4())
        )
        selected_session: SessionEvidence | None = (
            handback.session if retained_attempt is not None else None
        )
        preflight_reference: str | None = (
            retained_attempt.preflight_reference
            if retained_attempt is not None
            else None
        )
        output: object = (
            retained_attempt.output if retained_attempt is not None else None
        )
        packet_digest: str | None = (
            retained_attempt.packet_digest if retained_attempt is not None else None
        )
        receipt_digest: str | None = (
            retained_attempt.receipt_digest if retained_attempt is not None else None
        )
        attempt_record_reference: str | None = (
            retained_attempt.attempt_record_reference
            if retained_attempt is not None
            else None
        )
        packet_publication_attempted = packet_digest is not None
        receipt_publication_attempted = receipt_digest is not None
        attempt_record_publication_attempted = attempt_record_reference is not None
        packet_publication_retry_attempted = False
        receipt_publication_retry_attempted = False
        attempt_record_publication_retry_attempted = False
        output_validated = False

        def publish_packet_output(*, best_effort: bool = False) -> str | None:
            """Publish the packet with one bounded checkpoint retry."""
            nonlocal packet_digest, packet_publication_attempted
            nonlocal packet_publication_retry_attempted
            if packet_digest is not None:
                return packet_digest
            if not isinstance(output, HandoverOutput) or not isinstance(
                output.packet, HandoverPacket
            ):
                return None
            if packet_publication_attempted:
                if not best_effort or packet_publication_retry_attempted:
                    return None
                packet_publication_retry_attempted = True
            else:
                packet_publication_attempted = True
            try:
                packet_digest = self.artifacts.publish(
                    _canonical_json(
                        {
                            "format": "peach-handover-packet-1",
                            "packet": asdict(output.packet),
                        }
                    )
                )
            except (OSError, RuntimeError, TypeError, ValueError):
                if not best_effort:
                    raise
                return None
            return packet_digest

        def publish_receipt_output(*, best_effort: bool = False) -> str | None:
            """Publish the receipt with one bounded checkpoint retry."""
            nonlocal receipt_digest, receipt_publication_attempted
            nonlocal receipt_publication_retry_attempted
            if receipt_digest is not None:
                return receipt_digest
            if not isinstance(output, HandoverOutput) or not isinstance(
                output.receipt, HandoverReceipt
            ):
                return None
            if receipt_publication_attempted:
                if not best_effort or receipt_publication_retry_attempted:
                    return None
                receipt_publication_retry_attempted = True
            else:
                receipt_publication_attempted = True
            try:
                receipt_digest = self.artifacts.publish(
                    _canonical_json(
                        {
                            "format": "peach-handover-receipt-1",
                            "receipt": asdict(output.receipt),
                        }
                    )
                )
            except (OSError, RuntimeError, TypeError, ValueError):
                if not best_effort:
                    raise
                return None
            return receipt_digest

        def persist_attempt_record(*, best_effort: bool = False) -> str | None:
            """Bind published outputs to this accepted handover attempt."""
            nonlocal attempt_record_reference, attempt_record_publication_attempted
            nonlocal attempt_record_publication_retry_attempted
            if attempt_record_reference is not None:
                return attempt_record_reference
            if attempt_record_publication_attempted:
                if not best_effort or attempt_record_publication_retry_attempted:
                    return None
                attempt_record_publication_retry_attempted = True
            else:
                attempt_record_publication_attempted = True
            if (
                selected_session is None
                or preflight_reference is None
                or packet_digest is None
                or receipt_digest is None
            ):
                raise RunnerBlockedError(
                    "Handover attempt record is missing its durable bindings"
                )
            try:
                attempt_record_reference = self.artifacts.publish(
                    _canonical_json(
                        {
                            "format": "peach-runner-handover-attempt-1",
                            "run_id": request.run_id,
                            "step_id": request.step_id,
                            "attempt_id": attempt_id,
                            "plan_digest": request.plan_digest,
                            "execution_revision": request.execution_revision,
                            "workspace_identity_digest": request.workspace_identity_digest,
                            "decision_digest": decision.record_digest,
                            "candidate_digest": handback.candidate_digest,
                            "source_session_id": selected_session.native_session_id,
                            "source_scope": asdict(selected_session.scope),
                            "recipient_scope": asdict(request.handover_scope),
                            "preflight_reference": preflight_reference,
                            "packet_digest": packet_digest,
                            "receipt_digest": receipt_digest,
                        }
                    )
                )
            except (OSError, RuntimeError, TypeError, ValueError):
                if not best_effort:
                    raise
                return None
            return attempt_record_reference

        def handover_evidence_references() -> tuple[str, ...]:
            """Return accepted, preflight, and any safely retained output evidence."""
            receipt_evidence: tuple[str, ...] = ()
            if isinstance(output, HandoverOutput) and isinstance(
                output.receipt, HandoverReceipt
            ):
                receipt_evidence = self._verified_evidence_references(
                    (output.receipt.evidence_reference,)
                )
            if isinstance(output, HandoverOutput):
                publish_packet_output(best_effort=True)
                publish_receipt_output(best_effort=True)
            attempt_references: tuple[str, ...] = ()
            if (
                output_validated
                and packet_digest is not None
                and receipt_digest is not None
            ):
                attempt_reference = persist_attempt_record(best_effort=True)
                if attempt_reference is not None:
                    attempt_references = (attempt_reference,)
            return tuple(
                dict.fromkeys(
                    reference
                    for reference in (
                        *evidence_references,
                        handback.evidence_reference,
                        handback.candidate_digest,
                        decision.record_digest,
                        *decision.event.evidence,
                        preflight_reference,
                        *receipt_evidence,
                        *((packet_digest,) if packet_digest is not None else ()),
                        *((receipt_digest,) if receipt_digest is not None else ()),
                        *attempt_references,
                    )
                    if isinstance(reference, str)
                    and _DIGEST_RE.fullmatch(reference) is not None
                )
            )

        def retain_handover_failure(error: BaseException) -> NoReturn:
            """Checkpoint post-invoke failures against this handover attempt."""
            raise self._pause(
                request,
                reason=(
                    f"Handover attempt {attempt_id} failed after adapter return "
                    f"({type(error).__name__})"
                ),
                handback=handback,
                finding_ids=(),
                evidence_references=handover_evidence_references(),
                attempt_id=attempt_id,
                held_stage="blocked",
                failure=error,
                coder_session_id=(
                    selected_session.native_session_id
                    if selected_session is not None
                    else None
                ),
                candidate_digest=handback.candidate_digest,
            ) from error

        def handover_in_existing_session() -> HandoverOutput:
            """Preflight the accepted coder session before its handover turn."""
            nonlocal selected_session, preflight_reference
            selected_session = self.services.prepare_coder_continuation(
                request,
                handback,
                "handover",
                attempt_id,
            )
            preflight_reference = self._persist_session_preflight(
                request,
                selected_session,
                attempt_id=attempt_id,
                phase="handover",
                expected_session_id=handback.session.native_session_id,
                expected_scope=handback.session.scope,
            )
            # Preflight itself may observe a workspace changed after acceptance.
            # Block before running handover against bytes outside the seal.
            self._assert_candidate(handback)
            self._assert_plan_source(request)
            return self.services.handover(
                request,
                handback,
                decision,
                selected_session,
                attempt_id,
            )

        def retain_returned_handover_output(result: object) -> tuple[str, ...]:
            """Seal a returned handover output before plan-drift checkpointing."""
            nonlocal output
            if not isinstance(result, HandoverOutput):
                return ()
            output = result
            references: list[str] = []
            packet_reference = publish_packet_output(best_effort=True)
            receipt_reference = publish_receipt_output(best_effort=True)
            if packet_reference is not None:
                references.append(packet_reference)
            if receipt_reference is not None:
                references.append(receipt_reference)
            if isinstance(result.receipt, HandoverReceipt):
                references.append(result.receipt.evidence_reference)
            if packet_reference is not None and receipt_reference is not None:
                attempt_reference = persist_attempt_record(best_effort=True)
                if attempt_reference is not None:
                    references.append(attempt_reference)
            return self._verified_evidence_references(tuple(references))

        if retained_attempt is None:
            output = self._invoke(
                request,
                "handover",
                attempt_id,
                handover_in_existing_session,
                handback=handback,
                finding_ids=(),
                preflight_reference=lambda: preflight_reference,
                current_coder_session_id=lambda: (
                    selected_session.native_session_id
                    if selected_session is not None
                    else None
                ),
                additional_evidence_references=evidence_references,
                plan_drift_evidence=retain_returned_handover_output,
            )
        else:
            self._verify_session_preflight_reference(
                retained_attempt.preflight_reference,
                request_run_id=request.run_id,
                request_step_id=request.step_id,
                attempt_id=attempt_id,
                session_id=handback.session.native_session_id,
                scope=handback.session.scope,
                allowed_phases={"handover"},
            )
            self._assert_candidate(handback)
            self._assert_plan_source(request)
        try:
            # Handover generation runs in the accepted coder session. Recheck
            # the accepted snapshot before allowing the receiver to advance.
            self._assert_candidate(handback)
            if output is None:
                raise ProviderOutputError("handover", output_state="not_returned")
            if not isinstance(output, HandoverOutput):
                raise ProviderOutputError("handover", output_state="malformed")
            packet = output.packet
            if output.receipt is None:
                raise ProviderOutputError(
                    "handover_receipt", output_state="not_returned"
                )
            try:
                verify_handover_receipt(packet, output.receipt, request.handover_scope)
            except SessionContractError as error:
                raise ProviderOutputError(
                    "handover_receipt", output_state="malformed"
                ) from error
            self.artifacts.verify(output.receipt.evidence_reference)
            payload = json.loads(packet.payload_json)
            expected_payload = {
                "run_id": request.run_id,
                "source_step_id": request.step_id,
                "next_step_id": request.next_step_id,
                "plan_digest": request.plan_digest,
                "candidate_digest": handback.candidate_digest,
                "decision_digest": decision.record_digest,
            }
            if (
                selected_session is None
                or preflight_reference is None
                or selected_session.native_session_id
                != handback.session.native_session_id
                or selected_session.scope != handback.session.scope
                or packet.candidate_digest != handback.candidate_digest
                or packet.source_session_id != handback.session.native_session_id
                or packet.source_scope != request.coder_scope
                or packet.recipient_scope != request.handover_scope
                or not isinstance(payload, dict)
                or any(
                    payload.get(name) != value
                    for name, value in expected_payload.items()
                )
            ):
                raise RunnerBlockedError("Handover does not match the accepted step")
            output_validated = True
        except ReconciliationRequired:
            raise
        except BaseException as error:
            retain_handover_failure(error)

        def retain_plan_drift(error: PlanReconciliationRequired) -> None:
            """Hold handover confirmation and retain its accepted evidence."""
            raise self._pause_for_plan_drift(
                request,
                error,
                handback=handback,
                finding_ids=(),
                evidence_references=handover_evidence_references(),
                attempt_id=attempt_id,
                coder_session_id=selected_session.native_session_id,
                candidate_digest=handback.candidate_digest,
            ) from error

        def retain_candidate_drift(error: CandidateError | WorkspaceError) -> None:
            """Hold the accepted step if its sealed source changed at handover."""
            raise self._pause(
                request,
                reason="Accepted candidate changed during handover confirmation",
                handback=handback,
                finding_ids=(),
                evidence_references=handover_evidence_references(),
                attempt_id=attempt_id,
                held_stage="blocked",
                failure=error,
                coder_session_id=selected_session.native_session_id,
                candidate_digest=handback.candidate_digest,
            ) from error

        def commit_handover(confirmed: ConfirmedPlan) -> None:
            """Lock and recheck plan and candidate through the durable commit."""
            nonlocal packet_digest, receipt_digest
            try:
                with lock_confirmed_plan_source(confirmed) as verify_plan:
                    with candidate_transaction_lock(
                        self.artifacts,
                        handback.candidate_digest,
                        self.workspace,
                    ) as verify_candidate:
                        verify_plan()
                        verify_candidate()
                        self.workspace.verify()
                        publish_packet_output()
                        publish_receipt_output()

                        def verify_commit_boundary() -> None:
                            """Recheck both authorities immediately before commit."""
                            verify_plan()
                            verify_candidate()
                            self.workspace.verify()

                        verify_commit_boundary()
                        if packet_digest is None or receipt_digest is None:
                            raise RunnerBlockedError(
                                "Handover evidence was not durably published"
                            )
                        attempt_reference = persist_attempt_record()
                        if attempt_reference is None:
                            raise RunnerBlockedError(
                                "Handover attempt record could not be retained"
                            )
                        transition_evidence = (
                            packet_digest,
                            receipt_digest,
                            handback.candidate_digest,
                            preflight_reference,
                            attempt_reference,
                        )
                        try:
                            self._transition(
                                request,
                                stage="step_accepted",
                                event_type="handover_confirmed",
                                attempt_id=attempt_id,
                                evidence=transition_evidence,
                                before_commit=verify_commit_boundary,
                            )
                        except Exception as error:
                            committed_events = [
                                event
                                for event in self.state.audit_events(request.run_id)
                                if event.event_type == "handover_confirmed"
                                and event.attempt_id == attempt_id
                            ]
                            if (
                                len(committed_events) == 1
                                and committed_events[0].stage == "step_accepted"
                                and committed_events[0].evidence == transition_evidence
                            ):
                                return
                            if committed_events:
                                raise RunnerBlockedError(
                                    "A conflicting handover commit already exists"
                                ) from error
                            raise
            except (
                PlanReconciliationRequired,
                PlanSourceChangedError,
                CandidateError,
                WorkspaceError,
            ):
                raise
            except Exception as error:
                committed_events = [
                    event
                    for event in self.state.audit_events(request.run_id)
                    if event.event_type == "handover_confirmed"
                    and event.attempt_id == attempt_id
                ]
                if committed_events:
                    raise RunnerBlockedError(
                        "A conflicting handover commit already exists"
                    ) from error
                retain_handover_failure(error)

        def commit_with_plan_recovery() -> None:
            """Retry presentation-only plan drift and retain substantive drift."""
            try:
                commit_handover(self._assert_plan_source(request))
            except PlanReconciliationRequired as error:
                retain_plan_drift(error)
            except PlanSourceChangedError:
                # A proven presentation-only update can be carried forward and
                # retried once because it retains the same execution revision.
                try:
                    latest_confirmed = self._assert_plan_source(request)
                except PlanReconciliationRequired as drift:
                    retain_plan_drift(drift)
                try:
                    commit_handover(latest_confirmed)
                except PlanReconciliationRequired as drift:
                    retain_plan_drift(drift)
                except (CandidateError, WorkspaceError) as error:
                    retain_candidate_drift(error)
                except PlanSourceChangedError as retry_error:
                    try:
                        self._assert_plan_source(request)
                    except PlanReconciliationRequired as drift:
                        retain_plan_drift(drift)
                    raise self._pause(
                        request,
                        reason=(
                            "Confirmed plan source changed repeatedly during "
                            "handover confirmation"
                        ),
                        handback=handback,
                        finding_ids=(),
                        evidence_references=handover_evidence_references(),
                        attempt_id=attempt_id,
                        held_stage="blocked",
                        failure=retry_error,
                        coder_session_id=selected_session.native_session_id,
                        candidate_digest=handback.candidate_digest,
                    ) from retry_error
            except (CandidateError, WorkspaceError) as error:
                retain_candidate_drift(error)

        commit_with_plan_recovery()
        if packet_digest is None or receipt_digest is None:
            raise RunnerBlockedError("Handover confirmation has no retained receipt")
        return packet_digest, receipt_digest

    def _transition(
        self,
        request: StepRunRequest,
        *,
        stage: str,
        event_type: str,
        attempt_id: str | None = None,
        evidence: tuple[str, ...] = (),
        before_commit: Callable[[], None] | None = None,
    ) -> AuditEvent:
        """Persist a runner transition with optional external commit validation."""
        current = self.state.get_state(request.run_id)
        if current is None:
            raise RunnerBlockedError("Run state disappeared during execution")
        return self.state.transition(
            request.run_id,
            expected_version=current.version,
            stage=stage,
            command_id=self._command_id(request, event_type),
            actor=self.policy.runner_id,
            event_type=event_type,
            attempt_id=attempt_id,
            evidence=evidence,
            before_commit=before_commit,
        )

    def _pause_for_plan_drift(
        self,
        request: StepRunRequest,
        error: PlanReconciliationRequired,
        *,
        handback: CoderHandback | None,
        finding_ids: tuple[str, ...],
        evidence_references: tuple[str, ...],
        attempt_id: str | None = None,
        coder_session_id: str | None = None,
        reviewer_session_id: str | None = None,
        candidate_digest: str | None = None,
        repair_context: tuple[str, ...] = (),
        repair_context_reference: str | None = None,
        checkpoint_active_stage: str | None = None,
        coder_attempt_id: str | None = None,
        coder_scope: SessionScope | None = None,
        replace_held_checkpoint: bool = False,
    ) -> ReconciliationRequired:
        """Persist the source-linked preview and a blocked run checkpoint."""
        if self.state.get_state(request.run_id) is None:
            # Request validation normally precedes run creation. Start the
            # canonical run only for this verified drift case so _pause can
            # commit the preview and affected evidence to durable state.
            self._ensure_run_started(request)
        preview_reference = self.artifacts.publish(
            _canonical_json(
                {
                    "format": "peach-plan-drift-preview-1",
                    "run_id": request.run_id,
                    "step_id": request.step_id,
                    "requested_plan_digest": request.plan_digest,
                    "requested_execution_revision": request.execution_revision,
                    "preview": asdict(error.preview),
                }
            )
        )
        failure_metadata: dict[str, str | int | None] = {
            "failure_category": "plan_reconciliation",
            "failure_type": type(error).__name__,
            "failure_code": error.preview.status,
            "provider_status": None,
            "output_state": "unknown",
            "failure_evidence_reference": preview_reference,
        }
        reason = (
            "Confirmed plan requires owner reconciliation: "
            f"{error.preview.status}. {error.preview.reason}"
        )
        return self._pause(
            request,
            reason=reason,
            handback=handback,
            finding_ids=finding_ids,
            evidence_references=tuple(
                dict.fromkeys((*evidence_references, preview_reference))
            ),
            attempt_id=attempt_id,
            held_stage="blocked",
            failure=error,
            failure_metadata=failure_metadata,
            coder_session_id=coder_session_id,
            reviewer_session_id=reviewer_session_id,
            candidate_digest=candidate_digest,
            coder_scope=coder_scope,
            repair_context=repair_context,
            repair_context_reference=repair_context_reference,
            checkpoint_active_stage=checkpoint_active_stage,
            coder_attempt_id=coder_attempt_id,
            replace_held_checkpoint=replace_held_checkpoint,
        )

    def _pause_for_recovery_plan_drift(
        self,
        request: StepRunRequest,
        error: PlanReconciliationRequired,
        checkpoint: dict[str, object],
        *,
        checkpoint_digest: str,
        prior_evidence_references: tuple[str, ...],
    ) -> ReconciliationRequired:
        """Keep the held candidate and source-linked preview bound to its stage."""
        scope_value = checkpoint["coder_scope"]
        scope = (
            self._decode_session_scope(scope_value, "Runner recovery checkpoint")
            if scope_value is not None
            else None
        )
        return self._pause_for_plan_drift(
            request,
            error,
            handback=None,
            finding_ids=tuple(cast(list[str], checkpoint["finding_ids"])),
            evidence_references=tuple(
                dict.fromkeys(
                    (
                        checkpoint_digest,
                        *prior_evidence_references,
                        *cast(list[str], checkpoint["evidence_references"]),
                    )
                )
            ),
            attempt_id=cast(str | None, checkpoint["attempt_id"]),
            coder_session_id=cast(str | None, checkpoint["coder_session_id"]),
            reviewer_session_id=cast(str | None, checkpoint["reviewer_session_id"]),
            candidate_digest=cast(str | None, checkpoint["candidate_digest"]),
            repair_context=tuple(cast(list[str], checkpoint["repair_context"])),
            repair_context_reference=cast(
                str | None, checkpoint["repair_context_reference"]
            ),
            checkpoint_active_stage=cast(str, checkpoint["active_stage"]),
            coder_scope=scope,
            coder_attempt_id=cast(str | None, checkpoint["coder_attempt_id"]),
            replace_held_checkpoint=True,
        )

    def _pause(
        self,
        request: StepRunRequest,
        *,
        reason: str,
        handback: CoderHandback | None,
        finding_ids: tuple[str, ...],
        evidence_references: tuple[str, ...],
        attempt_id: str | None = None,
        held_stage: str = "blocked",
        failure: BaseException | None = None,
        failure_metadata: dict[str, str | int | None] | None = None,
        coder_session_id: str | None = None,
        reviewer_session_id: str | None = None,
        candidate_digest: str | None = None,
        coder_scope: SessionScope | None = None,
        checkpoint_active_stage: str | None = None,
        coder_attempt_id: str | None = None,
        replace_held_checkpoint: bool = False,
        repair_context: tuple[str, ...] = (),
        repair_context_reference: str | None = None,
    ) -> ReconciliationRequired:
        """Persist an explicit held checkpoint for uncertain or blocked work."""
        current = self.state.get_state(request.run_id)
        if current is None:
            raise RunnerError(
                f"Cannot preserve a recovery checkpoint without run state: {reason}"
            )
        if failure_metadata is None:
            failure_metadata = _failure_metadata(failure) if failure is not None else {}
        failure_reference = failure_metadata.get("failure_evidence_reference")
        if failure is not None and isinstance(failure_reference, str):
            try:
                self.artifacts.verify(failure_reference)
            except (OSError, RuntimeError, TypeError, ValueError):
                failure_metadata["failure_evidence_reference"] = None
            else:
                evidence_references = tuple(
                    dict.fromkeys((*evidence_references, failure_reference))
                )
        proposed_candidate_digest = (
            handback.candidate_digest if handback is not None else candidate_digest
        )
        checkpoint_candidate_digest = self._verified_checkpoint_candidate_digest(
            request,
            proposed_candidate_digest,
        )
        rejected_candidate_digest = (
            proposed_candidate_digest
            if proposed_candidate_digest is not None
            and checkpoint_candidate_digest is None
            else None
        )
        if repair_context_reference is not None:
            _require_digest(repair_context_reference, "Repair context reference")
            evidence_references = tuple(
                dict.fromkeys((*evidence_references, repair_context_reference))
            )
        if handback is not None:
            evidence_references = tuple(
                dict.fromkeys(
                    (
                        *evidence_references,
                        handback.evidence_reference,
                        handback.candidate_digest,
                    )
                )
            )
            raw_handback_references = self._attempt_output_evidence(handback)
            verified_handback_references = self._verified_evidence_references(
                raw_handback_references
            )
            verified_handback_reference_set = set(verified_handback_references)
            unavailable_handback_references = set(raw_handback_references).difference(
                verified_handback_reference_set
            )
            if rejected_candidate_digest is not None:
                unavailable_handback_references.add(rejected_candidate_digest)
            # A handback may be filtered by _invoke, then passed here again as
            # checkpoint identity. Remove unavailable references from incoming
            # evidence too, while keeping attempt, session, and scope metadata.
            evidence_references = tuple(
                reference
                for reference in evidence_references
                if reference not in unavailable_handback_references
            )
            evidence_references = tuple(
                dict.fromkeys((*evidence_references, *verified_handback_references))
            )
            if rejected_candidate_digest is not None:
                evidence_references = tuple(
                    reference
                    for reference in evidence_references
                    if reference != rejected_candidate_digest
                )
        elif candidate_digest is not None:
            if checkpoint_candidate_digest is None:
                evidence_references = tuple(
                    reference
                    for reference in evidence_references
                    if reference != candidate_digest
                )
            else:
                evidence_references = tuple(
                    dict.fromkeys((*evidence_references, candidate_digest))
                )
        # Validate the whole accumulated tuple at the durable boundary. Earlier
        # filtering covers adapter outputs; this also covers retained check,
        # review, acceptance, recovery, and caller-supplied evidence.
        evidence_references = self._verified_evidence_references(evidence_references)
        verified_evidence_set = set(evidence_references)
        if (
            failure_metadata.get("failure_evidence_reference")
            not in verified_evidence_set
        ):
            failure_metadata["failure_evidence_reference"] = None
        if repair_context_reference not in verified_evidence_set:
            repair_context_reference = None
        checkpoint_coder_scope = (
            handback.session.scope if handback is not None else coder_scope
        )
        if (
            handback is None
            and coder_session_id is None
            and candidate_digest is None
            and checkpoint_coder_scope is None
        ):
            # Bind a pre-dispatch pause to the profile already selected by the
            # request. Without this, retry could silently become a profile
            # switch before any session or candidate exists.
            checkpoint_coder_scope = request.coder_scope
        checkpoint = RunnerCheckpoint(
            format=_RUNNER_CHECKPOINT_FORMAT,
            run_id=request.run_id,
            step_id=request.step_id,
            active_stage=checkpoint_active_stage or current.stage,
            command_id=self._command_id(request, "checkpoint"),
            attempt_id=(
                attempt_id
                if attempt_id is not None
                else (handback.attempt_id if handback is not None else None)
            ),
            coder_session_id=(
                handback.session.native_session_id
                if handback is not None
                else coder_session_id
            ),
            reviewer_session_id=reviewer_session_id,
            candidate_digest=checkpoint_candidate_digest,
            finding_ids=finding_ids,
            evidence_references=evidence_references,
            reason=reason[:4096],
            created_at=datetime.now(UTC).isoformat(),
            repair_context=repair_context,
            repair_context_reference=repair_context_reference,
            failure_category=failure_metadata.get("failure_category"),
            failure_type=failure_metadata.get("failure_type"),
            failure_code=failure_metadata.get("failure_code"),
            provider_status=failure_metadata.get("provider_status"),
            output_state=failure_metadata.get("output_state"),
            failure_evidence_reference=failure_metadata.get(
                "failure_evidence_reference"
            ),
            plan_digest=request.plan_digest,
            execution_revision=request.execution_revision,
            check_contract_digest=request.check_contract_digest,
            workspace_identity_digest=request.workspace_identity_digest,
            coder_scope=checkpoint_coder_scope,
            coder_attempt_id=(
                handback.attempt_id if handback is not None else coder_attempt_id
            ),
            handover_scope=request.handover_scope,
            next_step_id=request.next_step_id,
        )
        checkpoint_digest = self.artifacts.publish(_canonical_json(asdict(checkpoint)))
        command_id = self._command_id(request, "pause")
        evidence = (checkpoint_digest, *evidence_references)
        if (
            current.resumable
            and current.stage in _HELD_RECOVERY_STAGES
            and replace_held_checkpoint
        ):
            self.state.replace_held_checkpoint(
                request.run_id,
                expected_version=current.version,
                command_id=command_id,
                actor=self.policy.runner_id,
                evidence=evidence,
            )
        else:
            self.state.mark_run_resumable(
                request.run_id,
                expected_version=current.version,
                stage=held_stage,
                command_id=command_id,
                actor=self.policy.runner_id,
                evidence=evidence,
            )
        return ReconciliationRequired(reason, checkpoint_digest)

    def _version(self, request: StepRunRequest) -> int:
        """Return the current run version used by a transactional decision."""
        return self._current_version(request)

    def _current_version(self, request: StepRunRequest) -> int:
        """Read the exact current state version or fail closed."""
        state = self.state.get_state(request.run_id)
        if state is None:
            raise RunnerBlockedError("Run state disappeared during execution")
        return state.version

    def _command_id(self, request: StepRunRequest, stage: str) -> str:
        """Return a deterministic unique command key for a run-stage pair."""
        return f"runner:{request.run_id}:{request.step_id}:{stage}:{uuid.uuid4()}"
