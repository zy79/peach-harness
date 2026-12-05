"""Source-linked interpretation of Markdown implementation plans.

This module extracts Markdown blocks, ordered tasks, checks, criteria,
dependencies, and gates without approving an interpretation. Only execution
rows explicitly designated by their table header or surrounding declaration,
and standalone headings named by an explicit declaration, are dispatchable.
Ambiguous inputs remain visible in :class:`PlanMapping.ambiguities`.

The mapper intentionally does not persist owner confirmation, compare plan
revisions, or preview drift; those behaviors belong to the later IP-02B slice.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, replace
from typing import Callable, Iterable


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


@dataclass(frozen=True)
class _Cell:
    """A parsed table cell and its source range."""

    text: str
    source_span: SourceSpan


@dataclass
class _Draft:
    """Mutable parser record finalized after table and heading classification."""

    item: PlanItem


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
        source_digest=hashlib.sha256(source.encode("utf-8")).hexdigest(),
        items=items,
        ambiguities=tuple(ambiguities),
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
