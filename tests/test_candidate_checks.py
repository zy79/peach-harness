"""Focused receipt-verification tests for IP-03C's evidence boundary."""

from dataclasses import replace
import json
import sys
import unittest
from unittest.mock import patch

from peach.artifacts import ArtifactIntegrityError
from peach.checks import (
    CheckExecutionPolicy,
    CheckDefinition,
    CheckContractConfirmationError,
    CheckPolicyError,
    CheckContractSource,
    CheckReceiptVerificationError,
    CheckReceiptBinding,
    FixtureAcceptedHistorySnapshot,
    FixtureCurrentExecutionSnapshot,
    FixtureCumulativeEvidence,
    _digest,
    _attempt_set_digest,
    _environment_identity,
    _json_bytes,
    _select_cumulative_checks,
    _strict_json_loads,
    _verify_cumulative_checks,
    confirm_check_contracts,
    load_check_contracts,
    verify_check_receipt,
    verify_fixture_cumulative_checks,
    _private_scratch_root,
)
from peach.plan import (
    PlanReconciliationRequired,
    confirm_plan,
    load_confirmed_plan,
    map_plan,
)
import test_check_receipts as receipt_fixtures


class CandidateReceiptVerificationTests(unittest.TestCase):
    """Verify real fixture receipts against independently supplied bindings."""

    setUp = receipt_fixtures.CheckReceiptTests.setUp
    _check = receipt_fixtures.CheckReceiptTests._check

    def test_scratch_root_rejects_an_untrusted_writable_ancestor(self) -> None:
        """A private child cannot compensate for a writable parent path."""

        metadata = self.directory.stat()
        self.directory.chmod(0o777)
        try:
            with self.assertRaisesRegex(
                CheckPolicyError, "Scratch ancestors must be trusted"
            ):
                _private_scratch_root(
                    CheckExecutionPolicy(scratch_root=self.scratch),
                    self.artifacts,
                    self.workspace,
                )
        finally:
            self.directory.chmod(metadata.st_mode & 0o777)

    def test_fixture_authority_integration(self) -> None:
        """Combine source-approved contracts, history and observed executions."""
        path = self.directory / "integration-plan.md"
        path.write_text(
            "# Plan\n\nRows in the following table are the execution steps.\n\n"
            "| Execution step | Depends on | Checks |\n"
            "| --- | --- | --- |\n"
            "| PLAN-1 | None | `old` |\n"
            "| PLAN-2 | PLAN-1 | `new` |\n",
            encoding="utf-8",
        )
        source = path.read_text(encoding="utf-8")
        plan = confirm_plan(
            source,
            map_plan(source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=path,
        )
        first, second = plan.mapping.dispatchable_items
        state = self.directory / "old-test-state"
        state.write_text("fail", encoding="utf-8")
        old_script = (
            "from pathlib import Path; import sys; "
            f"state = Path({str(state)!r}).read_text(); "
            "print('TESTS=1 passed') if state == 'pass' else sys.exit(1)"
        )
        pass_script = "print('TESTS=1 passed')"

        def definition(script):
            return CheckDefinition(
                check_id="fixture.check",
                command=(sys.executable, "-c", script),
                success_pattern=r"TESTS=[1-9][0-9]* passed",
                skipped_pattern=r"SKIPPED=[1-9][0-9]*",
            )

        old, new = definition(old_script), definition(pass_script)
        contracts = (
            CheckContractSource(first.id, first.checks[0], old),
            CheckContractSource(first.id, first.checks[0], new),
            CheckContractSource(second.id, second.checks[0], new),
        )
        digest = confirm_check_contracts(
            self.artifacts, plan.artifact_digest, contracts, confirmed_by="owner:test"
        )

        def observed(script, attempt):
            # Capture dispatch inputs separately from the resulting receipt.
            identities = []

            def capture(*args):
                value = _environment_identity(*args)
                identities.append(value)
                return value

            with patch("peach.checks._environment_identity", side_effect=capture):
                receipt = self._check(script, attempt_id=attempt)
            request = self.supervisor.requests[-1]
            return CheckReceiptBinding(
                receipt, identities[0], _digest(_json_bytes(list(request.command)))
            )

        failed = observed(old_script, "integration-fail")
        state.write_text("pass", encoding="utf-8")
        old_pass = observed(old_script, "integration-old-pass")
        passed = observed(pass_script, "integration-pass")

        class Authority:
            def __init__(self, value):
                self.value = value

            def snapshot(self):
                return self.value

        history = Authority(
            FixtureAcceptedHistorySnapshot(plan.artifact_digest, second.id, (first.id,))
        )
        execution = Authority(
            FixtureCurrentExecutionSnapshot(
                plan.artifact_digest,
                self.seal.digest,
                "evaluation-1",
                (failed, old_pass, passed),
                (
                    failed.receipt.attempt_id,
                    old_pass.receipt.attempt_id,
                    passed.receipt.attempt_id,
                ),
                _attempt_set_digest(
                    (
                        failed.receipt.attempt_id,
                        old_pass.receipt.attempt_id,
                        passed.receipt.attempt_id,
                    )
                ),
                True,
            )
        )

        def verify():
            return verify_fixture_cumulative_checks(
                self.artifacts,
                self.workspace,
                digest,
                history,
                execution,
            )

        with self.assertRaises(CheckReceiptVerificationError):
            verify()  # Current old check failed even though the new one passed.
        execution.value = replace(execution.value, bindings=(old_pass, passed))
        with self.assertRaises(CheckReceiptVerificationError):
            verify()  # The complete-attempt index exposes the omitted failure.
        current_ids = (passed.receipt.attempt_id,)
        execution.value = replace(
            execution.value,
            bindings=(passed,),
            attempt_ids=current_ids,
            attempt_set_digest=_attempt_set_digest(current_ids),
        )
        with self.assertRaises(CheckReceiptVerificationError):
            verify()  # Prior success cannot replace this candidate's required receipt.
        accepted_ids = (old_pass.receipt.attempt_id, passed.receipt.attempt_id)
        execution.value = replace(
            execution.value,
            bindings=(old_pass, passed),
            attempt_ids=accepted_ids,
            attempt_set_digest=_attempt_set_digest(accepted_ids),
        )
        evidence = verify()
        self.assertIsInstance(evidence, FixtureCumulativeEvidence)
        self.assertEqual(evidence.evidence_kind, "synthetic_fixture")
        self.assertEqual(evidence.required_checks[0].sources, (contracts[0],))
        self.assertEqual(evidence.required_checks[1].sources, contracts[1:])
        with self.assertRaises(TypeError):
            FixtureCumulativeEvidence(
                plan.artifact_digest,
                self.seal.digest,
                "evaluation-1",
                _attempt_set_digest(current_ids),
                evidence.required_checks,
                _seal=None,
            )
        for invalid_history in (
            None,
            replace(history.value, plan_digest="0" * 64),
            replace(history.value, accepted_steps=("missing",)),
            replace(history.value, accepted_steps=(second.id,)),
        ):
            previous = history.value
            history.value = invalid_history
            with (
                self.subTest(history=invalid_history),
                self.assertRaises(CheckReceiptVerificationError),
            ):
                verify()
            history.value = previous
        for invalid_execution in (
            replace(execution.value, plan_digest="0" * 64),
            replace(execution.value, evaluation_id="stale"),
            replace(execution.value, candidate_digest="0" * 64),
            replace(execution.value, complete=False),
            replace(execution.value, attempt_set_digest="0" * 64),
            replace(execution.value, attempt_ids=("omitted-failure",)),
            replace(
                execution.value,
                bindings=(replace(passed, environment_identity="0" * 64),),
            ),
            replace(
                execution.value,
                bindings=(replace(passed, executed_command_digest="0" * 64),),
            ),
            replace(
                execution.value,
                bindings=(
                    replace(passed, receipt=replace(passed.receipt, outcome="failed")),
                ),
            ),
            replace(execution.value, bindings=(passed, passed)),
        ):
            previous = execution.value
            execution.value = invalid_execution
            with (
                self.subTest(execution=invalid_execution),
                self.assertRaises(CheckReceiptVerificationError),
            ):
                verify()
            execution.value = previous

        class UnavailableAuthority:
            def snapshot(self):
                raise OSError("fixture authority unavailable")

        with self.assertRaises(CheckReceiptVerificationError):
            verify_fixture_cumulative_checks(
                self.artifacts,
                self.workspace,
                digest,
                UnavailableAuthority(),
                execution,
            )
        history.value = replace(history.value, accepted_steps=(first.id,))
        # Literal equivalence keeps both source references when both steps use it.
        shared_contracts = (contracts[1], contracts[2])
        shared_digest = confirm_check_contracts(
            self.artifacts,
            plan.artifact_digest,
            shared_contracts,
            confirmed_by="owner:test",
        )
        execution.value = replace(
            execution.value,
            bindings=(passed,),
            attempt_ids=(passed.receipt.attempt_id,),
            attempt_set_digest=_attempt_set_digest((passed.receipt.attempt_id,)),
        )
        evidence = verify_fixture_cumulative_checks(
            self.artifacts,
            self.workspace,
            shared_digest,
            history,
            execution,
        )
        self.assertEqual(evidence.required_checks[0].sources, shared_contracts)

        class DriftingHistory(Authority):
            def snapshot(self):
                path.write_text(source.replace("`old`", "`changed`"), encoding="utf-8")
                return self.value

        with self.assertRaises(PlanReconciliationRequired) as drift:
            verify_fixture_cumulative_checks(
                self.artifacts,
                self.workspace,
                shared_digest,
                DriftingHistory(history.value),
                execution,
            )
        self.assertEqual(drift.exception.preview.status, "substantive")
        self.assertIn(first.id, drift.exception.preview.affected_item_ids)
        path.write_text(source, encoding="utf-8")
        path.unlink()
        with self.assertRaises(PlanReconciliationRequired) as deleted:
            verify()
        self.assertEqual(deleted.exception.preview.status, "deleted_source")

    def test_cumulative_selection_and_current_regression(self) -> None:
        """An earlier required failure blocks even when the later check passes."""
        source = (
            "# Plan\n\nRows in the following table are the execution steps.\n\n"
            "| Execution step | Depends on | Checks |\n"
            "| --- | --- | --- |\n"
            "| PLAN-1 | None | `test_old.py` |\n"
            "| PLAN-2 | PLAN-1 | `test_new.py` |\n"
        )
        first, second = map_plan(source).dispatchable_items
        failure_script = "raise SystemExit(1)"
        pass_script = "print('TESTS=1 passed')"

        def definition(script: str) -> CheckDefinition:
            return CheckDefinition(
                check_id="fixture.check",
                command=(sys.executable, "-c", script),
                success_pattern=r"TESTS=[1-9][0-9]* passed",
                skipped_pattern=r"SKIPPED=[1-9][0-9]*",
            )

        old, new = definition(failure_script), definition(pass_script)
        contracts = (
            CheckContractSource(first.id, first.checks[0], old),
            CheckContractSource(first.id, first.checks[0], new),
            CheckContractSource(second.id, second.checks[0], new),
        )
        mapping = map_plan(source)
        required = _select_cumulative_checks(contracts, mapping, second.id, (first.id,))
        self.assertEqual(len(required), 2)
        self.assertEqual(required[1].sources, contracts[1:])
        with self.assertRaises(CheckContractConfirmationError):
            _select_cumulative_checks(contracts, mapping, second.id, ("missing",))
        with self.assertRaises(CheckContractConfirmationError):
            _select_cumulative_checks(contracts, mapping, first.id, (second.id,))
        with self.assertRaises(CheckContractConfirmationError):
            _select_cumulative_checks(contracts, mapping, second.id, ())
        three_source = source.replace(
            "| PLAN-2 | PLAN-1 | `test_new.py` |\n",
            "| PLAN-2 | PLAN-1 | `test_new.py` |\n"
            "| PLAN-3 | PLAN-2 | `test_new.py` |\n",
        )
        three_mapping = map_plan(three_source)
        third = three_mapping.dispatchable_items[2]
        three_contracts = contracts + (
            CheckContractSource(third.id, third.checks[0], new),
        )
        with self.assertRaises(CheckContractConfirmationError):
            _select_cumulative_checks(
                three_contracts, three_mapping, third.id, (second.id,)
            )
        selected_prefix = _select_cumulative_checks(
            three_contracts, three_mapping, third.id, (first.id, second.id)
        )
        selected_source_steps = {
            source.step_id for entry in selected_prefix for source in entry.sources
        }
        self.assertEqual(selected_source_steps, {first.id, second.id, third.id})
        failed = self._check(failure_script, attempt_id="old-failed")
        passed = self._check(pass_script, attempt_id="new-passed")

        def binding(receipt):
            return CheckReceiptBinding(
                receipt, receipt.environment_identity, receipt.executed_command_digest
            )

        with self.assertRaises(CheckReceiptVerificationError):
            _verify_cumulative_checks(
                self.artifacts,
                self.workspace,
                required,
                (binding(failed), binding(passed)),
                candidate_digest=self.seal.digest,
                evaluation_id="evaluation-1",
            )
        with self.assertRaises(CheckReceiptVerificationError):
            _verify_cumulative_checks(
                self.artifacts,
                self.workspace,
                required,
                (binding(passed),),
                candidate_digest=self.seal.digest,
                evaluation_id="evaluation-1",
            )
        with self.assertRaises(CheckReceiptVerificationError):
            _verify_cumulative_checks(
                self.artifacts,
                self.workspace,
                (required[1],),
                (binding(passed),),
                candidate_digest=self.seal.digest,
                evaluation_id="old-evaluation",
            )
        _verify_cumulative_checks(
            self.artifacts,
            self.workspace,
            (required[1],),
            (binding(passed),),
            candidate_digest=self.seal.digest,
            evaluation_id="evaluation-1",
        )

    def test_owner_confirmed_check_contracts_preserve_sources(self) -> None:
        """Reopen exact definitions and reject incomplete or fabricated source links."""
        source_path = self.directory / "plan.md"
        source_path.write_text(
            "# Plan\n\nRows in the following table are the execution steps.\n\n"
            "| Execution step | Depends on | Checks | Acceptance criteria |\n"
            "| --- | --- | --- | --- |\n"
            "| PLAN-1 | None | `test_first.py` | Pass. |\n"
            "| PLAN-2 | PLAN-1 | `test_second.py` | Pass. |\n",
            encoding="utf-8",
        )
        source = source_path.read_text(encoding="utf-8")
        plan = confirm_plan(
            source,
            map_plan(source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=source_path,
        )
        definition = CheckDefinition(
            check_id="shared",
            command=(sys.executable, "-m", "unittest"),
            success_pattern="OK",
        )
        contracts = tuple(
            CheckContractSource(item.id, item.checks[0], definition)
            for item in plan.mapping.dispatchable_items
        )
        digest = confirm_check_contracts(
            self.artifacts, plan.artifact_digest, contracts, confirmed_by="owner:test"
        )
        reopened_plan, reopened = load_check_contracts(self.artifacts, digest)
        self.assertEqual(reopened_plan, plan.artifact_digest)
        self.assertEqual(reopened, contracts)
        with self.assertRaises(CheckContractConfirmationError):
            confirm_check_contracts(
                self.artifacts,
                plan.artifact_digest,
                contracts,
                confirmed_by="owner:other",
            )
        forged = json.loads(self.artifacts.read(digest))
        forged["confirmed_by"] = "owner:other"
        forged_digest = self.artifacts.publish(
            json.dumps(forged, sort_keys=True, separators=(",", ":")).encode()
        )
        with self.assertRaises(CheckContractConfirmationError):
            load_check_contracts(self.artifacts, forged_digest)
        with self.assertRaises(CheckContractConfirmationError):
            confirm_check_contracts(
                self.artifacts,
                plan.artifact_digest,
                contracts[:1],
                confirmed_by="owner:test",
            )
        with self.assertRaises(CheckContractConfirmationError):
            confirm_check_contracts(
                self.artifacts,
                plan.artifact_digest,
                (replace(contracts[0], step_id="missing"), *contracts[1:]),
                confirmed_by="owner:test",
            )
        first = contracts[0]
        invalid_span = replace(first.source.source_span, start_line=True)
        with self.assertRaises(CheckContractConfirmationError):
            confirm_check_contracts(
                self.artifacts,
                plan.artifact_digest,
                (
                    replace(
                        first, source=replace(first.source, source_span=invalid_span)
                    ),
                    *contracts[1:],
                ),
                confirmed_by="owner:test",
            )
        source_path.write_bytes(source.replace("\n", "\r\n").encode("utf-8"))
        carried = load_confirmed_plan(self.artifacts, plan.artifact_digest)
        self.assertNotEqual(carried.artifact_digest, plan.artifact_digest)
        self.assertEqual(carried.execution_revision, plan.execution_revision)
        self.assertEqual(
            load_check_contracts(self.artifacts, digest),
            (plan.artifact_digest, contracts),
        )
        with self.assertRaises(CheckContractConfirmationError):
            confirm_check_contracts(
                self.artifacts,
                carried.artifact_digest,
                contracts,
                confirmed_by="owner:test",
            )
        carried_contracts = tuple(
            CheckContractSource(item.id, item.checks[0], definition)
            for item in carried.mapping.dispatchable_items
        )
        carried_digest = confirm_check_contracts(
            self.artifacts,
            carried.artifact_digest,
            carried_contracts,
            confirmed_by="owner:test",
        )
        self.assertEqual(
            load_check_contracts(self.artifacts, carried_digest),
            (carried.artifact_digest, carried_contracts),
        )
        source_path.unlink()
        with self.assertRaises(PlanReconciliationRequired):
            load_confirmed_plan(self.artifacts, carried.artifact_digest)
        self.assertEqual(
            load_check_contracts(self.artifacts, carried_digest),
            (carried.artifact_digest, carried_contracts),
        )

    def test_current_passing_receipt_and_mismatched_bindings(self) -> None:
        script = "print('TESTS=1 passed')"
        receipt = self._check(script)
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", script),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
            skipped_pattern=r"SKIPPED=[1-9][0-9]*",
        )
        bindings = dict(
            candidate_digest=self.seal.digest,
            evaluation_id="evaluation-1",
            environment_identity=receipt.environment_identity,
            executed_command_digest=receipt.executed_command_digest,
        )
        verify_check_receipt(self.artifacts, self.workspace, receipt, check, **bindings)
        for key, value in (
            ("candidate_digest", "0" * 64),
            ("evaluation_id", "old"),
            ("environment_identity", "0" * 64),
            ("executed_command_digest", "0" * 64),
        ):
            with (
                self.subTest(binding=key),
                self.assertRaises(CheckReceiptVerificationError),
            ):
                verify_check_receipt(
                    self.artifacts,
                    self.workspace,
                    receipt,
                    check,
                    **(bindings | {key: value}),
                )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, product_qualified=True),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, exit_code=0.0),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, started_at="not a timestamp"),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(
                    receipt,
                    started_at="2026-12-06T11:00:00+00:00",
                    ended_at="2026-12-06T10:00:00+00:00",
                ),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(
                    receipt,
                    started_at="0001-01-01T00:00:00+23:59",
                ),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, supervisor_qualification_digest="not-a-digest"),
                check,
                **bindings,
            )
        malformed_document = json.loads(self.artifacts.read(receipt.digest))
        del malformed_document["process_start_identity"]
        malformed_digest = self.artifacts.publish(
            json.dumps(
                malformed_document, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, digest=malformed_digest),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, stdout_digest="0" * 64),
                check,
                **bindings,
            )
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                receipt,
                replace(check, success_pattern="different"),
                **bindings,
            )
        original_read = self.artifacts.read

        def read_with_tampering(digest, *args, **kwargs):
            """Simulate integrity failure while reopening observed output."""
            if digest == receipt.stdout_digest:
                raise ArtifactIntegrityError("changed output")
            return original_read(digest, *args, **kwargs)

        with patch.object(self.artifacts, "read", side_effect=read_with_tampering):
            with self.assertRaises(CheckReceiptVerificationError):
                verify_check_receipt(
                    self.artifacts,
                    self.workspace,
                    receipt,
                    check,
                    **bindings,
                )

    def test_receipt_json_rejects_duplicate_keys_and_nonstandard_constants(
        self,
    ) -> None:
        """JSON parsing must not discard conflicting keys or accept NaN."""
        receipt = self._check("print('TESTS=1 passed')")
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", "print('TESTS=1 passed')"),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
            skipped_pattern=r"SKIPPED=[1-9][0-9]*",
        )
        bindings = dict(
            candidate_digest=self.seal.digest,
            evaluation_id="evaluation-1",
            environment_identity=receipt.environment_identity,
            executed_command_digest=receipt.executed_command_digest,
        )
        document = self.artifacts.read(receipt.digest)
        self.assertIn(b'"outcome":"passed"', document)
        duplicate = document.replace(
            b'"outcome":"passed"',
            b'"outcome":"failed","outcome":"passed"',
        )
        duplicate_digest = self.artifacts.publish(duplicate)
        with self.assertRaises(CheckReceiptVerificationError):
            verify_check_receipt(
                self.artifacts,
                self.workspace,
                replace(receipt, digest=duplicate_digest),
                check,
                **bindings,
            )
        with self.assertRaises(ValueError):
            _strict_json_loads(b'{"value":NaN}')

        for encoded in (
            document.decode("utf-8").encode("utf-16"),
            document.decode("utf-8").encode("utf-32"),
            b"\xef\xbb\xbf" + document,
            b"[" * 2000 + b"0" + b"]" * 2000,
        ):
            with self.subTest(prefix=encoded[:8]):
                digest = self.artifacts.publish(encoded)
                with self.assertRaises(CheckReceiptVerificationError):
                    verify_check_receipt(
                        self.artifacts,
                        self.workspace,
                        replace(receipt, digest=digest),
                        check,
                        **bindings,
                    )

    def test_output_manifest_rejects_extra_top_level_and_entry_fields(self) -> None:
        """Receipt manifests accept only their documented schema."""
        script = (
            "import os,pathlib; "
            "pathlib.Path(os.environ['PEACH_TEST_OUTPUT'],'result.txt').write_text('x'); "
            "print('TESTS=1 passed')"
        )
        receipt = self._check(
            script, declared_outputs=("result.txt",), attempt_id="manifest-schema"
        )
        check = CheckDefinition(
            check_id="fixture.check",
            command=(sys.executable, "-c", script),
            success_pattern=r"TESTS=[1-9][0-9]* passed",
            skipped_pattern=r"SKIPPED=[1-9][0-9]*",
            declared_outputs=("result.txt",),
        )
        bindings = dict(
            candidate_digest=self.seal.digest,
            evaluation_id="evaluation-1",
            environment_identity=receipt.environment_identity,
            executed_command_digest=receipt.executed_command_digest,
        )
        original_manifest = json.loads(
            self.artifacts.read(receipt.output_manifest_digest)
        )

        def verify_modified_manifest(mutation) -> None:
            """Publish a changed manifest and matching enclosing receipt."""
            manifest = json.loads(json.dumps(original_manifest))
            mutation(manifest)
            manifest_digest = self.artifacts.publish(
                json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
            )
            receipt_document = json.loads(self.artifacts.read(receipt.digest))
            receipt_document["output_manifest_digest"] = manifest_digest
            receipt_digest = self.artifacts.publish(
                json.dumps(
                    receipt_document, sort_keys=True, separators=(",", ":")
                ).encode()
            )
            changed_receipt = replace(
                receipt,
                digest=receipt_digest,
                output_manifest_digest=manifest_digest,
            )
            with self.assertRaises(CheckReceiptVerificationError):
                verify_check_receipt(
                    self.artifacts,
                    self.workspace,
                    changed_receipt,
                    check,
                    **bindings,
                )

        verify_modified_manifest(lambda manifest: manifest.update(extra=True))
        verify_modified_manifest(
            lambda manifest: manifest["files"][0].update(extra=True)
        )

        for manifest_bytes in (
            json.dumps(original_manifest).encode("utf-16"),
            json.dumps(original_manifest).encode("utf-32"),
            b"[" * 2000 + b"0" + b"]" * 2000,
        ):
            with self.subTest(prefix=manifest_bytes[:8]):
                manifest_digest = self.artifacts.publish(manifest_bytes)
                document = json.loads(self.artifacts.read(receipt.digest))
                document["output_manifest_digest"] = manifest_digest
                digest = self.artifacts.publish(
                    json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
                )
                with self.assertRaises(CheckReceiptVerificationError):
                    verify_check_receipt(
                        self.artifacts,
                        self.workspace,
                        replace(
                            receipt,
                            digest=digest,
                            output_manifest_digest=manifest_digest,
                        ),
                        check,
                        **bindings,
                    )

    def test_failed_and_skipped_receipts_are_blocked(self) -> None:
        for index, script in enumerate(
            (
                "raise SystemExit(1)",
                "print('TESTS=1 passed SKIPPED=1')",
                "print('Ran 0 tests')",
                "print('unknown')",
            )
        ):
            with self.subTest(script=script):
                receipt = self._check(script, attempt_id=f"attempt-{index}")
                check = CheckDefinition(
                    check_id="fixture.check",
                    command=(sys.executable, "-c", script),
                    success_pattern=r"TESTS=[1-9][0-9]* passed",
                    skipped_pattern=r"SKIPPED=[1-9][0-9]*",
                )
                with self.assertRaises(CheckReceiptVerificationError):
                    verify_check_receipt(
                        self.artifacts,
                        self.workspace,
                        receipt,
                        check,
                        candidate_digest=self.seal.digest,
                        evaluation_id="evaluation-1",
                        environment_identity=receipt.environment_identity,
                        executed_command_digest=receipt.executed_command_digest,
                    )
