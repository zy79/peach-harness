"""Integrated synthetic closed-loop and final-report tests for IP-06E."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import closing, contextmanager
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from typing import Iterator
from unittest.mock import patch

import test_step_acceptance as acceptance_fixtures
from test_runner_stages import _AttemptGate, _SyntheticServices

from peach import decisions as decisions_module
import peach.runner as runner_module
from peach.artifacts import RawLogExpiredError, RunLifecycleConflictError
from peach.candidate import workspace_identity_digest
from peach.checks import (
    CheckReceiptVerificationError,
    RequiredCheck,
    _validate_persisted_check_receipt,
)
from peach.report import (
    FinalReportError,
    _load_final_report_document,
    _seal_final_report_document,
    _validate_report_acceptance_history,
    _validate_report_review_history,
    _load_report_review,
    load_final_check_attempt,
    load_final_report,
    seal_final_check_attempt,
    seal_final_report,
    validate_final_report_for_completion,
)
from peach.runner import Runner, RunnerBlockedError, StepRunRequest
from peach.sessions import HandoverPacket, HandoverReceipt, SessionScope
from peach.state import StateStore


class _WorkflowServices(_SyntheticServices):
    """Bind the shared stage fixtures to the request's actual plan step."""

    def prepare_evaluation(self, request, handback, policy):
        """Return a unique evaluation binding for the current ordered step."""
        binding = super().prepare_evaluation(request, handback, policy)
        return replace(
            binding,
            run_id=request.run_id,
            step_id=request.step_id,
            plan_digest=request.plan_digest,
            execution_revision=request.execution_revision,
            check_contract_digest=request.check_contract_digest,
            workspace_identity_digest=request.workspace_identity_digest,
            evaluation_id=f"workflow:{request.step_id}:{self.check_count + 1}",
        )


class WorkflowTests(unittest.TestCase):
    """Verify full-plan closure, cumulative checks, and report sealing gates."""

    def setUp(self) -> None:
        self.fixture = acceptance_fixtures.StepAcceptanceTests(
            "test_zero_finding_pass_accepts_and_records_all_evidence"
        )
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.run_id = "workflow-final-report-run"
        self.binding_template, self.policy = self.fixture._start_evaluation_run(
            self.run_id,
            "workflow-evaluation-template",
        )
        self.gate = _AttemptGate()

    @contextmanager
    def _test_authorities(self) -> Iterator[None]:
        """Register fixture-only decision evidence authorities."""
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

    def _request(
        self,
        services: _WorkflowServices,
        step_index: int,
    ) -> StepRunRequest:
        """Build the exact source-ordered step request and handover boundary."""
        item = self.fixture.items[step_index]
        next_item = (
            self.fixture.items[step_index + 1]
            if step_index + 1 < len(self.fixture.items)
            else None
        )
        return StepRunRequest(
            run_id=self.run_id,
            step_id=item.id,
            plan_digest=self.fixture.confirmed.artifact_digest,
            execution_revision=self.fixture.confirmed.execution_revision,
            check_contract_digest=self.fixture.contract_digest,
            workspace_identity_digest=workspace_identity_digest(self.fixture.workspace),
            implementation_prompt=f"Implement {item.id} in the fixture.",
            reviewer_prompt=f"Review the exact candidate for {item.id}.",
            coder_scope=services.coder_scope,
            next_step_id=next_item.id if next_item is not None else None,
            handover_scope=(services.handover_scope if next_item is not None else None),
            max_fix_attempts=2,
            max_review_attempts=2,
        )

    def _run_steps(self):
        """Accept every plan step in order using fresh synthetic sessions."""
        services_by_step: list[_WorkflowServices] = []
        requests: list[StepRunRequest] = []
        results = []
        previous_handover_scope: SessionScope | None = None
        for index, item in enumerate(self.fixture.items):
            services = _WorkflowServices(
                self.fixture,
                self.binding_template,
                self.policy,
                fail_check_numbers=frozenset(),
            )
            if previous_handover_scope is not None:
                services.coder_scope = previous_handover_scope
            request = self._request(services, index)
            runner = Runner(
                self.fixture.state,
                self.fixture.workspace,
                self.policy,
                services,
                self.gate,
            )
            with self._test_authorities():
                result = runner.run_step(request)
            services_by_step.append(services)
            requests.append(request)
            results.append(result)
            previous_handover_scope = services.handover_scope
        return services_by_step, requests, results

    def _capture_open_completion_report(self) -> tuple[str, tuple]:
        """Seal a valid report while leaving its plan-bound run open."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        reports: list[str] = []

        def stop_before_end(_run_id, **kwargs):
            reports.extend(kwargs["evidence"])
            raise RuntimeError("captured report before terminal commit")

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "end_run", stop_before_end),
            self.assertRaisesRegex(RuntimeError, "captured report"),
        ):
            runner.complete_plan(requests[-1])
        self.assertEqual(len(reports), 1)
        return reports[0], self.fixture.state.audit_events(self.run_id)

    def _complete_plan(self) -> str:
        """Complete the fixture plan and return its publicly loadable report."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        with self._test_authorities():
            completion = runner.complete_plan(requests[-1])
        return completion.report_digest

    def _reopen_as_schema_v1_completed_report(
        self, report_reference: str, *, retain_accepted_history: bool
    ) -> StateStore:
        """Migrate a report-bearing run with selected legacy audit history."""
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        database_path = self.fixture.state._database
        history = self.fixture.state.audit_events(self.run_id)
        start_actor = history[0].actor
        terminal_version = history[-1].version + 1
        with closing(sqlite3.connect(database_path)) as database, database:
            if not retain_accepted_history:
                database.execute(
                    "DELETE FROM audit_events WHERE run_id = ?", (self.run_id,)
                )
                database.execute(
                    """INSERT INTO audit_events (
                           run_id, version, stage, command_id, actor, event_type,
                           timestamp, attempt_id, evidence
                       ) VALUES (?, 1, 'ready', 'legacy-start', ?, 'run_started',
                                 '2026-01-01T00:00:00+00:00', NULL, '[]')""",
                    (self.run_id, start_actor),
                )
                terminal_version = 2
            database.execute("DROP TABLE legacy_unverified_completions")
            database.execute(
                """INSERT INTO audit_events (
                       run_id, version, stage, command_id, actor, event_type,
                       timestamp, attempt_id, evidence
                   ) VALUES (?, ?, 'completed', 'legacy-complete', ?,
                             'run_completed', ?, NULL, ?)""",
                (
                    self.run_id,
                    terminal_version,
                    start_actor,
                    report["completed_at"],
                    json.dumps([report_reference]),
                ),
            )
            database.execute(
                """UPDATE run_state SET version = ?, stage = 'completed',
                           ended = 0, ended_at = NULL, resumable = 1
                   WHERE run_id = ?""",
                (terminal_version, self.run_id),
            )
            database.execute("PRAGMA user_version = 1")
        return StateStore(database_path.parent)

    def _reseal_report_for_history(
        self,
        report_reference: str,
        events: tuple,
    ) -> tuple[str, tuple]:
        """Update report and final-check event references after reindexing."""
        report = json.loads(
            json.dumps(
                _load_final_report_document(self.fixture.artifacts, report_reference)
            )
        )
        attempt = load_final_check_attempt(
            self.fixture.artifacts,
            report["completion_checks"]["attempt_reference"],
        )
        old_to_new = {
            event.version: index for index, event in enumerate(events, start=1)
        }
        for step in report["steps"]:
            step["accepted_event_version"] = old_to_new[step["accepted_event_version"]]
        attempt["handback_event_version"] = old_to_new[
            attempt["handback_event_version"]
        ]
        attempt_reference = seal_final_check_attempt(self.fixture.artifacts, attempt)
        report["completion_checks"]["attempt_reference"] = attempt_reference
        updated_events = [
            replace(event, version=index) for index, event in enumerate(events, start=1)
        ]
        for index, event in enumerate(updated_events):
            if event.event_type == "plan_final_checks_passed":
                updated_events[index] = replace(
                    event,
                    evidence=(attempt_reference, *event.evidence[1:]),
                )
        return (
            _seal_final_report_document(self.fixture.artifacts, report),
            tuple(updated_events),
        )

    def _assert_open_history_rejected(
        self,
        report_reference: str,
        events: tuple,
        message: str,
    ) -> None:
        """Replay one substituted open history through the public validator."""
        current_state = self.fixture.state.get_state(self.run_id)
        replay_state = replace(current_state, version=len(events))
        original_audit_events = self.fixture.state.audit_events
        original_get_state = self.fixture.state.get_state

        def replay_events(run_id):
            return events if run_id == self.run_id else original_audit_events(run_id)

        def replay_state_for_run(run_id):
            return replay_state if run_id == self.run_id else original_get_state(run_id)

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "audit_events", replay_events),
            patch.object(self.fixture.state, "get_state", replay_state_for_run),
            self.assertRaisesRegex(FinalReportError, message),
        ):
            validate_final_report_for_completion(
                self.fixture.artifacts,
                self.fixture.state,
                report_reference,
                run_id=self.run_id,
                events=events,
                run_state=replay_state,
            )

    def _validate_open_history(self, report_reference: str, events: tuple) -> dict:
        """Replay one synthetic history through the public completion guard."""
        current_state = self.fixture.state.get_state(self.run_id)
        replay_state = replace(current_state, version=len(events))
        original_audit_events = self.fixture.state.audit_events
        original_get_state = self.fixture.state.get_state

        def replay_events(run_id):
            return events if run_id == self.run_id else original_audit_events(run_id)

        def replay_state_for_run(run_id):
            return replay_state if run_id == self.run_id else original_get_state(run_id)

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "audit_events", replay_events),
            patch.object(self.fixture.state, "get_state", replay_state_for_run),
        ):
            return validate_final_report_for_completion(
                self.fixture.artifacts,
                self.fixture.state,
                report_reference,
                run_id=self.run_id,
                events=events,
                run_state=replay_state,
            )

    def _publish_rebound_decision_report(
        self,
        report: dict[str, object],
        step_index: int,
        decision: dict[str, object],
    ) -> tuple[str, object, object]:
        """Rebind a test decision through its report and accepted audit row."""
        original_events = self.fixture.state.audit_events(self.run_id)
        original_report = json.loads(json.dumps(report))
        target_step = original_report["steps"][step_index]
        target_step_id = target_step["step_id"]
        new_decision_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(decision)
        )
        target_step["decision_digest"] = new_decision_digest
        target_step["evidence_references"] = [
            new_decision_digest,
            *decision["evidence_references"],
        ]
        for item in original_report["items"]:
            if item["related_step_id"] == target_step_id:
                item["evidence_references"] = list(target_step["evidence_references"])
        report_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(original_report)
        )
        accepted_event = original_events[target_step["accepted_event_version"] - 1]
        terminal_event = original_events[-1]
        with closing(sqlite3.connect(self.fixture.state._database)) as database:
            with database:
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps(
                            [new_decision_digest, *decision["evidence_references"]]
                        ),
                        self.run_id,
                        accepted_event.version,
                    ),
                )
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (json.dumps([report_digest]), self.run_id, terminal_event.version),
                )
        return report_digest, accepted_event, terminal_event

    def _restore_rebound_decision_report(self, accepted_event, terminal_event) -> None:
        """Restore original acceptance and terminal rows after one forgery test."""
        with closing(sqlite3.connect(self.fixture.state._database)) as database:
            with database:
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps(accepted_event.evidence),
                        self.run_id,
                        accepted_event.version,
                    ),
                )
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps(terminal_event.evidence),
                        self.run_id,
                        terminal_event.version,
                    ),
                )

    def _rebind_cumulative_receipt_attempt(
        self,
        binding: decisions_module.EvaluationBinding,
        attestation: dict[str, object],
        required_check: RequiredCheck,
        receipt_index: int,
        attempt_id: str,
    ) -> tuple[str, dict[str, str]]:
        """Publish a coherent receipt replacement using a chosen attempt ID."""
        receipts = attestation["receipts"]
        attempt_ids = attestation["attempt_ids"]
        used_attempt_ids = attestation["used_attempt_ids"]
        if not isinstance(receipts, list) or not isinstance(attempt_ids, list):
            raise AssertionError("Fixture cumulative attestation is malformed")
        if not isinstance(used_attempt_ids, list):
            raise AssertionError("Fixture cumulative used-attempt list is malformed")
        old_receipt = receipts[receipt_index]
        old_attempt_id = old_receipt["attempt_id"]
        replacement = acceptance_fixtures._publish_fixture_check_receipt(
            self.fixture.artifacts,
            binding,
            required_check,
            attempt_id,
        )
        receipts[receipt_index] = {
            **old_receipt,
            "receipt_digest": replacement.receipt_digest,
            "attempt_id": attempt_id,
        }
        attestation["attempt_ids"] = [
            attempt_id if value == old_attempt_id else value for value in attempt_ids
        ]
        attestation["used_attempt_ids"] = [
            attempt_id if value == old_attempt_id else value
            for value in used_attempt_ids
        ]
        attestation["attempt_set_digest"] = hashlib.sha256(
            acceptance_fixtures._json_bytes(attestation["attempt_ids"])
        ).hexdigest()
        new_attestation_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(attestation)
        )
        return new_attestation_reference, {
            old_receipt["receipt_digest"]: replacement.receipt_digest
        }

    def test_final_attempt_rejects_unlinked_coder_handback_output(self) -> None:
        """A resealed attempt cannot substitute arbitrary coder output."""
        report_reference, events = self._capture_open_completion_report()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        completion = report["completion_checks"]
        attempt = load_final_check_attempt(
            self.fixture.artifacts, completion["attempt_reference"]
        )
        handback_version = attempt["handback_event_version"]
        handback_event = events[handback_version - 1]
        binding = json.loads(self.fixture.artifacts.read(handback_event.evidence[2]))
        arbitrary_output = self.fixture.artifacts.publish(b"unrelated coder output")
        binding["handback_evidence_reference"] = arbitrary_output
        encoded_binding = json.dumps(
            binding,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        substituted_binding = self.fixture.artifacts.publish(encoded_binding)
        attempt["handback_evidence_references"] = [
            arbitrary_output,
            attempt["handback_evidence_references"][1],
            substituted_binding,
        ]
        attempt_reference = seal_final_check_attempt(self.fixture.artifacts, attempt)
        report["completion_checks"]["attempt_reference"] = attempt_reference
        substituted_report = _seal_final_report_document(self.fixture.artifacts, report)
        patched_events = list(events)
        patched_events[handback_version - 1] = replace(
            handback_event,
            evidence=(
                arbitrary_output,
                handback_event.evidence[1],
                substituted_binding,
            ),
        )
        check_index = next(
            index
            for index, event in enumerate(patched_events)
            if event.event_type == "plan_final_checks_passed"
        )
        patched_events[check_index] = replace(
            patched_events[check_index],
            evidence=(attempt_reference, *patched_events[check_index].evidence[1:]),
        )

        self._assert_open_history_rejected(
            substituted_report,
            tuple(patched_events),
            "matching clear self-review",
        )

    def test_completion_replay_requires_each_interstep_handover(self) -> None:
        """A final report cannot close a history missing a required transfer."""
        report_reference, events = self._capture_open_completion_report()
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        shortened_history = tuple(
            event for index, event in enumerate(events) if index != handover_index
        )
        report_reference, reindexed_history = self._reseal_report_for_history(
            report_reference, shortened_history
        )

        self._assert_open_history_rejected(
            report_reference,
            reindexed_history,
            "no immediate handover",
        )

    def test_completion_replay_rejects_a_receipted_handover_for_another_step(
        self,
    ) -> None:
        """A valid receipt cannot make a packet for the wrong step acceptable."""
        report_reference, events = self._capture_open_completion_report()
        handover_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "handover_confirmed"
        )
        handover_event = events[handover_index]
        packet_document = json.loads(
            self.fixture.artifacts.read(handover_event.evidence[0])
        )
        receipt_document = json.loads(
            self.fixture.artifacts.read(handover_event.evidence[1])
        )
        packet_data = packet_document["packet"]
        packet_data["source_scope"] = SessionScope(**packet_data["source_scope"])
        packet_data["recipient_scope"] = SessionScope(**packet_data["recipient_scope"])
        payload = json.loads(packet_data["payload_json"])
        payload["next_step_id"] = "UNRELATED-STEP"
        packet_data["payload_json"] = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        packet = HandoverPacket(**packet_data)
        receipt_data = receipt_document["receipt"]
        receipt_data["recipient_scope"] = SessionScope(
            **receipt_data["recipient_scope"]
        )
        receipt_data["handover_digest"] = packet.digest
        receipt = HandoverReceipt(**receipt_data)
        encoded_packet = json.dumps(
            {"format": "peach-handover-packet-1", "packet": asdict(packet)},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        encoded_receipt = json.dumps(
            {"format": "peach-handover-receipt-1", "receipt": asdict(receipt)},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        packet_reference = self.fixture.artifacts.publish(encoded_packet)
        receipt_reference = self.fixture.artifacts.publish(encoded_receipt)
        events = list(events)
        events[handover_index] = replace(
            handover_event,
            evidence=(
                packet_reference,
                receipt_reference,
                *handover_event.evidence[2:],
            ),
        )

        self._assert_open_history_rejected(
            report_reference,
            tuple(events),
            "Handover packet differs from its acceptance",
        )

    def test_completion_replay_requires_each_accepted_step_lifecycle(self) -> None:
        """Acceptance cannot survive removal of its coder and test evidence."""
        report_reference, events = self._capture_open_completion_report()
        first_step_id = self.fixture.items[0].id
        first_evaluation = next(
            event for event in events if event.event_type == "evaluation_started"
        )
        required_types = {
            "coder_attempt_started",
            "coder_handback",
            "self_review_clear",
            "checks_passed",
        }
        shortened_history = tuple(
            event
            for event in events
            if not (
                event.version < first_evaluation.version
                and decisions_module._event_step_id(event) == first_step_id
                and event.event_type in required_types
            )
        )
        report_reference, reindexed_history = self._reseal_report_for_history(
            report_reference, shortened_history
        )

        self._assert_open_history_rejected(
            report_reference,
            reindexed_history,
            "no matching coder handback",
        )

    def test_completion_replay_rejects_misbound_self_review_record(self) -> None:
        """A clear event must retain a record for its accepted coder candidate."""
        report_reference, events = self._capture_open_completion_report()
        step_id = self.fixture.items[0].id
        self_review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "self_review_clear"
            and decisions_module._event_step_id(event) == step_id
        )
        self_review_event = events[self_review_index]
        record = json.loads(self.fixture.artifacts.read(self_review_event.evidence[2]))
        record["candidate_digest"] = "0" * 64
        forged_reference = self.fixture.artifacts.publish(
            json.dumps(
                record,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        forged_events = list(events)
        forged_events[self_review_index] = replace(
            self_review_event,
            evidence=(*self_review_event.evidence[:2], forged_reference),
        )

        self._assert_open_history_rejected(
            report_reference,
            tuple(forged_events),
            "self-review handback differs from its audit event",
        )

    def test_completion_replay_rejects_self_review_and_check_attempt_reuse(
        self,
    ) -> None:
        """Distinct accepted self-review and test attempts need distinct IDs."""
        report_reference, events = self._capture_open_completion_report()
        step_id = self.fixture.items[0].id
        self_review_event = next(
            event
            for event in events
            if event.event_type == "self_review_clear"
            and decisions_module._event_step_id(event) == step_id
        )
        checks_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "checks_passed"
            and decisions_module._event_step_id(event) == step_id
        )
        checks_event = events[checks_index]
        checks_record = json.loads(
            self.fixture.artifacts.read(checks_event.evidence[-1])
        )
        checks_record["attempt_id"] = self_review_event.attempt_id
        checks_record_reference = self.fixture.artifacts.publish(
            json.dumps(
                checks_record,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        forged_events = list(events)
        forged_events[checks_index] = replace(
            checks_event,
            attempt_id=self_review_event.attempt_id,
            evidence=(*checks_event.evidence[:-1], checks_record_reference),
        )

        self._assert_open_history_rejected(
            report_reference,
            tuple(forged_events),
            "reuse one attempt identity",
        )

    def test_completion_replay_rejects_role_attempt_reuse_across_steps(
        self,
    ) -> None:
        """Accepted attempts stay unique across the complete ordered plan."""
        report_reference, events = self._capture_open_completion_report()
        first_step_id, second_step_id = (item.id for item in self.fixture.items[:2])
        first_self_review = next(
            event
            for event in events
            if event.event_type == "self_review_clear"
            and decisions_module._event_step_id(event) == first_step_id
        )
        second_self_review_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "self_review_clear"
            and decisions_module._event_step_id(event) == second_step_id
        )
        second_self_review = events[second_self_review_index]
        second_self_review_record = json.loads(
            self.fixture.artifacts.read(second_self_review.evidence[2])
        )
        second_self_review_record["attempt_id"] = first_self_review.attempt_id
        second_self_review_reference = self.fixture.artifacts.publish(
            json.dumps(
                second_self_review_record,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )

        second_checks_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "checks_passed"
            and decisions_module._event_step_id(event) == second_step_id
        )
        second_checks = events[second_checks_index]
        second_checks_record = json.loads(
            self.fixture.artifacts.read(second_checks.evidence[-1])
        )
        second_checks_record["self_review_attempt_id"] = first_self_review.attempt_id
        second_checks_record["self_review_record_reference"] = (
            second_self_review_reference
        )
        second_checks_reference = self.fixture.artifacts.publish(
            json.dumps(
                second_checks_record,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )

        forged_events = list(events)
        forged_events[second_self_review_index] = replace(
            second_self_review,
            attempt_id=first_self_review.attempt_id,
            evidence=(
                *second_self_review.evidence[:2],
                second_self_review_reference,
            ),
        )
        forged_events[second_checks_index] = replace(
            second_checks,
            evidence=(
                *second_checks.evidence[:-2],
                second_self_review_reference,
                second_checks_reference,
            ),
        )

        self._assert_open_history_rejected(
            report_reference,
            tuple(forged_events),
            "Accepted self-review attempt reuses the self-review attempt ID",
        )

    def test_completion_replay_accepts_an_authenticated_ready_handback_reuse(
        self,
    ) -> None:
        """A ready retry may reuse its original handback after fresh gates."""
        report_reference, events = self._capture_open_completion_report()
        step_id = self.fixture.items[0].id
        handback_event = next(
            event
            for event in events
            if event.event_type == "coder_handback"
            and decisions_module._event_step_id(event) == step_id
        )
        checks_event_index = next(
            index
            for index, event in enumerate(events)
            if event.event_type == "checks_passed"
            and decisions_module._event_step_id(event) == step_id
        )
        retry_self_review = self.fixture.artifacts.publish(b"ready retry self-review")
        retry_checks = self.fixture.artifacts.publish(b"ready retry checks")
        handback_binding = json.loads(
            self.fixture.artifacts.read(handback_event.evidence[2])
        )
        step_review = _load_final_report_document(
            self.fixture.artifacts, report_reference
        )["steps"][0]
        accepted_review_event = next(
            event
            for event in events
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == step_review["review_digest"]
        )
        evaluation_event = max(
            (
                event
                for event in events
                if event.event_type == "evaluation_started"
                and decisions_module._evaluation_binding(
                    self.fixture.artifacts, event
                ).step_id
                == step_id
                and event.version < accepted_review_event.version
            ),
            key=lambda event: event.version,
        )
        evaluation_binding = decisions_module._evaluation_binding(
            self.fixture.artifacts, evaluation_event
        )
        self_review_record_reference = self.fixture.artifacts.publish(
            json.dumps(
                {
                    "format": "peach-self-review-handback-1",
                    "run_id": self.run_id,
                    "step_id": step_id,
                    "attempt_id": "ready-retry-self-review",
                    "coder_attempt_id": handback_event.attempt_id,
                    "coder_session_id": handback_binding["native_session_id"],
                    "candidate_digest": handback_event.evidence[1],
                    "verdict": "clear",
                    "finding_ids": [],
                    "evidence_reference": retry_self_review,
                    "handback_evidence_reference": handback_event.evidence[0],
                },
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        check_record_reference = self.fixture.artifacts.publish(
            json.dumps(
                {
                    "format": "peach-check-handback-1",
                    "run_id": self.run_id,
                    "step_id": step_id,
                    "attempt_id": "ready-retry-checks",
                    "evaluation_binding": asdict(evaluation_binding),
                    "passed": True,
                    "evidence_references": [retry_checks],
                    "handback_evidence_reference": handback_event.evidence[0],
                    "coder_attempt_id": handback_event.attempt_id,
                    "coder_session_id": handback_binding["native_session_id"],
                    "self_review_attempt_id": "ready-retry-self-review",
                    "self_review_verdict": "clear",
                    "self_review_evidence_reference": retry_self_review,
                    "self_review_record_reference": self_review_record_reference,
                },
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        alias = replace(
            handback_event,
            version=0,
            event_type="coder_handback_reused",
            stage="self_review",
            command_id=(f"runner:{self.run_id}:{step_id}:coder_handback_reused:retry"),
        )
        self_review_event = replace(
            events[
                next(
                    index
                    for index, event in enumerate(events)
                    if event.event_type == "self_review_clear"
                    and decisions_module._event_step_id(event) == step_id
                )
            ],
            version=-1,
            command_id=f"runner:{self.run_id}:{step_id}:self_review_clear:retry",
            attempt_id="ready-retry-self-review",
            evidence=(
                handback_event.evidence[0],
                retry_self_review,
                self_review_record_reference,
            ),
        )
        checks_event = replace(
            events[checks_event_index],
            version=-2,
            command_id=f"runner:{self.run_id}:{step_id}:checks_passed:retry",
            attempt_id="ready-retry-checks",
            evidence=(
                handback_event.evidence[0],
                retry_self_review,
                retry_checks,
                self_review_record_reference,
                check_record_reference,
            ),
        )
        retried_events = list(events)
        retried_events[checks_event_index + 1 : checks_event_index + 1] = [
            alias,
            self_review_event,
            checks_event,
        ]
        report_reference, reindexed_history = self._reseal_report_for_history(
            report_reference, tuple(retried_events)
        )

        replayed_report = self._validate_open_history(
            report_reference, reindexed_history
        )

        self.assertEqual(replayed_report["run_id"], self.run_id)
        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)

    def test_plan_completion_rejects_timestamp_before_audit_history(self) -> None:
        """A stale report clock cannot backdate a plan's retention boundary."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        with (
            self._test_authorities(),
            patch.object(
                runner_module,
                "utc_timestamp",
                return_value="2000-01-01T00:00:00+00:00",
            ),
            self.assertRaisesRegex(
                RunnerBlockedError, "Sealed final workflow report failed replay"
            ),
        ):
            runner.complete_plan(requests[-1])

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertNotEqual(
            self.fixture.state.audit_events(self.run_id)[-1].event_type,
            "run_ended",
        )

    def test_ordered_closed_loop_and_final_report_cover_every_source_item(self) -> None:
        """The final step reruns all checks and seals exact source dispositions."""
        services, requests, results = self._run_steps()
        self.assertEqual(
            tuple(result.decision.event.event_type for result in results),
            ("step_accepted_pass", "step_accepted_pass"),
        )
        events_before_completion = self.fixture.state.audit_events(self.run_id)
        self.assertTrue(
            any(
                event.event_type == "handover_confirmed"
                for event in events_before_completion
            )
        )
        self.assertNotIn(
            "run_ended", tuple(event.event_type for event in events_before_completion)
        )
        self.assertNotEqual(
            services[0].coder_session_id,
            services[1].coder_session_id,
        )
        self.assertTrue(
            set(services[0].reviewer_session_ids).isdisjoint(
                services[1].reviewer_session_ids
            )
        )

        cumulative = list(self.fixture._test_cumulative_authorities.values())[-1]
        self.assertEqual(cumulative.accepted_steps, (self.fixture.items[0].id,))
        self.assertEqual(len(cumulative.required_identities), 2)
        self.assertEqual(services[1].check_count, 1)

        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[1],
            self.gate,
        )
        with self._test_authorities():
            completion = runner.complete_plan(requests[-1])

        self.assertEqual(services[-1].check_count, 2)

        report = load_final_report(
            self.fixture.artifacts, completion.report_digest, state=self.fixture.state
        )
        expected_ids = tuple(item.id for item in self.fixture.confirmed.mapping.items)
        self.assertEqual(
            tuple(item["item_id"] for item in report["items"]), expected_ids
        )
        report_items = {item["item_id"]: item for item in report["items"]}
        for plan_item in self.fixture.confirmed.mapping.items:
            row = report_items[plan_item.id]
            if plan_item.dispatchable:
                self.assertEqual(row["disposition"], "accepted")
                self.assertEqual(row["related_step_id"], plan_item.id)
            else:
                self.assertIn(
                    row["disposition"],
                    {
                        "covered_by_accepted_step",
                        "retained_as_non_executable_context",
                    },
                )
            self.assertTrue(row["evidence_references"])
        self.assertEqual(
            tuple(step["step_id"] for step in report["steps"]),
            tuple(item.id for item in self.fixture.items),
        )
        self.assertEqual(
            report["final_candidate_digest"], results[-1].binding.candidate_digest
        )
        completed_events = self.fixture.state.audit_events(self.run_id)
        self.assertEqual(completed_events[-1].event_type, "run_ended")
        self.assertEqual(completed_events[-1].stage, "completed")
        self.assertEqual(completed_events[-1].evidence, (completion.report_digest,))
        completed_state = self.fixture.state.get_state(self.run_id)
        self.assertTrue(completed_state.ended)
        self.assertEqual(report["completed_at"], completed_events[-1].timestamp)
        self.assertEqual(report["completed_at"], completed_state.ended_at)

        with self._test_authorities():
            replay = runner.complete_plan(requests[-1])
        self.assertTrue(replay.replayed)
        self.assertEqual(replay.report_digest, completion.report_digest)
        self.assertEqual(services[-1].check_count, 2)

        future = json.loads(json.dumps(report))
        future["completed_at"] = "2099-01-01T00:00:00+00:00"
        with self.assertRaisesRegex(FinalReportError, "future"):
            seal_final_report(self.fixture.artifacts, future, state=self.fixture.state)
        future_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(future)
        )
        with self.assertRaisesRegex(FinalReportError, "future"):
            load_final_report(
                self.fixture.artifacts, future_digest, state=self.fixture.state
            )

        stale = json.loads(json.dumps(report))
        stale["completed_at"] = "2000-01-01T00:00:00+00:00"
        stale_digest = _seal_final_report_document(self.fixture.artifacts, stale)
        self.assertEqual(
            _load_final_report_document(self.fixture.artifacts, stale_digest)[
                "completed_at"
            ],
            stale["completed_at"],
        )
        with (
            self._test_authorities(),
            self.assertRaisesRegex(FinalReportError, "durable run end time"),
        ):
            validate_final_report_for_completion(
                self.fixture.artifacts,
                self.fixture.state,
                stale_digest,
                run_id=self.run_id,
                events=self.fixture.state.audit_events(self.run_id),
                run_state=completed_state,
            )
        with self.assertRaises(RunLifecycleConflictError):
            self.fixture.state.end_run(
                self.run_id,
                stage="completed",
                actor=acceptance_fixtures.RUNNER,
                evidence=(stale_digest,),
            )

    def test_report_replay_rejects_reused_acceptance_check_evidence(self) -> None:
        """A report cannot replace its fresh final attempt with accepted proof."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        reports: list[str] = []

        def stop_before_end(_run_id, **kwargs):
            reports.extend(kwargs["evidence"])
            raise RuntimeError("captured sealed report")

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "end_run", stop_before_end),
            self.assertRaisesRegex(RuntimeError, "captured sealed report"),
        ):
            runner.complete_plan(requests[-1])

        self.assertEqual(len(reports), 1)
        report = _load_final_report_document(self.fixture.artifacts, reports[0])
        accepted_event = next(
            event
            for event in reversed(self.fixture.state.audit_events(self.run_id))
            if event.event_type == "step_accepted_pass" and event.evidence
        )
        accepted_decision = json.loads(
            self.fixture.artifacts.read(accepted_event.evidence[0])
        )
        state = self.fixture.state.get_state(self.run_id)
        self.assertIsNotNone(state)
        malformed_binding = json.loads(
            json.dumps(report["completion_checks"]["binding"])
        )
        malformed_binding["evaluation_id"] = True
        substitutions = (
            {"attempt_id": "invented-completion-attempt"},
            {"binding": malformed_binding},
            {
                "binding": accepted_decision["binding"],
                "attestation_reference": accepted_decision[
                    "cumulative_attestation_digest"
                ],
            },
        )
        for substitution in substitutions:
            with self.subTest(substitution=substitution):
                forged = json.loads(json.dumps(report))
                forged["completion_checks"].update(substitution)
                with self.assertRaises(FinalReportError):
                    seal_final_report(
                        self.fixture.artifacts, forged, state=self.fixture.state
                    )
                forged_digest = self.fixture.artifacts.publish(
                    json.dumps(
                        forged,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                with self.assertRaises(FinalReportError):
                    load_final_report(
                        self.fixture.artifacts,
                        forged_digest,
                        state=self.fixture.state,
                    )
                with (
                    self._test_authorities(),
                    self.assertRaises(FinalReportError),
                ):
                    validate_final_report_for_completion(
                        self.fixture.artifacts,
                        self.fixture.state,
                        forged_digest,
                        run_id=self.run_id,
                        events=self.fixture.state.audit_events(self.run_id),
                        run_state=state,
                    )

        attempt_reference = report["completion_checks"]["attempt_reference"]
        attempt = load_final_check_attempt(self.fixture.artifacts, attempt_reference)
        unrelated_handback = self.fixture.artifacts.publish(b"unrelated handback")
        lineage_mutations = (
            {"attempt_id": "invented-final-check-attempt"},
            {
                "handback_evidence_references": [
                    unrelated_handback,
                    *attempt["handback_evidence_references"][1:],
                ]
            },
        )
        for mutation in lineage_mutations:
            with self.subTest(final_check_lineage=mutation):
                substituted_attempt = json.loads(json.dumps(attempt))
                substituted_attempt.update(mutation)
                substituted_attempt_reference = seal_final_check_attempt(
                    self.fixture.artifacts, substituted_attempt
                )
                forged = json.loads(json.dumps(report))
                forged_checks = forged["completion_checks"]
                forged_checks["attempt_id"] = substituted_attempt["attempt_id"]
                forged_checks["attempt_reference"] = substituted_attempt_reference
                forged_reference = _seal_final_report_document(
                    self.fixture.artifacts, forged
                )
                with (
                    self._test_authorities(),
                    self.assertRaisesRegex(
                        FinalReportError, "Accepted step evidence cannot reproduce"
                    ),
                ):
                    validate_final_report_for_completion(
                        self.fixture.artifacts,
                        self.fixture.state,
                        forged_reference,
                        run_id=self.run_id,
                        events=self.fixture.state.audit_events(self.run_id),
                        run_state=state,
                    )

    def test_malformed_source_spans_are_rejected_by_seal_and_load(self) -> None:
        """Final report APIs reject incomplete and invalid source coordinates."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        with self._test_authorities():
            completion = runner.complete_plan(requests[-1])
        valid = load_final_report(
            self.fixture.artifacts, completion.report_digest, state=self.fixture.state
        )
        malformed_spans = (
            {},
            {
                "start_line": True,
                "end_line": 1,
                "start_column": 1,
                "end_column": 2,
                "start_offset": 0,
                "end_offset": 1,
            },
            {
                "start_line": 3,
                "end_line": 2,
                "start_column": 1,
                "end_column": 1,
                "start_offset": 0,
                "end_offset": 0,
            },
        )

        for source_span in malformed_spans:
            with self.subTest(source_span=source_span):
                forged = json.loads(json.dumps(valid))
                forged["items"][0]["source_span"] = source_span
                forged["items"][0]["text"] = "altered source text"
                with self.assertRaises(FinalReportError):
                    seal_final_report(
                        self.fixture.artifacts, forged, state=self.fixture.state
                    )
                encoded = json.dumps(
                    forged,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
                digest = self.fixture.artifacts.publish(encoded)
                with self.assertRaises(FinalReportError):
                    load_final_report(
                        self.fixture.artifacts, digest, state=self.fixture.state
                    )

    def test_final_report_rejects_duplicate_and_misordered_steps(self) -> None:
        """Public report sealing/loading enforce confirmed plan step order."""
        report_reference, _events = self._capture_open_completion_report()
        valid = _load_final_report_document(self.fixture.artifacts, report_reference)

        duplicate = json.loads(json.dumps(valid))
        duplicate["steps"].append(dict(duplicate["steps"][0]))
        with self.assertRaisesRegex(FinalReportError, "repeats an accepted step"):
            seal_final_report(
                self.fixture.artifacts, duplicate, state=self.fixture.state
            )
        duplicate_reference = self.fixture.artifacts.publish(
            json.dumps(
                duplicate,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        with self.assertRaisesRegex(FinalReportError, "repeats an accepted step"):
            load_final_report(
                self.fixture.artifacts, duplicate_reference, state=self.fixture.state
            )

        reordered = json.loads(json.dumps(valid))
        reordered["steps"].reverse()
        with self.assertRaisesRegex(
            FinalReportError, "steps differ from confirmed plan order"
        ):
            seal_final_report(
                self.fixture.artifacts, reordered, state=self.fixture.state
            )

    def test_final_report_rejects_plan_and_decision_mismatches(self) -> None:
        """Public seal/load bind all report rows to source and decisions."""
        report_reference, _events = self._capture_open_completion_report()
        valid = _load_final_report_document(self.fixture.artifacts, report_reference)
        mutations = (
            (
                "source text with valid span",
                lambda value: value["items"][0].update(
                    text="altered while retaining the valid source span"
                ),
            ),
            (
                "source item identity fields",
                lambda value: value["items"][0].update(source_id="forged-source-id"),
            ),
            (
                "source item ordering",
                lambda value: value["items"].reverse(),
            ),
            (
                "execution revision",
                lambda value: value.update(
                    execution_revision=hashlib.sha256(b"wrong revision").hexdigest()
                ),
            ),
            (
                "check contract",
                lambda value: value.update(
                    check_contract_digest=hashlib.sha256(
                        b"wrong check contract"
                    ).hexdigest()
                ),
            ),
            (
                "workspace identity",
                lambda value: value.update(
                    workspace_identity_digest=hashlib.sha256(
                        b"wrong workspace"
                    ).hexdigest()
                ),
            ),
            (
                "final candidate",
                lambda value: value.update(
                    final_candidate_digest=hashlib.sha256(
                        b"wrong final candidate"
                    ).hexdigest()
                ),
            ),
            (
                "step candidate",
                lambda value: value["steps"][0].update(
                    candidate_digest=hashlib.sha256(b"wrong step candidate").hexdigest()
                ),
            ),
            (
                "step decision",
                lambda value: value["steps"][0].update(action="accept_by_owner"),
            ),
            (
                "step evidence reference",
                lambda value: value["steps"][0].update(
                    evidence_references=[
                        hashlib.sha256(b"missing evidence").hexdigest()
                    ]
                ),
            ),
            (
                "item evidence reference",
                lambda value: value["items"][0].update(
                    evidence_references=[
                        hashlib.sha256(b"missing item evidence").hexdigest()
                    ]
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(mismatch=label):
                forged = json.loads(json.dumps(valid))
                mutate(forged)
                encoded = acceptance_fixtures._json_bytes(forged)
                with self.assertRaises(FinalReportError):
                    seal_final_report(
                        self.fixture.artifacts, forged, state=self.fixture.state
                    )

                # Exercise the read path with a correctly content-addressed
                # artifact that bypasses the public sealing operation.
                forged_reference = self.fixture.artifacts.publish(encoded)
                with self.assertRaises(FinalReportError):
                    load_final_report(
                        self.fixture.artifacts,
                        forged_reference,
                        state=self.fixture.state,
                    )

    def test_final_report_rejects_wrong_candidate_and_review_artifact_types(
        self,
    ) -> None:
        """Candidate and review fields must reference their claimed artifact types."""
        report_reference, _events = self._capture_open_completion_report()
        valid = _load_final_report_document(self.fixture.artifacts, report_reference)
        confirmed_plan_digest = self.fixture.confirmed.artifact_digest

        for artifact_kind in ("candidate", "review"):
            with self.subTest(artifact_kind=artifact_kind):
                forged = json.loads(json.dumps(valid))
                step = forged["steps"][0]
                old_decision_digest = step["decision_digest"]
                decision = json.loads(self.fixture.artifacts.read(old_decision_digest))
                old_review_digest = step["review_digest"]

                if artifact_kind == "candidate":
                    step["candidate_digest"] = confirmed_plan_digest
                    decision["binding"]["candidate_digest"] = confirmed_plan_digest
                else:
                    self.assertIn(old_review_digest, decision["evidence_references"])
                    step["review_digest"] = confirmed_plan_digest
                    decision["review_digest"] = confirmed_plan_digest
                    decision["evidence_references"] = [
                        confirmed_plan_digest
                        if reference == old_review_digest
                        else reference
                        for reference in decision["evidence_references"]
                    ]

                new_decision_digest = self.fixture.artifacts.publish(
                    acceptance_fixtures._json_bytes(decision)
                )
                step["decision_digest"] = new_decision_digest
                step["evidence_references"] = list(
                    dict.fromkeys(
                        (
                            new_decision_digest,
                            *decision["evidence_references"],
                        )
                    )
                )
                for item in forged["items"]:
                    item["evidence_references"] = [
                        new_decision_digest
                        if reference == old_decision_digest
                        else reference
                        for reference in item["evidence_references"]
                    ]
                    if artifact_kind == "review":
                        item["evidence_references"] = [
                            confirmed_plan_digest
                            if reference == old_review_digest
                            else reference
                            for reference in item["evidence_references"]
                        ]

                encoded = acceptance_fixtures._json_bytes(forged)
                with self.assertRaises(FinalReportError):
                    seal_final_report(
                        self.fixture.artifacts, forged, state=self.fixture.state
                    )

                # Exercise loading from a content-addressed report that bypasses
                # the public sealer, with its decision and evidence rows aligned.
                forged_reference = self.fixture.artifacts.publish(encoded)
                with self.assertRaises(FinalReportError):
                    load_final_report(
                        self.fixture.artifacts,
                        forged_reference,
                        state=self.fixture.state,
                    )

    def test_final_report_rejects_unbound_limitations(self) -> None:
        """A caller cannot add limitations without a provenance source."""
        report_reference, _events = self._capture_open_completion_report()
        valid = _load_final_report_document(self.fixture.artifacts, report_reference)
        self.assertEqual(valid["limitations"], [])

        forged = json.loads(json.dumps(valid))
        forged["limitations"] = ["Caller-invented limitation"]
        with self.assertRaisesRegex(FinalReportError, "provenance source"):
            seal_final_report(self.fixture.artifacts, forged, state=self.fixture.state)

        forged_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(forged)
        )
        with self.assertRaisesRegex(FinalReportError, "provenance source"):
            load_final_report(
                self.fixture.artifacts, forged_reference, state=self.fixture.state
            )

    def test_final_report_rejects_missing_step_and_item_artifacts(self) -> None:
        """Public report evidence references must resolve to verified bytes."""
        report_reference, _events = self._capture_open_completion_report()
        valid = _load_final_report_document(self.fixture.artifacts, report_reference)
        missing_reference = valid["steps"][0]["review_digest"]
        self.assertIn(missing_reference, valid["steps"][0]["evidence_references"])
        self.assertTrue(
            any(
                missing_reference in item["evidence_references"]
                for item in valid["items"]
            )
        )
        self.assertIsNone(self.fixture.artifacts._get_raw_record(missing_reference))

        # Delete one real structured artifact in this disposable fixture so
        # both the step and source-item report references become dangling.
        (self.fixture.artifacts._directory / missing_reference).unlink()
        with self.assertRaisesRegex(FinalReportError, "evidence is unavailable"):
            seal_final_report(self.fixture.artifacts, valid, state=self.fixture.state)
        with self.assertRaisesRegex(FinalReportError, "evidence is unavailable"):
            load_final_report(
                self.fixture.artifacts, report_reference, state=self.fixture.state
            )

    def test_final_report_loads_after_run_raw_logs_expire(self) -> None:
        """Structured report evidence remains usable after raw-log cleanup."""
        services, requests, _results = self._run_steps()
        with patch(
            "peach.artifacts.utc_now",
            return_value=datetime.now(UTC) - timedelta(days=32),
        ):
            raw_reference = self.fixture.state.publish_raw(
                b"expired raw report-adjacent output",
                self.run_id,
                attempt_id="raw-expiry-attempt",
                role="coder",
                stream="stdout",
            )
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        with self._test_authorities():
            completion = runner.complete_plan(requests[-1])

        cleanup_time = datetime.now(UTC) + timedelta(days=32)
        with patch("peach.artifacts.utc_now", return_value=cleanup_time):
            self.assertEqual(
                self.fixture.state.cleanup_expired_raw_logs(now=cleanup_time),
                (raw_reference,),
            )
        with patch("peach.artifacts.utc_now", return_value=cleanup_time):
            with self.assertRaises(RawLogExpiredError):
                self.fixture.state.read_raw(
                    raw_reference, self.run_id, "raw-expiry-attempt"
                )
        database_path = self.fixture.state._database
        with closing(sqlite3.connect(database_path)) as database, database:
            database.execute("DROP TABLE legacy_unverified_completions")
            database.execute("PRAGMA user_version = 2")
        upgraded_state = StateStore(database_path.parent)
        self.assertEqual(
            load_final_report(
                upgraded_state.artifacts,
                completion.report_digest,
                state=upgraded_state,
            )["run_id"],
            self.run_id,
        )

    def test_public_report_load_requires_a_durable_completion_anchor(self) -> None:
        """An open-run report candidate cannot be loaded as accepted output."""
        report_reference, _events = self._capture_open_completion_report()
        with self.assertRaisesRegex(FinalReportError, "durable completed-run anchor"):
            load_final_report(
                self.fixture.artifacts, report_reference, state=self.fixture.state
            )

    def test_public_report_load_normalizes_noncanonical_run_state(self) -> None:
        """Malformed durable stage values use the public report error type."""
        report_reference = self._complete_plan()
        original_stage = self.fixture.state.get_state(self.run_id).stage
        with closing(sqlite3.connect(self.fixture.state._database)) as database:
            with database:
                database.execute(
                    "UPDATE run_state SET stage = ? WHERE run_id = ?",
                    (f"{original_stage} ", self.run_id),
                )
        try:
            with self.assertRaisesRegex(
                FinalReportError, "Final report lifecycle state is malformed"
            ) as raised:
                load_final_report(
                    self.fixture.artifacts,
                    report_reference,
                    state=self.fixture.state,
                )
            self.assertNotIsInstance(raised.exception, RunLifecycleConflictError)
        finally:
            with closing(sqlite3.connect(self.fixture.state._database)) as database:
                with database:
                    database.execute(
                        "UPDATE run_state SET stage = ? WHERE run_id = ?",
                        (original_stage, self.run_id),
                    )

    def test_report_sealing_normalizes_noncanonical_run_state(self) -> None:
        """Seal-time state reads use the same report-domain error contract."""
        report_reference, _events = self._capture_open_completion_report()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        original_stage = self.fixture.state.get_state(self.run_id).stage
        with closing(sqlite3.connect(self.fixture.state._database)) as database:
            with database:
                database.execute(
                    "UPDATE run_state SET stage = ? WHERE run_id = ?",
                    (f"{original_stage} ", self.run_id),
                )
        try:
            with self.assertRaisesRegex(
                FinalReportError, "Final report lifecycle state is malformed"
            ) as raised:
                seal_final_report(
                    self.fixture.artifacts,
                    report,
                    state=self.fixture.state,
                )
            self.assertNotIsInstance(raised.exception, RunLifecycleConflictError)
        finally:
            with closing(sqlite3.connect(self.fixture.state._database)) as database:
                with database:
                    database.execute(
                        "UPDATE run_state SET stage = ? WHERE run_id = ?",
                        (original_stage, self.run_id),
                    )

    def test_public_report_load_rejects_cross_run_start_binding(self) -> None:
        """A retained start binding must belong to the completed report run."""
        report_reference = self._complete_plan()
        start_event = self.fixture.state.audit_events(self.run_id)[0]
        binding = json.loads(self.fixture.artifacts.read(start_event.evidence[0]))
        binding["run_id"] = "another-run"
        altered_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(binding)
        )
        with (
            closing(sqlite3.connect(self.fixture.state._database)) as database,
            database,
        ):
            database.execute(
                "UPDATE audit_events SET evidence = ? WHERE run_id = ? AND version = 1",
                (json.dumps([altered_reference]), self.run_id),
            )

        with self.assertRaisesRegex(FinalReportError, "Run-start binding differs"):
            load_final_report(
                self.fixture.artifacts,
                report_reference,
                state=self.fixture.state,
            )

    def test_public_report_replays_binding_with_readable_extra_start_reference(
        self,
    ) -> None:
        """A readable metadata reference cannot hide the canonical binding."""
        report_reference = self._complete_plan()
        start_event = self.fixture.state.audit_events(self.run_id)[0]
        extra_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes({"format": "extra-start-metadata-1"})
        )
        with closing(sqlite3.connect(self.fixture.state._database)) as database:
            with database:
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps([*start_event.evidence, extra_reference]),
                        self.run_id,
                        start_event.version,
                    ),
                )

        self.assertEqual(
            load_final_report(
                self.fixture.artifacts,
                report_reference,
                state=self.fixture.state,
            )["run_id"],
            self.run_id,
        )

    def test_public_report_rejects_multiple_plan_binding_start_references(
        self,
    ) -> None:
        """A plan-bound start has one binding even when other metadata is allowed."""
        report_reference = self._complete_plan()
        start_event = self.fixture.state.audit_events(self.run_id)[0]
        duplicate_binding = self.fixture.artifacts.publish(
            self.fixture.artifacts.read(start_event.evidence[0])
        )
        with closing(sqlite3.connect(self.fixture.state._database)) as database:
            with database:
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps([*start_event.evidence, duplicate_binding]),
                        self.run_id,
                        start_event.version,
                    ),
                )

        with self.assertRaisesRegex(FinalReportError, "exactly one plan-bound"):
            load_final_report(
                self.fixture.artifacts,
                report_reference,
                state=self.fixture.state,
            )

    def test_public_report_rejects_corrupt_extra_start_reference(self) -> None:
        """Every run-start reference must be readable strict JSON."""
        report_reference = self._complete_plan()
        start_event = self.fixture.state.audit_events(self.run_id)[0]
        malformed_references = (
            self.fixture.artifacts.publish(b"{"),
            self.fixture.artifacts.publish(b'{"format":"other","format":"duplicate"}'),
            self.fixture.artifacts.publish(b'{"format":NaN}'),
        )
        for index, extra_reference in enumerate(malformed_references):
            with self.subTest(reference=index):
                with closing(sqlite3.connect(self.fixture.state._database)) as database:
                    with database:
                        database.execute(
                            "UPDATE audit_events SET evidence = ? "
                            "WHERE run_id = ? AND version = ?",
                            (
                                json.dumps([*start_event.evidence, extra_reference]),
                                self.run_id,
                                start_event.version,
                            ),
                        )
                with self.assertRaisesRegex(
                    FinalReportError, "Run-start plan evidence"
                ):
                    load_final_report(
                        self.fixture.artifacts,
                        report_reference,
                        state=self.fixture.state,
                    )

    def test_public_report_load_rejects_changed_accepted_event_evidence(self) -> None:
        """A report cannot load after its accepted event loses its evidence."""
        report_reference = self._complete_plan()
        accepted_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.event_type == "step_accepted_pass"
        )
        altered_evidence = ("0" * 64, *accepted_event.evidence[1:])
        with (
            closing(sqlite3.connect(self.fixture.state._database)) as database,
            database,
        ):
            database.execute(
                "UPDATE audit_events SET evidence = ? WHERE run_id = ? AND version = ?",
                (json.dumps(altered_evidence), self.run_id, accepted_event.version),
            )

        with self.assertRaisesRegex(FinalReportError, "accepted-step history"):
            load_final_report(
                self.fixture.artifacts,
                report_reference,
                state=self.fixture.state,
            )

    def test_public_report_load_replays_lifecycle_actor_and_chronology(self) -> None:
        """Contradictory retained lifecycle rows cannot load as accepted."""
        report_reference = self._complete_plan()
        events = self.fixture.state.audit_events(self.run_id)
        accepted = next(
            event for event in events if event.event_type == "step_accepted_pass"
        )
        handover = next(
            event for event in events if event.event_type == "handover_confirmed"
        )
        terminal = events[-1]
        mutations = (
            (accepted, "actor", "runner:attacker"),
            (handover, "event_type", "handover_missing"),
            (accepted, "timestamp", "2099-01-01T00:00:00+00:00"),
            (terminal, "actor", "runner:attacker"),
        )
        for event, column, altered_value in mutations:
            with self.subTest(event=event.event_type, column=column):
                original_value = getattr(event, column)
                with (
                    closing(sqlite3.connect(self.fixture.state._database)) as database,
                    database,
                ):
                    database.execute(
                        f"UPDATE audit_events SET {column} = ? "
                        "WHERE run_id = ? AND version = ?",
                        (altered_value, self.run_id, event.version),
                    )
                try:
                    with self.assertRaises(FinalReportError):
                        load_final_report(
                            self.fixture.artifacts,
                            report_reference,
                            state=self.fixture.state,
                        )
                finally:
                    with (
                        closing(
                            sqlite3.connect(self.fixture.state._database)
                        ) as database,
                        database,
                    ):
                        database.execute(
                            f"UPDATE audit_events SET {column} = ? "
                            "WHERE run_id = ? AND version = ?",
                            (original_value, self.run_id, event.version),
                        )

    def test_public_report_rejects_evaluation_after_final_step_acceptance(self) -> None:
        """A completed report cannot hide new evaluation work after acceptance."""
        report_reference = self._complete_plan()
        events = self.fixture.state.audit_events(self.run_id)
        final_step_id = self.fixture.items[-1].id
        final_acceptance = next(
            event
            for event in reversed(events)
            if event.event_type == "step_accepted_pass"
            and decisions_module._event_step_id(event) == final_step_id
        )
        evaluation_event = next(
            event
            for event in reversed(events)
            if event.event_type == "evaluation_started"
            and decisions_module._evaluation_binding(
                self.fixture.artifacts, event
            ).step_id
            == final_step_id
        )
        evaluation_record = json.loads(
            self.fixture.artifacts.read(evaluation_event.evidence[0])
        )
        evaluation_record["binding"]["evaluation_id"] = (
            "late-evaluation-after-final-acceptance"
        )
        late_evaluation_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(evaluation_record)
        )
        late_evaluation = replace(
            evaluation_event,
            evidence=(late_evaluation_reference,),
            timestamp=final_acceptance.timestamp,
        )
        inserted = (
            *events[: final_acceptance.version],
            late_evaluation,
            *events[final_acceptance.version :],
        )
        replay_events = tuple(
            replace(event, version=version)
            for version, event in enumerate(inserted, start=1)
        )
        current_state = self.fixture.state.get_state(self.run_id)
        replay_state = replace(current_state, version=len(replay_events))
        original_audit_events = self.fixture.state.audit_events
        original_get_state = self.fixture.state.get_state

        def audit_events_for_run(run_id: str):
            return (
                replay_events
                if run_id == self.run_id
                else original_audit_events(run_id)
            )

        def state_for_run(run_id: str):
            return replay_state if run_id == self.run_id else original_get_state(run_id)

        with (
            patch.object(self.fixture.state, "audit_events", audit_events_for_run),
            patch.object(self.fixture.state, "get_state", state_for_run),
            self.assertRaisesRegex(FinalReportError, "accepted history"),
        ):
            load_final_report(
                self.fixture.artifacts,
                report_reference,
                state=self.fixture.state,
            )

    def test_public_report_load_binds_all_runner_events_to_saved_policy(self) -> None:
        """A coordinated or individual actor substitution cannot alter lineage."""
        report_reference = self._complete_plan()
        events = self.fixture.state.audit_events(self.run_id)

        def find(event_type: str):
            return next(event for event in events if event.event_type == event_type)

        coordinated = (
            (events[0], "runner:attacker"),
            (events[-1], "runner:attacker"),
            (find("handover_confirmed"), "runner:attacker"),
            (find("plan_final_checks_passed"), "runner:attacker"),
        )
        substitutions = (
            coordinated,
            ((find("evaluation_started"), "runner:attacker"),),
            ((find("coder_handback"), "runner:attacker"),),
            ((find("self_review_clear"), "runner:attacker"),),
            ((find("checks_passed"), "runner:attacker"),),
        )
        for changes in substitutions:
            with self.subTest(
                event_types=tuple(event.event_type for event, _ in changes)
            ):
                with closing(sqlite3.connect(self.fixture.state._database)) as database:
                    with database:
                        for event, actor in changes:
                            database.execute(
                                "UPDATE audit_events SET actor = ? "
                                "WHERE run_id = ? AND version = ?",
                                (actor, self.run_id, event.version),
                            )
                try:
                    with self.assertRaises(FinalReportError):
                        load_final_report(
                            self.fixture.artifacts,
                            report_reference,
                            state=self.fixture.state,
                        )
                finally:
                    with (
                        closing(
                            sqlite3.connect(self.fixture.state._database)
                        ) as database,
                        database,
                    ):
                        for event, _actor in changes:
                            database.execute(
                                "UPDATE audit_events SET actor = ? "
                                "WHERE run_id = ? AND version = ?",
                                (event.actor, self.run_id, event.version),
                            )

    def test_public_report_revalidates_criteria_and_required_approvals(self) -> None:
        """Persisted acceptance cannot omit plan-required gate decisions."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        for field in ("criterion_decisions", "approvals"):
            step_index = len(report["steps"]) - 1
            step = report["steps"][step_index]
            decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
            forged_decision = json.loads(json.dumps(decision))
            forged_decision[field] = []
            forged_report, accepted_event, terminal_event = (
                self._publish_rebound_decision_report(
                    report, step_index, forged_decision
                )
            )
            try:
                with self.subTest(omitted_field=field):
                    with self.assertRaisesRegex(
                        FinalReportError,
                        "Accepted decision gates or cumulative receipts",
                    ):
                        load_final_report(
                            self.fixture.artifacts,
                            forged_report,
                            state=self.fixture.state,
                        )
            finally:
                self._restore_rebound_decision_report(accepted_event, terminal_event)

    def test_public_report_rejects_cumulative_receipts_outside_check_event(
        self,
    ) -> None:
        """A standard receipt must also occur in its retained successful check event."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step_index = len(report["steps"]) - 1
        step = report["steps"][step_index]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        binding = decisions_module.EvaluationBinding(**decision["binding"])
        old_attestation_reference = decision["cumulative_attestation_digest"]
        attestation = json.loads(self.fixture.artifacts.read(old_attestation_reference))
        required_checks = decisions_module._required_checks(
            self.fixture.artifacts,
            binding,
            self.fixture.confirmed,
            tuple(item.id for item in self.fixture.items[:-1]),
        )
        old_receipts = attestation["receipts"]
        new_receipts = tuple(
            acceptance_fixtures._publish_fixture_check_receipt(
                self.fixture.artifacts,
                binding,
                required,
                old_receipts[index]["attempt_id"],
            )
            for index, required in enumerate(required_checks)
        )
        qualification_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(
                {
                    "format": "reviewer-supplied-qualification-1",
                    "verifier_id": attestation["verifier_id"],
                    "qualified": True,
                }
            )
        )
        forged_attestation = json.loads(json.dumps(attestation))
        forged_attestation["qualification_reference"] = qualification_reference
        forged_attestation["receipts"] = [
            {
                "check_identity": receipt.check_identity,
                "receipt_digest": receipt.receipt_digest,
                "attempt_id": receipt.attempt_id,
                "outcome": receipt.outcome,
            }
            for receipt in new_receipts
        ]
        new_attestation_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(forged_attestation)
        )
        replacements = {
            old_attestation_reference: new_attestation_reference,
            attestation["qualification_reference"]: qualification_reference,
        }
        replacements.update(
            {
                old["receipt_digest"]: new.receipt_digest
                for old, new in zip(old_receipts, new_receipts, strict=True)
            }
        )
        forged_decision = json.loads(json.dumps(decision))
        forged_decision["cumulative_attestation_digest"] = new_attestation_reference
        forged_decision["evidence_references"] = [
            replacements.get(reference, reference)
            for reference in forged_decision["evidence_references"]
        ]
        forged_report, accepted_event, terminal_event = (
            self._publish_rebound_decision_report(report, step_index, forged_decision)
        )
        try:
            with self.assertRaisesRegex(
                FinalReportError,
                "Accepted decision gates or cumulative receipts",
            ):
                load_final_report(
                    self.fixture.artifacts,
                    forged_report,
                    state=self.fixture.state,
                )
        finally:
            self._restore_rebound_decision_report(accepted_event, terminal_event)

    def test_public_report_rejects_malformed_cumulative_qualification(self) -> None:
        """Qualification must be explicitly true and name its attestation verifier."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        self.assertEqual(
            load_final_report(
                self.fixture.artifacts,
                report_reference,
                state=self.fixture.state,
            )["run_id"],
            self.run_id,
        )
        step_index = len(report["steps"]) - 1
        step = report["steps"][step_index]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        original_attestation_reference = decision["cumulative_attestation_digest"]
        original_attestation = json.loads(
            self.fixture.artifacts.read(original_attestation_reference)
        )
        verifier_id = original_attestation["verifier_id"]
        original_qualification_reference = original_attestation[
            "qualification_reference"
        ]
        invalid_qualifications = {
            "string status": {"verifier_id": verifier_id, "qualified": "yes"},
            "integer status": {"verifier_id": verifier_id, "qualified": 1},
            "missing status": {"verifier_id": verifier_id},
            "false status": {"verifier_id": verifier_id, "qualified": False},
            "missing verifier": {"qualified": True},
            "mismatched verifier": {
                "verifier_id": "another-verifier",
                "qualified": True,
            },
        }

        for label, qualification in invalid_qualifications.items():
            with self.subTest(qualification=label):
                qualification_reference = self.fixture.artifacts.publish(
                    acceptance_fixtures._json_bytes(qualification)
                )
                attestation = json.loads(json.dumps(original_attestation))
                attestation["qualification_reference"] = qualification_reference
                attestation_reference = self.fixture.artifacts.publish(
                    acceptance_fixtures._json_bytes(attestation)
                )
                replacements = {
                    original_attestation_reference: attestation_reference,
                    original_qualification_reference: qualification_reference,
                }
                forged_decision = json.loads(json.dumps(decision))
                forged_decision["cumulative_attestation_digest"] = attestation_reference
                forged_decision["evidence_references"] = [
                    replacements.get(reference, reference)
                    for reference in decision["evidence_references"]
                ]
                (
                    forged_report,
                    accepted_event,
                    terminal_event,
                ) = self._publish_rebound_decision_report(
                    report, step_index, forged_decision
                )
                try:
                    with self.assertRaisesRegex(
                        FinalReportError,
                        "Accepted step cumulative evidence is malformed or stale",
                    ):
                        load_final_report(
                            self.fixture.artifacts,
                            forged_report,
                            state=self.fixture.state,
                        )
                finally:
                    self._restore_rebound_decision_report(
                        accepted_event, terminal_event
                    )

    def test_public_report_normalizes_corrupt_audit_evidence(self) -> None:
        """Malformed retained event JSON uses the public report error type."""
        report_reference = self._complete_plan()
        terminal_event = self.fixture.state.audit_events(self.run_id)[-1]
        malformed_values = (
            "{",
            '[{"duplicate": 1, "duplicate": 2}]',
            "[NaN]",
            "[" + "[" * 1100 + "0" + "]" * 1100 + "]",
        )
        try:
            for malformed in malformed_values:
                with self.subTest(evidence_prefix=malformed[:24]):
                    with (
                        closing(
                            sqlite3.connect(self.fixture.state._database)
                        ) as database,
                        database,
                    ):
                        database.execute(
                            "UPDATE audit_events SET evidence = ? "
                            "WHERE run_id = ? AND version = ?",
                            (malformed, self.run_id, terminal_event.version),
                        )
                    with self.assertRaisesRegex(
                        FinalReportError, "audit history is malformed"
                    ):
                        load_final_report(
                            self.fixture.artifacts,
                            report_reference,
                            state=self.fixture.state,
                        )
        finally:
            with closing(sqlite3.connect(self.fixture.state._database)) as database:
                with database:
                    database.execute(
                        "UPDATE audit_events SET evidence = ? "
                        "WHERE run_id = ? AND version = ?",
                        (
                            json.dumps(terminal_event.evidence),
                            self.run_id,
                            terminal_event.version,
                        ),
                    )

    def test_public_report_rejects_unreferenced_cumulative_attempt(self) -> None:
        """Every cumulative attempt ID must have a retained check receipt."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step_index = len(report["steps"]) - 1
        step = report["steps"][step_index]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        old_attestation_reference = decision["cumulative_attestation_digest"]
        attestation = json.loads(self.fixture.artifacts.read(old_attestation_reference))
        forged_attestation = json.loads(json.dumps(attestation))
        forged_attestation["attempt_ids"].append("unreferenced-retained-attempt")
        forged_attestation["attempt_set_digest"] = hashlib.sha256(
            acceptance_fixtures._json_bytes(forged_attestation["attempt_ids"])
        ).hexdigest()
        new_attestation_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(forged_attestation)
        )
        replacements = {
            old_attestation_reference: new_attestation_reference,
        }
        forged_decision = json.loads(json.dumps(decision))
        forged_decision["cumulative_attestation_digest"] = new_attestation_reference
        forged_decision["evidence_references"] = [
            replacements.get(reference, reference)
            for reference in decision["evidence_references"]
        ]
        forged_report, accepted_event, terminal_event = (
            self._publish_rebound_decision_report(report, step_index, forged_decision)
        )
        try:
            with self.assertRaisesRegex(
                FinalReportError,
                "Accepted decision gates or cumulative receipts",
            ):
                load_final_report(
                    self.fixture.artifacts,
                    forged_report,
                    state=self.fixture.state,
                )
        finally:
            self._restore_rebound_decision_report(accepted_event, terminal_event)

    def test_public_report_rejects_receipt_attempt_reused_by_step_stage(self) -> None:
        """Per-command receipts cannot reuse any retained workflow attempt ID."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step_index = len(report["steps"]) - 1
        step = report["steps"][step_index]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        binding = decisions_module.EvaluationBinding(**decision["binding"])
        old_attestation_reference = decision["cumulative_attestation_digest"]
        attestation = json.loads(self.fixture.artifacts.read(old_attestation_reference))
        required_checks = decisions_module._required_checks(
            self.fixture.artifacts,
            binding,
            self.fixture.confirmed,
            tuple(item.id for item in self.fixture.items[:step_index]),
        )
        self.assertTrue(required_checks)
        events = self.fixture.state.audit_events(self.run_id)
        check_event = next(
            event
            for event in events
            if event.event_type == "checks_passed"
            and decisions_module._event_step_id(event) == binding.step_id
        )
        if not check_event.attempt_id:
            self.fail("Successful check stage has no attempt ID")
        new_attestation_reference, receipt_replacements = (
            self._rebind_cumulative_receipt_attempt(
                binding,
                attestation,
                required_checks[0],
                0,
                check_event.attempt_id,
            )
        )
        check_handback = json.loads(
            self.fixture.artifacts.read(check_event.evidence[-1])
        )
        check_handback["evidence_references"] = [
            receipt_replacements.get(reference, reference)
            for reference in check_handback["evidence_references"]
        ]
        new_check_handback_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(check_handback)
        )
        replacements = {
            old_attestation_reference: new_attestation_reference,
            check_event.evidence[-1]: new_check_handback_reference,
            **receipt_replacements,
        }
        decision["cumulative_attestation_digest"] = new_attestation_reference
        decision["evidence_references"] = [
            replacements.get(reference, reference)
            for reference in decision["evidence_references"]
        ]
        forged_report, _accepted_event, _terminal_event = (
            self._publish_rebound_decision_report(report, step_index, decision)
        )
        accepted_event = events[step["accepted_event_version"] - 1]
        terminal_event = events[-1]
        changed_check_evidence = tuple(
            replacements.get(reference, reference) for reference in check_event.evidence
        )
        try:
            with (
                closing(sqlite3.connect(self.fixture.state._database)) as database,
                database,
            ):
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps(changed_check_evidence),
                        self.run_id,
                        check_event.version,
                    ),
                )
            with self.assertRaisesRegex(
                FinalReportError, "Accepted decision gates or cumulative receipts"
            ):
                load_final_report(
                    self.fixture.artifacts,
                    forged_report,
                    state=self.fixture.state,
                )
        finally:
            with (
                closing(sqlite3.connect(self.fixture.state._database)) as database,
                database,
            ):
                for event in (check_event, accepted_event, terminal_event):
                    database.execute(
                        "UPDATE audit_events SET evidence = ? "
                        "WHERE run_id = ? AND version = ?",
                        (json.dumps(event.evidence), self.run_id, event.version),
                    )

    def test_public_report_rejects_receipt_attempt_reused_by_final_stage(self) -> None:
        """Final plan checks keep their attempt ID distinct from receipts."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        completion = report["completion_checks"]
        attempt = load_final_check_attempt(
            self.fixture.artifacts, completion["attempt_reference"]
        )
        binding = decisions_module.EvaluationBinding(**completion["binding"])
        attestation = json.loads(
            self.fixture.artifacts.read(completion["attestation_reference"])
        )
        required_checks = decisions_module._required_checks(
            self.fixture.artifacts,
            binding,
            self.fixture.confirmed,
            tuple(item.id for item in self.fixture.items[:-1]),
        )
        self.assertTrue(required_checks)
        new_attestation_reference, receipt_replacements = (
            self._rebind_cumulative_receipt_attempt(
                binding,
                attestation,
                required_checks[0],
                0,
                attempt["attempt_id"],
            )
        )
        attempt["attestation_reference"] = new_attestation_reference
        attempt["receipt_references"] = [
            receipt_replacements.get(reference, reference)
            for reference in attempt["receipt_references"]
        ]
        attempt["check_evidence_references"] = [
            receipt_replacements.get(reference, reference)
            for reference in attempt["check_evidence_references"]
        ]
        attempt["cumulative_attempt_ids"] = attestation["attempt_ids"]
        attempt["attempt_set_digest"] = attestation["attempt_set_digest"]
        new_attempt_reference = seal_final_check_attempt(
            self.fixture.artifacts, attempt
        )
        completion["attestation_reference"] = new_attestation_reference
        completion["attempt_reference"] = new_attempt_reference
        completion["evidence_references"] = [
            receipt_replacements.get(reference, reference)
            for reference in completion["evidence_references"]
        ]
        forged_report = _seal_final_report_document(self.fixture.artifacts, report)
        events = self.fixture.state.audit_events(self.run_id)
        final_check_event = next(
            event for event in events if event.event_type == "plan_final_checks_passed"
        )
        terminal_event = events[-1]
        changed_final_evidence = (
            new_attempt_reference,
            *tuple(
                receipt_replacements.get(reference, reference)
                for reference in final_check_event.evidence[1:]
            ),
        )
        try:
            with (
                closing(sqlite3.connect(self.fixture.state._database)) as database,
                database,
            ):
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (
                        json.dumps(changed_final_evidence),
                        self.run_id,
                        final_check_event.version,
                    ),
                )
                database.execute(
                    "UPDATE audit_events SET evidence = ? "
                    "WHERE run_id = ? AND version = ?",
                    (json.dumps([forged_report]), self.run_id, terminal_event.version),
                )
            with self.assertRaisesRegex(
                FinalReportError, "Final cumulative-check evidence"
            ):
                load_final_report(
                    self.fixture.artifacts,
                    forged_report,
                    state=self.fixture.state,
                )
        finally:
            with (
                closing(sqlite3.connect(self.fixture.state._database)) as database,
                database,
            ):
                for event in (final_check_event, terminal_event):
                    database.execute(
                        "UPDATE audit_events SET evidence = ? "
                        "WHERE run_id = ? AND version = ?",
                        (json.dumps(event.evidence), self.run_id, event.version),
                    )

    def test_public_report_rejects_unbound_authority_attestation_bytes(self) -> None:
        """Human and automatic-criterion envelopes bind the exact saved rows."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step_index = len(report["steps"]) - 1
        step = report["steps"][step_index]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))

        forged_human = json.loads(json.dumps(decision))
        old_human_reference = forged_human["human_response_attestation_reference"]
        new_human_reference = self.fixture.artifacts.publish(
            b"unbound human-response attestation bytes"
        )
        forged_human["human_response_attestation_reference"] = new_human_reference
        forged_human["evidence_references"] = [
            new_human_reference if ref == old_human_reference else ref
            for ref in forged_human["evidence_references"]
        ]
        forged_report, accepted_event, terminal_event = (
            self._publish_rebound_decision_report(report, step_index, forged_human)
        )
        try:
            with self.assertRaisesRegex(
                FinalReportError,
                "Accepted decision gates or cumulative receipts",
            ):
                load_final_report(
                    self.fixture.artifacts,
                    forged_report,
                    state=self.fixture.state,
                )
        finally:
            self._restore_rebound_decision_report(accepted_event, terminal_event)

        forged_criterion = json.loads(json.dumps(decision))
        for row in forged_criterion["criterion_decisions"]:
            row["method"] = "automatic"
            row["actor"] = self.policy.runner_id
        criterion_reference = self.fixture.artifacts.publish(
            b"unbound automatic-criterion attestation bytes"
        )
        forged_criterion["criterion_verifier_id"] = (
            self.fixture._test_criterion_authority.identity
        )
        forged_criterion["criterion_attestation_reference"] = criterion_reference
        forged_criterion["evidence_references"].append(criterion_reference)
        forged_report, accepted_event, terminal_event = (
            self._publish_rebound_decision_report(report, step_index, forged_criterion)
        )
        try:
            with self.assertRaisesRegex(
                FinalReportError,
                "Accepted decision gates or cumulative receipts",
            ):
                load_final_report(
                    self.fixture.artifacts,
                    forged_report,
                    state=self.fixture.state,
                )
        finally:
            self._restore_rebound_decision_report(accepted_event, terminal_event)

    def test_persisted_check_receipt_requires_the_standard_receipt_format(self) -> None:
        """A custom content-addressed document cannot replace a check receipt."""
        required = decisions_module._required_checks(
            self.fixture.artifacts,
            self.binding_template,
            self.fixture.confirmed,
            (),
        )
        receipt = acceptance_fixtures._publish_fixture_check_receipt(
            self.fixture.artifacts,
            self.binding_template,
            required[0],
            "attempt:workflow-format-regression:1",
        )
        document = json.loads(self.fixture.artifacts.read(receipt.receipt_digest))
        document["format"] = "test-cumulative-receipt-1"
        forged_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(document)
        )

        with self.assertRaisesRegex(CheckReceiptVerificationError, "invalid format"):
            _validate_persisted_check_receipt(
                self.fixture.artifacts,
                forged_digest,
                required[0].check,
                candidate_digest=self.binding_template.candidate_digest,
                evaluation_id=self.binding_template.evaluation_id,
                attempt_id=receipt.attempt_id,
            )

        legacy_document = json.loads(
            self.fixture.artifacts.read(receipt.receipt_digest)
        )
        legacy_document["format"] = "peach-check-receipt-2"
        del legacy_document["execution_context_reference"]
        legacy_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(legacy_document)
        )
        with self.assertRaisesRegex(CheckReceiptVerificationError, "invalid format"):
            _validate_persisted_check_receipt(
                self.fixture.artifacts,
                legacy_digest,
                required[0].check,
                candidate_digest=self.binding_template.candidate_digest,
                evaluation_id=self.binding_template.evaluation_id,
                attempt_id=receipt.attempt_id,
            )

    def test_persisted_check_receipt_rejects_execution_context_mismatch(self) -> None:
        """Receipt command and environment digests match retained context."""
        required = decisions_module._required_checks(
            self.fixture.artifacts,
            self.binding_template,
            self.fixture.confirmed,
            (),
        )[0]
        receipt = acceptance_fixtures._publish_fixture_check_receipt(
            self.fixture.artifacts,
            self.binding_template,
            required,
            "attempt:workflow-context-regression:1",
        )
        document = json.loads(self.fixture.artifacts.read(receipt.receipt_digest))
        document["environment_identity"] = "a" * 64
        document["executed_command_digest"] = "b" * 64
        document["environment_keys"] = ["UNDECLARED_TEST_KEY"]
        forged_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(document)
        )

        with self.assertRaisesRegex(
            CheckReceiptVerificationError, "execution context differs"
        ):
            _validate_persisted_check_receipt(
                self.fixture.artifacts,
                forged_digest,
                required.check,
                candidate_digest=self.binding_template.candidate_digest,
                evaluation_id=self.binding_template.evaluation_id,
                attempt_id=receipt.attempt_id,
            )

    def test_report_review_loader_rejects_fixture_provenance(self) -> None:
        """A fixture envelope cannot be loaded as an accepted review."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step = report["steps"][0]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        binding = decisions_module.EvaluationBinding(**decision["binding"])
        wrapper = json.loads(self.fixture.artifacts.read(step["review_digest"]))
        wrapper["envelope"]["source"] = "fixture"
        fixture_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(wrapper)
        )

        with self.assertRaisesRegex(FinalReportError, "runtime review provenance"):
            _load_report_review(self.fixture.artifacts, fixture_digest, binding)

    def test_report_review_history_rejects_unavailable_prior_digest(self) -> None:
        """Prior review lineage must match the retained ordered review events."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step = report["steps"][0]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        binding = decisions_module.EvaluationBinding(**decision["binding"])
        accepted_event = next(
            event
            for event in self.fixture.state.audit_events(self.run_id)
            if event.version == step["accepted_event_version"]
        )
        original_events = self.fixture.state.audit_events(self.run_id)
        original_review = self.fixture.artifacts.read(step["review_digest"])
        wrapper = json.loads(original_review)
        wrapper["envelope"]["prior_review_digests"] = ["0" * 64]
        forged_review_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(wrapper)
        )
        forged_events = tuple(
            replace(event, evidence=(forged_review_digest, *event.evidence[1:]))
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == step["review_digest"]
            else event
            for event in original_events
        )
        evaluation_event = next(
            event
            for event in forged_events
            if event.event_type == "evaluation_started"
            and event.evidence
            and decisions_module._evaluation_binding(self.fixture.artifacts, event)
            == binding
        )
        policy = decisions_module._evaluation_policy(
            self.fixture.artifacts, evaluation_event
        )

        with self.assertRaisesRegex(FinalReportError, "evaluation history"):
            _validate_report_review_history(
                self.fixture.artifacts,
                forged_events,
                self.fixture.confirmed,
                binding,
                policy,
                accepted_event=accepted_event,
                review_digest=forged_review_digest,
            )

    def test_report_replay_requires_review_event_attempt_id(self) -> None:
        """Review replay requires the event to retain its envelope attempt."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        step = report["steps"][0]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        binding = decisions_module.EvaluationBinding(**decision["binding"])
        events = self.fixture.state.audit_events(self.run_id)
        review_event = next(
            event
            for event in events
            if event.event_type == "review_recorded"
            and event.evidence
            and event.evidence[0] == step["review_digest"]
        )
        if not review_event.attempt_id:
            self.fail("Accepted review has no retained attempt ID")
        accepted_event = events[step["accepted_event_version"] - 1]
        missing_attempt_events = tuple(
            replace(event, attempt_id=None)
            if event.version == review_event.version
            else event
            for event in events
        )
        with self.assertRaisesRegex(FinalReportError, "Review event differs"):
            _validate_report_review_history(
                self.fixture.artifacts,
                missing_attempt_events,
                self.fixture.confirmed,
                binding,
                self.policy,
                accepted_event=accepted_event,
                review_digest=step["review_digest"],
            )
        with self.assertRaisesRegex(
            decisions_module.DecisionError,
            "Accepted review event differs|Review audit event does not match",
        ):
            decisions_module._accepted_steps(
                self.fixture.artifacts,
                missing_attempt_events,
                self.fixture.confirmed.artifact_digest,
                self.fixture.confirmed,
                runner_id=events[0].actor,
                run_state=self.fixture.state.get_state(self.run_id),
                preserve_plan_drift=True,
            )

        try:
            with (
                closing(sqlite3.connect(self.fixture.state._database)) as database,
                database,
            ):
                database.execute(
                    "UPDATE audit_events SET attempt_id = NULL "
                    "WHERE run_id = ? AND version = ?",
                    (self.run_id, review_event.version),
                )
            with self.assertRaises(FinalReportError):
                load_final_report(
                    self.fixture.artifacts,
                    report_reference,
                    state=self.fixture.state,
                )
        finally:
            with (
                closing(sqlite3.connect(self.fixture.state._database)) as database,
                database,
            ):
                database.execute(
                    "UPDATE audit_events SET attempt_id = ? "
                    "WHERE run_id = ? AND version = ?",
                    (review_event.attempt_id, self.run_id, review_event.version),
                )

    def test_report_acceptance_rejects_policy_not_bound_to_evaluation(self) -> None:
        """A decision's policy digest must come from its immutable evaluation."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        events = self.fixture.state.audit_events(self.run_id)
        step = report["steps"][0]
        decision = json.loads(self.fixture.artifacts.read(step["decision_digest"]))
        original_digest = decision["binding"]["policy_digest"]
        decision["binding"]["policy_digest"] = (
            "0" * 64 if original_digest != "0" * 64 else "1" * 64
        )
        forged_decision_digest = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(decision)
        )
        forged_evidence = [forged_decision_digest, *decision["evidence_references"]]
        step["decision_digest"] = forged_decision_digest
        step["evidence_references"] = forged_evidence
        accepted_version = step["accepted_event_version"]
        forged_events = tuple(
            replace(
                event,
                evidence=(forged_decision_digest, *decision["evidence_references"]),
            )
            if event.version == accepted_version
            else event
            for event in events
        )

        with self.assertRaisesRegex(FinalReportError, "unique immutable evaluation"):
            _validate_report_acceptance_history(
                self.fixture.artifacts,
                report,
                forged_events,
                self.fixture.state.get_state(self.run_id),
            )

    def test_public_report_load_rejects_unstructured_final_attestation(self) -> None:
        """A content-addressed byte string cannot stand in for an attestation."""
        report_reference = self._complete_plan()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        checks = report["completion_checks"]
        attempt = load_final_check_attempt(
            self.fixture.artifacts, checks["attempt_reference"]
        )
        unrelated_attestation = self.fixture.artifacts.publish(
            b"unrelated final cumulative attestation"
        )
        attempt["attestation_reference"] = unrelated_attestation
        forged_attempt = seal_final_check_attempt(self.fixture.artifacts, attempt)
        checks["attestation_reference"] = unrelated_attestation
        checks["attempt_reference"] = forged_attempt
        forged_report = _seal_final_report_document(self.fixture.artifacts, report)

        events = self.fixture.state.audit_events(self.run_id)
        final_checks_event = next(
            event for event in events if event.event_type == "plan_final_checks_passed"
        )
        terminal_event = events[-1]
        with (
            closing(sqlite3.connect(self.fixture.state._database)) as database,
            database,
        ):
            database.execute(
                "UPDATE audit_events SET evidence = ? WHERE run_id = ? AND version = ?",
                (
                    json.dumps([forged_attempt, *final_checks_event.evidence[1:]]),
                    self.run_id,
                    final_checks_event.version,
                ),
            )
            database.execute(
                "UPDATE audit_events SET evidence = ? WHERE run_id = ? AND version = ?",
                (json.dumps([forged_report]), self.run_id, terminal_event.version),
            )

        with self.assertRaisesRegex(
            FinalReportError, "Final cumulative-check evidence"
        ):
            load_final_report(
                self.fixture.artifacts,
                forged_report,
                state=self.fixture.state,
            )

    def test_migrated_legacy_report_requires_matching_accepted_history(self) -> None:
        """A migrated report needs the exact accepted events named by its rows."""
        report_reference, _events = self._capture_open_completion_report()
        migrated_state = self._reopen_as_schema_v1_completed_report(
            report_reference, retain_accepted_history=False
        )
        migrated_run = migrated_state.get_state(self.run_id)
        migrated_events = migrated_state.audit_events(self.run_id)
        self.assertTrue(migrated_run.ended)
        self.assertEqual(migrated_run.stage, "completed")
        self.assertEqual(migrated_events[-1].event_type, "run_ended")
        self.assertEqual(migrated_events[-1].evidence, (report_reference,))
        self.assertFalse(
            any(
                event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
                for event in migrated_events
            )
        )
        with self.assertRaisesRegex(
            FinalReportError, "Final report lacks matching accepted-step history"
        ):
            load_final_report(
                migrated_state.artifacts,
                report_reference,
                state=migrated_state,
            )

    def test_migrated_legacy_report_loads_with_exact_accepted_history(self) -> None:
        """A valid old completion remains readable when acceptance is retained."""
        report_reference, _events = self._capture_open_completion_report()
        migrated_state = self._reopen_as_schema_v1_completed_report(
            report_reference, retain_accepted_history=True
        )
        self.assertTrue(
            any(
                event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
                for event in migrated_state.audit_events(self.run_id)
            )
        )
        self.assertEqual(
            load_final_report(
                migrated_state.artifacts,
                report_reference,
                state=migrated_state,
            )["run_id"],
            self.run_id,
        )

    def test_migrated_report_load_rejects_cross_run_start_binding(self) -> None:
        """Legacy migration does not bypass run-start/report binding checks."""
        report_reference, _events = self._capture_open_completion_report()
        migrated_state = self._reopen_as_schema_v1_completed_report(
            report_reference,
            retain_accepted_history=True,
        )
        start_event = migrated_state.audit_events(self.run_id)[0]
        binding = json.loads(migrated_state.artifacts.read(start_event.evidence[0]))
        binding["run_id"] = "another-run"
        altered_reference = migrated_state.artifacts.publish(
            acceptance_fixtures._json_bytes(binding)
        )
        with closing(sqlite3.connect(migrated_state._database)) as database, database:
            database.execute(
                "UPDATE audit_events SET evidence = ? WHERE run_id = ? AND version = 1",
                (json.dumps([altered_reference]), self.run_id),
            )

        with self.assertRaisesRegex(FinalReportError, "Run-start binding differs"):
            load_final_report(
                migrated_state.artifacts,
                report_reference,
                state=migrated_state,
            )

    def test_public_report_apis_reject_a_mismatched_state_store(self) -> None:
        """An unrelated generic run cannot provide a report's terminal anchor."""
        report_reference, _events = self._capture_open_completion_report()
        report = _load_final_report_document(self.fixture.artifacts, report_reference)
        with TemporaryDirectory() as directory:
            unrelated_state = StateStore(Path(directory) / "other-state")
            unrelated_report_reference = unrelated_state.artifacts.publish(
                self.fixture.artifacts.read(report_reference)
            )
            self.assertEqual(unrelated_report_reference, report_reference)
            unrelated_state.transition(
                self.run_id,
                expected_version=0,
                stage="ready",
                command_id="unrelated-run-start",
                actor="runner:fixture",
                event_type="run_started",
            )
            unrelated_state.end_run(
                self.run_id,
                ended_at=report["completed_at"],
                stage="completed",
                actor="runner:fixture",
                evidence=(unrelated_report_reference,),
            )

            with self.assertRaisesRegex(FinalReportError, "different artifact stores"):
                load_final_report(
                    self.fixture.artifacts,
                    report_reference,
                    state=unrelated_state,
                )
            with self.assertRaisesRegex(FinalReportError, "different artifact stores"):
                seal_final_report(
                    self.fixture.artifacts,
                    report,
                    state=unrelated_state,
                )

    def test_malformed_run_start_evidence_cannot_downgrade_completion(self) -> None:
        """Invalid JSON in one start reference blocks generic completion."""
        run_id = "workflow-malformed-start-run"
        malformed_reference = self.fixture.artifacts.publish(b"{")
        self.fixture.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor="runner:fixture",
            event_type="run_started",
            evidence=(malformed_reference,),
        )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "evidence reference is corrupt"
        ):
            self.fixture.state.end_run(
                run_id,
                stage="completed",
                actor="runner:fixture",
            )

        state = self.fixture.state.get_state(run_id)
        self.assertFalse(state.ended)
        self.assertFalse(
            any(
                event.event_type == "run_ended"
                for event in self.fixture.state.audit_events(run_id)
            )
        )

    def test_deeply_nested_run_start_json_uses_lifecycle_error(self) -> None:
        """Parser recursion failures are reported as corrupt run evidence."""
        run_id = "workflow-deep-run-start-run"
        deeply_nested_json = b"[" * 10_000 + b"]" * 10_000
        evidence_reference = self.fixture.artifacts.publish(deeply_nested_json)
        self.fixture.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor="runner:fixture",
            event_type="run_started",
            evidence=(evidence_reference,),
        )

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "evidence reference is corrupt"
        ):
            self.fixture.state.end_run(
                run_id,
                stage="completed",
                actor="runner:fixture",
            )

        self.assertFalse(self.fixture.state.get_state(run_id).ended)

    def test_ambiguous_run_start_json_cannot_downgrade_completion(self) -> None:
        """Duplicate names and nonstandard numbers are corrupt run evidence."""
        payloads = {
            "duplicate format key": (
                b'{"format":"peach-run-plan-binding-1","format":"other"}'
            ),
            "NaN": b'{"format":NaN}',
            "infinity": b'{"format":Infinity}',
            "negative infinity": b'{"format":-Infinity}',
        }
        for index, (label, payload) in enumerate(payloads.items()):
            with self.subTest(label=label):
                run_id = f"workflow-ambiguous-start-run-{index}"
                evidence_reference = self.fixture.artifacts.publish(payload)
                self.fixture.state.transition(
                    run_id,
                    expected_version=0,
                    stage="ready",
                    command_id=f"start-{run_id}",
                    actor="runner:fixture",
                    event_type="run_started",
                    evidence=(evidence_reference,),
                )
                with self.assertRaisesRegex(
                    RunLifecycleConflictError, "evidence reference is corrupt"
                ):
                    self.fixture.state.end_run(
                        run_id,
                        stage="completed",
                        actor="runner:fixture",
                    )
                self.assertFalse(self.fixture.state.get_state(run_id).ended)

    def test_multiple_run_start_references_cannot_hide_a_plan_binding(self) -> None:
        """A binding among multiple start artifacts still requires a report."""
        run_id = "workflow-multiple-bound-start-run"
        original_start = self.fixture.state.audit_events(self.run_id)[0]
        binding = json.loads(self.fixture.artifacts.read(original_start.evidence[0]))
        binding["run_id"] = run_id
        binding_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes(binding)
        )
        extra_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes({"format": "extra-start-evidence"})
        )
        self.fixture.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor="runner:fixture",
            event_type="run_started",
            evidence=(binding_reference, extra_reference),
        )

        with self.assertRaisesRegex(
            RunLifecycleConflictError,
            "plan-bound run .* requires one sealed final report",
        ):
            self.fixture.state.end_run(
                run_id,
                stage="completed",
                actor="runner:fixture",
            )
        self.assertFalse(self.fixture.state.get_state(run_id).ended)

    def test_multiple_readable_non_binding_start_references_allow_generic_completion(
        self,
    ) -> None:
        """Readable non-binding JSON references keep generic runs supported."""
        run_id = "workflow-multiple-unbound-start-run"
        evidence_references = tuple(
            self.fixture.artifacts.publish(
                acceptance_fixtures._json_bytes({"format": f"other-{index}"})
            )
            for index in range(2)
        )
        self.fixture.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor="runner:fixture",
            event_type="run_started",
            evidence=evidence_references,
        )

        terminal_event = self.fixture.state.end_run(
            run_id,
            stage="completed",
            actor="runner:fixture",
        )

        self.assertEqual(terminal_event.event_type, "run_ended")
        self.assertTrue(self.fixture.state.get_state(run_id).ended)

    def test_readable_non_binding_run_start_allows_generic_completion(self) -> None:
        """Readable start JSON outside the binding format remains generic."""
        run_id = "workflow-unbound-start-run"
        evidence_reference = self.fixture.artifacts.publish(
            acceptance_fixtures._json_bytes({"format": "another-run-format"})
        )
        self.fixture.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor="runner:fixture",
            event_type="run_started",
            evidence=(evidence_reference,),
        )

        terminal_event = self.fixture.state.end_run(
            run_id,
            stage="completed",
            actor="runner:fixture",
        )

        self.assertEqual(terminal_event.event_type, "run_ended")
        self.assertTrue(self.fixture.state.get_state(run_id).ended)

    def test_public_completion_routes_require_runner_authorization(self) -> None:
        """A sealed report alone cannot complete a plan after workspace drift."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        reports: list[str] = []

        def stop_before_end(_run_id, **kwargs):
            reports.extend(kwargs["evidence"])
            raise RuntimeError("captured sealed report")

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "end_run", stop_before_end),
            self.assertRaisesRegex(RuntimeError, "captured sealed report"),
        ):
            runner.complete_plan(requests[-1])
        self.assertEqual(len(reports), 1)
        candidate_path = self.fixture.workspace.identity.root.path / "candidate.py"
        candidate_path.write_text("VALUE = 9\n", encoding="utf-8")
        state = self.fixture.state.get_state(self.run_id)
        self.assertIsNotNone(state)

        with (
            self._test_authorities(),
            self.assertRaisesRegex(
                RunLifecycleConflictError, "current Runner authorization"
            ),
        ):
            self.fixture.state.end_run(
                self.run_id,
                expected_version=state.version,
                stage="completed",
                command_id="direct-end-after-workspace-drift",
                actor=acceptance_fixtures.RUNNER,
                evidence=(reports[0],),
            )

        with (
            self._test_authorities(),
            self.assertRaisesRegex(
                RunLifecycleConflictError, "current Runner authorization"
            ),
        ):
            self.fixture.state.transition(
                self.run_id,
                expected_version=state.version,
                stage="completed",
                command_id="direct-transition-after-workspace-drift",
                actor=acceptance_fixtures.RUNNER,
                event_type="run_ended",
                evidence=(reports[0],),
                ended=True,
                resumable=False,
            )
        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)

    def test_runner_rechecks_candidate_at_completion_commit(self) -> None:
        """Late candidate drift rolls back the authorized terminal transition."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        authorize = self.fixture.state._authorize_plan_completion
        candidate_path = self.fixture.workspace.identity.root.path / "candidate.py"

        def authorize_then_mutate(*args, **kwargs):
            authorization = authorize(*args, **kwargs)
            candidate_path.write_text("VALUE = 9\n", encoding="utf-8")
            return authorization

        with (
            self._test_authorities(),
            patch.object(
                self.fixture.state,
                "_authorize_plan_completion",
                authorize_then_mutate,
            ),
            self.assertRaisesRegex(
                RunnerBlockedError, "Final workflow validation could not be completed"
            ),
        ):
            runner.complete_plan(requests[-1])

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertFalse(
            any(
                event.event_type == "run_ended"
                for event in self.fixture.state.audit_events(self.run_id)
            )
        )

    def test_runner_rechecks_plan_source_at_completion_commit(self) -> None:
        """Late confirmed-source drift rolls back plan completion."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        transition = self.fixture.state.transition
        original_source = self.fixture.plan_path.read_text(encoding="utf-8")

        def mutate_before_commit(*args, **kwargs):
            if kwargs.get("event_type") != "run_ended":
                return transition(*args, **kwargs)
            prior_callback = kwargs.get("before_commit")

            def change_plan_then_validate() -> None:
                self.fixture.plan_path.write_text(
                    original_source.replace(
                        "Keep source order.", "Keep strict order.", 1
                    ),
                    encoding="utf-8",
                )
                if prior_callback is not None:
                    prior_callback()

            kwargs["before_commit"] = change_plan_then_validate
            return transition(*args, **kwargs)

        with (
            self._test_authorities(),
            patch.object(
                self.fixture.state,
                "transition",
                mutate_before_commit,
            ),
            self.assertRaisesRegex(
                RunnerBlockedError, "Final workflow validation could not be completed"
            ),
        ):
            runner.complete_plan(requests[-1])

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertFalse(
            any(
                event.event_type == "run_ended"
                for event in self.fixture.state.audit_events(self.run_id)
            )
        )

    def test_runner_replays_accepted_artifacts_after_commit_callback(self) -> None:
        """A decision artifact changed in the callback cannot be committed."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        accepted_event = next(
            event
            for event in reversed(self.fixture.state.audit_events(self.run_id))
            if event.event_type == "step_accepted_pass"
        )
        decision_path = self.fixture.artifacts._directory / accepted_event.evidence[0]
        transition = self.fixture.state.transition
        callback_ran = False

        def inject_evidence_mutation(*args, **kwargs):
            if kwargs.get("event_type") == "run_ended":
                prior_callback = kwargs.get("before_commit")

                def mutate_then_validate() -> None:
                    nonlocal callback_ran
                    decision_path.write_bytes(b"changed after report replay")
                    callback_ran = True
                    if prior_callback is not None:
                        prior_callback()

                kwargs["before_commit"] = mutate_then_validate
            return transition(*args, **kwargs)

        with (
            self._test_authorities(),
            patch.object(
                self.fixture.state,
                "transition",
                inject_evidence_mutation,
            ),
            self.assertRaisesRegex(
                RunnerBlockedError,
                "Final workflow validation could not be completed safely",
            ),
        ):
            runner.complete_plan(requests[-1])

        self.assertTrue(callback_ran)
        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertNotIn(
            "run_ended",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_report_seal_failure_leaves_plan_uncompleted(self) -> None:
        """A failed report publication cannot commit final plan completion."""
        _services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            _services[-1],
            self.gate,
        )
        publish = self.fixture.artifacts.publish

        def fail_final_report(data: bytes) -> str:
            try:
                document = json.loads(data)
            except (TypeError, ValueError):
                document = None
            if (
                isinstance(document, dict)
                and document.get("format") == "peach-final-workflow-report-1"
            ):
                raise OSError("synthetic report storage failure")
            return publish(data)

        with (
            self._test_authorities(),
            patch.object(self.fixture.artifacts, "publish", fail_final_report),
            self.assertRaisesRegex(RunnerBlockedError, "could not be sealed"),
        ):
            runner.complete_plan(requests[-1])

        state = self.fixture.state.get_state(self.run_id)
        events = self.fixture.state.audit_events(self.run_id)
        self.assertFalse(state.ended)
        self.assertNotEqual(state.stage, "completed")
        self.assertFalse(any(event.event_type == "run_ended" for event in events))
        with self.assertRaises(RunLifecycleConflictError):
            self.fixture.state.end_run(
                self.run_id,
                stage="completed",
                actor=acceptance_fixtures.RUNNER,
            )

    def test_plan_bound_run_cannot_complete_without_accepted_steps(self) -> None:
        """A plan-bound run cannot bypass its source-ordered acceptance gate."""
        with self.assertRaises(RunLifecycleConflictError):
            self.fixture.state.end_run(
                self.run_id,
                stage="completed",
                actor=acceptance_fixtures.RUNNER,
            )

    def test_missing_run_start_artifact_cannot_downgrade_to_generic_completion(
        self,
    ) -> None:
        """A missing recorded start artifact cannot disable report gating."""
        start_event = self.fixture.state.audit_events(self.run_id)[0]
        self.assertEqual(start_event.event_type, "run_started")
        self.assertEqual(len(start_event.evidence), 1)
        (self.fixture.artifacts._directory / start_event.evidence[0]).unlink()

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "run-start evidence reference is unavailable"
        ):
            self.fixture.state.end_run(
                self.run_id,
                stage="completed",
                actor=acceptance_fixtures.RUNNER,
            )

        state = self.fixture.state.get_state(self.run_id)
        self.assertFalse(state.ended)
        self.assertNotIn(
            "run_ended",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_failing_final_cumulative_check_keeps_run_open(self) -> None:
        """A failing final rerun cannot seal the completion report."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        run_checks = services[-1].run_checks

        def fail_final_check(*args, **kwargs):
            return replace(run_checks(*args, **kwargs), passed=False)

        with (
            self._test_authorities(),
            patch.object(services[-1], "run_checks", fail_final_check),
            self.assertRaisesRegex(
                RunnerBlockedError, "whole-plan cumulative checks did not pass"
            ),
        ):
            runner.complete_plan(requests[-1])

        events = self.fixture.state.audit_events(self.run_id)
        self.assertEqual(events[-1].event_type, "plan_final_checks_failed")
        failure_record = json.loads(self.fixture.artifacts.read(events[-1].evidence[0]))
        self.assertEqual(failure_record["format"], "peach-final-check-failure-1")
        self.assertEqual(failure_record["failure_type"], "RunnerBlockedError")
        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertNotIn("run_ended", tuple(event.event_type for event in events))

        with self._test_authorities():
            completion = runner.complete_plan(requests[-1])

        self.assertTrue(self.fixture.state.get_state(self.run_id).ended)
        self.assertEqual(services[-1].check_count, 3)
        self.assertEqual(
            self.fixture.state.audit_events(self.run_id)[-1].evidence,
            (completion.report_digest,),
        )

    def test_stale_final_check_handback_keeps_run_open(self) -> None:
        """A stale evaluation result cannot authorize report sealing."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        run_checks = services[-1].run_checks

        def return_stale_check(*args, **kwargs):
            return replace(
                run_checks(*args, **kwargs), evaluation_id="stale-evaluation"
            )

        with (
            self._test_authorities(),
            patch.object(services[-1], "run_checks", return_stale_check),
            self.assertRaisesRegex(RunnerBlockedError, "invalid result"),
        ):
            runner.complete_plan(requests[-1])

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertNotIn(
            "run_ended",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_missing_final_check_handback_keeps_run_open(self) -> None:
        """A missing whole-plan check result cannot authorize completion."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        with (
            self._test_authorities(),
            patch.object(services[-1], "run_checks", return_value=None),
            self.assertRaisesRegex(RunnerBlockedError, "returned no result"),
        ):
            runner.complete_plan(requests[-1])

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertNotIn(
            "run_ended",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_final_check_handback_must_match_attempt(self) -> None:
        """A check result from another attempt cannot authorize completion."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        run_checks = services[-1].run_checks

        def return_another_attempt(*args, **kwargs):
            return replace(run_checks(*args, **kwargs), attempt_id="another-attempt")

        with (
            self._test_authorities(),
            patch.object(services[-1], "run_checks", return_another_attempt),
            self.assertRaisesRegex(RunnerBlockedError, "another attempt"),
        ):
            runner.complete_plan(requests[-1])

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)
        self.assertNotIn(
            "run_ended",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_direct_completed_transition_requires_final_report(self) -> None:
        """The public terminal transition cannot bypass report replay."""
        _services, _requests, _results = self._run_steps()
        fake_report = self.fixture.artifacts.publish(b"ordinary artifact")
        state = self.fixture.state.get_state(self.run_id)

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "matching its full accepted plan history"
        ):
            self.fixture.state.transition(
                self.run_id,
                expected_version=state.version,
                stage="completed",
                command_id="direct-completed-transition",
                actor=acceptance_fixtures.RUNNER,
                event_type="run_ended",
                evidence=(fake_report,),
                ended=True,
                resumable=False,
            )

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)

    def test_direct_final_check_success_requires_runner_authorization(self) -> None:
        """A caller cannot forge the durable successful-check audit event."""
        self._run_steps()
        state = self.fixture.state.get_state(self.run_id)
        evidence = self.fixture.artifacts.publish(b"unverified final check")

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "current Runner authorization"
        ):
            self.fixture.state.transition(
                self.run_id,
                expected_version=state.version,
                stage="step_accepted",
                command_id="direct-final-check-success",
                actor=acceptance_fixtures.RUNNER,
                event_type="plan_final_checks_passed",
                attempt_id="invented-final-check-attempt",
                evidence=(evidence,),
            )

        self.assertEqual(self.fixture.state.get_state(self.run_id), state)
        self.assertNotIn(
            "plan_final_checks_passed",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )

    def test_end_run_rejects_report_when_run_start_binding_differs(self) -> None:
        """Report replay enforces the immutable run-start plan contract."""
        services, requests, _results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        report_references: list[tuple[str, ...]] = []

        def stop_before_end(_run_id, **kwargs):
            report_references.append(tuple(kwargs["evidence"]))
            raise RuntimeError("captured sealed report before end")

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "end_run", stop_before_end),
            self.assertRaisesRegex(RuntimeError, "captured sealed report"),
        ):
            runner.complete_plan(requests[-1])

        self.assertEqual(len(report_references), 1)
        events = self.fixture.state.audit_events(self.run_id)
        binding = json.loads(self.fixture.artifacts.read(events[0].evidence[0]))
        binding["workspace_identity_digest"] = "0" * 64
        mismatched_reference = self.fixture.artifacts.publish(
            json.dumps(
                binding,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        original_audit_events = self.fixture.state.audit_events

        def mismatched_history(run_id):
            history = original_audit_events(run_id)
            if run_id != self.run_id:
                return history
            return (replace(history[0], evidence=(mismatched_reference,)), *history[1:])

        with (
            self._test_authorities(),
            patch.object(self.fixture.state, "audit_events", mismatched_history),
            self.assertRaisesRegex(
                RunLifecycleConflictError, "matching its full accepted plan history"
            ),
        ):
            self.fixture.state.end_run(
                self.run_id,
                stage="completed",
                command_id="mismatched-start-binding",
                actor=acceptance_fixtures.RUNNER,
                evidence=report_references[0],
            )

        self.assertFalse(self.fixture.state.get_state(self.run_id).ended)


_DISPOSITION_PLAN = (
    "# Workflow\n"
    "STEP-1 and STEP-2 are standalone execution steps.\n\n"
    "## STEP-1 — First\n"
    "- **Checks** — check-one\n"
    "- **Acceptance criteria** — preserve the original order.\n"
    "- **Owner approval** — approve this execution step.\n"
    "- Implement the first operation.\n"
    "  - Retain this nested source detail.\n\n"
    "## STEP-2 — Second\n"
    "- **Checks** — check-two\n"
    "- **Acceptance criteria** — retain all evidence.\n"
    "- **Owner approval** — approve this execution step.\n"
    "- Implement the second operation.\n\n"
    "## Notes\n"
    "This explanatory section remains outside execution scope.\n"
    "- This context task is not a dispatched step.\n"
)


class WorkflowItemDispositionTests(unittest.TestCase):
    """Cover every mapped-item disposition in a complete final report."""

    _test_authorities = WorkflowTests._test_authorities
    _request = WorkflowTests._request
    _run_steps = WorkflowTests._run_steps

    def setUp(self) -> None:
        """Build an integrated fixture with nested and context plan items."""
        self.fixture = acceptance_fixtures.StepAcceptanceTests(
            "test_zero_finding_pass_accepts_and_records_all_evidence"
        )
        with patch.object(acceptance_fixtures, "_PLAN", _DISPOSITION_PLAN):
            self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.run_id = "workflow-disposition-report-run"
        self.binding_template, self.policy = self.fixture._start_evaluation_run(
            self.run_id,
            "workflow-disposition-evaluation-template",
        )
        self.gate = _AttemptGate()

    def test_every_source_item_has_its_exact_disposition_and_lineage(self) -> None:
        """Report all accepted, covered, and non-executable source items."""
        services, requests, results = self._run_steps()
        runner = Runner(
            self.fixture.state,
            self.fixture.workspace,
            self.policy,
            services[-1],
            self.gate,
        )
        with self._test_authorities():
            completion = runner.complete_plan(requests[-1])

        report = load_final_report(
            self.fixture.artifacts, completion.report_digest, state=self.fixture.state
        )
        mapped_items = self.fixture.confirmed.mapping.items
        self.assertGreater(len(mapped_items), len(self.fixture.items))
        self.assertTrue(
            any(
                item.parent_id in {step.id for step in self.fixture.items}
                for item in mapped_items
                if not item.dispatchable
            )
        )
        self.assertTrue(
            any(
                not item.dispatchable
                and item.kind in {"heading", "context", "task"}
                and not self._accepted_ancestor(item)
                for item in mapped_items
            )
        )

        rows = report["items"]
        self.assertEqual(
            tuple(row["item_id"] for row in rows),
            tuple(item.id for item in mapped_items),
        )
        rows_by_id = {row["item_id"]: row for row in rows}
        evidence_by_step = {
            item.id: list(dict.fromkeys(result.decision.event.evidence))
            for item, result in zip(self.fixture.items, results, strict=True)
        }
        for item in mapped_items:
            row = rows_by_id[item.id]
            self.assertEqual(row["kind"], item.kind)
            self.assertEqual(row["text"], item.text)
            self.assertEqual(row["source_span"], asdict(item.source_span))
            self.assertEqual(row["source_id"], item.source_id)
            self.assertEqual(row["parent_id"], item.parent_id)
            ancestor = self._accepted_ancestor(item)
            if item.dispatchable:
                self.assertEqual(row["disposition"], "accepted")
                self.assertEqual(row["related_step_id"], item.id)
                self.assertEqual(
                    row["rationale"], "Accepted under the recorded step decision."
                )
                self.assertEqual(row["evidence_references"], evidence_by_step[item.id])
            elif ancestor is not None:
                self.assertEqual(row["disposition"], "covered_by_accepted_step")
                self.assertEqual(row["related_step_id"], ancestor)
                self.assertEqual(
                    row["rationale"],
                    "Mapped under the accepted execution step and retained in its "
                    "source item closure.",
                )
                self.assertEqual(row["evidence_references"], evidence_by_step[ancestor])
            else:
                self.assertEqual(
                    row["disposition"], "retained_as_non_executable_context"
                )
                self.assertIsNone(row["related_step_id"])
                self.assertEqual(
                    row["rationale"],
                    "The confirmed mapping does not designate this source item "
                    "for execution; its original text and location remain recorded.",
                )
                self.assertEqual(
                    row["evidence_references"],
                    [self.fixture.confirmed.artifact_digest],
                )

    def _accepted_ancestor(self, item) -> str | None:
        """Find the nearest accepted dispatchable parent for one item."""
        by_id = {
            candidate.id: candidate
            for candidate in self.fixture.confirmed.mapping.items
        }
        accepted_ids = {candidate.id for candidate in self.fixture.items}
        parent_id = item.parent_id
        while parent_id is not None:
            if parent_id in accepted_ids:
                return parent_id
            parent = by_id[parent_id]
            parent_id = parent.parent_id
        return None
        self.assertNotIn(
            "run_ended",
            tuple(
                event.event_type
                for event in self.fixture.state.audit_events(self.run_id)
            ),
        )


if __name__ == "__main__":
    unittest.main()
