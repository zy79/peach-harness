"""Focused coverage for source-linked Markdown plan mapping (IP-02A)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from peach.plan import map_plan


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
ACTUAL_PLAN = ROOT / "docs" / "IMPLEMENTATION_PLAN_20261203.md"


def _fixture(name: str) -> str:
    """Read a dated plan fixture as UTF-8 text."""

    return (FIXTURES / name).read_text(encoding="utf-8")


def _source_slice(source: str, start_offset: int, end_offset: int) -> str:
    """Return the original text covered by UTF-8 byte offsets."""

    return source.encode("utf-8")[start_offset:end_offset].decode("utf-8")


class PlanMappingTests(unittest.TestCase):
    """Check source order, stable links, explicit dispatch and ambiguity."""

    def test_nested_bilingual_list_items_preserve_parentage_and_source(self) -> None:
        source = _fixture("plan_mapping_nested_20261205.md")
        mapping = map_plan(source)
        repeated = map_plan(source)

        self.assertEqual(
            [item.id for item in mapping.items],
            [item.id for item in repeated.items],
        )
        tasks = [item for item in mapping.items if item.kind == "task"]
        self.assertEqual(len(tasks), 6)
        prepare = tasks[0]
        self.assertIn("Prepare the workspace / 准备工作区", prepare.text)
        self.assertEqual(tasks[1].parent_id, prepare.id)
        self.assertEqual(tasks[2].parent_id, prepare.id)
        self.assertEqual(tasks[3].parent_id, prepare.id)
        self.assertTrue(any("保留原始顺序" in item.text for item in tasks))
        self.assertTrue(
            any(gate.human_decision for item in tasks for gate in item.gates)
        )
        self.assertFalse(mapping.dispatchable_items)
        self.assertFalse(mapping.ambiguities)

        for item in tasks:
            self.assertEqual(
                _source_slice(
                    source,
                    item.source_span.start_offset,
                    item.source_span.end_offset,
                ),
                item.text,
            )
        self.assertTrue(any("fenced text" in item.text for item in mapping.items))

    def test_explicit_execution_table_maps_dependencies_checks_criteria_and_gates(
        self,
    ) -> None:
        source = _fixture("plan_mapping_table_20261205.md")
        mapping = map_plan(source)
        repeated = map_plan(source)
        steps = mapping.dispatchable_items

        self.assertEqual(
            [item.id for item in steps],
            [item.id for item in repeated.dispatchable_items],
        )
        self.assertEqual([item.source_id for item in steps], ["PLAN-1", "PLAN-2"])
        self.assertEqual([item.kind for item in steps], ["execution_step"] * 2)
        self.assertEqual(steps[0].dependencies, ())
        self.assertEqual(steps[1].dependencies[0].reference, "PLAN-1")
        self.assertEqual(steps[0].checks[0].text, "test_plan.py")
        self.assertEqual(steps[0].criteria[0].text, "Preserve source links.")
        self.assertTrue(any(gate.human_decision for gate in steps[0].gates))
        self.assertEqual(mapping.ambiguities, ())

        for item in steps:
            self.assertEqual(
                _source_slice(
                    source,
                    item.source_span.start_offset,
                    item.source_span.end_offset,
                ),
                item.text,
            )
            for linked in (*item.checks, *item.criteria):
                self.assertEqual(
                    _source_slice(
                        source,
                        linked.source_span.start_offset,
                        linked.source_span.end_offset,
                    ),
                    linked.text,
                )

    def test_ambiguous_dependency_is_reported_and_not_rewritten(self) -> None:
        mapping = map_plan(_fixture("plan_mapping_ambiguous_20261205.md"))
        second = mapping.item("PLAN-2")

        self.assertEqual(second.dependencies[0].text, "the previous task")
        self.assertTrue(second.dependencies[0].ambiguous)
        self.assertEqual(
            [item.source_id for item in mapping.dispatchable_items],
            ["PLAN-1", "PLAN-2", "PLAN-3"],
        )
        self.assertEqual(mapping.item("GUIDE-1").kind, "table_row")
        ambiguity = next(
            item for item in mapping.ambiguities if item.code == "ambiguous_dependency"
        )
        self.assertEqual(ambiguity.item_id, "PLAN-2")
        self.assertIn("does not name an explicit plan item ID", ambiguity.message)
        self.assertTrue(
            any(
                item.code == "execution_table_not_designated"
                for item in mapping.ambiguities
            )
        )
        self.assertTrue(
            any(
                item.code == "dependency_target_missing"
                and "UNKNOWN-90" in item.message
                for item in mapping.ambiguities
            )
        )

    def test_undesignated_step_table_does_not_create_sessions(self) -> None:
        source = "# Plan\n\n| Step | Depends on |\n| --- | --- |\n| PLAN-1 | None |\n"
        mapping = map_plan(source)

        self.assertEqual(mapping.dispatchable_items, ())
        self.assertEqual(mapping.item("PLAN-1").kind, "table_row")
        self.assertEqual(
            [item.code for item in mapping.ambiguities],
            ["execution_table_not_designated"],
        )

    def test_compact_table_preserves_first_character_and_escaped_pipe_spans(
        self,
    ) -> None:
        source = (
            "Execution step|Depends on|Checks|Acceptance criteria|Gates\n"
            "---|---|---|---|---\n"
            "MAP-1|None|test_map.py|Left \\| right|V-03\n"
        )
        mapping = map_plan(source)
        step = mapping.item("MAP-1")

        self.assertTrue(step.dispatchable)
        self.assertEqual(step.checks[0].text, "test_map.py")
        self.assertEqual(step.criteria[0].text, r"Left \| right")
        self.assertEqual(step.gates[0].reference, "V-03")
        for linked in (*step.checks, *step.criteria, *step.gates):
            self.assertEqual(
                _source_slice(
                    source,
                    linked.source_span.start_offset,
                    linked.source_span.end_offset,
                ),
                linked.text,
            )

    def test_gate_id_cannot_become_a_dispatch_id_and_trace_is_not_a_gate_field(
        self,
    ) -> None:
        source = (
            "Rows in the following table are the execution steps.\n\n"
            "| Step | Trace |\n| --- | --- |\n"
            "| V-03 | general trace text |\n"
        )
        mapping = map_plan(source)

        self.assertEqual(mapping.dispatchable_items, ())
        step = next(item for item in mapping.items if item.kind == "execution_step")
        self.assertIsNone(step.source_id)
        self.assertEqual(step.gates, ())
        self.assertIn(
            "execution_row_missing_id", {item.code for item in mapping.ambiguities}
        )

    def test_malformed_table_checkbox_and_alternative_dependencies_are_ambiguous(
        self,
    ) -> None:
        malformed = map_plan("| Step | Check |\n| MAP-1 | test_map.py |\n")
        self.assertIn(
            "unsupported_table_structure",
            {item.code for item in malformed.ambiguities},
        )
        self.assertFalse(malformed.dispatchable_items)

        checkbox = map_plan("- [x] PLAN-1: Implement the completed item.\n")
        self.assertIn(
            "checkbox_status_ambiguous",
            {item.code for item in checkbox.ambiguities},
        )
        self.assertFalse(checkbox.dispatchable_items)

        alternatives = map_plan(
            "| Execution step | Depends on |\n"
            "| --- | --- |\n"
            "| PLAN-1 | None |\n"
            "| PLAN-2 | PLAN-1 or PLAN-3 |\n"
            "| PLAN-3 | None |\n"
        )
        plan2 = alternatives.item("PLAN-2")
        self.assertTrue(any(dep.ambiguous for dep in plan2.dependencies))
        self.assertTrue(
            any(
                item.code == "ambiguous_dependency" for item in alternatives.ambiguities
            )
        )

    def test_actual_implementation_plan_selects_only_declared_rows_and_standalones(
        self,
    ) -> None:
        source = ACTUAL_PLAN.read_text(encoding="utf-8")
        mapping = map_plan(source)
        ordered_section = source.split("## Ordered implementation steps", 1)[1]
        standalone_ids = {"IP-08", "IP-09", "IP-18", "IP-19"}
        expected_dispatch_ids: list[str] = []
        for line in ordered_section.splitlines():
            row = re.match(r"\|\s*(IP-\d+[A-Z]?)\s*\|", line)
            if row:
                expected_dispatch_ids.append(row.group(1))
                continue
            heading = re.match(r"#{1,6}\s+(IP-\d+[A-Z]?)\b", line)
            if heading and heading.group(1) in standalone_ids:
                expected_dispatch_ids.append(heading.group(1))

        self.assertEqual(
            [item.source_id for item in mapping.dispatchable_items],
            expected_dispatch_ids,
        )
        self.assertEqual(
            {
                item.source_id
                for item in mapping.dispatchable_items
                if item.kind == "standalone_step"
            },
            standalone_ids,
        )
        milestones = [item for item in mapping.items if item.kind == "milestone"]
        self.assertIn("IP-01", {item.source_id for item in milestones})
        self.assertIn("IP-02", {item.source_id for item in milestones})
        self.assertTrue(all(not item.dispatchable for item in milestones))
        self.assertFalse(
            {item.source_id for item in milestones}
            & {item.source_id for item in mapping.dispatchable_items}
        )
        self.assertEqual(len(mapping.dispatchable_items), 48)
        self.assertFalse(mapping.ambiguities)

        standalone = {
            item.source_id: item
            for item in mapping.dispatchable_items
            if item.kind == "standalone_step"
        }
        self.assertTrue(
            any(
                dep.from_plan_start and dep.range_end == "IP-07D"
                for dep in standalone["IP-08"].dependencies
            )
        )
        self.assertTrue(
            any(
                dep.reference == "IP-11" and dep.range_end == "IP-17"
                for dep in standalone["IP-18"].dependencies
            )
        )
        self.assertTrue(
            any(
                dep.reference == "IP-01" and dep.range_end == "IP-18"
                for dep in standalone["IP-19"].dependencies
            )
        )
        self.assertIn(
            "test_dummy_e2e.py", {check.text for check in standalone["IP-08"].checks}
        )
        self.assertIn(
            "test_status_explain.py",
            {check.text for check in standalone["IP-09"].checks},
        )
        self.assertIn(
            "test_harness_conformance.py",
            {check.text for check in standalone["IP-18"].checks},
        )
        self.assertIn(
            "test_final_closure.py",
            {check.text for check in standalone["IP-19"].checks},
        )
        self.assertTrue(all(item.criteria for item in standalone.values()))
        self.assertTrue(all(item.gates for item in standalone.values()))
        for item in standalone.values():
            linked_fields = (
                *item.checks,
                *item.criteria,
                *item.dependencies,
                *item.gates,
            )
            for linked in linked_fields:
                self.assertEqual(
                    _source_slice(
                        source,
                        linked.source_span.start_offset,
                        linked.source_span.end_offset,
                    ),
                    linked.text,
                )

        execution_rows = [
            item for item in mapping.items if item.kind == "execution_step"
        ]
        self.assertEqual(len(execution_rows), 44)
        for row in execution_rows:
            self.assertTrue(row.checks, row.source_id)
            self.assertTrue(row.criteria, row.source_id)
            self.assertTrue(row.gates, row.source_id)
            for linked in (*row.checks, *row.criteria, *row.gates):
                self.assertEqual(
                    _source_slice(
                        source,
                        linked.source_span.start_offset,
                        linked.source_span.end_offset,
                    ),
                    linked.text,
                )
            for dependency in row.dependencies:
                self.assertEqual(
                    _source_slice(
                        source,
                        dependency.source_span.start_offset,
                        dependency.source_span.end_offset,
                    ),
                    dependency.text,
                )

        ip02a = mapping.item("IP-02A")
        self.assertEqual(ip02a.dependencies[0].reference, "IP-01C")
        self.assertEqual(ip02a.checks[0].text, "test_plan_mapping.py")
        self.assertTrue(any(gate.reference == "V-03" for gate in ip02a.gates))
        self.assertTrue(ip02a.criteria)
        self.assertEqual(
            _source_slice(
                source,
                ip02a.criteria[0].source_span.start_offset,
                ip02a.criteria[0].source_span.end_offset,
            ),
            ip02a.criteria[0].text,
        )

        offsets = [item.source_span.start_offset for item in mapping.items]
        self.assertEqual(offsets, sorted(offsets))
        for item in mapping.items:
            self.assertGreaterEqual(
                item.source_span.end_offset, item.source_span.start_offset
            )


if __name__ == "__main__":
    unittest.main()
