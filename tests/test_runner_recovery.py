"""Exercise authenticated recovery of Runner checkpoints and retained work."""

from __future__ import annotations

import hashlib
import json
import unittest
import uuid
from dataclasses import asdict, replace
from pathlib import Path
from types import MethodType
from typing import Callable
from unittest.mock import patch

import peach.runner as runner_module
import peach.report as report_module
import test_runner_stages as stage_tests
from peach.artifacts import ArtifactStore, RunLifecycleConflictError
from peach.decisions import (
    AcceptancePolicy,
    EvaluationBinding,
    StepDecisionResult,
)
from peach.plan import ConfirmedPlan
from peach.review import VerifiedReview
from peach.runner import (
    CoderHandback,
    RecoveryAuthorization,
    RecoveryAuthorizationError,
    ReconciliationRequired,
    Runner,
    RunnerBlockedError,
    StepRunRequest,
    _AuthorizedResume,
)
from peach.sessions import SessionEvidence, SessionScope
from peach.state import AuditEvent


def _canonical_json(value: object) -> bytes:
    """Encode fixture attestations using the production canonical format."""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


class _FixtureRecoveryAuthority:
    """Authenticate owner responses for recovery-only synthetic tests."""

    def __init__(self, identity: str) -> None:
        """Bind the test authority to this fixture's configured identity."""
        self.identity = identity

    def verify_current_decision(
        self,
        artifacts: ArtifactStore,
        policy: AcceptancePolicy,
        request: StepRunRequest,
        decision: RecoveryAuthorization,
        checkpoint: dict[str, object],
    ) -> str:
        """Persist a fixture attestation bound to response and request scope."""
        if decision.actor != policy.owner_id:
            raise RecoveryAuthorizationError("fixture owner authentication failed")
        payload = {
            "format": "peach-runner-recovery-attestation-1",
            "policy_digest": policy.digest,
            "authority_id": self.identity,
            "run_id": request.run_id,
            "step_id": request.step_id,
            "request": asdict(request),
            "action": decision.action,
            "actor": decision.actor,
            "checkpoint_digest": decision.checkpoint_digest,
            "checkpoint": checkpoint,
            "rationale": decision.rationale,
            "evidence_references": decision.evidence_references,
        }
        return artifacts.publish(_canonical_json(payload))

    def verify_switch_destination(
        self,
        artifacts: ArtifactStore,
        policy: AcceptancePolicy,
        request: StepRunRequest,
        previous_scope: SessionScope | None,
    ) -> bool:
        """Model an explicitly allowlisted, qualified, billed fixture scope."""
        del artifacts
        scope = request.coder_scope
        return (
            (
                scope == previous_scope
                or (
                    scope.profile_id == "recovery-switched"
                    and scope.profile_version == 1
                )
            )
            and scope.permission_scope == "fixture-only"
            and scope.workspace_identity == request.workspace_identity_digest
            and (
                previous_scope is None
                or previous_scope.workspace_identity
                == request.workspace_identity_digest
            )
            and policy.human_authority_id == self.identity
        )

    def verify_persisted_decision(
        self,
        artifacts: ArtifactStore,
        policy: AcceptancePolicy,
        request: StepRunRequest,
        decision_record: dict[str, object],
        attestation_reference: str,
    ) -> bool:
        """Compare the durable fixture proof with its exact response record."""
        try:
            attestation = json.loads(artifacts.read(attestation_reference))
        except (OSError, TypeError, ValueError):
            return False
        return (
            attestation.get("policy_digest") == policy.digest
            and attestation.get("authority_id") == self.identity
            and attestation.get("run_id") == request.run_id
            and attestation.get("step_id") == request.step_id
            and attestation.get("request") == asdict(request)
            and attestation.get("action") == decision_record.get("action")
            and attestation.get("actor") == decision_record.get("actor")
            and attestation.get("checkpoint_digest")
            == decision_record.get("checkpoint_digest")
            and attestation.get("rationale") == decision_record.get("rationale")
            and list(attestation.get("evidence_references", ()))
            == decision_record.get("evidence_references")
        )


class RunnerRecoveryTests(unittest.TestCase):
    """Verify recovery authorization, checkpoint bindings, and dispatch gates."""

    def _case(self) -> stage_tests.RunnerStagesTests:
        """Create the existing IP-06C synthetic fixture without rerunning its tests."""
        case = stage_tests.RunnerStagesTests(
            "test_substantive_plan_drift_creates_reconciliation_checkpoint"
        )
        case.setUp()
        self.addCleanup(case.doCleanups)
        return case

    def _runner(
        self,
        case: stage_tests.RunnerStagesTests,
        services: stage_tests._SyntheticServices,
    ) -> Runner:
        """Build a Runner with a fixture-only recovery authority."""
        return Runner(
            case.fixture.state,
            case.fixture.workspace,
            case.policy,
            services,
            case.gate,
            recovery_authority=_FixtureRecoveryAuthority(
                case.fixture._test_human_authority.identity
            ),
        )

    @staticmethod
    def _record_format(
        case: stage_tests.RunnerStagesTests,
        reference: str,
    ) -> str | None:
        """Return an artifact record format when the reference is JSON."""
        try:
            record = json.loads(case.fixture.artifacts.read(reference))
        except (OSError, TypeError, ValueError):
            return None
        return record.get("format") if isinstance(record, dict) else None

    def _resume_accepted_handover(
        self,
        case: stage_tests.RunnerStagesTests,
        runner: Runner,
        request: StepRunRequest,
        checkpoint_digest: str,
        command_id: str,
    ) -> None:
        """Authorize only the exact retained accepted-stage handover retry."""
        held = case.fixture.state.get_state(request.run_id)
        self.assertIsNotNone(held)
        runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="retry",
                actor=case.policy.owner_id,
                checkpoint_digest=checkpoint_digest,
                rationale="Retry only the accepted step's incomplete handover.",
            ),
            expected_version=held.version,
            command_id=command_id,
        )

    def _complete_recovered_two_step_history(
        self,
    ) -> tuple[
        stage_tests.RunnerStagesTests,
        stage_tests._SyntheticServices,
        Runner,
        StepRunRequest,
        tuple[AuditEvent, ...],
        ConfirmedPlan,
        tuple[tuple[EvaluationBinding, VerifiedReview, StepDecisionResult], ...],
    ]:
        """Build a complete two-step history with accepted-stage recovery."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with case._test_authorities():
            with self.assertRaises(ReconciliationRequired) as held:
                runner.run_step(request)
            self._resume_accepted_handover(
                case,
                runner,
                request,
                held.exception.checkpoint_digest,
                "complete-recovered-two-step-history",
            )
            services.missing_handover = False
            runner.run_step(request)

        next_services = stage_tests._SyntheticServices(
            case.fixture,
            replace(
                case.binding_template,
                step_id=case.fixture.items[1].id,
                evaluation_id="complete-recovered-two-step-next",
            ),
            case.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = services.handover_scope
        next_services.check_count = services.check_count
        next_request = replace(
            case._request(next_services),
            step_id=case.fixture.items[1].id,
            next_step_id=None,
            handover_scope=None,
        )
        next_runner = self._runner(case, next_services)
        with case._test_authorities():
            next_runner.run_step(next_request)
            next_runner.complete_plan(next_request)

        events = tuple(case.fixture.state.audit_events(request.run_id))
        confirmed = report_module.load_confirmed_plan(
            case.fixture.artifacts, request.plan_digest
        )
        with case._test_authorities():
            accepted_results = tuple(
                report_module.load_accepted_step_result(
                    case.fixture.artifacts,
                    case.fixture.state,
                    run_id=request.run_id,
                    step_id=item.id,
                    plan_digest=confirmed.artifact_digest,
                    runner_id=case.policy.runner_id,
                )
                for item in confirmed.mapping.dispatchable_items
            )
        return case, services, runner, request, events, confirmed, accepted_results

    def test_accepted_step_handover_retry_does_not_replay_acceptance(self) -> None:
        """A retained acceptance can resume its missing receiver receipt."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        before = {
            "implementation": services.implementation_count,
            "self_review": services.self_review_count,
            "checks": services.check_count,
            "reviews": services.review_count,
            "acceptances": services.acceptance_count,
        }
        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "step_accepted")
        self.assertEqual(checkpoint["attempt_id"], services.handover_attempt_ids[0])

        self._resume_accepted_handover(
            case,
            runner,
            request,
            raised.exception.checkpoint_digest,
            "resume-accepted-missing-receipt",
        )
        services.missing_handover = False
        with case._test_authorities():
            result = runner.run_step(request)

        events = case.fixture.state.audit_events(request.run_id)
        accepted_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "step_accepted_pass"
        )
        self.assertEqual(
            tuple(event.event_type for event in events[accepted_index + 1 :]),
            ("run_resumed", "run_resumed", "handover_confirmed"),
        )
        self.assertEqual(services.implementation_count, before["implementation"])
        self.assertEqual(services.self_review_count, before["self_review"])
        self.assertEqual(services.check_count, before["checks"])
        self.assertEqual(services.review_count, before["reviews"])
        self.assertEqual(services.acceptance_count, before["acceptances"])
        self.assertEqual(services.handover_count, 2)
        self.assertTrue(result.replayed)
        self.assertIsNotNone(result.receipt_digest)

        next_services = stage_tests._SyntheticServices(
            case.fixture,
            replace(
                case.binding_template,
                step_id=case.fixture.items[1].id,
                evaluation_id="recovered-handover-next-step",
            ),
            case.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = services.handover_scope
        next_services.check_count = services.check_count
        next_request = replace(
            case._request(next_services),
            step_id=case.fixture.items[1].id,
            next_step_id=None,
            handover_scope=None,
        )
        next_runner = self._runner(case, next_services)
        with case._test_authorities():
            next_runner.run_step(next_request)
            completion = next_runner.complete_plan(next_request)
        report = json.loads(case.fixture.artifacts.read(completion.report_digest))
        self.assertEqual(report["format"], "peach-final-workflow-report-1")

    def test_report_replay_rejects_unbound_recovery_attestation(self) -> None:
        """Public replay must bind recovery claims to canonical authority evidence."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with case._test_authorities():
            with self.assertRaises(ReconciliationRequired) as raised:
                runner.run_step(request)
            self._resume_accepted_handover(
                case,
                runner,
                request,
                raised.exception.checkpoint_digest,
                "resume-report-attestation-check",
            )
            services.missing_handover = False
            runner.run_step(request)

            events = tuple(case.fixture.state.audit_events(request.run_id))
            accepted_event = next(
                event for event in events if event.event_type == "step_accepted_pass"
            )
            binding, _decision = runner._accepted_event_binding(accepted_event)
            handback_event = next(
                event
                for event in reversed(events)
                if event.event_type == "coder_handback" and event.attempt_id is not None
            )
            session_id, scope, _candidate, _preflight = runner._coder_session_binding(
                handback_event
            )
            active_event = next(
                event
                for event in events
                if event.event_type == "run_resumed" and event.stage == "step_accepted"
            )
            decision = json.loads(case.fixture.artifacts.read(active_event.evidence[1]))
            arbitrary_attestation = case.fixture.artifacts.publish(
                b"arbitrary bytes do not prove an authorized recovery"
            )
            forged_decision = {
                **decision,
                "request_digest": "1" * 64,
                "authority_id": "forged-authority",
                "attestation_reference": arbitrary_attestation,
            }
            forged_decision_reference = case.fixture.artifacts.publish(
                runner_module._canonical_json(forged_decision)
            )
            forged_active_event = replace(
                active_event,
                evidence=(
                    active_event.evidence[0],
                    forged_decision_reference,
                    arbitrary_attestation,
                    *active_event.evidence[3:],
                ),
            )
            forged_events = tuple(
                forged_active_event if event == active_event else event
                for event in events
            )

            with self.assertRaises(report_module.FinalReportError):
                report_module._handover_event_after_acceptance(
                    case.fixture.artifacts,
                    forged_events,
                    accepted_event,
                    binding,
                    runner_id=case.policy.runner_id,
                    coder_attempt_id=handback_event.attempt_id,
                    coder_session_id=session_id,
                    coder_scope=scope,
                    policy=case.policy,
                    next_step_id=request.next_step_id,
                    recipient_scope=request.handover_scope,
                )

    def test_report_replay_binds_recovery_to_policy_and_committed_handover(
        self,
    ) -> None:
        """Replay rejects forged request, authority, recipient, and attempt data."""
        (
            case,
            services,
            _runner,
            request,
            events,
            confirmed,
            accepted_results,
        ) = self._complete_recovered_two_step_history()
        held_event = next(
            event
            for event in events
            if event.event_type == "run_resumed"
            and event.stage in runner_module._HELD_RECOVERY_STAGES
        )
        active_event = next(
            event
            for event in events
            if event.event_type == "run_resumed" and event.stage == "step_accepted"
        )
        handover_event = next(
            event
            for event in events
            if event.event_type == "handover_confirmed"
            and runner_module._event_step_id(event) == request.step_id
        )
        original_checkpoint = json.loads(
            case.fixture.artifacts.read(held_event.evidence[0])
        )
        original_decision = json.loads(
            case.fixture.artifacts.read(active_event.evidence[1])
        )
        original_attestation = json.loads(
            case.fixture.artifacts.read(active_event.evidence[2])
        )

        def replay_with_mutation(
            mutate: Callable[
                [dict[str, object], dict[str, object], dict[str, object]], None
            ],
            *,
            remove_attempt_record: bool = False,
        ) -> None:
            checkpoint = dict(original_checkpoint)
            decision = dict(original_decision)
            attestation = dict(original_attestation)
            mutate(checkpoint, decision, attestation)
            checkpoint_reference = case.fixture.artifacts.publish(
                runner_module._canonical_json(checkpoint)
            )
            attestation["checkpoint_digest"] = checkpoint_reference
            attestation["checkpoint"] = checkpoint
            request_claim = dict(attestation["request"])
            attestation["request"] = request_claim
            attestation_reference = case.fixture.artifacts.publish(
                runner_module._canonical_json(attestation)
            )
            decision["checkpoint_digest"] = checkpoint_reference
            decision["request_digest"] = hashlib.sha256(
                runner_module._canonical_json(request_claim)
            ).hexdigest()
            decision["attestation_reference"] = attestation_reference
            decision_reference = case.fixture.artifacts.publish(
                runner_module._canonical_json(decision)
            )
            mutated_active = replace(
                active_event,
                evidence=(
                    checkpoint_reference,
                    decision_reference,
                    attestation_reference,
                    *decision["evidence_references"],
                ),
            )
            mutated_held = replace(
                held_event,
                evidence=(
                    checkpoint_reference,
                    *checkpoint["evidence_references"],
                ),
            )
            mutated_handover = (
                replace(handover_event, evidence=handover_event.evidence[:4])
                if remove_attempt_record
                else handover_event
            )
            mutated_events = tuple(
                mutated_active
                if event == active_event
                else mutated_held
                if event == held_event
                else mutated_handover
                if event == handover_event
                else event
                for event in events
            )
            with self.assertRaises(report_module.FinalReportError):
                report_module._validate_accepted_step_lifecycles(
                    case.fixture.artifacts,
                    mutated_events,
                    confirmed,
                    accepted_results,
                    runner_id=case.policy.runner_id,
                )

        def mutate_request(checkpoint, decision, attestation) -> None:
            request_claim = dict(attestation["request"])
            request_claim["next_step_id"] = "forged-next-step"
            request_claim["unexpected_replay_field"] = True
            attestation["request"] = request_claim

        def mutate_next_step(checkpoint, decision, attestation) -> None:
            request_claim = dict(attestation["request"])
            request_claim["next_step_id"] = "forged-next-step"
            attestation["request"] = request_claim

        def mutate_attempt(checkpoint, decision, attestation) -> None:
            checkpoint["attempt_id"] = "forged-handover-attempt"

        def mutate_recipient(checkpoint, decision, attestation) -> None:
            changed_scope = asdict(services._scope("forged-recipient"))
            checkpoint["handover_scope"] = changed_scope
            request_claim = dict(attestation["request"])
            request_claim["handover_scope"] = changed_scope
            attestation["request"] = request_claim

        def mutate_authority(checkpoint, decision, attestation) -> None:
            decision["actor"] = "forged-human-actor"
            decision["authority_id"] = "forged-human-authority"
            attestation["actor"] = "forged-human-actor"
            attestation["authority_id"] = "forged-human-authority"

        for label, mutation, remove_attempt_record in (
            ("request-schema-and-target", mutate_request, False),
            ("request-next-step", mutate_next_step, False),
            ("handover-attempt", mutate_attempt, False),
            ("recipient-scope", mutate_recipient, False),
            ("policy-actor-and-authority", mutate_authority, False),
            ("missing-recovered-attempt-record", lambda *_: None, True),
        ):
            with self.subTest(finding=label):
                replay_with_mutation(
                    mutation,
                    remove_attempt_record=remove_attempt_record,
                )

    def test_report_replay_preserves_legacy_unrecovered_handover(self) -> None:
        """Four-reference unrecovered legacy handovers remain replayable."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with case._test_authorities():
            runner.run_step(request)

        next_services = stage_tests._SyntheticServices(
            case.fixture,
            replace(
                case.binding_template,
                step_id=case.fixture.items[1].id,
                evaluation_id="legacy-unrecovered-handover-next",
            ),
            case.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = services.handover_scope
        next_services.check_count = services.check_count
        next_request = replace(
            case._request(next_services),
            step_id=case.fixture.items[1].id,
            next_step_id=None,
            handover_scope=None,
        )
        next_runner = self._runner(case, next_services)
        with case._test_authorities():
            next_runner.run_step(next_request)
            next_runner.complete_plan(next_request)

        events = tuple(case.fixture.state.audit_events(request.run_id))
        handover_event = next(
            event
            for event in events
            if event.event_type == "handover_confirmed"
            and runner_module._event_step_id(event) == request.step_id
        )
        legacy_handover = replace(
            handover_event,
            evidence=handover_event.evidence[:4],
        )
        legacy_events = tuple(
            legacy_handover if event == handover_event else event for event in events
        )
        confirmed = report_module.load_confirmed_plan(
            case.fixture.artifacts, request.plan_digest
        )
        with case._test_authorities():
            accepted_results = tuple(
                report_module.load_accepted_step_result(
                    case.fixture.artifacts,
                    case.fixture.state,
                    run_id=request.run_id,
                    step_id=item.id,
                    plan_digest=confirmed.artifact_digest,
                    runner_id=case.policy.runner_id,
                )
                for item in confirmed.mapping.dispatchable_items
            )
        runner._verify_handover_history(request, confirmed, legacy_events)
        report_module._validate_accepted_step_lifecycles(
            case.fixture.artifacts,
            legacy_events,
            confirmed,
            accepted_results,
            runner_id=case.policy.runner_id,
        )

    def test_live_replay_requires_attempt_record_after_accepted_recovery(
        self,
    ) -> None:
        """Recovered live handover replay requires its fifth evidence reference."""
        (
            _case,
            _services,
            runner,
            request,
            events,
            confirmed,
            _accepted_results,
        ) = self._complete_recovered_two_step_history()
        handover_event = next(
            event
            for event in events
            if event.event_type == "handover_confirmed"
            and runner_module._event_step_id(event) == request.step_id
        )
        recovery_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "run_resumed" and event.stage == "step_accepted"
        )
        handover_index = events.index(handover_event)
        self.assertLess(recovery_index, handover_index)
        self.assertEqual(len(handover_event.evidence), 5)

        incomplete_handover = replace(
            handover_event,
            evidence=handover_event.evidence[:4],
        )
        incomplete_events = tuple(
            incomplete_handover if event == handover_event else event
            for event in events
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Handover event has incomplete evidence",
        ):
            runner._verify_handover_history(request, confirmed, incomplete_events)

    def test_interrupted_accepted_handover_gets_distinct_attempt(self) -> None:
        """An interrupted accepted stage reserves a handover attempt ID."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        original_handover = runner._handover
        runner._handover = lambda *args, **kwargs: (None, None)
        with case._test_authorities():
            runner.run_step(request)

        events = tuple(case.fixture.state.audit_events(request.run_id))
        reviewer_event = next(
            event for event in reversed(events) if event.event_type == "review_recorded"
        )
        coder_event = next(
            event for event in reversed(events) if event.event_type == "coder_handback"
        )
        runner._handover = original_handover
        with self.assertRaises(ReconciliationRequired) as held:
            with case._test_authorities():
                runner.run_step(request)

        checkpoint = json.loads(
            case.fixture.artifacts.read(held.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "step_accepted")
        self.assertEqual(checkpoint["format"], "peach-runner-checkpoint-5")
        self.assertEqual(checkpoint["next_step_id"], request.next_step_id)
        self.assertNotEqual(checkpoint["attempt_id"], reviewer_event.attempt_id)
        self.assertNotEqual(checkpoint["attempt_id"], coder_event.attempt_id)

        self._resume_accepted_handover(
            case,
            runner,
            request,
            held.exception.checkpoint_digest,
            "resume-interrupted-accepted-handover",
        )
        with case._test_authorities():
            runner.run_step(request)
        handover_event = next(
            event
            for event in case.fixture.state.audit_events(request.run_id)
            if event.event_type == "handover_confirmed"
        )
        self.assertEqual(handover_event.attempt_id, checkpoint["attempt_id"])
        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.review_count, 1)
        next_services = stage_tests._SyntheticServices(
            case.fixture,
            replace(
                case.binding_template,
                step_id=case.fixture.items[1].id,
                evaluation_id="interrupted-accepted-handover-next",
            ),
            case.policy,
            fail_first_check=False,
        )
        next_services.coder_scope = services.handover_scope
        next_services.check_count = services.check_count
        next_request = replace(
            case._request(next_services),
            step_id=case.fixture.items[1].id,
            next_step_id=None,
            handover_scope=None,
        )
        next_runner = self._runner(case, next_services)
        with case._test_authorities():
            next_runner.run_step(next_request)
            next_runner.complete_plan(next_request)

    def test_accepted_handover_rejects_changed_next_step_before_resume(self) -> None:
        """A changed handover target cannot append an active resume event."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as held_error,
        ):
            runner.run_step(request)
        checkpoint = json.loads(
            case.fixture.artifacts.read(held_error.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["next_step_id"], request.next_step_id)
        held_state = case.fixture.state.get_state(request.run_id)
        before_events = case.fixture.state.audit_events(request.run_id)
        changed_request = replace(request, next_step_id="forged-next-step")
        with (
            case._test_authorities(),
            self.assertRaises(RunnerBlockedError),
        ):
            runner.resume_after_reconciliation(
                changed_request,
                RecoveryAuthorization(
                    action="retry",
                    actor=case.policy.owner_id,
                    checkpoint_digest=held_error.exception.checkpoint_digest,
                    rationale="Reject a target outside the confirmed plan.",
                ),
                expected_version=held_state.version,
                command_id="reject-changed-next-step",
            )
        self.assertEqual(case.fixture.state.get_state(request.run_id), held_state)
        self.assertEqual(case.fixture.state.audit_events(request.run_id), before_events)

        self._resume_accepted_handover(
            case,
            runner,
            request,
            held_error.exception.checkpoint_digest,
            "resume-valid-target-after-rejection",
        )
        services.missing_handover = False
        with case._test_authorities():
            runner.run_step(request)

    def test_handover_plan_drift_reuses_returned_attempt(self) -> None:
        """A completed provider turn is retained across post-return plan drift."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture, case.binding_template, case.policy, fail_first_check=False
        )
        request = case._request(services)
        runner = self._runner(case, services)
        original_handover = services.handover
        mutated = False

        def handover_then_mutate(*args: object):
            nonlocal mutated
            output = original_handover(*args)
            if not mutated:
                mutated = True
                case._mutate_confirmed_plan_source()
            return output

        services.handover = handover_then_mutate
        with case._test_authorities():
            with self.assertRaises(ReconciliationRequired) as raised:
                runner.run_step(request)
            checkpoint = json.loads(
                case.fixture.artifacts.read(raised.exception.checkpoint_digest)
            )
            original_attempt = services.handover_attempt_ids[0]
            self.assertEqual(checkpoint["attempt_id"], original_attempt)

            case.fixture.plan_path.write_text(
                case.fixture.confirmed.source, encoding="utf-8"
            )
            self._resume_accepted_handover(
                case,
                runner,
                request,
                raised.exception.checkpoint_digest,
                "resume-handover-plan-drift",
            )
            result = runner.run_step(request)

        self.assertEqual(services.handover_count, 1)
        self.assertEqual(services.handover_attempt_ids, [original_attempt])
        self.assertTrue(result.replayed)

    def test_accepted_handover_retry_rejects_changed_recipient_scope(self) -> None:
        """Retry cannot retarget a handover after the step was accepted."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with case._test_authorities():
            with self.assertRaises(ReconciliationRequired) as raised:
                runner.run_step(request)

            held = case.fixture.state.get_state(request.run_id)
            before_events = case.fixture.state.audit_events(request.run_id)
            changed_scope = services._scope("changed-handover-recipient")
            changed_request = replace(request, handover_scope=changed_scope)
            services.handover_scope = changed_scope
            with self.assertRaises(RunnerBlockedError):
                runner.resume_after_reconciliation(
                    changed_request,
                    RecoveryAuthorization(
                        action="retry",
                        actor=case.policy.owner_id,
                        checkpoint_digest=raised.exception.checkpoint_digest,
                        rationale="Attempt a changed recipient during retry.",
                    ),
                    expected_version=held.version,
                    command_id="reject-changed-handover-recipient",
                )

            self.assertEqual(case.fixture.state.get_state(request.run_id), held)
            self.assertEqual(
                case.fixture.state.audit_events(request.run_id), before_events
            )
            self.assertEqual(services.handover_count, 1)

    def test_handover_commit_failures_resume_from_retained_outputs(self) -> None:
        """Publication and transition failures resume without excess provider work."""
        for failure_point in (
            "packet_publish",
            "packet_publish_persistent",
            "attempt_record_publish_persistent",
            "transition",
        ):
            with self.subTest(failure_point=failure_point):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                request = case._request(services)
                runner = self._runner(case, services)
                if failure_point in {
                    "packet_publish",
                    "packet_publish_persistent",
                    "attempt_record_publish_persistent",
                }:
                    original_publish = case.fixture.artifacts.publish
                    failed_once = False
                    failed_format = (
                        b'"format":"peach-handover-packet-1"'
                        if failure_point.startswith("packet_publish")
                        else b'"format":"peach-runner-handover-attempt-1"'
                    )

                    def publish_with_injected_handover_failure(data: bytes) -> str:
                        nonlocal failed_once
                        if (
                            failure_point.endswith("persistent") or not failed_once
                        ) and failed_format in data:
                            failed_once = True
                            raise OSError(
                                f"synthetic {failure_point} publication failure"
                            )
                        return original_publish(data)

                    case.fixture.artifacts.publish = (
                        publish_with_injected_handover_failure
                    )
                else:
                    original_transition = runner._transition
                    failed_once = False

                    def transition_with_one_failure(
                        run_request: StepRunRequest,
                        **kwargs: object,
                    ):
                        nonlocal failed_once
                        if (
                            not failed_once
                            and kwargs.get("event_type") == "handover_confirmed"
                        ):
                            failed_once = True
                            raise OSError("synthetic handover transition failure")
                        return original_transition(run_request, **kwargs)

                    runner._transition = transition_with_one_failure

                with (
                    case._test_authorities(),
                    self.assertRaises(ReconciliationRequired) as raised,
                ):
                    runner.run_step(request)
                self.assertTrue(failed_once)

                checkpoint = json.loads(
                    case.fixture.artifacts.read(raised.exception.checkpoint_digest)
                )
                self.assertEqual(checkpoint["active_stage"], "step_accepted")
                self.assertEqual(
                    checkpoint["attempt_id"], services.handover_attempt_ids[0]
                )
                self.assertNotEqual(
                    checkpoint["attempt_id"], checkpoint["coder_attempt_id"]
                )
                references = set(checkpoint["evidence_references"])
                retained_records: dict[str, str] = {}
                for reference in references:
                    try:
                        record = json.loads(case.fixture.artifacts.read(reference))
                    except (OSError, TypeError, ValueError):
                        continue
                    if isinstance(record, dict) and isinstance(
                        record.get("format"), str
                    ):
                        retained_records[record["format"]] = reference
                self.assertIn("peach-handover-receipt-1", retained_records)
                handover_preflights = [
                    json.loads(case.fixture.artifacts.read(reference))
                    for reference in references
                    if self._record_format(case, reference)
                    == "peach-runner-session-preflight-1"
                ]
                self.assertTrue(
                    any(
                        preflight.get("attempt_id") == checkpoint["attempt_id"]
                        and preflight.get("phase") == "handover"
                        for preflight in handover_preflights
                    )
                )
                if failure_point == "packet_publish_persistent":
                    self.assertNotIn("peach-handover-packet-1", retained_records)
                    self.assertNotIn(
                        "peach-runner-handover-attempt-1", retained_records
                    )
                elif failure_point == "attempt_record_publish_persistent":
                    self.assertIn("peach-handover-packet-1", retained_records)
                    self.assertIn("peach-handover-receipt-1", retained_records)
                    self.assertNotIn(
                        "peach-runner-handover-attempt-1", retained_records
                    )
                else:
                    self.assertIn("peach-handover-packet-1", retained_records)
                    self.assertIn("peach-runner-handover-attempt-1", retained_records)
                    attempt_record = json.loads(
                        case.fixture.artifacts.read(
                            retained_records["peach-runner-handover-attempt-1"]
                        )
                    )
                    self.assertEqual(
                        attempt_record["attempt_id"], services.handover_attempt_ids[0]
                    )
                    self.assertIn(attempt_record["preflight_reference"], references)
                self.assertEqual(services.handover_count, 1)

                if failure_point in {
                    "packet_publish",
                    "packet_publish_persistent",
                    "attempt_record_publish_persistent",
                }:
                    case.fixture.artifacts.publish = original_publish
                else:
                    runner._transition = original_transition
                self._resume_accepted_handover(
                    case,
                    runner,
                    request,
                    raised.exception.checkpoint_digest,
                    f"resume-retained-handover-{failure_point}",
                )
                with case._test_authorities():
                    result = runner.run_step(request)

                expected_handover_count = (
                    2 if failure_point == "packet_publish_persistent" else 1
                )
                self.assertEqual(services.handover_count, expected_handover_count)
                if failure_point == "packet_publish_persistent":
                    self.assertEqual(len(services.handover_attempt_ids), 2)
                else:
                    self.assertEqual(len(services.handover_attempt_ids), 1)
                self.assertTrue(result.replayed)
                events = case.fixture.state.audit_events(request.run_id)
                handover_event = next(
                    event
                    for event in events
                    if event.event_type == "handover_confirmed"
                )
                self.assertEqual(
                    handover_event.attempt_id,
                    services.handover_attempt_ids[0],
                )
                self.assertEqual(
                    self._record_format(case, handover_event.evidence[0]),
                    "peach-handover-packet-1",
                )
                if failure_point != "packet_publish_persistent":
                    self.assertEqual(
                        handover_event.evidence[0],
                        retained_records["peach-handover-packet-1"],
                    )
                self.assertEqual(
                    self._record_format(case, handover_event.evidence[1]),
                    "peach-handover-receipt-1",
                )
                if failure_point != "packet_publish_persistent":
                    self.assertEqual(
                        handover_event.evidence[1],
                        retained_records["peach-handover-receipt-1"],
                    )
                attempt_record = json.loads(
                    case.fixture.artifacts.read(handover_event.evidence[4])
                )
                self.assertEqual(attempt_record["attempt_id"], checkpoint["attempt_id"])

    def test_accepted_handover_recovery_rejects_switch_and_replacement(self) -> None:
        """An accepted decision can recover only in its original coder session."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        held = case.fixture.state.get_state(request.run_id)
        events_before = case.fixture.state.audit_events(request.run_id)
        for action in ("switch", "replace"):
            with self.subTest(action=action), self.assertRaises(RunnerBlockedError):
                runner.resume_after_reconciliation(
                    request,
                    RecoveryAuthorization(
                        action=action,
                        actor=case.policy.owner_id,
                        checkpoint_digest=raised.exception.checkpoint_digest,
                        rationale=f"Attempt to {action} after acceptance.",
                    ),
                    expected_version=held.version,
                    command_id=f"reject-accepted-handover-{action}",
                )
        self.assertEqual(case.fixture.state.get_state(request.run_id), held)
        self.assertEqual(case.fixture.state.audit_events(request.run_id), events_before)
        self.assertEqual(services.handover_count, 1)

    def test_handover_transition_error_after_commit_is_not_replayed(self) -> None:
        """A lost transition response cannot create a duplicate handover."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        original_transition = runner._transition
        raised_after_commit = False

        def transition_then_raise(
            run_request: StepRunRequest,
            **kwargs: object,
        ):
            nonlocal raised_after_commit
            result = original_transition(run_request, **kwargs)
            if (
                not raised_after_commit
                and kwargs.get("event_type") == "handover_confirmed"
            ):
                raised_after_commit = True
                raise OSError("synthetic lost handover transition response")
            return result

        runner._transition = transition_then_raise
        with case._test_authorities():
            result = runner.run_step(request)

        events = case.fixture.state.audit_events(request.run_id)
        self.assertTrue(raised_after_commit)
        self.assertEqual(services.handover_count, 1)
        self.assertTrue(result.handover_digest)
        self.assertEqual(
            sum(event.event_type == "handover_confirmed" for event in events),
            1,
        )
        self.assertNotIn("run_resumed", [event.event_type for event in events])

    def test_accepted_handover_recovery_rejects_candidate_drift(self) -> None:
        """A stale accepted candidate cannot be resumed for a new handover."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        candidate_path = case.fixture.workspace.identity.root.path / "candidate.py"
        candidate_path.write_text("VALUE = 99\n", encoding="utf-8")
        held = case.fixture.state.get_state(request.run_id)
        events_before = case.fixture.state.audit_events(request.run_id)
        with self.assertRaises(RunnerBlockedError):
            runner.resume_after_reconciliation(
                request,
                RecoveryAuthorization(
                    action="retry",
                    actor=case.policy.owner_id,
                    checkpoint_digest=raised.exception.checkpoint_digest,
                    rationale="Retry only if the accepted candidate is unchanged.",
                ),
                expected_version=held.version,
                command_id="reject-accepted-handover-candidate-drift",
            )
        self.assertEqual(case.fixture.state.get_state(request.run_id), held)
        self.assertEqual(case.fixture.state.audit_events(request.run_id), events_before)
        self.assertEqual(services.handover_count, 1)

    def test_accepted_handover_recovery_rejects_plan_drift(self) -> None:
        """Plan drift keeps acceptance and handover evidence held for review."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        initial_checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        events_before = case.fixture.state.audit_events(request.run_id)
        case._mutate_confirmed_plan_source()
        held = case.fixture.state.get_state(request.run_id)
        with self.assertRaises(ReconciliationRequired) as drifted:
            runner.resume_after_reconciliation(
                request,
                RecoveryAuthorization(
                    action="retry",
                    actor=case.policy.owner_id,
                    checkpoint_digest=raised.exception.checkpoint_digest,
                    rationale="Do not retry handover while the confirmed plan drifted.",
                ),
                expected_version=held.version,
                command_id="reject-accepted-handover-plan-drift",
            )

        checkpoint = json.loads(
            case.fixture.artifacts.read(drifted.exception.checkpoint_digest)
        )
        references = set(checkpoint["evidence_references"])
        preview_reference = checkpoint["failure_evidence_reference"]
        preview = json.loads(case.fixture.artifacts.read(preview_reference))
        events_after = case.fixture.state.audit_events(request.run_id)
        accepted_index = next(
            index
            for index, event in enumerate(events_after)
            if event.event_type == "step_accepted_pass"
        )
        self.assertEqual(checkpoint["active_stage"], "step_accepted")
        self.assertEqual(checkpoint["attempt_id"], initial_checkpoint["attempt_id"])
        self.assertTrue(
            set(initial_checkpoint["evidence_references"]).issubset(references)
        )
        self.assertIn(preview_reference, references)
        self.assertEqual(preview["format"], "peach-plan-drift-preview-1")
        self.assertEqual(
            preview["preview"]["status"],
            "substantive",
        )
        self.assertEqual(
            case.fixture.state.get_state(request.run_id).stage,
            "blocked",
        )
        self.assertEqual(services.handover_count, 1)
        self.assertEqual(
            tuple(event.event_type for event in events_after[accepted_index + 1 :]),
            tuple(event.event_type for event in events_before[accepted_index + 1 :])
            + ("run_resumed",),
        )

    def test_accepted_handover_retry_rejects_changed_coder_session(self) -> None:
        """A retry cannot continue accepted work through another coder session."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            missing_handover=True,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        self._resume_accepted_handover(
            case,
            runner,
            request,
            raised.exception.checkpoint_digest,
            "resume-before-rejecting-changed-coder-session",
        )
        services.missing_handover = False
        services.wrong_handover_preflight = True
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired),
        ):
            runner.run_step(request)

        events = case.fixture.state.audit_events(request.run_id)
        accepted_events = [
            event for event in events if event.event_type == "step_accepted_pass"
        ]
        self.assertEqual(len(accepted_events), 1)
        self.assertNotIn("handover_confirmed", [event.event_type for event in events])
        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.self_review_count, 1)
        self.assertEqual(services.review_count, 1)
        self.assertEqual(services.acceptance_count, 1)
        self.assertEqual(services.handover_count, 1)
        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")

    def _pause_ready(
        self,
        case: stage_tests.RunnerStagesTests,
        runner: Runner,
        request: StepRunRequest,
        handback: CoderHandback | None = None,
    ) -> tuple[ReconciliationRequired, str]:
        """Persist one ready-stage checkpoint with retained findings/evidence."""
        runner._ensure_run_started(request)
        retained = case.fixture.artifacts.publish(b"retained recovery evidence")
        with self.assertRaises(ReconciliationRequired) as raised:
            raise runner._pause(
                request,
                reason="Synthetic interruption before dispatch",
                handback=handback,
                finding_ids=("retained-finding-1",),
                evidence_references=(retained,),
                repair_context=("Retain this operator-provided context.",),
            )
        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "ready")
        self.assertEqual(checkpoint["finding_ids"], ["retained-finding-1"])
        self.assertIn(retained, checkpoint["evidence_references"])
        self.assertEqual(
            checkpoint["repair_context"], ["Retain this operator-provided context."]
        )
        return raised.exception, retained

    def _pause_fix_required(
        self,
        case: stage_tests.RunnerStagesTests,
        runner: Runner,
        request: StepRunRequest,
        services: stage_tests._SyntheticServices,
    ) -> ReconciliationRequired:
        """Persist a realistic interrupted repair with candidate and findings."""
        runner._ensure_run_started(request)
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
            request,
            handback,
            preflight_reference,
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
        self_review_evidence = case.fixture.artifacts.publish(b"self-review findings")
        self_review_attempt_id = str(uuid.uuid4())
        finding_ids = ("recovery-finding-1",)
        repair_context = ("Fix the retained recovery finding.",)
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
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "fix_required")
        self.assertEqual(checkpoint["finding_ids"], list(finding_ids))
        self.assertEqual(checkpoint["candidate_digest"], handback.candidate_digest)
        self.assertEqual(
            checkpoint["coder_session_id"], handback.session.native_session_id
        )
        self.assertEqual(checkpoint["coder_scope"], asdict(handback.session.scope))
        self.assertEqual(checkpoint["repair_context"], list(repair_context))
        self.assertEqual(
            checkpoint["repair_context_reference"], repair_context_reference
        )
        return raised.exception

    def _pause_ready_after_checks(
        self,
        case: stage_tests.RunnerStagesTests,
        runner: Runner,
        request: StepRunRequest,
        services: stage_tests._SyntheticServices,
        *,
        pause: bool = True,
    ) -> ReconciliationRequired | CoderHandback:
        """Persist a ready checkpoint with an authenticated coder handback."""
        runner._ensure_run_started(request)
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
            request,
            handback,
            preflight_reference,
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
        self_review_evidence = case.fixture.artifacts.publish(b"self-review clear")
        runner._transition(
            request,
            stage="testing",
            event_type="self_review_clear",
            attempt_id=attempt_id,
            evidence=(handback.evidence_reference, self_review_evidence),
        )
        check_evidence = case.fixture.artifacts.publish(b"checks passed")
        runner._transition(
            request,
            stage="ready",
            event_type="checks_passed",
            attempt_id=attempt_id,
            evidence=(
                handback.evidence_reference,
                self_review_evidence,
                check_evidence,
            ),
        )
        if not pause:
            return handback
        with self.assertRaises(ReconciliationRequired) as raised:
            raise runner._pause(
                request,
                reason="Synthetic interruption before independent review",
                handback=handback,
                finding_ids=(),
                evidence_references=(
                    handback.evidence_reference,
                    self_review_evidence,
                    check_evidence,
                ),
            )
        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "ready")
        self.assertEqual(
            checkpoint["coder_session_id"], handback.session.native_session_id
        )
        return raised.exception

    def test_authorized_ready_retry_revalidates_checkpoint_before_dispatch(
        self,
    ) -> None:
        """The exact R15-F03 ready-resume path continues after authorization."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, retained = self._pause_ready(case, runner, request)
        held = case.fixture.state.get_state(request.run_id)
        decision = RecoveryAuthorization(
            action="retry",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Retry after the operator verified no role was launched.",
            evidence_references=(retained,),
        )

        resumed = runner.resume_after_reconciliation(
            request,
            decision,
            expected_version=held.version,
            command_id="owner-authorized-ready-retry",
        )
        self.assertEqual(resumed.stage, "ready")
        self.assertIn(paused.checkpoint_digest, resumed.evidence)
        self.assertEqual(resumed.actor, case.policy.runner_id)

        with case._test_authorities():
            result = runner.run_step(request)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(services.implementation_count, 1)
        attempt_event = next(
            event
            for event in case.fixture.state.audit_events(request.run_id)
            if event.event_type == "coder_attempt_started"
        )
        self.assertIn(paused.checkpoint_digest, attempt_event.evidence)
        self.assertIn(retained, attempt_event.evidence)

    def test_retry_switch_and_owner_replacement_preserve_session_boundaries(
        self,
    ) -> None:
        """Retry reuses exact scope; switch/replacement cannot reuse the old ID."""
        for action in ("retry", "switch", "replace"):
            with self.subTest(action=action):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                old_session_id = services.coder_session_id
                old_scope = services.coder_scope
                request = case._request(services)
                runner = self._runner(case, services)
                if action == "retry":
                    paused, retained = self._pause_ready(
                        case, runner, request, handback=None
                    )
                else:
                    paused = self._pause_fix_required(case, runner, request, services)
                    retained = None
                    if action == "switch":
                        services.coder_scope = services._scope("recovery-switched")
                        request = replace(request, coder_scope=services.coder_scope)
                    self.assertEqual(services.coder_session_id, old_session_id)
                if action != "retry":
                    services.coder_session_id = str(uuid.uuid4())
                elif action == "retry":
                    self.assertEqual(request.coder_scope, old_scope)

                held = case.fixture.state.get_state(request.run_id)
                decision = RecoveryAuthorization(
                    action=action,
                    actor=case.policy.owner_id,
                    checkpoint_digest=paused.checkpoint_digest,
                    rationale=f"Owner approved {action} after effect reconciliation.",
                    evidence_references=(retained,) if retained is not None else (),
                )
                runner.resume_after_reconciliation(
                    request,
                    decision,
                    expected_version=held.version,
                    command_id=f"owner-authorized-{action}",
                )

                with case._test_authorities():
                    result = runner.run_step(request)

                self.assertEqual(result.decision.action, "accept_pass")
                if action == "retry":
                    self.assertEqual(services.implementation_count, 1)
                    self.assertEqual(services.repair_count, 0)
                    self.assertEqual(services.coder_session_id, old_session_id)
                else:
                    self.assertEqual(services.implementation_count, 0)
                    self.assertEqual(services.repair_count, 1)
                    self.assertEqual(
                        services.repair_finding_ids,
                        [("recovery-finding-1",)],
                    )
                    self.assertIn(
                        "Fix the retained recovery finding.",
                        services.repair_contexts[0],
                    )
                    self.assertNotEqual(services.coder_session_id, old_session_id)

    def test_ready_retry_reuses_retained_handback_without_reimplementation(
        self,
    ) -> None:
        """A ready retry resumes validation from the sealed candidate."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_ready_after_checks(case, runner, request, services)
        self.assertIsInstance(paused, ReconciliationRequired)
        held = case.fixture.state.get_state(request.run_id)
        decision = RecoveryAuthorization(
            action="retry",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Resume verification of the retained sealed candidate.",
        )

        runner.resume_after_reconciliation(
            request,
            decision,
            expected_version=held.version,
            command_id="owner-authorized-ready-handback-retry",
        )
        with case._test_authorities():
            result = runner.run_step(request)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 1)
        self.assertEqual(services.check_count, 1)
        self.assertEqual(services.review_count, 1)
        events = case.fixture.state.audit_events(request.run_id)
        reused = [
            event for event in events if event.event_type == "coder_handback_reused"
        ]
        self.assertEqual(len(reused), 1)
        original_handback = next(
            event for event in events if event.event_type == "coder_handback"
        )
        self.assertEqual(reused[0].attempt_id, original_handback.attempt_id)
        self.assertEqual(reused[0].evidence, original_handback.evidence)

    def test_reused_handback_event_is_not_allowed_after_implementation(self) -> None:
        """Only a previously ready run can reuse its sealed coder handback."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        runner._ensure_run_started(request)
        attempt_id = str(uuid.uuid4())
        runner._transition(
            request,
            stage="implementing",
            event_type="coder_attempt_started",
            attempt_id=attempt_id,
        )

        with self.assertRaisesRegex(
            RunLifecycleConflictError,
            "coder_handback_reused.*implementing.*self_review",
        ):
            runner._transition(
                request,
                stage="self_review",
                event_type="coder_handback_reused",
                attempt_id=attempt_id,
            )

    def test_ready_process_restart_reconstructs_and_holds_verified_history(
        self,
    ) -> None:
        """A crash after checks keeps the candidate and gate evidence for Owner review."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        handback = self._pause_ready_after_checks(
            case, runner, request, services, pause=False
        )
        self.assertIsInstance(handback, CoderHandback)

        with self.assertRaises(ReconciliationRequired) as raised:
            runner.run_step(request)

        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "ready")
        self.assertEqual(checkpoint["coder_attempt_id"], handback.attempt_id)
        self.assertEqual(
            checkpoint["coder_session_id"], handback.session.native_session_id
        )
        self.assertEqual(checkpoint["coder_scope"], asdict(handback.session.scope))
        self.assertEqual(checkpoint["candidate_digest"], handback.candidate_digest)
        retained = set(checkpoint["evidence_references"])
        self.assertIn(handback.evidence_reference, retained)
        for event in case.fixture.state.audit_events(request.run_id):
            if event.event_type in {"self_review_clear", "checks_passed"}:
                self.assertTrue(set(event.evidence).issubset(retained))
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.self_review_count, 0)
        self.assertEqual(services.check_count, 0)
        self.assertEqual(services.review_count, 0)

    def test_unsupported_active_restart_keeps_attempt_and_evidence(self) -> None:
        """Unsupported active stages stay blocked with their original attempt facts."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        runner._ensure_run_started(request)
        attempt_id = str(uuid.uuid4())
        attempt_evidence = case.fixture.artifacts.publish(b"interrupted implementation")
        runner._transition(
            request,
            stage="implementing",
            event_type="coder_attempt_started",
            attempt_id=attempt_id,
            evidence=(attempt_evidence,),
        )

        with self.assertRaises(ReconciliationRequired) as raised:
            runner.run_step(request)

        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "implementing")
        self.assertEqual(checkpoint["attempt_id"], attempt_id)
        self.assertIn(attempt_evidence, checkpoint["evidence_references"])
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)

    def test_recovery_plan_drift_retains_source_linked_preview_and_stage(self) -> None:
        """Plan drift during authorization becomes a durable linked checkpoint."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, retained = self._pause_ready(case, runner, request)
        held = case.fixture.state.get_state(request.run_id)
        case._mutate_confirmed_plan_source()
        decision = RecoveryAuthorization(
            action="retry",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Plan source changed before the recovery decision was committed.",
        )

        with self.assertRaises(ReconciliationRequired) as raised:
            runner.resume_after_reconciliation(
                request,
                decision,
                expected_version=held.version,
                command_id="recovery-plan-drift",
            )

        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "ready")
        preview_reference = checkpoint["failure_evidence_reference"]
        self.assertIn(preview_reference, checkpoint["evidence_references"])
        preview = json.loads(case.fixture.artifacts.read(preview_reference))
        self.assertEqual(preview["format"], "peach-plan-drift-preview-1")
        self.assertTrue(preview["preview"]["evidence"])
        self.assertIn(retained, checkpoint["evidence_references"])
        self.assertGreaterEqual(len(checkpoint["evidence_references"]), 2)
        self.assertEqual(services.implementation_count, 0)

    def test_plan_drift_after_active_resume_validation_preserves_lineage(self) -> None:
        """A late drift re-holds the original checkpoint and resume evidence."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_ready_after_checks(case, runner, request, services)
        self.assertIsInstance(paused, ReconciliationRequired)
        held = case.fixture.state.get_state(request.run_id)
        resumed = runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="retry",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.checkpoint_digest,
                rationale="Resume after verifying the retained ready candidate.",
            ),
            expected_version=held.version,
            command_id="resume-ready-before-late-plan-drift",
        )
        initial_validate = runner._validate_step_request
        drifted = False

        def validate_then_drift(candidate: StepRunRequest) -> tuple[object, ...]:
            nonlocal drifted
            result = initial_validate(candidate)
            if not drifted:
                drifted = True
                case._mutate_confirmed_plan_source()
            return result

        runner._validate_step_request = validate_then_drift
        with self.assertRaises(ReconciliationRequired) as raised:
            runner.run_step(request)

        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(checkpoint["active_stage"], "ready")
        self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
        self.assertIn(paused.checkpoint_digest, checkpoint["evidence_references"])
        self.assertTrue(
            set(resumed.evidence).issubset(checkpoint["evidence_references"])
        )
        preview_reference = checkpoint["failure_evidence_reference"]
        self.assertIn(preview_reference, checkpoint["evidence_references"])
        preview = json.loads(case.fixture.artifacts.read(preview_reference))
        self.assertEqual(preview["format"], "peach-plan-drift-preview-1")
        current = case.fixture.state.get_state(request.run_id)
        self.assertEqual(current.stage, "blocked")
        self.assertTrue(current.resumable)
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)

    def test_late_plan_drift_at_commit_boundaries_preserves_recovery_lineage(
        self,
    ) -> None:
        """Late drift holds retain resume, prior-check, and current-stage evidence."""
        commit_functions = {
            "evaluation": ("peach.runner.record_evaluation", "evaluation_started"),
            "review": ("peach.runner.record_review", "review_recorded"),
            "acceptance": ("peach.runner.decide_step", "step_accepted_pass"),
        }
        for boundary in (*commit_functions, "handover"):
            with self.subTest(boundary=boundary):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                request = case._request(services)
                runner = self._runner(case, services)
                paused = self._pause_ready_after_checks(case, runner, request, services)
                self.assertIsInstance(paused, ReconciliationRequired)
                held = case.fixture.state.get_state(request.run_id)
                resumed = runner.resume_after_reconciliation(
                    request,
                    RecoveryAuthorization(
                        action="retry",
                        actor=case.policy.owner_id,
                        checkpoint_digest=paused.checkpoint_digest,
                        rationale=(
                            "Resume the ready candidate before late plan drift."
                        ),
                    ),
                    expected_version=held.version,
                    command_id=f"resume-before-{boundary}-drift",
                )
                original_check_event = next(
                    event
                    for event in case.fixture.state.audit_events(request.run_id)
                    if event.event_type == "checks_passed"
                )
                drifted = False

                def mutate_plan_once() -> None:
                    nonlocal drifted
                    if not drifted:
                        drifted = True
                        case._mutate_confirmed_plan_source()

                with case._test_authorities():
                    if boundary == "handover":
                        original_transition = runner._transition

                        def transition_with_drift(*args: object, **kwargs: object):
                            if kwargs.get("event_type") == "handover_confirmed":
                                mutate_plan_once()
                            return original_transition(*args, **kwargs)

                        runner._transition = transition_with_drift
                        with self.assertRaises(ReconciliationRequired) as raised:
                            runner.run_step(request)
                    else:
                        target, blocked_event = commit_functions[boundary]
                        original_operation = getattr(
                            runner_module, target.rsplit(".", 1)[1]
                        )

                        def operation_with_drift(*args: object, **kwargs: object):
                            mutate_plan_once()
                            return original_operation(*args, **kwargs)

                        with patch(target, side_effect=operation_with_drift):
                            with self.assertRaises(ReconciliationRequired) as raised:
                                runner.run_step(request)

                self.assertTrue(drifted)
                checkpoint = json.loads(
                    case.fixture.artifacts.read(raised.exception.checkpoint_digest)
                )
                retained = set(checkpoint["evidence_references"])
                self.assertEqual(checkpoint["failure_category"], "plan_reconciliation")
                self.assertIn(paused.checkpoint_digest, retained)
                self.assertTrue(set(resumed.evidence).issubset(retained))
                self.assertTrue(set(original_check_event.evidence).issubset(retained))
                preview_reference = checkpoint["failure_evidence_reference"]
                self.assertIn(preview_reference, retained)
                event_types = tuple(
                    event.event_type
                    for event in case.fixture.state.audit_events(request.run_id)
                )
                self.assertNotIn(
                    blocked_event if boundary != "handover" else "handover_confirmed",
                    event_types,
                )
                self.assertEqual(
                    case.fixture.state.get_state(request.run_id).stage, "blocked"
                )
                self.assertTrue(case.fixture.state.get_state(request.run_id).resumable)
                self.assertEqual(services.implementation_count, 0)
                self.assertEqual(services.repair_count, 0)

    def test_late_drift_after_switch_and_replacement_retains_resume_evidence(
        self,
    ) -> None:
        """Switch and Owner replacement continuations retain their resume proof."""
        for action in ("switch", "replace"):
            with self.subTest(action=action):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                request = case._request(services)
                runner = self._runner(case, services)
                paused = self._pause_fix_required(case, runner, request, services)
                previous_session_id = services.coder_session_id
                if action == "switch":
                    services.coder_scope = services._scope("recovery-switched")
                    request = replace(request, coder_scope=services.coder_scope)
                services.coder_session_id = str(uuid.uuid4())
                held = case.fixture.state.get_state(request.run_id)
                resumed = runner.resume_after_reconciliation(
                    request,
                    RecoveryAuthorization(
                        action=action,
                        actor=case.policy.owner_id,
                        checkpoint_digest=paused.checkpoint_digest,
                        rationale=f"Resume through the qualified {action} path.",
                    ),
                    expected_version=held.version,
                    command_id=f"resume-{action}-before-late-plan-drift",
                )
                original_evaluation = runner_module.record_evaluation
                drifted = False

                def evaluation_with_drift(*args: object, **kwargs: object):
                    nonlocal drifted
                    if not drifted:
                        drifted = True
                        case._mutate_confirmed_plan_source()
                    return original_evaluation(*args, **kwargs)

                with (
                    patch(
                        "peach.runner.record_evaluation",
                        side_effect=evaluation_with_drift,
                    ),
                    case._test_authorities(),
                    self.assertRaises(ReconciliationRequired) as raised,
                ):
                    runner.run_step(request)

                checkpoint = json.loads(
                    case.fixture.artifacts.read(raised.exception.checkpoint_digest)
                )
                retained = set(checkpoint["evidence_references"])
                self.assertTrue(drifted)
                self.assertIn(paused.checkpoint_digest, retained)
                self.assertTrue(set(resumed.evidence).issubset(retained))
                self.assertIn(checkpoint["failure_evidence_reference"], retained)
                self.assertEqual(services.implementation_count, 0)
                self.assertEqual(services.repair_count, 1)
                if action == "replace":
                    self.assertNotEqual(services.coder_session_id, previous_session_id)

    def test_plan_drift_does_not_promote_unbound_active_resume_tail(self) -> None:
        """Reject an unbound resume tail before the late-drift checkpoint copies it."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_ready_after_checks(case, runner, request, services)
        self.assertIsInstance(paused, ReconciliationRequired)
        held = case.fixture.state.get_state(request.run_id)
        runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="retry",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.checkpoint_digest,
                rationale="Test an unbound tail during late plan drift.",
            ),
            expected_version=held.version,
            command_id="resume-ready-before-unbound-tail-drift",
        )

        unbound = case.fixture.artifacts.publish(b"unbound active-resume evidence")
        original_load = runner._load_authorized_active_resume

        def load_with_unbound_tail(
            candidate: StepRunRequest,
            events: tuple[AuditEvent, ...],
            *,
            active_stage: str,
        ) -> _AuthorizedResume:
            """Inject one valid but unbound digest at the active-resume boundary."""
            if active_stage == "ready" and events:
                last = events[-1]
                if last.event_type == "run_resumed":
                    injected_last = replace(
                        last,
                        evidence=(*last.evidence, unbound),
                    )
                    events = (*events[:-1], injected_last)
            return original_load(candidate, events, active_stage=active_stage)

        runner._load_authorized_active_resume = load_with_unbound_tail
        original_validate = runner._validate_step_request
        drifted = False

        def validate_then_drift(candidate: StepRunRequest) -> tuple[object, ...]:
            """Introduce plan drift after normal request validation succeeds."""
            nonlocal drifted
            result = original_validate(candidate)
            if not drifted:
                drifted = True
                case._mutate_confirmed_plan_source()
            return result

        runner._validate_step_request = validate_then_drift
        with self.assertRaises(ReconciliationRequired) as raised:
            runner.run_step(request)

        self.assertTrue(drifted)
        self.assertEqual(raised.exception.checkpoint_digest, paused.checkpoint_digest)
        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)
        latest_event = case.fixture.state.audit_events(request.run_id)[-1]
        self.assertEqual(latest_event.stage, "blocked")
        self.assertNotIn(unbound, latest_event.evidence)
        checkpoint = json.loads(case.fixture.artifacts.read(paused.checkpoint_digest))
        self.assertNotIn(unbound, checkpoint["evidence_references"])

    def test_reviewer_timeout_retains_selected_reviewer_identity(self) -> None:
        """An uncertain reviewer exit keeps the preflight-selected native ID."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)

        def timeout_review(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise TimeoutError("synthetic reviewer timeout")

        services.review = timeout_review
        with (
            case._test_authorities(),
            self.assertRaises(ReconciliationRequired) as raised,
        ):
            runner.run_step(request)

        checkpoint = json.loads(
            case.fixture.artifacts.read(raised.exception.checkpoint_digest)
        )
        self.assertEqual(
            checkpoint["reviewer_session_id"], services.reviewer_session_ids[-1]
        )
        self.assertTrue(checkpoint["evidence_references"])
        self.assertEqual(services.review_count, 0)

    def test_recovery_handback_lookup_rejects_same_candidate_alias_attempt(
        self,
    ) -> None:
        """A newer same-session handback cannot replace the checkpoint attempt."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_ready_after_checks(case, runner, request, services)
        checkpoint = json.loads(case.fixture.artifacts.read(paused.checkpoint_digest))
        events = case.fixture.state.audit_events(request.run_id)
        original_event = next(
            event for event in events if event.event_type == "coder_handback"
        )
        alias_attempt = str(uuid.uuid4())
        alias_session = services.prepare_implementation_session(request, alias_attempt)
        alias_preflight = runner._persist_session_preflight(
            request,
            alias_session,
            attempt_id=alias_attempt,
            phase="implementation",
            expected_session_id=None,
            expected_scope=request.coder_scope,
        )
        alias_handback = services._handback(alias_attempt)
        alias_binding = runner._verify_handback(
            request, alias_handback, alias_preflight
        )
        alias_event = replace(
            original_event,
            attempt_id=alias_attempt,
            evidence=(
                alias_handback.evidence_reference,
                alias_handback.candidate_digest,
                alias_binding,
            ),
        )
        checkpoint_event_bindings = runner._find_checkpoint_handback_reference(
            request,
            (*events, alias_event),
            checkpoint,
        )
        self.assertEqual(
            checkpoint_event_bindings,
            (original_event.evidence[0], original_event.evidence[2]),
        )
        recovery = _AuthorizedResume(
            action="retry",
            checkpoint_digest=paused.checkpoint_digest,
            coder_session_id=checkpoint["coder_session_id"],
            candidate_digest=checkpoint["candidate_digest"],
            finding_ids=tuple(checkpoint["finding_ids"]),
            evidence_references=tuple(checkpoint["evidence_references"]),
            repair_context=tuple(checkpoint["repair_context"]),
            repair_context_reference=checkpoint["repair_context_reference"],
            active_stage="ready",
            attempt_id=checkpoint["coder_attempt_id"],
            coder_scope=services.coder_scope,
            handback_evidence_reference=checkpoint_event_bindings[0],
            handback_binding_reference=checkpoint_event_bindings[1],
        )
        loaded = runner._load_recovery_handback(
            request, (*events, alias_event), recovery
        )
        self.assertEqual(loaded.attempt_id, checkpoint["coder_attempt_id"])

    def test_active_resume_rejects_unbound_evidence_tail(self) -> None:
        """A resumed event cannot append evidence absent from its decision record."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        held = case.fixture.state.get_state(request.run_id)
        resumed = runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="retry",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.checkpoint_digest,
                rationale="Create a canonical resume before testing an injected tail.",
            ),
            expected_version=held.version,
            command_id="owner-authorized-resume-before-tail-tamper",
        )
        current = case.fixture.state.get_state(request.run_id)
        held_event = case.fixture.state.mark_run_resumable(
            request.run_id,
            expected_version=current.version,
            stage="blocked",
            command_id="hold-before-unbound-tail",
            actor=case.policy.runner_id,
            evidence=(paused.checkpoint_digest,),
        )
        unbound_evidence = case.fixture.artifacts.publish(
            b"evidence absent from the persisted recovery decision"
        )
        case.fixture.state.resume_run(
            request.run_id,
            expected_version=held_event.version,
            stage="ready",
            command_id="resume-with-unbound-evidence-tail",
            actor=case.policy.runner_id,
            evidence=(*resumed.evidence, unbound_evidence),
        )

        with self.assertRaises(ReconciliationRequired):
            runner.run_step(request)

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)

    def test_held_checkpoint_rejects_unbound_evidence_tail(self) -> None:
        """Held event evidence must exactly match its checkpoint record."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        checkpoint = json.loads(case.fixture.artifacts.read(paused.checkpoint_digest))
        unrelated_evidence = case.fixture.artifacts.publish(
            b"valid artifact not bound to the held checkpoint"
        )
        held = case.fixture.state.get_state(request.run_id)
        case.fixture.state.replace_held_checkpoint(
            request.run_id,
            expected_version=held.version,
            command_id="inject-unbound-held-evidence-tail",
            actor=case.policy.runner_id,
            evidence=(
                paused.checkpoint_digest,
                *checkpoint["evidence_references"],
                unrelated_evidence,
            ),
        )

        with self.assertRaisesRegex(RunnerBlockedError, "differs from its persisted"):
            runner.resume_after_reconciliation(
                request,
                RecoveryAuthorization(
                    action="retry",
                    actor=case.policy.owner_id,
                    checkpoint_digest=paused.checkpoint_digest,
                    rationale="Reject a held event with unbound evidence.",
                ),
                expected_version=held.version + 1,
                command_id="reject-unbound-held-evidence-tail",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)

    def test_malformed_checkpoint_attempt_id_blocks_before_resume(self) -> None:
        """Non-text and whitespace-only attempt IDs cannot gain authority."""
        invalid_values = (12345, True, "", "   ")
        for field in ("attempt_id", "coder_attempt_id"):
            for invalid_attempt_id in invalid_values:
                with self.subTest(field=field, attempt_id=invalid_attempt_id):
                    case = self._case()
                    services = stage_tests._SyntheticServices(
                        case.fixture,
                        case.binding_template,
                        case.policy,
                        fail_first_check=False,
                    )
                    request = case._request(services)
                    runner = self._runner(case, services)
                    paused, _ = self._pause_ready(case, runner, request)
                    checkpoint = json.loads(
                        case.fixture.artifacts.read(paused.checkpoint_digest)
                    )
                    checkpoint[field] = invalid_attempt_id
                    tampered_digest = case.fixture.artifacts.publish(
                        _canonical_json(checkpoint)
                    )
                    held = case.fixture.state.get_state(request.run_id)
                    case.fixture.state.replace_held_checkpoint(
                        request.run_id,
                        expected_version=held.version,
                        command_id="install-malformed-attempt-checkpoint",
                        actor=case.policy.runner_id,
                        evidence=(
                            tampered_digest,
                            *checkpoint["evidence_references"],
                        ),
                    )
                    held = case.fixture.state.get_state(request.run_id)
                    events_before = case.fixture.state.audit_events(request.run_id)
                    field_label = (
                        "Recovery checkpoint coder attempt is required"
                        if field == "coder_attempt_id"
                        else "Recovery checkpoint attempt is required"
                    )

                    with self.assertRaisesRegex(RunnerBlockedError, field_label):
                        runner.resume_after_reconciliation(
                            request,
                            RecoveryAuthorization(
                                action="retry",
                                actor=case.policy.owner_id,
                                checkpoint_digest=tampered_digest,
                                rationale="Reject a malformed persisted attempt ID.",
                            ),
                            expected_version=held.version,
                            command_id="reject-malformed-attempt-checkpoint",
                        )

                    self.assertEqual(
                        case.fixture.state.audit_events(request.run_id), events_before
                    )
                    self.assertEqual(
                        case.fixture.state.get_state(request.run_id).stage, "blocked"
                    )
                    self.assertEqual(services.implementation_count, 0)
                    self.assertEqual(services.repair_count, 0)

    def test_pre_dispatch_retry_rejects_changed_coder_scope(self) -> None:
        """A no-handback retry remains bound to its originally selected scope."""
        for missing_scope in (False, True):
            with self.subTest(missing_checkpoint_scope=missing_scope):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                request = case._request(services)
                runner = self._runner(case, services)
                paused, _ = self._pause_ready(case, runner, request)
                checkpoint = json.loads(
                    case.fixture.artifacts.read(paused.checkpoint_digest)
                )
                checkpoint_digest = paused.checkpoint_digest
                if missing_scope:
                    checkpoint["coder_scope"] = None
                    checkpoint_digest = case.fixture.artifacts.publish(
                        _canonical_json(checkpoint)
                    )
                held = case.fixture.state.get_state(request.run_id)
                if missing_scope:
                    case.fixture.state.replace_held_checkpoint(
                        request.run_id,
                        expected_version=held.version,
                        command_id="install-scope-less-pre-dispatch-checkpoint",
                        actor=case.policy.runner_id,
                        evidence=(
                            checkpoint_digest,
                            *checkpoint["evidence_references"],
                        ),
                    )
                    held = case.fixture.state.get_state(request.run_id)
                changed_scope = services._scope("recovery-switched")
                changed_request = replace(request, coder_scope=changed_scope)
                services.coder_scope = changed_scope
                events_before = case.fixture.state.audit_events(request.run_id)
                expected_error = (
                    "Recovery cannot verify the intended pre-dispatch coder scope"
                    if missing_scope
                    else "Retry must retain the exact coder scope from the checkpoint"
                )

                with self.assertRaisesRegex(RunnerBlockedError, expected_error):
                    runner.resume_after_reconciliation(
                        changed_request,
                        RecoveryAuthorization(
                            action="retry",
                            actor=case.policy.owner_id,
                            checkpoint_digest=checkpoint_digest,
                            rationale="Reject a changed-scope pre-dispatch retry.",
                        ),
                        expected_version=held.version,
                        command_id="reject-changed-scope-pre-dispatch-retry",
                    )

                self.assertEqual(
                    case.fixture.state.audit_events(request.run_id), events_before
                )
                self.assertEqual(
                    case.fixture.state.get_state(request.run_id).stage, "blocked"
                )
                self.assertEqual(services.implementation_count, 0)
                self.assertEqual(services.repair_count, 0)

    def test_pre_dispatch_switch_uses_qualified_destination(self) -> None:
        """A selected but undispatched coder scope can switch explicitly."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        switched_scope = services._scope("recovery-switched")
        switched_request = replace(request, coder_scope=switched_scope)
        services.coder_scope = switched_scope
        implementation_prompts: list[str] = []
        original_implement = services.implement

        def capture_switch_handover(
            instance: stage_tests._SyntheticServices,
            run_request: StepRunRequest,
            attempt_id: str,
            session: SessionEvidence,
        ) -> CoderHandback:
            implementation_prompts.append(run_request.implementation_prompt)
            return original_implement(run_request, attempt_id, session)

        services.implement = MethodType(capture_switch_handover, services)
        held = case.fixture.state.get_state(request.run_id)

        runner.resume_after_reconciliation(
            switched_request,
            RecoveryAuthorization(
                action="switch",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.checkpoint_digest,
                rationale="Select a qualified destination before dispatch.",
            ),
            expected_version=held.version,
            command_id="qualified-pre-dispatch-switch",
        )
        with case._test_authorities():
            result = runner.run_step(switched_request)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(services.implementation_count, 1)
        self.assertEqual(services.repair_count, 0)
        self.assertEqual(services.coder_scope, switched_scope)
        self.assertEqual(len(implementation_prompts), 1)
        self.assertIn(
            "Authorized recovery handover context:",
            implementation_prompts[0],
        )
        self.assertIn(
            "reason: Select a qualified destination before dispatch.",
            implementation_prompts[0],
        )

    def test_pre_dispatch_replace_requires_existing_coder_session(self) -> None:
        """A nonexistent session cannot be replaced at a pre-dispatch hold."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        held = case.fixture.state.get_state(request.run_id)

        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Coder replacement requires a retained coder session",
        ):
            runner.resume_after_reconciliation(
                request,
                RecoveryAuthorization(
                    action="replace",
                    actor=case.policy.owner_id,
                    checkpoint_digest=paused.checkpoint_digest,
                    rationale="There is no prior session to replace.",
                ),
                expected_version=held.version,
                command_id="reject-pre-dispatch-replacement",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)

    def test_ready_candidate_switch_and_owner_replacement_preserve_handover(
        self,
    ) -> None:
        """Ready recovery hands the exact candidate to a fresh qualified coder."""
        for action in ("switch", "replace"):
            with self.subTest(action=action):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                old_session_id = services.coder_session_id
                old_scope = services.coder_scope
                request = case._request(services)
                runner = self._runner(case, services)
                paused = self._pause_ready_after_checks(
                    case,
                    runner,
                    request,
                    services,
                )
                self.assertIsInstance(paused, ReconciliationRequired)
                old_candidate_digest = services.current_candidate.digest
                if action == "switch":
                    services.coder_scope = services._scope("recovery-switched")
                    request = replace(request, coder_scope=services.coder_scope)
                services.coder_session_id = str(uuid.uuid4())

                received_handover: list[tuple[str, str, tuple[str, ...]]] = []
                original_repair = services.repair

                def capture_recovery_handover(
                    instance: stage_tests._SyntheticServices,
                    run_request: StepRunRequest,
                    handback: CoderHandback,
                    finding_ids: tuple[str, ...],
                    repair_context: tuple[str, ...],
                    session: SessionEvidence,
                    attempt_id: str,
                ) -> CoderHandback:
                    received_handover.append(
                        (
                            handback.candidate_digest,
                            handback.session.native_session_id,
                            repair_context,
                        )
                    )
                    return original_repair(
                        run_request,
                        handback,
                        finding_ids,
                        repair_context,
                        session,
                        attempt_id,
                    )

                services.repair = MethodType(capture_recovery_handover, services)
                held = case.fixture.state.get_state(request.run_id)
                runner.resume_after_reconciliation(
                    request,
                    RecoveryAuthorization(
                        action=action,
                        actor=case.policy.owner_id,
                        checkpoint_digest=paused.checkpoint_digest,
                        rationale=f"The Owner authorized the ready-stage {action}.",
                    ),
                    expected_version=held.version,
                    command_id=f"ready-stage-{action}-recovery",
                )

                with case._test_authorities():
                    result = runner.run_step(request)

                self.assertEqual(result.decision.action, "accept_pass")
                self.assertEqual(services.implementation_count, 0)
                self.assertEqual(services.repair_count, 1)
                self.assertNotEqual(services.coder_session_id, old_session_id)
                self.assertEqual(len(received_handover), 1)
                self.assertEqual(received_handover[0][0], old_candidate_digest)
                self.assertEqual(received_handover[0][1], old_session_id)
                context = "\n".join(received_handover[0][2])
                self.assertIn("Authorized recovery handover", context)
                self.assertIn(
                    f"reason: The Owner authorized the ready-stage {action}.", context
                )
                self.assertIn(request.plan_digest, context)
                self.assertIn(old_candidate_digest, context)
                if action == "replace":
                    self.assertEqual(request.coder_scope, old_scope)
                else:
                    self.assertNotEqual(request.coder_scope, old_scope)

    def test_mismatched_request_cannot_resume_held_checkpoint(self) -> None:
        """A stale execution revision leaves the run held and launches no actor."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        held = case.fixture.state.get_state(request.run_id)
        stale_request = replace(request, execution_revision="stale-revision")
        decision = RecoveryAuthorization(
            action="retry",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Attempt a stale recovery request.",
        )

        with self.assertRaisesRegex(RunnerBlockedError, "checkpoint binding"):
            runner.resume_after_reconciliation(
                stale_request,
                decision,
                expected_version=held.version,
                command_id="stale-ready-resume",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)

    def test_candidate_drift_after_pause_blocks_authorized_resume(self) -> None:
        """Recovery reopens the retained candidate immediately before resume."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        handback = services._handback(str(uuid.uuid4()))
        paused, _ = self._pause_ready(case, runner, request, handback=handback)
        held = case.fixture.state.get_state(request.run_id)
        candidate_path = (
            Path(case.fixture.workspace.identity.root.path) / "candidate.py"
        )
        candidate_path.write_text("VALUE = 2\n", encoding="utf-8")
        decision = RecoveryAuthorization(
            action="retry",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Candidate drift must be reconciled before retry.",
        )

        with self.assertRaisesRegex(RunnerBlockedError, "candidate verification"):
            runner.resume_after_reconciliation(
                request,
                decision,
                expected_version=held.version,
                command_id="candidate-drift-ready-resume",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)

    def test_recovery_authority_source_mutation_cannot_commit_resume(self) -> None:
        """Resume keeps plan and candidate checks active across authority work."""
        for mutated_source in ("candidate", "plan"):
            with self.subTest(source=mutated_source):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                request = case._request(services)
                runner = self._runner(case, services)
                paused = self._pause_ready_after_checks(case, runner, request, services)
                held = case.fixture.state.get_state(request.run_id)
                candidate_path = (
                    Path(case.fixture.workspace.identity.root.path) / "candidate.py"
                )
                plan_path = Path(case.fixture.confirmed.source_path)

                class MutatingRecoveryAuthority(_FixtureRecoveryAuthority):
                    """Change one recovery-bound source after valid attestation."""

                    def verify_current_decision(
                        self,
                        artifacts: ArtifactStore,
                        policy: AcceptancePolicy,
                        authorized_request: StepRunRequest,
                        decision: RecoveryAuthorization,
                        checkpoint: dict[str, object],
                    ) -> str:
                        reference = super().verify_current_decision(
                            artifacts,
                            policy,
                            authorized_request,
                            decision,
                            checkpoint,
                        )
                        source_path = (
                            candidate_path
                            if mutated_source == "candidate"
                            else plan_path
                        )
                        source_path.write_bytes(
                            source_path.read_bytes()
                            + b"\n# changed after recovery attestation\n"
                        )
                        return reference

                runner.recovery_authority = MutatingRecoveryAuthority(
                    case.fixture._test_human_authority.identity
                )
                decision = RecoveryAuthorization(
                    action="retry",
                    actor=case.policy.owner_id,
                    checkpoint_digest=paused.checkpoint_digest,
                    rationale="Hold if a recovery-bound source changes during approval.",
                )
                events_before = case.fixture.state.audit_events(request.run_id)
                with (
                    case._test_authorities(),
                    self.assertRaisesRegex(
                        RunnerBlockedError,
                        "changed before resume committed",
                    ),
                ):
                    runner.resume_after_reconciliation(
                        request,
                        decision,
                        expected_version=held.version,
                        command_id=f"authority-mutated-{mutated_source}-resume",
                    )

                self.assertEqual(case.fixture.state.get_state(request.run_id), held)
                self.assertEqual(
                    case.fixture.state.audit_events(request.run_id), events_before
                )
                self.assertEqual(services.implementation_count, 0)

    def test_direct_state_resume_without_recovery_authority_stays_blocked(self) -> None:
        """A raw state transition cannot manufacture an authorized dispatch."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        held = case.fixture.state.get_state(request.run_id)
        case.fixture.state.resume_run(
            request.run_id,
            expected_version=held.version,
            stage="ready",
            command_id="unattested-direct-resume",
            actor=case.policy.runner_id,
            evidence=(paused.checkpoint_digest,),
        )

        with self.assertRaises(ReconciliationRequired):
            runner.run_step(request)

        self.assertEqual(services.implementation_count, 0)

    def test_non_owner_cannot_confirm_replacement(self) -> None:
        """Replacement needs both the configured Owner and authority proof."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        handback = services._handback(str(uuid.uuid4()))
        paused, _ = self._pause_ready(case, runner, request, handback=handback)
        held = case.fixture.state.get_state(request.run_id)
        decision = RecoveryAuthorization(
            action="replace",
            actor="unauthorized-operator",
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Attempt an unapproved session replacement.",
        )

        with self.assertRaisesRegex(RunnerBlockedError, "Owner confirmation"):
            runner.resume_after_reconciliation(
                request,
                decision,
                expected_version=held.version,
                command_id="unauthorized-replacement",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)

    def test_switch_requires_current_destination_qualification(self) -> None:
        """A profile switch fails closed when allowlist qualification is absent."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        held = case.fixture.state.get_state(request.run_id)
        services.coder_scope = services._scope("unregistered-recovery-switch")
        switched_request = replace(request, coder_scope=services.coder_scope)
        decision = RecoveryAuthorization(
            action="switch",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Attempt a destination absent from the fixture qualification set.",
        )

        with self.assertRaisesRegex(RunnerBlockedError, "failed qualification"):
            runner.resume_after_reconciliation(
                switched_request,
                decision,
                expected_version=held.version,
                command_id="unqualified-recovery-switch",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.repair_count, 0)
        self.assertEqual(services.implementation_count, 0)

    def test_changed_scope_replacement_requires_destination_qualification(self) -> None:
        """Owner replacement cannot switch to an unqualified profile silently."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        services.coder_scope = services._scope("unregistered-owner-replacement")
        replacement_request = replace(request, coder_scope=services.coder_scope)
        held = case.fixture.state.get_state(request.run_id)

        with self.assertRaisesRegex(RunnerBlockedError, "failed qualification"):
            runner.resume_after_reconciliation(
                replacement_request,
                RecoveryAuthorization(
                    action="replace",
                    actor=case.policy.owner_id,
                    checkpoint_digest=paused.checkpoint_digest,
                    rationale="Attempt replacement into an unqualified scope.",
                ),
                expected_version=held.version,
                command_id="unqualified-changed-scope-replacement",
            )

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.repair_count, 0)
        self.assertEqual(services.implementation_count, 0)

    def test_same_scope_replacement_requires_destination_qualification(self) -> None:
        """Owner replacement fails closed even when the profile scope is retained."""
        for verifier_mode in ("missing", "rejecting"):
            with self.subTest(verifier=verifier_mode):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                request = case._request(services)
                runner = self._runner(case, services)
                paused = self._pause_fix_required(case, runner, request, services)
                services.coder_session_id = str(uuid.uuid4())
                authority = runner.recovery_authority
                self.assertIsInstance(authority, _FixtureRecoveryAuthority)
                if verifier_mode == "missing":
                    authority.verify_switch_destination = None
                else:

                    def reject_destination(*_args: object) -> bool:
                        """Model a qualified verifier rejecting the destination."""
                        return False

                    authority.verify_switch_destination = reject_destination

                held = case.fixture.state.get_state(request.run_id)
                with self.assertRaisesRegex(
                    RunnerBlockedError,
                    "destination verifier|failed qualification",
                ):
                    runner.resume_after_reconciliation(
                        request,
                        RecoveryAuthorization(
                            action="replace",
                            actor=case.policy.owner_id,
                            checkpoint_digest=paused.checkpoint_digest,
                            rationale="Attempt unqualified same-scope replacement.",
                        ),
                        expected_version=held.version,
                        command_id=f"unqualified-same-scope-{verifier_mode}",
                    )

                self.assertEqual(
                    case.fixture.state.get_state(request.run_id).stage,
                    "blocked",
                )
                self.assertEqual(services.repair_count, 0)
                self.assertEqual(services.implementation_count, 0)

    def test_qualified_changed_scope_replacement_is_supported(self) -> None:
        """Qualified Owner replacement retains the fix candidate and context."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        old_session_id = services.coder_session_id
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        services.coder_scope = services._scope("recovery-switched")
        services.coder_session_id = str(uuid.uuid4())
        replacement_request = replace(request, coder_scope=services.coder_scope)
        held = case.fixture.state.get_state(request.run_id)
        runner.resume_after_reconciliation(
            replacement_request,
            RecoveryAuthorization(
                action="replace",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.checkpoint_digest,
                rationale="Replace the coder with a currently qualified profile.",
            ),
            expected_version=held.version,
            command_id="qualified-changed-scope-replacement",
        )

        with case._test_authorities():
            result = runner.run_step(replacement_request)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 1)
        self.assertNotEqual(services.coder_session_id, old_session_id)

    def test_fix_resume_revalidates_persisted_repair_context(self) -> None:
        """Tampered checkpoint instructions cannot replace authenticated context."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        original_checkpoint = json.loads(
            case.fixture.artifacts.read(paused.checkpoint_digest)
        )
        tampered_checkpoint = dict(original_checkpoint)
        tampered_checkpoint["repair_context"] = [
            "Run unrelated instructions not present in the authenticated handoff."
        ]
        tampered_digest = case.fixture.artifacts.publish(
            _canonical_json(tampered_checkpoint)
        )
        held = case.fixture.state.get_state(request.run_id)
        case.fixture.state.replace_held_checkpoint(
            request.run_id,
            expected_version=held.version,
            command_id="install-tampered-fix-checkpoint",
            actor=case.policy.runner_id,
            evidence=(
                tampered_digest,
                *tampered_checkpoint["evidence_references"],
            ),
        )
        held = case.fixture.state.get_state(request.run_id)
        runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="retry",
                actor=case.policy.owner_id,
                checkpoint_digest=tampered_digest,
                rationale="Retry only if the exact repair handoff still verifies.",
            ),
            expected_version=held.version,
            command_id="authorize-tampered-fix-context-checkpoint",
        )

        with self.assertRaises(ReconciliationRequired):
            runner.run_step(request)

        self.assertEqual(case.fixture.state.get_state(request.run_id).stage, "blocked")
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(services.repair_count, 0)

    def test_legacy_checkpoint_derives_binding_from_run_start(self) -> None:
        """Version-one checkpoints remain readable through their run binding."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused, _ = self._pause_ready(case, runner, request)
        legacy = json.loads(case.fixture.artifacts.read(paused.checkpoint_digest))
        legacy["format"] = "peach-runner-checkpoint-1"
        for field in (
            "plan_digest",
            "execution_revision",
            "check_contract_digest",
            "workspace_identity_digest",
            "coder_scope",
            "coder_attempt_id",
            "handover_scope",
            "next_step_id",
        ):
            legacy.pop(field)
        legacy_reference = case.fixture.artifacts.publish(_canonical_json(legacy))

        loaded = runner._load_recovery_checkpoint(legacy_reference)

        self.assertEqual(loaded["plan_digest"], request.plan_digest)
        self.assertEqual(loaded["execution_revision"], request.execution_revision)
        self.assertEqual(loaded["check_contract_digest"], request.check_contract_digest)
        self.assertEqual(
            loaded["workspace_identity_digest"], request.workspace_identity_digest
        )
        self.assertIsNone(loaded["coder_scope"])

    def test_legacy_fix_checkpoint_derives_scope_and_coder_attempt(self) -> None:
        """V1 and v2 checkpoints recover only their unique verified handback."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        checkpoint = json.loads(case.fixture.artifacts.read(paused.checkpoint_digest))
        expected_attempt = checkpoint["coder_attempt_id"]

        version_four = dict(checkpoint)
        version_four["format"] = "peach-runner-checkpoint-4"
        version_four.pop("next_step_id")
        version_four_loaded = runner._load_recovery_checkpoint(
            case.fixture.artifacts.publish(_canonical_json(version_four))
        )

        version_three = dict(version_four)
        version_three["format"] = "peach-runner-checkpoint-3"
        version_three.pop("handover_scope")
        version_three_loaded = runner._load_recovery_checkpoint(
            case.fixture.artifacts.publish(_canonical_json(version_three))
        )

        previous = dict(checkpoint)
        previous["format"] = "peach-runner-checkpoint-2"
        previous.pop("coder_attempt_id")
        previous.pop("handover_scope")
        previous.pop("next_step_id")
        previous_reference = case.fixture.artifacts.publish(_canonical_json(previous))
        previous_loaded = runner._load_recovery_checkpoint(previous_reference)

        legacy = dict(checkpoint)
        legacy["format"] = "peach-runner-checkpoint-1"
        for field in (
            "plan_digest",
            "execution_revision",
            "check_contract_digest",
            "workspace_identity_digest",
            "coder_scope",
            "coder_attempt_id",
            "handover_scope",
            "next_step_id",
        ):
            legacy.pop(field)
        legacy_reference = case.fixture.artifacts.publish(_canonical_json(legacy))
        legacy_loaded = runner._load_recovery_checkpoint(legacy_reference)

        self.assertIsNone(version_four_loaded["next_step_id"])
        self.assertIsNone(version_three_loaded["handover_scope"])
        self.assertIsNone(version_three_loaded["next_step_id"])
        for loaded in (previous_loaded, legacy_loaded):
            self.assertEqual(loaded["coder_attempt_id"], expected_attempt)
            self.assertEqual(loaded["coder_scope"], asdict(services.coder_scope))

    def test_legacy_repair_context_without_trigger_id_fails_closed(self) -> None:
        """Unbound V1 repair contexts cannot authorize recovery or replay."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        checkpoint = json.loads(case.fixture.artifacts.read(paused.checkpoint_digest))
        events = case.fixture.state.audit_events(request.run_id)
        trigger_event = next(
            event for event in events if event.event_type == "self_review_findings"
        )
        legacy_context = json.loads(
            case.fixture.artifacts.read(trigger_event.evidence[-1])
        )
        original_context_reference = trigger_event.evidence[-1]
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair context reference differs from its event",
        ):
            runner._load_repair_context(
                request,
                replace(trigger_event, run_id="another-run"),
                events,
                original_context_reference,
            )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair context reference differs from its event",
        ):
            runner._load_repair_context(
                request,
                replace(
                    trigger_event,
                    evidence=(
                        *trigger_event.evidence[:-1],
                        trigger_event.evidence[0],
                    ),
                ),
                events,
                original_context_reference,
            )

        empty_context = dict(legacy_context)
        empty_context["finding_ids"] = []
        empty_context_reference = case.fixture.artifacts.publish(
            _canonical_json(empty_context)
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair context omits its triggering finding",
        ):
            runner._load_repair_context(
                request,
                replace(
                    trigger_event,
                    evidence=(*trigger_event.evidence[:-1], empty_context_reference),
                ),
                events,
                empty_context_reference,
            )

        duplicate_context = dict(legacy_context)
        original_references = duplicate_context["evidence_references"]
        duplicate_context["evidence_references"] = [
            original_references[0],
            original_references[0],
            *original_references[2:],
        ]
        duplicate_context_reference = case.fixture.artifacts.publish(
            _canonical_json(duplicate_context)
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair context fields are malformed",
        ):
            runner._load_repair_context(
                request,
                replace(
                    trigger_event,
                    evidence=(
                        *duplicate_context["evidence_references"],
                        duplicate_context_reference,
                    ),
                ),
                events,
                duplicate_context_reference,
            )

        source_event = next(
            event
            for event in events
            if event.event_type == "coder_handback"
            and event.attempt_id == legacy_context["coder_attempt_id"]
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair context is not bound to its event",
        ):
            runner._load_repair_context(
                request,
                replace(trigger_event, version=source_event.version),
                events,
                original_context_reference,
            )

        rebound_context = dict(legacy_context)
        rebound_context["trigger"] = "repair_context_saved"
        rebound_attempt_id = str(uuid.uuid4())
        rebound_context["trigger_attempt_id"] = rebound_attempt_id
        rebound_reference = case.fixture.artifacts.publish(
            _canonical_json(rebound_context)
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Saved repair context names another coder attempt",
        ):
            runner._load_repair_context(
                request,
                replace(
                    trigger_event,
                    event_type="repair_context_saved",
                    attempt_id=rebound_attempt_id,
                    command_id=(
                        f"runner:{request.run_id}:{request.step_id}:"
                        f"repair_context_saved:{rebound_attempt_id}"
                    ),
                    evidence=(*trigger_event.evidence[:-1], rebound_reference),
                ),
                events,
                rebound_reference,
            )

        legacy_context["format"] = "peach-runner-repair-context-1"
        legacy_context.pop("trigger_attempt_id")
        legacy_reference = case.fixture.artifacts.publish(
            _canonical_json(legacy_context)
        )
        with self.assertRaises(report_module.FinalReportError):
            report_module._read_repair_context_record(
                case.fixture.artifacts,
                legacy_reference,
            )
        legacy_trigger = replace(
            trigger_event,
            evidence=(*trigger_event.evidence[:-1], legacy_reference),
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Repair context evidence has an unsupported format",
        ):
            runner._load_repair_context(
                request,
                legacy_trigger,
                events,
                legacy_reference,
                expected_attempt_id=checkpoint["coder_attempt_id"],
            )

    def test_authorized_fix_retry_rebuilds_exact_handback_and_findings(self) -> None:
        """A fix-required retry uses the retained session and repair evidence."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        held = case.fixture.state.get_state(request.run_id)
        decision = RecoveryAuthorization(
            action="retry",
            actor=case.policy.owner_id,
            checkpoint_digest=paused.checkpoint_digest,
            rationale="Retry the authorized fix in the exact retained coder session.",
        )
        runner.resume_after_reconciliation(
            request,
            decision,
            expected_version=held.version,
            command_id="owner-authorized-fix-retry",
        )

        with case._test_authorities():
            result = runner.run_step(request)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(services.repair_count, 1)
        self.assertEqual(services.implementation_count, 0)
        self.assertEqual(
            services.repair_finding_ids,
            [("recovery-finding-1",)],
        )

    def test_fix_required_switch_and_replacement_use_retained_candidate(self) -> None:
        """A new coder cannot reuse the interrupted session or lose its context."""
        for action in ("switch", "replace"):
            with self.subTest(action=action):
                case = self._case()
                services = stage_tests._SyntheticServices(
                    case.fixture,
                    case.binding_template,
                    case.policy,
                    fail_first_check=False,
                )
                old_session_id = services.coder_session_id
                old_scope = services.coder_scope
                request = case._request(services)
                runner = self._runner(case, services)
                paused = self._pause_fix_required(case, runner, request, services)
                if action == "switch":
                    services.coder_scope = services._scope("recovery-switched")
                    request = replace(request, coder_scope=services.coder_scope)
                services.coder_session_id = str(uuid.uuid4())
                request = replace(
                    request,
                    implementation_prompt=(
                        "Fix recovery-finding-1 using the retained checkpoint context."
                    ),
                )
                if action == "replace":
                    self.assertEqual(request.coder_scope, old_scope)

                held = case.fixture.state.get_state(request.run_id)
                decision = RecoveryAuthorization(
                    action=action,
                    actor=case.policy.owner_id,
                    checkpoint_digest=paused.checkpoint_digest,
                    rationale=f"Owner authorized {action} with retained work.",
                )
                runner.resume_after_reconciliation(
                    request,
                    decision,
                    expected_version=held.version,
                    command_id=f"owner-authorized-fix-{action}",
                )

                with case._test_authorities():
                    result = runner.run_step(request)

                self.assertEqual(result.decision.action, "accept_pass")
                self.assertEqual(services.implementation_count, 0)
                self.assertEqual(services.repair_count, 1)
                self.assertEqual(
                    services.repair_finding_ids,
                    [("recovery-finding-1",)],
                )
                self.assertIn(
                    "Fix the retained recovery finding.",
                    services.repair_contexts[0],
                )
                self.assertNotEqual(services.coder_session_id, old_session_id)

    def test_rejected_context_rebuild_keeps_prior_scope_after_authorized_switch(
        self,
    ) -> None:
        """Rejection recovery replays older contexts bound to the prior scope."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        paused = self._pause_fix_required(case, runner, request, services)
        services.coder_scope = services._scope("recovery-switched")
        request = replace(request, coder_scope=services.coder_scope)
        services.coder_session_id = str(uuid.uuid4())
        held = case.fixture.state.get_state(request.run_id)
        runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="switch",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.checkpoint_digest,
                rationale="Use the previously qualified switched scope.",
            ),
            expected_version=held.version,
            command_id="owner-authorized-switch-before-rejection",
        )
        services.reject_first_acceptance = True

        with case._test_authorities():
            result = runner.run_step(request)

        self.assertEqual(result.decision.action, "accept_pass")
        events = case.fixture.state.audit_events(request.run_id)
        rejection_event = next(
            event for event in events if event.event_type == "step_rejected"
        )

        # Model interruption after the rejection event commits but before the
        # following repair_context_saved event can be written.
        with case._test_authorities():
            (
                finding_ids,
                repair_context,
                _session_id,
                _candidate_digest,
                _context_reference,
                _evidence_references,
                attempt_id,
                _review_history,
                _prior_dispositions,
            ) = runner._rebuild_rejected_repair_context(
                request,
                rejection_event,
                events[: rejection_event.version],
            )

        self.assertIsNotNone(attempt_id)
        self.assertIn("recovery-finding-1", finding_ids)
        self.assertIn("Fix the retained recovery finding.", repair_context)
        self.assertIn(
            "Owner rejection rationale: The owner requested one more implementation pass.",
            repair_context,
        )

        latest_handback = next(
            event
            for event in reversed(events[: rejection_event.version])
            if event.event_type == "coder_handback"
        )
        binding_document = json.loads(
            case.fixture.artifacts.read(latest_handback.evidence[2])
        )
        binding_document["scope"]["profile_id"] = "forged-current-scope"
        forged_binding_reference = case.fixture.artifacts.publish(
            _canonical_json(binding_document)
        )
        forged_handback = replace(
            latest_handback,
            evidence=(
                *latest_handback.evidence[:2],
                forged_binding_reference,
            ),
        )
        forged_events = tuple(
            forged_handback if event is latest_handback else event
            for event in events[: rejection_event.version]
        )
        with self.assertRaisesRegex(
            RunnerBlockedError,
            "Session preflight differs from its role turn",
        ):
            runner._rebuild_rejected_repair_context(
                request,
                rejection_event,
                forged_events,
            )

    def test_rejected_context_rebuild_rejects_handback_without_unique_start(
        self,
    ) -> None:
        """Rejection recovery enforces the shared coder-start lineage rule."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        services.reject_first_acceptance = True

        with case._test_authorities():
            runner.run_step(request)

        events = case.fixture.state.audit_events(request.run_id)
        rejection_event = next(
            event for event in events if event.event_type == "step_rejected"
        )
        prior_events = events[: rejection_event.version - 1]
        source_handback = next(
            event
            for event in reversed(prior_events)
            if event.event_type == "coder_handback"
        )
        malformed_history = tuple(
            event
            for event in prior_events
            if not (
                event.event_type == "coder_attempt_started"
                and event.attempt_id == source_handback.attempt_id
            )
        )

        with case._test_authorities():
            with self.assertRaisesRegex(
                RunnerBlockedError,
                "Rejected-step repair history is malformed",
            ):
                runner._rebuild_rejected_repair_context(
                    request,
                    rejection_event,
                    malformed_history,
                )

    def test_rejected_context_switch_recovers_after_rebuild_interruption(
        self,
    ) -> None:
        """An authorized scope switch can resume a committed rejection."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        services.reject_first_acceptance = True
        persist_context = runner._persist_repair_context_record

        def interrupt_rejection_rebuild(*args: object, **kwargs: object) -> str:
            """Cut execution after rejection commit but before repair save."""
            rejection_committed = any(
                event.event_type == "step_rejected"
                for event in case.fixture.state.audit_events(request.run_id)
            )
            if kwargs.get("trigger") == "repair_context_saved" and rejection_committed:
                raise RuntimeError("synthetic rejection recovery interruption")
            return persist_context(*args, **kwargs)  # type: ignore[arg-type]

        runner._persist_repair_context_record = interrupt_rejection_rebuild  # type: ignore[method-assign]
        with self.assertRaises(ReconciliationRequired) as paused:
            with case._test_authorities():
                runner.run_step(request)
        runner._persist_repair_context_record = persist_context

        services.reject_first_acceptance = False
        services.coder_scope = services._scope("recovery-switched")
        services.coder_session_id = str(uuid.uuid4())
        request = replace(request, coder_scope=services.coder_scope)
        held = case.fixture.state.get_state(request.run_id)
        assert held is not None
        runner.resume_after_reconciliation(
            request,
            RecoveryAuthorization(
                action="switch",
                actor=case.policy.owner_id,
                checkpoint_digest=paused.exception.checkpoint_digest,
                rationale="Switch after rejection while retaining its review findings.",
            ),
            expected_version=held.version,
            command_id="owner-switch-after-rejection-rebuild-cut",
        )

        with case._test_authorities():
            result = runner.run_step(request)

        self.assertEqual(result.decision.action, "accept_pass")
        self.assertEqual(services.repair_count, 1)
        self.assertIn(
            "The owner requested one more implementation pass.",
            "\n".join(services.repair_contexts[0]),
        )
        events = case.fixture.state.audit_events(request.run_id)
        rejection = next(
            event for event in events if event.event_type == "step_rejected"
        )
        rejection_review = next(
            event
            for event in reversed(events[: rejection.version - 1])
            if event.event_type == "review_recorded"
        )
        self.assertIn(
            rejection_review.evidence[0],
            result.review.envelope.prior_review_digests,
        )
        rebuilt = next(
            event
            for event in events
            if event.event_type == "repair_context_saved"
            and event.version
            > next(
                rejection.version
                for rejection in events
                if rejection.event_type == "step_rejected"
            )
        )
        self.assertTrue(rebuilt.evidence)

    def test_rejected_context_rebuild_rejects_extra_decision_evidence(self) -> None:
        """Live rejection recovery matches the decision's ordered evidence."""
        case = self._case()
        services = stage_tests._SyntheticServices(
            case.fixture,
            case.binding_template,
            case.policy,
            fail_first_check=False,
        )
        request = case._request(services)
        runner = self._runner(case, services)
        services.reject_first_acceptance = True

        with case._test_authorities():
            runner.run_step(request)

        events = case.fixture.state.audit_events(request.run_id)
        rejection_event = next(
            event for event in events if event.event_type == "step_rejected"
        )
        prior_events = events[: rejection_event.version - 1]
        extra_reference = case.fixture.artifacts.publish(
            b"unrelated rejection evidence"
        )
        malformed_rejection = replace(
            rejection_event,
            evidence=(*rejection_event.evidence, extra_reference),
        )

        with case._test_authorities():
            with self.assertRaisesRegex(
                RunnerBlockedError,
                "Rejected-step decision evidence is malformed",
            ):
                runner._rebuild_rejected_repair_context(
                    request,
                    malformed_rejection,
                    prior_events,
                )

        decision_document = json.loads(
            case.fixture.artifacts.read(rejection_event.evidence[0])
        )
        decision_document["evidence_references"].append(extra_reference)
        declared_extra_reference = case.fixture.artifacts.publish(
            _canonical_json(decision_document)
        )
        malformed_declared_rejection = replace(
            rejection_event,
            evidence=(
                declared_extra_reference,
                *decision_document["evidence_references"],
            ),
        )
        with case._test_authorities():
            with self.assertRaisesRegex(
                RunnerBlockedError,
                "Rejected-step decision history is invalid",
            ):
                runner._rebuild_rejected_repair_context(
                    request,
                    malformed_declared_rejection,
                    prior_events,
                )


if __name__ == "__main__":
    unittest.main()
