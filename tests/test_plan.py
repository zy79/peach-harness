"""Focused tests for plan confirmation, persistence, and drift (IP-02B)."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from peach.artifacts import ArtifactStore
from peach.plan import (
    ConfirmedPlan,
    DependencyCycleError,
    MissingPlanReferenceError,
    PlanConfirmationError,
    PlanReconciliationRequired,
    PlanDriftPreview,
    StalePlanSourceError,
    confirm_plan,
    load_confirmed_plan,
    map_plan,
    preview_plan_drift,
    preview_plan_source_path,
    refresh_confirmed_plan,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def _fixture(name: str) -> str:
    """Read one UTF-8 plan fixture without newline conversion."""

    return (FIXTURES / name).read_bytes().decode("utf-8")


class PlanConfirmationTests(unittest.TestCase):
    """Exercise owner confirmation, durable reopen, and safe dependency policy."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.artifact_directory = Path(self.temporary.name) / "artifacts"
        self.artifacts = ArtifactStore(self.artifact_directory)

    def _source_path(self, source: str, name: str = "source-plan.md") -> Path:
        """Write exact source bytes under the disposable test directory."""

        path = Path(self.temporary.name) / name
        path.write_bytes(source.encode("utf-8"))
        return path

    def _confirm(self, source: str, *, source_path: str | Path | None = None):
        """Confirm a freshly parsed source under a stable test Owner label."""

        selected_path = source_path or self._source_path(
            source,
            f"source-{hashlib.sha256(source.encode('utf-8')).hexdigest()}.md",
        )
        return confirm_plan(
            source,
            map_plan(source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=selected_path,
            confirmed_at="2026-12-05T12:00:00Z",
        )

    def test_nested_bilingual_plan_and_code_fence_round_trip(self) -> None:
        source = _fixture("plan_mapping_nested_20261205.md")
        mapping = map_plan(source)
        confirmed = self._confirm(source)

        self.assertEqual(confirmed.approval_source, source)
        self.assertEqual(confirmed.mapping, mapping)
        self.assertEqual(confirmed.approved_source_revision, mapping.source_digest)
        self.assertEqual(confirmed.execution_revision, mapping.source_digest)
        self.assertFalse(confirmed.mapping.dispatchable_items)
        self.assertTrue(any("fenced text" in item.text for item in mapping.items))

        restarted_store = ArtifactStore(self.artifact_directory)
        reopened = load_confirmed_plan(restarted_store, confirmed.artifact_digest)
        self.assertEqual(reopened.approval_source, source)
        self.assertEqual(reopened.mapping, mapping)
        self.assertEqual(reopened.confirmed_by, "owner:test")
        self.assertEqual(reopened.confirmed_at, "2026-12-05T12:00:00Z")

    def test_tabular_plan_confirms_only_its_explicit_execution_rows(self) -> None:
        source = _fixture("plan_mapping_table_20261205.md")
        confirmed = self._confirm(source)

        self.assertEqual(
            [item.source_id for item in confirmed.mapping.dispatchable_items],
            ["PLAN-1", "PLAN-2"],
        )
        self.assertEqual(
            confirmed.mapping.item("PLAN-2").dependencies[0].reference,
            "PLAN-1",
        )

    def test_dummy_plan_is_confirmable_but_undeclared_headings_are_not_dispatchable(
        self,
    ) -> None:
        source = _fixture("closed_loop_dummy_project/PLAN.md")
        confirmed = self._confirm(source)

        self.assertFalse(confirmed.mapping.dispatchable_items)
        self.assertTrue(any("Step 1" in item.text for item in confirmed.mapping.items))
        self.assertTrue(any("Step 2" in item.text for item in confirmed.mapping.items))

    def test_actual_plan_confirms_48_declared_rows_and_standalones(self) -> None:
        source = (ROOT / "docs" / "IMPLEMENTATION_PLAN_20261203.md").read_bytes()
        confirmed = self._confirm(
            source.decode("utf-8"),
            source_path=ROOT / "docs" / "IMPLEMENTATION_PLAN_20261203.md",
        )
        dispatchable = confirmed.mapping.dispatchable_items
        standalone_ids = {"IP-08", "IP-09", "IP-18", "IP-19"}

        self.assertEqual(len(dispatchable), 48)
        self.assertEqual(
            sum(item.kind == "execution_step" for item in dispatchable), 44
        )
        self.assertEqual(
            {
                item.source_id
                for item in dispatchable
                if item.kind == "standalone_step"
            },
            standalone_ids,
        )
        milestones = [
            item for item in confirmed.mapping.items if item.kind == "milestone"
        ]
        self.assertTrue(milestones)
        self.assertTrue(all(not item.dispatchable for item in milestones))
        for item in dispatchable:
            excerpt = source[
                item.source_span.start_offset:item.source_span.end_offset
            ].decode("utf-8")
            self.assertIn(item.text, excerpt)

    def test_relative_source_path_is_canonical_and_survives_restart_from_other_cwd(
        self,
    ) -> None:
        source = _fixture("plan_drift_base_20261205.md")
        root = Path(self.temporary.name)
        relative_path = "relative-plan.md"
        (root / relative_path).write_bytes(source.encode("utf-8"))
        previous_directory = Path.cwd()
        try:
            os.chdir(root)
            confirmed = confirm_plan(
                source,
                map_plan(source),
                self.artifacts,
                confirmed_by="owner:test",
                source_path=relative_path,
            )
            self.assertTrue(Path(confirmed.source_path).is_absolute())
            os.chdir(previous_directory.parent)
            reopened = load_confirmed_plan(
                ArtifactStore(self.artifact_directory), confirmed.artifact_digest
            )
        finally:
            os.chdir(previous_directory)

        self.assertEqual(reopened.source_path, str((root / relative_path).resolve()))
        self.assertEqual(reopened.source_revision, confirmed.source_revision)

    def test_confirmation_rejects_unresolved_hidden_dependency(self) -> None:
        source = _fixture("plan_mapping_ambiguous_20261205.md")

        with self.assertRaisesRegex(PlanConfirmationError, "ambigu|Dependency"):
            self._confirm(source)

    def test_confirmation_rejects_duplicate_source_ids(self) -> None:
        source = (
            "| Execution step | Depends on |\n"
            "| --- | --- |\n"
            "| PLAN-1 | None |\n"
            "| PLAN-1 | None |\n"
        )

        with self.assertRaises(PlanConfirmationError):
            self._confirm(source)

    def test_confirmation_rejects_dependency_cycle(self) -> None:
        source = _fixture("plan_dependencies_cycle_20261205.md")

        with self.assertRaises(DependencyCycleError):
            self._confirm(source)

    def test_confirmation_rejects_missing_reference(self) -> None:
        source = _fixture("plan_dependencies_missing_20261205.md")

        with self.assertRaises(MissingPlanReferenceError):
            self._confirm(source)

    def test_confirmation_rejects_dependency_that_runs_against_source_order(
        self,
    ) -> None:
        source = (
            "| Execution step | Depends on |\n"
            "| --- | --- |\n"
            "| PLAN-1 | PLAN-2 |\n"
            "| PLAN-2 | None |\n"
        )

        with self.assertRaisesRegex(PlanConfirmationError, "source order"):
            self._confirm(source)

    def test_confirmation_rejects_mapping_built_from_stale_source(self) -> None:
        source = _fixture("plan_drift_base_20261205.md")
        old_mapping = map_plan(source)
        changed_source = source.replace("Preserve source links", "Preserve exact links")

        with self.assertRaises(StalePlanSourceError):
            confirm_plan(
                changed_source,
                old_mapping,
                self.artifacts,
                confirmed_by="owner:test",
                source_path=self._source_path(source),
            )


class PlanDriftTests(unittest.TestCase):
    """Check revision carry-forward and blocking drift previews."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.artifact_directory = Path(self.temporary.name) / "artifacts"
        self.artifacts = ArtifactStore(self.artifact_directory)
        self.source = _fixture("plan_drift_base_20261205.md")
        self.source_path = Path(self.temporary.name) / "authoritative-plan.md"
        self.source_path.write_bytes(self.source.encode("utf-8"))
        self.confirmed = confirm_plan(
            self.source,
            map_plan(self.source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=self.source_path,
            confirmed_at="2026-12-05T12:00:00Z",
        )

    def _write_source(self, source: str, name: str) -> Path:
        """Write exact test source bytes to a named authoritative path."""

        path = Path(self.temporary.name) / name
        path.write_bytes(source.encode("utf-8"))
        return path

    def test_formatting_only_change_carries_execution_revision_on_restart(self) -> None:
        changed_source = "\n" + self.source
        preview = preview_plan_drift(self.confirmed, changed_source)

        self.assertEqual(preview.status, "formatting_only")
        self.assertTrue(preview.can_carry_execution_revision)
        self.assertFalse(preview.owner_reconciliation_required)
        self.assertEqual(preview.execution_revision, self.confirmed.execution_revision)

        self.source_path.write_bytes(changed_source.encode("utf-8"))
        refreshed = refresh_confirmed_plan(
            self.confirmed, changed_source, self.artifacts
        )
        self.assertEqual(
            refreshed.execution_revision, self.confirmed.execution_revision
        )
        self.assertEqual(
            refreshed.approved_source_revision,
            self.confirmed.approved_source_revision,
        )
        self.assertEqual(
            refreshed.source_revision,
            hashlib.sha256(changed_source.encode()).hexdigest(),
        )
        self.assertEqual(refreshed.presentation_revisions, (refreshed.source_revision,))
        self.assertEqual(
            refreshed.previous_record_digest, self.confirmed.artifact_digest
        )

        reopened = load_confirmed_plan(
            ArtifactStore(self.artifact_directory), refreshed.artifact_digest
        )
        self.assertEqual(reopened.source, changed_source)
        self.assertEqual(reopened.execution_revision, self.confirmed.execution_revision)
        self.assertEqual(
            reopened.mapping.item("PLAN-1").source_span.start_line,
            self.confirmed.mapping.item("PLAN-1").source_span.start_line + 1,
        )
        self.assertEqual(
            preview_plan_drift(reopened, changed_source).status, "unchanged"
        )

    def test_substantive_drift_shows_changed_item_and_linked_evidence(self) -> None:
        changed_source = _fixture("plan_drift_substantive_20261205.md")
        restarted = load_confirmed_plan(
            ArtifactStore(self.artifact_directory), self.confirmed.artifact_digest
        )
        preview = preview_plan_drift(restarted, changed_source)

        self.assertEqual(preview.status, "substantive")
        self.assertFalse(preview.can_carry_execution_revision)
        self.assertTrue(preview.owner_reconciliation_required)
        self.assertIn("PLAN-2", preview.affected_item_ids)
        self.assertTrue(any(item.field == "criterion" for item in preview.evidence))
        self.assertTrue(any(item.field == "check" for item in preview.evidence))
        for evidence in preview.evidence:
            source = (
                self.source
                if evidence.revision == self.confirmed.source_revision
                else changed_source
            )
            excerpt = source.encode()[
                evidence.source_span.start_offset:evidence.source_span.end_offset
            ].decode("utf-8")
            self.assertEqual(excerpt, evidence.text)

        self.source_path.write_bytes(changed_source.encode("utf-8"))
        with self.assertRaises(PlanReconciliationRequired) as stale_reload:
            load_confirmed_plan(
                ArtifactStore(self.artifact_directory), self.confirmed.artifact_digest
            )
        self.assertEqual(stale_reload.exception.preview.status, "substantive")

        with self.assertRaises(PlanReconciliationRequired) as raised:
            refresh_confirmed_plan(restarted, changed_source, self.artifacts)
        self.assertEqual(raised.exception.preview.status, "substantive")

    def test_uncertain_dependency_change_requires_owner_reconciliation(self) -> None:
        changed_source = _fixture("plan_drift_uncertain_20261205.md")
        preview = preview_plan_drift(self.confirmed, changed_source)

        self.assertEqual(preview.status, "uncertain")
        self.assertTrue(preview.unresolved_ambiguities)
        self.assertIn("PLAN-2", preview.affected_item_ids)
        self.assertTrue(preview.owner_reconciliation_required)
        self.assertFalse(preview.can_carry_execution_revision)

    def test_nested_task_drift_marks_execution_row_depending_on_its_parent(
        self,
    ) -> None:
        source = _fixture("plan_nested_dependency_20261205.md")
        confirmed = confirm_plan(
            source,
            map_plan(source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=self._write_source(source, "nested-plan.md"),
        )
        changed_source = source.replace(
            "Original nested task", "Changed nested task"
        )

        preview = preview_plan_drift(confirmed, changed_source)

        self.assertEqual(preview.status, "substantive")
        self.assertTrue(
            any(item.item_id == "PLAN-2" for item in preview.affected_items)
        )
        self.assertTrue(
            any(
                item.item_id == "PLAN-2" and item.change == "downstream"
                for item in preview.affected_items
            )
        )

    def test_structural_heading_drift_propagates_to_nested_and_dependent_items(
        self,
    ) -> None:
        source = _fixture("plan_nested_dependency_20261205.md")
        source_path = self._write_source(source, "structural-dependency.md")
        confirmed = confirm_plan(
            source,
            map_plan(source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=source_path,
        )
        changed_source = source.replace(
            "# Parent PLAN-1", "## Parent PLAN-1"
        )

        preview = preview_plan_drift(confirmed, changed_source)

        self.assertEqual(preview.status, "substantive")
        self.assertIn("section:PLAN-1", preview.affected_item_ids)
        self.assertIn("PLAN-2", preview.affected_item_ids)
        self.assertTrue(
            any(
                item.item_id == "PLAN-2" and item.change == "downstream"
                for item in preview.affected_items
            )
        )
        self.assertEqual(
            {
                (item.revision, item.text)
                for item in preview.evidence
                if item.field == "structure"
            },
            {
                (confirmed.source_revision, "# Parent PLAN-1"),
                (preview.current_source_revision, "## Parent PLAN-1"),
            },
        )

    def test_repeated_structural_signatures_stay_with_the_changed_source_item(
        self,
    ) -> None:
        cases = (
            (
                "# First\n\n# Second\n",
                "## First\n\n# Second\n",
                "First",
                "Second",
                "# First",
                "## First",
            ),
            (
                "# Tasks\n\n- First\n- Second\n",
                "# Tasks\n\n1. First\n- Second\n",
                "First",
                "Second",
                "- First",
                "1. First",
            ),
        )
        for index, (
            source,
            changed_source,
            changed_text,
            unchanged_text,
            before_line,
            after_line,
        ) in enumerate(cases):
            with self.subTest(index=index):
                source_path = self._write_source(
                    source, f"repeated-structure-{index}.md"
                )
                confirmed = confirm_plan(
                    source,
                    map_plan(source),
                    self.artifacts,
                    confirmed_by="owner:test",
                    source_path=source_path,
                )

                ordinary_preview = preview_plan_drift(confirmed, changed_source)
                self._assert_structural_preview_targets_changed_item(
                    ordinary_preview,
                    confirmed,
                    source,
                    changed_source,
                    changed_text,
                    unchanged_text,
                    before_line,
                    after_line,
                    expected_status="substantive",
                )

                source_path.write_bytes(changed_source.encode("utf-8"))
                with self.assertRaises(PlanReconciliationRequired) as mismatch:
                    refresh_confirmed_plan(confirmed, source, self.artifacts)
                self._assert_structural_preview_targets_changed_item(
                    mismatch.exception.preview,
                    confirmed,
                    source,
                    changed_source,
                    changed_text,
                    unchanged_text,
                    before_line,
                    after_line,
                    expected_status="uncertain",
                )

    def _assert_structural_preview_targets_changed_item(
        self,
        preview: PlanDriftPreview,
        confirmed: ConfirmedPlan,
        before_source: str,
        after_source: str,
        changed_text: str,
        unchanged_text: str,
        before_line: str,
        after_line: str,
        *,
        expected_status: str,
    ) -> None:
        """Require exact structural evidence and exclude a repeated neighbor."""

        self.assertEqual(preview.status, expected_status)
        self.assertTrue(preview.owner_reconciliation_required)
        self.assertFalse(preview.can_carry_execution_revision)
        self.assertEqual(len(preview.affected_items), 1)
        affected = preview.affected_items[0]
        self.assertEqual(affected.change, "structure_changed")
        self.assertEqual(
            affected.before.text if affected.before else affected.after.text,
            changed_text,
        )
        self.assertNotEqual(
            affected.before.text if affected.before else affected.after.text,
            unchanged_text,
        )

        expected_structures = {
            (confirmed.source_revision, before_line),
            (preview.current_source_revision, after_line),
        }
        actual_structures = {
            (item.revision, item.text)
            for item in preview.evidence
            if item.field == "structure"
        }
        self.assertEqual(actual_structures, expected_structures)

        source_by_revision = {
            confirmed.source_revision: before_source,
            preview.current_source_revision: after_source,
        }
        for evidence in preview.evidence:
            evidence_source = source_by_revision[evidence.revision]
            excerpt = evidence_source.encode("utf-8")[
                evidence.source_span.start_offset:evidence.source_span.end_offset
            ].decode("utf-8")
            self.assertEqual(evidence.text, excerpt)

    def test_heading_level_and_list_marker_changes_are_substantive(self) -> None:
        cases = (
            (
                "# Work plan\n\n- Do work.\n",
                "## Work plan\n\n- Do work.\n",
                "Work plan",
                "# Work plan",
                "## Work plan",
            ),
            (
                "# Work plan\n\n- Do work.\n",
                "# Work plan\n\n1. Do work.\n",
                "Do work.",
                "- Do work.",
                "1. Do work.",
            ),
        )
        for index, (
            source,
            changed_source,
            item_text,
            before_line,
            after_line,
        ) in enumerate(cases):
            with self.subTest(index=index):
                confirmed = confirm_plan(
                    source,
                    map_plan(source),
                    self.artifacts,
                    confirmed_by="owner:test",
                    source_path=self._write_source(source, f"structure-{index}.md"),
                )
                preview = preview_plan_drift(confirmed, changed_source)

                self.assertEqual(preview.status, "substantive")
                self.assertFalse(preview.can_carry_execution_revision)
                self.assertTrue(preview.owner_reconciliation_required)
                self.assertTrue(
                    any(
                        (
                            item.before is not None
                            and item.before.text == item_text
                        )
                        or (
                            item.after is not None
                            and item.after.text == item_text
                        )
                        for item in preview.affected_items
                    )
                )
                self.assertTrue(
                    any(
                        item.field == "structure" and item.text == before_line
                        for item in preview.evidence
                    )
                )
                self.assertTrue(
                    any(
                        item.field == "structure" and item.text == after_line
                        for item in preview.evidence
                    )
                )
                source_by_revision = {
                    confirmed.source_revision: source,
                    preview.current_source_revision: changed_source,
                }
                for evidence in preview.evidence:
                    evidence_source = source_by_revision[evidence.revision]
                    excerpt = evidence_source.encode("utf-8")[
                        evidence.source_span.start_offset:evidence.source_span.end_offset
                    ].decode("utf-8")
                    self.assertEqual(evidence.text, excerpt)

    def test_partial_prefix_update_is_distinguished_from_substantive_drift(
        self,
    ) -> None:
        first_row_end = self.source.index("| PLAN-2")
        partial_source = self.source[:first_row_end]
        preview = preview_plan_drift(self.confirmed, partial_source)

        self.assertEqual(preview.status, "partial")
        self.assertTrue(preview.owner_reconciliation_required)
        self.assertIn("PLAN-2", preview.affected_item_ids)
        self.assertFalse(preview.can_carry_execution_revision)

    def test_deleted_source_and_missing_authoritative_path_are_reported(self) -> None:
        preview = preview_plan_drift(self.confirmed, None)
        self.assertEqual(preview.status, "deleted_source")
        self.assertTrue(preview.owner_reconciliation_required)
        self.assertTrue(preview.affected_item_ids)

        missing_path = Path(self.temporary.name) / "missing-plan.md"
        missing_path.write_bytes(self.source.encode("utf-8"))
        path_confirmed = confirm_plan(
            self.source,
            map_plan(self.source),
            self.artifacts,
            confirmed_by="owner:test",
            source_path=missing_path,
        )
        missing_path.unlink()
        self.assertEqual(
            preview_plan_source_path(path_confirmed).status, "deleted_source"
        )
        with self.assertRaises(PlanReconciliationRequired) as deleted_reload:
            load_confirmed_plan(
                ArtifactStore(self.artifact_directory), path_confirmed.artifact_digest
            )
        self.assertEqual(deleted_reload.exception.preview.status, "deleted_source")

    def test_deleted_and_unreadable_previews_include_all_linked_source_evidence(
        self,
    ) -> None:
        for preview in (
            preview_plan_drift(self.confirmed, None),
            preview_plan_drift(self.confirmed, b"\xff\xfe"),
        ):
            self.assertTrue(
                {"dependency", "check", "criterion", "gate"}.issubset(
                    {item.field for item in preview.evidence}
                )
            )
            for item in preview.evidence:
                excerpt = self.source.encode("utf-8")[
                    item.source_span.start_offset:item.source_span.end_offset
                ].decode("utf-8")
                self.assertEqual(item.text, excerpt)

    def test_confirmation_rejects_path_bytes_that_do_not_match_the_mapping(self):
        source_path = Path(self.temporary.name) / "authoritative-plan.md"
        source_path.write_text(self.source + "\n", encoding="utf-8")

        with self.assertRaises(StalePlanSourceError):
            confirm_plan(
                self.source,
                map_plan(self.source),
                self.artifacts,
                confirmed_by="owner:test",
                source_path=source_path,
            )

    def test_invalid_utf8_source_is_uncertain_and_never_carried(self) -> None:
        preview = preview_plan_drift(self.confirmed, b"\xff\xfe")

        self.assertEqual(preview.status, "uncertain")
        self.assertTrue(preview.owner_reconciliation_required)
        self.source_path.write_bytes(b"\xff\xfe")
        with self.assertRaises(PlanReconciliationRequired):
            refresh_confirmed_plan(self.confirmed, b"\xff\xfe", self.artifacts)

    def test_surrogate_string_is_uncertain_and_confirmation_rejects_it(self) -> None:
        invalid_source = self.source + "\ud800"
        preview = preview_plan_drift(self.confirmed, invalid_source)

        self.assertEqual(preview.status, "uncertain")
        self.assertTrue(preview.owner_reconciliation_required)
        with self.assertRaises(PlanConfirmationError):
            confirm_plan(
                invalid_source,
                map_plan(self.source),
                self.artifacts,
                confirmed_by="owner:test",
                source_path=self.source_path,
            )


if __name__ == "__main__":
    unittest.main()
