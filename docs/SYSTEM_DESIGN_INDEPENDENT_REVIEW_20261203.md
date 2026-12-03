# PEACH Independent System-Design Review

**Review date:** 2026-12-03 (Australia/Melbourne)  
**Reviewer role:** Independent system-design reviewer, separate from the design author  
**Design snapshot:** [SYSTEM_DESIGN_20261203.md](SYSTEM_DESIGN_20261203.md), Git blob
`8200306b6ce82b35e080f52a81c6b9325b0093bb` — SHA-256
`2ad1e5d25347f21167307081252c3fd8bc27b4d8bdd2ec12905acc40240d028c`

This review evaluates design quality and readiness to begin implementation
planning. It does not authorize implementation, real-project execution,
publication, unattended use, or production capability.

## Verdict

| Question | Verdict |
| --- | --- |
| Design quality | **PASS** |
| Readiness to begin implementation planning | **READY FOR IMPLEMENTATION PLANNING** |

The design is internally consistent with the A-03 requirements baseline,
owner decisions, staged validation gates, and the fixture's positive and
negative scenarios. It provides concrete contracts for plan drift, candidate
and test binding, acceptance, recovery, reviewer isolation, session identity,
publication, and retention. No new design-blocking finding was identified.

Readiness for implementation planning is distinct from authorization to
implement or claim production readiness. PBD-02 remains open as a real
launcher qualification, and the later validation, owner, release, and
qualification gates remain binding.

## Baseline and Persistence

- The approved requirements blob is
  `372d07cdc8fa803d20b8b36db569e32639934f9c`.
- Direct hashing found the working [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md),
  `HEAD:docs/PROJECT_REQUIREMENTS.md`, and commit
  `3aa40f4d4d6914215ef3788c1e21e98a660c7190` blob to match exactly.
- PBD-01 is therefore **verified closed**: commit `3aa40f4` persists the
  approved requirements blob on the normal `planning` branch history.
- The design's authority statement at §1 agrees with the verified baseline.
- The requirements and design use RC-01 through RC-16 and HD-01 through HD-14
  consistently. The still-conditional decisions are not represented as
  approvals.

The pre-existing working-tree changes were preserved. At review start,
`CHANGELOG.md` and `docs/PROJECT_CONTEXT.md` were modified and
`docs/SYSTEM_DESIGN_20261203.md` was untracked. This review changed only
`docs/SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md` and `CHANGELOG.md`.

## Evidence Reviewed

The full required input set was read: [SYSTEM_DESIGN_20261203.md](SYSTEM_DESIGN_20261203.md),
[PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md),
[HUMAN_DECISIONS.md](HUMAN_DECISIONS.md),
[REQUIREMENTS_CHANGE_LOG.md](REQUIREMENTS_CHANGE_LOG.md),
[FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md),
[FEASIBILITY_INDEPENDENT_REVIEW.md](FEASIBILITY_INDEPENDENT_REVIEW.md),
[FEASIBILITY_FINDINGS_RESOLUTION.md](FEASIBILITY_FINDINGS_RESOLUTION.md),
[REQUIREMENTS_INDEPENDENT_REVIEW.md](REQUIREMENTS_INDEPENDENT_REVIEW.md),
[TECHNICAL_VALIDATION_PLAN.md](TECHNICAL_VALIDATION_PLAN.md),
[TECHNICAL_VALIDATION_RESULTS.md](TECHNICAL_VALIDATION_RESULTS.md),
[SYSTEM_DESIGN_READINESS.md](SYSTEM_DESIGN_READINESS.md),
[PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md),
[PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), and [README.md](README.md).

The closed-loop fixture was checked through
[README.md](../tests/fixtures/closed_loop_dummy_project/README.md),
[PLAN.md](../tests/fixtures/closed_loop_dummy_project/PLAN.md), and
[E2E_SCENARIOS.md](../tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md).
Git evidence included the normal branch/HEAD and commit
`3aa40f4` for PBD-01 and the `b8c6a04` README correction for RIR-03.

## Documentary Findings

The historical IDs and verdicts below retain their original meanings. Later
closure and staged evidence do not reclassify them retroactively.

| Finding ID | Original severity | Current disposition | Evidence and source location | Affected requirement or gate | Minimum corrective action | Stage block |
| --- | --- | --- | --- | --- | --- | --- |
| PBD-01 | LOW | **CLOSED / INDEPENDENTLY VERIFIED** | Commit `3aa40f4` stores blob `372d07c`; current working file and `HEAD` are the same blob. Design [§16](SYSTEM_DESIGN_20261203.md#16-open-decisions-obligations-and-independent-review). | A-03 requirements authority | None | No design, implementation-planning, or release block |
| PBD-02 | LOW | **OPEN / ACTUAL-LAUNCHER QUALIFICATION** | V-05 is scoped PASS. Design [§10](SYSTEM_DESIGN_20261203.md#10-reviewer-isolation-and-data-boundaries) requires the exact production launcher, inherited grants, saved trust, rule lifecycle, cleanup, and fail-closed behavior. | §§8, 16 and V-05/PBD-02 | Qualify and fail closed on the actual launcher and effective configuration, initial and resumed; requalify configuration changes | Blocks production reviewer launch and claims. It does not block implementation planning |
| IR-01 | CRITICAL | **SUBSTANTIVE DEFECT RESOLVED** | [FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md) now distinguishes ordinary strict PASS from owner-only non-PASS acceptance and retains mandatory tests, criteria, and approvals. The controlling baseline is §§9 and 17 of [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md). | §§9 and 17 | Keep the controlling baseline and historical finding unchanged | V-04 behavior remains before unattended use; no design block |
| RR-01 | LOW | **DOCUMENTARY AND POLICY CORRECTION VERIFIED** | [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md) §§11 and 13 and [FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md) retain the 30-day raw-log boundary while excluding raw prompt/error-log text after expiry. Design [§11](SYSTEM_DESIGN_20261203.md#11-persistence-audit-and-retention). | §§11, 13, and 17 | Resolve the post-expiry history fields when B-03/DC-01 are triggered | No design block; fields remain under B-03/DC-01 |
| RIR-01 | LOW | **CLOSED** | A-03 now explicitly identifies blob `372d07c` as approved in [HUMAN_DECISIONS.md](HUMAN_DECISIONS.md). | A-03 baseline status | None | No block |
| RIR-02 | LOW | **SUBSTANTIVELY CLOSED** | The controlling requirements and [FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md) separate owner acceptance from PASS. | §§9 and 17 / IR-01 | Preserve the historical text and authority distinction | V-04 remains |
| RIR-03 | LOW | **DOCUMENTARY CORRECTION VERIFIED** | [README.md](README.md) now links to `docs/PROJECT_REQUIREMENTS.md` and includes Agent Arena in Inspiration. Git history shows this correction on `b8c6a04`. | §19 and documentation integrity | None | No requirements or design block |

## Design Trace and Checklist Review

### Baseline and requirements

The design maps the approved baseline across §§1–19 and RC-01–16. It preserves
the staged boundaries for the dummy first loop, PEACH self-hosting, Pi, five
Harness 1.0 qualification, optional publication, pending UIs, and later
release placement. B-03 and DC-01 remain pending and are not represented as
decisions. B-04 is consistently treated as pending release placement.

### Plan drift

The design requires a source digest, parser/source map, owner-confirmed
interpretation, source-order and dependency checks, startup/resume
rechecking, amendment preview, and explicit item-by-item applicability.

- Positive: presentation-only changes may retain the execution revision only
  under a proven meaning/granularity/order/dependency/check/classifier rule.
- Negative: unreadable sources, substantive or ambiguous changes, uncertain
  diffs, and conflicts hold progression and require reconciliation.
- Amendments suspend stale approvals, reviews, tests, handovers, and
  publication authorization before further use.

### Candidate and cumulative-test binding

The candidate contract is sufficiently concrete for planning:

- It binds base/worktree identity, manifest bytes, candidate digest, plan
  revision, evaluation, gate/check definitions, attempts, and evidence.
- A fix or human rejection creates a new evaluation even if bytes are restored.
- Test receipts bind check identity, candidate, evaluation, environment, and
  attempt.
- The required set includes the current step plus all previously accepted
  applicable checks; stale, missing, skipped, tampered, or failed receipts
  keep the step incomplete.
- A candidate/workspace/policy/source mismatch quarantines evidence.

### Strict PASS and independent disposition

The design separates:

- ordinary `accepted_pass`: valid independent zero-finding review, cumulative
  tests, criteria, and approvals;
- owner `accepted_by_owner`: explicit override or waiver of identified valid
  findings, with non-PASS status, reason, authority, evidence, and remaining
  mandatory gates; and
- finding dismissal: independent evidence review followed by a new clean
  independent review for ordinary PASS.

A coder-generated review prompt does not become control policy. Valid FAIL
requires findings, while PASS-with-findings, incomplete/contradictory
envelopes, stale candidates, timeout, and execution failure remain invalid.

### Stage boundaries and final closure

The stage table gates preparation, implementation/fix, sealing/testing,
review/disposition, acceptance, handover, and final validation. The final
stage re-runs the cumulative set regardless of the last step result and closes
the original plan items, report, and publication outcomes before plan
completion. Historical accepted steps are not replayed by default on exact
resume; drift or repair can create scoped revalidation.

### Recovery, launch, and identity

The design challenges the required recovery cases:

- launch intent and workspace locks prevent unresolved or second-controller
  admission;
- launch-gap guard, boot/PID/start-time identity, and containment records
  distinguish ownership from stale numeric PIDs;
- orphaned/detached processes require cgroup/group reconciliation rather than
  a nominally free lock or empty process group;
- lost controllers and uncertain remote effects enter reconciliation;
- exact resume verifies native full ID, account/store, checkpoint,
  worktree/revision, and effective profile/policy;
- missing or mismatched sessions require replacement or stop, with owner
  confirmation, handover, predecessor lineage, and a fresh session.

The exact production guard/cgroup handshake and Copilot user-rule lifecycle
remain implementation/requalification obligations. They are not represented as
passed evidence in this review.

### Reviewer trust and credentials

The reviewer contract uses a sealed read-only candidate view, protected
baseline/worktree/Git/control/state/credential paths, scratch boundaries,
policy inventory, untrusted repository text, and an account/model/effort
pin. PBD-02 is kept as an actual launcher qualification:

- native `--sandbox` is explicit for initial and exact resume;
- user-level rules require durable intent and before/after reconciliation;
- unknown configuration layers and inherited/saved trust do not get a
  production PASS;
- uncertain mid-attempt boundaries quarantine evidence and block further use.

This is an adequate planning contract even though PBD-02 remains open.

### Publication and retention

The publication contract is separate from step acceptance. It exposes the
candidate, pre-step state, branch, destination, outgoing range, provenance,
and prior uncommitted/mixed history; it rechecks refs before mutation and
requires reconciliation for ambiguous pushes. D-01 and V-10 remain external
approval/qualification gates.

Raw PEACH logs expire 30 days after a run ends. Active recovery information
remains available, expired reads are denied, managed raw copies are purged,
and audit digests/summaries/structured records remain. Native history and
post-expiry history fields remain governed by DC-01 and B-03.

## Milestone and Release Trace

| Boundary | Design placement |
| --- | --- |
| First closed loop | Local CLI, sequential agents, confirmed plan, independent review, manual retry/switch, and dummy project before PEACH self-hosting |
| V-11 then V-12 | Dummy closed-loop acceptance precedes a representative PEACH step in an isolated worktree |
| Pi | B-01 and V-02 precede Pi backup enablement |
| Unattended real use | V-03, V-04, V-07, V-08, V-09, applicable V-13/V-15 and POC-07/I-O evidence are retained as prerequisites |
| PBD-02 | Production launcher and resume, inherited approvals, saved trust, rule lifecycle, and fail-closed behavior remain open |
| Optional Git publication | V-10 and D-01 before feature exposure |
| 1.0 | V-16 and V-17 gate automatic fallback and five-Harness qualification |
| Pending release placement | B-04/affected-owner decisions govern Web, VS Code, Remote SSH, multi-project, and usage surfaces |

The design also keeps active quota detection post-first-loop and excludes
unverified hard spend, universal session, and exactly-once external side-effect
guarantees.

## No New Design Finding

No concrete design finding is recorded. The design's open items are explicit
evidence, qualification, owner-input, or release-placement obligations rather
than undocumented contradictions.

This is not a substitute for PBD-02 or later product evidence. The existing
IDs above are preserved rather than replaced or reinterpreted.

## Open Assumptions and Owner Inputs

- A-02: required if a future role/profile or scope change is evidenced.
- B-01: Pi account/provider/cost authorization before V-02.
- B-02: provider allowlist before real-project content leaves the host.
- B-03: post-expiry history fields.
- B-04: release placement for later surfaces.
- B-05: real PEACH plan, required checks, and judgment criteria.
- DC-01: native-harness history retention and recovery settings.
- DC-02: tolerated recovery time/data-loss objectives.
- DC-03: concrete VS Code, SSH, takeover, and attach modes.
- DC-04: usage fields and soft/hard limit semantics.
- DC-05: review convergence and supervision thresholds.
- D-01: each exact Git publication scope and destination.
- D-02: hosted/multi-user scope.
- D-03: any concrete third-party source reuse.

## Checks Performed

- Direct Git blob/hash comparison for the A-03 requirements baseline.
- Commit and branch-history check for PBD-01, including `3aa40f4`.
- README, feasibility, requirements, and resolution documentary comparison.
- Trace of RC, HD, IR, RR, RIR, PBD, V, POC, and later release gates.
- Walkthrough of plan drift and amendment.
- Walkthrough of candidate/evaluation, cumulative test, strict PASS, finding
  dismissal, owner exception, rejection, handover, and final closure.
- Walkthrough of launch gap, PID reuse, orphan/detached writer, reboot,
  exact resume, replacement, user-rule lifecycle, reviewer isolation,
  publication, and log expiry.
- Walkthrough of V-11/V-12 sequencing, Pi qualification, unattended gates,
  V-16/V-17, and pending release placement.
- Fixture plan and E2E scenario comparison.

## Evidence Limits

- No live model call or paid/provider request was made.
- No credentials or authentication material was inspected.
- No software, sandbox, authentication, or system settings were changed.
- PBD-02 remains launcher and effective-policy qualification, not a passed
  design claim.
- V-11, V-12, V-02, V-03, V-04, V-07, V-08, V-09, V-13, V-15, V-16, V-17,
  V-10, V-14, V-ATTACH, and V-REUSE were not implemented or executed.
- Physical-host power loss, storage failure, and exactly-once remote side
  effects remain outside the recorded evidence.
- The report does not create implementation authorization or assert production
  capability.
