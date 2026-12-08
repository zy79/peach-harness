# PEACH system design

Draft for independent system-design review · 2026-12-03 (Australia/Melbourne)

## 1. Authority and delivery boundaries

A-03 approved [Project Requirements](PROJECT_REQUIREMENTS.md) §§1–19 and its
scope statement as Git blob `372d07cdc8fa803d20b8b36db569e32639934f9c`.
The working file, `HEAD` on `planning` at design kickoff, and commit
`3aa40f4` each resolve to that blob. The [owner decision register](HUMAN_DECISIONS.md)
and [requirements change log](REQUIREMENTS_CHANGE_LOG.md) provide the decision
trail. Earlier reviews refer to earlier snapshots.

Round 2 rated the feasibility report **PASS** and the project **GO WITH
CONDITIONS**. The requirements review's historical **NOT READY FOR SYSTEM
DESIGN** preceded A-03 and the validation results. The subsequent independent
blocker-closure review found **PASS** for the recorded evidence and **READY FOR
SYSTEM DESIGN**. It reviewed recorded evidence, including the scoped V-01,
V-05 and V-06 results. Product behavior and release claims require the evidence
in §15. [Round 2](FEASIBILITY_INDEPENDENT_REVIEW.md#round-2--independent-re-review-3-december-2026) ·
[Requirements review](REQUIREMENTS_INDEPENDENT_REVIEW.md) ·
[Blocker-closure review](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md).

| Scope | Governing boundary |
| --- | --- |
| First CLI closed loop | A local Ubuntu operator confirms a Markdown plan. Qualified Coding and Review CLI attempts run sequentially. Retain split role output, durable progress, human gates, manual retry and qualified manual switching. Run both dummy steps before self-hosting on a separately confirmed PEACH plan in an isolated worktree. |
| Role qualification | Codex is the recorded primary coder and Copilot CLI the primary reviewer. A role selects a qualified profile at runtime. Qualify Pi separately before fallback use. |
| 1.0 | V-17 covers role qualification for Codex, Copilot CLI, Pi, Claude Code and OpenCode. V-16 covers preauthorized automatic fallback. Same-agent retry remains human-directed. |
| Retained scope with pending release placement | Web, VS Code, Remote SSH, concurrent independent projects and usage reporting remain required. Active quota detection follows the first loop. B-04 controls release placement of the pending surfaces. |
| Conditional capabilities | Commit/push requires V-10 and D-01. Native attach and third-party source reuse require their own qualification. Future agent roles and workflow types are extension targets. |

The following component, record and transition contracts are engineering
proposals for review. Owner decisions and validation gates remain under their
recorded authorities.

## 2. Architecture and authority

```mermaid
flowchart LR
    Owner["Local owner/operator"] --> CLI["CLI client"]
    UI["Later VS Code and Web clients"] --> Control
    CLI --> Control["Local command and event interface"]
    Control --> Runner["Headless Python runner"]
    Plan["Original Markdown plan"] --> Map["Source-linked plan mapping"]
    Map --> Runner
    Runner --> State["Local SQLite state and audit"]
    Runner --> Evidence["Private evidence and log store"]
    Runner --> Supervisor["Attempt supervisor and process containment"]
    Supervisor --> Adapters["Role-selected native CLI adapters"]
    Supervisor --> Tests["Trusted test runner"]
    Adapters --> Worktree["Managed coding worktree"]
    Worktree --> Candidate["Sealed candidate materialization"]
    Candidate --> Adapters
    Candidate --> Tests
    Runner --> Publish["Qualified optional Git service"]
```

| Component | Responsibility and boundary |
| --- | --- |
| Plan mapping | Proposes source-linked steps and controls. Records the approved interpretation and presents amendments. The original Markdown governs scope. |
| Runner | Advances explicit stages from durable facts and validated operator commands. Decides eligibility, acceptance, escalation and completion. Adapters and clients submit evidence or requests. |
| Workspace and evidence | Owns the base/worktree identity, snapshots, candidate manifests and scoped diffs. Verifies inputs before use and preserves user changes at interruptions. |
| Supervisor and launcher | Owns attempts, process containment, environment, stream capture, cancellation and role boundaries. Applies the qualified launch policy before a CLI or test can act. |
| Adapters and profile registry | Translate official harness interfaces and retain provenance. Expose only capabilities qualified for the specific role, mode and effective configuration. |
| Test runner | Executes owner-confirmed checks with a known candidate and execution policy. Issues observed test receipts. |
| State and control | Provides transactional stage changes and an audit trail. One runner owns the first-loop run. Read clients can disconnect and reconnect independently. |
| Git service | Creates managed worktrees through controlled operations and mediates separately authorized publication. Agent and test processes have restricted Git access. |

### Owner-authorized supervised bootstrap (HD-15, 2026-12-07)

Until PEACH completes its first self-iteration at IP-09, the owner authorizes
a temporary manual-equivalent path: invoke the user's already configured CLI
as the current user, one role at a time, and include the review prompt's
read-only instruction. Do not add a VM, create another account, copy
credentials, or change CLI configuration to manufacture this mode. The prompt
is not an access-control boundary. This path is supervised and does not claim
V-05, PBD-02, enforced reviewer read-only, or hardened production readiness.
The approved hardened requirements below remain the target for the post-IP-09
hardening stage.

A local SQLite store, private artifact directory and user-owned service or
supervisor keep the first loop deployable without a database server, message
broker or browser. SQLite transactions pair a transition with its audit event.
File, process and provider effects still require durable intents and explicit
reconciliation. A standalone JSON checkpoint would need additional coordination
for concurrent commands, transitions and audit records. A distributed queue
would introduce more failure cases before there is evidence of a need. The
Ubuntu service and containment assumptions are qualified under §§8 and 15.

## 3. Plan interpretation and drift

1. Capture the original Markdown bytes and digest, origin path, parser
   version and source map. Use Markdown structure for headings, lists,
   checkboxes, tables and code fences, with source spans for prose and
   bilingual content. An optional assisted extraction may propose
   interpretations. Only a confirmed mapping drives execution.
2. Map every source item to a phase, step, sub-step, ordered task,
   requirement, constraint, dependency, check, criterion, human gate or
   contextual text. Give executable items stable IDs and source excerpts.
   Preserve the original granularity, execution order and step boundaries.
   Validate references, missing prerequisites, cycles and contradictions
   between ordering and dependencies. Where a confirmed plan has multiple
   tasks inside one step, track their individual dispositions within that
   step's coding session and require closure for all of them.
3. Show coverage, ambiguity, source order and applicable policy before any
   implementation. The owner resolves ambiguities and approves the exact
   source snapshot and interpretation, including expected checks, scope and
   applicable human gates. A conflict that requires changing the plan goes
   through an owner-confirmed amendment with an explicit source diff.
4. Use the confirmed copy in all prompts. Recheck the authoritative path and
   any declared plan inputs on startup/resume, before launch and before
   accepting evidence, accepting a step or finalizing. During active turns,
   monitor for changes and hold progression at the next safe checkpoint.
   Missing or unreadable sources, a change detected during a transition,
   and an uncertain diff all enter plan reconciliation.

Keep the raw source revision distinct from the approved execution revision.
For proven formatting changes, such as a trailing newline outside protected
syntax, retain the execution revision and record the presentation revision
and updated source spans. The classifier must prove unchanged meaning,
granularity, order, dependencies, checks, gates and code blocks within its
qualified rules. Ambiguous Markdown changes use the amendment path.

An amendment preview shows the changed source items, in-flight work,
historically accepted steps, affected dependencies and cumulative checks,
along with the evidence to supersede or re-establish. Suspend affected
approvals, review rounds, exception grants, tests, handovers and publication
authorizations before further use. An approved amendment gives the run a new
execution revision. Carry earlier accepted steps into it only through an
explicit item-by-item applicability record and owner-confirmed impact
assessment. Changed requirements or unclear impact require revalidation,
including affected downstream steps. Preserve all prior records with their
original revisions. Historical acceptance by itself never satisfies a new
or changed requirement. A clean restart on the same approved baseline and
checkpoint resumes from the next eligible stage.

## 4. Workflow and transition guards

The 2026-12-07 owner-authorized self-review amendment below changes this
design after the independently reviewed baseline; that earlier review does
not establish review or implementation of the amendment.

Track the workflow lifecycle independently from the current stage and
individual attempt outcomes. A lifecycle can be preparing, active, waiting
for the owner, paused, blocked pending reconciliation, stopped or completed.
Each attempt has its own launch, running, exit and evidence disposition.
Terminal or failed attempt status supplies evidence for a transition.
Acceptance is a separate durable decision.

```mermaid
flowchart TD
    Confirm["Confirm plan and run scope"] --> Select["Select earliest eligible step"]
    Select --> Implement["Implement in a fresh coder session"]
    Implement --> SelfReview["Coder self-reviews and repairs until clear"]
    SelfReview -->|Clear handback| Seal["Seal candidate"]
    Seal --> Tests["Run cumulative checks"]
    Tests -->|Checks pass| Review["Independent review"]
    Tests -->|Checks fail| Fix["Fix in the step coder session"]
    Review -->|Valid FAIL| Findings["Findings, dispute or bounded escalation"]
    Findings -->|Repair| Fix
    Findings -->|Dismissal requires clean review| Review
    Findings -->|Owner exception requested| Gates
    Review -->|Valid zero findings| Gates["Evidence and applicable human gates"]
    Gates -->|Rejection and feedback| Fix
    Fix --> SelfReview
    Gates -->|All applicable gates satisfied| Accept["Record step acceptance"]
    Accept -->|More steps| Handover["Generate next prompt and handover"]
    Handover --> Select
    Accept -->|Last step| Final["Validate whole plan and issue report"]
    Final --> Complete["Complete"]
```

The diagram shows successful stage exits and the primary repair routes.
Any stage may pause for drift, a human request, interruption, error or
unknown effects. §8 governs whether a process is still active. The runner
holds a concrete continuation checkpoint while paused.

| Stage | Advance condition and failure disposition |
| --- | --- |
| Prepare and select | Owner-confirmed mapping, eligible workspace, policies and profiles. Select the earliest unresolved step in the confirmed order after its dependencies and pre-stage gates. Unsatisfied dependencies or gates block advancement. |
| Implement or fix | Start a fresh coder for a new step or resume the step coder for a fix. Require a valid handback, workspace reconciliation, task dispositions and the coder's proposed review prompt. A failed turn with possible writes goes to reconciliation. |
| Coder self-review | After every implementation or fix, instruct the same step coder to inspect the changes against the task, acceptance criteria, risks and relevant tests, repair actionable issues and repeat until it reports no further issues. Retain the handback and its self-review and repair evidence with the attempt and candidate; missing, incomplete, contradictory or blocked handback cannot advance to independent review. Stop or escalate if the coder cannot resolve an issue or the configured progress or time boundary is reached. Reconcile uncertain writes under §8. |
| Seal and test | Verify quiescence, scope, manifest and the authorized cumulative check set. Run the checks on the sealed candidate. A deterministic test failure enters bounded repair or escalation. A runner/protocol failure or uncertain result enters the error checkpoint. |
| Review and disposition | Give a qualified independent reviewer the actual candidate and authoritative request. Valid FAIL routes to repair, independent dispute review or owner escalation. Invalid or incomplete review enters the error checkpoint. |
| Acceptance | Recheck candidate, plan, evidence, criteria and approvals together. Persist one ordinary or human acceptance decision for the evaluation in a transaction. A rejection routes feedback to the coder and requires fresh review. |
| Post-step handover | With more steps pending, generate the next implementation prompt and context in the accepted step's coder session under §7. A missing handover stops advancement with the acceptance record intact. Optional publication is a separate action under §13. |
| Final validation | Verify source-item closure and all applicable review judgments or explicit owner review exceptions, criteria, approvals and finding dispositions. Re-run the cumulative set and any additional plan final checks on the final candidate regardless of the last step result. Produce the final report and record plan completion only after the checks, applicable final approvals and report seal succeed. |

The self-review handback is the coder's report, not independent proof that
no defects remain. Bind it to the reconciled candidate; edits after handback
require a new self-review before that candidate can advance. Self-review does
not consume an independent review round, replace cumulative checks, or relax
independent review, finding disposition or acceptance gates. The existing
direct independent re-review of a finding dispute remains available when no
implementation or fix has occurred.

Final validation may reveal a regression or unmet obligation. Store its
failure and affected scope, keep historical acceptances, and request a
scoped repair or revalidation under the confirmed plan. The final report
links each original item to its disposition and evidence, records amended
revisions, human exceptions, the final candidate, tests, approvals, remaining
limitations and publication outcomes. A failed or stopped run can issue a
status report with its outstanding obligations.

## 5. Candidate, evidence and acceptance

### Workspace and candidate identity

Use a dedicated Git worktree from an owner-approved base commit with a
recorded repository and workspace identity. Leave primary checkout edits in
place. Existing changes required by the run need a scoped, owner-confirmed
import with provenance and a separate record of pre-existing content.
Ordinary workspace creation adds only the Git metadata needed for the
managed checkout. Target project automation files are unnecessary. A
workspace outside the managed-worktree path needs an explicitly understood
baseline and equivalent tested protection before it can be enabled.

At a verified quiet checkpoint record the base, relevant Git state (HEAD,
index, common metadata identity), and an ordered manifest of all
policy-visible execution inputs. Include tracked additions/deletions,
unstaged and authorized untracked/ignored inputs, contents, types,
executable modes and symlink targets where supported. Separate the observed
working tree from a scope-filtered diff and record the inclusion/exclusion
rules. The execution environment, fixtures and dependencies pin their own
identity. For paths the manifest cannot faithfully represent or safely
materialize, including unsafe links, special files or unqualified
submodule/filter behavior, block and surface the scope issue. Isolate any
excluded content from both the test and agent input paths. Observe pre- and
post-capture state so that a changing tree cannot supply a coherent seal.

Seal the manifest and bytes in a private artifact store. Compute a candidate
digest from the manifest and base identity. Assign an evaluation ID binding
the run, step, plan revision, candidate digest, gate/check definitions and
evaluation generation. An approval, exception, review or test receipt
references that ID and its own attempt or gate ID. A new fix or human
rejection creates a new evaluation even when content is restored byte for
byte. Coder edits remain in its worktree. Reviewer and test attempts derive
their views from the sealed bytes and authorized baseline, including the
actual files and a trustworthy diff. A reviewer can inspect those bytes
through the qualified read-only launcher. Verify the manifest before every
use, and recheck the current workspace, policy and source before consuming
acceptance. Material drift quarantines the evidence for further use.
Evidence capture from a regular Git commit would miss uncommitted state
and commit creation would require separate authorization. A sealed
manifest binds the uncommitted candidate directly at the cost of capture
time and local storage. Measure those costs with representative project
sizes before setting operating limits.

Use separate disposable test copies or governed writable scratch derived
from the same sealed candidate. A test may create declared outputs. If a
test changes a protected input or later commands could see undeclared
changes, invalidate the affected receipts and reproduce from clean inputs.
Run owner-confirmed commands, working directories and environments under
the test policy, with actual exit and native/test-runner evidence. Bind a
receipt to check identity, candidate, evaluation, environment and attempt.
A coder or reviewer summary is corroboration. Record and compare the actual
execution, including no-op/skipped tests or tampering with verification
sources when relevant to the confirmed check. Restrict repository test
execution to authorized permissions and isolate writable output from the
evidence store and user credentials.

Compute the required set from this step plus every previously accepted
step's required checks applicable under the confirmed plan, including steps
accepted by the owner. Deduplicate only literally equivalent check
definitions and retain all source references. Run the whole set against
each candidate evaluated for acceptance. A missing or stale receipt, a
required command that did not run, or a failed cumulative test keeps the
step incomplete on either path. A step with ambiguous test requirements
requires clarification at plan confirmation. Earlier success is historical
evidence and cannot stand in for a run on the current candidate.

### Review request, findings and convergence

Wrap the coder-generated review prompt with runner-controlled inputs. Include
the original plan excerpts, confirmed step criteria, approved scope, exact
candidate, baseline and diff, observed tests, and prior findings and their
dispositions. Give the reviewer its own session and context, independent of
the coder's native conversation. Its rubric covers requirement completeness,
functional correctness, logic, security, regressions, edge cases, test
coverage, architecture, acceptance criteria and unnecessary or out-of-scope
changes. Approved prompt customization can add evidence or criteria under
the governing plan and policy.

An accepted review envelope contains the attempt and evaluation reference,
candidate identity, the verdict, and zero or more actionable findings,
with the disposition and evidence for each prior finding it was asked to
verify. The runner binds the envelope to observed process/session provenance.
Each finding retains an ID, severity, source location or affected criterion,
observed impact, repair guidance and originating verdict. Later independent
verification can record resolved, still open, or a reasoned dismissal. The
coder can submit a dispute with evidence. A fresh independent reviewer
checks it first. The owner adjudicates remaining disputes. Preserve the
original records. A dismissal requires a subsequent valid clean review for
ordinary PASS. If the owner excuses a valid finding, record a waiver on the
non-PASS path.

Valid FAIL requires actionable findings. A PASS containing findings,
contradictory terminal envelopes, omitted required finding dispositions,
truncated output, timeout, execution failure or candidate mismatch produces
an invalid or failed attempt. A previous open or waived valid finding
continues to block ordinary PASS until it is independently resolved or
dismissed on evidence. Bound review/fix cycles by configured round and
elapsed-time limits. Track repeated finding identities and repeated unchanged
candidate/finding sets. At the bound or a repeated no-progress state,
escalate with the open findings and observed attempts. A new reviewed budget
or repair decision uses the same gates. DC-05 governs thresholds for reducing
supervision.

### Step decision

| Path | Review conditions | Common conditions and record |
| --- | --- | --- |
| Ordinary PASS | A valid independent review on the evaluation reports zero findings. Earlier valid findings have corroborated resolution or independent dismissal followed by a clean review. | Current candidate and confirmed revision, cumulative tests run and passed, all criteria satisfied, and all applicable approvals recorded. Persist `accepted_pass` and its full evidence references. |
| Owner non-PASS acceptance | The verified owner records an override of an identified automated review judgment or a waiver covering specified valid findings. All unresolved findings and review obligations must have an explicit applicable disposition. | The same current candidate, cumulative tests, acceptance criteria and mandatory approvals apply. Record `accepted_by_owner` with actor, authority, original judgment, covered issues, evidence and rationale. |

The owner confirms criteria requiring judgment against observable evidence
in a distinct criterion decision. Approval, criterion judgment and a review
exception have distinct scopes, even if the same person records all three.
Runtime or security failures and unknown effects go through recovery.
Review exceptions govern review judgments and findings. The acceptance
invariant is evaluated transactionally so that a duplicate command or a late
result cannot advance the step twice. A PASS establishes satisfaction of
recorded gates for its candidate; review can miss defects.

## 6. Profiles, adapter contract and qualification

Role profiles are reusable, versioned selections of harness, executable,
official interface/mode, requested provider/model/effort, account reference,
billing class and role policy. Projects bind profiles and eligible backups
to roles. Bind qualification to the executable identity and the version
observed for that attempt, target host and isolation mode, adapter/protocol
version, effective configuration and permission scope, authenticated account
routing and billing class. The observed CLI version is traceability evidence;
it is not a user-facing version pin unless the profile explicitly requires one.
Profiles retain native credentials in supported stores. Qualification does
not require a new API purchase where an eligible authorized route exists.

| Adapter responsibility | Runner-facing contract |
| --- | --- |
| Discover and preflight | Return install/version, supported auth/status evidence and capability availability. Identify mandatory fields and report unavailable or unknown fields explicitly. Preflight and qualify the actual role and account route before disclosing project data. |
| Fresh session and exact resume | Accept one explicit operation and authorized session/workspace scope. Return observed native identity, requested and effective model/effort provenance, permissions evidence and typed status. Session lookup or preflight must avoid unintended creation or model calls. |
| Execute and emit | Start the supervised CLI with approved inputs and environment. Emit bounded normalized events for sessions, tool activity, terminal results and human requests and retain native source references. Clearly mark events reconstructed from qualified evidence. |
| Cancel and classify | Report cancellation, process exit and observed error evidence. Distinguish valid negative review, availability error, protocol or isolation error, and uncertain execution. Process exit and workspace effect resolution remain supervisor responsibilities. |
| Optional capabilities | Declare role isolation, stream format, exact resume, history reads, attach, usage and related features by tested mode. A new capability needs evidence before it can change runner behavior. |

Treat CLI help, catalogs, history and arguments as discovery evidence.
Attest requested versus effective values from qualified runtime signals
where required for the role. A missing mandatory attestation, a mismatch,
or an unqualified relevant behavior or configuration change blocks the
affected path. Record the executable and version observed for each attempt.
An update alone does not require a downgrade or block use: assess whether it
changes a relevant behavior, event/usage contract or effective policy, and
requalify only the affected claims. Use an exact version pin only when the
profile explicitly requires one. Optional unknown telemetry remains visible.
Disable implicit model/effort substitution and retries where the adapter can
control them.
A mode whose hidden behavior conflicts with authorized workflow actions is
ineligible.

Parse native structured events incrementally with a versioned decoder.
Correlate attempt, stream/session, sequence and terminal state. A prose-only
mode needs a separately qualified explicit final-response envelope and
unambiguous terminal correlation. Treat model-supplied IDs and claims as
untrusted until matched to controller/native evidence. Never infer PASS
from arbitrary terminal text, a token match or exit zero. Duplicate
integrity-matching records are idempotent. Late records remain audit
evidence without changing a terminal attempt. Conflicting duplicates,
unknown required schemas or incomplete required output block evidence
promotion. Render raw output as data and keep the durable control record
separate from stream rendering.

| Profile and evidence pin | Initial role or later gate |
| --- | --- |
| Codex 0.172.0, `exec`, `gpt-6-luna` / `xhigh` | Primary coder target. V-01 observed a synthetic tool-free subscription turn. Coding writes, role policy and exact resume remain product qualification. The pinned resume surface needs qualified configuration overrides and effective policy verification. |
| Copilot CLI 1.0.118, prompt mode, `mai-code-2-flash` / `max` | Primary reviewer target. V-01 observed a synthetic subscription turn. V-05 exercised native sandbox launch/resume in the tested configuration. PBD-02, parser evidence and applicable V-08 remain tied to the production launcher. |
| Pi 1.7.0 evidence, `deepseek/deepseek-flash` target | Backup-review qualification candidate. B-01 and V-02 precede use. Offline RPC and catalog evidence cannot establish the effective thinking mapping, live review, cost, account or permissions. |
| Claude Code and OpenCode | Evidence pins in the feasibility and validation records are document/source evidence. Qualify each named harness by intended role and native mode under V-17. OpenCode V1 behavior cannot stand in for V2. |

Use an adapter only within its qualified mode. The common contract allows
new profiles and harnesses without embedding vendor transitions in the
runner. The first workflow remains a fixed state machine. Additional roles
or workflow types can supply explicit stages, typed results and gates when
their semantics are designed. User-configurable implementation, review,
fix and handover prompts cannot replace control inputs, gates or policy.
[Harness evidence](FEASIBILITY_REVIEW.md#4-harness-capability-comparison) ·
[Validation evidence](TECHNICAL_VALIDATION_RESULTS.md).

## 7. Session identity, resume and handover

Each step has a logical coder slot with one current native session and a
lineage of prior replacements. Record the native session ID and owning
harness, account/store and host scope, adapter and effective profile/policy,
worktree identity, step, attempt, and the checkpoint workspace and candidate
the runner expects at the next turn. Session IDs belong to the native
history boundary. Each review round and dispute reassessment starts with a
fresh independent reviewer session by default. Check that the review
session and inputs have reviewer provenance even when both roles use the
same harness or account. A same-round reviewer
continuation is eligible only for a qualified exact resume under the same
review scope and §10.

For fix, post-human-response continuation and handover, resume the
existing step coder as the normal path. Before launch, check that the full
native ID exists, belongs to the expected store/account, maps to a verified
checkpoint, and that the current worktree, revision and authorized role
policy agree. Earlier turns in that session can refer to older candidates.
The ledger binds the next turn to the current authorized checkpoint and the
handover or fix inputs name the candidate to use. Reapply the approved
profile and permissions, including Codex's qualified configuration override
path on resume. Compare observed identity and effective policy before
consuming results. Qualify modes against empty, truncated, malformed,
wrong-workspace, wrong-account and reused IDs, including functions that
implicitly select the latest session or create on a miss. An uncertain or
unavailable ID goes to the owner/replacement checkpoint.

The replacement decision displays existing edits, pending obligations,
findings and why the old session is unusable. After owner confirmation,
start a fresh qualified session with the approved handover. Record the
predecessor, reason, receiving profile, candidate and owner decision. A
cross-harness transfer uses the same artifact contract. The handover contains
the original plan references and constraints, task and gate progress,
workspace/base and candidate identity, changed paths and relevant diffs,
observed checks, pending criteria, relevant prior decisions and all open
findings. Scope the packet to the recipient's provider authorization.
Require receipt of the expected handover ID. That acknowledgment records
delivery. Subsequent verification governs the work produced.

After step acceptance, the step coder prepares the next implementation
prompt and context. Validate the proposed prompt against the next confirmed
step, and launch that step in a new coder session. Treat the handover as a
read task under a qualified phase policy. Test same-session handover with
its planned tighter access controls under V-08. Keep the accepted snapshot
sealed. Any unexpected workspace change pauses before the next step and
needs attribution and revalidation. If the old session is unusable, the
same owner-confirmed replacement path applies. PEACH exposes traceable
session history and supports checkpoint takeover under §9. Native history
availability and attach depend on the applicable qualified mode.

## 8. Process ownership and recovery

Propose a headless local runner, an exclusive workspace lock and an
attempt-specific supervisor/containment identity. Use a private registry
keyed by resolved workspace identity, including the worktree root and
worktree Git directory. Resolve aliases before admitting writers. Treat
ambiguous aliases or shared execution paths as a conflict until verified.
Use stable lock files on the qualified local disk. Keep a role attempt
exclusive throughout launch, operation and verified exit. This covers tests
and publication where relevant, as well as the sequential CLI rule. Also
serialize PEACH Git operations that touch the same common Git directory and
reviewer configuration operations under §10. External editors and processes
remain an operational risk outside PEACH's ownership. Detect their changes
at checkpoints and avoid promoting evidence across them.

| Point in the attempt | Required record and behavior |
| --- | --- |
| Before spawn | Acquire the relevant locks. Persist launch intent, a unique attempt/containment identity, intended role/mode, workspace and pre-attempt checkpoint. A second controller seeing the lock or any unresolved intent cannot start an attempt. |
| Launch gap | Start a trusted guard under a preassigned containment identity. The guard records its identity and waits for durable authorization tied to this attempt before starting the harness. On recovery, revoke an unsatisfied launch permit and fence the original launcher before treating absence as proof that nothing can still start. The guard checks the permit under the same admission protocol. |
| Running | Persist host/boot identity, PID and start time, process group/session and containment identity. Retain the lock in the guard for the attempt. Record terminal exit, stream integrity and containment status separately. Treat a lost controller connection as an unknown attempt until correlated with the guard and evidence. |
| Move to the next actor | Require terminal process evidence and an empty owned containment scope, plus workspace and stage reconciliation. Protect against a detached child that outlives its parent. An empty nominal process group or an available lock alone cannot clear ownership. |
| Stop, crash or reboot | Compare current boot and process identity with the durable attempt record. Stop or observe only positively identified owned processes. Adopt monitoring only if the original guard and identities can be reattached without starting new work. Otherwise pause, even if the lock is now free. Across boots, mark the old intent as needing reconciliation and leave old numeric PIDs alone. |

Prototype an unprivileged Ubuntu attempt guard with a per-attempt
nondelegated cgroup, for example a qualified systemd-managed unit. Verify
assignment before tool execution, prevent agent/tool migration out of the
owned scope or alternate execution channels, and verify it still tracks
detached descendants. The service/bus and cgroup controls available to the
launcher must be unavailable to role tools. The exact service environment
and ownership handshake need V-06 production confirmation. Process
groups, Linux identity fields and inherited locks are supporting evidence.
Use stable process handles where qualified for termination and recheck the
owned scope before signaling. An unverified launcher or a mode capable of
leaving untracked writers blocks automatic execution on that host.

On recovery, reconstruct the last durable stage, compare the plan,
workspace, process facts, Git state and qualified native evidence, and
show the candidate diff, prior findings and pending requests. Correlated
sealed results may continue from an interrupted state transaction.
Partial work is preserved separately from accepted evidence. Unknown effects
enter a reconciliation checkpoint even if CLI exit was successful or the
machine has restarted. The operator can adopt verified work for a fresh
candidate/test/review cycle, repair via an authorized turn, or stop.
A resume command against an accepted step uses its existing acceptance
record. Only explicitly assigned revalidation or repair under §3 or §4 may
revisit that scope. Known process termination cannot prove a remote request,
quota charge or Git push did or did not occur. Capture available evidence
and reconcile side effects before authorizing a new attempt.

## 9. Human decisions, interruption and fallback

Represent human review, approval or rejection, choice, input, escalation,
takeover and exception as durable requests. A request records actor
authorization, type, plan revision, step/stage, the current candidate when
one exists, evidence and allowed responses. Approval policies can apply to
a step, phase or plan and can add gates. Apply a gate to its confirmed
subjects and phase of execution. For a decision before candidate creation,
bind its scope to the intended plan/stage and any explicit validity limits.
For a candidate decision, validate the exact current evaluation and proposal
on receipt. Reject stale, repeated conflicting or unauthorized responses.
Record rejection and feedback, then re-enter fix and fresh review with a
new evaluation. Changes to the requested implementation scope go through
plan confirmation.

Accept qualified structured human requests from adapters, and surface
prose-only or ambiguous requests for operator triage. An in-turn approval
stop via native controls requires qualified exclusive input and verified
pause behavior. For initial prompt-mode operation, prefer a durable
checkpoint after guard exit. If intervention cannot wait, stop safely and
reconcile any partial effects. Preserve the request/response and use exact
resume where qualified. No model output can authorize an action.

Pause targets a safe checkpoint. Stop requests cancellation and verified
quiescence, preserves records and leaves the run at a resumable stopped
checkpoint unless the owner ends it. A manual takeover grants an exclusive
operator checkpoint for the candidate and session, with automatic launches
disabled while ownership is outstanding. Record release and reverify
workspace, process and evidence before resuming the runner. This supplies
checkpoint takeover. Native live attach requires an independently
qualified mode and exclusive input control.

For first-loop errors, report the observed cause, effect certainty and
diagnostics immediately. Remain paused pending a human request to repair,
retry the same agent, switch to a qualified profile, or stop. Cancellation,
timeouts, malformed output and lost streams are evidence of interruption
or uncertainty, subject to the same recovery rules. Report native quota
errors without preemptive polling in the first loop. Authorization for a
retry identifies the stage, candidate/checkpoint and same profile. A switch
applies the current project provider allowlist, profile/role qualification
and billing constraints, even for a manual choice. Preserve all open
findings and the reason for switching. A negative review verdict routes to
repair or escalation and supplies no fallback trigger.

| Observed outcome | Checkpoint response |
| --- | --- |
| Startup refused before launch | Record the missing binary, entitlement, authorization or policy prerequisite. A verified absence of execution effects permits a new authorized action after the issue is resolved. |
| Verified availability error and quiescent attempt | Report the native reason and any partial results. Reconcile workspace and request/billing effects. First-loop handling remains a human decision. §10 of the requirements and V-16 govern whether a 1.0 policy can switch. |
| Invalid envelope, uncertain request or cancellation with partial effects | Keep the process/evidence checkpoint pending reconciliation. Do not classify from weak text alone or retry on the assumption that nothing executed. |
| Workspace, identity or sandbox mismatch | Stop the relevant stage, quarantine candidate evidence and require attribution, policy restoration and any required requalification. |
| Valid FAIL or an observed check failure | Record the domain evidence and enter the bounded fix or escalation path. |

For 1.0 add a bounded, ordered policy of preauthorized backups per role.
It identifies allowed trigger classes, profiles/accounts/providers, expiry,
charge authority and attempt and switch budgets. Qualify each §10 trigger
(exhausted quota, expired subscription, unavailable model, unavailable
harness and persistent service errors). Use corroborated native failure
signals. Treat shared quota/entitlement, ambiguous failures, unknown effects,
expired authorization and the exhausted switch budget as pause reasons.
Revalidate the relevant qualifications before launch. With an eligible
backup, automatic switching can start the next fresh-review or fresh-coder
attempt where the reconciled checkpoint permits it. If switching would
replace a step coder session already in use, select the backup and request
the explicit owner confirmation for replacement in §7. V-16 must verify
these distinct branches, together with preserved findings, no automatic
same-agent retry, and no unapproved model/effort changes. A profile change
required outside approved scope goes through A-02 where applicable.

## 10. Reviewer isolation and data boundaries

The reviewer operates on a sealed read-only candidate view with approved
plan and baseline material. Permit scoped scratch writes, for example for
analysis output. Restrict the reviewer from writing candidate files, the
coding worktree, both linked and common Git metadata, original plan, runner
state, controls, security settings, credentials and unrelated user paths.
Limit read access and egress to approved inputs and destinations. Keep
credential access confined to the official harness authentication path.
Reviewer shell, tools and children must have no credential-store access
outside the qualified contract. Hooks, plugins, repository instructions,
MCP, network-capable tools, trust and saved grants enter the effective
policy inventory. Disable unneeded routes and qualify every enabled path.
Pin allowed instructions and treat repository text and findings as
untrusted input. Role prompts have no enforcement authority.

HD-15 authorizes a temporary bootstrap exception through IP-09 and ending
before IP-09H: use the exact
CLI mode already used by the owner, under the current user, and ask the
reviewer to remain read-only in its prompt. The prompt is not a permission
boundary. This mode is supervised, serial, and limited to the owner-approved
bootstrap scope. Compare the workspace state before and after each role;
persistent unexpected changes or uncertain process exit pause the workflow
for reconciliation. This does not satisfy this section's hardened contract or
establish V-05/PBD-02. Complete the deferred hardening stage after IP-09 and
before unattended or wider use.

### Copilot native sandbox launch and resume

The historical V-05 result below applies only to its recorded explicit
Copilot `--sandbox` configuration. It does not transfer to a prompt-only
invocation. Do not force a different mode or modify the user's CLI settings to
make the bootstrap appear qualified. Record the observed mode and keep the
hardened PBD-02 qualification deferred.

The owner selected Copilot native sandbox first. V-05 is **PASS** for the
tested Copilot CLI 1.0.118 setup, including accurate reads, denial of tested
file/shell/child writes, allowed scratch, and exact resume with explicit
sandbox use. The maximum tool authorization probe had a limited tool set.
Initial trust was explicit. Saved folder trust was unverified and the
saved approval file was absent. Production qualification is PBD-02.
[V-05 evidence](TECHNICAL_VALIDATION_RESULTS.md#5-v-05-结果) ·
[Blocker-closure review](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md).

| Phase | Production launcher contract |
| --- | --- |
| Prepare | Resolve the exact candidate, protected workspace and Git paths, allowed scratch and credential boundary. Inventory effective managed, user and repository policy, saved trust and inherited approvals. Use a supported dedicated reviewer configuration scope where proved to support the approved account and isolation. Otherwise qualify coordinated access to the user-level policy. Refuse unknown configuration layers. |
| Apply user-level rules | Serialize across users of the relevant configuration identity, in addition to workspace locking. Record a durable rule-change intent with a verified before-state, changed entries and scope. Use the supported user-level read-only policy mechanism verified by V-05 and check effective rules and sandbox prerequisites before launch. Repository settings cannot install those rules. Keep unrelated existing rules intact. Ensure agent and tool processes cannot weaken policy. |
| Initial launch | Require the explicitly qualified `--sandbox` invocation and role tool/environment policy. Use `--trust-folder` for a new session only if the particular directory and trust effects belong to the qualified policy. Verify candidate reads and permission evidence from the intended configuration. Test grants and all enabled routes rather than assuming trust is harmless. |
| Exact reviewer resume | Independently repeat preflight and ensure all user-level rules are applied. Pass `--sandbox` explicitly with the full verified existing session ID. The tested pin disallows combining `--trust-folder` with `--resume` or `--session-id`. Verify saved trust and inherited approvals under the qualified resume path. Check candidate, profile, account, permissions and workspace identity. |
| Close and reconcile | Keep protections in force until the attempt and children are quiescent. Reconcile the durable policy intent after crash, cancel, normal exit or reboot. Remove only launcher-owned temporary rules once safe, verify the result against the recorded prior state and preserve concurrent edits. If ownership, scoped configuration or cleanup is uncertain, keep protection and block further use of that configuration until reconciled. |

Qualification must exercise the actual launcher on the target Ubuntu
configuration, with representative positive inherited approval and
saved-trust cases or evidence the supported isolation path excludes those
states. Test launch, resume, failure during application, config drift,
interrupted cleanup, and verified denial of writes through every enabled
file/shell/child/extension path. Include protected markers, real and linked
Git metadata, unrelated files and the writable scratch control. Establish
that the policy cannot change between preflight and tool execution through
an uncoordinated writer, or reject that configuration. Failure to read the
correct candidate or establish the boundary fails closed before exposing
the candidate to an unqualified reviewer. An uncertain mid-attempt
boundary stops the attempt, quarantines evidence, and requires process,
config and candidate reconciliation. Repeat applicable checks after relevant
drift. Outer Bubblewrap is a contingency requiring its own qualification
and applicable owner decision. The recorded nested namespace path failed,
and the outer-only route lacks a qualified Copilot login-state boundary.

### Coder, test and local control

Keep a coder's writes inside the authorized managed worktree and scratch
paths, with protected user changes and Git metadata beyond its sandbox.
Control Git mutation, destructive tool routes, arbitrary shell/network
effects and credential access through host policy and safe tooling.
Compare before/after changes with the approved scope and pause on unclear
ownership or unauthorized edits within writable areas. These checks detect
drift in addition to write restrictions on protected locations. Use separate
test authorization and credentials-free test sandboxes where possible, with
explicitly vetted exceptions when a project genuinely needs external
dependencies. Deny unexpected provider routes, tool egress, hooks and
alternate remote commands. If profile isolation, egress or process
containment cannot be verified, block that mode.

Treat the local operator as trusted within their operating system account.
Isolate runner commands, sockets, state and evidence from all agent/test
tools. Authenticate local clients by OS identity and a protected control
endpoint, and map commands to the enrolled project authority. Owner-only
decisions require the registered owner authority. A single person may hold
owner and operator authority. An unrestricted process with the same OS
privileges falls outside the local threat model, so sandbox access tests
must cover control/evidence paths in addition to candidate files.

## 11. Persistence, audit and retention

Use local transactional SQLite with one workflow writer, a private artifact
directory and separate bounded I/O streams. Persist schema versions and
explicit current-state records. Append audit events in the same transaction
as related state changes. Typical keys are run ID, sequence, state version,
actor, timestamp, event type, stage, attempt and evidence references.
Expected-state and idempotency checks handle duplicate commands, response
races and late events. Use qualified local filesystem durability settings.
Seal artifacts by digest and atomic publication before referencing them from
a committed transition. Keep staged/unreferenced data private and recover
or clean it only after reconciling any active intent. A corrupt/missing
required record blocks use of that evidence.

| Durable record | Contents |
| --- | --- |
| Project, run and plan revision | Authority, project/repository/worktree identities, provider and profile policy versions, confirmed source mapping, dependencies, applicable checks and gates. |
| Attempt and session lineage | Intent, launch/exit/ownership facts, native scope, version/configuration checks, error confidence, supervised effects and reconciliation decisions. |
| Candidate and evaluation evidence | Manifest and digests, check receipts, review and findings, human decisions and their evidence, supersession/applicability records and final report reference. |
| Publication and policy changes | Intended and observed Git effects, scoped authorizations, policy-rule lifecycle and cleanup evidence. |
| Role streams/raw logs | Restricted prompt/output/error artifacts with attempt, role and stream references, availability and expiry. |

Use UTC timestamps for storage and show dates in operator context. Protect
state and logs with local access controls. Minimize secret exposure at
source. Avoid logging credentials, environment dumps and authentication
material. Keep restricted native text or diagnostics only where needed,
redact sensitive output before display or export, and escape terminal control
sequences and any user-visible markup. Native history follows its own
settings and contains potentially sensitive material. Inspect it only under
DC-01 and V-13, with exact attempt/session/account identity correlation.
Missing, rotated, truncated or inconsistent history cannot manufacture a
successful outcome or restore an unverified session.

Retain PEACH raw logs for 30 days after the run ends. Maintain recovery
information for active runs, including resumable interrupted/stopped runs.
Close an ended run with a durable end timestamp. At expiry enforce raw-log
access denial on each read, and purge original raw prompts, role output and
error-log bodies from PEACH-managed storage, including copies used for
replay. If the host was offline, resume physical cleanup on next start.
The audit trail retains source and candidate digests, summaries
and structured acceptance, finding, test, decision and failure references
without reconstructing raw logs. Mark expired references explicitly.
Portable reports use structured records and redact sensitive excerpts.
The exact post-expiry history-view fields remain B-03. Native retention
and retention dependencies remain DC-01. Document operator-managed
exports and backups as a separate exposure. Local durability and audit
consistency give recovery evidence and do not establish protection from
administrator tampering, physical power loss or storage failure.

## 12. CLI, headless operation and later clients

Provide CLI operations for project/profile inspection, plan preview and
confirmation, run start, status and follow, pause/resume/stop, retry or
switch, human responses, checkpoint takeover/release, and history/report
inspection. Use stable request and event IDs, a machine-readable mode and
bounded human-readable views. A local control channel can use a protected
Unix-domain socket. Read clients follow event cursors, receive current
state on reconnect and explicitly see stream gaps and expiry.

The first client can exit while the user-owned local runner continues.
Client disconnect has no implicit cancel or input transfer. Establish
the actual runner lifetime under the selected Ubuntu user/session
environment and chosen entry points. After loss of runner or host, use
§8. Do not make host survival, background service enrollment or SSH
disconnect guarantees before the corresponding qualification.

Expose project, plan, overall/item progress, phase/step/stage, active role,
current harness and requested/effective provider, model and effort, session
ID, review round, error, human gates, switch events and publication
status. Split live coding and review streams by run, attempt and role.
Show Running, Idle, Waiting, Blocked and Failed with a reason or next
operator action where applicable. Preserve observed operations, commands,
file changes, test results, findings and verdicts. Harness-dependent tool
activity and usage remain explicitly unknown when unavailable. Keep the
structured control/event path separate from the output spool. Drain
stdout and stderr concurrently. Slow or disconnected viewers must not
block the child. Bound framing, buffers and retention and preserve a
diagnostic on malformed, truncated or dropped output. If required evidence
cannot be captured, block the attempt result and reconcile.

| Retained surface | Design boundary and condition |
| --- | --- |
| Web | Use the same commands and event feed for project/workspace/plan selection, profile configuration, monitoring, review/fix output, lifecycle controls, approvals, takeover, and history. Apply authenticated actor-scoped access, safe path selection, protected transport and origin checks where applicable. Restrict raw views to §11. Browser terminal input needs its own qualified attach path. Release B-04 and history layout B-03 remain pending. |
| VS Code and Remote SSH | Start with the concept of Tasks using the shared CLI/control plane, workspace discovery and plan selection and reusable global/project configuration. Show separate streams and support controls and takeover. Put the runner with the target Ubuntu workspace and native profiles, with clients reconnecting to it. Prove disconnect, user-session lifetime and chosen attach/input semantics under DC-03 and applicable POC-07/I-O and V-ATTACH. |
| Multi-project concurrency | Isolate project policy, runners, workspaces, profiles/session namespaces, logs and independent controls. Permit concurrent runs on verified disjoint workspaces. Coordinate shared Git roots, native topics such as profile state/configuration and credential/quota pools where sharing is authorized. Keep independently addressable pause/resume. Storage partitioning and cross-process admission require later validation. |
| Usage and caps | Preserve qualified observed telemetry with units, attribution, source, account visibility and turn/session scope. Label reported, estimated and unknown values. Active quota detection follows the first loop. A soft limit or an estimated cost provides no hard spend bound. Enforce an authorized hard cap only through a qualified mechanism. V-14 and DC-04 precede feature claims. |

The first loop requires local operation with supported credentials and
host qualification. Hosted or multi-user operation belongs to D-02.

## 13. Optional Git publication

Per accepted step, a separately qualified publisher can offer skip or a
scoped commit-and-push action. Under the workspace and common Git locks,
derive a reviewable change set from the accepted candidate, pre-step
checkpoint and allowed history. Show diff, message, intended branch and
remote/ref, expected local and remote tips, and the full outgoing commit
range including any earlier or locally existing commits. D-01 explicitly
authorizes that proposal. An approver seeing a step-local diff also sees
the entire publication scope. If earlier uncommitted changes are required
dependencies, expose the combined diff and its provenance and require
explicit authorization of that complete scope. Pause on overlap or
unproven attribution.

Generate the authorized commit from an isolated index or verified separate
publication view. Preserve unrelated staged, unstaged and untracked work
and confirm the actual commit matches the authorized effect. Recheck the
proposal, expected refs, current candidate evidence and outgoing range
immediately before mutation and push. Use explicit destinations and
non-destructive ref updates with expected-old-tip validation. Keep force
push, implicit history changes, unqualified hooks and unauthorized
disclosure outside this capability. Write the intent before each effect
and preserve the commit ID and observed remote/ref results. A changed
proposal needs new authorization. An ambiguous push needs remote
reconciliation before any retry or further push.

Publication states include unavailable, skipped, awaiting authorization,
committing, committed locally, pushed, failed and needs reconciliation.
Record whether any local commit exists even if push fails. Publication
status does not revise the recorded acceptance. Git remains outside the
first milestone gate. V-10 uses a local bare remote and covers earlier
uncommitted dependencies, mixed and pre-staged work, rejection and unknown
effects. The dummy run may skip publication on both steps. Exercise the
fixture's Step 2-only push in a separate disposable run with a verified
Step 1 base or with an explicitly authorized complete outgoing range in
a separate test of mixed history.

## 14. Requirements and decision traceability

| Approved requirement | Design coverage | Validation or remaining detail |
| --- | --- | --- |
| §§1–2 and scope, independent reusable Python orchestrator | §§1–4, 8, 12 | V-11 then V-12. Local Ubuntu CLI first. VS Code, SSH and Web remain B-04/DC-03 scope. |
| §§3–4, official interfaces, interchangeable roles, profiles, auth, provider policy and five harnesses | §§6–7, 9–10 | V-01 scoped evidence. V-02 before Pi. V-17 before 1.0. A-02/B-01/B-02 as applicable. |
| §5, varied Markdown, confirmation, order and drift | §§3–4 | V-03/POC-02. B-05 applies per real plan. |
| §§6–7, end-to-end stages, exact coder, independent reviewers, handover/history | §§4–8, 11 | V-04, V-08, V-11/V-12, V-13. DC-01 governs native history and DC-03/V-ATTACH any native takeover. |
| §§8–9, independent review, findings, isolation and human control | §§4–5, 9–10 | V-04, V-05/PBD-02, V-08, V-15. DC-05 gates reduced supervision. |
| §10, authorized manual and automatic fallback | §§6–9 | V-07 first-loop behavior. V-16 gates 1.0. |
| §11, recovery and retention | §§3, 7–8, 11 | V-06 scoped evidence and production confirmation, V-08 and V-13. DC-01/DC-02 and B-03 remain open. |
| §12, role streams, status, supported activity and usage | §§6, 11–12 | POC-07/I-O for the modes used. V-14/DC-04 for usage and limits. |
| §13, Web control and history | §§9, 11–12 | Boundaries and capabilities identified. UI, control exposure, release placement and field-level history remain B-03/B-04/DC-01 work. |
| §14, VS Code and Remote SSH | §§7–9, 12 | Entry/interface boundaries identified. Release and concrete modes remain B-04/DC-03, with POC-07/I-O and V-ATTACH as applicable. |
| §15, isolated concurrent projects | §§2, 8, 12 | Coordination boundary identified. Parallel control/storage details and qualification remain future, under B-04. |
| §16, bounded workflow, process, permissions, expenditure and Git safety | §§4–5, 8–10, 12–13 | V-04/05/06/07/08 and PBD-02. V-10 for publication, V-14 for cap semantics, V-16 for automatic fallback. |
| §17, complete evidence and final validation | §§3–5, 11 | V-04, V-09, V-11/V-12. |
| §18, lightweight and extensible | §§2, 6, 12, 15 | New roles/workflow semantics need design and qualification when adopted. Contract fixtures, failure tests and supported-mode documentation accompany capabilities. |
| §19, research and reuse | Evidence and design decisions below | D-03/V-REUSE before adopting concrete third-party code. |

| Recorded owner decision | Design contract |
| --- | --- |
| HD-01, HD-02, HD-03, HD-14 | §§4–5 and 9 preserve audited non-PASS acceptance, independent dispute review, cumulative tests and owner judgment with evidence. |
| HD-04, HD-05, HD-06, HD-07 | §§1, 6 and 9 preserve five-harness 1.0, staged fallback, human retry and the named Pi backup qualification target. |
| HD-08, HD-10 and A-01 | §§1, 6, 9–10 and 15 enforce applicable account, provider and spend authorization. A-01 covered one synthetic subscription turn per primary profile. |
| HD-09 | §§5, 8 and 13 define the isolated-worktree default and separate, scoped optional publication. |
| HD-11, HD-12, HD-13 | §§3, 7–8 and 11 define drift reconciliation, exact resume or owner-confirmed replacement, and raw-log retention. |
| A-03 and the native-sandbox choice | §§1 and 10 use the approved baseline and the selected Copilot launch path. |

These mappings carry RC-01–16 forward under the approved baseline.
[Requirements change log](REQUIREMENTS_CHANGE_LOG.md#变更总表) ·
[Owner decision history](HUMAN_DECISIONS.md#3-既定决策和历史).

### Reference evidence and trade-offs

This design uses the existing feasibility research at its recorded
December 2026 snapshots. That research inspected pinned sources,
configuration, tests, issue reports and licenses and distinguishes source
inspection from runtime qualification. The specific source paths,
revision dates and maintenance evidence remain indexed there. No upstream
performance, operational maturity or runtime parity is inferred from the
source. [Reference-project evidence](FEASIBILITY_REVIEW.md#14-open-source-reference-project-findings) ·
[Independent source audit](FEASIBILITY_INDEPENDENT_REVIEW.md#12-open-source-reference-research-assessment) ·
[Finding dispositions](FEASIBILITY_FINDINGS_RESOLUTION.md).

| Pinned reference | Design implication |
| --- | --- |
| ralphex `6b03f36` and TAKT `7ba034d` | Learn from ralphex's bounded review and diff checks and TAKT's explicit transitions and identity-aware lost-run recovery. Checkbox conventions or a full workflow language would constrain ingestion or widen the initial surface. Keep owner-confirmed source mapping and a fixed, bounded state machine. A cap escalates. |
| crew `f329dae` and Agent Arena `fb171e8` | Worker/reviewer separation and SHA-based decisions support candidate-bound authorization. A detached review checkout alone lacks write isolation, and writer-created checkpoint commits would require separate Git authorization. Seal by manifest and enforce the reviewer boundary independently. |
| agent-dashboard `03580f3` and Agensh `9a6bac2` | Client-independent lifetimes, native events and sealed evidence help explain reattachment and capture. Begin with role-tagged CLI pipes and a local control channel. PTY relay stays mode-specific with more input-ownership and exposure controls. |
| Ralph Workflow `881937a` | Typed failure, checkpoint and recovery patterns inform adapter error evidence, manual retry and bounded fallback. Provider-specific automated retries and broad recovery machinery would complicate initial control. |

These are design concepts. Independent implementation keeps the initial
dependency surface small. For a concrete source or component reuse proposal,
trace the pinned files, nested dependencies, license/notice obligations,
security and maintenance cost through D-03/V-REUSE. The feasibility report
records the MIT, Apache-2.0 and AGPL-3.0 distinctions that affect such a
decision.

## 15. Validation, milestone evidence and mitigations

The [validation plan](TECHNICAL_VALIDATION_PLAN.md), [results](TECHNICAL_VALIDATION_RESULTS.md)
and [blocker-closure review](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md)
control gate status and scope. The design makes the checks reviewable and
keeps product and live evidence pending. Retain sanitized records of
fixture versions, relevant scope/authorization, expected and observed
results, failure causes and limitations. Begin with synthetic data and
deterministic mocks where appropriate. Use disposable Linux processes,
repositories and local remotes for boundary and recovery tests. Live calls
or a change in account, fees, provider or data require the applicable
authorization. An evidence-backed role substitution or maintained block
uses A-02 when triggered.

| Gate | Admissible evidence and stage |
| --- | --- |
| V-01 / POC-01 | Recorded PASS for the two specific authorized synthetic subscription turns, their native model/effort and usage evidence. Independent invoice and broad entitlements were outside the evidence. Runtime launch routes need their own currency of qualification. |
| V-05 / POC-05, PBD-02 | Recorded PASS for the tested Copilot native configuration. Before enabling the production reviewer, verify §10 end to end on the actual launcher and effective account/policy, including inherited approvals, saved trust and fail-closed behavior. Qualify each enabled mode and relevant changes. |
| V-06 / POC-04 | Recorded PASS for the local probes and persistent Ubuntu guest reboot. Test the product supervisor's launch gap, lock, orphan and detached process behavior, interrupted/unknown ownership, termination, external drift and restart on the intended host before relying on that path. |
| V-03 / POC-02 | At design stage review mappings of nested, bilingual, tabular and ambiguous inputs and drift consequences. Product tests must preserve source order and dependencies and stop on affected or stale evidence. |
| V-04 and V-09 / POC-03 | Review the two acceptance predicates, invalid/stale evidence and dispute/exception cases during design. Product fixtures seed major/minor issues, repetition, invalid review and a later local success with an earlier regression. Test both acceptance branches and final closure. |
| V-07 / POC-06 | Review the typed failure and effect matrix at design time. Replays and product trials must surface failures and preserve findings/workspace with no hidden retry or switch. Exercise late events and partial writes. |
| V-08 / POC-01 and POC-05 | Review the session binding, phase policy and creation-on-miss cases at design time. Qualify same-session continuation, reasserted effective role restrictions, stale/corrupt IDs and replacement for each claimed mode. |
| POC-07/I-O | Check the design's stream and cursor contract and ownership under disconnect. Verify real launch modes for stdout/stderr framing, malformed/quiet output, backpressure, cancellation and reconnect. Test SSH and native attach separately for their claimed modes. |
| V-13 / POC-04 and V-15 / POC-05 | Verify native-history integrity and retention paths, including raw-log expiry without loss of audit, and recovery of structured and prose-initiated human requests without accepting expired approvals. |
| V-02 / POC-01 | B-01, effective model/effort, account and cost evidence, seeded independent review and the applicable read-only boundary before Pi is used. |
| V-11 / POC-09 | First product milestone, the two-step dummy loop. Verify ordered implementation, strict PASS, minor finding repair, cumulative regression blocking, restart before acceptance, error/manual switching and verified absence of overlapping CLI processes. Exercise optional Git separately under V-10. |
| V-12 / POC-10 | After V-11, run a representative step from PEACH's separately confirmed plan in an isolated worktree (B-02/B-05 apply). Verify implement/test/review/fix, evidence persistence, restart and no replay of an accepted step. |
| V-10 / POC-08; V-14 / POC-07; V-ATTACH; V-REUSE | Gate their actual feature before exposure or (for V-REUSE) before source adoption. Validate approved Git scope/effects, usage sources/caps, attach/input ownership, and pinned license/security obligations respectively. |
| V-16 / POC-06 and V-17 | Before 1.0, prove all trigger eligibility branches, authorized cost/provider, shared entitlement handling, state/finding continuity and stop-on-uncertain behavior. Qualify supported roles/modes for all five named harnesses. |

For unattended real work, V-03, V-04, V-07, V-08, V-09, applicable V-13 and
V-15 and the selected POC-07/I-O paths must have applicable product
evidence, alongside the production reviewer and process boundaries and
the real-project approvals. Design-stage checks do not replace those
trials. Run conformance tests for adapter contracts, store and control
idempotence, staged/crash-point recovery, security and credential
boundaries, and document supported profiles and operating limits for
enabled capabilities.

### Design-stage walkthroughs

The fixture is an intentionally incomplete local Python target. The
following source-to-state walkthroughs are design checks. They use the
fixture's plan and scenarios as written and leave runtime validation open.
[Fixture plan](../tests/fixtures/closed_loop_dummy_project/PLAN.md) ·
[Fixture setup](../tests/fixtures/closed_loop_dummy_project/README.md) ·
[E2E scenarios](../tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md).

| Input or observed condition | Expected state/evidence |
| --- | --- |
| Confirm Step 1 (lines 7–25) and Step 2 (lines 27–46), retaining each listed obligation and check. | Step 1 uses the calculator checks. Step 2 uses the calculator command again, its own CLI command and the full suite. Keep the fixture's independent zero-finding criterion, which precludes accepting that fixture step with a valid finding excused as a review exception. Use a separate synthetic case for the Owner exception. |
| Step 1 tests pass and review reports the seeded minor finding. | Valid FAIL leaves the step incomplete. A fix uses the verified coder session. The next evaluation needs fresh tests and independent clean review. |
| Step 2's CLI check passes and a previous calculator check fails. | Neither acceptance path nor publication of the unaccepted step advances. Repair/retest occurs on a new candidate. |
| Owner disputes a finding, or approves an exception on a plan that permits it. | Preserve the original judgment. A dismissal requires an independent finding disposition and subsequent clean review. A permitted exception produces a separate non-PASS record and still awaits passing tests and required criterion/approval decisions. |
| Restart after the Step 1 check receipt but before review. | A correlated sealed result and unchanged evaluation can continue at review after process and input checks. An uncertain process or changed candidate requires reconciliation before any reviewer/coder launch. |
| Substantive edit to Step 1 after its acceptance. | Pause, show the effect on Step 2 and its cumulative checks, and wait for approved remapping and explicitly scoped revalidation. |
| Error from the controllable adapter, then wrong native ID or a proposed backup. | Report the error, preserve findings, reconcile process effects. Reject mismatched exact resume. Launch only after required owner authorization, qualification and approved handover. |
| Watcher disconnects while a role is active, then reconnects. | The same attempt is observed by event cursor. Backpressure or a gap is visible. No second process is spawned as a consequence of following the run. |

### Operational limits

Process and sandbox controls depend on the qualified host, executable and
configuration. Shared configuration races block the affected profile.
Concurrent external edits or unverified native evidence can extend
reconciliation. Cumulative tests consume more time as the plan grows, and
independent review can still miss defects or fail to converge. Use bounded
loops, explicit checkpoints and observable criteria. Account availability,
usage and billing may change and require renewed evidence. A recorded
guest reboot does not establish physical host or storage durability.
Distributed effects, charges and publication acknowledgments can remain
ambiguous. Keep human reconciliation and DC-02 recovery objectives
explicit. [Feasibility risk register](FEASIBILITY_REVIEW.md#15-technical-risks-and-hidden-complexities).

## 16. Open decisions, obligations and independent review

### Owner inputs by trigger

| Decision | Input and deadline |
| --- | --- |
| A-02, B-01 | A-02 when a failed primary path requires profile, role or scope change. B-01 before live Pi qualification or fallback enablement. A-01 is already consumed for its recorded runs. |
| B-02, B-05 | Before sending real project content, approve its provider list. Before real execution including self-hosting, confirm the plan, required checks and human criteria. |
| B-03, DC-01 | Before history-view finalization, choose the post-expiry fields. Before relying on native history, decide each profile's native retention/access and recovery use. The PEACH 30-day policy is already approved. |
| B-04, DC-03, DC-04 | Before committing affected releases, assign Web, VS Code, Remote SSH, multi-project and usage scope to releases. Choose concrete app/SSH/takeover modes and usage/cap semantics before claiming those features. |
| DC-02, DC-05 | Establish tolerated recovery time/data loss from evidence before setting the recovery contract. Set review error/convergence thresholds before reducing supervision. |
| D-01, D-02, D-03 | Authorize each exact Git publication before mutation. Decide hosting/multi-user authority or third-party source reuse only if those proposals are pursued. |

### Findings and open validation

- **PBD-01.** The baseline is persisted in `3aa40f4`. This design checked
  its worktree and Git identities. The recorded finding still awaits
  independent verification of the persistence correction.
- **PBD-02.** V-05 remains scoped PASS. The production launcher, inherited
  state, role-rule lifecycle and fail-closed launch/resume require §10 and
  §15 evidence. Exact resume, containment and coder/test security also
  require product qualification.
- **IR-01, RR-01 and RIR-03.** The current feasibility report's acceptance
  wording and log/history language, and the README link and Agent Arena
  listing, reflect documentary corrections. The earlier review findings
  and verdicts remain in history and the corrections remain queued for
  independent verification. B-03/DC-01 remain open for RR-01's
  history details. IR-01 behavior requires V-04. RIR-02's authority
  question is governed by A-03. [Readiness assessment](SYSTEM_DESIGN_READINESS.md).
- **Validation obligations.** Review V-03, V-04, V-07, V-08 and
  POC-07/I-O contracts now. Apply §15 for production proof, V-11 before
  V-12, later enablement checks, and V-16/V-17 before 1.0.

### Independent review checklist

- Verify the A-03 blob, baseline commit, source order, RC/HD mappings and
  current closure evidence. Check the pending documentary findings at
  their recorded scope.
- Walk every acceptance and failure branch, including malformed and stale
  evidence, minor findings, independent dismissals, overrides, cumulative
  regression, mandatory approval rejection and final closure.
- Challenge attempt admission and restart across launch gaps, stale PID
  identity, detached children, configuration changes and lost results.
  Check the separately qualified boundaries for exact resume, replacement,
  handover, control ownership, Git mutation and uncertain side effects.
- Check that the actual Copilot launch/resume contract remains fail-closed
  through inherited grants, saved trust, user-level rule cleanup,
  unqualified egress or credential access and unverified configuration.
- Check retention and split stream semantics, staged milestones, feature
  gates, owner-decision timing and unsupported claims. Classify runtime
  evidence gaps by their enablement stage.

### Prompt for the independent system-design reviewer

```text
Act as the independent system-design reviewer for PEACH. Be a separate
agent from the design author. Work in /home/yu/Desktop/Python/peach-harness.
Read AGENTS.md and docs/PROJECT_CONTEXT.md at the start. Inspect Git status
before editing and preserve all existing changes.

Required inputs
- docs/SYSTEM_DESIGN_20261203.md
- docs/PROJECT_REQUIREMENTS.md
- docs/HUMAN_DECISIONS.md
- docs/REQUIREMENTS_CHANGE_LOG.md
- docs/FEASIBILITY_REVIEW.md
- docs/FEASIBILITY_INDEPENDENT_REVIEW.md (especially Round 2)
- docs/FEASIBILITY_FINDINGS_RESOLUTION.md
- docs/REQUIREMENTS_INDEPENDENT_REVIEW.md
- docs/TECHNICAL_VALIDATION_PLAN.md
- docs/TECHNICAL_VALIDATION_RESULTS.md
- docs/SYSTEM_DESIGN_READINESS.md
- docs/PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md
- docs/PROJECT_CONTEXT.md
- tests/fixtures/closed_loop_dummy_project/README.md
- tests/fixtures/closed_loop_dummy_project/PLAN.md
- tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md
- README.md for RIR-03 and relevant Git history, including 3aa40f4

Independently compare the design and staged gates with the A-03 baseline.
Verify that the requirements file and persisted baseline match Git blob
372d07cdc8fa803d20b8b36db569e32639934f9c. Review PBD-01 persistence and
the IR-01, RR-01 and RIR-03 documentary corrections against the current
files. Preserve the original finding IDs, review scope and historical
verdicts. Keep B-03 and DC-01 pending. Treat PBD-02 as actual launcher
qualification. A design review cannot confer that qualification.

Check the design's §16 checklist. Trace requirements and decisions, then
walk positive and negative examples for plan drift, candidate and
cumulative test binding, strict PASS, independent finding disposition,
owner-only non-PASS acceptance, stage boundaries and final closure.
Challenge launch races, orphan and detached writers, stale PID reuse,
resume and replacement identity, lifecycle and rule recovery, reviewer
trust and credentials, scoped publication, and log expiry. Trace first
loop, dummy then self-hosting, Pi qualification, unattended gates, V-16
and V-17, and pending release placement.

Create docs/SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md for review on
2026-12-03. If performed on another date, use the actual Australia/Melbourne
review creation date as the YYYYMMDD suffix. Update CHANGELOG.md with
dated per-file entries for the review and the changelog. These are the
only permitted file changes. Record the design snapshot or digest,
evidence reviewed, concrete findings with stable IDs, severity and source
locations, affected requirements, impact, minimum corrective action and
the stage each finding blocks. Identify open assumptions and owner inputs.

Report both verdicts using the labels below.
- Design quality — PASS or FAIL.
- Readiness to begin implementation planning — READY FOR IMPLEMENTATION
  PLANNING or NOT READY FOR IMPLEMENTATION PLANNING.

Explain both verdicts and any conditions without conflating them with
authorization or production capability. List checks performed and
remaining evidence limits. If review fails, give the design author
actionable correction targets. Do not amend requirements, decisions or
design. Do not implement, write an implementation plan, change system
settings or authentication, inspect credentials, install software, make
live model calls, commit or push. Return the report and stop after review.
```
