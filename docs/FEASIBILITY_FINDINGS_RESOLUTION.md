# PEACH feasibility findings resolution

**Revision date:** 3 December 2026 (Australia/Melbourne)  
**Project verdict:** GO WITH CONDITIONS  
**Revision readiness:** READY FOR INDEPENDENT RE-REVIEW

This record addresses the [independent audit](FEASIBILITY_INDEPENDENT_REVIEW.md) of the [feasibility assessment](FEASIBILITY_REVIEW.md) at `a236558`. The [requirements](PROJECT_REQUIREMENTS.md) are the authority. Their verified Git blob is `2dada6c7fde720d0c09e5a8e4c1fc167722b868b`. Section, change, risk and validation IDs below refer to the revised assessment unless stated otherwise.

“Blocking” refers to an open project gate, with the scope named in the row. A documentation correction can be complete while the behavior it describes still needs testing. The audit's prior quality verdict remains FAIL for its reviewed snapshot. The revised report is ready to submit for another independent review.

## Consolidated disposition

| Finding ID | Severity | Disposition | Changes Made | Remaining Issues | Blocking |
| --- | --- | --- | --- | --- | --- |
| IR-01 | Critical | RESOLVED | Recorded strict ordinary PASS and owner-only audited exceptions. | V-04 and V-05 exercise the exception boundary. | Acceptance validation before unattended use. |
| IR-02 | High | RESOLVED | Recorded three initial harnesses and all five as a 1.0 gate. | V-17 qualification. | Yes, 1.0 release. |
| IR-03 | High | RESOLVED | Recorded initial manual switching, preauthorized automatic fallback for 1.0 and human-directed retry. | V-07 and V-16 qualification. | V-07 before unattended use. V-16 for 1.0. |
| IR-04 | High | VALIDATION REQUIRED | Owner requires cumulative tests before every step completes. | Run V-09 negative regression case. | Yes, before unattended use. |
| IR-05 | High | VALIDATION REQUIRED | Added inherited trust and permissions, independent isolation and target-host probes. | Prove effective launch and resume boundaries. | Yes, V-05 pre-design. |
| IR-06 | Medium | RESOLVED | Replaced blanket TUI claim with mode-specific evidence. | Qualify actual attach modes if required. | No for initial loop. |
| IR-07 | Medium | PARTIALLY RESOLVED | Added local profile evidence and recorded the chosen Pi backup model. | Confirm account, billing, effective model and settings. | V-01 for primary pair and V-02 for Pi use. |
| IR-08 | Medium | PARTIALLY RESOLVED | Recognized native usage data and soft caps. Added V-14. | Display scope and cap policy. Monitoring remains later. | No for initial loop. |
| IR-09 | Medium | RESOLVED | Kept user-requested Git choice optional with attribution/outgoing-history checks. | V-10 required to offer the feature. | Optional feature only. |
| IR-10 | Medium | VALIDATION REQUIRED | Added process identity, orphan/PID-reuse cases, and Codex resume permission parity. | V-06 and V-08 actual behavior. | V-06 pre-design. V-08 before unattended use. |
| IR-11 | Medium | VALIDATION REQUIRED | Owner approved fresh independent review for false positives and owner adjudication of remaining disputes. | Exercise dismissal, escalation and verdict handling in V-04. | Yes, before unattended use. |
| IR-12 | Low | RESOLVED | Applied existence and identity rules to Copilot, Pi and OpenCode V2. | Per-adapter negative and resume cases in V-08. | No separate gate. |
| IR-13 | Low | RESOLVED | Fixed the assessment's authoritative path and recorded the README's stale link. | README link is tracked outside this revision. | No. |
| IR-14 | Low | RESOLVED | Marked 1.0.118 tested and 1.0.119 subsequent. Removed rolling latest labels. | Newer versions need their own qualification. | No. |
| IR-15 | Low | RESOLVED | Added auth status and native transcript recovery with integrity and retention limits. | V-13 format and recovery validation. | No separate gate. |
| IR-16 | Medium | RESOLVED | Classified eligible local plans FC and other profiles per account. | Current account entitlement and billing in V-01/V-02. | No separate gate. |
| IR-17 | Medium | RESOLVED | Moved dummy and self-hosting runs into post-implementation milestone acceptance. | Execute V-11/V-12 once runnable. | No pre-design gate. |
| IR-18 | Low | RESOLVED | Retained the local threat model, with hosting and distribution qualification scoped to those uses. | Actual isolation remains under IR-05. | No separate gate. |

## Finding details

### IR-01 · Critical · Resolved

The audit correctly identified that the old matrix replaced the baseline's alternative paths with a strict conjunction. Requirements §9 lines 158–177 explicitly distinguish override from PASS, and §17 lines 340–349 permit recorded override of a required review and explicit exemption of a blocking finding. They independently require approvals, tests and acceptance criteria. §§2–3, 7, 9, 16–20, C-03 and C-11 restore that distinction. The owner's strict PASS direction applies to ordinary automated acceptance. A permitted exception records actor, reason, authority, candidate, original result and affected checks/findings and can satisfy only its authorized criterion. The owner confirmed that only they may grant an exception. Required tests, criteria and mandatory approvals still apply. V-04 and V-05 exercise enforcement.

### IR-02 · High · Resolved

The finding is valid. §3 lines 36–51 names all five harnesses, and the scope note calls multi-harness support core. Prior owner direction establishes which three go first. It does not change the supported list. §§2–3, 15, 17–20 and C-12 establish a five-harness release qualification gate with V-17 criteria for the named adapters. The owner confirmed 1.0 as the release gate. Full-scope release conformance is blocked until all five pass qualification or the baseline is formally amended.

### IR-03 · High · Resolved

The finding is valid for automatic switching and partially valid for retry. §10 lines 181–193 explicitly requires user-authorized automatic switching for the listed availability triggers. §16 line 326 requires retry support without specifying automatic retry. §§2–3, 11, 15, 17–20 and C-08 record the owner's first-slice manual choice and preserve the automatic requirement at the fallback qualification milestone. V-16 checks the five triggers, authorization, billing, reconciliation and retained findings, with no verdict-driven switching. Relying on automatic fallback remains blocked pending evidence. The owner confirmed preauthorized automatic fallback for 1.0. Retry of the same agent remains human-directed through 1.0.

### IR-04 · High · Validation required

The workflow gap is valid. §17 requires necessary tests and acceptance criteria, but sets no cumulative cadence. A later candidate can pass its own tests while breaking a previously accepted test. §§3, 6–7, 10, 15, 17–20 record the owner's decision to require cumulative tests on the current candidate before later completion or publication and record R17, C-13 and V-09. The test must include a step-local pass and prior-test failure. The existing dummy plan runs the full suite for Step 2. The owner confirmed this cadence for every step. A review exception does not waive required tests. The negative experiment is required before unattended use.

### IR-05 · High · Validation required

The finding is valid. Copilot 1.0.118 help and current documentation corroborate trusted directories, saved approvals and shell-only sandbox limitations. Codex documents trusted project configuration, and Pi documents project trust. This is evidence of state that could change effective permissions, rather than evidence of a successful unauthorized write. §§2, 4, 13, 15, 17–19 add isolated role configuration, effective instructions and authorization inputs, independent write enforcement and V-05 synthetic inherited-state probes. V-08 checks resume parity. This blocks design authorization for the selected reviewer until its launch boundary is proven, and blocks unattended use until resume parity is established. [Copilot config](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) · [Codex configuration](https://learn.chatgpt.com/docs/config-file/config-advanced) · [Pi security](https://docs.pi.dev/latest/security)

### IR-06 · Medium · Resolved

The claim was too broad. Claude Code documents background-session attach. Copilot 1.0.118 help and current docs show `--connect` for a remote session, which is a different contract. OpenCode V2 server sessions and TUI modes also differ from generic local pipe attachment. §§3–4, 8, 12, 15, 17–19 now treat checkpoint takeover and live attach by supported mode. No local live attach was demonstrated. Initial loop qualification can use checkpoint takeover. [Claude Code CLI](https://code.claude.com/docs/en/cli-reference) · [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) · [OpenCode V2 source](https://github.com/anomalyco/opencode/blob/4e517ca4987fd57daffef1b47dd16c31c165b114/packages/cli/src/commands/commands.ts)

### IR-07 · Medium · Partially resolved

The missing positive evidence is valid. On 3 December, Codex's two target configuration keys matched. A read-only scan of 93 Copilot event files counted 1,499 lines with the exact model and effort in the same object, without emitting event contents. The audit's default-profile Pi catalog observation is attributed, while offline Pi 1.7.0 RPC was independently repeated. §§1–5, 18–20 distinguish configuration, historical metadata, catalog and live selection. Event records do not attest current prompt execution or billing. V-01 gates the primary pair, and V-02 gates use of Pi as a backup. The owner selected `deepseek/deepseek-flash` for Pi backup qualification. Before a paid check, the owner must specify the account and spending limit. [Codex pinned catalog](https://github.com/openai/codex/blob/fcff6f6317b59220fa4a928b10c8f75cc706960d/codex-rs/models-manager/models.json#L1045) · [GitHub supported models](https://docs.github.com/en/copilot/reference/ai-models/supported-models) · [Pi CLI](https://docs.pi.dev/latest/cli)

### IR-08 · Medium · Partially resolved

The technical point is valid. Codex exposes usage events, installed Copilot exposes `--usage-output-file`, and idle Pi returned a stats payload. Those surfaces have different units and time scopes. Copilot's credit cap is soft and in preview. §§3–5, 12, 15, 18–20 and V-14 call for preserving supported usage and verifying its scope, labels and any cap. The audit recommends first-version display. Display is optional for the first closed loop given the owner's priority and the open telemetry decision. Quota detection remains deferred by the owner. Exact currency and provider enforcement still need qualification. [Codex Exec events](https://github.com/openai/codex/blob/fcff6f6317b59220fa4a928b10c8f75cc706960d/codex-rs/exec/src/exec_events.rs) · [Copilot credit limits](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/set-session-limit) · [Pi RPC](https://docs.pi.dev/latest/rpc-commands)

### IR-09 · Medium · Resolved

The audit correctly distinguishes the user-requested option from §16 line 333, which prohibits unauthorized Git changes. It also identifies an attribution problem with a shared working tree. §§3, 7, 17–20, C-14 and V-10 keep the option after completion and qualify it separately. Use an isolated candidate or reviewed baseline/hunks, check the outgoing history including earlier skipped steps and stop on uncertain attribution. A failed push leaves the step's completion record intact. The first dummy/self-hosting loop has no Git publication dependency. V-10 remains the optional feature gate. [Git worktree](https://git-scm.com/docs/git-worktree) · [Git push](https://git-scm.com/docs/git-push)

### IR-10 · Medium · Validation required

The finding is valid. Linux exposes process start time, group and session alongside PID. TAKT's pinned recovery example was verified by the audit. Locally, Codex 0.172.0 resume help exposed `-c` and lacked the subcommand's sandbox/profile switches. Help cannot prove effective policy. §§4, 8, 10, 15, 17–19 and V-06/V-08 add durable ownership evidence, launch gaps, stale locks, PID reuse, orphan adoption or termination and launch/resume parity. Process groups do not cover all detached or remote actions. An unverifiable worker blocks a second launch. V-06 blocks design authorization, and V-08 blocks unattended use of the affected resume path. [Linux process stat](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html) · [TAKT reconciliation](https://github.com/nrslib/takt/blob/7ba034dcd925057c01b9a939a728ce40a2ea492d/src/features/daemonTurn/reconcileLostRun.ts) · [Codex config](https://learn.chatgpt.com/docs/config-file/config-reference)

### IR-11 · Medium · Validation required

The undefined disposition was a real gap. Dismissing an invalid finding after checking its evidence and explicitly exempting a valid finding are distinct judgments. §§7, 9, 15, 17–20 record stable identity, candidate, actor, reason, evidence, retained verdict, fresh independent review and bounded escalation. An invalid finding does not become PASS through dismissal. A later valid zero-finding verdict may meet ordinary PASS with the other evidence. The owner confirmed that an independent reviewer may dismiss a false positive with evidence. The owner adjudicates disputes that remain. V-04 must exercise both paths and convergence. The report proposes owner, operator, authorized approver and auditor roles that a single user may combine where policy permits. See baseline §§8–9 and 17.

### IR-12 · Low · Resolved

The claim is valid. Copilot 1.0.118 help and official documentation distinguish `--session-id` creation on a missing UUID from the broader `--resume` lookup. §§4, 8, 19 require an existing full identity and verify history and candidate continuity across harnesses. V-08 includes missing and mismatched sessions. No live resume semantics have been inferred from help. [Copilot CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)

### IR-13 · Low · Resolved

The claim is valid in the current checkout. `git hash-object docs/PROJECT_REQUIREMENTS.md` reproduced the audit's blob and the old path is absent. The report header and §3 now link the correct path and note the README's stale link. The README fix is outside the authorized edit scope. [Requirements](PROJECT_REQUIREMENTS.md) · [README](../README.md)

### IR-14 · Low · Resolved

The finding is valid. The installed Copilot CLI re-reported 1.0.118, and GitHub has a published 1.0.119 release. §4 now uses published evidence pins and calls 1.0.118 the tested pin. The audit's exact UTC publication timestamp is unnecessary to establish the correction and was not independently re-established here. [1.0.118 release](https://github.com/github/copilot-cli/releases/tag/v1.0.118) · [1.0.119 release](https://github.com/github/copilot-cli/releases/tag/v1.0.119)

### IR-15 · Low · Resolved

The omission is valid. Codex documents `login status` and native rollout persistence. Copilot documents its session store, and the read-only local aggregate verified the presence of `events.jsonl`. Pi documents readiness checks and session JSONL. §§3–5, 8, 10, 12–13, 15, 19 add these as partial detection and corroborating evidence. V-13 models missing, stale, truncated, rotated or mismatched evidence and secret retention. No universal stream reconstruction is assumed. [Codex authentication](https://learn.chatgpt.com/docs/auth) · [Copilot config](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) · [Pi CLI](https://docs.pi.dev/latest/cli) · [Pi session format](https://docs.pi.dev/latest/session-format)

### IR-16 · Medium · Resolved

The distinction is valid. Official local authentication and programmatic-run docs support existing subscriptions in eligible cases. §§2–5 classify the documented eligible local route FC and preserve per-profile validation. Historical usage does not establish account entitlement or billing for a new turn. A universal no-cost guarantee is unsupported. V-01/V-02 cover account use and billing. [Codex authentication](https://learn.chatgpt.com/docs/auth) · [Copilot authentication](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/authenticate-copilot-cli) · [Copilot billing](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing)

### IR-17 · Medium · Resolved

The sequencing defect is valid. The repository has a dummy fixture and no runnable PEACH implementation. The self-hosting trial also depends on a confirmed PEACH plan. §§2, 18–19 move V-11/V-12 to implementation milestone acceptance and specify which probes precede design authorization and which close before unattended use. Both full trials remain pending. [Dummy fixture](../tests/fixtures/closed_loop_dummy_project/README.md)

### IR-18 · Low · Resolved

The audit endorsed the local, single-operator threat model. §§13 and 15 preserve it and scope hosting, redistribution and code reuse to their own qualification. Applicable terms for a selected local profile still matter. The evidence and target-host isolation gates under IR-05 remain. [Codex auth](https://learn.chatgpt.com/docs/auth) · [Copilot terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features) · [Claude Code legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)

## Additional audit recommendations and verification

- Audit §§8–9 also identified prose-only criteria, original-plan closure, handover receipt, stale evidence, corrupt sessions, plan amendment impact and workspace ownership. Revised §§6–10 and V-03/V-04/V-06/V-08 address these. Candidate, plan and test-evidence identities bind acceptance. The handover acknowledgment only establishes evidence of receipt. Workspace lock scope and external attribution are explicit.
- Audit §§11–13 raised inherited instructions, transcript exposure, sandbox defaults, Git isolation, maintenance evidence and requirement drift. Revised §§13–15 and C-07/C-14 address them. §14 adds checked public release views and records the limitations of activity, adoption and repository size as maturity signals. The reviewer reported that the README's Inspiration list omits Agent Arena. §14 covers it and the README is outside this edit scope. File-level license review remains necessary before reuse.
- Audit §16 lists V-01 through V-15. All are mapped in revised §19. V-16 and V-17 cover retained fallback and five-harness conformance. Appendix links, owner decisions and pending gates are cross-checked in the standalone assessment. The current fixture's happy-path prose mixes a skipped prior commit with later publication. V-10 and V-11 require separate disposable runs or reviewed attribution so that prior uncommitted changes are not silently published.

The audit suggests lowering R01 likelihood for the primary pair. The new local evidence reduces uncertainty about configuration and historical availability. It does not measure effective prompt-mode substitution rates, so the report retains Medium likelihood with limited confidence for live pins. The audit's summary table calls IR-10 non-blocking, while its explicit design conditions require V-06. The revised report follows that scoped condition and places resume parity before unattended use. Similarly, IR-07's documentation omission is distinct from the live V-01/V-02 gates. The requirements call for traceable research but do not specify a separate document. The revised report keeps that record in §§14 and 21 and explicitly limits maturity and reuse conclusions.

The current revision addressed the report defects and records open project gates explicitly. The 14 confirmed owner decisions are recorded in §20 of the assessment. Before design authorization, obtain primary-pair profile, reviewer boundary and process-recovery evidence. Paid checks still need the specific account and spending limit. Pi backup use has its own profile gate. Before unattended use, close the plan, review, regression, resume, fallback and other applicable checks in §19. No live model turn, permission probe against the real user profile or product end-to-end run was performed for this revision.
