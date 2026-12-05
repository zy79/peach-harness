# PEACH Requirements Independent Review

**Review date:** 3 December 2026 (Australia/Melbourne)

**Review scope:** Refined requirements, human decisions, feasibility evidence,
requirement changes, technical validation, and system-design readiness. This
review does not design or implement PEACH and does not execute validation
experiments.

The original requirements baseline is Git blob
`2dada6c7fde720d0c09e5a8e4c1fc167722b868b`. The reviewed refined working-tree
candidate is blob `372d07cdc8fa803d20b8b36db569e32639934f9c`.

## 1. Executive Summary

All requested evidence documents are present and were read in full.

The refined requirements accurately translate the 14 approved human decisions
and the modified A-01 run authorization. The original requirements were also
compared directly with the refined working-tree diff; the review did not rely
only on the requirement change log. The 16 logged requirement changes account
for all material edits in the candidate requirements document.

The defining PEACH workflow remains intact:

- confirmed Markdown plan execution;
- ordered step and phase processing;
- independent coding and review roles across harnesses;
- strict per-step review, test, and approval gates;
- iterative repair and re-review;
- same-step coding-session continuity with a controlled fresh-session
  alternative;
- fresh coding sessions for subsequent steps;
- context handover;
- persistent state and recovery;
- manual or authorized fallback;
- human intervention and auditable owner-only non-PASS acceptance;
- real-time observability;
- workspace protection and independent worktree defaults; and
- extensible harness and workflow contracts.

No approved decision was found to be omitted or incorrectly incorporated.
No rejected or pending recommendation was promoted into the product scope.
No existing core requirement was permanently removed. Deferred release
allocation, especially B-04, remains explicitly pending and does not remove
the underlying requirements.

The requirements are sufficiently clear and testable for a requirements
baseline. The principal remaining defects are low-severity authority and
cross-document presentation issues, not defects in the product behavior or
the technical feasibility conclusion.

Requirements quality and system-design readiness are different questions.
The requirements content can receive a **PASS** while the project remains
**NOT READY FOR SYSTEM DESIGN** because:

1. A-03, the owner approval of the complete requirements candidate, remains
   pending;
2. V-01, V-05, and V-06 have not produced pre-design evidence; and
3. the residual IR-01 sentence in the feasibility report has not been edited,
   although the refined requirements already state the correct rule.

## 2. Independent Review Verdict

### A. Requirements Quality Verdict

**PASS**

The approved decisions are reflected correctly. The material requirement
changes are authorized and traceable. The core objectives are preserved.
The requirements distinguish PEACH guarantees, harness-dependent
capabilities, best-effort behavior, external dependencies, and human
intervention. Known limitations and technical uncertainties are recorded as
validation items rather than converted into universal guarantees.

The PASS applies to the reviewed candidate's technical content. It is not
the owner approval required by A-03 and does not make the uncommitted
candidate the approved repository baseline.

### B. System Design Readiness Verdict

**NOT READY FOR SYSTEM DESIGN**

Mandatory prerequisites:

1. Close A-03 by approving a clearly identified requirements candidate,
   including its status and blob/version.
2. Pass V-01, V-05, and V-06 on the intended Ubuntu host, or obtain a
   supported A-02 disposition for a changed profile, role, or scope.
3. Resolve or explicitly supersede the one stale IR-01 sentence before
   treating the feasibility report as the design authority. The refined
   requirements must be cited as controlling during the interim.

V-02 is mandatory before PEACH relies on Pi as a backup, but it does not
block design of a primary-qualified Codex/Copilot path. V-03, V-04, V-07,
V-08, POC-07/I-O, V-09, V-13, and V-15 may proceed during design or
implementation and must close before unattended real work.

## 3. Review Methodology

The review used the following controls:

1. Read all nine required documents, including the README, in full.
2. Verified that no listed input document was missing.
3. Identified the original requirements blob from Git history.
4. Computed the refined candidate blob.
5. Compared the candidate requirements directly against
   `HEAD:docs/PROJECT_REQUIREMENTS.md`, independently of the change log.
6. Mapped every HD-01 through HD-14 decision and A-01 authorization to the
   candidate requirements, change log, or validation plan.
7. Checked all 16 RC entries against the actual diff.
8. Rechecked the refined text against Round 2 feasibility findings R2.2
   through R2.10.
9. Audited the validation matrix for assumptions, stages, failure behavior,
   authorization, prerequisites, and blocking scope.
10. Distinguished requirements quality, formal approval status, technical
    evidence, design-stage work, implementation-stage validation, and
    release gates.

No live model turn, paid request, permission probe, recovery experiment, or
product end-to-end run was executed. Git comparison and Markdown inspection
were the only validation activities performed.

## 4. Human Decision Traceability Audit

All 14 HD decisions are traceable to explicit candidate requirement wording.
A-01 is correctly recorded in the run-specific validation authorization
rather than generalized into an unrestricted product entitlement.

| Decision ID | Approved Decision | Affected Requirements | Verification Status | Remaining Issues |
| --- | --- | --- | --- | --- |
| HD-01 | Only the Owner may override an automated judgment or exempt a valid finding; record a non-PASS human acceptance | Sections 6, 8, 9, and 17 | VERIFIED | V-04 exercises the state transitions |
| HD-02 | A fresh independent review adjudicates alleged false positives; unresolved disputes go to the Owner | Sections 8, 9, and 17 | VERIFIED | V-04 behavior remains pending |
| HD-03 | Re-run required tests for the current and all previously accepted steps on every candidate | Sections 6 and 17 | VERIFIED | V-09 negative regression remains pending |
| HD-04 | Qualify three harnesses first; require all five named harnesses for 1.0 | Section 3 and scope table | VERIFIED | V-17 remains a 1.0 gate |
| HD-05 | First loop uses manual switching; 1.0 requires preauthorized automatic switching | Sections 10 and 16 and scope table | VERIFIED | V-16 remains a 1.0 gate |
| HD-06 | Same-agent retry remains human-directed through 1.0 | Sections 10 and 16 | VERIFIED | No unauthorized automatic retry is introduced |
| HD-07 | Use `deepseek/deepseek-flash` as Pi's first qualification target | Section 4 | VERIFIED | B-01 and V-02 remain required before use |
| HD-08 | Any extra-cost validation requires explicit account, provider, and maximum expense authorization | Section 16 and V-01/V-02 | VERIFIED | A-01 grants only the specified subscription-inclusive trials |
| HD-09 | Use an independent worktree by default; publication remains separately authorized | Sections 11 and 16 and scope table | VERIFIED | V-06 and V-10 remain pending |
| HD-10 | Use an Owner-approved provider list per project, including fallback providers | Sections 3 and 10 | VERIFIED | B-02 is run/project-specific |
| HD-11 | Retain PEACH raw logs for 30 days after a run; retain acceptance and audit records afterward | Sections 11 and 13 | VERIFIED | B-03/DC-01 specify later view and native-history details |
| HD-12 | If exact resume is unavailable, show work and findings and require Owner authorization before a new session | Sections 7 and 9 | VERIFIED | V-08 remains pending |
| HD-13 | Pause for substantive or ambiguous plan changes; formatting-only changes may continue when clearly classified | Section 5 | VERIFIED | V-03 remains pending |
| HD-14 | Owner confirms evidence for criteria that cannot be automated; executable required tests still pass | Sections 6 and 17 | VERIFIED | B-05 supplies the real plan criteria per project |
| A-01 | Permit one minimum synthetic request per local Codex and Copilot subscription, with zero authorized extra cost | V-01 prerequisites | VERIFIED | Account, entitlement, quota, and billing evidence are still open |

No approved human decision is missing. No rejected recommendation was
incorporated. A-02, A-03, B-01 through B-05, DC-01 through DC-05, and D-01
through D-03 remain pending or conditional and are not represented as
approved decisions in the candidate requirements.

The B-04 wording is safe as written: Web, VS Code, Remote SSH, multi-project
execution, and related release placement are labeled as unscheduled after the
first loop, while the underlying requirements remain in force. A-03 should
confirm that this classification is provisional and not a permanent removal.

## 5. Requirement Change Audit

The original requirements were independently compared with the candidate.
The 16 RC entries cover all material hunks in the 69-line requirements diff.
No material candidate change is absent from the change log.

| Change ID | Affected Requirement | Independent Classification | Verification Note |
| --- | --- | --- | --- |
| RC-01 | Section 3 | VERIFIED | Three-harness qualification, five-harness 1.0, and provider authorization accurately reflect HD-04/HD-10 |
| RC-02 | Section 4 | VERIFIED | The selected Pi model is recorded as a qualification target, not as proven capability |
| RC-03 | Section 5 | VERIFIED | Source-linked plan confirmation and drift pause behavior accurately reflect HD-13 |
| RC-04 | Section 6 | VERIFIED | PASS, human acceptance, cumulative tests, and sequential process exit are correctly distinguished |
| RC-05 | Sections 7 and 9 | VERIFIED | Exact resume remains the normal path; unavailable sessions use Owner-confirmed complete handover |
| RC-06 | Section 9 | VERIFIED | Human response recovery is aligned with the Section 7 fallback path |
| RC-07 | Section 8 | VERIFIED | Strict ordinary PASS, false-positive review, and read-only qualification are correctly recorded |
| RC-08 | Sections 9 and 17 | VERIFIED | Owner-only, non-PASS override/exemption preserves the original alternative completion path |
| RC-09 | Section 10 | VERIFIED | Manual first-loop fallback and 1.0 automatic switching are not conflated |
| RC-10 | Sections 11, 13, and 17 | VERIFIED | Worktree default and 30-day raw-log retention have direct decision traceability |
| RC-11 | Section 13 | VERIFIED | Raw prompt/error history is bounded by retention while audit records remain traceable |
| RC-12 | Section 16 | VERIFIED | Human-directed same-agent retry is preserved through 1.0 |
| RC-13 | Section 16 | VERIFIED | Optional publish remains post-completion, separately authorized, and non-determinative of acceptance |
| RC-14 | Sections 12 and 16 | VERIFIED | Expense authorization, quota error reporting, and deferred active detection are kept separate |
| RC-15 | Section 17 | VERIFIED | Candidate-bound review/test evidence, strict PASS, non-PASS acceptance, and cumulative tests are consistent |
| RC-16 | Scope statement | VERIFIED | MVP, 1.0, optional, deferred, and long-term boundaries preserve the original requirements |

The change log correctly distinguishes:

- approved policy from recommendations;
- run-specific authorization from reusable product policy;
- first-loop behavior from 1.0 conformance;
- design-time accommodation from immediate feature delivery;
- ordinary PASS from owner-authorized human acceptance; and
- technical validation from requirements approval.

## 6. Core Requirement Preservation

| Core Objective | Status | Independent Assessment |
| --- | --- | --- |
| Markdown implementation plan execution | PRESERVED | Source plan remains authoritative and heterogeneous Markdown is accepted through confirmed mapping |
| Multi-step and phase-based execution | PRESERVED | Phase/step/sub-step detection, order, dependencies, and plan-level progression remain required |
| Multi-harness orchestration | PRESERVED | Five named harnesses and future adapters remain in scope |
| Independent coding and review configuration | PRESERVED | Harness, provider, model, effort, and backups remain role-configurable |
| Per-step implementation and review gates | PRESERVED | Every step requires independent review and applicable gates |
| Iterative review and repair | PRESERVED | Valid findings require repair and a fresh review; convergence limits remain required |
| Same-step coding-session continuity | PRESERVED | Fix and handover remain on the original coder session when exact resume is available |
| Fresh coding sessions for later steps | PRESERVED | Each implementation step uses a new coder session |
| Context handover | PRESERVED | Requirements, state, findings, decisions, and handover content continue across steps |
| Human intervention | PRESERVED | Approval, rejection, choice, input, escalation, takeover, and override remain native |
| Persistent state and resumable execution | PRESERVED | Progress, sessions, findings, pending requests, recovery, and drift handling remain required |
| Agent fallback | PRESERVED | Manual fallback is required initially; preauthorized automatic fallback is retained for 1.0 |
| Real-time observability | PRESERVED | Required status, streams, artifacts, tests, findings, and failure reporting remain core |
| Workspace safety and isolation | STRENGTHENED | Independent worktree is the default; reviewer write boundaries and duplicate-writer prevention remain required |
| Extensibility | PRESERVED | New harnesses, providers, roles, workflows, and prompt policies remain accommodated |

No core capability is made optional. Release staging changes when some
capabilities must be delivered, not whether they remain part of PEACH.

## 7. Requirements Quality Assessment

| Quality Dimension | Assessment | Evidence and Qualification |
| --- | --- | --- |
| Correctness | PASS | Refined statements match the approved decisions and final Round 2 feasibility conclusions |
| Completeness | PASS | All defining workflow, safety, recovery, human, observability, and extensibility concerns are represented |
| Clarity | PASS | Ordinary PASS, human acceptance, fallback, retry, worktree, retention, and release gates are distinguished |
| Internal consistency | PASS | The candidate requirements do not contain a material contradiction |
| Testability | PASS | Section 17 and the validation plan provide observable pass/fail boundaries for policy and evidence |
| Traceability | PASS | HD decisions, RC changes, feasibility references, and validation IDs are linked |
| Technical feasibility | PASS WITH CONSTRAINTS | Unsupported universal guarantees are excluded or converted into qualified behavior |
| Implementation independence | PASS | Most statements define behavior and evidence; the original Python/backend direction remains a project constraint |
| Scope boundaries | PASS | MVP, 1.0, optional, deferred, and long-term items are explicit |

Ambiguities remain but are appropriately placed:

- Exact per-harness machine interfaces, schemas, and permission controls are
  implementation and qualification details.
- A numerical real-time latency objective is not specified; the validation
  plan tests I/O behavior, backpressure, quiet periods, and disconnects.
- The definition of candidate identity is deliberately behavior-level in the
  requirements. V-03, V-04, V-08, and V-15 verify stale candidate, plan,
  permission, and approval handling without prematurely selecting a storage
  or hashing mechanism.
- Delivery of an effective handover is constrained by explicit content and
  recovery behavior; any digest or acknowledgment mechanism belongs to
  system design and should be covered by V-08/V-11.
- Single-operator role terminology should be treated consistently in design,
  but the local-only threat model and Owner-only exception rule are clear
  enough for this baseline.

No material missing failure behavior was found. Ambiguous, failed, timed out,
stale, unavailable, or partial execution is required to stop or pause rather
than advance.

## 8. MVP and Release Scope Assessment

The MVP preserves the defining end-to-end PEACH workflow rather than a reduced
unrelated orchestrator:

1. Confirm a source-linked plan.
2. Start a fresh coder for a step.
3. Implement, test, and produce review evidence.
4. Run an independent review.
5. Repair and repeat until strict ordinary PASS or authorized human
   acceptance.
6. Apply mandatory cumulative tests and human approvals.
7. Persist acceptance, findings, and handover.
8. Start a fresh coder for the next step.
9. Complete the plan and produce final validation evidence.

Essential release boundaries are internally consistent:

| Boundary | Assessment |
| --- | --- |
| First end-to-end closed loop | CLI-first, one agent at a time, qualified primary roles, persistent state, strict gates, manual recovery/switching |
| Pi backup | Qualified independently before use; does not block the primary closed loop |
| 1.0 | All five harnesses must meet declared role contracts and automatic fallback must pass V-16 |
| Optional Git publish | COULD HAVE; completion is independent of commit/push |
| Active quota detection and usage views | Active detection is post-first-loop; usage display remains conditional and version-qualified |
| Web, VS Code, Remote SSH, native attach, and multi-project | Original requirements remain in force; exact release allocation remains subject to B-04/DC-03 |
| Future roles and workflows | Architecturally accommodated without being required in the first loop |

No unauthorized scope expansion or reduction was identified. The A-03 approval
should explicitly retain the B-04 qualification so `DEFERRED` is not later
read as permanent exclusion.

## 9. Feasibility Alignment

The refined requirements align with the final **GO WITH CONDITIONS**
conclusion. They do not reintroduce arbitrary Markdown interpretation,
universal model availability, universal subscription reuse, universal session
durability, unconditional correctness, hard currency ceilings, or exactly-once
external effects.

### Feasibility condition status

| Condition ID | Original Condition | Current Status | Supporting Evidence | Remaining Action | Blocks System Design |
| --- | --- | --- | --- | --- | --- |
| R2-C1 | Correct IR-01/RR-01 before using the feasibility report as design authority | PARTIALLY SATISFIED | Current requirements state the corrected non-PASS acceptance and 30-day history boundary | Remove the one stale IR-01 sentence in the feasibility report or explicitly mark that report text superseded | No, if the approved requirements are identified as controlling |
| R2-C2 | Apply 14 owner decisions and close run-specific inputs | PARTIALLY SATISFIED | HD-01 through HD-14 are mapped; A-01 is bounded to subscription-inclusive synthetic requests | A-03 approval; B-02/DC-01 and relevant project inputs when triggered | Yes for A-03; no for later run-specific inputs |
| R2-C3 | Establish V-01, V-05, and V-06 evidence or an approved disposition | UNSATISFIED | Plans exist but no target-host runtime evidence exists | Pass the three validations or use A-02 to approve a role/scope disposition | Yes |
| R2-C4 | Complete V-02 before relying on Pi | UNSATISFIED | Pi model target and control-plane evidence exist; live role evidence does not | Complete B-01 and V-02 | Yes for Pi use only |
| R2-C5 | Close applicable unattended-use controls | UNSATISFIED | V-03/V-04/V-07/V-08/V-09/V-13/V-15 and POC-07/I-O are specified | Complete applicable behavior evidence before unattended real work | No for architecture; yes before unattended use |
| R2-C6 | Retain V-16 and V-17 as 1.0 gates | PARTIALLY SATISFIED | Requirements and scope retain five harnesses and automatic fallback | Execute V-16 and V-17 before claiming 1.0 | No for design; yes for 1.0 |

## 10. Technical Validation Plan Assessment

The validation plan covers all material outstanding assumptions. Its pre-design
classification is appropriately limited to V-01, V-05, and V-06. V-02 is a
role gate, not a general design gate. The plan does not require a product
implementation to validate contracts that can be tested independently, and it
correctly defers V-11/V-12 to implementation milestones.

### Validation disposition

| Validation ID | Current Priority | Independent Assessment | Required Stage | Blocks System Design |
| --- | --- | --- | --- | --- |
| V-01 | P0 | Necessary; live effective model/effort, account, and billing evidence cannot be replaced by configuration or history | Before system design | Yes |
| V-05 | P0 | Necessary; actual reviewer launch/resume isolation must survive inherited trust and tools | Before system design | Yes |
| V-06 | P0 | Necessary; duplicate-writer, orphan, PID-reuse, and recovery boundaries affect the core design contract | Before system design | Yes |
| V-02 | P0, backup role | Necessary before enabling Pi; not a prerequisite for a different qualified primary path | Implementation / before Pi use | No, except Pi dependence |
| V-03 | P0 | Correct scope and fixtures for plan semantics, drift, and stale evidence | System design | No |
| V-04 | P0 | Correctly covers PASS, false positives, invalid verdicts, exceptions, and convergence | System design | No |
| V-07 | P0 | Correctly proves visible stop-and-reconcile behavior without hidden retry/switch | System design | No |
| V-08 | P0 | Correctly verifies exact resume, candidate identity, and permission parity | System design / before unattended use | No |
| V-09 | P0 | Necessary negative cumulative-regression gate | Implementation / before unattended use | No |
| POC-07/I-O | P0, selected modes | Correct scope for streams, cancellation, backpressure, and reconnect behavior | System design / selected interface qualification | No |
| V-13 | P1, applicable paths | Correctly covers transcript integrity, retention, and recovery evidence | Implementation / before reliance or unattended use | No |
| V-15 | P1 | Correctly covers structured and prose agent escalation persistence | Implementation / before unattended use | No |
| V-11 | P0 milestone | Appropriate dummy end-to-end product acceptance | Implementation milestone | No |
| V-12 | P0 milestone | Appropriate self-hosting acceptance after V-11 and a confirmed plan | Implementation milestone | No |
| V-10 | P1 feature | Correctly isolates optional commit/push from step acceptance | Before exposing Git publish | No |
| V-14 | P2, later feature | Correct labels and scope for usage/cost data | Before shipping the relevant view or cap | No |
| V-16 | P0, 1.0 | Correctly covers trigger, authorization, spend, shared quota, and finding continuity | Before 1.0 automatic fallback | No for design; yes for 1.0 |
| V-17 | P0, 1.0 | Correct five-harness qualification scope | Before 1.0 | No for design; yes for 1.0 |
| V-ATTACH | P2, feature | Properly mode-specific and conditional | Before claiming native attach | No |
| V-REUSE | P1, conditional | Necessary only if a concrete third-party source component is adopted | Before source reuse implementation | No |

No material technical assumption is omitted. The listed success and failure
criteria, prerequisites, and consequences support reproducible validation
without requiring the reviewer to prescribe an architecture.

## 11. Open-Source Reference Research Assessment

Section 19 preserves the approved research approach:

- PEACH remains independently developed.
- Reference projects are research inputs, not mandatory foundations.
- Research must examine source, versions, configuration, tests, issues,
  maturity, and licenses rather than README claims alone.
- Unverified behavior is not treated as fact.
- Reuse is optional and requires separate file-level and dependency-level
  review.
- V-REUSE is a prerequisite only if actual third-party code is selected.
- No architecture or component reuse is prematurely mandated.

The feasibility and independent review evidence adequately supports conceptual
research. It does not establish production maturity or justify copying source,
which is correctly acknowledged.

## 12. Cross-Document Consistency

| Document Pair | Consistency Assessment |
| --- | --- |
| Candidate requirements and change log | Consistent; all material diffs are represented and source blobs are identified |
| Candidate requirements and HD decisions | Consistent; A-03 is the remaining whole-candidate approval, not a missing policy mapping |
| Candidate requirements and validation plan | Consistent; uncertain behavior is translated into explicit validation gates |
| Candidate requirements and feasibility report | Substantively consistent, with one known stale sentence identified as RIR-02 below |
| Readiness assessment and technical validations | Consistent overall; the assessment correctly remains NOT READY |
| Readiness assessment and R2-C1 | Slightly overstated: the status should be PARTIALLY SATISFIED until the stale IR-01 sentence is corrected or superseded explicitly |
| Human decision record and candidate requirements status | Traceable but presentation is stale: the decision record still says the requirements remain in their original form, while a refined candidate exists in the working tree |
| README and requirements | No material product conflict; the README is intentionally a high-level, aspirational description |
| README requirements link | Broken because it points to `docs/ROJECT_REQUIREMENTS.md` |
| README references and Section 19 | Consistent in intent, but Agent Arena is not listed in the README Inspiration list |

The primary-scope, fallback, override, cumulative test, retention, and
recovery conclusions are mutually consistent across the normative candidate
requirements, change log, and validation plan.

## 13. Consolidated Actionable Findings

No Critical, High, or Medium requirements-content defect was identified.
Three Low findings concern authority presentation and documentation.

| Finding ID | Severity | Affected Requirement | Finding | Recommended Action | Blocks Requirements Approval | Blocks System Design |
| --- | --- | --- | --- | --- | --- | --- |
| RIR-01 | LOW | Baseline status / A-03 | The decision record still describes the requirements as the original baseline even though a refined candidate exists; the candidate does not itself carry a DRAFT/APPROVED status marker | In the A-03 approval step, identify the approved candidate blob/hash and update status language so effective authority is unambiguous | Yes, until A-03 | Yes, until formal approval |
| RIR-02 | LOW | Sections 9 and 17 / R2 IR-01 | One feasibility-table sentence still says overrides cannot bypass the ordinary PASS rule, while the controlling requirements and Round 2 text define a separate non-PASS acceptance path | Correct that sentence or explicitly mark it superseded; independently, mark R2-C1 PARTIALLY SATISFIED until then | No | No, if the approved candidate requirements are explicitly controlling |
| RIR-03 | LOW | Documentation reference integrity | README still has the broken requirements path and omits Agent Arena from its Inspiration list | Correct the link and align the research-reference list in a separate documentation change | No | No |

### RIR-01 details

- **Related decision:** A-03.
- **Issue:** The refined candidate can be mistaken for an effective baseline
  without an explicit status, while the decision record still says the
  original file remains current.
- **Evidence:** The current file hash differs from the original Git blob, but
  `HUMAN_DECISIONS.md` Section 6 and A-03 state that the final wording still
  requires owner approval.
- **Practical impact:** A reader could use an unapproved candidate as if it
  were already baseline-authoritative.
- **Recommended correction:** A-03 should approve a hash-pinned candidate or
  return precise changes, and the baseline status should be updated in the
  relevant requirements record.
- **Human approval:** Yes.

### RIR-02 details

- **Related finding:** IR-01 and R2.10 condition 1.
- **Issue:** The stale sentence can be read as reintroducing a no-override
  rule.
- **Evidence:** `FEASIBILITY_REVIEW.md` Section 16 line 335 retains the
  wording, while Sections 9 and 17 of the candidate requirements define the
  approved non-PASS route.
- **Practical impact:** A reader who ignores the later corrections could
  misinterpret the acceptance state model.
- **Recommended correction:** Prefer the exact corrected sentence proposed in
  Round 2: an override does not create PASS; it is a recorded non-PASS
  acceptance path.
- **Human approval:** No; this is an already-authorized editorial correction.

### RIR-03 details

- **Related finding:** IR-13 and Section 19 research requirements.
- **Issue:** The README contains a broken requirements link and an
  incomplete reference list.
- **Evidence:** The README target is `docs/ROJECT_REQUIREMENTS.md`; Section 19
  also includes Agent Arena.
- **Practical impact:** Readers may fail to locate the requirements and may
  not see one reference already included in the formal research scope.
- **Recommended correction:** Correct the link and add the omitted reference.
- **Human approval:** No, provided the change remains documentary.

## 14. Outstanding Human Decisions

The following decisions remain intentionally open:

| Decision ID | Decision Needed | Trigger | Blocks Overall System Design |
| --- | --- | --- | --- |
| A-03 | Approve, amend, or reject the complete requirements candidate | Immediately after this review | Yes |
| A-02 | Approve correction, replacement profile, or affected-role block if V-01/V-05/V-06 fails | Conditional on failed validation | Only if design depends on the blocked role |
| B-01 | Authorize Pi account/provider/cost and selected backup use | Before V-02/Pi enablement | No, unless Pi is an intended design prerequisite |
| B-02 | Approve the provider list for each real project | Before sending project content | No |
| B-03 | Confirm fields and summaries in retained history views | Before Section 13 history-view design is finalized | No |
| B-04 | Assign Web, VS Code, Remote SSH, and multi-project to specific releases | Before corresponding release commitments | No |
| B-05 | Confirm the actual plan, required checks, and human criteria for a real run | Before V-12 and first real project execution | No |
| DC-01 | Select native-history retention and recovery settings by harness | Before relying on native history | No |
| DC-02 | Set tolerated recovery time/data-loss objectives from evidence | During recovery contract design | No |
| DC-03 | Select VS Code, SSH, checkpoint takeover, and attach modes | Before each interface is designed/qualified | No |
| DC-04 | Select usage fields, estimates, and hard/soft limit semantics | Before usage or cap features ship | No |
| DC-05 | Set review error, convergence, and reduced-supervision thresholds | Before reducing supervision | No |
| D-01 | Authorize each exact Git publication destination and outgoing range | Before each optional publish action | No |
| D-02 | Decide whether hosted or multi-user operation is in scope | Before any such expansion | No |
| D-03 | Decide whether to reuse each concrete third-party source component | Before source reuse | No |

A-01 is already modified and valid only within the authorized scope. Its
remaining account, entitlement, and subscription-coverage checks are
technical preflight items, not a fresh product decision.

## 15. Outstanding Technical Validation

No technical validation item is reported as passed by this review.

Pre-design:

- V-01: effective primary model/effort, account entitlement, and billing path;
- V-05: reviewer read-only behavior under inherited trust and enabled tools;
- V-06: process identity, orphan/PID-reuse, duplicate-writer prevention, and
  safe recovery.

During design, before corresponding behavior is trusted:

- V-03, V-04, V-07, V-08, and selected POC-07/I-O coverage.

Before unattended real work:

- V-09, V-13, V-15, and any remaining V-03/V-04/V-07/V-08/POC-07 coverage.

Product milestones:

- V-11 after a runnable product exists;
- V-12 after V-11 and B-05.

Role, optional feature, and release gates:

- V-02 before Pi backup use;
- V-10 before Git publication;
- V-14 before usage/cap claims;
- V-ATTACH before native attach claims;
- V-REUSE before source adoption;
- V-16 and V-17 before 1.0.

## 16. System Design Readiness Assessment

The refined requirements are ready for owner approval, but the project is not
ready to begin system design.

Remaining mandatory prerequisites:

1. A-03 approval of the complete candidate and status.
2. V-01, V-05, and V-06 evidence on the intended host.
3. A-02 only if a validation failure requires profile, role, or scope change.
4. A clear statement that the corrected candidate requirements control over
   the stale IR-01 sentence.

Design-stage conditions:

- Define verifiable contracts and state/evidence identities for V-03, V-04,
  V-07, V-08, and POC-07/I-O.
- Keep B-04, B-03, DC-01, DC-02, DC-03, and DC-04 scoped to the feature being
  designed rather than converting them into global blockers.

Implementation-stage conditions:

- Execute V-09, V-13, V-15, V-11, and V-12.
- Execute V-02, V-10, V-14, V-ATTACH, and V-REUSE only when the associated role,
  feature, or code-reuse path is adopted.

Release-stage conditions:

- V-16 and V-17 are mandatory for 1.0.
- A failure in V-16 leaves manual fallback only and the 1.0 gate open.
- A failure in V-17 prevents a five-harness 1.0 conformance claim.

Accepted limitations and residual risks:

- Arbitrary Markdown semantics require owner-confirmed interpretation.
- A PASS is a workflow gate, not a proof of defect-free code.
- Native session durability and model availability are profile-specific.
- A worktree reduces but does not eliminate shared Git metadata and external
  writer risks.
- Exactly-once external effects are not guaranteed.
- Universal hard currency limits and universal subscription billing are not
  guaranteed.
- Raw PEACH logs expire after 30 days; retained summaries and audit records
  must support traceability.
- Varying reviewer models can share blind spots even when vendors differ.

Independent readiness conclusion: **The quality of the requirements does not
currently justify starting system design because the formal baseline and
three mandatory pre-design technical gates remain unsatisfied.**

## 17. Recommended Next Actions

1. Use this review as input to A-03. Approve the candidate as a specific
   hash-pinned baseline or return precise amendments.
2. Record that A-03 approval controls the final status of the candidate; do
   not silently infer approval from the existence of the refined file.
3. Perform the A-01 billing/entitlement preflight, then run V-01 within the
   authorized synthetic request limits.
4. Run V-05 and V-06 on the intended target Ubuntu host using disposable
   fixtures.
5. If any pre-design validation fails, invoke A-02 before substituting a
   profile, harness, or reduced role.
6. Correct the stale IR-01 sentence and broken README link in an authorized
   documentation-only follow-up.
7. Reassess system-design readiness after A-03 and the three pre-design
   validations; do not begin design on only an editorial or verbal waiver.
8. During design, define the V-03/V-04/V-07/V-08/POC-07 contracts without
   treating them as completed runtime evidence.
9. Preserve V-11/V-12 as implementation milestones and V-16/V-17 as 1.0
   gates.

## 18. References

Repository evidence reviewed:

1. [README.md](../README.md)
2. [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md)
3. [FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md)
4. [FEASIBILITY_INDEPENDENT_REVIEW.md](FEASIBILITY_INDEPENDENT_REVIEW.md)
5. [FEASIBILITY_FINDINGS_RESOLUTION.md](FEASIBILITY_FINDINGS_RESOLUTION.md)
6. [HUMAN_DECISIONS.md](HUMAN_DECISIONS.md)
7. [REQUIREMENTS_CHANGE_LOG.md](REQUIREMENTS_CHANGE_LOG.md)
8. [TECHNICAL_VALIDATION_PLAN.md](TECHNICAL_VALIDATION_PLAN.md)
9. [SYSTEM_DESIGN_READINESS.md](SYSTEM_DESIGN_READINESS.md)

Git evidence reviewed:

- Original requirements blob:
  `2dada6c7fde720d0c09e5a8e4c1fc167722b868b`
- Refined candidate blob:
  `372d07cdc8fa803d20b8b36db569e32639934f9c`
- Current repository history:
  `a236558`, `465d3b8`, and `37c5568`
- Direct candidate diff against `HEAD:docs/PROJECT_REQUIREMENTS.md`

No additional external evidence was required to reach this requirements
review verdict.
