"""Exercise authenticated recovery of Runner checkpoints and retained work."""

from __future__ import annotations

import json
import unittest
import uuid
from dataclasses import asdict, replace
from pathlib import Path

import test_runner_stages as stage_tests
from peach.artifacts import ArtifactStore, RunLifecycleConflictError
from peach.decisions import AcceptancePolicy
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
from peach.sessions import SessionScope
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
            "format": "fixture-recovery-attestation-1",
            "policy_digest": policy.digest,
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
        finding_ids = ("recovery-finding-1",)
        repair_context = ("Fix the retained recovery finding.",)
        repair_context_reference = runner._persist_repair_context(
            request,
            handback,
            binding_reference,
            trigger="self_review_findings",
            finding_ids=finding_ids,
            repair_context=repair_context,
            evidence_references=(handback.evidence_reference, self_review_evidence),
        )
        runner._transition(
            request,
            stage="fix_required",
            event_type="self_review_findings",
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
                evidence_references=(handback.evidence_reference, check_evidence),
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

        previous = dict(checkpoint)
        previous["format"] = "peach-runner-checkpoint-2"
        previous.pop("coder_attempt_id")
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
        ):
            legacy.pop(field)
        legacy_reference = case.fixture.artifacts.publish(_canonical_json(legacy))
        legacy_loaded = runner._load_recovery_checkpoint(legacy_reference)

        for loaded in (previous_loaded, legacy_loaded):
            self.assertEqual(loaded["coder_attempt_id"], expected_attempt)
            self.assertEqual(loaded["coder_scope"], asdict(services.coder_scope))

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


if __name__ == "__main__":
    unittest.main()
