# PEACH implementation plan

Draft for independent plan review and owner confirmation · 2026-12-03
(Australia/Melbourne)

## Baseline and execution authority

The baseline identities and review verdicts below describe the original
reviewed snapshots. The 2026-12-07 owner-authorized self-review amendment in
the current requirements, design and IP-06C is a subsequent change; it has
not been independently reviewed or implemented by those prior verdicts. The
HD-15 manual-equivalent bootstrap amendment is also subsequent and is not
covered by the original plan or design review verdicts.

| Input | Verified baseline |
| --- | --- |
| A-03 [Project Requirements](PROJECT_REQUIREMENTS.md) §§1–19 and scope | Worktree, HEAD and baseline commit `3aa40f4` resolve to Git blob `372d07cdc8fa803d20b8b36db569e32639934f9c`. |
| [System design](SYSTEM_DESIGN_20261203.md) | Worktree and HEAD resolve to Git blob `8200306b6ce82b35e080f52a81c6b9325b0093bb`. Its SHA-256 is `2ad1e5d25347f21167307081252c3fd8bc27b4d8bdd2ec12905acc40240d028c`. Both match the [independent design review](SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md), which found design quality PASS and READY FOR IMPLEMENTATION PLANNING. |
| [Owner decisions](HUMAN_DECISIONS.md), [requirements changes](REQUIREMENTS_CHANGE_LOG.md), [validation plan](TECHNICAL_VALIDATION_PLAN.md), [results](TECHNICAL_VALIDATION_RESULTS.md) | PBD-01 is verified closed. V-01, V-05 and V-06 are PASS within their recorded synthetic-turn, sandbox and process-probe scopes. The actual Copilot launcher and resume path still require PBD-02. Product and live qualification gates require their own evidence. |
| Dummy project | The fixture [README](../tests/fixtures/closed_loop_dummy_project/README.md), [plan](../tests/fixtures/closed_loop_dummy_project/PLAN.md) and [E2E scenarios](../tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md) govern V-11. |

The owner first authorizes implementation of the reviewed and confirmed plan.
B-05 also binds the exact source and execution revision, ordered step mapping,
scope, required checks and judgment criteria for the PEACH project run.
Before any real-project disclosure, B-02 binds the PEACH project's provider
allowlist to the approved role profiles and data scope. Account, provider,
mode, billing and live-request authority are checked separately, including
for dummy runs that use real providers. A-01 was consumed by its recorded
synthetic turns. Where a paid request is proposed, HD-08 requires the named
account, provider and an enforceable approved maximum extra spend.

The implementation source consists of the ordered execution steps below. The
requirements trace for pending capabilities gives future scope to reconcile
when the owner approves a plan amendment. The proposed Python paths and test
names are for owner confirmation under B-05. Use Ubuntu, a headless Python
runner and local CLI from the first loop. Leave existing user changes in
place. Carry the research and clean-room implementation decisions from design
§14. Proposed third-party source or component reuse requires D-03 and
V-REUSE before adoption.

## Execution and handoff

| Steps in source order | Executor | Required evidence at the boundary |
| --- | --- | --- |
| IP-01A through IP-07D, in source order | Authorized bootstrap implementer, independent reviewers and operator | One acceptance per execution step. IP-07A through IP-07D prove the CLI, pinned runner packaging, receipt import and deterministic dummy tests. |
| **IP-08 — Accept V-11 and authorize the PEACH run** | Bootstrap implementer and operator exercise the supervised manual-equivalent path. PEACH runs the dummy fixture. | **Bootstrap cutoff.** Complete the V-11 workflow exercise and record any HD-15 exception as `accepted_by_owner`, not ordinary PASS. Retain actual sequential CLI/process evidence, verified bootstrap checkpoints, and B-02/B-05 and one-shot live-run authority. Do not claim V-05/PBD-02 or hardened production readiness. Acceptance makes IP-09 the first unfinished step of the original PEACH plan. |
| **IP-09 — Explain the next checkpoint in CLI status** | **Pinned bootstrap PEACH runner**, supervised, on an owner-approved PEACH candidate worktree | **First self-hosted pilot.** Exercise V-12 exact-candidate work, independent review, cumulative tests, durable checkpointing, restart and resumption at IP-09H. The HD-15 outcome is a bounded owner-accepted pilot checkpoint, not ordinary PASS or V-12 qualification. Use the manual-equivalent path only through this bounded step. |
| **IP-09H — Harden reviewer and process boundaries** | PEACH after its first accepted self-run; owner-supervised implementation | Complete the deferred reviewer-policy and process-recovery hardening. Independently review the design and qualify the actual launcher, inherited grants/saved trust, cancellation/recovery and applicable I/O. PBD-02/V-05 and required recovery evidence gate any unattended or wider use. |
| IP-10A–C, IP-11A–C, IP-12A–C, IP-13A–B | PEACH, initially supervised | Depends on IP-09H for any automatic or unattended role launch. Qualify runner promotion and recovery. Complete extended workflow, history and human-gate evidence. Record the boundaries for unattended use. |
| IP-14A–B, IP-15A–B, IP-16A–B, IP-17A–B, IP-18, IP-19 and final validation | PEACH, under the same confirmed plan | Qualify Pi and the additional harnesses, prove automatic fallback, verify both 1.0 gates, then close the original plan and seal its report. Waiting on a gate preserves the PEACH checkpoint and executor. |

### Bring the bootstrap evidence into the original plan

1. During bootstrap, keep explicit acceptance receipts for every executable
   step from IP-01A through IP-08 in source order. For each, seal the source
   span and item IDs, candidate manifest and bytes, base/scope, evaluation,
   independent review lineage,
   observed cumulative check receipts, findings and their dispositions,
   criteria, and authorizations. Record the externally run bootstrap
   provenance. Use the same acceptance predicates as the PEACH run.
   Keep the V-11 dummy run and its final report as linked qualification
   evidence with its own project/run identity.
2. Package the exact IP-08 accepted PEACH source as the bootstrap runner
   (`R0`) and as a verified input for the PEACH worktree. Start the candidate
   worktree from an owner-approved Git base. If accepted bootstrap changes
   are uncommitted, import the sealed, owner-approved bootstrap delta,
   verify the resulting manifest and record its provenance. Creating this
   local worktree and packaging accepted bytes require no publication.
   Preserve the owner's checkout and index. Protect the authoritative plan
   path, pin the confirmed source and watch that path and declared inputs
   for drift while the candidate evolves.
3. At the start of the self-run, `R0` previews the complete plan and validates
   the owner-confirmed mapping and import preview. Verify the ordered
   contiguous executable prefix IP-01A through IP-08, original dispositions
   and exact evidence links, continuity from earlier seals to the initial PEACH
   candidate, applicable earlier check definitions, scope and owner
   decisions. The owner confirms per-item applicability and the run's
   workspace and initial candidate. The final IP-08 receipt is sealed
   independently before import. IP-07C exercises the transaction using
   disposable receipts, so acceptance of IP-08 does not depend on a
   production import of its own acceptance.
4. Import into the new PEACH run in one audited, replay-safe transaction.
   A retry with the same evidence is idempotent. A missing, altered, stale,
   reordered, unauthorized or inapplicable receipt blocks the import and
   surfaces the discrepancies. The verifier consumes the actual artifacts
   and recorded decisions. It rejects arbitrary completed flags, ledger
   edits and imports of non-prefix work. Preserve historical IDs and source
   links, and retain the cumulative checks for the entire imported prefix.
   Dispatch selects IP-09 using normal eligibility. Re-running their required
   tests on subsequent candidates is part of cumulative verification.

### What one coding session receives

Each execution step gets a fresh coder session and one bounded change. Its
brief contains the step ID and source excerpt, required input evidence and
interface contracts, files to inspect or change, acceptance checks, and the
applicable owner, safety and trace references. Attach the approved predecessor
handover and point to the relevant design sections. Fetch additional sources on
demand. Keep full diffs, transcripts and test output in their evidence store
and pass pointers and relevant failure excerpts. Independent reviewers still
get the exact sealed candidate and the authoritative evidence.

Use an observable effective context window and compaction threshold from the
approved Codex profile when available. V-01 recorded Luna's effective model
and effort, and its effective context window remains unmeasured in that trial.
Start with a small brief and room for code reads, test output, fixes and
handover. Treat repeated compaction, failures spanning several subsystems,
or a required change outside the listed files as scope signals. Preserve the
checkpoint and use owner-confirmed plan reconciliation if further work needs
a new step or broader scope. Keep a fix or handover in the same step's qualified session
using the existing recovery contract. Shared verification can run many
checks while the model receives the summarized receipts and relevant failures.

Use this brief for the bootstrap implementer as well as for PEACH-generated
implementation prompts.

```text
Implement only the confirmed execution step <ID> in the authorized worktree.
Use the attached source excerpt, approved target files and dependency evidence.
Read the linked contract sections as needed. Verify the listed active checks.
Hand back the changed paths, observed checks, unresolved issues and evidence
links. If the scope or required evidence is uncertain, preserve the current
checkpoint and explain the decision needed before continuing.
```

### Contract for every implementation step

- **Candidate and tests.** Seal a quiescent snapshot and its base,
  worktree/Git identity and policy-visible input manifest. Bind the
  evaluation to the run, confirmed plan revision, candidate, required
  checks and gates. Reviewer and sandboxed trusted test execution each
  receive a verified view derived from those bytes, with isolated scratch.
  Keep the control plane, audit and credentials outside both views.
  Observe each check using the authorized command, environment, working
  directory and actual output/exit. Store its check, evaluation, candidate,
  environment and attempt IDs. Run the current step's checks plus every
  applicable required check of previously accepted steps, including
  owner-accepted and imported steps. Deduplicate only identical definitions
  with all source links retained. A candidate fix or owner rejection starts
  a fresh evaluation even when bytes return to the same digest. Missing,
  skipped, failed, tampered or stale checks block both acceptance paths.
- **Independent review and owner decisions.** Send the coder's proposed
  review prompt under a runner-authored envelope with original plan excerpts,
  criteria, scope, actual code/diff, observed checks and prior findings. Use
  a qualified read-only independent reviewer with a fresh session per round.
  Ordinary `accepted_pass` requires a valid independent zero-finding PASS,
  all tests, criteria and approvals. A valid FAIL includes actionable
  findings. All severities block ordinary PASS until resolved or
  independently dismissed on evidence, followed by a fresh clean review.
  Retain original judgments and have the owner decide unresolved disputes.
  PASS with findings, malformed or contradictory results, bad provenance,
  timeout and execution failure enter invalid/failed recovery. The separate
  `accepted_by_owner` path records a scoped review override or waiver,
  original verdict, affected findings, rationale and owner identity. It
  remains non-PASS and requires the same cumulative tests, criteria and
  approvals. Evidence-based owner judgments are recorded separately.
  Security, authorization and unknown process effects must be resolved
  through their own gates. Bound review/fix cycles and escalate repetition
  or lack of progress. Review FAIL can trigger repair or escalation.
- **Sequencing and resume.** Use a fresh coder per step and exact resume
  for a fix, human-response turn or read-scoped handover. Verify the full
  native ID, account/store, worktree, checkpoint, revision and effective
  policy. An unavailable or uncertain session pauses for an
  owner-confirmed replacement with existing changes, open findings and
  lineage. Before any next actor starts, prove the prior CLI and every
  contained descendant exited and reconcile effects. Preserve and identify
  unknown effects before retry or switch. Expose role-separated output and
  durable findings, decisions and diagnostics. On plan or candidate drift,
  pause at a safe checkpoint and show affected evidence. An approved
  amendment requires item-by-item applicability and scoped revalidation.
- **Required checks and receipts.** Activate each listed `test_*.py` on the
  execution row that introduces it, or on its standalone step. Run it with
  `python3 -m unittest discover -s tests -p '<filename>' -v` from the
  candidate root. Earlier activated checks remain cumulative. Add test cases
  in the slice that delivers the associated behavior. Mandatory integration,
  host and live qualification trials named in the steps produce separate
  gate receipts with their host, executable, launch policy, role and
  authorization fingerprints. Each stage checks current applicability.
  Re-run affected trials on relevant change with current authority. If B-05
  makes a trial a required acceptance check, run it against every applicable
  evaluation. Record missing authorization at a blocked checkpoint.
- **Holding a run.** The runner records the runner pin, run, revision, step,
  stage, candidate/evaluation, attempt/session lineage, outstanding findings,
  effect and ownership facts, required gate, approving actor or qualifying
  role and expected evidence. It verifies purview and freshness on response,
  rechecks the candidate and other dependencies, and resumes that checkpoint
  through PEACH. An operator may authorize, supervise, observe a protected
  probe or reconcile effects. PEACH retains responsibility for dispatch,
  evidence validation, acceptance and advancement after the cutoff. Host or
  live qualification that needs a separate isolated probe runs at a
  quiescent parent checkpoint under the applicable authority, with its result
  imported as a gate receipt. Keep mutable candidate code and probes away
  from the live ledger and credentials except through an explicitly
  qualified native authentication route.

## Ordered implementation steps

A heading with an execution table names a milestone. Its table rows are the
execution steps, in the order shown. Each row owns the listed changes, has its
own coding session, independent review and test receipts, and applies the
parent milestone's relevant gates and change IDs. Trace cells use R for
requirements and D for the reviewed design. The parent text describes the
combined contract. Its acceptance and qualification obligations bind the last
row and are checked before dispatch outside the milestone. Resolve dependency
references to milestone completion using that last row and its gate receipts.
IP-08, IP-09, IP-18 and IP-19 are standalone execution steps. The owner confirms
this interpretation in the source mapping. The CLI preview shows one eligible
step ID at a time, with milestone IDs available for progress and reporting.

### IP-01 — Establish state, workspace and audit storage

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-01A | Start of the confirmed plan | `pyproject.toml`, `peach/state.py`, `peach/artifacts.py` | `test_state_store.py`. Commit one transition and audit event together, reject duplicate commands, and reopen after an interrupted artifact write. | R §§2, 11. D §§2, 11. V-06/V-13. |
| IP-01B | IP-01A | `peach/workspace.py` and disposable Git fixtures | `test_state_workspace.py`. Prove worktree identity and alias rejection, preserve a dirty primary checkout, and apply only an authorized sealed bootstrap delta. | R §§11, 15–16. D §§5, 8. V-06. |
| IP-01C | IP-01B | State and artifact read/cleanup paths | `test_raw_log_expiry.py`. Protect active/resumable data, expire ended-run raw reads and copies, and retain audit records. The owner approves required imports and worktree scope before any real use. | R §§11, 13, 17. D §11. V-13. |

- **Dependencies** — Owner authorization to execute the reviewed plan.
- **Deliverables and files** — Lightweight Python package and test entry
  point in `pyproject.toml`. Add `peach/state.py`,
  `peach/workspace.py` and `peach/artifacts.py` for the SQLite state
  foundation, transition/event transactions, artifact seals, private paths
  and managed worktree identity. Store a run's end time and apply the
  PEACH 30-day raw-log read/cleanup boundary before real runs.
- **Required tests** — `test_state_workspace.py` covers transaction crash,
  duplicate commands, missing/tampered artifacts, aliased workspace identity,
  dirty checkout and scoped bootstrap delta import, and active versus expired
  raw reads with the audit record retained.
- **Acceptance and gates** — Derive a separate worktree from the approved
  base and keep existing staged, unstaged and untracked user content intact.
  Reopen durable state and recover or block on partial effects. The owner
  approves the base, any imported existing changes and managed paths.
- **Trace** — Requirements §§1–2, 11, 15–19, RC-10/13. Design §§2, 5, 8, 11,
  14. Validation V-06, V-13 and conditional V-REUSE.

### IP-02 — Confirm plan mapping and detect drift

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-02A | IP-01C | `peach/plan.py` source mapping and fixture inputs | `test_plan_mapping.py`. Map nested, bilingual, tabular and ambiguous inputs to source order, stable items, checks and gate definitions. Confirm that only explicitly designated execution rows and standalone steps of this plan become sessions. | R §5. D §3. V-03. |
| IP-02B | IP-02A | Confirmation and revision handling in `peach/plan.py` | `test_plan.py`. Persist the approved mapping, reject cyclic and stale inputs, and preview drift effects. Only qualified presentation changes carry the revision without renewed owner confirmation. | R §§5, 11, 17. D §§3–4. V-03. |

- **Dependencies** — IP-01.
- **Deliverables and files** — `peach/plan.py` and plan fixtures under
  `tests/fixtures/` for source spans, stable item IDs, ordered dependencies,
  explicit ambiguity and confirmation, the presentation/execution revision
  split and impacted-evidence previews.
- **Required tests** — `test_plan.py` covers nested, bilingual and tabular
  input, hidden or ambiguous dependencies, cycles, missing references,
  fences, the dummy plan and the milestone, execution row and standalone
  source spans of this plan. Exercise safe
  formatting, substantive and uncertain drift, partial updates, deleted
  source and stale approvals on restart.
- **Acceptance and gates** — Every original task and criterion maps to the
  source in order. Only proven formatting-only edits may carry the revision
  forward directly. Other changes stop pending owner reconciliation and
  an explicit applicability decision. Confirm the fixture mapping now and
  collect B-05 on the actual PEACH plan at IP-08.
- **Trace** — Requirements §§5–6, 11, 17, RC-03. Design §§3–4. Validation
  V-03/POC-02.

### IP-03 — Seal the exact candidate and execute cumulative checks

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-03A | IP-02B | `peach/candidate.py` and sealed file fixtures | `test_candidate_seal.py`. Produce identical authorized review and test input bytes from a seal, reject blocked file types and quarantine a changed manifest. | R §§8, 11, 16–17. D §5. V-04/V-09. |
| IP-03B | IP-03A | Test execution and receipt issuance in `peach/checks.py` | `test_check_receipts.py`. Issue observed receipts tied to attempt, evaluation, exact candidate and environment. Use a disposable test policy and bind dispatch to the qualified supervisor before product use. | R §§6, 16–17. D §§4–5, 10. V-04/V-09. |
| IP-03C | IP-03B | Required-check selection and receipt verification in `peach/checks.py` | `test_candidate_checks.py`. Compute the cumulative set, retain equivalent source references, and block missing, stale, skipped or regressed checks. | R §§6, 11, 17. D §§4–5. V-09. |

- **Dependencies** — IP-01, IP-02.
- **Deliverables and files** — `peach/candidate.py` and `peach/checks.py`
  for policy-visible manifests, isolated materialization, evaluation IDs,
  scoped test definitions and independently observed receipts.
- **Required tests** — `test_candidate_checks.py` covers additions, deletions,
  modes, authorized untracked files, excluded inputs, unsafe links or file
  types, capture races, tampered and stale receipts, protected inputs,
  skips and a later check passing while an earlier required check fails.
- **Acceptance and gates** — Reproduce the same review and test input bytes
  from the seal. Reject mismatch, unexplained mutations and unqualified
  inputs. Evaluate actual current cumulative receipts. Confirm test
  execution policy and any exceptional test dependencies before use.
- **Trace** — Requirements §§6, 8, 11, 16–17, RC-04/15. Design §§4–5, 10–11.
  Validation V-04, V-09/POC-03.

### IP-04 — Own process launch, containment and cancellation

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-04A | IP-03C | Launch intent, permits and ownership in `peach/supervisor.py` and `peach/launch_guard.py` | `test_launch_ownership.py`. Use controlled fixtures to reject a duplicate controller and stale permits, resolve workspace aliases and distinguish boot/PID/start-time identity. | R §§6, 11, 15–16. D §8. V-06. |
| IP-04B | IP-04A | Same-user supervised process ownership and recovery in `peach/supervisor.py` and `peach/launch_guard.py` | `test_supervisor.py`. For the HD-15 bootstrap only, launch the configured CLI under the current user's systemd scope, serialize attempts, observe exact unit/cgroup and process identity, stop only that scope, and preserve an unresolved checkpoint after uncertain exit. Record the limited V-06 evidence; do not claim hostile same-UID containment. | R §§6, 11, 16. D §§8, 10. V-06/V-07, HD-15. |
| IP-04C | IP-04B | `peach/streams.py` | `test_streams.py`. Observe split role output, bounded framing, cancellation and reconnect with the existing attempt guard. Record local I/O evidence and carry real adapter-mode I/O trials to IP-05. | R §§12, 16. D §§8, 11–12. POC-07/I-O. |

**Owner-authorized bootstrap mode (HD-15, 2026-12-07).** Before PEACH's first
self-iteration, reproduce the owner's manual workflow with the already
configured CLI under the current user, one process at a time. The reviewer
prompt requests read-only behavior, but the bootstrap does not claim that
filesystem or tool permissions enforce it. Do not copy credentials, change CLI
login/configuration, add a VM, or automatically retry a failed provider call.
Capture the selected workspace state before and after each role; persistent
reviewer changes invalidate that review and require reconciliation. Keep the
owner present for run approval, review and recovery. This is a temporary,
scoped pilot and not a substitute for V-05/PBD-02, hardened containment or
unattended qualification. IP-09 is the planned self-iteration cutoff; complete
the deferred hardening design and qualification before unattended or wider
use. The prior rootless/VM investigation is retained as deferred research in
the [IP-04B proposal](IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md), not a
requirement for this bootstrap path.

- **Dependencies** — IP-01, IP-03.
- **Deliverables and files** — `peach/supervisor.py`,
  `peach/launch_guard.py` and `peach/streams.py` for durable launch intent,
  guard permits fenced against stale launchers, workspace/common Git and
  configuration locking, current-user systemd-scope tracking for the
  supervised HD-15 path, incremental role-tagged output, cancellation and
  restart reconciliation. Hard same-UID containment is deferred to IP-09H.
- **Required tests** — `test_supervisor.py` exercises the launch gap,
  duplicate controller, boot/PID/start-time mismatch, controller crash,
  orphan and detached children, blocked termination, changed workspace and
  quiescence. `test_streams.py` covers split stdout/stderr, long, malformed
  and silent streams, backpressure, late events and cancel/reconnect.
  Exercise the actual guard and containment on the target Ubuntu host,
  including a controlled restart or qualified equivalent Ubuntu setup.
- **Acceptance and gates** — For HD-15, prove that stale permits and unresolved
  intents block a second attempt, observe the exact user scope/cgroup and its
  normal detached descendants, and stop only that scope. Require observed
  process exit before advancing; uncertainty retains the checkpoint and
  pauses. Retain candidate changes across restart without signaling unrelated
  processes. Record bootstrap process and I/O evidence without claiming
  hostile same-UID containment or production V-06. Complete those hardened
  claims only after IP-09H.
- **Trace** — Requirements §§6, 11–12, 15–16, RC-04/10/12. Design §§8, 11–12,
  15. Validation V-06/POC-04, V-07, POC-07/I-O.

### IP-05 — Qualify the Codex coder and production Copilot reviewer

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-05A | IP-04C | `peach/profiles.py`, `peach/adapters/base.py` | `test_profile_contract.py`. Register versioned role bindings, reject mandatory attestation/policy mismatches, and correlate events and terminal evidence on fixture data. | R §§3–4, 16. D §§6, 10. V-01. |
| IP-05B | IP-05A | `peach/adapters/codex.py`, `peach/sessions.py` | `test_codex_adapter.py`. Implement the Codex fresh/verified-resume and read-scoped handover paths, reject wrong or missing IDs and qualify the actual coding boundary and use mode under authorized trial scope. | R §§4, 7, 16. D §§6–8, 10. V-01/V-08. |
| IP-05C | IP-05B | `peach/reviewer_policy.py` | `test_reviewer_rules.py`. Record and serialize user-level rule intent, verify effective grants and trust, protect until quiescent, and recover interrupted cleanup. Use local fixtures for this slice. | R §§8, 16. D §10. V-05/PBD-02. |
| IP-05D | IP-05C | `peach/adapters/copilot.py` and existing session interfaces | `test_copilot_adapter.py`. Build initial and exact-resume argv to match the user's already configured manual CLI mode, preserve exact session provenance, and do not modify user configuration. The hardened `--sandbox`/policy contract remains for IP-09H; bootstrap prompt-only behavior is not hard isolation. | R §§7–8, 16. D §§6–7, 10. Bootstrap mode under HD-15; hardened V-05/PBD-02 at IP-09H. |
| IP-05E | IP-05D | Manual-equivalent role qualification fixtures and private receipts | `test_primary_adapters.py` and `test_reviewer_policy.py`. Qualify the exact user-configured CLI modes used by the supervised bootstrap, including current V-01 applicability, exact resume where used, sequential process/I-O observations and workspace before/after reconciliation. The reviewer prompt requests read-only behavior; fixtures and prompt inspection do not prove write prevention. PBD-02 remains a later hardening gate. Record the executable/version actually observed for traceability; do not pin or downgrade a user's CLI solely because it updated. Assess whether an update changes relevant behavior or invalidates evidence, and scope evidence to what was actually observed. | R §§3–4, 7–8, 12, 16. D §§6–8, 10, 15. V-01, applicable V-08/I-O; V-05/PBD-02 deferred for hardened mode. |

- **Dependencies** — IP-03, IP-04.
- **Deliverables and files** — `peach/profiles.py`, `peach/sessions.py`,
  `peach/adapters/{base,codex,copilot}.py` and
  `peach/reviewer_policy.py` for role adapter contracts,
  normalized verified events, profile/account/billing pins, fresh and exact
  resume modes, the supervised manual-equivalent launcher and the deferred
  hardened permission rule lifecycle.
  Initial targets are Codex `gpt-6-luna`/`xhigh` and Copilot CLI
  `mai-code-2-flash`/`max`, scoped to presently qualified routes.
CLI versions are observations for evidence identity, not user-facing pins;
an update alone does not require a downgrade or become an acceptance blocker.
Reassess only the affected claims when an update changes a relevant behavior or
contract, and do not extend evidence beyond the executable/version and mode
actually observed.
- **Required tests** — `test_primary_adapters.py` covers runtime attestation,
  terminal provenance, incorrect/truncated IDs, wrong account or worktree,
  creation-on-miss, phase overrides and scoped handover.
  `test_reviewer_policy.py` preserves fixtures for initial/resumed launches,
  inherited approvals, saved trust, unknown layers, concurrent edits and
  interrupted rule cleanup; these are hardening-contract fixtures, not the
  HD-15 bootstrap acceptance. Run target-host observation of the exact
  integrated CLI modes, process scope, session binding, prompt and workspace
  before/after state. Defer enforced protected-write and read/egress denial
  across tool, child, hook, plugin and MCP routes to IP-09H.
- **Acceptance and gates** — For the HD-15 bootstrap only, record the actual
  CLI executable/version, adapter mode, user-configured account/configuration
  reference, host, workspace/candidate, attempt, prompt, session and observed
  process/I-O facts. Run one role at a time. Compare workspace state after
  review; any persistent change or uncertain process result pauses acceptance
  and requires reconciliation. Do not call this enforced read-only, PBD-02,
  V-05 or hardened production qualification. Preserve the existing one-shot
  synthetic provider authorization and stop on the first failure without
  retries. Defer effective inherited-grant/saved-trust denial, hard read-only
  and same-UID boundary proof to the post-IP-09 hardening phase. Obtain
  applicable B-02/B-05 and DC-01 before real-project data or relying on native
  history. Use A-02 if the proposed primary profile, role or scope must change.
- **Trace** — Requirements §§3–4, 7–8, 10–12, 16, RC-01/02/05–07/14. Design
  §§6–10, 15. Validation V-01, V-05/PBD-02, V-06, V-08, V-13, POC-07/I-O.

### IP-06 — Implement the closed loop and evidence-based acceptance

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-06A | IP-05E | `peach/review.py` | `test_review_protocol.py`. Bind the validated independent review envelope to the exact evaluation, retain findings and related history, and reject stale or invalid verdicts. | R §§6, 8, 16–17. D §§4–5. V-04. |
| IP-06B | IP-06A | `peach/decisions.py` and the acceptance transaction | `test_step_acceptance.py`. Exercise zero-finding PASS, finding dismissal with fresh review, owner-only non-PASS, rejection and stale approvals. Both paths enforce current cumulative receipts and mandatory criteria. | R §§8–9, 17. D §§5, 9. V-04/V-09/V-15. |
| IP-06C | IP-06B | Ordinary execution and handover transitions in `peach/runner.py` | `test_runner_stages.py`. Drive one bounded synthetic implement/self-review/test/independent-review/fix sequence through step acceptance and verified-session handover, with single-attempt ownership. Verify the self-review gate after each implementation and fix, repair and repeat, candidate binding, and blocked, missing, stale or incomplete handbacks. | R §§6–8, 16–17. D §§4–5, 7–8. V-04/V-08. |
| IP-06D | IP-06C | Operator-controlled interruption paths in `peach/runner.py` | `test_runner_recovery.py`. Persist pause and reconciliation checkpoints, preserve findings and retained work, and resume after authorized retry, switch or owner-confirmed replacement. | R §§7, 9–11, 16. D §§7–9. V-07/V-08/V-15. |
| IP-06E | IP-06D | `peach/report.py` and final stage integration | `test_workflow.py`. Exercise an ordered closed loop, whole-plan cumulative rerun, each original item disposition, and report-seal failure before final acceptance. | R §§6, 11, 17. D §§4–5, 11. V-04/V-09. |

- **Dependencies** — IP-01 through IP-05.
- **Deliverables and files** — `peach/runner.py`, `peach/review.py`,
  `peach/decisions.py` and `peach/report.py` for the stage machine,
  validated review envelopes, bounded fix/dispute handling, durable owner
  and recovery gates, handover in the current coder session and whole-plan
  final validation and reports.
- **Required tests** — `test_workflow.py` covers ordered step selection,
  fresh coder/reviewer sessions, same-session repair and handover,
  coder self-review and repeated repairs before independent review,
  seeded major/minor findings, independent dismissal and fresh review,
  invalid/stale verdict, stale or missing tests, owner exception versus
  mandatory criteria and approvals, owner rejection, bounded escalation,
  error/pause/retry/switch, continuation and all-items/final-report closure.
- **Acceptance and gates** — Prove both acceptance paths on the same
  observation contracts and verify that neither can advance after stale
  or missing evidence. Verify final cumulative rerun, original-item
  coverage, authorization and report sealing. Manual switching preserves
  partial changes and findings and requires a qualified, authorized
  destination. Native quota errors surface with the checkpoint. The owner
  configures the initial supervised approval and loop policy.
- **Self-review amendment** — IP-06C must enforce the 2026-12-07 §6
  requirement and design §4 gate, including after repairs prompted by tests,
  independent review or owner rejection. A coder handback alone is not a
  test receipt or independent review. Preserve the existing independent
  dispute-review route when no code repair is made. Exercise interruption,
  no-progress escalation and restart at the gate in IP-06D and the integrated
  workflow in IP-06E. This amendment does not authorize starting IP-06 early.
- **Trace** — Requirements §§5–11, 16–18, RC-03–10/12/15. Design §§3–9, 11,
  15. Validation V-03, V-04, V-07–09, V-15 and V-11 prerequisites.

### IP-07 — Ship the supervised CLI, runner pin and bootstrap import

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-07A | IP-06E | `peach/cli.py`, `peach/control.py` | `test_cli_control.py`. Drive the supervised loop from the local CLI, verify actor scope, distinct role output, reconnect, takeover and freshness of responses. | R §§2, 9, 11–12. D §§9, 11–12. V-15, POC-07/I-O. |
| IP-07B | IP-07A | `peach/runtime.py` and protected entry point | `test_runtime_pin.py`. Pin the immutable runtime, deny import shadowing, fence ownership generation and hold dispatch for interrupted pin changes or unknown required control records. | R §§11, 16. D §§2, 8, 10. V-06/V-12 prerequisites. |
| IP-07C | IP-07B | `peach/bootstrap.py` | `test_bootstrap_import.py`. Preview and import an exact ordered prefix in a disposable ledger, reject altered evidence and demonstrate safe retry and first-unfinished selection. | R §§5, 11, 17. D §§3–5, 11. V-03/V-12 prerequisites. |
| IP-07D | IP-07C | `tests/test_dummy_e2e.py` and local CLI operating instructions in `README.md` | `test_dummy_e2e.py`. Run deterministic V-11 scenarios using the existing dummy fixture and approved test adapters. Record actual local CLI mode I/O. Leave live two-step V-11 and real PEACH scope approvals to IP-08. | R §§2, 6, 12, 17. D §§1, 4–5, 12, 15. V-11, POC-07/I-O. |

- **Dependencies** — IP-01 through IP-06.
- **Deliverables and files** — `peach/cli.py`, `peach/control.py`,
  `peach/bootstrap.py` and `peach/runtime.py` for headless local control,
  status/history/report, role streams and reconnect, pause/resume/stop,
  retry/switch, checkpoint takeover/release, scoped gate receipts, immutable
  packaging and atomic bootstrap evidence import. Include the protected
  entry point that reads the active bundle pin and state generation,
  fences ownership and holds dispatch on an unresolved runtime transition
  or an unsupported required control record. IP-10B will use these trusted
  primitives for its first activation. Document the controls in `README.md`.
- **Required tests** — `test_cli_control.py` covers protected local actor
  authority, machine-readable status and per-role output, watcher churn,
  exclusive takeover and stale/duplicate decisions. `test_bootstrap_import.py`
  covers accepted-prefix applicability, corrupted or reordered input,
  changed source/candidate/checks, interruption, idempotent retry and
  earliest-unresolved selection. `test_runtime_pin.py` covers execution
  outside the candidate source, candidate path/import shadowing, fingerprint
  mismatch, stale owner generation, interrupted pin change and unknown
  required control records.
- **Acceptance and gates** — Drive the synthetic local loop from the
  actual CLI and demonstrate a disconnected client does not assume
  ownership or start work. Verify the isolated import and step selection
  before production admission. Pin the operator-owned runtime, environment
  and approved configuration. Admit external observations only through
  authenticated, scoped evidence references and owner decisions. Qualify
  selected local CLI I/O on the actual host and role modes.
- **Trace** — Requirements §§2, 5, 7, 9, 11–12, 16–18, RC-03/05/06/10/15/16.
  Design §§2–5, 7–12, 15. Validation V-03, V-06, V-08, V-11–12, V-15,
  POC-07/I-O.

### IP-08 — Accept V-11 and authorize the PEACH run

- **Dependencies** — All executable steps through IP-07D accepted. Use the
  staged `R0` bundle built from the exact candidate being qualified, and
  verify that earlier host and profile receipts apply to that bundle and
  environment.
- **Deliverables and files** — Use `tests/test_dummy_e2e.py` from IP-07D and
  a disposable copy of the checked-in fixture. This step produces the V-11
  qualification record, sealed runner installation, bootstrap prefix package,
  approved plan mapping and supervised run configuration. Link those
  artifacts from the bootstrap receipt.
- **Required tests** — `test_dummy_e2e.py` verifies ordered completion,
  minor finding then exact fix and clean review, later cumulative
  regression blocking, restart after test receipts and before review
  acceptance, error and explicit switch with preserved findings, and
  single CLI ownership. Run the two-step product trial with the qualified
  primary pair under scoped live authority. The commands are
  `python3 -m unittest discover -s tests -p 'test_calculator.py' -v`
  for dummy Step 1, and that same command plus
  `python3 -m unittest discover -s tests -p 'test_cli.py' -v` and
  `python3 -m unittest discover -s tests -v` for dummy Step 2. Re-run
  the required set at final dummy validation. For the synthetic switch
  trial, use a reviewer test adapter that fails with a saved finding and
  an operator-selected switch to the qualified Copilot reviewer, with
  applicable live authority for that turn. Use the primary profiles in
  the main trial. Record Git publication as unavailable or skipped. The
  fixture's commit/push and failure scenarios are separate V-10 trials.
- **Acceptance and gates** — Ordinary V-11 PASS still needs two ordinary PASS
  acceptances, final dummy report, actual cumulative test receipts, minor
  finding repair and clean re-review, regression block, reconciliation/restart
  evidence, manual switching, sequential process receipts, qualified `R0`,
  production V-06 and role/test protections, V-01 applicability, PBD-02 on
  the exact production Copilot launch/resume path, applicable V-08 and selected
  I/O evidence. Under HD-15, the initial dummy exercise may instead be recorded
  as a bounded `accepted_by_owner` bootstrap pilot checkpoint; it does not
  clear V-11, PBD-02 or production qualification. Do not proceed to IP-09 if
  its required trial scope or process evidence is missing. Recheck production
  fingerprints after changes. The owner confirms B-02 for
  PEACH and B-05 for this exact PEACH plan and cumulative checks, the base
  and bootstrap state, operator supervision, and applicable live account,
  data and billing authority before the first self-hosted launch. DC-01
  applies before any chosen recovery path relies on native history.
  The sealed, independently accepted prefix and the approved applicability
  record admit the original plan through the documented
  [bootstrap import](#bring-the-bootstrap-evidence-into-the-original-plan).
  **Completing IP-08 is the bootstrap cutoff.**
- **Trace** — Requirements §§3–11, 16–17 and MVP scope, RC-01/03–10/14–16.
  Design §§1, 3–11, 15–16. Validation V-01, V-05/PBD-02, V-06–09,
  V-11/POC-09, V-12, POC-07/I-O.

### IP-09 — Explain the next checkpoint in CLI status

- **Dependencies** — IP-08 accepted and IP-01A through IP-08 imported as
  the validated prefix. The supervised `R0` is the sole active controller.
- **Deliverables and files** — Add `peach status --explain` in
  `peach/cli.py` using the existing read-only status projection in
  `peach/control.py`. Display the confirmed step ID, durable stage,
  next eligible action or blocking reason, and applicable evidence or
  request IDs. Preserve the existing default CLI and machine output
  contracts and avoid changes to state schema, candidate acceptance or
  dispatch. Use the isolated PEACH candidate worktree and sealed views.
- **Required tests** — `test_status_explain.py` covers a ready checkpoint,
  a pending owner decision, recovery reconciliation, completed/idle
  status, existing output compatibility and proof that the flag cannot
  write state or launch anything. Re-run all applicable imported checks
  with this suite on the exact self-hosted evaluation.
- **Acceptance and gates** — `R0` drives implementation, seal, observed
  cumulative checks, independent review and any required fixes with fresh
  test and review evidence. The HD-15 first self-hosted run is a bounded,
  supervised owner-accepted pilot checkpoint, not ordinary PASS or V-12
  qualification. It still requires the current candidate, all mandatory
  cumulative tests, recorded review findings/dispositions, workspace and
  restart reconciliation, and any applicable live authorization. After this
  single pilot, stop at IP-09H; do not use the prompt-only path for another
  self-hosted step. IP-09H is required before ordinary PASS, unattended use or
  wider use. During the
  V-12 trial, restart `R0` after sealing and tests and before valid review
  acceptance. Verify the same revision, candidate, evaluation, pending
  transition, findings and receipts, and continue after quiescence and
  drift checks. After acceptance and before the next coder launch, restart
  again. Verify IP-09 acceptance and bootstrap receipt IDs, that IP-10A is
  the first unfinished step, and that the observed new-attempt count for
  accepted implementation/review stages is zero. Perform any pending
  IP-09 handover using its recorded session and checkpoint. Record the
  pre/post process, state and evidence comparisons, next-step selection
  and operator confirmation as the V-12 receipt. Release the IP-10A
  dispatch gate only after V-12 PASS. A failed drill holds the continuation
  checkpoint with existing acceptance history intact pending scoped
  reconciliation, repair and a successful repeat of the drill.
- **Trace** — Requirements §§5–9, 11–12, 16–17 and MVP scope,
  RC-03–08/10/15/16. Design §§3–5, 7–12, 15. Validation V-08–09, V-11,
  V-12/POC-10, POC-07/I-O.

### IP-10 — Qualify runner promotion and recovery

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-10A | IP-09 accepted and V-12 receipt recorded | Versioned plan-state and audit compatibility in `peach/state.py`, `peach/runtime.py` | `test_runner_compatibility.py`. Prove open/read/append in both directions on copied state, preserve artifacts and reject unknown required control records. | R §§11, 16–18. D §§2, 8, 11. V-06/V-12/V-13. |
| IP-10B | IP-10A | `peach/promotion.py` and the stable runtime entry point | `test_runner_promotion.py`. Verify exact bundle, quiescent and fenced switch, trial startup and rollback using the current ledger, including writes after activation and duplicate-controller rejection. | R §§6–7, 11, 16. D §§7–8, 10–11. V-06/V-08/V-12. |
| IP-10C | IP-10B | Dated self-hosting runbook and private activation receipts | `test_promotion_rehearsal.py` on a V-12 checkpoint copy. Rehearse interrupted activation and fallback. After step acceptance, qualify and activate the accepted bundle before IP-11A with owner confirmation. | R §§11, 16–18. D §§8, 10–12, 15. V-06/V-08/V-12, POC-07/I-O. |

- **Dependencies** — IP-09 accepted and the post-acceptance V-12 dispatch
  gate cleared. `R0` executes IP-10A through IP-10C.
- **Deliverables and files** — Extend `peach/runtime.py` and
  `peach/state.py` with versioned handoff and compatibility records.
  Add `peach/promotion.py` and document the operator procedure in
  `docs/SELF_HOSTING_RUNBOOK_YYYYMMDD.md`, using its actual Melbourne
  creation date. Implement the promotion and recovery contract below using
  the protected bootstrap runtime entry point. Seal the runner built
  from the accepted IP-10C candidate for the first promotion.
- **Required tests** — `test_runner_promotion.py` covers candidate import
  shadowing, isolated trial startup, unqualified configuration, fingerprint
  mismatch, stale checkpoint, two-controller rejection, pending intents,
  unreadable artifacts, interrupted promotion on either side of activation,
  old/new compatibility, and recovery of the old runner after the new has
  appended progress. Rehearse on a disposable copy of a real V-12 checkpoint
  plus a synthetic in-flight checkpoint.
- **Acceptance and gates** — IP-10A through IP-10C earn ordinary PASS and the
  bundle satisfies the exact-candidate, compatibility, tests and affected
  requalification gates below. After acceptance, the owner confirms the
  first activation against the recorded B-05 and execution policy. Observe
  the activation from `R0` while the IP-11A launch gate remains held. The
  new runner must read the same confirmed run, prefix, artifacts and next
  step. Release IP-11A dispatch through PEACH once the promotion audit is
  durable. Failure holds the checkpoint and uses the last qualified runner
  when safe.
- **Trace** — Requirements §§5–8, 11, 16–18, RC-03–05/10/15/16. Design §§2–8,
  10–12, 15. Validation V-06–09, V-12–13, POC-07/I-O.

### IP-11 — Complete workflow and recovery conformance

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-11A | IP-10C accepted and its promotion audit durable | Product fixtures for `peach/plan.py`, `peach/checks.py` | `test_plan_conformance.py`. Exercise amendments and carry-forward at restart in disposable runs, and block an earlier regression on the current evaluation. | R §§5, 11, 17. D §§3–5. V-03/V-09. |
| IP-11B | IP-11A | Product fixtures for `peach/review.py`, `peach/decisions.py` | `test_review_conformance.py`. Measure bounded convergence and seeded misses/false positives, and verify dispute, rejection, stale approvals and owner non-PASS paths. | R §§8–9, 16–17. D §§4–5, 9. V-04. |
| IP-11C | IP-11B | Product fixtures for `peach/runner.py`, `peach/sessions.py`, `peach/control.py` | `test_workflow_conformance.py`. Exercise late events, error and reconciliation, same-coder retry and replacement, and record affected host/profile requalification and measured recovery behavior. | R §§7, 9–12, 16. D §§6–12. V-05/PBD-02/V-06/V-07/V-08, POC-07/I-O. |

- **Dependencies** — IP-10C accepted and the initial runner handoff
  verified.
- **Deliverables and files** — Extend `peach/plan.py`, `peach/runner.py`,
  `peach/sessions.py`, `peach/review.py`, `peach/decisions.py` and
  `peach/control.py` where conformance exposes gaps. Add product
  replay and host-trial fixtures covering plan changes, reviewer quality
  and error, retry, switch and recovery. Produce a dated evidence digest
  with actual coverage, open findings, false positives/negatives on seeded
  cases, convergence rounds and observed recovery behavior.
- **Required tests** — `test_workflow_conformance.py` exercises approved
  amendments during active work and at restart, affected accepted items
  and scoped revalidation, invalid or late adapter events, same-coder
  retry and replacement, repeated review findings, independent disputes,
  owner non-PASS and rejection, and final cumulative regressions. Recheck
  affected actual primary role and host modes through V-06, V-08, PBD-02
  and POC-07/I-O.
- **Acceptance and gates** — Product evidence meets the V-03, V-04,
  V-07, V-08 and V-09 criteria for the claimed paths. Maintain the durable
  blocked stage for missing authority or inconclusive effects. Keep the
  initial supervised policy pending DC-05. Record the measurements needed
  for DC-02 and use A-02 or DC-01 where triggered.
- **Trace** — Requirements §§5–12, 16–17, RC-03–10/12/15. Design §§3–12, 15.
  Validation V-03–09, PBD-02, POC-07/I-O.

### IP-12 — Verify native evidence, retention and human escalation

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-12A | IP-11C | `peach/retention.py` and existing raw/audit store | `test_retention_conformance.py`. Exercise active and stopped runs, offline expiry, managed replay copies and denial of expired raw reads with audit preserved. | R §§11, 13, 17. D §§11–12. V-13. |
| IP-12B | IP-12A | `peach/history.py` and profile history interface | `test_history_retention.py`. Exercise exact attempt provenance and missing, truncated or wrong native evidence. DC-01 applies before reliance on native history for any profile. | R §§7, 11, 13. D §§7, 11. V-08/V-13. |
| IP-12C | IP-12B | Decision and adapter interfaces for human requests | `test_human_requests.py`. Preserve structured and ambiguous requests across restart and reject late, wrong-actor or wrong-candidate responses. Record V-15 and scoped V-13 coverage. | R §§9, 11, 16. D §§9, 11. V-15. |

- **Dependencies** — IP-11. DC-01 before profile-specific native history
  reads or recovery use. Use already approved PEACH evidence or an
  owner-confirmed handover for unsupported native recovery.
- **Deliverables and files** — `peach/history.py`,
  `peach/retention.py` and the relevant decision/adapter modules for
  source-attributed native evidence backfill where qualified, log expiry
  and resumable adapter-initiated human requests. Produce V-13 and V-15
  coverage records. Record affected history-view work for B-03.
- **Required tests** — `test_history_retention.py` covers active runs,
  30-day expiry from run end, offline expiry, replay copies and durable
  summaries/audit, plus truncated, missing, rotated or wrong-session
  native material. `test_human_requests.py` covers structured and
  ambiguous prose requests, restart correlation, stale approvals,
  wrong actor, candidate changes and repeat response.
- **Acceptance and gates** — Deny expired raw reads and complete
  managed-copy purge while preserving acceptance and audit. Fill evidence
  gaps only with an exact authorized source/attempt match. V-15 preserves
  the actual pending decision through restart and checks authority before
  continuation. Record V-13 by applicable mode and keep B-03 field choices
  and unapproved DC-01 history settings pending.
- **Trace** — Requirements §§7, 9, 11–13, 16–17, RC-05/06/08/10/11. Design
  §§7–9, 11–12, 15. Validation V-08, V-13, V-15.

### IP-13 — Establish supervised operational limits

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-13A | IP-12C | Mode gate check in `peach/profiles.py` and `peach/control.py` | `test_operating_modes.py`. Fail closed on missing per-mode evidence or approval, retain the supervised checkpoint and verify restart at a pending gate. | R §§9–12, 16. D §§6, 8–12, 15. V-06/V-07/V-08/V-15. |
| IP-13B | IP-13A | Existing runbook and `README.md` operational scope | `test_operating_limits.py`. Check the recorded claims against qualifying receipts and measured limits. Request DC-02/DC-05 only for the scope the owner is considering. | R §§11–12, 16–18. D §§12, 15–16. V-03/V-04/V-07–09/V-13/V-15, POC-07/I-O. |

- **Dependencies** — IP-10 through IP-12.
- **Deliverables and files** — Update the IP-10 runbook and `README.md`
  with the qualification matrix, operator procedures, remaining open
  gates, recovery measurements and a preflight rule for enabling any
  unattended mode. Extend `peach/profiles.py` and `peach/control.py`
  where needed to enforce the selected mode.
- **Required tests** — `test_operating_modes.py` covers unqualified
  hosts/profiles, missing expired approvals, absent per-mode receipts,
  reconnect, operator pause and prevention of unattended dispatch on each
  unmet prerequisite. Exercise loss of controller and qualified host
  restart at a blocked checkpoint.
- **Acceptance and gates** — Demonstrate safe supervised continuation
  through required gates. Document the evidence needed for unattended real
  use below. Record DC-02 targets and DC-05 thresholds if the owner
  approves them. Supervised execution continues when unattended operation
  remains unapproved.
- **Trace** — Requirements §§6–12, 16–18, RC-04–10/12/15. Design §§6–12,
  15–16. Validation V-03–09, V-12–13, V-15, PBD-02, POC-07/I-O.

### IP-14 — Qualify Pi as the initial backup reviewer

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-14A | IP-13B | `peach/adapters/pi.py` and disabled Pi profile registration | `test_pi_protocol.py`. Prove mapping, envelope, and workspace/handover behavior on recorded or synthetic inputs. | R §§3–4, 8, 10, 18. D §§6–7, 9. V-02/V-07/V-08. |
| IP-14B | IP-14A | Pi boundary fixtures and V-02 qualification record | `test_pi_adapter.py` plus the authorized read-only seeded trial. Require B-01 and observed effective model, effort, billing and isolation before enabling the backup. B-02 applies before any real-project disclosure. | R §§3–4, 8, 10, 16. D §§6, 10, 15. V-02/V-05/V-17. |

- **Dependencies** — IP-13. B-01 before the live V-02 trial. Keep the
  profile disabled for plan work while qualification is pending.
- **Deliverables and files** — `peach/adapters/pi.py`, Pi profile
  registrations and a V-02 report for the named
  `deepseek/deepseek-flash` target and actual qualified thinking mapping.
- **Required tests** — `test_pi_adapter.py` covers official mode/version,
  effective model/effort signals, review envelope, fallback handover with
  open findings, auth/billing evidence, allowed candidate and scratch,
  and denied protected routes. Use one minimum authorized synthetic
  seeded review and applicable read-only and session/process trials.
- **Acceptance and gates** — V-02 proves effective route, thinking,
  authorized cost and account, review result and V-05-equivalent boundary
  before Pi backup use. For real project work also require B-02 for
  the provider and current role/mode qualification. An unsuccessful trial
  leaves the Pi gate blocked with evidence. Continue using the existing
  qualified PEACH controller to resume when the gate clears.
- **Trace** — Requirements §§3–4, 8, 10, 16, 18, RC-01/02/07/09/14/16. Design
  §§6–10, 15. Validation V-02, applicable V-05/07/08, V-17.

### IP-15 — Implement and qualify the Claude Code role

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-15A | IP-14B | `peach/adapters/claude.py` and disabled profile registration | `test_claude_protocol.py`. Prove official-mode protocol, cancellation and recovery/handover behavior with local fixtures. | R §§3–4, 7, 10–12, 18. D §§6–9. V-07/V-08/V-17. |
| IP-15B | IP-15A | Claude Code qualification fixtures and the V-17 profile record | `test_claude_adapter.py` plus authorized mode/role trials. Gate support on actual runtime identity, isolation, resume, failure and handover evidence. | R §§3–4, 7–8, 16. D §§6–8, 10, 15. V-05/V-08/V-17, POC-07/I-O. |

- **Dependencies** — IP-14. Owner confirms intended role/mode and
  applicable installation, account, live data and fee scope.
- **Deliverables and files** — `peach/adapters/claude.py`, profile
  declaration and a versioned role/mode qualification record through the
  official interface. Keep adapter-specific behavior behind the common
  runtime contract.
- **Required tests** — `test_claude_adapter.py` covers install/auth,
  requested/effective identity, streaming terminal provenance, workspace
  and tool permissions, cancellation, session identity and recovery,
  error distinction and handover with unresolved findings. Run actual
  target-host trials for the proposed role and mode.
- **Acceptance and gates** — Provide the Claude Code row of V-17 with
  positive and negative runtime evidence for each claimed capability.
  Require the actual read-only boundary if claiming a reviewer role and
  exact resume only for qualified modes. Keep any native attach
  capability gated separately by V-ATTACH and DC-03.
- **Trace** — Requirements §§3–4, 7–8, 10–12, 16, 18, RC-01/05/07/16. Design
  §§6–12, 15. Validation applicable V-05–08, V-17, POC-07/I-O, V-ATTACH.

### IP-16 — Implement and qualify the OpenCode role

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-16A | IP-15B | `peach/adapters/opencode.py` and disabled profile registration | `test_opencode_protocol.py`. Exercise OpenCode V2 fixture protocol, malformed version and uncertain service effects. | R §§3–4, 7, 10–12, 18. D §§6–9. V-07/V-08/V-17. |
| IP-16B | IP-16A | OpenCode V2 qualification fixtures and the V-17 profile record | `test_opencode_adapter.py` plus authorized mode/role trials. Gate support on actual runtime evidence for V2 and the declared capability scope. | R §§3–4, 7–8, 16. D §§6–8, 10, 15. V-05/V-08/V-17, POC-07/I-O. |

- **Dependencies** — IP-15. Owner confirms intended role/mode and
  applicable installation, provider, account and live data/fee scope.
- **Deliverables and files** — `peach/adapters/opencode.py`, profile
  declaration, and a versioned OpenCode V2 role/mode qualification
  record from the actual interface.
- **Required tests** — `test_opencode_adapter.py` covers version/protocol
  mismatch, install/auth, requested/effective identity, process and stream
  status, sandbox routes, cancellation, session identity and recovery,
  ambiguous service effects and handover. Use target-host trials of the
  supported V2 role and mode.
- **Acceptance and gates** — Provide the OpenCode row of V-17 from the
  pinned V2 interface. Advertise only verified account, mode, role and
  permissions. Require separate V-ATTACH/DC-03 for a future native input
  or attach mode.
- **Trace** — Requirements §§3–4, 7–8, 10–12, 16, 18, RC-01/05/07/16. Design
  §§6–12, 15. Validation applicable V-05–08, V-17, POC-07/I-O, V-ATTACH.

### IP-17 — Prove preauthorized automatic fallback

| Step | Depends on | Files or evidence to change | Required check and slice acceptance | Trace |
| --- | --- | --- | --- | --- |
| IP-17A | IP-16B | `peach/fallback.py` classification and eligibility | `test_fallback_signals.py`. Test the five trigger classes, corroboration, unknown effects, shared quota and expired authority using controlled signals. | R §§4, 10, 16. D §§6, 9. V-07/V-16. |
| IP-17B | IP-17A | Fallback integration in runner and profile policy | `test_fallback_policy.py`. Gate each switch on qualified, preauthorized scope and preserve handover and findings. Require a human action for same-agent retry and owner confirmation to replace an existing coder session. Record V-16. | R §§7, 10–11, 16. D §§7–9, 15. V-08/V-16/V-17. |

- **Dependencies** — IP-14 through IP-16 and applicable V-07 and role
  qualification. The owner confirms the applicable backup, provider,
  account, billing, trigger, expiry and budget policy.
- **Deliverables and files** — `peach/fallback.py` and scoped runner and
  profile policy integration for ordered eligible alternates. Separate
  verified availability failures, every other interrupted or invalid
  outcome, and same-agent manual retry.
- **Required tests** — `test_fallback_policy.py` covers exhausted quota,
  expired subscription, unavailable model, unavailable harness and
  sustained service errors with corroboration. Exercise unknown and
  partial effects, shared quota, invalid authorization, unqualified
  profile, Review FAIL, unavailable session, repeated switch limit and
  preserved candidate/findings. Test fresh-attempt switching and required
  owner confirmation for replacing an existing coder session. Use
  controlled signals for quota and service failures.
- **Acceptance and gates** — V-16 PASS for each claimed automatic path.
  A switch requires a qualified alternate, clear reconciled effects and
  current provider and fee authority. Same-agent retry always requires a
  human action. Keep unqualified or unapproved routes blocked and
  preserve the manual path.
- **Trace** — Requirements §§3–4, 7, 10–11, 16, RC-01/05/09/12/14/16. Design
  §§6–10, 15. Validation V-07–08, V-16/POC-06, V-17.

### IP-18 — Verify five-harness and 1.0 technical conformance

- **Dependencies** — IP-05 and IP-11 through IP-17. Refresh expired or
  affected production and role qualifications on the actual runner build.
- **Deliverables and files** — `tests/test_harness_conformance.py` and
  `docs/HARNESS_QUALIFICATION_YYYYMMDD.md` with actual Melbourne date,
  role/version/mode and policy evidence, supported boundaries, known
  limitations, and V-16/V-17 results. Update supported-mode documentation.
- **Required tests** — `test_harness_conformance.py` verifies complete,
  applicable evidence for Codex, Copilot CLI, Pi, Claude Code and
  OpenCode, including native identity/output, permissions, cancellation,
  errors, session, restart and handover for claimed modes. Assert that
  a missing role or automatic-fallback receipt blocks the technical
  release gate. Exercise affected actual modes and the V-16 policy again
  when their qualification inputs have changed.
- **Acceptance and gates** — V-16 and V-17 both pass with a scoped,
  evidence-backed support matrix. Technical conformance is an input to the
  owner's release decision. Retain B-04 for release placement of the
  pending capability surfaces.
- **Trace** — Requirements §§3–4, 7–8, 10–12, 16, 18 and 1.0 scope,
  RC-01/02/05/07/09/12/16. Design §§1, 6–12, 14–16. Validation V-02, V-05–08,
  V-16–17, PBD-02, POC-07/I-O.

### IP-19 — Rehearse final verification and close the confirmed plan

- **Dependencies** — IP-01 through IP-18 accepted or validly carried into
  the current approved revision.
- **Deliverables and files** — `tests/test_final_closure.py` and
  `peach/report.py` closure changes where needed. Produce the final
  implementation report in the protected evidence store. Any repository
  export uses an owner-approved path with its actual Melbourne date
  suffix, such as `docs/IMPLEMENTATION_REPORT_YYYYMMDD.md`.
- **Required tests** — `test_final_closure.py` covers missed original
  items, inapplicable carry-forward, unresolved findings, owner exception
  history, absent/old checks and final approvals, report-seal failure and
  restart at finalization. Re-run the entire cumulative set and the
  owner-confirmed final checks against the final sealed candidate after
  IP-19 acceptance regardless of the prior test results.
- **Acceptance and gates** — The runner accounts for every original
  executable item and approved amendment, all independent verdicts and
  explicit owner review exceptions, tests, criteria, required approvals
  and blocker dispositions. It links the bootstrap and V-12 evidence,
  promotion lineage, final candidate and technical gate receipts. Record
  publication outcomes or applicability, pending unplaced requirements and
  remaining operating limits. After IP-19 acceptance, PEACH owns the normal
  final-stage transition, seals the report and records final completion with
  its evidence in the audit ledger. A failed check or unclosed item
  holds finalization and keeps historical acceptances. Any repair or
  revalidation stays within a confirmed scope and proceeds through PEACH.
  The owner confirms any plan-level judgment items from the evidence.
- **Trace** — Requirements §§5–6, 8–11, 16–19, RC-03/04/07/08/10/13/15/16.
  Design §§3–5, 9, 11–16. Validation V-04, V-09, V-11–13, V-16–17 and V-10 if
  publication was enabled.

## Runner pin, promotion and recovery

**While a candidate changes.** The operator-owned runtime entry point selects
an immutable installed bundle by digest. Record its source seal, entry point,
Python and dependency identities, schema/protocol range, launch policies,
host, profile fingerprints and qualification receipts. Install outside the
coding worktree, protect it with the same host boundary as state, and use
absolute trusted executable/module paths and a controlled environment.
Launch from a trusted directory with candidate-supplied import paths and
editable installs disabled. Keep the candidate worktree, sealed test and
review views, runtime installation, control endpoint and private ledger
distinct. Probe that candidate edits, tests and role tools cannot replace or
influence the active interpreter, startup code, launcher, policy or evidence
store. A new accepted candidate changes the files under development. The
controller keeps its installed pin until the recorded promotion checkpoint.

**Qualify the next runner.** Select an ordinarily accepted candidate by
its exact seal and reproduce its immutable bundle. Record build inputs and
artifact digest. Run all cumulative checks on the accepted source and run
the built artifact's startup, CLI/control, adapter/security, migration,
restart and rollback checks with copied state and isolated fixtures.
Match the build to the reviewed bytes. Include failure injection before and
after activation, with an older runner reopening progress created by the
candidate. Prove the prior runner and candidate understand the active
ledger, record and artifact formats, session/checkpoint identities,
idempotency keys and control/admission contract. Requalify affected
launcher, guard, profile, policy and I/O paths, including PBD-02 when its
boundary or effective configuration changes. A candidate can contain
unqualified code for a disabled capability with an enforced enablement
boundary. Promotion requires qualification for every enabled mode. A
scope or policy drift, unresolved finding affecting runner suitability,
failed compatibility check or missing approval keeps the current runtime
pin.

**Switch at a durable checkpoint.** After ordinary step acceptance, complete
and seal any required handover in the old runner and stop before the next
step's launch permit. Require an empty owned containment scope, reconciled
process/Git/provider effects, released takeover and resolved policy intents.
Persist a promotion intent that includes old/new bundle digests, run and
revision, candidate/worktree and state generation, audit head, next step
and pending gates, snapshot/digest references, test and qualification
receipts, and applicable owner authorization. Take and verify a consistent
private snapshot of state and evidence references for the activation trial
and disaster recovery. Drain the old controller and fence its ownership
under the stable workspace/control lock. The trusted entry point serializes
ownership and updates the active pin using the expected prior generation.
Start the candidate with dispatch held. It must read the same run, verify
the same checkpoint and record the acquisition of ownership and completed
promotion in the audit before issuing any launch. An unresolved intent
after a crash keeps dispatch held until the entry point reconciles both
the pin and ledger. The first switch requires owner confirmation after IP-10C.
Subsequent switches follow the owner-confirmed promotion policy.

**Keep state recoverable.** Use an append-compatible migration approach
through the active plan. Maintain core checkpoint and evidence formats that
the previous qualified runner can also read and safely advance. New
records that would change control semantics require explicit capability
handling on fallback. A verified old runner must understand the pending
action, or hold it with a reason until it can resume safely. Test opening
and appending to state in both directions, including pending requests,
accepted steps, audit sequence and artifact references. Additive writes
and read compatibility are required before live activation. Hold a
candidate that requires a destructive or one-way live schema change.
Require a separately confirmed compatibility design and recovery proof
before reconsidering it.

**Recover the same run.** If trial startup or activation fails, preserve the
candidate worktree and artifacts. Verify no new controller or descendant
can write, and reconcile the promotion intent and any new runner effects.
Re-select the last compatible qualified bundle with the same fencing
protocol and audit the recovery. Open the current durable checkpoint and
retain any events already committed by the newer runner. Use the private
snapshot for trial comparison, forensics or separately authorized disaster
recovery with verified reconciliation. Rewinding after later accepted
progress would discard evidence and can replay work, so ordinary rollback
changes the executable pin and retains the current ledger. Continue through
PEACH from the earliest unfinished eligible checkpoint with scope and
qualification rechecked. If there is no safely compatible qualified
runner, hold the run and preserve the workspace, state, candidate,
findings and diagnosis until qualified recovery is available. The first
promotion retains `R0` as its recovery bundle.

## Supervised and unattended operation

Supervised execution starts at IP-09 with an operator available for gate
decisions, uncertain effects, launch/promotion and recovery checkpoints.
At any such checkpoint PEACH records the evidence, awaits the authorized
decision or applicable qualification, and resumes after revalidation. The
same execution model continues to final closure. An owner decision controls
the affected gate and cannot transfer the remaining plan to an outside
implementer.

Enabling unattended real work requires an explicit owner decision for the
specific operating mode, supported host configuration and risk thresholds.
Collect V-03 plan and drift, V-04 independent review and bounded
convergence, V-07 error handling, V-08 exact/replacement session behavior,
V-09 cumulative regression, applicable V-13 and V-15, and selected
POC-07/I-O product evidence. Require current V-06 process recovery,
PBD-02 reviewer and coder/test isolation, applicable profile and history
qualification, PEACH restart and promotion/fallback evidence, and
applicable B-02/B-05 and account/cost authorizations. Agree recovery
objectives under DC-02 and review risk/convergence thresholds under DC-05.
Demonstrate the configured unattended mode on isolated, representative
runs with injected drift, interruption and escalation. Owner gates still
pause for the owner. Scope any automatic agent fallback to qualified
V-16 paths with preauthorization. Same-agent retry remains manual.

## Owner decisions and retained requirement coverage

| Decision still needed or conditional | Trigger and disposition |
| --- | --- |
| A-02 | Owner decides the repair/replace/block path when primary role or profile scope must change. Requalify any replacement. |
| B-01, B-02, B-05 | Before the Pi trial, authorize its specific account/provider/cost. Before PEACH project disclosure and step dispatch, authorize the provider list and confirm the exact plan and evaluation contract. Amend them at their respective scopes on change. |
| B-03, DC-01 | Confirm post-expiry history fields and per-profile native retention/access/recovery use at their respective triggers. The PEACH 30-day raw-log rule applies now. |
| B-04, DC-03, DC-04 | Resolve release placement and choose concrete VS Code, SSH, takeover and usage/cap semantics before committing or exposing that scope. |
| DC-02, DC-05 | Set recovery objectives and supervision thresholds from applicable evidence. Keep the supervised mode until the owner clears the unattended gates. |
| D-01 | Require V-10 before offering publication and explicit owner authorization for each exact proposal before mutation. |
| D-02, D-03 | Obtain separate decisions before hosted or multi-user use, or concrete third-party source/component reuse. Verify V-REUSE before adoption. |

The following requirements retain their scope and gate trace. Future
implementation enters the self-hosted plan through an owner-confirmed
amendment with source order, tests, criteria and applicability. This draft
assigns no release placement for these capabilities.

| Retained work | Requirements and reviewed design | Evidence and owner gates |
| --- | --- | --- |
| Web workflow and history | Requirements §§2, 12–13, RC-10/11/16, design §§9, 11–12. Project/workspace and plan selection, profiles, monitoring, role streams, lifecycle controls, owner gates, checkpoint takeover and audit. | B-04, B-03 and DC-01 as applicable. Verify project/actor authorization, safe selection, reconnect, decision scope and expiry with V-13/V-15 and applicable POC-07/I-O. |
| VS Code and Remote SSH | Requirements §§2, 7, 9, 12, 14, RC-16, design §§7–9, 12. Tasks, workspace and plan discovery, reusable settings, monitoring, control and reconnect/takeover. | B-04/DC-03 and POC-07/I-O for selected modes. V-ATTACH before offering native attach. Prove identity, exclusive input ownership and runner lifetime across disconnect. |
| Concurrent projects | Requirements §§2, 11–12, 15–16, RC-10/16, design §§2, 8, 12. Independent policies, sessions, state, logs and controls with shared resource coordination. | B-04. Exercise disjoint projects, shared-Git/config/credential boundaries, aliases and duplicate-writer prevention using the applicable V-06 and I/O contracts. |
| Usage, costs and active quota detection | Requirements §§12, 16, RC-14/16, design §§6, 9, 12, 15. Report sourced, scoped, estimated or unknown telemetry, and distinguish soft limits from proven hard bounds. Stage active detection after the first loop. | B-04/DC-04 for applicable placement and semantics, V-14 before exposure and HD-08 when extra costs can arise. Existing native error observation remains in the core loop. |
| Optional commit and push | Requirements §§11, 16–17, RC-13, design §13. Scope each accepted candidate proposal to exact change provenance, Git refs, destination and outgoing range. | V-10 with a disposable repository and local bare remote. Cover Step 2-only push from a verified Step 1 base, mixed/pre-staged and previous uncommitted work, rejection and unknown remote effects. Require D-01 per exact proposal and recheck refs before mutation. Report Git outcomes independently of acceptance. |
| Future role/workflow extensions, hosting or reuse | Requirements §§1–3, 13, 15–16, 18–19, design §§2, 6, 12, 14–15. Preserve official adapter and stage interfaces and traceable feasibility research. | Confirm the proposed scope before adding role/workflow semantics. D-02 for hosting/multi-user and D-03/V-REUSE for specific source or component adoption. |

## Independent plan review checklist

- Verify the A-03 requirements and reviewed design hashes against the
  working files and Git. Check every execution row and standalone step for
  a stable ID, earlier dependencies, bounded files and behavior, measurable
  checks and acceptance, applicable gates, and
  requirements/design/validation trace. Check that the confirmed plan mapping
  never dispatches a milestone heading as a separate coding step. Challenge
  any slice that still needs several unrelated code changes or full prior
  transcripts in one Luna session.
- Verify IP-08 is the earliest viable cutoff. Demand actual V-11
  evidence, qualified runtime and roles, product V-06, exact production
  PBD-02 and applicable V-08/I/O and B-02/B-05. Check that the prefix
  import is atomic and restartable, retains every original plan step, and
  validates the evidence underlying each accepted status.
- Walk IP-09 on its isolated worktree. Check V-12 implementation,
  review/fix, exact cumulative receipts, both restart points, preserved
  bootstrap history and eligibility for IP-10A without replay. Verify every
  later execution row and standalone step through final acceptance uses
  PEACH, including waits on authorizations, failed qualifications and recovery.
- Challenge executable immutability, candidate injection paths, exact
  candidate promotion, stage and evidence fencing, loss during switchover,
  compatibility after new writes and fallback using the current ledger.
  Check the initial promotion is possible using features already delivered
  and that unresolved effects cannot launch a second writer.
- Walk review FAIL/invalid evidence, minor fixes, independent false-positive
  dismissal, owner-only non-PASS acceptance, mandatory tests, stale
  approvals, process/session recovery and final closure. Check the narrow
  V-11 acceptance scope, unattended gates, V-02 before Pi, V-10/D-01,
  V-16/V-17, and pending B-03/B-04/DC-01 and other owner decisions.

## Prompt for the independent implementation-plan reviewer

```text
Act as PEACH's independent implementation-plan reviewer. You must be a
separate agent from the plan author. Work in
/home/yu/Desktop/Python/peach-harness. Read AGENTS.md and
docs/PROJECT_CONTEXT.md first. Inspect Git status and preserve existing
changes. Treat project context as navigation and verify decisions against
the owning sources.

Required inputs
- docs/IMPLEMENTATION_PLAN_20261203.md
- docs/PROJECT_REQUIREMENTS.md
- docs/HUMAN_DECISIONS.md
- docs/REQUIREMENTS_CHANGE_LOG.md
- docs/SYSTEM_DESIGN_20261203.md
- docs/SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md
- docs/TECHNICAL_VALIDATION_PLAN.md
- docs/TECHNICAL_VALIDATION_RESULTS.md
- tests/fixtures/closed_loop_dummy_project/README.md
- tests/fixtures/closed_loop_dummy_project/PLAN.md
- tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md
- Relevant repository and Git evidence, including the baseline commit
  3aa40f4 and the planning-branch files.

Verify A-03 blob 372d07cdc8fa803d20b8b36db569e32639934f9c and the
design blob and SHA-256 published in the independent design review.
Record the precise implementation-plan snapshot you reviewed. Review the
plan's checklist and independently trace the approved requirements,
reviewed design and validation/owner gates to every step. Check that
each execution row or standalone step fits one focused GPT-6 Luna coding
session with local scope, independently runnable checks and the minimal
needed handover. Verify each control or qualification gate is attached to
the correct slice. Treat milestone headings with execution tables as
non-dispatched grouping. Check continuity and verify the dependency graph
has no cycles or missing prerequisites.

Verify that IP-08 is the earliest valid bootstrap cutoff, including actual
V-11 and exact production PBD-02 evidence, process/role qualification and
B-02/B-05. Check that the plan requires those receipts before dispatch and
record their current scope/status using the supplied evidence. Verify the
bootstrap receipt import and carry-forward into the original plan. Walk
IP-09 and its V-12 evidence, including both restart points and selection of
IP-10A. Enumerate every dispatch from IP-10A through
IP-19 and confirm PEACH executes each of them and final validation, including
after a blocked checkpoint clears. Walk the first promotion after IP-10C
and a later failed promotion after the candidate runner has appended
progress. Challenge
whether the exact bundle can be isolated, qualified, promoted and
recovered using the last qualified runner and current ledger, with no
lost candidate work, accepted evidence, or duplicate writer.

Check supervised versus unattended prerequisites, exact candidate and
cumulative test binding, independent zero-finding PASS, owner-only
non-PASS acceptance, finding disposition, process and session recovery,
and final closure. Check V-02, V-10/D-01, V-16/V-17 and pending
B-03/B-04/DC-01 and other owner decisions. Flag any claimed qualification,
authorization, unchecked executable step or unapproved release placement.

Write docs/IMPLEMENTATION_PLAN_INDEPENDENT_REVIEW_20261203.md if the review
is created on 2026-12-03. Otherwise use the actual Australia/Melbourne
creation date in the YYYYMMDD suffix. The only permitted edits are that
report and dated per-file entries for it and CHANGELOG.md in CHANGELOG.md.
Record evidence reviewed, checks and walkthroughs performed, remaining
limits, and concrete findings with stable IDs, severity, source locations,
affected requirements/gates, impact, corrective action and blocked stage.
Preserve earlier review verdicts and statuses.

Return both explicit verdicts.
- Plan quality — PASS or FAIL.
- Readiness for owner confirmation — READY FOR OWNER CONFIRMATION or
  NOT READY FOR OWNER CONFIRMATION.

Justify each verdict. Readiness is a recommendation to the owner and
confers no implementation or live qualification authority. Route any
plan correction back to the plan author. Leave the plan, baselines,
decisions, fixtures and context unchanged. Perform documentary and
read-only repository checks. Do not implement, install or configure
software, inspect credentials, make live requests, commit, or push.
Return the review report and stop.
```
