"""Tests for current-evaluation decisions and atomic step acceptance (IP-06B)."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from peach import candidate as candidate_module
from peach import decisions as decisions_module
from peach.artifacts import RunLifecycleConflictError, parse_utc_timestamp
from peach.candidate import (
    load_candidate_seal,
    seal_candidate,
    workspace_identity_digest,
)
from peach.checks import (
    CheckReceipt,
    CheckContractSource,
    CheckDefinition,
    RequiredCheck,
    _OUTPUT_FORMAT,
    _RECEIPT_FORMAT,
    _attempt_marker,
    _build_check_execution_context_document,
    _expected_view,
    _view_digest,
    _validate_persisted_check_receipt,
    confirm_check_contracts,
)
from peach.decisions import (
    AcceptanceBlockedError,
    AcceptancePolicy,
    ApprovalDecision,
    ApprovalRequirement,
    CumulativeCheckReceipt,
    CriterionDecision,
    DecisionError,
    DecisionAction,
    EvaluationBinding,
    OwnerOverride,
    RejectionFeedback,
    StaleDecisionError,
    UnauthorizedDecisionError,
    VerifiedCumulativeChecks,
    criterion_ids,
    decide_step,
    human_gate_ids,
    _issue_cumulative_checks,
    _accepted_steps,
    record_review,
    record_evaluation,
)
from peach.plan import confirm_plan, load_confirmed_plan, map_plan
from peach.review import (
    FindingDisposition,
    FindingDispositionEvidence,
    ReviewBinding,
    ReviewEnvelope,
    ReviewExpectation,
    ReviewFinding,
    publish_finding_disposition_evidence,
    publish_verified_review,
)
from peach.state import StateStore
from peach.workspace import WorktreeIdentity, create_worktree


OWNER = "owner:fixture"
RUNNER = "runner:fixture"
REVIEWER_PROFILE = "reviewer:fixture"
_PLAN = (
    "Rows in the following table are the execution steps.\n\n"
    "| Execution step | Depends on | Checks | Acceptance criteria | Gates |\n"
    "| --- | --- | --- | --- | --- |\n"
    "| STEP-1 | None | check-one | Keep source order. | Owner approval |\n"
    "| STEP-2 | STEP-1 | check-two | Preserve all evidence. | Owner approval |\n"
)


def _timestamp() -> str:
    """Return a canonical UTC timestamp for review fixtures."""

    return datetime.now(UTC).isoformat()


def _json_bytes(value: object) -> bytes:
    """Encode the same stable JSON form used by acceptance records."""

    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _publish_fixture_check_receipt(
    artifacts,
    binding: EvaluationBinding,
    required: RequiredCheck,
    attempt_id: str,
    *,
    candidate_digest: str | None = None,
    outcome: str = "passed",
) -> CumulativeCheckReceipt:
    """Publish a synthetic receipt that obeys the standard check contract."""
    receipt_candidate = candidate_digest or binding.candidate_digest
    seal = load_candidate_seal(artifacts, binding.candidate_digest)
    files, directories = _expected_view(seal)
    marker = _attempt_marker(attempt_id)
    marker_reference = artifacts.publish(marker)
    stdout = artifacts.publish(b"CHECKS=1 passed\n")
    stderr = artifacts.publish(b"")
    native = artifacts.publish(b"fixture-native-check-observation")
    output_files = []
    for path in required.check.declared_outputs:
        output_digest = artifacts.publish(b"")
        output_files.append(
            {
                "path": path,
                "digest": output_digest,
                "size": 0,
                "executable": False,
            }
        )
    output_manifest = artifacts.publish(
        _json_bytes(
            {
                "format": _OUTPUT_FORMAT,
                "declared_outputs": list(required.check.declared_outputs),
                "directories": sorted(
                    {
                        "/".join(path.split("/")[:index])
                        for path in required.check.declared_outputs
                        for index in range(1, len(path.split("/")))
                    }
                ),
                "files": output_files,
            }
        )
    )
    started_at = _timestamp()
    resolved_command = ("/fixture/bin/check", *required.check.command[1:])
    execution_context = _build_check_execution_context_document(
        required.check,
        candidate_digest=receipt_candidate,
        evaluation_id=binding.evaluation_id,
        attempt_id=attempt_id,
        resolved_command=resolved_command,
        environment={},
        executable_identity={
            "path": resolved_command[0],
            "file_metadata": [1, 2, 3, 4, 5, 6, 7, 8, 9],
            "parent_metadata": [10, 11, 12, 13, 14, 15, 16, 17, 18],
            "digest": hashlib.sha256(b"fixture executable").hexdigest(),
        },
        supervisor_identity="fixture-supervisor",
        qualification_digest=None,
        capabilities=(),
        qualification_verifier_identity=None,
        platform_name="fixture-platform",
        python_version="fixture-python",
    )
    execution_context_reference = artifacts.publish(_json_bytes(execution_context))
    environment_identity = hashlib.sha256(
        _json_bytes(execution_context["identity_document"])
    ).hexdigest()
    executed_command_digest = hashlib.sha256(
        _json_bytes(list(resolved_command))
    ).hexdigest()
    receipt = CheckReceipt(
        digest="0" * 64,
        attempt_marker_digest=hashlib.sha256(marker).hexdigest(),
        check_id=required.check.check_id,
        check_identity=required.check.identity,
        candidate_digest=receipt_candidate,
        evaluation_id=binding.evaluation_id,
        attempt_id=attempt_id,
        environment_identity=environment_identity,
        executed_command_digest=executed_command_digest,
        execution_context_reference=execution_context_reference,
        environment_keys=(),
        process_id=1234,
        candidate_view_digest=_view_digest(files, directories),
        supervisor_identity="fixture-supervisor",
        qualification_verifier_identity=None,
        supervisor_qualification_digest=None,
        supervisor_capabilities=(),
        product_qualified=False,
        outcome=outcome,
        exit_code=0 if outcome == "passed" else 1,
        timed_out=False,
        process_tree_quiescent=True,
        process_group_id=1234,
        process_start_identity=None,
        candidate_input_integrity=True,
        execution_environment_integrity=True,
        output_integrity=True,
        output_manifest_digest=output_manifest,
        stdout_digest=stdout,
        stderr_digest=stderr,
        native_evidence_digest=native,
        started_at=started_at,
        ended_at=started_at,
        error_type=None,
        reconciliation_path=None,
    )
    document = asdict(receipt)
    del document["digest"]
    document["attempt_marker_digest"] = marker_reference
    document["environment_keys"] = list(receipt.environment_keys)
    document["supervisor_capabilities"] = list(receipt.supervisor_capabilities)
    document["format"] = _RECEIPT_FORMAT
    receipt_digest = artifacts.publish(_json_bytes(document))
    if outcome == "passed" and receipt_candidate == binding.candidate_digest:
        _validate_persisted_check_receipt(
            artifacts,
            receipt_digest,
            required.check,
            candidate_digest=binding.candidate_digest,
            evaluation_id=binding.evaluation_id,
            attempt_id=attempt_id,
        )
    return CumulativeCheckReceipt(
        check_identity=required.check.identity,
        receipt_digest=receipt_digest,
        attempt_id=attempt_id,
        outcome=outcome,
    )


class _FixtureCumulativeAuthority:
    """Supply synthetic observations only inside patched transaction tests."""

    def __init__(
        self,
        artifacts,
        *,
        mutation: str | None = None,
        receipt_records: dict[str, tuple[CumulativeCheckReceipt, ...]] | None = None,
    ) -> None:
        self.artifacts = artifacts
        self.mutation = mutation
        self.receipt_records = receipt_records if receipt_records is not None else {}
        self.identity = "test-double; not a product verifier"
        self.required_identities: tuple[str, ...] = ()
        self.accepted_steps: tuple[str, ...] = ()

    def verify_current(
        self,
        artifacts,
        workspace,
        binding: EvaluationBinding,
        accepted_steps: tuple[str, ...],
        required_checks: tuple[RequiredCheck, ...],
    ) -> VerifiedCumulativeChecks:
        """Return a sealed-by-fixture proof for exact required check identities."""

        self.accepted_steps = accepted_steps
        identities = tuple(value.check.identity for value in required_checks)
        self.required_identities = identities
        selected = identities
        if self.mutation == "omit_first" and selected:
            selected = selected[1:]
        supplied_receipts = self.receipt_records.get(binding.evaluation_id)
        if supplied_receipts is not None and self.mutation is None:
            selected_receipts = tuple(
                receipt
                for receipt in supplied_receipts
                if receipt.check_identity in selected
            )
            if (
                tuple(receipt.check_identity for receipt in selected_receipts)
                != selected
            ):
                raise AssertionError(
                    "Fixture check receipts do not match required checks"
                )
            receipts = selected_receipts
        else:
            selected_checks = tuple(
                value for value in required_checks if value.check.identity in selected
            )
            attempt_ids_for_receipts = tuple(
                f"attempt:{binding.evaluation_id}:{index}"
                for index in range(1, len(selected_checks) + 1)
            )
            receipts = tuple(
                _publish_fixture_check_receipt(
                    self.artifacts,
                    binding,
                    required,
                    attempt_id,
                    candidate_digest=(
                        "0" * 64 if self.mutation == "receipt_wrong_candidate" else None
                    ),
                    outcome=(
                        "failed" if self.mutation == "failed_receipt" else "passed"
                    ),
                )
                for required, attempt_id in zip(
                    selected_checks, attempt_ids_for_receipts, strict=True
                )
            )
        attempt_ids = tuple(receipt.attempt_id for receipt in receipts)
        candidate_digest = (
            "0" * 64 if self.mutation == "stale_candidate" else binding.candidate_digest
        )
        attested_binding = replace(binding, candidate_digest=candidate_digest)
        fields = {
            "format": "peach-cumulative-check-attestation-1",
            "binding": {key: value for key, value in vars(attested_binding).items()},
            "required_check_identities": list(identities),
            "receipts": [
                {
                    "check_identity": receipt.check_identity,
                    "receipt_digest": receipt.receipt_digest,
                    "attempt_id": receipt.attempt_id,
                    "outcome": receipt.outcome,
                }
                for receipt in receipts
            ],
            "attempt_ids": list(attempt_ids),
            "used_attempt_ids": [receipt.attempt_id for receipt in receipts],
            "attempt_set_digest": hashlib.sha256(
                _json_bytes(list(attempt_ids))
            ).hexdigest(),
            "qualification_reference": self.artifacts.publish(
                _json_bytes(
                    {
                        "format": "test-cumulative-qualification-1",
                        "verifier_id": self.identity,
                        "qualified": True,
                        "evidence_kind": "test-only",
                    }
                )
            ),
            "verifier_id": self.identity,
            "evidence_kind": "product",
        }
        attestation_reference = self.artifacts.publish(_json_bytes(fields))
        if self.mutation == "attestation_mismatch":
            attestation_reference = self.artifacts.publish(b"not an attestation")
        return _issue_cumulative_checks(
            authority=self,
            binding=attested_binding,
            required_check_identities=identities,
            receipts=receipts,
            attempt_ids=attempt_ids,
            attempt_set_digest=hashlib.sha256(
                _json_bytes(list(attempt_ids))
            ).hexdigest(),
            attestation_reference=attestation_reference,
            qualification_reference=fields["qualification_reference"],
        )

    def verify_persisted(
        self,
        artifacts,
        binding,
        accepted_steps,
        required_checks,
        attestation_reference,
        attestation,
        evidence_references,
    ) -> bool:
        """Recheck fixture receipts against their saved evaluation binding."""

        identities = tuple(value.check.identity for value in required_checks)
        if (
            attestation.get("binding") != vars(binding)
            or attestation.get("required_check_identities") != list(identities)
            or attestation.get("verifier_id") != self.identity
            or attestation.get("evidence_kind") != "product"
            or attestation_reference not in evidence_references
        ):
            return False
        try:
            qualification = json.loads(
                artifacts.read(attestation["qualification_reference"])
            )
            if qualification != {
                "format": "test-cumulative-qualification-1",
                "verifier_id": self.identity,
                "qualified": True,
                "evidence_kind": "test-only",
            }:
                return False
            attempts = attestation["attempt_ids"]
            used_attempts = attestation["used_attempt_ids"]
            receipts = attestation["receipts"]
            if (
                len(attempts) != len(identities)
                or len(receipts) != len(identities)
                or used_attempts != [receipt.get("attempt_id") for receipt in receipts]
            ):
                return False
            required_by_identity = {
                required.check.identity: required for required in required_checks
            }
            for index, (identity, attempt_id, receipt) in enumerate(
                zip(identities, attempts, receipts, strict=True), start=1
            ):
                expected_attempt = f"attempt:{binding.evaluation_id}:{index}"
                if (
                    attempt_id != expected_attempt
                    or receipt.get("check_identity") != identity
                    or receipt.get("attempt_id") != attempt_id
                    or receipt.get("outcome") != "passed"
                    or receipt.get("receipt_digest") not in evidence_references
                ):
                    return False
                _validate_persisted_check_receipt(
                    artifacts,
                    receipt["receipt_digest"],
                    required_by_identity[identity].check,
                    candidate_digest=binding.candidate_digest,
                    evaluation_id=binding.evaluation_id,
                    attempt_id=attempt_id,
                )
        except (KeyError, OSError, TypeError, ValueError, RuntimeError):
            return False
        return True


class _FixtureRuntimeReviewAuthority:
    """Test-only provenance hook; it does not qualify a product reviewer."""

    identity = "test-review-authority; not product-qualified"

    def verify_review(self, artifacts, workspace, binding, review) -> str:
        """Publish fixture-only provenance bytes for one test review."""

        if (
            review.envelope.source != "runtime"
            or review.evidence_kind != "observed_runtime"
            or review.envelope.binding.run_id != binding.run_id
            or review.envelope.binding.evaluation_id != binding.evaluation_id
        ):
            raise ValueError("Review does not match the fixture evaluation")
        return artifacts.publish(
            _json_bytes(
                {
                    "format": "test-runtime-review-source-1",
                    "authority_id": self.identity,
                    "review_digest": review.digest,
                    "binding": vars(binding),
                    "review_binding": vars(review.envelope.binding),
                    "reviewer_profile_id": review.envelope.reviewer_profile_id,
                    "reviewer_profile_version": review.envelope.reviewer_profile_version,
                    "source_reference": review.envelope.source_reference,
                }
            )
        )

    def verify_persisted_review(
        self, artifacts, binding, envelope, source_evidence_reference
    ) -> bool:
        """Reverify fixture provenance bytes against their saved scope."""

        try:
            document = json.loads(artifacts.read(source_evidence_reference))
        except (OSError, TypeError, ValueError):
            return False
        return document == {
            "format": "test-runtime-review-source-1",
            "authority_id": self.identity,
            "review_digest": hashlib.sha256(
                _json_bytes(
                    {
                        "format": "peach-review-envelope-1",
                        "envelope": asdict(envelope),
                    }
                )
            ).hexdigest(),
            "binding": vars(binding),
            "review_binding": vars(envelope.binding),
            "reviewer_profile_id": envelope.reviewer_profile_id,
            "reviewer_profile_version": envelope.reviewer_profile_version,
            "source_reference": envelope.source_reference,
        }


class _FixtureCriterionEvidenceAuthority:
    """Test-only attestation for automatic criterion decisions."""

    identity = "test-criterion-evidence-authority"

    def verify_current_criteria(self, artifacts, binding, item, decisions) -> str:
        """Retain an exact transcript of the current automatic criterion rows."""

        expected_ids = tuple(criterion_id for criterion_id in criterion_ids(item))
        actual_ids = tuple(row.get("criterion_id") for row in decisions)
        try:
            actual_positions = tuple(expected_ids.index(value) for value in actual_ids)
        except ValueError as error:
            raise ValueError(
                "Automatic criterion rows do not match the plan"
            ) from error
        if actual_positions != tuple(sorted(set(actual_positions))):
            raise ValueError("Automatic criterion rows are duplicated or unordered")
        for row in decisions:
            if (
                row.get("method") != "automatic"
                or row.get("status") != "satisfied"
                or row.get("binding") != asdict(binding)
                or row.get("actor") != RUNNER
            ):
                raise ValueError("Automatic criterion row has stale authority")
            references = row.get("evidence_references")
            if not isinstance(references, (tuple, list)) or not references:
                raise ValueError("Automatic criterion evidence is missing")
            for reference in references:
                artifacts.verify(reference)
        return artifacts.publish(_json_bytes(self._document(binding, item, decisions)))

    def verify_persisted_criteria(
        self,
        artifacts,
        binding,
        item,
        decisions,
        attestation_reference,
        evidence_references,
    ) -> bool:
        """Verify the exact retained transcript and all criterion references."""

        if attestation_reference not in evidence_references:
            return False
        try:
            document = json.loads(artifacts.read(attestation_reference))
            for row in decisions:
                references = row.get("evidence_references")
                if not isinstance(references, (list, tuple)) or any(
                    reference not in evidence_references for reference in references
                ):
                    return False
                for reference in references:
                    artifacts.verify(reference)
        except (OSError, TypeError, ValueError):
            return False
        return document == self._document(binding, item, decisions)

    def _document(self, binding, item, decisions):
        """Return canonical fixture evidence bound to evaluation and criteria."""

        return json.loads(
            _json_bytes(
                {
                    "format": "test-criterion-evidence-attestation-1",
                    "authority_id": self.identity,
                    "binding": asdict(binding),
                    "criterion_texts": [value.text for value in item.criteria],
                    "decisions": list(decisions),
                }
            )
        )


class _FixtureHumanResponseAuthority:
    """Test-only response attestation; it cannot authenticate product users."""

    identity = "test-human-response-authority"

    def __init__(self) -> None:
        self.reject_persisted = False

    def verify_current_responses(
        self, artifacts, binding, policy, action, responses
    ) -> str:
        """Persist a fixture transcript after checking actor and binding scope."""

        if policy.human_authority_id != self.identity:
            raise ValueError("Policy selects another human authority")
        for item in responses:
            if not isinstance(item, dict) or set(item) != {"kind", "response"}:
                raise ValueError("Malformed fixture response")
            kind = item["kind"]
            response = item["response"]
            if not isinstance(response, dict):
                raise ValueError("Malformed fixture response body")
            actor = response.get("actor")
            if kind == "approval":
                requirement = next(
                    (
                        value
                        for value in policy.approval_requirements
                        if value.gate_id == response.get("gate_id")
                    ),
                    None,
                )
                if requirement is None or actor != requirement.approver_id:
                    raise ValueError("Approval actor is not assigned to this gate")
            elif kind in {"owner_criterion", "owner_override"}:
                if actor != policy.owner_id:
                    raise ValueError("Response actor is not the configured Owner")
            elif kind == "rejection":
                authorized = {policy.owner_id} | {
                    value.approver_id for value in policy.approval_requirements
                }
                if actor not in authorized:
                    raise ValueError("Response actor is not authorized to reject")
            else:
                raise ValueError("Unknown fixture human response kind")
            response_binding = response.get("binding")
            if response_binding is not None and response_binding != asdict(binding):
                raise ValueError("Response is bound to another evaluation")
            for reference in self._response_references(response):
                artifacts.verify(reference)
        return artifacts.publish(
            _json_bytes(self._attestation_document(binding, policy, action, responses))
        )

    def verify_persisted_responses(
        self,
        artifacts,
        binding,
        policy,
        action,
        responses,
        attestation_reference,
        evidence_references,
    ) -> bool:
        """Recheck the exact fixture response transcript and retained evidence."""

        if self.reject_persisted or attestation_reference not in evidence_references:
            return False
        try:
            document = json.loads(artifacts.read(attestation_reference))
            for item in responses:
                for reference in self._response_references(item["response"]):
                    if reference not in evidence_references:
                        return False
                    artifacts.verify(reference)
        except (KeyError, OSError, TypeError, ValueError):
            return False
        return document == self._attestation_document(
            binding, policy, action, responses
        )

    def _attestation_document(self, binding, policy, action, responses):
        """Build the canonical fixture proof bound to this policy and action."""

        return json.loads(
            _json_bytes(
                {
                    "format": "test-human-response-attestation-1",
                    "authority_id": self.identity,
                    "binding": asdict(binding),
                    "policy_digest": policy.digest,
                    "action": action,
                    "responses": list(responses),
                }
            )
        )

    @staticmethod
    def _response_references(response):
        """Return every artifact a fixture response claims as authority/evidence."""

        references = []
        authority_reference = response.get("authority_reference")
        if isinstance(authority_reference, str):
            references.append(authority_reference)
        evidence_references = response.get("evidence_references", ())
        if isinstance(evidence_references, (list, tuple)):
            references.extend(
                reference
                for reference in evidence_references
                if isinstance(reference, str)
            )
        return tuple(references)


def _git(root: Path, *arguments: str) -> bytes:
    """Run isolated local Git plumbing for the disposable candidate fixture."""

    result = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "user.name=Acceptance Fixture",
            "-c",
            "user.email=acceptance-fixture@example.invalid",
            "-C",
            os.fspath(root),
            *arguments,
        ],
        env={
            "PATH": os.defpath,
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_OPTIONAL_LOCKS": "0",
        },
        capture_output=True,
        check=True,
    )
    return result.stdout


class StepAcceptanceTests(unittest.TestCase):
    """Exercise exact-evaluation acceptance and owner-decision boundaries."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self._test_cumulative_authorities = {}
        self._fixture_check_receipts: dict[str, tuple[CumulativeCheckReceipt, ...]] = {}
        self._test_runtime_authorities = {}
        self._test_criterion_authority = _FixtureCriterionEvidenceAuthority()
        self._test_criterion_authorities = {
            self._test_criterion_authority.identity: self._test_criterion_authority
        }
        self._test_human_authority = _FixtureHumanResponseAuthority()
        self._test_human_authorities = {
            self._test_human_authority.identity: self._test_human_authority
        }
        human_authority_patcher = patch.object(
            decisions_module,
            "_REGISTERED_HUMAN_RESPONSE_AUTHORITIES",
            dict(self._test_human_authorities),
        )
        human_authority_patcher.start()
        self.addCleanup(human_authority_patcher.stop)
        self.state = StateStore(self.root / "control")
        self.artifacts = self.state.artifacts
        primary = self.root / "primary"
        primary.mkdir()
        (primary / "candidate.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git(primary, "init", "-q", "-b", "main")
        _git(primary, "add", "candidate.py")
        _git(primary, "commit", "-qm", "Candidate fixture base")
        base_commit = _git(primary, "rev-parse", "HEAD").decode().strip()
        self.workspace = create_worktree(
            WorktreeIdentity.inspect(primary),
            self.root / "candidate-worktree",
            base_commit,
        )
        self.candidate = seal_candidate(
            self.artifacts,
            self.workspace,
            included_paths=("candidate.py",),
            authorized_uses=("review", "test"),
        )
        self.plan_path = self.root / "plan.md"
        self.plan_path.write_text(_PLAN, encoding="utf-8")
        self.mapping = map_plan(_PLAN)
        self.confirmed = confirm_plan(
            _PLAN,
            self.mapping,
            self.artifacts,
            confirmed_by=OWNER,
            source_path=self.plan_path,
        )
        self.items = self.confirmed.mapping.dispatchable_items
        contracts = tuple(
            CheckContractSource(
                step_id=item.id,
                source=item.checks[0],
                check=CheckDefinition(
                    check_id=f"check.{item.id.lower()}",
                    command=("python", "-c", "print('CHECKS=1 passed')"),
                    success_pattern=r"CHECKS=[1-9][0-9]* passed",
                ),
            )
            for item in self.items
        )
        self.contract_digest = confirm_check_contracts(
            self.artifacts,
            self.confirmed.artifact_digest,
            contracts,
            confirmed_by=OWNER,
        )
        self.state.transition(
            "run-1",
            expected_version=0,
            stage="ready",
            command_id="run-start",
            actor=RUNNER,
            event_type="run_started",
        )
        self.binding = self._record_evaluation(
            self.items[0], "evaluation-1", expected_version=1
        )

    def _policy(self, item) -> AcceptancePolicy:
        """Build the authenticated policy for one step's human gates."""

        return AcceptancePolicy(
            owner_id=OWNER,
            runner_id=RUNNER,
            reviewer_profile_id=REVIEWER_PROFILE,
            reviewer_profile_version=1,
            human_authority_id=self._test_human_authority.identity,
            approval_requirements=tuple(
                ApprovalRequirement(gate_id=gate_id, approver_id=OWNER)
                for gate_id in human_gate_ids(item)
            ),
        )

    def _record_evaluation(
        self, item, evaluation_id: str, *, expected_version: int
    ) -> EvaluationBinding:
        """Persist one exact evaluation and return its gate binding."""

        policy = self._policy(item)
        binding = EvaluationBinding(
            run_id="run-1",
            step_id=item.id,
            plan_digest=self.confirmed.artifact_digest,
            execution_revision=self.confirmed.execution_revision,
            check_contract_digest=self.contract_digest,
            candidate_digest=self.candidate.digest,
            evaluation_id=evaluation_id,
            policy_digest=policy.digest,
            workspace_identity_digest=workspace_identity_digest(self.workspace),
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_CRITERION_EVIDENCE_AUTHORITIES",
                dict(self._test_criterion_authorities),
            ),
        ):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                binding,
                policy,
                expected_version=expected_version,
                command_id=f"evaluation-command:{evaluation_id}",
                actor=RUNNER,
            )
        return binding

    def _start_evaluation_run(
        self, run_id: str, evaluation_id: str
    ) -> tuple[EvaluationBinding, AcceptancePolicy]:
        """Start an isolated run for evaluation-commit race regressions."""

        policy = self._policy(self.items[0])
        binding = replace(
            self.binding,
            run_id=run_id,
            evaluation_id=evaluation_id,
            policy_digest=policy.digest,
        )
        run_binding_reference = self.artifacts.publish(
            _json_bytes(
                {
                    "format": "peach-run-plan-binding-1",
                    "run_id": run_id,
                    "plan_digest": self.confirmed.artifact_digest,
                    "execution_revision": self.confirmed.execution_revision,
                    "check_contract_digest": self.contract_digest,
                    "workspace_identity_digest": workspace_identity_digest(
                        self.workspace
                    ),
                }
            )
        )
        self.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id=f"start-{run_id}",
            actor=RUNNER,
            event_type="run_started",
            evidence=(run_binding_reference,),
        )
        return binding, policy

    def _review(
        self,
        binding: EvaluationBinding,
        *,
        verdict: str = "PASS",
        findings: tuple[ReviewFinding, ...] = (),
        prior_review_digests: tuple[str, ...] = (),
        prior_finding_ids: tuple[str, ...] = (),
        prior_dispositions: tuple[FindingDisposition, ...] = (),
        attempt: str = "review-1",
        reviewer_session: str = "reviewer-session-1",
        coder_session: str = "coder-session-1",
        source: str = "runtime",
        profile_id: str = REVIEWER_PROFILE,
        allow_presentation_lineage: bool = False,
    ):
        """Publish a fully verified runtime-shaped review envelope."""

        review_binding = ReviewBinding(
            run_id=binding.run_id,
            step_id=binding.step_id,
            plan_digest=binding.plan_digest,
            candidate_digest=binding.candidate_digest,
            evaluation_id=binding.evaluation_id,
            attempt_id=attempt,
            coder_session_id=coder_session,
            reviewer_session_id=reviewer_session,
        )
        envelope = ReviewEnvelope(
            binding=review_binding,
            reviewer_profile_id=profile_id,
            reviewer_profile_version=1,
            verdict=verdict,
            findings=findings,
            prior_dispositions=prior_dispositions,
            source=source,
            source_reference=f"review-source:{attempt}",
            received_at=_timestamp(),
            prior_review_digests=prior_review_digests,
        )
        return publish_verified_review(
            self.artifacts,
            envelope,
            ReviewExpectation(
                binding=review_binding,
                reviewer_profile_id=profile_id,
                reviewer_profile_version=1,
                prior_finding_ids=prior_finding_ids,
                prior_review_digests=prior_review_digests,
            ),
            allow_presentation_lineage=allow_presentation_lineage,
        )

    def _criteria(
        self, binding: EvaluationBinding, item, *, method: str = "owner"
    ) -> tuple[CriterionDecision, ...]:
        """Return current, evidenced results for every mapped criterion."""

        decisions = []
        for criterion_id in criterion_ids(item):
            evidence = self.artifacts.publish(
                f"criterion:{binding.evaluation_id}:{criterion_id}".encode()
            )
            decisions.append(
                CriterionDecision(
                    criterion_id=criterion_id,
                    status="satisfied",
                    method=method,
                    actor=OWNER if method == "owner" else RUNNER,
                    binding=binding,
                    evidence_references=(evidence,),
                )
            )
        return tuple(decisions)

    def _approvals(
        self, binding: EvaluationBinding, item, *, stale: bool = False
    ) -> tuple[ApprovalDecision, ...]:
        """Return the configured approver's retained current responses."""

        approvals = []
        approval_binding = (
            replace(
                binding,
                candidate_digest="b" * 64,
                evaluation_id="evaluation-1",
            )
            if stale
            else binding
        )
        for gate_id in human_gate_ids(item):
            authority = self.artifacts.publish(f"approval-authority:{gate_id}".encode())
            evidence = self.artifacts.publish(f"approval:{gate_id}".encode())
            approvals.append(
                ApprovalDecision(
                    gate_id=gate_id,
                    status="approved",
                    actor=OWNER,
                    binding=approval_binding,
                    authority_reference=authority,
                    evidence_references=(evidence,),
                )
            )
        return tuple(approvals)

    def _accept(
        self,
        binding: EvaluationBinding,
        *,
        action: DecisionAction = "accept_pass",
        review=None,
        authority: _FixtureCumulativeAuthority | None = None,
        criteria: tuple[CriterionDecision, ...] | None = None,
        approvals: tuple[ApprovalDecision, ...] | None = None,
        override: OwnerOverride | None = None,
        actor: str | None = None,
    ):
        """Submit one test decision against the current state's version."""

        item = self.confirmed.mapping.item(binding.step_id)
        if actor is None:
            actor = OWNER if action == "accept_by_owner" else RUNNER
        evidence = authority or _FixtureCumulativeAuthority(self.artifacts)
        self._test_cumulative_authorities[evidence.identity] = evidence
        review_authority = self._test_runtime_authorities.setdefault(
            _FixtureRuntimeReviewAuthority.identity,
            _FixtureRuntimeReviewAuthority(),
        )
        if review is not None:
            latest_review = next(
                (
                    event
                    for event in reversed(self.state.audit_events("run-1"))
                    if event.event_type == "review_recorded"
                ),
                None,
            )
            if (
                latest_review is None
                or not latest_review.evidence
                or latest_review.evidence[0] != review.digest
            ):
                self._record_review(
                    binding,
                    review,
                    command_id=f"review-record:{review.digest}",
                )
        decision_event_type = {
            "accept_pass": "step_accepted_pass",
            "accept_by_owner": "step_accepted_by_owner",
            "reject": "step_rejected",
        }[action]
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                {review_authority.identity: review_authority},
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_CRITERION_EVIDENCE_AUTHORITIES",
                dict(self._test_criterion_authorities),
            ),
        ):
            return decide_step(
                self.artifacts,
                self.state,
                self.workspace,
                binding,
                self._policy(item),
                expected_version=self.state.get_state("run-1").version,
                command_id=(
                    f"runner:{binding.run_id}:{binding.step_id}:"
                    f"{decision_event_type}:{action}-"
                    f"{binding.evaluation_id.replace(':', '-')}"
                ),
                action=action,
                actor=actor,
                cumulative_authority=evidence,
                runtime_authority=review_authority,
                criterion_authority=self._test_criterion_authority,
                review=review,
                criterion_decisions=(
                    self._criteria(binding, item) if criteria is None else criteria
                ),
                approvals=(
                    self._approvals(binding, item) if approvals is None else approvals
                ),
                owner_override=override,
            )

    def _record_review(
        self,
        binding: EvaluationBinding,
        review,
        *,
        command_id: str,
    ):
        """Record a test review under an isolated test-only authority patch."""

        item = self.confirmed.mapping.item(binding.step_id)
        authority = self._test_runtime_authorities.setdefault(
            _FixtureRuntimeReviewAuthority.identity,
            _FixtureRuntimeReviewAuthority(),
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                {authority.identity: authority},
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_CRITERION_EVIDENCE_AUTHORITIES",
                dict(self._test_criterion_authorities),
            ),
        ):
            return record_review(
                self.artifacts,
                self.state,
                self.workspace,
                binding,
                self._policy(item),
                review,
                runtime_authority=authority,
                expected_version=self.state.get_state("run-1").version,
                command_id=(
                    f"runner:{binding.run_id}:{binding.step_id}:review_recorded:"
                    f"{command_id.replace(':', '-')}"
                ),
            )

    def _fail_review(self, binding: EvaluationBinding):
        """Return a valid review with one active finding."""

        finding = ReviewFinding(
            finding_id="finding-1",
            severity="minor",
            summary="A required acceptance case is missing.",
            details="The candidate has not demonstrated the edge case.",
            affected_paths=("peach/example.py",),
        )
        return self._review(binding, verdict="FAIL", findings=(finding,))

    def test_zero_finding_pass_accepts_and_records_all_evidence(self) -> None:
        """A clean exact review plus common gates commits ordinary PASS."""

        review = self._review(self.binding)
        result = self._accept(self.binding, review=review)

        self.assertEqual(result.action, "accept_pass")
        self.assertEqual(result.accepted_steps, ("STEP-1",))
        self.assertEqual(result.event.event_type, "step_accepted_pass")
        self.assertEqual(result.event.stage, "step_accepted")
        self.assertEqual(result.event.evidence[0], result.record_digest)
        self.assertEqual(
            self.state.get_state("run-1").version,
            result.event.version,
        )

    def test_accepted_history_replays_after_run_end(self) -> None:
        """A valid final run-ended event does not hide accepted history."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        self.state.end_run(
            "run-1",
            ended_at=datetime.now(UTC),
            expected_version=accepted.event.version,
            stage="ended",
            command_id="end-accepted-run",
            actor=RUNNER,
        )

        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            self.assertEqual(
                decisions_module._accepted_steps(
                    self.artifacts,
                    self.state.audit_events("run-1"),
                    self.confirmed.artifact_digest,
                    self.confirmed,
                    run_state=self.state.get_state("run-1"),
                ),
                ("STEP-1",),
            )

            ended_state = self.state.get_state("run-1")
            mismatched_state = replace(
                ended_state,
                ended_at=(
                    parse_utc_timestamp(ended_state.ended_at) - timedelta(seconds=1)
                ).isoformat(),
            )
            with self.assertRaisesRegex(
                StaleDecisionError, "differs from authoritative run state"
            ):
                _accepted_steps(
                    self.artifacts,
                    self.state.audit_events("run-1"),
                    self.confirmed.artifact_digest,
                    self.confirmed,
                    run_state=mismatched_state,
                )

    def test_replay_rejects_malformed_or_nonfinal_run_end(self) -> None:
        """Run end must have a terminal stage and be the final audit event."""

        events = self.state.audit_events("run-1")
        ended = self.state.end_run(
            "run-1",
            ended_at=datetime.now(UTC),
            expected_version=events[-1].version,
            stage="ended",
            command_id="end-unaccepted-run",
            actor=RUNNER,
        )
        valid_events = self.state.audit_events("run-1")
        malformed_end = replace(ended, stage="evaluating")
        event_after_end = replace(
            ended,
            version=ended.version + 1,
            stage="evaluating",
            event_type="evaluation_started",
            command_id="evaluation-after-run-end",
        )

        with self.assertRaisesRegex(StaleDecisionError, "canonical terminal stage"):
            decisions_module._validate_decision_lifecycle(
                (*valid_events[:-1], malformed_end), "run-1", RUNNER
            )
        with self.assertRaisesRegex(StaleDecisionError, "final event"):
            decisions_module._validate_decision_lifecycle(
                (*valid_events, event_after_end), "run-1", RUNNER
            )
        for timestamp in (
            "not-a-time",
            (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            ended.timestamp.replace("+00:00", "Z"),
        ):
            with self.subTest(timestamp=timestamp):
                malformed_time = replace(ended, timestamp=timestamp)
                with self.assertRaisesRegex(StaleDecisionError, "timestamp"):
                    decisions_module._validate_decision_lifecycle(
                        (*valid_events[:-1], malformed_time), "run-1", RUNNER
                    )
                with self.assertRaisesRegex(StaleDecisionError, "timestamp"):
                    _accepted_steps(
                        self.artifacts,
                        (*valid_events[:-1], malformed_time),
                        self.confirmed.artifact_digest,
                        self.confirmed,
                    )
        forged_actor_end = replace(ended, actor="runner:attacker")
        with self.assertRaisesRegex(UnauthorizedDecisionError, "configured runner"):
            decisions_module._validate_decision_lifecycle(
                (*valid_events[:-1], forged_actor_end), "run-1", RUNNER
            )

    def test_replay_rejects_malformed_or_future_timestamps_on_every_event(self) -> None:
        """Every persisted lifecycle event must carry a canonical past UTC time."""

        review = self._review(self.binding, attempt="timestamp-replay-review")
        self._accept(self.binding, review=review)
        accepted_state = self.state.get_state("run-1")
        self.state.mark_run_resumable(
            "run-1",
            expected_version=accepted_state.version,
            stage="paused",
            command_id="pause-for-timestamp-replay",
            actor=RUNNER,
        )
        held_state = self.state.get_state("run-1")
        self.state.resume_run(
            "run-1",
            expected_version=held_state.version,
            stage="step_accepted",
            command_id="resume-for-timestamp-replay",
            actor=RUNNER,
        )
        events = self.state.audit_events("run-1")
        future = (datetime.now(UTC) + timedelta(days=1)).isoformat()

        for index, event in enumerate(events):
            for timestamp in ("not-a-time", future):
                with self.subTest(event_type=event.event_type, timestamp=timestamp):
                    forged = list(events)
                    forged[index] = replace(event, timestamp=timestamp)
                    with self.assertRaisesRegex(StaleDecisionError, "timestamp"):
                        _accepted_steps(
                            self.artifacts,
                            tuple(forged),
                            self.confirmed.artifact_digest,
                            self.confirmed,
                            run_state=self.state.get_state("run-1"),
                        )

        noncanonical = list(events)
        noncanonical[1] = replace(
            noncanonical[1], timestamp=noncanonical[1].timestamp.replace("+00:00", "Z")
        )
        with self.assertRaisesRegex(StaleDecisionError, "timestamp"):
            decisions_module._validate_decision_lifecycle(
                tuple(noncanonical), "run-1", RUNNER
            )

    def test_replay_rejects_a_malformed_rejection_timestamp(self) -> None:
        """A rejected evaluation cannot retain a malformed lifecycle time."""

        self.state.transition(
            "run-1",
            expected_version=2,
            stage="fix_required",
            command_id="reject-for-timestamp-replay",
            actor=OWNER,
            event_type="step_rejected",
        )
        events = list(self.state.audit_events("run-1"))
        rejected = events[-1]
        self.assertEqual(rejected.event_type, "step_rejected")
        for timestamp in (
            "not-a-time",
            (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        ):
            with self.subTest(timestamp=timestamp):
                events[-1] = replace(rejected, timestamp=timestamp)
                with self.assertRaisesRegex(StaleDecisionError, "timestamp"):
                    _accepted_steps(
                        self.artifacts,
                        tuple(events),
                        self.confirmed.artifact_digest,
                        self.confirmed,
                        run_state=self.state.get_state("run-1"),
                    )

    def test_replay_rejects_noncanonical_lifecycle_stages(self) -> None:
        """Replay rejects upper-case event stages instead of normalizing them."""

        events = self.state.audit_events("run-1")
        for index, stage in ((0, "READY"), (1, "PAUSED")):
            with self.subTest(stage=stage):
                forged = list(events)
                forged[index] = replace(forged[index], stage=stage)
                with self.assertRaisesRegex(StaleDecisionError, "canonical lowercase"):
                    decisions_module._validate_decision_lifecycle(
                        tuple(forged), "run-1", RUNNER
                    )

    def test_dismissed_finding_requires_a_fresh_clean_review(self) -> None:
        """A separate dispute reviewer and a later clean review permit PASS."""

        origin = self._fail_review(self.binding)
        self._record_review(self.binding, origin, command_id="record-finding-origin")
        finding_id = origin.envelope.findings[0].finding_id
        support = self.artifacts.publish(b"independent dismissal support")
        dispute_binding = replace(
            origin.envelope.binding,
            attempt_id="dispute-attempt-1",
            reviewer_session_id="dispute-reviewer-session",
        )
        disposition_evidence = FindingDispositionEvidence(
            finding_id=finding_id,
            status="dismissed",
            origin_review_digest=origin.digest,
            binding=dispute_binding,
            rationale="Independent review confirms the finding is not applicable.",
            supporting_evidence_reference=support,
            received_at=_timestamp(),
        )
        disposition_digest = publish_finding_disposition_evidence(
            self.artifacts, disposition_evidence
        )
        disposition = FindingDisposition(
            finding_id=finding_id,
            status="dismissed",
            evidence_reference=disposition_digest,
            rationale=disposition_evidence.rationale,
            reviewer_session_id=dispute_binding.reviewer_session_id,
        )
        clean = self._review(
            self.binding,
            prior_review_digests=(origin.digest,),
            prior_finding_ids=(finding_id,),
            prior_dispositions=(disposition,),
            attempt="review-2",
            reviewer_session="reviewer-session-2",
        )

        result = self._accept(self.binding, review=clean)

        self.assertEqual(result.event.event_type, "step_accepted_pass")
        self.assertEqual(clean.envelope.findings, ())
        self.assertEqual(clean.envelope.prior_dispositions[0].status, "dismissed")

    def test_owner_acceptance_is_non_pass_and_owner_only(self) -> None:
        """Only the configured Owner may waive a finding, with a distinct result."""

        review = self._fail_review(self.binding)
        evidence = self.artifacts.publish(b"owner reviewed the complete candidate")
        override = OwnerOverride(
            actor=OWNER,
            original_judgment="FAIL",
            covered_finding_ids=("finding-1",),
            rationale="The Owner accepts this bounded exception.",
            evidence_references=(evidence,),
        )
        with self.assertRaises(UnauthorizedDecisionError):
            self._accept(
                self.binding,
                action="accept_by_owner",
                review=review,
                override=override,
                actor=RUNNER,
            )

        result = self._accept(
            self.binding,
            action="accept_by_owner",
            review=review,
            override=override,
        )

        self.assertEqual(result.action, "accept_by_owner")
        self.assertEqual(result.event.event_type, "step_accepted_by_owner")
        self.assertNotEqual(result.event.event_type, "step_accepted_pass")
        self.assertIn(result.record_digest, result.event.evidence)

    def test_human_response_fails_closed_without_registered_authority(self) -> None:
        """Actor strings and existing digests cannot replace a registered authority."""

        review = self._review(self.binding)
        with patch.object(
            decisions_module, "_REGISTERED_HUMAN_RESPONSE_AUTHORITIES", {}
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError, "No registered human-response authority"
            ):
                self._accept(self.binding, review=review)

    def test_human_response_authority_is_rechecked_before_commit(self) -> None:
        """Revoking a response authority before commit prevents the decision."""

        review = self._review(self.binding)
        self._test_human_authority.reject_persisted = True
        try:
            with self.assertRaisesRegex(
                AcceptanceBlockedError, "authority rejected the retained response"
            ):
                self._accept(self.binding, review=review)
        finally:
            self._test_human_authority.reject_persisted = False
        self.assertEqual(self.state.get_state("run-1").stage, "reviewed")

    def test_replay_rejects_a_forged_human_response_attestation(self) -> None:
        """Replay revalidates the authority receipt instead of trusting its digest."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        document = json.loads(self.artifacts.read(accepted.record_digest))
        original_reference = document["human_response_attestation_reference"]
        forged_reference = self.artifacts.publish(b"not a human-response attestation")
        document["human_response_attestation_reference"] = forged_reference
        document["evidence_references"] = [
            forged_reference if reference == original_reference else reference
            for reference in document["evidence_references"]
        ]
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )

        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError, "Authority attestation envelope is invalid"
            ):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_owner_override_finding_order_is_stable_through_replay(self) -> None:
        """Live acceptance and history replay require review finding order."""

        findings = (
            ReviewFinding(
                finding_id="finding-b",
                severity="minor",
                summary="Second finding",
                details="The second review finding.",
                affected_paths=("peach/b.py",),
            ),
            ReviewFinding(
                finding_id="finding-a",
                severity="major",
                summary="First finding",
                details="The first review finding.",
                affected_paths=("peach/a.py",),
            ),
        )
        review = self._review(self.binding, verdict="FAIL", findings=findings)
        evidence = self.artifacts.publish(b"owner override review-order evidence")
        override = OwnerOverride(
            actor=OWNER,
            original_judgment="FAIL",
            covered_finding_ids=("finding-a", "finding-b"),
            rationale="The set is complete but its order differs from the review.",
            evidence_references=(evidence,),
        )

        with self.assertRaisesRegex(AcceptanceBlockedError, "review order"):
            self._accept(
                self.binding,
                action="accept_by_owner",
                review=review,
                override=override,
            )
        self.assertEqual(self.state.get_state("run-1").stage, "reviewed")

        ordered_override = replace(
            override,
            covered_finding_ids=("finding-b", "finding-a"),
        )
        result = self._accept(
            self.binding,
            action="accept_by_owner",
            review=review,
            override=ordered_override,
        )
        self.assertEqual(result.event.event_type, "step_accepted_by_owner")
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            self.assertEqual(
                _accepted_steps(
                    self.artifacts,
                    self.state.audit_events("run-1"),
                    self.confirmed.artifact_digest,
                    self.confirmed,
                ),
                ("STEP-1",),
            )

    def test_both_acceptance_paths_require_current_receipts_and_criteria(self) -> None:
        """PASS and Owner paths share the cumulative and criterion gates."""

        for index, (action, owner_override) in enumerate(
            (
                ("accept_pass", None),
                ("accept_by_owner", "owner"),
            ),
            start=1,
        ):
            if index > 1:
                self.setUp()
            if action == "accept_by_owner":
                fail_review = self._fail_review(self.binding)
                override_ref = self.artifacts.publish(b"owner override evidence")
                owner_override = OwnerOverride(
                    actor=OWNER,
                    original_judgment="FAIL",
                    covered_finding_ids=("finding-1",),
                    rationale="Owner accepts the documented exception.",
                    evidence_references=(override_ref,),
                )
                review = fail_review
            else:
                review = self._review(
                    self.binding,
                    attempt=f"pass-review-{index}",
                    reviewer_session=f"pass-reviewer-{index}",
                )
            with self.subTest(action=action, gate="stale cumulative receipt"):
                with self.assertRaises(AcceptanceBlockedError):
                    self._accept(
                        self.binding,
                        action=action,
                        review=review,
                        authority=_FixtureCumulativeAuthority(
                            self.artifacts, mutation="stale_candidate"
                        ),
                        override=owner_override,
                    )
            with self.subTest(action=action, gate="missing criterion"):
                with self.assertRaises(AcceptanceBlockedError):
                    self._accept(
                        self.binding,
                        action=action,
                        review=review,
                        criteria=(),
                        override=owner_override,
                    )
            with self.subTest(action=action, gate="missing human approval"):
                with self.assertRaises(AcceptanceBlockedError):
                    self._accept(
                        self.binding,
                        action=action,
                        review=review,
                        approvals=(),
                        override=owner_override,
                    )
            with self.subTest(action=action, gate="failed required receipt"):
                with self.assertRaises(AcceptanceBlockedError):
                    self._accept(
                        self.binding,
                        action=action,
                        review=review,
                        authority=_FixtureCumulativeAuthority(
                            self.artifacts, mutation="failed_receipt"
                        ),
                        override=owner_override,
                    )
            with self.subTest(action=action, gate="unbound attestation"):
                with self.assertRaises(AcceptanceBlockedError):
                    self._accept(
                        self.binding,
                        action=action,
                        review=review,
                        authority=_FixtureCumulativeAuthority(
                            self.artifacts, mutation="attestation_mismatch"
                        ),
                        override=owner_override,
                    )

    def test_cumulative_set_includes_previously_accepted_steps(self) -> None:
        """Step two cannot accept if its current evidence omits step one's check."""

        first_review = self._review(self.binding)
        first_result = self._accept(self.binding, review=first_review)
        self.assertEqual(first_result.accepted_steps, ("STEP-1",))
        second = self._record_evaluation(
            self.items[1], "evaluation-2", expected_version=first_result.event.version
        )
        review = self._review(
            second,
            attempt="review-step-2",
            reviewer_session="reviewer-step-2",
        )
        authority = _FixtureCumulativeAuthority(self.artifacts, mutation="omit_first")

        with self.assertRaises(AcceptanceBlockedError):
            self._accept(second, review=review, authority=authority)

        self.assertEqual(authority.accepted_steps, ("STEP-1",))
        self.assertEqual(len(authority.required_identities), 2)
        complete = _FixtureCumulativeAuthority(self.artifacts)
        accepted = self._accept(second, review=review, authority=complete)
        self.assertEqual(accepted.accepted_steps, ("STEP-1", "STEP-2"))
        self.assertEqual(complete.accepted_steps, ("STEP-1",))
        self.assertEqual(len(complete.required_identities), 2)

    def test_rejection_is_durable_and_stales_the_prior_approval(self) -> None:
        """Rejection feedback requires a fresh evaluation and approval response."""

        authority_ref = self.artifacts.publish(b"authorized owner response")
        feedback = RejectionFeedback(
            actor=OWNER,
            rationale="The acceptance evidence does not cover the edge case.",
            feedback="Add an explicit empty-input test, then request a fresh review.",
            authority_reference=authority_ref,
        )
        rejected = decide_step(
            self.artifacts,
            self.state,
            self.workspace,
            self.binding,
            self._policy(self.items[0]),
            expected_version=2,
            command_id="owner-reject-1",
            action="reject",
            actor=OWNER,
            rejection=feedback,
        )
        self.assertEqual(rejected.event.event_type, "step_rejected")
        self.assertEqual(rejected.event.stage, "fix_required")

        with self.assertRaises(StaleDecisionError):
            decide_step(
                self.artifacts,
                self.state,
                self.workspace,
                self.binding,
                self._policy(self.items[0]),
                expected_version=rejected.event.version,
                command_id="owner-repeat-1",
                action="accept_pass",
                actor=OWNER,
                cumulative_authority=_FixtureCumulativeAuthority(self.artifacts),
                review=self._review(self.binding, attempt="late-review"),
                criterion_decisions=self._criteria(self.binding, self.items[0]),
                approvals=self._approvals(self.binding, self.items[0]),
            )

        fresh = self._record_evaluation(
            self.items[0], "evaluation-2", expected_version=rejected.event.version
        )
        fresh_review = self._review(
            fresh,
            attempt="review-fresh-evaluation",
            reviewer_session="reviewer-fresh-evaluation",
        )
        with self.assertRaises(AcceptanceBlockedError):
            self._accept(
                fresh,
                review=fresh_review,
                approvals=self._approvals(self.binding, self.items[0], stale=True),
            )

    def test_rejection_rechecks_candidate_before_commit(self) -> None:
        """Candidate drift at the rejection commit boundary rolls back state."""

        authority_ref = self.artifacts.publish(b"authorized owner response")
        feedback = RejectionFeedback(
            actor=OWNER,
            rationale="The decision needs another candidate revision.",
            feedback="Preserve the current candidate binding.",
            authority_reference=authority_ref,
        )
        source = self.workspace.identity.root.path / "candidate.py"
        transition_impl = self.state._transition_impl
        version_before = self.state.get_state("run-1").version

        def mutate_then_commit(*args, **kwargs):
            source.write_text("VALUE = 2\n", encoding="utf-8")
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError,
                "Candidate changed before the decision committed",
            ):
                decide_step(
                    self.artifacts,
                    self.state,
                    self.workspace,
                    self.binding,
                    self._policy(self.items[0]),
                    expected_version=version_before,
                    command_id="reject-candidate-commit-race",
                    action="reject",
                    actor=OWNER,
                    rejection=feedback,
                )
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_rejection_rechecks_plan_before_commit(self) -> None:
        """Plan drift at the rejection commit boundary rolls back state."""

        authority_ref = self.artifacts.publish(b"authorized owner response")
        feedback = RejectionFeedback(
            actor=OWNER,
            rationale="The decision needs another plan revision.",
            feedback="Keep the decision bound to the confirmed plan.",
            authority_reference=authority_ref,
        )
        transition_impl = self.state._transition_impl
        version_before = self.state.get_state("run-1").version

        def mutate_then_commit(*args, **kwargs):
            self.plan_path.write_text(
                _PLAN + "\n<!-- changed during commit -->\n", encoding="utf-8"
            )
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                StaleDecisionError,
                "Plan source changed before the decision committed",
            ):
                decide_step(
                    self.artifacts,
                    self.state,
                    self.workspace,
                    self.binding,
                    self._policy(self.items[0]),
                    expected_version=version_before,
                    command_id="reject-plan-commit-race",
                    action="reject",
                    actor=OWNER,
                    rejection=feedback,
                )
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_evaluation_rechecks_candidate_before_commit(self) -> None:
        """Candidate drift at evaluation commit prevents the audit transition."""

        binding, policy = self._start_evaluation_run(
            "evaluation-candidate-race", "evaluation-candidate-race"
        )
        source = self.workspace.identity.root.path / "candidate.py"
        transition_impl = self.state._transition_impl

        def mutate_then_commit(*args, **kwargs):
            source.write_text("VALUE = 2\n", encoding="utf-8")
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError,
                "Candidate changed before the evaluation committed",
            ):
                record_evaluation(
                    self.artifacts,
                    self.state,
                    self.workspace,
                    binding,
                    policy,
                    expected_version=1,
                    command_id="evaluation-candidate-commit-race",
                    actor=RUNNER,
                )
        self.assertEqual(self.state.get_state(binding.run_id).version, 1)

    def test_evaluation_rechecks_plan_before_commit(self) -> None:
        """Plan drift at evaluation commit prevents the audit transition."""

        binding, policy = self._start_evaluation_run(
            "evaluation-plan-race", "evaluation-plan-race"
        )
        transition_impl = self.state._transition_impl

        def mutate_then_commit(*args, **kwargs):
            self.plan_path.write_text(
                _PLAN + "\n<!-- changed during evaluation commit -->\n",
                encoding="utf-8",
            )
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                StaleDecisionError,
                "Plan source changed before the evaluation committed",
            ):
                record_evaluation(
                    self.artifacts,
                    self.state,
                    self.workspace,
                    binding,
                    policy,
                    expected_version=1,
                    command_id="evaluation-plan-commit-race",
                    actor=RUNNER,
                )
        self.assertEqual(self.state.get_state(binding.run_id).version, 1)

    def test_current_candidate_and_review_binding_are_mandatory(self) -> None:
        """A valid review from another evaluation cannot advance the step."""

        other = replace(self.binding, evaluation_id="not-current")
        review = self._review(other, attempt="review-other-evaluation")
        with self.assertRaises(StaleDecisionError):
            self._accept(self.binding, review=review)

    def test_fixture_review_cannot_authorize_acceptance(self) -> None:
        """A structurally valid fixture review stays outside the product path."""

        review = self._review(self.binding, source="fixture")
        with self.assertRaises(AcceptanceBlockedError):
            self._accept(self.binding, review=review)

    def test_unapproved_reviewer_profile_cannot_authorize_acceptance(self) -> None:
        """Review identity must match the profile bound by current policy."""

        review = self._review(
            self.binding,
            profile_id="reviewer:unapproved",
        )
        with self.assertRaises(AcceptanceBlockedError):
            self._accept(self.binding, review=review)

    def test_unregistered_review_and_test_double_authorities_fail_closed(self) -> None:
        """Synthetic authorities cannot enter production acceptance by identity."""

        self.assertNotIn(
            "test-double; not a product verifier",
            decisions_module._REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES,
        )
        self.assertNotIn(
            _FixtureRuntimeReviewAuthority.identity,
            decisions_module._REGISTERED_RUNTIME_REVIEW_AUTHORITIES,
        )
        with self.assertRaises(TypeError):
            decisions_module._REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES[
                "test-double; not a product verifier"
            ] = _FixtureCumulativeAuthority(self.artifacts)
        with self.assertRaises(TypeError):
            VerifiedCumulativeChecks(
                self.binding,
                (),
                (),
                (),
                "0" * 64,
                "0" * 64,
                "0" * 64,
                "test-double; not a product verifier",
            )
        review = self._review(self.binding)
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "No runtime review provenance authority"
        ):
            record_review(
                self.artifacts,
                self.state,
                self.workspace,
                self.binding,
                self._policy(self.items[0]),
                review,
                expected_version=2,
                command_id="unregistered-review-authority",
            )

        self._record_review(
            self.binding,
            review,
            command_id="test-only-review-authority",
        )
        authority = _FixtureCumulativeAuthority(self.artifacts)
        runtime_authority = _FixtureRuntimeReviewAuthority()
        with patch.object(
            decisions_module,
            "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
            {runtime_authority.identity: runtime_authority},
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError, "No product-qualified cumulative-check"
            ):
                decide_step(
                    self.artifacts,
                    self.state,
                    self.workspace,
                    self.binding,
                    self._policy(self.items[0]),
                    expected_version=self.state.get_state("run-1").version,
                    command_id="unregistered-cumulative-authority",
                    action="accept_pass",
                    actor=RUNNER,
                    cumulative_authority=authority,
                    runtime_authority=runtime_authority,
                    review=review,
                    criterion_decisions=self._criteria(self.binding, self.items[0]),
                    approvals=self._approvals(self.binding, self.items[0]),
                )

    def test_evaluation_requires_a_real_candidate_seal(self) -> None:
        """A digest-shaped placeholder cannot start a candidate evaluation."""

        alternate = replace(
            self.binding,
            candidate_digest="b" * 64,
            evaluation_id="evaluation-no-seal",
        )
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "candidate seal or current workspace"
        ):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                alternate,
                self._policy(self.items[0]),
                expected_version=2,
                command_id="evaluation-no-seal",
                actor=RUNNER,
            )

    def test_candidate_drift_blocks_acceptance(self) -> None:
        """The candidate source is rechecked immediately before a decision."""

        review = self._review(self.binding)
        self._record_review(
            self.binding, review, command_id="record-before-candidate-drift"
        )
        source = self.workspace.identity.root.path / "candidate.py"
        source.write_text("VALUE = 2\n", encoding="utf-8")
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "candidate seal or current workspace"
        ):
            self._accept(self.binding, review=review)

    def test_candidate_drift_at_commit_boundary_blocks_acceptance(self) -> None:
        """A source mutation after publication fails before state commit."""

        review = self._review(self.binding)
        self._record_review(
            self.binding, review, command_id="record-before-commit-race"
        )
        source = self.workspace.identity.root.path / "candidate.py"
        transition_impl = self.state._transition_impl
        version_before = self.state.get_state("run-1").version

        def mutate_then_commit(*args, **kwargs):
            source.write_text("VALUE = 2\n", encoding="utf-8")
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError,
                "Candidate changed before the decision committed",
            ):
                self._accept(self.binding, review=review)
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_candidate_drift_at_review_commit_boundary_blocks_recording(self) -> None:
        """A review cannot commit after its sealed candidate changes."""

        review = self._review(self.binding)
        source = self.workspace.identity.root.path / "candidate.py"
        transition_impl = self.state._transition_impl
        version_before = self.state.audit_events("run-1")[-1].version

        def mutate_then_commit(*args, **kwargs):
            source.write_text("VALUE = 2\n", encoding="utf-8")
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                AcceptanceBlockedError,
                "Candidate changed before the review committed",
            ):
                self._record_review(
                    self.binding,
                    review,
                    command_id="record-review-after-candidate-race",
                )
        self.assertEqual(self.state.audit_events("run-1")[-1].version, version_before)

    def test_plan_drift_at_review_commit_boundary_blocks_recording(self) -> None:
        """A review cannot commit after its confirmed plan source changes."""

        review = self._review(self.binding)
        transition_impl = self.state._transition_impl
        version_before = self.state.audit_events("run-1")[-1].version

        def mutate_then_commit(*args, **kwargs):
            self.plan_path.write_text(
                _PLAN + "\n<!-- changed during review commit -->\n",
                encoding="utf-8",
            )
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                StaleDecisionError,
                "Plan source changed before the review committed",
            ):
                self._record_review(
                    self.binding,
                    review,
                    command_id="record-review-after-plan-race",
                )
        self.assertEqual(self.state.audit_events("run-1")[-1].version, version_before)

    def test_review_runtime_authority_is_rechecked_before_commit(self) -> None:
        """A revoked reviewer provenance authority blocks review recording."""

        authority = _FixtureRuntimeReviewAuthority()
        authority.verify_persisted_review = lambda *args: False
        self._test_runtime_authorities[authority.identity] = authority
        review = self._review(self.binding)
        version_before = self.state.audit_events("run-1")[-1].version

        with self.assertRaisesRegex(
            AcceptanceBlockedError, "Persisted runtime review provenance"
        ):
            self._record_review(
                self.binding,
                review,
                command_id="record-review-after-authority-revocation",
            )
        self.assertEqual(self.state.audit_events("run-1")[-1].version, version_before)

    def test_noncanonical_current_state_stage_blocks_live_review(self) -> None:
        """A malformed SQLite state mirror cannot pass the live decision gate."""

        review = self._review(self.binding)
        version_before = self.state.audit_events("run-1")[-1].version
        database_path = self.root / "control" / "state.sqlite3"
        with closing(sqlite3.connect(database_path)) as database, database:
            database.execute(
                "UPDATE run_state SET stage = ' REVIEWED ' WHERE run_id = 'run-1'"
            )

        with self.assertRaisesRegex(StaleDecisionError, "noncanonical current stage"):
            record_review(
                self.artifacts,
                self.state,
                self.workspace,
                self.binding,
                self._policy(self.items[0]),
                review,
                expected_version=version_before,
                command_id="record-review-after-malformed-stage",
            )

    def test_plan_drift_at_commit_boundary_blocks_acceptance(self) -> None:
        """A plan mutation after publication fails before state commit."""

        review = self._review(self.binding)
        self._record_review(self.binding, review, command_id="record-before-plan-race")
        transition_impl = self.state._transition_impl
        version_before = self.state.get_state("run-1").version

        def mutate_then_commit(*args, **kwargs):
            self.plan_path.write_text(
                _PLAN + "\n<!-- changed during commit -->\n", encoding="utf-8"
            )
            return transition_impl(*args, **kwargs)

        with patch.object(
            self.state, "_transition_impl", side_effect=mutate_then_commit
        ):
            with self.assertRaisesRegex(
                StaleDecisionError, "Plan source changed before the decision committed"
            ):
                self._accept(self.binding, review=review)
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_cumulative_authority_is_rechecked_before_commit(self) -> None:
        """A revoked cumulative proof cannot commit after its live check."""

        authority = _FixtureCumulativeAuthority(self.artifacts)
        authority.verify_persisted = lambda *args: False
        review = self._review(self.binding)
        self._record_review(
            self.binding, review, command_id="record-before-cumulative-revocation"
        )
        version_before = self.state.get_state("run-1").version
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "Cumulative evidence changed before"
        ):
            self._accept(
                self.binding,
                review=review,
                authority=authority,
            )
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_runtime_authority_is_rechecked_before_commit(self) -> None:
        """A revoked runtime review proof rolls back the acceptance transition."""

        authority = _FixtureRuntimeReviewAuthority()
        calls = 0
        verify_persisted = authority.verify_persisted_review

        def revoke_after_live_check(*args):
            nonlocal calls
            calls += 1
            return verify_persisted(*args) if calls == 1 else False

        authority.verify_persisted_review = revoke_after_live_check
        self._test_runtime_authorities[authority.identity] = authority
        review = self._review(self.binding)
        self._record_review(
            self.binding, review, command_id="record-before-runtime-revocation"
        )
        version_before = self.state.get_state("run-1").version
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "review provenance did not match"
        ):
            self._accept(self.binding, review=review)
        self.assertEqual(calls, 2)
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_evaluation_rejects_a_run_without_run_started(self) -> None:
        """A version-zero state cannot be created by evaluation recording."""

        unknown = replace(
            self.binding,
            run_id="run-never-started",
            evaluation_id="evaluation-unknown-run",
        )
        with self.assertRaisesRegex(StaleDecisionError, "existing run"):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                unknown,
                self._policy(self.items[0]),
                expected_version=0,
                command_id="evaluation-unknown-run",
                actor=RUNNER,
            )

    def test_evaluation_rejects_a_run_started_by_another_actor(self) -> None:
        """The initial lifecycle event must belong to the configured runner."""

        foreign = replace(
            self.binding,
            run_id="run-started-by-another-actor",
            evaluation_id="evaluation-after-foreign-start",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=0,
            stage="ready",
            command_id="foreign-run-start",
            actor="runner:attacker",
            event_type="run_started",
        )
        with self.assertRaisesRegex(UnauthorizedDecisionError, "run_started event"):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                foreign,
                self._policy(self.items[0]),
                expected_version=1,
                command_id="evaluation-after-foreign-start",
                actor=RUNNER,
            )
        self.assertEqual(self.state.get_state(foreign.run_id).version, 1)

    def test_evaluation_rejects_an_unknown_lifecycle_event(self) -> None:
        """An unrelated event cannot manufacture an eligible lifecycle stage."""

        foreign = replace(
            self.binding,
            run_id="run-with-unknown-event",
            evaluation_id="evaluation-after-unknown-event",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=0,
            stage="ready",
            command_id="known-run-start-before-unknown-event",
            actor=RUNNER,
            event_type="run_started",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=1,
            stage="fix_required",
            command_id="unknown-event-to-fix-required",
            actor=RUNNER,
            event_type="maintenance_marker",
        )
        with self.assertRaisesRegex(StaleDecisionError, "unsupported event"):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                foreign,
                self._policy(self.items[0]),
                expected_version=2,
                command_id="evaluation-after-unknown-event",
                actor=RUNNER,
            )
        self.assertEqual(self.state.get_state(foreign.run_id).version, 2)

    def test_state_store_rejects_review_event_without_an_evaluation(self) -> None:
        """StateStore prevents review from skipping the evaluation stage."""

        foreign = replace(
            self.binding,
            run_id="run-reviewed-without-evaluation",
            evaluation_id="evaluation-after-invalid-review-transition",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=0,
            stage="ready",
            command_id="run-start-before-invalid-review-transition",
            actor=RUNNER,
            event_type="run_started",
        )
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "review_recorded.*ready.*reviewed"
        ):
            self.state.transition(
                foreign.run_id,
                expected_version=1,
                stage="reviewed",
                command_id="review-without-evaluation",
                actor="reviewer:fixture-session",
                event_type="review_recorded",
            )
        self.assertEqual(self.state.get_state(foreign.run_id).version, 1)

    def test_evaluation_rejects_fix_required_without_rejection_event(self) -> None:
        """A generic rejection stage requires an actual step rejection."""

        foreign = replace(
            self.binding,
            run_id="run-fix-required-without-rejection",
            evaluation_id="evaluation-after-invalid-rejection-transition",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=0,
            stage="ready",
            command_id="run-start-before-invalid-rejection-transition",
            actor=RUNNER,
            event_type="run_started",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=1,
            stage="fix_required",
            command_id="rejection-stage-without-event",
            actor=RUNNER,
            event_type="maintenance_marker",
        )
        with self.assertRaisesRegex(StaleDecisionError, "unsupported event"):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                foreign,
                self._policy(self.items[0]),
                expected_version=2,
                command_id="evaluation-after-invalid-rejection-transition",
                actor=RUNNER,
            )

    def test_evaluation_rejects_rejection_event_without_prior_evaluation(self) -> None:
        """A step rejection must follow an evaluation or its recorded review."""

        foreign = replace(
            self.binding,
            run_id="run-rejected-without-evaluation",
            evaluation_id="evaluation-after-invalid-rejection-event",
        )
        self.state.transition(
            foreign.run_id,
            expected_version=0,
            stage="ready",
            command_id="run-start-before-invalid-rejection-event",
            actor=RUNNER,
            event_type="run_started",
        )
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "step_rejected.*ready.*fix_required"
        ):
            self.state.transition(
                foreign.run_id,
                expected_version=1,
                stage="fix_required",
                command_id="rejection-event-without-evaluation",
                actor=OWNER,
                event_type="step_rejected",
            )
        self.assertEqual(self.state.get_state(foreign.run_id).version, 1)

    def test_evaluation_rejects_a_repeated_run_started_event(self) -> None:
        """A second run_started event cannot make malformed history usable."""

        self.state.transition(
            "run-1",
            expected_version=2,
            stage="ready",
            command_id="run-start-again",
            actor=RUNNER,
            event_type="run_started",
        )
        with self.assertRaisesRegex(StaleDecisionError, "lifecycle"):
            self._record_evaluation(
                self.items[0],
                "evaluation-after-duplicate-start",
                expected_version=3,
            )

    def test_evaluation_rejects_a_paused_run(self) -> None:
        """A resumable paused run cannot accept a new step decision."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-run",
            actor=RUNNER,
        )
        with self.assertRaisesRegex(StaleDecisionError, "paused or held"):
            self._record_evaluation(
                self.items[0],
                "evaluation-while-paused",
                expected_version=3,
            )

    def test_evaluation_cannot_replace_an_undecided_evaluation(self) -> None:
        """A ready restart cannot overwrite an evaluation without a decision."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-undecided-evaluation-replacement",
            actor=RUNNER,
        )
        self.state.resume_run(
            "run-1",
            expected_version=3,
            stage="evaluating",
            command_id="resume-ready-before-undecided-evaluation-replacement",
            actor=RUNNER,
        )
        with self.assertRaisesRegex(
            StaleDecisionError, "cannot transition via 'evaluation_started'"
        ):
            self._record_evaluation(
                self.items[0],
                "evaluation-replacing-undecided",
                expected_version=4,
            )
        current = self.state.get_state("run-1")
        self.assertEqual((current.version, current.stage), (4, "evaluating"))

    def test_evaluation_cannot_replace_a_reviewed_evaluation(self) -> None:
        """A recorded review does not make its evaluation replaceable."""

        self._record_review(
            self.binding,
            self._review(self.binding),
            command_id="record-before-evaluation-replacement",
        )
        current = self.state.get_state("run-1")
        with self.assertRaisesRegex(
            StaleDecisionError, "cannot transition via 'evaluation_started'"
        ):
            self._record_evaluation(
                self.items[0],
                "evaluation-replacing-reviewed",
                expected_version=current.version,
            )
        self.assertEqual(self.state.get_state("run-1"), current)

    def test_acceptance_requires_a_reviewed_lifecycle_stage(self) -> None:
        """A valid review object cannot bypass the recorded review transition."""

        version_before = self.state.get_state("run-1").version
        with self.assertRaisesRegex(
            StaleDecisionError, "cannot transition via 'step_accepted_pass'"
        ):
            decide_step(
                self.artifacts,
                self.state,
                self.workspace,
                self.binding,
                self._policy(self.items[0]),
                expected_version=version_before,
                command_id="accept-before-review-stage",
                action="accept_pass",
                actor=RUNNER,
                review=self._review(self.binding),
            )
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_state_store_rejects_acceptance_from_the_evaluating_stage(self) -> None:
        """A direct StateStore caller cannot bypass the acceptance source stage."""

        version_before = self.state.get_state("run-1").version
        with self.assertRaisesRegex(
            RunLifecycleConflictError,
            "step_accepted_pass.*evaluating.*step_accepted",
        ):
            self.state.transition(
                "run-1",
                expected_version=version_before,
                stage="step_accepted",
                command_id="direct-acceptance-from-evaluating",
                actor=RUNNER,
                event_type="step_accepted_pass",
            )
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_evaluation_after_pause_resumes_the_exact_evaluation_checkpoint(
        self,
    ) -> None:
        """A held evaluation can resume at its saved stage and continue."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-resume",
            actor=RUNNER,
        )
        resumed = self.state.resume_run(
            "run-1",
            expected_version=3,
            stage="evaluating",
            command_id="resume-after-pause",
            actor=RUNNER,
        )
        self.assertEqual(resumed.event_type, "run_resumed")
        self.assertEqual(resumed.stage, "evaluating")
        review_event = self._record_review(
            self.binding,
            self._review(self.binding, attempt="review-after-exact-resume"),
            command_id="record-review-after-exact-resume",
        )
        self.assertEqual(review_event.event_type, "review_recorded")
        self.assertEqual(
            self.state.audit_events("run-1")[-1].event_type, "review_recorded"
        )

    def test_resume_rejects_a_target_outside_the_held_checkpoint(self) -> None:
        """A held evaluation cannot resume as an invented later decision."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-checkpoint-target-check",
            actor=RUNNER,
        )
        for stage in ("ready", "fix_required", "reviewed", "step_accepted"):
            with self.subTest(stage=stage):
                with self.assertRaisesRegex(
                    RunLifecycleConflictError, "persisted held checkpoint"
                ):
                    self.state.resume_run(
                        "run-1",
                        expected_version=3,
                        stage=stage,
                        command_id=f"resume-to-fabricated-{stage}",
                        actor=RUNNER,
                    )
                self.assertEqual(self.state.get_state("run-1").version, 3)
        resumed = self.state.resume_run(
            "run-1",
            expected_version=3,
            stage="evaluating",
            command_id="resume-to-exact-evaluation-checkpoint",
            actor=RUNNER,
        )
        self.assertEqual((resumed.version, resumed.stage), (4, "evaluating"))

    def test_replay_rejects_resume_outside_the_persisted_checkpoint(self) -> None:
        """History replay rejects a fabricated ready resume from evaluating."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-replay-checkpoint-check",
            actor=RUNNER,
        )
        held = self.state.get_state("run-1")
        self.state._transition_impl(
            "run-1",
            expected_version=held.version,
            stage="ready",
            command_id="fabricated-ready-resume-for-replay",
            actor=RUNNER,
            event_type="run_resumed",
            ended=False,
            resumable=True,
            _active_resume_authorized=True,
        )

        with self.assertRaisesRegex(StaleDecisionError, "held checkpoint"):
            _accepted_steps(
                self.artifacts,
                self.state.audit_events("run-1"),
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_replay_rejects_a_foreign_held_checkpoint_actor(self) -> None:
        """A forged foreign pause marker cannot enter decision history."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-foreign-actor-replay-check",
            actor=RUNNER,
        )
        history = self.state.audit_events("run-1")
        forged_history = (*history[:-1], replace(history[-1], actor="runner:attacker"))

        with self.assertRaisesRegex(UnauthorizedDecisionError, "held checkpoint"):
            _accepted_steps(
                self.artifacts,
                forged_history,
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_pause_marker_cannot_target_an_active_stage(self) -> None:
        """The legacy pause helper cannot manufacture an active resume event."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-rejected-active-mark",
            actor=RUNNER,
        )
        with self.assertRaisesRegex(RunLifecycleConflictError, "held lifecycle"):
            self.state.mark_run_resumable(
                "run-1",
                expected_version=3,
                stage="ready",
                command_id="legacy-active-resume-bypass",
                actor=RUNNER,
            )
        current = self.state.get_state("run-1")
        self.assertEqual((current.version, current.stage), (3, "paused"))

    def test_generic_transition_cannot_create_an_active_resume(self) -> None:
        """Pause and active-resume events use their validated lifecycle APIs."""

        with self.assertRaisesRegex(
            RunLifecycleConflictError, "Use mark_run_resumable"
        ):
            self.state.transition(
                "run-1",
                expected_version=2,
                stage="paused",
                command_id="generic-held-checkpoint-bypass",
                actor=RUNNER,
                event_type="run_resumed",
                ended=False,
                resumable=True,
            )
        with self.assertRaisesRegex(
            RunLifecycleConflictError, "Pause actor must match"
        ):
            self.state._transition_impl(
                "run-1",
                expected_version=2,
                stage="paused",
                command_id="foreign-held-checkpoint-write-bypass",
                actor="runner:attacker",
                event_type="run_resumed",
                ended=False,
                resumable=True,
                _held_pause_authorized=True,
            )

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-generic-resume",
            actor=RUNNER,
        )
        with self.assertRaisesRegex(RunLifecycleConflictError, "Use resume_run"):
            self.state.transition(
                "run-1",
                expected_version=3,
                stage="ready",
                command_id="generic-active-resume-bypass",
                actor=RUNNER,
                event_type="run_resumed",
                ended=False,
                resumable=True,
            )
        current = self.state.get_state("run-1")
        self.assertEqual((current.version, current.stage), (3, "paused"))

    def test_resume_event_must_match_the_configured_runner(self) -> None:
        """A foreign actor cannot commit a run-resume transition."""

        self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="pause-before-unapproved-resume",
            actor=RUNNER,
        )
        with self.assertRaisesRegex(RunLifecycleConflictError, "configured runner"):
            self.state.resume_run(
                "run-1",
                expected_version=3,
                stage="evaluating",
                command_id="unapproved-active-resume",
                actor="runner:attacker",
            )
        self.assertEqual(
            (
                self.state.get_state("run-1").version,
                self.state.get_state("run-1").stage,
            ),
            (3, "paused"),
        )

    def test_public_lifecycle_helpers_reject_noncanonical_stages(self) -> None:
        """Public pause and resume APIs reject normalized stage aliases."""

        with self.assertRaisesRegex(RunLifecycleConflictError, "canonical lowercase"):
            self.state.mark_run_resumable(
                "run-1",
                expected_version=2,
                stage=" PAUSED ",
                command_id="noncanonical-pause-stage",
                actor=RUNNER,
            )
        paused = self.state.mark_run_resumable(
            "run-1",
            expected_version=2,
            stage="paused",
            command_id="canonical-pause-before-invalid-resume",
            actor=RUNNER,
        )
        self.assertEqual(paused.stage, "paused")
        with self.assertRaisesRegex(RunLifecycleConflictError, "canonical lowercase"):
            self.state.resume_run(
                "run-1",
                expected_version=paused.version,
                stage=" EVALUATING ",
                command_id="noncanonical-resume-stage",
                actor=RUNNER,
            )
        with self.assertRaisesRegex(RunLifecycleConflictError, "canonical lowercase"):
            self.state.mark_run_resumable(
                "run-1",
                expected_version=paused.version,
                stage=" PAUSED ",
                command_id="noncanonical-idempotent-pause-stage",
                actor=RUNNER,
            )
        self.assertEqual(
            (
                self.state.get_state("run-1").version,
                self.state.get_state("run-1").stage,
            ),
            (paused.version, "paused"),
        )

    def test_evaluation_rejects_an_unconfigured_recorder(self) -> None:
        """The saved policy binds evaluation history to its runner identity."""

        alternate = replace(self.binding, evaluation_id="evaluation-unapproved-runner")
        with self.assertRaisesRegex(UnauthorizedDecisionError, "configured runner"):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                alternate,
                self._policy(self.items[0]),
                expected_version=2,
                command_id="evaluation-unapproved-runner",
                actor="runner:attacker",
            )

    def test_evaluation_history_rejects_a_forged_runner_actor(self) -> None:
        """Replay compares each evaluation event with its saved runner policy."""

        event = next(
            value
            for value in self.state.audit_events("run-1")
            if value.event_type == "evaluation_started"
        )
        forged = replace(event, actor="runner:attacker")
        with self.assertRaisesRegex(DecisionError, "does not match its binding"):
            decisions_module._evaluation_binding(self.artifacts, forged)

    def test_replay_rejects_a_runner_change_after_run_start(self) -> None:
        """Replay and live APIs bind every evaluation to the run-start runner."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        item = self.items[1]
        policy = AcceptancePolicy(
            owner_id=OWNER,
            runner_id="runner:changed",
            reviewer_profile_id=REVIEWER_PROFILE,
            reviewer_profile_version=1,
            human_authority_id=self._test_human_authority.identity,
            approval_requirements=tuple(
                ApprovalRequirement(gate_id=gate_id, approver_id=OWNER)
                for gate_id in human_gate_ids(item)
            ),
        )
        changed_binding = replace(
            self.binding,
            step_id=item.id,
            evaluation_id="evaluation-after-runner-change",
            policy_digest=policy.digest,
        )

        with self.assertRaisesRegex(UnauthorizedDecisionError, "run_started event"):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                changed_binding,
                policy,
                expected_version=accepted.event.version,
                command_id="live-evaluation-after-runner-change",
                actor=policy.runner_id,
            )

        evaluation_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(changed_binding),
                    "policy": decisions_module._policy_document(policy),
                }
            )
        )
        self.state.transition(
            "run-1",
            expected_version=accepted.event.version,
            stage="evaluating",
            command_id="forged-evaluation-after-runner-change",
            actor=policy.runner_id,
            event_type="evaluation_started",
            evidence=(evaluation_digest,),
        )

        with self.assertRaisesRegex(UnauthorizedDecisionError, "configured runner"):
            _accepted_steps(
                self.artifacts,
                self.state.audit_events("run-1"),
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_ordinary_pass_requires_the_configured_runner(self) -> None:
        """A syntactically valid but unapproved actor cannot record PASS."""

        review = self._review(self.binding)
        with self.assertRaisesRegex(UnauthorizedDecisionError, "configured runner"):
            self._accept(self.binding, review=review, actor="runner:attacker")

    def test_automatic_criterion_requires_the_configured_runner(self) -> None:
        """A caller cannot assign an automatic criterion to another actor."""

        review = self._review(self.binding)
        criteria = list(self._criteria(self.binding, self.items[0], method="automatic"))
        criteria[0] = replace(criteria[0], actor="runner:attacker")
        with self.assertRaisesRegex(UnauthorizedDecisionError, "automatic criterion"):
            self._accept(self.binding, review=review, criteria=tuple(criteria))

    def test_automatic_criterion_fails_closed_without_registered_evidence_authority(
        self,
    ) -> None:
        """Existing artifact references alone cannot satisfy an automatic result."""

        self._test_criterion_authorities.clear()
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "evidence verifier is registered"
        ):
            self._accept(
                self.binding,
                review=self._review(self.binding),
                criteria=self._criteria(
                    self.binding, self.items[0], method="automatic"
                ),
            )

    def test_accepted_history_replays_automatic_criterion_authority(self) -> None:
        """Accepted automatic evidence is rechecked before advancing the plan."""

        result = self._accept(
            self.binding,
            review=self._review(self.binding),
            criteria=self._criteria(self.binding, self.items[0], method="automatic"),
        )
        self.assertEqual(result.accepted_steps, ("STEP-1",))
        self._test_criterion_authority.verify_persisted_criteria = lambda *args: False

        with self.assertRaisesRegex(
            AcceptanceBlockedError, "failed authority revalidation"
        ):
            self._record_evaluation(
                self.items[1],
                "evaluation-after-criterion-authority-revocation",
                expected_version=result.event.version,
            )

    def test_accepted_history_replays_runtime_review_authority(self) -> None:
        """Prior acceptance cannot advance after review authority revocation."""

        review = self._review(self.binding)
        accepted = self._accept(self.binding, review=review)
        runtime_authority = self._test_runtime_authorities[
            _FixtureRuntimeReviewAuthority.identity
        ]
        runtime_authority.verify_persisted_review = lambda *args: False
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "review provenance did not match"
        ):
            self._record_evaluation(
                self.items[1],
                "evaluation-after-review-revocation",
                expected_version=accepted.event.version,
            )

    def test_accepted_history_replays_cumulative_authority(self) -> None:
        """Prior receipt bytes are checked again before advancing the prefix."""

        review = self._review(self.binding)
        accepted = self._accept(self.binding, review=review)
        cumulative_authority = next(iter(self._test_cumulative_authorities.values()))
        cumulative_authority.verify_persisted = lambda *args: False
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "failed authority revalidation"
        ):
            self._record_evaluation(
                self.items[1],
                "evaluation-after-receipt-revocation",
                expected_version=accepted.event.version,
            )

    def test_accepted_history_rejects_a_later_step_rejection(self) -> None:
        """A later rejection cannot contradict an already accepted step."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        policy = self._policy(self.items[0])
        later_binding = replace(
            self.binding, evaluation_id="evaluation-after-accepted-step"
        )
        evaluation_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(later_binding),
                    "policy": decisions_module._policy_document(policy),
                }
            )
        )
        evaluation_event = self.state.transition(
            "run-1",
            expected_version=accepted.event.version,
            stage="evaluating",
            command_id="forged-evaluation-after-accepted-step",
            actor=RUNNER,
            event_type="evaluation_started",
            evidence=(evaluation_digest,),
        )
        authority_reference = self.artifacts.publish(b"rejection-authority")
        feedback_reference = self.artifacts.publish(b"rejection-feedback")
        rejection = RejectionFeedback(
            actor=OWNER,
            rationale="Reopen for a history-integrity test.",
            feedback="This event must not invalidate acceptance.",
            authority_reference=authority_reference,
            evidence_references=(feedback_reference,),
        )
        rejection_references = (authority_reference, feedback_reference)
        rejection_document = decisions_module._decision_document(
            action="reject",
            binding=later_binding,
            actor=OWNER,
            review_digest=None,
            cumulative_attestation_digest=None,
            criterion_decisions=(),
            approvals=(),
            owner_override=None,
            rejection=rejection,
            human_response_attestation_reference=None,
            evidence_references=rejection_references,
        )
        rejection_digest = self.artifacts.publish(_json_bytes(rejection_document))
        self.state.transition(
            "run-1",
            expected_version=evaluation_event.version,
            stage="fix_required",
            command_id="forged-rejection-after-accepted-step",
            actor=OWNER,
            event_type="step_rejected",
            evidence=(rejection_digest, *rejection_references),
        )
        with self.assertRaisesRegex(
            DecisionError, "rejection follows an accepted step"
        ):
            _accepted_steps(
                self.artifacts,
                self.state.audit_events("run-1"),
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_rejected_history_requires_a_valid_candidate_seal(self) -> None:
        """A forged rejected evaluation cannot be hidden by a fresh evaluation."""

        run_id = "run-rejected-with-missing-candidate"
        policy = self._policy(self.items[0])
        forged_binding = replace(
            self.binding,
            run_id=run_id,
            evaluation_id="evaluation-with-missing-candidate",
            candidate_digest="0" * 64,
        )
        self.state.transition(
            run_id,
            expected_version=0,
            stage="ready",
            command_id="start-run-before-missing-candidate",
            actor=RUNNER,
            event_type="run_started",
        )
        evaluation_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(forged_binding),
                    "policy": decisions_module._policy_document(policy),
                }
            )
        )
        evaluation_event = self.state.transition(
            run_id,
            expected_version=1,
            stage="evaluating",
            command_id="evaluation-with-missing-candidate",
            actor=RUNNER,
            event_type="evaluation_started",
            evidence=(evaluation_digest,),
        )
        authority_ref = self.artifacts.publish(b"authorized owner response")
        feedback_ref = self.artifacts.publish(b"rejection feedback")
        feedback = RejectionFeedback(
            actor=OWNER,
            rationale="Forged history must fail replay.",
            feedback="This rejection uses no retained candidate.",
            authority_reference=authority_ref,
            evidence_references=(feedback_ref,),
        )
        references = (authority_ref, feedback_ref)
        rejection_digest = self.artifacts.publish(
            _json_bytes(
                decisions_module._decision_document(
                    action="reject",
                    binding=forged_binding,
                    actor=OWNER,
                    review_digest=None,
                    cumulative_attestation_digest=None,
                    criterion_decisions=(),
                    approvals=(),
                    owner_override=None,
                    rejection=feedback,
                    human_response_attestation_reference=None,
                    evidence_references=references,
                )
            )
        )
        self.state.transition(
            run_id,
            expected_version=evaluation_event.version,
            stage="fix_required",
            command_id="reject-evaluation-with-missing-candidate",
            actor=OWNER,
            event_type="step_rejected",
            evidence=(rejection_digest, *references),
        )
        fresh_binding = replace(
            self.binding,
            run_id=run_id,
            evaluation_id="evaluation-after-forged-rejection",
        )
        with self.assertRaisesRegex(
            DecisionError, "terminal evaluation refers to an unavailable candidate"
        ):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                fresh_binding,
                policy,
                expected_version=3,
                command_id="evaluation-after-forged-rejection",
                actor=RUNNER,
            )

    def test_replay_requires_terminal_decision_before_evaluation_replacement(
        self,
    ) -> None:
        """An undecided or reviewed evaluation cannot be replaced in history."""

        original_events = self.state.audit_events("run-1")
        for reviewed in (False, True):
            with self.subTest(reviewed=reviewed):
                events = original_events
                if reviewed:
                    review = self._review(self.binding)
                    review_event = self._record_review(
                        self.binding,
                        review,
                        command_id="record-before-replay-replacement-check",
                    )
                    events = (*original_events, review_event)
                    original_events = events

                replacement = replace(
                    self.binding,
                    evaluation_id=f"replacement-after-{reviewed}",
                )
                replacement_digest = self.artifacts.publish(
                    _json_bytes(
                        {
                            "format": decisions_module._EVALUATION_FORMAT,
                            "binding": asdict(replacement),
                            "policy": decisions_module._policy_document(
                                self._policy(self.items[0])
                            ),
                        }
                    )
                )
                replacement_event = replace(
                    events[-1],
                    version=events[-1].version + 1,
                    stage="evaluating",
                    command_id=f"forged-replacement-after-{reviewed}",
                    actor=RUNNER,
                    event_type="evaluation_started",
                    evidence=(replacement_digest,),
                )

                with self.assertRaisesRegex(
                    DecisionError, "terminal decision before replacement"
                ):
                    decisions_module._validate_terminal_history(
                        self.artifacts,
                        (*events, replacement_event),
                        self.confirmed.artifact_digest,
                        self.confirmed,
                    )

    def test_replay_rejects_terminal_decision_after_replacement(self) -> None:
        """A late terminal event cannot retroactively authorize replacement."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        original_events = self.state.audit_events("run-1")
        evaluation_event = next(
            event
            for event in original_events
            if event.event_type == "evaluation_started"
        )
        replacement = replace(self.binding, evaluation_id="late-terminal-replacement")
        replacement_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(replacement),
                    "policy": decisions_module._policy_document(
                        self._policy(self.items[0])
                    ),
                }
            )
        )
        replacement_event = replace(
            evaluation_event,
            version=accepted.event.version,
            command_id="evaluation-before-late-terminal",
            evidence=(replacement_digest,),
        )
        late_terminal_event = replace(
            accepted.event, version=accepted.event.version + 1
        )
        reordered = (*original_events[:-1], replacement_event, late_terminal_event)

        with self.assertRaisesRegex(
            DecisionError, "terminal decision before replacement"
        ):
            decisions_module._validate_terminal_history(
                self.artifacts,
                reordered,
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_post_acceptance_review_fails_storage_and_replay_validation(self) -> None:
        """A post-acceptance review is blocked before storage and in replay."""

        review = self._review(self.binding)
        accepted = self._accept(self.binding, review=review)
        prior_review = next(
            event
            for event in self.state.audit_events("run-1")
            if event.event_type == "review_recorded"
        )
        with self.assertRaisesRegex(
            RunLifecycleConflictError,
            "review_recorded.*step_accepted.*reviewed",
        ):
            self.state.transition(
                "run-1",
                expected_version=accepted.event.version,
                stage="reviewed",
                command_id="forged-review-after-acceptance",
                actor=prior_review.actor,
                event_type="review_recorded",
                evidence=prior_review.evidence,
            )
        self.assertEqual(self.state.get_state("run-1").version, accepted.event.version)
        forged_review = replace(
            prior_review,
            version=accepted.event.version + 1,
            command_id="forged-review-after-acceptance",
        )
        forged_events = (*self.state.audit_events("run-1"), forged_review)
        with self.assertRaisesRegex(StaleDecisionError, "invalid after stage"):
            _accepted_steps(
                self.artifacts,
                forged_events,
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_candidate_mismatched_receipt_cannot_commit(self) -> None:
        """A receipt bound to another candidate fails before acceptance."""

        review = self._review(self.binding)
        self._record_review(
            self.binding, review, command_id="record-before-wrong-candidate-receipt"
        )
        version_before = self.state.get_state("run-1").version
        with self.assertRaisesRegex(
            AcceptanceBlockedError, "Cumulative evidence changed before"
        ):
            self._accept(
                self.binding,
                review=review,
                authority=_FixtureCumulativeAuthority(
                    self.artifacts, mutation="receipt_wrong_candidate"
                ),
            )
        self.assertEqual(self.state.get_state("run-1").version, version_before)

    def test_accepted_history_rejects_unapproved_historical_actor(self) -> None:
        """A saved approval actor must match the policy bound at evaluation."""

        review = self._review(self.binding)
        accepted = self._accept(self.binding, review=review)
        document = json.loads(self.artifacts.read(accepted.record_digest))
        document["approvals"][0]["actor"] = "owner:unapproved"
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(
                DecisionError, "approval record is malformed or stale"
            ):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_accepted_history_rejects_an_unapproved_runner(self) -> None:
        """A forged ordinary-PASS actor cannot survive historical replay."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        document = json.loads(self.artifacts.read(accepted.record_digest))
        document["actor"] = "runner:attacker"
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            actor="runner:attacker",
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with self.assertRaisesRegex(DecisionError, "unapproved runner"):
            _accepted_steps(
                self.artifacts,
                events,
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_accepted_history_rejects_a_quarantined_candidate(self) -> None:
        """A previously accepted seal cannot be replayed after quarantine."""

        self._accept(self.binding, review=self._review(self.binding))
        candidate_module._persist_quarantine(self.artifacts, self.candidate.digest)
        with self.assertRaisesRegex(DecisionError, "unavailable candidate seal"):
            _accepted_steps(
                self.artifacts,
                self.state.audit_events("run-1"),
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_accepted_history_rejects_a_wrong_workspace_identity(self) -> None:
        """The evaluation identity must agree with the workspace in its seal."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        events = self.state.audit_events("run-1")
        evaluation_event = next(
            event for event in events if event.event_type == "evaluation_started"
        )
        evaluation_document = json.loads(
            self.artifacts.read(evaluation_event.evidence[0])
        )
        evaluation_document["binding"]["workspace_identity_digest"] = "f" * 64
        forged_evaluation_digest = self.artifacts.publish(
            _json_bytes(evaluation_document)
        )
        forged_evaluation_event = replace(
            evaluation_event, evidence=(forged_evaluation_digest,)
        )
        decision_document = json.loads(self.artifacts.read(accepted.record_digest))
        decision_document["binding"]["workspace_identity_digest"] = "f" * 64
        forged_decision_digest = self.artifacts.publish(_json_bytes(decision_document))
        forged_decision_event = replace(
            accepted.event,
            evidence=(
                forged_decision_digest,
                *decision_document["evidence_references"],
            ),
        )
        forged_events = tuple(
            forged_evaluation_event
            if event == evaluation_event
            else forged_decision_event
            if event == accepted.event
            else event
            for event in events
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(DecisionError, "candidate identity"):
                _accepted_steps(
                    self.artifacts,
                    forged_events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_accepted_history_rejects_an_unused_attempt_id(self) -> None:
        """The saved attempt index must match the registered verifier replay."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        original_decision = json.loads(self.artifacts.read(accepted.record_digest))
        original_attestation = original_decision["cumulative_attestation_digest"]
        document = json.loads(self.artifacts.read(original_attestation))
        document["attempt_ids"].append("attempt:unused")
        document["used_attempt_ids"].append("attempt:unused")
        document["attempt_set_digest"] = hashlib.sha256(
            _json_bytes(document["attempt_ids"])
        ).hexdigest()
        forged_attestation = self.artifacts.publish(_json_bytes(document))
        decision = original_decision
        decision["cumulative_attestation_digest"] = forged_attestation
        decision["evidence_references"] = [
            forged_attestation if reference == original_attestation else reference
            for reference in decision["evidence_references"]
        ]
        forged_decision = self.artifacts.publish(_json_bytes(decision))
        forged_event = replace(
            accepted.event,
            evidence=(forged_decision, *decision["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(DecisionError, "inexact used-attempt set"):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_accepted_history_rejects_rejection_feedback(self) -> None:
        """An accepted record cannot also carry a rejection rationale."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        document = json.loads(self.artifacts.read(accepted.record_digest))
        document["rejection"] = {
            "actor": OWNER,
            "rationale": "contradictory accepted/rejected outcome",
        }
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with self.assertRaisesRegex(DecisionError, "cannot include rejection"):
            _accepted_steps(
                self.artifacts,
                events,
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_accepted_history_rejects_duplicate_criterion_references(self) -> None:
        """Historical criteria retain the live path's unique evidence rule."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        document = json.loads(self.artifacts.read(accepted.record_digest))
        reference = document["criterion_decisions"][0]["evidence_references"][0]
        document["criterion_decisions"][0]["evidence_references"].append(reference)
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(DecisionError, "criterion record is malformed"):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_accepted_history_rejects_duplicate_approval_references(self) -> None:
        """Approval authority and supporting evidence references stay unique."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        document = json.loads(self.artifacts.read(accepted.record_digest))
        approval = document["approvals"][0]
        approval["evidence_references"] = [approval["authority_reference"]]
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(
                DecisionError, "approval record is malformed or stale"
            ):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_owner_history_bounds_override_rationale(self) -> None:
        """Historical Owner rationale keeps the live input size limit."""

        review = self._fail_review(self.binding)
        evidence = self.artifacts.publish(b"override support")
        override = OwnerOverride(
            actor=OWNER,
            original_judgment="FAIL",
            covered_finding_ids=("finding-1",),
            rationale="Owner reviewed the bounded exception.",
            evidence_references=(evidence,),
        )
        accepted = self._accept(
            self.binding,
            action="accept_by_owner",
            review=review,
            override=override,
        )
        document = json.loads(self.artifacts.read(accepted.record_digest))
        document["owner_override"]["rationale"] = "x" * 32_769
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(
                DecisionError, "Owner override record is malformed"
            ):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_owner_history_rejects_duplicate_override_references(self) -> None:
        """Owner evidence references remain unique in historical replay."""

        review = self._fail_review(self.binding)
        evidence = self.artifacts.publish(b"owner waiver support")
        accepted = self._accept(
            self.binding,
            action="accept_by_owner",
            review=review,
            override=OwnerOverride(
                actor=OWNER,
                original_judgment="FAIL",
                covered_finding_ids=("finding-1",),
                rationale="The Owner reviewed this exception.",
                evidence_references=(evidence,),
            ),
        )
        document = json.loads(self.artifacts.read(accepted.record_digest))
        document["owner_override"]["evidence_references"].append(evidence)
        forged_digest = self.artifacts.publish(_json_bytes(document))
        forged_event = replace(
            accepted.event,
            evidence=(forged_digest, *document["evidence_references"]),
        )
        events = tuple(
            forged_event if event == accepted.event else event
            for event in self.state.audit_events("run-1")
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(
                DecisionError, "Owner override record is malformed"
            ):
                _accepted_steps(
                    self.artifacts,
                    events,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_reordered_accepted_history_cannot_advance(self) -> None:
        """A later-step acceptance cannot be replayed before its prefix."""

        first_review = self._review(self.binding)
        first = self._accept(self.binding, review=first_review)
        second = self._record_evaluation(
            self.items[1],
            "evaluation-2-reordered",
            expected_version=first.event.version,
        )
        second_review = self._review(
            second,
            attempt="review-step-2-reordered",
            reviewer_session="reviewer-step-2-reordered",
        )
        self._accept(second, review=second_review)
        events = self.state.audit_events("run-1")
        accepted_events = tuple(
            event
            for event in events
            if event.event_type in {"step_accepted_pass", "step_accepted_by_owner"}
        )
        reordered = tuple(
            event
            for event in events
            if event.event_type not in {"step_accepted_pass", "step_accepted_by_owner"}
        ) + tuple(reversed(accepted_events))
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaises(DecisionError):
                _accepted_steps(
                    self.artifacts,
                    reordered,
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_malformed_accepted_history_cannot_advance_the_prefix(self) -> None:
        """Accepted history must match its full durable evaluation binding."""

        reference = self.artifacts.publish(b"malformed accepted evidence")
        document = {
            "format": "peach-step-decision-3",
            "action": "accept_pass",
            "binding": {
                "run_id": "run-1",
                "step_id": "STEP-1",
                "plan_digest": self.confirmed.artifact_digest,
            },
            "actor": OWNER,
            "review_digest": None,
            "cumulative_attestation_digest": None,
            "criterion_decisions": [],
            "criterion_verifier_id": None,
            "criterion_attestation_reference": None,
            "approvals": [],
            "owner_override": None,
            "rejection": None,
            "human_response_attestation_reference": None,
            "evidence_references": [reference],
        }
        digest = self.artifacts.publish(_json_bytes(document))
        self.state.transition(
            "run-1",
            expected_version=2,
            stage="reviewed",
            command_id="review-before-malformed-accepted-history",
            actor="reviewer:fixture-session",
            event_type="review_recorded",
            evidence=(reference, reference),
        )
        self.state.transition(
            "run-1",
            expected_version=3,
            stage="step_accepted",
            command_id="malformed-accepted-history",
            actor=OWNER,
            event_type="step_accepted_pass",
            evidence=(digest, reference),
        )
        with self.assertRaisesRegex(
            DecisionError, "terminal decision event is malformed"
        ):
            self._record_evaluation(
                self.items[1],
                "evaluation-after-malformed-history",
                expected_version=4,
            )

    def test_legacy_decision_records_remain_readable(self) -> None:
        """The additive criterion authority fields preserve old decision reads."""

        legacy = {key: None for key in decisions_module._LEGACY_DECISION_FIELDS}
        legacy["format"] = "peach-step-decision-2"
        digest = self.artifacts.publish(_json_bytes(legacy))

        decoded = decisions_module._record_document(
            self.artifacts,
            digest,
            expected_format=decisions_module._RECORD_FORMAT,
            expected_fields=decisions_module._DECISION_FIELDS,
        )

        self.assertIsNone(decoded["criterion_verifier_id"])
        self.assertIsNone(decoded["criterion_attestation_reference"])

    def test_policy_owner_must_match_the_confirmed_plan_owner(self) -> None:
        """A caller cannot redefine the plan Owner in its acceptance policy."""

        item = self.items[0]
        policy = AcceptancePolicy(
            owner_id="owner:attacker",
            runner_id=RUNNER,
            reviewer_profile_id=REVIEWER_PROFILE,
            reviewer_profile_version=1,
            human_authority_id=self._test_human_authority.identity,
            approval_requirements=tuple(
                ApprovalRequirement(gate_id=gate_id, approver_id="owner:attacker")
                for gate_id in human_gate_ids(item)
            ),
        )
        alternate = replace(
            self.binding,
            evaluation_id="evaluation-attacker-policy",
            policy_digest=policy.digest,
        )
        with self.assertRaises(UnauthorizedDecisionError):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                alternate,
                policy,
                expected_version=2,
                command_id="evaluation-attacker-policy",
                actor=RUNNER,
            )

    def test_older_pass_cannot_override_a_later_review(self) -> None:
        """Acceptance must use the latest review recorded for the evaluation."""

        earlier_pass = self._review(
            self.binding,
            attempt="earlier-pass",
            reviewer_session="reviewer-earlier-pass",
        )
        self._record_review(
            self.binding, earlier_pass, command_id="record-earlier-pass"
        )
        later_fail = self._review(
            self.binding,
            verdict="FAIL",
            findings=(
                ReviewFinding(
                    finding_id="finding-1",
                    severity="minor",
                    summary="A required acceptance case is missing.",
                    details="The candidate has not demonstrated the edge case.",
                    affected_paths=("peach/example.py",),
                ),
            ),
            prior_review_digests=(earlier_pass.digest,),
            attempt="later-fail",
            reviewer_session="reviewer-later-fail",
        )
        self._record_review(self.binding, later_fail, command_id="record-later-fail")

        with self.assertRaises(StaleDecisionError):
            self._accept(self.binding, review=earlier_pass)

    def test_replay_rejects_an_evaluation_of_an_accepted_step(self) -> None:
        """Replay cannot ignore a later evaluation for an already accepted step."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        repeated = replace(
            self.binding, evaluation_id="evaluation-after-step-1-acceptance"
        )
        evaluation_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(repeated),
                    "policy": decisions_module._policy_document(
                        self._policy(self.items[0])
                    ),
                }
            )
        )
        self.state.transition(
            "run-1",
            expected_version=accepted.event.version,
            stage="evaluating",
            command_id="evaluation-after-step-1-acceptance",
            actor=RUNNER,
            event_type="evaluation_started",
            evidence=(evaluation_digest,),
        )

        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(StaleDecisionError, "next unresolved step"):
                _accepted_steps(
                    self.artifacts,
                    self.state.audit_events("run-1"),
                    self.confirmed.artifact_digest,
                    self.confirmed,
                )

    def test_presentation_update_preserves_accepted_prefix_and_next_evaluation(
        self,
    ) -> None:
        """Formatting carry-forward preserves history and allows the next step."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        self.plan_path.write_text("\n" + _PLAN, encoding="utf-8")
        current = load_confirmed_plan(self.artifacts, self.confirmed.artifact_digest)
        self.assertEqual(current.execution_revision, self.confirmed.execution_revision)
        self.assertNotEqual(current.artifact_digest, self.confirmed.artifact_digest)

        item = current.mapping.dispatchable_items[1]
        policy = self._policy(item)
        binding = replace(
            self.binding,
            step_id=item.id,
            plan_digest=current.artifact_digest,
            execution_revision=current.execution_revision,
            evaluation_id="evaluation-after-presentation-update",
            policy_digest=policy.digest,
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                binding,
                policy,
                expected_version=accepted.event.version,
                command_id="evaluation-after-presentation-update",
                actor=RUNNER,
            )
            self.assertEqual(
                _accepted_steps(
                    self.artifacts,
                    self.state.audit_events("run-1"),
                    current.artifact_digest,
                    current,
                    runner_id=RUNNER,
                ),
                ("STEP-1",),
            )

    def test_review_history_continues_across_presentation_only_plan_update(
        self,
    ) -> None:
        """A formatting carry-forward preserves a rejected review's finding lineage."""

        failed = self._fail_review(self.binding)
        review_event = self._record_review(
            self.binding,
            failed,
            command_id="record-failed-review-before-presentation-update",
        )
        authority_reference = self.artifacts.publish(b"authorized owner response")
        rejection = RejectionFeedback(
            actor=OWNER,
            rationale="The finding requires one more candidate revision.",
            feedback="Address the reported missing edge case.",
            authority_reference=authority_reference,
        )
        with patch.object(
            decisions_module,
            "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
            dict(self._test_runtime_authorities),
        ):
            rejected = decide_step(
                self.artifacts,
                self.state,
                self.workspace,
                self.binding,
                self._policy(self.items[0]),
                expected_version=review_event.version,
                command_id="reject-before-presentation-update",
                action="reject",
                actor=OWNER,
                rejection=rejection,
            )

        self.plan_path.write_text(_PLAN + "\n", encoding="utf-8")
        current = load_confirmed_plan(self.artifacts, self.confirmed.artifact_digest)
        item = current.mapping.dispatchable_items[0]
        policy = self._policy(item)
        binding = replace(
            self.binding,
            plan_digest=current.artifact_digest,
            evaluation_id="evaluation-after-review-presentation-update",
            policy_digest=policy.digest,
        )
        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            record_evaluation(
                self.artifacts,
                self.state,
                self.workspace,
                binding,
                policy,
                expected_version=rejected.event.version,
                command_id="evaluation-after-review-presentation-update",
                actor=RUNNER,
            )

        finding_id = failed.envelope.findings[0].finding_id
        supporting_evidence_reference = self.artifacts.publish(
            b"verified evidence addressing the historical review finding"
        )
        fresh_review_binding = ReviewBinding(
            run_id=binding.run_id,
            step_id=binding.step_id,
            plan_digest=binding.plan_digest,
            candidate_digest=binding.candidate_digest,
            evaluation_id=binding.evaluation_id,
            attempt_id="review-presentation-retry",
            coder_session_id="coder-session-1",
            reviewer_session_id="reviewer-presentation-retry",
        )
        disposition_evidence = FindingDispositionEvidence(
            finding_id=finding_id,
            status="resolved",
            origin_review_digest=failed.digest,
            binding=fresh_review_binding,
            rationale="The candidate now addresses the previously reported case.",
            supporting_evidence_reference=supporting_evidence_reference,
            received_at=_timestamp(),
        )
        disposition_reference = publish_finding_disposition_evidence(
            self.artifacts, disposition_evidence
        )
        disposition = FindingDisposition(
            finding_id=finding_id,
            status="resolved",
            evidence_reference=disposition_reference,
            rationale=disposition_evidence.rationale,
            reviewer_session_id=fresh_review_binding.reviewer_session_id,
        )
        clean = self._review(
            binding,
            prior_review_digests=(failed.digest,),
            prior_finding_ids=(finding_id,),
            prior_dispositions=(disposition,),
            attempt=fresh_review_binding.attempt_id,
            reviewer_session=fresh_review_binding.reviewer_session_id,
            allow_presentation_lineage=True,
        )
        recorded = self._record_review(
            binding,
            clean,
            command_id="record-review-after-presentation-update",
        )
        accepted = self._accept(binding, review=clean)

        self.assertEqual(recorded.event_type, "review_recorded")
        self.assertEqual(accepted.event.event_type, "step_accepted_pass")
        self.assertEqual(clean.envelope.prior_review_digests, (failed.digest,))
        self.assertEqual(
            clean.envelope.prior_dispositions[0].finding_id,
            finding_id,
        )

    def test_record_review_rejects_an_evaluation_for_a_future_step(self) -> None:
        """Live review recording enforces the plan's source-ordered next step."""

        future, _ = self._start_evaluation_run(
            "run-future-review", "evaluation-future-review"
        )
        item = self.items[1]
        policy = self._policy(item)
        future = replace(future, step_id=item.id, policy_digest=policy.digest)
        evaluation_reference = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(future),
                    "policy": decisions_module._policy_document(policy),
                }
            )
        )
        evaluation_event = self.state.transition(
            future.run_id,
            expected_version=1,
            stage="evaluating",
            command_id="direct-future-step-evaluation",
            actor=RUNNER,
            event_type="evaluation_started",
            evidence=(evaluation_reference,),
        )
        review = self._review(future, attempt="review-future-step")
        authority = _FixtureRuntimeReviewAuthority()
        with patch.object(
            decisions_module,
            "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
            {authority.identity: authority},
        ):
            with self.assertRaisesRegex(StaleDecisionError, "next unresolved step"):
                record_review(
                    self.artifacts,
                    self.state,
                    self.workspace,
                    future,
                    policy,
                    review,
                    runtime_authority=authority,
                    expected_version=evaluation_event.version,
                    command_id="record-review-for-future-step",
                )
        self.assertEqual(
            self.state.get_state(future.run_id).version,
            evaluation_event.version,
        )

    def test_replay_rejects_evaluation_of_a_future_step(self) -> None:
        """Replay cannot skip an earlier unresolved plan step."""

        item = self.items[1]
        policy = self._policy(item)
        future = replace(
            self.binding,
            step_id=item.id,
            evaluation_id="evaluation-for-future-step",
            policy_digest=policy.digest,
        )
        evaluation_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(future),
                    "policy": decisions_module._policy_document(policy),
                }
            )
        )
        events = self.state.audit_events("run-1")
        original = next(
            event for event in events if event.event_type == "evaluation_started"
        )
        forged = replace(original, evidence=(evaluation_digest,))
        events = tuple(forged if event == original else event for event in events)

        with self.assertRaisesRegex(StaleDecisionError, "next unresolved step"):
            _accepted_steps(
                self.artifacts,
                events,
                self.confirmed.artifact_digest,
                self.confirmed,
            )

    def test_replay_revalidates_candidate_for_undecided_evaluation(self) -> None:
        """A missing seal on a later undecided evaluation blocks replay."""

        accepted = self._accept(self.binding, review=self._review(self.binding))
        item = self.items[1]
        policy = self._policy(item)
        forged_binding = replace(
            self.binding,
            step_id=item.id,
            evaluation_id="evaluation-with-missing-candidate-seal",
            candidate_digest="b" * 64,
            policy_digest=policy.digest,
        )
        evaluation_digest = self.artifacts.publish(
            _json_bytes(
                {
                    "format": decisions_module._EVALUATION_FORMAT,
                    "binding": asdict(forged_binding),
                    "policy": decisions_module._policy_document(policy),
                }
            )
        )
        self.state.transition(
            "run-1",
            expected_version=accepted.event.version,
            stage="evaluating",
            command_id="evaluation-with-missing-candidate-seal",
            actor=RUNNER,
            event_type="evaluation_started",
            evidence=(evaluation_digest,),
        )

        with (
            patch.object(
                decisions_module,
                "_REGISTERED_PRODUCT_CUMULATIVE_AUTHORITIES",
                dict(self._test_cumulative_authorities),
            ),
            patch.object(
                decisions_module,
                "_REGISTERED_RUNTIME_REVIEW_AUTHORITIES",
                dict(self._test_runtime_authorities),
            ),
        ):
            with self.assertRaisesRegex(DecisionError, "unavailable candidate seal"):
                _accepted_steps(
                    self.artifacts,
                    self.state.audit_events("run-1"),
                    self.confirmed.artifact_digest,
                    self.confirmed,
                    runner_id=RUNNER,
                )


if __name__ == "__main__":
    unittest.main()
