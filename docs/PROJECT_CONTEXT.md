# PEACH Project Context

Last updated 2026-12-13 (Australia/Melbourne)

This document is a navigation and session-handover aid. It does not replace
the approved requirements, owner decisions, validation evidence, or reviews.

## Current combined integration status: R21 PASS (2026-12-13)

R20 remediation is complete in the exact five-path candidate. The required
six-suite run passed 431 tests in 1817.187 seconds, exit 0; focused recovery
regressions and Ruff lint/format, compileall, and diff checks also passed.
R21 completed at the single Owner-authorized invocation 23/23 with
`VERDICT: PASS` and no code findings. Assessment is
`.reviews/IP-06C-D-E_integration/round_21_assessment.md`; the report and
post-invocation integrity are `round_21_review.md` and
`round_21_integrity_after.json`. The report has 11 progress-narration lines
against its no-narration prompt; this protocol deviation is separately
recorded and does not affect the content verdict. The fresh snapshot contained
85 tracked files, the exact five-path candidate diff, and 142 hash-listed
inputs; all post-review integrity checks passed. Copilot CLI 1.0.125 ran with
`--allow-all --model mai-code-2-flash --reasoning-effort max --sandbox
--trust-folder --silent -p`. The Owner draft hash remains unchanged. V-11
remains pending, and no product run is claimed. The R21 authorization is
consumed; wait for new explicit Owner authorization before any further review
or plan step.



R18 used attempt 18/20 and returned FAIL with one valid live/public repair
context validation mismatch. The five-path remediation aligns live recovery
checks for trigger-specific findings, unique evidence, source ordering, saved
context attempt ownership, and validates the ordered obligation chain before
fix recovery. Format-1 repair contexts remain fail-closed per R17. Self-review
is `.reviews/IP-06C-D-E_integration/round_18_remediation_self_review_20261213.md`;
the 427-test six-suite passed in 1896.146 seconds. Focused regressions, Ruff,
formatting, compileall, and diff checks pass. R18's snapshot-local package and
95 hash-listed inputs passed post-review integrity; one candidate-seal
materialization check was blocked by scratch sandbox policy. The original
report and assessment remain under `.reviews/IP-06C-D-E_integration/`.

The invariant-matrix self-audit covers trigger, format, repeated/interrupted
recovery, rejection rebuild, and live/public replay, with positive and
single-field mutation controls. This is the pre-review method for reducing
repeated rounds while preserving full independent review. The Owner authorized
R19 at attempt 19/20 and sending a fresh isolated snapshot to Copilot. Keep the
required `mai-code-2-flash`, `max`, `--allow-all`, non-interactive,
`--sandbox`, and `--trust-folder` configuration; CLI 1.0.125 exposes each
setting. R19's fresh snapshot local gate passed for the exact five-path
candidate and 122 contained, hash-matched inputs; the invocation, review,
assessment, and post-review integrity evidence are recorded above and in the
round artifacts.
The R21 snapshot preserved the Owner draft at SHA-256
`16731546aa8e2dde8798194df97af0cb8804b75a007ce1c5ee3c6fc980dc4206`. After
R21, the Owner authorized updating `docs/PROMPT_METHOD_TEMPLATE` with review
lessons: comprehensive pre-review invariant coverage, token-efficient output,
and a configurable reviewer count. The updated draft SHA-256 is
`62a1619cdf35dad2c103407c2f3aa3c1939659858e27f08ffc84a949f4b31d28`; this
method template does not override `.reviews/WORKFLOW.md` or grant a new review
invocation. Do not start IP-07A. V-11 remains pending; no real PEACH product
run is evidenced.

Combined integration R15 is consumed at attempt 15/20. The fresh isolated
Copilot invocation exited 0 and returned two valid, in-scope findings:
R15-F01 identifies omitted dispute and intermediate repair attempt IDs in the
live/public attempt-ownership registries; R15-F02 identifies a missing link
from repair trigger context to the next coder-attempt start. Their assessment
and root-cause/history comparison are in
`.reviews/IP-06C-D-E_integration/round_15_assessment.md`. The report content
verdict FAIL is justified. The report violates the required output protocol
(session transcript precedes the sections and the final verdict is bolded),
and its HEAD string is a transcription error; see
`round_15_report_protocol_validation.json` and
`round_15_integrity_after.json`. All candidate and bundled-input integrity
checks passed for the exact five-path snapshot. Copilot reported 425 passing
six-suite tests. R15 remediation validation subsequently passed 426 tests;
R16's review and remediation are summarized above.

The assessment was saved before code edits. Remediate both defects with a
complete shared attempt-identity contract and ordered repair-context replay,
add regressions in the existing five-path candidate, self-review, and run the
required checks before fresh combined R16 at 16/20; these checks are now
complete. The Owner draft
`docs/PROMPT_METHOD_TEMPLATE` remains unchanged at SHA-256
`16731546aa8e2dde8798194df97af0cb8804b75a007ce1c5ee3c6fc980dc4206`. Do not
start standalone C/D reviews, IP-07A, or another plan step. V-11 remains
pending and no PEACH product run is evidenced.

R08's first preparation gate checked all 1,162 input hashes but did not verify
that the inputs were inside the Copilot sandbox root. This was found before
launch; attempt 8 remains unconsumed. A revised snapshot is being prepared
with the entire read-only bundle nested under the snapshot's `.reviews/`
directory. The first package and gate remain preserved for audit.

Revision-01's gate is preserved as a no-invocation failure: its copied CLI
config named the earlier snapshot path, and the local checker expected a
nonexistent config field. Fresh snapshot revision 02 is
`.reviews/IP-06C-D-E_integration/snapshot_round_08_revision_02`; its
1,179-input contained package and CLI configuration passed gate revision 02.
Final input-bundle revision 03 passed its containment-aware pre-invocation
gate. Copilot completed R08 attempt 8/20 using the required model, reasoning,
permission, sandbox, and trust-folder settings. The report is
`.reviews/IP-06C-D-E_integration/round_08_review.md`; assessment
`.reviews/IP-06C-D-E_integration/round_08_assessment.md` validates its one
finding before remediation. Live accepted-stage handover replay accepts four
evidence references after recovery, even though public report replay requires
the fifth attempt-record reference. A synthetic probe reproduced the live
gap. R06-F04 remains fixed in public replay; R08-F01 is a distinct live path.
Post-review integrity passed for the exact five candidate paths, all 1,186
inputs, prior bundle, R07 history, and Owner draft. Attempt 8/20 is consumed.
R08-F01 remediation and self-review are complete: live replay requires the
fifth attempt-record reference after accepted-stage recovery, while
unrecovered four-reference legacy history remains supported. Focused tests
pass (2 tests), the required six-suite command passes 419 tests in
1,683.409 seconds, and Ruff, format, compileall, and diff checks pass. The
initial full-suite run stopped at exit 130 after a format-only issue was
found; the corrected revision-02 run passed.

R09 was prepared as a fresh snapshot at
`.reviews/IP-06C-D-E_integration/snapshot_round_09`, with the exact five-path
candidate and 1,254 read-only inputs inside the Copilot sandbox. The
containment-aware pre-invocation gate revision 02 passed. Automatic approval
review then rejected the elevated Copilot launch before process creation,
because it considered the prior authorization insufficiently explicit about
the external destination and payload. R09 is consumed at 9/20 as a setup
block: no Copilot report, content finding, or verdict exists. The rejection,
setup assessment, and unchanged-snapshot integrity record are under
`.reviews/IP-06C-D-E_integration/round_09_*`. After explicit authorization to
send these candidate files and bundled review history to GitHub Copilot,
prepare fresh combined R10 at 10/20. The Owner has now explicitly authorized
the five candidate files and the 1,254 read-only inputs for transmission to
the external GitHub Copilot service using `mai-code-2-flash`. Carry the R09
rejection and integrity evidence into R10, keep Copilot `--sandbox` enabled,
and do not start standalone C/D reviews or IP-07A.
## Latest individual review: IP-06C R32 (2026-12-12)

IP-06C R32 is consumed at 32/40 with `VERDICT: FAIL`. Its assessment validates
two findings: `_pause()` could let an unavailable non-handback evidence
reference prevent a source-linked checkpoint, and an ordinary or
cross-workspace artifact could be recorded as a candidate digest without a
candidate seal/workspace binding. The report, assessment, invocation, and
integrity records are under `.reviews/IP-06C/round_32_*`.

Both findings are fixed in the shared candidate. `_pause()` filters the full
checkpoint evidence tuple immediately before publication. Candidate lineage
now requires an intact seal, `review` and `test` authorization, and matching
live/request workspace identity. A quarantined same-workspace seal remains
historical checkpoint lineage but cannot be used for active operations. Final
self-review is `.reviews/IP-06C-D-E_integration/round_01_revision_10_self_review_20261212.md`.
The required six-suite command passed **404 tests in 1646.545 seconds**;
13 focused final regressions passed in 64.401 seconds. Ruff, relevant format
checks, compileall, and `git diff --check HEAD` passed.

## Integration R01–R04 history (2026-12-12)

Integration R01 remains a justified FAIL at attempt 1/20; its candidate-mutation
and ready/fix recovery findings are remediated. R02 was consumed after a local
Copilot session-ownership setup failure; R03 was consumed when automatic approval
rejected the launch before process start. After the Owner approved a fresh
isolated snapshot, R04 ran against the verified HEAD with the four implementation
paths and 893 hash-listed inputs. Its post-invocation integrity passed. The R04
assessment and next action are summarized above; full evidence and all counters
remain under `.reviews/IP-06C-D-E_integration/round_04_*`.

IP-06C R29 is consumed at attempt 29/40. Copilot's original report
`.reviews/IP-06C/round_29_review.md` returned `VERDICT: BLOCKED` with R29-F01.
Assessment `.reviews/IP-06C/round_29_assessment.md` finds the BLOCKED rationale
unjustified: `.reviews/IP-06C/round_29_invocation.json` and exit status prove
a fresh required-config Copilot session completed with exit 0. R29-F01 is
VALID and independently reproduced: an unavailable handover receipt evidence
digest combined with plan drift makes the plan-linked transition fail and
loses handover attempt, preflight, and packet/receipt envelope lineage. This
is an uncovered `_invoke()` path related to R16-F03; R28-F02's direct
post-return checkpoint fix remains valid. Probes are in
`.reviews/IP-06C/round_29_f01_probe_revision_02.log` and
`round_29_f01_probe_revision_03.log`; post-review integrity
`.reviews/IP-06C/round_29_integrity_after.json` confirms all 85 candidate and
745 review-input hashes unchanged.

R29-F01 remediation and coder self-review are complete. `_invoke()` now
verifies adapter-output evidence before creating plan-drift checkpoints, and
`_handover()` uses the same helper. The combined unavailable-receipt/plan-drift
regression verifies the source-linked preview, accepted evidence, separate
handover attempt and preflight, durable packet/receipt envelopes, filtered
unavailable digest, and no handover confirmation. The required six-suite run
passes 400 tests in 1572.622 seconds; Ruff lint/format, compileall, and diff
checks pass. Self-review and logs are in
`.reviews/IP-06C/round_29_revision_12_self_review_20261212.md` and
`round_29_revision_12_self_review_tests.log`.

R29's original `BLOCKED` report remains unchanged; its executable/session
limitation conflicts with the recorded successful fresh Copilot invocation.
Assessment validates R29-F01 and rejects the BLOCKED rationale. IP-06C remains
unqualified and R30 is next. Use `mai-code-2-flash`, reasoning `max`,
`--allow-all`, a fresh non-interactive session, `--sandbox`, and
`--trust-folder`; wait at least 60 minutes for Copilot to finish. IP-06D R11
remains held until C receives a justified PASS; preserve R28-F01 as an IP-06D
carry-forward. Prepare integration R02 only after C and D both pass. IP-06E
R22 remains accepted unless remediation materially changes its report or
terminal paths. Do not start IP-07A. V-11 remains pending; no PEACH product run
or production qualification is evidenced.

IP-06C R30 is consumed at attempt 30/40. The fresh Copilot review used
`mai-code-2-flash`, reasoning `max`, permission `allow-all`, non-interactive
mode, `--sandbox`, and `--trust-folder`; it exited 0 after 28.45 minutes.
`.reviews/IP-06C/round_30_review.md` returns `VERDICT: FAIL` with valid
R30-F01: an unavailable `CoderHandback` reference re-added by `_pause()` makes
post-turn plan drift fall through to a generic `FileNotFoundError` checkpoint,
losing the source-linked preview and coder attempt/session lineage. The local
reproduction is `.reviews/IP-06C/round_30_f01_probe_independent.log`; assessment
`.reviews/IP-06C/round_30_assessment.md` classifies this as a distinct residual
of the R16-F03/R29-F01 evidence-boundary family. R29's exact receipt branch and
R28-F02 direct handover-return fix remain resolved.

The report records 400 passing tests in the six-suite, five additional focused
controls, and successful Ruff lint/format and diff checks. Post-review integrity
`.reviews/IP-06C/round_30_integrity_after.json` confirms all 85 candidate and
784 input hashes/modes, source/snapshot identity, and the exact three-path diff
are unchanged. Copilot created an ignored Ruff cache; its inventory is preserved
at `.reviews/IP-06C/round_30_generated_cache_inventory.json` and the isolated
cache was removed. Invocation metadata is in
`.reviews/IP-06C/round_30_invocation.json`.

R30-F01 remediation and coder self-review are complete. A common
`_verified_evidence_references()` boundary now backs adapter-output filtering;
`_pause()` rechecks returned `CoderHandback` evidence/candidate references,
removes unavailable digests from event evidence, and omits an unavailable
candidate field while retaining attempt, session, scope, and plan-drift preview
lineage. `tests/test_runner_stages.py` adds a regression combining unavailable
handback, candidate, and session evidence with post-turn plan drift. Six focused
R28/R29/R30 and handover-plan tests pass in 32.177 seconds. The required
six-suite command passes 401 tests in 1540.204 seconds; Ruff lint/format,
compileall, and diff checks pass. Self-review:
`.reviews/IP-06C/round_30_revision_02_self_review_20261212.md`; full test log and
status are `.reviews/IP-06C/round_30_revision_02_self_review_tests.log` and
`round_30_revision_02_self_review_exit_status.txt`. The first format check
found one file to format; Ruff corrected it and the final check passes.

The round 30 attempt remains consumed at 30/40. Prepare a fresh full-step
IP-06C R31 against the updated implementation and complete R30 history using
`mai-code-2-flash`, reasoning `max`, `allow-all`, non-interactive mode,
`--sandbox`, and `--trust-folder`; wait for Copilot to finish. Keep IP-06D R11
held until C has a justified PASS and carry R28-F01 to D. Integration R02
remains after the required C and D passes. The Owner's combined C/D/E
integration authorization remains active; do not start IP-07A.

The Owner initially directed that the concurrent edit to tracked
`docs/PROMPT_METHOD_TEMPLATE` be preserved as a workflow draft. This
preservation-only direction was superseded by the later explicit request to
incorporate review lessons and make reviewer count configurable. The revised
prompt remains methodology guidance and does not change `.reviews/WORKFLOW.md`,
previously authorized C/D/integration attempt limits, or any consumed review
count. V-11 remains pending and no PEACH product run is evidenced.

## Prior individual implementation gate: IP-06E R22

R22 returned `VERDICT: PASS` at 22/30 attempts.
The original report and assessment are preserved at
`.reviews/IP-06E/round_22_review.md` and `round_22_assessment.md`. The
assessment validates the PASS, confirms R21 and earlier review regressions
remain closed, and distinguishes prior validation evidence from product-run
evidence. The required six-suite command passed 382 tests in 1161.673 seconds;
Ruff lint/format, compile, and diff checks passed. Post-review integrity
confirms 84 candidate files and 269 review inputs unchanged, matching
repository identity, and the excluded user document unchanged and absent.
R22 revision-01's wildcard path-checker false positive did not consume an
attempt; revision 02 and the final revision-03 gate passed. A protocol
reassessment corrects the first local heading-check false positive without
editing the original report. IP-06E's implementation-step quality gate passes.
Synthetic evidence does not establish actual product-run occurrence; V-11
remains pending and no PEACH product run is evidenced. At that earlier
checkpoint, IP-07A and integration were unauthorized. The current Owner
authorization supersedes the integration hold only; IP-07A remains outside
scope.

R21 had two preserved local preflight failures before Copilot was invoked:
the first prompt omitted exact output filenames, and the second checker failed
to normalize a Markdown line break in a required phrase. Neither consumed an
attempt. Revision 03 corrected both issues and R21 later completed; see the
original failure records, assessment, and final integrity evidence in
`.reviews/IP-06E/`.

R19's initial prompt-section preflight failed before Copilot invocation and
did not consume an attempt. Corrected revision 02 passed the full preflight,
then automatic approval rejected the `--allow-all` command before Copilot
started because it used the live repository as its working directory. R19 is
consumed as attempt 19/20; it produced no report, finding, or verdict. The
first post-check had false differences because it looked for eleven historical
files outside their isolated snapshot and omitted three repository identity
fields. The preserved reassessment and reconciliation
(`.reviews/IP-06E/round_19_assessment_reassessment.md` and
`.reviews/IP-06E/round_19_integrity_reconciliation_revision_02.json`) rechecked all 84
candidate files, 204 review inputs, full repository identity, snapshot
inventory, and excluded user-document hash as unchanged. IP-06E R20 completed as attempt 20/20. Copilot exited 0 and returned
`VERDICT: FAIL`; `.reviews/IP-06E/round_20_assessment.md` validates three
reproducible defects: cross-domain receipt/check-stage attempt-ID reuse,
nullable review-event attempt binding, and public acceptance of an evaluation
after final step acceptance. Synthetic probes establish code behavior, not
actual product-run occurrence; no PEACH product run is evidenced and V-11
remains pending. The original report is preserved at
`.reviews/IP-06E/round_20_review.md`; the required sections and final verdict
are present, but extensive progress narration violates the report protocol.
The post-invocation integrity check confirms the 84 candidates, 233 review
inputs, repository identity, and unrelated user file remained unchanged; four
Ruff cache files were added only to the isolated snapshot. Three local R20
preflight checker failures did not consume review attempts; the final gate
passed. At round 20, the then-current 20-attempt limit was exhausted and
IP-06E was not qualified. On 2026-12-11 the Owner extended IP-06E to 30 total
review attempts; rounds 01–20 remain consumed and round 21 is next. Remediate
the three R20 findings, then compare the changes against all prior IP-06E
findings and regression coverage before another independent review. This
authorization is limited to IP-06E and does not authorize IP-07A or integration.

On 2026-12-07 the owner added coder self-review before independent review
after each implementation or fix. RC-17, design §4 and IP-06C–E record the
amendment. IP-06C passed in round 23 and IP-06D passed in round 06. The Owner
authorized IP-06E and confirmed IP-04A–IP-04C complete; separate IP-04B
product-qualification limits remain. IP-06E round 13 returned FAIL at 13/20
attempts. Its assessment validates two Copilot findings and one additional
self-review finding: schema-v1 migration could let a terminal event authorize
a report without accepted-step history; ambiguous JSON could make a
plan-bound run appear generic; and multiple start references could hide a
plan binding. Synthetic probes reproduce all three code paths. R03-F04
concerned reportless legacy migration and remains distinct. Historical source
snapshots establish that these paths predate R13 remediation, but do not show
whether they occurred in product use. V-11 is pending and no PEACH product
run is evidenced. Public-schema findings recurred in R09–R12 with concrete
progress. R13 adds schema-v1 migration provenance and exact retained
accepted-event matching, strict JSON parsing, and inspection of every start
reference. It preserves generic completion without start evidence or with
readable non-binding references, and supports schema-v2 report loading after
migration and raw-log expiry. Ten focused regressions and the required
six-suite command pass; the latter ran 355 tests in 981.982 seconds. Ruff
lint, formatting on the ten modified Python files, compileall, diff, and the
excluded user-document hash checks pass. Repository-wide formatting reports
the same 27 files as the R13 pre-remediation snapshot; those unrelated
formatting differences were left untouched. Self-review found no further
in-scope issue. The Copilot report protocol deviation and unchanged
post-review integrity are recorded in the R13 artifacts. See
`.reviews/EXECUTION_STATE.md` and `.reviews/IP-06E/`.

## Historical implementation execution snapshot (2026-12-11; superseded)

- IP-06E R22 completed at 22/30 attempts with one final `VERDICT: PASS`;
  see `.reviews/IP-06E/round_22_review.md` and
  `.reviews/IP-06E/round_22_assessment.md`. The required six-suite command
  passed 382 tests (1161.673 seconds); focused historical controls, Ruff,
  format, compile and diff checks passed. The post-review integrity record
  confirms all 84 candidate files and 269 review inputs unchanged and the
  excluded user document unchanged and absent. R21-F01/R13-SR01,
  R21-F02/R17-F02, R21-F03, and the earlier report/lifecycle findings remain
  resolved. Product-run occurrence is not established; V-11 remains pending.
  IP-06E's implementation-step quality gate passes. Do not start IP-07A or
  integration without separate authorization.

- IP-06E R21 returned `VERDICT: FAIL` at 21/30 attempts. Its original report,
  assessment, exit status, protocol check and integrity record are preserved in
  `.reviews/IP-06E/`. All 84 candidate hashes and 251 review-input hashes match
  the isolated pre-invocation snapshot; branch, HEAD and tracked diff match;
  the excluded user document is unchanged. Independent probes reproduced
  three findings. R21-F01 is a mixed run-start public-replay residual of
  R13-SR01. R21-F02 is an unresolved qualification-status portion of R17-F02;
  the permissive status/verifier check is present in R17, R18 and R20
  snapshots, so it was not reintroduced by R20. R21-F03 is a separate
  malformed `run_state.stage` error boundary, adjacent to R15/R18 parser
  normalization but not reported there; its source predates R17. The R21
  assessment was saved before code changes. Remediation and self-review now
  pass: 8 focused tests and the required six-suite command (382 tests in
  1451.257 seconds), plus Ruff, format, compile and diff checks. The
  qualification fixture now records its positive verifier status explicitly.
  R22 is next at 22/30 attempts (21 consumed). V-11 remains pending, no PEACH product run is
  evidenced, and IP-06E is not qualified. Do not start IP-07A or integration.

- IP-06E R20 remediation and self-review were complete at 20/30 attempts. The
  required six-suite run passed 376 tests (1458.862 seconds), including
  historical lifecycle, receipt, review-provenance, migrated-report, and
  raw-log-expiry cases. The three round-20 findings were fixed; a synthetic
  NULL mutation test was corrected after round-01 source confirmed new review
  events already stored envelope attempt IDs. Ruff lint/format, `py_compile`,
  and diff checks passed. The changes remain in the current candidate and are
  regression gates for later remediation.

- IP-06E R12 returned FAIL at 12/20 attempts; its assessment was saved before
  source edits and reproduces four public report gaps in current and R10
  candidates. The malformed-JSON `run_started` branch is a residual of
  R11-F03 and also reproduces in R10, with the same StateStore source hash in
  R09. Public sealing replays accepted run history through the terminal
  validator, while pre-commit parsing remains structural; public loading
  requires the terminal event to anchor the exact report digest and to use
  the same ArtifactStore instance as its StateStore. The
  lifecycle parser now rejects malformed referenced JSON while preserving
  no-evidence and readable non-binding generic runs. A 36-test
  `test_workflow` run passed before a public-load replay experiment was
  reverted because it required runtime-authority registration after
  completion. A separate generic-StateStore anchor spoof was closed by the
  same-store identity check.
  The first full run found one Runner error-message compatibility
  assertion, corrected with a distinct replay exception and confirmed by a
  full rerun. The final six-suite adjacent run passes 350 tests in 950.499
  seconds, including the new forged-store regression. Ruff lint/format,
  compileall, diff, unrelated user-file hash, and ignored-review-directory
  checks pass. Self-review found no outstanding in-scope issue. Historical
  snapshots establish the findings predate this remediation, but no evidence
  determines whether they occurred in product use; no PEACH product run is
  evidenced. The fresh full-step R13 prompt and isolated snapshot contain 84
  candidate files and 130 review inputs. The final pre-invocation gate passes:
  candidate and review-input hashes, repository identity, ignored-cache scan,
  and unrelated-file exclusion all match; Copilot CLI 1.0.124 exposes the
  required flags, and this version has already used the required model and
  reasoning setting successfully. See
  `.reviews/IP-06E/round_13_integrity_pre_invocation_final.json`. Attempt count
  remains 12/20; round 13 is next under the Owner's existing authorization.

- IP-06E R13 returned FAIL at 13/20 attempts. The complete report is
  `.reviews/IP-06E/round_13_review.md`; its assessment is saved at
  `.reviews/IP-06E/round_13_assessment.md` before remediation. R13-F01 is a
  report-bearing legacy migration path that public loading accepts without
  accepted-step history; R13-F02 is duplicate-key/nonstandard JSON accepted
  as readable non-binding run-start evidence. Self-review added R13-SR01: a
  multi-reference `run_started` containing a valid plan binding can also
  complete as generic without a report. Local probes reproduce all three.
  R03-F04 covered reportless legacy completion and remains distinct in its
  original scope; R13's new probe includes a current report digest and public
  loading. The migration and permissive parser paths predate this review, but
  no evidence establishes actual PEACH product-run occurrence. Copilot reports
  13 focused tests, Ruff, and 350 adjacent tests passing. Candidate and review
  inputs remained unchanged; only an ignored Ruff cache was added to the
  isolated snapshot. The report contains progress narration before its
  structured findings, recorded as a protocol deviation. Attempt 13 is
  consumed. Initial remediation adds schema-v1 report provenance while
  preserving completed lifecycle state and exact-history report reads, adds
  strict JSON parsing, and inspects every start evidence reference. Multi-
  reference non-binding generic starts remain supported; a binding hidden in
  multiple references now triggers the report gate. All 10 focused
  regressions pass, and the six-suite adjacent command passes 355 tests in
  981.982 seconds. Ruff lint, formatting on the ten modified Python files,
  compileall, diff, and excluded user-document hash checks pass. Repository-
  wide formatting reports the same 27 files as the pre-remediation R13
  snapshot; no unrelated changes were made for those existing differences.
  Final self-review found no further in-scope defect. Historical snapshots
  establish these paths predate the fix but do not establish product-run
  occurrence; V-11 remains pending and no PEACH product run is evidenced.
  Attempt 13/20 is consumed. The R14 prompt and snapshot contained 84
  candidates and 143 review inputs, and the pre-invocation integrity gate
  passed. Copilot then exited 1 during session construction because it could
  not register new-session ownership in the read-only session store. The
  report is empty; post-invocation integrity confirms no candidate/input or
  repository changes and no snapshot cache additions. This exact setup failure
  occurred in R05; R06 used the managed elevated route. R14 counts as attempt
  14/20. The fresh full-step R15 prompt and snapshot are prepared with 84
  candidate files and 153 review inputs. Final candidate/input hashes,
  repository identity, cache scan, and user-document exclusion passed; see
  `.reviews/IP-06E/round_15_integrity_pre_invocation_final.json`. Invoke with
  managed elevated session registration.

- IP-06E round 09 is assessed FAIL at 9/20 attempts. R09-F01 is a residual
  accepted-lifecycle gap: replay does not structurally bind clear self-review
  and passing-check evidence. R09-F02 is valid for distinct role-attempt ID
  reuse; the assessment does not endorse blanket uniqueness that would break
  same-attempt event chains. R09-F03 is invalid because audit versions define
  ordering and design §11 does not require monotonic wall-clock timestamps.
  R09-F04 is valid because public report sealing/loading accepts duplicate or
  plan-misaligned step rows. R01/R04/pre-R06 source snapshots already contain
  F01/F02/F04 gaps; no exact prior report finding or product-run occurrence is
  evidenced. A separate protocol check records the single final verdict
  because the original integrity script selected a trailing blank line.
  Focused regressions and all 27 `test_workflow` tests pass. The first
  340-test adjacent run found three checkpoint-evidence regressions after
  adding typed records; Runner now retains those record references in drift
  checkpoints. The corrected six-suite adjacent run passes all 340 tests in
  1003.367 seconds. Ruff, changed-file format, compileall and diff checks pass.
  `docs/PROMPT_METHOD_TEMPLATE` remains unchanged. Remediation self-review is
  complete; prepare R10 at the preserved 9/20 attempt count.

- IP-06E round 07 is assessed FAIL at 7/20 attempts. F01 (handback output
  lineage) and F02 (stale completion time) are residuals of R04-F01/R06-F01
  and R04-F04/R06-F04. F03 (handover replay) and F04 (per-step coder
  lifecycle replay) were present in earlier candidate snapshots but were not
  previously reported. Historical review and product-qualified records do
  not establish whether any of these behaviors occurred in actual product
  use. The remediation now validates accepted coder/test/review and handover
  histories and rejects plan-bound completion times preceding durable events,
  while preserving generic raw-log expiry behavior. A fresh adjacent-suite
  run passed 336 tests in 973.813 seconds; Ruff, changed-file format,
  compileall and diff checks pass. The stale-report error message is restored
  to its existing wording. IP-04B's separate product-qualification limits
  remain open.

- IP-06E round 07 artifacts are preserved in `.reviews/IP-06E/`. The final
  review report has one standalone `VERDICT: FAIL`; its assessment was saved
  before source changes. Remediation and self-review are complete. The Owner
  authorized sending the next IP-06E snapshot and prompt to GitHub Copilot.
  Round 08's output stopped before findings and a verdict; its assessment and
  matching post-review integrity evidence are in `.reviews/IP-06E/`. No code
  finding was returned. Eight of 20 attempts are consumed. The full-step
  round 09 prompt and isolated snapshot are ready with 84 candidate files and
  84 review inputs; final pre-invocation integrity is pending.

- IP-06E round 06 returned FAIL at 6/20 attempts. See
  `.reviews/IP-06E/round_06_assessment.md` for four independently validated
  findings, probes, historical classifications and review-integrity evidence.
  The candidate was not changed during review. Attempt/handback lineage is an
  incomplete round 04 remediation; accepted-history commit timing, disposition
  coverage and future timestamps were already present in prior snapshots.
  Synthetic evidence does not establish real product-run occurrence. Remediate
  all four findings, run focused and adjacent validation, then request a fresh
  full-step review. IP-04B's separate product qualification limits remain
  open.

- IP-06E round 04 returned `VERDICT: FAIL`; the assessment
  `.reviews/IP-06E/round_04_assessment.md` validates three defects: replay of
  stale final-check evidence, plan completion after live workspace drift, and
  malformed source spans. The missing/bogus run-start finding is INVALID
  because it describes the supported unbound raw-log lifecycle. Remediation
  adds a strict final-check attempt record, Runner authorization with plan,
  candidate and workspace rechecks at commit, and source-span validation.
  The adjacent 326-test suite passed in 803.514 seconds; after final binding
  schema tightening and a transaction-boundary plan-drift regression, all 14
  workflow tests passed in 158.857 seconds. Ruff,
  format, compileall and diff checks pass. R01 snapshots already contain the
  workspace-drift and permissive-span defects; the exact stale-attempt report
  substitution depends on report fields added in R03. No evidence establishes
  whether any defect occurred during a real product run. R03-F04 remains out
  of scope and R03-F05 remains invalid. Attempts used: 4/20; prepare round 05.

- IP-06C passed in round 23/40. Copilot exited 0 with one final `VERDICT:
  PASS`; its report records 287 adjacent tests passing in 464.902 seconds,
  nine focused replay/run-binding checks, Ruff lint/format, and
  `git diff --check HEAD`. The assessment and integrity records are
  `.reviews/IP-06C/round_23_assessment.md` and
  `.reviews/IP-06C/round_23_integrity_after.json`. The reviewer found no new
  issue and verified the run-plan binding and accepted-replay drift fixes.
  Historical reports contain no concrete same-ready-run second-request
  finding before round 20, though the defect was latent in earlier candidate
  snapshots. The synthetic workflow cannot establish whether a real product
  run encountered it. IP-06D now begins under the authorized target order;
  carry R15-F03 into its operator-controlled interruption and resume work.
- IP-06D candidate work carries the ready-resume gap documented in
  `.reviews/IP-06C/round_15_assessment.md`. `peach/runner.py` now binds
  authorized recovery to the held checkpoint and request, revalidates plan,
  workspace and candidate, and restores retained findings/work for supported
  `ready` and `fix_required` recovery. Other active stages remain fail-closed.
  During self-review, the switch/replacement history scan's old-profile
  mismatch was reproduced and fixed before independent review. The nine-test
  recovery suite and static checks pass; adjacent suites and independent
  review remain pending. Synthetic evidence does not establish native process
  quiescence or provider/session qualification.
- The first adjacent-suite run found regressions in unauthenticated raw-resume
  handling and ready retries with a retained handback. The runner now re-holds
  the original checkpoint and resumes validation from a verified handback,
  with regressions covering both paths. Thirteen focused recovery/interruption
  tests pass. The required adjacent suite passes 297 tests in 593.255 seconds;
  Ruff lint/format, compilation and diff checks pass. Round 02 of the
  independent review found ten valid recovery defects; see
  `.reviews/IP-06D/round_02_assessment.md`. F01 is the previously identified
  IP-06C-R15-F03 ready-resume gap. F06 is a distinct recovery-time plan-drift
  path related to IP-06C-R20-F02. The other eight findings cover ready-stage
  dispatch, unsupported-stage evidence retention, repair handover, legacy
  scope recovery, reviewer identity, destination qualification, handback
  lineage, and active-resume evidence binding. The reviewer reports 297 tests
  passing, but local probes reproduced the uncovered paths. Attempt 2/40 is
  consumed; remediation with focused regressions is next. Historical review
  artifacts do not show the exact ready-restart defect as a finding before
  IP-06C round 15; synthetic runs cannot establish whether a defect was
  encountered in real product use. Production authority/profile qualification
  and native process/session behavior remain unqualified.
- IP-06D remediation self-review confirmed that F01 is the carried IP-06C
  round 15 ready-resume issue. F02's ready-retry-to-repair behavior was already
  present in the round 01 IP-06D snapshot, whose invocation failed before
  content review; earlier IP-06C reviews do not report that exact symptom, and
  synthetic records cannot establish real product occurrence. A remediation
  transition mismatch was found and fixed: ready recovery now records a
  runner-owned `coder_handback_reused` event, limited to `ready` →
  `self_review`, instead of misusing the ordinary handback event. All 19
  focused recovery tests pass, and the required adjacent suite passes 306
  tests in 610.633 seconds. A first run exposed a stale test-double signature;
  it was corrected and the complete suite rerun. Ruff lint and changed-file
  formatting, compilation, and diff checks pass. The broader format list still
  reports unchanged `peach/sessions.py` and `peach/workspace.py`, also present
  in the round 02 snapshot. `docs/PROMPT_METHOD_TEMPLATE` remains untouched.
  Remediation self-review is complete. The tailored round 03 prompt is
  prepared with all prior IP-06D findings and a direct copy of the round 01
  candidate Runner source for historical comparison. The attempt count is
  2/40. The final integrity gate in
  `.reviews/IP-06D/round_03_integrity_pre_invocation.json` confirms matching
  hashes for 82 candidate files and 23 review inputs, matching repository
  identity/status/tracked diff, no copied caches, and continued exclusion of
  the unchanged `docs/PROMPT_METHOD_TEMPLATE`. The required Copilot CLI
  configuration was available for the round 03 invocation.
- IP-06D round 03 returned `VERDICT: FAIL`; assessment classifies R03-F01 as
  invalid and R03-F02–F05 as four genuine findings. F01 conflates separate
  coder, self-review, and test attempt identities. The
  complete report, assessment, and post-review integrity record are in
  `.reviews/IP-06D/round_03_review.md`,
  `.reviews/IP-06D/round_03_assessment.md`, and
  `.reviews/IP-06D/round_03_integrity_after.json`. Local historical probes
  reproduced three behaviors in the pre-remediation round 02 snapshot, so they
  were not introduced by that remediation; actual occurrence in product use
  remains unproven. The fifth finding is a plan-drift race regression from the
  round 02 remediation: the previous candidate preserved the held checkpoint,
  while the current path creates an empty generic error checkpoint. The four
  valid findings were reproduced against the current candidate. Copilot reports 306
  adjacent tests, 19 recovery tests, and 110 state/raw-log tests passing, along
  with Ruff lint, candidate formatting, compile, and diff checks. Post-review
  integrity confirms the candidate and review inputs were unchanged. Attempts
  used: 3/40; remediation and focused regressions are next.
- Round 03 remediation has started after saving the assessment. F01 is rejected
  as a per-stage attempt-identity misunderstanding. Fix F02 repair-context
  replay validation, F03 qualification for changed-scope replacement, F04
  active-resume drift checkpoint preservation, and F05 exact held-evidence
  binding. F04 is the regression; historical probes place F02, F03, and F05 in
  the earlier round 02 candidate. Add focused tests and rerun the required
  adjacent checks before preparing round 04.
- Round 03 remediation is complete. The runner now rebuilds fix instructions
  from the latest authenticated repair event, rechecks changed-scope Owner
  replacements, preserves the held checkpoint and resume evidence across a
  late plan-drift race, and rejects held-event evidence that differs from its
  checkpoint. The 24-test recovery suite passes in 80.114 seconds and the full
  repository suite passes 677 tests in 731.896 seconds (two skipped); Ruff,
  compileall, and diff checks pass. Historical snapshots show F02, F03, and
  F05 were already in the round 02 candidate, while F04 was introduced by its
  remediation. No product-qualified history proves actual occurrence in use.
  The 3/40 attempt count is preserved. The round 04 full-step prompt and
  isolated snapshot are ready; the final pre-invocation gate verifies 82
  candidate files and 33 review inputs, with matching source/snapshot hashes,
  no copied caches, and the unrelated user file excluded.
- IP-06D round 04 did not reach content review: Copilot exited 1 while trying
  to register a fresh session in its read-only session store. The report is
  empty and no code verdict was produced. The assessment and post-review
  integrity record are saved; they confirm the candidate and review inputs
  stayed unchanged. This is attempt 4/40. Round 05 will use managed elevated
  access for session registration. Its new prompt and snapshot include the
  setup failure and all earlier findings; the 82 candidate files and 40 review
  inputs match, with caches and the unrelated user file excluded.
- IP-06D round 05 returned FAIL. Assessment `.reviews/IP-06D/round_05_assessment.md`
  validates same-scope replacement qualification and plan-drift active-tail
  binding as latent candidate defects, and rejects the no-handback ready retry
  finding because the authorized checkpoint is explicitly before first
  dispatch. Local probes reproduced the two valid findings; historical Runner
  snapshots show they predate the recent remediation. No product-qualified
  evidence establishes actual occurrence. Copilot reports 311 adjacent tests
  and 677 repository tests passing (one skipped); post-review integrity passed.
  Attempt count is 5/40. Remediate only the two valid findings, then request
  fresh review round 06; IP-06E was not yet authorized at that checkpoint.
- Round 05 remediation is complete: all Owner replacements now require current
  destination qualification, and the active-resume decision/attestation/tail
  is verified before a late plan-drift checkpoint can retain its evidence.
  New tests cover missing/rejecting same-scope qualification and an unbound
  active-resume digest during plan drift. Six focused tests pass; the full
  suite passes 679 tests with two skips, and Ruff, formatting, compileall and
  diff checks pass. The supported no-handback retry before first dispatch is
  unchanged. Prepare round 06 at attempt 5/40 with the R05-F02 counter-evidence.
  IP-06E was not yet authorized at that checkpoint.
- Round 06 prompt and isolated snapshot are prepared with rounds 01–05 and the
  R05-F02 design/test counter-evidence. `.reviews/IP-06D/round_06_integrity_pre_invocation.json`
  verifies matching hashes for 82 candidate files and 48 review inputs,
  matching repository identity and tracked diff, no copied caches, and
  exclusion of the unrelated user document. Invoke the fresh independent
  review at attempt 5/40 using the required Copilot configuration.
- IP-06D round 01 prompt and isolated snapshot are prepared at
  `.reviews/IP-06D/round_01_prompt.md` and
  `.reviews/IP-06D/snapshot_round_01`. The prompt carries R15-F03 and requests
  full-step review. The snapshot contains the candidate, workflow/state, and
  the relevant IP-06C reports, while excluding prior review snapshots and
  `docs/PROMPT_METHOD_TEMPLATE`. The Owner authorized up to 40 total IP-06D
  review attempts. Round 01 failed before review because the default Copilot
  session store is read-only; the empty report and exit status 1 are assessed in
  `.reviews/IP-06D/round_01_assessment.md`. Pre/post hashes confirm the candidate
  was unchanged. Round 02 will retry with managed elevated access to the existing
  signed-in session store; this setup failure is not evidence about code quality.
  Round 02 used a fresh full-step prompt with round 01 setup-failure history.
  Its final pre-invocation integrity record confirmed matching candidate and
  review hashes, user-file exclusion, and no cache artifacts. Copilot completed
  round 02 with a FAIL; the report, assessment, and post-review integrity are
  recorded in `.reviews/IP-06D/`. The attempt count is now 2/40.
- IP-06C round 20 returned FAIL with
  two verified in-scope findings: a ready run can dispatch implementation
  under a different confirmed plan, and final accepted replay loses the
  source-linked evidence for substantive plan drift. The findings and
  assessment are in `.reviews/IP-06C/round_20_review.md` and
  `.reviews/IP-06C/round_20_assessment.md`. Round 20's 281-test combined
  suite and static checks passed, but the reviewer reproduced both defects.
  Candidate and review-history hashes stayed unchanged; the isolated snapshot
  gained only four ignored Ruff cache files. The IP-06C step is not qualified.
- The Owner has authorized up to 40 total IP-06C review attempts, preserving
  the 20 already used. Historical snapshots show the run-plan binding gap
  predates the recent fixes, but earlier prompts' general unrelated-plan
  criterion was not tested against a second request on the same ready run.
  The synthetic workflow cannot establish whether any real product run
  encountered it. Round 21 verified the run-plan binding fix, including the
  concurrent first-start guard, but found a residual branch of R20-F02:
  substantive plan drift during later accepted-review revalidation still loses
  its source-linked checkpoint evidence. `.reviews/IP-06C/round_21_review.md`
  and `.reviews/IP-06C/round_21_assessment.md` record the FAIL and independent
  reproduction. The late replay branch now preserves the plan-drift preview
  through accepted-review revalidation, with a post-reconstruction mutation
  regression. Four focused replay tests and the full 286-test suite pass, as
  do Ruff and diff checks. Round 22 independently confirmed R20-F01 remains
  fixed. It assessed the post-validation, read-only replay mutation as
  optional but found another valid R20-F02 residual: drift during presentation
  lineage validation is converted to a generic blocker without source-linked
  checkpoint evidence. The assessment, complete report and post-review
  integrity are in `.reviews/IP-06C/round_22_assessment.md`,
  `.reviews/IP-06C/round_22_review.md`, and
  `.reviews/IP-06C/round_22_integrity_after.json`. Copilot reported 286 tests
  and six focused checks passing, plus Ruff and diff checks. Its exec exit code
  was not captured; the report itself is complete and has an explicit FAIL.
  IP-06C remains unqualified at 22/40 attempts; round 23 follows a call-graph
  root-cause remediation. IP-06D remains gated on a justified IP-06C PASS; round 15's
  operator-controlled ready-resume finding remains assigned to IP-06D.
- The round 22 residual fix now preserves plan-drift exceptions only through
  accepted replay's presentation-lineage and nested review-history loaders;
  ordinary callers retain their previous error conversion. A deterministic
  lineage-mutation checkpoint regression and nine focused replay/plan-binding
  tests pass. The full required adjacent suite passes 287 tests in 543.772
  seconds; Ruff lint/format and `git diff --check` pass. The round 23 prompt
  and isolated `snapshot_round_19` are prepared with the complete direct
  rounds 01–22 history. Preliminary integrity matched with 42,707 manifest
  entries; the final state/context/changelog synchronization and integrity
  gate remain before invocation. IP-06C remains unqualified pending a
  justified independent PASS.
- The execution ledger, prior findings, and current verification details are
  maintained in `.reviews/EXECUTION_STATE.md` and `.reviews/IP-06C/`.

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

## Historical stage and reviews snapshot (2026-12-10; superseded)

### Authorized implementation workflow status — 2026-12-10

IP-06C passed in independent review round 23. IP-06D passed in round 06;
the final Copilot report is `.reviews/IP-06D/round_06_review.md` and the
assessment is `.reviews/IP-06D/round_06_assessment.md`. The reviewer verified
the round 05 fixes, found no new in-scope defect, and independently agreed
that R05-F02 is invalid for the supported pre-dispatch retry. The two valid
round 05 findings were present in candidate snapshots from rounds 01–03, so
those findings were not introduced by the latest remediation. Synthetic
tests and historical snapshots do not establish whether either path occurred
in real product use.

IP-06D used 6/40 authorized review attempts. Copilot reports 313 adjacent
tests and 679 repository tests passing (one skipped); local full-suite
validation passed 679 tests (two skipped). Ruff, changed-file formatting,
compileall, diff validation, and post-review snapshot integrity passed.
IP-06D is complete. The Owner authorized IP-06E and confirmed IP-04A–IP-04C
complete on 2026-12-10, superseding the stale dependency status previously
recorded here. IP-06E implementation and self-review are complete; its
independent review is in progress. The Owner authorized sending the candidate
snapshot and prompt to GitHub Copilot, up to 20 IP-06E review attempts. Round
07 returned FAIL; its four findings are remediated and the fresh 336-test
adjacent suite passes. Round 08 ended without a complete report or verdict;
integrity passed and no code changed. Round 09 is next at 8/20 attempts.
IP-04B's separate
product qualification remains open. The closest earlier review item,
IP-06C-R5-F04, concerned
read-only replay through `Runner.run_step()` after terminal run end; it was
classified OUT_OF_SCOPE and is distinct from final-report sealing. No earlier
IP-06C/IP-06D assessment records the report-seal bypass addressed here. See
`.reviews/EXECUTION_STATE.md` for detailed checkpoint and validation evidence.
The full-step round 01 prompt and isolated candidate snapshot remain intact;
post-rejection integrity checks found no candidate changes.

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

The combined IP-06C/IP-06D/IP-06E integration review R14 is assessed at
14/20 with three verified in-scope findings. Remediate those findings in the
existing five-path candidate, complete coder self-review and required checks,
then prepare a fresh combined R15 review at 15/20. Preserve the existing step
and integration attempt counts.
V-11 and product qualification gates remain open; no PEACH product run is
evidenced. Do not start IP-07A.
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
