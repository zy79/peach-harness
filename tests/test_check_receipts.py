"""Focused tests for disposable check execution and receipts (IP-03B)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Mapping
from unittest.mock import patch

from peach.artifacts import ArtifactStore
from peach.candidate import CandidateSeal, seal_candidate
from peach.checks import (
    CheckDefinition,
    CheckExecutionError,
    CheckExecutionPolicy,
    CheckExecutionRequest,
    CheckPolicyError,
    CheckReceipt,
    CheckSupervisorQualificationError,
    DuplicateCheckAttemptError,
    ObservedExecution,
    _host_identity,
    _classify,
    _reserve_attempt,
    _validate_persisted_check_receipt,
    _validate_supervisor_observation,
    execute_check,
)
from peach.workspace import WorktreeIdentity, create_worktree


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "candidate_seal_20261205"


def _git(root: Path, *arguments: str) -> bytes:
    """Run isolated Git plumbing in a disposable test repository."""
    result = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "user.name=Check Fixture",
            "-c",
            "user.email=check-fixture@example.invalid",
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


def _timestamp() -> str:
    """Return a current offset-aware timestamp for fixture observations."""
    return datetime.now(UTC).isoformat()


class FixtureSupervisor:
    """Execute only synthetic local fixture commands for these unit tests."""

    identity = "ip03b-disposable-fixture-supervisor"
    qualification_digest = None
    capabilities = frozenset({"fixture_only"})

    def __init__(self) -> None:
        self.requests = []
        self.call_count = 0

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Run the fixture command and capture native process output."""
        self.requests.append(request)
        self.call_count += 1
        started_at = _timestamp()
        try:
            result = subprocess.run(
                request.command,
                cwd=request.working_directory,
                env=dict(request.environment),
                capture_output=True,
                check=False,
                timeout=request.timeout_seconds,
            )
        except subprocess.TimeoutExpired as error:
            return ObservedExecution(
                command=request.command,
                stdout=error.stdout or b"",
                stderr=error.stderr or b"",
                return_code=None,
                started_at=started_at,
                ended_at=_timestamp(),
                timed_out=True,
                process_tree_quiescent=True,
                native_evidence=b"fixture supervisor observed timeout",
            )
        return ObservedExecution(
            command=request.command,
            stdout=result.stdout,
            stderr=result.stderr,
            return_code=result.returncode,
            started_at=started_at,
            ended_at=_timestamp(),
            timed_out=False,
            process_tree_quiescent=True,
            process_id=None,
            native_evidence=(
                f"fixture process return code={result.returncode}\n".encode()
            ),
        )


class NonQuiescentSupervisor(FixtureSupervisor):
    """Report a successful process result without asserting writer quiescence."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Execute the command but conservatively report uncertain ownership."""
        result = super().execute(request)
        return ObservedExecution(
            command=result.command,
            stdout=result.stdout,
            stderr=result.stderr,
            return_code=result.return_code,
            started_at=result.started_at,
            ended_at=result.ended_at,
            timed_out=result.timed_out,
            process_tree_quiescent=False,
            process_id=result.process_id,
            native_evidence=result.native_evidence,
        )


class EmptyEvidenceSupervisor(FixtureSupervisor):
    """Return captured test output without the required native evidence."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Run a fixture command and intentionally omit process evidence."""
        result = super().execute(request)
        return ObservedExecution(
            command=result.command,
            stdout=result.stdout,
            stderr=result.stderr,
            return_code=result.return_code,
            started_at=result.started_at,
            ended_at=result.ended_at,
            process_tree_quiescent=result.process_tree_quiescent,
            native_evidence=b"",
        )


class UnverifiedProductSupervisor(FixtureSupervisor):
    """Claim a qualification digest without a trusted qualification record."""

    qualification_digest = "0" * 64
    capabilities = frozenset(
        {
            "candidate_view_isolation",
            "credential_isolation",
            "network_restriction",
            "process_containment",
            "evidence_store_isolation",
            "effective_policy_verification",
        }
    )


class QualifiedFixtureSupervisor(UnverifiedProductSupervisor):
    """Attach synthetic process identity for a positive-path fixture only."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Run a fixture command and return structurally complete identity."""
        result = super().execute(request)
        return replace(
            result,
            process_id=123,
            process_group_id=123,
            process_start_identity="fixture-start:123",
        )


class MalformedQualifiedFixtureSupervisor(QualifiedFixtureSupervisor):
    """Return invalid product process identity after synthetic execution."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Return malformed group and start fields for receipt rejection."""
        result = super().execute(request)
        return replace(
            result,
            process_group_id=-1,
            process_start_identity="",
        )


class RejectingQualificationVerifier:
    """Record qualification checks and reject the synthetic evidence."""

    identity = "fixture-qualification-verifier"
    fixture_only = True

    def __init__(self) -> None:
        self.call_count = 0

    def verify(
        self,
        store: ArtifactStore,
        digest: str,
        document: Mapping[str, object],
    ) -> bool:
        """Reject test evidence while proving the stored artifact was checked."""
        self.call_count += 1
        return False


class AcceptingFixtureQualificationVerifier:
    """Accept one synthetic record; this is not a production trust root."""

    identity = "fixture-accepting-qualification-verifier"
    fixture_only = True

    def __init__(self, accepted_digest: str) -> None:
        self.accepted_digest = accepted_digest
        self.call_count = 0

    def verify(
        self,
        store: ArtifactStore,
        digest: str,
        document: Mapping[str, object],
    ) -> bool:
        """Accept only the exact fixture artifact selected by this test."""
        self.call_count += 1
        return digest == self.accepted_digest and document.get("qualified") is True


class AcceptingUnregisteredQualificationVerifier(AcceptingFixtureQualificationVerifier):
    """Claim non-fixture status without belonging to a production registry."""

    identity = "unregistered-accepting-verifier"
    fixture_only = False


class BrokenIdentityQualificationVerifier:
    """Expose a broken verifier identity property for error-normalization tests."""

    fixture_only = True

    @property
    def identity(self) -> str:
        """Simulate an unavailable verifier identity."""
        raise RuntimeError("verifier identity unavailable")

    def verify(
        self,
        store: ArtifactStore,
        digest: str,
        document: Mapping[str, object],
    ) -> bool:
        """Never accept evidence when identity discovery itself is broken."""
        return False


class MutatingExecutableSupervisor(FixtureSupervisor):
    """Change the selected executable after dispatch to exercise rechecking."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Run the resolved command, then alter its bytes before returning."""
        result = super().execute(request)
        executable = Path(request.command[0])
        executable.write_bytes(b"#!/bin/sh\nexit 99\n")
        return result


class RemovingOutputSupervisor(FixtureSupervisor):
    """Remove the writable output root before returning observed completion."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Run a check and remove its output root to simulate tampering."""
        result = super().execute(request)
        shutil.rmtree(request.output_directory)
        return result


class CheckReceiptTests(unittest.TestCase):
    """Exercise observed outcomes and exact receipt bindings on sealed bytes."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.primary = self.directory / "primary"
        shutil.copytree(FIXTURE, self.primary)
        _git(self.primary, "init", "-q", "-b", "main")
        _git(self.primary, "add", ".")
        _git(self.primary, "commit", "-qm", "Check fixture base")
        self.base_commit = _git(self.primary, "rev-parse", "HEAD").decode().strip()
        self.workspace = create_worktree(
            WorktreeIdentity.inspect(self.primary),
            self.directory / "managed",
            self.base_commit,
        )
        self.artifacts = ArtifactStore(self.directory / "artifacts")
        self.scratch = self.directory / "scratch"
        self.scratch.mkdir(mode=0o700)
        self.paths = tuple(
            sorted(
                path.relative_to(FIXTURE).as_posix()
                for path in FIXTURE.rglob("*")
                if path.is_file()
            )
        )
        self.seal: CandidateSeal = seal_candidate(
            self.artifacts,
            self.workspace,
            included_paths=self.paths,
            authorized_uses=("test",),
        )
        self.supervisor = FixtureSupervisor()

    def _check(
        self,
        script: str,
        *,
        success_pattern: str = r"TESTS=[1-9][0-9]* passed",
        skipped_pattern: str = r"SKIPPED=[1-9][0-9]*",
        timeout: float = 3.0,
        supervisor: FixtureSupervisor | None = None,
        attempt_id: str = "attempt-1",
        declared_outputs: tuple[str, ...] = (),
        command: tuple[str, ...] | None = None,
        environment: tuple[tuple[str, str], ...] = (),
    ) -> CheckReceipt:
        """Execute a Python fixture script through the explicit supervisor."""
        selected = supervisor or self.supervisor
        policy = CheckExecutionPolicy(
            scratch_root=self.scratch,
            timeout_seconds=timeout,
            allow_unqualified_fixture=True,
        )
        check = CheckDefinition(
            check_id="fixture.check",
            command=command or (sys.executable, "-c", script),
            success_pattern=success_pattern,
            skipped_pattern=skipped_pattern,
            environment=environment,
            declared_outputs=declared_outputs,
        )
        return execute_check(
            self.artifacts,
            self.workspace,
            self.seal.digest,
            "evaluation-1",
            attempt_id,
            check,
            policy,
            selected,
        )

    def test_receipt_binds_exact_candidate_evaluation_check_attempt_and_output(
        self,
    ) -> None:
        """Observed process and runner bytes are separately sealed as evidence."""
        private_environment_value = "persisted-environment-secret-marker"
        script = (
            "from pathlib import Path; import os; "
            "assert Path('src/calculation.py').is_file(); "
            "assert Path.cwd() != Path(os.environ['HOME']); "
            "assert os.environ['TEST_CONTEXT_VALUE'] == "
            f"{private_environment_value!r}; "
            "Path(os.environ['PEACH_TEST_OUTPUT'], 'result.txt').write_text('ok'); "
            "print('TESTS=2 passed')"
        )
        receipt = self._check(
            script,
            declared_outputs=("result.txt",),
            environment=(("TEST_CONTEXT_VALUE", private_environment_value),),
        )

        self.assertEqual(receipt.outcome, "passed")
        self.assertEqual(receipt.check_id, "fixture.check")
        self.assertEqual(receipt.candidate_digest, self.seal.digest)
        self.assertEqual(receipt.evaluation_id, "evaluation-1")
        self.assertEqual(receipt.attempt_id, "attempt-1")
        self.assertTrue(receipt.check_identity)
        self.assertTrue(receipt.environment_identity)
        self.assertFalse(receipt.product_qualified)
        self.assertTrue(receipt.candidate_input_integrity)
        self.assertTrue(receipt.process_tree_quiescent)
        self.assertIsNotNone(receipt.candidate_view_digest)
        self.assertIsNone(receipt.reconciliation_path)
        self.assertEqual(
            self.artifacts.read(receipt.stdout_digest), b"TESTS=2 passed\n"
        )
        self.assertIn(
            b"return code=0", self.artifacts.read(receipt.native_evidence_digest)
        )
        document = json.loads(self.artifacts.read(receipt.digest))
        self.assertEqual(document["format"], "peach-check-receipt-3")
        self.assertEqual(
            document["execution_context_reference"],
            receipt.execution_context_reference,
        )
        context = json.loads(self.artifacts.read(receipt.execution_context_reference))
        context_bytes = self.artifacts.read(receipt.execution_context_reference)
        self.assertEqual(context["format"], "peach-check-execution-context-2")
        self.assertEqual(
            context["resolved_command_digest"], receipt.executed_command_digest
        )
        self.assertNotIn(private_environment_value.encode(), context_bytes)
        self.assertNotIn(b'"environment":', context_bytes)
        self.assertNotIn(b'"requested_command":', context_bytes)
        self.assertNotIn(b'"resolved_command":', context_bytes)
        self.assertIn(
            "TEST_CONTEXT_VALUE", context["identity_document"]["environment_keys"]
        )
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", script),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
            skipped_pattern=r"SKIPPED=[1-9][0-9]*",
            environment=(("TEST_CONTEXT_VALUE", private_environment_value),),
            declared_outputs=("result.txt",),
        )
        self.assertEqual(
            _validate_persisted_check_receipt(
                self.artifacts,
                receipt.digest,
                check,
                candidate_digest=self.seal.digest,
                evaluation_id="evaluation-1",
                attempt_id="attempt-1",
            ).execution_context_reference,
            receipt.execution_context_reference,
        )
        self.assertEqual(
            document["attempt_marker_digest"], receipt.attempt_marker_digest
        )
        self.assertEqual(document["candidate_digest"], self.seal.digest)
        self.assertIn("HOME", document["environment_keys"])
        self.assertIn("PEACH_TEST_OUTPUT", document["environment_keys"])
        self.assertEqual(
            document["executed_command_digest"],
            receipt.executed_command_digest,
        )
        self.assertTrue(receipt.output_integrity)
        self.assertEqual(
            document["output_manifest_digest"], receipt.output_manifest_digest
        )
        manifest = json.loads(self.artifacts.read(receipt.output_manifest_digest))
        self.assertEqual(manifest["format"], "peach-check-outputs-1")
        self.assertEqual(manifest["files"][0]["path"], "result.txt")
        self.assertEqual(self.artifacts.read(manifest["files"][0]["digest"]), b"ok")

        request = self.supervisor.requests[0]
        self.assertNotEqual(request.candidate_view, self.workspace.identity.root.path)
        self.assertNotEqual(request.output_directory, request.candidate_view)
        self.assertFalse(request.candidate_view.exists())
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_failure_skipped_no_op_and_uncertain_results_are_distinct(self) -> None:
        """Exit failures and missing or skipped test evidence cannot pass."""
        failed = self._check(
            "import sys; print('TESTS=1 passed'); sys.exit(4)",
            attempt_id="attempt-failed",
        )
        skipped = self._check(
            "print('TESTS=1 passed'); print('SKIPPED=1')",
            attempt_id="attempt-skipped",
        )
        no_op = self._check("print('Ran 0 tests')", attempt_id="attempt-noop")
        no_evidence = self._check(
            "print('finished without a test count')",
            attempt_id="attempt-unrecognized",
        )
        timed_out = self._check(
            "import time; time.sleep(1); print('TESTS=1 passed')",
            timeout=0.05,
            attempt_id="attempt-timeout",
        )
        non_quiescent = self._check(
            "print('TESTS=1 passed')",
            supervisor=NonQuiescentSupervisor(),
            attempt_id="attempt-not-quiescent",
        )
        empty_evidence = self._check(
            "print('TESTS=1 passed')",
            supervisor=EmptyEvidenceSupervisor(),
            attempt_id="attempt-empty-native-evidence",
        )

        self.assertEqual(failed.outcome, "failed")
        self.assertEqual(failed.exit_code, 4)
        self.assertEqual(skipped.outcome, "skipped")
        self.assertEqual(no_op.outcome, "no_op")
        self.assertEqual(no_evidence.outcome, "uncertain")
        self.assertEqual(timed_out.outcome, "uncertain")
        self.assertTrue(timed_out.timed_out)
        self.assertEqual(non_quiescent.outcome, "uncertain")
        self.assertFalse(non_quiescent.process_tree_quiescent)
        self.assertEqual(empty_evidence.outcome, "uncertain")
        self.assertEqual(
            self.artifacts.read(empty_evidence.native_evidence_digest), b""
        )

    def test_restored_candidate_input_mutation_invalidates_observed_success(
        self,
    ) -> None:
        """Restoring bytes does not conceal a test write to sealed inputs."""
        script = (
            "from pathlib import Path; "
            "path = Path('src/calculation.py'); original = path.read_bytes(); "
            "path.write_bytes(b'changed by check\\n'); path.write_bytes(original); "
            "print('TESTS=1 passed')"
        )
        receipt = self._check(script, attempt_id="attempt-mutates-input")

        self.assertEqual(receipt.outcome, "uncertain")
        self.assertFalse(receipt.candidate_input_integrity)
        self.assertIsNotNone(receipt.reconciliation_path)
        self.assertTrue(Path(receipt.reconciliation_path).is_dir())
        self.assertEqual(
            self.artifacts.read(receipt.stdout_digest), b"TESTS=1 passed\n"
        )

    def test_product_dispatch_fails_closed_without_qualified_supervisor(self) -> None:
        """A digest and capability claims cannot substitute for verification."""
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )
        policy = CheckExecutionPolicy(scratch_root=self.scratch)
        unverified = UnverifiedProductSupervisor()

        with self.assertRaises(CheckSupervisorQualificationError):
            execute_check(
                self.artifacts,
                self.workspace,
                self.seal.digest,
                "evaluation-product",
                "attempt-product-blocked",
                check,
                policy,
                unverified,
            )

        self.assertEqual(unverified.call_count, 0)
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_caller_supplied_verifier_cannot_authorize_product_dispatch(self) -> None:
        """Caller-injected accepting verifiers are barred from product mode."""
        supervisor = QualifiedFixtureSupervisor()
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )

        verifiers = (
            (
                AcceptingFixtureQualificationVerifier("0" * 64),
                "fixture-only verifier cannot authorize product dispatch",
            ),
            (
                AcceptingUnregisteredQualificationVerifier("0" * 64),
                "No production qualification verifier is registered",
            ),
        )
        for index, (verifier, message) in enumerate(verifiers):
            policy = CheckExecutionPolicy(
                scratch_root=self.scratch,
                qualification_verifier=verifier,
            )
            with self.subTest(verifier=verifier.identity):
                with self.assertRaisesRegex(CheckSupervisorQualificationError, message):
                    execute_check(
                        self.artifacts,
                        self.workspace,
                        self.seal.digest,
                        f"evaluation-fixture-verifier-blocked-{index}",
                        f"attempt-fixture-verifier-blocked-{index}",
                        check,
                        policy,
                        supervisor,
                    )
            self.assertEqual(verifier.call_count, 0)
        self.assertEqual(supervisor.call_count, 0)
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_verifier_identity_errors_use_qualification_error(self) -> None:
        """Identity-property failures retain a stable qualification error type."""
        policy = CheckExecutionPolicy(
            scratch_root=self.scratch,
            qualification_verifier=BrokenIdentityQualificationVerifier(),
        )
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )

        with self.assertRaisesRegex(
            CheckSupervisorQualificationError,
            "Qualification verifier has no stable identity",
        ):
            execute_check(
                self.artifacts,
                self.workspace,
                self.seal.digest,
                "evaluation-broken-verifier-identity",
                "attempt-broken-verifier-identity",
                check,
                policy,
                UnverifiedProductSupervisor(),
            )

        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_fixture_qualification_requires_bound_stored_artifact_and_verifier(
        self,
    ) -> None:
        """Fixture records still bind host and supervisor before acceptance."""
        supervisor = UnverifiedProductSupervisor()
        evidence_digest = self.artifacts.publish(b"synthetic qualification probe")
        verifier = RejectingQualificationVerifier()
        policy = CheckExecutionPolicy(
            scratch_root=self.scratch,
            allow_unqualified_fixture=True,
            qualification_verifier=verifier,
        )
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )

        for attempt_id, host_identity in (
            ("attempt-wrong-host", "wrong-host"),
            ("attempt-rejected-proof", _host_identity()),
        ):
            document = {
                "format": "peach-supervisor-qualification-1",
                "supervisor_identity": supervisor.identity,
                "host_identity": host_identity,
                "execution_modes": ["test"],
                "capabilities": sorted(supervisor.capabilities),
                "evidence_digests": [evidence_digest],
                "qualified": True,
            }
            supervisor.qualification_digest = self.artifacts.publish(
                json.dumps(document, sort_keys=True).encode()
            )
            with self.assertRaises(CheckSupervisorQualificationError):
                execute_check(
                    self.artifacts,
                    self.workspace,
                    self.seal.digest,
                    "evaluation-qualification",
                    attempt_id,
                    check,
                    policy,
                    supervisor,
                )

        self.assertEqual(verifier.call_count, 1)
        self.assertEqual(supervisor.call_count, 0)
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_product_success_requires_process_group_and_start_identity(self) -> None:
        """Product classification requires actual process identity evidence."""
        check = CheckDefinition(
            check_id="fixture.check",
            command=("test-runner",),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )
        observation = ObservedExecution(
            command=("test-runner",),
            stdout=b"TESTS=1 passed\n",
            stderr=b"",
            return_code=0,
            started_at=_timestamp(),
            ended_at=_timestamp(),
            process_tree_quiescent=True,
            process_id=123,
            native_evidence=b"native process observation",
        )
        classification = {
            "candidate_integrity": True,
            "environment_integrity": True,
            "output_integrity": True,
            "product_qualified": True,
            "dispatch_error": None,
        }

        self.assertEqual(
            _classify(check, observation, **classification),
            "uncertain",
        )
        identified = replace(
            observation,
            process_group_id=123,
            process_start_identity="start:123:456",
        )
        self.assertEqual(
            _classify(check, identified, **classification),
            "passed",
        )

        malformed_observations = (
            replace(identified, process_id=True),
            replace(identified, process_id=-1),
            replace(identified, process_group_id=True),
            replace(identified, process_group_id=-1),
            replace(identified, process_start_identity=""),
            replace(identified, process_start_identity=123),
        )
        for malformed in malformed_observations:
            with self.subTest(
                process_id=malformed.process_id,
                process_group_id=malformed.process_group_id,
                process_start_identity=malformed.process_start_identity,
            ):
                self.assertEqual(
                    _classify(check, malformed, **classification),
                    "uncertain",
                )
                with self.assertRaises(CheckExecutionError):
                    _validate_supervisor_observation(
                        malformed,
                        check.command,
                        require_process_identity=True,
                    )

    def test_fixture_qualification_verifier_can_issue_positive_receipt(self) -> None:
        """A synthetic accepted qualification exercises the successful branch."""
        supervisor = QualifiedFixtureSupervisor()
        evidence_digest = self.artifacts.publish(b"fixture qualification evidence")
        qualification = {
            "format": "peach-supervisor-qualification-1",
            "supervisor_identity": supervisor.identity,
            "host_identity": _host_identity(),
            "execution_modes": ["test"],
            "capabilities": sorted(supervisor.capabilities),
            "evidence_digests": [evidence_digest],
            "qualified": True,
        }
        qualification_bytes = json.dumps(
            qualification,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        qualification_digest = self.artifacts.publish(qualification_bytes)
        supervisor.qualification_digest = qualification_digest
        verifier = AcceptingFixtureQualificationVerifier(qualification_digest)
        policy = CheckExecutionPolicy(
            scratch_root=self.scratch,
            allow_unqualified_fixture=True,
            qualification_verifier=verifier,
        )
        check = CheckDefinition(
            check_id="fixture.qualified-check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )

        receipt = execute_check(
            self.artifacts,
            self.workspace,
            self.seal.digest,
            "evaluation-qualified-fixture",
            "attempt-qualified-fixture",
            check,
            policy,
            supervisor,
        )

        self.assertEqual(receipt.outcome, "passed")
        self.assertFalse(receipt.product_qualified)
        self.assertEqual(receipt.supervisor_qualification_digest, qualification_digest)
        self.assertEqual(
            receipt.qualification_verifier_identity,
            "fixture-accepting-qualification-verifier",
        )
        self.assertEqual(receipt.process_id, 123)
        self.assertEqual(receipt.process_group_id, 123)
        self.assertEqual(receipt.process_start_identity, "fixture-start:123")
        self.assertEqual(verifier.call_count, 1)
        document = json.loads(self.artifacts.read(receipt.digest))
        self.assertFalse(document["product_qualified"])
        self.assertEqual(document["outcome"], "passed")

        malformed_supervisor = MalformedQualifiedFixtureSupervisor()
        malformed_supervisor.qualification_digest = qualification_digest
        malformed_receipt = execute_check(
            self.artifacts,
            self.workspace,
            self.seal.digest,
            "evaluation-qualified-fixture",
            "attempt-malformed-process-identity",
            check,
            policy,
            malformed_supervisor,
        )
        malformed_document = json.loads(self.artifacts.read(malformed_receipt.digest))
        self.assertFalse(malformed_receipt.product_qualified)
        self.assertEqual(malformed_receipt.outcome, "uncertain")
        self.assertIsNone(malformed_receipt.process_group_id)
        self.assertIsNone(malformed_receipt.process_start_identity)
        self.assertIsNone(malformed_document["process_group_id"])
        self.assertIsNone(malformed_document["process_start_identity"])
        self.assertEqual(malformed_document["outcome"], "uncertain")
        self.assertEqual(verifier.call_count, 2)

    def test_scratch_overlap_and_credential_environment_are_rejected(self) -> None:
        """Test output cannot overlap protected roots or inherit credentials."""
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )
        overlapping_policy = CheckExecutionPolicy(
            scratch_root=self.directory,
            allow_unqualified_fixture=True,
        )

        with self.assertRaises(CheckPolicyError):
            execute_check(
                self.artifacts,
                self.workspace,
                self.seal.digest,
                "evaluation-overlap",
                "attempt-overlap",
                check,
                overlapping_policy,
                self.supervisor,
            )
        with self.assertRaises(CheckPolicyError):
            CheckDefinition(
                check_id="fixture.credential-env",
                command=(sys.executable, "-c", "pass"),
                success_pattern="tests passed",
                environment=(("API_TOKEN", "must-not-be-used"),),
            )

        self.assertEqual(self.supervisor.call_count, 0)

    def test_explicit_credential_paths_must_be_absolute_and_canonical(self) -> None:
        """Relative, traversing, or symlink-alias policies fail closed."""
        for protected_path in (
            Path(".ssh"),
            self.directory / ".." / "credential-root",
        ):
            with self.subTest(protected_path=protected_path):
                with self.assertRaises(CheckPolicyError):
                    CheckExecutionPolicy(
                        scratch_root=self.scratch,
                        protected_credential_paths=(protected_path,),
                    )

        target = self.directory / "credential-target"
        target.mkdir()
        alias = self.directory / "credential-alias"
        alias.symlink_to(target, target_is_directory=True)
        with self.assertRaises(CheckPolicyError):
            CheckExecutionPolicy(
                scratch_root=self.scratch,
                protected_credential_paths=(alias,),
            )

        protected_descendant = self.scratch / "credential-root"
        policy = CheckExecutionPolicy(
            scratch_root=self.scratch,
            allow_unqualified_fixture=True,
            protected_credential_paths=(protected_descendant,),
        )
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )
        with self.assertRaises(CheckPolicyError):
            execute_check(
                self.artifacts,
                self.workspace,
                self.seal.digest,
                "evaluation-protected-descendant",
                "attempt-protected-descendant",
                check,
                policy,
                self.supervisor,
            )
        self.assertEqual(self.supervisor.call_count, 0)

    def test_credential_root_cannot_be_used_as_scratch(self) -> None:
        """A credential-named path is rejected before making an attempt."""
        credential_root = self.directory / "private" / ".ssh"
        credential_root.mkdir(parents=True, mode=0o700)
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
        )
        policy = CheckExecutionPolicy(
            scratch_root=credential_root,
            allow_unqualified_fixture=True,
        )

        with self.assertRaises(CheckPolicyError):
            execute_check(
                self.artifacts,
                self.workspace,
                self.seal.digest,
                "evaluation-credential-root",
                "attempt-credential-root",
                check,
                policy,
                self.supervisor,
            )

        self.assertEqual(self.supervisor.call_count, 0)
        self.assertEqual(list(credential_root.iterdir()), [])

    def test_declared_output_manifest_rejects_undeclared_files(self) -> None:
        """Unexpected test outputs invalidate a receipt and retain the view."""
        script = (
            "from pathlib import Path; import os; "
            "Path(os.environ['PEACH_TEST_OUTPUT'], 'extra.txt').write_text('x'); "
            "print('TESTS=1 passed')"
        )
        receipt = self._check(script, attempt_id="attempt-undeclared-output")

        self.assertEqual(receipt.outcome, "uncertain")
        self.assertFalse(receipt.output_integrity)
        self.assertIsNone(receipt.output_manifest_digest)
        self.assertTrue(Path(receipt.reconciliation_path).is_dir())

    def test_missing_output_root_produces_uncertain_receipt(self) -> None:
        """Output filesystem errors become uncertain evidence, not an escape."""
        receipt = self._check(
            "print('TESTS=1 passed')",
            supervisor=RemovingOutputSupervisor(),
            attempt_id="attempt-missing-output-root",
        )

        self.assertEqual(receipt.outcome, "uncertain")
        self.assertFalse(receipt.output_integrity)
        self.assertIsNone(receipt.output_manifest_digest)
        self.assertIsNotNone(receipt.reconciliation_path)

    def test_cleanup_failure_is_recorded_uncertain_before_receipt(self) -> None:
        """A cleanup error cannot leave a published passing receipt."""
        with patch("peach.checks.shutil.rmtree", side_effect=OSError("blocked")):
            receipt = self._check(
                "print('TESTS=1 passed')",
                attempt_id="attempt-cleanup-failure",
            )

        self.assertEqual(receipt.outcome, "uncertain")
        self.assertEqual(receipt.error_type, "OSError")
        self.assertIsNotNone(receipt.reconciliation_path)
        self.assertTrue(Path(receipt.reconciliation_path).is_dir())
        document = json.loads(self.artifacts.read(receipt.digest))
        self.assertEqual(document["outcome"], "uncertain")

    def test_attempt_reservation_is_atomic(self) -> None:
        """Only one worker can reserve one attempt marker under the store lock."""

        def reserve() -> str | None:
            try:
                return _reserve_attempt(self.artifacts, "atomic-attempt")
            except DuplicateCheckAttemptError:
                return None

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: reserve(), range(8)))

        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(sum(result is None for result in results), 7)

    def test_executable_fingerprint_is_rechecked_after_dispatch(self) -> None:
        """A changed test executable makes the observed run uncertain."""
        executable = self.scratch / "mutable-check"
        executable.write_text("#!/bin/sh\nprintf 'TESTS=1 passed\\n'\n")
        executable.chmod(0o700)
        receipt = self._check(
            "",
            supervisor=MutatingExecutableSupervisor(),
            attempt_id="attempt-mutated-executable",
            command=(os.fspath(executable),),
        )

        self.assertEqual(receipt.outcome, "uncertain")
        self.assertFalse(receipt.execution_environment_integrity)
        self.assertEqual(receipt.error_type, "CheckExecutableChanged")

    def test_executable_fingerprint_is_rechecked_before_dispatch(self) -> None:
        """A failed pre-dispatch fingerprint check prevents supervisor launch."""
        with patch(
            "peach.checks._verify_executable_identity",
            side_effect=(True, False),
        ):
            receipt = self._check(
                "print('TESTS=1 passed')",
                attempt_id="attempt-pre-dispatch-executable-change",
            )

        self.assertEqual(receipt.outcome, "uncertain")
        self.assertFalse(receipt.execution_environment_integrity)
        self.assertEqual(self.supervisor.call_count, 0)

    def test_attempt_id_cannot_be_replayed(self) -> None:
        """A consumed attempt cannot silently produce a conflicting receipt."""
        self._check("print('TESTS=1 passed')", attempt_id="single-use")
        scratch_entries = tuple(self.scratch.iterdir())

        with self.assertRaises(DuplicateCheckAttemptError):
            self._check("print('TESTS=2 passed')", attempt_id="single-use")

        self.assertEqual(self.supervisor.call_count, 1)
        self.assertEqual(tuple(self.scratch.iterdir()), scratch_entries)

    def test_environment_is_clean_and_check_identity_tracks_result_contract(
        self,
    ) -> None:
        """No caller environment leaks into a check; pattern changes reidentify it."""
        os.environ["PEACH_CHECK_SECRET"] = "must-not-be-inherited"
        self.addCleanup(os.environ.pop, "PEACH_CHECK_SECRET", None)
        script = (
            "import os; "
            "assert 'PEACH_CHECK_SECRET' not in os.environ; "
            "print('TESTS=1 passed')"
        )
        first = self._check(script, attempt_id="clean-env-one")
        other = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", script),
            success_pattern=r"TESTS=[1-9][0-9]* passed\s*",
        )
        self.assertNotEqual(
            first.check_identity,
            other.identity,
        )


if __name__ == "__main__":
    unittest.main()
