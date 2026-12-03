# PEACH Project Context

Last reconstructed: 2026-12-03 (Australia/Melbourne)

This document is a navigation and session-handover aid. It does not replace
the approved requirements, owner decisions, validation evidence, or reviews.

## Project

PEACH (Plan Execution and Agent Cross-review Harness) is an independent,
open-source, plan-driven orchestration project for coding agents. Its core
workflow combines implementation, independent cross-agent review, iterative
fixes, human decisions, session handover, monitoring, and resumable execution.

## Requirements and Scope

The owner approved `PROJECT_REQUIREMENTS.md` §§1–19 under A-03. The approved
Git blob is `372d07cdc8fa803d20b8b36db569e32639934f9c`.

The first milestone is a sequential CLI closed loop using qualified primary
profiles: validate it on the dummy project, then use PEACH on its own
confirmed plan in an isolated worktree. Pi requires separate qualification
before use as a fallback. Five qualified harnesses and preauthorized automatic
fallback remain 1.0 gates. Web, VS Code, Remote SSH, multi-project execution,
and usage reporting remain requirements with release placement still pending.

Ordinary PASS requires a valid independent zero-finding review and all required
tests against the current candidate. Only the owner may authorize a recorded
non-PASS acceptance; mandatory tests, criteria, and approvals still apply.

Sources: [Requirements](PROJECT_REQUIREMENTS.md),
[Owner decisions](HUMAN_DECISIONS.md),
[Requirements change log](REQUIREMENTS_CHANGE_LOG.md).

## Current Stage and Reviews

- Feasibility independent review, Round 2: quality PASS; project
  GO WITH CONDITIONS.
- Requirements independent review: quality PASS; its design-readiness verdict
  was NOT READY FOR SYSTEM DESIGN.
- A-03 subsequently approved the requirements baseline.
- V-01, V-05, and V-06 are recorded PASS. The independent blocker-closure
  review returned evidence PASS and READY FOR SYSTEM DESIGN, within its
  recorded evidence scope.
- No system design was found in the repository at the time of this update.

Sources: [Feasibility review history](FEASIBILITY_INDEPENDENT_REVIEW.md),
[Requirements review](REQUIREMENTS_INDEPENDENT_REVIEW.md),
[Blocker-closure review](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md),
[Validation results](TECHNICAL_VALIDATION_RESULTS.md),
[Readiness assessment](SYSTEM_DESIGN_READINESS.md).

## Next Action and Remaining Gates

Proceed to system design and independent design review. The owner selected
Copilot's native sandbox; V-05 passed for the tested configuration. PBD-02
remains open until the actual production reviewer launcher and applicable
inherited approvals and saved trust are verified, with explicit sandbox use
and fail-closed handling. PBD-01's approved requirements blob was persisted
in commit `3aa40f4` and awaits independent verification. Neither finding
blocks system design.

Obtain separate authorization if a proposed live request requires it. If a
role or profile must change, present the evidence and applicable A-02 decision
to the owner.

Pi qualification, real-project provider and plan approvals, unattended-use
validation, optional Git publication, and 1.0 gates remain subject to their
own triggers. See the validation plan and decision register for details.

Sources: [Validation plan](TECHNICAL_VALIDATION_PLAN.md),
[Validation results](TECHNICAL_VALIDATION_RESULTS.md),
[Owner decisions](HUMAN_DECISIONS.md).

## Document Index

- `PROJECT_REQUIREMENTS.md`: approved product requirements.
- `HUMAN_DECISIONS.md`: approved and pending owner decisions.
- `REQUIREMENTS_CHANGE_LOG.md`: requirements traceability.
- `FEASIBILITY_REVIEW.md`: feasibility research and reference projects.
- `FEASIBILITY_INDEPENDENT_REVIEW.md`: review rounds and findings.
- `FEASIBILITY_FINDINGS_RESOLUTION.md`: finding dispositions.
- `REQUIREMENTS_INDEPENDENT_REVIEW.md`: independent requirements review.
- `PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md`: blocker closure review.
- `TECHNICAL_VALIDATION_PLAN.md`: validation gates and acceptance criteria.
- `TECHNICAL_VALIDATION_RESULTS.md`: recorded experiments and limits.
- `SYSTEM_DESIGN_READINESS.md`: current readiness assessment.
- `../tests/fixtures/closed_loop_dummy_project/`: future end-to-end fixture.

The approved requirements govern the feasibility report. The IR-01/RR-01
wording was corrected after the independent review; see the readiness
assessment for the pending B-03 and DC-01 history decisions.

## Working Conventions

Discuss technical guidance with the owner in Chinese; write reusable agent
prompts and technical artifacts in English. Keep primary and independent
reviewer roles separate, preserve review history and finding IDs, and escalate
material product decisions. Verify current repository and evidence before
making changeable status claims. Do not infer technical validation from review
PASS or change approved scope without the owner's decision.
