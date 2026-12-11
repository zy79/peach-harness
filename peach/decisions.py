"""Validate and persist candidate-bound step decisions.

The module keeps review exceptions, acceptance criteria, human approvals,
cumulative check evidence, and the final state transition distinct. Every
decision applies to the latest durable evaluation for one confirmed step.
The caller supplies the project's decision policy and managed workspace.
Product review, cumulative-check, automatic-criterion, and human-response
authorities must be explicitly registered after qualification. No such product
authorities are registered yet, so acceptance and human responses fail closed.
A StateStore transition serializes a decision against concurrent state changes
and retains its immutable evidence references atomically.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Literal, Protocol

from .artifacts import (
    ArtifactStore,
    InvalidRunEndTimeError,
    RunLifecycleConflictError,
    parse_utc_timestamp,
)
from .candidate import (
    CandidateError,
    CandidateSeal,
    candidate_transaction_lock,
    load_candidate_seal,
    verify_candidate,
    workspace_identity_digest,
)
from .checks import (
    CheckContractConfirmationError,
    CheckContractSource,
    CheckReceiptVerificationError,
    RequiredCheck,
    _RECEIPT_FORMAT,
    _validate_persisted_check_attempt_receipt,
    _validate_persisted_check_receipt,
    _select_cumulative_checks,
    load_check_contracts,
)
from .workspace import ManagedWorkspace
from .plan import (
    ConfirmedPlan,
    PlanItem,
    PlanReconciliationRequired,
    PlanSourceChangedError,
    lock_confirmed_plan_source,
    load_confirmed_plan,
    load_confirmed_plan_record,
)
from .review import (
    ReviewExpectation,
    ReviewEnvelope,
    VerifiedReview,
    _decode_envelope,
    _read_stored_review,
    load_review_history,
    load_verified_review,
)
from .state import (
    AuditEvent,
    RunState,
    StateStore,
    _TERMINAL_RUN_STAGES,
    _DECISION_LIFECYCLE_TRANSITIONS,
)


_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_RECORD_FORMAT = "peach-step-decision-3"
_EVALUATION_FORMAT = "peach-step-evaluation-2"
_ATTESTATION_FORMAT = "peach-cumulative-check-attestation-1"
_HUMAN_RESPONSE_ENVELOPE_FORMAT = "peach-human-response-attestation-envelope-1"
_CRITERION_ENVELOPE_FORMAT = "peach-criterion-attestation-envelope-1"
_RUNTIME_REVIEW_VERIFICATION_FORMAT = "peach-runtime-review-verification-1"
_ATTESTATION_FIELDS = frozenset(
    {
        "format",
        "binding",
        "required_check_identities",
        "receipts",
        "attempt_ids",
        "used_attempt_ids",
        "attempt_set_digest",
        "qualification_reference",
        "verifier_id",
        "evidence_kind",
    }
)
_EVALUATION_FIELDS = frozenset({"format", "binding", "policy"})
_RUNTIME_REVIEW_VERIFICATION_FIELDS = frozenset(
    {
        "format",
        "authority_id",
        "binding",
        "review_digest",
        "source_evidence_reference",
    }
)


def _event_step_id(event: AuditEvent) -> str | None:
    """Return the step encoded by a runner command ID when it matches its event.

    Runner-owned lifecycle commands use the stable shape
    ``runner:<run_id>:<step_id>:<event_type>:<nonce>``. Replay paths share this
    parser so they apply the same run, step, and event binding as live
    orchestration. Accepted records written before the event-specific command
    ID format used the ``decision`` phase; callers must also verify the
    immutable decision action against the accepted event type for that form.
    Unrecognized or malformed command IDs have no step identity.
    """

    if not isinstance(event.command_id, str):
        return None
    prefix = f"runner:{event.run_id}:"
    if not event.command_id.startswith(prefix):
        return None
    remainder = event.command_id[len(prefix) :]
    parts = remainder.rsplit(":", 2)
    if len(parts) != 3 or not parts[0] or not parts[2]:
        return None
    if parts[1] != event.event_type and not (
        parts[1] == "decision"
        and event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
    ):
        return None
    return parts[0]


_POLICY_FIELDS = frozenset(
    {
        "owner_id",
        "runner_id",
        "reviewer_profile_id",
        "reviewer_profile_version",
        "human_authority_id",
        "approval_requirements",
    }
)
_ACTIVE_RUN_STAGES = frozenset(
    {
        "ready",
        "implementing",
        "self_review",
        "testing",
        "evaluating",
        "reviewed",
        "fix_required",
        "step_accepted",
    }
)
_HELD_RUN_STAGES = frozenset(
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
_CUMULATIVE_EVIDENCE_SEAL = object()
# IP-04/V-06 has not registered product evidence verifiers yet. Keep ordinary
# acceptance disabled until qualified authorities are added here.
_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES: Mapping[str, object] = MappingProxyType({})
_REGISTERED_RUNTIME_REVIEW_AUTHORITIES: Mapping[str, object] = MappingProxyType({})
_REGISTERED_HUMAN_RESPONSE_AUTHORITIES: Mapping[str, object] = MappingProxyType({})
_REGISTERED_CRITERION_EVIDENCE_AUTHORITIES: Mapping[str, object] = MappingProxyType({})
_DECISION_FIELDS = frozenset(
    {
        "format",
        "action",
        "binding",
        "actor",
        "review_digest",
        "cumulative_attestation_digest",
        "criterion_decisions",
        "criterion_verifier_id",
        "criterion_attestation_reference",
        "approvals",
        "owner_override",
        "rejection",
        "human_response_attestation_reference",
        "evidence_references",
    }
)
_LEGACY_DECISION_FIELDS = _DECISION_FIELDS - {
    "criterion_verifier_id",
    "criterion_attestation_reference",
}


class DecisionError(ValueError):
    """A step decision is invalid, stale, incomplete, or not authorized."""


class StaleDecisionError(DecisionError):
    """The decision no longer applies to the current evaluation or state."""


class AcceptanceBlockedError(DecisionError):
    """A mandatory acceptance gate or evidence requirement is unsatisfied."""


class UnauthorizedDecisionError(DecisionError):
    """The actor lacks the policy authority required for the decision."""


DecisionAction = Literal["accept_pass", "accept_by_owner", "reject"]
CriterionMethod = Literal["automatic", "owner"]


@dataclass(frozen=True)
class EvaluationBinding:
    """Identity tuple for a candidate, workspace and saved gate policy.

    The workspace identity digest prevents accepted history from being replayed
    against a seal originating from another managed checkout.
    """

    run_id: str
    step_id: str
    plan_digest: str
    execution_revision: str
    check_contract_digest: str
    candidate_digest: str
    evaluation_id: str
    policy_digest: str
    workspace_identity_digest: str


@dataclass(frozen=True)
class CriterionDecision:
    """Evidence that one source-linked acceptance criterion is satisfied."""

    criterion_id: str
    status: Literal["satisfied", "unsatisfied"]
    method: CriterionMethod
    actor: str
    binding: EvaluationBinding
    evidence_references: tuple[str, ...]


@dataclass(frozen=True)
class ApprovalRequirement:
    """The actor required to approve one explicitly human decision gate."""

    gate_id: str
    approver_id: str


@dataclass(frozen=True)
class ApprovalDecision:
    """One approval response bound to the current candidate evaluation."""

    gate_id: str
    status: Literal["approved", "rejected"]
    actor: str
    binding: EvaluationBinding
    authority_reference: str
    evidence_references: tuple[str, ...]


@dataclass(frozen=True)
class AcceptancePolicy:
    """Runner, Owner, reviewer, human authority, and approver identities.

    The trusted project configuration binds the Owner and approvers to the
    registered human-response authority. Its digest is recorded in each
    evaluation so changing the actor or authority policy invalidates earlier
    approvals and ordinary PASS records.
    """

    owner_id: str
    runner_id: str
    reviewer_profile_id: str
    reviewer_profile_version: int
    human_authority_id: str
    approval_requirements: tuple[ApprovalRequirement, ...]

    @property
    def digest(self) -> str:
        """Return the canonical digest of the complete decision policy."""

        document = {
            "owner_id": self.owner_id,
            "runner_id": self.runner_id,
            "reviewer_profile_id": self.reviewer_profile_id,
            "reviewer_profile_version": self.reviewer_profile_version,
            "human_authority_id": self.human_authority_id,
            "approval_requirements": [
                asdict(item) for item in self.approval_requirements
            ],
        }
        return _digest(_json_bytes(document))


@dataclass(frozen=True)
class CumulativeCheckReceipt:
    """A passing receipt selected for one required check definition."""

    check_identity: str
    receipt_digest: str
    attempt_id: str
    outcome: Literal["passed"]


@dataclass(frozen=True, init=False)
class VerifiedCumulativeChecks:
    """Cumulative check proof returned by the configured trusted authority.

    The authority must verify the complete current-candidate attempt index,
    each receipt, the environment and command bindings, and product
    qualification before constructing this value. The decision transaction
    independently checks its plan/evaluation bindings, required-check
    coverage, artifact references, and the digest of the complete attempt
    index. The attestation separately records the exact attempt IDs selected
    by its passing receipts. Fixture evidence has a different type and cannot
    satisfy this interface.
    """

    binding: EvaluationBinding
    required_check_identities: tuple[str, ...]
    receipts: tuple[CumulativeCheckReceipt, ...]
    attempt_ids: tuple[str, ...]
    attempt_set_digest: str
    attestation_reference: str
    qualification_reference: str
    verifier_id: str
    evidence_kind: Literal["product"]

    def __init__(
        self,
        binding: EvaluationBinding,
        required_check_identities: tuple[str, ...],
        receipts: tuple[CumulativeCheckReceipt, ...],
        attempt_ids: tuple[str, ...],
        attempt_set_digest: str,
        attestation_reference: str,
        qualification_reference: str,
        verifier_id: str,
        *,
        _seal: object,
    ) -> None:
        """Create product evidence only through a registered verifier."""
        if _seal is not _CUMULATIVE_EVIDENCE_SEAL:
            raise TypeError("Cumulative check evidence is issued by its verifier")
        object.__setattr__(self, "binding", binding)
        object.__setattr__(self, "required_check_identities", required_check_identities)
        object.__setattr__(self, "receipts", receipts)
        object.__setattr__(self, "attempt_ids", attempt_ids)
        object.__setattr__(self, "attempt_set_digest", attempt_set_digest)
        object.__setattr__(self, "attestation_reference", attestation_reference)
        object.__setattr__(self, "qualification_reference", qualification_reference)
        object.__setattr__(self, "verifier_id", verifier_id)
        object.__setattr__(self, "evidence_kind", "product")

    def attestation_document(self) -> dict[str, object]:
        """Return the canonical record which the authority must retain."""

        return {
            "format": _ATTESTATION_FORMAT,
            "binding": asdict(self.binding),
            "required_check_identities": list(self.required_check_identities),
            "receipts": [asdict(value) for value in self.receipts],
            "attempt_ids": list(self.attempt_ids),
            "used_attempt_ids": [value.attempt_id for value in self.receipts],
            "attempt_set_digest": self.attempt_set_digest,
            "qualification_reference": self.qualification_reference,
            "verifier_id": self.verifier_id,
            "evidence_kind": self.evidence_kind,
        }


def _issue_cumulative_checks(
    *,
    authority: object,
    binding: EvaluationBinding,
    required_check_identities: tuple[str, ...],
    receipts: tuple[CumulativeCheckReceipt, ...],
    attempt_ids: tuple[str, ...],
    attempt_set_digest: str,
    attestation_reference: str,
    qualification_reference: str,
) -> VerifiedCumulativeChecks:
    """Issue a seal only for a verifier registered after product qualification."""

    verifier_id = getattr(authority, "identity", None)
    if (
        not isinstance(verifier_id, str)
        or not verifier_id.strip()
        or _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(verifier_id) is not authority
    ):
        raise AcceptanceBlockedError(
            "No product-qualified cumulative-check verifier is registered"
        )
    return VerifiedCumulativeChecks(
        binding,
        required_check_identities,
        receipts,
        attempt_ids,
        attempt_set_digest,
        attestation_reference,
        qualification_reference,
        verifier_id,
        _seal=_CUMULATIVE_EVIDENCE_SEAL,
    )


class CumulativeChecksAuthority(Protocol):
    """Trusted verifier for all checks applicable to a current evaluation."""

    identity: str

    def verify_current(
        self,
        artifacts: ArtifactStore,
        workspace: ManagedWorkspace,
        binding: EvaluationBinding,
        accepted_steps: tuple[str, ...],
        required_checks: tuple[RequiredCheck, ...],
    ) -> VerifiedCumulativeChecks:
        """Verify and return complete passing evidence or raise on any gap."""

    def verify_persisted(
        self,
        artifacts: ArtifactStore,
        binding: EvaluationBinding,
        accepted_steps: tuple[str, ...],
        required_checks: tuple[RequiredCheck, ...],
        attestation_reference: str,
        attestation: dict[str, object],
        evidence_references: tuple[str, ...],
    ) -> bool:
        """Reverify persisted receipts, qualification, and attempt evidence."""


class RuntimeReviewAuthority(Protocol):
    """Verify runner-observed reviewer launch and session provenance."""

    identity: str

    def verify_review(
        self,
        artifacts: ArtifactStore,
        workspace: ManagedWorkspace,
        binding: EvaluationBinding,
        review: VerifiedReview,
    ) -> str:
        """Return a retained digest for the observed reviewer provenance."""

    def verify_persisted_review(
        self,
        artifacts: ArtifactStore,
        binding: EvaluationBinding,
        envelope: object,
        source_evidence_reference: str,
    ) -> bool:
        """Reverify a saved reviewer observation during acceptance replay."""


class HumanResponseAuthority(Protocol):
    """Authenticate responses received through the protected local control path.

    A qualified implementation binds each response to the current OS
    principal, configured project actor, exact evaluation, and response data.
    It persists a durable attestation and revalidates that attestation before
    transaction commit and during historical replay.
    """

    identity: str

    def verify_current_responses(
        self,
        artifacts: ArtifactStore,
        binding: EvaluationBinding,
        policy: AcceptancePolicy,
        action: DecisionAction,
        responses: tuple[dict[str, object], ...],
    ) -> str:
        """Verify current local-human responses and persist their attestation."""

    def verify_persisted_responses(
        self,
        artifacts: ArtifactStore,
        binding: EvaluationBinding,
        policy: AcceptancePolicy,
        action: DecisionAction,
        responses: tuple[dict[str, object], ...],
        attestation_reference: str,
        evidence_references: tuple[str, ...],
    ) -> bool:
        """Revalidate the retained human-response authority proof."""


class CriterionEvidenceAuthority(Protocol):
    """Verify that automatic criterion results come from current evidence.

    The qualified implementation binds its attestation to the exact
    evaluation, candidate, mapped criterion definitions, actors, and evidence
    references. It must revalidate the retained attestation during commit and
    historical replay.
    """

    identity: str

    def verify_current_criteria(
        self,
        artifacts: ArtifactStore,
        binding: EvaluationBinding,
        item: PlanItem,
        automatic_decisions: tuple[dict[str, object], ...],
    ) -> str:
        """Verify current automatic results and retain an attestation digest."""

    def verify_persisted_criteria(
        self,
        artifacts: ArtifactStore,
        binding: EvaluationBinding,
        item: PlanItem,
        automatic_decisions: tuple[dict[str, object], ...],
        attestation_reference: str,
        evidence_references: tuple[str, ...],
    ) -> bool:
        """Revalidate the retained automatic criterion evidence attestation."""


@dataclass(frozen=True)
class OwnerOverride:
    """Owner's explicit exception to a verified non-PASS review judgment."""

    actor: str
    original_judgment: str
    covered_finding_ids: tuple[str, ...]
    rationale: str
    evidence_references: tuple[str, ...]


@dataclass(frozen=True)
class RejectionFeedback:
    """Durable human feedback that requires a new evaluation before response."""

    actor: str
    rationale: str
    feedback: str
    authority_reference: str
    evidence_references: tuple[str, ...] = ()


@dataclass(frozen=True)
class StepDecisionResult:
    """Committed decision record and its atomic workflow audit event."""

    action: DecisionAction
    record_digest: str
    event: AuditEvent
    accepted_steps: tuple[str, ...]


def record_review(
    artifacts: ArtifactStore,
    state: StateStore,
    workspace: ManagedWorkspace,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    review: VerifiedReview,
    *,
    runtime_authority: RuntimeReviewAuthority | None = None,
    expected_version: int,
    command_id: str,
) -> AuditEvent:
    """Record a validated review attempt against the current evaluation.

    Review artifacts are immutable, but their order matters: acceptance must
    consume the latest recorded review for the evaluation. Recording the
    attempt in the same state history prevents a caller from reusing an older
    PASS after a later review changed the judgment.

    Args:
        artifacts: The exact artifact authority attached to ``state``.
        state: Durable workflow state and audit log.
        workspace: The managed worktree sealed by this evaluation.
        binding: Current evaluation identity previously recorded by the runner.
        policy: The current Owner, reviewer profile and approval policy.
        review: Structurally verified review whose complete history is retained.
        runtime_authority: Product-qualified verifier for reviewer process evidence.
        expected_version: State version observed before this review response.
        command_id: Unique idempotency key for the audit transition.

    Returns:
        The committed ``review_recorded`` event.

    Raises:
        StaleDecisionError: If the evaluation changed or the review is repeated.
        AcceptanceBlockedError: If the retained review or lineage is invalid.
    """

    _validate_binding(binding, policy)
    if type(review) is not VerifiedReview:
        raise AcceptanceBlockedError("A verified independent review is required")
    _require_shared_artifact_store(artifacts, state)
    confirmed, item = _load_plan_item(artifacts, binding)
    _require_policy_owner(policy, confirmed)
    _verify_candidate_binding(artifacts, workspace, binding, required_uses=("review",))
    current_state = _check_run_state(
        state, binding.run_id, expected_version, runner_id=policy.runner_id
    )
    events = state.audit_events(binding.run_id)
    _require_current_evaluation(artifacts, events, binding)
    _require_lifecycle_transition_source(events, "review_recorded")
    _require_undecided_evaluation(artifacts, events, binding.evaluation_id)
    accepted = _accepted_steps(
        artifacts,
        events,
        binding.plan_digest,
        confirmed,
        runner_id=policy.runner_id,
        run_state=current_state,
    )
    _require_next_step(item, confirmed, accepted)
    if any(
        event.event_type == "review_recorded"
        and event.evidence
        and event.evidence[0] == review.digest
        for event in events
    ):
        raise StaleDecisionError("A review attempt cannot be recorded twice")
    verified = _validate_review(artifacts, binding, confirmed, policy, review, events)
    try:
        with candidate_transaction_lock(
            artifacts, binding.candidate_digest, workspace
        ) as recheck_candidate:
            latest_confirmed, latest_item = _load_plan_item(artifacts, binding)
            if (
                latest_confirmed.execution_revision != confirmed.execution_revision
                or latest_item != item
            ):
                raise StaleDecisionError("Plan changed during review recording")
            _require_policy_owner(policy, latest_confirmed)
            with lock_confirmed_plan_source(latest_confirmed) as recheck_plan:
                recheck_candidate()
                recheck_plan()
                latest_events = state.audit_events(binding.run_id)
                latest_state = state.get_state(binding.run_id)
                if latest_state is None:
                    raise StaleDecisionError("Run state disappeared during review")
                latest_accepted = _accepted_steps(
                    artifacts,
                    latest_events,
                    binding.plan_digest,
                    latest_confirmed,
                    runner_id=policy.runner_id,
                    run_state=latest_state,
                )
                _require_next_step(latest_item, latest_confirmed, latest_accepted)
                _require_current_evaluation(artifacts, latest_events, binding)
                _require_undecided_evaluation(
                    artifacts, latest_events, binding.evaluation_id
                )
                if any(
                    event.event_type == "review_recorded"
                    and event.evidence
                    and event.evidence[0] == verified.digest
                    for event in latest_events
                ):
                    raise StaleDecisionError(
                        "A review attempt cannot be recorded twice"
                    )
                verification_digest = _capture_runtime_review(
                    artifacts, workspace, binding, verified, runtime_authority
                )

                def validate_before_commit() -> None:
                    """Fence review persistence against authority and source drift."""
                    _verify_persisted_runtime_review(
                        artifacts,
                        binding,
                        verified.digest,
                        verification_digest,
                        runtime_authority,
                    )
                    try:
                        recheck_candidate()
                    except (CandidateError, OSError, TypeError) as error:
                        raise AcceptanceBlockedError(
                            "Candidate changed before the review committed"
                        ) from error
                    try:
                        recheck_plan()
                    except PlanSourceChangedError as error:
                        raise StaleDecisionError(
                            "Plan source changed before the review committed"
                        ) from error

                return state.transition(
                    binding.run_id,
                    expected_version=expected_version,
                    stage="reviewed",
                    command_id=command_id,
                    actor=verified.envelope.binding.reviewer_session_id,
                    event_type="review_recorded",
                    attempt_id=verified.envelope.binding.attempt_id,
                    evidence=(verified.digest, verification_digest),
                    before_commit=validate_before_commit,
                )
    except CandidateError as error:
        raise AcceptanceBlockedError(
            "Candidate changed before the review committed"
        ) from error
    except PlanSourceChangedError as error:
        raise StaleDecisionError(
            "Plan source changed before the review committed"
        ) from error


def record_evaluation(
    artifacts: ArtifactStore,
    state: StateStore,
    workspace: ManagedWorkspace,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    *,
    expected_version: int,
    command_id: str,
    actor: str,
) -> AuditEvent:
    """Persist a fresh evaluation before review, checks, or human response.

    Replacing an evaluation, even with byte-identical candidate content,
    invalidates all responses bound to the earlier evaluation ID. The plan,
    mapped check contracts, and policy are reopened before publication.

    Args:
        artifacts: The private artifact store shared with ``state``.
        state: Durable state and audit-event authority.
        workspace: Managed worktree that must still match the candidate seal.
        binding: Exact run, step, confirmed plan, candidate, and evaluation.
        policy: Authenticated owner and human approver assignments.
        expected_version: State version observed before this operation.
        command_id: Globally unique idempotency key for the transition.
        actor: Trusted runner identity recording the evaluation.

    Returns:
        The atomically committed ``evaluation_started`` event.
    """

    _validate_binding(binding, policy)
    _validate_actor(actor, "evaluation recorder")
    if actor != policy.runner_id:
        raise UnauthorizedDecisionError(
            "Only the configured runner may record an evaluation"
        )
    _require_shared_artifact_store(artifacts, state)
    confirmed, item = _load_plan_item(artifacts, binding)
    _require_policy_owner(policy, confirmed)
    contracts = _load_contracts(artifacts, binding, confirmed)
    _verify_candidate_binding(
        artifacts, workspace, binding, required_uses=("review", "test")
    )
    current_state = _check_run_state(
        state, binding.run_id, expected_version, runner_id=policy.runner_id
    )
    events = state.audit_events(binding.run_id)
    _require_lifecycle_transition_source(events, "evaluation_started")
    _check_unique_evaluation_id(artifacts, events, binding.evaluation_id)
    accepted = _accepted_steps(
        artifacts,
        events,
        binding.plan_digest,
        confirmed,
        runner_id=policy.runner_id,
        run_state=current_state,
    )
    _require_prior_evaluations_terminal(artifacts, events, binding)
    _require_next_step(item, confirmed, accepted)
    document = {
        "format": _EVALUATION_FORMAT,
        "binding": asdict(binding),
        "policy": _policy_document(policy),
    }
    try:
        with candidate_transaction_lock(
            artifacts, binding.candidate_digest, workspace
        ) as recheck_candidate:
            latest_confirmed, latest_item = _load_plan_item(artifacts, binding)
            latest_contracts = _load_contracts(artifacts, binding, latest_confirmed)
            if (
                latest_confirmed.execution_revision != confirmed.execution_revision
                or latest_item != item
                or latest_contracts != contracts
            ):
                raise StaleDecisionError(
                    "Plan or check contracts changed during evaluation"
                )
            with lock_confirmed_plan_source(latest_confirmed) as recheck_plan:
                recheck_candidate()
                recheck_plan()
                digest = artifacts.publish(_json_bytes(document))

                def validate_before_commit() -> None:
                    """Fence evaluation persistence against candidate and plan drift."""
                    try:
                        recheck_candidate()
                    except (CandidateError, OSError, TypeError) as error:
                        raise AcceptanceBlockedError(
                            "Candidate changed before the evaluation committed"
                        ) from error
                    try:
                        recheck_plan()
                    except PlanSourceChangedError as error:
                        raise StaleDecisionError(
                            "Plan source changed before the evaluation committed"
                        ) from error

                return state.transition(
                    binding.run_id,
                    expected_version=expected_version,
                    stage="evaluating",
                    command_id=command_id,
                    actor=actor,
                    event_type="evaluation_started",
                    evidence=(digest,),
                    before_commit=validate_before_commit,
                )
    except CandidateError as error:
        raise AcceptanceBlockedError(
            "Candidate changed before the evaluation committed"
        ) from error
    except PlanSourceChangedError as error:
        raise StaleDecisionError(
            "Plan source changed before the evaluation committed"
        ) from error


def decide_step(
    artifacts: ArtifactStore,
    state: StateStore,
    workspace: ManagedWorkspace,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    *,
    expected_version: int,
    command_id: str,
    action: DecisionAction,
    actor: str,
    cumulative_authority: CumulativeChecksAuthority | None = None,
    runtime_authority: RuntimeReviewAuthority | None = None,
    human_authority: HumanResponseAuthority | None = None,
    criterion_authority: CriterionEvidenceAuthority | None = None,
    review: VerifiedReview | None = None,
    criterion_decisions: tuple[CriterionDecision, ...] = (),
    approvals: tuple[ApprovalDecision, ...] = (),
    owner_override: OwnerOverride | None = None,
    rejection: RejectionFeedback | None = None,
) -> StepDecisionResult:
    """Accept or reject the current evaluated step in one durable transaction.

    Both acceptance paths require current cumulative check evidence, every
    mapped criterion, and every human gate approval. Automatic criterion
    results require a registered evidence authority. Ordinary PASS additionally
    requires a valid clean independent review. Owner acceptance preserves the
    verified review judgment and explicit covered findings as a non-PASS
    outcome. Rejection records feedback against the exact evaluation and
    requires a fresh evaluation before a later response can be accepted.

    A cumulative verifier and runtime review authority must match product
    registrations made only after their qualification. The current product
    registry is empty, so neither acceptance path can pass with test doubles.

    Args:
        artifacts: The exact artifact authority attached to ``state``.
        state: Durable workflow state and audit log.
        workspace: Managed worktree whose current bytes must match the candidate.
        binding: Current evaluation identity previously recorded by the runner.
        policy: Authenticated Owner and current-step approval assignments.
        expected_version: State version observed before checking the decision.
        command_id: Unique idempotency key for the acceptance transaction.
        action: Ordinary PASS, Owner non-PASS acceptance, or human rejection.
        actor: Authenticated runner or human actor recording the response.
        cumulative_authority: Trusted verifier for every applicable current check.
        runtime_authority: Product-qualified verifier for observed reviewer provenance.
        criterion_authority: Product-qualified verifier for automatic criterion evidence.
        review: Latest retained independent review for either accept path.
        criterion_decisions: One current evidenced result per mapped criterion.
        approvals: One current human response per mandatory gate.
        owner_override: Explicit Owner judgment and finding waiver when required.
        rejection: Rationale and repair feedback for the reject path.

    Returns:
        A committed decision artifact reference, audit event, and accepted prefix.

    Raises:
        StaleDecisionError: If the state, evaluation, plan, or response is stale.
        AcceptanceBlockedError: If any required evidence or gate is missing.
        UnauthorizedDecisionError: If actor scope does not match the policy.
    """

    _validate_binding(binding, policy)
    _validate_actor(actor, "decision actor")
    _require_shared_artifact_store(artifacts, state)
    _verify_candidate_binding(
        artifacts, workspace, binding, required_uses=("review", "test")
    )
    if not isinstance(action, str) or action not in {
        "accept_pass",
        "accept_by_owner",
        "reject",
    }:
        raise DecisionError("Unknown step decision action")
    current_state = _check_run_state(
        state, binding.run_id, expected_version, runner_id=policy.runner_id
    )
    events = state.audit_events(binding.run_id)
    transition_event = {
        "accept_pass": "step_accepted_pass",
        "accept_by_owner": "step_accepted_by_owner",
        "reject": "step_rejected",
    }[action]
    _require_lifecycle_transition_source(events, transition_event)
    confirmed, item = _load_plan_item(artifacts, binding)
    _require_policy_owner(policy, confirmed)
    contracts = _load_contracts(artifacts, binding, confirmed)
    _require_current_evaluation(artifacts, events, binding)
    accepted = _accepted_steps(
        artifacts,
        events,
        binding.plan_digest,
        confirmed,
        runner_id=policy.runner_id,
        run_state=current_state,
    )
    _require_next_step(item, confirmed, accepted)
    _require_undecided_evaluation(artifacts, events, binding.evaluation_id)
    if action == "accept_pass" and actor != policy.runner_id:
        raise UnauthorizedDecisionError(
            "Only the configured runner may record ordinary PASS"
        )

    if action == "reject":
        if (
            review is not None
            or owner_override is not None
            or cumulative_authority is not None
            or runtime_authority is not None
            or criterion_authority is not None
            or criterion_decisions
            or approvals
        ):
            raise DecisionError("A rejection cannot carry an acceptance override")
        if rejection is None or rejection.actor != actor:
            raise DecisionError(
                "A rejection requires the responding actor and feedback"
            )
        _validate_rejection(artifacts, policy, binding, rejection)
        human_responses = _human_response_bundle(
            action=action,
            criterion_decisions=(),
            approvals=(),
            owner_override=None,
            rejection=rejection,
        )
        human_attestation_reference = _verify_current_human_responses(
            artifacts,
            binding,
            policy,
            action,
            human_responses,
            human_authority,
        )
        evidence_references = _unique_references(
            (
                rejection.authority_reference,
                *rejection.evidence_references,
                human_attestation_reference,
            )
        )
        document = _decision_document(
            action=action,
            binding=binding,
            actor=actor,
            review_digest=None,
            cumulative_attestation_digest=None,
            criterion_decisions=(),
            approvals=(),
            owner_override=None,
            rejection=rejection,
            human_response_attestation_reference=human_attestation_reference,
            criterion_verifier_id=None,
            criterion_attestation_reference=None,
            evidence_references=evidence_references,
        )
        try:
            with candidate_transaction_lock(
                artifacts, binding.candidate_digest, workspace
            ) as recheck_candidate:
                latest_confirmed, latest_item = _load_plan_item(artifacts, binding)
                latest_contracts = _load_contracts(artifacts, binding, latest_confirmed)
                if (
                    latest_confirmed.execution_revision != confirmed.execution_revision
                    or latest_item != item
                    or latest_contracts != contracts
                ):
                    raise StaleDecisionError(
                        "Plan or check contracts changed during rejection"
                    )
                with lock_confirmed_plan_source(latest_confirmed) as recheck_plan:
                    recheck_candidate()
                    recheck_plan()
                    digest = artifacts.publish(_json_bytes(document))

                    def validate_before_commit() -> None:
                        """Fence rejection against candidate and plan drift."""
                        _verify_persisted_human_responses(
                            artifacts,
                            binding,
                            policy,
                            action,
                            human_responses,
                            human_attestation_reference,
                            evidence_references,
                            human_authority,
                        )
                        try:
                            recheck_candidate()
                        except (CandidateError, OSError, TypeError) as error:
                            raise AcceptanceBlockedError(
                                "Candidate changed before the decision committed"
                            ) from error
                        try:
                            recheck_plan()
                        except PlanSourceChangedError as error:
                            raise StaleDecisionError(
                                "Plan source changed before the decision committed"
                            ) from error

                    event = state.transition(
                        binding.run_id,
                        expected_version=expected_version,
                        stage="fix_required",
                        command_id=command_id,
                        actor=actor,
                        event_type="step_rejected",
                        evidence=(digest, *evidence_references),
                        before_commit=validate_before_commit,
                    )
        except CandidateError as error:
            raise AcceptanceBlockedError(
                "Candidate changed before the decision committed"
            ) from error
        except PlanSourceChangedError as error:
            raise StaleDecisionError(
                "Plan source changed before the decision committed"
            ) from error
        return StepDecisionResult(action, digest, event, accepted)

    if rejection is not None:
        raise DecisionError("An acceptance cannot carry rejection feedback")
    if cumulative_authority is None:
        raise AcceptanceBlockedError("A cumulative-check authority is required")
    if type(review) is not VerifiedReview:
        raise AcceptanceBlockedError("A verified independent review is required")
    verification_digest = _require_latest_review(artifacts, events, binding, review)
    verified_review = _validate_review(
        artifacts, binding, confirmed, policy, review, events
    )
    _verify_persisted_runtime_review(
        artifacts,
        binding,
        verified_review.digest,
        verification_digest,
        runtime_authority,
    )
    required_checks = _required_checks(artifacts, binding, confirmed, accepted)
    cumulative = _verify_cumulative_evidence(
        artifacts,
        workspace,
        cumulative_authority,
        binding,
        accepted,
        required_checks,
    )
    checked_criteria = _validate_criteria(
        artifacts, item, binding, policy, criterion_decisions
    )
    criterion_verifier_id, criterion_attestation_reference = (
        _verify_current_criterion_evidence(
            artifacts,
            binding,
            item,
            checked_criteria,
            criterion_authority,
        )
    )
    checked_approvals = _validate_approvals(artifacts, item, binding, policy, approvals)

    if action == "accept_pass":
        if verified_review.envelope.verdict != "PASS":
            raise AcceptanceBlockedError("Ordinary acceptance requires a PASS review")
        if verified_review.envelope.findings:
            raise AcceptanceBlockedError("Ordinary PASS cannot retain active findings")
        if owner_override is not None:
            raise DecisionError("Ordinary PASS cannot carry an owner override")
        owner_record = None
        event_type = "step_accepted_pass"
    else:
        _validate_owner_override(
            artifacts, policy, binding, verified_review, owner_override, actor
        )
        owner_record = asdict(owner_override)
        event_type = "step_accepted_by_owner"

    human_responses = _human_response_bundle(
        action=action,
        criterion_decisions=checked_criteria,
        approvals=checked_approvals,
        owner_override=owner_override,
        rejection=None,
    )
    human_attestation_reference = _verify_current_human_responses(
        artifacts,
        binding,
        policy,
        action,
        human_responses,
        human_authority,
    )

    try:
        with candidate_transaction_lock(
            artifacts, binding.candidate_digest, workspace
        ) as recheck_candidate:
            latest_confirmed, latest_item = _load_plan_item(artifacts, binding)
            latest_contracts = _load_contracts(artifacts, binding, latest_confirmed)
            if (
                latest_confirmed.execution_revision != confirmed.execution_revision
                or latest_item != item
                or latest_contracts != contracts
            ):
                raise StaleDecisionError(
                    "Plan or check contracts changed during acceptance"
                )
            with lock_confirmed_plan_source(latest_confirmed) as recheck_plan:
                recheck_candidate()
                recheck_plan()
                evidence_references = _unique_references(
                    (
                        verified_review.digest,
                        verification_digest,
                        cumulative.attestation_reference,
                        cumulative.qualification_reference,
                        *(receipt.receipt_digest for receipt in cumulative.receipts),
                        *(
                            (criterion_attestation_reference,)
                            if criterion_attestation_reference is not None
                            else ()
                        ),
                        *(
                            reference
                            for decision in checked_criteria
                            for reference in decision.evidence_references
                        ),
                        *(
                            reference
                            for approval in checked_approvals
                            for reference in (
                                approval.authority_reference,
                                *approval.evidence_references,
                            )
                        ),
                        *(
                            (
                                reference
                                for reference in owner_override.evidence_references
                            )
                            if owner_override is not None
                            else ()
                        ),
                        *(
                            (human_attestation_reference,)
                            if human_attestation_reference is not None
                            else ()
                        ),
                    )
                )
                document = _decision_document(
                    action=action,
                    binding=binding,
                    actor=actor,
                    review_digest=verified_review.digest,
                    cumulative_attestation_digest=cumulative.attestation_reference,
                    criterion_decisions=checked_criteria,
                    approvals=checked_approvals,
                    owner_override=owner_record,
                    rejection=None,
                    human_response_attestation_reference=human_attestation_reference,
                    criterion_verifier_id=criterion_verifier_id,
                    criterion_attestation_reference=criterion_attestation_reference,
                    evidence_references=evidence_references,
                )
                digest = artifacts.publish(_json_bytes(document))

                def validate_before_commit() -> None:
                    """Repeat authority and source checks in the write transaction."""
                    _verify_persisted_runtime_review(
                        artifacts,
                        binding,
                        verified_review.digest,
                        verification_digest,
                        runtime_authority,
                    )
                    _verify_persisted_cumulative_evidence(
                        artifacts,
                        binding,
                        accepted,
                        required_checks,
                        cumulative,
                        cumulative_authority,
                        tuple(evidence_references),
                    )
                    _verify_persisted_criterion_evidence(
                        artifacts,
                        binding,
                        item,
                        tuple(asdict(value) for value in checked_criteria),
                        criterion_verifier_id,
                        criterion_attestation_reference,
                        tuple(evidence_references),
                        criterion_authority,
                    )
                    _verify_persisted_human_responses(
                        artifacts,
                        binding,
                        policy,
                        action,
                        human_responses,
                        human_attestation_reference,
                        tuple(evidence_references),
                        human_authority,
                    )
                    try:
                        recheck_candidate()
                    except (CandidateError, OSError, TypeError) as error:
                        raise AcceptanceBlockedError(
                            "Candidate changed before the decision committed"
                        ) from error
                    try:
                        recheck_plan()
                    except PlanSourceChangedError as error:
                        raise StaleDecisionError(
                            "Plan source changed before the decision committed"
                        ) from error

                event = state.transition(
                    binding.run_id,
                    expected_version=expected_version,
                    stage="step_accepted",
                    command_id=command_id,
                    actor=actor,
                    event_type=event_type,
                    evidence=(digest, *evidence_references),
                    before_commit=validate_before_commit,
                )
    except CandidateError as error:
        raise AcceptanceBlockedError(
            "Candidate changed before the decision committed"
        ) from error
    except PlanSourceChangedError as error:
        raise StaleDecisionError(
            "Plan source changed before the decision committed"
        ) from error
    return StepDecisionResult(action, digest, event, (*accepted, binding.step_id))


def _human_response_bundle(
    *,
    action: DecisionAction,
    criterion_decisions: tuple[CriterionDecision, ...],
    approvals: tuple[ApprovalDecision, ...],
    owner_override: OwnerOverride | None,
    rejection: RejectionFeedback | None,
) -> tuple[dict[str, object], ...]:
    """Build the stable, ordered set of human responses for one decision."""

    if action == "reject":
        if rejection is None:
            return ()
        return ({"kind": "rejection", "response": asdict(rejection)},)

    responses = [
        {"kind": "owner_criterion", "response": asdict(decision)}
        for decision in criterion_decisions
        if decision.method == "owner"
    ]
    responses.extend(
        {"kind": "approval", "response": asdict(approval)} for approval in approvals
    )
    if owner_override is not None:
        responses.append({"kind": "owner_override", "response": asdict(owner_override)})
    return tuple(responses)


def _human_response_bundle_from_document(
    action: DecisionAction,
    document: dict[str, object],
) -> tuple[dict[str, object], ...]:
    """Rebuild the ordered human-response set from a retained decision record."""

    if action == "reject":
        rejection = document.get("rejection")
        if not isinstance(rejection, dict):
            return ()
        return ({"kind": "rejection", "response": rejection},)

    criterion_rows = document.get("criterion_decisions")
    approval_rows = document.get("approvals")
    override = document.get("owner_override")
    responses: list[dict[str, object]] = []
    if isinstance(criterion_rows, list):
        responses.extend(
            {"kind": "owner_criterion", "response": row}
            for row in criterion_rows
            if isinstance(row, dict) and row.get("method") == "owner"
        )
    if isinstance(approval_rows, list):
        responses.extend(
            {"kind": "approval", "response": row}
            for row in approval_rows
            if isinstance(row, dict)
        )
    if isinstance(override, dict):
        responses.append({"kind": "owner_override", "response": override})
    return tuple(responses)


def _registered_human_response_authority(
    policy: AcceptancePolicy,
    authority: HumanResponseAuthority | None,
) -> HumanResponseAuthority:
    """Return the exact project-registered authority or fail closed."""

    identity = policy.human_authority_id
    registered = _REGISTERED_HUMAN_RESPONSE_AUTHORITIES.get(identity)
    if registered is None or getattr(registered, "identity", None) != identity:
        raise AcceptanceBlockedError(
            "No registered human-response authority is available"
        )
    if authority is not None and authority is not registered:
        raise AcceptanceBlockedError(
            "The supplied human-response authority is not the registered instance"
        )
    return registered  # type: ignore[return-value]


def _verify_current_human_responses(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    action: DecisionAction,
    responses: tuple[dict[str, object], ...],
    authority: HumanResponseAuthority | None,
) -> str | None:
    """Authenticate current human responses and retain their authority receipt."""

    if not responses:
        return None
    registered = _registered_human_response_authority(policy, authority)
    try:
        reference = registered.verify_current_responses(
            artifacts, binding, policy, action, responses
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Human response could not be authenticated"
        ) from error
    if not isinstance(reference, str) or not _DIGEST_RE.fullmatch(reference):
        raise AcceptanceBlockedError(
            "Human-response authority returned an invalid attestation"
        )
    try:
        artifacts.verify(reference)
    except Exception as error:
        raise AcceptanceBlockedError(
            "Human-response authority attestation is unavailable"
        ) from error
    return _publish_bound_authority_attestation(
        artifacts,
        envelope_format=_HUMAN_RESPONSE_ENVELOPE_FORMAT,
        authority_id=registered.identity,
        binding=binding,
        claims={
            "action": action,
            "policy_digest": policy.digest,
            "responses": responses,
        },
        source_attestation_reference=reference,
    )


def _verify_persisted_human_responses(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    action: DecisionAction,
    responses: tuple[dict[str, object], ...],
    attestation_reference: str | None,
    evidence_references: tuple[str, ...],
    authority: HumanResponseAuthority | None = None,
) -> None:
    """Revalidate human responses during commit or historical replay."""

    if not responses:
        if attestation_reference is not None:
            raise DecisionError("Decision has an unexpected human-response attestation")
        return
    if (
        not isinstance(attestation_reference, str)
        or not _DIGEST_RE.fullmatch(attestation_reference)
        or attestation_reference not in evidence_references
    ):
        raise AcceptanceBlockedError(
            "Decision omits its registered human-response attestation"
        )
    source_reference = _validate_bound_authority_attestation(
        artifacts,
        attestation_reference,
        envelope_format=_HUMAN_RESPONSE_ENVELOPE_FORMAT,
        authority_id=policy.human_authority_id,
        binding=binding,
        claims={
            "action": action,
            "policy_digest": policy.digest,
            "responses": responses,
        },
    )
    registered = _registered_human_response_authority(policy, authority)
    try:
        persisted = registered.verify_persisted_responses(
            artifacts,
            binding,
            policy,
            action,
            responses,
            source_reference,
            _unique_references((*evidence_references, source_reference)),
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Human-response attestation could not be revalidated"
        ) from error
    if persisted is not True:
        raise AcceptanceBlockedError(
            "Human-response authority rejected the retained response"
        )


def _validate_binding(binding: EvaluationBinding, policy: AcceptancePolicy) -> None:
    """Reject malformed scope and ensure the policy digest is current."""

    if not isinstance(policy, AcceptancePolicy):
        raise DecisionError("A binding and authenticated policy are required")
    _validate_evaluation_binding(binding)
    _validate_actor(policy.owner_id, "owner ID")
    _validate_actor(policy.runner_id, "runner ID")
    _validate_actor(policy.human_authority_id, "human authority ID")
    if not isinstance(policy.approval_requirements, tuple):
        raise DecisionError("Approval requirements must be an immutable tuple")
    _validate_actor(policy.reviewer_profile_id, "reviewer profile ID")
    if (
        type(policy.reviewer_profile_version) is not int
        or policy.reviewer_profile_version < 1
    ):
        raise DecisionError("Reviewer profile version must be a positive integer")
    gate_ids: set[str] = set()
    for requirement in policy.approval_requirements:
        if not isinstance(requirement, ApprovalRequirement):
            raise DecisionError("Invalid approval requirement")
        _validate_actor(requirement.gate_id, "gate ID")
        _validate_actor(requirement.approver_id, "approver ID")
        if requirement.gate_id in gate_ids:
            raise DecisionError("Duplicate required approval gate")
        gate_ids.add(requirement.gate_id)
    if binding.policy_digest != policy.digest:
        raise StaleDecisionError("The decision policy differs from the evaluation")


def _validate_evaluation_binding(binding: EvaluationBinding) -> None:
    """Validate all stable fields in an evaluation identity tuple."""

    if not isinstance(binding, EvaluationBinding):
        raise DecisionError("A binding and authenticated policy are required")
    for name in ("run_id", "step_id", "evaluation_id"):
        _validate_actor(getattr(binding, name), name)
    for name in (
        "plan_digest",
        "check_contract_digest",
        "candidate_digest",
        "execution_revision",
        "workspace_identity_digest",
    ):
        _validate_digest(getattr(binding, name), name)
    _validate_digest(binding.policy_digest, "decision policy digest")


def _validate_actor(value: object, label: str) -> None:
    """Require a bounded nonempty identity string."""

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 512
        or "\x00" in value
    ):
        raise DecisionError(f"Invalid {label}")


def _validate_text(value: object, label: str) -> None:
    """Require bounded, nonempty evidence text without identity-size limits."""

    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 32_768
        or "\x00" in value
    ):
        raise DecisionError(f"Invalid {label}")


def _validate_digest(value: object, label: str) -> None:
    """Require a lowercase SHA-256 reference."""

    if not isinstance(value, str) or not _DIGEST_RE.fullmatch(value):
        raise DecisionError(f"Invalid {label}")


def _check_run_state(
    state: StateStore,
    run_id: str,
    expected_version: int,
    *,
    runner_id: str,
) -> RunState:
    """Require a valid active run and runner-bound resume lineage.

    Every active ``run_resumed`` event must immediately follow a held state and
    be attributed to the runner recorded in the decision policy. The state
    store additionally limits active resume transitions to ``resume_run``.
    """

    try:
        current = state.get_state(run_id)
    except RunLifecycleConflictError as error:
        raise StaleDecisionError(
            "Run lifecycle contains a noncanonical current stage"
        ) from error
    if current is None:
        raise StaleDecisionError("A step decision requires an existing run")
    if expected_version != current.version:
        raise StaleDecisionError("Workflow state changed before the decision")
    events = state.audit_events(run_id)
    _validate_decision_lifecycle(events, run_id, runner_id, run_state=current)
    if current.ended or current.ended_at is not None or not current.resumable:
        raise StaleDecisionError("An ended workflow cannot accept a step decision")
    if current.stage != current.stage.strip().lower():
        raise StaleDecisionError("Run lifecycle current stage is not canonical")
    if current.stage not in _ACTIVE_RUN_STAGES:
        raise StaleDecisionError(
            "A paused or held workflow cannot accept a step decision"
        )
    if events[-1].version != current.version or events[-1].stage != current.stage:
        raise StaleDecisionError("Run lifecycle is missing, repeated or inconsistent")
    held_versions = tuple(
        event.version for event in events if event.stage in _HELD_RUN_STAGES
    )
    if held_versions and not any(
        event.event_type == "run_resumed"
        and event.version > held_versions[-1]
        and event.stage in _ACTIVE_RUN_STAGES
        for event in events
    ):
        raise StaleDecisionError(
            "A held workflow requires a durable active resume transition"
        )
    return current


def _validate_decision_lifecycle(
    events: tuple[AuditEvent, ...],
    run_id: str,
    runner_id: str,
    *,
    run_state: RunState | None = None,
) -> None:
    """Validate the complete event vocabulary and transition order for decisions.

    StateStore also serves raw-evidence and lifecycle APIs that use other
    event types. Step decisions accept only the bounded IP-06B event protocol,
    so an unrelated or unknown state event cannot manufacture an eligible
    evaluation stage.
    """
    if (
        not events
        or tuple(event.version for event in events) != tuple(range(1, len(events) + 1))
        or any(event.run_id != run_id for event in events)
    ):
        raise StaleDecisionError("Run lifecycle is missing or inconsistent")
    now = datetime.now(UTC)
    for event in events:
        try:
            timestamp = parse_utc_timestamp(event.timestamp)
        except InvalidRunEndTimeError as error:
            raise StaleDecisionError(
                f"Lifecycle event {event.event_type!r} has an invalid timestamp"
            ) from error
        if (
            not isinstance(event.timestamp, str)
            or event.timestamp != timestamp.isoformat()
            or timestamp > now
        ):
            raise StaleDecisionError(
                f"Lifecycle event {event.event_type!r} must have a canonical, "
                "non-future UTC timestamp"
            )
    if any(
        not isinstance(event.stage, str)
        or not event.stage
        or event.stage != event.stage.strip().lower()
        for event in events
    ):
        raise StaleDecisionError(
            "Run lifecycle stages must be canonical lowercase strings"
        )

    first = events[0]
    if (
        first.event_type != "run_started"
        or first.stage != "ready"
        or first.version != 1
        or sum(event.event_type == "run_started" for event in events) != 1
    ):
        raise StaleDecisionError("Run lifecycle is missing, repeated or inconsistent")
    if first.actor != runner_id:
        raise UnauthorizedDecisionError(
            "The run_started event must be recorded by the configured runner"
        )
    if run_state is not None and (
        run_state.version != len(events)
        or events[-1].version != run_state.version
        or events[-1].stage != run_state.stage
    ):
        raise StaleDecisionError("Run lifecycle history differs from current state")

    previous_stage = first.stage
    held_checkpoint_stage: str | None = None
    for event in events[1:]:
        stage = event.stage
        if event.event_type == "run_ended":
            if event.version != len(events):
                raise StaleDecisionError("A run_ended event must be the final event")
            if stage not in _TERMINAL_RUN_STAGES:
                raise StaleDecisionError(
                    "A run_ended event must use a canonical terminal stage"
                )
            _validate_actor(event.actor, "run end actor")
            if event.actor != runner_id:
                raise UnauthorizedDecisionError(
                    "A run_ended event must use the configured runner"
                )
            previous_stage = stage
            continue
        if event.event_type == "run_resumed":
            if stage in _HELD_RUN_STAGES:
                if event.actor != runner_id:
                    raise UnauthorizedDecisionError(
                        "A held checkpoint must be recorded by the configured runner"
                    )
                if previous_stage in _ACTIVE_RUN_STAGES:
                    held_checkpoint_stage = previous_stage
                elif (
                    previous_stage not in _HELD_RUN_STAGES
                    or held_checkpoint_stage is None
                ):
                    raise StaleDecisionError(
                        "A held checkpoint must follow an active or held stage"
                    )
            elif stage in _ACTIVE_RUN_STAGES:
                if previous_stage not in _HELD_RUN_STAGES:
                    raise StaleDecisionError(
                        "An active resume must immediately follow a held lifecycle state"
                    )
                if event.actor != runner_id:
                    raise UnauthorizedDecisionError(
                        "An active resume must be recorded by the configured runner"
                    )
                if stage != held_checkpoint_stage:
                    raise StaleDecisionError(
                        "Resume target does not match the persisted held checkpoint"
                    )
                held_checkpoint_stage = None
            else:
                raise StaleDecisionError(
                    "A resume event has an unsupported lifecycle stage"
                )
            previous_stage = stage
            continue

        transition = _DECISION_LIFECYCLE_TRANSITIONS.get(event.event_type)
        if transition is None:
            raise StaleDecisionError(
                f"Run lifecycle contains unsupported event {event.event_type!r}"
            )
        if event.event_type == "evaluation_started" and event.actor != runner_id:
            raise UnauthorizedDecisionError(
                "An evaluation must be recorded by the configured runner"
            )
        if (
            event.event_type
            in {
                "coder_attempt_started",
                "coder_handback",
                "coder_handback_reused",
                "self_review_clear",
                "self_review_findings",
                "checks_passed",
                "checks_failed",
                "plan_final_checks_passed",
                "plan_final_checks_failed",
                "repair_context_saved",
                "handover_confirmed",
                "coder_dispute_submitted",
                "dispute_review_recorded",
            }
            and event.actor != runner_id
        ):
            raise UnauthorizedDecisionError(
                "Runner lifecycle events must be recorded by the configured runner"
            )
        expected_stage, allowed_sources = transition
        if stage != expected_stage or previous_stage not in allowed_sources:
            raise StaleDecisionError(
                f"Run lifecycle event {event.event_type!r} is invalid after "
                f"stage {previous_stage!r} or targets {stage!r}"
            )
        previous_stage = stage

    if run_state is not None:
        latest = events[-1]
        if run_state.ended:
            try:
                state_end = (
                    parse_utc_timestamp(run_state.ended_at)
                    if run_state.ended_at is not None
                    else None
                )
            except InvalidRunEndTimeError as error:
                raise StaleDecisionError(
                    "Authoritative run end time is invalid"
                ) from error
            if (
                state_end is None
                or state_end > datetime.now(UTC)
                or latest.event_type != "run_ended"
                or latest.stage not in _TERMINAL_RUN_STAGES
                or latest.timestamp != state_end.isoformat()
                or run_state.ended_at != state_end.isoformat()
            ):
                raise StaleDecisionError(
                    "run_ended audit timestamp differs from authoritative run state"
                )
        elif run_state.ended_at is not None or latest.event_type == "run_ended":
            raise StaleDecisionError(
                "Active run state contradicts its terminal audit history"
            )


def _require_shared_artifact_store(artifacts: ArtifactStore, state: StateStore) -> None:
    """Require records to use the artifact authority audited by the state DB."""

    if artifacts is not state.artifacts:
        raise DecisionError("Decision artifacts must use the StateStore authority")


def _verify_candidate_binding(
    artifacts: ArtifactStore,
    workspace: ManagedWorkspace,
    binding: EvaluationBinding,
    *,
    required_uses: tuple[str, ...],
) -> CandidateSeal:
    """Verify the exact sealed candidate, current workspace and allowed uses."""

    if workspace_identity_digest(workspace) != binding.workspace_identity_digest:
        raise AcceptanceBlockedError(
            "Candidate evaluation belongs to a different managed workspace"
        )

    try:
        seal = verify_candidate(artifacts, binding.candidate_digest, workspace)
    except (CandidateError, OSError, TypeError) as error:
        raise AcceptanceBlockedError(
            "The evaluated candidate seal or current workspace cannot be verified"
        ) from error
    if seal.workspace_identity_digest != binding.workspace_identity_digest or not set(
        required_uses
    ).issubset(seal.authorized_uses):
        raise AcceptanceBlockedError(
            "Candidate seal identity or authorization is invalid"
        )
    return seal


def _capture_runtime_review(
    artifacts: ArtifactStore,
    workspace: ManagedWorkspace,
    binding: EvaluationBinding,
    review: VerifiedReview,
    authority: RuntimeReviewAuthority | None,
) -> str:
    """Capture an authority-verified, retained runtime review observation."""

    if (
        review.evidence_kind != "observed_runtime"
        or review.envelope.source != "runtime"
    ):
        raise AcceptanceBlockedError(
            "Synthetic review evidence cannot authorize a step decision"
        )
    if authority is None:
        raise AcceptanceBlockedError(
            "No runtime review provenance authority is registered"
        )
    identity = getattr(authority, "identity", None)
    if (
        not isinstance(identity, str)
        or not identity.strip()
        or _REGISTERED_RUNTIME_REVIEW_AUTHORITIES.get(identity) is not authority
    ):
        raise AcceptanceBlockedError(
            "Runtime review authority is not product-qualified"
        )
    try:
        source_reference = authority.verify_review(
            artifacts, workspace, binding, review
        )
    except Exception as error:
        raise AcceptanceBlockedError(
            "Observed reviewer process and session provenance could not be verified"
        ) from error
    if not isinstance(source_reference, str) or not _DIGEST_RE.fullmatch(
        source_reference
    ):
        raise AcceptanceBlockedError(
            "Runtime review authority returned no retained source evidence"
        )
    try:
        artifacts.verify(source_reference)
    except Exception as error:
        raise AcceptanceBlockedError(
            "Runtime review source evidence is unavailable"
        ) from error
    verification = {
        "format": _RUNTIME_REVIEW_VERIFICATION_FORMAT,
        "authority_id": identity,
        "binding": asdict(binding),
        "review_digest": review.digest,
        "source_evidence_reference": source_reference,
    }
    return artifacts.publish(_json_bytes(verification))


def validate_persisted_runtime_review_provenance(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    review_digest: str,
    verification_digest: str,
) -> dict[str, object]:
    """Validate the retained runtime-review provenance envelope offline.

    This verifies the immutable linkage recorded at acceptance without
    requiring the runtime review authority to be registered again. It does
    not independently authenticate the original process observation; that
    verification occurs before the review is accepted and is retained in the
    audit event. Local administrator tampering is outside this evidence
    contract.
    """
    document = _record_document(
        artifacts,
        verification_digest,
        expected_format=_RUNTIME_REVIEW_VERIFICATION_FORMAT,
        expected_fields=_RUNTIME_REVIEW_VERIFICATION_FIELDS,
    )
    authority_id = document.get("authority_id")
    source_reference = document.get("source_evidence_reference")
    if (
        document.get("binding") != asdict(binding)
        or document.get("review_digest") != review_digest
        or not isinstance(authority_id, str)
        or not authority_id.strip()
        or "\x00" in authority_id
        or not isinstance(source_reference, str)
        or not _DIGEST_RE.fullmatch(source_reference)
    ):
        raise DecisionError("Runtime review provenance record is stale or malformed")
    envelope = _read_stored_review(artifacts, review_digest)
    review_binding = envelope.binding
    if (
        envelope.source != "runtime"
        or review_binding.run_id != binding.run_id
        or review_binding.step_id != binding.step_id
        or review_binding.plan_digest != binding.plan_digest
        or review_binding.candidate_digest != binding.candidate_digest
        or review_binding.evaluation_id != binding.evaluation_id
    ):
        raise DecisionError(
            "Persisted runtime review differs from its evaluation binding"
        )
    try:
        artifacts.verify(source_reference)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise DecisionError("Runtime review source evidence is unavailable") from error
    return document


def _verify_persisted_runtime_review(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    review_digest: str,
    verification_digest: str,
    expected_authority: RuntimeReviewAuthority | None = None,
) -> None:
    """Revalidate a saved runtime provenance record through its exact authority."""

    document = validate_persisted_runtime_review_provenance(
        artifacts, binding, review_digest, verification_digest
    )
    authority_id = document["authority_id"]
    source_reference = document["source_evidence_reference"]
    authority = _REGISTERED_RUNTIME_REVIEW_AUTHORITIES.get(authority_id)
    if (
        authority is None
        or getattr(authority, "identity", None) != authority_id
        or (expected_authority is not None and expected_authority is not authority)
    ):
        raise AcceptanceBlockedError(
            "Runtime review provenance authority is not registered for replay"
        )
    try:
        envelope = _read_stored_review(artifacts, review_digest)
        verified = authority.verify_persisted_review(
            artifacts, binding, envelope, source_reference
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Persisted runtime review provenance could not be verified"
        ) from error
    if verified is not True:
        raise AcceptanceBlockedError(
            "Persisted runtime review provenance did not match its authority"
        )


def _load_plan_item(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    *,
    preserve_plan_drift: bool = False,
) -> tuple[ConfirmedPlan, PlanItem]:
    """Reopen the approved plan and locate the exact dispatchable step."""

    try:
        confirmed = load_confirmed_plan(artifacts, binding.plan_digest)
        if confirmed.execution_revision != binding.execution_revision:
            raise StaleDecisionError("Plan execution revision changed")
        item = confirmed.mapping.item(binding.step_id)
        if not item.dispatchable:
            raise DecisionError("The requested plan item is not dispatchable")
        return confirmed, item
    except StaleDecisionError:
        raise
    except PlanReconciliationRequired as error:
        if preserve_plan_drift:
            raise
        raise StaleDecisionError(
            "Confirmed plan requires owner reconciliation"
        ) from error
    except (KeyError, OSError, ValueError, TypeError) as error:
        raise DecisionError("The confirmed plan or step is unavailable") from error


def _is_plan_digest_in_presentation_lineage(
    artifacts: ArtifactStore,
    confirmed: ConfirmedPlan,
    plan_digest: str,
) -> bool:
    """Return whether a plan artifact is an ancestor of this same execution.

    Presentation-only carry-forward records retain the approved execution
    revision and link to the previous record. Decisions and contracts may stay
    bound to an earlier record in that chain, but never across a new execution
    revision or an unrelated plan confirmation.
    """

    current = confirmed
    seen: set[str] = set()
    while True:
        if current.execution_revision != confirmed.execution_revision:
            return False
        if current.artifact_digest == plan_digest:
            return True
        previous_digest = current.previous_record_digest
        if previous_digest is None or previous_digest in seen:
            return False
        seen.add(previous_digest)
        try:
            current = load_confirmed_plan_record(artifacts, previous_digest)
        except (OSError, TypeError, ValueError) as error:
            raise DecisionError(
                "Confirmed plan presentation history is unavailable"
            ) from error


def _load_contracts(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
) -> tuple[CheckContractSource, ...]:
    """Reopen check contracts bound to this plan's execution revision."""

    try:
        plan_digest, contracts = load_check_contracts(
            artifacts, binding.check_contract_digest
        )
    except Exception as error:
        raise DecisionError("Confirmed check contracts are unavailable") from error
    if not _is_plan_digest_in_presentation_lineage(
        artifacts, confirmed, plan_digest
    ) or not _is_plan_digest_in_presentation_lineage(
        artifacts, confirmed, binding.plan_digest
    ):
        raise StaleDecisionError(
            "Check contracts and evaluation belong to another plan revision"
        )
    if confirmed.execution_revision != binding.execution_revision:
        raise StaleDecisionError("Check contract execution revision is stale")
    return contracts


def _require_policy_owner(policy: AcceptancePolicy, confirmed: ConfirmedPlan) -> None:
    """Bind the configured Owner to the identity that confirmed the plan."""

    if policy.owner_id != confirmed.confirmed_by:
        raise UnauthorizedDecisionError(
            "Decision policy Owner differs from the confirmed plan Owner"
        )


def _require_next_step(
    item: PlanItem, confirmed: ConfirmedPlan, accepted: tuple[str, ...]
) -> None:
    """Require decisions to follow the plan's source-ordered prefix."""

    ordered = tuple(value.id for value in confirmed.mapping.dispatchable_items)
    if accepted != ordered[: len(accepted)] or len(accepted) >= len(ordered):
        raise StaleDecisionError("Accepted history is not a valid plan prefix")
    if ordered[len(accepted)] != item.id:
        raise StaleDecisionError("The requested step is not the next unresolved step")


def _require_history_next_step(
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    accepted: tuple[str, ...],
) -> None:
    """Apply the live source-order gate to an evaluation or terminal record."""

    try:
        item = confirmed.mapping.item(binding.step_id)
    except KeyError as error:
        raise DecisionError(
            "Decision history refers to a step outside the confirmed plan"
        ) from error
    _require_next_step(item, confirmed, accepted)


def _record_document(
    artifacts: ArtifactStore,
    digest: str,
    *,
    expected_format: str,
    expected_fields: frozenset[str],
) -> dict[str, object]:
    """Read canonical JSON from a content-addressed record."""

    try:
        raw = artifacts.read(digest)
        document = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError) as error:
        raise DecisionError("A decision evidence record is invalid") from error
    if not isinstance(document, dict) or _json_bytes(document) != raw:
        raise DecisionError("A decision evidence record is noncanonical or malformed")
    if (
        expected_format == _RECORD_FORMAT
        and document.get("format") == "peach-step-decision-2"
        and set(document) == _LEGACY_DECISION_FIELDS
    ):
        # Preserve replay of pre-authority Owner decisions. Legacy automatic
        # criteria have no verifiable attestation and fail closed below.
        document = {
            **document,
            "criterion_verifier_id": None,
            "criterion_attestation_reference": None,
        }
        return document
    if set(document) != expected_fields or document.get("format") != expected_format:
        raise DecisionError("A decision evidence record is noncanonical or malformed")
    return document


def _canonical_json_value(value: object) -> object:
    """Normalize JSON-compatible values to the stored list/object form."""
    return json.loads(_json_bytes(value).decode("utf-8"))


def _publish_bound_authority_attestation(
    artifacts: ArtifactStore,
    *,
    envelope_format: str,
    authority_id: str,
    binding: EvaluationBinding,
    claims: Mapping[str, object],
    source_attestation_reference: str,
) -> str:
    """Bind opaque authority evidence to the exact PEACH decision context."""
    if not isinstance(source_attestation_reference, str) or not _DIGEST_RE.fullmatch(
        source_attestation_reference
    ):
        raise AcceptanceBlockedError("Authority returned an invalid attestation")
    try:
        artifacts.verify(source_attestation_reference)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise AcceptanceBlockedError("Authority attestation is unavailable") from error
    document = {
        "format": envelope_format,
        "authority_id": authority_id,
        "binding": asdict(binding),
        "source_attestation_reference": source_attestation_reference,
        "claims": _canonical_json_value(dict(claims)),
    }
    try:
        return artifacts.publish(_json_bytes(document))
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise AcceptanceBlockedError(
            "Bound authority attestation could not be retained"
        ) from error


def _validate_bound_authority_attestation(
    artifacts: ArtifactStore,
    reference: str,
    *,
    envelope_format: str,
    authority_id: str,
    binding: EvaluationBinding,
    claims: Mapping[str, object],
) -> str:
    """Validate an offline authority envelope and return its source receipt."""
    if not isinstance(authority_id, str) or not authority_id.strip():
        raise AcceptanceBlockedError("Decision has no authority identity")
    try:
        document = _record_document(
            artifacts,
            reference,
            expected_format=envelope_format,
            expected_fields=frozenset(
                {
                    "format",
                    "authority_id",
                    "binding",
                    "source_attestation_reference",
                    "claims",
                }
            ),
        )
    except DecisionError as error:
        raise AcceptanceBlockedError(
            "Authority attestation envelope is invalid"
        ) from error
    source_reference = document.get("source_attestation_reference")
    if (
        document.get("authority_id") != authority_id
        or document.get("binding") != asdict(binding)
        or document.get("claims") != _canonical_json_value(dict(claims))
        or not isinstance(source_reference, str)
        or not _DIGEST_RE.fullmatch(source_reference)
    ):
        raise AcceptanceBlockedError(
            "Authority attestation is not bound to the persisted decision"
        )
    try:
        artifacts.verify(source_reference)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise AcceptanceBlockedError(
            "Authority source attestation is unavailable"
        ) from error
    return source_reference


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate keys while decoding a persisted record."""

    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    """Reject non-standard JSON numeric constants."""

    raise ValueError(f"Invalid JSON constant: {value}")


def _evaluation_binding(
    artifacts: ArtifactStore, event: AuditEvent
) -> EvaluationBinding:
    """Decode one exact evaluation event and its immutable binding."""

    if (
        event.event_type != "evaluation_started"
        or event.stage != "evaluating"
        or len(event.evidence) != 1
    ):
        raise DecisionError("Malformed evaluation audit event")
    document = _record_document(
        artifacts,
        event.evidence[0],
        expected_format=_EVALUATION_FORMAT,
        expected_fields=_EVALUATION_FIELDS,
    )
    raw_binding = document["binding"]
    if not isinstance(raw_binding, dict) or set(raw_binding) != set(
        EvaluationBinding.__dataclass_fields__
    ):
        raise DecisionError("Malformed evaluation binding")
    try:
        binding = EvaluationBinding(**raw_binding)
    except TypeError as error:
        raise DecisionError("Malformed evaluation binding") from error
    policy = _decode_policy(document["policy"])
    try:
        _validate_binding(binding, policy)
    except DecisionError as error:
        raise DecisionError("Evaluation binding and saved policy disagree") from error
    if (
        binding.run_id != event.run_id
        or not binding.evaluation_id
        or event.actor != policy.runner_id
    ):
        raise DecisionError("Evaluation event does not match its binding")
    return binding


def _policy_document(policy: AcceptancePolicy) -> dict[str, object]:
    """Return the canonical representation retained with an evaluation."""

    return {
        "owner_id": policy.owner_id,
        "runner_id": policy.runner_id,
        "reviewer_profile_id": policy.reviewer_profile_id,
        "reviewer_profile_version": policy.reviewer_profile_version,
        "human_authority_id": policy.human_authority_id,
        "approval_requirements": [
            asdict(requirement) for requirement in policy.approval_requirements
        ],
    }


def _decode_policy(value: object) -> AcceptancePolicy:
    """Decode and validate a policy from its immutable evaluation record."""

    if not isinstance(value, dict) or set(value) != _POLICY_FIELDS:
        raise DecisionError("Malformed evaluation policy")
    rows = value["approval_requirements"]
    if not isinstance(rows, list):
        raise DecisionError("Malformed evaluation approval policy")
    requirements = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"gate_id", "approver_id"}:
            raise DecisionError("Malformed evaluation approval policy")
        try:
            requirements.append(ApprovalRequirement(**row))
        except TypeError as error:
            raise DecisionError("Malformed evaluation approval policy") from error
    try:
        policy = AcceptancePolicy(
            owner_id=value["owner_id"],
            runner_id=value["runner_id"],
            reviewer_profile_id=value["reviewer_profile_id"],
            reviewer_profile_version=value["reviewer_profile_version"],
            human_authority_id=value["human_authority_id"],
            approval_requirements=tuple(requirements),
        )
    except TypeError as error:
        raise DecisionError("Malformed evaluation policy") from error
    _validate_actor(policy.owner_id, "owner ID")
    _validate_actor(policy.runner_id, "runner ID")
    _validate_actor(policy.human_authority_id, "human authority ID")
    _validate_actor(policy.reviewer_profile_id, "reviewer profile ID")
    if (
        type(policy.reviewer_profile_version) is not int
        or policy.reviewer_profile_version < 1
    ):
        raise DecisionError("Malformed evaluation reviewer profile version")
    for requirement in policy.approval_requirements:
        _validate_actor(requirement.gate_id, "gate ID")
        _validate_actor(requirement.approver_id, "approver ID")
    if len({item.gate_id for item in policy.approval_requirements}) != len(
        policy.approval_requirements
    ):
        raise DecisionError("Duplicate evaluation approval gates")
    return policy


def _evaluation_policy(artifacts: ArtifactStore, event: AuditEvent) -> AcceptancePolicy:
    """Load the exact authenticated policy saved for one evaluation event."""

    if (
        event.event_type != "evaluation_started"
        or event.stage != "evaluating"
        or len(event.evidence) != 1
    ):
        raise DecisionError("Malformed evaluation audit event")
    document = _record_document(
        artifacts,
        event.evidence[0],
        expected_format=_EVALUATION_FORMAT,
        expected_fields=_EVALUATION_FIELDS,
    )
    binding = _evaluation_binding(artifacts, event)
    policy = _decode_policy(document["policy"])
    _validate_binding(binding, policy)
    return policy


def _recorded_review_digests(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    *,
    exclude_digest: str | None = None,
) -> tuple[str, ...]:
    """Read ordered reviews for the same step and execution presentation lineage."""

    digests: list[str] = []
    for event in events:
        if event.event_type != "review_recorded":
            continue
        if event.stage != "reviewed" or len(event.evidence) != 2:
            raise DecisionError("Malformed review audit event")
        try:
            envelope = _decode_envelope(artifacts.read(event.evidence[0]))
        except Exception as error:
            raise DecisionError("A recorded review artifact is invalid") from error
        review_binding = envelope.binding
        if (
            event.run_id != review_binding.run_id
            or event.actor != review_binding.reviewer_session_id
            or event.attempt_id != review_binding.attempt_id
        ):
            raise DecisionError("Review audit event does not match its envelope")
        if (
            review_binding.run_id == binding.run_id
            and review_binding.step_id == binding.step_id
        ):
            if not _is_plan_digest_in_presentation_lineage(
                artifacts, confirmed, review_binding.plan_digest
            ):
                raise StaleDecisionError(
                    "Review history contains an unrelated confirmed plan"
                )
            digest = event.evidence[0]
            if digest in digests:
                raise DecisionError("Review audit history repeats an artifact")
            if digest != exclude_digest:
                digests.append(digest)
    return tuple(digests)


def _check_unique_evaluation_id(
    artifacts: ArtifactStore, events: tuple[AuditEvent, ...], evaluation_id: str
) -> None:
    """Prevent evaluation ID reuse anywhere in a run's durable history."""

    for event in events:
        if event.event_type == "evaluation_started":
            existing = _evaluation_binding(artifacts, event)
            if existing.evaluation_id == evaluation_id:
                raise StaleDecisionError("Evaluation IDs must be unique per run")


def _require_current_evaluation(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    binding: EvaluationBinding,
) -> None:
    """Require this decision to use the latest persisted evaluation."""

    current: EvaluationBinding | None = None
    for event in events:
        if event.event_type == "evaluation_started":
            current = _evaluation_binding(artifacts, event)
    if current is None or current != binding:
        raise StaleDecisionError("Decision does not match the current evaluation")


def _require_prior_evaluations_terminal(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    binding: EvaluationBinding,
) -> None:
    """Prevent replacing an evaluation before it has a durable decision."""

    terminal_evaluations: set[tuple[str, str]] = set()
    for event in events:
        if event.event_type not in {
            "step_rejected",
            "step_accepted_pass",
            "step_accepted_by_owner",
        }:
            continue
        if not event.evidence:
            raise DecisionError("A terminal decision is missing its evidence record")
        document = _record_document(
            artifacts,
            event.evidence[0],
            expected_format=_RECORD_FORMAT,
            expected_fields=_DECISION_FIELDS,
        )
        raw_binding = document.get("binding")
        if not isinstance(raw_binding, dict) or set(raw_binding) != set(
            EvaluationBinding.__dataclass_fields__
        ):
            raise DecisionError("A terminal decision binding is malformed")
        try:
            terminal_binding = EvaluationBinding(**raw_binding)
            _validate_evaluation_binding(terminal_binding)
        except (TypeError, DecisionError) as error:
            raise DecisionError("A terminal decision binding is invalid") from error
        if terminal_binding.run_id == binding.run_id:
            terminal_evaluations.add(
                (terminal_binding.run_id, terminal_binding.evaluation_id)
            )

    for event in events:
        if event.event_type != "evaluation_started":
            continue
        prior = _evaluation_binding(artifacts, event)
        if prior.run_id != binding.run_id or prior.step_id != binding.step_id:
            continue
        if (prior.run_id, prior.evaluation_id) not in terminal_evaluations:
            raise StaleDecisionError(
                "An earlier evaluation must be rejected or accepted before replacement"
            )


def _require_lifecycle_transition_source(
    events: tuple[AuditEvent, ...], event_type: str
) -> None:
    """Require a proposed decision event to follow an allowed source stage."""

    transition = _DECISION_LIFECYCLE_TRANSITIONS.get(event_type)
    if transition is None or not events:
        raise StaleDecisionError("Run lifecycle cannot authorize this decision")
    _, allowed_sources = transition
    current_stage = events[-1].stage
    if current_stage != current_stage.strip().lower():
        raise StaleDecisionError("Run lifecycle current stage is not canonical")
    if current_stage not in allowed_sources:
        raise StaleDecisionError(
            f"Run stage {current_stage!r} cannot transition via {event_type!r}"
        )


def _require_undecided_evaluation(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    evaluation_id: str,
) -> None:
    """Allow at most one approval, rejection, or acceptance per evaluation."""

    for event in events:
        if event.event_type in {
            "step_rejected",
            "step_accepted_pass",
            "step_accepted_by_owner",
        }:
            document = _record_document(
                artifacts,
                event.evidence[0] if event.evidence else "",
                expected_format=_RECORD_FORMAT,
                expected_fields=_DECISION_FIELDS,
            )
            expected_event = {
                "step_rejected": ("reject", "fix_required"),
                "step_accepted_pass": ("accept_pass", "step_accepted"),
                "step_accepted_by_owner": ("accept_by_owner", "step_accepted"),
            }[event.event_type]
            raw_binding = document["binding"]
            if (
                not isinstance(raw_binding, dict)
                or raw_binding.get("run_id") != event.run_id
                or document.get("actor") != event.actor
                or (document.get("action"), event.stage) != expected_event
            ):
                raise DecisionError("Human decision audit event is inconsistent")
            if raw_binding.get("evaluation_id") == evaluation_id:
                raise StaleDecisionError(
                    "This evaluation already has a terminal human decision"
                )


def _revalidate_accepted_review(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    accepted_event: AuditEvent,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    review_digest: str,
    verification_digest: str,
    evidence_references: tuple[str, ...],
    *,
    preserve_plan_drift: bool = False,
) -> VerifiedReview:
    """Revalidate the full retained review chain and every runtime authority."""

    confirmed, _ = _load_plan_item(
        artifacts,
        binding,
        preserve_plan_drift=preserve_plan_drift,
    )
    review_events: list[tuple[AuditEvent, object]] = []
    for event in events:
        if (
            event.event_type != "review_recorded"
            or event.version >= accepted_event.version
        ):
            continue
        if event.stage != "reviewed" or len(event.evidence) != 2:
            raise DecisionError("Accepted history contains a malformed review event")
        digest, runtime_digest = event.evidence
        try:
            envelope = _read_stored_review(artifacts, digest)
        except Exception as error:
            raise DecisionError(
                "Accepted history contains an invalid retained review"
            ) from error
        if (
            event.run_id != envelope.binding.run_id
            or _event_step_id(event) != envelope.binding.step_id
            or event.actor != envelope.binding.reviewer_session_id
            or event.attempt_id != envelope.binding.attempt_id
            or envelope.source != "runtime"
        ):
            raise DecisionError("Accepted review event differs from its envelope")
        if (
            envelope.binding.run_id != binding.run_id
            or envelope.binding.step_id != binding.step_id
        ):
            continue
        if not _is_plan_digest_in_presentation_lineage(
            artifacts, confirmed, envelope.binding.plan_digest
        ):
            raise DecisionError(
                "Accepted review history belongs to another plan execution"
            )
        matches = [
            prior
            for prior in events
            if prior.event_type == "evaluation_started"
            and prior.version < event.version
            and _evaluation_binding(artifacts, prior).evaluation_id
            == envelope.binding.evaluation_id
        ]
        if len(matches) != 1:
            raise DecisionError("Accepted review has no unique prior evaluation")
        evaluation = _evaluation_binding(artifacts, matches[0])
        review_binding = envelope.binding
        if (
            review_binding.run_id != evaluation.run_id
            or review_binding.step_id != evaluation.step_id
            or review_binding.plan_digest != evaluation.plan_digest
            or review_binding.candidate_digest != evaluation.candidate_digest
            or review_binding.evaluation_id != evaluation.evaluation_id
        ):
            raise DecisionError("Accepted review differs from its evaluation")
        historical_policy = _evaluation_policy(artifacts, matches[0])
        historical_plan, _ = _load_plan_item(
            artifacts,
            evaluation,
            preserve_plan_drift=preserve_plan_drift,
        )
        _require_policy_owner(historical_policy, historical_plan)
        if (
            envelope.reviewer_profile_id != historical_policy.reviewer_profile_id
            or envelope.reviewer_profile_version
            != historical_policy.reviewer_profile_version
        ):
            raise DecisionError("Accepted review profile differs from its saved policy")
        _verify_persisted_runtime_review(artifacts, evaluation, digest, runtime_digest)
        review_events.append((event, envelope))

    if not review_events:
        raise DecisionError("Accepted decision has no retained review event")
    latest_event, latest_envelope = review_events[-1]
    if (
        latest_event.evidence[0] != review_digest
        or latest_event.evidence[1] != verification_digest
        or review_digest not in evidence_references
        or verification_digest not in evidence_references
        or latest_envelope.binding.evaluation_id != binding.evaluation_id
    ):
        raise DecisionError(
            "Accepted decision does not reference its latest recorded review"
        )
    review_digests = tuple(event.evidence[0] for event, _ in review_events)
    prior_review_digests = review_digests[:-1]
    try:
        history = load_review_history(
            artifacts,
            prior_review_digests,
            latest_envelope.binding,
            allow_presentation_lineage=True,
            preserve_plan_drift=preserve_plan_drift,
        )
        prior_finding_ids = tuple(
            dict.fromkeys(
                finding.finding_id
                for historical in history
                for finding in historical.envelope.findings
            )
        )
        latest_review = load_verified_review(
            artifacts,
            review_digest,
            ReviewExpectation(
                binding=latest_envelope.binding,
                reviewer_profile_id=policy.reviewer_profile_id,
                reviewer_profile_version=policy.reviewer_profile_version,
                prior_finding_ids=prior_finding_ids,
                prior_review_digests=prior_review_digests,
            ),
            allow_presentation_lineage=True,
            preserve_plan_drift=preserve_plan_drift,
        )
    except PlanReconciliationRequired as error:
        if preserve_plan_drift:
            raise
        raise DecisionError("Accepted review chain could not be revalidated") from error
    except Exception as error:
        raise DecisionError("Accepted review chain could not be revalidated") from error
    if latest_review.digest != review_digest:
        raise DecisionError("Accepted review chain has the wrong latest result")
    if (
        latest_envelope.reviewer_profile_id != policy.reviewer_profile_id
        or latest_envelope.reviewer_profile_version != policy.reviewer_profile_version
    ):
        raise DecisionError("Accepted review differs from the decision policy")
    return latest_review


def _validate_replayed_review_history(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    evaluations: dict[
        tuple[str, str], tuple[AuditEvent, EvaluationBinding, AcceptancePolicy]
    ],
    evaluation_generations: dict[
        tuple[str, str], list[tuple[AuditEvent, EvaluationBinding]]
    ],
    terminal_events: dict[tuple[str, str], AuditEvent],
    *,
    preserve_plan_drift: bool = False,
) -> None:
    """Revalidate every retained review against its evaluation and authority."""

    review_groups: dict[
        tuple[str, str],
        list[tuple[AuditEvent, ReviewEnvelope, AcceptancePolicy]],
    ] = {}
    for event in events:
        if event.event_type != "review_recorded":
            continue
        if event.stage != "reviewed" or len(event.evidence) != 2:
            raise DecisionError("Malformed review audit event")
        try:
            envelope = _read_stored_review(artifacts, event.evidence[0])
        except Exception as error:
            raise DecisionError("A recorded review artifact is invalid") from error
        review_binding = envelope.binding
        if (
            event.run_id != review_binding.run_id
            or _event_step_id(event) != review_binding.step_id
            or event.actor != review_binding.reviewer_session_id
            or event.attempt_id != review_binding.attempt_id
        ):
            raise DecisionError("Review audit event does not match its envelope")
        evaluation_key = (review_binding.run_id, review_binding.evaluation_id)
        evaluation_record = evaluations.get(evaluation_key)
        if evaluation_record is None:
            raise DecisionError("A recorded review has no matching evaluation")
        evaluation_event, binding, policy = evaluation_record
        if (
            event.version <= evaluation_event.version
            or (
                review_binding.run_id,
                review_binding.step_id,
                review_binding.plan_digest,
                review_binding.candidate_digest,
                review_binding.evaluation_id,
            )
            != (
                binding.run_id,
                binding.step_id,
                binding.plan_digest,
                binding.candidate_digest,
                binding.evaluation_id,
            )
            or envelope.reviewer_profile_id != policy.reviewer_profile_id
            or envelope.reviewer_profile_version != policy.reviewer_profile_version
        ):
            raise DecisionError("Recorded review differs from its saved evaluation")
        later_evaluations = evaluation_generations[(binding.run_id, binding.step_id)]
        if any(
            candidate.version <= event.version
            for candidate, _ in later_evaluations
            if candidate.version > evaluation_event.version
        ):
            raise DecisionError("A review follows replacement of its evaluation")
        terminal = terminal_events.get(evaluation_key)
        if terminal is not None and event.version >= terminal.version:
            raise DecisionError("A review follows its terminal decision")
        if terminal is None or terminal.event_type not in {
            "step_accepted_pass",
            "step_accepted_by_owner",
        }:
            _verify_persisted_runtime_review(
                artifacts,
                binding,
                event.evidence[0],
                event.evidence[1],
            )
        review_groups.setdefault((binding.run_id, binding.step_id), []).append(
            (event, envelope, policy)
        )

    for reviews in review_groups.values():
        prior_digests: list[str] = []
        for event, envelope, policy in reviews:
            review_binding = envelope.binding
            if envelope.prior_review_digests != tuple(prior_digests):
                raise DecisionError("Review history is incomplete or out of order")
            try:
                history = load_review_history(
                    artifacts,
                    tuple(prior_digests),
                    review_binding,
                    allow_presentation_lineage=True,
                    preserve_plan_drift=preserve_plan_drift,
                )
                prior_finding_ids = tuple(
                    dict.fromkeys(
                        finding.finding_id
                        for historical in history
                        for finding in historical.envelope.findings
                    )
                )
                verified = load_verified_review(
                    artifacts,
                    event.evidence[0],
                    ReviewExpectation(
                        binding=review_binding,
                        reviewer_profile_id=policy.reviewer_profile_id,
                        reviewer_profile_version=policy.reviewer_profile_version,
                        prior_finding_ids=prior_finding_ids,
                        prior_review_digests=tuple(prior_digests),
                    ),
                    allow_presentation_lineage=True,
                    preserve_plan_drift=preserve_plan_drift,
                )
            except PlanReconciliationRequired as error:
                if preserve_plan_drift:
                    raise
                raise DecisionError(
                    "Recorded review history could not be revalidated"
                ) from error
            except Exception as error:
                raise DecisionError(
                    "Recorded review history could not be revalidated"
                ) from error
            if verified.digest != event.evidence[0]:
                raise DecisionError("Recorded review digest differs from its envelope")
            prior_digests.append(event.evidence[0])


def _validate_terminal_history(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    plan_digest: str,
    confirmed: ConfirmedPlan,
    *,
    preserve_plan_drift: bool = False,
) -> None:
    """Reject conflicting terminal and review events in the complete history.

    Accepted-prefix reconstruction is only meaningful if every terminal event
    is linked to one earlier evaluation and each evaluation has at most one
    terminal decision. A later rejection or review for an already accepted
    step contradicts that immutable acceptance and blocks replay.
    """
    if tuple(event.version for event in events) != tuple(range(1, len(events) + 1)):
        raise DecisionError("Decision history has non-contiguous event versions")
    if not _is_plan_digest_in_presentation_lineage(artifacts, confirmed, plan_digest):
        raise DecisionError(
            "Decision history is not bound to the current plan execution revision"
        )

    terminal_actions = {
        "step_rejected": ("reject", "fix_required"),
        "step_accepted_pass": ("accept_pass", "step_accepted"),
        "step_accepted_by_owner": ("accept_by_owner", "step_accepted"),
    }
    terminal_by_evaluation: dict[tuple[str, str], AuditEvent] = {}
    terminal_binding_by_version: dict[int, EvaluationBinding] = {}
    accepted_by_step: dict[str, AuditEvent] = {}
    accepted_by_evaluation: dict[tuple[str, str], AuditEvent] = {}

    for event in events:
        expected = terminal_actions.get(event.event_type)
        if expected is None:
            continue
        if not event.evidence:
            raise DecisionError("A terminal decision is missing its evidence record")
        document = _record_document(
            artifacts,
            event.evidence[0],
            expected_format=_RECORD_FORMAT,
            expected_fields=_DECISION_FIELDS,
        )
        raw_binding = document.get("binding")
        evidence_references = document.get("evidence_references")
        if (
            not isinstance(raw_binding, dict)
            or set(raw_binding) != set(EvaluationBinding.__dataclass_fields__)
            or not isinstance(evidence_references, list)
            or any(not isinstance(value, str) for value in evidence_references)
            or len(evidence_references) != len(set(evidence_references))
            or event.evidence != (event.evidence[0], *evidence_references)
            or (document.get("action"), event.stage) != expected
            or document.get("actor") != event.actor
        ):
            raise DecisionError("A terminal decision event is malformed")
        try:
            binding = EvaluationBinding(**raw_binding)
            _validate_evaluation_binding(binding)
        except (TypeError, DecisionError) as error:
            raise DecisionError("A terminal decision binding is invalid") from error
        if (
            binding.run_id != event.run_id
            or not _is_plan_digest_in_presentation_lineage(
                artifacts, confirmed, binding.plan_digest
            )
        ):
            raise DecisionError(
                "A terminal decision is bound to another run or plan revision"
            )
        _validate_actor(document["actor"], "terminal decision actor")

        evaluation_events = [
            prior
            for prior in events
            if prior.event_type == "evaluation_started"
            and prior.version < event.version
            and prior.run_id == binding.run_id
            and prior.evidence
            and _evaluation_binding(artifacts, prior).evaluation_id
            == binding.evaluation_id
        ]
        if (
            len(evaluation_events) != 1
            or _evaluation_binding(artifacts, evaluation_events[0]) != binding
        ):
            raise DecisionError("A terminal decision has no unique matching evaluation")
        policy = _evaluation_policy(artifacts, evaluation_events[0])
        try:
            _validate_binding(binding, policy)
            historical_confirmed = load_confirmed_plan_record(
                artifacts, binding.plan_digest
            )
            if (
                historical_confirmed.execution_revision != binding.execution_revision
                or historical_confirmed.execution_revision
                != confirmed.execution_revision
            ):
                raise DecisionError(
                    "A terminal evaluation is bound to another confirmed plan"
                )
            _require_policy_owner(policy, historical_confirmed)
            _load_contracts(artifacts, binding, historical_confirmed)
            seal = load_candidate_seal(artifacts, binding.candidate_digest)
        except CandidateError as error:
            raise DecisionError(
                "A terminal evaluation refers to an unavailable candidate seal"
            ) from error
        except (DecisionError, OSError, TypeError, ValueError) as error:
            if isinstance(error, DecisionError):
                raise
            raise DecisionError(
                "A terminal evaluation has invalid candidate or plan bindings"
            ) from error
        if seal.workspace_identity_digest != binding.workspace_identity_digest or not {
            "review",
            "test",
        }.issubset(seal.authorized_uses):
            raise DecisionError(
                "A terminal evaluation candidate identity or authorization is invalid"
            )

        evaluation_key = (binding.run_id, binding.evaluation_id)
        if evaluation_key in terminal_by_evaluation:
            raise DecisionError("An evaluation has multiple terminal decisions")
        terminal_by_evaluation[evaluation_key] = event
        terminal_binding_by_version[event.version] = binding

        if event.event_type == "step_rejected":
            if binding.step_id in accepted_by_step:
                raise DecisionError("A rejection follows an accepted step")
            raw_rejection = document.get("rejection")
            if (
                not isinstance(raw_rejection, dict)
                or set(raw_rejection) != set(RejectionFeedback.__dataclass_fields__)
                or document.get("review_digest") is not None
                or document.get("cumulative_attestation_digest") is not None
                or document.get("criterion_decisions") != []
                or document.get("criterion_verifier_id") is not None
                or document.get("criterion_attestation_reference") is not None
                or document.get("approvals") != []
                or document.get("owner_override") is not None
            ):
                raise DecisionError("A rejection record is malformed")
            raw_rejection = dict(raw_rejection)
            rejection_evidence = raw_rejection.get("evidence_references")
            if not isinstance(rejection_evidence, list) or any(
                not isinstance(value, str) for value in rejection_evidence
            ):
                raise DecisionError("Rejection evidence references are malformed")
            raw_rejection["evidence_references"] = tuple(rejection_evidence)
            try:
                rejection = RejectionFeedback(**raw_rejection)
            except TypeError as error:
                raise DecisionError("A rejection record is malformed") from error
            if rejection.actor != document["actor"]:
                raise DecisionError("Rejection actor differs from its audit event")
            _validate_rejection(artifacts, policy, binding, rejection)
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
            expected_references = _unique_references(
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
            if tuple(evidence_references) != expected_references:
                raise DecisionError("Rejection evidence set is incomplete or unordered")
            _verify_persisted_human_responses(
                artifacts,
                binding,
                policy,
                "reject",
                human_responses,
                human_attestation_reference,
                tuple(evidence_references),
            )
        else:
            if binding.step_id in accepted_by_step:
                raise DecisionError("A step has multiple accepted decisions")
            if (
                event.event_type == "step_accepted_pass"
                and document["actor"] != policy.runner_id
            ):
                raise DecisionError(
                    "Ordinary accepted history has an unapproved runner"
                )
            accepted_by_step[binding.step_id] = event
            accepted_by_evaluation[evaluation_key] = event

    evaluation_generations: dict[
        tuple[str, str], list[tuple[AuditEvent, EvaluationBinding]]
    ] = {}
    seen_evaluation_ids: set[tuple[str, str]] = set()
    evaluation_records: dict[
        tuple[str, str], tuple[AuditEvent, EvaluationBinding, AcceptancePolicy]
    ] = {}
    for event in events:
        if event.event_type != "evaluation_started":
            continue
        binding = _evaluation_binding(artifacts, event)
        evaluation_key = (binding.run_id, binding.evaluation_id)
        if evaluation_key in seen_evaluation_ids:
            raise DecisionError("An evaluation ID is reused in decision history")
        seen_evaluation_ids.add(evaluation_key)
        policy = _evaluation_policy(artifacts, event)
        try:
            if not _is_plan_digest_in_presentation_lineage(
                artifacts, confirmed, binding.plan_digest
            ):
                raise StaleDecisionError(
                    "Evaluation is outside the current plan execution lineage"
                )
            historical_confirmed = load_confirmed_plan_record(
                artifacts, binding.plan_digest
            )
            if (
                historical_confirmed.execution_revision != binding.execution_revision
                or historical_confirmed.execution_revision
                != confirmed.execution_revision
            ):
                raise StaleDecisionError(
                    "Evaluation is bound to another confirmed plan revision"
                )
            item = historical_confirmed.mapping.item(binding.step_id)
            if not item.dispatchable:
                raise DecisionError("Evaluation refers to a non-dispatchable plan item")
            _require_policy_owner(policy, historical_confirmed)
            _load_contracts(artifacts, binding, historical_confirmed)
            seal = load_candidate_seal(artifacts, binding.candidate_digest)
        except CandidateError as error:
            raise DecisionError(
                "An evaluation refers to an unavailable candidate seal"
            ) from error
        except (KeyError, DecisionError, OSError, TypeError, ValueError) as error:
            if isinstance(error, DecisionError):
                raise
            raise DecisionError(
                "An evaluation has invalid candidate, plan, policy, or contract bindings"
            ) from error
        if seal.workspace_identity_digest != binding.workspace_identity_digest or not {
            "review",
            "test",
        }.issubset(seal.authorized_uses):
            raise DecisionError(
                "Evaluation candidate workspace identity or authorization is invalid"
            )
        evaluation_records[evaluation_key] = (event, binding, policy)
        evaluation_generations.setdefault((binding.run_id, binding.step_id), []).append(
            (event, binding)
        )

    for generations in evaluation_generations.values():
        for (prior_event, prior_binding), (next_event, _) in zip(
            generations, generations[1:]
        ):
            terminal = terminal_by_evaluation.get(
                (prior_binding.run_id, prior_binding.evaluation_id)
            )
            if (
                terminal is None
                or terminal.version <= prior_event.version
                or terminal.version >= next_event.version
            ):
                raise DecisionError(
                    "An earlier evaluation must have a terminal decision before replacement"
                )

    _validate_replayed_review_history(
        artifacts,
        events,
        evaluation_records,
        evaluation_generations,
        terminal_by_evaluation,
        preserve_plan_drift=preserve_plan_drift,
    )

    accepted_prefix: list[str] = []
    for event in events:
        if event.event_type == "evaluation_started":
            binding = _evaluation_binding(artifacts, event)
            _require_history_next_step(binding, confirmed, tuple(accepted_prefix))
        elif event.event_type in terminal_actions:
            binding = terminal_binding_by_version[event.version]
            _require_history_next_step(binding, confirmed, tuple(accepted_prefix))
            if event.event_type != "step_rejected":
                accepted_prefix.append(binding.step_id)

    if not accepted_by_step:
        return
    first_acceptance = min(event.version for event in accepted_by_step.values())
    for event in events:
        if event.event_type != "review_recorded" or event.version <= first_acceptance:
            continue
        if event.stage != "reviewed" or len(event.evidence) != 2:
            raise DecisionError("A post-acceptance review event is malformed")
        try:
            envelope = _read_stored_review(artifacts, event.evidence[0])
        except Exception as error:
            raise DecisionError("A post-acceptance review is invalid") from error
        if (
            event.run_id != envelope.binding.run_id
            or event.actor != (envelope.binding.reviewer_session_id)
            or event.attempt_id != envelope.binding.attempt_id
        ):
            raise DecisionError("A post-acceptance review differs from its event")
        accepted = accepted_by_step.get(envelope.binding.step_id)
        if accepted is not None and event.version > accepted.version:
            raise DecisionError("A review follows acceptance of the same step")
        accepted_evaluation = accepted_by_evaluation.get(
            (envelope.binding.run_id, envelope.binding.evaluation_id)
        )
        if (
            accepted_evaluation is not None
            and event.version > accepted_evaluation.version
        ):
            raise DecisionError("A review follows its terminal acceptance")


def _accepted_steps(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    plan_digest: str,
    confirmed: ConfirmedPlan,
    *,
    runner_id: str | None = None,
    run_state: RunState | None = None,
    preserve_plan_drift: bool = False,
) -> tuple[str, ...]:
    """Reconstruct accepted steps under the runner bound by run-start history.

    Callers handling a live evaluation pass its configured runner explicitly;
    historical replay defaults to the immutable ``run_started`` actor. Both
    paths must agree with that canonical identity.
    """

    if not events:
        raise DecisionError("Decision history is empty")
    try:
        confirmed = load_confirmed_plan(artifacts, confirmed.artifact_digest)
    except PlanReconciliationRequired as error:
        if preserve_plan_drift:
            raise
        raise StaleDecisionError(
            "Confirmed plan requires owner reconciliation"
        ) from error
    except (OSError, TypeError, ValueError) as error:
        raise DecisionError("The current confirmed plan is unavailable") from error
    if not _is_plan_digest_in_presentation_lineage(artifacts, confirmed, plan_digest):
        raise StaleDecisionError(
            "Accepted history is not bound to the current plan execution revision"
        )
    if runner_id is None:
        runner_id = events[0].actor
    elif runner_id != events[0].actor:
        raise UnauthorizedDecisionError(
            "The configured runner differs from the run_started actor"
        )
    _validate_decision_lifecycle(
        events, events[0].run_id, runner_id, run_state=run_state
    )
    _validate_terminal_history(
        artifacts,
        events,
        plan_digest,
        confirmed,
        preserve_plan_drift=preserve_plan_drift,
    )
    accepted: list[str] = []
    accepted_events = {
        "step_accepted_pass": "accept_pass",
        "step_accepted_by_owner": "accept_by_owner",
    }
    for event in events:
        if event.event_type not in accepted_events:
            continue
        if not event.evidence:
            raise DecisionError("An accepted step is missing its decision artifact")
        document = _record_document(
            artifacts,
            event.evidence[0],
            expected_format=_RECORD_FORMAT,
            expected_fields=_DECISION_FIELDS,
        )
        raw_binding = document["binding"]
        evidence_references = document.get("evidence_references")
        if not isinstance(raw_binding, dict):
            raise DecisionError("Accepted decision binding is malformed")
        if set(raw_binding) != set(EvaluationBinding.__dataclass_fields__):
            raise DecisionError("Accepted decision binding is incomplete")
        try:
            decision_binding = EvaluationBinding(**raw_binding)
            _validate_evaluation_binding(decision_binding)
        except (TypeError, DecisionError) as error:
            raise DecisionError("Accepted decision binding is invalid") from error
        if (
            decision_binding.run_id != event.run_id
            or _event_step_id(event) != decision_binding.step_id
            or not _is_plan_digest_in_presentation_lineage(
                artifacts, confirmed, decision_binding.plan_digest
            )
            or document.get("action") != accepted_events[event.event_type]
            or event.stage != "step_accepted"
            or document.get("actor") != event.actor
            or not isinstance(evidence_references, list)
            or event.evidence != (event.evidence[0], *evidence_references)
            or any(
                not isinstance(reference, str) or not _DIGEST_RE.fullmatch(reference)
                for reference in evidence_references
            )
            or len(evidence_references) != len(set(evidence_references))
        ):
            raise DecisionError("Accepted decision is not bound to this plan and event")
        _validate_actor(document["actor"], "accepted decision actor")
        evaluation_events = [
            prior
            for prior in events
            if prior.event_type == "evaluation_started"
            and prior.version < event.version
            and prior.evidence
            and _evaluation_binding(artifacts, prior).evaluation_id
            == decision_binding.evaluation_id
        ]
        if (
            len(evaluation_events) != 1
            or _evaluation_binding(artifacts, evaluation_events[0]) != decision_binding
        ):
            raise DecisionError(
                "Accepted decision does not match one complete recorded evaluation"
            )
        evaluation_policy = _evaluation_policy(artifacts, evaluation_events[0])
        _require_policy_owner(evaluation_policy, confirmed)
        if document.get("rejection") is not None:
            raise DecisionError(
                "An accepted decision cannot include rejection feedback"
            )
        action = document.get("action")
        if (
            action == "accept_pass"
            and document.get("actor") != evaluation_policy.runner_id
        ):
            raise DecisionError("Ordinary accepted history has an unapproved runner")
        for reference in evidence_references:
            try:
                artifacts.verify(reference)
            except Exception as error:
                raise DecisionError(
                    "Accepted decision evidence reference is unavailable"
                ) from error
        try:
            seal = load_candidate_seal(artifacts, decision_binding.candidate_digest)
        except (CandidateError, OSError, TypeError) as error:
            raise DecisionError(
                "Accepted history refers to an unavailable candidate seal"
            ) from error
        if (
            seal.workspace_identity_digest != decision_binding.workspace_identity_digest
            or not {"review", "test"}.issubset(seal.authorized_uses)
        ):
            raise DecisionError(
                "Accepted history candidate identity or authorization is invalid"
            )
        _load_contracts(artifacts, decision_binding, confirmed)
        review_digest = document.get("review_digest")
        cumulative_digest = document.get("cumulative_attestation_digest")
        if (
            not isinstance(review_digest, str)
            or not _DIGEST_RE.fullmatch(review_digest)
            or review_digest not in evidence_references
            or not isinstance(cumulative_digest, str)
            or not _DIGEST_RE.fullmatch(cumulative_digest)
            or cumulative_digest not in evidence_references
        ):
            raise DecisionError(
                "Accepted history omits its review or check attestation"
            )
        if action == "accept_pass":
            if document.get("owner_override") is not None:
                raise DecisionError("Ordinary accepted history omits its gate evidence")
        elif not isinstance(document.get("owner_override"), dict):
            raise DecisionError("Owner-accepted history omits its gate evidence")
        matching_review_events = [
            prior
            for prior in events
            if prior.event_type == "review_recorded"
            and prior.version < event.version
            and prior.evidence
            and prior.evidence[0] == review_digest
        ]
        if (
            len(matching_review_events) != 1
            or len(matching_review_events[0].evidence) != 2
        ):
            raise DecisionError("Accepted review provenance record is missing")
        verification_digest = matching_review_events[0].evidence[1]
        review = _revalidate_accepted_review(
            artifacts,
            events,
            event,
            decision_binding,
            policy=evaluation_policy,
            review_digest=review_digest,
            verification_digest=verification_digest,
            evidence_references=tuple(evidence_references),
            preserve_plan_drift=preserve_plan_drift,
        )
        review_envelope = review.envelope
        if (
            review_envelope.binding.run_id != decision_binding.run_id
            or review_envelope.binding.step_id != decision_binding.step_id
            or review_envelope.binding.plan_digest != decision_binding.plan_digest
            or review_envelope.binding.candidate_digest
            != decision_binding.candidate_digest
            or review_envelope.binding.evaluation_id != decision_binding.evaluation_id
            or review_envelope.source != "runtime"
        ):
            raise DecisionError("Accepted review is not bound to its full evaluation")
        if action == "accept_pass":
            if review_envelope.verdict != "PASS" or review_envelope.findings:
                raise DecisionError(
                    "Ordinary accepted history does not contain a clean PASS"
                )
        else:
            override = document["owner_override"]
            finding_ids = [finding.finding_id for finding in review_envelope.findings]
            if (
                override.get("actor") != document["actor"]
                or override.get("original_judgment") != review_envelope.verdict
                or override.get("covered_finding_ids") != finding_ids
                or (review_envelope.verdict == "PASS" and not review_envelope.findings)
            ):
                raise DecisionError(
                    "Owner acceptance history does not preserve its review"
                )

        attestation = _record_document(
            artifacts,
            cumulative_digest,
            expected_format=_ATTESTATION_FORMAT,
            expected_fields=_ATTESTATION_FIELDS,
        )
        expected_checks = _required_checks(
            artifacts, decision_binding, confirmed, tuple(accepted)
        )
        expected_identities = [item.check.identity for item in expected_checks]
        receipts = attestation.get("receipts")
        attempts = attestation.get("attempt_ids")
        used_attempts = attestation.get("used_attempt_ids")
        qualification = attestation.get("qualification_reference")
        verifier_id = attestation.get("verifier_id")
        if (
            attestation.get("binding") != asdict(decision_binding)
            or attestation.get("required_check_identities") != expected_identities
            or attestation.get("evidence_kind") != "product"
            or not isinstance(verifier_id, str)
            or verifier_id not in _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES
            or not isinstance(receipts, list)
            or len(receipts) != len(expected_identities)
            or not isinstance(attempts, list)
            or not attempts
            or len(attempts) > 10_000
            or not isinstance(used_attempts, list)
            or any(
                not isinstance(attempt, str) or not attempt.strip()
                for attempt in attempts
            )
            or len(set(attempts)) != len(attempts)
            or attestation.get("attempt_set_digest") != _digest(_json_bytes(attempts))
            or not isinstance(qualification, str)
            or not _DIGEST_RE.fullmatch(qualification)
            or qualification not in evidence_references
        ):
            raise DecisionError(
                "Accepted cumulative attestation is stale or incomplete"
            )
        receipt_identities = []
        receipt_attempts: set[str] = set()
        for receipt in receipts:
            if (
                not isinstance(receipt, dict)
                or set(receipt)
                != {"check_identity", "receipt_digest", "attempt_id", "outcome"}
                or receipt.get("outcome") != "passed"
                or receipt.get("attempt_id") not in attempts
                or receipt.get("attempt_id") in receipt_attempts
                or not isinstance(receipt.get("receipt_digest"), str)
                or not _DIGEST_RE.fullmatch(receipt["receipt_digest"])
                or receipt["receipt_digest"] not in evidence_references
            ):
                raise DecisionError("Accepted cumulative receipt is malformed")
            receipt_identities.append(receipt["check_identity"])
            receipt_attempts.add(receipt["attempt_id"])
        if receipt_identities != expected_identities:
            raise DecisionError("Accepted cumulative receipts omit a required check")
        if used_attempts != [receipt["attempt_id"] for receipt in receipts]:
            raise DecisionError(
                "Accepted cumulative attestation has an inexact used-attempt set"
            )
        if any(
            not isinstance(attempt, str) or not attempt.strip() for attempt in attempts
        ):
            raise DecisionError("Accepted cumulative attempt history is malformed")
        authority = _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(verifier_id)
        if authority is None or getattr(authority, "identity", None) != verifier_id:
            raise AcceptanceBlockedError(
                "Cumulative-check authority is not registered for history replay"
            )
        try:
            persisted = authority.verify_persisted(
                artifacts,
                decision_binding,
                tuple(accepted),
                expected_checks,
                cumulative_digest,
                attestation,
                tuple(evidence_references),
            )
        except Exception as error:
            if isinstance(error, DecisionError):
                raise
            raise AcceptanceBlockedError(
                "Accepted cumulative receipt history could not be verified"
            ) from error
        if persisted is not True:
            raise AcceptanceBlockedError(
                "Accepted cumulative evidence failed authority revalidation"
            )
        item = confirmed.mapping.item(decision_binding.step_id)
        expected_criteria = criterion_ids(item)
        criterion_rows = document.get("criterion_decisions")
        if (
            not isinstance(criterion_rows, list)
            or tuple(
                row.get("criterion_id") if isinstance(row, dict) else None
                for row in criterion_rows
            )
            != expected_criteria
        ):
            raise DecisionError("Accepted criterion history is incomplete or unordered")
        for row in criterion_rows:
            if (
                set(row)
                != {
                    "criterion_id",
                    "status",
                    "method",
                    "actor",
                    "binding",
                    "evidence_references",
                }
                or row.get("status") != "satisfied"
                or row.get("method") not in {"automatic", "owner"}
                or row.get("binding") != asdict(decision_binding)
                or not isinstance(row.get("actor"), str)
                or (
                    row.get("method") == "owner"
                    and row.get("actor") != evaluation_policy.owner_id
                )
                or (
                    row.get("method") == "automatic"
                    and row.get("actor") != evaluation_policy.runner_id
                )
                or not isinstance(row.get("evidence_references"), list)
                or not row["evidence_references"]
                or any(
                    not isinstance(reference, str)
                    for reference in row["evidence_references"]
                )
                or len(row["evidence_references"])
                != len(set(row["evidence_references"]))
                or any(
                    reference not in evidence_references
                    for reference in row["evidence_references"]
                )
            ):
                raise DecisionError("Accepted criterion record is malformed or stale")
            _validate_actor(row["actor"], "criterion actor")
        criterion_verifier_id = document.get("criterion_verifier_id")
        criterion_attestation_reference = document.get(
            "criterion_attestation_reference"
        )
        _verify_persisted_criterion_evidence(
            artifacts,
            decision_binding,
            item,
            tuple(criterion_rows),
            criterion_verifier_id,
            criterion_attestation_reference,
            tuple(evidence_references),
        )
        expected_gates = human_gate_ids(item)
        expected_approvers = {
            requirement.gate_id: requirement.approver_id
            for requirement in evaluation_policy.approval_requirements
        }
        if set(expected_approvers) != set(expected_gates):
            raise DecisionError(
                "Saved decision policy does not assign every human gate"
            )
        approval_rows = document.get("approvals")
        if (
            not isinstance(approval_rows, list)
            or tuple(
                row.get("gate_id") if isinstance(row, dict) else None
                for row in approval_rows
            )
            != expected_gates
        ):
            raise DecisionError("Accepted approval history is incomplete or unordered")
        for row in approval_rows:
            if (
                set(row)
                != {
                    "gate_id",
                    "status",
                    "actor",
                    "binding",
                    "authority_reference",
                    "evidence_references",
                }
                or row.get("status") != "approved"
                or row.get("binding") != asdict(decision_binding)
                or not isinstance(row.get("actor"), str)
                or row.get("actor") != expected_approvers[row.get("gate_id")]
                or not isinstance(row.get("authority_reference"), str)
                or not _DIGEST_RE.fullmatch(row["authority_reference"])
                or row["authority_reference"] not in evidence_references
                or not isinstance(row.get("evidence_references"), list)
                or any(
                    not isinstance(reference, str)
                    for reference in row["evidence_references"]
                )
                or len((row["authority_reference"], *row["evidence_references"]))
                != len(set((row["authority_reference"], *row["evidence_references"])))
                or any(
                    reference not in evidence_references
                    for reference in row["evidence_references"]
                )
            ):
                raise DecisionError("Accepted approval record is malformed or stale")
            _validate_actor(row["actor"], "approval actor")
        if action == "accept_by_owner":
            override = document["owner_override"]
            if (
                set(override)
                != {
                    "actor",
                    "original_judgment",
                    "covered_finding_ids",
                    "rationale",
                    "evidence_references",
                }
                or not isinstance(override.get("actor"), str)
                or override.get("actor") != evaluation_policy.owner_id
                or document.get("actor") != evaluation_policy.owner_id
                or override.get("original_judgment") != review_envelope.verdict
                or override.get("covered_finding_ids")
                != [finding.finding_id for finding in review_envelope.findings]
                or (review_envelope.verdict == "PASS" and not review_envelope.findings)
                or not isinstance(override.get("rationale"), str)
                or not override.get("rationale", "").strip()
                or len(override.get("rationale", "")) > 32_768
                or "\x00" in override.get("rationale", "")
                or not isinstance(override.get("evidence_references"), list)
                or not override.get("evidence_references")
                or any(
                    not isinstance(reference, str)
                    for reference in override["evidence_references"]
                )
                or len(override["evidence_references"])
                != len(set(override["evidence_references"]))
                or any(
                    reference not in evidence_references
                    for reference in override["evidence_references"]
                )
            ):
                raise DecisionError("Owner override record is malformed")
        else:
            override = None
        human_responses = _human_response_bundle_from_document(action, document)
        human_attestation_reference = document.get(
            "human_response_attestation_reference"
        )
        expected_evidence_references = _unique_references(
            (
                review_digest,
                verification_digest,
                cumulative_digest,
                qualification,
                *(receipt["receipt_digest"] for receipt in receipts),
                *(
                    (criterion_attestation_reference,)
                    if criterion_attestation_reference is not None
                    else ()
                ),
                *(
                    reference
                    for row in criterion_rows
                    for reference in row["evidence_references"]
                ),
                *(
                    reference
                    for row in approval_rows
                    for reference in (
                        row["authority_reference"],
                        *row["evidence_references"],
                    )
                ),
                *(override["evidence_references"] if override is not None else ()),
                *(
                    (human_attestation_reference,)
                    if human_attestation_reference is not None
                    else ()
                ),
            )
        )
        if tuple(evidence_references) != expected_evidence_references:
            raise DecisionError(
                "Accepted decision evidence references are incomplete or unordered"
            )
        _verify_persisted_human_responses(
            artifacts,
            decision_binding,
            evaluation_policy,
            action,
            human_responses,
            human_attestation_reference,
            tuple(evidence_references),
        )
        step_id = decision_binding.step_id
        if not isinstance(step_id, str) or step_id in accepted:
            raise DecisionError(
                "Accepted-step history contains a duplicate or invalid step"
            )
        accepted.append(step_id)
    ordered = tuple(item.id for item in confirmed.mapping.dispatchable_items)
    result = tuple(accepted)
    if result != ordered[: len(result)]:
        raise StaleDecisionError(
            "Accepted-step history is not a contiguous plan prefix"
        )
    return result


def load_accepted_step_result(
    artifacts: ArtifactStore,
    state: StateStore,
    *,
    run_id: str,
    step_id: str,
    plan_digest: str,
    runner_id: str,
) -> tuple[EvaluationBinding, VerifiedReview, StepDecisionResult]:
    """Reload one accepted step without repeating any workflow operation.

    The complete accepted history is replayed first, so the returned binding,
    review, and decision come from the same validated immutable records used by
    ordinary acceptance. This supports idempotent recovery when a process stops
    after committing acceptance but before returning its result.

    Raises:
        DecisionError: If the requested step has no unique valid acceptance or
            any retained plan, evaluation, review, or decision evidence is
            missing or inconsistent.
        PlanReconciliationRequired: If the confirmed plan source changed and
            the Owner must reconcile its source-linked preview before replay.
    """
    current = state.get_state(run_id)
    if current is None:
        raise DecisionError("Accepted run state is unavailable")
    try:
        confirmed = load_confirmed_plan(artifacts, plan_digest)
    except (OSError, TypeError, ValueError) as error:
        raise DecisionError("Accepted plan requires reconciliation") from error
    events = state.audit_events(run_id)
    accepted_steps = _accepted_steps(
        artifacts,
        events,
        plan_digest,
        confirmed,
        runner_id=runner_id,
        run_state=current,
        preserve_plan_drift=True,
    )
    if step_id not in accepted_steps:
        raise DecisionError("Requested step has no accepted decision")

    accepted_events: list[tuple[AuditEvent, dict[str, object]]] = []
    for event in events:
        if event.event_type not in {"step_accepted_pass", "step_accepted_by_owner"}:
            continue
        if not event.evidence:
            raise DecisionError("Accepted decision is missing its record")
        document = _record_document(
            artifacts,
            event.evidence[0],
            expected_format=_RECORD_FORMAT,
            expected_fields=_DECISION_FIELDS,
        )
        raw_binding = document.get("binding")
        if not isinstance(raw_binding, dict):
            raise DecisionError("Accepted decision binding is malformed")
        try:
            binding = EvaluationBinding(**raw_binding)
        except TypeError as error:
            raise DecisionError("Accepted decision binding is malformed") from error
        if binding.step_id == step_id:
            accepted_events.append((event, document))
    if len(accepted_events) != 1:
        raise DecisionError("Accepted step does not have one unique decision")

    decision_event, document = accepted_events[0]
    raw_binding = document.get("binding")
    if not isinstance(raw_binding, dict):
        raise DecisionError("Accepted decision binding is malformed")
    try:
        binding = EvaluationBinding(**raw_binding)
    except TypeError as error:
        raise DecisionError("Accepted decision binding is malformed") from error
    evaluations = [
        event
        for event in events
        if event.event_type == "evaluation_started"
        and event.version < decision_event.version
        and event.evidence
        and _evaluation_binding(artifacts, event) == binding
    ]
    if len(evaluations) != 1:
        raise DecisionError("Accepted step has no unique evaluation record")
    policy = _evaluation_policy(artifacts, evaluations[0])
    review_digest = document.get("review_digest")
    evidence_references = document.get("evidence_references")
    if (
        not isinstance(review_digest, str)
        or not isinstance(evidence_references, list)
        or any(not isinstance(value, str) for value in evidence_references)
    ):
        raise DecisionError("Accepted step is missing review evidence")
    review_events = [
        event
        for event in events
        if event.event_type == "review_recorded"
        and event.version < decision_event.version
        and event.evidence
        and event.evidence[0] == review_digest
    ]
    if len(review_events) != 1 or len(review_events[0].evidence) != 2:
        raise DecisionError("Accepted review provenance is missing")
    review = _revalidate_accepted_review(
        artifacts,
        events,
        decision_event,
        binding,
        policy,
        review_digest,
        review_events[0].evidence[1],
        tuple(evidence_references),
        preserve_plan_drift=True,
    )
    action_by_event = {
        "step_accepted_pass": "accept_pass",
        "step_accepted_by_owner": "accept_by_owner",
    }
    action = action_by_event.get(decision_event.event_type)
    if action is None or document.get("action") != action:
        raise DecisionError("Accepted step decision action is inconsistent")
    decision = StepDecisionResult(
        action=action,
        record_digest=decision_event.evidence[0],
        event=decision_event,
        accepted_steps=accepted_steps,
    )
    return binding, review, decision


def _required_checks(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    accepted: tuple[str, ...],
) -> tuple[RequiredCheck, ...]:
    """Calculate the exact current-plus-accepted cumulative check set."""

    contracts = _load_contracts(artifacts, binding, confirmed)
    try:
        return _select_cumulative_checks(
            contracts, confirmed.mapping, binding.step_id, accepted
        )
    except CheckContractConfirmationError as error:
        raise AcceptanceBlockedError(
            "Cumulative required checks cannot be determined safely"
        ) from error


def _verify_cumulative_evidence(
    artifacts: ArtifactStore,
    workspace: ManagedWorkspace,
    authority: CumulativeChecksAuthority,
    binding: EvaluationBinding,
    accepted: tuple[str, ...],
    required: tuple[RequiredCheck, ...],
) -> VerifiedCumulativeChecks:
    """Revalidate exact check coverage and all returned durable references."""

    identity = getattr(authority, "identity", None)
    if (
        not isinstance(identity, str)
        or not identity.strip()
        or _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(identity) is not authority
    ):
        raise AcceptanceBlockedError(
            "No product-qualified cumulative-check verifier is registered"
        )
    try:
        evidence = authority.verify_current(
            artifacts, workspace, binding, accepted, required
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Current cumulative receipts could not be verified"
        ) from error
    if type(evidence) is not VerifiedCumulativeChecks:
        raise AcceptanceBlockedError(
            "Synthetic or unrecognized cumulative evidence cannot authorize acceptance"
        )
    _validate_actor(evidence.verifier_id, "cumulative verifier ID")
    if (
        evidence.evidence_kind != "product"
        or _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(evidence.verifier_id)
        is not authority
        or evidence.verifier_id != identity
    ):
        raise AcceptanceBlockedError(
            "Cumulative evidence was not issued by a registered product verifier"
        )
    expected_identities = tuple(item.check.identity for item in required)
    if (
        evidence.binding != binding
        or evidence.required_check_identities != expected_identities
        or not isinstance(evidence.receipts, tuple)
        or len(evidence.receipts) != len(expected_identities)
    ):
        raise AcceptanceBlockedError(
            "Cumulative evidence is stale or does not cover the required checks"
        )
    _validate_digest(evidence.attempt_set_digest, "attempt-set digest")
    _validate_digest(evidence.attestation_reference, "check attestation")
    _validate_digest(evidence.qualification_reference, "qualification reference")
    if (
        not isinstance(evidence.attempt_ids, tuple)
        or not evidence.attempt_ids
        or len(evidence.attempt_ids) > 10_000
    ):
        raise AcceptanceBlockedError("Cumulative attempt history is incomplete")
    if any(
        not isinstance(value, str) or not value.strip()
        for value in evidence.attempt_ids
    ):
        raise AcceptanceBlockedError("Cumulative attempt history is malformed")
    if len(set(evidence.attempt_ids)) != len(evidence.attempt_ids):
        raise AcceptanceBlockedError(
            "Cumulative attempt history has duplicate attempts"
        )
    if evidence.attempt_set_digest != _digest(_json_bytes(list(evidence.attempt_ids))):
        raise AcceptanceBlockedError("Cumulative attempt index digest does not match")
    if not isinstance(evidence.receipts, tuple):
        raise AcceptanceBlockedError("Cumulative receipt list is malformed")
    seen_checks: set[str] = set()
    seen_attempts: set[str] = set()
    for receipt in evidence.receipts:
        if not isinstance(receipt, CumulativeCheckReceipt):
            raise AcceptanceBlockedError("Cumulative receipt entry is malformed")
        _validate_digest(receipt.check_identity, "check identity")
        _validate_digest(receipt.receipt_digest, "receipt reference")
        _validate_actor(receipt.attempt_id, "receipt attempt ID")
        if (
            receipt.check_identity in seen_checks
            or receipt.check_identity not in expected_identities
            or receipt.attempt_id in seen_attempts
            or receipt.attempt_id not in evidence.attempt_ids
            or receipt.outcome != "passed"
        ):
            raise AcceptanceBlockedError("Cumulative receipt set is inconsistent")
        seen_checks.add(receipt.check_identity)
        seen_attempts.add(receipt.attempt_id)
        try:
            artifacts.verify(receipt.receipt_digest)
        except Exception as error:
            raise AcceptanceBlockedError(
                "A current check receipt is unavailable"
            ) from error
    if seen_checks != set(expected_identities):
        raise AcceptanceBlockedError("A required check has no passing current receipt")
    for reference in (evidence.attestation_reference, evidence.qualification_reference):
        try:
            artifacts.verify(reference)
        except Exception as error:
            raise AcceptanceBlockedError(
                "Check authority evidence is unavailable"
            ) from error
    try:
        attestation = _record_document(
            artifacts,
            evidence.attestation_reference,
            expected_format=_ATTESTATION_FORMAT,
            expected_fields=frozenset(evidence.attestation_document()),
        )
    except DecisionError as error:
        raise AcceptanceBlockedError("Cumulative attestation is malformed") from error
    if attestation != evidence.attestation_document():
        raise AcceptanceBlockedError(
            "Cumulative attestation bytes differ from the verifier result"
        )
    return evidence


def _verify_persisted_cumulative_evidence(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    accepted: tuple[str, ...],
    required: tuple[RequiredCheck, ...],
    evidence: VerifiedCumulativeChecks,
    expected_authority: CumulativeChecksAuthority,
    decision_evidence_references: tuple[str, ...],
) -> None:
    """Revalidate exact persisted cumulative proof immediately before commit.

    Live receipt verification may become stale while candidate and plan checks
    run. This reopens the exact immutable attestation and asks the same currently
    registered authority to verify its receipts and qualification again inside
    the SQLite write transaction.
    """
    authority = _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(evidence.verifier_id)
    if (
        authority is None
        or authority is not expected_authority
        or getattr(authority, "identity", None) != evidence.verifier_id
    ):
        raise AcceptanceBlockedError(
            "Cumulative-check authority changed before the decision committed"
        )
    try:
        attestation = _record_document(
            artifacts,
            evidence.attestation_reference,
            expected_format=_ATTESTATION_FORMAT,
            expected_fields=_ATTESTATION_FIELDS,
        )
    except DecisionError as error:
        raise AcceptanceBlockedError(
            "Cumulative attestation changed before the decision committed"
        ) from error
    if attestation != evidence.attestation_document():
        raise AcceptanceBlockedError(
            "Cumulative attestation differs from the current verifier result"
        )
    required_references = (
        evidence.attestation_reference,
        evidence.qualification_reference,
        *(receipt.receipt_digest for receipt in evidence.receipts),
    )
    if any(
        reference not in decision_evidence_references
        for reference in required_references
    ):
        raise AcceptanceBlockedError(
            "Decision evidence omits a cumulative proof reference"
        )
    try:
        for reference in required_references:
            artifacts.verify(reference)
        persisted = authority.verify_persisted(
            artifacts,
            binding,
            accepted,
            required,
            evidence.attestation_reference,
            attestation,
            decision_evidence_references,
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Cumulative evidence could not be revalidated before commit"
        ) from error
    if persisted is not True:
        raise AcceptanceBlockedError(
            "Cumulative evidence changed before the decision committed"
        )


def verify_final_cumulative_checks(
    artifacts: ArtifactStore,
    workspace: ManagedWorkspace,
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    accepted_prefix: tuple[str, ...],
    final_decision: StepDecisionResult,
) -> VerifiedCumulativeChecks:
    """Verify fresh whole-plan check receipts for final completion.

    The final accepted decision identifies the qualified verifier used by the
    ordinary acceptance gate. Reuse that verifier for a new evaluation bound
    to the final candidate, with every earlier plan step accepted, so the
    resulting required-check set covers the complete ordered plan.
    """
    items = confirmed.mapping.dispatchable_items
    expected_prefix = tuple(item.id for item in items[:-1])
    if (
        not items
        or binding.step_id != items[-1].id
        or accepted_prefix != expected_prefix
        or binding.run_id != final_decision.event.run_id
        or final_decision.event.event_type
        not in {"step_accepted_pass", "step_accepted_by_owner"}
        or not final_decision.event.evidence
        or final_decision.event.evidence[0] != final_decision.record_digest
    ):
        raise AcceptanceBlockedError(
            "Final cumulative checks do not match the accepted plan history"
        )
    decision_document = _record_document(
        artifacts,
        final_decision.record_digest,
        expected_format=_RECORD_FORMAT,
        expected_fields=_DECISION_FIELDS,
    )
    raw_decision_binding = decision_document.get("binding")
    if not isinstance(raw_decision_binding, dict):
        raise AcceptanceBlockedError("Final accepted decision binding is malformed")
    try:
        accepted_binding = EvaluationBinding(**raw_decision_binding)
    except (TypeError, ValueError) as error:
        raise AcceptanceBlockedError(
            "Final accepted decision binding is incomplete"
        ) from error
    if (
        accepted_binding.run_id != binding.run_id
        or accepted_binding.step_id != binding.step_id
        or accepted_binding.plan_digest != binding.plan_digest
        or accepted_binding.execution_revision != binding.execution_revision
        or accepted_binding.check_contract_digest != binding.check_contract_digest
        or accepted_binding.candidate_digest != binding.candidate_digest
        or accepted_binding.policy_digest != binding.policy_digest
        or accepted_binding.workspace_identity_digest
        != binding.workspace_identity_digest
    ):
        raise AcceptanceBlockedError(
            "Final check candidate differs from the accepted final step"
        )
    attestation_reference = decision_document.get("cumulative_attestation_digest")
    if not isinstance(attestation_reference, str) or not _DIGEST_RE.fullmatch(
        attestation_reference
    ):
        raise AcceptanceBlockedError(
            "Final accepted step omits its cumulative verifier identity"
        )
    prior_attestation = _record_document(
        artifacts,
        attestation_reference,
        expected_format=_ATTESTATION_FORMAT,
        expected_fields=_ATTESTATION_FIELDS,
    )
    verifier_id = prior_attestation.get("verifier_id")
    authority = (
        _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(verifier_id)
        if isinstance(verifier_id, str)
        else None
    )
    if authority is None or getattr(authority, "identity", None) != verifier_id:
        raise AcceptanceBlockedError(
            "The accepted final step's cumulative verifier is unavailable"
        )
    required = _required_checks(artifacts, binding, confirmed, accepted_prefix)
    return _verify_cumulative_evidence(
        artifacts,
        workspace,
        authority,
        binding,
        accepted_prefix,
        required,
    )


def revalidate_final_cumulative_checks(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    accepted_prefix: tuple[str, ...],
    final_decision: StepDecisionResult,
    attestation_reference: str,
    check_evidence_references: tuple[str, ...],
    *,
    check_event_evidence_references: tuple[str, ...] | None = None,
    audit_attempt_ids: tuple[str, ...] | None = None,
) -> VerifiedCumulativeChecks:
    """Revalidate the exact final check attestation during report replay."""
    if not isinstance(check_evidence_references, tuple) or any(
        not isinstance(reference, str) or not _DIGEST_RE.fullmatch(reference)
        for reference in check_evidence_references
    ):
        raise AcceptanceBlockedError("Final check evidence references are malformed")
    decision_document = _record_document(
        artifacts,
        final_decision.record_digest,
        expected_format=_RECORD_FORMAT,
        expected_fields=_DECISION_FIELDS,
    )
    prior_attestation_reference = decision_document.get("cumulative_attestation_digest")
    if not isinstance(prior_attestation_reference, str) or not _DIGEST_RE.fullmatch(
        prior_attestation_reference
    ):
        raise AcceptanceBlockedError(
            "Accepted final decision has no cumulative verifier reference"
        )
    prior_attestation = _record_document(
        artifacts,
        prior_attestation_reference,
        expected_format=_ATTESTATION_FORMAT,
        expected_fields=_ATTESTATION_FIELDS,
    )
    verifier_id = prior_attestation.get("verifier_id")
    authority = (
        _REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES.get(verifier_id)
        if isinstance(verifier_id, str)
        else None
    )
    if authority is None or getattr(authority, "identity", None) != verifier_id:
        raise AcceptanceBlockedError(
            "The accepted final step's cumulative verifier is unavailable"
        )
    required = _required_checks(artifacts, binding, confirmed, accepted_prefix)
    durable_evidence = validate_persisted_cumulative_checks(
        artifacts,
        binding,
        confirmed,
        accepted_prefix,
        attestation_reference,
        check_evidence_references,
        check_event_evidence_references=check_event_evidence_references,
        audit_attempt_ids=audit_attempt_ids,
    )
    if durable_evidence["verifier_id"] != verifier_id:
        raise AcceptanceBlockedError(
            "Final cumulative verifier differs from the accepted verifier"
        )
    expected_identities = tuple(durable_evidence["required_check_identities"])
    receipts = tuple(
        CumulativeCheckReceipt(**value) for value in durable_evidence["receipts"]
    )
    attempt_ids = tuple(durable_evidence["attempt_ids"])
    attempt_set_digest = str(durable_evidence["attempt_set_digest"])
    qualification_reference = str(durable_evidence["qualification_reference"])
    evidence = _issue_cumulative_checks(
        authority=authority,
        binding=binding,
        required_check_identities=expected_identities,
        receipts=receipts,
        attempt_ids=attempt_ids,
        attempt_set_digest=attempt_set_digest,
        attestation_reference=attestation_reference,
        qualification_reference=qualification_reference,
    )
    decision_evidence = tuple(
        dict.fromkeys(
            (
                attestation_reference,
                qualification_reference,
                *(receipt.receipt_digest for receipt in receipts),
                *check_evidence_references,
            )
        )
    )
    _verify_persisted_cumulative_evidence(
        artifacts,
        binding,
        accepted_prefix,
        required,
        evidence,
        authority,
        decision_evidence,
    )
    return evidence


def validate_persisted_cumulative_checks(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    accepted_prefix: tuple[str, ...],
    attestation_reference: str,
    check_evidence_references: tuple[str, ...],
    *,
    accepted_evidence_references: tuple[str, ...] | None = None,
    check_event_evidence_references: tuple[str, ...] | None = None,
    audit_attempt_ids: tuple[str, ...] | None = None,
) -> dict[str, object]:
    """Validate durable cumulative-check records without a live authority.

    This checks the exact plan-derived check set, attestation, qualification
    record, receipt contents, and attempt index that were retained when the
    acceptance was committed. It deliberately does not call the configured
    verifier again: public report loading must work after runtime authorities
    are gone. Authority verification remains a prerequisite when the evidence
    is first accepted and during live completion replay. When the caller
    supplies the complete audit attempt index, receipt IDs must be disjoint
    from workflow-stage IDs while their evidence records remain distinct.
    """
    if (
        not isinstance(accepted_prefix, tuple)
        or not isinstance(check_evidence_references, tuple)
        or any(
            not isinstance(reference, str) or not _DIGEST_RE.fullmatch(reference)
            for reference in check_evidence_references
        )
        or len(check_evidence_references) != len(set(check_evidence_references))
        or (
            accepted_evidence_references is not None
            and (
                not isinstance(accepted_evidence_references, tuple)
                or any(
                    not isinstance(reference, str)
                    or not _DIGEST_RE.fullmatch(reference)
                    for reference in accepted_evidence_references
                )
                or len(accepted_evidence_references)
                != len(set(accepted_evidence_references))
            )
        )
        or (
            check_event_evidence_references is not None
            and (
                not isinstance(check_event_evidence_references, tuple)
                or any(
                    not isinstance(reference, str)
                    or not _DIGEST_RE.fullmatch(reference)
                    for reference in check_event_evidence_references
                )
                or len(check_event_evidence_references)
                != len(set(check_event_evidence_references))
            )
        )
        or (
            audit_attempt_ids is not None
            and (
                not isinstance(audit_attempt_ids, tuple)
                or any(
                    not isinstance(value, str) or not value.strip()
                    for value in audit_attempt_ids
                )
            )
        )
        or (check_event_evidence_references is not None and audit_attempt_ids is None)
    ):
        raise AcceptanceBlockedError("Persisted cumulative evidence is malformed")
    plan_step_ids = tuple(item.id for item in confirmed.mapping.dispatchable_items)
    if binding.step_id not in plan_step_ids:
        raise AcceptanceBlockedError("Cumulative evidence names an unknown plan step")
    step_index = plan_step_ids.index(binding.step_id)
    if accepted_prefix != plan_step_ids[:step_index]:
        raise AcceptanceBlockedError(
            "Cumulative evidence does not cover the accepted plan prefix"
        )
    try:
        attestation = _record_document(
            artifacts,
            attestation_reference,
            expected_format=_ATTESTATION_FORMAT,
            expected_fields=_ATTESTATION_FIELDS,
        )
    except (DecisionError, OSError, RuntimeError, TypeError, ValueError) as error:
        raise AcceptanceBlockedError("Cumulative attestation is malformed") from error

    required = _required_checks(artifacts, binding, confirmed, accepted_prefix)
    expected_identities = tuple(item.check.identity for item in required)
    required_by_identity = {item.check.identity: item for item in required}
    verifier_id = attestation.get("verifier_id")
    qualification_reference = attestation.get("qualification_reference")
    raw_receipts = attestation.get("receipts")
    raw_attempt_ids = attestation.get("attempt_ids")
    raw_used_attempt_ids = attestation.get("used_attempt_ids")
    attempt_set_digest = attestation.get("attempt_set_digest")
    if (
        attestation.get("binding") != asdict(binding)
        or attestation.get("required_check_identities") != list(expected_identities)
        or attestation.get("evidence_kind") != "product"
        or not isinstance(verifier_id, str)
        or not verifier_id.strip()
        or "\x00" in verifier_id
        or not isinstance(qualification_reference, str)
        or not _DIGEST_RE.fullmatch(qualification_reference)
        or not isinstance(raw_receipts, list)
        or len(raw_receipts) != len(expected_identities)
        or not isinstance(raw_attempt_ids, list)
        or not raw_attempt_ids
        or len(raw_attempt_ids) > 10_000
        or any(
            not isinstance(value, str) or not value.strip() for value in raw_attempt_ids
        )
        or len(raw_attempt_ids) != len(set(raw_attempt_ids))
        or not isinstance(raw_used_attempt_ids, list)
        or not isinstance(attempt_set_digest, str)
        or not _DIGEST_RE.fullmatch(attempt_set_digest)
        or _digest(_json_bytes(raw_attempt_ids)) != attempt_set_digest
    ):
        raise AcceptanceBlockedError(
            "Cumulative attestation differs from its plan or attempt binding"
        )

    try:
        qualification_bytes = artifacts.read(qualification_reference)
        qualification = json.loads(
            qualification_bytes.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
        canonical_qualification = _json_bytes(qualification)
    except (
        OSError,
        RuntimeError,
        UnicodeError,
        ValueError,
        TypeError,
        RecursionError,
    ) as error:
        raise AcceptanceBlockedError(
            "Cumulative qualification evidence is malformed or unavailable"
        ) from error
    if (
        not isinstance(qualification, dict)
        or not qualification
        or canonical_qualification != qualification_bytes
        or qualification.get("verifier_id") != verifier_id
        or qualification.get("qualified") is not True
    ):
        raise AcceptanceBlockedError(
            "Cumulative qualification evidence differs from its verifier"
        )

    parsed_receipts: list[dict[str, object]] = []
    receipt_attempts: list[str] = []
    receipt_references: list[str] = []
    retained_attempt_ids: set[str] | None = None
    if check_event_evidence_references is not None:
        retained_attempt_ids = _persisted_check_attempt_ids(
            artifacts,
            check_event_evidence_references,
            binding,
            required_by_identity,
        )
    for expected_identity, raw_receipt in zip(
        expected_identities, raw_receipts, strict=True
    ):
        if not isinstance(raw_receipt, dict) or set(raw_receipt) != {
            "check_identity",
            "receipt_digest",
            "attempt_id",
            "outcome",
        }:
            raise AcceptanceBlockedError("Cumulative check receipt is malformed")
        try:
            receipt = CumulativeCheckReceipt(**raw_receipt)
        except TypeError as error:
            raise AcceptanceBlockedError(
                "Cumulative check receipt is malformed"
            ) from error
        if (
            receipt.check_identity != expected_identity
            or receipt.outcome != "passed"
            or receipt.attempt_id not in raw_attempt_ids
            or receipt.attempt_id in receipt_attempts
            or not isinstance(receipt.receipt_digest, str)
            or not _DIGEST_RE.fullmatch(receipt.receipt_digest)
        ):
            raise AcceptanceBlockedError("Cumulative check receipt is stale")
        required_check = required_by_identity[expected_identity]
        try:
            _validate_persisted_check_receipt(
                artifacts,
                receipt.receipt_digest,
                required_check.check,
                candidate_digest=binding.candidate_digest,
                evaluation_id=binding.evaluation_id,
                attempt_id=receipt.attempt_id,
            )
        except CheckReceiptVerificationError as error:
            raise AcceptanceBlockedError(
                "Cumulative check receipt does not match its confirmed check"
            ) from error
        receipt_attempts.append(receipt.attempt_id)
        receipt_references.append(receipt.receipt_digest)
        parsed_receipts.append(asdict(receipt))

    if retained_attempt_ids is not None and retained_attempt_ids != set(
        raw_attempt_ids
    ):
        raise AcceptanceBlockedError(
            "Cumulative attempt index differs from retained per-check receipts"
        )
    if audit_attempt_ids is not None and set(raw_attempt_ids).intersection(
        audit_attempt_ids
    ):
        raise AcceptanceBlockedError(
            "Cumulative receipt attempts reuse a workflow attempt ID"
        )

    required_references = (
        attestation_reference,
        qualification_reference,
        *receipt_references,
        *check_evidence_references,
    )
    if (
        raw_used_attempt_ids != receipt_attempts
        or len(set(receipt_references)) != len(receipt_references)
        or (
            accepted_evidence_references is not None
            and any(
                reference not in accepted_evidence_references
                for reference in required_references
            )
        )
        or (
            check_event_evidence_references is not None
            and any(
                reference not in check_event_evidence_references
                for reference in receipt_references
            )
        )
    ):
        raise AcceptanceBlockedError(
            "Cumulative check evidence references are invalid or lack check-event lineage"
        )
    try:
        for reference in required_references:
            artifacts.verify(reference)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise AcceptanceBlockedError(
            "Cumulative check evidence is unavailable"
        ) from error

    return {
        "binding": asdict(binding),
        "required_check_identities": list(expected_identities),
        "receipts": parsed_receipts,
        "attempt_ids": list(raw_attempt_ids),
        "used_attempt_ids": list(raw_used_attempt_ids),
        "attempt_set_digest": attempt_set_digest,
        "qualification_reference": qualification_reference,
        "attestation_reference": attestation_reference,
        "verifier_id": verifier_id,
        "check_evidence_references": list(check_evidence_references),
    }


def _persisted_check_attempt_ids(
    artifacts: ArtifactStore,
    evidence_references: tuple[str, ...],
    binding: EvaluationBinding,
    required_by_identity: Mapping[str, RequiredCheck],
) -> set[str]:
    """Reconstruct check attempt IDs from retained receipt artifacts.

    The Runner's check-event attempt ID identifies the outer check stage; each
    receipt has its own per-command attempt ID. This index reads receipt
    artifacts referenced by that event without conflating their evidence
    records. The caller separately rejects reuse of one scalar ID across the
    stage and command attempts.
    """
    retained_attempt_ids: set[str] = set()
    for reference in evidence_references:
        try:
            encoded = artifacts.read(reference)
            document = json.loads(
                encoded.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            )
        except (OSError, RuntimeError, UnicodeError, TypeError, ValueError):
            continue
        if not isinstance(document, dict) or document.get("format") != _RECEIPT_FORMAT:
            continue
        check_identity = document.get("check_identity")
        required = required_by_identity.get(check_identity)
        if required is None:
            raise AcceptanceBlockedError(
                "Retained check event contains a receipt outside its confirmed set"
            )
        try:
            receipt = _validate_persisted_check_attempt_receipt(
                artifacts,
                reference,
                required.check,
                candidate_digest=binding.candidate_digest,
                evaluation_id=binding.evaluation_id,
            )
        except CheckReceiptVerificationError as error:
            raise AcceptanceBlockedError(
                "Retained check-event receipt is malformed or stale"
            ) from error
        if (
            receipt.check_identity != check_identity
            or receipt.candidate_digest != binding.candidate_digest
            or receipt.evaluation_id != binding.evaluation_id
            or receipt.attempt_id in retained_attempt_ids
        ):
            raise AcceptanceBlockedError(
                "Retained check-event attempt index is inconsistent"
            )
        retained_attempt_ids.add(receipt.attempt_id)
    return retained_attempt_ids


def _criterion_id(index: int, text: str) -> str:
    """Create a stable identifier for one criterion in a confirmed step."""

    return f"criterion:{index}:{_digest(text.encode('utf-8'))[:16]}"


def _gate_id(index: int, text: str, reference: str | None) -> str:
    """Create a stable identifier for one source-linked human gate."""

    stable = reference if reference else text
    return f"gate:{index}:{_digest(stable.encode('utf-8'))[:16]}"


def criterion_ids(item: PlanItem) -> tuple[str, ...]:
    """Return the complete ordered IDs for a mapped step's criteria."""

    return tuple(
        _criterion_id(index, value.text)
        for index, value in enumerate(item.criteria, start=1)
    )


def human_gate_ids(item: PlanItem) -> tuple[str, ...]:
    """Return stable IDs for all explicitly human decision gates."""

    return tuple(
        _gate_id(index, gate.text, gate.reference)
        for index, gate in enumerate(item.gates, start=1)
        if gate.human_decision
    )


def _validate_criteria(
    artifacts: ArtifactStore,
    item: PlanItem,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    decisions: tuple[CriterionDecision, ...],
) -> tuple[CriterionDecision, ...]:
    """Require exactly one satisfied, evidenced result for every criterion."""

    if not isinstance(decisions, tuple) or any(
        not isinstance(value, CriterionDecision) for value in decisions
    ):
        raise AcceptanceBlockedError("Criterion decisions are malformed")
    expected = criterion_ids(item)
    actual = tuple(value.criterion_id for value in decisions)
    if actual != expected:
        raise AcceptanceBlockedError(
            "Every mapped criterion needs one ordered decision"
        )
    for decision in decisions:
        if (
            decision.status != "satisfied"
            or decision.binding != binding
            or decision.method not in {"automatic", "owner"}
        ):
            raise AcceptanceBlockedError(
                "An acceptance criterion is unsatisfied or stale"
            )
        _validate_actor(decision.actor, "criterion decision actor")
        if decision.method == "owner" and decision.actor != policy.owner_id:
            raise UnauthorizedDecisionError(
                "Only the configured Owner may record a judgment-based criterion"
            )
        if decision.method == "automatic" and decision.actor != policy.runner_id:
            raise UnauthorizedDecisionError(
                "Only the configured runner may record an automatic criterion"
            )
        _verify_references(artifacts, decision.evidence_references)
    return decisions


def _registered_criterion_evidence_authority(
    verifier_id: str,
    authority: CriterionEvidenceAuthority | None,
) -> CriterionEvidenceAuthority:
    """Return the exact project-registered criterion verifier or fail closed."""

    registered = _REGISTERED_CRITERION_EVIDENCE_AUTHORITIES.get(verifier_id)
    if registered is None or getattr(registered, "identity", None) != verifier_id:
        raise AcceptanceBlockedError(
            "No qualified automatic-criterion evidence verifier is registered"
        )
    if authority is not None and authority is not registered:
        raise AcceptanceBlockedError(
            "The supplied criterion verifier is not the registered instance"
        )
    return registered  # type: ignore[return-value]


def _verify_current_criterion_evidence(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    item: PlanItem,
    decisions: tuple[CriterionDecision, ...],
    authority: CriterionEvidenceAuthority | None,
) -> tuple[str | None, str | None]:
    """Require registered, retained evidence for every automatic criterion."""

    automatic_rows = tuple(
        asdict(decision) for decision in decisions if decision.method == "automatic"
    )
    if not automatic_rows:
        return None, None
    if authority is None:
        raise AcceptanceBlockedError(
            "Automatic criteria require a qualified evidence verifier"
        )
    identity = getattr(authority, "identity", None)
    if not isinstance(identity, str) or not identity.strip():
        raise AcceptanceBlockedError("Criterion evidence verifier has no identity")
    registered = _registered_criterion_evidence_authority(identity, authority)
    try:
        reference = registered.verify_current_criteria(
            artifacts, binding, item, automatic_rows
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Automatic criterion evidence could not be verified"
        ) from error
    if not isinstance(reference, str) or not _DIGEST_RE.fullmatch(reference):
        raise AcceptanceBlockedError(
            "Criterion evidence verifier returned an invalid attestation"
        )
    try:
        artifacts.verify(reference)
    except Exception as error:
        raise AcceptanceBlockedError(
            "Criterion evidence attestation is unavailable"
        ) from error
    bound_reference = _publish_bound_authority_attestation(
        artifacts,
        envelope_format=_CRITERION_ENVELOPE_FORMAT,
        authority_id=identity,
        binding=binding,
        claims={
            "step_id": item.id,
            "criterion_texts": [criterion.text for criterion in item.criteria],
            "decisions": automatic_rows,
        },
        source_attestation_reference=reference,
    )
    return identity, bound_reference


def _verify_persisted_criterion_evidence(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    item: PlanItem,
    decision_rows: tuple[dict[str, object], ...],
    verifier_id: object,
    attestation_reference: object,
    evidence_references: tuple[str, ...],
    authority: CriterionEvidenceAuthority | None = None,
) -> None:
    """Recheck automatic criterion evidence in commit and history replay."""

    automatic_rows = tuple(
        row for row in decision_rows if row.get("method") == "automatic"
    )
    if not automatic_rows:
        if verifier_id is not None or attestation_reference is not None:
            raise DecisionError(
                "Decision has an unexpected automatic-criterion attestation"
            )
        return
    if (
        not isinstance(verifier_id, str)
        or not verifier_id.strip()
        or not isinstance(attestation_reference, str)
        or not _DIGEST_RE.fullmatch(attestation_reference)
        or attestation_reference not in evidence_references
    ):
        raise AcceptanceBlockedError(
            "Decision omits its registered automatic-criterion attestation"
        )
    source_reference = _validate_bound_authority_attestation(
        artifacts,
        attestation_reference,
        envelope_format=_CRITERION_ENVELOPE_FORMAT,
        authority_id=verifier_id,
        binding=binding,
        claims={
            "step_id": item.id,
            "criterion_texts": [criterion.text for criterion in item.criteria],
            "decisions": automatic_rows,
        },
    )
    registered = _registered_criterion_evidence_authority(verifier_id, authority)
    try:
        valid = registered.verify_persisted_criteria(
            artifacts,
            binding,
            item,
            automatic_rows,
            source_reference,
            _unique_references((*evidence_references, source_reference)),
        )
    except Exception as error:
        if isinstance(error, DecisionError):
            raise
        raise AcceptanceBlockedError(
            "Automatic criterion evidence could not be revalidated"
        ) from error
    if valid is not True:
        raise AcceptanceBlockedError(
            "Automatic criterion evidence failed authority revalidation"
        )


def _validate_approvals(
    artifacts: ArtifactStore,
    item: PlanItem,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    approvals: tuple[ApprovalDecision, ...],
) -> tuple[ApprovalDecision, ...]:
    """Require current approvals from the exact actors assigned to each gate."""

    if not isinstance(approvals, tuple) or any(
        not isinstance(value, ApprovalDecision) for value in approvals
    ):
        raise AcceptanceBlockedError("Human approvals are malformed")
    human_gates = human_gate_ids(item)
    requirements = {
        value.gate_id: value.approver_id for value in policy.approval_requirements
    }
    if set(requirements) != set(human_gates):
        raise AcceptanceBlockedError(
            "Decision policy must assign an approver to every human gate"
        )
    actual_gates = tuple(value.gate_id for value in approvals)
    if actual_gates != human_gates:
        raise AcceptanceBlockedError("Every human gate needs one ordered approval")
    for approval in approvals:
        if (
            approval.status != "approved"
            or approval.actor != requirements[approval.gate_id]
            or approval.binding != binding
        ):
            raise AcceptanceBlockedError("A required human approval is stale or denied")
        _validate_digest(approval.authority_reference, "approval authority")
        _verify_references(
            artifacts,
            (approval.authority_reference, *approval.evidence_references),
        )
    return approvals


def _validate_persisted_decision_gates(
    artifacts: ArtifactStore,
    item: PlanItem,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    document: dict[str, object],
) -> None:
    """Validate saved criterion and approval rows without live authorities.

    Public report loading must prove that every plan-defined acceptance gate
    is represented by a current, ordered decision. It validates the rows and
    PEACH authority envelopes against the plan, policy, binding, actors,
    statuses, evidence, and exact response bundle. The wrapped authority
    source remains available for a registered verifier to revalidate during
    live history replay; public report loading does not claim cryptographic
    proof of a human action or external verifier operation.
    """
    evidence_references = document.get("evidence_references")
    if (
        not isinstance(evidence_references, list)
        or any(not isinstance(reference, str) for reference in evidence_references)
        or len(evidence_references) != len(set(evidence_references))
    ):
        raise DecisionError("Persisted acceptance evidence references are malformed")
    evidence = tuple(evidence_references)
    _verify_references(artifacts, evidence)

    raw_criteria = document.get("criterion_decisions")
    if not isinstance(raw_criteria, list):
        raise DecisionError("Persisted criterion decisions are malformed")
    criteria: list[CriterionDecision] = []
    criterion_fields = set(CriterionDecision.__dataclass_fields__)
    for row in raw_criteria:
        if (
            not isinstance(row, dict)
            or set(row) != criterion_fields
            or not isinstance(row.get("binding"), dict)
            or set(row["binding"]) != set(EvaluationBinding.__dataclass_fields__)
            or not isinstance(row.get("evidence_references"), list)
        ):
            raise DecisionError("Persisted criterion decision is malformed")
        try:
            criteria.append(
                CriterionDecision(
                    criterion_id=row["criterion_id"],
                    status=row["status"],
                    method=row["method"],
                    actor=row["actor"],
                    binding=EvaluationBinding(**row["binding"]),
                    evidence_references=tuple(row["evidence_references"]),
                )
            )
        except (TypeError, ValueError) as error:
            raise DecisionError("Persisted criterion decision is malformed") from error
    checked_criteria = _validate_criteria(
        artifacts, item, binding, policy, tuple(criteria)
    )
    if any(
        not decision.evidence_references
        or any(reference not in evidence for reference in decision.evidence_references)
        for decision in checked_criteria
    ):
        raise AcceptanceBlockedError(
            "Persisted criterion evidence is not included in the decision"
        )

    raw_approvals = document.get("approvals")
    if not isinstance(raw_approvals, list):
        raise DecisionError("Persisted approval decisions are malformed")
    approvals: list[ApprovalDecision] = []
    approval_fields = set(ApprovalDecision.__dataclass_fields__)
    for row in raw_approvals:
        if (
            not isinstance(row, dict)
            or set(row) != approval_fields
            or not isinstance(row.get("binding"), dict)
            or set(row["binding"]) != set(EvaluationBinding.__dataclass_fields__)
            or not isinstance(row.get("evidence_references"), list)
        ):
            raise DecisionError("Persisted approval decision is malformed")
        try:
            approvals.append(
                ApprovalDecision(
                    gate_id=row["gate_id"],
                    status=row["status"],
                    actor=row["actor"],
                    binding=EvaluationBinding(**row["binding"]),
                    authority_reference=row["authority_reference"],
                    evidence_references=tuple(row["evidence_references"]),
                )
            )
        except (TypeError, ValueError) as error:
            raise DecisionError("Persisted approval decision is malformed") from error
    checked_approvals = _validate_approvals(
        artifacts, item, binding, policy, tuple(approvals)
    )
    if any(
        any(
            reference not in evidence
            for reference in (
                approval.authority_reference,
                *approval.evidence_references,
            )
        )
        for approval in checked_approvals
    ):
        raise AcceptanceBlockedError(
            "Persisted approval evidence is not included in the decision"
        )

    automatic_criteria = tuple(
        asdict(value) for value in checked_criteria if value.method == "automatic"
    )
    criterion_verifier_id = document.get("criterion_verifier_id")
    criterion_attestation_reference = document.get("criterion_attestation_reference")
    if automatic_criteria:
        if (
            not isinstance(criterion_verifier_id, str)
            or not criterion_verifier_id.strip()
            or "\x00" in criterion_verifier_id
            or not isinstance(criterion_attestation_reference, str)
            or not _DIGEST_RE.fullmatch(criterion_attestation_reference)
            or criterion_attestation_reference not in evidence
        ):
            raise AcceptanceBlockedError(
                "Persisted automatic criteria omit their retained attestation"
            )
        _validate_bound_authority_attestation(
            artifacts,
            criterion_attestation_reference,
            envelope_format=_CRITERION_ENVELOPE_FORMAT,
            authority_id=criterion_verifier_id,
            binding=binding,
            claims={
                "step_id": item.id,
                "criterion_texts": [criterion.text for criterion in item.criteria],
                "decisions": [asdict(value) for value in automatic_criteria],
            },
        )
    elif (
        criterion_verifier_id is not None or criterion_attestation_reference is not None
    ):
        raise DecisionError(
            "Persisted decision has an unexpected automatic-criterion attestation"
        )

    action = document.get("action")
    if action not in {"accept_pass", "accept_by_owner"}:
        raise DecisionError("Persisted decision action is invalid")
    human_responses = _human_response_bundle_from_document(action, document)
    human_attestation_reference = document.get("human_response_attestation_reference")
    if human_responses:
        if (
            not isinstance(human_attestation_reference, str)
            or not _DIGEST_RE.fullmatch(human_attestation_reference)
            or human_attestation_reference not in evidence
        ):
            raise AcceptanceBlockedError(
                "Persisted human responses omit their retained attestation"
            )
        _validate_bound_authority_attestation(
            artifacts,
            human_attestation_reference,
            envelope_format=_HUMAN_RESPONSE_ENVELOPE_FORMAT,
            authority_id=policy.human_authority_id,
            binding=binding,
            claims={
                "action": action,
                "policy_digest": policy.digest,
                "responses": human_responses,
            },
        )
    elif human_attestation_reference is not None:
        raise DecisionError(
            "Persisted decision has an unexpected human-response attestation"
        )


def _validate_review(
    artifacts: ArtifactStore,
    binding: EvaluationBinding,
    confirmed: ConfirmedPlan,
    policy: AcceptancePolicy,
    review: VerifiedReview | None,
    events: tuple[AuditEvent, ...],
) -> VerifiedReview:
    """Require the exact immutable independent review envelope."""

    if type(review) is not VerifiedReview:
        raise AcceptanceBlockedError("A verified independent review is required")
    review_binding = review.envelope.binding
    expected = (
        binding.run_id,
        binding.step_id,
        binding.plan_digest,
        binding.candidate_digest,
        binding.evaluation_id,
    )
    actual = (
        review_binding.run_id,
        review_binding.step_id,
        review_binding.plan_digest,
        review_binding.candidate_digest,
        review_binding.evaluation_id,
    )
    if actual != expected:
        raise StaleDecisionError("Review does not match the current evaluation")
    if review.evidence_kind != "observed_runtime":
        raise AcceptanceBlockedError(
            "Synthetic fixture reviews cannot authorize acceptance"
        )
    _validate_digest(review.digest, "review digest")
    try:
        artifacts.verify(review.digest)
    except Exception as error:
        raise AcceptanceBlockedError(
            "Verified review artifact is unavailable"
        ) from error
    try:
        prior_digests = _recorded_review_digests(
            artifacts,
            events,
            binding,
            confirmed,
            exclude_digest=review.digest,
        )
        if review.envelope.prior_review_digests != prior_digests:
            raise StaleDecisionError(
                "Review omits or reorders previously recorded review attempts"
            )
        history = load_review_history(
            artifacts,
            prior_digests,
            review_binding,
            allow_presentation_lineage=True,
        )
        for event in events:
            if event.event_type != "review_recorded":
                continue
            envelope = _read_stored_review(artifacts, event.evidence[0])
            if (
                envelope.binding.run_id == binding.run_id
                and envelope.binding.step_id == binding.step_id
            ):
                _verify_review_event_provenance(artifacts, events, event, envelope)
        finding_ids = tuple(
            dict.fromkeys(
                finding.finding_id
                for historical in history
                for finding in historical.envelope.findings
            )
        )
        expectation = ReviewExpectation(
            binding=review_binding,
            reviewer_profile_id=policy.reviewer_profile_id,
            reviewer_profile_version=policy.reviewer_profile_version,
            prior_finding_ids=finding_ids,
            prior_review_digests=prior_digests,
        )
        loaded = load_verified_review(
            artifacts,
            review.digest,
            expectation,
            allow_presentation_lineage=True,
        )
    except AcceptanceBlockedError:
        raise
    except Exception as error:
        raise AcceptanceBlockedError(
            "Review history or immutable review envelope could not be revalidated"
        ) from error
    if loaded != review:
        raise AcceptanceBlockedError("Review object differs from its retained envelope")
    return loaded


def _verify_review_event_provenance(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    review_event: AuditEvent,
    envelope: ReviewEnvelope,
) -> None:
    """Verify a retained review against its earlier evaluation and authority."""

    if review_event.stage != "reviewed" or len(review_event.evidence) != 2:
        raise DecisionError("Malformed review audit event")
    review_binding = envelope.binding
    evaluations = [
        event
        for event in events
        if event.event_type == "evaluation_started"
        and event.version < review_event.version
        and _evaluation_binding(artifacts, event).evaluation_id
        == review_binding.evaluation_id
    ]
    if len(evaluations) != 1:
        raise DecisionError("Recorded review has no unique earlier evaluation")
    evaluation_event = evaluations[0]
    binding = _evaluation_binding(artifacts, evaluation_event)
    if (
        binding.run_id != review_binding.run_id
        or binding.step_id != review_binding.step_id
        or binding.plan_digest != review_binding.plan_digest
        or binding.candidate_digest != review_binding.candidate_digest
    ):
        raise DecisionError("Recorded review differs from its evaluation")
    policy = _evaluation_policy(artifacts, evaluation_event)
    confirmed, _ = _load_plan_item(artifacts, binding)
    _require_policy_owner(policy, confirmed)
    if (
        envelope.reviewer_profile_id != policy.reviewer_profile_id
        or envelope.reviewer_profile_version != policy.reviewer_profile_version
    ):
        raise DecisionError(
            "Recorded review profile differs from its evaluation policy"
        )
    _verify_persisted_runtime_review(
        artifacts,
        binding,
        review_event.evidence[0],
        review_event.evidence[1],
    )


def _require_latest_review(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    binding: EvaluationBinding,
    review: VerifiedReview,
) -> str:
    """Require the supplied review and return its provenance record reference."""

    latest = next(
        (event for event in reversed(events) if event.event_type == "review_recorded"),
        None,
    )
    evaluations = [
        event
        for event in events
        if event.event_type == "evaluation_started"
        and _evaluation_binding(artifacts, event) == binding
    ]
    if (
        latest is None
        or len(latest.evidence) != 2
        or latest.evidence[0] != review.digest
        or latest.actor != review.envelope.binding.reviewer_session_id
        or review.envelope.binding.evaluation_id != binding.evaluation_id
        or len(evaluations) != 1
        or latest.version <= evaluations[0].version
    ):
        raise StaleDecisionError(
            "Acceptance requires the latest review for this evaluation"
        )
    return latest.evidence[1]


def _validate_owner_override(
    artifacts: ArtifactStore,
    policy: AcceptancePolicy,
    binding: EvaluationBinding,
    review: VerifiedReview,
    override: OwnerOverride | None,
    actor: str,
) -> None:
    """Require an explicit Owner exception covering the verified judgment."""

    if (
        override is None
        or actor != policy.owner_id
        or override.actor != policy.owner_id
    ):
        raise UnauthorizedDecisionError(
            "Only the configured Owner may accept by override"
        )
    if review.envelope.verdict == "PASS" and not review.envelope.findings:
        raise AcceptanceBlockedError(
            "Owner non-PASS acceptance must override a non-PASS judgment or waive findings"
        )
    if override.original_judgment != review.envelope.verdict:
        raise StaleDecisionError(
            "Owner override does not preserve the original judgment"
        )
    finding_ids = tuple(value.finding_id for value in review.envelope.findings)
    if (
        not isinstance(override.covered_finding_ids, tuple)
        or any(not isinstance(value, str) for value in override.covered_finding_ids)
        or len(set(override.covered_finding_ids)) != len(override.covered_finding_ids)
        or override.covered_finding_ids != finding_ids
    ):
        raise AcceptanceBlockedError(
            "Owner override must cover every active review finding in review order"
        )
    _validate_text(override.rationale, "override rationale")
    _verify_references(artifacts, override.evidence_references)
    if not override.evidence_references:
        raise AcceptanceBlockedError("Owner override requires retained evidence")


def _validate_rejection(
    artifacts: ArtifactStore,
    policy: AcceptancePolicy,
    binding: EvaluationBinding,
    rejection: RejectionFeedback,
) -> None:
    """Require a current authorized actor and retained rejection rationale."""

    _validate_actor(rejection.actor, "rejection actor")
    if rejection.actor != policy.owner_id and rejection.actor not in {
        item.approver_id for item in policy.approval_requirements
    }:
        raise UnauthorizedDecisionError("Actor is not authorized to reject this step")
    _validate_text(rejection.rationale, "rejection rationale")
    _validate_text(rejection.feedback, "rejection feedback")
    _validate_digest(rejection.authority_reference, "rejection authority")
    _verify_references(
        artifacts,
        (rejection.authority_reference, *rejection.evidence_references),
    )
    # The binding is explicitly consumed to make this check's scope clear and
    # to guard future extensions that add decision-specific fields.
    if not binding.evaluation_id:
        raise StaleDecisionError("A rejection needs a current evaluation")


def _verify_references(artifacts: ArtifactStore, references: tuple[str, ...]) -> None:
    """Require a nonempty tuple of unique, durable evidence digests."""

    if not isinstance(references, tuple) or not references:
        raise AcceptanceBlockedError("Evidence references are required")
    if any(not isinstance(reference, str) for reference in references):
        raise DecisionError("Evidence references must be digest strings")
    if len(set(references)) != len(references):
        raise DecisionError("Duplicate evidence references are not allowed")
    for reference in references:
        _validate_digest(reference, "evidence reference")
        try:
            artifacts.verify(reference)
        except Exception as error:
            raise AcceptanceBlockedError(
                "Referenced evidence is unavailable"
            ) from error


def _decision_document(
    *,
    action: DecisionAction,
    binding: EvaluationBinding,
    actor: str,
    review_digest: str | None,
    cumulative_attestation_digest: str | None,
    criterion_decisions: tuple[CriterionDecision, ...],
    approvals: tuple[ApprovalDecision, ...],
    owner_override: dict[str, object] | None,
    rejection: RejectionFeedback | None,
    human_response_attestation_reference: str | None,
    evidence_references: tuple[str, ...],
    criterion_verifier_id: str | None = None,
    criterion_attestation_reference: str | None = None,
) -> dict[str, object]:
    """Serialize one canonical decision artifact for its audit event."""

    return {
        "format": _RECORD_FORMAT,
        "action": action,
        "binding": asdict(binding),
        "actor": actor,
        "review_digest": review_digest,
        "cumulative_attestation_digest": cumulative_attestation_digest,
        "criterion_decisions": [asdict(value) for value in criterion_decisions],
        "criterion_verifier_id": criterion_verifier_id,
        "criterion_attestation_reference": criterion_attestation_reference,
        "approvals": [asdict(value) for value in approvals],
        "owner_override": owner_override,
        "rejection": asdict(rejection) if rejection is not None else None,
        "human_response_attestation_reference": human_response_attestation_reference,
        "evidence_references": list(evidence_references),
    }


def _unique_references(references: tuple[str, ...]) -> tuple[str, ...]:
    """Return ordered unique references, rejecting malformed entries."""

    if not isinstance(references, tuple) or any(
        not isinstance(reference, str) for reference in references
    ):
        raise DecisionError("Evidence references must be an immutable string tuple")
    result = tuple(dict.fromkeys(references))
    for reference in result:
        _validate_digest(reference, "evidence reference")
    return result


def _digest(value: bytes) -> str:
    """Return the SHA-256 digest of canonical bytes."""

    return hashlib.sha256(value).hexdigest()


def _json_bytes(value: object) -> bytes:
    """Encode deterministic UTF-8 JSON suitable for content addressing."""

    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
