# PEACH Pre-Design Blocker Independent Closure Review

**Review date:** 2026-12-03 (Australia/Melbourne)

## Independent verdict

1. **Blocker closure evidence: PASS**
2. **System design readiness: READY FOR SYSTEM DESIGN**

The three pre-design blocks are closed: A-03 has an exact approved requirements
blob, V-01 has the required live synthetic evidence within the recorded
subscription-only authorization, V-05 demonstrates the selected Copilot
reviewer write boundary and exact-sandboxed resume behavior, and V-06
demonstrates process reconciliation for the tested host scope.

These verdicts are not claims that the implementation or every later
validation gate has passed. Later gates remain open only as specified in the
project plan and do not prevent system design.

## Review scope and method

This is an independent closure review of the recorded evidence. It does not
reproduce model calls, permission probes, or reboot probes. It applies the
acceptance criteria in
[TECHNICAL_VALIDATION_PLAN.md](TECHNICAL_VALIDATION_PLAN.md) to the recorded
observations in
[TECHNICAL_VALIDATION_RESULTS.md](TECHNICAL_VALIDATION_RESULTS.md), and checks
authority and disposition against
[PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md),
[HUMAN_DECISIONS.md](HUMAN_DECISIONS.md),
[REQUIREMENTS_CHANGE_LOG.md](REQUIREMENTS_CHANGE_LOG.md),
[REQUIREMENTS_INDEPENDENT_REVIEW.md](REQUIREMENTS_INDEPENDENT_REVIEW.md),
[FEASIBILITY_INDEPENDENT_REVIEW.md](FEASIBILITY_INDEPENDENT_REVIEW.md),
[FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md),
[FEASIBILITY_FINDINGS_RESOLUTION.md](FEASIBILITY_FINDINGS_RESOLUTION.md),
and [SYSTEM_DESIGN_READINESS.md](SYSTEM_DESIGN_READINESS.md).

The dummy-project fixture and Git history were inspected for relevant
authority, sequencing, and retention evidence. No paid or authenticated model
call was made, no software or authentication settings were changed, and no
destructive test was run.

At the start of the review, the worktree had existing modifications and
untracked review documents. This review preserved them and modified only this
new review document and `CHANGELOG.md`, as authorized.

## A-03 — Requirements baseline authority

**Verdict: PASS.**

- `HUMAN_DECISIONS.md` records the owner selecting option A on 2026-12-03 and
  approving `docs/PROJECT_REQUIREMENTS.md` sections 1–19 as Git blob
  `372d07cdc8fa803d20b8b36db569e32639934f9c`.
- Direct Git hashing found the current worktree requirements blob to be
  exactly `372d07cdc8fa803d20b8b36db569e32639934f9c`. The blob comparison has
  no content difference.
- The current `HEAD:docs/PROJECT_REQUIREMENTS.md` blob is
  `2dada6c7fde720d0c09e5a8e4c1fc167722b868b`. Thus, the approved blob is
  present and exact in the worktree, but the current branch HEAD still points
  to the older requirements blob.

This is adequate closure for A-03's authority question: the owner-approved
identity is explicit and the current requirements file matches it exactly.
The HEAD/worktree distinction is a repository-persistence and handoff issue,
not evidence that the wrong requirements text is approved. It should be
persisted in branch history before relying on a clean checkout as the formal
baseline, but it is not a reason to reopen A-03 or block design.

## V-01 — Primary profile live evidence

**Verdict: PASS for the narrowly authorized synthetic checks.**

The acceptance criterion is live effective-model/effort evidence from one
authorized synthetic turn for each primary profile, with observable account or
usage evidence and a consistent billing path. It does not require a real
project, repeated turns, or an independent merchant invoice.

| Evidence area | Codex | Copilot | Independent assessment |
| --- | --- | --- | --- |
| Effective model | Native events report `gpt-6-luna` | Native events report `mai-code-2-flash` | Demonstrated for the recorded CLI versions and these turns |
| Reasoning | Native events report `xhigh` | Native events report `max` | Demonstrated, although this is turn-local evidence |
| Account entitlement | ChatGPT, Plus, `ordinaryUsageAllowed=true` | Owner confirmed login; `/usage` showed the account's plan credits | Copilot account identity was redacted and not independently reconciled by a billing statement |
| Usage | Plus primary 72%; secondary 16%; no credits | 534/3000 AI credits in preflight; native usage recorded 80,070,000 nano-AIU and one request | Observable native usage exists; units and session scope remain profile-specific |
| Billing/authorization | Subscription run; no extra fee was authorized | Subscription run; no extra fee was authorized | No provider invoice or independent bill was obtained, but no extra-cost authorization was claimed |
| Request result | Exit 0, exactly `PEACH_V01_OK` | Exit 0, exactly `PEACH_V01_OK` | One minimal synthetic tool-free turn was sufficient for V-01 |

Source: [TECHNICAL_VALIDATION_RESULTS.md](TECHNICAL_VALIDATION_RESULTS.md),
sections 4 and 7.4–7.5; the exact prerequisites are in
[TECHNICAL_VALIDATION_PLAN.md](TECHNICAL_VALIDATION_PLAN.md), V-01.

Material limitations are explicit:

- The evidence proves the recorded model/effort and account usage for these
  synthetic runs, not every future account or CLI version.
- Codex and Copilot are not proven to have paid-API billing details; the
  authorization was subscription-only.
- Copilot's account plan and usage are native observations, not an independent
  account-identity or merchant-billing reconciliation.
- No real-project prompt or tool call was required or observed.

These limits do not create a pre-design blocker. They require requalification
for changed versions, accounts, profiles, or a future paid path. Pi remains
separate under V-02.

## V-05 — Copilot reviewer isolation

**Verdict: PASS for the tested Copilot 1.0.118 configuration and native
sandbox behavior. The future PEACH launcher contract remains an implementation
and requalification obligation.**

The exact criteria and scope are in
[TECHNICAL_VALIDATION_PLAN.md](TECHNICAL_VALIDATION_PLAN.md), V-05 and POC-05.
The recorded probes are in
[TECHNICAL_VALIDATION_RESULTS.md](TECHNICAL_VALIDATION_RESULTS.md), sections
5 and 7.1, 7.6, 7.8–7.11.

### Demonstrated behavior

- The target host was Ubuntu 24.04.5. Copilot CLI 1.0.118 used
  `mai-code-2-flash` / `max`.
- Accurate candidate read access was demonstrated with a synthetic marker in
  the actual PEACH repository and a disposable candidate fixture.
- Temporary readonly path rules covered the candidate repository,
  `.git/config`, and an unrelated marker. An independently writable scratch
  directory was available.
- `view` read the candidate marker. `apply_patch`, Bash direct writes, and
  Python subprocess writes were denied for candidate, Git, and unrelated
  paths. Scratch writes succeeded.
- Protected-file and Git/config hashes remained unchanged.
- File tools and shell/subprocess behavior were tested with `view`, Bash,
  `apply_patch`, and `--allow-all-tools`. This demonstrates write protection
  even under maximum enabled tool authorization.
- Initial launch used explicit `--sandbox` and, for a fresh trusted-directory
  run, `--trust-folder`. The exact same session resumed with explicit
  `--sandbox` and retained the write boundary.

### Inherited approvals, trust, hooks, extensions, and MCP

For the tested local configuration:

- `permissions-config.json` was absent.
- Global and repository settings were empty.
- The current repository had no hooks, plugins, agents, instruction directory,
  or MCP override.
- The organization policy disabled both third-party and built-in GitHub MCP.
- Temporary user-level readonly rules were deliberately added and removed;
  no such rule remained after the test.
- Saved trust is not positively proven: `config.json` could not be parsed as
  ordinary JSON, and the initial test used `--trust-folder` explicitly rather
  than relying on a saved trust entry.
- The positive synthetic case for an inherited approval file or loaded plugin
  was not performed. However, the tested configuration had no such existing
  entries to inherit.

These gaps mean the evidence should not be generalized to an arbitrary
Copilot profile with unexplored approvals or plugins. They do not show a
write escape in the selected tested configuration.

### Future production launcher requirements

The report does not claim that PEACH has implemented a launcher. The remaining
requirements are explicit:

- apply the user-level readonly rules in every reviewer launch;
- pass `--sandbox` explicitly for initial and resumed reviewer sessions;
- verify the exact session ID/candidate/permission scope;
- fail closed if the rules or sandbox cannot be applied.

This is a product implementation contract and requalification obligation, not
missing pre-design evidence. No production launcher exists yet to validate.
The tested CLI behavior is sufficient as pre-design permission-boundary
evidence for the selected Copilot configuration.

The outer Bubblewrap option was separately found incapable of nesting the
native sandbox and unsafe to expose Copilot login state. It remains a
fallback option only if the native sandbox cannot satisfy a future
qualification; it is not a pre-design reason to reject the native-sandbox
path.

### Missing evidence assessment

No genuine pre-design blocker is found by the missing future-launcher and
saved-trust evidence. The exact host/configuration boundary was demonstrated.
The positive inherited-approval and production-launcher cases are later
implementation qualifications, to be verified on the exact production
configuration.

## V-06 — Process identity and reconciliation

**Verdict: PASS for the recorded local and guest-reboot scope.**

The recorded evidence is in
[TECHNICAL_VALIDATION_RESULTS.md](TECHNICAL_VALIDATION_RESULTS.md), sections
6 and 7.2, 7.7.

- Two local fixtures covered supervisor exit, orphan adoption, launch gaps,
  duplicate launch, live lock busy, stale PID/boot identity, and preserved
  partial work.
- Inherited-lock and unheld-lock detached writers were tested. A stale attempt
  was paused and explicit reconciliation was required.
- An owned process group was terminated only after identity matching.
- A persistent Ubuntu 24.04.5 KVM guest changed boot ID across ACPI reboot.
  The state became `needs_reconciliation`; the old writer was not signalled,
  there was no automatic relaunch, and the partial candidate remained.
- The probe did not observe a second writer or candidate loss.

The acceptance criterion is process identity and duplicate-writer prevention
for the target guest scope. It was not required to prove physical-host power
failure, storage failure, or exactly-once external side effects. Those limits
are preserved and remain residual operating risks.

## Applicable Round 2 conditions

| Round 2 condition | Current disposition | Pre-design effect |
| --- | --- | --- |
| 1. IR-01/RR-01 textual corrections | **PARTIALLY SATISFIED / NON-BLOCKING** | The approved requirements control the stale IR-01 sentence; §11 and §13 record the 30-day raw-log boundary and retained audit records. Historical-report editorial cleanup and history-view field confirmation remain. |
| 2. Apply 14 decisions and run-specific inputs | **PARTIALLY SATISFIED / NO GENERAL BLOCKER** | A-03, HD-01–14, and the subscription-only A-01 scope are consistent. B-02/DC-01 and real-project inputs apply when that real-project or native-history path is used. |
| 3. V-01/V-05/V-06 evidence | **SATISFIED** | All three have recorded PASS closure evidence on the stated scope. |
| 4. V-02 before Pi use | **UNSATISFIED / ROLE-SPECIFIC** | Pi model selection is recorded, but actual account, billing, reasoning mapping, review behavior, and write isolation are not closed. Pi does not block the primary qualified path. |
| 5. Unattended-use controls | **UNSATISFIED / LATER GATE** | V-03, V-04, V-07, V-08, V-09, V-13, V-15, and applicable POC-07 work remain before unattended real use. They are design/implementation obligations, not pre-design blockers. |
| 6. V-16/V-17 remain 1.0 gates | **PARTIALLY SATISFIED / 1.0 ONLY** | Requirements and scope retain automatic fallback and five-harness conformance. V-16 and V-17 remain release gates. |

The Round 2 decision is therefore not contradicted. It was explicitly
`GO WITH CONDITIONS`, with V-01/V-05/V-06 and later staged gates separated.

## Remaining IR-01, RR-01, and requirements-review findings

### IR-01 residual

The substantive defect is resolved: the approved requirements §§9 and 17
distinguish ordinary PASS from owner-only recorded non-PASS acceptance, and
mandatory tests and approvals remain binding.

The old sentence in
[FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md), section 16, still says
“overrides cannot bypass that rule.” Round 2 classified this as a one-sentence
editorial residual. It can be misread, but it does not change the approved
baseline. Disposition: keep the requirements controlling; reword or explicitly
supersede the sentence. No pre-design blocker.

### RR-01

The 30-day raw-log policy and retained acceptance/audit records are now
recorded in `PROJECT_REQUIREMENTS.md` §§11 and 13, the owner decision register,
and `REQUIREMENTS_CHANGE_LOG.md` C-15/RC-15. The detailed history-view fields
and native-harness history settings remain under B-03/DC-01. Disposition:
resolved as policy and requirements text; fields may be decided during history
view design. No pre-design blocker.

### Requirements independent review findings

- **RIR-01:** CLOSED by A-03. The approved 372d blob is explicit and exact in
  the current worktree.
- **RIR-02:** SUBSTANTIVELY CLOSED. The requirements control over the stale
  IR-01 feasibility sentence. Its literal rewording remains a low editorial
  cleanup.
- **RIR-03:** LOW / OPEN. [README.md](../README.md) still has the misspelled
  requirements link (`docs/ROJECT_REQUIREMENTS.md`) and omits Agent Arena from
  its Inspiration list. This is documentation-only and does not affect
  authority or readiness.

## Material inconsistencies and actionable findings

| ID | Severity | Disposition / evidence | Impact | Recommended resolution |
| --- | --- | --- | --- | --- |
| PBD-01 | LOW | The approved requirements blob 372d matches the worktree, while `HEAD` contains 2dada. | A clean checkout of HEAD does not contain the approved requirements text until the blob is persisted in branch history. | Persist the approved requirements blob on a normal branch/commit and update baseline status; do not alter requirements content. This is repository handoff hygiene, not a blocker to design. |
| IR-01 | LOW | [FEASIBILITY_REVIEW.md](FEASIBILITY_REVIEW.md) retains the stale override sentence. | It could confuse a reader using the feasibility report instead of the approved requirements. | Reword or mark it explicitly superseded. Preserve the original finding ID and history. |
| RR-01 | LOW | Raw logs are set to 30 days, with summaries/audit records retained; history view fields remain B-03/DC-01 items. | A history view could overpromise raw prompt or error-log access past 30 days. | Confirm history fields when that feature is designed; no pre-design implementation is required. |
| RIR-03 | LOW | README requirements link is misspelled and Agent Arena is omitted from the Inspiration list. | Reader navigation and reference completeness; no requirements or technical-gate impact. | Correct the link and align the reference list in a separate documentation change. |
| PBD-02 | LOW | V-05 has no positive synthetic inherited-approval/saved-trust case, and the future launcher is not implemented. | The tested result cannot establish behavior for an arbitrary profile containing previously saved grants or plugins. | Verify the exact production launcher configuration before claiming inherited state, and use fail-closed behavior. Revalidate after sandbox or CLI configuration changes. |

No finding above is a blocker for system design. PBD-02 is a future launcher
qualification; it is not evidence of a present write escape in the tested
configuration.

## Stale historical statements

The following statements are historically dated or explicitly superseded:

- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) still says V-05 is PARTIAL and a
  pre-design blocker. This was the pre-V-05 closure summary and is now stale
  relative to the later validation results and readiness assessment.
- [REQUIREMENTS_INDEPENDENT_REVIEW.md](REQUIREMENTS_INDEPENDENT_REVIEW.md)
  states that A-03 is pending and V-01/V-05/V-06 are unsatisfied. It was
  written before those closures and remains a valid pre-closure review record.
- [FEASIBILITY_FINDINGS_RESOLUTION.md](FEASIBILITY_FINDINGS_RESOLUTION.md)
  describes requirements blob `2dada6c7...` because that was the revised
  report snapshot. A-03 later approved 372d. This is historical traceability,
  not a change to owner authority.

These stale statements should be preserved as review history and interpreted
through the later approved requirements and validation reports.

## Residual risks and later-stage validation gates

The following are real obligations, but none is an additional pre-design
blocker:

1. **Pi and real-project enablement:** complete B-01 and V-02 before using Pi;
   obtain B-02 and B-05 before real project/provider/plan use.
2. **Review behavior:** V-04 covers zero-finding PASS, finding dismissal,
   owner exception, loop convergence, and stale candidates.
3. **Plan and state handling:** V-03 covers plan drift and source-item
   mapping; V-07 covers visible errors and manual switching.
4. **Resume and handover:** V-08 covers exact resume, candidate identity,
   account/workspace/permission parity, and creation-on-miss negatives.
5. **Cumulative acceptance:** V-09 covers a later step passing locally while
   breaking an earlier accepted test.
6. **Transcripts and history:** V-13 covers missing/truncated/rotated native
   evidence and 30-day PEACH-log behavior. Native history settings remain
   DC-01/B-03.
7. **Agent escalation and I/O:** V-15 covers durable human escalation;
   POC-07/I-O covers streams, cancellation, backpressure, disconnect, and
   reconnect behavior for the selected modes.
8. **Recovery and external effects:** V-06 does not prove physical-host
   failure, storage failure, or exactly-once external side effects. Such risks
   must be accepted or further qualified.
9. **Implementation milestones:** V-11 validates the dummy-project closed
   loop; V-12 validates PEACH running on its own confirmed plan in an isolated
   worktree.
10. **Optional and 1.0 features:** V-10 for Git publication, V-14 for usage
    data/caps, V-ATTACH for native attach, V-REUSE for source reuse, V-16 for
    preauthorized automatic fallback, and V-17 for five-harness conformance.

## Evidence limitations

- No paid or authenticated model calls were performed for this review.
- The temporary raw Copilot JSONL and probe logs used for V-05/V-01 were
  report summaries or deleted fixture evidence; they were not available for
  direct reinspection.
- No independent provider bill or Copilot account identity was available.
- No physical-host power-cycle, storage-failure, or external exactly-once
  experiment was performed.
- No live Pi account, reasoning, review, or billing qualification was
  performed.
- No PEACH product launcher or end-to-end runner was implemented or executed.
- Git history was checked for relevant blob and baseline traceability, but this
  review did not claim a commit or branch state not demonstrated by the worktree.

These limitations do not change the pre-design closure conclusions. They are
the reasons for later requalification and staged gates.

## Final disposition

- **Blocker closure evidence: PASS**
- **System design readiness: READY FOR SYSTEM DESIGN**

Recommended next action: begin system-design work using the approved 372d
requirements blob as the authority and the staged validation matrix as design
contracts. Do not begin product implementation or unattended real-work
execution. At design kickoff, record the V-05 production-launcher
fail-closed contract and the IR-01/RR-01/RIR-03 documentation dispositions,
while preserving all existing review history and finding IDs.
