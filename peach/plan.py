"""Source-linked interpretation, confirmation, and drift checks for plans.

This module extracts Markdown blocks, ordered tasks, checks, criteria,
dependencies, and gates without approving an interpretation. Only execution
rows explicitly designated by their table header or surrounding declaration,
and standalone headings named by an explicit declaration, are dispatchable.
Ambiguous inputs remain visible in :class:`PlanMapping.ambiguities`.

Confirmed plans are sealed as immutable artifacts. Drift previews retain exact
before/after item links, while only a mapping whose parsed meaning is unchanged
may carry its execution revision forward without a new owner confirmation.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable, Iterable

from .artifacts import ArtifactStore


_PLAN_ID_RE = re.compile(r"\b[A-Z][A-Z0-9]*-\d+[A-Z]?(?:\.\d+)*\b")
_GATE_ID_RE = re.compile(r"\b(?:V-\d+|POC-\d+|B-\d+|PBD-\d+|A-\d+)\b")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_LIST_RE = re.compile(r"^(\s*)([-+*]|\d+[.)])\s+(.+?)\s*$")
_CHECKBOX_RE = re.compile(r"^\[([ xX])\]\s+")
_STANDALONE_FIELD_RE = re.compile(
    r"^(\s*)[-+*]\s+\*\*(?P<label>.+?)\*\*\s+[—–-]\s*(?P<value>.*)$"
)
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
_SpanFactory = Callable[..., "SourceSpan"]
_PARSER_VERSION = 2


@dataclass(frozen=True)
class SourceSpan:
    """A half-open source range using one-based lines and columns.

    ``start_offset`` and ``end_offset`` are half-open UTF-8 byte offsets into
    the original source. End lines are inclusive; the end column is exclusive.
    """

    start_line: int
    end_line: int
    start_column: int
    end_column: int
    start_offset: int
    end_offset: int


@dataclass(frozen=True)
class SourceText:
    """Text extracted from a plan together with its exact source location."""

    text: str
    source_span: SourceSpan


@dataclass(frozen=True)
class Dependency:
    """A dependency claim retained from its source, resolved or ambiguous.

    ``reference`` is populated only when the source explicitly names an item
    ID. A natural-language dependency without a recognized ID is preserved in
    ``text`` and marked ambiguous unless it clearly says there is no prior
    dependency or that execution starts at the beginning of the plan. Explicit
    ranges use ``reference`` and ``range_end``; a prefix range sets
    ``from_plan_start`` and ``range_end``.
    """

    text: str
    source_span: SourceSpan
    reference: str | None = None
    range_end: str | None = None
    from_plan_start: bool = False
    ambiguous: bool = False
    ambiguity_reason: str | None = None


@dataclass(frozen=True)
class Gate:
    """A gate reference or human decision linked to its source text."""

    text: str
    source_span: SourceSpan
    reference: str | None = None
    human_decision: bool = False


@dataclass(frozen=True)
class PlanItem:
    """One ordered source item extracted from a Markdown plan.

    ``id`` is stable for unchanged explicit IDs and content. ``source_id`` is
    the ID written in the plan, when present. A task or criterion's source
    span always points into the original input; checks and criteria retain
    narrower spans where a table or inline label makes that boundary clear.
    ``dispatchable`` is true only for explicitly designated execution rows or
    declared standalone steps.
    """

    id: str
    kind: str
    text: str
    source_span: SourceSpan
    source_id: str | None = None
    parent_id: str | None = None
    dependencies: tuple[Dependency, ...] = ()
    checks: tuple[SourceText, ...] = ()
    criteria: tuple[SourceText, ...] = ()
    gates: tuple[Gate, ...] = ()
    dispatchable: bool = False


@dataclass(frozen=True)
class Ambiguity:
    """An unsupported or uncertain interpretation that must be surfaced."""

    code: str
    message: str
    source_span: SourceSpan
    item_id: str | None = None


@dataclass(frozen=True)
class PlanMapping:
    """A source-ordered mapping proposal and its unresolved ambiguities."""

    source_digest: str
    items: tuple[PlanItem, ...]
    ambiguities: tuple[Ambiguity, ...]

    @property
    def dispatchable_items(self) -> tuple[PlanItem, ...]:
        """Return explicitly designated execution items in source order."""

        return tuple(item for item in self.items if item.dispatchable)

    def item(self, item_id: str) -> PlanItem:
        """Return one mapped item by its stable ID or raise ``KeyError``."""

        for item in self.items:
            if item.id == item_id:
                return item
        raise KeyError(item_id)


class PlanConfirmationError(ValueError):
    """A proposed plan cannot be safely confirmed for execution."""


class MissingPlanReferenceError(PlanConfirmationError):
    """A dependency names an item that is absent from the source mapping."""


class DependencyCycleError(PlanConfirmationError):
    """The mapped plan contains a dependency cycle."""


class StalePlanSourceError(PlanConfirmationError):
    """A mapping proposal no longer describes the exact source being approved."""


class PlanSourceChangedError(PlanConfirmationError):
    """The pinned plan source changed during a decision transaction."""


@dataclass(frozen=True)
class ConfirmedPlan:
    """An owner-confirmed mapping and its exact source revisions.

    ``approval_source`` and ``approval_mapping`` never change after explicit
    confirmation. ``source`` and ``mapping`` advance only for parser-proven
    presentation changes. ``execution_revision`` stays bound to the approved
    interpretation; ``source_revision`` identifies the latest observed bytes.
    ``artifact_digest`` is the durable reference required to reopen this record.
    """

    approval_source: str
    approval_mapping: PlanMapping
    source: str
    mapping: PlanMapping
    approved_source_revision: str
    source_revision: str
    execution_revision: str
    confirmed_by: str
    confirmed_at: str
    source_path: str
    presentation_revisions: tuple[str, ...]
    previous_record_digest: str | None
    artifact_digest: str


@dataclass(frozen=True)
class DriftEvidence:
    """One exact source excerpt or mapped field relevant to a drift preview."""

    revision: str
    item_id: str | None
    field: str
    text: str
    source_span: SourceSpan


@dataclass(frozen=True)
class DriftItem:
    """A directly changed item or an unchanged item affected downstream."""

    item_id: str
    change: str
    before: PlanItem | None
    after: PlanItem | None


@dataclass(frozen=True)
class PlanDriftPreview:
    """A classified source change with affected items and source evidence."""

    status: str
    previous_source_revision: str
    current_source_revision: str | None
    execution_revision: str
    can_carry_execution_revision: bool
    owner_reconciliation_required: bool
    affected_items: tuple[DriftItem, ...]
    evidence: tuple[DriftEvidence, ...]
    unresolved_ambiguities: tuple[Ambiguity, ...]
    reason: str

    @property
    def affected_item_ids(self) -> tuple[str, ...]:
        """Return affected stable mapping IDs in source order."""

        return tuple(item.item_id for item in self.affected_items)


class PlanReconciliationRequired(RuntimeError):
    """A changed plan must be reconciled by its owner before progression."""

    def __init__(self, preview: PlanDriftPreview) -> None:
        self.preview = preview
        super().__init__(
            f"Plan source requires owner reconciliation: {preview.status}"
        )


@dataclass(frozen=True)
class _Cell:
    """A parsed table cell and its source range."""

    text: str
    source_span: SourceSpan


@dataclass
class _Draft:
    """Mutable parser record finalized after table and heading classification."""

    item: PlanItem


@dataclass(frozen=True)
class _MarkdownStructure:
    """One structural Markdown token and the exact source line it occupies."""

    identity: tuple[object, ...]
    signature: tuple[object, ...]
    source_span: SourceSpan


def map_plan(source: str) -> PlanMapping:
    """Map Markdown plan structure into source-linked items.

    The parser recognizes headings, fenced code blocks, nested unordered or
    ordered lists, and pipe tables. It retains bilingual text verbatim. Table
    rows become dispatchable only when their ID column is explicitly labeled
    as an execution/dispatch field or an earlier declaration says table rows
    are execution steps. Standalone headings become dispatchable only when an
    explicit declaration names their plan IDs.

    Unsupported dependency wording and likely execution tables without an
    execution declaration are returned as ambiguities; no owner decision is
    inferred. Items are returned in source order. The source digest and spans
    describe the exact input passed to this call.

    Args:
        source: The original Markdown source as decoded text.

    Returns:
        A proposed source mapping with stable IDs and explicit ambiguities.
    """

    if not isinstance(source, str):
        raise TypeError("Plan source must be text")
    try:
        source_bytes = _encode_source(source)
    except PlanConfirmationError as error:
        raise ValueError(str(error)) from error

    lines = source.splitlines(keepends=True)
    if source and not lines:
        lines = [source]
    line_char_offsets: list[int] = []
    char_offset = 0
    for line in lines:
        line_char_offsets.append(char_offset)
        char_offset += len(line)

    def line_body(index: int) -> str:
        return lines[index].rstrip("\r\n")

    def span_for(
        line_index: int,
        start_column_zero: int,
        end_column_zero: int,
        end_line_index: int | None = None,
    ) -> SourceSpan:
        """Build a range from zero-based Python string positions."""

        final_line = line_index if end_line_index is None else end_line_index
        start_char = line_char_offsets[line_index] + start_column_zero
        end_char = line_char_offsets[final_line] + end_column_zero
        return SourceSpan(
            start_line=line_index + 1,
            end_line=final_line + 1,
            start_column=start_column_zero + 1,
            end_column=end_column_zero + 1,
            start_offset=len(source[:start_char].encode("utf-8")),
            end_offset=len(source[:end_char].encode("utf-8")),
        )

    def full_line_span(start: int, end: int) -> SourceSpan:
        return span_for(start, 0, len(line_body(end)), end)

    standalone_ids = _declared_standalone_ids(source)
    drafts: list[_Draft] = []
    ambiguities: list[Ambiguity] = []
    used_ids: dict[str, int] = {}
    heading_stack: list[tuple[int, PlanItem]] = []
    list_stack: list[tuple[int, PlanItem]] = []
    table_rows_declared = False
    table_rows_declaration_level: int | None = None
    i = 0

    def add_item(
        *,
        kind: str,
        text: str,
        source_span: SourceSpan,
        source_id: str | None = None,
        parent_id: str | None = None,
        dependencies: tuple[Dependency, ...] = (),
        checks: tuple[SourceText, ...] = (),
        criteria: tuple[SourceText, ...] = (),
        gates: tuple[Gate, ...] = (),
        dispatchable: bool = False,
    ) -> PlanItem:
        base_id = _stable_item_id(kind, text, source_id, parent_id)
        occurrence = used_ids.get(base_id, 0)
        used_ids[base_id] = occurrence + 1
        item_id = base_id if occurrence == 0 else f"{base_id}~{occurrence + 1}"
        if occurrence:
            ambiguities.append(
                Ambiguity(
                    code="duplicate_item_id",
                    message=(
                        f"Duplicate source ID or identical source item produced "
                        f"{base_id}; this occurrence is retained as {item_id}."
                    ),
                    source_span=source_span,
                    item_id=item_id,
                )
            )
            dispatchable = False
        item = PlanItem(
            id=item_id,
            kind=kind,
            text=text,
            source_span=source_span,
            source_id=source_id,
            parent_id=parent_id,
            dependencies=dependencies,
            checks=checks,
            criteria=criteria,
            gates=gates,
            dispatchable=dispatchable,
        )
        drafts.append(_Draft(item=item))
        return item

    while i < len(lines):
        body = line_body(i)
        if not body.strip():
            i += 1
            continue

        fence_match = _FENCE_RE.match(body)
        if fence_match:
            fence = fence_match.group(1)
            fence_char = fence[0]
            fence_minimum = len(fence)
            start = i
            i += 1
            closed = False
            while i < len(lines):
                closing = re.match(r"^\s{0,3}(`+|~+)\s*$", line_body(i))
                if (
                    closing
                    and closing.group(1)[0] == fence_char
                    and len(closing.group(1)) >= fence_minimum
                ):
                    i += 1
                    closed = True
                    break
                i += 1
            end_index = i - 1
            text = "".join(lines[start:i]).rstrip("\r\n")
            if end_index < start:
                end_index = start
            add_item(
                kind="context",
                text=text,
                source_span=full_line_span(start, end_index),
                parent_id=heading_stack[-1][1].id if heading_stack else None,
            )
            if not closed:
                ambiguities.append(
                    Ambiguity(
                        code="unterminated_code_fence",
                        message=(
                            "The code fence is not closed; its remaining source is "
                            "preserved as context and is not interpreted as plan structure."
                        ),
                        source_span=full_line_span(start, end_index),
                    )
                )
            list_stack.clear()
            continue

        heading_match = _HEADING_RE.match(body)
        if heading_match:
            hashes, title = heading_match.groups()
            level = len(hashes)
            if (
                table_rows_declared
                and table_rows_declaration_level is not None
                and level <= table_rows_declaration_level
            ):
                # Keep a prose declaration within its section. A later peer
                # heading begins a new scope and cannot inherit dispatch rules.
                table_rows_declared = False
                table_rows_declaration_level = None
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            list_stack.clear()
            source_id = _plan_id_in(title)
            parent_id = heading_stack[-1][1].id if heading_stack else None
            is_standalone = source_id in standalone_ids
            item = add_item(
                kind="standalone_step" if is_standalone else "heading",
                text=title,
                source_span=full_line_span(i, i),
                source_id=source_id,
                parent_id=parent_id,
                dispatchable=is_standalone,
            )
            heading_stack.append((level, item))
            i += 1
            continue

        # A table is recognized by its header and Markdown separator. We do
        # not try to recover malformed tables as execution rows.
        if (
            "|" in body
            and i + 1 < len(lines)
            and _TABLE_SEPARATOR_RE.match(line_body(i + 1))
        ):
            table_start = i
            header_cells = _table_cells(body, i, span_for)
            header_names = tuple(_normalize_header(cell.text) for cell in header_cells)
            id_column = _id_column_index(header_names)
            designated_by_header = _explicit_execution_header(header_names)
            designated = designated_by_header or (
                table_rows_declared and id_column is not None
            )
            if id_column is not None and not designated:
                ambiguities.append(
                    Ambiguity(
                        code="execution_table_not_designated",
                        message=(
                            "This table has a step or dispatch ID column, but no "
                            "explicit declaration designates its rows for execution. "
                            "Its rows are mapped as source items and are not dispatchable."
                        ),
                        source_span=full_line_span(i, i + 1),
                    )
                )
            table_parent_id = heading_stack[-1][1].id if heading_stack else None
            table_rows: list[PlanItem] = []
            i += 2
            while i < len(lines) and "|" in line_body(i):
                row_cells = _table_cells(line_body(i), i, span_for)
                if len(row_cells) != len(header_cells):
                    ambiguities.append(
                        Ambiguity(
                            code="unsupported_table_row",
                            message=(
                                "The table row has a different number of cells than "
                                "its header; cell meanings cannot be mapped safely."
                            ),
                            source_span=full_line_span(i, i),
                        )
                    )
                    add_item(
                        kind="table_row",
                        text=line_body(i).strip(),
                        source_span=full_line_span(i, i),
                        parent_id=table_parent_id,
                    )
                    i += 1
                    continue

                source_id_cell = row_cells[id_column] if id_column is not None else None
                source_id = (
                    _plan_id_in(source_id_cell.text)
                    if source_id_cell is not None
                    else None
                )
                row_kind = "execution_step" if designated else "table_row"
                row_dispatchable = designated and source_id is not None
                dependencies = _extract_dependencies(
                    _find_cells(header_names, row_cells, _is_dependency_header)
                )
                checks = _extract_checks(
                    _find_cells(header_names, row_cells, _is_check_header)
                )
                criteria = _extract_text_fields(
                    _find_cells(header_names, row_cells, _is_criterion_header)
                )
                gates = _extract_gates(
                    _find_cells(header_names, row_cells, _is_gate_header)
                )
                gates += _extract_gate_references(
                    _find_cells(header_names, row_cells, _is_trace_header)
                )
                human_gates = _extract_human_gates(row_cells)
                gates += tuple(
                    gate
                    for gate in human_gates
                    if not any(
                        existing.human_decision
                        and existing.source_span.start_offset
                        <= gate.source_span.start_offset
                        and existing.source_span.end_offset
                        >= gate.source_span.end_offset
                        for existing in gates
                    )
                )
                row_text = line_body(i).strip()
                row = add_item(
                    kind=row_kind,
                    text=row_text,
                    source_span=full_line_span(i, i),
                    source_id=source_id,
                    parent_id=table_parent_id,
                    dependencies=dependencies,
                    checks=checks,
                    criteria=criteria,
                    gates=gates,
                    dispatchable=row_dispatchable,
                )
                table_rows.append(row)
                if designated and id_column is not None and source_id is None:
                    ambiguities.append(
                        Ambiguity(
                            code="execution_row_missing_id",
                            message=(
                                "This explicitly designated execution row has no "
                                "stable plan ID, so it cannot become a session."
                            ),
                            source_span=row.source_span,
                            item_id=row.id,
                        )
                    )
                for dependency in dependencies:
                    if dependency.ambiguous:
                        ambiguities.append(
                            Ambiguity(
                                code="ambiguous_dependency",
                                message=dependency.ambiguity_reason
                                or f"Dependency wording {dependency.text!r} is ambiguous.",
                                source_span=dependency.source_span,
                                item_id=row.id,
                            )
                        )
                i += 1
            # A designated table without a recognizable ID header cannot
            # supply stable execution IDs, so it is explicitly blocked.
            if designated_by_header and id_column is None:
                ambiguities.append(
                    Ambiguity(
                        code="execution_table_missing_id_column",
                        message=(
                            "The table is designated for execution but has no "
                            "recognizable step or dispatch ID column."
                        ),
                        source_span=full_line_span(table_start, i - 1),
                    )
                )
            if designated and table_rows:
                # Parent headings with execution rows are milestones. Their
                # heading IDs remain source-linked but never become sessions.
                if table_parent_id is not None:
                    for index, draft in enumerate(drafts):
                        if (
                            draft.item.id == table_parent_id
                            and draft.item.kind == "heading"
                            and draft.item.source_id is not None
                        ):
                            drafts[index] = replace(
                                draft,
                                item=replace(draft.item, kind="milestone"),
                            )
                            break
            list_stack.clear()
            continue

        if _looks_like_malformed_table(lines, i, line_body):
            table_start = i
            while i < len(lines) and "|" in line_body(i):
                i += 1
            table_end = i - 1
            text = source[
                line_char_offsets[table_start] : line_char_offsets[table_end]
                + len(line_body(table_end))
            ]
            table_span = full_line_span(table_start, table_end)
            item = add_item(
                kind="context",
                text=text,
                source_span=table_span,
                parent_id=heading_stack[-1][1].id if heading_stack else None,
            )
            ambiguities.append(
                Ambiguity(
                    code="unsupported_table_structure",
                    message=(
                        "Pipe-delimited rows look like a Markdown table but lack a "
                        "valid header separator; their columns were not interpreted."
                    ),
                    source_span=table_span,
                    item_id=item.id,
                )
            )
            list_stack.clear()
            continue

        list_match = _LIST_RE.match(body)
        if list_match:
            indentation, _marker, content = list_match.groups()
            indent = len(indentation.expandtabs(4))
            while list_stack and list_stack[-1][0] >= indent:
                list_stack.pop()
            parent_id = (
                list_stack[-1][1].id
                if list_stack
                else (heading_stack[-1][1].id if heading_stack else None)
            )
            content_start = body.find(content, len(indentation))
            item_span = span_for(i, content_start, content_start + len(content))
            text_fields = _inline_labeled_fields(content, item_span)
            item = add_item(
                kind="task",
                text=content,
                source_span=item_span,
                parent_id=parent_id,
                dependencies=text_fields[0],
                checks=text_fields[1],
                criteria=text_fields[2],
                gates=text_fields[3],
            )
            if _CHECKBOX_RE.match(content):
                ambiguities.append(
                    Ambiguity(
                        code="checkbox_status_ambiguous",
                        message=(
                            "This task has a checkbox status marker. The marker is "
                            "preserved, but completion status is not inferred."
                        ),
                        source_span=item.source_span,
                        item_id=item.id,
                    )
                )
            list_stack.append((indent, item))
            list_task_id = _PLAN_ID_RE.match(content.lstrip())
            if (
                list_task_id is not None
                and not _GATE_ID_RE.fullmatch(list_task_id.group(0))
                and re.search(
                    r"\b(?:implement|build|add|change|fix|verify|accept|run|create|remove|update|执行|实现|修复|验证)\b",
                    content,
                    re.I,
                )
            ):
                ambiguities.append(
                    Ambiguity(
                        code="list_task_not_designated",
                        message=(
                            "This list item looks like a numbered execution task, "
                            "but the plan does not explicitly designate list items "
                            "as dispatchable sessions."
                        ),
                        source_span=item.source_span,
                        item_id=item.id,
                    )
                )
            for dependency in item.dependencies:
                if dependency.ambiguous:
                    ambiguities.append(
                        Ambiguity(
                            code="ambiguous_dependency",
                            message=dependency.ambiguity_reason
                            or f"Dependency wording {dependency.text!r} is ambiguous.",
                            source_span=dependency.source_span,
                            item_id=item.id,
                        )
                    )
            i += 1
            continue

        # Paragraphs are retained verbatim as context unless they contain an
        # explicit execution declaration, which affects later tables.
        paragraph_start = i
        paragraph_lines = [body]
        i += 1
        while i < len(lines):
            next_body = line_body(i)
            if (
                not next_body.strip()
                or _HEADING_RE.match(next_body)
                or _LIST_RE.match(next_body)
                or _FENCE_RE.match(next_body)
                or (
                    "|" in next_body
                    and i + 1 < len(lines)
                    and _TABLE_SEPARATOR_RE.match(line_body(i + 1))
                )
            ):
                break
            paragraph_lines.append(next_body)
            i += 1
        paragraph = "\n".join(paragraph_lines)
        paragraph_span = full_line_span(paragraph_start, i - 1)
        if _declares_table_execution(paragraph):
            table_rows_declared = True
            table_rows_declaration_level = heading_stack[-1][0] if heading_stack else 0
        add_item(
            kind="context",
            text=paragraph,
            source_span=paragraph_span,
            parent_id=heading_stack[-1][1].id if heading_stack else None,
        )
        if all(line.lstrip().startswith(">") for line in paragraph_lines):
            ambiguities.append(
                Ambiguity(
                    code="unsupported_blockquote_structure",
                    message=(
                        "Blockquoted Markdown is retained as context but is not "
                        "interpreted as headings, tasks, dependencies, or criteria."
                    ),
                    source_span=paragraph_span,
                )
            )
        list_stack.clear()

    # Standalone sections in this plan use bold field labels followed by an
    # em dash. Attach those source-linked fields to the standalone session item.
    drafts = _attach_standalone_fields(
        drafts, source, lines, line_char_offsets, line_body, span_for
    )

    # A declaration naming a missing standalone heading is not silently
    # discarded: it remains an actionable ambiguity for the owner.
    present_standalone_ids = {
        draft.item.source_id for draft in drafts if draft.item.kind == "standalone_step"
    }
    for standalone_id in sorted(standalone_ids - present_standalone_ids):
        declaration_span = _standalone_declaration_span(source, standalone_id, span_for)
        if declaration_span is None:
            continue
        ambiguities.append(
            Ambiguity(
                code="declared_standalone_missing",
                message=(
                    f"The plan declares {standalone_id} as a standalone execution "
                    "step but contains no matching heading."
                ),
                source_span=declaration_span,
            )
        )

    # Dependencies explicitly naming IDs are linked to the items, while a
    # missing target is surfaced without attempting cycle or order policy.
    known_source_ids = {
        draft.item.source_id for draft in drafts if draft.item.source_id is not None
    }
    for draft in drafts:
        for dependency in draft.item.dependencies:
            missing_reference = (
                dependency.reference is not None
                and dependency.reference not in known_source_ids
            )
            missing_range_end = (
                dependency.range_end is not None
                and dependency.range_end not in known_source_ids
            )
            if missing_reference or missing_range_end:
                missing_id = (
                    dependency.reference if missing_reference else dependency.range_end
                )
                ambiguities.append(
                    Ambiguity(
                        code="dependency_target_missing",
                        message=(
                            f"Dependency {missing_id} is not present as a "
                            "source ID in this mapping."
                        ),
                        source_span=dependency.source_span,
                        item_id=draft.item.id,
                    )
                )

    # Action-like headings without a child execution table or standalone
    # declaration are likely intended as steps but are not designated.
    for draft in drafts:
        if (
            draft.item.kind == "heading"
            and draft.item.source_id
            and re.search(
                r"\b(?:step|task|implement|verify|accept|执行|步骤)\b",
                draft.item.text,
                re.I,
            )
        ):
            ambiguities.append(
                Ambiguity(
                    code="heading_not_designated",
                    message=(
                        "This step-like heading is not declared as a standalone "
                        "execution step and has no designated execution table."
                    ),
                    source_span=draft.item.source_span,
                    item_id=draft.item.id,
                )
            )

    items = tuple(draft.item for draft in drafts)
    # The parser emits blocks in source order. Keep this assertion close to
    # the construction so future syntax additions cannot silently reorder them.
    if any(
        left.source_span.start_offset > right.source_span.start_offset
        for left, right in zip(items, items[1:])
    ):
        raise RuntimeError("Plan parser produced items out of source order")

    return PlanMapping(
        source_digest=_bytes_digest(source_bytes),
        items=items,
        ambiguities=tuple(ambiguities),
    )


def confirm_plan(
    source: str | bytes,
    mapping: PlanMapping,
    artifacts: ArtifactStore,
    *,
    confirmed_by: str,
    source_path: str | Path,
    confirmed_at: datetime | str | None = None,
) -> ConfirmedPlan:
    """Validate and persist an explicit owner confirmation of one source map.

    The caller must verify that ``confirmed_by`` is the authorized Owner and
    must present the exact source mapping for approval. This function rejects
    a proposal made against different bytes, unresolved ambiguity, missing
    references, dependency cycles, and dependencies that contradict source
    order. It stores both the original source and the exact serialized mapping
    in the private content-addressed artifact store, so the digest can reopen
    the approval after process restart.

    Args:
        source: Exact UTF-8 Markdown text or raw UTF-8 bytes used to create
            ``mapping``. Raw bytes preserve the original newline convention.
        mapping: The source-linked proposal reviewed by the Owner.
        artifacts: The private artifact store used for durable persistence.
        confirmed_by: Verified Owner identity for the audit record.
        source_path: Authoritative source path, stored as a canonical absolute
            path and rechecked whenever the confirmation is reopened.
        confirmed_at: Optional timezone-aware confirmation time for replay.

    Returns:
        The immutable approved record, including its artifact digest.

    Raises:
        StalePlanSourceError: If the mapping no longer describes ``source``.
        PlanConfirmationError: If the map remains ambiguous or unsafe.
    """

    if isinstance(source, bytes):
        try:
            source = source.decode("utf-8")
        except UnicodeDecodeError as error:
            raise PlanConfirmationError(
                "Plan source must contain valid UTF-8 bytes"
            ) from error
    elif not isinstance(source, str):
        raise TypeError("Plan source must be text or UTF-8 bytes")
    source_bytes = _encode_source(source)
    if not isinstance(mapping, PlanMapping):
        raise TypeError("Expected a PlanMapping")
    owner = confirmed_by.strip() if isinstance(confirmed_by, str) else ""
    if not owner:
        raise ValueError("An explicit Owner identity is required")
    fresh_mapping = map_plan(source)
    if mapping.source_digest != fresh_mapping.source_digest or mapping != fresh_mapping:
        raise StalePlanSourceError(
            "The proposed mapping does not describe the exact source being confirmed"
        )
    try:
        canonical_path = Path(source_path).resolve(strict=True)
        path_source = canonical_path.read_bytes()
    except (OSError, RuntimeError) as error:
        raise PlanConfirmationError(
            f"Authoritative plan source cannot be resolved and read: {error}"
        ) from error
    if path_source != source_bytes:
        raise StalePlanSourceError(
            "The authoritative path does not contain the source being confirmed"
        )
    _validate_dependency_graph(mapping)
    if mapping.ambiguities:
        codes = ", ".join(dict.fromkeys(item.code for item in mapping.ambiguities))
        raise PlanConfirmationError(
            f"Resolve plan mapping ambiguities before confirmation: {codes}"
        )

    timestamp = _confirmation_timestamp(confirmed_at)
    source_revision = _source_digest(source)
    initial = ConfirmedPlan(
        approval_source=source,
        approval_mapping=mapping,
        source=source,
        mapping=mapping,
        approved_source_revision=source_revision,
        source_revision=source_revision,
        execution_revision=source_revision,
        confirmed_by=owner,
        confirmed_at=timestamp,
        source_path=str(canonical_path),
        presentation_revisions=(),
        previous_record_digest=None,
        artifact_digest="",
    )
    return _persist_confirmed_plan(initial, artifacts)


def _load_confirmed_plan_record(
    artifacts: ArtifactStore, artifact_digest: str
) -> ConfirmedPlan:
    """Decode and validate the immutable confirmation record itself.

    The referenced artifact is verified by SHA-256 before parsing. Both saved
    mappings are then recomputed from their exact source strings and compared
    with the stored records, preventing a restart from trusting a mismatched
    or incomplete source map.

    Args:
        artifacts: The same private artifact store used at confirmation.
        artifact_digest: Digest returned by :func:`confirm_plan` or
            :func:`refresh_confirmed_plan`.

    Returns:
        The confirmed mapping and the latest safely carried presentation.

    Raises:
        ValueError: If the artifact or any revision metadata is inconsistent.
    """

    try:
        payload = json.loads(artifacts.read(artifact_digest).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Confirmed plan artifact is not valid UTF-8 JSON") from error
    if not isinstance(payload, dict) or payload.get("schema") != "peach-plan-1":
        raise ValueError("Unsupported confirmed plan artifact schema")
    if payload.get("parser_version") != _PARSER_VERSION:
        raise ValueError("Confirmed plan uses an unsupported parser version")

    approval_source = payload.get("approval_source")
    source = payload.get("source")
    if not isinstance(approval_source, str) or not isinstance(source, str):
        raise ValueError("Confirmed plan artifact is missing its exact source")
    try:
        _encode_source(approval_source)
        _encode_source(source)
    except PlanConfirmationError as error:
        raise ValueError("Confirmed plan source is not valid UTF-8 text") from error
    approval_mapping = map_plan(approval_source)
    mapping = map_plan(source)
    if payload.get("approval_mapping") != _mapping_payload(approval_mapping):
        raise ValueError("Stored approval mapping does not match its source")
    if payload.get("mapping") != _mapping_payload(mapping):
        raise ValueError("Stored current mapping does not match its source")
    _validate_dependency_graph(approval_mapping)
    _validate_dependency_graph(mapping)
    if approval_mapping.ambiguities or mapping.ambiguities:
        raise ValueError("Confirmed plan artifact contains unresolved ambiguity")
    if not _same_plan_meaning(
        approval_mapping, approval_source, mapping, source
    ):
        raise ValueError("Carried source changed the approved plan meaning")

    approved_revision = payload.get("approved_source_revision")
    source_revision = payload.get("source_revision")
    execution_revision = payload.get("execution_revision")
    if approved_revision != _source_digest(approval_source):
        raise ValueError("Confirmed plan approval revision does not match its source")
    if source_revision != _source_digest(source):
        raise ValueError("Confirmed plan current revision does not match its source")
    if execution_revision != approved_revision:
        raise ValueError("Confirmed plan execution revision is not its approved base")

    presentation_revisions = payload.get("presentation_revisions")
    if not isinstance(presentation_revisions, list) or any(
        not _is_sha256_digest(item) for item in presentation_revisions
    ):
        raise ValueError("Confirmed plan has invalid presentation revision history")
    if presentation_revisions:
        if presentation_revisions[-1] != source_revision:
            raise ValueError("Presentation history does not end at the current source")
    elif source_revision != approved_revision:
        raise ValueError("Changed source has no presentation carry-forward record")

    confirmed_by = payload.get("confirmed_by")
    confirmed_at = payload.get("confirmed_at")
    source_path = payload.get("source_path")
    previous_digest = payload.get("previous_record_digest")
    if not isinstance(confirmed_by, str) or not confirmed_by.strip():
        raise ValueError("Confirmed plan has no Owner identity")
    if not isinstance(confirmed_at, str) or not confirmed_at:
        raise ValueError("Confirmed plan has no confirmation timestamp")
    if _confirmation_timestamp(confirmed_at) != confirmed_at:
        raise ValueError("Confirmed plan timestamp is not in canonical UTC form")
    if (
        not isinstance(source_path, str)
        or not Path(source_path).is_absolute()
    ):
        raise ValueError("Confirmed plan source path must be absolute")
    if previous_digest is not None and not _is_sha256_digest(previous_digest):
        raise ValueError("Confirmed plan previous-record reference is invalid")

    return ConfirmedPlan(
        approval_source=approval_source,
        approval_mapping=approval_mapping,
        source=source,
        mapping=mapping,
        approved_source_revision=approved_revision,
        source_revision=source_revision,
        execution_revision=execution_revision,
        confirmed_by=confirmed_by,
        confirmed_at=confirmed_at,
        source_path=source_path,
        presentation_revisions=tuple(presentation_revisions),
        previous_record_digest=previous_digest,
        artifact_digest=artifact_digest,
    )


def load_confirmed_plan(
    artifacts: ArtifactStore, artifact_digest: str
) -> ConfirmedPlan:
    """Reopen a persisted confirmation and recheck its authoritative path.

    An unchanged path returns the stored confirmation. A formatting-only path
    change is safely carried forward and published as a new record. Substantive,
    uncertain, partial, deleted, or unreadable sources raise
    :class:`PlanReconciliationRequired` with the source-linked preview.
    """

    confirmed = _load_confirmed_plan_record(artifacts, artifact_digest)
    preview = preview_plan_source_path(confirmed)
    if preview.status == "unchanged":
        return confirmed
    if preview.status == "formatting_only" and preview.can_carry_execution_revision:
        current_source = Path(confirmed.source_path).read_bytes()
        return _carry_forward_presentation(confirmed, current_source, artifacts)
    raise PlanReconciliationRequired(preview)


def load_confirmed_plan_record(
    artifacts: ArtifactStore, artifact_digest: str
) -> ConfirmedPlan:
    """Load one immutable plan record without reconciling its source path.

    Use this only to revalidate historical evidence bound to ``artifact_digest``.
    Live execution must use :func:`load_confirmed_plan` so current source drift
    is detected and safe presentation-only updates are carried forward.
    """

    return _load_confirmed_plan_record(artifacts, artifact_digest)


@contextmanager
def lock_confirmed_plan_source(
    confirmed: ConfirmedPlan,
) -> Iterator[Callable[[], None]]:
    """Lock and repeatedly verify the exact authoritative plan source.

    The shared file lock coordinates with any cooperating plan writer. Each
    call to the yielded verifier also checks the pinned path, inode, stable
    metadata and exact confirmed source bytes, catching uncoordinated edits at
    the transaction's final validation boundary.

    Args:
        confirmed: The current immutable plan snapshot being accepted.

    Yields:
        A no-argument verifier for rechecking the pinned source before commit.

    Raises:
        PlanSourceChangedError: If the path, file identity or source bytes drift.
    """
    path = Path(confirmed.source_path)
    if _pinned_path_resolution_preview(confirmed) is not None:
        raise PlanSourceChangedError("Confirmed plan source path changed")
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
        )
    except OSError as error:
        raise PlanSourceChangedError(
            "Confirmed plan source cannot be opened for a decision"
        ) from error
    try:
        fcntl.flock(descriptor, fcntl.LOCK_SH)

        def recheck() -> None:
            """Require the pinned file to retain its exact confirmed bytes."""
            if _pinned_path_resolution_preview(confirmed) is not None:
                raise PlanSourceChangedError("Confirmed plan source path changed")
            try:
                before = os.fstat(descriptor)
                path_stat = path.lstat()
                if not stat.S_ISREG(before.st_mode):
                    raise PlanSourceChangedError(
                        "Confirmed plan source is no longer a regular file"
                    )
                content = os.pread(descriptor, before.st_size + 1, 0)
                after = os.fstat(descriptor)
                current_path = path.lstat()
            except OSError as error:
                raise PlanSourceChangedError(
                    "Confirmed plan source cannot be rechecked"
                ) from error

            def identity(value: os.stat_result) -> tuple[int, ...]:
                return (
                    value.st_dev,
                    value.st_ino,
                    value.st_size,
                    value.st_mtime_ns,
                    value.st_ctime_ns,
                )

            if (
                identity(before) != identity(after)
                or (before.st_dev, before.st_ino)
                != (path_stat.st_dev, path_stat.st_ino)
                or (before.st_dev, before.st_ino)
                != (current_path.st_dev, current_path.st_ino)
                or content != _encode_source(confirmed.source)
            ):
                raise PlanSourceChangedError(
                    "Confirmed plan source changed during a decision"
                )

        recheck()
        yield recheck
    finally:
        os.close(descriptor)


def preview_plan_drift(
    confirmed: ConfirmedPlan, current_source: str | bytes | None
) -> PlanDriftPreview:
    """Classify a new plan snapshot and show its affected source evidence.

    ``None`` means the authoritative source has been deleted. Invalid UTF-8,
    parser ambiguities, and partial byte-prefix writes are surfaced without
    interpreting them. A formatting-only result is emitted only when every
    mapped item, dependency, check, criterion, gate, source order, and retained
    context block is identical apart from source spans and the raw digest.

    Args:
        confirmed: Previously persisted and revalidated Owner confirmation.
        current_source: Current exact UTF-8 source, raw UTF-8 bytes, or ``None``
            when the authoritative source no longer exists.

    Returns:
        A preview with direct and downstream affected items and their source
        excerpts. Only ``formatting_only`` can carry the execution revision.
    """

    if current_source is None:
        return _deleted_source_preview(confirmed)
    if isinstance(current_source, bytes):
        raw = current_source
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError:
            return _unreadable_source_preview(
                confirmed,
                _bytes_digest(raw),
                "The current source is not valid UTF-8 and cannot be mapped.",
            )
    elif isinstance(current_source, str):
        source = current_source
        try:
            raw = _encode_source(source)
        except PlanConfirmationError:
            return _unreadable_source_preview(
                confirmed,
                None,
                "The current source contains text that cannot be encoded as UTF-8.",
            )
    else:
        raise TypeError("Current plan source must be text, bytes, or None")

    revision = _bytes_digest(raw)
    if revision == confirmed.source_revision:
        return PlanDriftPreview(
            status="unchanged",
            previous_source_revision=confirmed.source_revision,
            current_source_revision=revision,
            execution_revision=confirmed.execution_revision,
            can_carry_execution_revision=False,
            owner_reconciliation_required=False,
            affected_items=(),
            evidence=(),
            unresolved_ambiguities=(),
            reason="The authoritative source bytes match the current revision.",
        )

    current_mapping = map_plan(source)
    if _same_plan_meaning(
        confirmed.mapping, confirmed.source, current_mapping, source
    ):
        return PlanDriftPreview(
            status="formatting_only",
            previous_source_revision=confirmed.source_revision,
            current_source_revision=revision,
            execution_revision=confirmed.execution_revision,
            can_carry_execution_revision=True,
            owner_reconciliation_required=False,
            affected_items=(),
            evidence=(),
            unresolved_ambiguities=(),
            reason=(
                "The parsed source map is identical; only raw presentation bytes "
                "and source spans changed."
            ),
        )

    prior_raw = confirmed.source.encode("utf-8")
    direct = _direct_item_changes(
        confirmed.mapping,
        current_mapping,
        confirmed.source,
        source,
    )
    if len(raw) < len(prior_raw) and prior_raw.startswith(raw):
        status = "partial"
        reason = (
            "The current source is a strict byte prefix of the persisted source; "
            "it may be an incomplete write."
        )
    elif current_mapping.ambiguities:
        status = "uncertain"
        reason = (
            "The changed source contains parser or dependency ambiguity; an "
            "Owner must resolve its interpretation."
        )
    else:
        status = "substantive"
        reason = (
            "Mapped plan meaning, structure, order, dependencies, checks, "
            "criteria, gates, or retained context changed."
        )

    affected = _affected_items(
        confirmed.mapping,
        current_mapping,
        direct,
    )
    evidence = _drift_evidence(
        confirmed.mapping,
        current_mapping,
        affected,
        confirmed.source,
        source,
        confirmed.source_revision,
        revision,
    )
    return PlanDriftPreview(
        status=status,
        previous_source_revision=confirmed.source_revision,
        current_source_revision=revision,
        execution_revision=confirmed.execution_revision,
        can_carry_execution_revision=False,
        owner_reconciliation_required=True,
        affected_items=affected,
        evidence=evidence,
        unresolved_ambiguities=current_mapping.ambiguities,
        reason=reason,
    )


def preview_plan_source_path(confirmed: ConfirmedPlan) -> PlanDriftPreview:
    """Read the authoritative plan path and preview changes or deletion.

    A missing file is classified as deleted source. Other filesystem errors
    are returned as uncertain drift so callers hold progression for Owner
    reconciliation instead of silently treating an unreadable plan as current.
    """

    path_problem = _pinned_path_resolution_preview(confirmed)
    if path_problem is not None:
        return path_problem
    try:
        current_source = Path(confirmed.source_path).read_bytes()
    except FileNotFoundError:
        return preview_plan_drift(confirmed, None)
    except OSError as error:
        return _unreadable_source_preview(
            confirmed,
            None,
            f"The authoritative plan source cannot be read: {error}",
        )
    return preview_plan_drift(confirmed, current_source)


def refresh_confirmed_plan(
    confirmed: ConfirmedPlan,
    current_source: str | bytes | None,
    artifacts: ArtifactStore,
) -> ConfirmedPlan:
    """Carry only proven presentation drift, or stop for owner reconciliation.

    This is the startup/resume freshness guard. An unchanged source returns the
    existing confirmation. A parser-proven presentation change is sealed as a
    new immutable record with updated source spans while preserving the exact
    owner-approved execution revision. Every other change raises
    :class:`PlanReconciliationRequired` with its complete preview.
    """

    persisted = _load_confirmed_plan_record(artifacts, confirmed.artifact_digest)
    if persisted != confirmed:
        raise PlanConfirmationError(
            "The supplied confirmation does not match its persisted artifact"
        )
    preview = preview_plan_drift(confirmed, current_source)

    path_problem = _pinned_path_resolution_preview(confirmed)
    if path_problem is not None:
        raise PlanReconciliationRequired(path_problem)

    try:
        path_source = Path(confirmed.source_path).read_bytes()
    except FileNotFoundError:
        if current_source is None:
            raise PlanReconciliationRequired(preview)
        raise PlanReconciliationRequired(_deleted_source_preview(confirmed))
    except OSError as error:
        raise PlanReconciliationRequired(
            _unreadable_source_preview(
                confirmed,
                None,
                f"The authoritative plan source cannot be read: {error}",
            )
        ) from error

    if current_source is None:
        mismatch = _source_snapshot_mismatch_preview(
            confirmed,
            path_source,
            "The supplied snapshot says the source is deleted, but the "
            "pinned path exists.",
        )
        raise PlanReconciliationRequired(mismatch)
    try:
        supplied_source = (
            current_source
            if isinstance(current_source, bytes)
            else _encode_source(current_source)
        )
    except PlanConfirmationError:
        raise PlanReconciliationRequired(preview)
    if path_source != supplied_source:
        mismatch = _source_snapshot_mismatch_preview(
            confirmed,
            path_source,
            "The supplied source bytes do not match the pinned authoritative path.",
        )
        raise PlanReconciliationRequired(mismatch)

    if preview.status == "unchanged":
        return confirmed
    if preview.status != "formatting_only" or not preview.can_carry_execution_revision:
        raise PlanReconciliationRequired(preview)
    return _carry_forward_presentation(confirmed, path_source, artifacts)


def _carry_forward_presentation(
    confirmed: ConfirmedPlan,
    source_bytes: bytes,
    artifacts: ArtifactStore,
) -> ConfirmedPlan:
    """Persist an already-proven presentation-only source update."""

    try:
        source = source_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise PlanConfirmationError(
            "Presentation source must contain valid UTF-8 bytes"
        ) from error
    mapping = map_plan(source)
    if not _same_plan_meaning(confirmed.mapping, confirmed.source, mapping, source):
        raise PlanConfirmationError(
            "Cannot carry forward a presentation change that alters plan meaning"
        )
    revision = _source_digest(source)
    refreshed = replace(
        confirmed,
        source=source,
        mapping=mapping,
        source_revision=revision,
        presentation_revisions=(*confirmed.presentation_revisions, revision),
        previous_record_digest=confirmed.artifact_digest,
        artifact_digest="",
    )
    return _persist_confirmed_plan(refreshed, artifacts)


def _pinned_path_resolution_preview(
    confirmed: ConfirmedPlan,
) -> PlanDriftPreview | None:
    """Reject path components that now resolve somewhere else."""

    pinned_path = Path(confirmed.source_path)
    try:
        resolved_path = pinned_path.resolve(strict=False)
    except (OSError, RuntimeError) as error:
        return _unreadable_source_preview(
            confirmed,
            None,
            f"The pinned source path cannot be resolved: {error}",
        )
    if resolved_path != pinned_path:
        return _unreadable_source_preview(
            confirmed,
            None,
            "The pinned source path now resolves to a different filesystem path.",
        )
    return None


def _confirmation_timestamp(value: datetime | str | None) -> str:
    """Return a validated UTC timestamp for durable confirmation evidence."""

    if value is None:
        timestamp = datetime.now(UTC)
    elif isinstance(value, datetime):
        timestamp = value
    elif isinstance(value, str):
        try:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("Confirmation time must be an ISO timestamp") from error
    else:
        raise TypeError("Confirmation time must be datetime, text, or None")
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Confirmation time must include a timezone")
    return timestamp.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _source_digest(source: str) -> str:
    """Hash the exact UTF-8 representation accepted by the Markdown parser."""

    return _bytes_digest(_encode_source(source))


def _encode_source(source: str) -> bytes:
    """Encode valid Unicode plan text, converting lone surrogates explicitly."""

    try:
        return source.encode("utf-8", errors="strict")
    except UnicodeEncodeError as error:
        raise PlanConfirmationError(
            "Plan source contains text that cannot be encoded as UTF-8"
        ) from error


def _bytes_digest(source: bytes) -> str:
    """Return the lowercase SHA-256 digest of exact source bytes."""

    return hashlib.sha256(source).hexdigest()


def _mapping_payload(mapping: PlanMapping) -> dict[str, object]:
    """Convert a mapping to JSON-native data without losing source spans."""

    return json.loads(json.dumps(asdict(mapping), ensure_ascii=False))


def _mapping_semantics(mapping: PlanMapping) -> str:
    """Serialize meaning-bearing mapping fields while omitting source spans."""

    def without_spans(value: object) -> object:
        if isinstance(value, dict):
            return {
                key: without_spans(item)
                for key, item in value.items()
                if key != "source_span"
            }
        if isinstance(value, list):
            return [without_spans(item) for item in value]
        return value

    payload = _mapping_payload(mapping)
    payload.pop("source_digest")
    return json.dumps(
        without_spans(payload),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _same_plan_meaning(
    before: PlanMapping,
    before_source: str,
    after: PlanMapping,
    after_source: str,
) -> bool:
    """Compare mapped content and Markdown structure while ignoring spans."""

    return (
        _mapping_semantics(before) == _mapping_semantics(after)
        and _markdown_structure_signature(before_source)
        == _markdown_structure_signature(after_source)
    )


def _markdown_structure_signature(source: str) -> tuple[tuple[object, ...], ...]:
    """Retain heading levels and list syntax omitted from mapped item text.

    Source spans and blank-line placement are intentionally excluded. Heading
    levels, list indentation, and exact ordered/unordered markers are kept so
    a structural edit cannot be mistaken for presentation-only drift.
    Fenced content is already retained verbatim in the source mapping and is
    skipped here to avoid treating code examples as Markdown structure.
    """

    return tuple(
        token.signature for token in _markdown_structure_tokens(source)
    )


def _markdown_structure_tokens(source: str) -> tuple[_MarkdownStructure, ...]:
    """Return heading and list structure with exact full-line source spans."""

    tokens: list[_MarkdownStructure] = []
    identity_occurrences: dict[tuple[object, ...], int] = {}
    fence_character: str | None = None
    fence_minimum = 0
    byte_offset = 0

    def make_token(
        kind: str,
        content: str,
        signature: tuple[object, ...],
        span: SourceSpan,
    ) -> _MarkdownStructure:
        """Add normalized line content and occurrence to token identity."""

        base_identity = (kind, " ".join(content.split()))
        occurrence = identity_occurrences.get(base_identity, 0)
        identity_occurrences[base_identity] = occurrence + 1
        return _MarkdownStructure(
            (*base_identity, occurrence),
            signature,
            span,
        )

    for line_number, raw_line in enumerate(source.splitlines(keepends=True), 1):
        line = raw_line.rstrip("\r\n")
        line_byte_length = len(line.encode("utf-8"))
        line_span = SourceSpan(
            start_line=line_number,
            end_line=line_number,
            start_column=1,
            end_column=len(line) + 1,
            start_offset=byte_offset,
            end_offset=byte_offset + line_byte_length,
        )
        if fence_character is not None:
            closing = re.match(r"^\s{0,3}(`+|~+)\s*$", line)
            if (
                closing
                and closing.group(1)[0] == fence_character
                and len(closing.group(1)) >= fence_minimum
            ):
                fence_character = None
            byte_offset += len(raw_line.encode("utf-8"))
            continue

        fence = _FENCE_RE.match(line)
        if fence:
            fence_character = fence.group(1)[0]
            fence_minimum = len(fence.group(1))
            byte_offset += len(raw_line.encode("utf-8"))
            continue

        heading = _HEADING_RE.match(line)
        if heading:
            tokens.append(
                make_token(
                    "heading",
                    heading.group(2),
                    ("heading", len(heading.group(1))),
                    line_span,
                )
            )
            byte_offset += len(raw_line.encode("utf-8"))
            continue

        list_item = _LIST_RE.match(line)
        if list_item:
            indentation, marker, _content = list_item.groups()
            tokens.append(
                make_token(
                    "list",
                    _content,
                    ("list", len(indentation.expandtabs(4)), marker),
                    line_span,
                )
            )
        byte_offset += len(raw_line.encode("utf-8"))
    return tuple(tokens)


def _confirmed_payload(confirmed: ConfirmedPlan) -> bytes:
    """Encode all confirmation and current-revision facts canonically."""

    payload = {
        "schema": "peach-plan-1",
        "parser_version": _PARSER_VERSION,
        "approval_source": confirmed.approval_source,
        "approval_mapping": _mapping_payload(confirmed.approval_mapping),
        "source": confirmed.source,
        "mapping": _mapping_payload(confirmed.mapping),
        "approved_source_revision": confirmed.approved_source_revision,
        "source_revision": confirmed.source_revision,
        "execution_revision": confirmed.execution_revision,
        "confirmed_by": confirmed.confirmed_by,
        "confirmed_at": confirmed.confirmed_at,
        "source_path": confirmed.source_path,
        "presentation_revisions": list(confirmed.presentation_revisions),
        "previous_record_digest": confirmed.previous_record_digest,
    }
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _persist_confirmed_plan(
    confirmed: ConfirmedPlan, artifacts: ArtifactStore
) -> ConfirmedPlan:
    """Publish one immutable confirmation snapshot and attach its digest."""

    artifact_digest = artifacts.publish(_confirmed_payload(confirmed))
    return replace(confirmed, artifact_digest=artifact_digest)


def _is_sha256_digest(value: object) -> bool:
    """Return whether a value is a canonical lowercase SHA-256 digest."""

    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _source_id_index(mapping: PlanMapping) -> dict[str, PlanItem]:
    """Build the unique source-ID index used by reference validation."""

    output: dict[str, PlanItem] = {}
    for item in mapping.items:
        if item.source_id is None:
            continue
        if item.source_id in output:
            raise PlanConfirmationError(
                f"Plan source ID {item.source_id} maps to multiple items"
            )
        output[item.source_id] = item
    return output


def _milestone_dispatch_items(
    mapping: PlanMapping, milestone: PlanItem
) -> tuple[PlanItem, ...]:
    """Return dispatch rows bounded by a milestone and the next milestone."""

    next_sections = [
        item.source_span.start_offset
        for item in mapping.items
        if item.kind in {"milestone", "standalone_step"}
        and item.parent_id == milestone.parent_id
        and item.source_span.start_offset > milestone.source_span.start_offset
    ]
    end_offset = min(next_sections) if next_sections else None
    return tuple(
        item
        for item in mapping.dispatchable_items
        if item.source_span.start_offset > milestone.source_span.start_offset
        and (end_offset is None or item.source_span.start_offset < end_offset)
    )


def _dependency_targets(
    mapping: PlanMapping,
    dependency: Dependency,
    source_ids: dict[str, PlanItem],
) -> tuple[PlanItem, ...]:
    """Resolve one dependency to exact source items without guessing wording."""

    if dependency.ambiguous:
        raise PlanConfirmationError(
            dependency.ambiguity_reason or "Dependency interpretation is ambiguous"
        )
    if dependency.reference is not None and dependency.reference not in source_ids:
        raise MissingPlanReferenceError(
            f"Dependency target {dependency.reference} is missing from the mapping"
        )
    if dependency.range_end is not None and dependency.range_end not in source_ids:
        raise MissingPlanReferenceError(
            f"Dependency range end {dependency.range_end} is missing from the mapping"
        )

    def boundary(item: PlanItem, *, start: bool) -> PlanItem:
        if item.kind != "milestone":
            return item
        members = _milestone_dispatch_items(mapping, item)
        if not members:
            raise MissingPlanReferenceError(
                f"Milestone {item.source_id} has no explicitly dispatchable rows"
            )
        return members[0] if start else members[-1]

    if dependency.from_plan_start or dependency.range_end is not None:
        end_item = source_ids.get(dependency.range_end or "")
        if end_item is None:
            raise MissingPlanReferenceError(
                f"Dependency range end {dependency.range_end} is missing"
            )
        start_item = (
            None
            if dependency.from_plan_start
            else source_ids.get(dependency.reference or "")
        )
        if not dependency.from_plan_start and start_item is None:
            raise MissingPlanReferenceError(
                f"Dependency range start {dependency.reference} is missing"
            )
        start_boundary = (
            boundary(start_item, start=True) if start_item is not None else None
        )
        end_boundary = boundary(end_item, start=False)
        start_offset = (
            start_boundary.source_span.start_offset if start_boundary else 0
        )
        end_offset = end_boundary.source_span.end_offset
        if start_offset > end_offset:
            raise PlanConfirmationError(
                f"Dependency range {dependency.text!r} runs backwards in source order"
            )
        targets = tuple(
            item
            for item in mapping.dispatchable_items
            if start_offset <= item.source_span.start_offset
            and item.source_span.end_offset <= end_offset
        )
        if not targets:
            raise MissingPlanReferenceError(
                f"Dependency range {dependency.text!r} contains no dispatchable items"
            )
        return targets

    if dependency.reference is None:
        return ()
    target = source_ids[dependency.reference]
    if target.kind == "milestone":
        members = _milestone_dispatch_items(mapping, target)
        if not members:
            raise MissingPlanReferenceError(
                f"Milestone {target.source_id} has no explicitly dispatchable rows"
            )
        return (members[-1],)
    return (target,)


def _validate_dependency_graph(mapping: PlanMapping) -> None:
    """Reject missing references, cycles, ambiguity, and order contradictions."""

    source_ids = _source_id_index(mapping)
    graph: dict[str, set[str]] = {item.id: set() for item in mapping.items}
    items_by_id = {item.id: item for item in mapping.items}
    for item in mapping.items:
        for dependency in item.dependencies:
            targets = _dependency_targets(mapping, dependency, source_ids)
            for target in targets:
                graph[item.id].add(target.id)

    cycle = _find_dependency_cycle(graph)
    if cycle:
        labels = [items_by_id[item_id].source_id or item_id for item_id in cycle]
        raise DependencyCycleError(
            "Plan dependency cycle detected: " + " -> ".join(labels)
        )

    for item in mapping.items:
        for dependency in item.dependencies:
            for target in _dependency_targets(mapping, dependency, source_ids):
                if target.source_span.start_offset >= item.source_span.start_offset:
                    raise PlanConfirmationError(
                        f"Dependency {target.source_id or target.id} for "
                        f"{item.source_id or item.id} contradicts source order"
                    )


def _find_dependency_cycle(graph: dict[str, set[str]]) -> tuple[str, ...] | None:
    """Return one dependency cycle with its first node repeated, if present."""

    visiting: list[str] = []
    active: set[str] = set()
    complete: set[str] = set()

    def visit(node: str) -> tuple[str, ...] | None:
        if node in active:
            start = visiting.index(node)
            return (*visiting[start:], node)
        if node in complete:
            return None
        active.add(node)
        visiting.append(node)
        for target in sorted(graph[node]):
            cycle = visit(target)
            if cycle:
                return cycle
        visiting.pop()
        active.remove(node)
        complete.add(node)
        return None

    for node in graph:
        cycle = visit(node)
        if cycle:
            return cycle
    return None


def _direct_item_changes(
    before: PlanMapping,
    after: PlanMapping,
    before_source: str | None = None,
    after_source: str | None = None,
) -> dict[str, tuple[str, PlanItem | None, PlanItem | None]]:
    """Compare mapped items and Markdown structure for direct differences.

    Structural tokens such as heading levels and list markers are not part of
    ``PlanItem`` text. When those tokens change without changing mapped item
    semantics, link the changed source line to its owning mapped item so drift
    previews still identify the affected scope.
    """

    before_items = {item.id: item for item in before.items}
    after_items = {item.id: item for item in after.items}
    output: dict[str, tuple[str, PlanItem | None, PlanItem | None]] = {}
    for item_id in before_items.keys() | after_items.keys():
        old_item = before_items.get(item_id)
        new_item = after_items.get(item_id)
        if old_item is None:
            output[item_id] = ("added", None, new_item)
        elif new_item is None:
            output[item_id] = ("removed", old_item, None)
        elif _item_semantics(old_item) != _item_semantics(new_item):
            output[item_id] = ("changed", old_item, new_item)

    for ambiguity in after.ambiguities:
        if ambiguity.item_id is not None:
            item = after_items.get(ambiguity.item_id)
            if item is not None and ambiguity.item_id not in output:
                output[ambiguity.item_id] = (
                    "uncertain",
                    before_items.get(ambiguity.item_id),
                    item,
                )
    if before_source is not None and after_source is not None:
        structural_items = _structural_item_changes(
            before,
            after,
            before_source,
            after_source,
        )
        for item_id, (old_item, new_item) in structural_items.items():
            output.setdefault(item_id, ("structure_changed", old_item, new_item))
    return output


def _changed_structure_tokens(
    before_source: str,
    after_source: str,
) -> tuple[tuple[_MarkdownStructure, ...], tuple[_MarkdownStructure, ...]]:
    """Return structural changes aligned by source text and occurrence.

    Marker-only edits leave normalized heading or list content unchanged, so
    repeated syntax markers cannot pull a neighboring item into the change.
    When text and syntax both change on one line, equal-length replacement
    blocks are paired by position and only syntax differences are retained.
    """

    before_tokens = _markdown_structure_tokens(before_source)
    after_tokens = _markdown_structure_tokens(after_source)
    matcher = SequenceMatcher(
        None,
        [token.identity for token in before_tokens],
        [token.identity for token in after_tokens],
        autojunk=False,
    )
    changed_before: list[_MarkdownStructure] = []
    changed_after: list[_MarkdownStructure] = []
    for tag, before_start, before_end, after_start, after_end in matcher.get_opcodes():
        if tag == "equal":
            for old, new in zip(
                before_tokens[before_start:before_end],
                after_tokens[after_start:after_end],
            ):
                if old.signature != new.signature:
                    changed_before.append(old)
                    changed_after.append(new)
            continue

        old_block = before_tokens[before_start:before_end]
        new_block = after_tokens[after_start:after_end]
        paired_count = min(len(old_block), len(new_block))
        for index in range(paired_count):
            old = old_block[index]
            new = new_block[index]
            if old.signature != new.signature:
                changed_before.append(old)
                changed_after.append(new)
        changed_before.extend(old_block[paired_count:])
        changed_after.extend(new_block[paired_count:])
    return tuple(changed_before), tuple(changed_after)


def _items_on_structure_line(
    mapping: PlanMapping, line_number: int
) -> tuple[PlanItem, ...]:
    """Find mapped items whose source item or linked field uses this line."""

    matching: list[PlanItem] = []
    for item in mapping.items:
        if any(
            span.start_line <= line_number <= span.end_line
            for _field, span in _item_evidence_spans(item)
        ):
            matching.append(item)
    return tuple(matching)


def _structural_item_changes(
    before: PlanMapping,
    after: PlanMapping,
    before_source: str,
    after_source: str,
) -> dict[str, tuple[PlanItem | None, PlanItem | None]]:
    """Associate changed structural lines with their mapped source items."""

    before_items = {item.id: item for item in before.items}
    after_items = {item.id: item for item in after.items}
    changed_before, changed_after = _changed_structure_tokens(
        before_source, after_source
    )
    changed_ids = {
        item.id
        for token in changed_before
        for item in _items_on_structure_line(before, token.source_span.start_line)
    }
    changed_ids.update(
        item.id
        for token in changed_after
        for item in _items_on_structure_line(after, token.source_span.start_line)
    )
    return {
        item_id: (before_items.get(item_id), after_items.get(item_id))
        for item_id in changed_ids
    }


def _item_semantics(item: PlanItem) -> str:
    """Serialize an item without its movable source coordinates."""

    def without_spans(value: object) -> object:
        if isinstance(value, dict):
            return {
                key: without_spans(item_value)
                for key, item_value in value.items()
                if key != "source_span"
            }
        if isinstance(value, list):
            return [without_spans(item_value) for item_value in value]
        return value

    return json.dumps(
        without_spans(json.loads(json.dumps(asdict(item), ensure_ascii=False))),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _affected_items(
    before: PlanMapping,
    after: PlanMapping,
    direct: dict[str, tuple[str, PlanItem | None, PlanItem | None]],
) -> tuple[DriftItem, ...]:
    """Add downstream dependents to direct changes and keep source ordering."""

    before_items = {item.id: item for item in before.items}
    after_items = {item.id: item for item in after.items}
    affected_ids = set(direct)
    affected_keys: set[str] = set()

    for _change, old_item, new_item in direct.values():
        for mapping, item in ((before, old_item), (after, new_item)):
            if item is not None:
                affected_keys.update(_item_lineage_keys(mapping, item))

    while True:
        previous_size = (len(affected_ids), len(affected_keys))
        for mapping in (before, after):
            for item in mapping.items:
                if item.id in affected_ids:
                    continue
                targets = _impact_dependency_targets(mapping, item)
                if not targets.intersection(affected_keys) and (
                    item.parent_id not in affected_ids
                ):
                    continue
                affected_ids.add(item.id)
                affected_keys.update(_item_lineage_keys(mapping, item))
        if previous_size == (len(affected_ids), len(affected_keys)):
            break

    output: list[DriftItem] = []
    for item_id in affected_ids:
        change, old_item, new_item = direct.get(
            item_id,
            ("downstream", before_items.get(item_id), after_items.get(item_id)),
        )
        output.append(DriftItem(item_id, change, old_item, new_item))
    output.sort(
        key=lambda entry: (
            min(
                item.source_span.start_offset
                for item in (entry.before, entry.after)
                if item is not None
            ),
            entry.item_id,
        )
    )
    return tuple(output)


def _impact_dependency_targets(mapping: PlanMapping, item: PlanItem) -> set[str]:
    """Collect item and source IDs used by downstream impact traversal."""

    source_ids = {
        candidate.source_id: candidate
        for candidate in mapping.items
        if candidate.source_id is not None
    }
    targets: set[str] = set()
    for dependency in item.dependencies:
        try:
            resolved = _dependency_targets(mapping, dependency, source_ids)
        except PlanConfirmationError:
            resolved = ()
        targets.update(
            key
            for target in resolved
            for key in (target.id, target.source_id)
            if key is not None
        )
        if dependency.reference:
            targets.add(dependency.reference)
        if dependency.range_end:
            targets.add(dependency.range_end)
    return targets


def _item_lineage_keys(mapping: PlanMapping, item: PlanItem) -> set[str]:
    """Return an item ID, source ID, and every enclosing item's identity."""

    items_by_id = {candidate.id: candidate for candidate in mapping.items}
    keys: set[str] = set()
    current: PlanItem | None = item
    while current is not None:
        keys.add(current.id)
        if current.source_id is not None:
            keys.add(current.source_id)
        if current.parent_id is None:
            current = None
        else:
            keys.add(current.parent_id)
            current = items_by_id.get(current.parent_id)
    return keys


def _drift_evidence(
    before: PlanMapping,
    after: PlanMapping,
    affected: tuple[DriftItem, ...],
    before_source: str,
    after_source: str,
    before_revision: str,
    after_revision: str,
) -> tuple[DriftEvidence, ...]:
    """Collect exact excerpts and linked check/gate fields for affected items."""

    evidence: list[DriftEvidence] = []
    seen: set[tuple[str, str | None, str, str, int, int]] = set()
    for entry in affected:
        for revision, item, source in (
            (before_revision, entry.before, before_source),
            (after_revision, entry.after, after_source),
        ):
            if item is None:
                continue
            for field, span in _item_evidence_spans(item):
                text = _source_excerpt(source, span)
                key = (
                    revision,
                    item.id,
                    field,
                    text,
                    span.start_offset,
                    span.end_offset,
                )
                if key not in seen:
                    seen.add(key)
                    evidence.append(
                        DriftEvidence(revision, item.id, field, text, span)
                    )
    affected_ids = {entry.item_id for entry in affected}
    changed_before, changed_after = _changed_structure_tokens(
        before_source, after_source
    )
    for revision, mapping, source, tokens in (
        (before_revision, before, before_source, changed_before),
        (after_revision, after, after_source, changed_after),
    ):
        for token in tokens:
            text = _source_excerpt(source, token.source_span)
            for item in _items_on_structure_line(
                mapping, token.source_span.start_line
            ):
                if item.id not in affected_ids:
                    continue
                key = (
                    revision,
                    item.id,
                    "structure",
                    text,
                    token.source_span.start_offset,
                    token.source_span.end_offset,
                )
                if key not in seen:
                    seen.add(key)
                    evidence.append(
                        DriftEvidence(
                            revision,
                            item.id,
                            "structure",
                            text,
                            token.source_span,
                        )
                    )
    for ambiguity in after.ambiguities:
        evidence.append(
            DriftEvidence(
                after_revision,
                ambiguity.item_id,
                f"ambiguity:{ambiguity.code}",
                _source_excerpt(after_source, ambiguity.source_span),
                ambiguity.source_span,
            )
        )
    return tuple(evidence)


def _item_evidence_spans(
    item: PlanItem,
) -> tuple[tuple[str, SourceSpan], ...]:
    """Return the source ranges for an item and all of its linked fields."""

    spans: list[tuple[str, SourceSpan]] = [("source_item", item.source_span)]
    spans.extend(("dependency", value.source_span) for value in item.dependencies)
    spans.extend(("check", value.source_span) for value in item.checks)
    spans.extend(("criterion", value.source_span) for value in item.criteria)
    spans.extend(("gate", value.source_span) for value in item.gates)
    return tuple(spans)


def _source_excerpt(source: str, span: SourceSpan) -> str:
    """Return the exact UTF-8 source bytes covered by a half-open span."""

    return _encode_source(source)[span.start_offset:span.end_offset].decode("utf-8")


def _item_evidence(
    items: Iterable[PlanItem], source: str, revision: str
) -> tuple[DriftEvidence, ...]:
    """Return exact source excerpts for items and their linked plan fields."""

    evidence: list[DriftEvidence] = []
    for item in items:
        for field, span in _item_evidence_spans(item):
            evidence.append(
                DriftEvidence(
                    revision,
                    item.id,
                    field,
                    _source_excerpt(source, span),
                    span,
                )
            )
    return tuple(evidence)


def _deleted_source_preview(confirmed: ConfirmedPlan) -> PlanDriftPreview:
    """Build an explicit blocking preview for a missing authoritative file."""

    affected = tuple(
        DriftItem(item.id, "source_deleted", item, None)
        for item in confirmed.mapping.items
    )
    evidence = _item_evidence(
        confirmed.mapping.items,
        confirmed.source,
        confirmed.source_revision,
    )
    return PlanDriftPreview(
        status="deleted_source",
        previous_source_revision=confirmed.source_revision,
        current_source_revision=None,
        execution_revision=confirmed.execution_revision,
        can_carry_execution_revision=False,
        owner_reconciliation_required=True,
        affected_items=affected,
        evidence=evidence,
        unresolved_ambiguities=(),
        reason="The authoritative plan source is missing or was deleted.",
    )


def _unreadable_source_preview(
    confirmed: ConfirmedPlan, revision: str | None, reason: str
) -> PlanDriftPreview:
    """Build a blocking uncertain preview when current bytes cannot be mapped."""

    affected = tuple(
        DriftItem(item.id, "uncertain", item, None)
        for item in confirmed.mapping.items
    )
    evidence = _item_evidence(
        confirmed.mapping.items,
        confirmed.source,
        confirmed.source_revision,
    )
    return PlanDriftPreview(
        status="uncertain",
        previous_source_revision=confirmed.source_revision,
        current_source_revision=revision,
        execution_revision=confirmed.execution_revision,
        can_carry_execution_revision=False,
        owner_reconciliation_required=True,
        affected_items=affected,
        evidence=evidence,
        unresolved_ambiguities=(),
        reason=reason,
    )


def _source_snapshot_mismatch_preview(
    confirmed: ConfirmedPlan, current_bytes: bytes, reason: str
) -> PlanDriftPreview:
    """Show a blocking preview when caller bytes differ from the pinned path."""

    try:
        current_source = current_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return _unreadable_source_preview(
            confirmed,
            _bytes_digest(current_bytes),
            reason,
        )

    current_mapping = map_plan(current_source)
    direct = _direct_item_changes(
        confirmed.mapping,
        current_mapping,
        confirmed.source,
        current_source,
    )
    if not direct:
        for item in (*confirmed.mapping.items, *current_mapping.items):
            direct.setdefault(
                item.id,
                (
                    "snapshot_mismatch",
                    next(
                        (old for old in confirmed.mapping.items if old.id == item.id),
                        None,
                    ),
                    next(
                        (new for new in current_mapping.items if new.id == item.id),
                        None,
                    ),
                ),
            )
    affected = _affected_items(confirmed.mapping, current_mapping, direct)
    revision = _bytes_digest(current_bytes)
    evidence = _drift_evidence(
        confirmed.mapping,
        current_mapping,
        affected,
        confirmed.source,
        current_source,
        confirmed.source_revision,
        revision,
    )
    return PlanDriftPreview(
        status="uncertain",
        previous_source_revision=confirmed.source_revision,
        current_source_revision=revision,
        execution_revision=confirmed.execution_revision,
        can_carry_execution_revision=False,
        owner_reconciliation_required=True,
        affected_items=affected,
        evidence=evidence,
        unresolved_ambiguities=current_mapping.ambiguities,
        reason=reason,
    )


def _stable_item_id(
    kind: str, text: str, source_id: str | None, parent_id: str | None
) -> str:
    """Return the source ID or a deterministic content-derived fallback."""

    if source_id is not None:
        if kind == "heading":
            return f"section:{source_id}"
        return source_id
    normalized = " ".join(text.split())
    seed = f"{kind}\0{parent_id or ''}\0{normalized}".encode("utf-8")
    return f"item-{hashlib.sha256(seed).hexdigest()[:16]}"


def _declared_standalone_ids(source: str) -> set[str]:
    """Read only explicit standalone-step declarations from plan prose."""

    ids: set[str] = set()
    phrase = re.compile(
        r"\bare\s+stand(?:alone|[- ]alone)\s+execution\s+steps?\b", re.I
    )
    for match in phrase.finditer(source):
        sentence_start = (
            max(
                source.rfind(".", 0, match.start()),
                source.rfind("\n", 0, match.start()),
            )
            + 1
        )
        ids.update(
            item_id
            for item_id in _PLAN_ID_RE.findall(source[sentence_start : match.start()])
            if not _GATE_ID_RE.fullmatch(item_id)
        )
    for match in re.finditer(
        r"\bstand(?:alone|[- ]alone)\s+execution\s+steps?\s*[:\-]\s*([^\n.]+)",
        source,
        re.I,
    ):
        ids.update(
            item_id
            for item_id in _PLAN_ID_RE.findall(match.group(1))
            if not _GATE_ID_RE.fullmatch(item_id)
        )
    return ids


def _standalone_declaration_span(
    source: str, item_id: str, span_for: _SpanFactory
) -> SourceSpan | None:
    """Find the source line that explicitly declared a standalone ID."""

    declaration_phrases = (
        re.compile(r"\bare\s+stand(?:alone|[- ]alone)\s+execution\s+steps?\b", re.I),
        re.compile(r"\bstand(?:alone|[- ]alone)\s+execution\s+steps?\s*[:\-]", re.I),
    )
    for line_index, line in enumerate(source.splitlines(keepends=True)):
        body = line.rstrip("\r\n")
        if item_id in _plan_ids_in(body) and any(
            phrase.search(body) for phrase in declaration_phrases
        ):
            return span_for(line_index, 0, len(body))
    return None


def _attach_standalone_fields(
    drafts: list[_Draft],
    source: str,
    lines: list[str],
    line_char_offsets: list[int],
    line_body: Callable[[int], str],
    span_for: _SpanFactory,
) -> list[_Draft]:
    """Attach explicitly labeled section fields to declared standalone steps.

    The approved PEACH plan expresses standalone-step metadata as bold list
    labels followed by an em dash. Wrapped continuation lines are retained as
    part of the same source-linked field; unrelated prose is not interpreted.
    """

    for draft_index, draft in enumerate(drafts):
        item = draft.item
        if item.kind != "standalone_step":
            continue
        heading_line = item.source_span.start_line - 1
        heading_match = _HEADING_RE.match(line_body(heading_line))
        if heading_match is None:
            continue
        heading_level = len(heading_match.group(1))
        section_end = heading_line + 1
        while section_end < len(lines):
            next_heading = _HEADING_RE.match(line_body(section_end))
            if next_heading and len(next_heading.group(1)) <= heading_level:
                break
            section_end += 1

        fields: list[tuple[str, _Cell]] = []
        line_index = heading_line + 1
        while line_index < section_end:
            body = line_body(line_index)
            match = _STANDALONE_FIELD_RE.match(body)
            if match is None:
                line_index += 1
                continue

            bullet_indent = len(match.group(1).expandtabs(4))
            last_line = line_index
            continuation = line_index + 1
            while continuation < section_end:
                next_body = line_body(continuation)
                if not next_body.strip() or _HEADING_RE.match(next_body):
                    break
                next_list = _LIST_RE.match(next_body)
                if next_list:
                    break
                next_indent = len(next_body) - len(next_body.lstrip(" \t"))
                if next_indent <= bullet_indent:
                    break
                last_line = continuation
                continuation += 1

            value_start = match.start("value")
            value_end = len(line_body(last_line))
            char_start = line_char_offsets[line_index] + value_start
            char_end = line_char_offsets[last_line] + value_end
            value = source[char_start:char_end]
            if value.strip():
                fields.append(
                    (
                        _normalize_header(match.group("label")),
                        _Cell(
                            text=value,
                            source_span=span_for(
                                line_index, value_start, value_end, last_line
                            ),
                        ),
                    )
                )
            line_index = last_line + 1

        dependency_cells = tuple(
            cell
            for label, cell in fields
            if re.search(r"depend|prerequisite|依赖|前置", label, re.I)
        )
        check_cells = tuple(
            cell
            for label, cell in fields
            if re.search(r"check|test|测试|检查|验证", label, re.I)
        )
        criterion_cells = tuple(
            cell
            for label, cell in fields
            if re.search(r"acceptance|criterion|criteria|验收|标准", label, re.I)
        )
        gate_cells = tuple(
            cell
            for label, cell in fields
            if re.search(r"gate|human|owner|approval|门禁|人工|审批", label, re.I)
        )
        trace_cells = tuple(cell for label, cell in fields if _is_trace_header(label))

        dependencies = _extract_dependencies(dependency_cells)
        checks = _extract_checks(check_cells)
        criteria = _extract_text_fields(criterion_cells)
        gates = _extract_gates(gate_cells)
        gates += _extract_gate_references(trace_cells)
        human_cells = (*gate_cells, *criterion_cells)
        human_gates = _extract_human_gates(human_cells)
        gates += tuple(
            gate
            for gate in human_gates
            if not any(
                existing.human_decision
                and existing.source_span.start_offset <= gate.source_span.start_offset
                and existing.source_span.end_offset >= gate.source_span.end_offset
                for existing in gates
            )
        )

        drafts[draft_index] = replace(
            draft,
            item=replace(
                item,
                dependencies=dependencies,
                checks=checks,
                criteria=criteria,
                gates=gates,
            ),
        )
    return drafts


def _declares_table_execution(text: str) -> bool:
    """Return whether prose clearly assigns execution meaning to table rows."""

    return bool(
        re.search(
            r"\b(?:table\s+rows|rows\s+in\s+(?:the\s+)?(?:following\s+)?table)"
            r"\s+(?:are|represent|define)\s+(?:the\s+)?(?:plan\s+)?execution\s+steps?\b",
            text,
            re.I,
        )
    )


def _normalize_header(text: str) -> str:
    """Normalize Markdown formatting and bilingual labels for field matching."""

    clean = re.sub(r"[*_`~]", "", text).strip().casefold()
    return re.sub(r"\s+", " ", clean)


def _plan_ids_in(text: str) -> tuple[str, ...]:
    """Return plan IDs while excluding validation and approval gate IDs."""

    return tuple(
        match.group(0)
        for match in _PLAN_ID_RE.finditer(text)
        if not _GATE_ID_RE.fullmatch(match.group(0))
    )


def _plan_id_in(text: str) -> str | None:
    """Return the first explicit plan item ID, excluding gate identifiers."""

    return next(iter(_plan_ids_in(text)), None)


def _looks_like_malformed_table(
    lines: list[str], line_index: int, line_body: Callable[[int], str]
) -> bool:
    """Identify likely pipe-table blocks whose separator row is invalid."""

    body = line_body(line_index)
    if "|" not in body or _LIST_RE.match(body):
        return False
    if body.lstrip().startswith("|") or body.rstrip().endswith("|"):
        return True
    return bool(
        line_index + 1 < len(lines)
        and line_body(line_index + 1).strip()
        and "|" in line_body(line_index + 1)
    )


def _id_column_index(headers: tuple[str, ...]) -> int | None:
    """Find a clearly labeled item ID column, avoiding broad labels like Steps."""

    accepted = {
        "step",
        "step id",
        "execution step",
        "execution step id",
        "dispatch",
        "dispatch id",
        "id",
        "步骤",
        "步骤 id",
        "执行步骤",
        "执行步骤 id",
        "任务 id",
    }
    for index, header in enumerate(headers):
        if header in accepted:
            return index
    return None


def _explicit_execution_header(headers: tuple[str, ...]) -> bool:
    """Recognize a header that itself explicitly marks rows as executable."""

    return any(
        header
        in {
            "execution step",
            "execution step id",
            "dispatch",
            "dispatch id",
            "执行步骤",
            "执行步骤 id",
        }
        for header in headers
    )


def _table_cells(
    body: str, line_index: int, span_for: _SpanFactory
) -> tuple[_Cell, ...]:
    """Split one pipe-table line while preserving exact escaped cell text."""

    delimiters: list[int] = []
    in_code = False
    escaped = False
    tick_count = 0
    index = 0
    while index < len(body):
        char = body[index]
        if escaped:
            escaped = False
            index += 1
            continue
        if char == "\\":
            escaped = True
            index += 1
            continue
        if char == "`":
            end = index
            while end < len(body) and body[end] == "`":
                end += 1
            count = end - index
            if not in_code:
                in_code = True
                tick_count = count
            elif count == tick_count:
                in_code = False
                tick_count = 0
            index = end
            continue
        if char == "|" and not in_code:
            delimiters.append(index)
        index += 1

    nonspace_positions = [
        index for index, char in enumerate(body) if not char.isspace()
    ]
    has_outer_left = bool(nonspace_positions and body[nonspace_positions[0]] == "|")
    has_outer_right = bool(nonspace_positions and body[nonspace_positions[-1]] == "|")
    left_boundary = nonspace_positions[0] if has_outer_left else -1
    right_boundary = nonspace_positions[-1] if has_outer_right else len(body)
    inner_delimiters = [
        position for position in delimiters if left_boundary < position < right_boundary
    ]
    boundaries = [left_boundary, *inner_delimiters, right_boundary]
    cells: list[_Cell] = []
    for left, right in zip(boundaries, boundaries[1:]):
        start = left + 1
        end = right
        while start < end and body[start].isspace():
            start += 1
        while end > start and body[end - 1].isspace():
            end -= 1
        cells.append(
            _Cell(
                text=body[start:end],
                source_span=span_for(line_index, start, end),
            )
        )
    return tuple(cells)


def _find_cells(
    headers: tuple[str, ...],
    cells: tuple[_Cell, ...],
    predicate: Callable[[str], bool],
) -> tuple[_Cell, ...]:
    """Return non-empty cells whose header matches a field predicate."""

    return tuple(
        cell
        for header, cell in zip(headers, cells, strict=True)
        if predicate(header) and cell.text.strip()
    )


def _is_dependency_header(header: str) -> bool:
    return bool(re.search(r"depend|prerequisite|前置|依赖", header, re.I))


def _is_check_header(header: str) -> bool:
    return bool(re.search(r"check|test|验证|测试|检查", header, re.I))


def _is_criterion_header(header: str) -> bool:
    return bool(re.search(r"acceptance|criterion|criteria|验收|标准", header, re.I))


def _is_gate_header(header: str) -> bool:
    return bool(
        re.search(
            r"gate|human|approval|authorization|门禁|人工|审批|授权", header, re.I
        )
    )


def _is_trace_header(header: str) -> bool:
    """Identify traceability columns separately from gate definitions."""

    return header in {"trace", "traceability", "依据", "追溯", "需求与设计依据"}


def _extract_dependencies(cells: Iterable[_Cell]) -> tuple[Dependency, ...]:
    """Extract explicit IDs while retaining unsupported dependency wording."""

    output: list[Dependency] = []
    for cell in cells:
        matches = tuple(
            match
            for match in _PLAN_ID_RE.finditer(cell.text)
            if not _GATE_ID_RE.fullmatch(match.group(0))
        )
        prefix_range = re.search(
            r"\b(?:all|every)\s+(?:executable\s+)?(?:steps?|items?)\s+through\s+"
            r"([A-Z][A-Z0-9]*-\d+[A-Z]?(?:\.\d+)*)\b",
            cell.text,
            re.I,
        )
        if prefix_range:
            output.append(
                Dependency(
                    text=cell.text,
                    source_span=cell.source_span,
                    range_end=prefix_range.group(1),
                    from_plan_start=True,
                )
            )
            continue
        has_alternative = any(
            re.search(
                r"\b(?:either|or)\b|或者|或",
                cell.text[left.end() : right.start()],
                re.I,
            )
            for left, right in zip(matches, matches[1:])
        )
        if matches:
            index = 0
            while index < len(matches):
                match = matches[index]
                following = matches[index + 1] if index + 1 < len(matches) else None
                between = (
                    cell.text[match.end() : following.start()]
                    if following is not None
                    else ""
                )
                is_range = following is not None and bool(
                    re.search(
                        r"\bthrough\b|\bto\b|\s[-–—]\s|至|到",
                        between,
                        re.I,
                    )
                )
                if is_range:
                    end = following.end()
                    output.append(
                        Dependency(
                            text=cell.text[match.start() : end],
                            source_span=_relative_span(
                                cell.text,
                                match.start(),
                                end,
                                cell.source_span,
                            ),
                            reference=match.group(0),
                            range_end=following.group(0),
                        )
                    )
                    index += 2
                    continue
                output.append(
                    Dependency(
                        text=match.group(0),
                        source_span=_relative_span(
                            cell.text,
                            match.start(),
                            match.end(),
                            cell.source_span,
                        ),
                        reference=match.group(0),
                    )
                )
                index += 1
            if has_alternative:
                output.append(
                    Dependency(
                        text=cell.text,
                        source_span=cell.source_span,
                        ambiguous=True,
                        ambiguity_reason=(
                            "The dependency field presents alternative targets; "
                            "the plan does not say whether one or both are required."
                        ),
                    )
                )
        elif not _is_no_dependency(cell.text):
            output.append(
                Dependency(
                    text=cell.text,
                    source_span=cell.source_span,
                    ambiguous=True,
                    ambiguity_reason=(
                        f"Dependency wording {cell.text!r} does not name an explicit "
                        "plan item ID."
                    ),
                )
            )
    return tuple(output)


def _is_no_dependency(text: str) -> bool:
    normalized = " ".join(text.casefold().split()).strip(" .:;—–-")
    return normalized in {
        "",
        "none",
        "n/a",
        "no dependency",
        "start",
        "start of plan",
        "start of the plan",
        "start of the confirmed plan",
        "从计划开始",
        "无",
        "无依赖",
    }


def _extract_checks(cells: Iterable[_Cell]) -> tuple[SourceText, ...]:
    """Link named test files or explicit check cells to source locations."""

    output: list[SourceText] = []
    for cell in cells:
        matches = tuple(re.finditer(r"\btest_[A-Za-z0-9_]+\.py\b", cell.text))
        if matches:
            for match in matches:
                output.append(_subtext(cell, match.start(), match.end()))
        else:
            output.append(SourceText(cell.text, cell.source_span))
    return tuple(output)


def _extract_text_fields(cells: Iterable[_Cell]) -> tuple[SourceText, ...]:
    """Retain non-empty table fields as source-linked text values."""

    return tuple(SourceText(cell.text, cell.source_span) for cell in cells)


def _extract_gates(cells: Iterable[_Cell]) -> tuple[Gate, ...]:
    """Extract validation gate IDs and explicit owner-decision statements."""

    output: list[Gate] = []
    for cell in cells:
        references = tuple(_GATE_ID_RE.finditer(cell.text))
        for match in references:
            output.append(
                Gate(
                    text=match.group(0),
                    source_span=_subtext(cell, match.start(), match.end()).source_span,
                    reference=match.group(0),
                )
            )
        if re.search(
            r"owner|human|approval|authorization|人工|审批|授权", cell.text, re.I
        ):
            output.append(
                Gate(
                    text=cell.text,
                    source_span=cell.source_span,
                    human_decision=True,
                )
            )
        elif not references:
            output.append(Gate(text=cell.text, source_span=cell.source_span))
    return tuple(output)


def _extract_gate_references(cells: Iterable[_Cell]) -> tuple[Gate, ...]:
    """Extract only gate IDs from trace columns, ignoring other trace text."""

    output: list[Gate] = []
    for cell in cells:
        for match in _GATE_ID_RE.finditer(cell.text):
            linked = _subtext(cell, match.start(), match.end())
            output.append(Gate(linked.text, linked.source_span, reference=linked.text))
    return tuple(output)


def _extract_human_gates(cells: Iterable[_Cell]) -> tuple[Gate, ...]:
    """Find explicit owner/human approval language outside gate columns."""

    output: list[Gate] = []
    pattern = re.compile(
        r"[^.;\n]*(?:owner\s+(?:approv\w*|confirm\w*|authoriz\w*)|"
        r"human\s+(?:gate|approval|decision)|人工(?:门禁|审批|决定))[^.;\n]*",
        re.I,
    )
    for cell in cells:
        for match in pattern.finditer(cell.text):
            start = match.start()
            end = match.end()
            while start < end and cell.text[start].isspace():
                start += 1
            while end > start and cell.text[end - 1].isspace():
                end -= 1
            if start < end:
                linked = _subtext(cell, start, end)
                gate = Gate(linked.text, linked.source_span, human_decision=True)
                if not any(
                    existing.source_span == gate.source_span for existing in output
                ):
                    output.append(gate)
    return tuple(output)


def _subtext(cell: _Cell, start: int, end: int) -> SourceText:
    """Create a narrower source-linked value within a table cell."""

    value = cell.text[start:end]
    return SourceText(value, _relative_span(cell.text, start, end, cell.source_span))


def _relative_span(
    text: str, start: int, end: int, base_span: SourceSpan
) -> SourceSpan:
    """Map character offsets in exact source text to UTF-8 source positions."""

    def locate(offset: int) -> tuple[int, int, int]:
        prefix = text[:offset]
        line_delta = prefix.count("\n")
        last_newline = prefix.rfind("\n")
        if last_newline < 0:
            column = base_span.start_column + len(prefix)
        else:
            column = len(prefix[last_newline + 1 :]) + 1
        byte_offset = base_span.start_offset + len(prefix.encode("utf-8"))
        return base_span.start_line + line_delta, column, byte_offset

    start_line, start_column, start_byte = locate(start)
    end_line, end_column, end_byte = locate(end)
    return SourceSpan(
        start_line=start_line,
        end_line=end_line,
        start_column=start_column,
        end_column=end_column,
        start_offset=start_byte,
        end_offset=end_byte,
    )


def _inline_labeled_fields(
    text: str, source_span: SourceSpan
) -> tuple[
    tuple[Dependency, ...],
    tuple[SourceText, ...],
    tuple[SourceText, ...],
    tuple[Gate, ...],
]:
    """Read explicit inline labels from a list item without guessing roles."""

    dependencies: list[Dependency] = []
    checks: list[SourceText] = []
    criteria: list[SourceText] = []
    gates: list[Gate] = []
    labels = re.finditer(
        r"(?i)(?:^|[.;]\s*)(depends on|dependency|check|test|acceptance(?: criteria)?|criterion|gate|owner approval)\s*:\s*",
        text,
    )
    matches = tuple(labels)
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        value_start = match.end()
        value_end = end
        while value_end > value_start and text[value_end - 1] in ".; ":
            value_end -= 1
        value = text[value_start:value_end]
        span = SourceSpan(
            start_line=source_span.start_line,
            end_line=source_span.end_line,
            start_column=source_span.start_column + value_start,
            end_column=source_span.start_column + value_end,
            start_offset=source_span.start_offset
            + len(text[:value_start].encode("utf-8")),
            end_offset=source_span.start_offset + len(text[:value_end].encode("utf-8")),
        )
        label = match.group(1).casefold()
        if label in {"depends on", "dependency"}:
            dependencies.extend(_extract_dependencies((_Cell(value, span),)))
        elif label in {"check", "test"}:
            checks.extend(_extract_checks((_Cell(value, span),)))
        elif label.startswith("acceptance") or label == "criterion":
            criteria.append(SourceText(value, span))
        else:
            gates.append(Gate(value, span, human_decision="owner" in label))
    return tuple(dependencies), tuple(checks), tuple(criteria), tuple(gates)
