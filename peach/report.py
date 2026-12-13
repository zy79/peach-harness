"""Build and verify sealed reports for completed implementation plans.

The final report is the durable closure record for every mapped source item
and every accepted execution step. A run with accepted steps cannot be marked
completed until this artifact can be reopened and replayed against the exact
confirmed plan and acceptance history.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from .artifacts import (
    ArtifactStore,
    RunLifecycleConflictError,
    parse_utc_timestamp,
    utc_timestamp,
)
from .candidate import CandidateError, load_candidate_seal
from .decisions import (
    AcceptancePolicy,
    AcceptanceBlockedError,
    DecisionError,
    EvaluationBinding,
    StepDecisionResult,
    VerifiedCumulativeChecks,
    _DECISION_FIELDS,
    _RECORD_FORMAT,
    _accepted_steps,
    _evaluation_binding,
    _evaluation_policy,
    _event_step_id,
    _is_plan_digest_in_presentation_lineage,
    _record_document,
    _require_policy_owner,
    _validate_decision_lifecycle,
    _validate_persisted_decision_gates,
    _validate_terminal_history,
    load_accepted_step_result,
    revalidate_final_cumulative_checks,
    validate_persisted_cumulative_checks,
    validate_persisted_runtime_review_provenance,
)
from .plan import (
    ConfirmedPlan,
    PlanItem,
    PlanReconciliationRequired,
    SourceSpan,
    load_confirmed_plan,
    load_confirmed_plan_record,
)
from .review import (
    ReviewExpectation,
    ReviewEnvelope,
    ReviewProtocolError,
    VerifiedReview,
    _read_stored_review,
    load_review_history,
    verify_review_envelope,
)
from .sessions import (
    HandoverPacket,
    HandoverReceipt,
    SessionContractError,
    SessionScope,
    validate_native_session_id,
    verify_handover_receipt,
)
from .state import (
    _RUN_PLAN_BINDING_FORMAT,
    _TERMINAL_RUN_STAGES,
    _read_run_start_bindings,
)

if TYPE_CHECKING:
    from .state import AuditEvent, RunState, StateStore


_DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
_ATTEMPT_EVENT_ROLES = {
    "coder_attempt_started": "coder",
    "self_review_clear": "self-review",
    "self_review_findings": "self-review",
    "checks_passed": "checks",
    "checks_failed": "checks",
    "review_recorded": "reviewer",
    "dispute_review_recorded": "dispute-review",
    "handover_confirmed": "handover",
    "plan_final_checks_passed": "plan-final-check",
    "plan_final_checks_failed": "plan-final-check",
}
_STEP_RUN_REQUEST_FIELDS = {
    "run_id",
    "step_id",
    "plan_digest",
    "execution_revision",
    "check_contract_digest",
    "workspace_identity_digest",
    "implementation_prompt",
    "reviewer_prompt",
    "coder_scope",
    "next_step_id",
    "handover_scope",
    "max_fix_attempts",
    "max_review_attempts",
}
_REPORT_FORMAT = "peach-final-workflow-report-1"
_CHECK_ATTEMPT_FORMAT = "peach-final-check-attempt-2"
_SELF_REVIEW_HANDBACK_FORMAT = "peach-self-review-handback-1"
_CHECK_HANDBACK_FORMAT = "peach-check-handback-1"
_REPORT_FIELDS = {
    "format",
    "run_id",
    "plan_digest",
    "execution_revision",
    "check_contract_digest",
    "workspace_identity_digest",
    "final_candidate_digest",
    "completed_at",
    "completion_checks",
    "steps",
    "items",
    "limitations",
}
_STEP_FIELDS = {
    "step_id",
    "plan_digest",
    "action",
    "accepted_event_version",
    "decision_digest",
    "review_digest",
    "candidate_digest",
    "evidence_references",
}
_ITEM_FIELDS = {
    "item_id",
    "kind",
    "text",
    "source_span",
    "source_id",
    "parent_id",
    "disposition",
    "related_step_id",
    "rationale",
    "evidence_references",
}
_CHECK_ATTEMPT_FIELDS = {
    "format",
    "run_id",
    "attempt_id",
    "binding",
    "passed",
    "attestation_reference",
    "qualification_reference",
    "receipt_references",
    "check_evidence_references",
    "cumulative_attempt_ids",
    "attempt_set_digest",
    "handback_evidence_references",
    "handback_event_version",
}


class FinalReportError(ValueError):
    """A final workflow report is missing, malformed, or inconsistent."""


def _register_attempt_role(
    attempt_roles: dict[str, str],
    attempt_id: str | None,
    role: str,
    *,
    error_type: type[Exception],
) -> None:
    """Register one logical command attempt and reject identity collisions.

    Related lifecycle events such as a coder handback are not registered
    separately because they repeat the ID of the corresponding start event.
    Callers register one claim per logical command and use the same registry
    for audit events and retained receipt attempts.
    """
    if not isinstance(attempt_id, str) or not attempt_id.strip():
        raise error_type(f"The {role} attempt has no valid identity")
    previous_role = attempt_roles.get(attempt_id)
    if previous_role is not None:
        if previous_role != role:
            raise error_type(
                "A run attempt ID is reused across roles; distinct roles cannot "
                "reuse one attempt identity"
            )
        if role == "self-review":
            raise error_type(
                "Accepted self-review attempt reuses the self-review attempt ID"
            )
        raise error_type(f"A {role} attempt ID is reused within the run")
    attempt_roles[attempt_id] = role


def _event_attempt_roles(
    events: tuple[AuditEvent, ...],
    *,
    error_type: type[Exception] = FinalReportError,
) -> dict[str, str]:
    """Build the typed registry for logical attempts found in audit history.

    Lifecycle events that merely reference an existing attempt (handbacks,
    coder dispute submissions, and saved repair contexts) are intentionally
    omitted. Their source validators bind them to the unique start or command
    event that owns that attempt ID. A missing ID is left to the boundary
    validator: incomplete recovery history may contain an unaccepted legacy
    event without an ID, while accepted and completed transitions require one.
    Legacy ready-stage checkpoints can also retain short self-review and check
    events that are superseded by fresh gates after recovery. Those events do
    not establish command ownership; accepted gates require full records.
    """
    attempt_roles: dict[str, str] = {}
    for event in events:
        role = _ATTEMPT_EVENT_ROLES.get(event.event_type)
        if (event.event_type == "self_review_clear" and len(event.evidence) != 3) or (
            event.event_type == "checks_passed" and len(event.evidence) < 5
        ):
            continue
        if role is not None and event.attempt_id is not None:
            _register_attempt_role(
                attempt_roles,
                event.attempt_id,
                role,
                error_type=error_type,
            )
    return attempt_roles


class FinalReportReplayError(FinalReportError):
    """A report does not match the authoritative accepted run history."""


def _require_matching_report_store(
    artifacts: ArtifactStore,
    state: StateStore,
) -> None:
    """Require state and artifacts to come from one authoritative store."""
    if state.artifacts is not artifacts:
        raise FinalReportError(
            "Final workflow report and run state use different artifact stores"
        )


def _read_report_run_state(state: StateStore, run_id: str) -> RunState | None:
    """Read run state through the public report error boundary.

    ``StateStore`` rejects noncanonical persisted stages with a lifecycle
    exception. Report callers expose ``FinalReportError`` consistently so
    callers do not need to know which storage validator rejected the state.
    """
    try:
        return state.get_state(run_id)
    except RunLifecycleConflictError as error:
        raise FinalReportError("Final report lifecycle state is malformed") from error


def _validate_report_history(
    artifacts: ArtifactStore,
    state: StateStore,
    digest: str,
    *,
    run_id: str,
    events: tuple[AuditEvent, ...],
    run_state: RunState,
) -> None:
    """Replay structured accepted evidence and normalize history failures."""
    try:
        validate_final_report_for_completion(
            artifacts,
            state,
            digest,
            run_id=run_id,
            events=events,
            run_state=run_state,
        )
    except FinalReportError as error:
        raise FinalReportReplayError(
            "Final workflow report does not match its accepted run history"
        ) from error
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportReplayError(
            "Final workflow report does not match its accepted run history"
        ) from error


@dataclass(frozen=True)
class _AcceptedStepLifecycle:
    """Validated coder handback that produced one accepted step."""

    handback_event: AuditEvent
    coder_session_id: str
    coder_scope: SessionScope
    coder_attempt_id: str
    self_review_attempt_id: str
    checks_attempt_id: str
    check_evidence_references: tuple[str, ...]
    reviewer_attempt_id: str


def validate_run_plan_binding(
    artifacts: ArtifactStore,
    run_id: str,
    confirmed: ConfirmedPlan,
    events: tuple[AuditEvent, ...],
    *,
    check_contract_digest: str,
    workspace_identity_digest: str,
) -> str:
    """Verify that run-start evidence binds this run to the final plan scope.

    A presentation-only plan record may descend from the original run binding
    while retaining its execution revision. A new revision, workspace, check
    contract, malformed artifact, or incomplete start event cannot be rebound
    during report replay.
    """
    if (
        not events
        or events[0].run_id != run_id
        or events[0].version != 1
        or events[0].event_type != "run_started"
        or events[0].stage != "ready"
        or not events[0].evidence
    ):
        raise FinalReportError("Run history has no canonical plan-bound start")
    try:
        binding_records = _read_run_start_bindings(artifacts, events[0].evidence)
    except RunLifecycleConflictError as error:
        raise FinalReportError(
            "Run-start plan evidence is unavailable or corrupt"
        ) from error
    if len(binding_records) != 1:
        raise FinalReportError(
            "Run history must contain exactly one plan-bound start reference"
        )
    _binding_reference, encoded, binding = binding_records[0]
    if (
        not isinstance(binding, dict)
        or set(binding)
        != {
            "format",
            "run_id",
            "plan_digest",
            "execution_revision",
            "check_contract_digest",
            "workspace_identity_digest",
        }
        or _canonical_json(binding) != encoded
        or binding.get("format") != _RUN_PLAN_BINDING_FORMAT
    ):
        raise FinalReportError("Run-start plan binding has an invalid format")
    plan_digest = binding.get("plan_digest")
    if (
        binding.get("run_id") != run_id
        or binding.get("execution_revision") != confirmed.execution_revision
        or binding.get("check_contract_digest") != check_contract_digest
        or binding.get("workspace_identity_digest") != workspace_identity_digest
        or not isinstance(plan_digest, str)
        or _DIGEST_RE.fullmatch(plan_digest) is None
        or not _is_plan_ancestor(artifacts, confirmed, plan_digest)
    ):
        raise FinalReportError(
            "Run-start binding differs from the final report plan contract"
        )
    return plan_digest


def _canonical_json(value: object) -> bytes:
    """Encode deterministic UTF-8 JSON for content-addressed report storage."""
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as error:
        raise FinalReportError("Final report cannot be encoded canonically") from error


def _require_text(value: object, label: str, *, empty: bool = False) -> str:
    """Return report text after rejecting non-text and disallowed blanks."""
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise FinalReportError(f"Final report {label} is invalid")
    return value


def _require_digest(value: object, label: str) -> str:
    """Require one lowercase SHA-256 digest in a report field."""
    if not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None:
        raise FinalReportError(f"Final report {label} is invalid")
    return value


def _accepted_ancestor(
    item: PlanItem,
    by_id: dict[str, PlanItem],
    accepted_ids: frozenset[str],
) -> str | None:
    """Find the closest dispatchable accepted parent for a mapped item."""
    parent_id = item.parent_id
    seen: set[str] = set()
    while parent_id is not None:
        if parent_id in seen:
            raise FinalReportError("Confirmed plan item ancestry contains a cycle")
        seen.add(parent_id)
        if parent_id in accepted_ids:
            return parent_id
        parent = by_id.get(parent_id)
        if parent is None:
            raise FinalReportError("Confirmed plan item parent is unavailable")
        parent_id = parent.parent_id
    return None


def _is_plan_ancestor(
    artifacts: ArtifactStore,
    confirmed: ConfirmedPlan,
    digest: str,
) -> bool:
    """Accept only a record in this plan's unchanged execution revision."""
    current = confirmed
    seen: set[str] = set()
    while True:
        if current.execution_revision != confirmed.execution_revision:
            return False
        if current.artifact_digest == digest:
            return True
        if current.artifact_digest in seen:
            return False
        seen.add(current.artifact_digest)
        previous_digest = current.previous_record_digest
        if previous_digest is None:
            return False
        try:
            current = load_confirmed_plan_record(artifacts, previous_digest)
        except (OSError, TypeError, ValueError):
            return False


def build_final_check_attempt_document(
    run_id: str,
    attempt_id: str,
    binding: EvaluationBinding,
    completion_checks: VerifiedCumulativeChecks,
    check_evidence_references: tuple[str, ...],
    handback_evidence_references: tuple[str, ...],
    handback_event_version: int,
) -> dict[str, object]:
    """Bind one successful final check attempt to its evaluation evidence."""
    _require_text(run_id, "run identity")
    _require_text(attempt_id, "final check attempt")
    if (
        not isinstance(binding, EvaluationBinding)
        or not isinstance(completion_checks, VerifiedCumulativeChecks)
        or binding.run_id != run_id
        or completion_checks.binding != binding
        or not isinstance(check_evidence_references, tuple)
        or not isinstance(handback_evidence_references, tuple)
        or type(handback_event_version) is not int
        or handback_event_version < 1
    ):
        raise FinalReportError("Final check attempt binding is malformed")
    receipt_references = tuple(
        receipt.receipt_digest for receipt in completion_checks.receipts
    )
    if (
        not check_evidence_references
        or any(
            not isinstance(reference, str) or _DIGEST_RE.fullmatch(reference) is None
            for reference in check_evidence_references
        )
        or len(check_evidence_references) != len(set(check_evidence_references))
        or not handback_evidence_references
        or any(
            not isinstance(reference, str) or _DIGEST_RE.fullmatch(reference) is None
            for reference in handback_evidence_references
        )
        or len(handback_evidence_references) != len(set(handback_evidence_references))
        or not completion_checks.attempt_ids
        or len(completion_checks.attempt_ids) != len(set(completion_checks.attempt_ids))
        or not receipt_references
        or len(receipt_references) != len(set(receipt_references))
    ):
        raise FinalReportError("Final check attempt evidence is incomplete")
    return {
        "format": _CHECK_ATTEMPT_FORMAT,
        "run_id": run_id,
        "attempt_id": attempt_id,
        "binding": asdict(binding),
        "passed": True,
        "attestation_reference": completion_checks.attestation_reference,
        "qualification_reference": completion_checks.qualification_reference,
        "receipt_references": list(receipt_references),
        "check_evidence_references": list(check_evidence_references),
        "cumulative_attempt_ids": list(completion_checks.attempt_ids),
        "attempt_set_digest": completion_checks.attempt_set_digest,
        "handback_evidence_references": list(handback_evidence_references),
        "handback_event_version": handback_event_version,
    }


def seal_final_check_attempt(
    artifacts: ArtifactStore, document: dict[str, object]
) -> str:
    """Publish, reopen, and verify one canonical successful check-attempt record."""
    encoded = _canonical_json(document)
    try:
        digest = artifacts.publish(encoded)
        artifacts.verify(digest)
        loaded = load_final_check_attempt(artifacts, digest)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError("Final check attempt could not be sealed") from error
    if loaded != document or hashlib.sha256(encoded).hexdigest() != digest:
        raise FinalReportError("Sealed final check attempt differs from its source")
    return digest


def load_final_check_attempt(
    artifacts: ArtifactStore,
    digest: str,
) -> dict[str, object]:
    """Load and validate the strict structure of a final check-attempt record."""
    _require_digest(digest, "final check attempt digest")
    try:
        artifacts.verify(digest)
        encoded = artifacts.read(digest)
        document = json.loads(encoded)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError("Final check attempt is unavailable") from error
    if (
        not isinstance(document, dict)
        or set(document) != _CHECK_ATTEMPT_FIELDS
        or document.get("format") != _CHECK_ATTEMPT_FORMAT
        or _canonical_json(document) != encoded
        or hashlib.sha256(encoded).hexdigest() != digest
    ):
        raise FinalReportError("Final check attempt has an invalid format")
    _require_text(document.get("run_id"), "check attempt run identity")
    _require_text(document.get("attempt_id"), "check attempt identity")
    binding = _validate_evaluation_binding(
        document.get("binding"), "final check attempt"
    )
    if binding.run_id != document["run_id"]:
        raise FinalReportError("Final check attempt belongs to another run")
    if document.get("passed") is not True:
        raise FinalReportError("Final check attempt did not pass")
    for field in (
        "attestation_reference",
        "qualification_reference",
        "attempt_set_digest",
    ):
        _require_digest(document.get(field), field.replace("_", " "))
    _validate_references(document.get("receipt_references"), "check attempt receipts")
    _validate_references(
        document.get("check_evidence_references"), "check attempt output"
    )
    _validate_references(
        document.get("handback_evidence_references"), "check attempt handback"
    )
    handback_event_version = document.get("handback_event_version")
    if type(handback_event_version) is not int or handback_event_version < 1:
        raise FinalReportError("Final check handback event version is malformed")
    evidence_references = (
        document["attestation_reference"],
        document["qualification_reference"],
        *document["receipt_references"],
        *document["check_evidence_references"],
        *document["handback_evidence_references"],
    )
    for reference in evidence_references:
        try:
            artifacts.verify(reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError(
                "Final check attempt evidence is unavailable"
            ) from error
    attempt_ids = document.get("cumulative_attempt_ids")
    if (
        not isinstance(attempt_ids, list)
        or not attempt_ids
        or any(not isinstance(value, str) or not value.strip() for value in attempt_ids)
        or len(attempt_ids) != len(set(attempt_ids))
        or hashlib.sha256(_canonical_json(attempt_ids)).hexdigest()
        != document["attempt_set_digest"]
    ):
        raise FinalReportError("Final check attempt IDs are malformed")
    return document


def build_final_report_document(
    artifacts: ArtifactStore,
    confirmed: ConfirmedPlan,
    run_id: str,
    accepted_results: tuple[
        tuple[EvaluationBinding, VerifiedReview, StepDecisionResult], ...
    ],
    *,
    completion_checks: VerifiedCumulativeChecks,
    completion_check_attempt_id: str,
    completion_check_attempt_reference: str,
    completion_check_evidence_references: tuple[str, ...],
    completed_at: str | None = None,
) -> dict[str, object]:
    """Create a source-ordered completion report from verified step results.

    Every dispatchable plan item must have exactly one accepted result in
    confirmed source order. Non-dispatchable items remain visible in the
    report as mapped context or as items covered by an accepted step.

    Args:
        confirmed: The exact Owner-confirmed plan revision for this run.
        run_id: The immutable run identity recorded by the state store.
        accepted_results: Replayed binding, review, and acceptance records.
        completion_checks: Fresh cumulative receipts for the complete plan.
        completion_check_attempt_id: Attempt that ran the final checks.
        completion_check_attempt_reference: Sealed record for that exact attempt.
        completion_check_evidence_references: Output references from that run.
        completed_at: Optional canonical UTC timestamp used for deterministic
            verification of an already sealed report.

    Returns:
        A JSON-native report document ready for canonical sealing.

    Raises:
        FinalReportError: If accepted evidence does not close the plan.
    """
    _require_text(run_id, "run identity")
    if not isinstance(accepted_results, tuple):
        raise FinalReportError("Final report step results are malformed")
    expected_items = confirmed.mapping.dispatchable_items
    expected_ids = tuple(item.id for item in expected_items)
    actual_ids = tuple(binding.step_id for binding, _, _ in accepted_results)
    if not expected_ids or actual_ids != expected_ids:
        raise FinalReportError(
            "Accepted step history does not close the confirmed plan in order"
        )
    _require_text(completion_check_attempt_id, "final check attempt")
    _require_digest(completion_check_attempt_reference, "final check attempt reference")
    if (
        not isinstance(completion_checks, VerifiedCumulativeChecks)
        or not isinstance(completion_check_evidence_references, tuple)
        or not completion_check_evidence_references
        or any(
            not isinstance(reference, str) or _DIGEST_RE.fullmatch(reference) is None
            for reference in completion_check_evidence_references
        )
        or len(completion_check_evidence_references)
        != len(set(completion_check_evidence_references))
    ):
        raise FinalReportError("Final cumulative check evidence is incomplete")

    step_rows: list[dict[str, object]] = []
    evidence_by_step: dict[str, tuple[str, ...]] = {}
    final_candidate_digest: str | None = None
    check_contract_digest: str | None = None
    workspace_identity_digest: str | None = None
    for item, (binding, review, decision) in zip(
        expected_items, accepted_results, strict=True
    ):
        if (
            binding.run_id != run_id
            or binding.step_id != item.id
            or not _is_plan_ancestor(artifacts, confirmed, binding.plan_digest)
            or binding.execution_revision != confirmed.execution_revision
            or decision.event.run_id != run_id
            or decision.event.stage != "step_accepted"
            or decision.event.event_type
            not in {"step_accepted_pass", "step_accepted_by_owner"}
            or decision.event.evidence[0:1] != (decision.record_digest,)
            or decision.action not in {"accept_pass", "accept_by_owner"}
            or review.digest not in decision.event.evidence
        ):
            raise FinalReportError(
                "A final report step result differs from its accepted history"
            )
        if check_contract_digest is None:
            check_contract_digest = binding.check_contract_digest
            workspace_identity_digest = binding.workspace_identity_digest
        elif (
            binding.check_contract_digest != check_contract_digest
            or binding.workspace_identity_digest != workspace_identity_digest
        ):
            raise FinalReportError(
                "Accepted steps do not share one check and workspace contract"
            )
        evidence = tuple(dict.fromkeys(decision.event.evidence))
        if any(_DIGEST_RE.fullmatch(value) is None for value in evidence):
            raise FinalReportError("Accepted step evidence is malformed")
        evidence_by_step[item.id] = evidence
        final_candidate_digest = binding.candidate_digest
        step_rows.append(
            {
                "step_id": item.id,
                "plan_digest": binding.plan_digest,
                "action": decision.action,
                "accepted_event_version": decision.event.version,
                "decision_digest": decision.record_digest,
                "review_digest": review.digest,
                "candidate_digest": binding.candidate_digest,
                "evidence_references": list(evidence),
            }
        )

    if (
        final_candidate_digest is None
        or check_contract_digest is None
        or workspace_identity_digest is None
    ):
        raise FinalReportError("Final report has no final accepted candidate")

    by_id = {item.id: item for item in confirmed.mapping.items}
    if len(by_id) != len(confirmed.mapping.items):
        raise FinalReportError("Confirmed plan contains duplicate source item IDs")
    accepted_ids = frozenset(expected_ids)
    item_rows: list[dict[str, object]] = []
    for item in confirmed.mapping.items:
        if item.dispatchable:
            if item.id not in accepted_ids:
                raise FinalReportError("A dispatchable source item is unaccepted")
            disposition = "accepted"
            related_step_id: str | None = item.id
            rationale = "Accepted under the recorded step decision."
            evidence = evidence_by_step[item.id]
        else:
            related_step_id = _accepted_ancestor(item, by_id, accepted_ids)
            if related_step_id is not None:
                disposition = "covered_by_accepted_step"
                rationale = (
                    "Mapped under the accepted execution step and retained in its "
                    "source item closure."
                )
                evidence = evidence_by_step[related_step_id]
            else:
                disposition = "retained_as_non_executable_context"
                rationale = (
                    "The confirmed mapping does not designate this source item "
                    "for execution; its original text and location remain recorded."
                )
                evidence = (confirmed.artifact_digest,)
        item_rows.append(
            {
                "item_id": item.id,
                "kind": item.kind,
                "text": item.text,
                "source_span": asdict(item.source_span),
                "source_id": item.source_id,
                "parent_id": item.parent_id,
                "disposition": disposition,
                "related_step_id": related_step_id,
                "rationale": rationale,
                "evidence_references": list(evidence),
            }
        )

    timestamp = utc_timestamp(completed_at or datetime.now(UTC))
    return {
        "format": _REPORT_FORMAT,
        "run_id": run_id,
        "plan_digest": confirmed.artifact_digest,
        "execution_revision": confirmed.execution_revision,
        "check_contract_digest": check_contract_digest,
        "workspace_identity_digest": workspace_identity_digest,
        "final_candidate_digest": final_candidate_digest,
        "completed_at": timestamp,
        "completion_checks": {
            "binding": asdict(completion_checks.binding),
            "attestation_reference": completion_checks.attestation_reference,
            "attempt_id": completion_check_attempt_id,
            "attempt_reference": completion_check_attempt_reference,
            "passed": True,
            "evidence_references": list(completion_check_evidence_references),
        },
        "steps": step_rows,
        "items": item_rows,
        "limitations": [],
    }


def seal_final_report(
    artifacts: ArtifactStore,
    document: dict[str, object],
    *,
    state: StateStore,
) -> str:
    """Seal a report only after replaying its current accepted run history.

    The returned digest is a pre-completion artifact. It becomes a public
    completed report only after the same StateStore commits a terminal event
    that references it.
    """
    _require_matching_report_store(artifacts, state)
    digest = _seal_final_report_document(artifacts, document)
    run_id = str(document["run_id"])
    current_state = _read_report_run_state(state, run_id)
    if current_state is None or current_state.ended:
        raise FinalReportError("A report can only be sealed for an open run")
    try:
        events = state.audit_events(run_id)
    except RunLifecycleConflictError as error:
        raise FinalReportReplayError(
            "Final workflow report audit history is malformed"
        ) from error
    _validate_report_history(
        artifacts,
        state,
        digest,
        run_id=run_id,
        events=events,
        run_state=current_state,
    )
    return digest


def _seal_final_report_document(
    artifacts: ArtifactStore,
    document: dict[str, object],
) -> str:
    """Seal and structurally validate a report without authorizing completion.

    This private helper exists for internal transition replay and tests that
    construct candidate bundles. Callers cannot use its result as an accepted
    report; public completion sealing requires the current authoritative
    ``StateStore`` history.
    """
    _validate_report_steps_against_plan(artifacts, document)
    encoded = _canonical_json(document)
    try:
        digest = artifacts.publish(encoded)
        artifacts.verify(digest)
        loaded = _load_final_report_document(artifacts, digest)
    except FinalReportError:
        raise
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError("Final workflow report could not be sealed") from error
    if loaded != document or hashlib.sha256(encoded).hexdigest() != digest:
        raise FinalReportError("Sealed final workflow report differs from its source")
    return digest


def _load_final_report_document(
    artifacts: ArtifactStore,
    digest: str,
) -> dict[str, object]:
    """Read canonical report bytes and validate their structured evidence.

    This internal parser does not establish that the report was accepted by a
    completed run. Public callers use ``load_final_report`` with the
    authoritative StateStore so a self-consistent artifact bundle cannot
    stand in for the durable terminal transition.
    """
    _require_digest(digest, "artifact digest")
    try:
        artifacts.verify(digest)
        encoded = artifacts.read(digest)
        document = json.loads(encoded)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError("Final workflow report is unavailable") from error
    if (
        not isinstance(document, dict)
        or set(document) != _REPORT_FIELDS
        or document.get("format") != _REPORT_FORMAT
        or _canonical_json(document) != encoded
        or hashlib.sha256(encoded).hexdigest() != digest
    ):
        raise FinalReportError("Final workflow report has an invalid format")
    _require_text(document.get("run_id"), "run identity")
    for field in (
        "plan_digest",
        "execution_revision",
        "check_contract_digest",
        "workspace_identity_digest",
        "final_candidate_digest",
    ):
        _require_digest(document.get(field), field.replace("_", " "))
    completed_at = _require_text(document.get("completed_at"), "timestamp")
    try:
        if utc_timestamp(completed_at) != completed_at:
            raise FinalReportError("Final report timestamp is not canonical UTC")
        if parse_utc_timestamp(completed_at) > datetime.now(UTC):
            raise FinalReportError("Final report timestamp cannot be in the future")
    except FinalReportError:
        raise
    except ValueError as error:
        raise FinalReportError("Final report timestamp is invalid") from error

    completion_checks = document.get("completion_checks")
    if (
        not isinstance(completion_checks, dict)
        or set(completion_checks)
        != {
            "binding",
            "attestation_reference",
            "attempt_id",
            "attempt_reference",
            "passed",
            "evidence_references",
        }
        or completion_checks.get("passed") is not True
    ):
        raise FinalReportError("Final completion checks are malformed")
    _validate_evaluation_binding(
        completion_checks.get("binding"), "final completion check"
    )
    _require_digest(
        completion_checks.get("attestation_reference"),
        "completion check attestation",
    )
    _require_text(completion_checks.get("attempt_id"), "final check attempt")
    _require_digest(
        completion_checks.get("attempt_reference"),
        "final check attempt reference",
    )
    _validate_references(
        completion_checks.get("evidence_references"), "completion checks"
    )
    attempt_record = load_final_check_attempt(
        artifacts, completion_checks["attempt_reference"]
    )
    if (
        attempt_record["run_id"] != document["run_id"]
        or attempt_record["attempt_id"] != completion_checks["attempt_id"]
        or attempt_record["binding"] != completion_checks["binding"]
        or attempt_record["attestation_reference"]
        != completion_checks["attestation_reference"]
        or attempt_record["check_evidence_references"]
        != completion_checks["evidence_references"]
    ):
        raise FinalReportError(
            "Final completion checks differ from their sealed attempt record"
        )

    steps = document.get("steps")
    if not isinstance(steps, list) or not steps:
        raise FinalReportError("Final workflow report has no accepted steps")
    for step in steps:
        if not isinstance(step, dict) or set(step) != _STEP_FIELDS:
            raise FinalReportError("Final workflow report step is malformed")
        _require_text(step.get("step_id"), "step identity")
        _require_digest(step.get("plan_digest"), "step plan digest")
        if step.get("action") not in {"accept_pass", "accept_by_owner"}:
            raise FinalReportError("Final workflow report has an invalid decision")
        version = step.get("accepted_event_version")
        if type(version) is not int or version < 1:
            raise FinalReportError("Final workflow report event version is invalid")
        for field in (
            "decision_digest",
            "review_digest",
            "candidate_digest",
        ):
            _require_digest(step.get(field), field.replace("_", " "))
        _validate_references(step.get("evidence_references"), "step")

    _validate_report_steps_against_plan(artifacts, document)

    items = document.get("items")
    if not isinstance(items, list) or not items:
        raise FinalReportError("Final workflow report has no source items")
    item_ids: set[str] = set()
    for item in items:
        if not isinstance(item, dict) or set(item) != _ITEM_FIELDS:
            raise FinalReportError("Final workflow report source item is malformed")
        item_id = _require_text(item.get("item_id"), "source item identity")
        if item_id in item_ids:
            raise FinalReportError("Final workflow report repeats a source item")
        item_ids.add(item_id)
        _require_text(item.get("kind"), "source item kind")
        _require_text(item.get("text"), "source item text", empty=True)
        _require_text(item.get("rationale"), "item rationale")
        if item.get("source_id") is not None:
            _require_text(item["source_id"], "source item source ID")
        if item.get("parent_id") is not None:
            _require_text(item["parent_id"], "source item parent ID")
        if item.get("related_step_id") is not None:
            _require_text(item["related_step_id"], "related step ID")
        if item.get("disposition") not in {
            "accepted",
            "covered_by_accepted_step",
            "retained_as_non_executable_context",
        }:
            raise FinalReportError("Final workflow report disposition is invalid")
        _validate_source_span(item.get("source_span"))
        _validate_references(item.get("evidence_references"), "source item")

    limitations = document.get("limitations")
    if not isinstance(limitations, list) or any(
        not isinstance(value, str) or not value.strip() for value in limitations
    ):
        raise FinalReportError("Final workflow report limitations are malformed")
    return document


def load_final_report(
    artifacts: ArtifactStore,
    digest: str,
    *,
    state: StateStore,
) -> dict[str, object]:
    """Load a final report anchored by its durable completed-run event.

    Completion validation is replayed before the terminal transition commits.
    The terminal event anchors this exact report digest. Loading also checks
    the canonical run-start binding and retained accepted-step event rows
    against the report, without rereading expired raw logs or requiring
    runtime review authorities again.
    """
    _require_matching_report_store(artifacts, state)
    report = _load_final_report_document(artifacts, digest)
    run_id = report["run_id"]
    try:
        events = state.audit_events(run_id)
    except RunLifecycleConflictError as error:
        raise FinalReportError("Final report audit history is malformed") from error
    current_state = _read_report_run_state(state, run_id)
    if (
        current_state is None
        or not current_state.ended
        or current_state.stage != "completed"
        or current_state.ended_at != report["completed_at"]
        or not events
    ):
        raise FinalReportError("Final report has no durable completed-run anchor")
    terminal_event = events[-1]
    if (
        terminal_event.run_id != run_id
        or terminal_event.version != current_state.version
        or terminal_event.event_type != "run_ended"
        or terminal_event.stage != "completed"
        or terminal_event.timestamp != current_state.ended_at
        or terminal_event.evidence != (digest,)
    ):
        raise FinalReportError(
            "Final report differs from the durable completed-run event"
        )
    _validate_report_acceptance_history(artifacts, report, events, current_state)
    return report


def _validate_report_acceptance_history(
    artifacts: ArtifactStore,
    report: dict[str, object],
    events: tuple[AuditEvent, ...],
    run_state: RunState,
) -> None:
    """Replay retained report evidence without transient runtime authorities.

    The completed-run event is the durable acceptance boundary. This loader
    reconstructs its accepted decisions, review history, step lifecycles,
    handovers and final-check lineage from retained structured records. It
    does not reread expired raw logs or re-register the authorities that
    verified observations before acceptance.
    """
    run_id = str(report["run_id"])
    if (
        not events
        or tuple(event.version for event in events) != tuple(range(1, len(events) + 1))
        or any(event.run_id != run_id for event in events)
    ):
        raise FinalReportError("Final report lifecycle history is incomplete")
    start_events = tuple(event for event in events if event.event_type == "run_started")
    terminal_events = tuple(
        event
        for event in events
        if event.event_type
        in {"run_ended", "run_completed", "run_cancelled", "run_terminated"}
        or event.stage in _TERMINAL_RUN_STAGES
    )
    if (
        len(start_events) != 1
        or start_events[0] != events[0]
        or start_events[0].stage != "ready"
        or not isinstance(start_events[0].actor, str)
        or not start_events[0].actor.strip()
        or len(terminal_events) != 1
        or terminal_events[0] != events[-1]
        or events[-1].event_type != "run_ended"
        or events[-1].stage != "completed"
        or events[-1].actor != start_events[0].actor
        or not run_state.ended
        or run_state.stage != "completed"
        or run_state.version != events[-1].version
        or run_state.ended_at != report.get("completed_at")
    ):
        raise FinalReportError("Final report lifecycle anchor is inconsistent")
    try:
        event_times = []
        for event in events:
            _require_text(event.actor, "audit actor")
            parsed = parse_utc_timestamp(event.timestamp)
            if utc_timestamp(
                event.timestamp
            ) != event.timestamp or parsed > datetime.now(UTC):
                raise ValueError("Audit timestamp is not canonical or is in the future")
            event_times.append(parsed)
        completed_at = parse_utc_timestamp(str(report["completed_at"]))
    except (TypeError, ValueError) as error:
        raise FinalReportError("Final report audit chronology is invalid") from error
    if any(timestamp > completed_at for timestamp in event_times[:-1]):
        raise FinalReportError(
            "Final report completion time precedes durable workflow history"
        )

    steps = report.get("steps")
    accepted_events = tuple(
        event
        for event in events
        if event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
    )
    if not isinstance(steps, list) or len(steps) != len(accepted_events):
        raise FinalReportError("Final report lacks matching accepted-step history")
    for step, event in zip(steps, accepted_events, strict=True):
        if not isinstance(step, dict):
            raise FinalReportError("Final report has malformed accepted-step history")
        expected_event_type = {
            "accept_pass": "step_accepted_pass",
            "accept_by_owner": "step_accepted_by_owner",
        }.get(step.get("action"))
        evidence = step.get("evidence_references")
        if (
            expected_event_type != event.event_type
            or step.get("accepted_event_version") != event.version
            or event.stage != "step_accepted"
            or not isinstance(evidence, list)
            or tuple(evidence) != event.evidence
        ):
            raise FinalReportError("Final report differs from accepted-step history")

    try:
        confirmed = load_confirmed_plan_record(artifacts, str(report["plan_digest"]))
        validate_run_plan_binding(
            artifacts,
            str(report["run_id"]),
            confirmed,
            events,
            check_contract_digest=str(report["check_contract_digest"]),
            workspace_identity_digest=str(report["workspace_identity_digest"]),
        )
    except FinalReportError:
        raise
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError(
            "Final report run-start binding cannot be verified"
        ) from error

    expected_step_ids = tuple(item.id for item in confirmed.mapping.dispatchable_items)
    accepted_results: list[
        tuple[EvaluationBinding, VerifiedReview, StepDecisionResult]
    ] = []
    accepted_policies: dict[str, AcceptancePolicy] = {}
    for index, (step, accepted_event) in enumerate(
        zip(steps, accepted_events, strict=True)
    ):
        step_id = expected_step_ids[index]
        decision_digest = str(step["decision_digest"])
        try:
            decision = _record_document(
                artifacts,
                decision_digest,
                expected_format=_RECORD_FORMAT,
                expected_fields=_DECISION_FIELDS,
            )
            binding = _validate_evaluation_binding(
                decision.get("binding"), "accepted step decision"
            )
            evaluation_events = [
                event
                for event in events
                if event.event_type == "evaluation_started"
                and event.version < accepted_event.version
                and event.evidence
                and _evaluation_binding(artifacts, event) == binding
            ]
            if len(evaluation_events) != 1:
                raise FinalReportError(
                    "Accepted decision has no unique immutable evaluation"
                )
            policy = _evaluation_policy(artifacts, evaluation_events[0])
            _require_policy_owner(policy, confirmed)
            if policy.runner_id != start_events[0].actor:
                raise FinalReportError(
                    "Accepted evaluation policy differs from the configured run actor"
                )
        except FinalReportError:
            raise
        except (
            DecisionError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise FinalReportError(
                "Accepted decision evaluation binding is unavailable"
            ) from error

        action = step.get("action")
        expected_event_type = {
            "accept_pass": "step_accepted_pass",
            "accept_by_owner": "step_accepted_by_owner",
        }.get(action)
        decision_evidence = decision.get("evidence_references")
        decision_actor = decision.get("actor")
        expected_actor = (
            policy.runner_id if action == "accept_pass" else policy.owner_id
        )
        if (
            binding.run_id != run_id
            or binding.step_id != step_id
            or binding.plan_digest != step.get("plan_digest")
            or binding.candidate_digest != step.get("candidate_digest")
            or decision.get("action") != action
            or expected_event_type != accepted_event.event_type
            or accepted_event.stage != "step_accepted"
            or accepted_event.version != step.get("accepted_event_version")
            or accepted_event.actor != decision_actor
            or decision_actor != expected_actor
            or not isinstance(decision_evidence, list)
            or accepted_event.evidence != (decision_digest, *decision_evidence)
            or step.get("review_digest") != decision.get("review_digest")
        ):
            raise FinalReportError(
                "Accepted decision differs from its policy or audit event"
            )

        review, _review_event = _validate_report_review_history(
            artifacts,
            events,
            confirmed,
            binding,
            policy,
            accepted_event=accepted_event,
            review_digest=str(step["review_digest"]),
        )
        _validate_report_decision_review(decision, action, review)
        decision_result = StepDecisionResult(
            action=action,
            record_digest=decision_digest,
            event=accepted_event,
            accepted_steps=expected_step_ids[: index + 1],
        )
        accepted_results.append((binding, review, decision_result))
        accepted_policies[step_id] = policy

    accepted_tuple = tuple(accepted_results)
    try:
        _validate_decision_lifecycle(
            events,
            run_id,
            start_events[0].actor,
            run_state=run_state,
        )
        _validate_terminal_history(
            artifacts,
            events,
            confirmed.artifact_digest,
            confirmed,
            preserve_plan_drift=True,
        )
    except (
        DecisionError,
        PlanReconciliationRequired,
        OSError,
        TypeError,
        ValueError,
    ) as error:
        raise FinalReportError(
            "Final report accepted history is inconsistent"
        ) from error
    attempt_roles = _event_attempt_roles(events)
    lifecycles = _validate_accepted_step_lifecycles(
        artifacts,
        events,
        confirmed,
        accepted_tuple,
        runner_id=start_events[0].actor,
        attempt_roles=attempt_roles,
    )
    audit_attempt_ids = tuple(
        event.attempt_id for event in events if event.attempt_id is not None
    )
    for index, (binding, _review, decision_result) in enumerate(accepted_tuple):
        try:
            decision = _record_document(
                artifacts,
                decision_result.record_digest,
                expected_format=_RECORD_FORMAT,
                expected_fields=_DECISION_FIELDS,
            )
            _validate_persisted_decision_gates(
                artifacts,
                confirmed.mapping.item(binding.step_id),
                binding,
                accepted_policies[binding.step_id],
                decision,
            )
            attestation_reference = decision.get("cumulative_attestation_digest")
            if not isinstance(attestation_reference, str):
                raise DecisionError(
                    "Accepted decision has no cumulative-check attestation"
                )
            cumulative = validate_persisted_cumulative_checks(
                artifacts,
                binding,
                confirmed,
                expected_step_ids[:index],
                attestation_reference,
                (),
                accepted_evidence_references=tuple(
                    decision.get("evidence_references", ())
                ),
                check_event_evidence_references=lifecycles[
                    binding.step_id
                ].check_evidence_references,
                audit_attempt_ids=audit_attempt_ids,
            )
            for attempt_id in cumulative["attempt_ids"]:
                _register_attempt_role(
                    attempt_roles,
                    attempt_id,
                    "cumulative-check-receipt",
                    error_type=FinalReportError,
                )
        except (
            AcceptanceBlockedError,
            DecisionError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise FinalReportError(
                "Accepted decision gates or cumulative receipts cannot be reproduced"
            ) from error

    completion_checks = report.get("completion_checks")
    if not isinstance(completion_checks, dict):
        raise FinalReportError("Final completion checks are malformed")
    try:
        completion_binding = _validate_evaluation_binding(
            completion_checks.get("binding"), "final completion check"
        )
        attempt = load_final_check_attempt(
            artifacts, str(completion_checks.get("attempt_reference"))
        )
        cumulative = validate_persisted_cumulative_checks(
            artifacts,
            completion_binding,
            confirmed,
            expected_step_ids[:-1],
            str(completion_checks.get("attestation_reference")),
            tuple(completion_checks.get("evidence_references", ())),
            accepted_evidence_references=tuple(
                dict.fromkeys(
                    (
                        str(attempt["attestation_reference"]),
                        str(attempt["qualification_reference"]),
                        *tuple(str(value) for value in attempt["receipt_references"]),
                        *tuple(
                            str(value) for value in attempt["check_evidence_references"]
                        ),
                    )
                )
            ),
            check_event_evidence_references=tuple(
                str(value) for value in attempt["check_evidence_references"]
            ),
            audit_attempt_ids=audit_attempt_ids,
        )
        for attempt_id in cumulative["attempt_ids"]:
            _register_attempt_role(
                attempt_roles,
                attempt_id,
                "cumulative-check-receipt",
                error_type=FinalReportError,
            )
    except FinalReportError:
        raise
    except (
        AcceptanceBlockedError,
        DecisionError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as error:
        raise FinalReportError(
            "Final cumulative-check evidence cannot be reproduced"
        ) from error
    expected_receipts = [
        receipt["receipt_digest"] for receipt in cumulative["receipts"]
    ]
    final_binding = accepted_tuple[-1][0]
    if (
        completion_binding.run_id != run_id
        or completion_binding.step_id != expected_step_ids[-1]
        or completion_binding.plan_digest != final_binding.plan_digest
        or completion_binding.execution_revision != final_binding.execution_revision
        or completion_binding.check_contract_digest != report["check_contract_digest"]
        or completion_binding.policy_digest != final_binding.policy_digest
        or completion_binding.candidate_digest != report["final_candidate_digest"]
        or completion_binding.workspace_identity_digest
        != report["workspace_identity_digest"]
        or completion_binding.evaluation_id
        in {binding.evaluation_id for binding, _review, _decision in accepted_tuple}
        or attempt["run_id"] != run_id
        or attempt["attempt_id"] != completion_checks.get("attempt_id")
        or attempt["binding"] != asdict(completion_binding)
        or attempt["attestation_reference"] != cumulative["attestation_reference"]
        or attempt["qualification_reference"] != cumulative["qualification_reference"]
        or attempt["receipt_references"] != expected_receipts
        or attempt["cumulative_attempt_ids"] != cumulative["attempt_ids"]
        or attempt["attempt_set_digest"] != cumulative["attempt_set_digest"]
        or attempt["check_evidence_references"]
        != completion_checks.get("evidence_references")
    ):
        raise FinalReportError(
            "Final check attempt does not match its cumulative evidence"
        )
    _validate_final_check_lineage(
        artifacts,
        events,
        run_id=run_id,
        attempt_reference=str(completion_checks["attempt_reference"]),
        attempt_record=attempt,
        accepted_results=accepted_tuple,
        final_step_lifecycle=lifecycles[expected_step_ids[-1]],
    )


def _validate_report_steps_against_plan(
    artifacts: ArtifactStore,
    document: dict[str, object],
) -> None:
    """Require a public report to close over its plan and sealed decisions.

    This checks the immutable plan, decision records, final-check binding,
    report rows, and retained structured artifacts. Public sealing also
    replays the authoritative open-run history; public loading requires the
    completed-run event to reference this exact report digest.
    """
    if set(document) != _REPORT_FIELDS or document.get("format") != _REPORT_FORMAT:
        raise FinalReportError("Final workflow report has an invalid format")
    _require_digest(document.get("plan_digest"), "plan digest")
    run_id = _require_text(document.get("run_id"), "run identity")
    steps = document.get("steps")
    if not isinstance(steps, list) or not steps:
        raise FinalReportError("Final workflow report has no accepted steps")
    step_ids: list[str] = []
    for step in steps:
        if not isinstance(step, dict) or set(step) != _STEP_FIELDS:
            raise FinalReportError("Final workflow report step is malformed")
        step_ids.append(_require_text(step.get("step_id"), "step identity"))
    if len(step_ids) != len(set(step_ids)):
        raise FinalReportError("Final workflow report repeats an accepted step")
    try:
        confirmed = load_confirmed_plan_record(artifacts, document["plan_digest"])
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError(
            "Final workflow report confirmed plan is unavailable"
        ) from error
    expected_step_ids = tuple(item.id for item in confirmed.mapping.dispatchable_items)
    if tuple(step_ids) != expected_step_ids:
        raise FinalReportError(
            "Final workflow report steps differ from confirmed plan order"
        )

    execution_revision = _require_digest(
        document.get("execution_revision"), "execution revision"
    )
    check_contract_digest = _require_digest(
        document.get("check_contract_digest"), "check contract digest"
    )
    workspace_identity_digest = _require_digest(
        document.get("workspace_identity_digest"), "workspace identity digest"
    )
    final_candidate_digest = _require_digest(
        document.get("final_candidate_digest"), "final candidate digest"
    )
    if execution_revision != confirmed.execution_revision:
        raise FinalReportError(
            "Final workflow report execution revision differs from confirmed plan"
        )

    completion_checks = document.get("completion_checks")
    if (
        not isinstance(completion_checks, dict)
        or set(completion_checks)
        != {
            "binding",
            "attestation_reference",
            "attempt_id",
            "attempt_reference",
            "passed",
            "evidence_references",
        }
        or completion_checks.get("passed") is not True
    ):
        raise FinalReportError("Final completion checks are malformed")
    completion_binding = _validate_evaluation_binding(
        completion_checks.get("binding"), "final completion check"
    )
    if completion_checks.get("attempt_id") is None:
        raise FinalReportError("Final check attempt identity is invalid")
    attempt_reference = _require_digest(
        completion_checks.get("attempt_reference"),
        "final check attempt reference",
    )
    attempt_record = load_final_check_attempt(artifacts, attempt_reference)
    if (
        attempt_record["run_id"] != run_id
        or attempt_record["attempt_id"] != completion_checks.get("attempt_id")
        or attempt_record["binding"] != asdict(completion_binding)
        or attempt_record["attestation_reference"]
        != completion_checks.get("attestation_reference")
        or attempt_record["check_evidence_references"]
        != completion_checks.get("evidence_references")
    ):
        raise FinalReportError(
            "Final completion checks differ from their sealed attempt record"
        )
    if (
        completion_binding.run_id != run_id
        or completion_binding.step_id != expected_step_ids[-1]
        or completion_binding.execution_revision != confirmed.execution_revision
        or completion_binding.check_contract_digest != check_contract_digest
        or completion_binding.workspace_identity_digest != workspace_identity_digest
        or completion_binding.candidate_digest != final_candidate_digest
        or not _is_plan_ancestor(artifacts, confirmed, completion_binding.plan_digest)
    ):
        raise FinalReportError("Final workflow report differs from final-check binding")
    _validate_report_candidate(
        artifacts,
        final_candidate_digest,
        workspace_identity_digest,
        "final candidate",
    )

    evidence_by_step: dict[str, tuple[str, ...]] = {}
    decision_bindings: list[EvaluationBinding] = []
    previous_event_version = 0
    for step_index, step in enumerate(steps):
        step_id = _require_text(step.get("step_id"), "step identity")
        plan_digest = step.get("plan_digest")
        _require_digest(plan_digest, "step plan digest")
        if not _is_plan_ancestor(artifacts, confirmed, plan_digest):
            raise FinalReportError(
                "Final workflow report step is outside confirmed plan lineage"
            )
        version = step.get("accepted_event_version")
        if type(version) is not int or version <= previous_event_version:
            raise FinalReportError(
                "Final workflow report accepted-step order is invalid"
            )
        previous_event_version = version

        decision_digest = _require_digest(
            step.get("decision_digest"), "step decision digest"
        )
        try:
            decision = _record_document(
                artifacts,
                decision_digest,
                expected_format=_RECORD_FORMAT,
                expected_fields=_DECISION_FIELDS,
            )
        except (DecisionError, OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError(
                "Final workflow report step decision is unavailable"
            ) from error
        binding = _validate_evaluation_binding(
            decision.get("binding"), "accepted step decision"
        )
        candidate_digest = _require_digest(
            step.get("candidate_digest"), "step candidate digest"
        )
        review_digest = _require_digest(step.get("review_digest"), "step review digest")
        decision_evidence = decision.get("evidence_references")
        _validate_references(decision_evidence, "accepted step decision")
        decision_review_digest = _require_digest(
            decision.get("review_digest"), "accepted decision review"
        )
        cumulative_attestation_digest = _require_digest(
            decision.get("cumulative_attestation_digest"),
            "accepted decision cumulative attestation",
        )
        if (
            decision_review_digest not in decision_evidence
            or cumulative_attestation_digest not in decision_evidence
        ):
            raise FinalReportError(
                "Final workflow report decision omits accepted review or check evidence"
            )
        _verify_report_references(
            artifacts, decision_evidence, "accepted step decision"
        )
        try:
            artifacts.verify(review_digest)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError(
                "Final workflow report step review evidence is unavailable"
            ) from error
        expected_step_evidence = tuple(
            dict.fromkeys((decision_digest, *decision_evidence))
        )
        if (
            binding.run_id != run_id
            or binding.step_id != step_id
            or binding.plan_digest != plan_digest
            or binding.execution_revision != confirmed.execution_revision
            or binding.check_contract_digest != check_contract_digest
            or binding.workspace_identity_digest != workspace_identity_digest
            or binding.candidate_digest != candidate_digest
            or step.get("action") not in {"accept_pass", "accept_by_owner"}
            or decision.get("action") != step.get("action")
            or decision_review_digest != review_digest
        ):
            raise FinalReportError(
                "Final workflow report step differs from its sealed decision"
            )
        _validate_report_candidate(
            artifacts,
            candidate_digest,
            binding.workspace_identity_digest,
            "step candidate",
        )
        review = _load_report_review(artifacts, review_digest, binding)
        _validate_report_decision_review(decision, step["action"], review)
        step_evidence = step.get("evidence_references")
        _validate_references(step_evidence, "step")
        if tuple(step_evidence) != expected_step_evidence:
            raise FinalReportError(
                "Final workflow report step differs from its sealed decision"
            )
        _verify_report_references(artifacts, step_evidence, "step")
        try:
            validate_persisted_cumulative_checks(
                artifacts,
                binding,
                confirmed,
                tuple(step_ids[:step_index]),
                cumulative_attestation_digest,
                (),
                accepted_evidence_references=tuple(decision_evidence),
            )
        except (
            AcceptanceBlockedError,
            DecisionError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise FinalReportError(
                "Accepted step cumulative evidence is malformed or stale"
            ) from error
        decision_bindings.append(binding)
        evidence_by_step[step_id] = expected_step_evidence

    final_step_binding = decision_bindings[-1]
    if (
        completion_binding.plan_digest != final_step_binding.plan_digest
        or completion_binding.policy_digest != final_step_binding.policy_digest
        or final_step_binding.candidate_digest != final_candidate_digest
        or completion_binding.evaluation_id
        in {binding.evaluation_id for binding in decision_bindings}
    ):
        raise FinalReportError(
            "Final workflow report candidate differs from the accepted final step"
        )

    by_id = {item.id: item for item in confirmed.mapping.items}
    if len(by_id) != len(confirmed.mapping.items):
        raise FinalReportError("Confirmed plan contains duplicate source item IDs")
    accepted_ids = frozenset(expected_step_ids)
    expected_items: list[dict[str, object]] = []
    for item in confirmed.mapping.items:
        if item.dispatchable:
            disposition = "accepted"
            related_step_id: str | None = item.id
            rationale = "Accepted under the recorded step decision."
            evidence = evidence_by_step[item.id]
        else:
            related_step_id = _accepted_ancestor(item, by_id, accepted_ids)
            if related_step_id is not None:
                disposition = "covered_by_accepted_step"
                rationale = (
                    "Mapped under the accepted execution step and retained in its "
                    "source item closure."
                )
                evidence = evidence_by_step[related_step_id]
            else:
                disposition = "retained_as_non_executable_context"
                rationale = (
                    "The confirmed mapping does not designate this source item "
                    "for execution; its original text and location remain recorded."
                )
                evidence = (confirmed.artifact_digest,)
        expected_items.append(
            {
                "item_id": item.id,
                "kind": item.kind,
                "text": item.text,
                "source_span": asdict(item.source_span),
                "source_id": item.source_id,
                "parent_id": item.parent_id,
                "disposition": disposition,
                "related_step_id": related_step_id,
                "rationale": rationale,
                "evidence_references": list(evidence),
            }
        )
    items = document.get("items")
    if not isinstance(items, list) or items != expected_items:
        raise FinalReportError(
            "Final workflow report source items differ from confirmed plan closure"
        )
    limitations = document.get("limitations")
    if limitations != []:
        raise FinalReportError(
            "Final workflow report limitations lack a bound provenance source"
        )
    for item in items:
        _verify_report_references(
            artifacts, item.get("evidence_references"), "source item"
        )


def _verify_report_references(
    artifacts: ArtifactStore,
    value: object,
    label: str,
) -> None:
    """Require every report reference to name an available verified artifact."""
    _validate_references(value, label)
    if not isinstance(value, list):
        raise FinalReportError(f"Final workflow report {label} evidence is invalid")
    for reference in value:
        try:
            artifacts.verify(reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError(
                f"Final workflow report {label} evidence is unavailable"
            ) from error


def _validate_report_candidate(
    artifacts: ArtifactStore,
    digest: str,
    expected_workspace_identity_digest: str,
    label: str,
) -> None:
    """Load a typed candidate seal and bind it to the report workspace."""
    try:
        seal = load_candidate_seal(artifacts, digest)
    except (CandidateError, OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError(
            f"Final workflow report {label} seal is unavailable or invalid"
        ) from error
    if (
        seal.digest != digest
        or seal.workspace_identity_digest != expected_workspace_identity_digest
        or not {"review", "test"}.issubset(seal.authorized_uses)
    ):
        raise FinalReportError(
            f"Final workflow report {label} does not match its accepted workspace"
        )


def _load_report_review(
    artifacts: ArtifactStore,
    digest: str,
    binding: EvaluationBinding,
) -> VerifiedReview:
    """Load a canonical review and verify its exact decision evaluation.

    This public report check validates the review's own structure and exact
    report/decision binding. Public loading then reconstructs accepted review
    history and its retained provenance record from the audit events.
    """
    try:
        envelope = _read_stored_review(artifacts, digest)
        if envelope.source != "runtime":
            raise ReviewProtocolError(
                "An accepted report requires retained runtime review provenance"
            )
        review_binding = envelope.binding
        prior_finding_ids = tuple(
            disposition.finding_id for disposition in envelope.prior_dispositions
        )
        verified = verify_review_envelope(
            envelope,
            ReviewExpectation(
                binding=review_binding,
                reviewer_profile_id=envelope.reviewer_profile_id,
                reviewer_profile_version=envelope.reviewer_profile_version,
                prior_finding_ids=prior_finding_ids,
                prior_review_digests=envelope.prior_review_digests,
            ),
        )
    except (
        ReviewProtocolError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as error:
        raise FinalReportError(
            f"Final workflow report step review is invalid or unavailable: {error}"
        ) from error

    if (
        review_binding.run_id != binding.run_id
        or review_binding.step_id != binding.step_id
        or review_binding.plan_digest != binding.plan_digest
        or review_binding.candidate_digest != binding.candidate_digest
        or review_binding.evaluation_id != binding.evaluation_id
        or verified.digest != digest
    ):
        raise FinalReportError(
            "Final workflow report review differs from its accepted evaluation"
        )
    return verified


def _validate_report_review_history(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    confirmed: ConfirmedPlan,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    *,
    accepted_event: AuditEvent,
    review_digest: str,
) -> tuple[VerifiedReview, AuditEvent]:
    """Rebuild accepted review provenance and history from audit evidence.

    The accepted review is checked against the sequence of retained
    ``review_recorded`` events for its step. Each review is bound to its saved
    evaluation and policy, and each provenance artifact is checked without
    re-registering the runtime authority that verified it before acceptance.
    """
    review_rows: list[tuple[AuditEvent, ReviewEnvelope]] = []
    later_review_found = False
    for event in events:
        if event.event_type != "review_recorded":
            continue
        if event.stage != "reviewed" or len(event.evidence) != 2:
            raise FinalReportError("Accepted review history contains a malformed event")
        try:
            envelope = _read_stored_review(artifacts, event.evidence[0])
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError("Accepted review artifact is unavailable") from error
        review_binding = envelope.binding
        if (
            event.run_id != review_binding.run_id
            or _event_step_id(event) != review_binding.step_id
            or event.actor != review_binding.reviewer_session_id
            or event.attempt_id != review_binding.attempt_id
        ):
            raise FinalReportError("Review event differs from its retained envelope")
        if (
            review_binding.run_id != binding.run_id
            or review_binding.step_id != binding.step_id
        ):
            continue
        if not _is_plan_digest_in_presentation_lineage(
            artifacts, confirmed, review_binding.plan_digest
        ):
            raise FinalReportError("Review history belongs to another plan lineage")
        if event.version >= accepted_event.version:
            later_review_found = True
            continue
        review_rows.append((event, envelope))

    if (
        later_review_found
        or not review_rows
        or review_rows[-1][0].evidence[0] != review_digest
    ):
        raise FinalReportError("Accepted decision does not use its latest review event")

    review_digests: list[str] = []
    latest_review: VerifiedReview | None = None
    latest_event: AuditEvent | None = None
    for event, envelope in review_rows:
        review_binding = envelope.binding
        if (
            envelope.source != "runtime"
            or review_binding.run_id != binding.run_id
            or review_binding.step_id != binding.step_id
            or not _is_plan_digest_in_presentation_lineage(
                artifacts, confirmed, review_binding.plan_digest
            )
        ):
            raise FinalReportError(
                "Accepted review is outside its runtime plan lineage"
            )
        try:
            matching_evaluations = [
                candidate
                for candidate in events
                if candidate.event_type == "evaluation_started"
                and candidate.version < event.version
                and candidate.evidence
                and _evaluation_binding(artifacts, candidate).evaluation_id
                == review_binding.evaluation_id
            ]
        except (DecisionError, OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError("Review evaluation history is malformed") from error
        if len(matching_evaluations) != 1:
            raise FinalReportError("Recorded review has no unique prior evaluation")
        evaluation_event = matching_evaluations[0]
        try:
            evaluation_binding = _evaluation_binding(artifacts, evaluation_event)
            evaluation_policy = _evaluation_policy(artifacts, evaluation_event)
            _require_policy_owner(evaluation_policy, confirmed)
        except (DecisionError, OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError(
                "Review evaluation evidence is unavailable"
            ) from error
        if (
            evaluation_binding.run_id != review_binding.run_id
            or evaluation_binding.step_id != review_binding.step_id
            or evaluation_binding.plan_digest != review_binding.plan_digest
            or evaluation_binding.candidate_digest != review_binding.candidate_digest
            or evaluation_binding.evaluation_id != review_binding.evaluation_id
            or evaluation_policy.reviewer_profile_id != envelope.reviewer_profile_id
            or evaluation_policy.reviewer_profile_version
            != envelope.reviewer_profile_version
            or envelope.prior_review_digests != tuple(review_digests)
        ):
            raise FinalReportError(
                "Recorded review differs from its evaluation history"
            )
        try:
            validate_persisted_runtime_review_provenance(
                artifacts,
                evaluation_binding,
                event.evidence[0],
                event.evidence[1],
            )
            prior_history = load_review_history(
                artifacts,
                tuple(review_digests),
                review_binding,
                allow_presentation_lineage=True,
            )
            prior_finding_ids = tuple(
                dict.fromkeys(
                    finding.finding_id
                    for previous in prior_history
                    for finding in previous.envelope.findings
                )
            )
            verified = verify_review_envelope(
                envelope,
                ReviewExpectation(
                    binding=review_binding,
                    reviewer_profile_id=evaluation_policy.reviewer_profile_id,
                    reviewer_profile_version=evaluation_policy.reviewer_profile_version,
                    prior_finding_ids=prior_finding_ids,
                    prior_review_digests=tuple(review_digests),
                ),
            )
        except (
            DecisionError,
            ReviewProtocolError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise FinalReportError(
                "Accepted review history or provenance cannot be verified"
            ) from error
        if verified.digest != event.evidence[0]:
            raise FinalReportError("Review event digest differs from its envelope")
        review_digests.append(verified.digest)
        latest_review = verified
        latest_event = event

    if (
        latest_review is None
        or latest_event is None
        or latest_review.digest != review_digest
        or latest_review.envelope.binding.evaluation_id != binding.evaluation_id
        or latest_review.envelope.binding.plan_digest != binding.plan_digest
        or latest_review.envelope.binding.candidate_digest != binding.candidate_digest
        or latest_review.envelope.binding.step_id != binding.step_id
    ):
        raise FinalReportError(
            "Accepted decision review is bound to another evaluation"
        )
    if (
        latest_review.envelope.reviewer_profile_id != policy.reviewer_profile_id
        or latest_review.envelope.reviewer_profile_version
        != policy.reviewer_profile_version
    ):
        raise FinalReportError("Accepted review profile differs from its saved policy")
    return latest_review, latest_event


def _validate_report_decision_review(
    decision: dict[str, object],
    action: object,
    review: VerifiedReview,
) -> None:
    """Require the recorded action to preserve its typed review judgment."""
    envelope = review.envelope
    _require_text(decision.get("actor"), "accepted decision actor")
    if decision.get("rejection") is not None:
        raise FinalReportError("An accepted report decision contains a rejection")
    if action == "accept_pass":
        if (
            envelope.verdict != "PASS"
            or envelope.findings
            or decision.get("owner_override") is not None
        ):
            raise FinalReportError(
                "An ordinary report acceptance lacks a clean PASS review"
            )
        return

    override = decision.get("owner_override")
    override_evidence = (
        override.get("evidence_references") if isinstance(override, dict) else None
    )
    if isinstance(override_evidence, list):
        _validate_references(override_evidence, "owner override")
    expected_fields = {
        "actor",
        "original_judgment",
        "covered_finding_ids",
        "rationale",
        "evidence_references",
    }
    finding_ids = [finding.finding_id for finding in envelope.findings]
    decision_evidence = decision.get("evidence_references")
    if (
        not isinstance(override, dict)
        or set(override) != expected_fields
        or not isinstance(decision.get("actor"), str)
        or override.get("actor") != decision.get("actor")
        or override.get("original_judgment") != envelope.verdict
        or override.get("covered_finding_ids") != finding_ids
        or (envelope.verdict == "PASS" and not envelope.findings)
        or not isinstance(override.get("rationale"), str)
        or not override["rationale"].strip()
        or len(override["rationale"]) > 32_768
        or "\x00" in override["rationale"]
        or not isinstance(override_evidence, list)
        or not override_evidence
        or not isinstance(decision_evidence, list)
        or any(reference not in decision_evidence for reference in override_evidence)
    ):
        raise FinalReportError(
            "Owner report acceptance does not preserve its review judgment"
        )


def _validate_references(value: object, label: str) -> None:
    """Require a non-empty, unique digest list in one report section."""
    if (
        not isinstance(value, list)
        or not value
        or any(
            not isinstance(item, str) or _DIGEST_RE.fullmatch(item) is None
            for item in value
        )
        or len(value) != len(set(value))
    ):
        raise FinalReportError(f"Final workflow report {label} evidence is invalid")


def _validate_evaluation_binding(value: object, label: str) -> EvaluationBinding:
    """Require an exact typed candidate and evaluation identity record."""
    if not isinstance(value, dict) or set(value) != set(
        EvaluationBinding.__dataclass_fields__
    ):
        raise FinalReportError(f"{label} binding is malformed")
    try:
        binding = EvaluationBinding(**value)
    except (TypeError, ValueError) as error:
        raise FinalReportError(f"{label} binding is invalid") from error
    _require_text(binding.run_id, f"{label} run identity")
    _require_text(binding.step_id, f"{label} step identity")
    _require_text(binding.evaluation_id, f"{label} evaluation identity")
    for field in (
        "plan_digest",
        "execution_revision",
        "check_contract_digest",
        "candidate_digest",
        "policy_digest",
        "workspace_identity_digest",
    ):
        _require_digest(getattr(binding, field), f"{label} {field.replace('_', ' ')}")
    return binding


def _validate_source_span(value: object) -> SourceSpan:
    """Validate a canonical, nonnegative source range used by report items."""
    expected_fields = set(SourceSpan.__dataclass_fields__)
    if not isinstance(value, dict) or set(value) != expected_fields:
        raise FinalReportError("Final workflow report source span is invalid")
    coordinates = tuple(value[field] for field in SourceSpan.__dataclass_fields__)
    if any(type(coordinate) is not int for coordinate in coordinates):
        raise FinalReportError("Final workflow report source span is malformed")
    span = SourceSpan(**value)
    if (
        span.start_line < 1
        or span.end_line < span.start_line
        or span.start_column < 1
        or span.end_column < 1
        or span.start_offset < 0
        or span.end_offset < span.start_offset
        or (span.start_line == span.end_line and span.end_column < span.start_column)
    ):
        raise FinalReportError("Final workflow report source span range is invalid")
    return span


def validate_final_report_for_completion(
    artifacts: ArtifactStore,
    state: StateStore,
    digest: str,
    *,
    run_id: str,
    events: tuple[AuditEvent, ...],
    run_state: RunState,
) -> dict[str, object]:
    """Replay accepted history and require exact report closure before complete.

    This validator is used both by ``Runner`` before its final transition and
    by ``StateStore.end_run`` as a guard against bypassing report sealing.
    """
    report = _load_final_report_document(artifacts, digest)
    if report["run_id"] != run_id:
        raise FinalReportError("Final report belongs to another run")
    try:
        confirmed = load_confirmed_plan(artifacts, str(report["plan_digest"]))
        validate_run_plan_binding(
            artifacts,
            run_id,
            confirmed,
            events,
            check_contract_digest=str(report["check_contract_digest"]),
            workspace_identity_digest=str(report["workspace_identity_digest"]),
        )
        accepted_steps = _accepted_steps(
            artifacts,
            events,
            confirmed.artifact_digest,
            confirmed,
            runner_id=events[0].actor if events else None,
            run_state=run_state,
            preserve_plan_drift=True,
        )
    except (DecisionError, OSError, TypeError, ValueError) as error:
        raise FinalReportError(
            "Accepted workflow history cannot validate the final report"
        ) from error
    expected_step_ids = tuple(item.id for item in confirmed.mapping.dispatchable_items)
    if accepted_steps != expected_step_ids:
        raise FinalReportError("Not every confirmed execution step was accepted")
    try:
        accepted_results = tuple(
            load_accepted_step_result(
                artifacts,
                state,
                run_id=run_id,
                step_id=step_id,
                plan_digest=confirmed.artifact_digest,
                runner_id=events[0].actor,
            )
            for step_id in expected_step_ids
        )
    except (DecisionError, PlanReconciliationRequired, TypeError, ValueError) as error:
        raise FinalReportError(
            "Accepted step evidence cannot reproduce the final report"
        ) from error
    accepted_lifecycles = _validate_accepted_step_lifecycles(
        artifacts,
        events,
        confirmed,
        accepted_results,
        runner_id=events[0].actor,
    )
    try:
        completion_checks = report["completion_checks"]
        completion_binding = EvaluationBinding(**completion_checks["binding"])
        final_binding = accepted_results[-1][0]
        if (
            completion_binding.run_id != run_id
            or completion_binding.step_id != expected_step_ids[-1]
            or completion_binding.plan_digest != final_binding.plan_digest
            or completion_binding.execution_revision != confirmed.execution_revision
            or completion_binding.check_contract_digest
            != report["check_contract_digest"]
            or completion_binding.candidate_digest != report["final_candidate_digest"]
            or completion_binding.policy_digest != final_binding.policy_digest
            or completion_binding.evaluation_id
            in {
                binding.evaluation_id
                for binding, _review, _decision in accepted_results
            }
            or completion_binding.workspace_identity_digest
            != report["workspace_identity_digest"]
        ):
            raise FinalReportError(
                "Final cumulative checks differ from the accepted final candidate"
            )
        check_evidence_references = tuple(completion_checks["evidence_references"])
        try:
            for reference in check_evidence_references:
                artifacts.verify(reference)
            verified_completion_checks = revalidate_final_cumulative_checks(
                artifacts,
                completion_binding,
                confirmed,
                expected_step_ids[:-1],
                accepted_results[-1][2],
                completion_checks["attestation_reference"],
                check_evidence_references,
                check_event_evidence_references=check_evidence_references,
                audit_attempt_ids=tuple(
                    event.attempt_id for event in events if event.attempt_id is not None
                ),
            )
            attempt_record = load_final_check_attempt(
                artifacts, completion_checks["attempt_reference"]
            )
            if (
                attempt_record["run_id"] != run_id
                or attempt_record["attempt_id"] != completion_checks["attempt_id"]
                or attempt_record["binding"] != asdict(completion_binding)
                or attempt_record["attestation_reference"]
                != completion_checks["attestation_reference"]
                or attempt_record["qualification_reference"]
                != verified_completion_checks.qualification_reference
                or attempt_record["receipt_references"]
                != [
                    receipt.receipt_digest
                    for receipt in verified_completion_checks.receipts
                ]
                or attempt_record["check_evidence_references"]
                != list(check_evidence_references)
                or attempt_record["cumulative_attempt_ids"]
                != list(verified_completion_checks.attempt_ids)
                or attempt_record["attempt_set_digest"]
                != verified_completion_checks.attempt_set_digest
            ):
                raise FinalReportError(
                    "Final check attempt record differs from report evidence"
                )
            _validate_final_check_lineage(
                artifacts,
                events,
                run_id=run_id,
                attempt_reference=completion_checks["attempt_reference"],
                attempt_record=attempt_record,
                accepted_results=accepted_results,
                final_step_lifecycle=accepted_lifecycles[expected_step_ids[-1]],
            )
        except (
            FinalReportError,
            AcceptanceBlockedError,
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            raise FinalReportError(
                "Accepted step evidence cannot reproduce the final report"
            ) from error
        expected = build_final_report_document(
            artifacts,
            confirmed,
            run_id,
            accepted_results,
            completion_checks=verified_completion_checks,
            completion_check_attempt_id=completion_checks["attempt_id"],
            completion_check_attempt_reference=completion_checks["attempt_reference"],
            completion_check_evidence_references=check_evidence_references,
            completed_at=str(report["completed_at"]),
        )
    except (
        DecisionError,
        PlanReconciliationRequired,
        TypeError,
        ValueError,
    ) as error:
        raise FinalReportError(
            "Accepted step evidence cannot reproduce the final report"
        ) from error
    if report != expected:
        raise FinalReportError(
            "Final report does not exactly cover current accepted history"
        )
    if run_state.ended and report["completed_at"] != run_state.ended_at:
        raise FinalReportError(
            "Final report timestamp differs from the durable run end time"
        )
    terminal_history = (
        events[:-1] if events and events[-1].event_type == "run_ended" else events
    )
    try:
        completion_time = parse_utc_timestamp(str(report["completed_at"]))
        latest_prior_event_time = max(
            parse_utc_timestamp(event.timestamp) for event in terminal_history
        )
    except (TypeError, ValueError) as error:
        raise FinalReportError(
            "Final report completion chronology is unavailable"
        ) from error
    if completion_time < latest_prior_event_time:
        raise FinalReportError(
            "Final report completion time precedes its durable workflow history"
        )
    return report


def _validate_accepted_step_lifecycles(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    confirmed: ConfirmedPlan,
    accepted_results: tuple[
        tuple[EvaluationBinding, VerifiedReview, StepDecisionResult], ...
    ],
    *,
    runner_id: str,
    attempt_roles: dict[str, str] | None = None,
) -> dict[str, _AcceptedStepLifecycle]:
    """Require each accepted step's coder lifecycle and inter-step handover.

    The ordinary Runner path validates handovers before advancing, but final
    report replay is also a public completion boundary. Reconstruct the
    evidence relationships there so a missing audit record cannot manufacture
    a completed plan.
    """
    items = confirmed.mapping.dispatchable_items
    if len(items) != len(accepted_results) or not items:
        raise FinalReportError("Accepted lifecycle does not close the plan")
    if attempt_roles is None:
        attempt_roles = _event_attempt_roles(events)

    lifecycles: dict[str, _AcceptedStepLifecycle] = {}
    handled_handovers: set[int] = set()
    accepted_coder_sessions: set[str] = set()
    accepted_reviewer_sessions: set[str] = set()
    previous_handover_index = 0
    for index, (item, result) in enumerate(zip(items, accepted_results, strict=True)):
        binding, review, decision = result
        accepted_event = decision.event
        accepted_index = accepted_event.version - 1
        if (
            accepted_index < 0
            or accepted_index >= len(events)
            or events[accepted_index] != accepted_event
            or binding.step_id != item.id
        ):
            raise FinalReportError("Accepted lifecycle event is unavailable")

        review_indexes = [
            event.version - 1
            for event in events
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == review.digest
            and event.version < accepted_event.version
        ]
        if len(review_indexes) != 1:
            raise FinalReportError("Accepted review has no unique lifecycle event")
        review_index = review_indexes[0]

        start_index = previous_handover_index + 1
        evaluation_indexes: list[int] = []
        for event_index in range(start_index, review_index):
            event = events[event_index]
            if event.event_type != "evaluation_started":
                continue
            try:
                event_binding = _evaluation_binding(artifacts, event)
            except DecisionError as error:
                raise FinalReportError(
                    "Accepted evaluation lifecycle is malformed"
                ) from error
            if event_binding == binding:
                evaluation_indexes.append(event_index)
        if len(evaluation_indexes) != 1:
            raise FinalReportError(
                "Accepted step has no unique complete evaluation event"
            )
        evaluation_index = evaluation_indexes[0]
        if not start_index <= evaluation_index < review_index < accepted_index:
            raise FinalReportError("Accepted step lifecycle is out of order")

        lifecycle = _validate_accepted_step_coder_lifecycle(
            artifacts,
            events,
            start_index=start_index,
            evaluation_index=evaluation_index,
            review_index=review_index,
            binding=binding,
            review=review,
        )
        for role, attempt_id in (
            ("coder", lifecycle.coder_attempt_id),
            ("self-review", lifecycle.self_review_attempt_id),
            ("checks", lifecycle.checks_attempt_id),
            ("reviewer", lifecycle.reviewer_attempt_id),
        ):
            _require_text(attempt_id, f"accepted {role} attempt")
            if attempt_roles.get(attempt_id) != role:
                raise FinalReportError(
                    f"Accepted {role} attempt is missing its unique role owner"
                )
        reviewer_session_id = review.envelope.binding.reviewer_session_id
        _require_text(reviewer_session_id, "accepted reviewer session")
        if (
            lifecycle.coder_session_id in accepted_coder_sessions
            or reviewer_session_id in accepted_reviewer_sessions
        ):
            raise FinalReportError("Accepted step reuses a coder or reviewer session")
        accepted_coder_sessions.add(lifecycle.coder_session_id)
        accepted_reviewer_sessions.add(reviewer_session_id)
        lifecycles[item.id] = lifecycle

        if index == len(items) - 1:
            continue

        next_item = items[index + 1]
        next_accept_index = accepted_results[index + 1][2].event.version - 1
        next_handbacks_before_acceptance = [
            event
            for event in events[accepted_index + 1 : next_accept_index]
            if event.event_type == "coder_handback"
            and _event_step_id(event) == next_item.id
        ]
        if not next_handbacks_before_acceptance:
            raise FinalReportError("Handover has no retained next-step coder handback")
        _next_session_id, expected_recipient_scope, _candidate, _preflight = (
            _load_coder_session_binding(artifacts, next_handbacks_before_acceptance[0])
        )
        try:
            policy = _evaluation_policy(artifacts, events[evaluation_index])
        except DecisionError as error:
            raise FinalReportError("Accepted recovery policy is unavailable") from error
        handover_index = _handover_event_after_acceptance(
            artifacts,
            events,
            accepted_event,
            binding,
            runner_id=runner_id,
            coder_attempt_id=lifecycle.coder_attempt_id,
            coder_session_id=lifecycle.coder_session_id,
            coder_scope=lifecycle.coder_scope,
            policy=policy,
            next_step_id=next_item.id,
            recipient_scope=expected_recipient_scope,
        )
        if handover_index is None:
            raise FinalReportError("Accepted non-final step has no handover")
        next_handbacks = [
            event
            for event in events[handover_index + 1 : next_accept_index]
            if event.event_type == "coder_handback"
            and _event_step_id(event) == next_item.id
        ]
        if not next_handbacks:
            raise FinalReportError("Handover has no retained next-step coder handback")
        _next_session_id, next_scope, _candidate, _preflight = (
            _load_coder_session_binding(artifacts, next_handbacks[0])
        )
        if (
            next_handbacks[0] != next_handbacks_before_acceptance[0]
            or next_scope != expected_recipient_scope
        ):
            raise FinalReportError(
                "Handover recipient differs from the accepted next-step session"
            )
        recovered_handover = any(
            event.event_type == "run_resumed" and event.stage == "step_accepted"
            for event in events[accepted_index + 1 : handover_index]
        )
        _validate_handover_event(
            artifacts,
            confirmed,
            events[handover_index],
            accepted_event=accepted_event,
            binding=binding,
            source_session_id=lifecycle.coder_session_id,
            source_scope=lifecycle.coder_scope,
            next_step_id=next_item.id,
            recipient_scope=next_scope,
            runner_id=runner_id,
            require_attempt_record=recovered_handover,
        )
        handover_attempt_id = events[handover_index].attempt_id
        _require_text(handover_attempt_id, "accepted handover attempt")
        if attempt_roles.get(handover_attempt_id) != "handover":
            raise FinalReportError("Accepted handover has no unique role owner")
        handled_handovers.add(handover_index)
        previous_handover_index = handover_index

    all_handover_indexes = {
        index
        for index, event in enumerate(events)
        if event.event_type == "handover_confirmed"
    }
    if all_handover_indexes != handled_handovers:
        raise FinalReportError("Workflow contains an unbound handover event")
    return lifecycles


def _handover_event_after_acceptance(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    accepted_event: AuditEvent,
    binding: EvaluationBinding,
    *,
    runner_id: str,
    coder_attempt_id: str,
    coder_session_id: str,
    coder_scope: SessionScope,
    policy: AcceptancePolicy,
    next_step_id: str,
    recipient_scope: SessionScope,
    allow_pending: bool = False,
) -> int | None:
    """Find one handover after only valid accepted-stage recovery events.

    A failed handover may be retried after a durable, authorized recovery.
    Those attempts add held and active ``run_resumed`` events between step
    acceptance and the eventual handover confirmation. Keep that narrow
    lifecycle sequence replayable while rejecting unrelated post-acceptance
    work or a retry that changes the accepted coder session.

    ``None`` is returned only for a structurally valid incomplete handover
    when ``allow_pending`` is true. Completion reports always require the
    eventual handover.
    """
    try:
        accepted_index = events.index(accepted_event)
    except ValueError as error:
        raise FinalReportError("Accepted event is absent from run history") from error

    held_stages = {
        "paused",
        "waiting",
        "waiting_for_owner",
        "blocked",
        "stopped",
        "failed",
        "resumable",
    }
    pending_checkpoint: str | None = None
    expected_handover_attempt_id: str | None = None
    saw_recovery = False
    last_was_active_resume = False

    for index in range(accepted_index + 1, len(events)):
        event = events[index]
        if event.event_type == "handover_confirmed":
            if saw_recovery and not last_was_active_resume:
                raise FinalReportError(
                    "Accepted handover follows an unreconciled checkpoint"
                )
            if saw_recovery and (
                expected_handover_attempt_id is None
                or event.attempt_id != expected_handover_attempt_id
            ):
                raise FinalReportError(
                    "Recovered handover attempt differs from its checkpoint"
                )
            return index
        if event.event_type != "run_resumed" and not saw_recovery:
            raise FinalReportError("Accepted non-final step has no immediate handover")
        if (
            event.run_id != binding.run_id
            or event.actor != runner_id
            or event.event_type != "run_resumed"
        ):
            raise FinalReportError(
                "Accepted handover recovery contains an unrelated event"
            )

        if event.stage in held_stages:
            if not event.evidence:
                raise FinalReportError("Handover recovery checkpoint is missing")
            checkpoint_reference = _require_digest(
                event.evidence[0], "handover recovery checkpoint"
            )
            checkpoint = _read_handover_recovery_checkpoint(
                artifacts,
                checkpoint_reference,
            )
            references = checkpoint["evidence_references"]
            if (
                checkpoint["run_id"] != binding.run_id
                or checkpoint["step_id"] != binding.step_id
                or checkpoint["active_stage"] != "step_accepted"
                or checkpoint["candidate_digest"] != binding.candidate_digest
                or checkpoint["coder_attempt_id"] != coder_attempt_id
                or checkpoint["coder_session_id"] != coder_session_id
                or checkpoint["coder_scope"] != asdict(coder_scope)
                or checkpoint["plan_digest"] != binding.plan_digest
                or checkpoint["execution_revision"] != binding.execution_revision
                or checkpoint["check_contract_digest"] != binding.check_contract_digest
                or checkpoint["workspace_identity_digest"]
                != binding.workspace_identity_digest
                or checkpoint["handover_scope"] != asdict(recipient_scope)
                or checkpoint["next_step_id"] != next_step_id
                or not isinstance(checkpoint["attempt_id"], str)
                or not checkpoint["attempt_id"].strip()
                or not set(accepted_event.evidence).issubset(references)
                or tuple(event.evidence) != (checkpoint_reference, *references)
            ):
                raise FinalReportError(
                    "Handover recovery checkpoint differs from its acceptance"
                )
            pending_checkpoint = checkpoint_reference
            expected_handover_attempt_id = checkpoint["attempt_id"]
            saw_recovery = True
            last_was_active_resume = False
            continue

        if event.stage != "step_accepted" or pending_checkpoint is None:
            raise FinalReportError(
                "Handover active resume has no matching held checkpoint"
            )
        if (
            len(event.evidence) < 3
            or event.evidence[0] != pending_checkpoint
            or len(event.evidence) != len(set(event.evidence))
        ):
            raise FinalReportError(
                "Handover active resume differs from its held checkpoint"
            )
        decision = _read_canonical_event_record(
            artifacts,
            event.evidence[1],
            label="Handover recovery decision",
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
        attestation_reference = decision["attestation_reference"]
        recovery_references = decision["evidence_references"]
        if (
            decision["checkpoint_digest"] != pending_checkpoint
            or decision["action"] != "retry"
            or not isinstance(decision["request_digest"], str)
            or _DIGEST_RE.fullmatch(decision["request_digest"]) is None
            or not isinstance(decision["actor"], str)
            or not decision["actor"].strip()
            or not isinstance(decision["authority_id"], str)
            or not decision["authority_id"].strip()
            or not isinstance(decision["rationale"], str)
            or not decision["rationale"].strip()
            or not isinstance(attestation_reference, str)
            or _DIGEST_RE.fullmatch(attestation_reference) is None
            or not isinstance(recovery_references, list)
            or any(
                not isinstance(reference, str)
                or _DIGEST_RE.fullmatch(reference) is None
                for reference in recovery_references
            )
            or len(recovery_references) != len(set(recovery_references))
            or event.evidence[2] != attestation_reference
            or tuple(event.evidence[3:]) != tuple(recovery_references)
        ):
            raise FinalReportError("Handover recovery decision is inconsistent")
        for reference in (attestation_reference, *recovery_references):
            try:
                artifacts.verify(reference)
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                raise FinalReportError(
                    "Handover recovery evidence is unavailable"
                ) from error
        _validate_handover_recovery_attestation(
            artifacts,
            attestation_reference,
            decision,
            checkpoint,
            checkpoint_reference=pending_checkpoint,
            binding=binding,
            policy=policy,
            next_step_id=next_step_id,
            recipient_scope=recipient_scope,
        )
        pending_checkpoint = None
        last_was_active_resume = True

    if allow_pending:
        return None
    raise FinalReportError("Accepted non-final step has no immediate handover")


def _read_handover_recovery_checkpoint(
    artifacts: ArtifactStore,
    reference: str,
) -> dict[str, object]:
    """Read a canonical current or safely upgradeable legacy checkpoint."""
    current_fields = {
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
    previous_fields = current_fields - {"next_step_id"}
    older_fields = previous_fields - {"handover_scope"}
    try:
        checkpoint = _read_canonical_event_record(
            artifacts,
            reference,
            label="Handover recovery checkpoint",
            expected_format="peach-runner-checkpoint-5",
            expected_fields=current_fields,
        )
    except FinalReportError as current_error:
        try:
            checkpoint = _read_canonical_event_record(
                artifacts,
                reference,
                label="Handover recovery checkpoint",
                expected_format="peach-runner-checkpoint-4",
                expected_fields=previous_fields,
            )
            checkpoint["next_step_id"] = None
        except FinalReportError:
            try:
                checkpoint = _read_canonical_event_record(
                    artifacts,
                    reference,
                    label="Handover recovery checkpoint",
                    expected_format="peach-runner-checkpoint-3",
                    expected_fields=older_fields,
                )
            except FinalReportError:
                raise current_error
            checkpoint["handover_scope"] = None
            checkpoint["next_step_id"] = None
    references = checkpoint.get("evidence_references")
    if (
        not isinstance(references, list)
        or any(
            not isinstance(value, str) or _DIGEST_RE.fullmatch(value) is None
            for value in references
        )
        or len(references) != len(set(references))
    ):
        raise FinalReportError("Handover checkpoint evidence is malformed")
    return checkpoint


def _validate_handover_recovery_attestation(
    artifacts: ArtifactStore,
    reference: str,
    decision: dict[str, object],
    checkpoint: dict[str, object],
    *,
    checkpoint_reference: str,
    binding: EvaluationBinding,
    policy: AcceptancePolicy,
    next_step_id: str,
    recipient_scope: SessionScope,
) -> None:
    """Bind persisted recovery-authority claims to the exact accepted retry."""
    attestation = _read_canonical_event_record(
        artifacts,
        reference,
        label="Handover recovery attestation",
        expected_format="peach-runner-recovery-attestation-1",
        expected_fields={
            "format",
            "policy_digest",
            "authority_id",
            "run_id",
            "step_id",
            "request",
            "action",
            "actor",
            "checkpoint_digest",
            "checkpoint",
            "rationale",
            "evidence_references",
        },
    )
    request = attestation["request"]
    decision_references = decision["evidence_references"]
    if not isinstance(request, dict) or set(request) != _STEP_RUN_REQUEST_FIELDS:
        raise FinalReportError("Handover recovery request attestation is malformed")
    for field in (
        "run_id",
        "step_id",
        "execution_revision",
        "implementation_prompt",
        "reviewer_prompt",
    ):
        _require_text(request[field], f"recovery request {field}")
    for field in (
        "plan_digest",
        "check_contract_digest",
        "workspace_identity_digest",
    ):
        _require_digest(request[field], f"recovery request {field}")
    for field in ("max_fix_attempts", "max_review_attempts"):
        value = request[field]
        if type(value) is not int or not 1 <= value <= 100:
            raise FinalReportError(f"Recovery request {field} is invalid")
    request_coder_scope = _decode_session_scope(
        request["coder_scope"], "Recovery request coder"
    )
    request_recipient_scope = _decode_session_scope(
        request["handover_scope"], "Recovery request handover"
    )
    if (
        not isinstance(request["next_step_id"], str)
        or not request["next_step_id"].strip()
        or request_coder_scope
        != _decode_session_scope(
            checkpoint["coder_scope"], "Handover recovery checkpoint coder"
        )
        or request_recipient_scope != recipient_scope
        or request["next_step_id"] != next_step_id
    ):
        raise FinalReportError(
            "Handover recovery request differs from the accepted next step"
        )
    request_digest = hashlib.sha256(_canonical_json(request)).hexdigest()
    if (
        attestation["policy_digest"] != binding.policy_digest
        or attestation["policy_digest"] != policy.digest
        or not isinstance(attestation["authority_id"], str)
        or not attestation["authority_id"].strip()
        or attestation["authority_id"] != decision["authority_id"]
        or attestation["authority_id"] != policy.human_authority_id
        or attestation["run_id"] != binding.run_id
        or attestation["step_id"] != binding.step_id
        or request_digest != decision["request_digest"]
        or request.get("run_id") != checkpoint["run_id"]
        or request.get("step_id") != checkpoint["step_id"]
        or request.get("plan_digest") != checkpoint["plan_digest"]
        or request.get("execution_revision") != checkpoint["execution_revision"]
        or request.get("check_contract_digest") != checkpoint["check_contract_digest"]
        or request.get("workspace_identity_digest")
        != checkpoint["workspace_identity_digest"]
        or request.get("coder_scope") != checkpoint["coder_scope"]
        or request.get("handover_scope") != checkpoint["handover_scope"]
        or request.get("next_step_id") != checkpoint["next_step_id"]
        or attestation["action"] != decision["action"]
        or attestation["action"] != "retry"
        or attestation["actor"] != decision["actor"]
        or attestation["actor"] != policy.owner_id
        or attestation["rationale"] != decision["rationale"]
        or not isinstance(attestation["rationale"], str)
        or not attestation["rationale"].strip()
        or attestation["checkpoint_digest"] != checkpoint_reference
        or attestation["checkpoint"] != checkpoint
        or attestation["evidence_references"] != decision_references
    ):
        raise FinalReportError(
            "Handover recovery attestation differs from its exact request"
        )


def _validate_accepted_step_coder_lifecycle(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    *,
    start_index: int,
    evaluation_index: int,
    review_index: int,
    binding: EvaluationBinding,
    review: VerifiedReview | ReviewEnvelope,
) -> _AcceptedStepLifecycle:
    """Bind accepted evaluation to a real handback, self-review, and test."""
    _validate_coder_repair_history(
        artifacts,
        events,
        start_index=start_index,
        evaluation_index=evaluation_index,
        binding=binding,
    )
    review_envelope = review.envelope if isinstance(review, VerifiedReview) else review
    matching_handbacks: list[tuple[AuditEvent, str, SessionScope]] = []
    for event in events[start_index:evaluation_index]:
        if (
            event.event_type != "coder_handback"
            or _event_step_id(event) != binding.step_id
        ):
            continue
        session_id, scope, candidate, _preflight = _load_coder_session_binding(
            artifacts, event
        )
        if (
            candidate == binding.candidate_digest
            and session_id == review_envelope.binding.coder_session_id
            and scope.workspace_identity == binding.workspace_identity_digest
        ):
            matching_handbacks.append((event, session_id, scope))
    if not matching_handbacks:
        raise FinalReportError("Accepted step has no matching coder handback")
    handback_event, coder_session_id, coder_scope = matching_handbacks[-1]
    all_step_handbacks = [
        event
        for event in events[start_index:evaluation_index]
        if event.event_type == "coder_handback"
        and _event_step_id(event) == binding.step_id
    ]
    if not all_step_handbacks or all_step_handbacks[-1] != handback_event:
        raise FinalReportError(
            "Accepted evaluation differs from the latest coder handback"
        )
    handback_evidence = handback_event.evidence
    output_reference = handback_evidence[0]

    attempt_starts = [
        event
        for event in events[start_index : handback_event.version - 1]
        if event.event_type == "coder_attempt_started"
        and event.attempt_id == handback_event.attempt_id
        and _event_step_id(event) == binding.step_id
    ]
    if len(attempt_starts) != 1:
        raise FinalReportError("Accepted coder handback has no unique started attempt")
    if handback_event.attempt_id is None:
        raise FinalReportError("Accepted coder handback has no attempt identity")

    handback_actions = [handback_event]
    for event in events[handback_event.version : evaluation_index]:
        if (
            event.event_type == "coder_handback_reused"
            and _event_step_id(event) == binding.step_id
            and event.attempt_id == handback_event.attempt_id
        ):
            if event.evidence != handback_evidence:
                raise FinalReportError(
                    "Reused coder handback differs from its original evidence"
                )
            handback_actions.append(event)
    latest_handback_action = max(event.version for event in handback_actions)

    self_review_events = [
        event
        for event in events[latest_handback_action:evaluation_index]
        if event.event_type == "self_review_clear"
        and _event_step_id(event) == binding.step_id
        and len(event.evidence) == 3
        and event.evidence[0] == output_reference
    ]
    if not self_review_events:
        raise FinalReportError(
            "Accepted coder handback has no matching clear self-review"
        )
    self_review_event = self_review_events[-1]
    self_review_record = _read_canonical_event_record(
        artifacts,
        self_review_event.evidence[2],
        label="Accepted self-review handback",
        expected_format=_SELF_REVIEW_HANDBACK_FORMAT,
        expected_fields={
            "format",
            "run_id",
            "step_id",
            "attempt_id",
            "coder_attempt_id",
            "coder_session_id",
            "candidate_digest",
            "verdict",
            "finding_ids",
            "evidence_reference",
            "handback_evidence_reference",
        },
    )
    if (
        self_review_event.attempt_id is None
        or self_review_record["run_id"] != binding.run_id
        or self_review_record["step_id"] != binding.step_id
        or self_review_record["attempt_id"] != self_review_event.attempt_id
        or self_review_record["coder_attempt_id"] != handback_event.attempt_id
        or self_review_record["coder_session_id"] != coder_session_id
        or self_review_record["candidate_digest"] != binding.candidate_digest
        or self_review_record["verdict"] != "clear"
        or self_review_record["finding_ids"] != []
        or self_review_record["evidence_reference"] != self_review_event.evidence[1]
        or self_review_record["handback_evidence_reference"] != output_reference
    ):
        raise FinalReportError(
            "Accepted self-review handback differs from its audit event"
        )

    checks_events = [
        event
        for event in events[self_review_event.version : evaluation_index]
        if event.event_type == "checks_passed"
        and _event_step_id(event) == binding.step_id
        and len(event.evidence) >= 5
        and event.evidence[0] == output_reference
        and event.evidence[1] == self_review_event.evidence[1]
        and event.evidence[-2] == self_review_event.evidence[2]
    ]
    if not checks_events:
        raise FinalReportError("Accepted coder handback has no matching passing checks")
    checks_event = checks_events[-1]
    invalidating_events = {
        "coder_attempt_started",
        "coder_handback",
        "coder_handback_reused",
        "self_review_findings",
        "checks_failed",
    }
    if any(
        event.event_type in invalidating_events
        and _event_step_id(event) == binding.step_id
        for event in events[checks_event.version : evaluation_index]
    ):
        raise FinalReportError("Passing checks precede a later coder or test attempt")

    if not (
        handback_event.version
        < self_review_event.version
        < checks_event.version
        < events[evaluation_index].version
        < events[review_index].version
    ):
        raise FinalReportError("Accepted coder lifecycle is out of order")
    _require_text(self_review_event.attempt_id, "self-review attempt")
    _require_text(checks_event.attempt_id, "passing-check attempt")
    if self_review_event.attempt_id == checks_event.attempt_id:
        raise FinalReportError(
            "Self-review and passing checks reuse one attempt identity"
        )
    check_evidence = checks_event.evidence[2:-2]
    check_record = _read_canonical_event_record(
        artifacts,
        checks_event.evidence[-1],
        label="Accepted passing-check handback",
        expected_format=_CHECK_HANDBACK_FORMAT,
        expected_fields={
            "format",
            "run_id",
            "step_id",
            "attempt_id",
            "evaluation_binding",
            "passed",
            "evidence_references",
            "handback_evidence_reference",
            "coder_attempt_id",
            "coder_session_id",
            "self_review_attempt_id",
            "self_review_verdict",
            "self_review_evidence_reference",
            "self_review_record_reference",
        },
    )
    if (
        checks_event.attempt_id is None
        or check_record["run_id"] != binding.run_id
        or check_record["step_id"] != binding.step_id
        or check_record["attempt_id"] != checks_event.attempt_id
        or check_record["evaluation_binding"] != asdict(binding)
        or check_record["passed"] is not True
        or check_record["evidence_references"] != list(check_evidence)
        or check_record["handback_evidence_reference"] != output_reference
        or check_record["coder_attempt_id"] != handback_event.attempt_id
        or check_record["coder_session_id"] != coder_session_id
        or check_record["self_review_attempt_id"] != self_review_event.attempt_id
        or check_record["self_review_verdict"] != self_review_record["verdict"]
        or check_record["self_review_evidence_reference"]
        != self_review_event.evidence[1]
        or check_record["self_review_record_reference"] != self_review_event.evidence[2]
        or not check_evidence
    ):
        raise FinalReportError(
            "Accepted passing-check handback differs from its audit event"
        )
    for reference in (*self_review_event.evidence, *checks_event.evidence):
        _require_digest(reference, "accepted coder lifecycle evidence")
        try:
            artifacts.verify(reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError(
                "Accepted coder lifecycle evidence is unavailable"
            ) from error
    return _AcceptedStepLifecycle(
        handback_event=handback_event,
        coder_session_id=coder_session_id,
        coder_scope=coder_scope,
        coder_attempt_id=handback_event.attempt_id,
        self_review_attempt_id=self_review_event.attempt_id,
        checks_attempt_id=checks_event.attempt_id,
        check_evidence_references=tuple(check_evidence),
        reviewer_attempt_id=review_envelope.binding.attempt_id,
    )


def _validate_coder_repair_history(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    *,
    start_index: int,
    evaluation_index: int,
    binding: EvaluationBinding,
) -> None:
    """Validate every repair handback and its preceding feedback records.

    Accepted-step replay must account for failed self-review, check, and
    owner-rejection paths that occurred before the final accepted evaluation.
    The first handback in a step uses implementation preflight; after any
    repair trigger, later handbacks must use fix preflight.
    """
    attempt_starts: dict[str, AuditEvent] = {}
    handbacks: dict[str, AuditEvent] = {}
    fix_required = False
    repair_context_reference: str | None = None
    pending_source: AuditEvent | None = None
    pending_unconsumed = False
    pending_context: dict[str, object] | None = None
    for index in range(start_index, evaluation_index):
        event = events[index]
        if _event_step_id(event) != binding.step_id:
            continue
        if event.event_type == "coder_attempt_started":
            if event.attempt_id is None:
                raise FinalReportError("Coder attempt start has no identity")
            _require_text(event.attempt_id, "coder attempt start")
            if fix_required and (
                repair_context_reference is None
                or event.evidence.count(repair_context_reference) != 1
                or pending_source is None
                or event.evidence.count(pending_source.evidence[0]) != 1
            ):
                raise FinalReportError(
                    "Repair attempt start does not retain its triggering context"
                )
            if event.attempt_id in attempt_starts:
                raise FinalReportError("Coder attempt start identity is reused")
            attempt_starts[event.attempt_id] = event
            pending_unconsumed = False
            continue

        if event.event_type == "coder_handback":
            if event.attempt_id is None:
                raise FinalReportError("Coder handback has no attempt identity")
            attempt_start = attempt_starts.get(event.attempt_id)
            if attempt_start is None or attempt_start.version >= event.version:
                raise FinalReportError(
                    "Coder handback has no preceding unique attempt start"
                )
            if event.attempt_id in handbacks:
                raise FinalReportError("Coder handback attempt identity is reused")
            _load_coder_session_binding(artifacts, event)
            binding_record = _read_canonical_event_record(
                artifacts,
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
            expected_phase = "fix" if fix_required else "implementation"
            if binding_record["session_preflight_phase"] != expected_phase:
                raise FinalReportError(
                    "Coder session phase differs from the step repair sequence"
                )
            handbacks[event.attempt_id] = event
            continue

        if event.event_type in {
            "self_review_findings",
            "checks_failed",
            "repair_context_saved",
        }:
            source, context = _validate_repair_context_event(
                artifacts,
                event,
                events[:index],
                binding=binding,
                handbacks=handbacks,
            )
            if pending_context is not None and (
                repair_context_reference not in event.evidence[:-1]
                or not set(pending_context["finding_ids"]).issubset(
                    context["finding_ids"]
                )
                or not set(pending_context["repair_context"]).issubset(
                    context["repair_context"]
                )
                or (pending_unconsumed and source != pending_source)
            ):
                raise FinalReportError(
                    "Successive repair contexts do not retain their prior trigger"
                )
            pending_source = source
            pending_context = context
            pending_unconsumed = True
            repair_context_reference = event.evidence[-1]
            fix_required = True
        elif event.event_type == "step_rejected":
            fix_required = True
            # A rejection requires a new context before repair, while its
            # preceding obligations must remain linked into that context.
            pending_source = None
            pending_unconsumed = False


def _validate_repair_context_event(
    artifacts: ArtifactStore,
    event: AuditEvent,
    prior_events: tuple[AuditEvent, ...],
    *,
    binding: EvaluationBinding,
    handbacks: dict[str, AuditEvent],
) -> tuple[AuditEvent, dict[str, object]]:
    """Return the validated source handback and canonical repair context."""
    if not event.evidence:
        raise FinalReportError("Repair-stage event has no retained context")
    context_reference = event.evidence[-1]
    repair_context = _read_repair_context_record(artifacts, context_reference)
    coder_attempt_id = repair_context["coder_attempt_id"]
    _require_text(coder_attempt_id, "repair coder attempt")
    source_events = [
        prior
        for prior in prior_events
        if prior.event_type == "coder_handback"
        and prior.attempt_id == coder_attempt_id
        and _event_step_id(prior) == binding.step_id
    ]
    source_event = handbacks.get(coder_attempt_id)
    if (
        len(source_events) != 1
        or source_event is None
        or source_events[0] != source_event
        or len(source_event.evidence) != 3
    ):
        raise FinalReportError("Repair context has no unique prior coder handback")
    coder_session_id, _scope, candidate_digest, _preflight = (
        _load_coder_session_binding(artifacts, source_event)
    )
    finding_ids = repair_context["finding_ids"]
    repair_items = repair_context["repair_context"]
    evidence_references = repair_context["evidence_references"]
    if (
        repair_context["run_id"] != binding.run_id
        or repair_context["step_id"] != binding.step_id
        or repair_context["trigger"] != event.event_type
        or not isinstance(event.attempt_id, str)
        or not event.attempt_id.strip()
        or repair_context["trigger_attempt_id"] != event.attempt_id
        or repair_context["coder_session_id"] != coder_session_id
        or repair_context["candidate_digest"] != candidate_digest
        or repair_context["coder_binding_reference"] != source_event.evidence[2]
        or not isinstance(finding_ids, list)
        or len(finding_ids) > 256
        or any(not isinstance(value, str) or not value.strip() for value in finding_ids)
        or len(finding_ids) != len(set(finding_ids))
        or not isinstance(repair_items, list)
        or len(repair_items) > 256
        or any(
            not isinstance(value, str) or not value.strip() for value in repair_items
        )
        or not isinstance(evidence_references, list)
        or any(
            not isinstance(reference, str) or _DIGEST_RE.fullmatch(reference) is None
            for reference in evidence_references
        )
        or len(evidence_references) != len(set(evidence_references))
        or tuple(evidence_references) != event.evidence[:-1]
    ):
        raise FinalReportError("Repair context differs from its event or handback")
    if (event.event_type == "self_review_findings" and not finding_ids) or (
        event.event_type == "checks_failed"
        and "required-checks-failed" not in finding_ids
    ):
        raise FinalReportError("Repair context omits its triggering finding")
    if event.event_type == "repair_context_saved" and (
        event.attempt_id != source_event.attempt_id
    ):
        raise FinalReportError("Saved repair context names another coder attempt")
    for reference in evidence_references:
        try:
            artifacts.verify(reference)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            raise FinalReportError("Repair context evidence is unavailable") from error
    return source_event, repair_context


def _load_coder_session_binding(
    artifacts: ArtifactStore,
    event: AuditEvent,
) -> tuple[str, SessionScope, str, str]:
    """Load one coder handback's canonical session and preflight lineage."""
    if (
        event.event_type != "coder_handback"
        or event.attempt_id is None
        or len(event.evidence) != 3
        or _event_step_id(event) is None
    ):
        raise FinalReportError("Coder handback event is incomplete")
    output_reference, candidate_digest, binding_reference = event.evidence
    _require_digest(output_reference, "coder handback output")
    _require_digest(candidate_digest, "coder handback candidate")
    _require_text(event.attempt_id, "coder handback attempt")
    binding = _read_canonical_event_record(
        artifacts,
        binding_reference,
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
    scope = _decode_session_scope(binding.get("scope"), "Coder session")
    session_id = binding.get("native_session_id")
    preflight_reference = binding.get("session_preflight_reference")
    step_id = _event_step_id(event)
    if (
        binding.get("run_id") != event.run_id
        or binding.get("step_id") != step_id
        or binding.get("attempt_id") != event.attempt_id
        or binding.get("candidate_digest") != candidate_digest
        or binding.get("handback_evidence_reference") != output_reference
        or binding.get("session_preflight_phase") not in {"implementation", "fix"}
        or not isinstance(session_id, str)
        or not isinstance(preflight_reference, str)
        or scope.workspace_identity == ""
    ):
        raise FinalReportError("Coder session binding differs from its event")
    try:
        validate_native_session_id(session_id)
    except SessionContractError as error:
        raise FinalReportError("Coder session identity is invalid") from error
    _validate_session_preflight(
        artifacts,
        preflight_reference,
        run_id=event.run_id,
        step_id=step_id,
        attempt_id=event.attempt_id,
        session_id=session_id,
        scope=scope,
        phase=binding["session_preflight_phase"],
    )
    return session_id, scope, candidate_digest, preflight_reference


def _validate_session_preflight(
    artifacts: ArtifactStore,
    reference: str,
    *,
    run_id: str,
    step_id: str,
    attempt_id: str,
    session_id: str,
    scope: SessionScope,
    phase: str,
) -> None:
    """Require one canonical preflight bound to a role session and phase."""
    preflight = _read_canonical_event_record(
        artifacts,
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
    preflight_scope = _decode_session_scope(preflight.get("scope"), "Session preflight")
    source_reference = preflight.get("evidence_reference")
    if (
        preflight.get("run_id") != run_id
        or preflight.get("step_id") != step_id
        or preflight.get("attempt_id") != attempt_id
        or preflight.get("phase") != phase
        or preflight.get("native_session_id") != session_id
        or preflight_scope != scope
        or preflight.get("verified") is not True
        or preflight.get("source") not in {"fixture", "runtime"}
        or not isinstance(source_reference, str)
    ):
        raise FinalReportError("Session preflight differs from its role event")
    _require_digest(source_reference, "session preflight source")
    try:
        artifacts.verify(source_reference)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError("Session preflight source is unavailable") from error


def _decode_session_scope(value: object, label: str) -> SessionScope:
    """Decode a complete persisted session scope without dropping fields."""
    if not isinstance(value, dict) or set(value) != set(
        SessionScope.__dataclass_fields__
    ):
        raise FinalReportError(f"{label} scope is incomplete")
    try:
        return SessionScope(**value)
    except (SessionContractError, TypeError, ValueError) as error:
        raise FinalReportError(f"{label} scope is invalid") from error


def _read_canonical_event_record(
    artifacts: ArtifactStore,
    reference: str,
    *,
    label: str,
    expected_format: str,
    expected_fields: set[str],
) -> dict[str, object]:
    """Read one exact canonical runner evidence record by digest."""
    _require_digest(reference, f"{label.lower()} reference")
    try:
        artifacts.verify(reference)
        encoded = artifacts.read(reference)
        document = json.loads(
            encoded,
            object_pairs_hook=_reject_duplicate_json_fields,
            parse_constant=_reject_json_constant,
        )
    except (OSError, RuntimeError, TypeError, UnicodeError, ValueError) as error:
        raise FinalReportError(f"{label} is unavailable or malformed") from error
    if (
        not isinstance(document, dict)
        or set(document) != expected_fields
        or document.get("format") != expected_format
        or _canonical_json(document) != encoded
        or hashlib.sha256(encoded).hexdigest() != reference
    ):
        raise FinalReportError(f"{label} is noncanonical or incomplete")
    return document


def _read_repair_context_record(
    artifacts: ArtifactStore,
    reference: str,
) -> dict[str, object]:
    """Read an exact repair context that binds its triggering attempt."""
    return _read_canonical_event_record(
        artifacts,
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


def _reject_duplicate_json_fields(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    """Reject duplicate object keys in retained runner records."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> object:
    """Reject nonstandard JSON numbers in retained runner records."""
    raise ValueError(f"Invalid JSON constant: {value}")


def _validate_handover_event(
    artifacts: ArtifactStore,
    confirmed: ConfirmedPlan,
    handover_event: AuditEvent,
    *,
    accepted_event: AuditEvent,
    binding: EvaluationBinding,
    source_session_id: str,
    source_scope: SessionScope,
    next_step_id: str,
    recipient_scope: SessionScope,
    runner_id: str,
    require_attempt_record: bool = False,
) -> None:
    """Verify one accepted-step packet, receipt, recipient, and next step."""
    if (
        handover_event.run_id != binding.run_id
        or handover_event.event_type != "handover_confirmed"
        or handover_event.actor != runner_id
        or handover_event.stage != "step_accepted"
        or _event_step_id(handover_event) != binding.step_id
        or (
            len(handover_event.evidence) != 5
            if require_attempt_record
            else len(handover_event.evidence) not in {4, 5}
        )
        or handover_event.evidence[2] != binding.candidate_digest
        or handover_event.attempt_id is None
    ):
        raise FinalReportError("Accepted-step handover event is incomplete")
    _require_text(handover_event.attempt_id, "handover attempt")
    _validate_session_preflight(
        artifacts,
        handover_event.evidence[3],
        run_id=binding.run_id,
        step_id=binding.step_id,
        attempt_id=handover_event.attempt_id,
        session_id=source_session_id,
        scope=source_scope,
        phase="handover",
    )
    packet_document = _read_canonical_event_record(
        artifacts,
        handover_event.evidence[0],
        label="Handover packet",
        expected_format="peach-handover-packet-1",
        expected_fields={"format", "packet"},
    )
    receipt_document = _read_canonical_event_record(
        artifacts,
        handover_event.evidence[1],
        label="Handover receipt",
        expected_format="peach-handover-receipt-1",
        expected_fields={"format", "receipt"},
    )
    raw_packet = packet_document.get("packet")
    raw_receipt = receipt_document.get("receipt")
    if (
        not isinstance(raw_packet, dict)
        or set(raw_packet) != set(HandoverPacket.__dataclass_fields__)
        or not isinstance(raw_receipt, dict)
        or set(raw_receipt) != set(HandoverReceipt.__dataclass_fields__)
    ):
        raise FinalReportError("Handover packet or receipt is malformed")
    packet_data = dict(raw_packet)
    receipt_data = dict(raw_receipt)
    packet_data["source_scope"] = _decode_session_scope(
        packet_data["source_scope"], "Handover source"
    )
    packet_data["recipient_scope"] = _decode_session_scope(
        packet_data["recipient_scope"], "Handover recipient"
    )
    receipt_data["recipient_scope"] = _decode_session_scope(
        receipt_data["recipient_scope"], "Receipt recipient"
    )
    try:
        packet = HandoverPacket(**packet_data)
        receipt = HandoverReceipt(**receipt_data)
        verify_handover_receipt(packet, receipt, recipient_scope)
        _require_digest(receipt.evidence_reference, "handover receipt evidence")
        artifacts.verify(receipt.evidence_reference)
        payload = json.loads(
            packet.payload_json,
            object_pairs_hook=_reject_duplicate_json_fields,
            parse_constant=_reject_json_constant,
        )
    except (
        SessionContractError,
        OSError,
        TypeError,
        UnicodeError,
        ValueError,
    ) as error:
        raise FinalReportError("Retained handover receipt is invalid") from error
    expected_payload = {
        "run_id": binding.run_id,
        "source_step_id": binding.step_id,
        "next_step_id": next_step_id,
        "plan_digest": binding.plan_digest,
        "candidate_digest": binding.candidate_digest,
        "decision_digest": accepted_event.evidence[0],
    }
    if (
        packet.candidate_digest != binding.candidate_digest
        or packet.source_session_id != source_session_id
        or packet.source_scope != source_scope
        or packet.recipient_scope != recipient_scope
        or not _is_plan_digest_in_presentation_lineage(
            artifacts, confirmed, binding.plan_digest
        )
        or not isinstance(payload, dict)
        or any(payload.get(name) != value for name, value in expected_payload.items())
    ):
        raise FinalReportError("Handover packet differs from its acceptance")
    if len(handover_event.evidence) == 5:
        attempt_record = _read_canonical_event_record(
            artifacts,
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
            attempt_record["run_id"] != binding.run_id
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
            raise FinalReportError(
                "Handover attempt record differs from its commit event"
            )


def _validate_final_check_lineage(
    artifacts: ArtifactStore,
    events: tuple[AuditEvent, ...],
    *,
    run_id: str,
    attempt_reference: str,
    attempt_record: dict[str, object],
    accepted_results: tuple[
        tuple[EvaluationBinding, VerifiedReview, StepDecisionResult], ...
    ],
    final_step_lifecycle: _AcceptedStepLifecycle,
) -> None:
    """Bind report checks to their durable attempt and accepted handback."""
    if not accepted_results or not events:
        raise FinalReportError("Final check lineage is unavailable")
    attempt_id = attempt_record["attempt_id"]
    check_event = next(
        (
            event
            for event in reversed(events)
            if event.event_type
            in {"plan_final_checks_passed", "plan_final_checks_failed"}
        ),
        None,
    )
    accepted_binding, accepted_review, accepted_decision = accepted_results[-1]
    handback_version = attempt_record["handback_event_version"]
    review_events = tuple(
        event
        for event in events
        if event.event_type == "review_recorded"
        and event.evidence
        and event.evidence[0] == accepted_review.digest
    )
    review_event = review_events[0] if len(review_events) == 1 else None
    if (
        check_event is None
        or check_event.event_type != "plan_final_checks_passed"
        or check_event.run_id != run_id
        or check_event.actor != events[0].actor
        or check_event.attempt_id != attempt_id
        or attempt_id in attempt_record["cumulative_attempt_ids"]
        or type(handback_version) is not int
        or not 1 <= handback_version <= len(events)
        or review_event is None
        or accepted_decision.event.version >= check_event.version
        or any(
            event.attempt_id == attempt_id and event is not check_event
            for event in events
        )
    ):
        raise FinalReportError("Final check has no unique successful audit event")

    handback_event = events[handback_version - 1]
    if (
        handback_event.version != handback_version
        or handback_event.run_id != run_id
        or handback_event.event_type != "coder_handback"
        or handback_event.version != final_step_lifecycle.handback_event.version
        or handback_event.attempt_id is None
        or len(handback_event.evidence) != 3
        or list(handback_event.evidence)
        != attempt_record["handback_evidence_references"]
        or handback_event.evidence[1] != accepted_binding.candidate_digest
        or handback_event.version >= review_event.version
        or final_step_lifecycle.coder_session_id
        != accepted_review.envelope.binding.coder_session_id
    ):
        raise FinalReportError(
            "Final check attempt does not identify the accepted coder handback"
        )

    binding_reference = handback_event.evidence[2]
    try:
        artifacts.verify(binding_reference)
        binding_bytes = artifacts.read(binding_reference)
        handback_binding = json.loads(binding_bytes)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError("Final coder handback binding is unavailable") from error
    expected_binding_fields = {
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
    }
    if (
        not isinstance(handback_binding, dict)
        or set(handback_binding) != expected_binding_fields
        or _canonical_json(handback_binding) != binding_bytes
        or hashlib.sha256(binding_bytes).hexdigest() != binding_reference
        or handback_binding.get("format") != "peach-coder-session-binding-2"
        or handback_binding.get("run_id") != run_id
        or handback_binding.get("step_id") != accepted_binding.step_id
        or handback_binding.get("attempt_id") != handback_event.attempt_id
        or handback_binding.get("candidate_digest") != accepted_binding.candidate_digest
        or handback_binding.get("handback_evidence_reference")
        != handback_event.evidence[0]
        or handback_binding.get("native_session_id")
        != accepted_review.envelope.binding.coder_session_id
        or handback_binding.get("session_preflight_phase")
        not in {
            "implementation",
            "fix",
        }
        or not isinstance(handback_binding.get("scope"), dict)
        or not isinstance(handback_binding.get("session_preflight_reference"), str)
    ):
        raise FinalReportError("Final coder handback binding differs from acceptance")

    preflight_reference = handback_binding["session_preflight_reference"]
    try:
        artifacts.verify(preflight_reference)
        preflight_bytes = artifacts.read(preflight_reference)
        preflight = json.loads(preflight_bytes)
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise FinalReportError(
            "Final coder preflight evidence is unavailable"
        ) from error
    expected_preflight_fields = {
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
    }
    if (
        not isinstance(preflight, dict)
        or set(preflight) != expected_preflight_fields
        or _canonical_json(preflight) != preflight_bytes
        or hashlib.sha256(preflight_bytes).hexdigest() != preflight_reference
        or preflight.get("format") != "peach-runner-session-preflight-1"
        or preflight.get("run_id") != run_id
        or preflight.get("step_id") != accepted_binding.step_id
        or preflight.get("attempt_id") != handback_event.attempt_id
        or preflight.get("phase") != handback_binding["session_preflight_phase"]
        or preflight.get("native_session_id")
        != accepted_review.envelope.binding.coder_session_id
        or preflight.get("scope") != handback_binding["scope"]
        or preflight.get("verified") is not True
        or preflight.get("source") not in {"fixture", "runtime"}
        or not isinstance(preflight.get("evidence_reference"), str)
    ):
        raise FinalReportError("Final coder preflight does not match its handback")
    _require_digest(preflight["evidence_reference"], "coder preflight source")
    artifacts.verify(preflight["evidence_reference"])

    expected_event_evidence = (
        attempt_reference,
        *attempt_record["check_evidence_references"],
    )
    if check_event.evidence != expected_event_evidence:
        raise FinalReportError("Final check audit evidence differs from its report")
