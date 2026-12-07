# PEACH Project Context

Last updated 2026-12-07 (Australia/Melbourne)

This document is a navigation and session-handover aid. It does not replace
the approved requirements, owner decisions, validation evidence, or reviews.

On 2026-12-07 the owner added coder self-review before independent review
after each implementation or fix. RC-17, design §4 and IP-06C–E record the
amendment and its planned checks. It is not yet implemented or independently
reviewed; earlier baseline review verdicts do not cover it. Review the
amendment before treating it as independently qualified. The implementation
status notes below are historical and need reconciliation with the current
repository and review evidence before selecting the next execution step.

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
- Independent system-design review returned design quality PASS and
  READY FOR IMPLEMENTATION PLANNING, with no new design finding. The current
  design matches the reviewed SHA-256 recorded in that report.
- The approved implementation plan was independently reviewed and confirmed.
  IP-03C's fixture integration boundary now has an independent no-findings
  re-review and is ready for downstream IP-06B integration. This is fixture
  evidence only: V-09 is not passed, and product history, execution and
  qualification authorities remain unintegrated.
- IP-03C changes remain uncommitted on branch `implementation` in
  `peach/checks.py`, `tests/test_candidate_checks.py` and `CHANGELOG.md`.
  Validation passed: 7 IP-03C tests, 20 adjacent receipt tests, and 228 tests
  in the full suite with one skip.

Sources: [Feasibility review history](FEASIBILITY_INDEPENDENT_REVIEW.md),
[Requirements review](REQUIREMENTS_INDEPENDENT_REVIEW.md),
[Blocker-closure review](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md),
[Validation results](TECHNICAL_VALIDATION_RESULTS.md),
[Readiness assessment](SYSTEM_DESIGN_READINESS.md),
[System design](SYSTEM_DESIGN_20261203.md),
[Independent design review](SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md),
[Approved implementation plan](IMPLEMENTATION_PLAN_20261203.md),
[Implementation-plan independent review](IMPLEMENTATION_PLAN_INDEPENDENT_REVIEW_20261203.md).

## Next Action and Remaining Gates

The approved implementation plan is under execution. IP-04A is the next
dependency after IP-03C; it covers launch intent, permits and process ownership
using controlled fixtures. It awaits explicit authorization. IP-06B is
downstream of IP-04, IP-05 and IP-06A, so do not skip those dependencies.
The supplied 2026-12-06 independent re-review reports no actionable findings
for IP-03C and preserves the earlier cumulative-calculation-layer PASS.

The owner selected Copilot's native sandbox. V-05 passed for the tested
configuration. PBD-02 remains open for production launch and resume,
including the user-level rule lifecycle, inherited approvals, saved trust
and fail-closed behavior. The independent design review verified PBD-01
closed against commit `3aa40f4` and the approved requirements blob.

Obtain separate authorization if a proposed live request requires it. If a
role or profile must change, present the evidence and applicable A-02 decision
to the owner.

Design validation, PBD-02, Pi qualification, real-project provider and plan
approvals, unattended use, optional Git publication and 1.0 conformance
remain gated as listed in the [design validation matrix](SYSTEM_DESIGN_20261203.md#15-validation-milestone-evidence-and-mitigations).
V-11 dummy acceptance precedes V-12 self-hosting. B-03 history fields,
DC-01 native history settings and B-04 release placement remain pending.

Sources: [Validation plan](TECHNICAL_VALIDATION_PLAN.md),
[Validation results](TECHNICAL_VALIDATION_RESULTS.md),
[Owner decisions](HUMAN_DECISIONS.md),
[Independent design review](SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md),
[Approved implementation plan](IMPLEMENTATION_PLAN_20261203.md),
[Implementation-plan independent review](IMPLEMENTATION_PLAN_INDEPENDENT_REVIEW_20261203.md).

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
- `SYSTEM_DESIGN_20261203.md`: primary system-design draft and independent review prompt.
- `SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md`: design PASS, planning readiness and finding dispositions.
- `IMPLEMENTATION_PLAN_20261203.md`: approved ordered implementation slices and gates.
- `IMPLEMENTATION_PLAN_INDEPENDENT_REVIEW_20261203.md`: independent plan review and dispositions.
- `../tests/fixtures/closed_loop_dummy_project/`: future end-to-end fixture.

The approved requirements govern the feasibility report. The independent
design review verified the IR-01 substantive resolution, RR-01 documentary
and policy correction, and RIR-03 documentary correction. V-04 behavior,
B-03 history fields and DC-01 native history remain subject to their gates.
[Finding dispositions](SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md#documentary-findings).

## Working Conventions

Discuss technical guidance with the owner in Chinese; write reusable agent
prompts and technical artifacts in English. Keep primary and independent
reviewer roles separate, preserve review history and finding IDs, and escalate
material product decisions. Verify current repository and evidence before
making changeable status claims. Do not infer technical validation from review
PASS or change approved scope without the owner's decision.
