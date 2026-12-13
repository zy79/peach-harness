"""Synthetic stage-runner tests for IP-06C."""

from __future__ import annotations

import json
import threading
import unittest
import uuid
from contextlib import contextmanager
from dataclasses import replace
from types import MethodType
from typing import Callable, Iterator
from unittest.mock import patch

import test_step_acceptance as acceptance_fixtures

from peach import decisions as decisions_module
from peach import report as report_module
from peach import review as review_module
from peach import runner as runner_module
from peach.artifacts import ArtifactStore
from peach.candidate import seal_candidate, workspace_identity_digest
from peach.checks import (
    CheckContractSource,
    CheckDefinition,
    confirm_check_contracts,
)
from peach.decisions import AcceptancePolicy, EvaluationBinding, StepDecisionResult
from peach.plan import confirm_plan, load_confirmed_plan, map_plan
from peach.review import (
    FindingDisposition,
    FindingDispositionEvidence,
    ReviewBinding,
    ReviewFinding,
    ReviewProtocolError,
    VerifiedReview,
    publish_finding_disposition_evidence,
)
from peach.runner import (
    AcceptanceEvidence,
    CheckHandback,
    CoderFindingDispute,
    CoderHandback,
    HandoverOutput,
    RejectionFeedback,
    ReconciliationRequired,
    Runner,
    RunnerBlockedError,
    SelfReviewHandback,
    StepRunRequest,
)
from peach.state import AuditEvent
from peach.workspace import WorktreeIdentity, create_worktree
from peach.sessions import (
    HandoverPacket,
    HandoverReceipt,
    SessionEvidence,
    SessionScope,
)


class _Lease:
    """Record one synchronous role lease and its terminal quiescence check."""

    def __init__(self, gate: "_AttemptGate", attempt_id: str) -> None:
        self.gate = gate
        self.attempt_id = attempt_id
        self.verified = False

    def verify_quiescent(self) -> None:
        """Mark the attempt terminal before another role may claim the gate."""
        self.verified = True


class _AttemptGate:
    """Test-only coordinator that rejects overlapping role attempts."""

    def __init__(
        self,
        before_claim: Callable[[str, str], None] | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self.active = 0
        self.maximum_active = 0
        self.attempts: list[tuple[str, str]] = []
        self.before_claim = before_claim

    @contextmanager
    def claim(
        self,
        run_id: str,
        step_id: str,
        role: str,
        attempt_id: str,
    ) -> Iterator[_Lease]:
        """Grant one test lease at a time and require terminal evidence."""
        del run_id, step_id
        if not self._lock.acquire(blocking=False):
            raise AssertionError("runner overlapped two role attempts")
        self.active += 1
        self.maximum_active = max(self.maximum_active, self.active)
        self.attempts.append((role, attempt_id))
        lease = _Lease(self, attempt_id)
        try:
            if self.before_claim is not None:
                self.before_claim(role, attempt_id)
            yield lease
            if not lease.verified:
                raise AssertionError("runner advanced without quiescent evidence")
        finally:
            self.active -= 1
            self._lock.release()


class _QuotaError(RuntimeError):
    """Provide bounded provider failure fields without test-only raw parsing."""

    def __init__(self, private_message: str) -> None:
        """Attach safe classification fields and a deliberately private message."""
        super().__init__(private_message)
        self.provider_status = 429
        self.error_code = "quota_exceeded"
        self.output_state = "partial"


class _MalformedOutputError(ValueError):
    """Identify a malformed provider handback without storing its raw text."""

    def __init__(self, private_message: str) -> None:
        """Attach bounded protocol classification fields."""
        super().__init__(private_message)
        self.error_code = "invalid_json"
        self.output_state = "malformed"


class _SyntheticServices:
    """Run fixture turns while keeping acceptance on the real decision API."""

    def __init__(
        self,
        fixture: acceptance_fixtures.StepAcceptanceTests,
        binding_template: EvaluationBinding,
        policy: AcceptancePolicy,
        *,
        stale_self_review: bool = False,
        stale_coder_handback: bool = False,
        missing_self_review: bool = False,
        malformed_self_review: bool = False,
        incomplete_self_review: bool = False,
        mutate_after_self_review: bool = False,
        missing_handover: bool = False,
        malformed_handover_receipt: bool = False,
        missing_review: bool = False,
        reject_first_acceptance: bool = False,
        review_finding_first: bool = False,
        review_finding_attempts: frozenset[int] | None = None,
        reject_findings: bool = False,
        dispute_first_finding: bool = False,
        self_review_findings_first: bool = False,
        blocked_self_review: bool = False,
        fail_first_check: bool = True,
        fail_check_numbers: frozenset[int] | None = None,
        operation_failure: BaseException | None = None,
        wrong_fix_preflight: bool = False,
        wrong_handover_preflight: bool = False,
        reuse_reviewer_session: bool = False,
    ) -> None:
        self.fixture = fixture
        self.binding_template = binding_template
        self.policy = policy
        self.stale_self_review = stale_self_review
        self.stale_coder_handback = stale_coder_handback
        self.missing_self_review = missing_self_review
        self.malformed_self_review = malformed_self_review
        self.incomplete_self_review = incomplete_self_review
        self.mutate_after_self_review = mutate_after_self_review
        self.missing_handover = missing_handover
        self.malformed_handover_receipt = malformed_handover_receipt
        self.missing_review = missing_review
        self.reject_first_acceptance = reject_first_acceptance
        self.review_finding_first = review_finding_first
        self.review_finding_attempts = (
            frozenset({1})
            if review_finding_attempts is None and review_finding_first
            else (review_finding_attempts or frozenset())
        )
        self.reject_findings = reject_findings
        self.dispute_first_finding = dispute_first_finding
        self.self_review_findings_first = self_review_findings_first
        self.blocked_self_review = blocked_self_review
        self.fail_first_check = fail_first_check
        self.fail_check_numbers = (
            frozenset({1})
            if fail_check_numbers is None and fail_first_check
            else (fail_check_numbers or frozenset())
        )
        self.operation_failure = operation_failure
        self.wrong_fix_preflight = wrong_fix_preflight
        self.wrong_handover_preflight = wrong_handover_preflight
        self.reuse_reviewer_session = reuse_reviewer_session
        self.acceptance_count = 0
        self.coder_session_id = str(uuid.uuid4())
        self.coder_scope = self._scope("coder")
        self.handover_scope = self._scope("next-coder")
        self.current_candidate = fixture.candidate
        self.implementation_count = 0
        self.self_review_count = 0
        self.check_count = 0
        self.review_count = 0
        self.repair_count = 0
        self.handover_count = 0
        self.handover_attempt_ids: list[str] = []
        self.unavailable_handover_evidence_reference: str | None = None
        self.session_preflight_count = 0
        self.continuation_preflight_count = 0
        self.reviewer_preflight_count = 0
        self.dispute_review_count = 0
        self.reviewer_session_count = 0
        self.first_reviewer_session_id = str(uuid.uuid4())
        self.reviewer_session_ids: list[str] = []
        self.repair_contexts: list[tuple[str, ...]] = []
        self.repair_finding_ids: list[tuple[str, ...]] = []

    def _scope(self, profile_id: str) -> SessionScope:
        """Return a stable test scope tied to the managed workspace."""
        return SessionScope(
            account_reference="account:fixture",
            session_store_identity=f"session-store:{profile_id}",
            workspace_identity=workspace_identity_digest(self.fixture.workspace),
            host_identity="host:fixture",
            profile_id=profile_id,
            profile_version=1,
            checkpoint_id=f"checkpoint:{profile_id}",
            revision="revision:1",
            policy_id=f"policy:{profile_id}",
            policy_version=1,
            permission_scope="fixture-only",
        )

    def _handback(self, attempt_id: str) -> CoderHandback:
        """Publish a fixture handback bound to the current sealed candidate."""
        if self.stale_coder_handback:
            attempt_id = f"stale:{attempt_id}"
        evidence = self.fixture.artifacts.publish(
            f"coder:{attempt_id}:{self.current_candidate.digest}".encode()
        )
        return CoderHandback(
            attempt_id=attempt_id,
            session=SessionEvidence(
                native_session_id=self.coder_session_id,
                scope=self.coder_scope,
                verified=True,
                source="fixture",
                evidence_reference=evidence,
            ),
            candidate_digest=self.current_candidate.digest,
            evidence_reference=evidence,
        )

    def prepare_implementation_session(
        self, request: StepRunRequest, attempt_id: str
    ) -> SessionEvidence:
        """Select the fixture session without running an implementation turn."""
        del request
        self.session_preflight_count += 1
        evidence = self.fixture.artifacts.publish(
            f"coder-session-preflight:{attempt_id}:{self.coder_session_id}".encode()
        )
        return SessionEvidence(
            native_session_id=self.coder_session_id,
            scope=self.coder_scope,
            verified=True,
            source="fixture",
            evidence_reference=evidence,
        )

    def implement(
        self,
        request: StepRunRequest,
        attempt_id: str,
        session: SessionEvidence,
    ) -> CoderHandback:
        """Return the starting candidate under the preflight-selected session."""
        del request
        if self.operation_failure is not None:
            raise self.operation_failure
        if (
            session.native_session_id != self.coder_session_id
            or session.scope != self.coder_scope
        ):
            raise AssertionError("Implementation used another coder session")
        self.implementation_count += 1
        return self._handback(attempt_id)

    def prepare_coder_continuation(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        phase: str,
        attempt_id: str,
    ) -> SessionEvidence:
        """Preflight the exact retained coder checkpoint before continuation."""
        del request
        self.continuation_preflight_count += 1
        session_id = handback.session.native_session_id
        scope = handback.session.scope
        if phase == "fix" and self.wrong_fix_preflight:
            session_id = f"wrong:{session_id}"
        if phase == "handover" and self.wrong_handover_preflight:
            session_id = f"wrong:{session_id}"
        evidence = self.fixture.artifacts.publish(
            f"coder-continuation:{attempt_id}:{session_id}".encode()
        )
        return SessionEvidence(
            native_session_id=session_id,
            scope=scope,
            verified=True,
            source=handback.session.source,
            evidence_reference=evidence,
        )

    def prepare_reviewer_session(
        self,
        request: StepRunRequest,
        attempt_id: str,
        excluded_session_ids: frozenset[str],
    ) -> SessionEvidence:
        """Select a fresh reviewer identity without running its review turn."""
        del request
        self.reviewer_preflight_count += 1
        self.reviewer_session_count += 1
        session_id = (
            self.first_reviewer_session_id
            if self.reuse_reviewer_session or self.reviewer_session_count == 1
            else str(uuid.uuid4())
        )
        self.reviewer_session_ids.append(session_id)
        evidence = self.fixture.artifacts.publish(
            f"reviewer-preflight:{attempt_id}:{session_id}".encode()
        )
        return SessionEvidence(
            native_session_id=session_id,
            scope=self._scope(self.policy.reviewer_profile_id),
            verified=True,
            source="fixture",
            evidence_reference=evidence,
        )

    def self_review(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        attempt_id: str,
    ) -> SelfReviewHandback:
        """Return a clear or deliberately stale candidate-bound self-review."""
        del request
        self.self_review_count += 1
        if self.missing_self_review:
            return None  # type: ignore[return-value]
        if self.malformed_self_review:
            return object()  # type: ignore[return-value]
        evidence = self.fixture.artifacts.publish(
            f"self-review:{attempt_id}:{handback.candidate_digest}".encode()
        )
        if self.incomplete_self_review:
            evidence = "incomplete-evidence-reference"
        if self.blocked_self_review:
            verdict = "blocked"
            finding_ids = ("self-review-blocked",)
            finding_details = ("Owner input is needed before the coder can continue.",)
        elif self.self_review_findings_first and self.self_review_count == 1:
            verdict = "findings"
            finding_ids = ("self-review-issue-1",)
            finding_details = (
                "Update the candidate to handle the declared edge case.",
            )
        else:
            verdict = "clear"
            finding_ids = ()
            finding_details = ()
        review = SelfReviewHandback(
            attempt_id=attempt_id,
            coder_attempt_id=handback.attempt_id,
            coder_session_id=handback.session.native_session_id,
            candidate_digest=(
                "0" * 64 if self.stale_self_review else handback.candidate_digest
            ),
            verdict=verdict,
            finding_ids=finding_ids,
            evidence_reference=evidence,
            finding_details=finding_details,
        )
        if self.mutate_after_self_review:
            path = self.fixture.workspace.identity.root.path / "candidate.py"
            path.write_text("VALUE = 9\n", encoding="utf-8")
        return review

    def repair(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        finding_ids: tuple[str, ...],
        repair_context: tuple[str, ...],
        session: SessionEvidence,
        attempt_id: str,
    ) -> CoderHandback:
        """Change the candidate while preserving the original coder session."""
        del request, handback
        if session.native_session_id != self.coder_session_id:
            raise AssertionError("Repair used another coder session")
        self.repair_count += 1
        self.repair_contexts.append(repair_context)
        self.repair_finding_ids.append(finding_ids)
        path = self.fixture.workspace.identity.root.path / "candidate.py"
        path.write_text("VALUE = 2\n", encoding="utf-8")
        self.current_candidate = seal_candidate(
            self.fixture.artifacts,
            self.fixture.workspace,
            included_paths=("candidate.py",),
            authorized_uses=("review", "test"),
        )
        return self._handback(attempt_id)

    def prepare_evaluation(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        policy: AcceptancePolicy,
    ) -> EvaluationBinding:
        """Bind a unique evaluation to the current exact candidate seal."""
        del request
        return replace(
            self.binding_template,
            evaluation_id=f"runner-evaluation-{self.check_count + 1}",
            candidate_digest=handback.candidate_digest,
            policy_digest=policy.digest,
        )

    def run_checks(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        binding: EvaluationBinding,
        attempt_id: str,
    ) -> CheckHandback:
        """Fail the first candidate and pass the repaired candidate."""
        del handback
        self.check_count += 1
        confirmed = load_confirmed_plan(self.fixture.artifacts, binding.plan_digest)
        items = confirmed.mapping.dispatchable_items
        passed = self.check_count not in self.fail_check_numbers
        step_index = next(
            index for index, item in enumerate(items) if item.id == request.step_id
        )
        required_checks = decisions_module._required_checks(
            self.fixture.artifacts,
            binding,
            confirmed,
            tuple(item.id for item in items[:step_index]),
        )
        if passed:
            receipts = tuple(
                acceptance_fixtures._publish_fixture_check_receipt(
                    self.fixture.artifacts,
                    binding,
                    required,
                    f"attempt:{binding.evaluation_id}:{index}",
                )
                for index, required in enumerate(required_checks, start=1)
            )
            self.fixture._fixture_check_receipts[binding.evaluation_id] = receipts
            evidence_references = tuple(receipt.receipt_digest for receipt in receipts)
        else:
            evidence_references = (
                self.fixture.artifacts.publish(
                    f"checks:{binding.evaluation_id}:{self.check_count}".encode()
                ),
            )
        return CheckHandback(
            attempt_id=attempt_id,
            evaluation_id=binding.evaluation_id,
            candidate_digest=binding.candidate_digest,
            passed=passed,
            evidence_references=evidence_references,
        )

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
        """Publish one clean independent review for the accepted candidate."""
        del request
        self.review_count += 1
        if self.missing_review:
            return None  # type: ignore[return-value]
        findings = (
            (
                ReviewFinding(
                    finding_id="review-issue-1",
                    severity="minor",
                    summary="A recoverable review issue",
                    details="Repair the declared edge case before acceptance.",
                ),
            )
            if self.review_count in self.review_finding_attempts
            else ()
        )
        prior_finding_ids = tuple(
            dict.fromkeys(
                finding.finding_id
                for old_review in previous_reviews
                for finding in old_review.envelope.findings
            )
        )
        disposition_by_id = {
            disposition.finding_id: disposition for disposition in prior_dispositions
        }
        latest_dispute_by_id = {item.finding_id: item for item in dispute_assessments}
        review_binding = ReviewBinding(
            run_id=binding.run_id,
            step_id=binding.step_id,
            plan_digest=binding.plan_digest,
            candidate_digest=binding.candidate_digest,
            evaluation_id=binding.evaluation_id,
            attempt_id=attempt_id,
            coder_session_id=handback.session.native_session_id,
            reviewer_session_id=reviewer_session.native_session_id,
        )
        current_finding_ids = {finding.finding_id for finding in findings}
        origins: dict[str, VerifiedReview] = {}
        for old_review in previous_reviews:
            for old_finding in old_review.envelope.findings:
                origins.setdefault(old_finding.finding_id, old_review)
        dispositions: list[FindingDisposition] = []
        for finding_id in prior_finding_ids:
            old = disposition_by_id.get(finding_id)
            latest_dispute = latest_dispute_by_id.get(finding_id)
            if old is not None and old.status in {"dismissed", "resolved"}:
                dispositions.append(old)
                continue
            origin = origins[finding_id]
            if latest_dispute is not None and latest_dispute.status == "dismissed":
                # The runner supplies the retained, independently assessed
                # dismissal as a settled disposition for the follow-up review.
                raise AssertionError("Dismissed dispute was not passed as settled")
            status = "open" if finding_id in current_finding_ids else "resolved"
            support = self.fixture.artifacts.publish(
                f"followup-disposition:{attempt_id}:{finding_id}:{status}".encode()
            )
            rationale = (
                "The finding remains open in the current review."
                if status == "open"
                else "The current candidate resolves the prior finding."
            )
            disposition_evidence = FindingDispositionEvidence(
                finding_id=finding_id,
                status=status,
                origin_review_digest=origin.digest,
                binding=review_binding,
                rationale=rationale,
                supporting_evidence_reference=support,
                received_at=acceptance_fixtures._timestamp(),
            )
            disposition_reference = publish_finding_disposition_evidence(
                self.fixture.artifacts,
                disposition_evidence,
            )
            dispositions.append(
                FindingDisposition(
                    finding_id=finding_id,
                    status=status,
                    evidence_reference=disposition_reference,
                    rationale=rationale,
                    reviewer_session_id=reviewer_session.native_session_id,
                )
            )
        return self.fixture._review(
            binding,
            verdict="FAIL" if findings else "PASS",
            findings=findings,
            attempt=attempt_id,
            reviewer_session=reviewer_session.native_session_id,
            coder_session=handback.session.native_session_id,
            prior_review_digests=tuple(review.digest for review in previous_reviews),
            prior_finding_ids=prior_finding_ids,
            prior_dispositions=tuple(dispositions),
        )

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
        """Return independently bound fixture dismissals for coder disputes."""
        del request, handback, binding
        self.dispute_review_count += 1
        origin_binding = origin_review.envelope.binding
        dispute_binding = replace(
            origin_binding,
            attempt_id=attempt_id,
            reviewer_session_id=reviewer_session.native_session_id,
        )
        results: list[FindingDispositionEvidence] = []
        for dispute in disputes:
            support = self.fixture.artifacts.publish(
                f"dispute-assessment:{attempt_id}:{dispute.finding_id}".encode()
            )
            results.append(
                FindingDispositionEvidence(
                    finding_id=dispute.finding_id,
                    status="dismissed",
                    origin_review_digest=dispute.origin_review_digest,
                    binding=dispute_binding,
                    rationale="The independent reviewer confirms this finding is not applicable.",
                    supporting_evidence_reference=support,
                    received_at=acceptance_fixtures._timestamp(),
                )
            )
        return tuple(results)

    def review_authority(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        review: VerifiedReview,
    ) -> acceptance_fixtures._FixtureRuntimeReviewAuthority:
        """Return the same fixture provenance authority used for acceptance."""
        del request, binding, review
        return self.fixture._test_runtime_authorities.setdefault(
            acceptance_fixtures._FixtureRuntimeReviewAuthority.identity,
            acceptance_fixtures._FixtureRuntimeReviewAuthority(),
        )

    def acceptance_evidence(
        self,
        request: StepRunRequest,
        binding: EvaluationBinding,
        checks: CheckHandback,
        review: VerifiedReview,
    ) -> AcceptanceEvidence:
        """Return test-only authorities for the real atomic accept operation."""
        del checks
        self.acceptance_count += 1
        if self.dispute_first_finding and self.acceptance_count == 1:
            finding = review.envelope.findings[0]
            support = self.fixture.artifacts.publish(
                f"coder-dispute:{review.digest}:{finding.finding_id}".encode()
            )
            return AcceptanceEvidence(
                action="dispute",
                actor=review.envelope.binding.coder_session_id,
                disputes=(
                    CoderFindingDispute(
                        finding_id=finding.finding_id,
                        origin_review_digest=review.digest,
                        rationale="The reported behavior is already covered by the implementation.",
                        evidence_reference=support,
                    ),
                ),
            )
        if (self.reject_first_acceptance and self.acceptance_count == 1) or (
            self.reject_findings and review.envelope.verdict == "FAIL"
        ):
            authority_reference = self.fixture.artifacts.publish(
                b"owner rejected initial acceptance"
            )
            return AcceptanceEvidence(
                action="reject",
                actor=acceptance_fixtures.OWNER,
                human_authority=self.fixture._test_human_authority,
                rejection=RejectionFeedback(
                    actor=acceptance_fixtures.OWNER,
                    rationale="The owner requested one more implementation pass.",
                    feedback="Recheck the candidate before final acceptance.",
                    authority_reference=authority_reference,
                ),
            )
        item = self.fixture.confirmed.mapping.item(binding.step_id)
        cumulative = acceptance_fixtures._FixtureCumulativeAuthority(
            self.fixture.artifacts,
            receipt_records=self.fixture._fixture_check_receipts,
        )
        self.fixture._test_cumulative_authorities[cumulative.identity] = cumulative
        runtime = self.review_authority(request, binding, review)
        return AcceptanceEvidence(
            action="accept_pass",
            actor=acceptance_fixtures.RUNNER,
            cumulative_authority=cumulative,
            runtime_authority=runtime,
            human_authority=self.fixture._test_human_authority,
            criterion_authority=self.fixture._test_criterion_authority,
            criterion_decisions=self.fixture._criteria(binding, item),
            approvals=self.fixture._approvals(binding, item),
        )

    def handover(
        self,
        request: StepRunRequest,
        handback: CoderHandback,
        decision,
        session: SessionEvidence,
        attempt_id: str,
    ) -> HandoverOutput:
        """Return a receipt for a context packet bound to the accepted result."""
        if (
            session.native_session_id != handback.session.native_session_id
            or session.scope != handback.session.scope
        ):
            raise AssertionError("Handover used another coder session")
        self.handover_count += 1
        self.handover_attempt_ids.append(attempt_id)
        payload = json.dumps(
            {
                "run_id": request.run_id,
                "source_step_id": request.step_id,
                "next_step_id": request.next_step_id,
                "plan_digest": request.plan_digest,
                "candidate_digest": handback.candidate_digest,
                "decision_digest": decision.record_digest,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        packet = HandoverPacket(
            handover_id=str(uuid.uuid4()),
            source_session_id=handback.session.native_session_id,
            source_scope=self.coder_scope,
            recipient_scope=self.handover_scope,
            candidate_digest=handback.candidate_digest,
            payload_json=payload,
        )
        evidence = self.fixture.artifacts.publish(b"handover receiver acknowledgment")
        receipt = HandoverReceipt(
            handover_id=packet.handover_id,
            handover_digest=packet.digest,
            candidate_digest=packet.candidate_digest,
            recipient_scope=self.handover_scope,
            acknowledged=True,
            source="fixture",
            evidence_reference=evidence,
        )
        if self.missing_handover:
            return HandoverOutput(packet, None)
        if self.malformed_handover_receipt:
            self.unavailable_handover_evidence_reference = uuid.uuid4().hex * 2
            receipt = replace(
                receipt,
                handover_id=str(uuid.uuid4()),
                evidence_reference=self.unavailable_handover_evidence_reference,
            )
        return HandoverOutput(packet, receipt)


class RunnerStagesTests(unittest.TestCase):
    """Exercise candidate-bound transitions and rejection of stale handbacks."""

    def setUp(self) -> None:
        self.fixture = acceptance_fixtures.StepAcceptanceTests(
            "test_zero_finding_pass_accepts_and_records_all_evidence"
        )
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.run_id = "runner-stage-run"
        self.binding_template, self.policy = self.fixture._start_evaluation_run(
            self.run_id,
            "runner-evaluation-template",
        )
        self.gate = _AttemptGate()

    def _request(self, services: _SyntheticServices) -> StepRunRequest:
        """Build one confirmed fixture step with its next-step handover scope."""
        return StepRunRequest(
            run_id=self.run_id,
            step_id=self.fixture.items[0].id,
            plan_digest=self.fixture.confirmed.artifact_digest,
            execution_revision=self.fixture.confirmed.execution_revision,
            check_contract_digest=self.fixture.contract_digest,
            workspace_identity_digest=workspace_identity_digest(self.fixture.workspace),
            implementation_prompt="Implement the bounded synthetic test change.",
            reviewer_prompt="Inspect the exact candidate and report findings.",
            coder_scope=services.coder_scope,
            next_step_id=self.fixture.items[1].id,
            handover_scope=services.handover_scope,
            max_fix_attempts=2,
            max_review_attempts=2,
        )

    def _run(
        self,
        *,
        wrong_handover_step: bool = False,
        max_fix_attempts: int | None = None,
        max_review_attempts: int | None = None,
        operation_failure: BaseException | None = None,
        **service_options: bool,
    ):
        """Run the fixture workflow under isolated test-only authorities."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            operation_failure=operation_failure,
            **service_options,
        )
        request = self._request(services)
        if wrong_handover_step:
            request = replace(request, next_step_id=self.fixture.items[0].id)
        if max_fix_attempts is not None:
            request = replace(request, max_fix_attempts=max_fix_attempts)
        if max_review_attempts is not None:
            request = replace(request, max_review_attempts=max_review_attempts)
        return self._execute(request, services), services

    @contextmanager
    def _test_authorities(self) -> Iterator[None]:
        """Register synthetic evidence authorities for this test only."""
        cumulative = acceptance_fixtures._FixtureCumulativeAuthority(
            self.fixture.artifacts,
            receipt_records=self.fixture._fixture_check_receipts,
        )
        self.fixture._test_cumulative_authorities[cumulative.identity] = cumulative
        self.fixture._test_runtime_authorities.setdefault(
            acceptance_fixtures._FixtureRuntimeReviewAuthority.identity,
            acceptance_fixtures._FixtureRuntimeReviewAuthority(),
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                self.fixture._test_cumulative_authorities,
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                self.fixture._test_runtime_authorities,
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_CRITERION_EVIDENCE_AUTHORITIES",
                self.fixture._test_criterion_authorities,
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_HUMAN_RESPONSE_AUTHORITIES",
                self.fixture._test_human_authorities,
            ),
        ):
            yield

    def _execute(
        self,
        request: StepRunRequest,
        services: _SyntheticServices,
    ):
        """Run one request using production decision APIs and test authorities."""
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        with self._test_authorities():
            result = runner.run_step(request)
        return result

    def test_substantive_plan_drift_creates_reconciliation_checkpoint(self) -> None:
        """Plan drift retains its complete preview before any role can launch."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        changed_source = self.fixture.confirmed.source.replace(
            "Keep source order.",
            "Keep strict source order.",
            1,
        )
        self.fixture.plan_path.write_text(changed_source, encoding="utf-8")

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint_digest = raised.exception.checkpoint_digest
        checkpoint = json.loads(self.fixture.artifacts.read(checkpoint_digest))
        preview_reference = checkpoint["failure_evidence_reference"]
        self.assertIn(preview_reference, checkpoint["evidence_references"])
        retained_preview = json.loads(self.fixture.artifacts.read(preview_reference))
        self.assertEqual(retained_preview["format"], "peach-plan-drift-preview-1")
        self.assertEqual(retained_preview["run_id"], request.run_id)
        self.assertEqual(retained_preview["step_id"], request.step_id)
        self.assertEqual(retained_preview["preview"]["status"], "substantive")
        self.assertTrue(retained_preview["preview"]["affected_items"])
        self.assertTrue(retained_preview["preview"]["evidence"])
        self.assertIn(
            self.fixture.items[0].id,
            [item["item_id"] for item in retained_preview["preview"]["affected_items"]],
        )
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "blocked",
        )
        self.assertTrue(self.fixture.state.get_state(self.run_id).resumable)
        held_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "run_resumed"
        )
        self.assertEqual(held_event.stage, "blocked")
        self.assertIn(checkpoint_digest, held_event.evidence)
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(services.review_count, 0)

    def _mutate_confirmed_plan_source(self) -> None:
        """Make one substantive source edit to the confirmed fixture plan."""
        changed_source = self.fixture.confirmed.source.replace(
            "Keep source order.",
            "Keep strict source order.",
            1,
        )
        if changed_source == self.fixture.confirmed.source:
            raise AssertionError("The fixture plan source was not changed")
        self.fixture.plan_path.write_text(changed_source, encoding="utf-8")

    def _read_plan_drift_checkpoint(
        self,
        request: StepRunRequest,
        error: ReconciliationRequired,
    ) -> dict[str, object]:
        """Verify and return the retained preview/checkpoint for plan drift."""
        checkpoint = json.loads(self.fixture.artifacts.read(error.checkpoint_digest))
        preview_reference = checkpoint["failure_evidence_reference"]
        self.assertIn(preview_reference, checkpoint["evidence_references"])
        preview = json.loads(self.fixture.artifacts.read(preview_reference))
        self.assertEqual(preview["format"], "peach-plan-drift-preview-1")
        self.assertEqual(preview["run_id"], request.run_id)
        self.assertEqual(preview["step_id"], request.step_id)
        self.assertEqual(preview["preview"]["status"], "substantive")
        self.assertTrue(preview["preview"]["affected_items"])
        self.assertTrue(preview["preview"]["evidence"])
        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertTrue(self.fixture.state.get_state(request.run_id).resumable)
        return checkpoint

    def _assert_presentation_only_commit_retries(self, event_type: str) -> None:
        """Require one formatting-only source race to retry the guarded commit."""
        if event_type not in {
            "evaluation_started",
            "review_recorded",
            "step_accepted_pass",
        }:
            raise ValueError(f"Unsupported commit event: {event_type}")

        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_transition = self.fixture.state._transition_impl
        mutation_count = 0

        def add_presentation_newline_before_commit(*args, **kwargs):
            """Change only source formatting before the selected state commit."""
            nonlocal mutation_count
            if kwargs.get("event_type") == event_type and mutation_count == 0:
                self.fixture.plan_path.write_bytes(
                    b"\n" + self.fixture.plan_path.read_bytes()
                )
                mutation_count += 1
            return original_transition(*args, **kwargs)

        with (
            patch.object(
                self.fixture.state,
                "_transition_impl",
                side_effect=add_presentation_newline_before_commit,
            ),
            self._test_authorities(),
        ):
            result = runner.run_step(request)

        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(mutation_count, 1)
        self.assertEqual(
            sum(event.event_type == event_type for event in events),
            1,
        )
        self.assertNotIn("run_resumed", [event.event_type for event in events])
        self.assertEqual(
            self.fixture.state.get_state(request.run_id).stage,
            "step_accepted",
        )
        self.assertTrue(result.handover_digest)

    def test_presentation_only_evaluation_commit_race_retries(self) -> None:
        """A safe presentation edit does not block evaluation publication."""
        self._assert_presentation_only_commit_retries("evaluation_started")

    def test_presentation_only_review_commit_race_retries(self) -> None:
        """A safe presentation edit does not block a verified review record."""
        self._assert_presentation_only_commit_retries("review_recorded")

    def test_presentation_only_acceptance_commit_race_retries(self) -> None:
        """A safe presentation edit does not block a verified acceptance."""
        self._assert_presentation_only_commit_retries("step_accepted_pass")

    def test_unrelated_stale_evaluation_is_not_retried_after_formatting_drift(
        self,
    ) -> None:
        """A formatting edit cannot turn an unrelated stale decision into retry."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        calls = 0

        def raise_unrelated_stale(*args, **kwargs):
            """Mutate presentation but report a stale cause unrelated to source."""
            nonlocal calls
            calls += 1
            self.fixture.plan_path.write_bytes(
                b"\n" + self.fixture.plan_path.read_bytes()
            )
            raise decisions_module.StaleDecisionError("unrelated stale decision")

        with (
            self._test_authorities(),
            patch.object(
                runner_module,
                "record_evaluation",
                side_effect=raise_unrelated_stale,
            ),
            self.assertRaises(ReconciliationRequired),
        ):
            runner.run_step(request)

        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(calls, 1)
        self.assertFalse(
            any(event.event_type == "evaluation_started" for event in events)
        )

    def test_repeated_presentation_only_evaluation_race_stays_blocked(self) -> None:
        """Repeated source instability gets one retry and cannot commit."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_transition = self.fixture.state._transition_impl
        mutation_count = 0

        def mutate_each_evaluation_commit(*args, **kwargs):
            """Force a new formatting edit at both bounded commit attempts."""
            nonlocal mutation_count
            if kwargs.get("event_type") == "evaluation_started":
                mutation_count += 1
                self.fixture.plan_path.write_bytes(
                    b"\n" + self.fixture.plan_path.read_bytes()
                )
            return original_transition(*args, **kwargs)

        with (
            self._test_authorities(),
            patch.object(
                self.fixture.state,
                "_transition_impl",
                side_effect=mutate_each_evaluation_commit,
            ),
            self.assertRaises(ReconciliationRequired),
        ):
            runner.run_step(request)

        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(mutation_count, 2)
        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertFalse(
            any(event.event_type == "evaluation_started" for event in events)
        )

    def test_plan_drift_before_evaluation_recording_retains_check_evidence(
        self,
    ) -> None:
        """A late check-to-evaluation drift retains its source-linked preview."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_record_evaluation = runner_module.record_evaluation

        def drift_before_evaluation_recording(*args, **kwargs):
            """Change the confirmed source immediately before evaluation commit."""
            self._mutate_confirmed_plan_source()
            return original_record_evaluation(*args, **kwargs)

        with (
            self._test_authorities(),
            patch.object(
                runner_module,
                "record_evaluation",
                side_effect=drift_before_evaluation_recording,
            ),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(request.run_id)
        checks_event = next(
            event for event in events if event.event_type == "checks_passed"
        )
        checkpoint_references = set(checkpoint["evidence_references"])
        self.assertTrue(set(checks_event.evidence).issubset(checkpoint_references))
        self.assertEqual(services.check_count, 1)
        self.assertEqual(services.review_count, 0)
        self.assertEqual(events[-1].event_type, "run_resumed")
        self.assertFalse(
            any(event.event_type == "evaluation_started" for event in events)
        )

    def test_reviewer_turn_plan_drift_retains_candidate_check_and_review_evidence(
        self,
    ) -> None:
        """A post-review drift checkpoint links all current review inputs."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_review = services.review
        returned_reviews: list[VerifiedReview] = []

        def mutate_after_review(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            binding: EvaluationBinding,
            reviewer_session: SessionEvidence,
            previous_reviews: tuple[VerifiedReview, ...],
            prior_dispositions: tuple[FindingDisposition, ...],
            dispute_assessments: tuple[FindingDispositionEvidence, ...],
            attempt_id: str,
        ) -> VerifiedReview:
            review = original_review(
                run_request,
                handback,
                binding,
                reviewer_session,
                previous_reviews,
                prior_dispositions,
                dispute_assessments,
                attempt_id,
            )
            returned_reviews.append(review)
            self._mutate_confirmed_plan_source()
            return review

        services.review = MethodType(mutate_after_review, services)
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        references = set(checkpoint["evidence_references"])
        run_events = self.fixture.state.audit_events(self.run_id)
        handback_event = next(
            event
            for event in reversed(run_events)
            if event.event_type == "coder_handback"
        )
        checks_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "checks_passed"
        )
        self.assertIn(handback_event.evidence[0], references)
        self.assertIn(handback_event.evidence[1], references)
        self.assertTrue(set(checks_event.evidence).issubset(references))
        self.assertIn(returned_reviews[0].digest, references)
        failed_event = next(
            event for event in run_events if event.event_type == "checks_failed"
        )
        repair_context_reference = failed_event.evidence[-1]
        repair_context = json.loads(
            self.fixture.artifacts.read(repair_context_reference)
        )
        self.assertEqual(
            checkpoint["repair_context_reference"], repair_context_reference
        )
        self.assertIn(repair_context_reference, references)
        self.assertTrue(set(repair_context["evidence_references"]).issubset(references))
        self.assertEqual(services.review_count, 1)
        self.assertNotIn(
            "review_recorded",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_handover_turn_plan_drift_retains_decision_and_packet_evidence(
        self,
    ) -> None:
        """A handover drift checkpoint retains acceptance and packet records."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_handover = services.handover
        outputs: list[HandoverOutput] = []

        def mutate_after_handover(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            decision: object,
            session: SessionEvidence,
            attempt_id: str,
        ) -> HandoverOutput:
            output = original_handover(
                run_request,
                handback,
                decision,
                session,
                attempt_id,
            )
            outputs.append(output)
            self._mutate_confirmed_plan_source()
            return output

        services.handover = MethodType(mutate_after_handover, services)
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        references = set(checkpoint["evidence_references"])
        accepted_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "step_accepted_pass"
        )
        self.assertTrue(set(accepted_event.evidence).issubset(references))
        self.assertIn(outputs[0].receipt.evidence_reference, references)
        records = {}
        for reference in references:
            try:
                document = json.loads(self.fixture.artifacts.read(reference))
            except (OSError, TypeError, ValueError):
                continue
            if isinstance(document, dict) and document.get("format") in {
                "peach-handover-packet-1",
                "peach-handover-receipt-1",
            }:
                records[document["format"]] = reference
        self.assertIn("peach-handover-packet-1", records)
        self.assertIn("peach-handover-receipt-1", records)
        self.assertNotIn(
            "handover_confirmed",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_handover_plan_drift_filters_unavailable_receipt_evidence(self) -> None:
        """Unavailable receipt evidence must not replace handover drift lineage."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            malformed_handover_receipt=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_handover = services.handover

        def mutate_after_handover(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            decision: object,
            session: SessionEvidence,
            attempt_id: str,
        ) -> HandoverOutput:
            output = original_handover(
                run_request,
                handback,
                decision,
                session,
                attempt_id,
            )
            self._mutate_confirmed_plan_source()
            return output

        services.handover = MethodType(mutate_after_handover, services)
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(self.run_id)
        event_types = tuple(event.event_type for event in events)
        accepted_event = next(
            event for event in events if event.event_type == "step_accepted_pass"
        )
        references = set(checkpoint["evidence_references"])
        self.assertTrue(set(accepted_event.evidence).issubset(references))
        self.assertIsNotNone(services.unavailable_handover_evidence_reference)
        self.assertNotIn(services.unavailable_handover_evidence_reference, references)
        self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
        self.assertEqual(checkpoint["failure_type"], "PlanReconciliationRequired")
        self.assertNotIn("handover_confirmed", event_types)
        self.assertEqual(len(services.handover_attempt_ids), 1)

        handover_attempt_id = services.handover_attempt_ids[0]
        coder_attempt_ids = [
            event.attempt_id
            for event in events
            if event.event_type == "coder_attempt_started"
        ]
        self.assertTrue(coder_attempt_ids)
        self.assertEqual(checkpoint["attempt_id"], handover_attempt_id)
        self.assertEqual(checkpoint["coder_attempt_id"], coder_attempt_ids[-1])
        self.assertNotEqual(checkpoint["attempt_id"], checkpoint["coder_attempt_id"])

        handover_preflights = []
        handover_formats = set()
        for reference in references:
            content = self.fixture.artifacts.read(reference)
            try:
                document = json.loads(content)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(document, dict):
                continue
            if document.get("format") == "peach-runner-session-preflight-1":
                handover_preflights.append(document)
            if document.get("format") in {
                "peach-handover-packet-1",
                "peach-handover-receipt-1",
            }:
                handover_formats.add(document["format"])

        phase_preflights = [
            preflight
            for preflight in handover_preflights
            if preflight.get("phase") == "handover"
        ]
        self.assertEqual(len(phase_preflights), 1)
        self.assertEqual(phase_preflights[0]["attempt_id"], handover_attempt_id)
        self.assertEqual(
            handover_formats,
            {"peach-handover-packet-1", "peach-handover-receipt-1"},
        )

    def test_plan_drift_filters_unavailable_coder_handback_evidence(self) -> None:
        """Unavailable coder output cannot replace the plan-drift checkpoint."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_implement = services.implement
        original_pause_for_plan_drift = runner._pause_for_plan_drift
        returned_handbacks: list[CoderHandback] = []
        implementation_attempt_ids: list[str] = []
        unavailable_evidence = "a" * 64
        unavailable_candidate = "b" * 64
        unavailable_session_evidence = "c" * 64
        unavailable_additional_evidence = "d" * 64

        def mutate_after_implementation(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            attempt_id: str,
            session: SessionEvidence,
        ) -> CoderHandback:
            handback = original_implement(run_request, attempt_id, session)
            changed_handback = replace(
                handback,
                evidence_reference=unavailable_evidence,
                candidate_digest=unavailable_candidate,
                session=replace(
                    handback.session,
                    evidence_reference=unavailable_session_evidence,
                ),
            )
            self._mutate_confirmed_plan_source()
            returned_handbacks.append(changed_handback)
            implementation_attempt_ids.append(attempt_id)
            return changed_handback

        services.implement = MethodType(mutate_after_implementation, services)

        def add_unavailable_additional_evidence(
            run_request: StepRunRequest,
            error: object,
            **kwargs: object,
        ) -> ReconciliationRequired:
            """Exercise the final checkpoint boundary with another bad ref."""
            references = kwargs["evidence_references"]
            self.assertIsInstance(references, tuple)
            kwargs["evidence_references"] = (
                *references,
                unavailable_additional_evidence,
            )
            return original_pause_for_plan_drift(
                run_request,
                error,
                **kwargs,
            )

        with (
            self._test_authorities(),
            patch.object(
                runner,
                "_pause_for_plan_drift",
                side_effect=add_unavailable_additional_evidence,
            ),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        handback = returned_handbacks[0]
        references = set(checkpoint["evidence_references"])
        self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
        self.assertEqual(checkpoint["failure_type"], "PlanReconciliationRequired")
        self.assertEqual(checkpoint["attempt_id"], implementation_attempt_ids[0])
        self.assertEqual(checkpoint["coder_attempt_id"], handback.attempt_id)
        self.assertEqual(
            checkpoint["coder_session_id"], handback.session.native_session_id
        )
        self.assertIsNone(checkpoint["candidate_digest"])
        self.assertNotIn(unavailable_evidence, references)
        self.assertNotIn(unavailable_candidate, references)
        self.assertNotIn(unavailable_session_evidence, references)
        self.assertNotIn(unavailable_additional_evidence, references)
        self.assertIn(checkpoint["failure_evidence_reference"], references)
        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertTrue(self.fixture.state.get_state(request.run_id).resumable)
        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.self_review_count, 0)

        implementation_preflights = []
        for reference in references:
            try:
                document = json.loads(self.fixture.artifacts.read(reference))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(document, dict):
                continue
            if (
                document.get("format") == "peach-runner-session-preflight-1"
                and document.get("phase") == "implementation"
            ):
                implementation_preflights.append(document)
        self.assertEqual(len(implementation_preflights), 1)
        self.assertEqual(
            implementation_preflights[0]["attempt_id"], implementation_attempt_ids[0]
        )

    def _pause_with_candidate_digest(self, candidate_digest: str) -> dict[str, object]:
        """Pause a ready run with a supplied candidate claim for validation."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        handback = replace(
            services._handback("checkpoint-coder-attempt"),
            candidate_digest=candidate_digest,
        )
        error = runner._pause(
            request,
            reason="Hold candidate identity for a focused regression.",
            handback=handback,
            finding_ids=(),
            evidence_references=(handback.evidence_reference, candidate_digest),
            attempt_id="checkpoint-operation-attempt",
            candidate_digest=candidate_digest,
        )
        checkpoint = json.loads(self.fixture.artifacts.read(error.checkpoint_digest))
        self.assertEqual(checkpoint["attempt_id"], "checkpoint-operation-attempt")
        self.assertEqual(checkpoint["coder_attempt_id"], "checkpoint-coder-attempt")
        self.assertEqual(
            checkpoint["coder_session_id"], handback.session.native_session_id
        )
        self.assertIn(handback.evidence_reference, checkpoint["evidence_references"])
        return checkpoint

    def test_pause_does_not_promote_available_non_candidate_artifact(self) -> None:
        """Artifact availability alone cannot establish checkpoint candidate ID."""
        ordinary_digest = self.fixture.artifacts.publish(b"ordinary available bytes")

        checkpoint = self._pause_with_candidate_digest(ordinary_digest)

        self.assertIsNone(checkpoint["candidate_digest"])
        self.assertNotIn(ordinary_digest, checkpoint["evidence_references"])

    def test_pause_does_not_promote_cross_workspace_candidate(self) -> None:
        """A sealed candidate from another managed workspace is not retained."""
        primary = WorktreeIdentity.inspect(self.fixture.root / "primary")
        other_workspace = create_worktree(
            primary,
            self.fixture.root / "other-candidate-worktree",
            self.fixture.workspace.base_commit,
        )
        other_candidate = seal_candidate(
            self.fixture.artifacts,
            other_workspace,
            included_paths=("candidate.py",),
            authorized_uses=("review", "test"),
        )

        checkpoint = self._pause_with_candidate_digest(other_candidate.digest)

        self.assertIsNone(checkpoint["candidate_digest"])
        self.assertNotIn(other_candidate.digest, checkpoint["evidence_references"])

    def test_pause_retains_same_workspace_candidate_after_source_drift(self) -> None:
        """A held checkpoint keeps its last sealed candidate across source drift."""
        stale_candidate_digest = self.fixture.candidate.digest
        candidate_path = self.fixture.workspace.identity.root.path / "candidate.py"
        candidate_path.write_text("VALUE = 99\n", encoding="utf-8")

        checkpoint = self._pause_with_candidate_digest(stale_candidate_digest)

        self.assertEqual(checkpoint["candidate_digest"], stale_candidate_digest)
        self.assertIn(stale_candidate_digest, checkpoint["evidence_references"])

    def test_review_commit_plan_drift_uses_source_linked_checkpoint(self) -> None:
        """A plan race rejected by review commit retains its candidate evidence."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_record_review = runner_module.record_review

        def mutate_before_record_review(*args, **kwargs):
            self._mutate_confirmed_plan_source()
            return original_record_review(*args, **kwargs)

        with (
            patch.object(runner_module, "record_review", mutate_before_record_review),
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        references = set(checkpoint["evidence_references"])
        handback_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "coder_handback"
        )
        checks_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "checks_passed"
        )
        self.assertIn(handback_event.evidence[0], references)
        self.assertIn(handback_event.evidence[1], references)
        self.assertTrue(set(checks_event.evidence).issubset(references))
        self.assertNotIn(
            "review_recorded",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_decision_commit_plan_drift_uses_source_linked_checkpoint(self) -> None:
        """A plan race rejected by acceptance commit retains prior decisions."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_decide_step = runner_module.decide_step

        def mutate_before_decision(*args, **kwargs):
            self._mutate_confirmed_plan_source()
            return original_decide_step(*args, **kwargs)

        with (
            patch.object(runner_module, "decide_step", mutate_before_decision),
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        references = set(checkpoint["evidence_references"])
        handback_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "coder_handback"
        )
        checks_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "checks_passed"
        )
        review_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "review_recorded"
        )
        self.assertIn(handback_event.evidence[0], references)
        self.assertIn(handback_event.evidence[1], references)
        self.assertTrue(set(checks_event.evidence).issubset(references))
        self.assertTrue(set(review_event.evidence).issubset(references))
        self.assertNotIn(
            "step_accepted_pass",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_fresh_run_plan_drift_creates_reconciliation_checkpoint(self) -> None:
        """The first plan-drift call creates state before saving its checkpoint."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = replace(
            self._request(services),
            run_id="runner-stage-fresh-plan-drift",
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        self.assertIsNone(self.fixture.state.get_state(request.run_id))
        self._mutate_confirmed_plan_source()

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        event_types = tuple(
            event.event_type
            for event in self.fixture.state.audit_events(request.run_id)
        )
        self.assertEqual(event_types, ("run_started", "run_resumed"))
        self.assertIn(
            checkpoint["failure_evidence_reference"],
            self.fixture.state.audit_events(request.run_id)[-1].evidence,
        )
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(services.review_count, 0)

    def test_plan_drift_during_implementation_preflight_blocks_dispatch(self) -> None:
        """A changed plan after coder preflight prevents implementation."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original = services.prepare_implementation_session

        def mutate_after_preflight(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            attempt_id: str,
        ) -> SessionEvidence:
            selected = original(run_request, attempt_id)
            self._mutate_confirmed_plan_source()
            return selected

        services.prepare_implementation_session = MethodType(
            mutate_after_preflight,
            services,
        )
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(services.implementation_count, 0)
        self.assertFalse(any(event.event_type == "coder_handback" for event in events))
        self.assertEqual(checkpoint["coder_session_id"], services.coder_session_id)
        self.assertEqual(services.self_review_count, 0)

    def test_plan_drift_during_implementation_turn_blocks_self_review(self) -> None:
        """Plan mutation during implementation is checkpointed before self-review."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original = services.implement

        def mutate_after_implementation(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            attempt_id: str,
            session: SessionEvidence,
        ) -> CoderHandback:
            handback = original(run_request, attempt_id, session)
            self._mutate_confirmed_plan_source()
            return handback

        services.implement = MethodType(mutate_after_implementation, services)
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(checkpoint["coder_session_id"], services.coder_session_id)
        self.assertIn(
            services.current_candidate.digest, checkpoint["evidence_references"]
        )

    def test_plan_drift_during_fix_preflight_blocks_repair(self) -> None:
        """Plan drift during exact coder continuation prevents a repair turn."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original = services.prepare_coder_continuation

        def mutate_fix_preflight(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            phase: str,
            attempt_id: str,
        ) -> SessionEvidence:
            selected = original(run_request, handback, phase, attempt_id)
            if phase == "fix":
                self._mutate_confirmed_plan_source()
            return selected

        services.prepare_coder_continuation = MethodType(
            mutate_fix_preflight,
            services,
        )
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        self.assertEqual(services.check_count, 1)
        self.assertEqual(services.repair_count, 0)
        self.assertEqual(services.self_review_count, 1)
        self.assertTrue(checkpoint["repair_context_reference"])

    def _run_with_reviewer_preflight_plan_drift(
        self,
        phase: str,
    ) -> tuple[_SyntheticServices, dict[str, object], tuple[str, ...]]:
        """Change the confirmed plan during one reviewer-family preflight."""
        if phase not in {"normal", "dispute", "followup"}:
            raise ValueError(f"Unsupported reviewer phase: {phase}")
        dispute_path = phase != "normal"
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            review_finding_first=dispute_path,
            dispute_first_finding=dispute_path,
        )
        request = self._request(services)
        if dispute_path:
            request = replace(request, max_review_attempts=3)
        target_preflight_count = {"normal": 1, "dispute": 2, "followup": 3}[phase]
        original = services.prepare_reviewer_session

        def mutate_at_preflight(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            attempt_id: str,
            excluded_session_ids: frozenset[str],
        ) -> SessionEvidence:
            selected = original(run_request, attempt_id, excluded_session_ids)
            if instance.reviewer_preflight_count == target_preflight_count:
                self._mutate_confirmed_plan_source()
            return selected

        services.prepare_reviewer_session = MethodType(mutate_at_preflight, services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)
        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        event_types = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(
            checkpoint["reviewer_session_id"], services.reviewer_session_ids[-1]
        )
        return services, checkpoint, event_types

    def test_plan_drift_during_normal_reviewer_preflight_blocks_review(self) -> None:
        """A stale plan blocks the normal reviewer after preflight."""
        services, _checkpoint, events = self._run_with_reviewer_preflight_plan_drift(
            "normal"
        )
        self.assertEqual(services.review_count, 0)
        self.assertNotIn("review_recorded", events)

    def test_plan_drift_during_dispute_reviewer_preflight_blocks_review(self) -> None:
        """A stale plan blocks dispute assessment after reviewer preflight."""
        services, _checkpoint, events = self._run_with_reviewer_preflight_plan_drift(
            "dispute"
        )
        self.assertEqual(services.review_count, 1)
        self.assertEqual(services.dispute_review_count, 0)
        self.assertNotIn("dispute_review_recorded", events)

    def test_plan_drift_during_followup_reviewer_preflight_blocks_review(self) -> None:
        """A stale plan blocks the clean follow-up review after preflight."""
        services, _checkpoint, events = self._run_with_reviewer_preflight_plan_drift(
            "followup"
        )
        self.assertEqual(services.review_count, 1)
        self.assertEqual(services.dispute_review_count, 1)
        self.assertEqual(events.count("review_recorded"), 1)

    def test_plan_drift_during_reviewer_turn_blocks_acceptance(self) -> None:
        """Plan mutation during review is checkpointed before review acceptance."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original = services.review

        def mutate_after_review(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            binding: EvaluationBinding,
            reviewer_session: SessionEvidence,
            previous_reviews: tuple[VerifiedReview, ...],
            prior_dispositions: tuple[FindingDisposition, ...],
            dispute_assessments: tuple[FindingDispositionEvidence, ...],
            attempt_id: str,
        ) -> VerifiedReview:
            review = original(
                run_request,
                handback,
                binding,
                reviewer_session,
                previous_reviews,
                prior_dispositions,
                dispute_assessments,
                attempt_id,
            )
            self._mutate_confirmed_plan_source()
            return review

        services.review = MethodType(mutate_after_review, services)
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(services.review_count, 1)
        self.assertFalse(any(event.event_type == "review_recorded" for event in events))
        self.assertFalse(
            any(event.event_type == "step_accepted_pass" for event in events)
        )
        self.assertEqual(
            checkpoint["reviewer_session_id"], services.first_reviewer_session_id
        )

    def test_plan_drift_during_handover_preflight_blocks_handover(self) -> None:
        """Plan drift after coder continuation preflight prevents handover."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original = services.prepare_coder_continuation

        def mutate_handover_preflight(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            phase: str,
            attempt_id: str,
        ) -> SessionEvidence:
            selected = original(run_request, handback, phase, attempt_id)
            if phase == "handover":
                self._mutate_confirmed_plan_source()
            return selected

        services.prepare_coder_continuation = MethodType(
            mutate_handover_preflight,
            services,
        )
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(services.handover_count, 0)
        self.assertIn("step_accepted_pass", [event.event_type for event in events])
        self.assertNotIn("handover_confirmed", [event.event_type for event in events])
        self.assertEqual(checkpoint["coder_session_id"], services.coder_session_id)

    def test_plan_drift_during_handover_turn_blocks_handover_publication(self) -> None:
        """Plan mutation during handover prevents publishing its confirmation."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original = services.handover

        def mutate_after_handover(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            decision: StepDecisionResult,
            session: SessionEvidence,
            attempt_id: str,
        ) -> HandoverOutput:
            output = original(run_request, handback, decision, session, attempt_id)
            self._mutate_confirmed_plan_source()
            return output

        services.handover = MethodType(mutate_after_handover, services)
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(services.handover_count, 1)
        self.assertIn("step_accepted_pass", [event.event_type for event in events])
        self.assertNotIn("handover_confirmed", [event.event_type for event in events])
        self.assertIsNotNone(checkpoint["candidate_digest"])

    def test_plan_drift_before_handover_confirmation_retains_receipts(self) -> None:
        """A late plan change blocks confirmation and retains prepared receipts."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_publish = self.fixture.artifacts.publish
        handover_references: list[str] = []

        def mutate_after_handover_packet(payload: bytes) -> str:
            reference = original_publish(payload)
            packet_artifact = b'"format":"peach-handover-packet-1"' in payload
            receipt_artifact = b'"format":"peach-handover-receipt-1"' in payload
            if packet_artifact or receipt_artifact:
                handover_references.append(reference)
            if packet_artifact:
                self._mutate_confirmed_plan_source()
            return reference

        with (
            patch.object(
                self.fixture.artifacts,
                "publish",
                new=mutate_after_handover_packet,
            ),
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(request.run_id)
        self.assertEqual(services.handover_count, 1)
        self.assertFalse(
            any(event.event_type == "handover_confirmed" for event in events)
        )
        for reference in handover_references:
            self.assertIn(reference, checkpoint["evidence_references"])

    def test_plan_drift_at_handover_commit_retains_receipts(self) -> None:
        """A source edit before the handover commit prevents confirmation."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_handover = services.handover
        outputs: list[HandoverOutput] = []

        def retain_handover_output(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            decision: StepDecisionResult,
            session: SessionEvidence,
            attempt_id: str,
        ) -> HandoverOutput:
            output = original_handover(
                run_request,
                handback,
                decision,
                session,
                attempt_id,
            )
            outputs.append(output)
            return output

        services.handover = MethodType(retain_handover_output, services)
        original_transition = Runner._transition
        mutation_count = 0

        def mutate_before_handover_commit(
            instance: Runner,
            run_request: StepRunRequest,
            **kwargs: object,
        ) -> AuditEvent:
            nonlocal mutation_count
            if kwargs.get("event_type") == "handover_confirmed":
                mutation_count += 1
                self._mutate_confirmed_plan_source()
            return original_transition(instance, run_request, **kwargs)

        with (
            patch.object(Runner, "_transition", mutate_before_handover_commit),
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        events = self.fixture.state.audit_events(self.run_id)
        references = set(checkpoint["evidence_references"])
        accepted_event = next(
            event for event in events if event.event_type == "step_accepted_pass"
        )
        self.assertEqual(mutation_count, 1)
        self.assertTrue(set(accepted_event.evidence).issubset(references))
        self.assertIn(outputs[0].receipt.evidence_reference, references)
        self.assertNotIn(
            "handover_confirmed",
            tuple(event.event_type for event in events),
        )
        handover_formats = set()
        for reference in references:
            try:
                document = json.loads(self.fixture.artifacts.read(reference))
            except (OSError, TypeError, ValueError):
                continue
            if isinstance(document, dict):
                handover_formats.add(document.get("format"))
        self.assertTrue(
            {
                "peach-handover-packet-1",
                "peach-handover-receipt-1",
            }.issubset(handover_formats)
        )

    def test_presentation_only_drift_at_handover_commit_retries(self) -> None:
        """A formatting-only source update is carried before handover commit."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_transition = Runner._transition
        mutation_count = 0

        def add_presentation_newline_before_commit(
            instance: Runner,
            run_request: StepRunRequest,
            **kwargs: object,
        ) -> AuditEvent:
            nonlocal mutation_count
            if kwargs.get("event_type") == "handover_confirmed" and mutation_count == 0:
                self.fixture.plan_path.write_bytes(
                    b"\n" + self.fixture.plan_path.read_bytes()
                )
                mutation_count += 1
            return original_transition(instance, run_request, **kwargs)

        with (
            patch.object(Runner, "_transition", add_presentation_newline_before_commit),
            self._test_authorities(),
        ):
            result = runner.run_step(request)

        events = self.fixture.state.audit_events(self.run_id)
        self.assertEqual(mutation_count, 1)
        self.assertEqual(
            sum(event.event_type == "handover_confirmed" for event in events),
            1,
        )
        self.assertNotIn("run_resumed", [event.event_type for event in events])
        self.assertTrue(result.handover_digest)

    def test_candidate_drift_at_handover_commit_blocks_confirmation(self) -> None:
        """A candidate mutation at the audit boundary cannot confirm handover."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_transition = Runner._transition
        mutation_count = 0

        def mutate_candidate_before_handover_commit(
            instance: Runner,
            run_request: StepRunRequest,
            **kwargs: object,
        ) -> AuditEvent:
            nonlocal mutation_count
            if kwargs.get("event_type") == "handover_confirmed":
                mutation_count += 1
                candidate_path = (
                    self.fixture.workspace.identity.root.path / "candidate.py"
                )
                candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
            return original_transition(instance, run_request, **kwargs)

        with (
            patch.object(
                Runner,
                "_transition",
                mutate_candidate_before_handover_commit,
            ),
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = self.fixture.state.audit_events(request.run_id)
        references = set(checkpoint["evidence_references"])
        accepted_event = next(
            event for event in events if event.event_type == "step_accepted_pass"
        )
        self.assertEqual(mutation_count, 1)
        self.assertTrue(set(accepted_event.evidence).issubset(references))
        self.assertEqual(
            checkpoint["candidate_digest"], services.current_candidate.digest
        )
        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertNotIn(
            "handover_confirmed",
            tuple(event.event_type for event in events),
        )
        self.assertEqual(
            (self.fixture.workspace.identity.root.path / "candidate.py").read_text(
                encoding="utf-8"
            ),
            "VALUE = 999\n",
        )
        handover_formats = set()
        for reference in references:
            try:
                document = json.loads(self.fixture.artifacts.read(reference))
            except (OSError, TypeError, ValueError):
                continue
            if isinstance(document, dict):
                handover_formats.add(document.get("format"))
        self.assertTrue(
            {
                "peach-handover-packet-1",
                "peach-handover-receipt-1",
            }.issubset(handover_formats)
        )

    def _run_with_reviewer_preflight_candidate_drift(
        self,
        phase: str,
    ) -> tuple[_SyntheticServices, dict[str, object], tuple[str, ...]]:
        """Mutate the workspace at one reviewer preflight and return its hold."""
        if phase not in {"normal", "dispute", "followup"}:
            raise ValueError(f"Unsupported reviewer phase: {phase}")
        dispute_path = phase != "normal"
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            review_finding_first=dispute_path,
            dispute_first_finding=dispute_path,
        )
        request = self._request(services)
        if dispute_path:
            request = replace(request, max_review_attempts=3)
        target_preflight_count = {
            "normal": 1,
            "dispute": 2,
            "followup": 3,
        }[phase]
        original_preflight = services.prepare_reviewer_session

        def mutate_at_selected_preflight(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            attempt_id: str,
            excluded_session_ids: frozenset[str],
        ) -> SessionEvidence:
            selected = original_preflight(
                run_request,
                attempt_id,
                excluded_session_ids,
            )
            if instance.reviewer_preflight_count == target_preflight_count:
                candidate_path = (
                    instance.fixture.workspace.identity.root.path / "candidate.py"
                )
                candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
            return selected

        services.prepare_reviewer_session = MethodType(
            mutate_at_selected_preflight,
            services,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        event_types = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(
            services.reviewer_preflight_count,
            target_preflight_count,
        )
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")
        self.assertEqual(
            checkpoint["candidate_digest"], services.current_candidate.digest
        )
        return services, checkpoint, event_types

    def test_bounded_fix_retests_reviews_accepts_and_hands_over(self) -> None:
        """Every candidate repair gets self-review before tests and review."""
        result, services = self._run()

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(result.decision.event.event_type, "step_accepted_pass")
        self.assertEqual(result.review_count, 1)
        self.assertEqual(result.repair_count, 1)
        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.repair_count, 1)
        self.assertEqual(services.self_review_count, 2)
        self.assertEqual(services.check_count, 2)
        self.assertEqual(services.review_count, 1)
        self.assertIsNotNone(result.handover_digest)
        self.assertIsNotNone(result.receipt_digest)
        self.assertEqual(self.gate.maximum_active, 1)
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "step_accepted",
        )
        handback_events = [
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "coder_handback"
        ]
        self.assertEqual(len(handback_events), 2)
        for event, expected_phase in zip(
            handback_events,
            ("implementation", "fix"),
            strict=True,
        ):
            binding_record = json.loads(self.fixture.artifacts.read(event.evidence[2]))
            preflight_reference = binding_record["session_preflight_reference"]
            preflight_record = json.loads(
                self.fixture.artifacts.read(preflight_reference)
            )
            self.assertEqual(preflight_record["phase"], expected_phase)
            self.assertEqual(preflight_record["attempt_id"], event.attempt_id)
        handover_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "handover_confirmed"
        )
        handover_preflight = json.loads(
            self.fixture.artifacts.read(handover_event.evidence[3])
        )
        self.assertEqual(handover_preflight["phase"], "handover")
        self.assertEqual(handover_preflight["attempt_id"], handover_event.attempt_id)
        self.assertEqual(
            [
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ],
            [
                "run_started",
                "coder_attempt_started",
                "coder_handback",
                "self_review_clear",
                "checks_failed",
                "coder_attempt_started",
                "coder_handback",
                "self_review_clear",
                "checks_passed",
                "evaluation_started",
                "review_recorded",
                "step_accepted_pass",
                "handover_confirmed",
            ],
        )

    def test_handover_history_rejects_forged_lifecycle_fields(self) -> None:
        """Replay binds handover ownership, stage, and source-step command."""
        first_result, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        final_policy = self.fixture._policy(final_item)
        final_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-forged-handover-final",
                policy_digest=final_policy.digest,
            ),
            final_policy,
            fail_first_check=False,
        )
        final_services.check_count = 1
        final_services.coder_scope = first_services.handover_scope
        final_request = replace(
            self._request(final_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        with self._test_authorities():
            self._execute(final_request, final_services)

        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            final_policy,
            final_services,
            self.gate,
        )
        confirmed = load_confirmed_plan(
            self.fixture.artifacts, final_request.plan_digest
        )
        events = self.fixture.state.audit_events(self.run_id)
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        handover_event = events[handover_index]
        forged_events = (
            replace(handover_event, actor="forged-runner"),
            replace(handover_event, stage="ready"),
            replace(
                handover_event,
                command_id=(
                    f"runner:{self.run_id}:{final_item.id}:handover_confirmed:"
                    f"{handover_event.attempt_id}"
                ),
            ),
        )

        for forged_event in forged_events:
            with self.subTest(
                actor=forged_event.actor,
                stage=forged_event.stage,
                command_id=forged_event.command_id,
            ):
                tampered = list(events)
                tampered[handover_index] = forged_event
                with self.assertRaises(RunnerBlockedError):
                    runner._verify_handover_history(
                        final_request, confirmed, tuple(tampered)
                    )

        self.assertEqual(first_result.decision.action, "accept_pass")

    def test_handover_history_rejects_attempt_reuse_across_roles(self) -> None:
        """Live replay keeps handover IDs unique across the full attempt graph."""
        _result, services = self._run(
            self_review_findings_first=True,
            review_finding_first=True,
            dispute_first_finding=True,
            fail_first_check=True,
            max_review_attempts=3,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        confirmed = load_confirmed_plan(self.fixture.artifacts, request.plan_digest)
        events = tuple(self.fixture.state.audit_events(self.run_id))
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        handover_event = events[handover_index]

        def rebind_handover_attempt(attempt_id: str) -> AuditEvent:
            """Update handover records to consistently claim another attempt."""
            preflight = json.loads(
                self.fixture.artifacts.read(handover_event.evidence[3])
            )
            preflight["attempt_id"] = attempt_id
            preflight_reference = self.fixture.artifacts.publish(
                runner_module._canonical_json(preflight)
            )
            evidence = list(handover_event.evidence)
            evidence[3] = preflight_reference
            if len(evidence) == 5:
                attempt_record = json.loads(self.fixture.artifacts.read(evidence[4]))
                attempt_record["attempt_id"] = attempt_id
                attempt_record["preflight_reference"] = preflight_reference
                evidence[4] = self.fixture.artifacts.publish(
                    runner_module._canonical_json(attempt_record)
                )
            return replace(
                handover_event,
                attempt_id=attempt_id,
                evidence=tuple(evidence),
            )

        repair_trigger = next(
            event for event in events if event.event_type == "self_review_findings"
        )
        intermediate_repair_start = next(
            event
            for event in events
            if event.event_type == "coder_attempt_started"
            and event.version > repair_trigger.version
        )
        dispute_attempt = next(
            event for event in events if event.event_type == "dispute_review_recorded"
        )
        role_attempts = [
            ("intermediate repair coder", intermediate_repair_start),
            ("dispute reviewer", dispute_attempt),
            (
                "self-review",
                next(e for e in events if e.event_type == "self_review_clear"),
            ),
            ("checks", next(e for e in events if e.event_type == "checks_passed")),
            ("reviewer", next(e for e in events if e.event_type == "review_recorded")),
        ]
        checks_event = next(
            event for event in events if event.event_type == "checks_passed"
        )
        for evidence_reference in checks_event.evidence:
            try:
                evidence_document = json.loads(
                    self.fixture.artifacts.read(evidence_reference)
                )
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(evidence_document, dict):
                continue
            if evidence_document.get("format") == "peach-check-receipt-3":
                role_attempts.append(
                    (
                        "per-command check receipt",
                        evidence_document["attempt_id"],
                    )
                )
        self.assertGreater(len(role_attempts), 4)

        for role, source in role_attempts:
            with self.subTest(role=role):
                source_attempt_id = (
                    source if isinstance(source, str) else source.attempt_id
                )
                self.assertIsNotNone(source_attempt_id)
                forged_events = list(events)
                forged_events[handover_index] = rebind_handover_attempt(
                    source_attempt_id
                )
                expected_error = (
                    "Accepted cumulative check receipts cannot be reproduced"
                    if role == "per-command check receipt"
                    else "run attempt ID is reused across roles"
                )
                with self.assertRaisesRegex(
                    RunnerBlockedError,
                    expected_error,
                ):
                    runner._verify_handover_history(
                        request, confirmed, tuple(forged_events)
                    )

        with self.subTest(role="another handover"):
            second_handover = replace(
                handover_event,
                version=max(event.version for event in events) + 1,
                command_id=(
                    f"runner:{self.run_id}:{self.fixture.items[1].id}:"
                    f"handover_confirmed:{handover_event.attempt_id}"
                ),
            )
            with self.assertRaisesRegex(
                RunnerBlockedError,
                "handover attempt ID is reused within the run",
            ):
                runner._verify_handover_history(
                    request, confirmed, (*events, second_handover)
                )

    def test_handover_history_rejects_malformed_repair_history(self) -> None:
        """Live and public replay validate earlier repairs and their phases."""
        result, services = self._run(
            self_review_findings_first=True,
            fail_first_check=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        confirmed = load_confirmed_plan(self.fixture.artifacts, request.plan_digest)
        events = tuple(self.fixture.state.audit_events(self.run_id))
        binding = result.binding
        evaluation_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "evaluation_started"
            and decisions_module._evaluation_binding(self.fixture.artifacts, event)
            == binding
        )
        review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == result.review.digest
        )

        report_module._validate_accepted_step_coder_lifecycle(
            self.fixture.artifacts,
            events,
            start_index=0,
            evaluation_index=evaluation_index,
            review_index=review_index,
            binding=binding,
            review=result.review,
        )

        repair_events = [
            event
            for event in events
            if event.event_type
            in {"self_review_findings", "checks_failed", "repair_context_saved"}
        ]
        self.assertGreaterEqual(len(repair_events), 2)
        runner._verify_repair_context_chain(request, events)
        source_attempt_start = next(
            event for event in events if event.event_type == "coder_attempt_started"
        )
        missing_source_start = tuple(
            event for event in events if event is not source_attempt_start
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair handback has no preceding unique coder attempt start",
        ):
            runner._verify_repair_context_chain(request, missing_source_start)
        source_handback = next(
            event for event in events if event.event_type == "coder_handback"
        )
        malformed_handback = replace(source_handback, attempt_id=["invalid-id"])
        malformed_handback_events = list(events)
        malformed_handback_events[source_handback.version - 1] = malformed_handback
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair handback has no preceding unique coder attempt start",
        ):
            runner._verify_repair_context_chain(
                request,
                tuple(malformed_handback_events),
            )
        missing_start_evaluation_index = next(
            index
            for index, event in enumerate(missing_source_start)
            if event.event_type == "evaluation_started"
            and decisions_module._evaluation_binding(self.fixture.artifacts, event)
            == binding
        )
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "Coder handback has no preceding unique attempt start",
        ):
            report_module._validate_coder_repair_history(
                self.fixture.artifacts,
                missing_source_start,
                start_index=0,
                evaluation_index=missing_start_evaluation_index,
                binding=binding,
            )
        prior_context = json.loads(
            self.fixture.artifacts.read(repair_events[-2].evidence[-1])
        )
        latest_context_event = repair_events[-1]
        latest_context = json.loads(
            self.fixture.artifacts.read(latest_context_event.evidence[-1])
        )
        latest_context["finding_ids"] = [
            finding_id
            for finding_id in latest_context["finding_ids"]
            if finding_id not in prior_context["finding_ids"]
        ]
        latest_context["repair_context"] = [
            item
            for item in latest_context["repair_context"]
            if item not in prior_context["repair_context"]
        ]
        dropped_obligations_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(latest_context)
        )
        dropped_obligations_history = list(events)
        dropped_obligations_history[latest_context_event.version - 1] = replace(
            latest_context_event,
            evidence=(
                *latest_context_event.evidence[:-1],
                dropped_obligations_reference,
            ),
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Successive repair contexts do not retain prior obligations",
        ):
            runner._verify_repair_context_chain(
                request,
                tuple(dropped_obligations_history),
            )

        repair_trigger = next(
            event for event in events if event.event_type == "self_review_findings"
        )

        def assert_repair_history_rejected(
            mutated_trigger: AuditEvent,
        ) -> None:
            """Require live and public replay to reject one trigger mutation."""
            mutated_events = list(events)
            mutated_events[mutated_trigger.version - 1] = mutated_trigger
            with self.assertRaisesRegex(
                RunnerBlockedError,
                "Accepted coder lifecycle is invalid",
            ):
                runner._verify_handover_history(
                    request, confirmed, tuple(mutated_events)
                )
            with self.assertRaises(report_module.FinalReportError):
                report_module._validate_accepted_step_coder_lifecycle(
                    self.fixture.artifacts,
                    tuple(mutated_events),
                    start_index=0,
                    evaluation_index=evaluation_index,
                    review_index=review_index,
                    binding=binding,
                    review=result.review,
                )

        repair_context_reference = repair_trigger.evidence[-1]
        source_handback_reference = repair_trigger.evidence[0]
        empty_finding_context = json.loads(
            self.fixture.artifacts.read(repair_context_reference)
        )
        empty_finding_context["finding_ids"] = []
        empty_finding_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(empty_finding_context)
        )
        assert_repair_history_rejected(
            replace(
                repair_trigger,
                evidence=(*repair_trigger.evidence[:-1], empty_finding_reference),
            )
        )

        duplicate_evidence_context = json.loads(
            self.fixture.artifacts.read(repair_context_reference)
        )
        references = duplicate_evidence_context["evidence_references"]
        duplicate_evidence_context["evidence_references"] = [
            references[0],
            references[0],
            *references[2:],
        ]
        duplicate_context_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(duplicate_evidence_context)
        )
        assert_repair_history_rejected(
            replace(
                repair_trigger,
                evidence=(
                    *duplicate_evidence_context["evidence_references"],
                    duplicate_context_reference,
                ),
            )
        )

        legacy_context = json.loads(
            self.fixture.artifacts.read(repair_context_reference)
        )
        legacy_context["format"] = "peach-runner-repair-context-1"
        legacy_context.pop("trigger_attempt_id")
        legacy_context_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(legacy_context)
        )
        legacy_repair_history = list(events)
        legacy_repair_history[repair_trigger.version - 1] = replace(
            repair_trigger,
            evidence=(*repair_trigger.evidence[:-1], legacy_context_reference),
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Accepted coder lifecycle is invalid",
        ):
            runner._verify_handover_history(
                request, confirmed, tuple(legacy_repair_history)
            )
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "Repair context is noncanonical or incomplete",
        ):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(legacy_repair_history),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

        repair_start_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "coder_attempt_started"
            and event.version > repair_trigger.version
        )
        repair_start = events[repair_start_index]
        self.assertIn(repair_context_reference, repair_start.evidence)
        missing_start_context = list(events)
        missing_start_context[repair_start_index] = replace(
            repair_start,
            evidence=tuple(
                reference
                for reference in repair_start.evidence
                if reference != repair_context_reference
            ),
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Accepted coder lifecycle is invalid",
        ):
            runner._verify_handover_history(
                request, confirmed, tuple(missing_start_context)
            )
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "Repair attempt start does not retain its triggering context",
        ):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(missing_start_context),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

        missing_start_handback = list(events)
        missing_start_handback[repair_start_index] = replace(
            repair_start,
            evidence=tuple(
                reference
                for reference in repair_start.evidence
                if reference != source_handback_reference
            ),
        )
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "Repair attempt start does not retain its triggering context",
        ):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(missing_start_handback),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

        mismatched_trigger_context = json.loads(
            self.fixture.artifacts.read(repair_context_reference)
        )
        mismatched_trigger_context["trigger_attempt_id"] = str(uuid.uuid4())
        mismatched_trigger_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(mismatched_trigger_context)
        )
        mismatched_trigger_events = list(events)
        mismatched_trigger_events[repair_trigger.version - 1] = replace(
            repair_trigger,
            evidence=(
                *repair_trigger.evidence[:-1],
                mismatched_trigger_reference,
            ),
        )
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "Repair context",
        ):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(mismatched_trigger_events),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

        later_context_event = next(
            event for event in events if event.event_type == "checks_failed"
        )
        later_context = json.loads(
            self.fixture.artifacts.read(later_context_event.evidence[-1])
        )
        prior_context_event = next(
            event for event in events if event.event_type == "self_review_findings"
        )
        prior_context = json.loads(
            self.fixture.artifacts.read(prior_context_event.evidence[-1])
        )
        later_context["finding_ids"] = [
            finding_id
            for finding_id in later_context["finding_ids"]
            if finding_id not in prior_context["finding_ids"]
        ]
        later_context["repair_context"] = [
            item
            for item in later_context["repair_context"]
            if item not in prior_context["repair_context"]
        ]
        dropped_prior_obligations_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(later_context)
        )
        dropped_prior_obligations = list(events)
        dropped_prior_obligations[later_context_event.version - 1] = replace(
            later_context_event,
            evidence=(
                *later_context_event.evidence[:-1],
                dropped_prior_obligations_reference,
            ),
        )
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "Successive repair contexts do not retain their prior trigger",
        ):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(dropped_prior_obligations),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

        checks_failed_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "checks_failed"
        )
        checks_failed_event = events[checks_failed_index]
        malformed_context = json.loads(
            self.fixture.artifacts.read(checks_failed_event.evidence[-1])
        )
        malformed_context["passed"] = True
        malformed_context_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(malformed_context)
        )
        malformed_checks_failed = list(events)
        malformed_checks_failed[checks_failed_index] = replace(
            checks_failed_event,
            evidence=(
                *checks_failed_event.evidence[:-1],
                malformed_context_reference,
            ),
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Accepted coder lifecycle is invalid",
        ):
            runner._verify_handover_history(
                request, confirmed, tuple(malformed_checks_failed)
            )
        with self.assertRaisesRegex(report_module.FinalReportError, "Repair context"):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(malformed_checks_failed),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

        repair_handback_index = next(
            index
            for index in reversed(range(len(events)))
            if events[index].event_type == "coder_handback"
            and json.loads(self.fixture.artifacts.read(events[index].evidence[2]))[
                "session_preflight_phase"
            ]
            == "fix"
        )
        repair_handback = events[repair_handback_index]
        repair_binding = json.loads(
            self.fixture.artifacts.read(repair_handback.evidence[2])
        )
        repair_preflight = json.loads(
            self.fixture.artifacts.read(repair_binding["session_preflight_reference"])
        )
        repair_preflight["phase"] = "implementation"
        repair_binding["session_preflight_phase"] = "implementation"
        repair_binding["session_preflight_reference"] = self.fixture.artifacts.publish(
            runner_module._canonical_json(repair_preflight)
        )
        repair_binding_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(repair_binding)
        )
        malformed_phase = list(events)
        malformed_phase[repair_handback_index] = replace(
            repair_handback,
            evidence=(
                *repair_handback.evidence[:-1],
                repair_binding_reference,
            ),
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Accepted coder lifecycle is invalid",
        ):
            runner._verify_handover_history(request, confirmed, tuple(malformed_phase))
        with self.assertRaisesRegex(
            report_module.FinalReportError,
            "phase differs from the step repair sequence",
        ):
            report_module._validate_accepted_step_coder_lifecycle(
                self.fixture.artifacts,
                tuple(malformed_phase),
                start_index=0,
                evaluation_index=evaluation_index,
                review_index=review_index,
                binding=binding,
                review=result.review,
            )

    def test_handover_history_rejects_forged_lifecycle_envelopes(self) -> None:
        """Live replay applies public actor and stage checks to role events."""
        _result, services = self._run(fail_first_check=False)
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        confirmed = load_confirmed_plan(self.fixture.artifacts, request.plan_digest)
        events = tuple(self.fixture.state.audit_events(self.run_id))
        decisions_module._validate_decision_lifecycle(
            events,
            self.run_id,
            self.policy.runner_id,
        )

        for event_type in (
            "coder_handback",
            "self_review_clear",
            "checks_passed",
        ):
            event_index = next(
                index
                for index, event in enumerate(events)
                if event.event_type == event_type
            )
            event = events[event_index]
            for field, value in (
                ("actor", "forged-actor"),
                ("stage", "tampered-stage"),
            ):
                with self.subTest(event_type=event_type, field=field):
                    forged_events = list(events)
                    forged_events[event_index] = replace(event, **{field: value})
                    with self.assertRaisesRegex(
                        RunnerBlockedError,
                        "Run lifecycle history is invalid",
                    ):
                        runner._verify_handover_history(
                            request,
                            confirmed,
                            tuple(forged_events),
                        )
                    with self.assertRaises(decisions_module.DecisionError):
                        decisions_module._validate_decision_lifecycle(
                            tuple(forged_events),
                            self.run_id,
                            self.policy.runner_id,
                        )

    def test_handover_history_rejects_malformed_coder_lifecycle_records(
        self,
    ) -> None:
        """Live replay applies the public structural handback checks."""
        result, services = self._run(fail_first_check=False)
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        confirmed = load_confirmed_plan(self.fixture.artifacts, request.plan_digest)
        events = tuple(self.fixture.state.audit_events(self.run_id))
        binding = result.binding
        review = result.review
        evaluation_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "evaluation_started"
            and decisions_module._evaluation_binding(self.fixture.artifacts, event)
            == binding
        )
        review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == review.digest
        )
        self_review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "self_review_clear"
            and runner._event_step_id(event) == binding.step_id
        )
        checks_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "checks_passed"
            and runner._event_step_id(event) == binding.step_id
            and event.version > events[self_review_index].version
        )

        malformed_self_review = list(events)
        self_review_event = events[self_review_index]
        self_review_record = json.loads(
            self.fixture.artifacts.read(self_review_event.evidence[-1])
        )
        self_review_record["verdict"] = "findings"
        self_review_record["finding_ids"] = ["R11-F02-SYNTHETIC"]
        self_review_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(self_review_record)
        )
        malformed_self_review[self_review_index] = replace(
            self_review_event,
            evidence=(*self_review_event.evidence[:-1], self_review_reference),
        )
        checks_event = events[checks_index]
        checks_record = json.loads(
            self.fixture.artifacts.read(checks_event.evidence[-1])
        )
        checks_record["self_review_verdict"] = "findings"
        checks_record["self_review_record_reference"] = self_review_reference
        checks_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(checks_record)
        )
        checks_evidence = list(checks_event.evidence)
        checks_evidence[-2] = self_review_reference
        checks_evidence[-1] = checks_reference
        malformed_self_review[checks_index] = replace(
            checks_event,
            evidence=tuple(checks_evidence),
        )

        malformed_checks = list(events)
        checks_record = json.loads(
            self.fixture.artifacts.read(checks_event.evidence[-1])
        )
        checks_record["passed"] = False
        malformed_checks_reference = self.fixture.artifacts.publish(
            runner_module._canonical_json(checks_record)
        )
        malformed_checks[checks_index] = replace(
            checks_event,
            evidence=(*checks_event.evidence[:-1], malformed_checks_reference),
        )

        for label, forged_events, expected_message in (
            (
                "self-review",
                tuple(malformed_self_review),
                "Accepted self-review handback differs",
            ),
            (
                "passing checks",
                tuple(malformed_checks),
                "Accepted passing-check handback differs",
            ),
        ):
            with self.subTest(record=label):
                with self.assertRaisesRegex(
                    RunnerBlockedError,
                    "Accepted coder lifecycle is invalid",
                ):
                    runner._verify_handover_history(request, confirmed, forged_events)
                with self.assertRaisesRegex(
                    report_module.FinalReportError,
                    expected_message,
                ):
                    report_module._validate_accepted_step_coder_lifecycle(
                        self.fixture.artifacts,
                        forged_events,
                        start_index=0,
                        evaluation_index=evaluation_index,
                        review_index=review_index,
                        binding=binding,
                        review=review,
                    )

    def test_handover_history_rejects_final_check_attempt_reuse(self) -> None:
        """Live handover ownership includes final and cumulative check IDs."""
        _first_result, first_services = self._run(fail_first_check=False)
        request = self._request(first_services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            first_services,
            self.gate,
        )
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=self.fixture.items[1].id,
                evaluation_id="handover-final-check-attempt-reuse",
            ),
            self.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = first_services.handover_scope
        next_services.check_count = first_services.check_count
        next_request = replace(
            self._request(next_services),
            step_id=self.fixture.items[1].id,
            next_step_id=None,
            handover_scope=None,
        )
        next_runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            next_services,
            self.gate,
        )
        with self._test_authorities():
            next_runner.run_step(next_request)
            next_runner.complete_plan(next_request)

        confirmed = load_confirmed_plan(self.fixture.artifacts, request.plan_digest)
        events = tuple(self.fixture.state.audit_events(self.run_id))
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        handover_event = events[handover_index]
        final_check_event = next(
            event for event in events if event.event_type == "plan_final_checks_passed"
        )
        final_check_record = report_module.load_final_check_attempt(
            self.fixture.artifacts,
            final_check_event.evidence[0],
        )

        for role, attempt_id in (
            ("final plan check", final_check_event.attempt_id),
            *(
                ("cumulative receipt", value)
                for value in final_check_record["cumulative_attempt_ids"]
            ),
        ):
            self.assertIsNotNone(attempt_id)
            with self.subTest(role=role):
                preflight = json.loads(
                    self.fixture.artifacts.read(handover_event.evidence[3])
                )
                preflight["attempt_id"] = attempt_id
                preflight_reference = self.fixture.artifacts.publish(
                    runner_module._canonical_json(preflight)
                )
                attempt_record = json.loads(
                    self.fixture.artifacts.read(handover_event.evidence[4])
                )
                attempt_record["attempt_id"] = attempt_id
                attempt_record["preflight_reference"] = preflight_reference
                attempt_reference = self.fixture.artifacts.publish(
                    runner_module._canonical_json(attempt_record)
                )
                evidence = list(handover_event.evidence)
                evidence[3] = preflight_reference
                evidence[4] = attempt_reference
                forged_events = list(events)
                forged_events[handover_index] = replace(
                    handover_event,
                    attempt_id=attempt_id,
                    evidence=tuple(evidence),
                )
                with self.assertRaisesRegex(
                    RunnerBlockedError,
                    "run attempt ID is reused across roles",
                ):
                    runner._verify_handover_history(
                        request, confirmed, tuple(forged_events)
                    )

    def test_public_completion_replay_rejects_repair_and_dispute_attempt_reuse(
        self,
    ) -> None:
        """Public replay owns intermediate repair and dispute attempts globally."""
        _first_result, first_services = self._run(
            self_review_findings_first=True,
            review_finding_first=True,
            dispute_first_finding=True,
            fail_first_check=True,
            max_review_attempts=3,
        )
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=self.fixture.items[1].id,
                evaluation_id="public-replay-attempt-ownership",
            ),
            self.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = first_services.handover_scope
        next_services.current_candidate = first_services.current_candidate
        next_services.check_count = first_services.check_count
        next_request = replace(
            self._request(next_services),
            step_id=self.fixture.items[1].id,
            next_step_id=None,
            handover_scope=None,
        )
        next_runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            next_services,
            self.gate,
        )
        report_references: list[str] = []

        def stop_before_end(_run_id: str, **kwargs: object) -> None:
            """Capture the valid report while preserving an open run."""
            report_references.extend(kwargs["evidence"])
            raise RuntimeError("captured report before terminal commit")

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "end_run", stop_before_end),
            self.assertRaisesRegex(RuntimeError, "captured report"),
        ):
            next_runner.run_step(next_request)
            next_runner.complete_plan(next_request)

        self.assertEqual(len(report_references), 1)
        report_reference = report_references[0]
        events = tuple(self.fixture.state.audit_events(self.run_id))
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        handover_event = events[handover_index]
        repair_trigger = next(
            event for event in events if event.event_type == "self_review_findings"
        )
        repair_start = next(
            event
            for event in events
            if event.event_type == "coder_attempt_started"
            and event.version > repair_trigger.version
        )
        dispute_event = next(
            event for event in events if event.event_type == "dispute_review_recorded"
        )
        current_state = self.fixture.state.get_state(self.run_id)
        original_audit_events = self.fixture.state.audit_events
        original_get_state = self.fixture.state.get_state

        for role, source in (
            ("intermediate repair coder", repair_start),
            ("dispute reviewer", dispute_event),
        ):
            with self.subTest(role=role):
                attempt_id = source.attempt_id
                self.assertIsNotNone(attempt_id)
                preflight = json.loads(
                    self.fixture.artifacts.read(handover_event.evidence[3])
                )
                preflight["attempt_id"] = attempt_id
                preflight_reference = self.fixture.artifacts.publish(
                    runner_module._canonical_json(preflight)
                )
                attempt_record = json.loads(
                    self.fixture.artifacts.read(handover_event.evidence[4])
                )
                attempt_record["attempt_id"] = attempt_id
                attempt_record["preflight_reference"] = preflight_reference
                attempt_reference = self.fixture.artifacts.publish(
                    runner_module._canonical_json(attempt_record)
                )
                evidence = list(handover_event.evidence)
                evidence[3] = preflight_reference
                evidence[4] = attempt_reference
                forged_events = list(events)
                forged_events[handover_index] = replace(
                    handover_event,
                    attempt_id=attempt_id,
                    evidence=tuple(evidence),
                )
                replay_events = tuple(forged_events)
                replay_state = replace(current_state, version=len(replay_events))

                def events_for_run(run_id: str) -> tuple[AuditEvent, ...]:
                    return (
                        replay_events
                        if run_id == self.run_id
                        else original_audit_events(run_id)
                    )

                def state_for_run(run_id: str):
                    return (
                        replay_state
                        if run_id == self.run_id
                        else original_get_state(run_id)
                    )

                with (
                    self._test_authorities(),
                    patch.object(self.fixture.state, "audit_events", events_for_run),
                    patch.object(self.fixture.state, "get_state", state_for_run),
                    self.assertRaisesRegex(
                        report_module.FinalReportError,
                        "A run attempt ID is reused across roles",
                    ),
                ):
                    report_module.validate_final_report_for_completion(
                        self.fixture.artifacts,
                        self.fixture.state,
                        report_reference,
                        run_id=self.run_id,
                        events=replay_events,
                        run_state=replay_state,
                    )

    def test_candidate_mutation_after_self_review_lease_blocks_review(self) -> None:
        """A lease-boundary candidate change prevents self-review launch."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        coder_claims = 0

        def mutate_before_second_coder_claim(role: str, _attempt_id: str) -> None:
            nonlocal coder_claims
            if role == "coder":
                coder_claims += 1
                if coder_claims == 2:
                    path = self.fixture.workspace.identity.root.path / "candidate.py"
                    path.write_text("VALUE = 999\n", encoding="utf-8")

        gate = _AttemptGate(mutate_before_second_coder_claim)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            gate,
        )
        request = self._request(services)

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired),
        ):
            runner.run_step(request)

        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_candidate_mutation_after_test_lease_blocks_test_launch(self) -> None:
        """A lease-boundary candidate change prevents cumulative checks."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )

        def mutate_before_test_claim(role: str, _attempt_id: str) -> None:
            if role == "test":
                path = self.fixture.workspace.identity.root.path / "candidate.py"
                path.write_text("VALUE = 999\n", encoding="utf-8")

        gate = _AttemptGate(mutate_before_test_claim)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            gate,
        )
        request = self._request(services)

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired),
        ):
            runner.run_step(request)

        self.assertEqual(services.self_review_count, 1)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_merged_repair_context_reloads_after_check_failure(self) -> None:
        """A later check failure retains and reloads earlier self-review context."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            self_review_findings_first=True,
            fail_first_check=False,
            fail_check_numbers=frozenset({1}),
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with self._test_authorities():
            runner.run_step(request)

        events = self.fixture.state.audit_events(self.run_id)
        failed_event = next(
            event for event in events if event.event_type == "checks_failed"
        )
        finding_ids, repair_context, context_reference, _, _ = (
            runner._load_repair_context(
                request,
                failed_event,
                events,
                failed_event.evidence[-1],
            )
        )
        context_record = json.loads(self.fixture.artifacts.read(context_reference))

        self.assertIn("self-review-issue-1", finding_ids)
        self.assertIn("required-checks-failed", finding_ids)
        self.assertTrue(any("declared edge case" in item for item in repair_context))
        self.assertEqual(
            tuple(context_record["evidence_references"]),
            failed_event.evidence[:-1],
        )

    def test_final_accepted_step_replays_existing_acceptance(self) -> None:
        """Retry after final acceptance returns evidence without launching work."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        final_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-final-step-evaluation",
            ),
            self.policy,
            fail_first_check=False,
        )
        final_services.check_count = 1
        final_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(final_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )

        accepted = self._execute(request, final_services)
        attempt_counts = (
            final_services.implementation_count,
            final_services.self_review_count,
            final_services.check_count,
            final_services.review_count,
        )
        replayed = self._execute(request, final_services)

        self.assertEqual(accepted.decision.event.event_type, "step_accepted_pass")
        self.assertTrue(replayed.replayed)
        self.assertEqual(
            replayed.decision.record_digest, accepted.decision.record_digest
        )
        self.assertEqual(replayed.binding, accepted.binding)
        self.assertIsNone(replayed.handover_digest)
        self.assertIsNone(replayed.receipt_digest)
        self.assertEqual(replayed.review_count, 0)
        self.assertEqual(replayed.repair_count, 0)
        self.assertEqual(
            attempt_counts,
            (
                final_services.implementation_count,
                final_services.self_review_count,
                final_services.check_count,
                final_services.review_count,
            ),
        )

    def test_final_accepted_replay_blocks_after_candidate_drift(self) -> None:
        """A retained final acceptance cannot replay against changed workspace bytes."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        final_policy = self.fixture._policy(final_item)
        final_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-final-drift-evaluation",
                policy_digest=final_policy.digest,
            ),
            final_policy,
            fail_first_check=False,
        )
        final_services.check_count = 1
        final_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(final_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            final_policy,
            final_services,
            self.gate,
        )

        with self._test_authorities():
            accepted = runner.run_step(request)
            attempt_counts = (
                final_services.implementation_count,
                final_services.self_review_count,
                final_services.check_count,
                final_services.review_count,
            )
            changed_path = self.fixture.workspace.identity.root.path / "candidate.py"
            changed_path.write_text("VALUE = 999\n", encoding="utf-8")
            with self.assertRaises(ReconciliationRequired) as raised:
                runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(accepted.decision.action, "accept_pass")
        self.assertIn("candidate no longer matches", checkpoint["reason"])
        self.assertEqual(
            checkpoint["candidate_digest"], accepted.binding.candidate_digest
        )
        self.assertIn(accepted.review.digest, checkpoint["evidence_references"])
        self.assertFalse(checkpoint["reason"].startswith("Repeated no-progress"))
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")
        self.assertEqual(
            attempt_counts,
            (
                final_services.implementation_count,
                final_services.self_review_count,
                final_services.check_count,
                final_services.review_count,
            ),
        )

    def test_final_accepted_replay_preserves_plan_drift_checkpoint(self) -> None:
        """Plan drift during acceptance replay retains reconciliation evidence."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        final_policy = self.fixture._policy(final_item)
        final_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-final-plan-drift-replay",
                policy_digest=final_policy.digest,
            ),
            final_policy,
            fail_first_check=False,
        )
        final_services.check_count = 1
        final_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(final_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            final_policy,
            final_services,
            self.gate,
        )
        with self._test_authorities():
            runner.run_step(request)
        attempt_counts = (
            final_services.implementation_count,
            final_services.self_review_count,
            final_services.check_count,
            final_services.review_count,
        )
        original_ensure_run_started = Runner._ensure_run_started

        def mutate_plan_after_run_check(
            instance: Runner,
            run_request: StepRunRequest,
            confirmed: runner_module.ConfirmedPlan | None = None,
        ) -> None:
            original_ensure_run_started(instance, run_request, confirmed)
            self._mutate_confirmed_plan_source()

        with (
            self._test_authorities(),
            patch.object(
                Runner,
                "_ensure_run_started",
                mutate_plan_after_run_check,
            ),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        preview_reference = checkpoint["failure_evidence_reference"]
        self.assertIsInstance(preview_reference, str)
        self.assertIn(preview_reference, checkpoint["evidence_references"])
        preview = json.loads(self.fixture.artifacts.read(preview_reference))
        self.assertEqual(preview["format"], "peach-plan-drift-preview-1")
        self.assertEqual(preview["run_id"], request.run_id)
        self.assertEqual(preview["step_id"], request.step_id)
        self.assertEqual(preview["preview"]["status"], "substantive")
        self.assertTrue(preview["preview"]["affected_items"])
        self.assertTrue(preview["preview"]["evidence"])
        self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
        self.assertEqual(checkpoint["failure_type"], "PlanReconciliationRequired")
        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(
            attempt_counts,
            (
                final_services.implementation_count,
                final_services.self_review_count,
                final_services.check_count,
                final_services.review_count,
            ),
        )

    def test_final_accepted_replay_preserves_late_plan_drift_checkpoint(
        self,
    ) -> None:
        """A source race after history reconstruction keeps its drift preview."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        final_policy = self.fixture._policy(final_item)
        final_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-late-final-plan-drift-replay",
                policy_digest=final_policy.digest,
            ),
            final_policy,
            fail_first_check=False,
        )
        final_services.check_count = 1
        final_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(final_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            final_policy,
            final_services,
            self.gate,
        )
        with self._test_authorities():
            runner.run_step(request)
        attempt_counts = (
            final_services.implementation_count,
            final_services.self_review_count,
            final_services.check_count,
            final_services.review_count,
        )
        original_accepted_steps = decisions_module._accepted_steps
        reconstruction_calls = 0

        def mutate_source_after_reconstruction(
            *args: object, **kwargs: object
        ) -> tuple[str, ...]:
            nonlocal reconstruction_calls
            accepted_steps = original_accepted_steps(*args, **kwargs)
            reconstruction_calls += 1
            if reconstruction_calls == 1:
                self._mutate_confirmed_plan_source()
            return accepted_steps

        with (
            self._test_authorities(),
            patch.object(
                decisions_module,
                "_accepted_steps",
                mutate_source_after_reconstruction,
            ),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        self.assertEqual(reconstruction_calls, 1)
        self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
        self.assertEqual(checkpoint["failure_type"], "PlanReconciliationRequired")
        self.assertEqual(
            attempt_counts,
            (
                final_services.implementation_count,
                final_services.self_review_count,
                final_services.check_count,
                final_services.review_count,
            ),
        )

    def test_final_accepted_replay_preserves_lineage_plan_drift_checkpoint(
        self,
    ) -> None:
        """A source race in review-lineage loading keeps the drift preview."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        final_policy = self.fixture._policy(final_item)
        final_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-lineage-final-plan-drift-replay",
                policy_digest=final_policy.digest,
            ),
            final_policy,
            fail_first_check=False,
        )
        final_services.check_count = 1
        final_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(final_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            final_policy,
            final_services,
            self.gate,
        )
        with self._test_authorities():
            runner.run_step(request)
        attempt_counts = (
            final_services.implementation_count,
            final_services.self_review_count,
            final_services.check_count,
            final_services.review_count,
        )
        original_lineage = review_module._confirmed_presentation_lineage
        mutation_count = 0

        def mutate_during_lineage(
            store: ArtifactStore,
            plan_digest: str,
            *,
            preserve_plan_drift: bool = False,
        ) -> frozenset[str]:
            nonlocal mutation_count
            mutation_count += 1
            if mutation_count == 1:
                self._mutate_confirmed_plan_source()
            return original_lineage(
                store,
                plan_digest,
                preserve_plan_drift=preserve_plan_drift,
            )

        with (
            self._test_authorities(),
            patch.object(
                review_module,
                "_confirmed_presentation_lineage",
                mutate_during_lineage,
            ),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = self._read_plan_drift_checkpoint(request, raised.exception)
        self.assertGreater(mutation_count, 0)
        self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
        self.assertEqual(checkpoint["failure_type"], "PlanReconciliationRequired")
        preview = json.loads(
            self.fixture.artifacts.read(checkpoint["failure_evidence_reference"])
        )
        self.assertTrue(preview["preview"]["affected_items"])
        with self.assertRaises(ReviewProtocolError):
            review_module._confirmed_presentation_lineage(
                self.fixture.artifacts,
                request.plan_digest,
            )
        self.assertEqual(
            attempt_counts,
            (
                final_services.implementation_count,
                final_services.self_review_count,
                final_services.check_count,
                final_services.review_count,
            ),
        )

    def test_repair_stage_resume_fails_closed_before_fresh_implementation(self) -> None:
        """An interrupted fix-required stage cannot silently start over."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        attempt_id = str(uuid.uuid4())
        handback = services._handback(attempt_id)
        preflight = services.prepare_implementation_session(request, attempt_id)
        preflight_reference = runner._persist_session_preflight(
            request,
            preflight,
            attempt_id=attempt_id,
            phase="implementation",
            expected_session_id=None,
            expected_scope=request.coder_scope,
        )
        binding_reference = runner._verify_handback(
            request, handback, preflight_reference
        )
        runner._transition(
            request,
            stage="implementing",
            event_type="coder_attempt_started",
            attempt_id=attempt_id,
        )
        runner._transition(
            request,
            stage="self_review",
            event_type="coder_handback",
            attempt_id=attempt_id,
            evidence=(
                handback.evidence_reference,
                handback.candidate_digest,
                binding_reference,
            ),
        )
        self_review_evidence = self.fixture.artifacts.publish(b"self-review")
        self_review_attempt_id = str(uuid.uuid4())
        repair_context = ("Fix the declared edge case.",)
        finding_ids = ("self-review-issue-1",)
        repair_context_reference = runner._persist_repair_context(
            request,
            handback,
            binding_reference,
            trigger="self_review_findings",
            trigger_attempt_id=self_review_attempt_id,
            finding_ids=finding_ids,
            repair_context=repair_context,
            evidence_references=(handback.evidence_reference, self_review_evidence),
        )
        runner._transition(
            request,
            stage="fix_required",
            event_type="self_review_findings",
            attempt_id=self_review_attempt_id,
            evidence=(
                handback.evidence_reference,
                self_review_evidence,
                repair_context_reference,
            ),
        )

        with self.assertRaises(ReconciliationRequired) as raised:
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertIn(handback.evidence_reference, checkpoint["evidence_references"])
        self.assertIn(repair_context_reference, checkpoint["evidence_references"])
        self.assertEqual(checkpoint["active_stage"], "fix_required")
        self.assertEqual(
            checkpoint["coder_session_id"], handback.session.native_session_id
        )
        self.assertEqual(checkpoint["candidate_digest"], handback.candidate_digest)
        self.assertEqual(checkpoint["finding_ids"], list(finding_ids))
        self.assertEqual(checkpoint["repair_context"], list(repair_context))
        self.assertEqual(
            checkpoint["repair_context_reference"], repair_context_reference
        )
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

        held = self.fixture.state.get_state(self.run_id)
        self.fixture.state.resume_run(
            self.run_id,
            expected_version=held.version,
            stage="fix_required",
            command_id="test-resume-interrupted-repair",
            actor=self.policy.runner_id,
        )
        with self.assertRaises(ReconciliationRequired) as resumed:
            runner.run_step(request)
        resumed_checkpoint = json.loads(
            self.fixture.artifacts.read(resumed.exception.checkpoint_digest)
        )
        self.assertEqual(
            resumed_checkpoint["coder_session_id"], handback.session.native_session_id
        )
        self.assertEqual(
            resumed_checkpoint["candidate_digest"], handback.candidate_digest
        )
        self.assertEqual(resumed_checkpoint["finding_ids"], list(finding_ids))
        self.assertEqual(resumed_checkpoint["repair_context"], list(repair_context))
        self.assertEqual(
            resumed_checkpoint["repair_context_reference"], repair_context_reference
        )
        self.assertEqual(services.implementation_count, 0)

    def test_final_acceptance_replay_does_not_bypass_a_held_run(self) -> None:
        """A final accepted record cannot bypass explicit held-run recovery."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-held-final-evaluation",
            ),
            self.policy,
            fail_first_check=False,
        )
        services.check_count = 1
        services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        accepted = self._execute(request, services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        runner._pause(
            request,
            reason="Synthetic held state after final acceptance",
            handback=None,
            finding_ids=(),
            evidence_references=(accepted.decision.record_digest,),
        )
        attempt_counts = (
            services.implementation_count,
            services.self_review_count,
            services.check_count,
            services.review_count,
        )

        with (
            self._test_authorities(),
            self.assertRaisesRegex(RunnerBlockedError, "explicitly reconciled"),
        ):
            runner.run_step(request)

        self.assertEqual(
            attempt_counts,
            (
                services.implementation_count,
                services.self_review_count,
                services.check_count,
                services.review_count,
            ),
        )

    def test_handover_replay_rejects_wrong_retained_receipt(self) -> None:
        """A stale receipt reference blocks the next step before implementation."""
        _, first_services = self._run(fail_first_check=False)
        events = self.fixture.state.audit_events(self.run_id)
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        handover = events[handover_index]
        forged = replace(
            handover,
            evidence=(
                handover.evidence[0],
                handover.evidence[2],
                handover.evidence[2],
                handover.evidence[3],
            ),
        )
        forged_events = (
            *events[:handover_index],
            forged,
            *events[handover_index + 1 :],
        )
        next_item = self.fixture.items[1]
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id="runner-next-step-evaluation",
            ),
            self.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            next_services,
            self.gate,
        )

        with (
            patch.object(
                self.fixture.state,
                "audit_events",
                return_value=forged_events,
            ),
            self._test_authorities(),
        ):
            with self.assertRaisesRegex(RunnerBlockedError, "Handover receipt"):
                runner.run_step(request)

        self.assertEqual(next_services.implementation_count, 0)

    def test_review_replay_rejects_a_mismatched_audit_attempt_id(self) -> None:
        """A review event cannot claim another attempt than its envelope."""
        _, services = self._run(fail_first_check=False)
        request = self._request(services)
        events = self.fixture.state.audit_events(self.run_id)
        review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "review_recorded"
        )
        review_event = events[review_index]
        self.assertIsNotNone(review_event.attempt_id)
        forged_events = (
            *events[:review_index],
            replace(review_event, attempt_id="forged-review-attempt"),
            *events[review_index + 1 :],
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with patch.object(
            self.fixture.state, "audit_events", return_value=forged_events
        ):
            with self.assertRaisesRegex(
                RunnerBlockedError, "Review history identity differs"
            ):
                runner._verify_handover_history(
                    request,
                    self.fixture.confirmed,
                    forged_events,
                )

    def test_direct_accepted_result_replay_rejects_missing_or_mismatched_attempt_id(
        self,
    ) -> None:
        """Direct acceptance replay requires an exact review event attempt ID."""
        _, services = self._run(fail_first_check=False)
        request = self._request(services)
        events = self.fixture.state.audit_events(self.run_id)
        review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "review_recorded"
        )
        review_event = events[review_index]
        self.assertIsNotNone(review_event.attempt_id)
        forged_events = (
            *events[:review_index],
            replace(review_event, attempt_id="forged-review-attempt"),
            *events[review_index + 1 :],
        )
        legacy_events = (
            *events[:review_index],
            replace(review_event, attempt_id=None),
            *events[review_index + 1 :],
        )

        with self._test_authorities():
            with patch.object(
                self.fixture.state,
                "audit_events",
                return_value=forged_events,
            ):
                with self.assertRaisesRegex(
                    decisions_module.DecisionError,
                    "(?i)review",
                ):
                    decisions_module.load_accepted_step_result(
                        self.fixture.artifacts,
                        self.fixture.state,
                        run_id=self.run_id,
                        step_id=request.step_id,
                        plan_digest=request.plan_digest,
                        runner_id=self.policy.runner_id,
                    )

            with patch.object(
                self.fixture.state,
                "audit_events",
                return_value=legacy_events,
            ):
                with self.assertRaisesRegex(
                    decisions_module.DecisionError,
                    "(?i)review",
                ):
                    decisions_module.load_accepted_step_result(
                        self.fixture.artifacts,
                        self.fixture.state,
                        run_id=self.run_id,
                        step_id=request.step_id,
                        plan_digest=request.plan_digest,
                        runner_id=self.policy.runner_id,
                    )

    def test_direct_accepted_result_replay_binds_event_command_identity(
        self,
    ) -> None:
        """Replay binds exact IDs and retains verified legacy decision IDs."""
        _, services = self._run(fail_first_check=False)
        request = self._request(services)
        events = self.fixture.state.audit_events(self.run_id)

        with self._test_authorities():
            for event_type in ("review_recorded", "step_accepted_pass"):
                with self.subTest(event_type=event_type):
                    index = next(
                        index
                        for index, event in enumerate(events)
                        if event.event_type == event_type
                    )
                    event = events[index]
                    forged = replace(
                        event,
                        command_id=(
                            f"runner:{event.run_id}:STEP-WRONG:"
                            f"{event.event_type}:{event.attempt_id or 'replay-probe'}"
                        ),
                    )
                    forged_events = (
                        *events[:index],
                        forged,
                        *events[index + 1 :],
                    )
                    with patch.object(
                        self.fixture.state,
                        "audit_events",
                        return_value=forged_events,
                    ):
                        with self.assertRaises(decisions_module.DecisionError):
                            decisions_module.load_accepted_step_result(
                                self.fixture.artifacts,
                                self.fixture.state,
                                run_id=self.run_id,
                                step_id=request.step_id,
                                plan_digest=request.plan_digest,
                                runner_id=self.policy.runner_id,
                            )

            review_index = next(
                index
                for index, event in enumerate(events)
                if event.event_type == "review_recorded"
            )
            review_event = events[review_index]
            forged_review = replace(
                review_event,
                command_id=(
                    f"runner:{review_event.run_id}:STEP-WRONG:"
                    f"{review_event.event_type}:{review_event.attempt_id}"
                ),
            )
            forged_review_history = (
                *events[:review_index],
                forged_review,
                *events[review_index + 1 :],
            )
            # Bypass the full-history validator to exercise the accepted-result
            # validator independently; both paths must reject the same forgery.
            with (
                patch.object(decisions_module, "_validate_replayed_review_history"),
                patch.object(
                    self.fixture.state,
                    "audit_events",
                    return_value=forged_review_history,
                ),
            ):
                with self.assertRaises(decisions_module.DecisionError):
                    decisions_module.load_accepted_step_result(
                        self.fixture.artifacts,
                        self.fixture.state,
                        run_id=self.run_id,
                        step_id=request.step_id,
                        plan_digest=request.plan_digest,
                        runner_id=self.policy.runner_id,
                    )

            accepted_index = next(
                index
                for index, event in enumerate(events)
                if event.event_type == "step_accepted_pass"
            )
            accepted_event = events[accepted_index]
            wrong_event_type = replace(
                accepted_event,
                command_id=(
                    f"runner:{accepted_event.run_id}:{request.step_id}:"
                    f"step_accepted_by_owner:wrong-event-type"
                ),
            )
            wrong_event_type_history = (
                *events[:accepted_index],
                wrong_event_type,
                *events[accepted_index + 1 :],
            )
            with patch.object(
                self.fixture.state,
                "audit_events",
                return_value=wrong_event_type_history,
            ):
                with self.assertRaises(decisions_module.DecisionError):
                    decisions_module.load_accepted_step_result(
                        self.fixture.artifacts,
                        self.fixture.state,
                        run_id=self.run_id,
                        step_id=request.step_id,
                        plan_digest=request.plan_digest,
                        runner_id=self.policy.runner_id,
                    )

            legacy_decision = replace(
                accepted_event,
                command_id=(
                    f"runner:{accepted_event.run_id}:{request.step_id}:"
                    "decision:legacy-command"
                ),
            )
            legacy_history = (
                *events[:accepted_index],
                legacy_decision,
                *events[accepted_index + 1 :],
            )
            with patch.object(
                self.fixture.state,
                "audit_events",
                return_value=legacy_history,
            ):
                _, _, decision = decisions_module.load_accepted_step_result(
                    self.fixture.artifacts,
                    self.fixture.state,
                    run_id=self.run_id,
                    step_id=request.step_id,
                    plan_digest=request.plan_digest,
                    runner_id=self.policy.runner_id,
                )
            self.assertEqual(decision.action, "accept_pass")

    def test_presentation_only_plan_update_keeps_prior_check_contracts(self) -> None:
        """A safe presentation carry-forward accepts its original contracts."""
        original_digest = self.fixture.confirmed.artifact_digest
        self.fixture.plan_path.write_bytes(b"\n" + self.fixture.plan_path.read_bytes())
        current_plan = load_confirmed_plan(self.fixture.artifacts, original_digest)
        services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                plan_digest=current_plan.artifact_digest,
                execution_revision=current_plan.execution_revision,
                evaluation_id="runner-presentation-evaluation",
            ),
            self.policy,
            fail_first_check=False,
        )
        request = replace(
            self._request(services),
            plan_digest=current_plan.artifact_digest,
            execution_revision=current_plan.execution_revision,
        )

        result = self._execute(request, services)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(result.binding.plan_digest, current_plan.artifact_digest)
        self.assertEqual(
            self.fixture.confirmed.execution_revision,
            current_plan.execution_revision,
        )

    def test_ready_run_rejects_an_unrelated_confirmed_plan_before_dispatch(
        self,
    ) -> None:
        """A run cannot switch to an unrelated plan before its first acceptance."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        plan_b_source = acceptance_fixtures._PLAN.replace(
            "Keep source order.",
            "Use a separate confirmed acceptance criterion.",
            1,
        )
        plan_b_path = self.fixture.root / "unrelated-confirmed-plan.md"
        plan_b_path.write_text(plan_b_source, encoding="utf-8")
        plan_b = confirm_plan(
            plan_b_source,
            map_plan(plan_b_source),
            self.fixture.artifacts,
            confirmed_by="owner:fixture",
            source_path=plan_b_path,
        )
        contracts = tuple(
            CheckContractSource(
                step_id=item.id,
                source=item.checks[0],
                check=CheckDefinition(
                    check_id=f"check.unrelated.{item.id.lower()}",
                    command=("python", "-c", "print('CHECKS=1 passed')"),
                    success_pattern=r"CHECKS=[1-9][0-9]* passed",
                ),
            )
            for item in plan_b.mapping.dispatchable_items
        )
        contract_b = confirm_check_contracts(
            self.fixture.artifacts,
            plan_b.artifact_digest,
            contracts,
            confirmed_by="owner:fixture",
        )
        switched_request = replace(
            request,
            plan_digest=plan_b.artifact_digest,
            execution_revision=plan_b.execution_revision,
            check_contract_digest=contract_b,
            step_id=plan_b.mapping.dispatchable_items[0].id,
            next_step_id=plan_b.mapping.dispatchable_items[1].id,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with self.assertRaisesRegex(RunnerBlockedError, "bound to this run"):
            runner.run_step(switched_request)

        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "ready")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(services.review_count, 0)

    def test_concurrent_first_requests_cannot_switch_run_plan_before_dispatch(
        self,
    ) -> None:
        """The plan binding is rechecked if another runner starts the run."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        plan_b_source = acceptance_fixtures._PLAN.replace(
            "Keep source order.",
            "Use a separate confirmed acceptance criterion.",
            1,
        )
        plan_b_path = self.fixture.root / "concurrent-confirmed-plan.md"
        plan_b_path.write_text(plan_b_source, encoding="utf-8")
        plan_b = confirm_plan(
            plan_b_source,
            map_plan(plan_b_source),
            self.fixture.artifacts,
            confirmed_by="owner:fixture",
            source_path=plan_b_path,
        )
        contracts = tuple(
            CheckContractSource(
                step_id=item.id,
                source=item.checks[0],
                check=CheckDefinition(
                    check_id=f"check.concurrent.{item.id.lower()}",
                    command=("python", "-c", "print('CHECKS=1 passed')"),
                    success_pattern=r"CHECKS=[1-9][0-9]* passed",
                ),
            )
            for item in plan_b.mapping.dispatchable_items
        )
        contract_b = confirm_check_contracts(
            self.fixture.artifacts,
            plan_b.artifact_digest,
            contracts,
            confirmed_by="owner:fixture",
        )
        services_b = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request_b = replace(
            self._request(services_b),
            plan_digest=plan_b.artifact_digest,
            execution_revision=plan_b.execution_revision,
            check_contract_digest=contract_b,
            step_id=plan_b.mapping.dispatchable_items[0].id,
            next_step_id=plan_b.mapping.dispatchable_items[1].id,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        competing_runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services_b,
            self.gate,
        )
        original_validate = Runner._validate_step_request

        def validate_both_before_either_starts(
            instance: Runner,
            candidate_request: StepRunRequest,
        ) -> tuple[bool, frozenset[str], frozenset[str], runner_module.ConfirmedPlan]:
            if instance is runner:
                first_validation = original_validate(instance, candidate_request)
                competing_validation = original_validate(
                    competing_runner,
                    request_b,
                )
                competing_runner._ensure_run_started(
                    request_b,
                    competing_validation[3],
                )
                return first_validation
            return original_validate(instance, candidate_request)

        with (
            patch.object(
                Runner,
                "_validate_step_request",
                validate_both_before_either_starts,
            ),
            self.assertRaisesRegex(RunnerBlockedError, "bound to this run"),
        ):
            runner.run_step(request)

        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "ready")
        for current_services in (services, services_b):
            self.assertEqual(current_services.implementation_count, 0)
            self.assertEqual(current_services.self_review_count, 0)
            self.assertEqual(current_services.check_count, 0)
            self.assertEqual(current_services.review_count, 0)

    def test_ready_run_without_a_plan_binding_fails_closed(self) -> None:
        """A legacy empty run cannot silently adopt its caller's plan."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = replace(
            self._request(services),
            run_id="runner-stage-unbound-ready-run",
        )
        self.fixture.state.transition(
            request.run_id,
            expected_version=0,
            stage="ready",
            command_id="legacy-run-start-without-plan-binding",
            actor=self.policy.runner_id,
            event_type="run_started",
        )

        with self.assertRaisesRegex(RunnerBlockedError, "no unique confirmed-plan"):
            self._execute(request, services)

        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "ready")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(services.review_count, 0)

    def test_provider_quota_failure_is_retained_in_checkpoint(self) -> None:
        """Bounded provider metadata survives without retaining raw exception text."""
        private_message = "quota exhausted for customer@example.invalid"
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(
                fail_first_check=False,
                operation_failure=_QuotaError(private_message),
            )

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["failure_category"], "provider_quota_or_rate_limit")
        self.assertEqual(checkpoint["failure_type"], "_QuotaError")
        self.assertEqual(checkpoint["failure_code"], "quota_exceeded")
        self.assertEqual(checkpoint["provider_status"], 429)
        self.assertEqual(checkpoint["output_state"], "partial")
        self.assertNotIn(private_message, str(checkpoint))
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_provider_timeout_is_retained_in_checkpoint(self) -> None:
        """Timeout classification survives without persisting exception text."""
        private_message = "private provider endpoint timed out"
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(
                fail_first_check=False,
                operation_failure=TimeoutError(private_message),
            )

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["failure_category"], "timeout")
        self.assertEqual(checkpoint["failure_type"], "TimeoutError")
        self.assertEqual(checkpoint["output_state"], "unknown")
        self.assertNotIn(private_message, str(checkpoint))

    def test_malformed_provider_output_is_retained_in_checkpoint(self) -> None:
        """Malformed response classification is available after process exit."""
        private_message = "malformed response included private payload"
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(
                fail_first_check=False,
                operation_failure=_MalformedOutputError(private_message),
            )

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["failure_category"], "malformed_provider_output")
        self.assertEqual(checkpoint["failure_type"], "_MalformedOutputError")
        self.assertEqual(checkpoint["failure_code"], "invalid_json")
        self.assertEqual(checkpoint["output_state"], "malformed")
        self.assertNotIn(private_message, str(checkpoint))

    def test_stale_self_review_persists_a_held_checkpoint(self) -> None:
        """A review of another candidate cannot advance into test execution."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            stale_self_review=True,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        with self.assertRaises(ReconciliationRequired) as raised:
            runner.run_step(self._request(services))

        self.assertTrue(raised.exception.checkpoint_digest)
        self.fixture.artifacts.verify(raised.exception.checkpoint_digest)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")
        event_types = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertNotIn("evaluation_started", event_types)
        self.assertNotIn("step_accepted_pass", event_types)
        self.assertEqual(services.check_count, 0)

    def test_stale_coder_handback_is_held_before_self_review(self) -> None:
        """A handback from another implementation attempt cannot advance."""
        with self.assertRaises(ReconciliationRequired):
            self._run(stale_coder_handback=True)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("coder_attempt_started", events)
        self.assertNotIn("coder_handback", events)
        self.assertNotIn("self_review_clear", events)
        self.assertNotIn("evaluation_started", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_stale_plan_revision_is_rejected_before_implementation(self) -> None:
        """An obsolete request cannot launch a coder before plan validation."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        request = replace(self._request(services), execution_revision="stale-revision")

        with self.assertRaises(RunnerBlockedError):
            runner._validate_step_request(request)

        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
            ("run_started",),
        )

    def test_out_of_order_step_is_rejected_before_implementation(self) -> None:
        """A later plan step cannot launch before the source-ordered prefix."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        request = replace(self._request(services), step_id=self.fixture.items[1].id)

        with self.assertRaises(RunnerBlockedError):
            runner._validate_step_request(request)

        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
            ("run_started",),
        )

    def test_wrong_evaluation_workspace_blocks_before_checks(self) -> None:
        """A prepared evaluation for another workspace cannot launch checks."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        prepare_evaluation = services.prepare_evaluation

        def prepare_wrong_workspace(
            run_request: StepRunRequest,
            handback: CoderHandback,
            policy: AcceptancePolicy,
        ) -> EvaluationBinding:
            binding = prepare_evaluation(run_request, handback, policy)
            return replace(binding, workspace_identity_digest="f" * 64)

        services.prepare_evaluation = prepare_wrong_workspace
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with self._test_authorities(), self.assertRaises(ReconciliationRequired):
            runner.run_step(request)

        self.assertEqual(services.check_count, 0)
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertNotIn("checks_passed", events)
        self.assertNotIn("evaluation_started", events)

    def test_candidate_mutated_during_evaluation_preparation_blocks_checks(
        self,
    ) -> None:
        """Candidate drift in preparation is caught before the test role starts."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        prepare_evaluation = services.prepare_evaluation

        def mutate_during_preparation(
            run_request: StepRunRequest,
            handback: CoderHandback,
            policy: AcceptancePolicy,
        ) -> EvaluationBinding:
            binding = prepare_evaluation(run_request, handback, policy)
            candidate_path = self.fixture.workspace.identity.root.path / "candidate.py"
            candidate_path.write_text("VALUE = 9\n", encoding="utf-8")
            return binding

        services.prepare_evaluation = mutate_during_preparation
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(services.check_count, 0)
        self.assertEqual(checkpoint["failure_type"], "RunnerBlockedError")
        self.assertNotIn("checks_passed", events)
        self.assertNotIn("evaluation_started", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_next_step_rejects_reused_coder_session(self) -> None:
        """A reused native ID blocks before the implementation role starts."""
        _, first_services = self._run(fail_first_check=False)
        final_item = self.fixture.items[1]
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=final_item.id,
                evaluation_id="runner-reused-coder-session",
            ),
            self.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = first_services.handover_scope
        next_services.coder_session_id = first_services.coder_session_id
        request = replace(
            self._request(next_services),
            step_id=final_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(next_services.session_preflight_count, 1)
        self.assertEqual(next_services.implementation_count, 0)
        self.assertEqual(next_services.self_review_count, 0)
        self.assertEqual(next_services.check_count, 0)
        self.assertEqual(next_services.acceptance_count, 0)
        self.assertEqual(
            checkpoint["coder_session_id"], first_services.coder_session_id
        )
        self.assertEqual(checkpoint["failure_code"], "reused_coder_session")
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_next_step_candidate_drift_blocks_before_coder_preflight(self) -> None:
        """Accepted-prefix drift is held before the next coder is selected."""
        _, prior_services = self._run(fail_first_check=False)
        next_item = self.fixture.items[1]
        next_policy = self.fixture._policy(next_item)
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id="runner-drifted-accepted-prefix",
                policy_digest=next_policy.digest,
            ),
            next_policy,
            fail_first_check=False,
        )
        next_services.coder_scope = prior_services.handover_scope
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        accepted_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "step_accepted_pass"
        )
        candidate_path = self.fixture.workspace.identity.root.path / "candidate.py"
        candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            next_policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(next_services.session_preflight_count, 0)
        self.assertEqual(next_services.implementation_count, 0)
        self.assertEqual(next_services.self_review_count, 0)
        self.assertEqual(next_services.check_count, 0)
        self.assertEqual(next_services.review_count, 0)
        self.assertEqual(
            checkpoint["candidate_digest"], prior_services.current_candidate.digest
        )
        self.assertIn(accepted_event.evidence[0], checkpoint["evidence_references"])
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_next_step_preflight_drift_blocks_before_implementation(self) -> None:
        """Coder preflight mutations are fenced before the implementation turn."""
        _, prior_services = self._run(fail_first_check=False)
        next_item = self.fixture.items[1]
        next_policy = self.fixture._policy(next_item)
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id="runner-preflight-drifted-accepted-prefix",
                policy_digest=next_policy.digest,
            ),
            next_policy,
            fail_first_check=False,
        )
        next_services.coder_scope = prior_services.handover_scope
        original_preflight = next_services.prepare_implementation_session

        def mutate_during_implementation_preflight(
            instance: _SyntheticServices,
            request: StepRunRequest,
            attempt_id: str,
        ) -> SessionEvidence:
            selected = original_preflight(request, attempt_id)
            candidate_path = (
                instance.fixture.workspace.identity.root.path / "candidate.py"
            )
            candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
            return selected

        next_services.prepare_implementation_session = MethodType(
            mutate_during_implementation_preflight,
            next_services,
        )
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        accepted_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "step_accepted_pass"
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            next_policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(next_services.session_preflight_count, 1)
        self.assertEqual(next_services.implementation_count, 0)
        self.assertEqual(next_services.self_review_count, 0)
        self.assertEqual(next_services.check_count, 0)
        self.assertEqual(
            checkpoint["candidate_digest"],
            prior_services.current_candidate.digest,
        )
        self.assertIn(accepted_event.evidence[0], checkpoint["evidence_references"])
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_next_step_rejects_reused_reviewer_session_before_review(self) -> None:
        """A later step cannot reuse any reviewer session from the run history."""
        _, prior_services = self._run(fail_first_check=False)
        next_item = self.fixture.items[1]
        next_policy = self.fixture._policy(next_item)
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id="runner-reused-reviewer-session-evaluation",
                policy_digest=next_policy.digest,
            ),
            next_policy,
            fail_first_check=False,
            reuse_reviewer_session=True,
        )
        next_services.first_reviewer_session_id = prior_services.reviewer_session_ids[0]
        next_services.check_count = 1
        next_services.coder_scope = prior_services.handover_scope
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
            max_review_attempts=3,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            next_policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(
            checkpoint["reviewer_session_id"],
            prior_services.reviewer_session_ids[0],
            checkpoint,
        )
        self.assertEqual(next_services.reviewer_preflight_count, 1)
        self.assertEqual(next_services.review_count, 0)

    def test_next_step_rejects_prior_coder_session_as_reviewer(self) -> None:
        """A prior step's coder identity is excluded from reviewer preflight."""
        _, prior_services = self._run(fail_first_check=False)
        next_item = self.fixture.items[1]
        next_policy = self.fixture._policy(next_item)
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id="runner-prior-coder-reviewer-evaluation",
                policy_digest=next_policy.digest,
            ),
            next_policy,
            fail_first_check=False,
            reuse_reviewer_session=True,
        )
        next_services.first_reviewer_session_id = prior_services.coder_session_id
        next_services.check_count = 1
        next_services.coder_scope = prior_services.handover_scope
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            next_policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(
            checkpoint["reviewer_session_id"], prior_services.coder_session_id
        )
        self.assertEqual(next_services.reviewer_preflight_count, 1)
        self.assertEqual(next_services.review_count, 0)
        self.assertEqual(next_services.acceptance_count, 0)

    def _assert_prior_coder_reviewer_phase_is_rejected(self, phase: str) -> None:
        """Assert run-wide coder identity is excluded at a selected review phase."""
        _, prior_services = self._run(fail_first_check=False)
        next_item = self.fixture.items[1]
        next_policy = self.fixture._policy(next_item)
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id=f"runner-prior-coder-{phase}-reviewer-evaluation",
                policy_digest=next_policy.digest,
            ),
            next_policy,
            fail_first_check=False,
            review_finding_first=True,
            dispute_first_finding=True,
        )
        next_services.check_count = 1
        next_services.coder_scope = prior_services.handover_scope
        prior_coder_id = prior_services.coder_session_id
        phase_ids = (
            [str(uuid.uuid4()), prior_coder_id, str(uuid.uuid4())]
            if phase == "dispute"
            else [str(uuid.uuid4()), str(uuid.uuid4()), prior_coder_id]
        )

        def prepare_session_in_sequence(
            instance: _SyntheticServices,
            request: StepRunRequest,
            attempt_id: str,
            excluded_session_ids: frozenset[str],
        ) -> SessionEvidence:
            del request, excluded_session_ids
            index = instance.reviewer_preflight_count
            instance.reviewer_preflight_count += 1
            instance.reviewer_session_count += 1
            session_id = phase_ids[min(index, len(phase_ids) - 1)]
            instance.reviewer_session_ids.append(session_id)
            evidence = instance.fixture.artifacts.publish(
                f"reviewer-preflight:{attempt_id}:{session_id}".encode()
            )
            return SessionEvidence(
                native_session_id=session_id,
                scope=instance._scope(instance.policy.reviewer_profile_id),
                verified=True,
                source="fixture",
                evidence_reference=evidence,
            )

        next_services.prepare_reviewer_session = MethodType(
            prepare_session_in_sequence, next_services
        )
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
            max_review_attempts=3,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            next_policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(
            checkpoint["reviewer_session_id"],
            prior_coder_id,
            checkpoint,
        )
        self.assertEqual(
            next_services.reviewer_preflight_count, phase_ids.index(prior_coder_id) + 1
        )
        self.assertEqual(next_services.review_count, 1)
        self.assertEqual(
            next_services.dispute_review_count,
            0 if phase == "dispute" else 1,
        )

    def test_prior_coder_session_is_excluded_from_dispute_reviewer(self) -> None:
        """A prior coder cannot assess a later coder's finding dispute."""
        self._assert_prior_coder_reviewer_phase_is_rejected("dispute")

    def test_prior_coder_session_is_excluded_from_followup_reviewer(self) -> None:
        """A prior coder cannot perform a later dispute's clean follow-up review."""
        self._assert_prior_coder_reviewer_phase_is_rejected("followup")

    def test_dispute_runs_independent_review_and_fresh_clean_followup(self) -> None:
        """A coder dispute is independently assessed before a new clean review."""
        result, services = self._run(
            dispute_first_finding=True,
            review_finding_first=True,
            fail_first_check=False,
            max_review_attempts=3,
        )

        event_types = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(result.review_count, 3)
        self.assertEqual(services.review_count, 2)
        self.assertEqual(services.dispute_review_count, 1)
        self.assertLess(
            event_types.index("coder_dispute_submitted"),
            event_types.index("dispute_review_recorded"),
        )
        self.assertLess(
            event_types.index("dispute_review_recorded"),
            event_types.index(
                "review_recorded", event_types.index("review_recorded") + 1
            ),
        )
        self.assertEqual(result.review.envelope.verdict, "PASS")
        self.assertEqual(
            result.review.envelope.prior_dispositions[0].status,
            "dismissed",
        )

    def test_candidate_drift_during_dispute_blocks_before_followup_review(self) -> None:
        """A dispute reviewer cannot pass a changed candidate to follow-up."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            review_finding_first=True,
            dispute_first_finding=True,
        )
        request = replace(self._request(services), max_review_attempts=3)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        def mutate_during_dispute_review(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            binding: EvaluationBinding,
            origin_review: VerifiedReview,
            disputes: tuple[CoderFindingDispute, ...],
            reviewer_session: SessionEvidence,
            attempt_id: str,
        ) -> tuple[FindingDispositionEvidence, ...]:
            del run_request, handback, binding
            instance.dispute_review_count += 1
            candidate_path = (
                instance.fixture.workspace.identity.root.path / "candidate.py"
            )
            candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
            assessment_binding = replace(
                origin_review.envelope.binding,
                attempt_id=attempt_id,
                reviewer_session_id=reviewer_session.native_session_id,
            )
            return tuple(
                FindingDispositionEvidence(
                    finding_id=dispute.finding_id,
                    status="dismissed",
                    origin_review_digest=dispute.origin_review_digest,
                    binding=assessment_binding,
                    rationale="Candidate mutation regression probe.",
                    supporting_evidence_reference=instance.fixture.artifacts.publish(
                        f"mutated-dispute:{attempt_id}:{dispute.finding_id}".encode()
                    ),
                    received_at=acceptance_fixtures._timestamp(),
                )
                for dispute in disputes
            )

        services.dispute_review = MethodType(mutate_during_dispute_review, services)

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = self.fixture.state.audit_events(self.run_id)
        event_types = tuple(event.event_type for event in events)
        submission_event = next(
            event for event in events if event.event_type == "coder_dispute_submitted"
        )
        submission = json.loads(
            self.fixture.artifacts.read(submission_event.evidence[0])
        )
        submitted_dispute = submission["disputes"][0]
        self.assertEqual(services.dispute_review_count, 1)
        self.assertEqual(services.review_count, 1)
        self.assertEqual(event_types.count("review_recorded"), 1)
        self.assertNotIn("dispute_review_recorded", event_types)
        self.assertNotIn("step_accepted_pass", event_types)
        self.assertEqual(checkpoint["finding_ids"], [submitted_dispute["finding_id"]])
        self.assertIn(submission_event.evidence[0], checkpoint["evidence_references"])
        self.assertIn(
            submitted_dispute["evidence_reference"],
            checkpoint["evidence_references"],
        )
        self.assertIn(
            "reconcile before publishing dispositions",
            checkpoint["reason"],
        )

    def test_candidate_drift_during_normal_reviewer_preflight_blocks_turn(self) -> None:
        """Normal review cannot start after its session preflight changes files."""
        services, _, event_types = self._run_with_reviewer_preflight_candidate_drift(
            "normal"
        )

        self.assertEqual(services.review_count, 0)
        self.assertNotIn("review_recorded", event_types)
        self.assertNotIn("step_accepted_pass", event_types)

    def test_candidate_drift_during_dispute_preflight_blocks_turn(self) -> None:
        """Dispute assessment cannot start after reviewer preflight changes files."""
        services, _, event_types = self._run_with_reviewer_preflight_candidate_drift(
            "dispute"
        )

        self.assertEqual(services.review_count, 1)
        self.assertEqual(services.dispute_review_count, 0)
        self.assertIn("coder_dispute_submitted", event_types)
        self.assertNotIn("dispute_review_recorded", event_types)
        self.assertEqual(event_types.count("review_recorded"), 1)

    def test_candidate_drift_during_followup_preflight_blocks_turn(self) -> None:
        """Clean follow-up review cannot start after preflight changes files."""
        services, checkpoint, event_types = (
            self._run_with_reviewer_preflight_candidate_drift("followup")
        )

        self.assertEqual(services.review_count, 1)
        self.assertEqual(services.dispute_review_count, 1)
        self.assertEqual(event_types.count("review_recorded"), 1)
        self.assertEqual(event_types.count("dispute_review_recorded"), 1)
        self.assertEqual(len(checkpoint["finding_ids"]), 1)
        self.assertTrue(checkpoint["evidence_references"])

    def test_repeated_open_dispute_pauses_at_no_progress_state(self) -> None:
        """An unresolved repeated finding pauses before a second dispute cycle."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            review_finding_attempts=frozenset({1, 2}),
        )
        origin_review_digest: str | None = None

        def always_dispute(
            instance: _SyntheticServices,
            request: StepRunRequest,
            binding: EvaluationBinding,
            checks: CheckHandback,
            review: VerifiedReview,
        ) -> AcceptanceEvidence:
            del request, binding, checks
            nonlocal origin_review_digest
            finding = review.envelope.findings[0]
            if origin_review_digest is None:
                origin_review_digest = review.digest
            evidence = instance.fixture.artifacts.publish(
                f"repeated-dispute:{review.digest}:{finding.finding_id}".encode()
            )
            return AcceptanceEvidence(
                action="dispute",
                actor=review.envelope.binding.coder_session_id,
                disputes=(
                    CoderFindingDispute(
                        finding_id=finding.finding_id,
                        origin_review_digest=origin_review_digest,
                        rationale="The unchanged finding is disputed for this probe.",
                        evidence_reference=evidence,
                    ),
                ),
            )

        def leave_dispute_open(
            instance: _SyntheticServices,
            request: StepRunRequest,
            handback: CoderHandback,
            binding: EvaluationBinding,
            origin_review: VerifiedReview,
            disputes: tuple[CoderFindingDispute, ...],
            reviewer_session: SessionEvidence,
            attempt_id: str,
        ) -> tuple[FindingDispositionEvidence, ...]:
            del request, handback, binding
            instance.dispute_review_count += 1
            evidence_binding = replace(
                origin_review.envelope.binding,
                attempt_id=attempt_id,
                reviewer_session_id=reviewer_session.native_session_id,
            )
            return tuple(
                FindingDispositionEvidence(
                    finding_id=dispute.finding_id,
                    status="open",
                    origin_review_digest=dispute.origin_review_digest,
                    binding=evidence_binding,
                    rationale="The independent review leaves the finding open.",
                    supporting_evidence_reference=instance.fixture.artifacts.publish(
                        f"open-dispute:{attempt_id}:{dispute.finding_id}".encode()
                    ),
                    received_at=acceptance_fixtures._timestamp(),
                )
                for dispute in disputes
            )

        services.acceptance_evidence = MethodType(always_dispute, services)
        services.dispute_review = MethodType(leave_dispute_open, services)
        request = replace(self._request(services), max_review_attempts=6)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn(
            "Repeated no-progress independent review state", checkpoint["reason"]
        )
        self.assertEqual(checkpoint["finding_ids"], ["review-issue-1"])
        self.assertEqual(services.review_count, 2)
        self.assertEqual(services.dispute_review_count, 1)
        dispute_events = [
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "dispute_review_recorded"
        ]
        submission_events = [
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "coder_dispute_submitted"
        ]
        self.assertEqual(events.count("dispute_review_recorded"), 1)
        self.assertIn(dispute_events[0].evidence[0], checkpoint["evidence_references"])
        self.assertEqual(len(submission_events), 2)
        self.assertIn(
            submission_events[-1].evidence[0], checkpoint["evidence_references"]
        )
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage, "waiting_for_owner"
        )

    def test_dispute_reviewer_session_is_excluded_from_later_plan_steps(self) -> None:
        """A dismissal reviewer identity remains reserved across the whole run."""
        result, first_services = self._run(
            dispute_first_finding=True,
            review_finding_first=True,
            fail_first_check=False,
            max_review_attempts=3,
        )
        next_item = self.fixture.items[1]
        next_policy = self.fixture._policy(next_item)
        dispute_reviewer_id = result.review.envelope.prior_dispositions[
            0
        ].reviewer_session_id
        next_services = _SyntheticServices(
            self.fixture,
            replace(
                self.binding_template,
                step_id=next_item.id,
                evaluation_id="runner-reused-dispute-reviewer-evaluation",
                policy_digest=next_policy.digest,
            ),
            next_policy,
            fail_first_check=False,
            reuse_reviewer_session=True,
        )
        next_services.first_reviewer_session_id = dispute_reviewer_id
        next_services.check_count = 1
        next_services.coder_scope = first_services.handover_scope
        request = replace(
            self._request(next_services),
            step_id=next_item.id,
            next_step_id=None,
            handover_scope=None,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            next_policy,
            next_services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["reviewer_session_id"], dispute_reviewer_id)
        self.assertEqual(next_services.review_count, 0)

    def test_review_limit_requires_room_for_dispute_and_followup(self) -> None:
        """A dispute cannot consume a review budget without its clean follow-up."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            dispute_first_finding=True,
            review_finding_first=True,
            fail_first_check=False,
        )
        request = replace(self._request(services), max_review_attempts=2)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired),
        ):
            runner.run_step(request)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("coder_dispute_submitted", events)
        self.assertNotIn("dispute_review_recorded", events)
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "waiting_for_owner",
        )
        self.assertEqual(services.dispute_review_count, 0)

    def test_exact_fix_preflight_blocks_before_repair_turn(self) -> None:
        """A mismatched saved coder session is rejected before repair runs."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=True,
            wrong_fix_preflight=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with self._test_authorities(), self.assertRaises(ReconciliationRequired):
            runner.run_step(request)

        self.assertEqual(services.continuation_preflight_count, 1)
        self.assertEqual(services.repair_count, 0)

    def test_fix_preflight_candidate_drift_blocks_before_repair_turn(self) -> None:
        """A changed candidate cannot reach the same-session repair turn."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        original_preflight = services.prepare_coder_continuation

        def mutate_during_fix_preflight(
            instance: _SyntheticServices,
            run_request: StepRunRequest,
            handback: CoderHandback,
            phase: str,
            attempt_id: str,
        ) -> SessionEvidence:
            selected = original_preflight(
                run_request,
                handback,
                phase,
                attempt_id,
            )
            if phase == "fix":
                candidate_path = (
                    instance.fixture.workspace.identity.root.path / "candidate.py"
                )
                candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
            return selected

        services.prepare_coder_continuation = MethodType(
            mutate_during_fix_preflight,
            services,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(services.repair_count, 0)
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "blocked",
        )
        self.assertEqual(
            checkpoint["candidate_digest"], services.current_candidate.digest
        )
        self.assertIn("required-checks-failed", checkpoint["finding_ids"])
        self.assertTrue(checkpoint["repair_context"])
        self.assertIsNotNone(checkpoint["repair_context_reference"])

    def test_exact_handover_preflight_blocks_before_handover_turn(self) -> None:
        """A mismatched continuation checkpoint cannot run handover output."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            wrong_handover_preflight=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with self._test_authorities(), self.assertRaises(ReconciliationRequired):
            runner.run_step(request)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("step_accepted_pass", events)
        self.assertEqual(services.handover_count, 0)

    def test_handover_preflight_candidate_drift_blocks_before_turn(self) -> None:
        """Candidate drift during continuation preflight prevents handover."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        original_preflight = services.prepare_coder_continuation

        def mutate_during_handover_preflight(
            instance: _SyntheticServices,
            request: StepRunRequest,
            handback: CoderHandback,
            phase: str,
            attempt_id: str,
        ) -> SessionEvidence:
            selected = original_preflight(request, handback, phase, attempt_id)
            if phase == "handover":
                candidate_path = (
                    instance.fixture.workspace.identity.root.path / "candidate.py"
                )
                candidate_path.write_text("VALUE = 999\n", encoding="utf-8")
            return selected

        services.prepare_coder_continuation = MethodType(
            mutate_during_handover_preflight,
            services,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("step_accepted_pass", events)
        self.assertNotIn("handover_confirmed", events)
        self.assertEqual(services.handover_count, 0)
        self.assertEqual(
            checkpoint["candidate_digest"], services.current_candidate.digest
        )

    def test_repeated_failed_candidate_pauses_before_another_repair(self) -> None:
        """An unchanged candidate and check failure escalates without looping."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
            fail_check_numbers=frozenset({1, 2, 3}),
        )
        request = replace(self._request(services), max_fix_attempts=4)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(services.repair_count, 2)
        self.assertEqual(services.check_count, 3)
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "waiting_for_owner",
        )
        self.assertEqual(checkpoint["finding_ids"], ["required-checks-failed"])
        self.assertIn(
            "Required cumulative checks failed",
            " ".join(checkpoint["repair_context"]),
        )

    def test_repeated_review_finding_pauses_before_another_repair(self) -> None:
        """An unchanged candidate and repeated review finding escalates."""
        path = self.fixture.workspace.identity.root.path / "candidate.py"
        path.write_text("VALUE = 2\n", encoding="utf-8")
        self.fixture.candidate = seal_candidate(
            self.fixture.artifacts,
            self.fixture.workspace,
            included_paths=("candidate.py",),
            authorized_uses=("review", "test"),
        )
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            review_finding_attempts=frozenset({1, 2}),
            reject_findings=True,
            fail_first_check=False,
        )
        services.current_candidate = self.fixture.candidate
        request = replace(self._request(services), max_fix_attempts=4)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(services.review_count, 2)
        self.assertEqual(services.repair_count, 1)
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "waiting_for_owner",
        )
        self.assertIn("review-issue-1", checkpoint["finding_ids"])
        self.assertTrue(
            any(
                "Owner rejection rationale" in item
                for item in checkpoint["repair_context"]
            )
        )

    def test_rejection_merges_earlier_checks_and_new_check_feedback(self) -> None:
        """Owner and review context survives a later failed check and repair."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            reject_first_acceptance=True,
            review_finding_first=True,
            fail_first_check=False,
            fail_check_numbers=frozenset({1, 3}),
        )
        request = replace(self._request(services), max_fix_attempts=3)
        result = self._execute(request, services)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(result.repair_count, 3)
        self.assertGreaterEqual(len(services.repair_contexts), 3)
        for finding_ids, context in zip(
            services.repair_finding_ids[1:],
            services.repair_contexts[1:],
            strict=True,
        ):
            joined = "\n".join(context)
            self.assertIn("required-checks-failed", finding_ids)
            self.assertIn("review-issue-1", joined)
            self.assertIn("Owner rejection rationale:", joined)
            self.assertIn("Owner repair feedback:", joined)

    def test_wrong_preflight_session_scope_blocks_before_implementation(self) -> None:
        """An unverified preflight scope cannot reach the coding role."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        prepare_session = services.prepare_implementation_session

        def prepare_wrong_scope(
            run_request: StepRunRequest,
            attempt_id: str,
        ) -> SessionEvidence:
            del run_request
            selection = prepare_session(request, attempt_id)
            return replace(selection, scope=services._scope("wrong-coder"))

        services.prepare_implementation_session = prepare_wrong_scope
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(services.session_preflight_count, 1)
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(
            checkpoint["failure_code"], "malformed_coder_session_preflight"
        )
        self.assertEqual(checkpoint["output_state"], "malformed")

    def test_missing_implementation_handback_retains_preflight_identity(self) -> None:
        """An uncertain implementation result retains its selected session ID."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        def missing_implementation(
            run_request: StepRunRequest,
            attempt_id: str,
            session: SessionEvidence,
        ) -> CoderHandback:
            del run_request, attempt_id, session
            return None  # type: ignore[return-value]

        services.implement = missing_implementation
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["coder_session_id"], services.coder_session_id)
        self.assertEqual(checkpoint["failure_category"], "missing_provider_output")
        self.assertEqual(checkpoint["output_state"], "not_returned")
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)

    def test_role_scope_must_match_the_managed_workspace(self) -> None:
        """Coder and handover scopes cannot point away from the sealed worktree."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
        )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        request = self._request(services)
        wrong_scope = replace(request.coder_scope, workspace_identity="0" * 64)
        request = replace(request, coder_scope=wrong_scope)

        with self.assertRaises(RunnerBlockedError):
            runner._validate_step_request(request)

        self.assertEqual(services.implementation_count, 0)

    def test_missing_self_review_blocks_before_test_execution(self) -> None:
        """A missing self-review handback cannot enter cumulative checks."""
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(missing_self_review=True)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["failure_category"], "missing_provider_output")
        self.assertEqual(checkpoint["failure_code"], "not_returned_self_review")
        self.assertEqual(checkpoint["output_state"], "not_returned")
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("coder_handback", events)
        self.assertNotIn("self_review_clear", events)
        self.assertNotIn("checks_passed", events)
        self.assertNotIn("evaluation_started", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_malformed_self_review_is_classified_in_checkpoint(self) -> None:
        """A wrong-type self-review handback is explicitly marked malformed."""
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(malformed_self_review=True)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["failure_category"], "malformed_provider_output")
        self.assertEqual(checkpoint["failure_code"], "malformed_self_review")
        self.assertEqual(checkpoint["output_state"], "malformed")
        self.assertEqual(checkpoint["failure_type"], "ProviderOutputError")

    def test_incomplete_self_review_blocks_before_test_execution(self) -> None:
        """Malformed evidence in a self-review handback is retained as blocked."""
        with self.assertRaises(ReconciliationRequired):
            self._run(incomplete_self_review=True)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertNotIn("self_review_clear", events)
        self.assertNotIn("checks_passed", events)
        self.assertNotIn("evaluation_started", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_blocked_self_review_waits_for_owner_with_findings_retained(self) -> None:
        """A coder-blocked self-review preserves its finding and awaits Owner."""
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(blocked_self_review=True)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(checkpoint["finding_ids"], ["self-review-blocked"])
        self.assertEqual(
            self.fixture.state.get_state(self.run_id).stage,
            "waiting_for_owner",
        )
        self.assertNotIn("checks_passed", events)
        self.assertNotIn("evaluation_started", events)

    def test_repair_limit_raises_after_persisting_checkpoint(self) -> None:
        """Reaching the configured repair bound stops instead of continuing."""
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(self_review_findings_first=True, max_fix_attempts=1)

        self.fixture.artifacts.verify(raised.exception.checkpoint_digest)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(events.count("coder_attempt_started"), 2)
        self.assertNotIn("step_accepted_pass", events)

    def test_repair_timeout_checkpoint_retains_context_and_reference(self) -> None:
        """A timed-out repair retains exact findings and feedback for recovery."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        def repair_timeout(
            run_request: StepRunRequest,
            handback: CoderHandback,
            finding_ids: tuple[str, ...],
            repair_context: tuple[str, ...],
            session: SessionEvidence,
            attempt_id: str,
        ) -> CoderHandback:
            del run_request, handback, finding_ids, repair_context, session, attempt_id
            raise TimeoutError("private repair timeout")

        services.repair = repair_timeout
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        context_reference = checkpoint["repair_context_reference"]
        context_record = json.loads(self.fixture.artifacts.read(context_reference))
        self.assertEqual(checkpoint["finding_ids"], ["required-checks-failed"])
        self.assertEqual(checkpoint["repair_context"], context_record["repair_context"])
        self.assertIn(
            "Required cumulative checks failed; inspect their retained output.",
            checkpoint["repair_context"],
        )
        self.assertIn(context_reference, checkpoint["evidence_references"])
        self.assertEqual(context_record["finding_ids"], checkpoint["finding_ids"])
        self.assertEqual(checkpoint["failure_category"], "timeout")
        self.assertNotIn("private repair timeout", json.dumps(checkpoint))

    def test_missing_repair_handback_checkpoint_retains_context(self) -> None:
        """A missing repair result does not erase its persisted instructions."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        def missing_repair(
            run_request: StepRunRequest,
            handback: CoderHandback,
            finding_ids: tuple[str, ...],
            repair_context: tuple[str, ...],
            session: SessionEvidence,
            attempt_id: str,
        ) -> CoderHandback:
            del run_request, handback, finding_ids, repair_context, session, attempt_id
            return None  # type: ignore[return-value]

        services.repair = missing_repair
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        context_reference = checkpoint["repair_context_reference"]
        context_record = json.loads(self.fixture.artifacts.read(context_reference))
        self.assertEqual(checkpoint["failure_category"], "missing_provider_output")
        self.assertEqual(checkpoint["output_state"], "not_returned")
        self.assertEqual(checkpoint["finding_ids"], ["required-checks-failed"])
        self.assertEqual(checkpoint["repair_context"], context_record["repair_context"])
        self.assertIn(context_reference, checkpoint["evidence_references"])

    def test_malformed_repair_handback_checkpoint_retains_context(self) -> None:
        """A malformed repair result retains its findings and context reference."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=True,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        def malformed_repair(
            run_request: StepRunRequest,
            handback: CoderHandback,
            finding_ids: tuple[str, ...],
            repair_context: tuple[str, ...],
            session: SessionEvidence,
            attempt_id: str,
        ) -> CoderHandback:
            del run_request, handback, finding_ids, repair_context, session, attempt_id
            return object()  # type: ignore[return-value]

        services.repair = malformed_repair
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        context_reference = checkpoint["repair_context_reference"]
        context_record = json.loads(self.fixture.artifacts.read(context_reference))
        self.assertEqual(checkpoint["failure_category"], "malformed_provider_output")
        self.assertEqual(checkpoint["output_state"], "malformed")
        self.assertEqual(checkpoint["finding_ids"], ["required-checks-failed"])
        self.assertEqual(checkpoint["repair_context"], context_record["repair_context"])
        self.assertIn(context_reference, checkpoint["evidence_references"])

    def test_repair_limit_checkpoint_retains_latest_context(self) -> None:
        """The latest failed-check context survives bounded repair exhaustion."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            fail_first_check=True,
        )
        request = replace(self._request(services), max_fix_attempts=1)
        run_checks = services.run_checks

        def always_fail_checks(
            run_request: StepRunRequest,
            handback: CoderHandback,
            binding: EvaluationBinding,
            attempt_id: str,
        ) -> CheckHandback:
            return replace(
                run_checks(run_request, handback, binding, attempt_id),
                passed=False,
            )

        services.run_checks = always_fail_checks
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        context_reference = checkpoint["repair_context_reference"]
        context_record = json.loads(self.fixture.artifacts.read(context_reference))
        self.assertEqual(services.repair_count, 1)
        self.assertEqual(checkpoint["finding_ids"], ["required-checks-failed"])
        self.assertEqual(checkpoint["repair_context"], context_record["repair_context"])
        self.assertIn(context_reference, checkpoint["evidence_references"])
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_review_limit_raises_after_persisting_checkpoint(self) -> None:
        """Reaching the review bound stops before another review is launched."""
        with self.assertRaises(ReconciliationRequired) as raised:
            self._run(
                reject_first_acceptance=True,
                fail_first_check=False,
                max_review_attempts=1,
            )

        self.fixture.artifacts.verify(raised.exception.checkpoint_digest)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")
        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(events.count("review_recorded"), 1)
        self.assertEqual(events.count("evaluation_started"), 1)
        self.assertIn("step_rejected", events)
        self.assertNotIn("step_accepted_pass", events)

    def test_candidate_mutation_during_self_review_blocks_before_tests(self) -> None:
        """Post-handback edits are caught before cumulative checks are launched."""
        with self.assertRaises(ReconciliationRequired):
            self._run(mutate_after_self_review=True)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertNotIn("checks_passed", events)
        self.assertNotIn("evaluation_started", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_missing_handover_receipt_preserves_acceptance_and_blocks(self) -> None:
        """A missing receipt retains the handover attempt and preflight lineage."""
        self._assert_handover_failure_checkpoint(
            missing_handover=True,
            expected_output_state="not_returned",
            expected_formats={"peach-handover-packet-1"},
        )

    def test_malformed_handover_receipt_retains_output_evidence(self) -> None:
        """A malformed receipt is retained with the exact failed handover."""
        self._assert_handover_failure_checkpoint(
            malformed_handover_receipt=True,
            expected_output_state="malformed",
            expected_formats={
                "peach-handover-packet-1",
                "peach-handover-receipt-1",
            },
        )

    def _assert_handover_failure_checkpoint(
        self,
        *,
        expected_output_state: str,
        expected_formats: set[str],
        missing_handover: bool = False,
        malformed_handover_receipt: bool = False,
    ) -> None:
        """Check a post-return handover failure keeps its exact recovery lineage."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            missing_handover=missing_handover,
            malformed_handover_receipt=malformed_handover_receipt,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            self.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events = self.fixture.state.audit_events(request.run_id)
        event_types = tuple(event.event_type for event in events)
        self.assertIn("step_accepted_pass", event_types)
        self.assertNotIn("handover_confirmed", event_types)
        self.assertEqual(self.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(len(services.handover_attempt_ids), 1)
        handover_attempt_id = services.handover_attempt_ids[0]
        coder_attempt_ids = [
            event.attempt_id
            for event in events
            if event.event_type == "coder_attempt_started"
        ]
        self.assertTrue(coder_attempt_ids)
        self.assertEqual(checkpoint["attempt_id"], handover_attempt_id)
        self.assertEqual(checkpoint["coder_attempt_id"], coder_attempt_ids[-1])
        self.assertNotEqual(checkpoint["attempt_id"], checkpoint["coder_attempt_id"])
        self.assertEqual(checkpoint["output_state"], expected_output_state)

        references = set(checkpoint["evidence_references"])
        if malformed_handover_receipt:
            self.assertIsNotNone(services.unavailable_handover_evidence_reference)
            self.assertNotIn(
                services.unavailable_handover_evidence_reference,
                references,
            )
        accepted_event = next(
            event for event in events if event.event_type == "step_accepted_pass"
        )
        self.assertTrue(set(accepted_event.evidence).issubset(references))
        preflights = []
        handover_formats = set()
        for reference in references:
            content = self.fixture.artifacts.read(reference)
            try:
                document = json.loads(content)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if not isinstance(document, dict):
                continue
            if document.get("format") == "peach-runner-session-preflight-1":
                preflights.append(document)
            if document.get("format") in {
                "peach-handover-packet-1",
                "peach-handover-receipt-1",
            }:
                handover_formats.add(document["format"])

        handover_preflights = [
            preflight
            for preflight in preflights
            if preflight.get("phase") == "handover"
        ]
        self.assertEqual(len(handover_preflights), 1)
        self.assertEqual(handover_preflights[0]["attempt_id"], handover_attempt_id)
        self.assertTrue(expected_formats.issubset(handover_formats))

    def test_handover_must_name_the_next_confirmed_plan_step(self) -> None:
        """A mismatched recipient step is rejected before implementation."""
        with self.assertRaises(RunnerBlockedError):
            self._run(wrong_handover_step=True)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(events, ("run_started",))
        self.assertNotIn("coder_attempt_started", events)
        self.assertNotIn("handover_confirmed", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "ready")

    def test_missing_independent_review_is_held_after_evaluation(self) -> None:
        """No review handback can be recorded or accepted as an empty PASS."""
        with self.assertRaises(ReconciliationRequired):
            self._run(missing_review=True)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("evaluation_started", events)
        self.assertNotIn("review_recorded", events)
        self.assertNotIn("step_accepted_pass", events)
        self.assertEqual(self.fixture.state.get_state(self.run_id).stage, "blocked")

    def test_owner_rejection_after_clean_review_repairs_and_rechecks(self) -> None:
        """Owner feedback after a clean review returns to same-session repair."""
        result, services = self._run(reject_first_acceptance=True)

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("step_rejected", events)
        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(result.repair_count, 2)
        self.assertEqual(result.review_count, 2)
        self.assertEqual(services.self_review_count, 3)
        self.assertEqual(services.check_count, 3)
        self.assertEqual(events.count("self_review_clear"), 3)
        self.assertEqual(events.count("evaluation_started"), 2)
        self.assertTrue(
            any(
                any("Owner repair feedback:" in item for item in context)
                for context in services.repair_contexts
            )
        )

    def test_owner_rejection_restart_retains_repair_context(self) -> None:
        """A restart at rejection retains the authenticated Owner feedback."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            reject_first_acceptance=True,
            review_finding_first=True,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        coder_attempt = runner._coder_attempt

        def stop_before_repair(
            mode_request: StepRunRequest,
            mode: str,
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
        ):
            if mode == "repair":
                raise ReconciliationRequired("stop after rejection", "0" * 64)
            return coder_attempt(
                mode_request,
                mode,
                previous,
                finding_ids,
                repair_context,
                prior_coder_session_ids=prior_coder_session_ids,
                prior_reviewer_session_ids=prior_reviewer_session_ids,
                accepted_candidate_digest=accepted_candidate_digest,
                accepted_candidate_evidence=accepted_candidate_evidence,
                repair_context_reference=repair_context_reference,
                prior_evidence_references=prior_evidence_references,
                expected_session_id=expected_session_id,
                allow_coder_scope_change=allow_coder_scope_change,
            )

        runner._coder_attempt = stop_before_repair
        with self._test_authorities(), self.assertRaises(ReconciliationRequired):
            runner.run_step(request)
        runner._coder_attempt = coder_attempt

        event_types = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("step_rejected", event_types)
        self.assertIn("repair_context_saved", event_types)
        repair_event = next(
            event
            for event in reversed(self.fixture.state.audit_events(self.run_id))
            if event.event_type == "repair_context_saved"
        )
        repair_record = json.loads(
            self.fixture.artifacts.read(repair_event.evidence[-1])
        )
        self.assertEqual(repair_record["finding_ids"], ["review-issue-1"])
        self.assertTrue(
            any(
                "A recoverable review issue" in item
                and "Repair the declared edge case before acceptance." in item
                for item in repair_record["repair_context"]
            )
        )
        self.assertTrue(
            any(
                "Owner rejection rationale:" in item
                for item in repair_record["repair_context"]
            )
        )
        self.assertTrue(
            any(
                "Owner repair feedback:" in item
                for item in repair_record["repair_context"]
            )
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as paused,
        ):
            runner.run_step(request)
        checkpoint = json.loads(
            self.fixture.artifacts.read(paused.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["finding_ids"], ["review-issue-1"])
        self.assertTrue(
            any(
                "A recoverable review issue" in item
                for item in checkpoint["repair_context"]
            )
        )
        self.assertTrue(
            any(
                "Owner rejection rationale:" in item
                for item in checkpoint["repair_context"]
            )
        )
        self.assertTrue(
            any(
                "Owner repair feedback:" in item
                for item in checkpoint["repair_context"]
            )
        )
        repair_event = next(
            event
            for event in reversed(self.fixture.state.audit_events(self.run_id))
            if event.event_type == "repair_context_saved"
        )
        self.assertEqual(
            checkpoint["repair_context_reference"], repair_event.evidence[-1]
        )

        held = self.fixture.state.get_state(self.run_id)
        self.fixture.state.resume_run(
            self.run_id,
            expected_version=held.version,
            stage="fix_required",
            command_id="test-resume-owner-rejection-context",
            actor=self.policy.runner_id,
        )
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as resumed,
        ):
            runner.run_step(request)
        resumed_checkpoint = json.loads(
            self.fixture.artifacts.read(resumed.exception.checkpoint_digest)
        )
        self.assertEqual(resumed_checkpoint["finding_ids"], checkpoint["finding_ids"])
        self.assertEqual(
            resumed_checkpoint["repair_context"], checkpoint["repair_context"]
        )
        self.assertEqual(
            resumed_checkpoint["repair_context_reference"],
            checkpoint["repair_context_reference"],
        )
        self.assertEqual(services.repair_count, 0)

    def test_unverified_resume_preserves_interrupted_rejection_checkpoint(
        self,
    ) -> None:
        """An unauthenticated resume re-holds the original repair evidence."""
        services = _SyntheticServices(
            self.fixture,
            self.binding_template,
            self.policy,
            reject_first_acceptance=True,
            review_finding_first=True,
            fail_first_check=False,
        )
        request = self._request(services)
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services,
            self.gate,
        )
        transition = runner._transition

        def interrupt_context_save(
            transition_request: StepRunRequest,
            *,
            stage: str,
            event_type: str,
            attempt_id: str | None = None,
            evidence: tuple[str, ...] = (),
        ):
            if event_type == "repair_context_saved":
                raise RuntimeError("simulated interruption before context event")
            return transition(
                transition_request,
                stage=stage,
                event_type=event_type,
                attempt_id=attempt_id,
                evidence=evidence,
            )

        runner._transition = interrupt_context_save
        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as interrupted,
        ):
            runner.run_step(request)
        runner._transition = transition

        event_types = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertIn("step_rejected", event_types)
        self.assertNotIn("repair_context_saved", event_types)
        held = self.fixture.state.get_state(self.run_id)
        self.fixture.state.resume_run(
            self.run_id,
            expected_version=held.version,
            stage="fix_required",
            command_id="test-resume-interrupted-context-save",
            actor=self.policy.runner_id,
        )

        with (
            self._test_authorities(),
            self.assertRaises(ReconciliationRequired) as resumed,
        ):
            runner.run_step(request)
        checkpoint = json.loads(
            self.fixture.artifacts.read(resumed.exception.checkpoint_digest)
        )
        self.assertEqual(
            resumed.exception.checkpoint_digest,
            interrupted.exception.checkpoint_digest,
        )
        self.assertEqual(checkpoint["finding_ids"], ["review-issue-1"])
        self.assertTrue(
            any(
                "A recoverable review issue" in item
                and "Repair the declared edge case before acceptance." in item
                for item in checkpoint["repair_context"]
            )
        )
        self.assertTrue(
            any(
                "Owner rejection rationale:" in item
                for item in checkpoint["repair_context"]
            )
        )
        self.assertTrue(
            any(
                "Owner repair feedback:" in item
                for item in checkpoint["repair_context"]
            )
        )
        latest = self.fixture.state.audit_events(self.run_id)[-1]
        self.assertEqual((latest.event_type, latest.stage), ("run_resumed", "blocked"))
        original_held_event = self.fixture.state.audit_events(self.run_id)[-3]
        self.assertEqual(
            latest.evidence,
            original_held_event.evidence,
        )

    def test_self_review_finding_repairs_then_requires_a_clear_self_review(
        self,
    ) -> None:
        """A coder finding is repaired and self-reviewed before any test runs."""
        result, services = self._run(
            self_review_findings_first=True,
            fail_first_check=False,
        )

        events = tuple(
            event.event_type for event in self.fixture.state.audit_events(self.run_id)
        )
        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(result.repair_count, 1)
        self.assertEqual(services.self_review_count, 2)
        self.assertEqual(services.check_count, 1)
        self.assertLess(
            events.index("self_review_findings"),
            events.index("coder_attempt_started", events.index("self_review_findings")),
        )
        self.assertEqual(events.count("self_review_clear"), 1)
        self.assertTrue(
            any("declared edge case" in item for item in services.repair_contexts[0])
        )


if __name__ == "__main__":
    unittest.main()
