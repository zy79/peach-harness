# Changelog

## 2026-12-13

- `docs/PROMPT_METHOD_TEMPLATE` — Add a pre-review invariant/evidence matrix
  covering writers, readers, state transitions, durable-write interruption
  cuts, positive paths, single-condition mutations, and historical regression
  tests. Set compact prompt/report budgets, prohibit narration and repeated
  logs, reuse candidate-bound full-suite evidence to avoid redundant reruns,
  and make the reviewer count configurable from one to three (default one)
  with count-aware roles, round accounting, artifacts, and PASS criteria.
- `docs/PROJECT_CONTEXT.md` — Record the Owner-authorized prompt-method update,
  its current hash, and clarify that this template does not override active
  review authority or consumed attempt counts.
- `CHANGELOG.md` — Record this prompt-method update.
- `peach/runner.py` — Validate rejection rebuilds with the shared ordered
  repair-chain rules, bind the rejection decision to its exact event evidence
  and request/plan/workspace identity, and reconstruct interrupted post-
  rejection recovery after an authorized scope change. Retain prior review
  lineage for the fresh review.
- `tests/test_runner_recovery.py` — Add valid rebuild, missing source-start,
  post-rejection authorized-switch crash-cut, and event/decision evidence
  mutation regressions.
- `.reviews/IP-06C-D-E_integration/round_20_remediation_six_suite_tests.log` and `round_20_remediation_six_suite_exit_status.txt` — Record the required six-suite validation: 431 tests passed in 1817.187 seconds, exit 0.
- `.reviews/IP-06C-D-E_integration/round_20_retry_02_assessment.md` — Validate
  R20-F01/F02/F03 as reproduced in-scope defects and record the report's
  narration protocol violation separately.
- `.reviews/IP-06C-D-E_integration/round_20_remediation_self_review_20261213.md`
  `self_review_coverage_matrix_20261213.md`, and `round_21_prompt.md` — Record
  the comprehensive remediation review, coverage and bounded R21 review
  instructions.
- `.reviews/WORKFLOW.md` — Record the Owner-authorized bounded R21 invocation
  at 23/23 after preserving attempts 20/20–22/22.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R20's
  justified FAIL, current remediation, test status and bounded R21 next action.
- `CHANGELOG.md` — Record the R20 finding assessment, remediation, tests,
  tracking updates and this changelog entry.

- `.reviews/WORKFLOW.md`, `.reviews/EXECUTION_STATE.md`, and
  `docs/PROJECT_CONTEXT.md` — Record the Owner's final bounded invocation
  extension after the R20 retry's session-registration failure. Preserve
  attempts 20/20 and 21/21; authorize only attempt 22/22 using managed outer
  registration with Copilot's native sandbox and required parameters intact.
- `CHANGELOG.md` — Record the final R20 invocation authorization.

- `.reviews/IP-06C-D-E_integration/round_20_retry_01_review.md`,
  `round_20_retry_01_stderr.log`, setup-failure assessment, and post-invocation
  integrity — Preserve the Owner-authorized attempt 21/21 retry of review
  round 20. The corrected prompt path worked, but Copilot could not register
  local session ownership on the read-only filesystem and exited 1 before
  review. No content verdict exists; post-invocation integrity passed. The
  single-use override is exhausted and another attempt needs new Owner
  authorization.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  second R20 setup failure, unchanged candidate, and exhausted retry
  authorization.
- `CHANGELOG.md` — Record the R20 retry setup-failure checkpoint.

- `.reviews/WORKFLOW.md` and `.reviews/EXECUTION_STATE.md` — Record the
  Owner-authorized, single-use integration invocation extension for one fresh
  R20 retry after its setup failure. Preserve the failed invocation as
  consumed attempt 20; retry as attempt 21/21 without resetting the counter.
- `docs/PROJECT_CONTEXT.md` and `CHANGELOG.md` — Record the bounded R20 retry
  authorization and unchanged Copilot configuration.
- `.reviews/IP-06C-D-E_integration/snapshot_round_20_retry_01` and retry
  manifests/prompt/gate — Prepare the Owner-authorized fresh retry at attempt
  21/21 and report round 20, preserving R20's original setup failure, R01–R19
  evidence, the coverage matrix, and the unchanged five-path candidate. The
  14-check gate passes for 85 candidate files and 289 hash-listed inputs.
- `CHANGELOG.md` — Record R20 retry preparation.

- `.reviews/IP-06C-D-E_integration/round_20_review.md`,
  `round_20_stderr.log`, invocation status, setup-failure assessment, and
  `round_20_integrity_after_invocation_failure.json` — Preserve R20/20's
  invocation setup failure: a duplicated snapshot path supplied an empty
  prompt, Copilot exited 1, and no content verdict exists. Post-invocation
  integrity passed for the 85-file candidate, 189 hash-listed inputs, exact
  five-path diff, and Owner draft. WORKFLOW §9 makes the attempt count against
  the hard limit; a new attempt requires explicit Owner authorization.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  exhausted R20/20 attempt, setup blocker, passing post-integrity check, and
  authorization boundary for any further independent review.
- `CHANGELOG.md` — Record the R20 setup-failure checkpoint.

- `peach/runner.py` — Address R19-F01 by requiring each repair-history
  handback to have a unique preceding coder-attempt start. Address R19-F02 by
  validating historical rejection contexts against their own recorded scopes
  while retaining strict checks for the current authorized handback.
- `tests/test_runner_recovery.py` and `tests/test_runner_stages.py` — Cover
  missing source starts, malformed handback attempt identity, interrupted
  rejection rebuild after an authorized scope switch, and a forged current
  handback scope that must fail its role-turn preflight binding.
- `.reviews/IP-06C-D-E_integration/self_review_coverage_matrix_20261213.md`
  and `round_19_remediation_self_review_20261213.md` — Map requirements,
  transitions, crash cuts, identity/provenance, scope, live/public parity,
  malformed inputs, security, compatibility, concurrency, resource limits,
  API impact, regressions, and test quality to explicit evidence. The fresh
  six-suite run passes 428 tests in 1972.463 seconds, exit 0; focused checks,
  Ruff lint/format, compileall, and diff checks pass. The first full-suite
  attempt was interrupted and is preserved with status 130.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R19's
  two valid findings, remediation, updated self-review method, and final R20/20
  boundary.
- `CHANGELOG.md` — Record R19 remediation and coverage-matrix changes.
- `.reviews/IP-06C-D-E_integration/snapshot_round_20` and the R20 prompt,
  manifests, and integrity gate — Prepare the final isolated attempt from the
  five-path candidate; preserve R01–R19 evidence and the comprehensive
  coverage matrix. The corrected 14-check gate passes with 85 candidate files
  and 189 contained hash-listed inputs; required Copilot settings remain
  unchanged. The first checker draft's incorrect Git alternates path is
  preserved as a preflight issue; no Copilot invocation began under it.
- `CHANGELOG.md` — Record the R20 preparation checkpoint.

- `.reviews/IP-06C-D-E_integration/round_19_prompt.md`, candidate manifest,
  review-input manifest, and `round_19_integrity_pre_invocation.json` — Prepare
  the fresh isolated R19/20 snapshot, preserve R01–R18 review history, hash 122
  contained inputs, and verify the exact five-path candidate and Copilot CLI
  options before invocation.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  passing R19 preparation gate and exact prepared invocation parameters.
- `CHANGELOG.md` — Record the R19 pre-invocation checkpoint.

- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record Owner
  authorization for combined integration R19 at 19/20 and transmission of a
  fresh isolated snapshot with the unchanged required Copilot parameters.
- `CHANGELOG.md` — Record the R19 authorization checkpoint.

- `peach/runner.py` — Align live repair-context loading with public replay on
  trigger requirements, unique evidence, exact event references, prior source
  handback ordering, and saved-context attempt ownership; validate accumulated
  repair obligations before authorized fix recovery.
- `tests/test_runner_recovery.py` and `tests/test_runner_stages.py` — Add
  live/public parity mutations, source-order and attempt-binding cases, and an
  ordered-history regression that rejects dropped prior obligations.
- `.reviews/IP-06C-D-E_integration/round_18_remediation_self_review_20261213.md`
  — Record the R18-F01 assessment, transition-matrix review, initial focused
  test corrections, and final self-review disposition.
- `.reviews/IP-06C-D-E_integration/round_18_remediation_six_suite_tests.log`
  and `round_18_remediation_six_suite_exit_status.txt` — Record 427 passing
  tests in 1896.146 seconds, exit 0; the corrected focused batch passes 3.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R18
  remediation, validation, preserved limits, and the next authorization
  boundary at R19/20.
- `CHANGELOG.md` — Record R18 remediation and validation.

- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record Owner
  authorization to continue at R18/20 and the snapshot-local integrity and
  transition-matrix preparation requirements.
- `CHANGELOG.md` — Record the R18 authorization checkpoint.

- `peach/runner.py` and `peach/report.py` — Close R17-F01 by accepting only
  format-2 repair contexts with an exact trigger-attempt binding in recovery
  and public replay. Unbound format-1 repair contexts now fail closed.
- `tests/test_runner_recovery.py` and `tests/test_runner_stages.py` — Verify
  legacy context rejection through recovery, public replay, and live replay.
- `.reviews/IP-06C-D-E_integration/round_17_assessment.md` and
  `round_17_remediation_self_review_20261213.md` — Validate R17-F01 and record
  the intentional legacy recovery limitation, review-package integrity
  limitation, full transition-matrix self-review, and round-reduction method.
- `.reviews/IP-06C-D-E_integration/round_17_remediation_six_suite_tests.log`
  and exit status — Record 427 passing tests in 1796.493 seconds; focused
  regressions, Ruff, formatting, compileall, and diff checks pass.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R17
  remediation, validation, current 17/20 count, and the invariant-matrix
  pre-review method for reducing repeated rounds without narrowing coverage.
- `CHANGELOG.md` — Record the R17-F01 remediation and validation update.

- `peach/runner.py` and `peach/report.py` — Bind each repair start to the
  triggering repair context and source handback, require successive contexts
  to retain prior findings and repair instructions, and bind new repair
  contexts to their trigger attempt ID. Preserve recovery of legacy version-one
  contexts through their digest-linked audit event.
- `tests/test_runner_stages.py` and `tests/test_runner_recovery.py` — Add
  regressions for missing repair-start lineage, dropped prior obligations,
  mismatched trigger IDs, and legacy repair-context recovery.
- `.reviews/IP-06C-D-E_integration/round_16_remediation_revision_02_self_review_20261213.md`,
  focused and six-suite logs/status, and `.reviews/EXECUTION_STATE.md` — Record
  remediation self-review and final validation: 427 tests passed, with Ruff,
  formatting, compileall, and diff checks passing. R17 remains deferred per the
  Owner's instruction to do no Copilot work this round.
- `docs/PROJECT_CONTEXT.md` — Update the combined integration status and next
  action after R16 remediation validation.
- `CHANGELOG.md` — Record the R16 remediation and validation update.

- `.reviews/IP-06C-D-E_integration/round_16_review.md`, invocation and stderr —
  Preserve the completed R16 Copilot review and its justified FAIL verdict.
- `.reviews/IP-06C-D-E_integration/round_16_assessment.md`, independent probe
  logs and `round_16_integrity_after.json` — Assess and reproduce three repair
  lineage gaps, record protocol defects and verify unchanged snapshot inputs.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  assessed R16 result, root-cause review and next authorized-action boundary.
- `CHANGELOG.md` — Record the R16 assessment checkpoint.

- `.reviews/IP-06C-D-E_integration/round_16_invocation_started.json` — Record
  the fresh R16 Copilot process, required settings, and passing-gate binding.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record that
  combined R16 attempt 16/20 is running.
- `CHANGELOG.md` — Record the R16 invocation checkpoint.

- `.reviews/IP-06C-D-E_integration/round_16_*` and `snapshot_round_16` —
  Prepare a fresh combined review snapshot and record the initial input-path
  correction and passing gate for 85 candidate files and 5,822 inputs.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  R16 preparation checkpoint and pending invocation.
- `CHANGELOG.md` — Record the R16 preparation checkpoint.

- `.reviews/IP-06C-D-E_integration/round_15_remediation_revision_08_self_review_20261213.md`,
  six-suite log and status — Record the corrected 426-test validation and
  remediation self-review, including the legacy checkpoint boundary.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R15
  remediation validation and the pending R16 preparation gate.
- `CHANGELOG.md` — Record the completed validation and self-review checkpoint.

- `peach/report.py` — Share logical attempt ownership across public and live
  replay and bind repair attempt starts to their triggering repair context,
  retaining support for short legacy ready-checkpoint records.
- `peach/runner.py` — Apply shared attempt ownership during live handover replay.
- `tests/test_runner_stages.py` — Cover public and live dispute and intermediate
  repair attempt collisions and repair-context tampering.
- `.reviews/IP-06C-D-E_integration/round_15_remediation_revision_*` — Preserve
  focused validation, initial failures, corrections, and the active full-suite
  validation log.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  remediation validation checkpoint and remaining R16 gate.
- `CHANGELOG.md` — Record the R15 remediation and checkpoint updates.

- `.reviews/IP-06C-D-E_integration/round_15_assessment.md` — Validate
  R15-F01/F02, reproduce dispute/intermediate-repair attempt reuse and missing
  repair-context linkage, compare R11/R14 residuals, and document root-cause
  remediation before source changes.
- `.reviews/IP-06C-D-E_integration/round_15_report_protocol_validation.json` —
  Record the transcript-prefixed report, bold final verdict, and HEAD
  transcription error while preserving the original Copilot report.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  consumed R15 FAIL, assessment, integrity result, and remediation checkpoint
  at attempt 15/20.
- `CHANGELOG.md` — Record the R15 assessment artifacts and this changelog
  update.

- `.reviews/IP-06C-D-E_integration/round_15_invocation_prepared.json` and `round_15_invocation_started.json` — Bind the fresh R15 session to the passing gate, exact five-path candidate, 5,773 hash-listed inputs, required Copilot configuration, and isolated working directory. Invocation started at 2026-12-13T07:09:34.701577+11:00; PID 2647637.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record that combined R15 attempt 15/20 is running; wait for natural completion before assessing its report.
- `CHANGELOG.md` — Record the R15 invocation start and this changelog update.

- `.reviews/IP-06C-D-E_integration/round_15_integrity_preflight_failure_01.json` and `round_15_integrity_preflight_failure_01_assessment.json` — Preserve and assess the no-attempt checker path-location failure; correct validation checks the R14 manifest from hash-listed R15 history against the archived inputs.
- `.reviews/IP-06C-D-E_integration/round_15_integrity_pre_invocation.json` and its snapshot copy — Record all 28 passing pre-invocation checks for the exact five-path candidate and 5,773 contained review inputs.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the final R15 preparation gate, preserved checker failure, and next action at attempt 15/20.
- `CHANGELOG.md` — Record the R15 final integrity gate and this changelog update.

- `.reviews/IP-06C-D-E_integration/round_15_prompt_preflight_01.md` and `round_15_prompt.md` — Preserve the initial R15 prompt and prepare the corrected final prompt with the exact R32 gate hash and current managed-session registration evidence.
- `.reviews/IP-06C-D-E_integration/round_15_review_inputs/history/integration_R15_preparation/round_15_prompt_preflight_01_assessment.json` — Record the prompt-path wording correction; no Copilot process started and attempt 15 remains unconsumed.
- `.reviews/IP-06C-D-E_integration/round_15_review_inputs/history/integration_R15_preparation/round_15_snapshot_build_failure_01.json` — Preserve two local package-preparation checker failures before Copilot launch.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R15's no-attempt preparation checks and current continuation point.
- `CHANGELOG.md` — Record the R15 preparation evidence and coordinator status updates.

- `.reviews/IP-06C-D-E_integration/round_15_review_inputs/history/integration_R15_preparation/round_15_snapshot_build_failure_01.json` — Preserve two local package-preparation checker failures before Copilot launch; no review attempt was consumed and the isolated five-path candidate remained unchanged.
- `.reviews/EXECUTION_STATE.md` — Record the R15 no-attempt preparation interruption, preserved R14 archive path, and continuation point.
- `CHANGELOG.md` — Record the preparation evidence and execution-state update.

- `peach/candidate.py` — Apply Ruff formatting to the previously modified
  candidate-lineage implementation; behavior is unchanged.
- `peach/runner.py` — Resolve R14-F01 and R14-F03 by validating accepted
  cumulative check receipts and registering each per-command attempt ID, then
  applying the shared decision lifecycle validator to live handover replay.
- `peach/report.py` — Resolve R14-F02 through shared live/public replay of
  repair-stage records and implementation/fix preflight phases.
- `tests/test_runner_stages.py` — Add replay regressions for receipt attempt
  collisions, malformed earlier repair contexts, phase relabeling, and forged
  lifecycle actors/stages, with valid repair-history controls.
- `.reviews/IP-06C-D-E_integration/round_14_remediation_revision_02_self_review_20261213.md`,
  test logs/status, and static-check logs/status — Record self-review,
  425-test six-suite PASS, 108-test post-format RunnerStages PASS, and final
  lint/format/compile/diff/boundary/Owner-draft checks. Preserve the initial
  formatting failure and its correction.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R14
  remediation completion and the authorized combined R15 next action.
- `CHANGELOG.md` — Record the per-file R14 remediation and evidence checkpoint.

- `.reviews/IP-06C-D-E_integration/round_14_review.md`,
  `round_14_invocation.json`, `round_14_invocation_exit_status.txt`, and
  `round_14_stderr.log` — Preserve the completed R14 Copilot review (exit 0,
  1,645.015 seconds) and its original three-finding `VERDICT: FAIL` report.
- `.reviews/IP-06C-D-E_integration/round_14_report_protocol_validation.json`,
  `round_14_integrity_after.json`, and
  `round_14_integrity_after_checker_revision_01.json` through
  `_checker_revision_02.json` — Validate the exact nine-section final verdict
  and unchanged 85-file/five-path candidate, all 2,863 read-only inputs,
  Owner draft, R32 gate, repository identity, and cache/symlink state; preserve
  both superseded checker runs and the corrected passing result.
- `.reviews/IP-06C-D-E_integration/round_14_assessment.md` and
  `round_14_f01_probe_independent.log` through
  `round_14_f03_stage_probe_independent.log` — Validate the three replay
  findings, compare them with R10/R11 and IP-06C R16, preserve direct synthetic
  reproductions, and classify the FAIL as justified.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R14's
  assessed FAIL and the three-finding remediation checkpoint before R15.
- `CHANGELOG.md` — Record R14's report, verification, assessment, and next
  action.

- `.reviews/IP-06C-D-E_integration/round_14_invocation_started.json`,
  `round_14_review.md`, and `round_14_stderr.log` — Record the R14/14-of-20
  isolated Copilot invocation after the 24-check gate passed; the report is
  still in progress with no verdict yet. Copilot uses the required model,
  reasoning, permission, prompt, sandbox, and trust-folder settings; the
  managed elevated outer route is limited to local session registration.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R14 as
  in progress and direct the coordinator to wait on the current process.
- `CHANGELOG.md` — Record the R14 invocation checkpoint.

- `.reviews/IP-06C-D-E_integration/snapshot_round_14`,
  `round_14_snapshot_build_summary.json`, `round_14_candidate_manifest.json`,
  `round_14_prompt.md`, and input manifest revision 01 — Assemble a fresh
  85-file, five-path snapshot with 2,860 hash-listed inputs, R11–R13 history,
  Owner draft, R32 gate, and the successful R08 managed session route.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R14
  snapshot preparation, prompt correction, and pending final integrity gate.
- `CHANGELOG.md` — Record the R14 package checkpoint.

- `.reviews/IP-06C-D-E_integration/round_13_invocation_setup_failure.json`,
  `round_13_assessment.md`, and
  `round_13_integrity_after_invocation_failure.json` — Record consumed R13 as a
  session-ownership setup failure with no content verdict and unchanged
  candidate/inputs.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R13's
  setup failure, passed post-invocation integrity, and managed-session R14 path.
- `CHANGELOG.md` — Record the R13 assessment and next-action handover.

- `.reviews/IP-06C-D-E_integration/round_13_integrity_preflight_failure_02.json` —
  Preserve the no-attempt final-gate result where 23 checks passed and snapshot
  origin normalization remained outstanding.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  corrected R13 remote-origin check and pending input-manifest revision 06.
- `CHANGELOG.md` — Record the R13 origin preflight result.

- `.reviews/IP-06C-D-E_integration/round_13_integrity_preflight_failure_02.json` —
  Preserve the no-attempt final-gate result where 23 checks passed and snapshot
  origin normalization remained outstanding.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  corrected R13 remote-origin check and pending input-manifest revision 05.
- `CHANGELOG.md` — Record the R13 origin preflight result.

- `.reviews/IP-06C-D-E_integration/round_13_integrity_preflight_failure_01.json` —
  Preserve the no-attempt final-gate checker stop caused by a missing direct
  snapshot candidate-manifest copy; record the required bundle refresh.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R13
  no-attempt gate issue and pending corrected package revision.
- `CHANGELOG.md` — Record the R13 gate-preparation issue.

- `.reviews/IP-06C-D-E_integration/round_13_review_input_manifest_revision_03.json`,
  `round_13_prompt.md`, and `round_13_snapshot_build_summary.json` — Preserve
  the initial/intermediate package revisions, bind the refreshed current status
  and corrected prompt, and record the final 2,808-input bundle before its gate.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  final R13 package contents and pending pre-invocation gate.
- `CHANGELOG.md` — Record the final R13 package revision.

- `.reviews/IP-06C-D-E_integration/snapshot_round_13`,
  `round_13_snapshot_build_summary.json`, candidate manifest, prompt, and input
  bundle — Assemble a fresh 85-file, five-path candidate and preserve 2,805
  hash-listed review inputs, including R11/R12 history and R12 setup evidence.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R13
  package preparation and pending final integrity gate.
- `CHANGELOG.md` — Record the R13 package checkpoint.

- `.reviews/IP-06C-D-E_integration/round_13_snapshot_build_failure_01.json` —
  Preserve the no-attempt R13 builder check that incorrectly compared all
  source-worktree edits with the five-path candidate boundary.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  corrected R13 snapshot-preparation check and unchanged 13/20 next attempt.
- `CHANGELOG.md` — Record the R13 no-attempt preparation check.

- `.reviews/IP-06C-D-E_integration/round_12_invocation_setup_failure.json`,
  `round_12_assessment.md`, and
  `round_12_integrity_after_invocation_failure_revision_02.json` — Classify
  consumed R12 as a local invocation setup failure with no verdict and confirm
  the isolated candidate and 2,758 read-only inputs remain unchanged. Preserve
  the superseded post-invocation checker revision 01.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R12 as
  setup-failed at 12/20 and R13 as the next combined-review attempt.
- `CHANGELOG.md` — Record the R12 setup-failure assessment and progress update.

- `.reviews/IP-06C-D-E_integration/round_12_integrity_pre_invocation.json` and
  `round_12_snapshot_build_summary.json` — Pass the final isolated-snapshot
  gate for the five-path candidate and 2,758 hash-listed read-only inputs,
  including the Owner draft and exact R32 final integrity gate. Preserve four
  no-attempt packaging/preflight records.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  passing R12 integrity gate and authorized invocation configuration.
- `CHANGELOG.md` — Record the R12 gate and progress update.

- `.reviews/IP-06C-D-E_integration/round_11_assessment.md` — Validate all four
  R11 findings before remediation, classify their historical relationships,
  and confirm the combined FAIL verdict is justified.
- `.reviews/IP-06C-D-E_integration/round_11_f01_probe_independent.log` through
  `round_11_f04_probe_independent.log` — Preserve independent reproductions of
  the recovery commit race, malformed live lifecycle replay, final-check
  attempt-ID reuse, and handover provider re-execution after attempt-record
  publication failure.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  completed R11 assessment, validated findings, and remediation/R12 next gate.
- `CHANGELOG.md` — Record the R11 assessment artifacts and progress update.
- `peach/runner.py` — Keep plan and candidate verification locked through
  recovery authorization and commit; validate complete accepted coder
  lifecycle evidence during live replay; register final-check and cumulative
  receipt attempt IDs; reuse complete retained handover outputs after
  attempt-record publication failure while keeping incomplete-output retries.
- `peach/report.py` — Share accepted coder lifecycle structural validation
  between public report replay and live Runner history replay.
- `tests/test_runner_recovery.py` — Add recovery-authority mutation coverage
  and persistent handover attempt-record publication retry coverage.
- `tests/test_runner_stages.py` — Add malformed live lifecycle and final-check
  attempt-ID collision regressions.
- `.reviews/IP-06C-D-E_integration/round_11_remediation_revision_05_tests.log`
  and its status file — Preserve the nine-error full-suite run that exposed
  over-restrictive recovery handling.
- `.reviews/IP-06C-D-E_integration/round_11_remediation_revision_06_focused_tests.log`
  and its status file — Record nine corrected recovery tests passing.
- `.reviews/IP-06C-D-E_integration/round_11_remediation_revision_07_self_review_20261213.md`,
  `round_11_remediation_revision_07_tests.log`,
  `round_11_remediation_revision_07_tests_exit_status.txt`,
  `round_11_remediation_revision_07_static_checks.log`, and its status file —
  Record the final self-review, 423 passing integrated tests, and successful
  static, boundary, and Owner-draft integrity checks.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R11
  remediation/self-review completion and the combined R12 preparation gate.
- `CHANGELOG.md` — Record R11 remediation evidence and progress updates.
- `.reviews/IP-06C-D-E_integration/round_12_snapshot_build_failure_01.json` —
  Preserve the no-attempt snapshot assembly interruption caused by copied
  read-only input-directory permissions.
- `.reviews/IP-06C-D-E_integration/round_12_candidate_manifest_revision_01.json`
  and `round_12_integrity_preflight_failure_01.json` — Preserve the initial
  candidate manifest and the no-attempt integrity preflight failure caused by
  trimming the first porcelain status character.
- `.reviews/IP-06C-D-E_integration/round_12_review_input_manifest_revision_01.json`
  and `round_12_integrity_preflight_failure_02.json` — Preserve the first
  input manifest and its supersession after current progress documents were
  refreshed; no Copilot process started and no attempt was consumed.
- `.reviews/IP-06C-D-E_integration/round_12_review_input_manifest_revision_02.json`
  through `round_12_review_input_manifest_revision_05.json` — Preserve
  successive hash-listed package states before the final coordinator status
  refresh and origin-path correction.
- `.reviews/IP-06C-D-E_integration/round_12_manifest_origin_preflight_01.json` —
  Record correction of one historical input origin and verification that all
  2,758 recorded source origins exist and match their snapshot hashes.
- `.reviews/IP-06C-D-E_integration/round_12_owner_approval.json`,
  `round_12_cli_config.json`, `round_12_cli_help.txt`, and
  `round_12_cli_version.txt` — Record the Owner's explicit R12 transmission
  authorization and verified mandatory local Copilot configuration.
- `.reviews/IP-06C-D-E_integration/snapshot_round_12/` and
  `.reviews/IP-06C-D-E_integration/round_12_candidate_manifest.json` — Build a
  fresh isolated clone at the verified branch/HEAD with exactly five
  implementation candidate paths; preserve the exact R11 input package and
  include the exact R32 final integrity gate in the R12 review bundle.
- `.reviews/IP-06C-D-E_integration/round_12_prompt.md`,
  `round_12_candidate_manifest_revision_02.json`,
  `round_12_review_input_manifest.json` — Prepare the combined R12 prompt and
  current hash-listed historical/current evidence bundle with 2,758 read-only
  files; final integrity gate remains pending.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R12
  preparation failures, the corrected candidate manifest, preserved attempt
  count, and pending final integrity gate.
- `CHANGELOG.md` — Record R12 preparation artifacts and no-attempt failures.

- `peach/runner.py` — Close R10-F01 by checking committed handover attempt
  IDs against the accepted coder, self-review, check, reviewer, and other
  handover attempts during live history replay.
- `tests/test_runner_stages.py` — Add direct live replay regressions for
  handover attempt reuse across accepted roles and duplicate handover IDs.
- `.reviews/IP-06C-D-E_integration/round_10_assessment.md` and
  `round_10_f01_probe.log` — Preserve the validated live replay defect, its
  distinction from R06-F05, and independent reproduction evidence.
- `.reviews/IP-06C-D-E_integration/round_10_remediation_revision_01_tests.log`,
  `round_10_remediation_revision_01_tests_exit_status.txt`, and
  `round_10_remediation_revision_01_static_checks_initial.log` — Preserve the
  interrupted first validation and its formatting-check failure.
- `.reviews/IP-06C-D-E_integration/round_10_remediation_revision_02_tests.log`,
  `round_10_remediation_revision_02_tests_exit_status.txt`, and
  `round_10_remediation_revision_02_static_checks.log` — Preserve the
  broad-registry compatibility failures and the corrective static-check
  iteration.
- `.reviews/IP-06C-D-E_integration/round_10_remediation_revision_03_self_review_20261213.md`,
  `round_10_remediation_revision_03_tests.log`,
  `round_10_remediation_revision_03_tests_exit_status.txt`,
  `round_10_remediation_revision_03_static_checks.log`, and its exit-status
  file — Record the final self-review, seven focused passes, full six-suite
  pass of 420 tests, and passing static checks.
- `.reviews/IP-06C-D-E_integration/round_10_generated_cache_cleanup.json` —
  Record removal of all 53 inventoried generated-cache paths from the R10
  isolated snapshot, with no inventory paths remaining.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R10's
  valid finding, completed remediation and verification, and combined R11 as
  the next review attempt.
- `CHANGELOG.md` — Record the R10-F01 remediation, preserved validation
  iterations, final evidence, generated-cache cleanup, and progress update.
- `.reviews/IP-06C-D-E_integration/snapshot_round_11/` — Build a fresh clone at
  the verified branch and HEAD, overlay exactly the five implementation
  candidate paths, and carry the complete prior input bundle forward.
- `.reviews/IP-06C-D-E_integration/round_11_prompt.md`,
  `round_11_owner_approval.json`, `round_11_cli_config.json`,
  `round_11_cli_version.txt`, `round_11_cli_help.txt`, and
  `round_11_snapshot_build_summary.json` — Prepare the combined R11 scope,
  preserve the Owner's outbound authorization, record required Copilot
  settings, and bind the fresh snapshot identity.
- `.reviews/IP-06C-D-E_integration/snapshot_round_11/.reviews/IP-06C-D-E_integration/round_11_review_inputs/` —
  Carry the prior R01–R09 evidence forward, add all R10 review/remediation
  evidence and the exact R10 current-input bundle, refresh current instructions
  and status, and include the final R32 integrity gate.
- `.reviews/IP-06C-D-E_integration/round_11_candidate_manifest.json` and
  `round_11_review_input_manifest.json` — Bind all 85 tracked snapshot files,
  the exact five-path candidate diff, the Owner draft, and the hash-listed
  read-only review bundle.
- `.reviews/IP-06C-D-E_integration/round_11_integrity_pre_invocation_revision_03.json` —
  Record a passing containment-aware gate for the 85-file candidate and 1,356
  read-only inputs before the final checkpoint synchronization.
- `.reviews/IP-06C-D-E_integration/round_11_integrity_pre_invocation_revision_04.json` —
  Bind the final refreshed progress inputs and pass the containment-aware gate
  before launch.
- `.reviews/IP-06C-D-E_integration/round_11_integrity_preflight_failure_01.json` —
  Preserve the first preparation gate's checker failures (local clone origin
  metadata and CLI version string parsing); Copilot was not started and no
  review attempt was consumed.
- `.reviews/IP-06C-D-E_integration/round_11_integrity_preflight_failure_02.json` —
  Preserve the second preparation check's incorrect carried-history path
  expectation; Copilot was not started and no review attempt was consumed.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  failed preparation gates, corrected package paths, and the still-unconsumed
  R11 attempt.
- `CHANGELOG.md` — Record the R11 preflight failures and correction checkpoint.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record that the
  fresh R11 snapshot is prepared and attempt 11/20 remains pending its final
  integrity gate.
- `CHANGELOG.md` — Record R11 snapshot preparation and its pending integrity
  gate.
- `.reviews/IP-06C-D-E_integration/round_11_invocation_prepared.json`,
  `round_11_invocation_started.json`, and the matching snapshot records — Bind
  the exact mandatory Copilot arguments, passing revision-04 gate, isolated
  working directory, and start of combined attempt 11/20.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  running R11 invocation and its required independent report/integrity checks.
- `CHANGELOG.md` — Record launch of the authorized combined R11 review.
- `.reviews/IP-06C-D-E_integration/round_11_review.md`,
  `round_11_stderr.log`, `round_11_exit_status.txt`, `round_11_invocation.json`,
  and invocation preparation/start records — Preserve completed attempt 11/20,
  its exact Copilot configuration, exit 0, and original report.
- `.reviews/IP-06C-D-E_integration/round_11_report_protocol_validation_revision_01.json`
  and `round_11_report_protocol_validation.json` — Preserve the initial local
  step-ID string-check mismatch, then validate the report's nine ordered
  sections, combined step identity, single final verdict, and report hash.
- `.reviews/IP-06C-D-E_integration/round_11_integrity_after.json` and
  `round_11_generated_cache_inventory.json` — Verify all 85 candidate files
  and 1,356 hash-listed inputs remained unchanged, with no generated caches.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R11
  FAIL report, preserved attempt count, post-invocation integrity, and required
  independent finding assessment before source edits.
- `CHANGELOG.md` — Record R11's report, protocol validation, and post-invocation
  integrity checkpoint.

## 2026-12-12

- `.reviews/IP-06C-D-E_integration/round_07_review.md`,
  `round_07_stderr.log`, `round_07_exit_status.txt`, and R07 invocation records
  — Preserve attempt 7/20's empty report and CLI session-construction failure;
  no provider/model review or content verdict occurred.
- `.reviews/IP-06C-D-E_integration/round_07_integrity_after.json` and
  `round_07_assessment.md` — Verify all 85 candidate and 1,089 input hashes
  remained unchanged and classify the attempt as setup-only before retry.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R07's
  consumed setup failure and combined R08 as the next attempt, using the
  historical managed session-registration route with Copilot sandbox enabled.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  pre-launch R08 package correction: all 1,162 inputs were hash-checked, but
  the bundle was outside Copilot's sandbox root. No review attempt started;
  preserve the first gate and prepare a fresh self-contained snapshot.
- `CHANGELOG.md` — Record the R08 package correction and unchanged attempt count.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record that
  R08's first self-contained revision had a stale CLI working-directory value
  and a no-invocation checker failure; bind revision 02 as the current passing
  1,179-input snapshot, with attempt 8 still next.
- `.reviews/IP-06C-D-E_integration/round_08_review_inputs_revision_02/` and
  `snapshot_round_08_revision_02/.reviews/IP-06C-D-E_integration/round_08_review_inputs/`
  — Preserve the prior setup gate, refresh the CLI configuration and prompt,
  include current coordinator documents, and place all read-only inputs inside
  the sandbox root.
- `.reviews/IP-06C-D-E_integration/round_08_candidate_manifest_revision_02.json`,
  `round_08_review_input_manifest_revision_02.json`, `round_08_prompt_revision_02.md`,
  `round_08_cli_config_revision_01.json`, `round_08_integrity_pre_invocation_revision_02.json`,
  and `round_08_snapshot_build_summary_revision_02.json` — Bind the exact
  five-path candidate, 1,179 read-only inputs, actual isolated working
  directory, required Copilot settings, and passing pre-invocation checks.
- `CHANGELOG.md` — Record the R08 revision-02 preparation checkpoint.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record that
  the passing R08 revision-02 gate is being followed by a final input-bundle
  revision 03 refresh for this checkpoint; preserve attempt 8/20 as unconsumed
  until the containment-aware revision-03 gate passes.
- `CHANGELOG.md` — Record the final R08 input-bundle revision 03 checkpoint.
- `.reviews/IP-06C-D-E_integration/round_08_review.md`,
  `round_08_stderr.log`, `round_08_exit_status.txt`, `round_08_invocation.json`,
  and invocation preparation/start records — Preserve completed integration
  attempt 8/20, its exit-0 Copilot invocation, and final `VERDICT: FAIL`.
- `.reviews/IP-06C-D-E_integration/round_08_report_protocol_validation.json`,
  `round_08_integrity_after.json`, and `round_08_generated_cache_inventory.json`
  — Verify the nine-section/final-verdict protocol and unchanged 85-file
  candidate, exact five-path diff, 1,186 inputs, R07 history, and Owner draft.
- `.reviews/IP-06C-D-E_integration/round_08_assessment.md` — Classify R08-F01
  as a valid live replay residual related to R06-F04's distinct public replay
  defect; record the independent reproduction and justified FAIL before any
  implementation changes.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  R08 result, post-review integrity, attempt counter, and remediation/self-
  review/six-suite validation as the next integration checkpoint.
- `peach/runner.py` and `tests/test_runner_recovery.py` — Require a retained
  handover attempt record during live replay after accepted-stage recovery;
  add recovered rejection coverage and preserve unrecovered four-reference
  legacy support in live replay.
- `.reviews/IP-06C-D-E_integration/round_08_remediation_revision_02_self_review_20261212.md`,
  `round_08_remediation_revision_02_tests.log`, and
  `round_08_remediation_revision_02_exit_status.txt` — Record focused recovered
  and legacy checks and the passing 419-test six-suite run; preserve the
  interrupted formatting-failure run separately.
- `.reviews/IP-06C-D-E_integration/round_08_remediation_revision_02_static_checks.log`
  and `round_08_remediation_revision_02_static_checks_exit_status.txt` — Record
  passing Ruff lint/format, compileall, and whitespace checks.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record completed
  R08-F01 remediation and fresh R09 as the next combined review at attempt 9/20.
- `CHANGELOG.md` — Record R08-F01 remediation and validation.
- `.reviews/IP-06C-D-E_integration/snapshot_round_09/` — Build the fresh
  isolated integration snapshot from the verified branch and HEAD, overlay
  exactly five candidate paths, and contain the read-only review bundle under
  the snapshot's sandbox root.
- `.reviews/IP-06C-D-E_integration/round_09_prompt_revision_02.md`,
  `round_09_owner_approval.json`, `round_09_cli_config.json`,
  `round_09_cli_version.txt`, and `round_09_cli_help.txt` — Bind the combined
  R09 review scope, explicit fresh-snapshot approval, and required Copilot
  CLI settings.
- `.reviews/IP-06C-D-E_integration/round_09_candidate_manifest_revision_01.json`,
  `round_09_review_input_manifest_revision_01.json`, and
  `round_09_integrity_pre_invocation_revision_01.json` — Preserve the first
  preflight attempt and its checker-only false failures; no Copilot process
  started and no review attempt was consumed at that checkpoint.
- `.reviews/IP-06C-D-E_integration/round_09_preparation_gate_assessment_revision_01_20261212.md`
  and `round_09_snapshot_build_summary_revision_01.json` — Classify the
  initial status-parser and history-path checks as preparation checker errors.
- `.reviews/IP-06C-D-E_integration/round_09_candidate_manifest_revision_02.json`,
  `round_09_review_input_manifest_revision_02.json`,
  `round_09_integrity_pre_invocation_revision_02.json`, and
  `round_09_snapshot_build_summary_revision_02.json` — Verify the corrected
  85-file candidate, exact five-path diff, 1,254 sandbox-contained inputs,
  full R01–R08 history, Owner-draft hash, and required CLI settings.
- `.reviews/IP-06C-D-E_integration/round_09_invocation_prepared.json` — Record
  the exact R09 command and passing pre-invocation gate before launch.
- `.reviews/IP-06C-D-E_integration/round_09_auto_review_rejection.json`,
  `round_09_no_copilot_report_or_stderr.txt`, `round_09_exit_status.txt`,
  `round_09_integrity_after_auto_review_rejection.json`, and
  `round_09_assessment.md` — Preserve the automatic approval rejection before
  process creation, classify R09 as setup-blocked with no content verdict,
  consume attempt 9/20, and confirm the isolated candidate and inputs remain
  unchanged.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  R09 setup rejection, unchanged-snapshot integrity, external authorization
  blocker, and R10 as the next attempt only after explicit approval.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  Owner's explicit authorization to send the five candidate paths and the
  1,254 read-only inputs to GitHub Copilot, with R10 as the next attempt.
- `CHANGELOG.md` — Record R09 snapshot preparation, both preflight revisions,
  the automatic approval rejection, and the Owner's subsequent external
  transmission authorization for R10.
- `CHANGELOG.md` — Record R08's review, assessment, and next action.
- `CHANGELOG.md` — Record the R07 setup outcome and R08 continuation checkpoint.

- `.reviews/IP-06C-D-E_integration/snapshot_round_07` — Create a fresh clone
  bound to branch `implementation` at HEAD `b141827272f324f51b0286f2ccc8f7dd9a381425`
  and overlay exactly the five implementation candidate paths.
- `.reviews/IP-06C-D-E_integration/round_07_candidate_manifest.json`,
  `round_07_prompt.md`, `round_07_owner_approval.json`, and the R07 CLI
  version/help/config records — Bind combined attempt 7/20, the exact candidate,
  the Owner's fresh-snapshot approval, and the required Copilot settings.
- `.reviews/IP-06C-D-E_integration/round_07_review_inputs/` and
  `round_07_review_input_manifest.json` — Carry the verified R06 input bundle
  and latest instructions, status, R06 report/assessment/integrity/test and
  self-review evidence, plus the read-only Owner draft.
- `.reviews/IP-06C-D-E_integration/round_07_integrity_pre_invocation.json` and
  `round_07_integrity_pre_invocation.log` — Preserve the preliminary passing
  package gate before the final progress-context refresh.
- `.reviews/IP-06C-D-E_integration/round_07_integrity_pre_invocation_revision_01.json`
  and its log — Record the final post-refresh package gate for 85 tracked
  files, five candidate paths, and the hash-listed input set.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R06
  validation completion and the prepared R07 snapshot/invocation checkpoint.
- `CHANGELOG.md` — Record the R07 package preparation and progress update.

- `peach/runner.py` — Bind accepted-stage recovery checkpoints to the immediate
  confirmed-plan next step before recording a resume, preserve that target in
  checkpoint format 5, and allocate a distinct handover attempt after an
  interrupted unstarted handover.
- `peach/report.py` — Validate the exact recovery request schema and accepted
  policy actor/authority, bind checkpoint attempt/recipient to the committed
  handover lineage, and require attempt-record evidence for recovered
  handovers while preserving unrecovered legacy replay.
- `tests/test_runner_recovery.py` — Add regressions for altered request and
  checkpoint lineage, forged recovery identity, missing recovered attempt
  records, legacy unrecovered replay, interrupted attempt identity, and
  changed-next-step rejection before state/audit mutation.
- `.reviews/IP-06C-D-E_integration/round_06_revision_01_self_review_20261212.md` —
  Record finding-by-finding R06 remediation review, historical regression
  coverage, synthetic verification limits, and the R07 next action.
- `.reviews/IP-06C-D-E_integration/round_06_revision_01_tests.log` and
  `round_06_revision_01_tests_exit_status.txt` — Preserve the six-suite pass
  of 418 tests in 1545.906 seconds, exit 0.
- `.reviews/IP-06C-D-E_integration/round_06_revision_01_static_checks.log`,
  its exit status, and `round_06_revision_01_static_checks_revision_02.log` —
  Preserve the broad formatting check and temporary extraction probe before
  correction; neither is represented as a passing gate.
- `.reviews/IP-06C-D-E_integration/round_06_revision_01_static_checks_revision_03.log`
  and its exit status — Record the final passing Ruff lint/format checks,
  compileall, diff check, baseline formatting comparison, and Owner-draft hash.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R06
  remediation/self-review completion, six-suite evidence, static-check scope,
  and combined R07 preparation at attempt 7/20.
- `CHANGELOG.md` — Record R06 remediation, regression evidence, self-review,
  static-check corrections, and progress updates.

- `.reviews/IP-06C-D-E_integration/round_06_assessment.md` — Independently
  validate all six R06 findings, confirm the justified FAIL verdict, compare
  findings with R01–R05/C/D/E history, and record the remediation decision.
- `.reviews/IP-06C-D-E_integration/round_06_report_protocol_validation.json` —
  Verify the nine report sections, sole final verdict, and report hash without
  changing Copilot's original report.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R06's
  completed assessment, 6/20 attempt count, reproduced findings, and next
  remediation/R07 checkpoint.
- `CHANGELOG.md` — Record the R06 assessment and progress update.


- `.reviews/IP-06C-D-E_integration/round_06_invocation_started.json` — Record
  the fresh R06 Copilot process, session ID 82659, exact command settings,
  isolated snapshot cwd, final pre-invocation gate, and manifest/prompt hashes.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Mark combined
  R06 in progress and record the required wait-for-natural-completion and
  post-invocation integrity checkpoint.
- `CHANGELOG.md` — Record the R06 launch and progress updates, including this
  changelog entry.

- `.reviews/IP-06C-D-E_integration/round_06_integrity_pre_invocation.json` and
  `round_06_snapshot_build_summary.json` — Record the passing R06 package gate
  for 85 tracked files, exactly five candidate paths, 1,036 read-only inputs,
  repository identity, prompt/approval/manifests, preserved Owner draft, and
  the bundled IP-06C R32 final gate.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the
  passing R06 pre-invocation gate and pending fresh Copilot invocation.
- `CHANGELOG.md` — Record the R06 integrity checkpoint and progress updates,
  including this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_06_owner_approval.json`,
  `round_06_cli_version.txt`, `round_06_cli_help.txt`, and
  `round_06_cli_config.json` — Record the Owner's approval for one fresh
  combined R06 snapshot and verification of Copilot CLI 1.0.125 with the
  required model, reasoning, permission, sandbox, and trust-folder settings.
- `.reviews/IP-06C-D-E_integration/snapshot_round_06` and
  `round_06_review_inputs/` — Build a fresh isolated clone at the verified
  branch/HEAD with exactly five candidate paths; carry current read-only
  instructions/status and full relevant R01–R05 and C/D/E review history,
  including R05 remediation evidence and the IP-06C R32 final integrity gate.
- `.reviews/IP-06C-D-E_integration/round_06_candidate_manifest.json` and
  `round_06_prompt.md` — Record the exact combined candidate, preserved Owner
  draft classification, repository identity, attempt 6/20, and full-step R06
  review protocol.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record Owner
  approval, R06 snapshot construction, exact candidate scope, carried history,
  and the pending final input-manifest/integrity gate.
- `CHANGELOG.md` — Record the combined R06 package preparation and progress
  updates, including this changelog entry.

- `tests/test_runner_recovery.py` — Correct the historical checkpoint format 1
  and 2 fixtures by removing the format-4-only recipient-scope field, keeping
  the migration tests aligned with each exact persisted schema.
- `.reviews/IP-06C-D-E_integration/round_05_revision_02_self_review_20261212.md`
  — Record R05-F01–F04 remediation review, historical regression checks, the
  failed-then-corrected legacy fixture run, final six-suite results, and
  remaining synthetic qualification limits.
- `.reviews/IP-06C-D-E_integration/round_05_revision_01_tests.log` and
  `round_05_revision_01_tests_exit_status.txt` — Preserve the full-suite run
  that exposed the two stale legacy checkpoint fixtures.
- `.reviews/IP-06C-D-E_integration/round_05_revision_02_tests.log`,
  `round_05_revision_02_tests_exit_status.txt`,
  `round_05_revision_02_focused_legacy_tests.log`, and
  `round_05_revision_02_focused_legacy_tests_exit_status.txt` — Record the
  corrected six-suite pass (414 tests) and focused format 1/2 migration pass.
- `.reviews/IP-06C-D-E_integration/round_05_revision_02_static_checks.log` and
  `round_05_revision_02_static_checks_exit_status.txt` — Record passing Ruff
  lint, changed-file formatting, compileall, diff, and Owner-draft hash checks.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Mark R05
  remediation and self-review complete, preserve the failed initial run and
  corrected 414-test result, and set combined R06 at attempt 6/20 as next.
- `CHANGELOG.md` — Record the R05 self-review, test evidence, fixture schema
  correction, and progress updates, including this changelog entry.

- `peach/runner.py` — Bind recipient scope in recovery checkpoint format 4;
  preserve the handover attempt ID on accepted-stage retries without durable
  output records; retain returned packet/receipt and attempt records across
  plan drift; and make checkpoint-time artifact publication best-effort with a
  bounded retry so persistent failures retain handover attempt/preflight
  lineage.
- `peach/report.py` — Validate canonical persisted recovery-attestation claims
  against the accepted policy, request digest, checkpoint, recovery action,
  actor, and handover recipient during public lifecycle replay; read prior
  checkpoint v3 records as unbound legacy recovery evidence.
- `tests/test_runner_recovery.py` — Add regressions for persistent packet
  publication, forged recovery attestations, plan-drift output reuse, and
  changed-recipient rejection; retain the one-time publication and transition
  failure coverage.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R05's
  four validated findings, the remediation in progress, focused-test evidence,
  and the pending integrated validation gate.
- `CHANGELOG.md` — Record the R05 remediation checkpoint, including this
  changelog entry.

- `.reviews/IP-06C-D-E_integration/round_05_assessment.md` — Validate the
  completed combined R05 `FAIL` before remediation; classify and reproduce
  persistent handover-publication lineage loss, unbound recovery-attestation
  report replay, handover re-execution after plan drift, and recipient-scope
  changes on accepted-stage retry. Compare with R04 and prior C/D/E findings.
- `.reviews/IP-06C-D-E_integration/round_05_report_protocol_validation.json`,
  `round_05_generated_cache_inventory.json`, and
  `round_05_post_review_cleanup.json` — Record the nine-section/final-verdict
  check and inventory/cleanup of the ignored Copilot-generated Ruff cache.
- `.reviews/IP-06C-D-E_integration/round_05_review.md`,
  `round_05_invocation_started.json`, `round_05_stderr.log`,
  `round_05_exit_status.txt`, and `round_05_integrity_after.json` — Preserve
  the original combined review, exact invocation, exit 0, organization-policy
  stderr, and passing post-invocation snapshot/input integrity.
- `.reviews/EXECUTION_STATE.md` — Mark combined R05 attempt 5/20 consumed with
  a justified FAIL, assessment and verification evidence; set remediation and
  combined R06 as the next authorized action.
- `docs/PROJECT_CONTEXT.md` — Update the active combined status from R05 in
  progress to R05 FAIL assessed, with validated findings and the next gate.
- `CHANGELOG.md` — Record the R05 assessment, protocol/cache records, and
  progress-document updates, including this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_05_invocation_started.json` — Bind
  combined integration attempt 5/20 to its passing final integrity gate,
  five-path candidate, read-only input manifest, prompt hash, exact Copilot
  configuration, isolated working directory, and process session.
- `.reviews/EXECUTION_STATE.md` — Record that combined R05 started with the
  required Copilot settings and that its report is pending natural completion.
- `docs/PROJECT_CONTEXT.md` — Update the active status to combined R05 review
  in progress and retain its final gate and attempt number.
- `CHANGELOG.md` — Record the R05 invocation start and progress updates,
  including this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_05_integrity_pre_invocation_revision_03.json`
  and `round_05_snapshot_build_summary.json` — Record the third passing R05
  package gate after the second progress-copy refresh, with 989 hash-listed
  input files and the exact five-path candidate diff.
- `.reviews/EXECUTION_STATE.md` — Preserve the sequence of R05 preflight and
  passing gates, the exact attempt 5/20, and the combined-only next action.
- `docs/PROJECT_CONTEXT.md` — Update the active status to three passing R05
  integrity revisions and the final pre-invocation refresh checkpoint.
- `CHANGELOG.md` — Record the third R05 gate and progress updates, including
  this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_05_integrity_pre_invocation_revision_02.json`
  — Preserve the second passing pre-invocation gate after the progress-copy
  refresh, covering the exact five-path diff, 973 input hashes/modes, repository
  identity, and Owner-draft hash.
- `.reviews/EXECUTION_STATE.md` — Record the two passing R05 package gates,
  preserve the initial preflight false failure, and require one final gate after
  the latest status-copy refresh.
- `docs/PROJECT_CONTEXT.md` — Record that R05 integrity revisions 01 and 02
  passed and that the current input count is in the final build summary.
- `CHANGELOG.md` — Record the second R05 package gate and progress updates,
  including this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_05_prompt.md`,
  `round_05_owner_approval.json`, `round_05_cli_config.json`,
  `round_05_cli_help.txt`, and `round_05_cli_version.txt` — Prepare the
  tailored combined R05 prompt, carry forward the current authorization for
  the existing review-fix loop, and verify the required Copilot CLI settings.
- `.reviews/IP-06C-D-E_integration/round_05_candidate_manifest.json`,
  `round_05_review_input_manifest.json`,
  `round_05_snapshot_build_summary.json`, and `snapshot_round_05/` — Build a
  fresh isolated snapshot at the verified HEAD with exactly five candidate
  paths and 957 read-only inputs, including R04 findings/remediation evidence
  and the preserved Owner draft classification.
- `.reviews/IP-06C-D-E_integration/round_05_integrity_pre_invocation_revision_01.json`
  — Record the corrected passing package gate for tracked candidate/input
  hashes and modes, repository identity, exact diff, and draft preservation.
- `.reviews/IP-06C-D-E_integration/round_05_candidate_manifest_preflight_failure_01.json`,
  `round_05_review_input_manifest_preflight_failure_01.json`, and
  `round_05_snapshot_build_summary_preflight_failure_01.json` — Preserve the
  original package metadata from the order-only preflight false failure.
- `.reviews/EXECUTION_STATE.md` — Record the 957-input R05 package and passing
  corrected gate, retaining the no-attempt preflight failure.
- `docs/PROJECT_CONTEXT.md` — Update the active status to the prepared R05
  snapshot and final-gate checkpoint.
- `CHANGELOG.md` — Record the R05 snapshot, review prompt, authorization,
  manifests, and progress updates, including this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_05_integrity_preflight_failure_01.json`
  and `round_05_integrity_preflight_assessment_01.md` — Preserve the local
  R05 preflight false alarm caused by comparing sorted candidate paths against
  an unsorted manifest list; record that no Copilot invocation started and
  attempt 5/20 was not consumed.
- `.reviews/EXECUTION_STATE.md` — Record the initial R05 checker issue, the
  unchanged five-path snapshot, and the requirement for a corrected passing
  gate.
- `docs/PROJECT_CONTEXT.md` — Update the active status to R05 packaging with
  the order-comparison preflight failure and next check.
- `CHANGELOG.md` — Record the R05 preflight assessment and progress updates,
  including this changelog entry.

- `peach/runner.py` — Add authenticated `step_accepted` retry recovery that
  reloads accepted decision/review/handback evidence and resumes handover only;
  preserve commit-time handover attempt, preflight, packet, and receipt lineage,
  reuse verified outputs on retry, and treat an exact already-committed
  transition as success.
- `peach/report.py` — Replay the narrow accepted-stage recovery lifecycle in
  final reports and validate the optional fifth handover attempt-record
  reference while retaining legacy event compatibility.
- `tests/test_runner_recovery.py` — Cover accepted handover retry without
  replaying prior stages, publication/transition failure recovery, duplicate
  transition prevention, switch/replacement rejection, candidate and plan
  drift, and changed coder-session preflight.
- `.reviews/IP-06C-D-E_integration/round_04_revision_07_self_review_20261212.md`
  — Record the R04 remediation review, historical findings comparison,
  integration replay review, verification evidence, and remaining qualification
  limits.
- `.reviews/IP-06C-D-E_integration/round_04_revision_01_tests.log` and
  `round_04_revision_01_tests_exit_status.txt` — Preserve the initial six-suite
  run that exposed five self-review failures before correction.
- `.reviews/IP-06C-D-E_integration/round_04_revision_02_tests.log` and
  `round_04_revision_02_tests_exit_status.txt` — Record the corrected six-suite
  run: 408 tests passed in 1465.449 seconds.
- `.reviews/IP-06C-D-E_integration/round_04_revision_03_focused_tests.log`,
  `round_04_revision_03_focused_tests_exit_status.txt`,
  `round_04_revision_04_drift_tests.log`, and
  `round_04_revision_04_drift_tests_exit_status.txt` — Record five handover
  recovery tests and two accepted-stage plan/session drift tests passing.
- `.reviews/IP-06C-D-E_integration/round_04_revision_05_static_checks_failure.log`
  and `round_04_revision_05_static_checks_failure_exit_status.txt` — Preserve
  the initial format-check failure after adding the two boundary tests.
- `.reviews/IP-06C-D-E_integration/round_04_revision_06_static_checks.log` and
  `round_04_revision_06_static_checks_exit_status.txt` — Record passing Ruff
  lint/format, compileall, diff, and Owner-draft hash checks.
- `.reviews/EXECUTION_STATE.md` — Record R04 remediation/self-review completion,
  the five-path R05 candidate, and the next combined attempt 5/20.
- `docs/PROJECT_CONTEXT.md` — Update the active integration status to R04
  remediation complete and combined R05 preparation.
- `CHANGELOG.md` — Record the R04 remediation, tests, self-review evidence, and
  progress updates, including this changelog entry.


- `.reviews/IP-06C-D-E_integration/round_04_review.md`,
  `round_04_stderr.log`, `round_04_exit_status.txt`, `round_04_invocation.json`,
  and `round_04_report_protocol_validation.json` — Preserve the completed combined
  R04 Copilot review, exit 0, exact invocation, and sole final `VERDICT: FAIL`.
- `.reviews/IP-06C-D-E_integration/round_04_integrity_after.json` and
  `round_04_integrity_after_revision_01.json` — Record passing post-review
  candidate/input/snapshot integrity and preserve the preliminary checker result
  whose mode/status comparisons were corrected.
- `.reviews/IP-06C-D-E_integration/round_04_assessment.md` — Validate R04-F01 as
  the in-scope R28-F01 post-acceptance recovery gap and R04-F02 as a commit-time
  residual of R28-F02; approve focused remediation before combined R05.
- `.reviews/EXECUTION_STATE.md` — Record R04's justified FAIL at attempt 4/20,
  the assessment, and combined R05 as the next attempt after remediation.
- `docs/PROJECT_CONTEXT.md` — Update the current combined review status to R04
  FAIL and record the R05 action and limits.
- `CHANGELOG.md` — Record the R04 review, assessment, integrity, and progress
  updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_04_invocation_started.json and
  round_04_invocation.json — Record the fresh combined R04 Copilot process, Owner approval, exact argument vector, snapshot, and manifest hashes.
- .reviews/EXECUTION_STATE.md — Mark combined R04 attempt 4/20 as in progress with the required settings and wait instruction.
- docs/PROJECT_CONTEXT.md — Record that the combined R04 process started and no verdict is available yet.
- CHANGELOG.md — Record the R04 invocation start and progress-document updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_04_integrity_pre_invocation.json and
  round_04_snapshot_build_summary.json — Record the passing final R04 gate for 85 candidate files, 893 read-only inputs, the exact four-path diff, Owner approval, and required Copilot configuration.
- .reviews/EXECUTION_STATE.md — Record the passing R04 pre-invocation gate and attempt 4/20.
- docs/PROJECT_CONTEXT.md — Record the R04 package gate result and pending invocation.
- CHANGELOG.md — Record the R04 gate and progress-document updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_04_candidate_manifest.json,
  round_04_review_input_manifest.json, round_04_prompt.md, round_04_cli_config.json,
  and snapshot_round_04/ — Prepare fresh combined integration attempt 4/20 with the exact four candidate paths, R02/R03 setup-failure history, Owner approval record, and R32 final integrity gate.
- .reviews/IP-06C-D-E_integration/round_04_owner_approval.json — Bind the Owner's approval to the fresh isolated snapshot and required Copilot configuration.
- .reviews/EXECUTION_STATE.md — Record Owner approval and R04 package preparation at attempt 4/20.
- docs/PROJECT_CONTEXT.md — Update the active status to the R04 package and pending final gate.
- CHANGELOG.md — Record R04 package preparation and progress-document updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_04_owner_approval.json — Record the Owner's explicit approval to send a fresh isolated snapshot and read-only review inputs to GitHub Copilot using the required combined-review configuration.
- .reviews/EXECUTION_STATE.md — Record Owner approval and combined R04 preparation at attempt 4/20.
- docs/PROJECT_CONTEXT.md — Update the active status from approval blocker to authorized R04 preparation.
- CHANGELOG.md — Record the Owner decision and progress-document updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_03_invocation_started.json,
  round_03_invocation.json, round_03_auto_review_rejection.json,
  round_03_exit_status.txt, and round_03_report_protocol_validation.json — Record that automatic approval rejected the elevated Copilot command before process start, with no report or content verdict.
- .reviews/IP-06C-D-E_integration/round_03_integrity_after_auto_review_rejection.json — Confirm candidate/input hashes and the exact four-path snapshot diff remain unchanged after the rejected launch.
- .reviews/IP-06C-D-E_integration/round_03_assessment.md — Classify attempt 3/20 as an automatic-approval execution blocker and preserve the requirement for explicit Owner approval before another external review invocation.
- .reviews/EXECUTION_STATE.md — Record the R03 rejection, preserved integrity, and R04 as the next combined attempt only after approval.
- docs/PROJECT_CONTEXT.md — Update the active review status to the approval blocker and next combined R04.
- CHANGELOG.md — Record the R03 automatic-approval rejection and progress updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_03_candidate_manifest.json,
  round_03_review_input_manifest.json, round_03_prompt.md, round_03_cli_config.json,
  and snapshot_round_03/ — Prepare a fresh combined R03 snapshot with the exact four candidate paths, 865 read-only inputs, the R02 setup-failure record, and the final R32 integrity gate.
- .reviews/IP-06C-D-E_integration/round_03_integrity_pre_invocation_revision_01.json — Preserve the passing R03 package gate before the final progress-document refresh.
- .reviews/EXECUTION_STATE.md — Record that R02 attempt 2/20 was a session-ownership setup failure and that the combined R03 package is ready at attempt 3/20.
- docs/PROJECT_CONTEXT.md — Update the current status to the R03 package and passing preflight, while retaining the managed session-registration recovery route.
- CHANGELOG.md — Record R03 package preparation and progress-document updates, including this changelog entry.


- .reviews/IP-06C-D-E_integration/round_02_candidate_manifest.json,
  round_02_review_input_manifest.json, round_02_prompt.md, round_02_snapshot_build_summary.json,
  and snapshot_round_02/ — Prepare the isolated combined C/D/E candidate at the verified HEAD with exactly four implementation changes, 838 read-only inputs, and the final IP-06C R32 integrity gate.
- .reviews/IP-06C-D-E_integration/round_02_integrity_preflight_failure_01.json — Preserve a local preflight failure that detected clone-origin metadata pointing at the source path; no Copilot invocation occurred at that checkpoint.
- .reviews/IP-06C-D-E_integration/round_02_integrity_pre_invocation.json,
  round_02_integrity_pre_invocation_revision_01.json, and round_02_integrity_after.json — Preserve the passing final preflight, the earlier passing gate before the state refresh, and successful post-invocation candidate/input integrity verification.
- .reviews/IP-06C-D-E_integration/round_02_invocation_started.json,
  round_02_invocation.json, round_02_review.md, round_02_stderr.log,
  round_02_exit_status.txt, and round_02_report_protocol_validation.json — Record the exact required Copilot configuration, failed session-ownership setup, empty report, and exit status 1 for consumed integration attempt 2/20.
- .reviews/IP-06C-D-E_integration/round_02_assessment.md — Classify R02 as an invocation setup failure with no content verdict and document the established managed elevated session-registration route for combined R03.
- .reviews/EXECUTION_STATE.md — Record the consumed R02 attempt, preserved candidate/input integrity, and combined R03 as the next review.
- docs/PROJECT_CONTEXT.md — Update the current integration status to the R02 setup failure and the combined R03 recovery route.
- CHANGELOG.md — Record the R02 package, setup failure, integrity evidence, and progress-document updates, including this changelog entry.


- `peach/runner.py` — Filter the full accumulated checkpoint evidence tuple at `_pause()` publication and clear pointer fields whose evidence references are unavailable; retain valid source-linked plan-drift lineage.
- `peach/candidate.py` — Add `inspect_candidate_seal()` for immutable seal/blob metadata inspection, including quarantined historical seals, without admitting them for active use.
- `tests/test_runner_stages.py` — Cover unavailable non-handback evidence during plan-drift checkpointing, omission of ordinary artifact/cross-workspace candidate identities, and retention of quarantined same-workspace historical lineage.
- `tests/test_runner_recovery.py` — Preserve the combined integration R01 qualified recovery and Owner-replacement regressions in the current four-path candidate.
- `.reviews/IP-06C/round_32_review.md`, `round_32_assessment.md`, `round_32_invocation.json`, `round_32_exit_status.txt`, `round_32_stderr.log`, and `round_32_integrity_*.json` — Preserve consumed IP-06C attempt 32/40, its FAIL report, validated findings, invocation, and integrity evidence; record that the final gate was missing from Copilot's snapshot.
- `.reviews/IP-06C/round_32_candidate_manifest.json`, `round_32_prompt.md`, `round_32_prompt_revision_02.md`, `round_32_review_input_manifest_revision_01.json`, `round_32_cli_config*.json`, and `round_32_generated_cache_inventory.json` — Preserve the R32 candidate/input package, exact requested Copilot configuration, prompt revisions, and generated-cache inventory.
- `.reviews/IP-06C-D-E_integration/round_01_revision_09_self_review_tests.log` and `round_01_revision_09_self_review_exit_status.txt` — Preserve the failed over-strict freshness implementation run that was rejected during self-review.
- `.reviews/IP-06C-D-E_integration/round_01_revision_10_self_review_20261212.md`, `round_01_revision_10_self_review_tests.log`, `round_01_revision_10_self_review_exit_status.txt`, and `round_01_revision_10_candidate_seal_tests.log` — Record the final R32 remediation self-review and its full/focused regression evidence.
- `.reviews/IP-06C-D-E_integration/round_01_revision_11_focused_final_tests.log` and `round_01_revision_11_focused_final_tests_exit_status.txt` — Preserve the final 13-test rerun after restoring the minimal candidate-module diff.
- `.reviews/IP-06C-D-E_integration/round_02_handover_20261212.md` — Provide the ready-to-paste new-session prompt for exactly one combined IP-06C/IP-06D/IP-06E integration review R02, attempt 2/20, with Copilot model `mai-code-2-flash`, reasoning `max`, permission `allow-all`, and the required longer wait.
- `.reviews/EXECUTION_STATE.md` — Replace the stale active checkpoint with R32's two validated findings/fixes, final test evidence, preserved counters, R02 combined-review direction, and R32 snapshot limitation.
- `docs/PROJECT_CONTEXT.md` — Update current status and next action to the single combined R02 review; mark older status sections as historical and superseded.
- `CHANGELOG.md` — Record R32 remediation, tests, self-review artifacts, handover prompt, and status-document updates, including this changelog entry.

- `.reviews/IP-06C/round_31_review.md`, `round_31_stderr.log`, and `round_31_exit_status.txt` — Preserve the original empty stdout report, session-ownership registration error, and exit status 1 for consumed setup-only attempt 31/40.
- `.reviews/IP-06C/round_31_assessment.md` — Classify R31 as an invocation setup failure with no independent verdict or implementation findings; document the verified managed elevated session-registration retry route for R32.
- `.reviews/IP-06C/round_31_invocation_started.json` and `round_31_invocation.json` — Bind the exact `mai-code-2-flash` / `max` / `allow-all` non-interactive Copilot command, sandbox/trust-folder flags, snapshot, prompt and input hashes, and failed session construction.
- `.reviews/IP-06C/round_31_integrity_after_invocation_failure_01.json` and `round_31_report_protocol_validation.json` — Confirm all 85 candidate and 837 input files remain unchanged, preserve the exact three-path diff, and record that the empty report has no verdict.
- `.reviews/IP-06C/round_31_integrity_pre_invocation.json` and `round_31_integrity_pre_invocation_revision_02.json` — Preserve two no-attempt gate failures: stale current-document input copies in the first package and a bundle-relative path-base error in the second checker.
- `.reviews/IP-06C/round_31_integrity_pre_invocation_revision_03.json` — Record the passing final gate for 85 candidate files, 837 read-only inputs, source-copy hashes, exact CLI settings, prompt/manifest binding, and isolated working directory.
- `.reviews/IP-06C/round_31_candidate_manifest.json`, `round_31_candidate_manifest_revision_01.json`, and `round_31_candidate_manifest_revision_03.json`–`revision_05.json` — Preserve candidate manifest corrections, culminating in revision 05 with bundle-relative external source-copy paths and the Owner-preserved draft classification.
- `.reviews/IP-06C/round_31_prompt.md` and `round_31_prompt_revision_02.md`–`revision_05.md` — Preserve each R31 prompt revision; revision 05 binds the final candidate/input manifests and final gate path.
- `.reviews/IP-06C/round_31_review_input_manifest_revision_01.json`–`revision_03.json` and `.reviews/IP-06C/round_31_review_inputs/`, `round_31_review_inputs_revision_02/`, and `round_31_review_inputs_revision_03/` — Preserve the read-only preparation packages; the final 837-file bundle refreshes current coordinator documents and includes the full R30 history and preserved workflow draft.
- `.reviews/IP-06C/round_31_cli_config.json` and `round_31_cli_config_revision_02.json`–`revision_05.json` — Preserve exact CLI-option evidence and the successive prompt/manifest hash bindings without changing the requested model, effort, or permission mode.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R31 setup failure, consumed attempt, integrity results, and R32 managed-registration retry; retain C/D/E gate order and the no-IP-07A boundary.
- `CHANGELOG.md` — Record R31's failed session registration, assessment, integrity artifacts, preparation revisions, and R32 handoff, including this entry.

- `peach/runner.py` — Verify adapter-provided handback evidence again at `_pause()`, remove unavailable references reintroduced by checkpoint callers, and omit unavailable candidate digests while preserving attempt/session identity.
- `tests/test_runner_stages.py` — Cover unavailable coder handback, candidate, and session evidence combined with post-turn plan drift; assert the source-linked preview, preflight, blocked resumable state, and coder lineage remain.
- `.reviews/IP-06C/round_30_remediation_revision_01_focused_tests.log` and `round_30_remediation_revision_01_focused_exit_status.txt` — Preserve six focused R28/R29/R30 and handover-plan controls passing in 32.177 seconds.
- `.reviews/IP-06C/round_30_revision_02_self_review_tests.log` and `round_30_revision_02_self_review_exit_status.txt` — Preserve the required six-suite result: 401 tests passed in 1540.204 seconds, exit 0.
- `.reviews/IP-06C/round_30_remediation_revision_01_ruff.log`, `round_30_remediation_revision_01_format.log`, and revision-02 lint/format/compile/diff logs and exit statuses — Preserve the initial formatter finding and correction plus final passing static checks.
- `.reviews/IP-06C/round_30_revision_02_self_review_20261212.md` — Record root-cause remediation, code/test self-review, historical R16/R28/R29 comparison, validation results, and R31 handoff.
- `docs/PROMPT_METHOD_TEMPLATE` — Preserve the Owner-designated three-reviewer/MAX10 edit as a workflow draft; do not apply it over `.reviews/WORKFLOW.md` or the active attempt limits, and classify it explicitly in the integration candidate manifest.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record completed R30 assessment/remediation/self-review, 401-test validation, R31 as next at 30/40, the template-draft decision, and the C/D/E integration gate order.
- `CHANGELOG.md` — Record the R30-F01 remediation, regression, self-review, validation, and template-draft decision, including this changelog entry.

- `.reviews/IP-06C/round_30_review.md` — Preserve the fresh required-config R30 report: one explicit `VERDICT: FAIL` and R30-F01, with a reported 400-test six-suite pass and focused/static checks.
- `.reviews/IP-06C/round_30_assessment.md` — Validate R30-F01 as an in-scope residual of the plan-drift evidence-boundary family, confirm FAIL is justified, and retain the R28-F02/R29-F01 historical distinctions before remediation.
- `.reviews/IP-06C/round_30_f01_probe_independent.log` — Preserve independent reproductions where unavailable handback evidence, candidate digest, and session evidence cause generic plan-drift checkpoints with lost attempt lineage.
- `.reviews/IP-06C/round_30_invocation.json` — Record exact Copilot model, reasoning effort, permission mode, fresh-session configuration, 28.45-minute duration, and successful CLI exit.
- `.reviews/IP-06C/round_30_integrity_after.json` — Record unchanged candidate/input hashes and modes, repository identity, exact snapshot diff, final report protocol, and post-review integrity.
- `.reviews/IP-06C/round_30_generated_cache_inventory.json` — Hash the ignored Ruff cache created in the isolated snapshot before removing only that generated cache.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R30 result, assessment, verified defect, integrity, next R31 remediation, and C/D/E integration gates.
- `CHANGELOG.md` — Record the R30 review, assessment, invocation, probe, integrity, and cache-cleanup artifacts, including this changelog entry.

- `.reviews/IP-06C/round_30_prompt_revision_02.md` — Tailor the full-step R30 prompt with R29-F01 verification, the R29 outer-session counter-evidence, exact mandatory parameters, no nested-session confusion, and the longer wait instruction; preserve the initial unsent prompt revision.
- `.reviews/IP-06C/round_30_review_input_manifest_revision_02.json` and `.reviews/IP-06C/snapshot_round_30_revision_01/.reviews/IP-06C/round_30_review_inputs/` — Supersede the first pre-invocation input revision with the final read-only 784-file bundle, refreshed project-state copies, CLI evidence, R29 history and final prompt.
- `.reviews/IP-06C/round_30_cli_config_revision_02.json` — Bind the final R30 prompt hash and input-manifest revision to CLI 1.0.125 and the exact required configuration without creating a separate model probe session.
- `.reviews/IP-06C/round_30_integrity_pre_invocation.json` and `round_30_integrity_pre_invocation_revision_01.json` — Preserve the final candidate/input/prompt hashes, manifest-specific read-only mode checks, exact source/snapshot identities, expected subprocess cwd, and pre-invocation attempt count.
- `.reviews/IP-06C/round_30_snapshot_build_summary.json` — Record the R30 candidate, both preserved no-attempt preparation issues, final input/prompt hashes and passing pre-invocation gate.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the final R30 prompt/input package and preflight as the next launch gate; preserve R29 at 29/40 and keep IP-06D R11 held.
- `CHANGELOG.md` — Record the final R30 prompt, input bundle, CLI and integrity preparation, including this changelog entry.
- `.reviews/IP-06C/round_30_integrity_preflight_failure_01.json` — Preserve the R30 local mode-gate false failure: one manifest-expected 0555 read-only fixture executable was rejected by an all-0444 assumption; no Copilot session started and no review attempt was consumed.
- `.reviews/IP-06C/snapshot_round_30_revision_01`, `round_30_candidate_manifest.json`, and `round_30_snapshot_build_summary.json` — Prepare a fresh isolated 85-file IP-06C R30 candidate at the authorized branch/HEAD, refresh the three source/test paths, carry the full R29 review history, and remove only copied ignored cache directories.
- `.reviews/IP-06C/round_30_cli_version.txt`, `round_30_cli_help.txt`, and `round_30_cli_config.json` — Reverify Copilot CLI 1.0.125 and availability of the exact model/reasoning/permission, non-interactive, sandbox, and trust-folder options without starting a probe session.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R30 candidate preparation, the no-attempt preflight failure and correction, and the still-pending prompt/input integrity gate.
- `CHANGELOG.md` — Record the R30 preparation artifacts and preflight correction, including this changelog entry.
- `peach/runner.py` — Resolve IP-06C R29-F01 by verifying adapter-output evidence before `_invoke()` plan-drift checkpoints and reusing the same filtering helper in `_handover()`.
- `tests/test_runner_stages.py` — Add a combined unavailable handover-receipt evidence and plan-drift regression that checks source-linked checkpoint, attempt/preflight lineage, accepted evidence, durable packet/receipt envelopes, and no confirmation.
- `.reviews/IP-06C/round_29_assessment.md`, `round_29_integrity_after.json`, and `round_29_f01_probe_revision_02.log` / `revision_03.log` — Assess R29-F01 as valid and the report's BLOCKED rationale as unjustified; preserve direct reproductions and post-review hash/inventory checks. The original Copilot report remains unchanged.
- `.reviews/IP-06C/round_29_revision_12_focused_tests.log`, `round_29_revision_12_self_review_tests.log`, and `round_29_revision_12_self_review_exit_status.txt` — Preserve the four focused passes and the required six-suite result: 400 tests passed in 1572.622 seconds, exit 0.
- `.reviews/IP-06C/round_29_revision_12_self_review_20261212.md` — Record implementation self-review, R29/R28 distinction, tests, static validation, and R30 handoff requirements.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R29 assessment, remediation, 400-test/static validation, and fresh R30 as the next IP-06C review while keeping IP-06D R11 held.
- `CHANGELOG.md` — Record the R29-F01 remediation, regression, review assessment, and validation artifacts, including this changelog entry.
- `peach/runner.py` — Remediate IP-06C R28-F02 by routing post-`_invoke()` handover validation failures through a handover-bound checkpoint that retains the separate handover attempt, selected-session preflight, accepted evidence, candidate, failure metadata, and durable packet/receipt output; omit output digests that cannot be verified in the artifact store.
- `tests/test_runner_stages.py` — Cover missing and malformed handover receipts, exact coder-versus-handover attempt IDs, the handover preflight binding, durable packet/receipt envelopes, and exclusion of an unavailable receipt evidence digest; retain R01 commit-drift regressions.
- `.reviews/IP-06C/round_28_revision_09_self_review_tests.log` and `round_28_revision_09_self_review_exit_status.txt` — Preserve the first six-suite run after the initial F02 fix (399 tests, exit 0); superseded after subsequent output-evidence hardening.
- `.reviews/IP-06C/round_28_revision_10_self_review_tests.log` and `round_28_revision_10_self_review_exit_status.txt` — Preserve the next six-suite run (399 tests, exit 0); superseded after final annotation/comment edits, with final candidate validation recorded in revision 11.
- `.reviews/IP-06C/round_28_revision_11_self_review_tests.log` and `round_28_revision_11_self_review_exit_status.txt` — Preserve final candidate six-suite validation: 399 tests passed in 1790.272 seconds, exit 0.
- `.reviews/IP-06C/round_28_revision_11_self_review_20261212.md` — Record self-review of the F02 checkpoint boundary, safe artifact retention, focused and full validation, historical distinctions, and R28-F01 carry-forward to IP-06D.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record completed R28-F02 remediation and self-review, final test/static evidence, and IP-06C R29 as the next gate while keeping IP-06D R11 held.
- `CHANGELOG.md` — Record the R28-F02 remediation, tests, self-review, validation artifacts, and progress updates.
- `.reviews/IP-06C/snapshot_round_29_revision_01` and `.reviews/IP-06C/round_29_candidate_manifest.json` — Prepare the isolated 85-file IP-06C R29 candidate at the authorized HEAD, with exactly the shared runner and recovery/stage test changes.
- `.reviews/IP-06C/round_29_review_input_manifest_revision_01.json` and `.reviews/IP-06C/snapshot_round_29_revision_01/.reviews/IP-06C-D-E_integration/round_01_review_inputs/` — Bind 745 read-only review inputs, including the original R28 report/assessment/probe/integrity records, final remediation self-review and tests, plus refreshed R29 status copies.
- `.reviews/IP-06C/round_29_prompt.md` — Tailor the R29 full-step IP-06C review with R28 finding classifications, authoritative plan/requirements/design paths, exact `mai-code-2-flash`/`max`/`allow-all` settings, sandbox/trust-folder flags, and a 60-minute wait instruction.
- `.reviews/IP-06C/round_29_cli_help.txt`, `round_29_cli_version.txt`, and `round_29_cli_config.json` — Preserve installed Copilot CLI 1.0.125 option checks and exact required configuration evidence.
- `.reviews/IP-06C/round_29_integrity_preflight_failure_01.json` — Preserve a local preflight false failure that required all tracked files to be mode 0444 and rejected a manifest-recorded 0555 read-only executable; no Copilot invocation or review attempt occurred.
- `.reviews/IP-06C/round_29_integrity_pre_invocation_revision_02.json` and `round_29_integrity_pre_invocation.json` — Record the passing final pre-invocation gate for 85 candidate hashes, 745 read-only inputs, repository identity, prompt/configuration, isolated subprocess working directory, and clean snapshot inventory.
- `.reviews/IP-06C/round_29_snapshot_build_summary.json` — Record R29 snapshot identity, candidate/input/prompt hashes, CLI configuration, and successful integrity gate.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R29 candidate/input/prompt hashes, final preflight success, CLI 1.0.125 availability, and the pending C review while holding D R11.
- `CHANGELOG.md` — Record the R29 candidate, prompt, inputs, CLI checks, preflight evidence, and progress updates.
- `peach/runner.py` — Remediate integration R01-F01 by holding the confirmed-plan source and candidate transaction locks through handover evidence publication and the final `handover_confirmed` commit, with a blocked evidence-preserving checkpoint on candidate drift. Remediate R01-F02 by allowing an explicitly qualified pre-dispatch switch and ready-candidate switch/Owner replacement through a fresh coder repair handover while preserving the exact candidate, prior session, request bindings, and recovery rationale.
- `tests/test_runner_stages.py` — Add a deterministic candidate mutation at the final handover transition and assert the stale candidate cannot commit `handover_confirmed`, while accepted and handover evidence remain in the blocked checkpoint.
- `tests/test_runner_recovery.py` — Cover qualified pre-dispatch switching, reject replacement when no session exists, and verify ready-stage switch/Owner replacement deliver the retained candidate and authorization context to a fresh coder; retain guards for changed-scope retry and ready retry.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R01-F01/F02 remediation and focused regression results while the six-suite integrated self-review validation proceeds; retain IP-06C R28 and IP-06D R11 as required revalidation gates.
- `CHANGELOG.md` — Record the R01 remediation checkpoint and its regression coverage, including this changelog entry.
- `peach/runner.py` and `tests/test_runner_recovery.py` — Complete self-review follow-up by carrying the authorized recovery rationale and retained checkpoint context into a no-handback ready-stage coder's implementation prompt, with a focused regression proving the destination receives it.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Mark the first 398-test run as evidence for the pre-follow-up revision and record that a fresh full validation is required after the handover-context correction.
- `CHANGELOG.md` — Record the self-review follow-up and renewed validation gate, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_revision_08_self_review_tests.log` and `round_01_revision_08_self_review_exit_status.txt` — Preserve the final post-follow-up six-suite self-review run: 398 tests passed in 1487.076 seconds, exit 0.
- `.reviews/IP-06C-D-E_integration/round_01_revision_08_self_review_20261212.md` — Complete self-review of R01-F01/F02 remediation, including candidate commit locking, recovery decision matrix, historical retry protections, corrected coder-prompt handover, verification evidence, and pending individual revalidation gates.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record final remediation self-review, 398-test validation and static checks; set IP-06C R28 and IP-06D R11 as the next required independent gates before integration R02.
- `CHANGELOG.md` — Record the final remediation validation and self-review artifacts, including this changelog entry.
- `.reviews/IP-06C/snapshot_round_28_revision_01` and `.reviews/IP-06C/round_28_candidate_manifest.json` — Prepare the IP-06C R28 full-step revalidation snapshot at the authorized HEAD, with 85 tracked files and the three shared runner/recovery/stage candidate changes.
- `.reviews/IP-06D/snapshot_round_11_revision_01` and `.reviews/IP-06D/round_11_candidate_manifest.json` — Prepare the IP-06D R11 full-step revalidation snapshot at the same authorized HEAD and candidate diff.
- `.reviews/IP-06C/round_28_review_input_manifest_revision_01.json` and subsequent preserved pre-invocation revisions, plus `.reviews/IP-06C-D-E_integration/round_01_review_inputs/` — Preserve the initial and refreshed manifests for the 718-file read-only C revalidation bundle, including integration R01 evidence, final remediation self-review, and synchronized current status copies.
- `.reviews/IP-06D/round_11_review_input_manifest_revision_01.json` and subsequent preserved pre-invocation revisions, plus `.reviews/IP-06C-D-E_integration/round_01_review_inputs/` — Preserve the initial and refreshed manifests for the 680-file read-only D revalidation bundle, including integration R01 evidence, final remediation self-review, and synchronized current status copies.
- `.reviews/IP-06C/round_28_prompt.md` and `.reviews/IP-06D/round_11_prompt.md` — Tailor separate full-step prompts for R28 and R11, retaining the exact required Copilot model, max reasoning, allow-all permission, sandbox/trust-folder settings, and 60-minute wait window.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R28/R11 candidate identities, manifest hashes, bundle counts, prompts, exact review configuration, sequence, and the R28 pre-invocation gate as the next action.
- `CHANGELOG.md` — Record the R28/R11 revalidation preparation and progress-document updates, including this changelog entry.
- `.reviews/IP-06C/round_28_cli_help.txt`, `round_28_cli_config.json`, and `round_28_integrity_pre_invocation.json` — Preserve Copilot CLI 1.0.124 option/configuration verification and the final R28 gate for 85 candidate files, 718 read-only inputs, prompt hash, isolated working directory, and exact review settings.
- `.reviews/IP-06C/round_28_invocation.json`, `round_28_review.md`, `round_28_stderr.log`, and `round_28_exit_status.txt` — Preserve the fresh R28 Copilot session, full-step report with final `VERDICT: FAIL`, organization MCP notice, and exit status 0 after 26 minutes 27 seconds.
- `.reviews/IP-06C/round_28_integrity_after.json` — Confirm unchanged candidate/input hashes and tracked status after review; record the single final verdict and generated ignored cache directories.
- `.reviews/IP-06C/round_28_f01_f02_probe.log` — Reproduce the missing-receipt checkpoint's incorrect coder attempt binding and missing handover preflight reference, plus the unsupported `step_accepted` resume.
- `.reviews/IP-06C/round_28_assessment.md` — Assess R28-F02 as a valid IP-06C handover evidence defect; carry R28-F01's post-acceptance recovery route to IP-06D and preserve the R15-F03/R01-F02 distinctions.
- `.reviews/IP-06C/round_28_cache_cleanup.json` — Record removal of 54 generated, Git-ignored cache files from the isolated snapshot without changing tracked candidate status.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record consumed R28 at 28/40, justified FAIL, finding classifications, integrity results, cache cleanup, and the R29/D R11 gating order.
- `CHANGELOG.md` — Record R28 review evidence, assessment, probe, cleanup, and status updates, including this changelog entry.

- `.reviews/IP-06C-D-E_integration/round_01_candidate_manifest_revision_06.json` — Bind the refreshed 85-file integration candidate to branch `implementation` at HEAD `b141827272f324f51b0286f2ccc8f7dd9a381425`, with the three expected runner/stage/recovery-test changes and the tracked legacy `docs/PROMPT_METHOD_TEMPLATE` classification.
- `.reviews/IP-06C-D-E_integration/round_01_revision_06_self_review_tests.log`, `round_01_revision_06_self_review_exit_status.txt`, `round_01_revision_06_self_review_static_revision_02.log`, and `round_01_revision_06_self_review_static_revision_02_exit_status.txt` — Preserve the six-suite integration run (394 tests passed in 1435.130 seconds) and the corrected passing lint, formatting, explicit-file compilation, and diff checks; retain the initial static-wrapper failure separately.
- `.reviews/IP-06C-D-E_integration/round_01_revision_06_self_review_cleanup.json` and `round_01_self_review_20261212_addendum.md` — Record generated-cache cleanup, unchanged candidate status, cross-step review of IP-06D R09 changes, and current verification limits.
- `.reviews/IP-06C-D-E_integration/round_01_revision_06_snapshot_build_summary.json`, `round_01_review_input_manifest_revision_05.json`, and `round_01_prompt.md` — Prepare the 85-file revision-06 candidate and 693-file candidate-contained history bundle, preserve the full IP-06D R10 result/preflight history and current status documents, and tailor integration R01 instructions with the required Copilot configuration and longer wait window.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record IP-06D R10 PASS, the refreshed revision-06 candidate and 394-test integrated validation, and the first independent integration review as the next action at 0/20.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the prepared R01 prompt and read-only review-input bundle, IP-06C R27's candidate-relative report path, exact required Copilot settings, and pending final integrity gate.
- `CHANGELOG.md` — Record the IP-06D R10 integration checkpoint and revision-06 self-review artifacts, including this changelog entry.
- `CHANGELOG.md` — Record the R01 prompt and 693-file review-input bundle preparation, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_integrity_preflight_failure_01.json` and `round_01_integrity_preflight_assessment_01.md` — Preserve the failed local pre-invocation gate and assessment: candidate/input hashes and other checks passed, but prompt-copy permissions and the CLI-version parser check needed correction; Copilot did not start and integration attempts remain 0/20.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the preflight-only failure, its cause, unchanged 0/20 attempt count, and the corrected-gate preparation.
- `CHANGELOG.md` — Record the pre-invocation gate failure and unchanged integration attempt count, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_review_input_manifest_revision_06.json` and `round_01_revision_06_snapshot_build_summary.json` — Supersede review-input revision 05 after adding the preserved preflight failure and assessment and refreshing current project-state copies; bind the corrected 695-file candidate-contained package.
- `.reviews/IP-06C-D-E_integration/round_01_review_inputs/history/integration/preflight_01/round_01_integrity_preflight_failure_01.json` and `round_01_integrity_preflight_assessment_01.md` — Add the coordinator preflight-only failure and its assessment to the read-only reviewer history without consuming an integration attempt.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record review-input revision 06, the 695-file bundle, preserved preflight-only failure, and pending corrected final gate.
- `CHANGELOG.md` — Record review-input revision 06 and the preflight evidence bundle, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_integrity_pre_invocation_revision_01.json` — Preserve the corrected passing gate for 85 candidate paths and 695 read-only review inputs, required R27 history, repository identity, exact Copilot CLI options/configuration, and prompt-copy hash. A subsequent execution-state handover edit requires refreshed input manifest revision 07 and a final gate rerun; Copilot remains uninvoked at 0/20.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the passing initial gate, explain why progress-document synchronization supersedes it for launch, and keep R01 at 0/20 until the final refreshed gate passes.
- `CHANGELOG.md` — Record the initial passing R01 gate and required pre-invocation refresh, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_integrity_pre_invocation.json` — Record the final passing R01 pre-invocation gate against candidate manifest revision 06 and review-input manifest revision 07: 85 candidate paths, 695 read-only input hashes, exact three-path diff, candidate-relative history, unchanged repository identity, no caches/alternates, and the mandated CLI configuration.
- `.reviews/IP-06C-D-E_integration/round_01_invocation.json` — Record fresh Copilot R01 launch, process ID, actual snapshot working directory and Git top-level, exact model/reasoning/permission/sandbox/trusted-folder flags, prompt and manifest hashes, and pending process completion.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the final gate and consume integration attempt 1/20 when the independent Copilot process starts; keep the verdict pending until completion and assessment.
- `CHANGELOG.md` — Record the final R01 preflight and Copilot launch, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_review.md`, `round_01_stderr.log`, and `round_01_exit_status.txt` — Preserve the unmodified Copilot integration R01 report, organization-policy diagnostic, and exit status 0; the report ends with one `VERDICT: FAIL`.
- `.reviews/IP-06C-D-E_integration/round_01_integrity_after_pre_cleanup.json`, `round_01_integrity_after.json`, and `round_01_post_review_cleanup.json` — Record matching 85 candidate and 695 review-input hashes, unchanged snapshot identity/status, and removal of only eight review-generated ignored `.ruff_cache` files.
- `.reviews/IP-06C-D-E_integration/round_01_f01_probe.log` and `round_01_f01_probe_revision_02.log` — Preserve the coordinator's initial syntax-error probe and corrected independent reproduction of candidate mutation immediately before the `handover_confirmed` commit; the corrected probe shows the stale-candidate handover event commits.
- `.reviews/IP-06C-D-E_integration/round_01_f02_probe.log` — Independently reproduce rejection of switch and replacement for a no-handback pre-dispatch checkpoint and rejection of switch/replacement for a retained-handback ready checkpoint.
- `.reviews/IP-06C-D-E_integration/round_01_assessment.md` — Validate R01's FAIL and both findings before remediation; preserve the R05-F02 INVALID and R09-F02 RESOLVED distinctions, finding scope refinement, independent verification limits, and affected-step revalidation requirement.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the justified integration R01 FAIL at 1/20, validated F01/F02 findings, post-review integrity, and remediation followed by IP-06C R28/IP-06D R11 revalidation as the next gate.
- `CHANGELOG.md` — Record the R01 review, assessments, reproductions, integrity and cleanup, including this changelog entry.

- `peach/runner.py` — Preserve held-checkpoint and active `run_resumed` evidence across recovery-continuation stage evidence resets, retain incoming evidence through handover plan-drift checkpoints, and reject malformed top-level checkpoint attempt IDs without merging stage attempt namespaces.
- `tests/test_runner_recovery.py` — Add recovery-lineage regressions for late drift at evaluation, review, acceptance, and handover commits, switched/replacement continuation, and malformed canonical checkpoint attempt IDs; make the synthetic ready checkpoint retain every original check-event reference.
- `.reviews/IP-06D/round_08_self_review_tests.log` and `round_08_self_review_exit_status.txt` — Preserve the required five-suite IP-06D adjacent run (324 tests passed in 702.173 seconds; exit 0).
- `.reviews/EXECUTION_STATE.md` — Record completed R07 remediation, self-review, focused/static checks, 324-test adjacent validation, and R08 as the next gate.
- `docs/PROJECT_CONTEXT.md` — Update the recovery remediation checkpoint with the passing adjacent run and preserve the exact Copilot configuration and longer-wait instruction for R08.
- `CHANGELOG.md` — Record the R07 remediation and progress-tracker updates, including this changelog entry.
- `.reviews/IP-06D/snapshot_round_08_revision_01`, `round_08_candidate_manifest.json`, `round_08_review_input_manifest.json`, `round_08_snapshot_build_summary.json`, and `round_08_prompt.md` — Prepare the 85-file IP-06D R08 candidate with the three intended code/test changes, complete R01–R07 history, R27 predecessor evidence, read-only review inputs, and a full-step prompt requiring longer review/check waits; verify no Git object alternates or cache files.
- `.reviews/IP-06D/round_08_integrity_pre_invocation.json` — Record the passing final pre-invocation gate with matching 85 candidate and 620 input hashes, three expected candidate changes, read-only permissions, no caches/alternates, and required Copilot CLI 1.0.124 options.
- `.reviews/IP-06D/round_08_review.md`, `round_08_stderr.log`, `round_08_exit_status.txt`, `round_08_assessment.md`, and `round_08_integrity_after.json` — Preserve R08's consumed setup-only failure, empty report, read-only session-registration error, no-verdict assessment, and unchanged candidate/input integrity.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R08 consumed at 8/40, its setup-only result and integrity evidence, and R09 as next with managed elevated session registration, exact Copilot parameters, and a 60-minute wait window.
- `.reviews/IP-06D/snapshot_round_09_revision_01`, `round_09_candidate_manifest.json`, `round_09_review_input_manifest.json`, `round_09_prompt.md`, `round_09_integrity_pre_invocation.json`, and `round_09_snapshot_build_summary.json` — Prepare a fresh 85-file isolated candidate, 633 hash-listed read-only inputs including all 12 R08 artifacts, full-step R09 prompt, and passing final pre-invocation integrity gate.
- `.reviews/IP-06D/round_09_prompt_revision_01.md`, `round_09_review_input_manifest_revision_01.json`, and `round_09_integrity_pre_invocation_revision_01.json` — Preserve the initial preflight artifacts before the final launch-status refresh; they were superseded before Copilot was invoked.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R09 invocation readiness, exact Copilot configuration, managed session-registration route, 60-minute wait policy, and attempt 09/40 starting after 8/40 consumed.
- `.reviews/IP-06D/round_09_review.md`, `round_09_stderr.log`, and `round_09_exit_status.txt` — Preserve the complete R09 independent report, CLI diagnostic, and exit status 0; the report ends with `VERDICT: FAIL`.
- `.reviews/IP-06D/round_09_f01_probe.log` and `round_09_f02_probe.log` — Preserve local reproductions of whitespace-only attempt identifiers and changed-profile pre-dispatch retry.
- `.reviews/IP-06D/round_09_integrity_after_revision_01.json` and `round_09_integrity_after.json` — Preserve the initial trailing-newline protocol diagnostic and the corrected passing post-invocation integrity check.
- `.reviews/IP-06D/round_09_assessment.md` — Validate both R09 findings, classify them as in-scope defects, compare R05/R07 history, and record the justified FAIL before remediation.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R09 consumed at 9/40, its justified FAIL, reproduced findings, unchanged candidate/input integrity, and the required remediation gate.
- `CHANGELOG.md` — Record the R09 report, integrity, finding probes, assessment, and progress-tracker updates, including this changelog entry.
- `CHANGELOG.md` — Record the R09 snapshot and progress-document updates, including this changelog entry.
- `peach/runner.py` — Reject whitespace-only optional recovery checkpoint attempt identifiers and bind no-session pre-dispatch retries to the originally selected coder scope.
- `tests/test_runner_recovery.py` — Cover malformed attempt IDs in both checkpoint fields and reject changed-scope retries for scoped and scope-less pre-dispatch checkpoints before state mutation or actor dispatch.
- `.reviews/IP-06D/round_09_self_review.md` — Record the R09 remediation self-review, fail-closed legacy scope constraint, focused checks, and next independent-review gate.
- `.reviews/IP-06D/round_09_self_review_tests.log` and `round_09_self_review_exit_status.txt` — Preserve the required five-suite adjacent validation (325 tests passed in 713.731 seconds; exit 0).
- `.reviews/EXECUTION_STATE.md` — Record completed R09 remediation, self-review, validation, attempt count 9/40, and R10 as the next gate.
- `docs/PROJECT_CONTEXT.md` — Update the R09 checkpoint with remediation and validation results, while retaining the exact required Copilot configuration and wait-to-completion instruction for R10.
- `CHANGELOG.md` — Record the R09 remediation, self-review, validation artifacts, and progress-document updates, including this changelog entry.
- `.reviews/IP-06D/snapshot_round_10_revision_01` and `round_10_candidate_manifest.json` — Prepare a fresh 85-file IP-06D R10 candidate at the existing implementation HEAD, with the three expected runner/recovery-test changes, read-only tracked files, and no Git object alternates; candidate manifest SHA-256 `dac4698efd4f4280d11d546a5927416d71d6612513163901633af48c1a74bfd2`.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D R10 candidate identity, R09 remediation/self-review completion, unchanged 9/40 consumed count, and R10 as attempt 10/40 pending the final input manifest and pre-invocation integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the R10 candidate path, 85-file manifest, three expected code/test changes, candidate hash, and remaining pre-invocation checks.
- `CHANGELOG.md` — Record R10 candidate preparation and progress-document updates, including this changelog entry.
- `.reviews/IP-06D/round_10_review_input_manifest.json` and the isolated review-input bundle — Extend the hash-listed IP-06D R01–R09 history to include the complete R09 review, assessment, finding probes, integrity revisions, self-review, test output, and current post-remediation project status; 656 read-only inputs.
- `.reviews/IP-06D/round_10_prompt.md` — Prepare a fresh full-step R10 review prompt with the exact 40-attempt count, both R07 and R09 validated findings, historical R05-F02 distinction, remediation evidence, regression checks, sandbox constraints, and required Copilot configuration.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the complete 656-file R10 review bundle, tailored prompt, and pending final pre-invocation integrity gate.
- `CHANGELOG.md` — Record the R10 review bundle and tailored prompt preparation, including this changelog entry.
- `.reviews/IP-06D/round_10_snapshot_build_summary.json` — Record the fresh IP-06D R10 snapshot identity, expected three-path candidate diff, 85-file candidate and 656-file read-only input counts, and prompt/manifest hashes.
- `.reviews/IP-06D/round_10_cli_help.txt` and `round_10_cli_config.json` — Preserve installed Copilot CLI 1.0.124 output and verification that the exact model, reasoning, permission, non-interactive, sandbox, and trust-folder options are available.
- `.reviews/IP-06D/round_10_integrity_pre_invocation.json` — Record the final R10 candidate/input hashes, repository and subprocess working-directory identity, snapshot/input permissions, cache/alternate exclusion, prompt hash, CLI configuration, and unchanged attempt 10/40 readiness immediately before invocation.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the final R10 invocation gate path and require a passing result before Copilot starts.
- `CHANGELOG.md` — Record R10 snapshot, Copilot configuration, and pre-invocation integrity artifacts, including this changelog entry.
- `.reviews/IP-06D/round_10_prompt_revision_01.md`, `round_10_review_input_manifest_revision_02.json`, and `round_10_review_input_manifest_revision_01_supersession_note.json` — Preserve the superseded pre-invocation prompt and input-manifest hash/count. Revision 01 was superseded before invocation while final status copies were synchronized; the note states that its full manifest body was not retained and that no Copilot invocation used it.
- `CHANGELOG.md` — Record the preserved R10 preflight revisions and their supersession status, including this changelog entry.
- `.reviews/IP-06D/round_10_prompt_revision_02.md` through `round_10_prompt_revision_06.md`, `round_10_review_input_manifest_revision_02.json` through `round_10_review_input_manifest_revision_05.json`, and the final `round_10_prompt.md`/`round_10_review_input_manifest.json` — Preserve the synchronized pre-invocation prompt/input-manifest revisions and identify the current pair for the final R10 integrity gate.
- `CHANGELOG.md` — Record the final R10 prompt and input-manifest revision pair, including this changelog entry.
- `.reviews/IP-06D/round_10_review.md`, `round_10_stderr.log`, and `round_10_exit_status.txt` — Preserve Copilot R10's complete full-step report, organization-policy diagnostic, and exit status 0; the report ends in one `VERDICT: PASS`.
- `.reviews/IP-06D/round_10_integrity_pre_invocation.json` and `round_10_integrity_after.json` — Record the passing final preflight and post-review identity/hash checks for 85 candidate files and 656 review inputs, unchanged repository state, exact Copilot configuration, and sole final verdict.
- `.reviews/IP-06D/round_10_assessment.md` — Validate the R10 PASS, assess R07/R09 findings and historical dispositions, record the limited sandbox-denied host-absolute R27 report attempt, and accept the IP-06D gate.
- `.reviews/IP-06D/round_10_post_review_cleanup.json` — Record removal of the review-generated ignored `.ruff_cache` and confirm candidate/input hashes and tracked snapshot status remain unchanged.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the justified IP-06D R10 PASS at 10/40, independent validation results, post-review integrity, and the combined integration review as the next authorized activity at 0/20.
- `CHANGELOG.md` — Record R10's review, integrity, assessment, cleanup, and progress updates, including this changelog entry.
- `CHANGELOG.md` — Record IP-06D R08 snapshot preparation and this changelog entry.
- `.reviews/IP-06D/round_07_review.md`, `round_07_stderr.log`, `round_07_exit_status.txt`, and `round_07_assessment.md` — Preserve IP-06D R07's FAIL report and assessment. Copilot used `mai-code-2-flash`, `max`, `--allow-all`, `--sandbox`, and `--trust-folder`; assessment validates two recovery defects before remediation.
- `.reviews/IP-06D/round_07_f01_probe.log` and `round_07_f02_probe.log` — Preserve independent reproductions of lost recovery evidence lineage on late drift and acceptance of a non-string checkpoint attempt ID.
- `.reviews/EXECUTION_STATE.md` — Record R07 FAIL at attempt 7/40, validated findings, integrity and verification evidence, and the R08 remediation/review gate.
- `docs/PROJECT_CONTEXT.md` — Update the active IP-06C/D/E checkpoint with R07 findings and the R08 next action; record the required Copilot parameters and longer wait.
- `CHANGELOG.md` — Record the R07 result and progress-tracker updates, including this changelog entry.

## 2026-12-11

- `.reviews/IP-06D/round_07_prompt.md`, `round_07_candidate_manifest.json`, `round_07_review_input_manifest.json`, and `round_07_snapshot_build_summary.json` — Prepare the IP-06D R07 full-step revalidation on the shared two-file candidate, with complete prior IP-06D history, R27 pass evidence, current progress copies, and 605 hash-listed read-only inputs.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06D R07 pre-invocation candidate, input, prompt hashes, exact Copilot settings, and unchanged 7/40 next-attempt count.
- `CHANGELOG.md` — Record IP-06D R07 preparation and this changelog entry.
- `.reviews/IP-06C/round_27_prompt.md`, `round_27_review.md`, `round_27_stderr.log`, `round_27_exit_status.txt`, and `round_27_assessment.md` — Preserve the fresh IP-06C R27 full-step revalidation; Copilot used `mai-code-2-flash`, `max`, `--allow-all`, and `--sandbox`, returned PASS with no genuine in-scope findings, and closed R26-F01.
- `.reviews/IP-06C/round_27_integrity_pre_invocation.json` and `round_27_integrity_after.json` — Record matching hashes for all 85 candidate files and 597 review inputs, candidate branch/HEAD/status, actual working directory and Git top-level, CLI configuration, and post-review cache cleanup.
- `.reviews/EXECUTION_STATE.md` — Record IP-06C R27 PASS at 27/40, the assessment and verification limits, and IP-06D R07 as the next held-step revalidation gate.
- `docs/PROJECT_CONTEXT.md` — Update the active integration checkpoint with IP-06C R27 PASS, preserve the pending IP-06D R07 gate, and mark older integration holds as superseded by current authorization.
- `CHANGELOG.md` — Record the IP-06C R27 review and progress-tracker updates, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_self_review_20261211.md` — Record SR-03, its reproduction, historical comparison, bounded retry remediation, and full self-review result.
- `.reviews/IP-06C-D-E_integration/round_01_revision_05_self_review_tests.log` and `round_01_revision_05_self_review_exit_status.txt` — Preserve the complete six-suite run (390 tests passed in 1404.202 seconds; exit 0).
- `.reviews/EXECUTION_STATE.md` — Record completed SR-03 self-review and validation, with IP-06C R27 next and IP-06D R07 gated on IP-06C PASS.
- `docs/PROJECT_CONTEXT.md` — Update current status with the 390-test revision-05 validation and R27 preparation.
- `CHANGELOG.md` — Record the SR-03 self-review and complete regression run, including this changelog entry.
- `peach/runner.py` — Retry a guarded decision commit once only for a directly wrapped plan-source race, preserving source-linked handling for substantive drift and ordinary handling for unrelated stale decisions.
- `tests/test_runner_stages.py` — Add regressions for presentation-only evaluation, review, and acceptance commit races, unrelated stale decisions, and repeated source instability.
- `.reviews/EXECUTION_STATE.md` — Record the R26-F01 remediation, focused/static checks, and pending six-suite validation.
- `docs/PROJECT_CONTEXT.md` — Update the remediation and validation checkpoint before the adjacent regression run.
- `CHANGELOG.md` — Record the R26-F01 remediation and focused validation, including this changelog entry.
- `.reviews/IP-06C/round_26_review.md`, `round_26_stderr.log`, `round_26_exit_status.txt`, and `round_26_integrity_pre_invocation.json` — Preserve the full IP-06C R26 Copilot attempt using the Owner-approved candidate-contained inputs and required model, reasoning, permission, and sandbox settings.
- `.reviews/IP-06C/round_26_integrity_after.json` and `round_26_f01_probe.log` — Record unchanged candidate/review-input integrity, cache cleanup, and the independently reproduced presentation-only commit drift.
- `.reviews/IP-06C/round_26_assessment.md` — Assess the FAIL verdict and classify R26-F01 as a valid latent commit-time presentation-drift defect requiring remediation.
- `.reviews/EXECUTION_STATE.md` — Record R26 consumed at 26/40, the validated finding, and the R27 remediation gate.
- `docs/PROJECT_CONTEXT.md` — Update the active review checkpoint after the R26 FAIL result.
- `CHANGELOG.md` — Record the R26 result and assessment artifacts, including this changelog entry.
- `.reviews/IP-06C/round_26_prompt.md` and `.reviews/IP-06C/round_26_integrity_pre_invocation.json` — Prepare IP-06C attempt 26/40 with the Owner-approved candidate-contained review inputs, sandbox enabled, exact required Copilot configuration, and verified candidate/input manifests.
- `.reviews/EXECUTION_STATE.md` — Record the Owner-approved sandbox path and the start of IP-06C R26 at 26/40, preserving the longer wait requested for the six-suite review run.
- `docs/PROJECT_CONTEXT.md` — Update the current review checkpoint with the approved input path, required Copilot settings, and R26 pre-invocation integrity gate.
- `CHANGELOG.md` — Record the R26 launch checkpoint, including this changelog entry.
- `peach/runner.py` — Preserve source-linked plan-drift handling when evaluation publication detects stale plan state after checks, retaining the existing check evidence in the checkpoint.
- `tests/test_runner_stages.py` — Add deterministic coverage for plan drift between successful checks and evaluation recording.
- `.reviews/EXECUTION_STATE.md` — Record integration self-review finding SR-01, remediation, pending six-suite validation, and IP-06C/IP-06D revalidation gates without consuming independent review attempts.
- `docs/PROJECT_CONTEXT.md` — Update the authorized integration checkpoint with SR-01 remediation and the affected-step revalidation status.
- `CHANGELOG.md` — Record the SR-01 fix and its tracking updates, including this changelog entry.
- `.reviews/EXECUTION_STATE.md` — Record the baseline six-suite result, revised snapshot manifest and hash, focused/static checks, and the pending revised-candidate regression run.
- `docs/PROJECT_CONTEXT.md` — Distinguish the passing pre-fix baseline run from the pending revised-candidate suite.
- `CHANGELOG.md` — Record the baseline-to-revision-02 validation checkpoint, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_self_review_20261211.md` — Complete the combined cross-step source and finding-history self-review, record the SR-01 remediation and 383-test result, and identify IP-06C/IP-06D revalidation gates.
- `.reviews/IP-06C-D-E_integration/round_01_candidate_manifest_revision_02.json` and `round_01_revision_02_snapshot_build_summary.json` — Bind the 85-file revised candidate snapshot and unchanged 557 authorization-time inputs to exact hashes.
- `.reviews/IP-06C-D-E_integration/round_01_revision_02_self_review_tests.log` — Preserve the full revised-candidate six-suite output (383 tests passed).
- `.reviews/EXECUTION_STATE.md` — Record the completed revised-candidate gate and IP-06C R24/IP-06D R07 revalidation checkpoint without consuming attempts.
- `docs/PROJECT_CONTEXT.md` — Update the self-review and test results, affected-step revalidation status, and current integration attempt count.
- `CHANGELOG.md` — Record the complete self-review and revised-candidate validation artifacts, including this changelog entry.
- `.reviews/IP-06C/round_24_prompt.md` and `round_24_integrity_pre_invocation.json` — Prepare the full-step R24 revalidation prompt and exact candidate/input integrity record.
- `.reviews/EXECUTION_STATE.md` — Record IP-06C revalidation attempt 24/40 starting, with IP-06D R07 and integration R01 still pending.
- `docs/PROJECT_CONTEXT.md` — Mark IP-06C R24 as the active revalidation review.
- `CHANGELOG.md` — Record the IP-06C R24 review start, including this changelog entry.
- `.reviews/IP-06C/round_24_review.md`, `round_24_stderr.log`, `round_24_exit_status.txt`, `round_24_integrity_pre_invocation.json`, `round_24_integrity_after.json`, and `round_24_assessment.md` — Preserve the consumed CLI setup failure, zero-byte report, unchanged candidate/input integrity, and no-verdict assessment.
- `.reviews/EXECUTION_STATE.md` — Record R24 as consumed without a verdict and set IP-06C R25 next; retain IP-06D R07 and integration R01 gates.
- `docs/PROJECT_CONTEXT.md` — Update the revalidation status after the R24 session-construction failure.
- `CHANGELOG.md` — Record the consumed R24 setup failure and next review round, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/snapshot_round_01_revision_03`, `round_01_candidate_manifest_revision_03.json`, `round_01_review_input_manifest_revision_02.json`, and `round_01_revision_03_snapshot_build_summary.json` — Prepare the read-only 85-file candidate and 566-file review-input package, preserving the seven R24 setup-failure records and frozen current-state copies; verify exact manifest hashes and no shared Git object alternates.
- `.reviews/IP-06C/round_25_prompt.md` — Prepare the full IP-06C revalidation prompt for attempt 25/40, explain R24's pre-session setup failure, bind the revision-03 candidate and review-input manifests, and require fresh independent full-step review.
- `.reviews/EXECUTION_STATE.md` — Mark IP-06C R25 as the active revalidation preparation after consumed R24, preserving the IP-06D R07, IP-06E R22, and integration R01 gates.
- `docs/PROJECT_CONTEXT.md` — Update the current revalidation checkpoint and revision-03 isolated snapshot details.
- `CHANGELOG.md` — Record the revision-03 review package and R25 preparation, including this changelog entry.
- `.reviews/IP-06C/round_25_integrity_pre_invocation.json` — Record the final R25 gate: 85 candidate files and 566 review inputs match their manifests, candidate content matches revision 02, the snapshot is isolated/read-only for candidate files, required Copilot CLI 1.0.124 flags are available, and prompt/output paths are bound.
- `.reviews/EXECUTION_STATE.md` — Record that the IP-06C R25 (25/40) invocation is starting after the successful final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Mark R25 as starting and summarize the passed pre-invocation checks.
- `CHANGELOG.md` — Record the IP-06C R25 launch checkpoint and its pre-invocation integrity artifact, including this changelog entry.
- `.reviews/IP-06C/round_25_review.md`, `round_25_stderr.log`, and `round_25_exit_status.txt` — Preserve Copilot's incomplete R25 transcript, sandbox path denial, focused-check progress, stalled adjacent-suite command, cancellation, and exit status 130 without altering the captured report.
- `.reviews/IP-06C/round_25_assessment.md` — Classify R25 as an incomplete consumed attempt with no verdict; record the sandbox limitation and the unverified handover-drift lead for self-review.
- `.reviews/IP-06C/round_25_integrity_after.json` — Verify all 85 candidate and 566 review-input hashes and snapshot Git state remained unchanged, record the no-verdict outcome, and document removal of Copilot-generated ignored caches.
- `.reviews/EXECUTION_STATE.md` — Record R25 consumed at 25/40, its incomplete result, pending sandbox access resolution, and the unverified handover-drift lead; preserve IP-06D R07, IP-06E R22, and integration R01 gates.
- `docs/PROJECT_CONTEXT.md` — Update the current review checkpoint with R25's incomplete outcome, sandbox issue, unverified lead, and the Owner's request to wait longer on the next adjacent-suite run.
- `CHANGELOG.md` — Record the R25 assessment and post-run integrity result, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_revision_04_self_review_tests.log` and `round_01_revision_04_self_review_exit_status.txt` — Preserve the updated candidate's six-suite result: 385 tests passed in 1394.713 seconds with exit status 0.
- `.reviews/IP-06C-D-E_integration/round_01_self_review_20261211.md` and `.reviews/IP-06C/round_25_assessment.md` — Record SR-02's verified remediation, complete 385-test/static-check results, and the still-incomplete independent R25 verdict.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Update validation results and retain IP-06C R26/IP-06D R07 as required gates, with R25's sandbox blocker and the Owner's longer-wait instruction.
- `CHANGELOG.md` — Record the SR-02 full validation result and progress-tracker updates, including this changelog entry.
- `.reviews/IP-06C-D-E_integration/round_01_sr02_pre_fix_probe.log` and `round_01_self_review_20261211.md` — Preserve the reproducible handover-commit plan-drift result, classify SR-02 as valid and in scope, compare prior findings/controls, and record the transition-bound remediation and pending full validation.
- `.reviews/IP-06C/round_25_assessment.md` — Update the incomplete-attempt assessment with the independently verified SR-02 remediation and eight passing focused regressions, while retaining the missing verdict and sandbox blocker.
- `peach/runner.py` — Verify the confirmed plan source under a lock at the handover audit event's SQLite commit boundary; retain a bounded presentation-only retry and fail closed on repeated source change.
- `tests/test_runner_stages.py` — Add deterministic regressions for substantive plan drift immediately before handover commit and the presentation-only retry; preserve existing handover and SR-01 controls.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record SR-02 remediation, focused test results, pending six-suite/static checks, IP-06C R26/IP-06D R07 gates, and the R25 sandbox blocker.
- `CHANGELOG.md` — Record the SR-02 self-review finding, code/test changes, and pending full candidate validation, including this changelog entry.

- `.reviews/EXECUTION_STATE.md` — Record the Owner-authorized IP-06C/D/E integration scope, verified base HEAD, 0/20 attempts, the exact 85-file/557-input snapshot manifests and hashes, pending self-review, and the explicit legacy-template versus active-workflow classification; preserve earlier authorization statements as historical.
- `docs/PROJECT_CONTEXT.md` — Supersede the historical integration hold with the current authorized snapshot checkpoint, while retaining the IP-07A and V-11 boundaries.
- `CHANGELOG.md` — Record the integration authorization and snapshot checkpoint, and this changelog entry.

- `docs/PROJECT_CONTEXT.md` — Correct the IP-06E handoff to R21 remediation complete and R22 next, preserving the distinction between prior validation findings and product-run evidence.
- `.reviews/IP-06E/round_22_prompt_revision_01.md` — Prepare the full-step R22 prompt with the complete prior finding history, R21 remediation checks, exact output paths, and explicit comparison of earlier candidate presence, prior validation, and product-run evidence.
- `.reviews/IP-06E/round_22_revision_01_candidate_paths.json`, `round_22_revision_01_review_input_paths.json`, and `snapshot_round_22_revision_01` — Prepare an isolated 84-candidate snapshot and carry forward prior review evidence, including R21.
- `.reviews/IP-06E/round_22_integrity_pre_invocation_revision_01.json` — Preserve the preliminary R22 gate before progress-document synchronization.
- `.reviews/IP-06E/round_22_integrity_pre_invocation_revision_02.json` — Pass the refreshed R22 gate after wildcard-aware path checks: 84 candidate files, 269 review inputs, matching hashes/repository identity, no caches, and the excluded user file unchanged and absent.
- `.reviews/IP-06E/round_22_integrity_pre_invocation_revision_03.json` — Recheck the synchronized execution-state/changelog snapshot before the authorized R22 invocation.
- `.reviews/IP-06E/round_22_integrity_preflight_failure_01.json` and `round_22_integrity_preflight_assessment_01.md` — Preserve the unconsumed local gate failure caused by mistaking a historical wildcard for a concrete file path.
- `.reviews/IP-06E/round_22_prompt_revision_02.md`, revision-02 path manifests, and `snapshot_round_22_revision_02` — Carry the preflight failure into a fresh snapshot and use glob-aware path validation before invocation.
- `.reviews/EXECUTION_STATE.md` — Record the R22 preflight false positive, successful revision-02 gate, unchanged attempt count, and final recheck before invocation.
- `CHANGELOG.md` — Record R22 preparation and this changelog entry.

- `.reviews/IP-06E/round_22_review.md`, `round_22_stderr.log`, and `round_22_exit_status.txt` — Preserve the complete Copilot report unchanged with one final `VERDICT: PASS` and exit status 0.
- `.reviews/IP-06E/round_22_assessment.md` — Validate the PASS, verify R21 and earlier review regressions, distinguish prior-validation identification from product-run evidence, and document the execution-observability limitation.
- `.reviews/IP-06E/round_22_integrity_after.json` and `round_22_report_protocol_reassessment.json` — Record unchanged candidate/input hashes, repository identity, excluded-user-file integrity, snapshot-only caches, and corrected nine-section protocol validation.
- `.reviews/IP-06E/round_22_post_verdict_status_update_integrity.json` — Verify that after PASS only `CHANGELOG.md` and `docs/PROJECT_CONTEXT.md` changed; implementation and test files remain identical to the reviewed candidate.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R22 PASS at 22/30 attempts, the passing 382-test adjacent suite, and that IP-07A/integration remain unauthorized.
- `CHANGELOG.md` — Record the R22 independent review and this changelog entry.


- `.reviews/IP-06E/round_21_review.md`, `round_21_stderr.log`, and `round_21_exit_status.txt` — Preserve the R21 Copilot report unchanged with one final `VERDICT: FAIL` and CLI exit status 0.
- `.reviews/IP-06E/round_21_assessment.md` — Validate three reproducible findings, classify the mixed run-start and qualification gaps as R13/R17 residuals, and compare lifecycle error leakage with R15/R18 boundaries before remediation.
- `.reviews/IP-06E/round_21_report_protocol_validation.json` and `round_21_integrity_after.json` — Record the nine-section/final-verdict check, unchanged 84 candidate hashes and 251 review-input hashes, matching source/snapshot identity, unchanged excluded user document, and snapshot-only review caches.
- `peach/state.py` — Share strict parsing of every run-start reference between completion and report replay; reject multiple plan bindings while retaining readable non-binding references.
- `peach/report.py` — Replay one canonical plan binding alongside readable non-binding metadata and normalize malformed lifecycle state during report sealing and loading.
- `peach/decisions.py` — Require cumulative qualification status to be exactly `True` and its verifier ID to match the retained attestation.
- `tests/test_workflow.py` — Add regressions for mixed, duplicate, malformed run-start references; malformed cumulative qualification records; and report API lifecycle-error normalization.
- `tests/test_step_acceptance.py` — Give the test-only cumulative qualification fixture an explicit positive status to match the persisted replay contract.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R21 findings, historical comparison, 382 passing adjacent tests, and R22 as next; keep IP-07A/integration unauthorized.
- `CHANGELOG.md` — Record the R21 assessment, remediation, regressions, validation, and this changelog entry.

- `peach/decisions.py` — Reject reused receipt/workflow attempt IDs during persisted cumulative replay, bind review events to exact envelope attempts, and replay terminal history structurally without live authority in public report paths.
- `peach/report.py` — Pass the complete retained attempt index into step and final receipt validation and require exact review-event attempt ownership.
- `peach/runner.py` — Require exact review-event attempt binding in live history checks and persist the envelope attempt on new review events.
- `tests/test_workflow.py` — Add R20 regression coverage for step/final receipt-attempt collisions, missing review attempt IDs, and evaluations after final acceptance.
- `tests/test_runner_stages.py` — Change the synthetic NULL-attempt replay case to require rejection; round-01 source evidence shows review writes already persisted the envelope attempt, so the old NULL fixture was not a genuine legacy format.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R20 remediation, the historical regression comparison, and the passing 376-test adjacent suite; keep R21 as the next independent review.
- `.reviews/IP-06E/round_21_integrity_preflight_failure_01.json` and `round_21_integrity_preflight_assessment_01.md` — Preserve the initial R21 local gate failure because the prompt omitted exact output filenames; Copilot was not invoked and no attempt was consumed.
- `.reviews/IP-06E/round_21_integrity_preflight_failure_02.json` and `round_21_integrity_preflight_assessment_02.md` — Preserve the local checker false negative caused by a line-wrapped required phrase; Copilot was not invoked and no attempt was consumed.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R21 preflight failure, its completed checks, unconsumed attempt count, and revision-02 recovery action.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the revision-02 checker false negative, checks not yet run, unconsumed attempt count, and revision-03 recovery action.
- `CHANGELOG.md` — Record the R20 remediation and this changelog entry.

- `.reviews/WORKFLOW.md` — Record the Owner-authorized IP-06E review limit of 30 total attempts, preserving rounds 01–20 and resuming at round 21.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Resume IP-06E under the new authorization and require historical-finding regression review before R21.
- `CHANGELOG.md` — Record the IP-06E authorization update and this changelog entry.

- `.reviews/IP-06E/round_20_review.md`, `round_20_stderr.log`, and `round_20_exit_status.txt` — Preserve the final Copilot report unchanged, with one `VERDICT: FAIL`, exit status 0, and the organizational MCP-disabled notice.
- `.reviews/IP-06E/round_20_integrity_after.json` — Record unchanged candidate/input hashes and repository identity, unchanged user-file hash, and four snapshot-only Ruff cache files.
- `.reviews/IP-06E/round_20_report_protocol_validation.json` — Validate the nine sections and final verdict and record extensive prohibited progress narration before the structured report.
- `.reviews/IP-06E/round_20_assessment.md` — Independently reproduce and classify all three R20 findings, compare historical evidence and R18 counter-evidence, record product-run limits, and stop at the exhausted 20/20 review limit.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Mark IP-06E unqualified, record R20 FAIL and unresolved findings, and prohibit IP-07A/integration until new Owner authorization.
- `CHANGELOG.md` — Record the final IP-06E review result and this changelog update.

- `.reviews/IP-06E/round_20_integrity_preflight_assessment_revision_03.md` and `round_20_integrity_pre_invocation_revision_04.json` — Preserve the third local R20 gate failure: a checker treated the future output glob as a required existing file; Copilot remained uninvoked.
- `.reviews/IP-06E/round_20_prompt_revision_04.md`, `round_20_revision_04_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_20_revision_04` — Carry all three R20 preflight failures and assessments into a fresh 84-candidate/233-input snapshot.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record three unconsumed preflight failures, the 19/20 attempt count, and current R20 prompt/snapshot/gate paths.
- `CHANGELOG.md` — Restore the dated changelog heading and record the R20 output-path preflight correction.

- `.reviews/IP-06E/round_20_integrity_preflight_assessment_revision_02.md` and `round_20_integrity_pre_invocation_revision_03.json` — Preserve the second local R20 gate failure: an over-escaped version regex; no Copilot invocation or attempt consumption occurred.
- `.reviews/IP-06E/round_20_prompt_revision_03.md`, `round_20_revision_03_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_20_revision_03` — Carry both R20 checker failures and assessments into a fresh 84-candidate/229-input snapshot.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record two unconsumed R20 preflight failures, the 19/20 attempt count, and the final prompt/snapshot/gate path.
- `CHANGELOG.md` — Record the synchronized R20 preflight correction and this changelog update.

- `.reviews/IP-06E/round_20_integrity_pre_invocation_revision_03.json` — Record the final synchronized 84-candidate/224-input integrity gate before the sole remaining invocation.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the final R20 pre-invocation gate path and require it to pass before invoking Copilot.
- `CHANGELOG.md` — Record the final R20 pre-invocation checkpoint and this changelog update.

- `.reviews/IP-06E/round_20_integrity_preflight_assessment.md` and `round_20_integrity_pre_invocation.json` — Preserve the local R20 preflight failure caused solely by parsing the CLI version output as a bare number; Copilot was not invoked and the attempt count remains 19/20.
- `.reviews/IP-06E/round_20_prompt_revision_02.md`, `round_20_revision_02_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_20_revision_02` — Carry the preflight correction forward into a fresh 84-candidate/224-input R20 snapshot.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R20 preflight failure, unchanged attempt count, corrected prompt, and revised snapshot.
- `CHANGELOG.md` — Record the R20 preflight correction and this changelog update.

- `.reviews/IP-06E/round_20_prompt.md` — Prepare the final authorized full-step review, explicitly cover R19 setup failure and corrected integrity evidence, require all nine report sections, and direct execution/output to the isolated snapshot.
- `.reviews/IP-06E/round_20_candidate_paths.json`, `.reviews/IP-06E/round_20_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_20` — Prepare 84 candidate files and 220 review inputs, including all R19 setup/reassessment evidence and verified historical source copies.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R19 at 19/20 and R20's isolated snapshot, attempt limit, and pending integrity gate.
- `CHANGELOG.md` — Record R20 preparation and this changelog update.

- `.reviews/IP-06E/round_19_integrity_reconciliation_revision_02.json` and `round_19_assessment_reassessment_revision_02.md` — Correct a false process-presence result caused by the prior `pgrep -af` check matching its own inline command; exact process-name inspection finds no Copilot process and the consolidated integrity gate passes.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Point the current IP-06E checkpoint to the corrected R19 reconciliation.
- `CHANGELOG.md` — Record the R19 reconciliation correction and this changelog update.

- `.reviews/IP-06E/round_19_invocation_rejection.md`, `round_19_stderr.log`, `round_19_exit_status.txt`, `round_19_review.md`, and `round_19_report_protocol_validation.json` — Preserve the automatic-approval rejection before Copilot process launch; no report content or verdict was produced.
- `.reviews/IP-06E/round_19_integrity_reconciliation.json` and `round_19_assessment_reassessment.md` — Correct the false-negative post-check by comparing snapshot-only historical files in place and recomputing the complete repository identity; confirm candidate, review-input, snapshot inventory, and excluded-user-file integrity.
- `.reviews/EXECUTION_STATE.md` — Record R19 as consumed setup failure at 19/20 and R20 as the final authorized attempt, using the isolated snapshot directory.
- `docs/PROJECT_CONTEXT.md` — Update the IP-06E handoff with the corrected R19 integrity result and R20 cwd/output constraint.
- `CHANGELOG.md` — Record the R19 setup failure assessment and this changelog update.

- `.reviews/IP-06E/round_19_prompt_revision_02.md` — Add the explicit nine-section report contract required by the active workflow and document why the initial preflight was preserved without invoking Copilot.
- `.reviews/IP-06E/round_19_revision_02_candidate_paths.json`, `.reviews/IP-06E/round_19_revision_02_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_19_revision_02` — Prepare a fresh 84-file candidate and 204 review inputs, including the failed preflight record and assessment, with caches and the unrelated user document excluded.
- `.reviews/EXECUTION_STATE.md` — Record the corrected R19 prompt/snapshot and the pending revision-02 integrity gate at 18/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update the handoff to the corrected R19 prompt/snapshot and pending gate.
- `CHANGELOG.md` — Record R19 revision 02 preparation and this changelog update.

- `.reviews/IP-06E/round_19_integrity_preflight_assessment.md` — Assess the failed R19 prompt-section gate, confirm no Copilot invocation or attempt consumption, and require a uniquely named corrected prompt/snapshot.
- `.reviews/IP-06E/round_19_integrity_pre_invocation_final.json` — Preserve the initial failed gate record; candidate/input, repository, cache, user-file, historical-hash, and CLI checks passed, but the required-report-section prompt check did not.
- `.reviews/EXECUTION_STATE.md` — Record the preflight failure, unchanged 18/20 count, and corrected-prompt recovery action.
- `docs/PROJECT_CONTEXT.md` — Record the R19 prompt-section gate failure and that Copilot was not invoked.
- `CHANGELOG.md` — Record the failed R19 preflight and this progress update.

- `.reviews/IP-06E/round_19_prompt.md` — Prepare the fresh full-step R19 review, carry forward R18's four findings and historical evidence, correct stale remediation descriptions, and require verification of the retained-context privacy boundary.
- `.reviews/IP-06E/round_19_candidate_paths.json`, `.reviews/IP-06E/round_19_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_19` — Prepare the 84-file candidate and 200 review inputs, carry forward 11 historical source files matching verified R18 hashes, and exclude caches and the unrelated user document.
- `.reviews/EXECUTION_STATE.md` — Record R19 prompt/snapshot preparation at 18/20 attempts and the pending final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Update the IP-06E handoff with the R19 snapshot counts and pending integrity gate.
- `CHANGELOG.md` — Record R19 preparation and this changelog update.

- `peach/state.py` — Reject malformed, duplicate-key, nonstandard, deeply nested, and non-reference-list audit evidence with a lifecycle-domain error.
- `peach/report.py` — Normalize malformed retained audit history to `FinalReportError` during public report loading.
- `peach/checks.py` — Validate persisted receipt attempts against retained command/environment identity; fail closed on v2 receipts, omit raw environment values and command arguments from context, and normalize artifact-read failures.
- `peach/decisions.py` — Reconstruct cumulative per-check attempt IDs from retained receipt evidence without conflating Runner check-stage IDs; bind persisted authority envelopes to exact evaluation claims and rows.
- `tests/test_workflow.py` — Cover corrupt audit JSON, unreferenced cumulative attempts, receipt/context mismatch, old receipt rejection, and arbitrary human/criterion attestation bytes.
- `tests/test_check_receipts.py` — Verify a real execution receipt replays offline and that retained context does not contain raw environment values or command arguments.
- `tests/test_step_acceptance.py` — Retain canonical execution-context records in synthetic receipt fixtures.
- `.reviews/IP-06E/round_18_assessment.md` and `.reviews/IP-06E/round_18_report_protocol_reassessment.json` — Preserve the four-finding assessment and correct false protocol flags before remediation.
- `.reviews/EXECUTION_STATE.md` — Record R18 history, remediation/self-review, clean 372-test adjacent run, remaining attempts, and R19 handoff.
- `docs/PROJECT_CONTEXT.md` — Replace the stale R17 checkpoint with R18 assessment and remediation status, occurrence limits, and R19 as next.
- `CHANGELOG.md` — Record R18 remediation and this progress update.

- `peach/checks.py` — Add offline validation of persisted standard check receipts against the confirmed check, candidate seal, evaluation and attempt bindings, output manifest, retained outputs, and passing status.
- `peach/decisions.py` — Revalidate plan-required criterion decisions and human approvals on public report load; bind cumulative receipt digests to retained successful-check event evidence while preserving the live authority path.
- `peach/report.py` — Replay accepted lifecycle actor identity against the saved runner policy and invoke durable acceptance-gate and cumulative-receipt validation for every accepted step.
- `tests/test_workflow.py` — Cover coordinated and individual actor substitution, omitted criteria/approvals, receipts absent from successful check events, and rejection of nonstandard receipt formats.
- `tests/test_step_acceptance.py` — Emit canonical standard receipt fixtures for synthetic acceptance flows.
- `tests/test_runner_stages.py` — Bind synthetic check fixtures to the current plan after presentation-only plan updates and retain canonical receipt evidence.
- `.reviews/EXECUTION_STATE.md` — Record R17 remediation, self-review, corrected regression results, evidence limitations, and R18 as the next attempt at 17/20.
- `docs/PROJECT_CONTEXT.md` — Update the IP-06E handoff with R17 remediation status, validation evidence, and the remaining review limit.
- `CHANGELOG.md` — Record per-file R17 remediation and progress updates.
- `.reviews/IP-06E/round_18_prompt.md` — Prepare the fresh full-step review prompt at attempt 18/20, include R17 findings and historical evidence boundaries, correct the nonexistent R16 artifact reference, and require every report section.
- `.reviews/IP-06E/round_18_candidate_paths.json`, `.reviews/IP-06E/round_18_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_18` — Prepare an isolated 84-file candidate and 190 review inputs, carrying forward 11 historical sources whose hashes match the verified R17 snapshot.
- `.reviews/EXECUTION_STATE.md` — Record R18 snapshot preparation and the pending final integrity gate at 17/20 consumed attempts.
- `docs/PROJECT_CONTEXT.md` — Update the next action to R18 final integrity verification and invocation.
- `CHANGELOG.md` — Record R18 prompt/snapshot preparation and this changelog update.
- `.reviews/IP-06E/round_17_assessment.md` — Independently reproduce and classify all three R17 findings, compare them with R12/R16 and the pre-R16-review snapshot, and record that product-run occurrence remains unknown before remediation.
- `.reviews/IP-06E/round_17_report_protocol_reassessment.json` — Correct the original protocol record's missing trace/deviation fields, document the omitted Optional recommendations section, and flag the prompt's nonexistent R16 diagnostic reference.
- `.reviews/EXECUTION_STATE.md` — Record the R17 FAIL assessment at 17/20 attempts and the active root-cause remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status to R17 assessment and remediation.
- `CHANGELOG.md` — Record the R17 assessment checkpoint and this changelog update.
- `.reviews/IP-06E/round_17_prompt.md` — Prepare a fresh full-step review with all R16 findings, R12 recurrence evidence, and explicit limits on claims about actual product-run occurrence.
- `.reviews/IP-06E/round_17_candidate_paths.json`, `.reviews/IP-06E/round_17_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_17` — Prepare the 84-file candidate and 175 review inputs, preserving historical evidence from the verified R16 snapshot and excluding the unrelated user document.
- `.reviews/IP-06E/round_17_integrity_preflight_diagnostic.json` — Record preliminary candidate/input hashes, repository identity and snapshot inventory; a corrected prompt-heading assertion and final gate remain pending.
- `.reviews/EXECUTION_STATE.md` — Record R17 prompt/snapshot preparation at the preserved 16/20 attempt count and the pending final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Update the next action to final R17 integrity verification and invocation.
- `CHANGELOG.md` — Record R17 preparation and this changelog update.
- `.reviews/EXECUTION_STATE.md` — Record completed R16 remediation, eight focused passes, 364 adjacent-suite passes, static checks, self-review and preserved 16/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Update the active IP-06E checkpoint and next action to R17 preparation.
- `CHANGELOG.md` — Record the final R16 validation results and this changelog update.
- `peach/decisions.py` — Add shared offline validation for persisted cumulative attestations, qualifications, receipts, attempt sets, plan prefixes and evidence references; reuse it in final-check replay while retaining authority verification.
- `peach/report.py` — Reconstruct public-load accepted history, review provenance/history, policy/evaluation bindings, coder lifecycle, handover and final-check lineage from retained evidence without re-registering transient authorities.
- `tests/test_workflow.py` — Add regressions for lifecycle actor/chronology/handover contradictions, fixture review provenance, unavailable prior-review digests, unauthenticated policy bindings and arbitrary final attestation bytes.
- `.reviews/EXECUTION_STATE.md` — Record R16 remediation, focused test/static results and the pending final adjacent-suite run at 16/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update the R16 handoff to the remediation and current validation checkpoint.
- `CHANGELOG.md` — Record the R16 remediation checkpoint and this changelog update.
- `.reviews/EXECUTION_STATE.md` — Record the R16 FAIL assessment, historical recurrence and product-run evidence limits, active root-cause remediation, and preserved 16/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E checkpoint from R15 preparation to R16 assessment and remediation.
- `CHANGELOG.md` — Record the R16 assessment checkpoint and this changelog update.
- `.reviews/IP-06E/round_16_prompt.md` — Prepare a fresh full-step IP-06E review at attempt 16/20, carry forward R15 findings and counter-evidence, distinguish prior code paths/findings from product-run evidence, and correct R15 report-format issues.
- `.reviews/IP-06E/round_16_candidate_paths.json`, `.reviews/IP-06E/round_16_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_16` — Prepare the 84-file isolated candidate and 164 review inputs, including all R15 review/assessment/integrity/protocol evidence and earlier source/review history while removing caches and excluding the unrelated user document.
- `.reviews/EXECUTION_STATE.md` — Record R16 prompt and snapshot preparation at the preserved 15/20 attempt count, before final integrity/configuration checks and invocation.
- `docs/PROJECT_CONTEXT.md` — Record the R16 prompt/snapshot counts, user-document exclusion, and final pre-invocation gate.
- `CHANGELOG.md` — Record the R16 prompt, snapshot, and progress-tracking update.
- `.reviews/IP-06E/round_15_assessment.md` — Validate R15-F01 and the narrow R15-F03 StateStore error-boundary defect, reject the BOM finding with RFC 8259 counter-evidence, correct the report-loader claim, compare prior findings and code snapshots, and record unknown product-run occurrence.
- `peach/report.py` — Validate canonical run-start binding and exact accepted-step event rows at public load for current and migrated reports, preserving structural-only post-expiry loading without runtime authority registration.
- `peach/state.py` — Convert deep run-start JSON `RecursionError` to the existing lifecycle conflict error.
- `tests/test_workflow.py` — Add regressions for changed current accepted-event evidence, current and migrated cross-run start bindings, and deeply nested run-start JSON; retain valid migration and raw-log-expiry controls.
- `.reviews/EXECUTION_STATE.md` — Record the R15 FAIL assessment, historical comparison and remediation checkpoint at 15/20, with adjacent-suite validation pending.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status to R15 and summarize the assessed findings and active validation gate.
- `CHANGELOG.md` — Record this R15 assessment and remediation checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record complete R15 remediation/self-review, 8 focused tests, 359 passing adjacent tests, static checks, and round 16 as next.
- `docs/PROJECT_CONTEXT.md` — Record the completed R15 validation gate and round 16 handoff.
- `CHANGELOG.md` — Record final R15 validation and this changelog update.
- `.reviews/IP-06E/round_15_prompt.md` — Prepare a fresh full-step IP-06E review that carries the R13 remediation findings, records R14 as a setup-only failure, and directs the previously successful managed session-registration route without changing review criteria.
- `.reviews/IP-06E/round_15_candidate_paths.json`, `.reviews/IP-06E/round_15_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_15` — Prepare the 84-file candidate and 153 review inputs, including all R14 setup-failure artifacts and earlier source/review history while excluding caches and the unrelated user document.
- `.reviews/IP-06E/round_15_integrity_preflight_diagnostic.json` — Preserve the preliminary pre-sync integrity snapshot without replacing it when progress documents were updated.
- `.reviews/IP-06E/round_15_integrity_pre_invocation_final.json` — Record final matching candidate/input hashes, repository state, no-cache scan, user-document exclusion, and required Copilot flags before managed invocation 15.
- `.reviews/EXECUTION_STATE.md` — Record R15 preparation and passed final integrity gate at 14/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Record R15 prompt/snapshot counts and the passed final integrity gate before managed invocation.
- `CHANGELOG.md` — Record the R15 preparation checkpoint and integrity artifacts.
- `.reviews/IP-06E/round_14_review.md`, `.reviews/IP-06E/round_14_stderr.log`, and `.reviews/IP-06E/round_14_exit_status.txt` — Record the empty report, read-only Copilot session-store ownership failure, and exit status 1 before review content was produced.
- `.reviews/IP-06E/round_14_report_protocol_validation.json` and `.reviews/IP-06E/round_14_integrity_after.json` — Confirm no report verdict/findings, unchanged 84 candidate files and 143 inputs, unchanged source/snapshot repository identity, no added cache/files, and unchanged exclusion of the user document.
- `.reviews/IP-06E/round_14_assessment.md` — Classify the attempt as setup-only, compare the exact recurrence with R05 and the successful managed-elevation route in R06, and authorize a fresh R15 attempt without candidate remediation.
- `.reviews/EXECUTION_STATE.md` — Record the consumed R14 setup failure, clean post-invocation integrity, preserved 14/20 count, and R15 managed-elevation handoff.
- `docs/PROJECT_CONTEXT.md` — Replace the pending R14 invocation note with its setup-only outcome and the R15 recovery route.
- `CHANGELOG.md` — Record R14's setup failure, integrity evidence, assessment, and synchronized handoff.
- `.reviews/historical/IP-06E/round_13_before_remediation/peach/state.py`, `.reviews/historical/IP-06E/round_13_before_remediation/peach/report.py`, and `.reviews/historical/IP-06E/round_13_before_remediation/tests/test_workflow.py` — Preserve verified pre-remediation R13 source copies for precise historical comparison.
- `.reviews/IP-06E/round_14_prompt.md` — Prepare a fresh full-step review prompt that verifies R13-F01, R13-F02, and the remediation self-review finding R13-SR01, preserves compatibility requirements, and asks the reviewer to distinguish prior code paths, prior findings, and actual product-run evidence.
- `.reviews/IP-06E/round_14_candidate_paths.json`, `.reviews/IP-06E/round_14_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_14` — Prepare the 84-file isolated candidate and 143 review inputs, including complete R13 review/assessment/integrity evidence and pre-remediation source copies; exclude caches and the unrelated user document.
- `.reviews/IP-06E/round_14_integrity_pre_invocation_final.json` — Record matching candidate/review-input hashes, source/snapshot repository identity, ignored-cache scan, excluded user-document hash, ignored review directory, and availability of required Copilot CLI flags before attempt 14.
- `.reviews/EXECUTION_STATE.md` — Record R14 snapshot preparation and passed final integrity/configuration gate at the preserved 13/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record the R14 prompt/snapshot counts and passed final pre-invocation gate.
- `CHANGELOG.md` — Record R14 preparation, integrity evidence, and the artifact inventory.
- `.reviews/EXECUTION_STATE.md` — Record completed R13 remediation, 355 passing adjacent tests, self-review and validation evidence, baseline formatter comparison, historical occurrence limits, and R14 as the next review at 13/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Replace the stale R13-pending handoff with verified remediation and validation results, preserve product-run evidence limits, and set R14 as the next action.
- `CHANGELOG.md` — Record the final R13 validation checkpoint and synchronize the execution and project-context handoff.
- `.reviews/IP-06E/round_12_prompt.md` — Prepare a fresh full-step review that verifies all R11 remediations, directly checks the R09–R11 public-schema recurrence/root cause, and preserves the product-run evidence limit.
- `.reviews/historical/IP-06E/round_11_before_remediation/peach/report.py`, `.reviews/historical/IP-06E/round_11_before_remediation/peach/state.py`, and `.reviews/historical/IP-06E/round_11_before_remediation/tests/test_workflow.py` — Preserve the exact pre-R11-remediation candidate sources for independent historical comparison.
- `.reviews/EXECUTION_STATE.md` — Record R12 prompt preparation at the preserved 11/20 attempt count and list the pending snapshot/integrity gates.
- `docs/PROJECT_CONTEXT.md` — Record that R11 remediation is complete and R12 preparation is underway.
- `.reviews/IP-06E/round_12_candidate_paths.json`, `.reviews/IP-06E/round_12_review_input_paths.json`, `.reviews/IP-06E/round_12_integrity_pre_invocation_final.json`, and `.reviews/IP-06E/snapshot_round_12` — Prepare and verify the 84-file isolated R12 candidate and 118 review inputs before external review; 11 older historical source copies match the R11 integrity record and are carried forward from its isolated snapshot. Post-review checks confirm all candidate and input hashes unchanged, with only an ignored Ruff cache and Copilot's detailed report added to the snapshot.
- `.reviews/IP-06E/round_12_review.md` — Preserve Copilot CLI stdout, including process narration and the final FAIL summary.
- `.reviews/IP-06E/round_12_detail_report.md` — Preserve the complete structured Copilot report byte-for-byte from the isolated R12 snapshot; it contains four findings and one final FAIL verdict.
- `.reviews/IP-06E/round_12_exit_status.txt` and `.reviews/IP-06E/round_12_stderr.log` — Record exit status 0 and empty stderr.
- `.reviews/IP-06E/round_12_report_protocol_validation.json` — Distinguish the narrated/incomplete stdout transcript from the complete detailed report and record the single final verdict.
- `.reviews/IP-06E/round_12_integrity_after.json` — Record unchanged candidate/review-input hashes and repository state, the excluded unrelated user file, the snapshot Ruff cache, and exact report artifacts.
- `.reviews/IP-06E/round_12_assessment.md` — Validate four public report findings plus the parse-corrupt R11-F03 residual, directly reproduce them in current and R10 code, document the R09 state-source match and product-run evidence limits, and set the root-cause remediation gate before R13.
- `peach/report.py` — Require the authoritative open state and accepted-history replay when publicly sealing a final report; keep a private structural parser for the pre-commit transition and require a durable exact-digest terminal anchor when publicly loading reports.
- `peach/state.py` — Use the structural parser during terminal pre-commit validation and reject malformed JSON in a single referenced `run_started` artifact while preserving readable non-binding evidence.
- `peach/runner.py` — Pass its authoritative state store to the public final-report sealer and preserve distinct reporting for seal failures versus accepted-history replay failures.
- `tests/test_workflow.py` — Separate open-run candidate parsing from public report loading; cover terminal anchoring, malformed and readable non-binding start evidence, and report loading after raw-log expiration.
- `.reviews/EXECUTION_STATE.md` — Record the R12 remediation start, shared-validation boundary, lifecycle behavior, regression coverage, and pending validation.
- `CHANGELOG.md` — Record the R12 root-cause remediation files and validation checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record the first complete workflow-suite result, its one Runner error-class compatibility mismatch, the distinct replay error fix, focused retest results, and pending full rerun.
- `CHANGELOG.md` — Record the self-review follow-up and focused regression results.
- `tests/test_workflow.py` — Correct the raw-expiry test's simulated clock boundary so cleanup and expiry reads run at one consistent mocked time.
- `.reviews/EXECUTION_STATE.md` — Record the corrected 36-test workflow-suite PASS and pending adjacent-suite/self-review gates.
- `CHANGELOG.md` — Record the completed workflow-suite checkpoint and clock-fixture correction.
- `peach/report.py` — Retain shared structured accepted-history replay at public sealing; keep public loading anchored by the durable terminal event so reading a completed report does not require re-registering runtime review authorities or raw logs.
- `.reviews/EXECUTION_STATE.md` — Record the public-load replay experiment, the temporary-authority dependency it exposed, the retained terminal-anchor design, and pending reruns.
- `CHANGELOG.md` — Record the public-load self-review result and final validation boundary.
- `docs/PROJECT_CONTEXT.md` — Clarify that public loading verifies the durable digest anchor and retained structure without replaying runtime authorities.
- `CHANGELOG.md` — Record the project-context correction and current validation boundary.
- `.reviews/EXECUTION_STATE.md` — Record the five focused workflow passes, static validation, and pending combined adjacent-suite command after the load-path experiment was reverted.
- `CHANGELOG.md` — Record the final focused regression checkpoint.
- `peach/report.py` — Require public sealing and loading to use the same ArtifactStore instance owned by the supplied authoritative StateStore.
- `tests/test_workflow.py` — Add a forged unrelated generic run that attempts to anchor a copied report digest; both public report APIs reject the mismatched store.
- `.reviews/EXECUTION_STATE.md` — Record the mismatched-store threat check, focused regression, and the need to rerun the adjacent suite after this guard.
- `CHANGELOG.md` — Record the storage-pairing guard and current validation gate.
- `docs/PROJECT_CONTEXT.md` — Record the mismatched-StateStore threat check, public-load replay experiment outcome, and pending combined rerun.
- `CHANGELOG.md` — Record the current self-review findings and validation state.
- `.reviews/EXECUTION_STATE.md` — Record the final R12 remediation design, 350-test six-suite PASS, self-review conclusion, historical/product-run evidence limits, and R13 handoff at 12/20.
- `CHANGELOG.md` — Record the complete R12 remediation and validation result.
- `docs/PROJECT_CONTEXT.md` — Mark R12 remediation/self-review complete, record 350 passing adjacent tests and historical evidence limits, and set R13 as next.
- `CHANGELOG.md` — Record the updated project context and next review action.
- `.reviews/IP-06E/round_13_prompt.md` — Prepare the fresh full-step review prompt with the exact IP-06E scope, R12 findings/remediation evidence, historical/product-run limits, and focused/adjacent verification commands.
- `.reviews/IP-06E/round_13_candidate_paths.json` and `.reviews/IP-06E/round_13_review_input_paths.json` — Record the 84-file candidate manifest and 130 selected review inputs.
- `.reviews/IP-06E/snapshot_round_13` — Refresh the isolated candidate from the current workspace and R12 snapshot; include the full R12 detail report/assessment/protocol evidence and exclude caches and `docs/PROMPT_METHOD_TEMPLATE`.
- `.reviews/EXECUTION_STATE.md` — Record R13 prompt and snapshot preparation at 12/20 with the final pre-invocation gate pending.
- `docs/PROJECT_CONTEXT.md` — Record R13 snapshot readiness, candidate/input counts, preserved attempt count, and pending final gate.
- `CHANGELOG.md` — Record the R13 review-preparation artifacts and progress checkpoint.
- `.reviews/IP-06E/round_13_integrity_pre_invocation_final.json` — Record the final R13 candidate/review-input hash, repository-state, ignored-cache, unrelated-file, and Copilot-configuration gate before attempt 13.
- `.reviews/EXECUTION_STATE.md` — Record the passed R13 final gate and preserve the 12/20 count before invoking the authorized review.
- `docs/PROJECT_CONTEXT.md` — Record the passed R13 pre-invocation gate and point to its integrity evidence.
- `CHANGELOG.md` — Record the final R13 integrity gate and the synchronized progress records.
- `.reviews/IP-06E/round_13_review.md` — Preserve the complete Copilot stdout report with two findings and one final FAIL verdict; progress narration before the report is recorded as a protocol deviation.
- `.reviews/IP-06E/round_13_exit_status.txt` and `.reviews/IP-06E/round_13_stderr.log` — Record successful CLI exit status 0 and empty stderr.
- `.reviews/IP-06E/round_13_integrity_after.json` and `.reviews/IP-06E/round_13_report_protocol_validation.json` — Record matching post-review candidate/input hashes, repository identity, report verdict protocol, excluded user file, and ignored Ruff cache.
- `.reviews/IP-06E/round_13_assessment.md` — Independently reproduce and classify the report-bearing legacy-migration anchor and duplicate/nonstandard run-start JSON findings; compare R03-F04 and R11-F03, preserve product-run evidence limits, and set the remediation gate before R14.
- `.reviews/EXECUTION_STATE.md` — Record the consumed R13 attempt, assessment, integrity result, protocol deviation, historical comparison, and two-finding remediation gate.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status to R13 FAIL, summarize both independently reproduced findings and historical/product-run limits, and set remediation before R14.
- `CHANGELOG.md` — Record the R13 report, integrity evidence, assessment, and progress updates.
- `.reviews/IP-06E/round_13_assessment.md` — Add the independently reproduced multi-reference run-start bypass found during remediation self-review, compare it with rounds 01–12, and classify it as a pre-existing in-scope defect.
- `peach/state.py` — Begin R13 remediation: bump state schema to version 3 with durable provenance for v1-migrated completions, and strictly reject duplicate JSON keys and nonstandard numeric constants in run-start evidence.
- `peach/report.py` — Prevent a migrated completion from authorizing a report unless the report's accepted-step versions, event types, and evidence exactly match retained audit events.
- `tests/test_workflow.py` — Add legacy report migration rejection/compatibility cases, verify report loading after v2 schema upgrade and raw-log expiry, and reject duplicate-key, NaN, and infinity start evidence while retaining readable non-binding behavior.
- `tests/test_state_store.py` — Update the unsupported-schema regression for schema version 3.
- `.reviews/EXECUTION_STATE.md` — Record the R13 remediation design, eight focused passes, static checks, and the pending multiple-reference fix and adjacent-suite gate.
- `docs/PROJECT_CONTEXT.md` — Summarize the two R13 reviewer findings and the additional self-review finding, preserve historical occurrence limits, and record current remediation progress.
- `CHANGELOG.md` — Record the R13 assessment supplement and initial remediation files/checkpoint.
- `peach/state.py` — Inspect every run-start evidence reference, keep a binding visible when mixed with other evidence, and clarify the missing-report lifecycle error.
- `tests/test_workflow.py` — Add regressions for a plan binding hidden among multiple run-start references and for generic completion with multiple readable non-binding references.
- `.reviews/EXECUTION_STATE.md` — Record the multi-reference fix and its focused/full-suite validation gates.
- `docs/PROJECT_CONTEXT.md` — Record the multi-reference remediation behavior, compatibility control, and pending focused/adjacent validation.
- `CHANGELOG.md` — Record the additional R13 self-review fix and progress checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record all 10 focused regression passes and static validation, with the six-suite adjacent run pending.
- `docs/PROJECT_CONTEXT.md` — Update R13 remediation progress with the focused/static PASS and full adjacent-suite gate.
- `CHANGELOG.md` — Record the updated self-review validation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Clarify the load-path replay experiment outcome and record focused regression/static PASS with the combined suite pending.
- `CHANGELOG.md` — Record the refreshed self-review status and next validation gate.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E R12 remediation status, explain the shared accepted-history validation boundary, preserve lifecycle compatibility and product-run evidence limits, and set the adjacent-suite/R13 handoff.
- `CHANGELOG.md` — Record the refreshed project-context and next-action checkpoint.
- `.reviews/IP-06E/round_12_integrity_preflight_diagnostic.json` — Preserve the preliminary R12 integrity gate before the final progress-document synchronization; the final gate is recorded separately after refreshing candidate and review-input hashes.
- `CHANGELOG.md` — Record R12 review preparation and its integrity artifacts.
- `.reviews/IP-06E/round_11_review.md` — Preserve Copilot's complete IP-06E round 11 report with three findings and one final FAIL verdict.
- `.reviews/IP-06E/round_11_exit_status.txt`, `.reviews/IP-06E/round_11_stderr.log`, `.reviews/IP-06E/round_11_integrity_after.json`, and `.reviews/IP-06E/round_11_report_protocol_validation.json` — Record successful invocation, post-review candidate/review integrity, and report-protocol validation.
- `.reviews/IP-06E/round_11_assessment.md` — Validate the three public report and missing run-start artifact findings, compare them with earlier reviews and the pre-R10 candidate, document the recurring report-schema root cause and no-product-run evidence limit, and authorize bounded remediation before R12.
- `.reviews/EXECUTION_STATE.md` — Record the consumed 11/20 attempt, assessment classifications, historical probe results, report protocol deviation, and remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E status to R11 FAIL and describe the assessment and active remediation without claiming actual product-run occurrence.
- `CHANGELOG.md` — Record the R11 independent review, integrity evidence, assessment, and status updates.
- `.reviews/EXECUTION_STATE.md` — Record the R11 remediation start and regression/compatibility gates after saving the assessment.
- `CHANGELOG.md` — Record the remediation checkpoint before implementation edits.
- `peach/report.py` — Validate candidate-seal artifacts and their workspace/use bindings; parse canonical review envelopes and cross-bind their evaluation/action to each decision; reject limitation values without a provenance source.
- `peach/state.py` — Fail closed when the single immutable `run_started` evidence reference cannot be read during completed-run validation, preserving no-evidence and readable non-binding generic lifecycle behavior.
- `tests/test_workflow.py` — Add regressions for wrong-typed candidate/review artifacts, caller-invented limitations, and a deleted plan-bound run-start artifact.
- `.reviews/EXECUTION_STATE.md` — Record the focused remediation checkpoint and 3-test result with adjacent validation pending.
- `docs/PROJECT_CONTEXT.md` — Update R11 remediation status and preserve the generic-lifecycle and raw-log-expiry regression gates.
- `CHANGELOG.md` — Record the first implementation and focused-test checkpoint.
- `peach/report.py` — Bind decision review and cumulative-attestation digests to retained decision evidence and require a non-empty accepted-decision actor in public report validation.
- `tests/test_workflow.py` — Re-run wrong-type, limitation, missing-start, and full ordered-closure regressions after final binding tightening.
- `.reviews/EXECUTION_STATE.md` — Record completed R11 remediation, the 346-test adjacent run, final focused checks, static validation, and preserved 11/20 count.
- `docs/PROJECT_CONTEXT.md` — Mark R11 remediation complete with the full test/static results and R12 as next.
- `CHANGELOG.md` — Record final R11 remediation self-review and validation evidence.
- `peach/report.py` — Add shared plan-aware closure validation for public report sealing/loading; bind report fields and accepted steps to confirmed plan and sealed records, reconstruct exact source-item closure, and verify referenced structured artifacts.
- `tests/test_workflow.py` — Add regressions for valid-span source changes, forged source identity/order and report bindings, dangling evidence references, and report loading after expired raw-log cleanup.
- `.reviews/EXECUTION_STATE.md` — Record the completed R10 remediation, 343-test adjacent run, static checks, historical evidence limits, preserved 10/20 count, and R11 handoff.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E to show R10 remediation complete and R11 as next, preserving the no-product-run evidence limit.
- `CHANGELOG.md` — Record the R10 remediation and validation files.
- `.reviews/IP-06E/round_11_prompt.md` — Prepare a fresh full-step review prompt for R10's public plan-closure and artifact-reference findings, carrying all previous review history and evidence limits.
- `.reviews/IP-06E/snapshot_round_11` — Prepare an isolated current candidate with 84 candidate files and 105 review inputs, including all R10 artifacts and selected predecessor evidence; exclude caches and the unrelated user document.
- `.reviews/IP-06E/round_11_candidate_paths.json` and `.reviews/IP-06E/round_11_review_input_paths.json` — Record the exact candidate and review-input manifests for the pre-invocation integrity gate.
- `.reviews/EXECUTION_STATE.md` — Record R11 prompt/snapshot preparation and the preserved 10/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record R11 snapshot readiness and the pending final integrity gate.
- `CHANGELOG.md` — Record the R11 review-preparation artifacts and progress updates.
- `.reviews/IP-06E/round_11_integrity_pre_invocation_final.json` — Record the passing final source/snapshot hash, repository-state, cache, user-file, and Copilot-configuration gate before attempt 11.
- `.reviews/EXECUTION_STATE.md` — Record that the R11 pre-invocation integrity gate passed at the preserved 10/20 count.
- `docs/PROJECT_CONTEXT.md` — Update R11 readiness with the passed integrity gate.
- `CHANGELOG.md` — Record the final R11 pre-invocation gate and progress updates.
- `.reviews/IP-06E/round_10_review.md` — Preserve Copilot's complete R10 report with two public report API findings and one final FAIL verdict.
- `.reviews/IP-06E/round_10_assessment.md` — Validate both public report findings, compare them with R04/R09 and historical candidate snapshots, document product-run evidence limits and report-schema recurrence, and approve cohesive remediation before R11.
- `.reviews/IP-06E/round_10_stderr.log` and `.reviews/IP-06E/round_10_exit_status.txt` — Record empty stderr and successful CLI process exit.
- `.reviews/IP-06E/round_10_integrity_after.json` and `.reviews/IP-06E/round_10_report_protocol_validation.json` — Record the valid final verdict protocol, unchanged candidate/review inputs and repository state, and one ignored snapshot Ruff cache.
- `.reviews/IP-06E/round_10_integrity_after_diagnostic.json` and `.reviews/IP-06E/round_10_report_protocol_validation_diagnostic.json` — Preserve the initial integrity-script output before correcting its verdict-line comparison.
- `.reviews/EXECUTION_STATE.md` — Record the R10 FAIL, verification summary, integrity result, and consumed 10/20 attempt before formal assessment.
- `docs/PROJECT_CONTEXT.md` — Record the assessed R10 findings, historical occurrence limits, report-schema root cause, and next remediation gate.
- `CHANGELOG.md` — Record the R10 report, diagnostics, integrity artifacts, and progress checkpoint.

## 2026-12-10

- `.reviews/IP-06E/round_10_prompt.md` — Prepare an independent full-step review of the R09 typed-evidence, role-attempt identity, and plan-bound report-row fixes, including the first-run drift-checkpoint regression and corrected full-suite evidence.
- `.reviews/IP-06E/snapshot_round_10` — Isolate 84 current candidate files and 92 prior-review inputs, excluding generated caches and the unrelated user document.
- `.reviews/IP-06E/round_10_candidate_paths.json` and `.reviews/IP-06E/round_10_review_input_paths.json` — Record the exact candidate and review-input manifests used for the pre-invocation integrity gate.
- `.reviews/IP-06E/round_10_integrity_preflight_diagnostic.json` — Preserve the initial R10 preflight before the final execution-state checkpoint update.
- `.reviews/IP-06E/round_10_integrity_pre_invocation_final.json` — Preserve the final candidate/review-input hashes, repository identity, Copilot configuration, cache scan, and unrelated-user-file exclusion before the R10 review.
- `.reviews/EXECUTION_STATE.md` — Preserve IP-06E's 9/20 attempt count and record the passed round 10 pre-invocation gate.
- `docs/PROJECT_CONTEXT.md` — Record completed R09 remediation, its corrected 340-test adjacent run, the first-run regression/fix, and R10 preparation.
- `CHANGELOG.md` — Record the R10 review preparation and progress-document updates.

- `.reviews/IP-06E/round_09_assessment.md` — Validate the four R09 findings, compare their roots with prior findings and snapshots, distinguish synthetic replay from product-run occurrence, and record focused remediation scope before changing implementation.
- `.reviews/IP-06E/round_09_report_protocol_validation.json` — Correctly record the report's single final verdict and last non-empty line after the original integrity script selected a trailing blank line.
- `.reviews/EXECUTION_STATE.md` — Record R09 verdict, finding classifications, historical limits, protocol note, attempt count, and the F01/F02/F04 remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Summarize the R09 assessment and remediation status.
- `CHANGELOG.md` — Record the R09 assessment checkpoint.
- `peach/runner.py` — Persist canonical self-review and passing-check handback records with run, step, candidate, session, evaluation, attempt, verdict, and evidence bindings before their audit events.
- `peach/report.py` — Replay typed accepted lifecycle records, reject reused accepted role-attempt and session identities, and validate final report step uniqueness, plan order, and lineage before sealing/loading.
- `tests/test_workflow.py` — Add misbound lifecycle-record, same-step/cross-step attempt-reuse, duplicate/reordered report-step regressions, and update the valid ready-handback reuse fixture for typed records.
- `.reviews/EXECUTION_STATE.md` — Record the focused R09 remediation, five focused regressions, 27 passing workflow tests, and pending adjacent-suite gate.
- `docs/PROJECT_CONTEXT.md` — Record focused remediation evidence and the pending adjacent validation.
- `CHANGELOG.md` — Record the focused R09 remediation and validation checkpoint.
- `peach/runner.py` — Retain typed self-review/check record references in subsequent failure and plan-drift checkpoints while preserving the checks event's exact role-evidence order.
- `.reviews/EXECUTION_STATE.md` — Record the three checkpoint failures from the first adjacent run and the focused fix/retest results.
- `docs/PROJECT_CONTEXT.md` — Note the checkpoint-evidence regression and pending adjacent rerun.
- `CHANGELOG.md` — Record the R09 checkpoint-evidence follow-up.
- `peach/runner.py` — Keep typed self-review/check record digests in held and drift checkpoint evidence following passing checks.
- `.reviews/EXECUTION_STATE.md` — Record the successful 340-test adjacent rerun, final self-review, unchanged user file hash, cache cleanup, and R10 handoff.
- `docs/PROJECT_CONTEXT.md` — Mark R09 remediation complete with test/static evidence and R10 as next.
- `CHANGELOG.md` — Record the completed R09 remediation and validation results.

- `.reviews/IP-06E/round_09_prompt.md` — Prepare a fresh full-step review after the incomplete R08 attempt, with bounded focused regression commands, complete historical finding coverage, and explicit product-run evidence limits.
- `.reviews/IP-06E/snapshot_round_09` — Prepare 84 candidate files and 84 R08/R07 and predecessor review inputs for the next isolated review; exclude caches and the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record R09 prompt/snapshot preparation, matching preliminary hashes, preserve the 8/20 attempt count, and carry R08's incomplete/no-verdict status.
- `docs/PROJECT_CONTEXT.md` — Record R09 snapshot readiness and the incomplete R08 result.
- `CHANGELOG.md` — Record the IP-06E round 09 review preparation.
- `.reviews/IP-06E/round_08_review.md` — Preserve Copilot's incomplete inspection transcript; it contains no findings or final verdict.
- `.reviews/IP-06E/round_08_stderr.log` and `.reviews/IP-06E/round_08_exit_status.txt` — Preserve the MCP-disabled policy notice and record that no numeric CLI exit status could be recovered after the command session disappeared.
- `.reviews/IP-06E/round_08_integrity_after.json` — Record unchanged candidate/review-input hashes, repository state, cache scan, and exclusion of the unrelated user file; note the process-presence check's false-positive classification in the assessment.
- `.reviews/IP-06E/round_08_assessment.md` — Classify round 08 as an incomplete review attempt with no assessable findings or content verdict, and preserve the 8/20 count before retry.
- `.reviews/EXECUTION_STATE.md` — Record the incomplete round 08 attempt, passing integrity check, unavailable exit code, and round 09 as next at 8/20.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E to reflect round 08's incomplete output and the next review attempt.
- `CHANGELOG.md` — Record the IP-06E round 08 invocation assessment and integrity artifacts.
- `.reviews/IP-06E/round_08_prompt.md` — Prepare the fresh full-step IP-06E review, directly citing the plan, requirements, design, rounds 01–07 findings, predecessor evidence, remediation coverage, and product-run occurrence limitations.
- `.reviews/IP-06E/snapshot_round_08` — Prepare 84 current candidate files and 77 selected review inputs, including round 07's report, assessment, exit status, and integrity records; exclude the unrelated user file and generated caches.
- `.reviews/EXECUTION_STATE.md` — Record round 08 prompt and snapshot preparation, matching hashes/repository state, preserved 7/20 attempt count, and the final pre-invocation integrity record as pending.
- `docs/PROJECT_CONTEXT.md` — Record round 08 prompt and snapshot readiness and the pending final integrity gate.
- `CHANGELOG.md` — Record the IP-06E round 08 review preparation.
- `peach/report.py` — Replay every accepted step's coder handback, session preflight, self-review, passing checks, review/decision lineage, and inter-step handover; bind final checks to the accepted handback; reject stale plan-completion chronology; preserve the established final-check replay error text.
- `tests/test_workflow.py` — Cover unlinked handback output, omitted or misdirected inter-step handovers, omitted accepted-step lifecycle events, stale completion chronology, and the valid authenticated ready-handback reuse path.
- `.reviews/EXECUTION_STATE.md` — Record the diagnostic-compatibility check, 336 passing adjacent tests, static checks, historical occurrence limits, and round 08 as next at 7/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E round 07 remediation and review authorization status, validation evidence, and the limit on claims about actual product-run occurrence.
- `CHANGELOG.md` — Record the IP-06E round 07 remediation and validation checkpoint.
- `.reviews/IP-06E/round_07_review.md` — Preserve the unmodified Copilot report with four findings, verification results, and one final FAIL verdict.
- `.reviews/IP-06E/round_07_integrity_after.json` — Record matching candidate and review-input hashes, unchanged repository state, and the isolated Ruff cache.
- `.reviews/IP-06E/round_07_assessment.md` — Validate all four findings, distinguish recurring residuals from previously latent replay gaps, record synthetic-evidence limits, and preserve the 7/20 attempt count before remediation.
- `.reviews/EXECUTION_STATE.md` — Record the round 07 result and start the four-finding remediation checkpoint at 7/20.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E verdict, historical finding status, and remediation checkpoint.
- `CHANGELOG.md` — Record round 07 review, integrity, assessment, and status updates.
- `peach/report.py` — Bind final-check report replay to the unique durable success event, exact accepted coder handback and its preflight/session evidence; reject future report times and mismatched terminal timestamps.
- `peach/runner.py` — Persist the final-check attempt against its accepted handback and reuse one canonical completion timestamp for report sealing and run termination.
- `peach/state.py` — Require Runner authorization for final-check success events and repeat complete report/history replay after pre-commit callbacks at the SQLite boundary.
- `peach/decisions.py` — Include successful and failed final-check events in lifecycle replay and require Runner ownership.
- `tests/test_workflow.py` — Add regressions for durable attempt/handback lineage, callback-time artifact mutation, report/terminal timestamp agreement, and exact dispositions for nested/context source items.
- `.reviews/EXECUTION_STATE.md` — Record round 06 remediation, 330 adjacent tests in 890.395 seconds, static checks, historical provenance, and the preserved 6/20 count.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E remediation and round 07 preparation status while retaining product-run evidence limits.
- `.reviews/IP-06E/round_07_prompt.md` — Prepare the fresh full-step review with all prior finding statuses, historical comparisons, and explicit round 06 output-protocol constraints.
- `.reviews/IP-06E/snapshot_round_07` — Prepare 84 candidate files and 70 review inputs, including round 06 results and direct historical source copies; remove caches/untrusted output and exclude the unrelated user file.
- `.reviews/IP-06E/round_07_integrity_pre_invocation_final.json` — Record the final candidate/input hashes, repository identity, prompt hash, CLI configuration, cache scan, and unrelated-file exclusion before invoking Copilot.
- `.reviews/EXECUTION_STATE.md` — Record round 07 preparation, snapshot contents, the pending integrity gate, and the preserved attempt count.
- `docs/PROJECT_CONTEXT.md` — Record the round 07 prompt/snapshot preparation and pending final integrity gate.
- `CHANGELOG.md` — Record per-file details for the IP-06E round 06 remediation and validation.
- `.reviews/IP-06E/round_06_assessment.md` — Assess Copilot's round 06 FAIL, independently validate four findings, classify their historical provenance, record protocol deviations and integrity evidence, and preserve the 6/20 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record the round 06 result, finding classifications, historical status, protocol deviations, and remediation checkpoint at 6/20.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status and summarize the four findings and real-run evidence limitation.
- `CHANGELOG.md` — Record the round 06 assessment and project-status updates.
- `docs/PROJECT_CONTEXT.md` — Updated the round 04 remediation status and stated the evidence limit on real product-run occurrence.
- `.reviews/EXECUTION_STATE.md` — Recorded IP-06E round 05 preparation, the preserved 4/20 attempt count, required historical counter-evidence, and snapshot integrity gate.
- `CHANGELOG.md` — Recorded the IP-06E round 05 review preparation updates.
- `.reviews/IP-06E/round_05_prompt.md` — Prepare a fresh full-step review prompt that carries all four prior rounds, remediation claims, rejected-finding counter-evidence, and historical-occurrence questions.
- `.reviews/IP-06E/snapshot_round_05` — Prepare 84 current candidate files and 49 review inputs, including selected predecessor findings and historical source copies from rounds 01 and 04; exclude the unrelated user document and caches.
- `.reviews/IP-06E/round_05_integrity_preflight_diagnostic.json` — Retain the initial local preflight result, which detected only a version-string parsing mismatch before invocation.
- `.reviews/IP-06E/round_05_integrity_pre_invocation_final.json` — Record the corrected final pre-invocation hash, repository, snapshot, cache, user-file, and Copilot-configuration checks.
- `.reviews/EXECUTION_STATE.md` — Record the passing final pre-invocation gate for 84 candidate files and 49 review inputs, with attempt 5 next at 4/20.
- `docs/PROJECT_CONTEXT.md` — Summarize the round 05 prompt/snapshot readiness, successful integrity gate, and unchanged real-run occurrence limitation.
- `CHANGELOG.md` — Record the round 05 final integrity and review-readiness update.
- `.reviews/IP-06E/round_05_review.md`, `.reviews/IP-06E/round_05_stderr.log`, and `.reviews/IP-06E/round_05_exit_status.txt` — Preserve the empty report, session-store setup error, and exit code 1 from the failed fresh-session invocation.
- `.reviews/IP-06E/round_05_integrity_after.json` — Record unchanged candidate/review-input hashes and repository state, no added caches, and continued unrelated-user-file exclusion.
- `.reviews/IP-06E/round_05_assessment.md` — Classify round 05 as a setup failure without a content verdict or code findings; authorize a fresh retry with managed elevated session registration at attempt 6/20.
- `.reviews/EXECUTION_STATE.md` — Record the round 05 setup failure, integrity result, consumed attempt, and round 06 retry route.
- `docs/PROJECT_CONTEXT.md` — Summarize that round 05 failed before content review and that the candidate remains unchanged.
- `CHANGELOG.md` — Record the round 05 invocation failure and assessment artifacts.
- `.reviews/IP-06E/round_06_prompt.md` — Prepare a fresh full-step review prompt carrying the empty round 05 setup failure and preserving all content-review history and finding counter-evidence.
- `.reviews/EXECUTION_STATE.md` — Record round 06 prompt preparation and the 5/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Summarize round 06 prompt readiness and planned isolated snapshot contents.
- `CHANGELOG.md` — Record the round 06 prompt preparation.
- `.reviews/IP-06E/snapshot_round_06` — Prepare the current candidate, all IP-06E rounds 01–05 artifacts, selected predecessor findings, and historical source samples; exclude caches and the unrelated user document.
- `.reviews/IP-06E/round_06_integrity_pre_invocation.json` — Preserve the preliminary passing pre-update source/snapshot and review-input hash check.
- `.reviews/IP-06E/round_06_integrity_pre_invocation_final.json` — Record the final source/snapshot and review-input hash checks, repository identity, Copilot configuration, attempt count, cache scan, and unrelated-file exclusion.
- `.reviews/EXECUTION_STATE.md` — Record the passing round 06 pre-invocation gate and attempt 6 as next at 5/20.
- `docs/PROJECT_CONTEXT.md` — Summarize the passing round 06 snapshot gate and occurrence limitations.
- `CHANGELOG.md` — Record the round 06 snapshot and integrity preparation.
- `peach/report.py` — Seal and strictly validate a final-check attempt record, bind it to the fresh evaluation, run, outer attempt, cumulative attestation, qualification, receipt/output references and handback evidence, require replay to match the report, and validate typed evaluation bindings and ordered source spans.
- `peach/runner.py` — Seal the final-check attempt before the report and obtain a private plan-completion capability whose commit callback rechecks confirmed plan source, candidate bytes and workspace identity under the existing locks.
- `peach/state.py` — Require the matching Runner capability and run its live-state check immediately before committing a plan-bound completed transition through either public completion route; retain the generic unbound raw-log lifecycle.
- `tests/test_workflow.py` — Add regressions for reused acceptance evidence, substituted attempt IDs, malformed evaluation bindings/source spans, direct end/transition bypass after workspace drift, and late candidate/plan-source mutation at the completion commit boundary.
- `.reviews/EXECUTION_STATE.md` — Record round 04 remediation, 326 adjacent-test and 14 workflow-test results, self-review, attempt count, and snapshot-based historical comparison.
- `docs/PROJECT_CONTEXT.md` — Summarize the round 04 remediation, next review checkpoint, validation evidence, and historical issue provenance.
- `CHANGELOG.md` — Record the round 04 remediation files and validation results.
- `.reviews/IP-06E/round_04_prompt.md` — Prepare a fresh full-step review prompt that independently rechecks the three remediated findings and carries the historical evidence and counter-evidence for the two disputed round 03 findings.
- `.reviews/IP-06E/snapshot_round_04` — Synchronize 84 candidate files and 35 selected review-history inputs, including the exact review prompt and preserving the unrelated user file outside the snapshot.
- `.reviews/IP-06E/round_04_integrity_pre_invocation.json` — Record matching source/snapshot hashes, repository state, empty cache manifest, Copilot configuration, preserved 3/20 count, and exclusion of the unrelated user file before the fresh review.
- `.reviews/IP-06E/round_04_review.md` — Preserve Copilot's unmodified IP-06E round 04 report with four findings and one final FAIL verdict.
- `.reviews/IP-06E/round_04_stderr.log` and `.reviews/IP-06E/round_04_exit_status.txt` — Retain Copilot's diagnostics and successful process exit status.
- `.reviews/IP-06E/round_04_integrity_after.json` — Record unchanged candidate and review-input hashes, repository state, seven ignored cache additions, and exclusion of the unrelated user file after review.
- `.reviews/IP-06E/round_04_assessment.md` — Validate three in-scope findings, classify the unbound generic-run finding as invalid with existing raw-log lifecycle counter-evidence, preserve R03-F04/F05 evidence, and record attempt 4/20 before remediation.
- `.reviews/EXECUTION_STATE.md` — Record the round 04 verdict, finding assessments, local reproductions, history comparison, integrity result, and remediation checkpoint at 4/20.
- `docs/PROJECT_CONTEXT.md` — Summarize round 04's three valid findings, the invalid generic-run finding, test and integrity evidence, occurrence limits, and next remediation action.
- `CHANGELOG.md` — Record round 04 review, assessment, and workflow checkpoint artifacts.
- `.reviews/EXECUTION_STATE.md` — Record completed round 03 remediation, precise targeted test results and limits, static checks, occurrence caveats, and round 04 preparation at 3/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Summarize the remediated round 03 findings, validation scope, historical-occurrence limits, and round 04 as the next gate.
- `CHANGELOG.md` — Record the round 04 review prompt and updated remediation checkpoint.
- `peach/decisions.py` — Reuse the registered cumulative-check verifier for a fresh final-plan check set and revalidate its persisted attestation and receipts during report replay.
- `peach/report.py` — Bind final reports to the final check attempt, candidate, check attestation and run-start plan contract; use the shared run-binding validator for Runner and state replay.
- `peach/runner.py` — Rerun full-plan checks under plan/candidate locks before report sealing, recover the accepted final handback, verify attempt/evaluation bindings, and durably record failed final checks while retaining accepted history for retry.
- `peach/state.py` — Gate completed plan-bound runs at the public terminal transition and accept a nonterminal audit event for failed final checks without changing the accepted stage.
- `tests/test_workflow.py` — Cover fresh final checks and receipt replay, failed/stale/missing/mis-attributed check results, failure recording and retry, direct transition rejection, and mismatched run-start binding rejection.
- `tests/test_step_acceptance.py` — Keep lifecycle replay coverage on the non-completion terminal stage so accepted history remains readable without bypassing the IP-06E final-report gate.
- `.reviews/EXECUTION_STATE.md` — Record IP-06E round 03 remediation, validation, historical comparison, and the 3/20 count before independent re-review.
- `docs/PROJECT_CONTEXT.md` — Summarize the current IP-06E remediation and validation checkpoint.
- `CHANGELOG.md` — Record the IP-06E round 03 remediation and validation files.
- `.reviews/IP-06E/round_03_review.md` — Preserve the unmodified round 03 Copilot report with five findings and one final FAIL verdict.
- `.reviews/IP-06E/round_03_stderr.log` and `.reviews/IP-06E/round_03_exit_status.txt` — Preserve Copilot diagnostics and its successful process exit status.
- `.reviews/IP-06E/round_03_integrity_after.json` — Record unchanged candidate/review-input hashes and repository state after review, with 50 generated ignored cache files in the snapshot.
- `.reviews/IP-06E/round_03_assessment.md` — Validate three defects, classify legacy migration behavior as out of scope, reject exception normalization with source-linked evidence, and retain the 3/20 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record the justified round 03 FAIL, historical comparison, validated findings, and the next remediation checkpoint at 3/20.
- `docs/PROJECT_CONTEXT.md` — Summarize the round 03 defects, counter-evidence, verification, and remediation checkpoint.
- `CHANGELOG.md` — Record the round 03 report and assessment artifacts.
- `.reviews/IP-06E/round_03_prompt.md` — Prepare a fresh full-step review prompt that records both setup failures and the Owner's explicit transfer authorization.
- `.reviews/IP-06E/snapshot_round_03` — Synchronize the current candidate and 25 selected review inputs while excluding `docs/PROMPT_METHOD_TEMPLATE`.
- `.reviews/IP-06E/round_03_integrity_pre_invocation.json` — Preserve the initial source/snapshot check; progress-doc updates require the final synchronized gate record below.
- `.reviews/IP-06E/round_03_integrity_pre_invocation_final.json` — Record matching candidate and review-input hashes, repository identity, cache and user-file exclusions, and the preserved 2/20 count immediately before Copilot starts.
- `.reviews/EXECUTION_STATE.md` — Record the explicitly authorized round 03 preparation and final integrity checkpoint at 2/20.
- `docs/PROJECT_CONTEXT.md` — Record the Owner's explicit transfer authorization and prepared round 03 materials.
- `CHANGELOG.md` — Record the round 03 review preparation.
- `.reviews/EXECUTION_STATE.md` — Record the Owner's explicit approval to send the IP-06E snapshot and prompt to GitHub Copilot after two setup rejections; preserve 2/20 and advance preparation to round 03.
- `docs/PROJECT_CONTEXT.md` — Record explicit transfer authorization and the round 03 continuation checkpoint.
- `CHANGELOG.md` — Record the renewed IP-06E transfer authorization and round 03 preparation.
- `.reviews/EXECUTION_STATE.md` — Record IP-06E continuation, the approval reviewer's rejection of the ambiguous transfer authorization, and the 2/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record both setup failures, the transfer-authorization blocker, and the current IP-06E checkpoint at 2/20 attempts.
- `CHANGELOG.md` — Correct the IP-06E transfer-authorization entry after the automatic approval reviewer rejected the attempted send.
- `.reviews/IP-06E/round_02_prompt.md` — Prepare a fresh full-step review prompt with round 01 setup-failure evidence and predecessor review history.
- `.reviews/IP-06E/snapshot_round_02` — Synchronize 84 candidate files and 18 selected review inputs while excluding `docs/PROMPT_METHOD_TEMPLATE`.
- `.reviews/IP-06E/round_02_integrity_pre_invocation.json` — Record matching source/snapshot candidate and review-input hashes, repository identity, cache and unrelated-file exclusions, and the preserved 1/20 attempt count before the fresh Copilot invocation.
- `.reviews/IP-06E/round_02_review.md` — Preserve the empty report path; Copilot did not start and returned no verdict.
- `.reviews/IP-06E/round_02_stderr.log` and `.reviews/IP-06E/round_02_exit_status.txt` — Record the automatic approval rejection and that no Copilot process exit code exists.
- `.reviews/IP-06E/round_02_assessment.md` — Classify the rejected invocation as a setup failure, record no code findings, and retain the 2/20 attempt count.
- `.reviews/IP-06E/round_02_integrity_after_tool_rejection.json` — Confirm the candidate, review inputs, repository state, and unrelated-file exclusion remained unchanged after the rejection.
- `.reviews/EXECUTION_STATE.md` — Record the round 02 preparation, CLI configuration check, pending final integrity gate, and preserved 1/20 count.
- `.reviews/EXECUTION_STATE.md` — Record the round 02 setup rejection, passed pre-invocation gate, no-verdict status, and 2/20 count.
- `docs/PROJECT_CONTEXT.md` — Record the prepared round 02 materials, integrity evidence, and external-transfer blocker.
- `CHANGELOG.md` — Record the round 02 approval rejection and preserved integrity evidence.
- `peach/report.py` — Add canonical final workflow reports that bind the ordered accepted steps, final candidate, evidence references, and a disposition for every confirmed source item; replay the report against accepted history before completion.
- `peach/runner.py` — Add `complete_plan()` to revalidate accepted steps and the final candidate under plan/candidate locks, seal the final report, and only then end the run as completed.
- `peach/state.py` — Require a valid sealed report before completing any run with accepted steps or a confirmed run-plan binding.
- `tests/test_workflow.py` — Cover two-step ordered execution, cumulative whole-plan checks, all mapped item dispositions, report replay, report-seal failure, and direct completion bypasses.
- `tests/test_step_acceptance.py` — Treat the accepted-prefix lifecycle fixture as ended rather than plan-completed, since it has not accepted every plan step or sealed a final report.
- `.reviews/EXECUTION_STATE.md` — Record IP-06E implementation, self-review, targeted and full-suite validation, with independent review pending at 0/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Replace stale authorization text with the current IP-06E review-ready checkpoint and the independent review as next action.
- `CHANGELOG.md` — Record the IP-06E final-report implementation and validation checkpoint.
- `.reviews/IP-06E/round_01_prompt.md` — Prepare a tailored full-step IP-06E review prompt with the plan, requirements, design, source-item closure, report-seal gate, and relevant predecessor-review history.
- `.reviews/IP-06E/snapshot_round_01` — Prepare an isolated candidate snapshot at the source HEAD with current candidate changes and selected prior reports; exclude the unrelated user file.
- `.reviews/IP-06E/round_01_integrity_pre_invocation.json` — Record the initial snapshot check before the subsequent progress-document updates; a fresh final integrity gate is required after resynchronization.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06E round 01 prompt/snapshot preparation and retain the 0/20 review count pending the final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the prepared review materials and the final pre-invocation integrity gate as the next checkpoint.
- `CHANGELOG.md` — Record IP-06E round 01 review preparation.
- `.reviews/IP-06E/round_01_review.md` — Preserve the empty report path; Copilot did not start and returned no verdict.
- `.reviews/IP-06E/round_01_stderr.log` and `.reviews/IP-06E/round_01_exit_status.txt` — Record the automatic approval rejection and that no Copilot process exit code exists.
- `.reviews/IP-06E/round_01_assessment.md` — Classify the rejection as a setup failure, record no findings, retain the 1/20 attempt count, and pause external review for explicit transfer authorization.
- `.reviews/IP-06E/round_01_integrity_after_tool_rejection.json` — Confirm the candidate, review inputs, branch, status, and tracked diff remained unchanged after the rejected tool call.
- `.reviews/EXECUTION_STATE.md` — Record the round 01 setup rejection, its assessment, unchanged candidate integrity, and the pending Owner authorization.
- `docs/PROJECT_CONTEXT.md` — Change the current IP-06E review status to blocked on the rejected external transfer approval at 1/20 attempts.
- `CHANGELOG.md` — Record the IP-06E round 01 setup rejection and preserved evidence.
- `.reviews/EXECUTION_STATE.md` — Record the Owner's IP-04A–IP-04C completion confirmation, supersede the stale prerequisite pause, and advance IP-06E to implementation at 0/20 review attempts.
- `docs/PROJECT_CONTEXT.md` — Correct stale IP-04A status from the Owner's confirmation, record IP-06E as active, and retain IP-04B's separate product qualification limits.
- `CHANGELOG.md` — Record the corrected IP-04A–C prerequisite status and IP-06E transition.
- `.reviews/IP-06D/round_06_review.md` — Preserve Copilot's final round 06 report with one PASS verdict and the completed independent verification results.
- `.reviews/IP-06D/round_06_review_initial.md` — Preserve the initial report artifact; its SHA-256 matches the final report byte-for-byte.
- `.reviews/IP-06D/round_06_cli_stdout.log`, `.reviews/IP-06D/round_06_stderr.log`, and `.reviews/IP-06D/round_06_exit_status.txt` — Retain the CLI transcript, diagnostics, and successful exit status for round 06.
- `.reviews/IP-06D/round_06_integrity_after.json` — Record unchanged candidate and review-input hashes, matching repository state, the byte-identical final report, and isolated cache additions after review.
- `.reviews/IP-06D/round_06_assessment.md` — Assess the PASS, confirm R05-F01/F03 resolution and R05-F02 invalidity, document historical evidence limits, and preserve the 6/40 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D round 06 PASS, verification and integrity evidence, historical finding comparison, 6/40 attempts, and the IP-06E authorization gate.
- `docs/PROJECT_CONTEXT.md` — Summarize the completed IP-06D independent gate, historical limits, validation results, and IP-06E's pending authorization.
- `CHANGELOG.md` — Record round 06 review evidence, assessment, and workflow status updates.
- `.reviews/IP-06D/round_06_prompt.md` — Prepare a new full-step review carrying all prior rounds, R05 remediation checks, and the requirements/test evidence disputing R05-F02.
- `.reviews/IP-06D/snapshot_round_06` — Synchronize 82 candidate files and 48 review inputs, including round 05's complete report, assessment, diagnostics, and integrity records; exclude caches and the unrelated user document.
- `.reviews/IP-06D/round_06_integrity_pre_invocation.json` — Record matching candidate/review-input hashes, repository state, cache exclusion, user-file exclusion, and the unchanged 5/40 count before invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 06 prompt/snapshot preparation and the passed final integrity gate at 5/40 attempts.
- `docs/PROJECT_CONTEXT.md` — Record round 06 review scope, snapshot contents, counter-evidence, and passed integrity gate.
- `CHANGELOG.md` — Record round 06 review preparation.
- `peach/runner.py` — Require the recovery-destination verifier for every Owner replacement, including same-scope replacements; validate active-resume decision evidence, attestation, exact tail, and all references before plan-drift handling.
- `tests/test_runner_recovery.py` — Add same-scope missing/rejecting-verifier and combined unbound-tail/late-plan-drift regressions; retain positive qualified replacement and both pre-dispatch and sealed-candidate ready-retry cases. Six focused tests and the full 679-test suite pass (two skipped).
- `.reviews/EXECUTION_STATE.md` — Record round 05 remediation, targeted and full-suite validation, static checks, and the round 06 next action at 5/40.
- `docs/PROJECT_CONTEXT.md` — Record the completed round 05 fixes, preserved pre-dispatch retry behavior, and validation results.
- `CHANGELOG.md` — Record the round 05 remediation and validation results.
- `.reviews/IP-06D/round_05_assessment.md` — Assess the round 05 FAIL, validate two latent recovery/evidence defects, reject the pre-dispatch retry claim with requirements and test evidence, and record the 5/40 count before remediation.
- `.reviews/EXECUTION_STATE.md` — Record the round 05 verdict, finding dispositions, historical comparison, verification, and next remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Summarize round 05's two valid findings, one invalid finding, historical status, integrity result, and next authorized action.
- `CHANGELOG.md` — Record the round 05 assessment and current workflow checkpoint.
- `peach/runner.py` — Revalidate fix-recovery instructions against the latest authenticated repair-context event, qualify Owner replacements when coder scope changes, require exact held-checkpoint evidence binding, and preserve prior checkpoint/decision evidence when plan drift races an active resume.
- `tests/test_runner_recovery.py` — Add regressions for tampered repair context, unqualified and qualified changed-scope replacement, late active-resume plan drift, and unbound held-event evidence; all 24 recovery tests pass, as does the 677-test repository suite (two skipped).
- `.reviews/EXECUTION_STATE.md` — Record round 03 remediation, full-suite and recovery validation, historical finding comparison, and the 3/40 attempt count before round 04.
- `docs/PROJECT_CONTEXT.md` — Summarize round 03 remediation and validation, including the three pre-existing candidate defects and one remediation regression.
- `CHANGELOG.md` — Record round 03 remediation, regressions, and validation results, including the final full-suite run (677 tests in 731.896 seconds; two skipped).
- `.reviews/IP-06D/round_04_prompt.md` — Prepare a full-step independent review with round 03 findings, disputed F01 counter-evidence, regression checks, historical candidate paths, and validation results.
- `.reviews/IP-06D/snapshot_round_04` — Synchronize 82 candidate files, 33 review inputs, the round 03 outcome, and direct Runner copies from rounds 01–03; exclude caches and the unrelated user file.
- `.reviews/IP-06D/round_04_integrity_pre_invocation.json` — Record matching candidate and review-input hashes, repository state, user-file exclusion, cache status, and the 3/40 attempt count before review.
- `.reviews/EXECUTION_STATE.md` — Record the round 04 final pre-invocation gate with attempt 04 pending at 3/40.
- `docs/PROJECT_CONTEXT.md` — Record round 04 snapshot and integrity status.
- `CHANGELOG.md` — Record the round 04 review preparation and final integrity gate.
- `.reviews/IP-06D/round_04_review.md` — Preserve the empty report from the setup-only invocation without adding a code verdict.
- `.reviews/IP-06D/round_04_stderr.log` — Preserve the read-only session-store registration error.
- `.reviews/IP-06D/round_04_exit_status.txt` — Record Copilot's exit status 1.
- `.reviews/IP-06D/round_04_integrity_after.json` — Confirm the candidate, review inputs, repository state, and excluded user file remained unchanged after setup failure.
- `.reviews/IP-06D/round_04_assessment.md` — Classify round 04 as setup-only and preserve attempt-count and next-action details.
- `.reviews/EXECUTION_STATE.md` — Record round 04's setup failure, unchanged integrity results, and the 4/40 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record that round 04 failed before content review and round 05 requires managed elevated session registration.
- `CHANGELOG.md` — Record round 04 setup-failure artifacts and assessment.
- `.reviews/IP-06D/round_05_prompt.md` — Prepare a new full-step review that includes round 04's setup failure, complete prior finding history, disputed finding evidence, and regression checks.
- `.reviews/IP-06D/snapshot_round_05` — Refresh 82 candidate files and 40 review inputs, including all round 04 setup-failure artifacts and historical Runner copies; exclude caches and the unrelated user file.
- `.reviews/IP-06D/round_05_integrity_pre_invocation.json` — Record matching candidate and input hashes, repository state, cache/user-file exclusions, and the 4/40 count before invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 05's final pre-invocation gate with attempt 05 pending at 4/40.
- `docs/PROJECT_CONTEXT.md` — Record round 05 snapshot and integrity status.
- `CHANGELOG.md` — Record the round 05 preparation and final integrity gate.
- `peach/state.py` — Preserve held checkpoints when source-linked recovery evidence is added; add a narrow `ready` to `self_review` lifecycle transition for reused coder handbacks.
- `peach/decisions.py` — Require the configured runner actor for the reused-handback audit event.
- `peach/runner.py` — Preserve ready and interrupted-stage evidence, bind legacy and active recovery to exact handback identity, repair context, decision evidence, and switch qualification, and retain source-linked recovery plan drift.
- `tests/test_runner_recovery.py` — Add targeted recovery regressions, including reused-handback provenance and the strict lifecycle transition.
- `tests/test_runner_stages.py` — Update the synthetic coder wrapper to accept and forward the new optional recovery-scope argument.
- `.reviews/EXECUTION_STATE.md` — Record F01/F02 historical comparison, remediation self-review, the stale test-double correction, and passing focused/adjacent suites.
- `.reviews/IP-06D/round_03_prompt.md` — Prepare a fresh full-step review with prior IP-06D findings, remediation checks, and historical candidate comparison.
- `.reviews/IP-06D/snapshot_round_03` — Synchronize 82 candidate files, 21 review inputs, and the historical round 01 Runner source while excluding the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record round 03 preparation at 2/40, correct the review-input count to 23, and record the passing final pre-invocation gate.
- `docs/PROJECT_CONTEXT.md` — Record historical limits, completed self-review, the passing 306-test adjacent suite, and the synchronized round 03 final integrity gate.
- `.reviews/IP-06D/round_03_integrity_pre_invocation.json` — Record matching hashes for 82 candidate files and 23 review inputs, matching repository state, cache exclusion, and user-file exclusion before review.
- `.reviews/IP-06D/snapshot_round_03` — Synchronize the final execution state, project context, changelog, and passing integrity record into the isolated candidate snapshot.
- `CHANGELOG.md` — Record the final IP-06D round 03 pre-invocation integrity gate and corrected review-input count.
- `.reviews/IP-06D/round_03_review.md` — Preserve the unmodified full-step Copilot report with five findings and one final FAIL verdict.
- `.reviews/IP-06D/round_03_stderr.log` — Preserve the independent-review CLI diagnostics.
- `.reviews/IP-06D/round_03_exit_status.txt` — Record the successful Copilot process exit status.
- `.reviews/IP-06D/round_03_integrity_after.json` — Record unchanged candidate and review-input hashes, matching repository state, excluded user file, and isolated cache artifacts after review.
- `.reviews/IP-06D/round_03_assessment.md` — Assess all five findings, reject the per-stage attempt-ID claim with code evidence, validate four defects, compare historical snapshots, and identify the plan-drift evidence-loss regression.
- `.reviews/EXECUTION_STATE.md` — Record round 03 FAIL, the rejected attempt-ID claim, historical probe results, the remediation regression, and the 3/40 attempt count.
- `docs/PROJECT_CONTEXT.md` — Summarize four valid round 03 findings, historical limits, validation evidence, and the next remediation checkpoint.
- `CHANGELOG.md` — Record the round 03 assessment correction and updated execution state.
- `.reviews/EXECUTION_STATE.md` — Record round 03 remediation start after assessment, including the invalid finding, three pre-existing behaviors, and the new regression.
- `docs/PROJECT_CONTEXT.md` — Record the four-finding remediation scope and the transition to round 03 remediation.
- `CHANGELOG.md` — Record the round 03 remediation-start checkpoint.
- `CHANGELOG.md` — Record round 02 remediation/validation and round 03 review preparation.

## 2026-12-10

- `.reviews/IP-06D/round_02_assessment.md` — Assess the full-step independent review as FAIL and validate all ten findings with local reproductions and historical comparison.
- `.reviews/IP-06D/round_02_review.md` — Preserve Copilot's unmodified round 02 report with one final FAIL verdict.
- `.reviews/IP-06D/round_02_stderr.log` — Preserve the independent review invocation diagnostics.
- `.reviews/IP-06D/round_02_exit_status.txt` — Record the successful Copilot CLI exit status.
- `.reviews/IP-06D/round_02_integrity_after.json` — Record that review left candidate and inputs unchanged and kept the unrelated user file excluded.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D round 02 assessment, historical finding classification, and the 2/40 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record the start of IP-06D round 02 remediation after completing assessment and historical comparison.
- `docs/PROJECT_CONTEXT.md` — Record the IP-06D round 02 FAIL and remediation checkpoint.
- `CHANGELOG.md` — Record the round 02 assessment and evidence artifacts.

## 2026-12-10

- `CHANGELOG.md` — Record the final round 02 integrity gate and its state updates.

- `docs/PROJECT_CONTEXT.md` — Record the passing round 02 integrity gate and next action.

- `.reviews/EXECUTION_STATE.md` — Record the passing final integrity gate and the 1/40 pre-invocation counter.

- `.reviews/IP-06D/round_02_integrity_pre_invocation.json` — Record the final synchronized candidate and review-input hashes, matching repository state, and user-file exclusion before invocation.

- `.reviews/IP-06D/round_02_integrity_initial_gate.json` — Preserve the first passing candidate/history/repository hash check before final state synchronization.

- `CHANGELOG.md` — Record the round 02 integrity checkpoint and execution-state update.

- `docs/PROJECT_CONTEXT.md` — Record the prepared round 02 snapshot and pending final integrity artifact.

- `.reviews/EXECUTION_STATE.md` — Record round 02 pre-invocation setup and retain the 1/40 counter.

- `.reviews/IP-06D/round_02_integrity_pre_invocation.json` — Record matching candidate, review-history, repository, and user-file-exclusion hashes before the elevated Copilot invocation.

- `CHANGELOG.md` — Record the round 02 review prompt and snapshot preparation.

- `docs/PROJECT_CONTEXT.md` — Record the round 02 full-step review preparation and pending integrity gate.

- `.reviews/EXECUTION_STATE.md` — Record round 02 prompt/snapshot preparation at 1/40 attempts.

- `.reviews/IP-06D/snapshot_round_02` — Prepare an isolated candidate with complete round 01 artifacts and relevant IP-06C history.

- `.reviews/IP-06D/round_02_prompt.md` — Prepare a fresh full-step review prompt with round 01 setup-failure history.

- `CHANGELOG.md` — Record the corrected IP-06D round 01 status and round 02 handoff.

- `docs/PROJECT_CONTEXT.md` — Record that IP-06D round 01 failed before review and round 02 preparation follows.

- `.reviews/EXECUTION_STATE.md` — Correct the round 01 counter and replace stale pre-invocation wording with the completed setup-failure result.

- `CHANGELOG.md` — Record the IP-06D round 01 setup-failure evidence and assessment.

- `docs/PROJECT_CONTEXT.md` — Record the IP-06D setup failure and next review invocation route.

- `.reviews/EXECUTION_STATE.md` — Record IP-06D attempt 1/40 as a setup failure with no independent verdict.

- `.reviews/IP-06D/round_01_assessment.md` — Classify the setup failure and record the managed-elevation retry route.

- `.reviews/IP-06D/round_01_integrity_after.json` — Confirm the failed invocation left candidate and review inputs unchanged.

- `.reviews/IP-06D/round_01_exit_status.txt` — Record the first invocation exit status (1).

- `.reviews/IP-06D/round_01_stderr.log` — Preserve the read-only session-store error from the failed first invocation.

- `.reviews/IP-06D/round_01_review.md` — Preserve the empty report from the Copilot session-registration failure.

- `CHANGELOG.md` — Record the final IP-06D pre-invocation integrity checkpoint.

- `.reviews/EXECUTION_STATE.md` — Record the passing pre-invocation integrity gate and preserve the IP-06D 0/40 counter until invocation.

- `.reviews/IP-06D/round_01_integrity_pre_invocation.json` — Record the final synchronized snapshot, review-input, repository, cache, and user-file integrity gate before Copilot starts.

- `.reviews/IP-06D/round_01_integrity_preparation_check.json` — Preserve the preliminary snapshot-integrity result that caught misplaced metadata copies before review; resynchronize before the final gate.
- `.reviews/IP-06D/snapshot_round_01/.reviews/WORKFLOW.md` — Include the active workflow in the isolated review snapshot.

- `.reviews/WORKFLOW.md` — Record the Owner-authorized 40-attempt limit for IP-06D only.
- `.reviews/IP-06D/round_01_prompt.md` — Bind the first independent review prompt to the authorized 40-attempt IP-06D limit.
- `.reviews/EXECUTION_STATE.md` — Preserve the zero-used IP-06D counter under its authorized 40-attempt limit.
- `docs/PROJECT_CONTEXT.md` — Record the IP-06D review limit authorization and pending first attempt.
- `CHANGELOG.md` — Record the IP-06D review-limit and execution-state updates.

- `peach/runner.py` — Add authority-bound recovery decisions for held `ready` and `fix_required` checkpoints; revalidate checkpoint/request bindings and preserve candidate, findings, and repair evidence across authorized retry, switch, and Owner-confirmed replacement. Keep unsupported active stages fail-closed.
- `tests/test_runner_recovery.py` — Add ten synthetic recovery tests for retry, switch/replacement, retained fix context, candidate and request drift, legacy checkpoint binding, and unauthorized direct resume.
- `peach/runner.py` — Fix self-review-discovered switch/replacement replay: no-progress history validates prior repair context against its persisted coder handback after an authorized scope change.
- `peach/runner.py` — Preserve the original held checkpoint/evidence when an unauthenticated low-level resume is rejected; resume a `ready` retry from its verified handback instead of reimplementing.
- `tests/test_runner_recovery.py` — Add the retained-handback ready-retry regression and keep the session-boundary cases focused on requests with or without a prior coder handback.
- `tests/test_runner_stages.py` — Update the interrupted-rejection test for authenticated resume semantics and pass the new expected-session argument through its coder-call wrapper.
- `tests/test_runner_stages.py` — Verify unauthenticated recovery preserves rejection findings, repair context, and the original checkpoint through re-holding.
- `.reviews/IP-06D/round_01_prompt.md` — Prepare a full-step IP-06D review prompt carrying R15-F03 and current recovery acceptance boundaries.
- `.reviews/IP-06D/snapshot_round_01` — Prepare an isolated first-round candidate with the workflow, state, and relevant IP-06C reports; exclude unrelated review snapshots and the untracked user file.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D round 01 preparation, the unchanged review counter, reviewer configuration check, and remaining integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the pending first IP-06D review and snapshot boundary.
- `CHANGELOG.md` — Record the IP-06D round 01 prompt and snapshot preparation.
- `.reviews/EXECUTION_STATE.md` — Record self-review defects found by adjacent tests, their remediation, focused validation, and the final 297-test adjacent-suite pass.
- `docs/PROJECT_CONTEXT.md` — Record the adjacent regressions, their fixes, and the 297-test verification gate before independent review.
- `CHANGELOG.md` — Record self-review fixes, 297 passing adjacent tests, and final pre-review validation.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06D implementation/self-review checkpoint and pending adjacent validation.
- `docs/PROJECT_CONTEXT.md` — Record current IP-06D candidate status, the self-review fix, validation limits, and pending gates.
- `CHANGELOG.md` — Record the IP-06D recovery candidate and self-review checkpoint.
- `.reviews/IP-06C/round_23_assessment.md` — Assess Copilot's round 23 PASS, verify prior-finding closures and historical occurrence limits, and authorize the IP-06D transition under the target order.
- `.reviews/IP-06C/round_23_review.md` — Save the independent IP-06C round 23 report with one final PASS verdict and verification results.
- `.reviews/IP-06C/round_23_exit_status.txt` — Record Copilot's successful process exit status.
- `.reviews/IP-06C/round_23_integrity_after.json` — Record unchanged candidate/review inputs and repository identity, plus the two ignored Ruff cache entries added to the snapshot.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06C round 23 PASS at 23/40 attempts, carry R15-F03 to IP-06D, and advance the active checkpoint to IP-06D.
- `docs/PROJECT_CONTEXT.md` — Record IP-06C qualification, the limits on historical occurrence evidence, and the IP-06D handoff.
- `CHANGELOG.md` — Record the round 23 assessment, review evidence, integrity result, and execution-state transition.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06D implementation scope before changing recovery behavior.
- `docs/PROJECT_CONTEXT.md` — Record the R15-F03 implementation boundary and synthetic evidence limits.
- `CHANGELOG.md` — Record the IP-06D implementation checkpoint.
- `.reviews/EXECUTION_STATE.md` — Resume after round 21 assessment and begin the scoped R20-F02 residual remediation at attempt 21/40.
- `peach/decisions.py` — Preserve `PlanReconciliationRequired` through both plan-item loads in accepted-review revalidation when called by final accepted-result replay; retain existing stale-decision conversion for other callers.
- `tests/test_runner_stages.py` — Add a deterministic source-mutation race after accepted-history reconstruction and assert replay retains the source-linked plan-drift checkpoint without role calls.
- `CHANGELOG.md` — Record the scoped late-replay drift fix and regression test.
- `tests/test_runner_stages.py` — Verify the late-drift regression with the existing source-drift replay, successful replay, and candidate-drift cases; the full required suite passes 286 tests.
- `peach/decisions.py` — Pass final Ruff lint/format checks after adding opt-in exception preservation through accepted-review replay.
- `.reviews/EXECUTION_STATE.md` — Record R21-F01 remediation, four focused replay tests, the 286-test result in 536.204 seconds, and static checks.
- `docs/PROJECT_CONTEXT.md` — Record the R21 residual fix and pending round 22 independent review.
- `CHANGELOG.md` — Record the completed round 21 remediation validation.
- `CHANGELOG.md` — Record the round 21 assessment and remediation checkpoint.
- `.reviews/IP-06C/round_22_prompt.md` — Prepare the full-step independent review of the late accepted-replay drift fix, prior run-plan binding/concurrency findings, and historical finding provenance.
- `.reviews/EXECUTION_STATE.md` — Record round 22 prompt preparation at 21/40 attempts and the pending isolated snapshot/integrity checkpoint.
- `CHANGELOG.md` — Record the round 22 review prompt and execution-state update.
- `.reviews/IP-06C/snapshot_round_18` — Copy the current candidate and rounds 01–21 review history into a fresh isolated snapshot; exclude the unrelated user file.
- `.reviews/IP-06C/round_22_integrity_before.json` — Record matching candidate/review-input hashes, repository state, snapshot manifest, and user-file exclusion before the independent invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 22's isolated candidate and final pre-invocation integrity checkpoint while preserving 21 consumed attempts.
- `CHANGELOG.md` — Record round 22 snapshot and integrity preparation.
- `.reviews/EXECUTION_STATE.md` — Record the matching round 22 candidate/review hashes, HEAD and tracked diff, complete snapshot manifest, user-file exclusion, and ignored-artifact check.
- `CHANGELOG.md` — Record the completed round 22 pre-invocation integrity verification.
- `.reviews/IP-06C/round_22_integrity_pre_invocation.json` — Capture the final candidate/review-input hashes, repository identity, complete synchronized snapshot manifest, and user-file exclusion after the final state/changelog checkpoint.
- `.reviews/EXECUTION_STATE.md` — Distinguish the retained initial round 22 integrity check from the authoritative final pre-invocation gate.
- `CHANGELOG.md` — Record the final round 22 pre-invocation integrity artifact and checkpoint clarification.
- `.reviews/IP-06C/round_22_review.md` — Save the complete independent IP-06C round 22 report, including two accepted-replay plan-drift findings and the explicit FAIL verdict.
- `.reviews/IP-06C/round_22_assessment.md` — Assess both findings against source and history; validate the lineage exception-loss residual and classify the post-validation read-only race as optional.
- `.reviews/IP-06C/round_22_exit_status.txt` — Record that exec-wrapper exit-code metadata was unavailable after the completed report session expired.
- `.reviews/IP-06C/round_22_integrity_after.json` — Verify candidate, prior review inputs, HEAD, and tracked diff remained unchanged after review; record two Ruff cache additions to the isolated snapshot.
- `.reviews/EXECUTION_STATE.md` — Record round 22/40, its FAIL assessment, verification results, integrity evidence, and the next remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Record the valid R20-F02 residual found in round 22 and keep IP-06C unqualified at 22/40.
- `CHANGELOG.md` — Record round 22's independent review, assessment, execution-status limitation, and post-review integrity.
- `.reviews/EXECUTION_STATE.md` — Record the round 22 assessment and start a root-cause remediation that preserves scoped exception behavior.
- `CHANGELOG.md` — Record the round 22 remediation checkpoint before code changes.
- `peach/review.py` — Add opt-in `PlanReconciliationRequired` preservation through confirmed presentation lineage, review-history loading, and verified-review revalidation.
- `peach/decisions.py` — Propagate scoped plan-drift preservation through accepted replay, nested terminal/review-history validation, and accepted review revalidation while retaining default conversions.
- `tests/test_runner_stages.py` — Add a source mutation during presentation-lineage loading and assert a durable source-linked reconciliation checkpoint, no extra role calls, and unchanged default protocol-error conversion.
- `.reviews/EXECUTION_STATE.md` — Record the round 22 remediation candidate, nine focused passing tests, Ruff checks, and pending full adjacent suite.
- `docs/PROJECT_CONTEXT.md` — Record scoped exception propagation and pending full validation before round 23.
- `CHANGELOG.md` — Record the round 22 residual remediation candidate and focused self-review results.
- `tests/test_runner_stages.py` — Verify accepted replay, source-drift checkpoint, presentation-lineage, candidate-drift, and run-plan binding regressions; nine focused tests pass and the required adjacent suite passes 287 tests in 543.772 seconds.
- `peach/review.py` — Pass Ruff lint and formatting checks after scoped exception-preservation changes.
- `peach/decisions.py` — Pass Ruff lint and formatting checks after accepted-history propagation changes.
- `.reviews/EXECUTION_STATE.md` — Record completion of round 22 residual remediation, self-review, and the 287-test adjacent suite.
- `docs/PROJECT_CONTEXT.md` — Record the validated candidate and next round 23 snapshot checkpoint.
- `CHANGELOG.md` — Record focused and full validation results for the round 22 residual remediation.
- `.reviews/IP-06C/round_23_prompt.md` — Prepare a fresh full-step IP-06C review targeting the complete accepted-replay exception path, R22-F01 counter-evidence, and historical findings.
- `.reviews/EXECUTION_STATE.md` — Record round 23 prompt preparation at 22/40 attempts and the pending isolated snapshot/integrity gate.
- `CHANGELOG.md` — Record the round 23 review prompt and execution-state checkpoint.
- `.reviews/IP-06C/snapshot_round_19` — Prepare the isolated round 23 candidate with current sources and direct round 01–22 review artifacts, excluding the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record the round 23 snapshot and pending final integrity gate while preserving 22 consumed attempts.
- `docs/PROJECT_CONTEXT.md` — Record round 23 prompt/snapshot readiness and the remaining integrity checkpoint.
- `CHANGELOG.md` — Record round 23 snapshot preparation.
- `.reviews/IP-06C/round_23_integrity_pre_invocation.json` — Save the preliminary matching candidate/review hashes, repository state, 42,707-entry snapshot manifest, and user-file exclusion.
- `.reviews/EXECUTION_STATE.md` — Record the preliminary integrity pass and distinguish it from the final state-synchronized integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the preliminary round 23 manifest and remaining final integrity checkpoint.
- `CHANGELOG.md` — Record the preliminary round 23 integrity artifact.

## 2026-12-09

- `peach/runner.py` — Bind each new `run_started` event to its confirmed plan, execution revision, check-contract digest, and workspace; verify that binding before a later request can dispatch; route substantive plan drift during accepted-step replay into the existing evidence-preserving reconciliation checkpoint.
- `peach/decisions.py` — Preserve `PlanReconciliationRequired` through runner-facing accepted-step history reconstruction and direct accepted-result loading while retaining the existing decision-error behavior for other callers.
- `tests/test_runner_stages.py` — Add regressions for switching an existing ready run to an unrelated confirmed plan, fail-closed handling of an unbound legacy ready run, and source drift during final accepted replay; exercise presentation-only carry-forward from a run bound to its prior plan record.
- `tests/test_step_acceptance.py` — Give synthetic runner-start fixtures canonical plan-binding evidence so they model the new run-start contract.
- `.reviews/EXECUTION_STATE.md` — Record the round 21 remediation checkpoint and pending self-review/validation.
- `docs/PROJECT_CONTEXT.md` — Record that both round 20 findings are implemented and the round 21 review is pending validation.
- `CHANGELOG.md` — Record the round 21 remediation checkpoint.
- `tests/test_runner_stages.py` — Verify the three new regressions and the existing presentation-only carry-forward case; the full IP-06C combined suite passes 284 tests, with Ruff and `git diff --check` also passing.
- `tests/test_step_acceptance.py` — Verify compatibility of canonical run-start binding evidence across the full IP-06B decision/state regression suite.
- `.reviews/EXECUTION_STATE.md` — Record 284 passing combined tests in 525.662 seconds, static checks, and round 21 snapshot preparation as the next checkpoint.
- `docs/PROJECT_CONTEXT.md` — Record successful self-review validation before the next independent review.
- `CHANGELOG.md` — Record the round 21 remediation validation results.
- `peach/runner.py` — Recheck the confirmed run-plan binding at the run-start transition boundary to close the race where another Runner creates the first start event after request validation.
- `tests/test_runner_stages.py` — Add a deterministic two-Runner interleaving regression proving a concurrently validated request cannot dispatch against another request's run binding; update the plan-drift test hook for the validated plan argument.
- `.reviews/EXECUTION_STATE.md` — Record the self-review race discovery, fix, focused regression result, and pending full-suite rerun.
- `docs/PROJECT_CONTEXT.md` — Record the newly covered concurrent first-start race and pending full-suite/snapshot checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record the final 285-test suite result, focused regressions, static checks, and completed self-review before round 21 snapshot preparation.
- `docs/PROJECT_CONTEXT.md` — Record the 285-test and static-check results and the remaining round 21 snapshot/integrity step.
- `.reviews/EXECUTION_STATE.md` — Record the round 21 prompt, isolated snapshot path, and pre-invocation integrity requirements at 20/40 attempts.
- `.reviews/IP-06C/round_21_prompt.md` — Prepare the fresh full-step IP-06C review with R20 remediation checks, complete prior-round history requirements, and a targeted concurrent-start race audit.
- `.reviews/IP-06C/snapshot_round_17` — Prepare the isolated round 21 candidate with current source/tests and rounds 01–20 review artifacts; exclude the unrelated user file.
- `.reviews/IP-06C/round_21_integrity_before.json` — Confirm matching source/snapshot candidate and review hashes, HEAD, tracked diff, and the 35,004-file snapshot manifest before Copilot review.
- `.reviews/EXECUTION_STATE.md` — Record round 21 snapshot integrity, the unchanged 20/40 attempt count, and Owner-authorized Copilot transmission.
- `docs/PROJECT_CONTEXT.md` — Record round 21 snapshot integrity completion and the pending independent review.
- `CHANGELOG.md` — Record round 21 review preparation and integrity evidence.
- `.reviews/IP-06C/round_21_review.md` — Preserve Copilot's complete IP-06C round 21 report: FAIL with a verified late accepted-review replay branch that loses plan-drift evidence; the run-plan binding fix is verified.
- `.reviews/IP-06C/round_21_stderr.log` — Preserve the Copilot CLI organization-policy notice and session completion metadata.
- `.reviews/IP-06C/round_21_exit_status.txt` — Record the required review process exit status, 0.
- `.reviews/IP-06C/round_21_integrity_after.json` — Record matching candidate/review-input hashes, HEAD, tracked diff, unrelated-file exclusion, and two Ruff cache additions in the snapshot.
- `.reviews/IP-06C/round_21_assessment.md` — Validate R21-F01 as a residual of R20-F02, independently reproduce the lost-evidence checkpoint, and record R20-F01 resolved; next is scoped remediation.
- `.reviews/EXECUTION_STATE.md` — Advance the counter to 21/40 and record the justified FAIL, finding classification, direct reproduction, and round 22 gate.
- `docs/PROJECT_CONTEXT.md` — Record round 21 FAIL and retain IP-06D/IP-06E gates.
- `CHANGELOG.md` — Record the round 21 outcome and assessment.
- `CHANGELOG.md` — Record the final candidate validation checkpoint.
- `CHANGELOG.md` — Record the run-start race fix and its regression coverage.
- `.reviews/WORKFLOW.md` — Apply the Owner's authorization as an IP-06C-only extension to 40 total attempts while preserving rounds 01–20; keep the default 20-attempt limits for other steps and integration.
- `.reviews/EXECUTION_STATE.md` — Resume IP-06C at 20/40, record historical evidence that run-plan binding was absent in prior snapshots but the exact request sequence was not tested, and authorize remediation before round 21.
- `docs/PROJECT_CONTEXT.md` — Record the new 40-attempt authorization, historical finding comparison, and remediation/review handoff while keeping IP-06D gated.
- `CHANGELOG.md` — Record the Owner-authorized IP-06C round-limit extension and status update.
- `.reviews/IP-06C/round_20_assessment.md` — Validate both round 20 findings as in-scope defects, document reproductions and integrity, and stop IP-06C at the 20/20 attempt limit without qualification.
- `.reviews/IP-06C/round_20_review.md` — Preserve Copilot's final IP-06C review report: FAIL with missing ready-run plan binding and lost final-replay plan-drift evidence; the 281-test suite and static checks pass.
- `.reviews/IP-06C/round_20_integrity_after.json` — Record unchanged candidate and review-history hashes and the four ignored Ruff cache files added to the isolated snapshot during review.
- `.reviews/EXECUTION_STATE.md` — Record round 20's FAIL, VALID finding assessments, the exhausted limit, and the stop condition before IP-06D/IP-06E.
- `docs/PROJECT_CONTEXT.md` — Record that IP-06C remains unqualified after the final FAIL and requires new Owner authorization for another bounded remediation/review cycle.
- `CHANGELOG.md` — Record the round 20 assessment and final execution status.
- `.reviews/IP-06C/round_20_integrity_before.json` — Record matching source/snapshot HEAD, tracked diff, candidate and review-history hashes, and the 34,993-file snapshot manifest before the final Copilot invocation.
- `.reviews/EXECUTION_STATE.md` — Record the final attempt's pre-review integrity result and authorized fresh-session execution requirement.
- `CHANGELOG.md` — Record the round 20 pre-review integrity checkpoint.
- `.reviews/IP-06C/round_20_prompt.md` — Prepare the final fresh full-step IP-06C review with the round 18 disputed findings/counter-evidence and round 19 setup failure in its history.
- `.reviews/IP-06C/snapshot_round_16` — Create the isolated final-attempt candidate from unchanged round 18 implementation code, including round 19's empty report, stderr, assessment and integrity artifacts; exclude the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Reserve the final independent review attempt at 20/20 and record the required fresh-session execution route.
- `docs/PROJECT_CONTEXT.md` — Record 19 completed review attempts and the final attempt 20/20, retaining the IP-06D gate.
- `CHANGELOG.md` — Record the final round 20 prompt, snapshot, and attempt checkpoint.
- `.reviews/IP-06C/round_19_assessment.md` — Classify round 19 as a fresh-session setup failure after Copilot could not write its session ownership record; no independent verdict or candidate finding was produced.
- `.reviews/IP-06C/round_19_stderr.log` — Preserve Copilot's read-only filesystem error from session registration; stdout report remains empty.
- `.reviews/IP-06C/round_19_integrity_after.json` — Record matching pre/post candidate, history, prompt, HEAD, diff, and 34,987-file snapshot integrity after the failed invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 19's setup-only failure and reserve attempt 20/20 as the final IP-06C review.
- `docs/PROJECT_CONTEXT.md` — Record that round 19 produced no verdict and round 20 is the final authorized attempt, with IP-06D still gated on PASS.
- `CHANGELOG.md` — Record the round 19 setup failure, integrity assessment, and final-attempt handoff.
- `.reviews/IP-06C/round_19_integrity_before.json` — Record matching source/snapshot HEAD, tracked diff, seven candidate files, relevant review-history hashes, and the 34,987-file isolated snapshot manifest before Copilot.
- `.reviews/EXECUTION_STATE.md` — Record the completed round 19 pre-review integrity check and the required fresh-session Copilot invocation.
- `CHANGELOG.md` — Record the round 19 integrity and execution-state checkpoint.
- `.reviews/EXECUTION_STATE.md` — Advance IP-06C to the pending round 19 attempt (19/20) and require final source/snapshot integrity verification immediately before the fresh Copilot invocation.
- `docs/PROJECT_CONTEXT.md` — Record the round 19/20 review handoff and isolated snapshot path while keeping IP-06D gated on a justified IP-06C PASS.
- `CHANGELOG.md` — Record the round 19 invocation checkpoint update.
- `.reviews/IP-06C/round_19_prompt.md` — Prepare the fresh full-step IP-06C round 19 review with round 18 report/assessment history and independently testable counter-evidence for all three disputed findings.
- `.reviews/IP-06C/snapshot_round_15` — Create the isolated round 19 candidate from the reviewed round 18 source, including the round 18 report, assessment, and integrity artifacts while excluding the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record round 19 prompt/snapshot preparation and the source/snapshot integrity checkpoint before the next independent review.
- `docs/PROJECT_CONTEXT.md` — Point the IP-06C round 19 handoff to its prepared isolated snapshot.
- `CHANGELOG.md` — Record the round 19 prompt, isolated snapshot, and pre-review state update.
- `.reviews/IP-06C/round_18_assessment.md` — Assess round 18's three reproduced observations against the design and actual runner gates; classify one as optional hardening and two as invalid findings, and request a counter-evidence-based round 19 re-review without changing source.
- `.reviews/IP-06C/round_18_review.md` — Preserve Copilot's original round 18 FAIL report unchanged; the corresponding assessment rejects its verdict based on the distinct historical-read, advancement, and stale-request contracts.
- `.reviews/IP-06C/round_18_integrity_after.json` — Record that the round 18 review left the source and isolated 34,982-file snapshot unchanged.
- `.reviews/EXECUTION_STATE.md` — Record the round 18 FAIL assessment, local reproduction evidence, unchanged candidate integrity, and round 19 re-evaluation checkpoint at 18/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update IP-06C to 18/20, summarize the round 18 assessment, and retain the IP-06D gate.
- `CHANGELOG.md` — Record the round 18 independent result, assessment, and project-state updates.
- `peach/decisions.py` — Resolve IP-06C round 17 direct-replay identity gaps by sharing the runner command-ID parser and binding review and accepted events to their envelope/decision step; preserve the existing generic `decision` phase only with action and plan-lineage checks.
- `peach/runner.py` — Emit event-specific command-ID phases for accepted and rejected decisions so new replay records identify their lifecycle event.
- `tests/test_runner_stages.py` — Add direct-loader regressions for wrong-step review/acceptance events, the accepted review validator, wrong accepted event type, and compatible legacy decision IDs.
- `tests/test_step_acceptance.py` — Give direct decision fixtures runner-shaped command IDs so their synthetic replay history meets the accepted audit identity contract.
- `.reviews/IP-06C/round_17_assessment.md` — Record the legacy `decision` command-phase compatibility discovered during remediation without changing the original independent report or verdict.
- `.reviews/EXECUTION_STATE.md` — Record completed round 17 remediation, 281 passing combined tests, final self-review, and the round 18 review handoff.
- `docs/PROJECT_CONTEXT.md` — Record the round 17 finding remediation and validation, with IP-06D still gated on an IP-06C PASS.
- `CHANGELOG.md` — Record the round 17 direct-replay remediation and validation.
- `.reviews/EXECUTION_STATE.md` — Record the prepared isolated round 18 snapshot and prompt, the 18/20 attempt checkpoint, and the required before/after integrity checks.
- `CHANGELOG.md` — Record the round 18 review preparation checkpoint.
- `.reviews/IP-06C/round_18_prompt.md` — Prepare the fresh IP-06C round 18 review prompt with the full prior history and direct replay identity checks.
- `.reviews/IP-06C/snapshot_round_14` — Create the isolated round 18 candidate snapshot, including the current seven candidate files and round 17 report/assessment artifacts while excluding the unrelated user file.
- `.reviews/IP-06C/round_18_integrity_before.json` — Record source and snapshot HEAD/status/diff, candidate-file hashes, prompt/history hashes, and the complete snapshot manifest before Copilot review.
- `CHANGELOG.md` — Record the round 18 prompt, isolated snapshot, and pre-review integrity manifest.
- `.reviews/IP-06C/round_17_review.md` — Record Copilot's IP-06C round 17 `VERDICT: FAIL`; the round 17 assessment independently reproduces mismatched command-derived step identities in direct accepted-result replay.
- `.reviews/IP-06C/round_17_assessment.md` — Classify the direct replay command-identity gap as VALID, compare it with rounds 14 and 16, confirm unchanged review integrity, and authorize focused remediation before round 18.
- `.reviews/IP-06C/round_17_integrity_after.json` — Record matching source and isolated snapshot integrity after independent review, including the 34,976-file manifest and unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Advance IP-06C to 17/20, record the round 17 FAIL assessment and reproduced finding, and set remediation plus round 18 as the next checkpoint.
- `docs/PROJECT_CONTEXT.md` — Record the round 17 review result and pending direct replay remediation; keep IP-06D gated on a justified IP-06C PASS.
- `CHANGELOG.md` — Record the round 17 review, assessment, integrity, execution-state, and project-context updates.
- `peach/runner.py` — Remediate IP-06C round 16 by checking handover replay lifecycle ownership, revalidating the candidate after attempt-lease acquisition, retaining complete plan-drift evidence including handover packets and receipts, and routing review/acceptance commit-time plan races to source-linked checkpoints.
- `tests/test_runner_stages.py` — Add seven IP-06C round 16 regressions for forged handover actor/stage/step identity, candidate mutation at self-review/test lease acquisition, reviewer and handover turn drift evidence, and review/acceptance commit drift; all seven new regressions pass and the 280-test combined suite passes.
- `docs/PROJECT_CONTEXT.md` — Record the round 16 FAIL assessment, four valid findings, completed 280-test validation, and round 17 handoff.
- `.reviews/EXECUTION_STATE.md` — Advance IP-06C to the round 16 remediation checkpoint and record focused and 280-test combined results, static checks, and the round 17 next action.
- `CHANGELOG.md` — Record the round 16 remediation, seven regressions, 280 passing combined tests, and passing Ruff, in-memory compilation, whitespace, and diff checks.
- `.reviews/EXECUTION_STATE.md` — Record the prepared round 17 isolated snapshot and prompt, with attempt 17 pending invocation.
- `CHANGELOG.md` — Record the round 17 pre-review execution-state checkpoint.
- `peach/runner.py` — Remediate IP-06C round 15 plan-drift findings by revalidating confirmed plan sources after actor preflights and turns, creating durable fresh-run drift checkpoints, and blocking final handover confirmation when the plan changes.
- `tests/test_runner_stages.py` — Add eleven IP-06C round 15 regressions for fresh-run, implementation, repair, reviewer-family, acceptance, and handover plan drift; all eleven focused tests and the 273-test combined suite pass.
- `docs/PROJECT_CONTEXT.md` — Record the round 15 remediation and validation, the pending round 16 independent review, and the ready-resume carry-forward to IP-06D.
- `CHANGELOG.md` — Record the round 15 implementation, regression coverage, 273 passing combined tests, and passing Ruff, in-memory compilation, whitespace, and diff checks.
- `docs/PROJECT_CONTEXT.md` — Record the current IP-06C round 14 remediation status and the owner's authorization to continue independent reviews under the original 20-round limit.
- `CHANGELOG.md` — Record the project-context status update and the authorized IP-06C review continuation.
- `docs/PROJECT_CONTEXT.md` — Record IP-06C round 15 FAIL assessment, the two plan-drift remediations pending, and the IP-06D resume carry-forward.
- `CHANGELOG.md` — Record the updated project-context handoff and round 15 assessment.
- `peach/decisions.py` — Resolve IP-06C round 14 direct accepted-result replay gaps by binding present review-event attempt IDs to their retained envelopes in both replay validators, while allowing legacy events with no attempt ID.
- `peach/runner.py` — Resolve IP-06C round 14 candidate-boundary and plan-drift findings by checking the sealed candidate after fix and normal/dispute/follow-up reviewer preflights, and preserving source-linked plan-drift previews in blocked reconciliation checkpoints.
- `tests/test_runner_stages.py` — Add six IP-06C round 14 regressions for direct replay attempt IDs, fix preflight drift, all three reviewer preflight paths, and substantive plan-drift checkpoint evidence; all six focused tests and the 262-test combined suite pass.
- `CHANGELOG.md` — Record the IP-06C round 14 remediations, six regressions, 262 passing combined tests, and passing Ruff, in-memory compilation, whitespace, and diff checks.
- `peach/runner.py` — Close IP-06C round 12 findings by aligning merged repair evidence with its audit event, rechecking accepted candidate seals before next-step dispatch and after coder/handover preflight, and pausing dispute-review drift before disposition publication or follow-up review.
- `tests/test_runner_stages.py` — Add five regressions for merged repair-context reload, accepted-prefix and coder-preflight drift, handover preflight drift, and dispute-review mutation with retained findings and submission evidence; the combined 256-test suite passes.
- `CHANGELOG.md` — Record the IP-06C round 12 remediation and validation; Ruff lint/format, in-memory Python compilation, whitespace, and `git diff --check` checks pass. Independent review round 13 is next.
- `peach/runner.py` — Close IP-06C round 11 findings by verifying the accepted candidate seal before final replay, excluding prior accepted coder sessions from normal and dispute reviewer preflights, and pausing repeated candidate/finding disputes with their submission and review evidence retained.
- `tests/test_runner_stages.py` — Add regressions for candidate drift during final replay, prior coder reuse across normal/dispute/follow-up reviewer roles, and no-progress escalation before another dispute cycle. Five focused regressions and the combined 251-test suite pass.
- `CHANGELOG.md` — Record the IP-06C round 11 remediation and validation; Ruff format/check, Python compilation, and `git diff --check` pass. Independent review round 12 is next.
- `peach/runner.py` — Remediate IP-06C round 09 findings by retaining repair obligations across failures and Owner rejection, enforcing fresh reviewer and dispute-review sessions across the run, orchestrating evidence-bound independent dispute review with a fresh follow-up review, pausing repeated candidate/finding states, and preflighting exact coder continuations before repair and handover with replay-checked evidence.
- `peach/state.py` — Add runner-owned dispute submission and dispute-review lifecycle transitions and support the IP-06C stage sequence in durable lifecycle replay.
- `peach/decisions.py` — Gate dispute lifecycle records to the configured runner and retain each review binding's attempt ID on its audit event.
- `tests/test_runner_stages.py` — Cover the round 09 context, reviewer uniqueness, dispute, no-progress, exact continuation, and replay paths, including repeated review findings on an unchanged candidate and tampered review-event attempt IDs; the combined focused suite passes 246 tests.
- `CHANGELOG.md` — Record IP-06C round 09 remediation and validation; Ruff lint/format, Python compilation, and `git diff --check` pass. Independent review attempt 10 is next.
- `peach/runner.py` — Address IP-06C round 05 findings by preflighting and rejecting reused or wrong-scope coder sessions before implementation, verifying the sealed candidate after evaluation preparation and before checks, and carrying repair context plus its artifact reference through repair failures and repair-limit checkpoints.
- `tests/test_runner_stages.py` — Add regressions for prelaunch coder-session reuse/scope, missing implementation handback identity, candidate mutation during evaluation preparation, repair timeout/missing/malformed handbacks, and repair-limit context retention; ten focused regressions and the combined 236-test suite pass.
- `CHANGELOG.md` — Record IP-06C round 05 remediation and verification; Ruff lint/format, in-memory Python compilation, and `git diff --check` pass; independent review round 06 remains pending.
- `peach/runner.py` — Remediate IP-06C round 04 findings by validating the evaluation workspace before checks, rejecting coder-session reuse across accepted steps, persisting and rebuilding rejection repair context, and classifying missing or malformed role outputs in recovery checkpoints.
- `peach/state.py` — Add the runner-owned `repair_context_saved` lifecycle transition so rejection repair context has an authenticated audit reference.
- `peach/decisions.py` — Require the configured runner identity for persisted repair-context lifecycle events.
- `tests/test_runner_stages.py` — Add regressions for wrong-workspace checks, reused coder sessions, rejection-context recovery including interrupted context logging, and explicit missing/malformed self-review output metadata; six focused regressions and the combined 229-test suite pass.
- `CHANGELOG.md` — Record IP-06C round 04 remediation and verification; Ruff lint/format, in-memory Python compilation, and `git diff --check` pass; independent review remains pending.
- `peach/decisions.py` — Close IP-06B round 18's replay blocker by validating every lifecycle event timestamp as parseable, canonical UTC and non-future before accepting lifecycle history.
- `tests/test_step_acceptance.py` — Reject malformed/future timestamps across run-start, evaluation, review, acceptance and held/active resume history, and malformed rejection timestamps; focused suite passes 89 tests.
- `tests/test_raw_log_expiry.py` — Verify schema-v1 migration-restored lifecycle records with malformed or future timestamps are rejected by decision replay; raw-log suite passes 88 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 18 FAIL, its timestamp finding and remediation, 89/134/88 passing suites, and round 19 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record the round 18 timestamp remediation, regression coverage, validation results, and round 19 review handoff.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 19 PASS, its independent results and style-only note, and the combined IP-06A/B gate with 311 passing regression tests and integration review pending.
- `CHANGELOG.md` — Record IP-06B round 19 PASS and the integration-review handoff.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06A/B integration round 01 PASS, the independent 311-test and five-probe results, and two low non-blocking recommendations; close this task's gate and stop before IP-06C.
- `CHANGELOG.md` — Record the completed IP-06A/B integration quality gate and its non-blocking recommendations.
- `peach/runner.py` — Add the IP-06C synchronous candidate-bound stage runner for implementation, same-session self-review and repair, cumulative checks, independent review, evidence-based acceptance or Owner rejection, held checkpoints, and verified next-step handover; reject stale plan/workspace inputs before launch and stop on all configured bounds.
- `peach/state.py` — Add runner-owned lifecycle transitions and resumable active-stage identities for implementation, self-review, checks, and handover.
- `peach/decisions.py` — Require runner ownership of the new stage events when replaying decision history.
- `tests/test_runner_stages.py` — Exercise repair/review/acceptance/handover, Owner feedback, self-review findings and blocked reports, candidate drift, ordered-step validation, single-attempt ownership, configured loop stops, and missing, stale, or incomplete handbacks; 17 tests pass.
- `tests/test_step_acceptance.py` — Allow the runner-stage fixture to bind verified reviews to the exact coder session used by each synthetic attempt.
- `CHANGELOG.md` — Record the IP-06C implementation candidate, 216 passing combined regressions, and self-review result; independent review remains pending.
- `peach/runner.py` — Remediate IP-06C round 02 findings: replay final acceptance without role work, fail closed on interrupted repairs while retaining structured repair context, revalidate retained handover packet and receipt bindings, allow same-revision presentation lineage, and checkpoint bounded provider failure metadata.
- `peach/decisions.py` — Add validated loading of an accepted step result so final-step recovery reuses the immutable review and decision records.
- `tests/test_runner_stages.py` — Add eight round 02 regressions for final replay, held runs, repair recovery, handover replay, presentation lineage, and provider errors; 25 runner-stage tests and the combined 224-test regression run pass.
- `tests/test_step_acceptance.py` — Close the SQLite connection in the malformed-stage regression; the test passes with `ResourceWarning` treated as an error.
- `CHANGELOG.md` — Record IP-06C round 02 remediation and verification; independent round 03 review is pending.
- `peach/decisions.py` — Address IP-06B round 17's automatic-criterion evidence finding with a registered current/persisted authority contract, decision-v3 attestations, replay and commit revalidation, and read compatibility for legacy decision-v2 records; keep the product authority registry empty and fail closed.
- `peach/state.py` — Address IP-06B round 17's lifecycle findings: restrict held `run_resumed` events to `mark_run_resumable()`, bind pause actors to the durable run-start actor inside the transaction, compare idempotent end-retry evidence exactly, and write/validate run-end timestamps against authoritative `ended_at`.
- `tests/test_step_acceptance.py` — Add regressions for unregistered automatic criterion evidence, persisted authority revocation, foreign held-checkpoint actors, authoritative end-time replay, and legacy decision-v2 reads; focused suite passes 87 tests.
- `tests/test_raw_log_expiry.py` — Verify default and explicit run-end event timestamps equal stored `ended_at`, and mismatched end-retry evidence is rejected; raw-log suite passes 87 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 17's four high findings, remediation evidence, 87/134/87 passing suites, and round 18 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record round 17's remediation, regressions, and updated review handoff.
- `peach/state.py` — Close IP-06B round 16 migration and retry findings: schema-v1 terminal history must contain exactly one recognized final event matching the run version/stage and durable runner, with contiguous history and a trustworthy non-future end timestamp; malformed legacy histories now abort migration transactionally. Pause retries validate the original runner, version, command ID, and evidence before returning an existing event.
- `peach/decisions.py` — Reject replay of `run_ended` events with malformed, noncanonical, or future UTC timestamps.
- `tests/test_raw_log_expiry.py` — Cover missing, multiple, post-terminal, mismatched-stage, wrong-actor, malformed-time, and future-time v1 migration evidence, migration rollback, and exact pause-retry parameters; raw-log suite passes 87 tests.
- `tests/test_step_acceptance.py` — Verify malformed, noncanonical, and future run-end timestamps fail both lifecycle validation and accepted-step replay; focused suite passes 83 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 16 FAIL findings and the self-reviewed round 17 candidate, 83/134/87 passing tests, and rounds 17–20 as remaining under the twenty-round authorization.
- `CHANGELOG.md` — Record the round 16 remediation and round 17 review handoff.
- `peach/state.py` — Fix IP-06B round 15 terminal-transition blockers: only the canonical `run_ended` event may target a terminal stage, a run cannot accept another terminal event after it ends, and schema-v1 migration converts recognized legacy terminal events to replayable `run_ended` events while preserving their version, command ID, actor, and timestamp.
- `tests/test_raw_log_expiry.py` — Add direct regressions for generic terminal transitions, duplicate run-end transitions, and schema-v1 terminal migration replay; the raw-log suite passes 85 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 15's FAIL findings and remediation, current 83/134/85 passing tests, and round 16 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record the IP-06B round 15 remediation and round 16 handoff.
- `peach/decisions.py` — Fix IP-06B round 14's review-recording race by locking the sealed candidate and confirmed-plan source and revalidating runtime-review provenance, candidate identity, and plan bytes inside the SQLite commit callback.
- `peach/state.py` — Reject malformed persisted and migrated lifecycle stages without normalization; bind live and direct `run_ended` commits to the durable `run_started` actor and full history; require idempotent end retries to match terminal stage, timestamp, actor, and original expected version.
- `tests/test_step_acceptance.py` — Add commit-boundary regressions for candidate and plan drift during review recording, reviewer-authority revocation, and noncanonical current-state stages; the focused suite passes 83 tests.
- `tests/test_state_store.py` — Verify a whitespace-padded persisted stage blocks reads and transitions.
- `tests/test_raw_log_expiry.py` — Verify original run-end actor and exact retry checks, direct-transition actor rejection, and schema-v1 migration failure on malformed stage data; the raw-log suite passes 85 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 14's FAIL findings and remediation, current 83/134/85 test results, and round 15's pending handoff under the twenty-round authorization.
- `CHANGELOG.md` — Record the IP-06B round 14 remediation and round 15 review handoff.

## 2026-12-08

- `peach/state.py` — Reject normalized stage aliases in public hold/resume APIs and require live resume actors to match the durable `run_started` actor before committing.
- `peach/decisions.py` — Enforce accepted-prefix and next-step history before persisting reviews; carry review history across presentation-only plan records in the same execution revision while retaining exact evaluation binding.
- `peach/review.py` — Validate the confirmed plan's current presentation chain before reusing historical review and disposition evidence; preserve exact evaluation and candidate checks.
- `tests/test_step_acceptance.py` — Add regressions for public stage aliases, future-step live reviews, and review/finding continuity through plan presentation carry-forward and fresh acceptance; focused suite passes 79 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the round 13 FAIL findings, self-reviewed fixes, 79/133/83 passing tests, static checks, and round 14 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record the round 13 IP-06B fixes, regressions, validation results, and round 14 handoff.
- `peach/state.py` — Reject noncanonical lifecycle stages before transition processing so SQLite state and audit events retain the same lowercase stage.
- `peach/decisions.py` — Fix IP-06B round 12 replay blockers by requiring canonical stages and a runner-bound run end, validating every saved evaluation and its review/runtime evidence, and fencing evaluation commits with candidate/plan locks and final checks.
- `peach/checks.py` — Define and enforce the scratch-root ancestor trust boundary; shared writable ancestors require the sticky bit, including UID-mapped temporary directories.
- `tests/test_step_acceptance.py` — Add regressions for forged lifecycle stages and run-end actors, undecided evaluations with missing candidate seals, and candidate/plan drift before evaluation commits; the focused suite passes 76 tests.
- `tests/test_state_store.py` — Verify transitions reject uppercase and whitespace-padded stage values; included in the 133-test adjacent suite.
- `tests/test_candidate_checks.py` — Verify a writable non-sticky scratch ancestor is rejected; included in the 133-test adjacent suite.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 12 FAIL findings, their remediation and scratch trust boundary, 76/133/83 test results, passing static checks, and round 13 as pending under the 20-round authorization.
- `CHANGELOG.md` — Record the round 12 remediation, regressions, and updated review handoff.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's choice to use the current local OS account (UID 1000, `yu`) as both project Owner and operator under the approved local-control design, and raise the total IP-06B independent-review cap from ten to twenty rounds while retaining the existing Copilot data-export scope.
- `CHANGELOG.md` — Record the current-account identity decision and the additional ten authorized IP-06B review rounds.
- `peach/decisions.py` — Address IP-06B round 10 replay-order and presentation-only plan findings, add the fail-closed human-response authority interface, and fix round 11 so valid final `run_ended` events preserve accepted-prefix replay while malformed or nonfinal end events remain rejected.
- `peach/checks.py` — Reopen confirmed check contracts against the exact immutable plan record they cite so presentation-only carry-forward does not invalidate historical evidence; live execution still reconciles the current plan path.
- `peach/plan.py` — Expose exact immutable confirmed-plan loading for historical evidence validation while retaining current-source reconciliation for live execution.
- `tests/test_step_acceptance.py` — Add replay regressions for accepted-step re-evaluation, future-step skipping, presentation-only carry-forward, human-response enforcement, and run-end replay; update a malformed-history fixture to decision schema v2; focused suite passes 72 tests.
- `tests/test_candidate_checks.py` — Verify historical contracts reopen against exact plan records after presentation carry-forward or source removal while current-plan loading still requires reconciliation; adjacent suites pass 131 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 11 FAIL and its run-end replay finding, the self-reviewed fix, 72/131/83 checks, the shared-object snapshot failure, and the self-contained Git snapshot recipe; rounds 12–20 remain authorized.
- `CHANGELOG.md` — Record the round 11 run-end replay repair, regression tests, validation, environment limitation, and round 12 handoff.
- `peach/decisions.py` — Fix IP-06B round 09's replay runner-policy inconsistency by deriving the canonical runner from `run_started`, requiring explicit live runner IDs to match it, and validating every evaluation actor.
- `tests/test_step_acceptance.py` — Add a replay regression for a runner change after run start and verify the live API rejects the same policy; the focused suite passes 64 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 09 FAIL, its runner-policy finding and probe-output discrepancy, the remediation and 64/131/83 validation results, and round 10 as the final authorized review.
- `CHANGELOG.md` — Record the round 09 replay runner fix, regression coverage, and final review gate.
- `peach/decisions.py` — Fix IP-06B round 08 replay blockers by requiring exact held-checkpoint restoration and a terminal decision before any same-step evaluation replacement.
- `tests/test_step_acceptance.py` — Add regressions for mismatched resume replay and undecided, reviewed, or late-terminal evaluation replacement; the focused suite passes 63 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 08 FAIL and its two replay blockers, the remediation and 63/131/83 validation results, the persistent `TMPDIR` test setup, and round 09 pending under the Owner-authorized ten-round maximum.
- `CHANGELOG.md` — Record the round 08 replay blockers, remediation, validation results, and current review gate.
- `peach/state.py` — Fix the IP-06B round 07 source-stage bypass by sharing the decision lifecycle transition table with transaction-time state validation and requiring resume to restore the exact persisted checkpoint.
- `peach/decisions.py` — Check each proposed review, evaluation, rejection or acceptance against its permitted source stage; validate lifecycle order before accepted-prefix replay so persisted terminal decisions cannot contradict their preceding stage.
- `tests/test_step_acceptance.py` — Add wrong-stage decision and StateStore guards, exact-checkpoint resume and malformed replay regressions; focused suite passes 60 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 07 FAIL and its direct live/replay probe, the remediation candidate and 60/131/83 passing self-review suites, and round 08 pending under the Owner-authorized ten-round maximum.
- `CHANGELOG.md` — Record the round 07 lifecycle-source blocker, fixes, validation results and current review gate.
- `peach/state.py` — Require active resume targets to match the latest persisted active checkpoint, while retaining the explicit restart-at-ready path; verify audit history still matches the held state before committing.
- `peach/decisions.py` — Fix IP-06B round 06 blockers by preventing replacement of undecided evaluations, validating historical rejection candidate/plan/contracts bindings, and fencing rejection commits with candidate/plan locks and transaction-time rechecks.
- `tests/test_step_acceptance.py` — Add regressions for invalid resume targets, unfinished/reviewed evaluation replacement, forged rejection history, and candidate/plan drift at rejection commit; focused suite passes 58 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the round 06 FAIL findings, remediation and self-review evidence (58/131/83 tests), the reusable Copilot invocation, and round 07 pending under the Owner-authorized ten-round cap.
- `CHANGELOG.md` — Record round 06 blocker remediation, regression coverage and the current review gate.
- `peach/decisions.py` — Fix IP-06B round 05 findings by requiring Owner-covered finding IDs in review order, binding the initial `run_started` actor to the configured runner, and validating decision lifecycle event types and predecessor stages.
- `tests/test_step_acceptance.py` — Add round 05 regressions for override replay ordering, foreign run starts, unknown lifecycle events, and invalid review/rejection transitions; 52 focused tests pass.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's authorization for up to ten total IP-06B review rounds, superseding the original five-round cap while preserving the existing data-export scope.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 05 blocker remediation, 52/131/83 passing tests, the revised ten-round ceiling, and round 06 as pending for the current candidate.
- `CHANGELOG.md` — Record the round 05 fixes, regression tests, and updated Owner authorization.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 05 **FAIL**, its three unresolved lifecycle/replay blockers, 46/131/83 passing test results, the final review-round limit, review artifacts, and the verified Copilot CLI invocation through round 05.
- `CHANGELOG.md` — Record the IP-06B round 05 final permitted review and stop condition.
- `peach/state.py` — Make active resume transitions exclusive to `resume_run`, restrict resumable checkpoint markers to held stages, verify the preceding held stage inside the state transaction, and reject direct active-resume transitions.
- `peach/decisions.py` — Revalidate runtime-review and cumulative authorities inside the acceptance transaction; validate the complete terminal/review event order during accepted-prefix replay; bind active resumes to the configured runner.
- `tests/test_step_acceptance.py` — Add round 04 regressions for pause-helper and generic-transition resume bypasses, runner-bound resume, post-acceptance rejection/review history, and authority revocation before commit; 46 focused tests pass.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 04 FAIL, remediation and validation, the remaining non-blocking sticky-directory recommendation, round 05 as the final permitted review, and the Copilot invocation's four completed IP-06B rounds.
- `CHANGELOG.md` — Record IP-06B round 04 fixes, self-review and validation status.
- `peach/decisions.py` — Fix IP-06B round 03 blockers for held-run advancement, runner-bound PASS actors, candidate/plan commit races, quarantined historical seals and malformed accepted-history evidence; add transaction-time rechecks and preserve fail-closed product authorities.
- `peach/candidate.py`, `peach/plan.py`, and `peach/state.py` — Add durable workspace identity and quarantine validation, candidate and confirmed-plan transaction locks, a persisted active resume transition, and a state-transaction pre-commit validation callback.
- `tests/test_step_acceptance.py` — Add round 03 blocker regressions for paused/resumed runs, actor forgery, candidate/plan races, quarantined and wrong-workspace seals, and malformed historical evidence; 39 focused tests pass.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 03 FAIL, the remediation candidate, 39 focused / 131 adjacent / 83 raw-log tests, static checks, review artifacts and the reusable Copilot CLI invocation under the Owner's data-export authorization.
- `CHANGELOG.md` — Record IP-06B round 03 fixes, self-review and validation status.
- `peach/decisions.py` — Fix IP-06B round 02 blockers by validating the complete run lifecycle, persisting evaluation policy, retaining runtime review provenance, and replaying historical review and cumulative-check evidence through the exact registered authorities.
- `tests/test_step_acceptance.py` — Add round 02 regression coverage for repeated run starts, revoked review/check authorities, candidate-mismatched receipts, unapproved historical approvers and reordered acceptance history; 22 focused tests pass.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 02 FAIL, remediation and validation results; clarify the verified Copilot invocation and writable snapshot recipe for rounds 01–03.
- `CHANGELOG.md` — Record the IP-06B round 02 implementation, regression tests and review status.
- `peach/decisions.py` — Fix IP-06B round 01 blockers by requiring exact registered authority instances, sealing cumulative evidence, verifying live candidate seals, requiring started-run history and revalidating full accepted-prefix evidence. Product acceptance remains fail-closed until qualified authorities are registered.
- `tests/test_step_acceptance.py` — Add regression tests for the round 01 blockers, actual candidate seals and the default unregistered-authority boundary; isolate test-only authority registration to transaction-path tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 01 FAIL, remediation, 16 focused and 131 adjacent tests, fail-closed product authority status, and confirmation that the documented Copilot invocation completed round 01.
- `CHANGELOG.md` — Record the IP-06B round 01 review fixes, regression tests and validation results.
- `peach/decisions.py` — Add IP-06B evaluation, latest-review, cumulative-check, criterion, approval, owner-override and rejection validation with version-guarded decision persistence.
- `tests/test_step_acceptance.py` — Cover zero-finding PASS, dismissed findings followed by a fresh clean review, Owner-only non-PASS, durable rejection, stale responses, cumulative checks, mandatory criteria and approvals.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the IP-06B implementation candidate, self-review checks, review-pending status, and the unqualified product cumulative-check authority boundary.
- `CHANGELOG.md` — Record the IP-06B decision transaction implementation and its validation status.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's scoped authorization to send PEACH review snapshots and prompts to Copilot for IP-06A/B and integration review.
- `peach/review.py` — Address IP-06A round 03 blockers and round 04 recommendations with cross-round identity/evaluation lineage, bound disposition evidence, immutable settled decisions, canonical UTC timestamps and normalized artifact cleanup errors.
- `tests/test_review_protocol.py` — Add negative coverage for reused attempts/sessions, candidate/evaluation reuse, disposition evidence scope, stale/noncanonical records, duplicate IDs, size limits, timestamp normalization and cleanup-error translation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the IP-06A round 03 FAIL, round 04 PASS on its candidate, round 05 PASS on the current candidate, 28/20/83 test results, the non-blocking test-hardening recommendation and the confirmed Copilot invocation/workspace recipe.
- `CHANGELOG.md` — Record the scoped Copilot disclosure authorization, IP-06A review findings/fixes and the round 05 PASS for the current candidate.
- `.gitignore` — Exclude the required `.reviews/` independent-review artifact directory from Git tracking.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's acceptance of the bounded IP-05E account/billing evidence limits and authorization to start IP-06A/B.
- `peach/review.py` — Bind review verdicts and findings to exact evaluations, require complete ordered finding history, and add canonical immutable review artifact persistence with integrity checks.
- `tests/test_review_protocol.py` — Cover current-candidate PASS/FAIL consistency, stale bindings, finding dispositions, fresh review after dismissal, ordered history, evidence retention, and malformed records.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the Owner Review acceptance, IP-06A implementation checks, incomplete Copilot invocations, and the external-review approval blocker.
- `CHANGELOG.md` — Record the review-artifact ignore rule, Owner Review decision, IP-06A implementation/tests, and interim validation status.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the independent IP-05E PASS for a supervised synthetic subscription pilot, preserve its account/billing limits, and hand off to Owner Review before IP-06.
- `docs/HUMAN_DECISIONS.md` — Record the independent pilot-scope PASS and leave Owner acceptance of Copilot's account/billing evidence limits pending.
- `CHANGELOG.md` — Record the IP-05E independent review outcome and Owner Review handoff.
- `docs/SYSTEM_DESIGN_20261203.md` — Align executable-version evidence with the Owner's instruction: record each observed runtime, assess relevant behavior changes, and avoid an implicit user-facing version pin.
- `docs/HUMAN_DECISIONS.md` — Label the decision summary's original V-01 PASS as the 2026-12-03 trial scope.
- `CHANGELOG.md` — Record the runtime-version and historical-scope clarifications.
- `docs/HUMAN_DECISIONS.md` — Clarify that the failed current Copilot attempt remained delivery-unknown, followed only by one bounded same-scope attempt after a read-only quota check.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Mark the original V-01 PASS as limited to its 2026-12-03 trial and point to the separate IP-05E current-runtime applicability review.
- `CHANGELOG.md` — Record the chronology and historical V-01 scope clarification.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the successful current Copilot 1.0.122 synthetic attempt, sequential host/process/I-O and account/usage pre/post observations, reconcile the Codex auth identity, document local account-binding limits, and preserve PBD-02/V-08 boundaries.
- `docs/HUMAN_DECISIONS.md` — Update A-01 with Codex's exact local auth match, Copilot's current-version success and usage evidence, and the remaining provider-side account identity limit.
- `CHANGELOG.md` — Record the current-version Copilot qualification attempt and updated IP-05E account evidence status.
- `docs/HUMAN_DECISIONS.md` — Reconcile A-01 with the successful synthetic Copilot review, current CLI failed attempt, usage summary and attempt/account binding limits.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the successful Copilot 1.0.121 prompt session and usage evidence, the unsuccessful current 1.0.122 attempt, release-note impact assessment, and remaining IP-05E blockers.
- `CHANGELOG.md` — Record the Copilot reviewer evidence and current-runtime failure reconciliation.
- `docs/HUMAN_DECISIONS.md` — Clarify that the Owner's later IP-05E completion instruction superseded the earlier one-shot stop only for the same synthetic scope, with no open-ended retries.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the bounded authorization interpretation for the two later Copilot checks and the renewed stop after the current-runtime failure.
- `CHANGELOG.md` — Record the bounded retry-authorization clarification.
- `docs/HUMAN_DECISIONS.md` — Record the read-only confirmation that Copilot's saved `/tmp` trust covers the synthetic candidate, without treating it as tool permission or isolation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Add attempt-matched saved-folder-trust evidence and keep inherited grants and OS enforcement explicitly unqualified.
- `CHANGELOG.md` — Record the scoped saved-trust evidence update.
- `docs/HUMAN_DECISIONS.md` — Record the zero global-user-settings observation and its limit for inherited managed/repository policy.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Distinguish Copilot saved folder trust and empty global user settings from a full inherited-grant or effective-policy audit.
- `CHANGELOG.md` — Record the narrower saved-trust and policy-layer evidence.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the final IP-05E fixture, adjacent and full-suite reruns, the unchanged nested dummy-project failures, and exact Ruff/compileall/diff-check results.
- `CHANGELOG.md` — Record the final IP-05E validation rerun and pre-existing failures without changing unrelated files.
- `docs/HUMAN_DECISIONS.md` — Record the owner's exact-folder persistent Codex trust authorization, the CLI update and successful bounded synthetic Codex turn; distinguish local session token metadata from account and billing evidence.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the failed pre-Git trust attempts, synthetic-only Git initialization, updated Codex 0.174.0 successful terminal and matched local session metadata, private receipt, and remaining qualification blockers.
- `CHANGELOG.md` — Record the owner-authorized updated-Codex retry and its bounded evidence.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Clarify that Codex project trust is only a suspected cause of the repeated delivery-uncertain failure, not a confirmed blocker.
- `docs/HUMAN_DECISIONS.md` — Make the proposed trust action conditional on confirming a Codex project-trust gate.
- `CHANGELOG.md` — Record the Codex retry wording correction.

## 2026-12-07

- `docs/HUMAN_DECISIONS.md` — Record the owner's temporary manual-equivalent bootstrap authorization: current user/configured CLI, one role at a time, prompt-only reviewer read-only request, and hardening deferred until after first self-iteration.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Replace VM/rootless isolation as an IP-04B bootstrap prerequisite with supervised same-user process ownership; qualify actual manual CLI modes under IP-05E and place hardened V-05/PBD-02 work at new post-IP-09 step IP-09H.
- `docs/SYSTEM_DESIGN_20261203.md` — Distinguish the owner-authorized supervised bootstrap exception from the retained hardened reviewer-isolation target; clarify that prompt-only behavior is not an access-control boundary.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Define HD-15 bootstrap observations separately from hardened V-05/PBD-02 acceptance.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Defer the rootless and VM candidates for bootstrap while retaining them as possible later hardening research.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner's manual-equivalent scope as an authorization only, with no new provider invocation or qualification evidence.
- `CHANGELOG.md` — Record the owner-directed scope and plan amendment.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Resolve the independent review finding by separating IP-08/IP-09 owner-accepted pilot checkpoints from ordinary V-11/V-12 PASS and keeping IP-09H as the hardening gate.
- `docs/SYSTEM_DESIGN_20261203.md` — Align the HD-15 cutoff through IP-09 and before IP-09H.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Keep the HD-15 workflow scope separate from A-01's limited provider-call authorization.
- `CHANGELOG.md` — Record the independent review fixes to the bootstrap acceptance boundary.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Define a guard-only, attempt-scoped QMP endpoint and disk-based input/output transport so the guest has no host control channel or shared host path.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Correct the VM feasibility status to record a partial Clonezilla initramfs boot under QEMU TCG while keeping a complete Ubuntu guest unproven.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the bounded local QEMU TCG boot probe and its non-product limits.
- `CHANGELOG.md` — Record the QMP boundary clarification and partial VM probe.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the QEMU TCG experiment's observed initramfs stage, exact limits and cleanup.
- `CHANGELOG.md` — Record the bounded VM probe result and removal of its temporary ISO.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Clarify that guest networking was not tested by the QEMU TCG probe.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Clarify that the QEMU TCG probe did not test guest networking.
- `CHANGELOG.md` — Record the corrected network-scope description for the VM probe.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Resolve QMP allowlist wording and require isolated parsing of untrusted guest export disks.
- `CHANGELOG.md` — Record the QMP permission clarification and safe guest-export parsing requirement.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Specify the parser sandbox, read-only output disk, hostile input checks and host-side manifest validation required before importing guest output.
- `CHANGELOG.md` — Record the independent review fix for guest export parser isolation.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Record the verified Ubuntu guest boot and observed guest sandbox prerequisites while keeping product qualification gates open.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Update the VM candidate with the verified Ubuntu boot, guest TUN/userns/Bubblewrap observations and exact process lifecycle limits.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Add signed-image, TCG boot, guest prerequisite and QEMU cleanup evidence with explicit qualification limits.
- `CHANGELOG.md` — Record the signed Ubuntu guest feasibility probe and its bounded evidence.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Require host-side QEMU confinement and attempt-bound immutable guest inputs, isolated scratch/work volumes, restart identity checks and host-verified exports in the VM alternative after independent review findings.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Carry mandatory QEMU host confinement and attempt-bound data transfer into the IP-04B alternative investigation gates.
- `CHANGELOG.md` — Record the independent review fixes to the VM candidate design.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Record the owner's authorization to investigate a virtual-machine alternative when the current host cannot support nested sandboxing, while retaining qualification and IP-06 gates.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Describe a host-controlled, attempt-dedicated guest candidate and its ordered feasibility, security, recovery and provider qualification work; record observed host limits without claiming a working guest.
- `CHANGELOG.md` — Record the proposed virtual-machine investigation and its unqualified status.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Record the owner's selection of a same-UID mandatory rootless sandbox direction and distinguish the direction recorded in the plan from a detailed sandbox design accepted for production; independent security acceptance, implementation, and qualification remain open.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Reconcile IP-04B with the owner's selected same-UID rootless direction and retain independent review, control-surface isolation, identity/policy verification, exact recovery and provider-compatibility gates before production reliance.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the exact renewed synthetic V-01 trial scope and safe account preflight outcome; Codex login alone does not establish subscription/billing, automatic review rejected `/usage` while Copilot showed a terminal setup prompt, and neither new provider request was made. Record the selected IP-04B direction without claiming qualification.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the Copilot terminal setup prompt and automatic-review rejection without bypass, plus single-layer/nested Bubblewrap and systemd probe results with explicit non-product qualification limits.
- `docs/HUMAN_DECISIONS.md` — Reconcile A-01 with the owner's 2026-12-07 authorization for one scoped recheck per primary profile, its account/billing precondition, and the fact that neither request was sent.
- `docs/HUMAN_DECISIONS.md` — Update the A-01 preflight record with the exact Copilot terminal setup prompt, safe dismissal and automatic-review refusal to send `/usage`; no provider model request or Copilot setting change followed.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner-authorized official GitHub user AI-credit usage API attempt, its redacted HTTP 404 result, and why it does not establish Copilot account identity or zero-overage eligibility.
- `docs/HUMAN_DECISIONS.md` — Append the official read-only billing API result to A-01 preflight history; keep the account match, entitlement and no-extra-spend conditions unresolved.
- `CHANGELOG.md` — Record the Billing API 404 preflight result and preserve the stop-before-provider-call boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the correctly versioned repeat of the owner-authorized read-only GitHub AI-credit usage query (HTTP 404) and document that the user endpoint cannot establish organization-billed Copilot entitlement or zero extra spend.
- `docs/HUMAN_DECISIONS.md` — Clarify that the version-corrected read-only API retry still did not resolve Copilot account or billing eligibility.
- `CHANGELOG.md` — Record the version-corrected Billing API retry and retain the no-provider-call boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Add the redacted method/path template, explicit GitHub API version header, and HTTP status for the read-only Billing API observation; omit the account name and response body.
- `CHANGELOG.md` — Record the redacted Billing API request details added for independent review.
- `docs/HUMAN_DECISIONS.md` — Record the owner's subscription quota hard-stop assumption, no-loop direction, one-shot scope and read-only Copilot configuration authorization.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner-directed quota handling and the redacted local Copilot config inventory; keep saved trust, account identity and production qualification unresolved.
- `CHANGELOG.md` — Record the owner quota clarification and read-only configuration preflight without elevating fixture or local metadata to qualification evidence.
- `docs/HUMAN_DECISIONS.md` — Clarify that the quota-query waiver does not waive account/route evidence or permit bypassing the production launch boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Clarify that the quota-query waiver leaves account/route and isolation evidence gates intact.
- `CHANGELOG.md` — Record the narrower scope of the quota-query waiver.
- `docs/HUMAN_DECISIONS.md` — Clarify that PEACH uses user-configured CLI authentication and reviewer-agent fallback does not switch accounts, credentials or billing routes.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner's distinction between CLI auth configuration and reviewer-agent fallback; keep actual route and account binding unverified.
- `CHANGELOG.md` — Record the auth-route versus reviewer-agent fallback clarification.
- `CHANGELOG.md` — Record the IP-04B plan reconciliation and updated rootless/Copilot feasibility evidence; clarify that the plan records the direction but independent security acceptance, implementation and qualification remain open.
- `CHANGELOG.md` — Record the A-01 decision-ledger reconciliation and clarify that the newly authorized provider calls remain blocked at preflight.
- `CHANGELOG.md` — Record the owner-selected rootless direction and the V-01 account-preflight blocker, with production qualification claims still withheld.
- `tests/test_primary_adapters.py` — Add combined synthetic fixtures for the Codex `exec` and Copilot prompt role targets. Bind attestation, effective policy, account, host, isolation, workspace/candidate, session, run, attempt, stream and terminal evidence; reject mismatches. Fixtures remain unevaluated and do not invoke providers or qualify V-01/V-08/I-O.
- `tests/test_reviewer_policy.py` — Add synthetic PBD-02 cases for inherited grants, saved trust, unknown policy state and exact configuration/candidate/attempt journaling. Verify private fixture journal modes and keep all observations fixture-only; no Copilot configuration or account is accessed.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the 2026-12-07 local CLI version/mode observation and IP-05E applicability limits without changing historical V-01/V-05 verdicts. Production launch remains fail-closed; no current production qualification receipt is issued.
- `CHANGELOG.md` — Record the IP-05E safe fixture/evidence inventory changes and their explicit non-qualification boundary.
- `tests/test_primary_adapters.py` — Final fixture run passed (4 tests); adjacent adapter, profile, policy, stream and launch suites ran 202 tests, with 201 passed and one environment-dependent skip. The full suite ran 439 tests, with 437 passed and two environment-dependent skips. Fixture evidence remains synthetic and unevaluated.
- `tests/test_reviewer_policy.py` — Added explicit unknown grant/layer rejection coverage; final focused fixture run passed (5 tests). Private journal checks cover only synthetic scope and do not qualify PBD-02.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record final IP-05E fixture validation. Changed-file Ruff, compileall and `git diff --check` passed. Repository Ruff retains the pre-existing F401 in `tests/test_raw_log_expiry.py:32`; the full suite ran 439 tests, with 437 passed and two environment-dependent skips.
- `CHANGELOG.md` — Record final IP-05E fixture test counts, full-suite result, static checks and the pre-existing Ruff finding.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the 2026-12-08 focused, adjacent, full-suite and static-check rerun; distinguish the two pre-existing repository Ruff findings and state the remaining IP-05E live-evidence blockers.
- `CHANGELOG.md` — Record the validation rerun and IP-05E acceptance status update.
- `docs/HUMAN_DECISIONS.md` — Append the bounded 2026-12-08 A-01 execution outcome without expanding authorization: one unclassified Codex attempt, no Copilot model call, no retry, and both private receipt references.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the exact Codex attempt result, synthetic candidate reconciliation, Copilot 1.0.121 version drift, declined folder-trust prompt, private receipts, and the remaining IP-05E blockers without claiming V-01 or hardened qualification.
- `CHANGELOG.md` — Record the A-01 execution update and bounded qualification outcome.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Clarify that executable/version observations support traceability and evidence scope; CLI updates alone do not require pinning, downgrade, or block acceptance.
- `docs/HUMAN_DECISIONS.md` — Record the successful read-only Copilot active-account listing from the project path, preserve the no-switch/no-model-call boundary, and leave model/billing route qualification unresolved.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Reconcile the Copilot account-query chronology, apply the owner's version-update direction, and state the limited post-query executable snapshot evidence without extending prior evidence or claiming provider qualification; clarify the receipt's account-entry count.
- `CHANGELOG.md` — Record the version-policy clarification, Copilot account-preflight result, and limited post-query executable snapshot.
- `peach/profiles.py` — Stop pinning an initial role to one CLI release; keep the observed executable version in per-attempt attestation.
- `peach/adapters/base.py` — Require a non-empty per-attempt executable-version observation while comparing it to a profile only when an explicit version pin exists.
- `tests/test_profile_contract.py` — Cover unpinned current CLI versions, required version observations, and optional explicit-version mismatch rejection.
- `tests/test_primary_adapters.py` — Keep primary-role evidence fixtures synthetic while removing fixed Codex/Copilot release expectations.
- `tests/test_codex_adapter.py` — Supply a synthetic observed executable version without imposing an initial profile release pin.
- `tests/test_copilot_adapter.py` — Supply a synthetic observed executable version without imposing an initial profile release pin.
- `CHANGELOG.md` — Record the default CLI-version pin removal and its evidence-contract tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record post-adjustment IP-05 test results, the two pre-existing repository Ruff findings, compileall, and the eight unrelated dummy-project failures exposed by root-level collection.
- `CHANGELOG.md` — Record verification results after removing initial fixed CLI release pins.
- `docs/HUMAN_DECISIONS.md` — Record the Owner-directed one-time Copilot retry after the trust update, its failed/incomplete result, and the no-retry boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the single Copilot CLI 1.0.121 attempt at the authorized model/effort, exact process/output/workspace observations, limited trust-flag semantics, and unresolved delivery/qualification evidence.
- `CHANGELOG.md` — Record the Owner-authorized Copilot retry result and its explicit non-qualification boundary.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's additional same-scope Codex retry authorization and the repeated trust-related but unclassified result.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the additional Codex attempt, identical stderr digest, host execution boundary, unchanged workspace/config, and need to resolve exact project trust before another attempt.
- `CHANGELOG.md` — Record the additional Codex attempt and pause before any trust-setting change or further provider call.
- `peach/adapters/copilot.py` — Add typed initial and exact-resume Copilot review preparation, mandatory sandbox arguments, policy-conditional exact folder trust, full worktree/Git metadata binding, controller-bound policy lease checks, submission-time policy revalidation, effective candidate-read authorization, exact review-event source/payload checks, and a separate session-history provenance link for resume. Resume now validates the prior review's own history reference, and identical normalized events are idempotent by sequence while conflicting duplicates fail closed. The adapter remains non-launchable and does not qualify a provider path.
- `tests/test_copilot_adapter.py` — Add local policy, linked-worktree metadata, controller lease, candidate grant/rule denial, session, review-event, terminal, stale-policy, and fake LaunchGuard fixtures for IP-05D; add prior-history-link, duplicate-event, and persisted schema-v1 journal regressions. All 23 focused tests pass. Tests do not read real Copilot configuration or start a provider.
- `peach/reviewer_policy.py` — Expose the immutable policy requirements and persist optional exact controller run/attempt bindings in reviewer leases; schema v2 writes these fields while retaining schema v1 journal reads.
- `CHANGELOG.md` — Record the latest IP-05D review repairs and validation: focused tests pass (23); adjacent Copilot/reviewer-policy/Codex/profile/LaunchGuard tests pass (150). The full suite rerun in this workspace with the dummy fixture source on `PYTHONPATH` reports 8 failures in the unfinished `mini_budget.py` implementation and resulting CLI checks, 429 passed, and 2 skipped (systemd user manager unavailable; bind-mount root capability unavailable). The independent review separately reports 430 passed, 8 failed, and 1 skipped in its environment; keep that count attributed to its run. Plain pytest collection without the fixture path reports `ModuleNotFoundError: mini_budget`. Changed-file Ruff, Ruff excluding the pre-existing `tests/test_raw_log_expiry.py` unused import, compileall, tracked diff check, and no-index whitespace checks for both new files pass (no whitespace diagnostics; exit 1 only because each file differs from `/dev/null`).
- `peach/reviewer_policy.py` — Add the IP-05C reviewer rule lifecycle contract with per-configuration locking, durable before-state intents, effective policy/grant/trust/sandbox and control-boundary checks, exact owned-rule cleanup, and fail-closed recovery. No Copilot backend, live launch, or product qualification is provided.
- `tests/test_reviewer_rules.py` — Add local fixtures for lifecycle ordering, identity-scoped locking, policy and grant uncertainty, saved trust, concurrent edits, interrupted apply/cleanup, ownership, quiescence, and unrelated-rule preservation. Fixture results do not establish production authority, isolation, quiescence, or qualification.
- `CHANGELOG.md` — Record the IP-05C reviewer policy lifecycle implementation and its fixture-only evidence boundary.
- `peach/reviewer_policy.py` — Reject stale effective rules after cleanup, unjournaled attempt-owned entries, and non-finite lock timeouts; verify effective identity and fingerprint restoration.
- `tests/test_reviewer_rules.py` — Cover stale effective state, policy identity/fingerprint drift, unjournaled owner tokens, and invalid timeout values.
- `CHANGELOG.md` — Record IP-05C self-review repairs and their regression coverage.
- `docs/PROJECT_REQUIREMENTS.md` — Record the owner-authorized coder self-review and repair gate after implementation and fixes, before independent review.
- `docs/REQUIREMENTS_CHANGE_LOG.md` — Record RC-17 and distinguish the amendment from the historical A-03 baseline and prior review.
- `docs/SYSTEM_DESIGN_20261203.md` — Specify the self-review transition, handback, candidate binding, interruption and independent-review boundaries.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Assign implementation and regression coverage to IP-06C–E and retain the original baseline review scope.
- `docs/PROJECT_CONTEXT.md` — Record the owner decision, pending implementation and review, and the need to reconcile older status notes.
- `CHANGELOG.md` — Record the self-review product requirement, design and implementation-plan amendment.
- `AGENTS.md` — Require the implementing agent to repeat self-review and fix actionable issues after implementation or repair before handing the candidate to an independent reviewer; report unresolved blockers.
- `CHANGELOG.md` — Record the implementing-agent self-review workflow instruction.
- `peach/sessions.py` — Added full UUID validation and immutable session scope/evidence, phase authorization, content-addressed handover packets, source-session binding, and exact receiver acknowledgment contracts. These interfaces validate supplied records but do not authenticate their issuing authority or establish product qualification.
- `peach/adapters/codex.py` — Added non-launching fresh and exact-resume operation requests, fail-closed runtime/profile/policy/phase checks, read-only handover binding to verified source and recipient scopes, evidence-reference retention, and Codex native session-start/terminal correlation. Resume misses cannot create a replacement session. Operations remain non-launchable and unevaluated; provider behavior and isolation are not qualified.
- `tests/test_codex_adapter.py` — Added 18 synthetic fixture tests for fresh and exact-resume sessions, missing/wrong/truncated IDs, account/store/host/workspace/profile/checkpoint/revision/policy drift, mandatory attestation and requested/effective values, creation-on-miss, phase overrides, read-only source/recipient-scoped handover, and terminal provenance. Fixture results do not establish V-01, V-08, or product qualification.
- `CHANGELOG.md` — Recorded IP-05B implementation and final validation: 18 focused tests passed; the full suite ran 386 tests with two skipped. Changed-file Ruff, repository Ruff excluding the existing `tests/test_raw_log_expiry.py` unused-import finding, and full `compileall` passed. Full `ruff check .` still reports that unrelated existing F401. Validation is fixture-only; V-01 applicability, V-08, POC-07/I-O, PBD-02, same-UID isolation, exact recovery, and provider qualification remain open.
- `peach/adapters/codex.py` — Required an exact acknowledged handover receipt in every preparation path, verified its handover/candidate/recipient bindings and evidence source, retained its reference on the operation, and pinned supplied profiles to the registered Codex target. Runtime evidence cannot fill the registered target's currently unset pins or qualify the adapter.
- `tests/test_codex_adapter.py` — Added regressions for missing, unacknowledged, mismatched-ID/digest/candidate/recipient receipts, receipt references, replacement profile and target-pin substitution, and runtime overlays on an unqualified registered target.
- `CHANGELOG.md` — Recorded the IP-05B review repairs and rerun: 21 focused tests and 389 full-suite tests passed (two environment-dependent skips); changed-file Ruff, repository Ruff excluding the existing `tests/test_raw_log_expiry.py` unused-import finding, compileall, and `git diff --check` passed. Full `ruff check .` still reports that unrelated existing F401. Results are fixture/contract checks only; V-01 applicability, V-08, POC-07/I-O, PBD-02, same-UID isolation, exact recovery, and provider qualification remain open.
- `tests/test_codex_adapter.py` — Expanded receipt regressions so missing, unacknowledged, wrong-ID, digest, candidate, and recipient receipts are rejected through both fresh and resumed handover preparation; added receipt evidence-source mismatch coverage through both entry points.
- `CHANGELOG.md` — Recorded the final receipt-coverage rerun: 21 focused tests and 389 full-suite tests passed (two environment-dependent skips); changed-file Ruff, repository Ruff excluding the pre-existing `tests/test_raw_log_expiry.py` unused-import finding, compileall, and `git diff --check` passed. Unfiltered Ruff continues to report that unrelated F401. Fixture evidence is not V-01, V-08, or product qualification, and the existing POC-07/I-O, V-01 applicability, V-08, PBD-02, same-UID isolation, exact-recovery, and provider gates remain open.
- `peach/profiles.py` — Added versioned Codex coder and GitHub Copilot reviewer target bindings with explicit `declared_unqualified` status. Unknown provider, account, executable identity, host, effective configuration and isolation pins remain unset and block mandatory attestation validation.
- `peach/adapters/base.py` and `peach/adapters/__init__.py` — Added the provider-neutral adapter evidence contract, exact mandatory attestation and policy checks, and versioned normalized-event/terminal correlation bound to run, attempt, role, session, stream and sequence. Requested and effective provider/model/effort must agree. Event input is bounded, strict JSON is required, identical duplicates are idempotent, conflicts and incomplete terminal prefixes fail closed, and late records remain separate audit evidence. Caller identity authority remains outside this contract; these checks do not qualify a profile or product path.
- `tests/test_profile_contract.py` — Added 18 synthetic-fixture tests for declared role targets, missing and mismatched attestation/policy evidence, requested/effective value checks, bounded event data, and exact event/terminal identity and sequence correlation.
- `pyproject.toml` — Included the shared `peach.adapters` package in setuptools packaging.
- `CHANGELOG.md` — Recorded IP-05A implementation, self-review repairs and final validation: 18 focused profile-contract tests passed; the cumulative suite ran 368 tests with two environment-dependent skips; Ruff, compileall and `git diff --check` passed. Evidence is synthetic contract validation only. V-01, V-08, POC-07/I-O, PBD-02, same-UID isolation, exact recovery and provider qualification remain open; no adapters or provider trials were invoked.
- `CHANGELOG.md` — Record the independent review repairs and final validation: 35 focused stream tests passed and 345 full-suite tests ran successfully; the exact skip count is omitted because it varies by environment. Ruff, compileall, and `git diff --check` passed. Evidence remains local I/O only and does not qualify production launch, reattachment, cancellation, POC-07/I-O, V-05/V-06 product paths, adapters, SSH/native attach, PBD-02, or exact recovery.
- `peach/supervisor.py` — Bind each launch intent to a required `run_id` in its persisted payload and define the shared `coder`/`reviewer` role vocabulary, with `coding`/`review` accepted as input aliases. Existing payloads without a run binding do not match the new exact guard binding and remain fail-closed pending reconciliation.
- `peach/launch_guard.py` — Require exact run, attempt, and canonical role matches for output evidence and cancellation requests.
- `peach/streams.py` — Require both reader threads to start before wait can succeed; normalize role aliases; bind cancellation to run/attempt/role; reclaim only expired spools whose two readers ended cleanly; and replace boundary exception text with a content-free cancellation error.
- `tests/test_streams.py` — Cover not-started readers, run-ID persistence and mismatch, shared role aliases, unreclaimable truncated/read-error spools, and sanitized cancellation refusals.
- `tests/test_launch_ownership.py` — Include run ID and valid canonical role mismatches in exact launch-intent binding regressions.
- `tests/test_supervisor.py` — Bind supervisor launch-intent fixtures to an explicit run ID.
- `peach/streams.py` — Keep reader-start failures sticky and incomplete, report a sanitized startup diagnostic, snapshot clean-EOF reclaim eligibility at expiry, and sanitize cancellation-boundary lookup failures.
- `tests/test_streams.py` — Regress first- and second-reader start failures, expiry before later EOF, and cancellation properties that raise sensitive exception text.
- `CHANGELOG.md` — Correct the prior validation entry to omit an environment-dependent exact skip count and record this review round: 39 focused stream tests passed; the full suite ran 349 tests successfully, with its environment-dependent skip count omitted. Ruff, compileall, and `git diff --check` passed. These remain local I/O and fixture results only, not production launch, reattachment, cancellation, POC-07/I-O, V-05/V-06 product, adapter, PBD-02, same-UID, exact-recovery, or provider qualification.
- `peach/streams.py` — Raise sanitized reader-start and cancellation errors only after leaving their exception handlers so the original exception object is not retained as `__context__`. Normalize `BaseException` failures from the cancellation boundary and retain the refusal diagnostic.
- `tests/test_streams.py` — Assert reader-start and cancellation errors have no original exception context; cover a cancellation boundary raising `KeyboardInterrupt`.
- `CHANGELOG.md` — Record the exception-context review validation: 40 focused stream tests passed; the full suite ran 350 tests successfully, with the environment-dependent skip count omitted; Ruff, compileall, and `git diff --check` passed. These results cover local I/O and fixtures only and do not qualify production launch, reattachment, cancellation, POC-07/I-O, adapters, PBD-02, same-UID isolation, exact recovery, or providers.
- `peach/streams.py` — Close second-pass review gaps: reject aliased stdout/stderr pipes; advance output cursors across interior loss and reject future cursors after expiry; hold split terminal introducers and redact multiline environment headers, URL credentials, and AWS access-key IDs; keep reader failures content-free and validate display-safe identities and limits.
- `tests/test_streams.py` — Add regressions for aliased pipe rejection, interior and expired cursor gaps, split OSC prefixes, multiline environment dumps, URL credentials split across polls, AWS key IDs, content-free reader errors, and display-safe identities.
- `CHANGELOG.md` — Record final IP-04C local I/O validation: 31 focused stream tests and 341 full-suite tests passed (2 skipped); Ruff, compileall, and `git diff --check` passed. This covers in-process framing and real local pipes only. The guard exposes an incomplete-output gate, but this slice has no runtime result consumer; production launch/reattachment and cancellation remain disabled, POC-07/I-O remains pending, and real adapter-mode trials carry to IP-05.
- `peach/streams.py` — Harden IP-04C after self-review: redact generic token fields and bearer credentials; redact environment assignments with optional spacing around `=`; flush safe partial frames on observer polls while retaining possible field/token prefixes; make control-event loss require reconciliation; and reclaim only expired spools whose pipes reached EOF while retaining a bounded expiry tombstone.
- `tests/test_streams.py` — Add regressions for generic/exported credential redaction, progress output without a newline, credential labels and provider token prefixes split across polls, control-cursor loss, expired-slot reclamation, and cancellation through a registered local guard.
- `peach/streams.py` — Fix split credential labels across whitespace and ANSI controls; redact common structured key fields, provider tokens, private-key blocks and terminal string payloads; use incremental reads from buffered pipes; reject future cursors; and make spool identity and limits read-only.
- `peach/launch_guard.py` — Add a registered attempt/role boundary for rejecting incomplete output evidence before a caller advances an attempt result.
- `tests/test_streams.py` — Cover whitespace, ANSI, JSON key, provider-token, PEM and OSC redaction; buffered pipe delivery before EOF; future cursors; immutable spool binding; guard output gating; and pipe writes larger than the measured kernel buffer.
- `CHANGELOG.md` — Record the follow-up self-review repairs and keep the local I/O evidence scope explicit.
- `CHANGELOG.md` — Record first-pass self-review validation: 18 focused stream tests and 328 full-suite tests passed (2 skipped); Ruff, compileall, and `git diff --check` passed. These are local I/O and fixture results only; they do not qualify production launch, reattachment, cancellation, cgroups, host probes, or adapter behavior.
- `peach/streams.py` — Add bounded concurrent stdout/stderr draining for separate coding and review role attempts, sanitized cursor-based observation, explicit gap/expiry and framing diagnostics, output completeness checks, and ownership-boundary cancellation requests. The module only observes supplied pipes and does not launch or signal processes.
- `peach/launch_guard.py` — Add an exact attempt/role cancellation boundary that validates registered guard ownership and fails closed without signaling while qualified production containment control is unavailable.
- `tests/test_streams.py` — Cover split and long frames, redaction and terminal escaping, real local pipe backpressure, silent/truncated/late output, bounded retention, cursor gaps and expiry, reconnect without a second reader owner, and cancellation routing through deterministic fixtures. `python3 -m unittest tests.test_streams` passed (14 tests); `python3 -m unittest discover -s tests` passed (324 tests run, 2 skipped). This evidence covers local pipe handling only, not production launch, reattachment, cancellation, cgroups, host probes, or adapter behavior.
- `CHANGELOG.md` — Record the IP-04C local stream implementation, validation results, and evidence scope; POC-07 remains pending and real adapter-mode I/O trials carry to IP-05.
- `peach/supervisor.py` — Add a durable authority sidecar binding the private registry directory, database inode, and database metadata token. Recheck database, authority, metadata, and schema bindings during scoped SQL operations and before commit; roll back the pinned connection when a binding check fails. Revalidate workspace and lock bindings after controller mutations before returning success. Existing registries without matching authority metadata fail closed and need explicit migration/reconciliation. The sidecar is a substitution detector, not a boundary against a malicious same-UID process; cross-resource atomicity still requires a protected authority and remains a product qualification gate.
- `peach/supervisor.py` — Restrict fallback rollback to the active owner thread when registry storage binding fails; revalidate workspace identity after recovery revocation commits while preserving durable revoked evidence on drift.
- `tests/test_launch_ownership.py` — Regress database replacement during an active mutation, rollback of the pinned database, rejection of reopening a substituted database, record/revoke workspace replacement after commit, wrong-thread rollback isolation, and recovery post-commit workspace loss.
- `CHANGELOG.md` — Record registry substitution, owner-thread rollback, and controller/recovery post-commit verification changes, including the remaining same-UID and cross-resource atomicity limits.

## 2026-12-06

- `peach/supervisor.py` — Bind scoped SQLite connection and cursor operations to the registry owner PID and full process identity. Recheck live controller locks/workspace around intent recording and permit revocation; roll back on pre-commit loss and raise after post-commit loss while retaining unresolved state.
- `tests/test_launch_ownership.py` — Cover fork and double-fork attempts to execute, commit, roll back, or fetch through inherited handles, plus lock replacement before mutation and at the commit boundary.
- `CHANGELOG.md` — Record transaction process binding and in-flight lock checks; same-UID lock authority and atomic cross-resource qualification remain open.
- `peach/supervisor.py` — Pin each registry object's SQLite connection and directory/database identities; reject runtime replacement, permission or schema drift, and fork-inherited registry use. Keep connection/cursor views scoped to their transaction, compare lock probes against the held inode, and allow controller close to retry after a partial descriptor release.
- `peach/launch_guard.py` — Require the controller and guard to share the exact registry acquisition, and revalidate duplicated guard descriptors and exclusive locks during registration and binding. Keep partial guard close retryable.
- `tests/test_launch_ownership.py` — Regress database replacement/mode/schema changes, escaped connection handles, cross-registry registration, unlocked guard admission, lock-path replacement, and retry after partial controller close.
- `CHANGELOG.md` — Record registry pinning, exact guard acquisition, lock replacement and retryable close fixes. These changes harden fixture ownership checks and do not qualify same-UID product containment or recovery.
- `peach/launch_guard.py` — Revalidate the complete current process identity before guard registration, binding, launch evaluation, and close; keep duplicated guard lock descriptors close-on-exec. Production launch remains disabled and this does not establish same-UID isolation.
- `peach/supervisor.py` — Require a one-use acquisition capability for controller construction, verify exact held workspace/common-Git locks throughout the lifecycle, bind controllers to their acquisition process identity, and retain bounded permit snapshot parsing and fail-closed revocation.
- `tests/test_launch_ownership.py` — Cover direct and cross-binding controller construction rejection, forked and double-forked controller/guard rejection, lock ownership loss, parent-state preservation, re-exec descriptor closure, and malformed deep/oversized snapshot handling.
- `CHANGELOG.md` — Record controller and guard process binding plus bounded snapshot fixes; same-UID containment and exact recovery remain unqualified.
- `peach/supervisor.py` — Record revocation anomalies explicitly, preserve pre-existing origin/snapshot evidence, fence live permits from inconsistent pending or issued records, and reject inconsistent repeated revocation.
- `tests/test_launch_ownership.py` — Cover matching-but-preexisting origins, malformed snapshots on repeated revoke, and recovery fencing of a pending record that retained permit evidence.
- `CHANGELOG.md` — Record revocation anomaly handling and its fixture-only regression coverage; production containment and recovery remain unqualified.
- `tests/test_launch_ownership.py` — Require a null revocation origin for fixture admission and add inconsistent-origin and repeated-revoke permit-retention regressions.
- `peach/supervisor.py` — Preserve inconsistent revocation origin evidence and reject repeated revocation that encounters a retained permit.
- `CHANGELOG.md` — Record revocation-origin and repeated-revoke invariant fixes.
- `tests/test_launch_ownership.py` — Reject duplicate JSON keys in fixture permit snapshot admission and add revoked-issued missing/malformed snapshot regressions.
- `peach/supervisor.py` — Retain the pre-revocation permit state and validate revoked snapshot evidence during recovery observation.
- `CHANGELOG.md` — Record duplicate-key and revocation-origin fixes.
- `tests/test_launch_ownership.py` — Reject existing fixture permit snapshots during fixture issuance and add malformed, missing and mismatched snapshot regressions.
- `peach/supervisor.py` — Validate permit snapshot presence and contents by permit state during recovery observation, including consumed and revoked records.
- `CHANGELOG.md` — Record snapshot preservation and recovery-diagnostic validation.
- `tests/test_launch_ownership.py` — Snapshot fixture containment at permit issuance, recheck it before consumption and add a post-issuance cgroup-mismatch regression.
- `CHANGELOG.md` — Record the fixture admission permit-snapshot recheck.
- `peach/supervisor.py` — Remove fixture binding and permit APIs from production `Controller`; production permit issuance and reattachment now fail explicitly until independently qualified evidence exists.
- `tests/test_launch_ownership.py` — Move synthetic containment and permit setup to test-only helpers; assert that production controllers expose neither fixture binding nor fixture permit APIs.
- `tests/test_supervisor.py` — Move synthetic supervisor binding setup to test-only SQL fixtures.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Preserve owner decision and PBD-02/provider compatibility as open qualification gates.
- `CHANGELOG.md` — Record the independent review follow-up and the retained production blockers.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Record the same-UID threat model, exact IPC/detached-writer barriers, provider compatibility gates and not-qualified status from the independent security review.
- `peach/supervisor.py` — Persist and require complete exact unit, cgroup, host, boot and explicitly marked fixture-sandbox binding fields; production permit issuance and reattachment remain disabled and partial or mismatched evidence blocks fixture admission.
- `peach/launch_guard.py` — Reject explicitly marked fixture containment and retain the existing fail-closed production-launch denial; no production isolation boundary is claimed.
- `tests/test_launch_ownership.py` — Add exact-binding, mismatched-cgroup, rebind and replay regression coverage.
- `tests/test_supervisor.py` — Add exact synthetic containment binding to supervisor recovery fixtures.
- `CHANGELOG.md` — Record the security-review contract fixes and preserved production-launch blocker.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Propose an ordinary-user containment architecture and qualification gates, retaining the approved single-writer and recovery requirements and the existing Copilot sandbox decision.
- `CHANGELOG.md` — Record the proposed design correction; no production isolation or validation PASS is claimed.
- `peach/supervisor.py` — Add transactional recovery revocation for an unconsumed permit, bound to the recorded workspace, without requiring locks still held by a surviving guard or clearing the unresolved attempt. This does not implement guard termination, reattachment, or the protected broker.
- `tests/test_launch_ownership.py` — Exercise recovery revocation with a surviving guard, replayed revocation, a consumed permit, a competing admission, and an unrelated workspace.
- `CHANGELOG.md` — Record the recovery revocation work: 28 focused ownership tests passed; the full 268-test suite passed with two skips. Changed-file Ruff, compileall, and `git diff --check` passed. Production launching remains disabled.
- `CHANGELOG.md` — Correct the environment evidence: outside the sandbox, both systemd buses are reachable and the controlled user-scope probe passed, including a detached child and cancellation; the exact test unit subsequently reported `not-found/inactive/dead` and no remaining matching test processes were found. This same-UID probe does not establish the production security boundary. System unit management requires authentication, `sudo -n` requires a password, and no `newuidmap` or `newgidmap` was found. A single-UID user namespace can be created, but that alone does not provide a distinct host role identity.
- `peach/launch_guard.py` — Remove fixture-only process recording from the production guard; production launch remains disabled until an isolated broker and recovery protocol exist.
- `tests/test_launch_ownership.py` — Keep fixture process recording in the test guard and check that a denied production launch retains work and blocks a later controller.
- `tests/test_supervisor.py` — Keep synthetic process evidence in test code and cover missing or unreadable membership and uncertain unit state in the test-only scope probe.
- `CHANGELOG.md` — Record the additional fail-closed and fixture-boundary work. In the current sandbox, both systemd buses returned `Operation not permitted`, cgroup v2 was read-only, and `sudo -n -l` reported no-new-privileges; no production scope, broker, restart, V-06 product receipt, or V-07 trial was established by these checks.
- `CHANGELOG.md` — Record validation: 24 ownership tests passed, 12 supervisor tests ran with one systemd-host skip, and the full 264-test suite passed with two skips. Changed-file Ruff, compileall, and `git diff --check` passed; mocked scope tests and fixture cgroup files are not host containment evidence.

- `peach/supervisor.py` — Remove systemd scope start/cancel code from the production module; retain only durable ownership and process observation primitives. This closes the direct same-UID scope-launch route.
- `peach/launch_guard.py` — Remove the public synthetic fixture factory and arbitrary callback admission; non-fixture guards derive identity from the current process and reject mismatches.
- `tests/test_supervisor.py` — Move systemd user-scope startup, observation and cancellation into test-only host probe code.
- `tests/test_launch_ownership.py` — Move synthetic identities and arbitrary callback execution into a test-only guard subclass; verify production `LaunchGuard` exposes no callback admission API.
- `CHANGELOG.md` — Record removal of production bypass routes. Product launching remains disabled pending a distinct-identity system-service broker and durable exact-scope recovery.
- `peach/supervisor.py` — Normalize unreadable host/boot/proc identity evidence to `OwnershipError`.
- `tests/test_supervisor.py` — Add stop failure with verified unit removal, reset-failed failure, startup verification cleanup, and current-identity I/O failure regressions.
- `CHANGELOG.md` — Record IP-04B cleanup error coverage; production broker isolation and durable restart reattachment remain outstanding.

- `peach/supervisor.py` — Tighten scope cleanup and membership proof: validate exact unit names, stop the named unit after launch verification failures, require complete readable cgroup traversal, and verify systemd's active state and ControlGroup before accepting emptiness.
- `peach/launch_guard.py` — Fail closed before consuming a permit when production launch lacks a distinct-identity system service broker and durable scope recovery.
- `tests/test_launch_ownership.py` — Verify production scope launch is denied without consuming its permit when the isolation broker is unavailable.
- `tests/test_supervisor.py` — Exercise strict cgroup subtree enumeration and uncertain membership handling.
- `CHANGELOG.md` — Record IP-04B review repairs; same-UID user-bus isolation and restart recovery remain qualification blockers.
- `peach/supervisor.py` — Mark user-scope launch as a private host-probe primitive; require active scopes to report an exact ControlGroup and accept an absent scope only with systemd `not-found/inactive/dead` evidence and no stale cgroup directory.
- `peach/launch_guard.py` — Derive production guard identity from the current Linux process, reject caller-supplied mismatches, and restrict arbitrary callback admission to explicit fixture guards.
- `tests/test_launch_ownership.py` — Cover derived guard identity, fixture-only callback admission, and preservation of an unconsumed permit when production launch is unavailable.
- `tests/test_supervisor.py` — Use the private host-probe primitive for the real Ubuntu scope test.
- `CHANGELOG.md` — Record isolation-boundary follow-up; durable exact-scope restart attachment remains unimplemented and product launch remains disabled.

- `peach/supervisor.py` — Add read-only Linux process identity/recovery observations and a systemd user-scope controller that inspects cgroup descendants, cancels only its named scope, and fails closed when membership is uncertain.
- `peach/launch_guard.py` — Add permit-fenced launch into an explicitly named Ubuntu scope; the caller must isolate scope controls from the launched role.
- `tests/test_supervisor.py` — Exercise controlled child exit, PID/boot mismatch, detached cgroup membership, uncertain membership and unresolved ownership after registry reopen.
- `CHANGELOG.md` — Record IP-04B containment and recovery code; actual product qualification remains pending until the guard/control boundary and host restart evidence are established.

- `peach/supervisor.py` — Serialize controller mutations with close, retain workspace/common-Git locks through Guard handoff, release locks after the closed-state transition, and reject incompatible SQLite schemas; preserve full workspace verification and sibling-worktree coordination.
- `peach/launch_guard.py` — Retain controller lock handles for the Guard lifetime and verify workspace identity around permit admission, fixture action, and process recording.
- `tests/test_launch_ownership.py` — Cover controller lifecycle races, Guard lock retention, workspace replacement around admission/actions, release ordering, and stale SQLite schemas.
- `CHANGELOG.md` — Record the IP-04A review repairs and regression coverage.

- `peach/supervisor.py` — Add fixture-scoped durable launch intents, exclusive workspace ownership, identity bindings and one-shot permit issuance and fencing.
- `peach/launch_guard.py` — Register guard identities and serialize durable permit consumption against fencing for controlled fixture actions.
- `tests/test_launch_ownership.py` — Cover alias and duplicate-controller rejection, unresolved intents, stale permits, process identity, failed actions and admission/fencing races.
- `CHANGELOG.md` — Record the IP-04A fixture ownership implementation and tests.

- `docs/PROJECT_CONTEXT.md` — Record the independent no-findings IP-03C re-review, fixture-only V-09 limit, current test evidence and the IP-04A dependency awaiting authorization.
- `CHANGELOG.md` — Record the project-context update after the IP-03C review verdict.
- `peach/checks.py` — Require cumulative selection to match the confirmed plan's contiguous source-order prefix; verify a complete indexed fixture attempt set; issue results as sealed synthetic-fixture evidence; preserve typed plan-drift previews.
- `tests/test_candidate_checks.py` — Cover future steps and skipped predecessors, omitted failed attempts, historical receipts without a current run, fixture evidence separation, and typed drift previews.
- `CHANGELOG.md` — Record the independent-review fixes for the IP-03C integration boundary.
- `peach/checks.py` — Connect confirmed check contracts to explicit accepted-history and current-execution snapshot interfaces for controlled fixtures, verify the complete supplied cumulative receipt set, and keep product authorization unavailable.
- `tests/test_candidate_checks.py` — Exercise the fixture integration with independently captured dispatch bindings, prior regression, missing current evidence, equivalent source references, authority failures and conflicting bindings.
- `CHANGELOG.md` — Record the IP-03C fixture integration boundary and its evidence limitations.
- `peach/checks.py` — Added a bounded verifier for one observed receipt, including candidate, check, evaluation, environment, command, artifact and observed-outcome checks. Cumulative selection and acceptance-history authority remain unimplemented.
- `peach/checks.py` — Fail closed on product-qualified receipts without an IP-04 trust authority; require an exact receipt schema, canonical timestamps, strict field types, and exact canonical document comparison.
- `tests/test_candidate_checks.py` — Cover current receipts, binding mismatches, tampered evidence and schemas, spoofed product qualification, malformed timestamps and exit-code types, and failed, skipped, no-op and uncertain outcomes.
- `CHANGELOG.md` — Recorded the bounded IP-03C receipt verifier, follow-up hardening and the remaining cumulative-authority boundary.
- `peach/checks.py` — Reject duplicate JSON keys and non-standard constants, enforce exact output-manifest schemas, validate optional qualification digests and timestamp ordering, and normalize timestamp overflow.
- `tests/test_candidate_checks.py` — Cover duplicate JSON keys, non-standard constants, extra manifest fields, malformed qualification digests, reversed timestamps, and timestamp overflow.
- `CHANGELOG.md` — Recorded the receipt parser and manifest validation follow-up.
- `peach/checks.py` — Reject non-UTF-8 and BOM-prefixed receipt or output-manifest JSON and normalize excessive JSON nesting; add Owner-confirmed check-contract records bound to mapped plan sources and the confirmed plan revision. Accepted-step history and cumulative evaluation remain unimplemented.
- `tests/test_candidate_checks.py` — Cover UTF-16/32, BOM and deeply nested evidence, plus check-contract approval, exact source coverage, reload and missing-plan behavior.
- `CHANGELOG.md` — Recorded the parser review fixes and check-contract authority work.
- `peach/checks.py` — Require the authenticated check-contract confirmer to match the Owner recorded in the confirmed plan, including when reloading an approval.
- `tests/test_candidate_checks.py` — Cover Owner mismatches, forged confirmation records and safe reconfirmation after presentation-only plan changes.
- `CHANGELOG.md` — Recorded the check-contract Owner binding review fix.
- `peach/checks.py` — Add internal cumulative selection and receipt-set verification calculations with literal contract deduplication, retained source references and fail-closed handling of missing or failed receipts. These calculations do not authenticate accepted history or authorize acceptance.
- `tests/test_candidate_checks.py` — Exercise cumulative selection, equivalent references, missing and stale receipts, and a later passing check alongside an earlier failure using synthetic evidence.
- `CHANGELOG.md` — Recorded the cumulative calculation and fixture coverage; production acceptance history remains outstanding.

## 2026-12-05

- `peach/checks.py` — Added confirmed-check identity and result contracts, fresh test views materialized from sealed candidates, a minimal environment without inherited values, explicit supervisor dispatch and qualification gates, observed outcome classification, replay-blocking attempt markers, captured stdout/stderr/native evidence, and content-addressed check receipts. Product dispatch remains blocked until the qualified supervisor boundary is supplied.
- `tests/test_check_receipts.py` — Covered exact candidate/evaluation/check/attempt/environment bindings, separate output evidence, pass/fail/skipped/no-op/uncertain outcomes, timeouts and non-quiescent execution, restored candidate-input mutation, clean environment handling, attempt replay rejection, scratch-path isolation, and product qualification fail-closed behavior.
- `CHANGELOG.md` — Recorded the IP-03B check execution and receipt deliverables.
- `peach/checks.py` — Hardened IP-03B receipts with atomic attempt reservation; validation of stored qualification records through explicitly fixture-only verifiers; required native evidence and product process identity; explicit no-op handling; credential-path exclusion; declared-output manifests; executable fingerprint checks before and after dispatch; and cleanup-before-publication with uncertain outcomes on cleanup failure. Product qualification remains blocked pending the IP-04 production trust root.
- `tests/test_check_receipts.py` — Added regression coverage for atomic replay rejection, qualification record binding, missing native evidence, declared and undeclared outputs, credential scratch roots, output cleanup failures, and executable changes around dispatch.
- `CHANGELOG.md` — Recorded the IP-03B review repairs and qualification boundaries.
- `peach/checks.py` — Validate positive non-boolean process and process-group IDs and non-empty process-start identities at observation, classification, and receipt boundaries; require explicit credential paths to remain absolute and canonical at policy use.
- `tests/test_check_receipts.py` — Cover malformed process identities, canonical credential-path policy, and a successful receipt through a clearly synthetic accepting verifier fixture.
- `CHANGELOG.md` — Recorded the IP-03B review follow-up and retained the production verifier qualification boundary at IP-04/V-06.
- `peach/checks.py` — Mark qualification verifiers as fixture-only or production authority; allow only fixture-marked verifiers in disposable fixture mode, force those receipts to `product_qualified=False`, block all unregistered caller-supplied verifiers from product dispatch, and normalize verifier identity-access failures to `CheckSupervisorQualificationError`.
- `tests/test_check_receipts.py` — Verify accepting fixture verifiers cannot authorize product dispatch, accepted synthetic fixture receipts remain non-product, and verifier identity errors are normalized.
- `CHANGELOG.md` — Clarified that IP-03B has no registered production verifier and records the fixture-verifier boundary.
- `peach/candidate.py` — Added content-addressed candidate seals bound to a managed-worktree identity, exact caller-authorized input paths, approved base, Git index and review/test uses; coordinated with the common Git lock, protected registered worktrees and mount routes, enforced strict view contents, and quarantined drift found by paired observations.
- `tests/fixtures/candidate_seal_20261205/README.txt` — Added bilingual text input for sealed-candidate fixtures.
- `tests/fixtures/candidate_seal_20261205/src/calculation.py` — Added source input for sealed-candidate fixtures.
- `tests/fixtures/candidate_seal_20261205/assets/payload.bin` — Added binary bytes for exact sealed-file coverage.
- `tests/fixtures/candidate_seal_20261205/tools/run_fixture.sh` — Added an executable input to verify mode binding and reproduction.
- `tests/test_candidate_seal.py` — Covered identical authorized review/test bytes, scoped input isolation, source and index races/restoration, protected destinations and mount checks, strict `.git` rejection, tampered artifacts, unsafe paths, mode changes, wrong workspaces, blocked file types and deterministic seals.
- `CHANGELOG.md` — Recorded the IP-03A candidate-seal implementation and its fixtures and tests.
- `peach/candidate.py` — Rechecked workspace, index and manifest observations around blob/seal publication; quarantined post-publication drift; rechecked quarantine under lock; verified the returned destination inode and repeated protected-path and mount checks before return.
- `tests/test_candidate_seal.py` — Added regressions for drift during blob and seal publication, destination replacement, and quarantine markers arriving after preflight or during view verification.
- `CHANGELOG.md` — Recorded the IP-03A race-hardening changes and focused regressions.
- `peach/candidate.py` — Observe linked-worktree marker and HEAD metadata during source checks, reject selected nested Git metadata, gitlinks and unqualified attributes, recheck final quarantine, and report existing destinations as materialization errors.
- `tests/test_candidate_seal.py` — Cover restored marker and HEAD drift, final quarantine races, nested Git metadata, gitlinks, attributes, and existing or concurrently reserved destinations.
- `CHANGELOG.md` — Recorded the latest candidate review fixes and regressions.
- `peach/candidate.py` — Observe relevant Git policy files and metadata across source checks, reject quarantined reseals and incorrect blob sizes, recheck source and destination before returning a view, and normalize reservation errors.
- `tests/test_candidate_seal.py` — Cover restored policy drift, quarantined resealing, inconsistent blob sizes, late source and destination races, and replacement before destination open.
- `CHANGELOG.md` — Recorded the candidate policy and race review repairs.
- `peach/candidate.py` — Document isolated Git attribute sources and the caller's protected-view obligation; pair final source and pathname checks and make a held-descriptor pathname admission the final filesystem check.
- `tests/test_candidate_seal.py` — Verify that candidate Git commands disable configured external attributes and reject source or destination races after the second pathname check.
- `CHANGELOG.md` — Recorded the candidate final-admission and attribute-policy review follow-up.
- `peach/candidate.py` — Bracket two held-descriptor admission checks with source, policy and quarantine observations, detect restored source drift, and repeat destination protection checks before returning a view.
- `tests/test_candidate_seal.py` — Cover source, restored-source, quarantine and destination changes inside both held-descriptor admission checks.
- `tests/test_raw_log_expiry.py` — Tie raw publication and copy times to a dynamically chosen run end so the expiry test remains valid as the calendar advances.
- `CHANGELOG.md` — Recorded the candidate admission review repair and the raw-log expiry test clock fix.
- `peach/candidate.py` — Recheck candidate source and quarantine after post-loop pathname verification, repeat destination admission, and require an owner-controlled destination parent with trusted ancestors.
- `tests/test_candidate_seal.py` — Cover changes during the post-loop pathname check and reject writable destination parents and ancestors.
- `CHANGELOG.md` — Recorded the latest pathname admission and destination-parent review repairs.

- `peach/plan.py` — Align structural drift tokens by normalized source content and occurrence so repeated heading/list signatures identify the changed item; prevent sibling fan-out while preserving ancestor dependency impact.
- `tests/test_plan.py` — Cover repeated heading/list signatures, exact structural before/after evidence, downstream impact, and pinned-snapshot mismatch previews.
- `CHANGELOG.md` — Recorded repeated-structure alignment and preview coverage.
- `peach/plan.py` — Include structural Markdown changes in direct drift items and attach exact before/after source-line evidence to their mapped items.
- `tests/test_plan.py` — Require heading-level and list-marker drift previews to identify affected items and exact structural evidence.
- `CHANGELOG.md` — Recorded the structural drift preview follow-up.
- `peach/plan.py` — Closed IP-02B review findings by including heading levels and list syntax in safe-carry classification, pinning canonical absolute source paths and rechecking them on reload/refresh, propagating drift through parent and dependency lineage, emitting byte-exact linked evidence for all preview outcomes, and handling invalid Unicode explicitly.
- `tests/test_plan.py` — Added review regressions for heading/list structure, relative-path restart, nested-task downstream impact, exact deleted/unreadable evidence, duplicate IDs, and surrogate text.
- `tests/fixtures/plan_nested_dependency_20261205.md` — Added a nested task and execution-row dependency fixture for downstream impact previews.
- `CHANGELOG.md` — Recorded the IP-02B review repairs and regression coverage.
- `peach/plan.py` — Added Owner-confirmed, content-addressed plan records with exact source and mapping revisions; validate missing references, cycles, and source-order contradictions; reload and revalidate approvals after restart; preview changed, uncertain, partial, and deleted sources; carry the execution revision only when the complete parsed mapping is unchanged.
- `tests/test_plan.py` — Added IP-02B tests for confirmation persistence and restart, nested bilingual and tabular inputs, code fences, the dummy and actual PEACH plans, dispatch boundaries, missing/cyclic/ambiguous and out-of-order dependencies, stale proposals, and all drift classes with linked evidence.
- `tests/fixtures/plan_drift_base_20261205.md` — Added a two-row explicitly designated plan for formatting and drift previews.
- `tests/fixtures/plan_drift_substantive_20261205.md` — Added an acceptance-criterion change for substantive drift coverage.
- `tests/fixtures/plan_drift_uncertain_20261205.md` — Added a natural-language dependency that requires owner reconciliation.
- `tests/fixtures/plan_dependencies_cycle_20261205.md` — Added a two-row dependency cycle for confirmation rejection coverage.
- `tests/fixtures/plan_dependencies_missing_20261205.md` — Added a missing dependency target for confirmation rejection coverage.
- `CHANGELOG.md` — Recorded the IP-02B implementation, fixtures, and focused tests.
- `peach/plan.py` — Added source-ordered Markdown plan mapping with stable item IDs, UTF-8 source spans, explicit dependencies, checks, criteria, gates, and dispatchable-row selection. Preserved escaped table-cell source text, mapped standalone-step fields and dependency ranges, excluded gate IDs as task IDs, and surfaced malformed or ambiguous structures. Kept confirmation and drift handling out of IP-02A.
- `tests/test_plan_mapping.py` — Added coverage for nested bilingual lists, compact and escaped-pipe tables, ambiguous dependencies, gate-ID rejection, malformed tables and checkboxes, linked standalone fields, and the actual plan's milestone, execution-row, and standalone-step selection.
- `tests/fixtures/plan_mapping_nested_20261205.md` — Added nested bilingual list, criterion, check, human-gate, and fenced-context input for mapping tests.
- `tests/fixtures/plan_mapping_table_20261205.md` — Added explicitly designated execution rows with dependency, check, criterion, and owner-gate fields.
- `tests/fixtures/plan_mapping_ambiguous_20261205.md` — Added unsupported and missing dependency references plus a later unmarked table to verify dispatch declarations stay scoped.
- `CHANGELOG.md` — Recorded the IP-02A plan source-mapping implementation and fixtures.

## 2026-12-04

- `peach/artifacts.py` — Record managed-copy completion and rollback intent, recover interrupted rollback, and anchor standalone artifact roots through their parent descriptors.
- `peach/state.py` — Persist managed-copy rollback intent before sidecar recovery.
- `tests/test_raw_log_expiry.py` — Cover interrupted rollback sidecar writes and standalone artifact directory substitution during open.
- `tests/test_raw_log_expiry.py` — Cover interrupted reset of an already completed copy, followed by retry or expiry cleanup.
- `tests/test_raw_log_expiry.py` — Cover standalone copy recovery after an interrupted rollback sidecar write.
- `CHANGELOG.md` — Recorded the latest IP-01C repair.
- `peach/artifacts.py` — Verify managed-copy destination identity through completion, reject pre-expiry cleanup evidence and mismatched copy cleanup fields, and open private control roots through their parent descriptors.
- `peach/state.py` — Anchor control-directory initialization to a validated parent-relative descriptor.
- `tests/test_raw_log_expiry.py` — Cover destination substitution after final verification, pre-expiry cleanup timestamps, and mismatched copy cleanup fields.
- `tests/test_raw_log_expiry.py` — Cover destination substitution immediately after SQLite completion and pending rollback.
- `tests/test_state_store.py` — Cover control-directory replacement between inspection and open.
- `CHANGELOG.md` — Recorded the latest IP-01C review repairs.
- `peach/artifacts.py` — Preserve pending cleanup timestamps, reject mismatched sidecar cleanup times, reconcile removed copy paths, close copy descriptors on wrapping failures, and recheck copy publication before completion.
- `peach/artifacts.py` — Allow expired pending publication intent to be reconciled and remove its staging bytes without synthesizing SQLite raw evidence.
- `peach/artifacts.py` — Reject raw publication timestamps after the durable run end during access and cleanup.
- `peach/state.py` — Open the artifact directory relative to the retained control-directory descriptor.
- `tests/test_raw_log_expiry.py` — Extend interrupted cleanup replay and cover a removed copy that remains on disk.
- `tests/test_raw_log_expiry.py` — Cover cleanup of interrupted pending raw publication without a SQLite raw record.
- `tests/test_raw_log_expiry.py` — Cover expired pending raw publication after SQLite registration has committed.
- `tests/test_raw_log_expiry.py` — Use publication times preceding simulated end times and cover post-end publication evidence.
- `tests/test_raw_log_expiry.py` — Cover substitution after initial managed-copy verification.
- `tests/test_raw_log_expiry.py` — Check copy staging and existing-file descriptors close on fdopen failures.
- `tests/test_raw_log_expiry.py` — Reject stale sidecar cleanup timestamps without deletion or normalization.
- `tests/test_state_store.py` — Cover control-directory replacement during store initialization.
- `tests/test_state_store.py` — Exercise the anchored VFS with an actual mismatched file descriptor.
- `CHANGELOG.md` — Recorded the current review-finding repairs and regression coverage.
- `peach/artifacts.py` — Allow replay when a completed copy's parent directory has already been removed.
- `tests/test_raw_log_expiry.py` — Cover repeated cleanup after removal of an empty copy directory.
- `CHANGELOG.md` — Recorded cleanup replay follow-up.
- `peach/artifacts.py` — Replay staging cleanup for raw artifacts and copies already marked removed, preserving completed audit records.
- `tests/test_raw_log_expiry.py` — Cover staging remnants after completed cleanup and idempotent replay.
- `CHANGELOG.md` — Recorded completed-cleanup staging recovery.
- `peach/state.py` — Qualify the loaded unix VFS with matching and mismatched inode opens instead of limiting SQLite to specific version numbers.
- `tests/test_state_store.py` — Verify that VFS qualification rejects a mocked acceptance of mismatched inode evidence.
- `CHANGELOG.md` — Recorded runtime SQLite VFS qualification.
- `peach/state.py` — Permit the SQLite 3.45.1 unix VFS after exercising its opened-file layout and recovery tests on the Ubuntu system interpreter.
- `CHANGELOG.md` — Recorded SQLite compatibility validation.
- `peach/state.py` — Verify the SQLite unix VFS database descriptor against the pinned inode before accepting each open; fail closed on unsupported SQLite VFS versions.
- `tests/test_state_store.py` — Cover temporary regular-file substitution during SQLite open.
- `tests/test_state_store.py` — Check that a journal symlink cannot modify an external file.
- `CHANGELOG.md` — Recorded the SQLite opened-inode verification follow-up.
- `peach/state.py` — Preserve descriptor-relative SQLite database and journal paths with a no-follow VFS and validate the database identity on each connection.
- `tests/test_state_store.py` — Exercise symlink substitution during SQLite open and journal placement after directory replacement.
- `CHANGELOG.md` — Recorded descriptor-relative SQLite VFS hardening.
- `tests/test_raw_log_expiry.py` — Cover direct lifecycle transition replay after a failed sidecar mirror write.
- `tests/test_raw_log_expiry.py` — Cover rejection of sidecar copy publication ahead of SQLite.
- `CHANGELOG.md` — Recorded direct transition recovery coverage.
- `peach/artifacts.py` — Reconcile legacy anonymous copy staging when every copy in the directory belongs to an expired run; retain ambiguous staging when protected copies share the directory.
- `tests/test_raw_log_expiry.py` — Cover legacy staging cleanup and protection of shared active-copy directories.
- `CHANGELOG.md` — Recorded legacy staging reconciliation.
- `peach/state.py` — Revalidate the database identity using no-follow descriptors before opening SQLite connections.
- `tests/test_state_store.py` — Cover replacement of an initialized database by a symlink.
- `CHANGELOG.md` — Recorded the database connection hardening follow-up.
- `peach/artifacts.py` — Remove private incomplete raw staging files for expired digests during cleanup.
- `tests/test_raw_log_expiry.py` — Cover removal of incomplete raw staging bytes after expiry.
- `peach/artifacts.py` — Associate new copy staging entries with their copy IDs and remove them during expiry cleanup.
- `tests/test_raw_log_expiry.py` — Cover expiry cleanup of attributed copy staging bytes.
- `peach/artifacts.py` — Block cleanup when legacy anonymous copy staging entries require reconciliation.
- `tests/test_raw_log_expiry.py` — Cover fail-closed cleanup for legacy copy staging entries.
- `CHANGELOG.md` — Recorded the raw staging cleanup follow-up.
- `peach/artifacts.py` — Reject sidecar cleanup or copy publication states ahead of SQLite, validate pending standalone raw records, and close duplicated descriptors when file wrapping fails.
- `tests/test_raw_log_expiry.py` — Added regressions for sidecar-ahead cleanup, malformed pending standalone evidence, and descriptor wrapping failures.
- `CHANGELOG.md` — Recorded the partial IP-01C review repair.
- `peach/artifacts.py` — Reconcile interrupted publication hard links, reject multiply linked raw reads, and read the registry through a no-follow descriptor.
- `peach/artifacts.py` — Reconcile raw and managed-copy timestamps, cleanup state, and IDs across SQLite and sidecar evidence; preserve copy creation times on retry.
- `peach/artifacts.py` — Reject managed-copy paths that cross mount identities, malformed standalone lifecycle fields, nonterminal ended states, and cleanup evidence inconsistent with run state.
- `peach/state.py` — Require terminal stages for run-end transitions and validate managed-copy publication status and retry metadata.
- `tests/test_raw_log_expiry.py` — Added regressions for hard-link interruption, registry path swaps, metadata replay, attempt-less evidence, lifecycle stages, and mount crossing.
- `tests/test_state_store.py` — Updated the unsupported-schema regression fixture to use schema version 3.
- `peach/artifacts.py` — Require a durable lifecycle before raw publication, reject new raw evidence for ended runs, and use a pending registration marker to recover safely after SQLite/sidecar write interruptions.
- `peach/state.py` — Reconcile the lifecycle sidecar from committed SQLite state before lifecycle transitions and idempotent end/resume retries.
- `tests/test_raw_log_expiry.py` — Added exact retention-boundary, ended-publication, unknown-run, registration-retry, and lifecycle-mirror recovery regressions.
- `peach/artifacts.py` — Anchor registry, digest, managed-copy and cleanup operations to the opened artifact-root descriptor; reject future replay timestamps and validate standalone raw metadata before cleanup; verify managed-copy bytes and file metadata after publication.
- `tests/test_raw_log_expiry.py` — Added regressions for missing standalone cleanup metadata, future SQLite/sidecar cleanup evidence, live root-path substitution, and managed-copy destination substitution after publication.
- `CHANGELOG.md` — Recorded the IP-01C repair and regression-test follow-up.
- `CHANGELOG.md` — Recorded the IP-01C repair follow-up.
- `CHANGELOG.md` — Recorded the artifact-root, cleanup-metadata, and post-publication verification follow-up.

## 2026-12-03

- `peach/state.py` — Added durable run end/resume lifecycle fields, raw-log evidence registration, schema-v1 replay migration, and 30-day cleanup coordination.
- `peach/state.py` — Made ended runs terminal, blocked contradictory lifecycle transitions, and preserved end timestamps across completed transitions.
- `peach/artifacts.py` — Added raw-log publication, active/resumable and post-end access enforcement, private managed copies, and replay-safe interruption cleanup.
- `peach/artifacts.py` — Rejects date-only or naive end timestamps, validates contradictory lifecycle flags, reconciles stale attempt evidence, and performs no-follow managed-copy cleanup.
- `peach/state.py` — Rejects terminal-stage lifecycle contradictions and serializes lifecycle transitions with copy publication and cleanup.
- `peach/artifacts.py` — Made standalone lifecycle setters terminal and immutable, reconciled SQLite and sidecar raw evidence strictly, preserved retry attempt metadata, and serialized copy/cleanup operations.
- `peach/state.py` — Migrated v1 terminal runs from stage and terminal audit history, preserving valid end times or blocking uncertain terminal runs.
- `peach/artifacts.py` — Enforced stage/flag consistency, exact attempt-ID reconciliation, and single-owner managed-parent descriptor cleanup.
- `peach/state.py` — Made v1 terminal migration irreversible across later pause events and authoritative on the newest terminal event; rejected future end timestamps at recording and migration.
- `peach/artifacts.py` — Added strict sidecar digest reconciliation and unlock-safe lock-descriptor closure.
- `peach/state.py` — Initialized migration terminal-event evidence before audit lookup and migrates terminal stages without audit rows as ended/non-resumable with unknown end time.
- `peach/artifacts.py` — Reconciled sidecar managed-copy IDs against lookup keys and SQLite copy records.
- `peach/artifacts.py` — Serialized raw publication and registration with cleanup/lifecycle locks, rejecting expired publication and preventing cleanup from accepting future caller clocks.
- `tests/test_raw_log_expiry.py` — Added active/resumable, expiry, invalid-end-time, interruption retry, audit-retention, stale-evidence, repeated-operation, and primary-workspace regression coverage.
- `tests/test_raw_log_expiry.py` — Added review regressions for terminal resumes, contradictory flags, strict timestamps, parent-symlink replacement, and partial copy/raw unlink retries.
- `tests/test_raw_log_expiry.py` — Added second-round regressions for terminal stages, standalone lifecycle immutability, missing SQLite evidence, retry metadata, copy/end/cleanup races, and partial-cleanup audit history.
- `tests/test_raw_log_expiry.py` — Added cleanup/publication race and future cleanup clock regressions.
- `tests/test_state_store.py` — Updated the unsupported-schema fixture to reserve the new lifecycle schema version.
- `CHANGELOG.md` — Recorded the IP-01C raw-log lifecycle implementation and directly related test updates.

- `peach/workspace.py` — Bound bootstrap imports to sealed owner approvals, revalidated index and attribute state during exact-result recovery, and rejected file mode or metadata drift.
- `tests/test_state_workspace.py` — Added approval-seal, exact-result recovery, executable-mode, `.gitattributes`, synthetic mountinfo, linked-worktree-source, and optional bind-mount regression coverage.
- `CHANGELOG.md` — Recorded the IP-01B independent review fixes and review-finding closures.

- `AGENTS.md` — Clarified the requirement for detailed, understandable docstrings and comments.
- `CHANGELOG.md` — Recorded the project comment guidance update.

- `peach/state.py` — Expanded class, method and transaction comments to explain state versions, auditing and recovery.
- `peach/artifacts.py` — Explained private storage, digest checks, staging and atomic publication in docstrings and comments.
- `CHANGELOG.md` — Recorded the IP-01A code explanation updates.

- `pyproject.toml` — Added Python package metadata and a setuptools build for PEACH with no runtime dependencies.
- `peach/state.py` — Added versioned SQLite workflow state and atomic audit events with duplicate-command and stale-state checks.
- `peach/artifacts.py` — Added private SHA-256 artifact storage with atomic publication, verified reads, and safe retries after interruption.
- `tests/test_state_store.py` — Added SQLite rollback and reopen checks, artifact interruption and retry checks, and privacy and digest validation checks.
- `CHANGELOG.md` — Recorded the IP-01A storage foundation and its tests.

- `docs/IMPLEMENTATION_PLAN_INDEPENDENT_REVIEW_20261203.md` — Independently reviewed the implementation-plan snapshot, execution slices, dependency graph, bootstrap and self-hosting cutoffs, promotion recovery, qualification gates, and owner-confirmation readiness.
- `CHANGELOG.md` — Recorded the independent implementation-plan review and its changelog entry.

- `docs/IMPLEMENTATION_PLAN_20261203.md` — Divided larger milestones into bounded execution steps for individual GPT-6 Luna sessions. Specified the input brief, cumulative checks, and evidence handoff for each slice.
- `CHANGELOG.md` — Recorded the implementation plan's session-sized breakdown.

- `docs/IMPLEMENTATION_PLAN_20261203.md` — Set the qualified bootstrap cutoff, the first supervised self-hosted step, and PEACH execution through final acceptance. Defined runner promotion, recovery, and the independent review handoff.
- `CHANGELOG.md` — Recorded the implementation plan.

- `docs/PROJECT_CONTEXT.md` — Recorded the owner's requirement for exact self-hosting step boundaries and a planning handoff covering entry evidence, continued self-iteration and runner promotion/recovery.
- `CHANGELOG.md` — Recorded the self-iteration planning clarification.

- `docs/PROJECT_CONTEXT.md` — Recorded the verified design-review PASS, planning readiness, finding dispositions and next planning handoff.
- `CHANGELOG.md` — Recorded the post-design-review context update.

- `docs/SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md` — Independently reviewed the A-03 system design, baseline persistence, staged gates, recovery contracts and implementation-planning readiness.
- `CHANGELOG.md` — Recorded the independent system-design review and its changelog entry.
- `docs/SYSTEM_DESIGN_20261203.md` — Designed the A-03 baseline workflow, evidence and recovery contracts, qualification gates, and independent review handoff.
- `docs/PROJECT_CONTEXT.md` — Recorded the design draft, open qualification obligations and next independent review.
- `CHANGELOG.md` — Recorded the system design and context update.

- `docs/FEASIBILITY_REVIEW.md` — Corrected the IR-01 acceptance wording and clarified the RR-01 raw-log history boundary while retaining pending history decisions.
- `README.md` — Corrected the requirements link and added Agent Arena to the research references for RIR-03.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the documentary corrections and retained B-03 and DC-01 for owner decision.
- `docs/PROJECT_CONTEXT.md` — Updated the handover to reflect the IR-01 and RR-01 wording corrections.
- `CHANGELOG.md` — Recorded the IR-01, RR-01 and RIR-03 corrections.
- `docs/PROJECT_REQUIREMENTS.md` — Persisted the approved, unchanged requirements blob in commit `3aa40f4` for PBD-01.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the PBD-01 baseline commit and pending independent verification.
- `docs/PROJECT_CONTEXT.md` — Recorded the PBD-01 baseline commit and pending independent verification.
- `CHANGELOG.md` — Recorded the baseline persistence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the independent blocker-closure verdict and the remaining PBD-01 and PBD-02 obligations.
- `docs/PROJECT_CONTEXT.md` — Updated the handover for V-05 PASS, independent design readiness, and the outstanding findings.
- `CHANGELOG.md` — Recorded the readiness and context updates.
- `docs/PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md` — Added the independent pre-design blocker closure review with PASS evidence verdict and READY FOR SYSTEM DESIGN readiness verdict.
- `CHANGELOG.md` — Recorded the 20261203 independent blocker closure review.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Closed V-05 as PASS after trusted-folder initial/resume probes confirmed native-sandbox protection with maximum enabled tools.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Marked V-05 PASS and removed it from the system-design blocker list.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded all pre-design technical gates as passed and queued independent readiness reassessment.
- `docs/HUMAN_DECISIONS.md` — Recorded the native-sandbox-first decision and updated the design-gate evidence.
- `CHANGELOG.md` — Recorded V-05 closure and the independent readiness reassessment handoff.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added actual-repository Copilot native-sandbox evidence, project-policy scope, and initial/resume results.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Recorded the Owner's native-sandbox-first decision, user-level policy requirement, and remaining production-role evidence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-05 with the validated native boundary and remaining user-level policy lifecycle checks.
- `docs/HUMAN_DECISIONS.md` — Recorded the Owner's native-sandbox-first path decision with outer Bubblewrap as fallback.
- `CHANGELOG.md` — Recorded the V-05 native-sandbox repository-path probe.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the selected outer Bubblewrap path's nested namespace failure and the unverified Copilot login-state boundary for outer-only runs.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 with the isolation-path decision now required.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the V-05 blocker to require an Owner-selected viable isolation path before production-role checks.
- `CHANGELOG.md` — Recorded the V-05 outer Bubblewrap combination finding.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added Copilot sandbox resume evidence and an actual-repository startup check; clarified the remaining saved-trust and production-launcher gap.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 for native sandbox resume evidence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the remaining V-05 production-launcher blocker.
- `CHANGELOG.md` — Recorded the V-05 resume and actual-repository checks.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded successful native Copilot sandbox checks for protected paths, subprocesses, scratch writes, and file-edit denials; documented remaining production-role evidence.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 with the native sandbox results and remaining role-specific checks.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-05 evidence and remaining blockers after the native sandbox test.
- `CHANGELOG.md` — Recorded the V-05 native sandbox verification.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Completed V-06 with a persistent Ubuntu guest reboot/power-cycle probe and documented its remaining scope limits.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Marked V-06 PASS with links to the process and guest-reboot evidence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Resolved V-06 and recorded V-05 as the remaining pre-design technical blocker.
- `CHANGELOG.md` — Recorded V-06 completion.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the installed QEMU/libvirt versions and the remaining KVM device and privilege blocker for V-06.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the V-06 environment prerequisite.
- `CHANGELOG.md` — Recorded the post-installation V-06 check.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the V-06 probe rerun and the absence of local disposable VM capability for a real reboot test.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-06 with the rerun and its disposable host requirement.
- `docs/SYSTEM_DESIGN_READINESS.md` — Documented the remaining V-06 environment blocker.
- `CHANGELOG.md` — Recorded the V-06 continuation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added the Copilot Bash write-denial test under the external read-only Bubblewrap boundary and documented the native shell runner limitation.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 to include the Bash probe.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the V-05 remaining evidence.
- `CHANGELOG.md` — Recorded the Bash boundary test.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added the live Copilot Reviewer file-tool test, protected-path denials, allowed scratch write, and unavailable shell runner evidence.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 with the live tool test status and shell runner limitation.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-05 partial resolution and remaining boundary checks.
- `CHANGELOG.md` — Recorded the live V-05 test.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the authenticated Copilot model, reasoning setting, subscription preflight, and successful synthetic request.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-01 to PASS.
- `docs/SYSTEM_DESIGN_READINESS.md` — Closed V-01 and retained the other design gates.
- `docs/HUMAN_DECISIONS.md` — Updated the status of the authorized V-01 requests.
- `CHANGELOG.md` — Recorded the Copilot validation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the Copilot authentication preflight retry after the owner's login.
- `CHANGELOG.md` — Recorded the Copilot preflight retry.
- `docs/HUMAN_DECISIONS.md` — Recorded the owner's confirmation of the Copilot validation model.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the Copilot ACP authentication preflight and its isolation limitation.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated the V-01 validation status.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the remaining V-01 blocker.
- `CHANGELOG.md` — Recorded the Copilot validation update.
- `docs/HUMAN_DECISIONS.md` — Recorded the model condition for the authorized V-01 sample.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the completed Codex GPT-6 Luna subscription test and remaining Copilot evidence.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated the V-01 execution status.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-01 to partially resolved.
- `CHANGELOG.md` — Recorded the V-01 Codex validation updates.
- `docs/HUMAN_DECISIONS.md` — Recorded the owner's A-03 approval of the complete, hash-pinned requirements baseline.
- `docs/REQUIREMENTS_CHANGE_LOG.md` — Recorded the approved baseline and the trigger for the remaining A-02 decision.
- `docs/SYSTEM_DESIGN_READINESS.md` — Closed A-03 and recorded the three open pre-design validation gates.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Updated the requirements approval status and remaining actions.
- `CHANGELOG.md` — Recorded the A-03 approval updates.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded pre-design results for V-01, V-05, and V-06, including authorization boundaries, observed results, and reproducible probes. Used the exact filename requested.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated the status and evidence links for the three pre-design validations.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the four unresolved pre-design blockers, their closure criteria, and the effect of the candidate requirements on the stale IR-01 wording.
- `CHANGELOG.md` — Recorded the pre-design validation and readiness updates.
- `AGENTS.md` — Added a rule to include a `YYYYMMDD` creation date in each new documentation filename.
- `CHANGELOG.md` — Recorded the documentation filename rule.
- `docs/FEASIBILITY_INDEPENDENT_REVIEW.md` — Added the independent audit of the technical feasibility review: requirement traceability, claim verification, harness/classification corrections, reliability, human-in-the-loop, security, reference-project research, risk, MVP, validation, and independent verdicts. The filename follows an explicit task instruction and therefore omits the `YYYYMMDD` suffix required by `AGENTS.md`.
- `CHANGELOG.md` — Recorded the independent feasibility audit.
- `docs/FEASIBILITY_REVIEW.md` — Revised the feasibility assessment after independent audit. Restored baseline acceptance and release requirements, incorporated verified harness evidence, and clarified isolation, regression, recovery and validation gates.
- `docs/FEASIBILITY_FINDINGS_RESOLUTION.md` — Recorded dispositions and remaining gates for IR-01 through IR-18. Used the exact filename requested for this deliverable.
- `docs/FEASIBILITY_INDEPENDENT_REVIEW.md` — Appended Round 2: independent re-review of the revised assessment and resolution record, with per-finding verification (17 CLOSED, IR-01 PARTIALLY CLOSED), disputed/deferred assessment, regression checks (RR-01), outstanding validation gates, human decisions, and updated quality and project verdicts.
- `CHANGELOG.md` — Recorded the Round 2 re-review.
- `CHANGELOG.md` — Recorded the feasibility revision and finding resolutions.
- `docs/FEASIBILITY_REVIEW.md` — Recorded 14 owner decisions on step acceptance, release scope, provider use, logging, recovery and worktree defaults. Distinguished confirmed policies from pending qualification and spending authorization.
- `docs/FEASIBILITY_FINDINGS_RESOLUTION.md` — Updated affected audit dispositions and remaining validation gates after the owner decisions.
- `CHANGELOG.md` — Recorded the owner decisions and audit disposition updates.
- `docs/HUMAN_DECISIONS.md` — Consolidated confirmed and pending decisions, proposed requirement refinements, and validation and readiness gates from the Round 2 feasibility review. Used the exact filename requested for the decision register.
- `CHANGELOG.md` — Recorded the human decision register.
- `docs/HUMAN_DECISIONS.md` — Recorded the A-01 choice to use the current local accounts for a paid qualification, with the combined spending cap and currency pending.
- `CHANGELOG.md` — Recorded the A-01 decision update.
- `docs/HUMAN_DECISIONS.md` — Recorded the owner's subscription clarification and the subscription-only authorization for A-01. Updated billing preflight evidence and kept V-01 pending.
- `CHANGELOG.md` — Recorded the A-01 subscription clarification.
- `docs/PROJECT_REQUIREMENTS.md` — Incorporated confirmed owner decisions, clarified step acceptance and recovery, and recorded MVP, 1.0 and deferred scope.
- `docs/REQUIREMENTS_CHANGE_LOG.md` — Recorded original and revised requirements, approved decision mappings, and proposals still pending. Used the exact filename requested.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Consolidated pending capability checks, minimum evidence and readiness gates. Used the exact filename requested.
- `docs/SYSTEM_DESIGN_READINESS.md` — Assessed Round 2 conditions and remaining design blockers. Used the exact filename requested.
- `CHANGELOG.md` — Recorded the requirements refinement and readiness documents.

## 2026-12-02

- `.gitignore` — Added common Python ignores for caches, virtual environments, build artifacts, and editor files.
- `README.md` — Created as an empty placeholder.
- `AGENTS.md` — Added concise Python project guidance and the changelog maintenance rule.
- `CHANGELOG.md` — Created this per-file change history.
- `README.md` — Updated the license section to MIT and corrected the requirements document link.
- `CHANGELOG.md` — Recorded the README review changes.
- `docs/FEASIBILITY_REVIEW.md` — Added the independent PEACH feasibility review, harness evidence, and conditions for proceeding to system design.
- `CHANGELOG.md` — Recorded the feasibility review.
- `docs/FEASIBILITY_REVIEW.md` — Updated first-version scope to qualify Codex, GitHub Copilot CLI, and Pi; require immediate error reporting and human-directed retries or harness switching; added profile, failure-handling, and state-preservation validation criteria.
- `CHANGELOG.md` — Recorded the first-version scope decision.
- `docs/FEASIBILITY_REVIEW.md` — Clarified that first-version harness CLIs run sequentially; narrowed concurrency concerns to duplicate PEACH workflows, lingering child processes, outside workspace edits, and deferred parallel projects.
- `CHANGELOG.md` — Recorded the sequential execution clarification.
- `docs/FEASIBILITY_REVIEW.md` — Tightened PASS to require zero findings at every severity and passing evidence for all required tests; a clean PASS completes the step. Added a per-step commit/push choice with separate Git-operation status and validation criteria.
- `CHANGELOG.md` — Recorded the review acceptance and Git workflow decision.
- `docs/FEASIBILITY_REVIEW.md` — Prioritized an early self-hosting vertical slice: run one step of PEACH's own confirmed plan in an isolated repository worktree, recover across restart, and exercise the manual error and Git flows before deferred product surfaces.
- `CHANGELOG.md` — Recorded the self-hosting milestone decision.
- `docs/FEASIBILITY_REVIEW.md` — Explicitly deferred quota/credit monitoring and usage reporting so these are not prerequisites for the first self-hosting loop.
- `CHANGELOG.md` — Recorded the quota-reporting scope decision.
- `tests/fixtures/closed_loop_dummy_project/README.md` — Added setup and test instructions for an isolated, dependency-free PEACH end-to-end target.
- `tests/fixtures/closed_loop_dummy_project/PLAN.md` — Added a two-step cents calculator plan with explicit acceptance and test commands.
- `tests/fixtures/closed_loop_dummy_project/mini_budget.py` — Added the intentionally incomplete starter module for the dummy project.
- `tests/fixtures/closed_loop_dummy_project/tests/test_calculator.py` — Added standard-library unit tests for the first planned step.
- `tests/fixtures/closed_loop_dummy_project/tests/test_cli.py` — Added standard-library CLI acceptance tests for the second planned step.
- `tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md` — Added reproducible procedures for clean completion, minor-finding repair, restart, manual switch, and Git safety scenarios.
- `docs/FEASIBILITY_REVIEW.md` — Added the dummy project as the first end-to-end target and moved self-hosting PEACH to the following milestone.
- `CHANGELOG.md` — Recorded the dummy-project fixture and validation sequence.
- `.reviews/IP-06E/round_20_integrity_pre_invocation_revision_03.json` — Record the final synchronized 84-candidate/224-input integrity gate before the sole remaining invocation.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the final R20 pre-invocation gate path and require it to pass before invoking Copilot.
- `CHANGELOG.md` — Record the final R20 pre-invocation checkpoint and this changelog update.

- `.reviews/IP-06E/round_20_integrity_preflight_assessment.md` and `round_20_integrity_pre_invocation.json` — Preserve the local R20 preflight failure caused solely by parsing the CLI version output as a bare number; Copilot was not invoked and the attempt count remains 19/20.
- `.reviews/IP-06E/round_20_prompt_revision_02.md`, `round_20_revision_02_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_20_revision_02` — Carry the preflight correction forward into a fresh 84-candidate/224-input R20 snapshot.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record the R20 preflight failure, unchanged attempt count, corrected prompt, and revised snapshot.
- `CHANGELOG.md` — Record the R20 preflight correction and this changelog update.

- `.reviews/IP-06E/round_20_prompt.md` — Prepare the final authorized full-step review, explicitly cover R19 setup failure and corrected integrity evidence, require all nine report sections, and direct execution/output to the isolated snapshot.
- `.reviews/IP-06E/round_20_candidate_paths.json`, `.reviews/IP-06E/round_20_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_20` — Prepare 84 candidate files and 220 review inputs, including all R19 setup/reassessment evidence and verified historical source copies.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Record R19 at 19/20 and R20's isolated snapshot, attempt limit, and pending integrity gate.
- `CHANGELOG.md` — Record R20 preparation and this changelog update.

- `.reviews/IP-06E/round_19_integrity_reconciliation_revision_02.json` and `round_19_assessment_reassessment_revision_02.md` — Correct a false process-presence result caused by the prior `pgrep -af` check matching its own inline command; exact process-name inspection finds no Copilot process and the consolidated integrity gate passes.
- `.reviews/EXECUTION_STATE.md` and `docs/PROJECT_CONTEXT.md` — Point the current IP-06E checkpoint to the corrected R19 reconciliation.
- `CHANGELOG.md` — Record the R19 reconciliation correction and this changelog update.

- `.reviews/IP-06E/round_19_invocation_rejection.md`, `round_19_stderr.log`, `round_19_exit_status.txt`, `round_19_review.md`, and `round_19_report_protocol_validation.json` — Preserve the automatic-approval rejection before Copilot process launch; no report content or verdict was produced.
- `.reviews/IP-06E/round_19_integrity_reconciliation.json` and `round_19_assessment_reassessment.md` — Correct the false-negative post-check by comparing snapshot-only historical files in place and recomputing the complete repository identity; confirm candidate, review-input, snapshot inventory, and excluded-user-file integrity.
- `.reviews/EXECUTION_STATE.md` — Record R19 as consumed setup failure at 19/20 and R20 as the final authorized attempt, using the isolated snapshot directory.
- `docs/PROJECT_CONTEXT.md` — Update the IP-06E handoff with the corrected R19 integrity result and R20 cwd/output constraint.
- `CHANGELOG.md` — Record the R19 setup failure assessment and this changelog update.

- `.reviews/IP-06E/round_19_prompt_revision_02.md` — Add the explicit nine-section report contract required by the active workflow and document why the initial preflight was preserved without invoking Copilot.
- `.reviews/IP-06E/round_19_revision_02_candidate_paths.json`, `.reviews/IP-06E/round_19_revision_02_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_19_revision_02` — Prepare a fresh 84-file candidate and 204 review inputs, including the failed preflight record and assessment, with caches and the unrelated user document excluded.
- `.reviews/EXECUTION_STATE.md` — Record the corrected R19 prompt/snapshot and the pending revision-02 integrity gate at 18/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update the handoff to the corrected R19 prompt/snapshot and pending gate.
- `CHANGELOG.md` — Record R19 revision 02 preparation and this changelog update.

- `.reviews/IP-06E/round_19_integrity_preflight_assessment.md` — Assess the failed R19 prompt-section gate, confirm no Copilot invocation or attempt consumption, and require a uniquely named corrected prompt/snapshot.
- `.reviews/IP-06E/round_19_integrity_pre_invocation_final.json` — Preserve the initial failed gate record; candidate/input, repository, cache, user-file, historical-hash, and CLI checks passed, but the required-report-section prompt check did not.
- `.reviews/EXECUTION_STATE.md` — Record the preflight failure, unchanged 18/20 count, and corrected-prompt recovery action.
- `docs/PROJECT_CONTEXT.md` — Record the R19 prompt-section gate failure and that Copilot was not invoked.
- `CHANGELOG.md` — Record the failed R19 preflight and this progress update.

- `.reviews/IP-06E/round_19_prompt.md` — Prepare the fresh full-step R19 review, carry forward R18's four findings and historical evidence, correct stale remediation descriptions, and require verification of the retained-context privacy boundary.
- `.reviews/IP-06E/round_19_candidate_paths.json`, `.reviews/IP-06E/round_19_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_19` — Prepare the 84-file candidate and 200 review inputs, carry forward 11 historical source files matching verified R18 hashes, and exclude caches and the unrelated user document.
- `.reviews/EXECUTION_STATE.md` — Record R19 prompt/snapshot preparation at 18/20 attempts and the pending final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Update the IP-06E handoff with the R19 snapshot counts and pending integrity gate.
- `CHANGELOG.md` — Record R19 preparation and this changelog update.

- `peach/state.py` — Reject malformed, duplicate-key, nonstandard, deeply nested, and non-reference-list audit evidence with a lifecycle-domain error.
- `peach/report.py` — Normalize malformed retained audit history to `FinalReportError` during public report loading.
- `peach/checks.py` — Validate persisted receipt attempts against retained command/environment identity; fail closed on v2 receipts, omit raw environment values and command arguments from context, and normalize artifact-read failures.
- `peach/decisions.py` — Reconstruct cumulative per-check attempt IDs from retained receipt evidence without conflating Runner check-stage IDs; bind persisted authority envelopes to exact evaluation claims and rows.
- `tests/test_workflow.py` — Cover corrupt audit JSON, unreferenced cumulative attempts, receipt/context mismatch, old receipt rejection, and arbitrary human/criterion attestation bytes.
- `tests/test_check_receipts.py` — Verify a real execution receipt replays offline and that retained context does not contain raw environment values or command arguments.
- `tests/test_step_acceptance.py` — Retain canonical execution-context records in synthetic receipt fixtures.
- `.reviews/IP-06E/round_18_assessment.md` and `.reviews/IP-06E/round_18_report_protocol_reassessment.json` — Preserve the four-finding assessment and correct false protocol flags before remediation.
- `.reviews/EXECUTION_STATE.md` — Record R18 history, remediation/self-review, clean 372-test adjacent run, remaining attempts, and R19 handoff.
- `docs/PROJECT_CONTEXT.md` — Replace the stale R17 checkpoint with R18 assessment and remediation status, occurrence limits, and R19 as next.
- `CHANGELOG.md` — Record R18 remediation and this progress update.

- `peach/checks.py` — Add offline validation of persisted standard check receipts against the confirmed check, candidate seal, evaluation and attempt bindings, output manifest, retained outputs, and passing status.
- `peach/decisions.py` — Revalidate plan-required criterion decisions and human approvals on public report load; bind cumulative receipt digests to retained successful-check event evidence while preserving the live authority path.
- `peach/report.py` — Replay accepted lifecycle actor identity against the saved runner policy and invoke durable acceptance-gate and cumulative-receipt validation for every accepted step.
- `tests/test_workflow.py` — Cover coordinated and individual actor substitution, omitted criteria/approvals, receipts absent from successful check events, and rejection of nonstandard receipt formats.
- `tests/test_step_acceptance.py` — Emit canonical standard receipt fixtures for synthetic acceptance flows.
- `tests/test_runner_stages.py` — Bind synthetic check fixtures to the current plan after presentation-only plan updates and retain canonical receipt evidence.
- `.reviews/EXECUTION_STATE.md` — Record R17 remediation, self-review, corrected regression results, evidence limitations, and R18 as the next attempt at 17/20.
- `docs/PROJECT_CONTEXT.md` — Update the IP-06E handoff with R17 remediation status, validation evidence, and the remaining review limit.
- `CHANGELOG.md` — Record per-file R17 remediation and progress updates.
- `.reviews/IP-06E/round_18_prompt.md` — Prepare the fresh full-step review prompt at attempt 18/20, include R17 findings and historical evidence boundaries, correct the nonexistent R16 artifact reference, and require every report section.
- `.reviews/IP-06E/round_18_candidate_paths.json`, `.reviews/IP-06E/round_18_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_18` — Prepare an isolated 84-file candidate and 190 review inputs, carrying forward 11 historical sources whose hashes match the verified R17 snapshot.
- `.reviews/EXECUTION_STATE.md` — Record R18 snapshot preparation and the pending final integrity gate at 17/20 consumed attempts.
- `docs/PROJECT_CONTEXT.md` — Update the next action to R18 final integrity verification and invocation.
- `CHANGELOG.md` — Record R18 prompt/snapshot preparation and this changelog update.
- `.reviews/IP-06E/round_17_assessment.md` — Independently reproduce and classify all three R17 findings, compare them with R12/R16 and the pre-R16-review snapshot, and record that product-run occurrence remains unknown before remediation.
- `.reviews/IP-06E/round_17_report_protocol_reassessment.json` — Correct the original protocol record's missing trace/deviation fields, document the omitted Optional recommendations section, and flag the prompt's nonexistent R16 diagnostic reference.
- `.reviews/EXECUTION_STATE.md` — Record the R17 FAIL assessment at 17/20 attempts and the active root-cause remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status to R17 assessment and remediation.
- `CHANGELOG.md` — Record the R17 assessment checkpoint and this changelog update.
- `.reviews/IP-06E/round_17_prompt.md` — Prepare a fresh full-step review with all R16 findings, R12 recurrence evidence, and explicit limits on claims about actual product-run occurrence.
- `.reviews/IP-06E/round_17_candidate_paths.json`, `.reviews/IP-06E/round_17_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_17` — Prepare the 84-file candidate and 175 review inputs, preserving historical evidence from the verified R16 snapshot and excluding the unrelated user document.
- `.reviews/IP-06E/round_17_integrity_preflight_diagnostic.json` — Record preliminary candidate/input hashes, repository identity and snapshot inventory; a corrected prompt-heading assertion and final gate remain pending.
- `.reviews/EXECUTION_STATE.md` — Record R17 prompt/snapshot preparation at the preserved 16/20 attempt count and the pending final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Update the next action to final R17 integrity verification and invocation.
- `CHANGELOG.md` — Record R17 preparation and this changelog update.
- `.reviews/EXECUTION_STATE.md` — Record completed R16 remediation, eight focused passes, 364 adjacent-suite passes, static checks, self-review and preserved 16/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Update the active IP-06E checkpoint and next action to R17 preparation.
- `CHANGELOG.md` — Record the final R16 validation results and this changelog update.
- `peach/decisions.py` — Add shared offline validation for persisted cumulative attestations, qualifications, receipts, attempt sets, plan prefixes and evidence references; reuse it in final-check replay while retaining authority verification.
- `peach/report.py` — Reconstruct public-load accepted history, review provenance/history, policy/evaluation bindings, coder lifecycle, handover and final-check lineage from retained evidence without re-registering transient authorities.
- `tests/test_workflow.py` — Add regressions for lifecycle actor/chronology/handover contradictions, fixture review provenance, unavailable prior-review digests, unauthenticated policy bindings and arbitrary final attestation bytes.
- `.reviews/EXECUTION_STATE.md` — Record R16 remediation, focused test/static results and the pending final adjacent-suite run at 16/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update the R16 handoff to the remediation and current validation checkpoint.
- `CHANGELOG.md` — Record the R16 remediation checkpoint and this changelog update.
- `.reviews/EXECUTION_STATE.md` — Record the R16 FAIL assessment, historical recurrence and product-run evidence limits, active root-cause remediation, and preserved 16/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E checkpoint from R15 preparation to R16 assessment and remediation.
- `CHANGELOG.md` — Record the R16 assessment checkpoint and this changelog update.
- `.reviews/IP-06E/round_16_prompt.md` — Prepare a fresh full-step IP-06E review at attempt 16/20, carry forward R15 findings and counter-evidence, distinguish prior code paths/findings from product-run evidence, and correct R15 report-format issues.
- `.reviews/IP-06E/round_16_candidate_paths.json`, `.reviews/IP-06E/round_16_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_16` — Prepare the 84-file isolated candidate and 164 review inputs, including all R15 review/assessment/integrity/protocol evidence and earlier source/review history while removing caches and excluding the unrelated user document.
- `.reviews/EXECUTION_STATE.md` — Record R16 prompt and snapshot preparation at the preserved 15/20 attempt count, before final integrity/configuration checks and invocation.
- `docs/PROJECT_CONTEXT.md` — Record the R16 prompt/snapshot counts, user-document exclusion, and final pre-invocation gate.
- `CHANGELOG.md` — Record the R16 prompt, snapshot, and progress-tracking update.
- `.reviews/IP-06E/round_15_assessment.md` — Validate R15-F01 and the narrow R15-F03 StateStore error-boundary defect, reject the BOM finding with RFC 8259 counter-evidence, correct the report-loader claim, compare prior findings and code snapshots, and record unknown product-run occurrence.
- `peach/report.py` — Validate canonical run-start binding and exact accepted-step event rows at public load for current and migrated reports, preserving structural-only post-expiry loading without runtime authority registration.
- `peach/state.py` — Convert deep run-start JSON `RecursionError` to the existing lifecycle conflict error.
- `tests/test_workflow.py` — Add regressions for changed current accepted-event evidence, current and migrated cross-run start bindings, and deeply nested run-start JSON; retain valid migration and raw-log-expiry controls.
- `.reviews/EXECUTION_STATE.md` — Record the R15 FAIL assessment, historical comparison and remediation checkpoint at 15/20, with adjacent-suite validation pending.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status to R15 and summarize the assessed findings and active validation gate.
- `CHANGELOG.md` — Record this R15 assessment and remediation checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record complete R15 remediation/self-review, 8 focused tests, 359 passing adjacent tests, static checks, and round 16 as next.
- `docs/PROJECT_CONTEXT.md` — Record the completed R15 validation gate and round 16 handoff.
- `CHANGELOG.md` — Record final R15 validation and this changelog update.
- `.reviews/IP-06E/round_15_prompt.md` — Prepare a fresh full-step IP-06E review that carries the R13 remediation findings, records R14 as a setup-only failure, and directs the previously successful managed session-registration route without changing review criteria.
- `.reviews/IP-06E/round_15_candidate_paths.json`, `.reviews/IP-06E/round_15_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_15` — Prepare the 84-file candidate and 153 review inputs, including all R14 setup-failure artifacts and earlier source/review history while excluding caches and the unrelated user document.
- `.reviews/IP-06E/round_15_integrity_preflight_diagnostic.json` — Preserve the preliminary pre-sync integrity snapshot without replacing it when progress documents were updated.
- `.reviews/IP-06E/round_15_integrity_pre_invocation_final.json` — Record final matching candidate/input hashes, repository state, no-cache scan, user-document exclusion, and required Copilot flags before managed invocation 15.
- `.reviews/EXECUTION_STATE.md` — Record R15 preparation and passed final integrity gate at 14/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Record R15 prompt/snapshot counts and the passed final integrity gate before managed invocation.
- `CHANGELOG.md` — Record the R15 preparation checkpoint and integrity artifacts.
- `.reviews/IP-06E/round_14_review.md`, `.reviews/IP-06E/round_14_stderr.log`, and `.reviews/IP-06E/round_14_exit_status.txt` — Record the empty report, read-only Copilot session-store ownership failure, and exit status 1 before review content was produced.
- `.reviews/IP-06E/round_14_report_protocol_validation.json` and `.reviews/IP-06E/round_14_integrity_after.json` — Confirm no report verdict/findings, unchanged 84 candidate files and 143 inputs, unchanged source/snapshot repository identity, no added cache/files, and unchanged exclusion of the user document.
- `.reviews/IP-06E/round_14_assessment.md` — Classify the attempt as setup-only, compare the exact recurrence with R05 and the successful managed-elevation route in R06, and authorize a fresh R15 attempt without candidate remediation.
- `.reviews/EXECUTION_STATE.md` — Record the consumed R14 setup failure, clean post-invocation integrity, preserved 14/20 count, and R15 managed-elevation handoff.
- `docs/PROJECT_CONTEXT.md` — Replace the pending R14 invocation note with its setup-only outcome and the R15 recovery route.
- `CHANGELOG.md` — Record R14's setup failure, integrity evidence, assessment, and synchronized handoff.
- `.reviews/historical/IP-06E/round_13_before_remediation/peach/state.py`, `.reviews/historical/IP-06E/round_13_before_remediation/peach/report.py`, and `.reviews/historical/IP-06E/round_13_before_remediation/tests/test_workflow.py` — Preserve verified pre-remediation R13 source copies for precise historical comparison.
- `.reviews/IP-06E/round_14_prompt.md` — Prepare a fresh full-step review prompt that verifies R13-F01, R13-F02, and the remediation self-review finding R13-SR01, preserves compatibility requirements, and asks the reviewer to distinguish prior code paths, prior findings, and actual product-run evidence.
- `.reviews/IP-06E/round_14_candidate_paths.json`, `.reviews/IP-06E/round_14_review_input_paths.json`, and `.reviews/IP-06E/snapshot_round_14` — Prepare the 84-file isolated candidate and 143 review inputs, including complete R13 review/assessment/integrity evidence and pre-remediation source copies; exclude caches and the unrelated user document.
- `.reviews/IP-06E/round_14_integrity_pre_invocation_final.json` — Record matching candidate/review-input hashes, source/snapshot repository identity, ignored-cache scan, excluded user-document hash, ignored review directory, and availability of required Copilot CLI flags before attempt 14.
- `.reviews/EXECUTION_STATE.md` — Record R14 snapshot preparation and passed final integrity/configuration gate at the preserved 13/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record the R14 prompt/snapshot counts and passed final pre-invocation gate.
- `CHANGELOG.md` — Record R14 preparation, integrity evidence, and the artifact inventory.
- `.reviews/EXECUTION_STATE.md` — Record completed R13 remediation, 355 passing adjacent tests, self-review and validation evidence, baseline formatter comparison, historical occurrence limits, and R14 as the next review at 13/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Replace the stale R13-pending handoff with verified remediation and validation results, preserve product-run evidence limits, and set R14 as the next action.
- `CHANGELOG.md` — Record the final R13 validation checkpoint and synchronize the execution and project-context handoff.
- `.reviews/IP-06E/round_12_prompt.md` — Prepare a fresh full-step review that verifies all R11 remediations, directly checks the R09–R11 public-schema recurrence/root cause, and preserves the product-run evidence limit.
- `.reviews/historical/IP-06E/round_11_before_remediation/peach/report.py`, `.reviews/historical/IP-06E/round_11_before_remediation/peach/state.py`, and `.reviews/historical/IP-06E/round_11_before_remediation/tests/test_workflow.py` — Preserve the exact pre-R11-remediation candidate sources for independent historical comparison.
- `.reviews/EXECUTION_STATE.md` — Record R12 prompt preparation at the preserved 11/20 attempt count and list the pending snapshot/integrity gates.
- `docs/PROJECT_CONTEXT.md` — Record that R11 remediation is complete and R12 preparation is underway.
- `.reviews/IP-06E/round_12_candidate_paths.json`, `.reviews/IP-06E/round_12_review_input_paths.json`, `.reviews/IP-06E/round_12_integrity_pre_invocation_final.json`, and `.reviews/IP-06E/snapshot_round_12` — Prepare and verify the 84-file isolated R12 candidate and 118 review inputs before external review; 11 older historical source copies match the R11 integrity record and are carried forward from its isolated snapshot. Post-review checks confirm all candidate and input hashes unchanged, with only an ignored Ruff cache and Copilot's detailed report added to the snapshot.
- `.reviews/IP-06E/round_12_review.md` — Preserve Copilot CLI stdout, including process narration and the final FAIL summary.
- `.reviews/IP-06E/round_12_detail_report.md` — Preserve the complete structured Copilot report byte-for-byte from the isolated R12 snapshot; it contains four findings and one final FAIL verdict.
- `.reviews/IP-06E/round_12_exit_status.txt` and `.reviews/IP-06E/round_12_stderr.log` — Record exit status 0 and empty stderr.
- `.reviews/IP-06E/round_12_report_protocol_validation.json` — Distinguish the narrated/incomplete stdout transcript from the complete detailed report and record the single final verdict.
- `.reviews/IP-06E/round_12_integrity_after.json` — Record unchanged candidate/review-input hashes and repository state, the excluded unrelated user file, the snapshot Ruff cache, and exact report artifacts.
- `.reviews/IP-06E/round_12_assessment.md` — Validate four public report findings plus the parse-corrupt R11-F03 residual, directly reproduce them in current and R10 code, document the R09 state-source match and product-run evidence limits, and set the root-cause remediation gate before R13.
- `peach/report.py` — Require the authoritative open state and accepted-history replay when publicly sealing a final report; keep a private structural parser for the pre-commit transition and require a durable exact-digest terminal anchor when publicly loading reports.
- `peach/state.py` — Use the structural parser during terminal pre-commit validation and reject malformed JSON in a single referenced `run_started` artifact while preserving readable non-binding evidence.
- `peach/runner.py` — Pass its authoritative state store to the public final-report sealer and preserve distinct reporting for seal failures versus accepted-history replay failures.
- `tests/test_workflow.py` — Separate open-run candidate parsing from public report loading; cover terminal anchoring, malformed and readable non-binding start evidence, and report loading after raw-log expiration.
- `.reviews/EXECUTION_STATE.md` — Record the R12 remediation start, shared-validation boundary, lifecycle behavior, regression coverage, and pending validation.
- `CHANGELOG.md` — Record the R12 root-cause remediation files and validation checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record the first complete workflow-suite result, its one Runner error-class compatibility mismatch, the distinct replay error fix, focused retest results, and pending full rerun.
- `CHANGELOG.md` — Record the self-review follow-up and focused regression results.
- `tests/test_workflow.py` — Correct the raw-expiry test's simulated clock boundary so cleanup and expiry reads run at one consistent mocked time.
- `.reviews/EXECUTION_STATE.md` — Record the corrected 36-test workflow-suite PASS and pending adjacent-suite/self-review gates.
- `CHANGELOG.md` — Record the completed workflow-suite checkpoint and clock-fixture correction.
- `peach/report.py` — Retain shared structured accepted-history replay at public sealing; keep public loading anchored by the durable terminal event so reading a completed report does not require re-registering runtime review authorities or raw logs.
- `.reviews/EXECUTION_STATE.md` — Record the public-load replay experiment, the temporary-authority dependency it exposed, the retained terminal-anchor design, and pending reruns.
- `CHANGELOG.md` — Record the public-load self-review result and final validation boundary.
- `docs/PROJECT_CONTEXT.md` — Clarify that public loading verifies the durable digest anchor and retained structure without replaying runtime authorities.
- `CHANGELOG.md` — Record the project-context correction and current validation boundary.
- `.reviews/EXECUTION_STATE.md` — Record the five focused workflow passes, static validation, and pending combined adjacent-suite command after the load-path experiment was reverted.
- `CHANGELOG.md` — Record the final focused regression checkpoint.
- `peach/report.py` — Require public sealing and loading to use the same ArtifactStore instance owned by the supplied authoritative StateStore.
- `tests/test_workflow.py` — Add a forged unrelated generic run that attempts to anchor a copied report digest; both public report APIs reject the mismatched store.
- `.reviews/EXECUTION_STATE.md` — Record the mismatched-store threat check, focused regression, and the need to rerun the adjacent suite after this guard.
- `CHANGELOG.md` — Record the storage-pairing guard and current validation gate.
- `docs/PROJECT_CONTEXT.md` — Record the mismatched-StateStore threat check, public-load replay experiment outcome, and pending combined rerun.
- `CHANGELOG.md` — Record the current self-review findings and validation state.
- `.reviews/EXECUTION_STATE.md` — Record the final R12 remediation design, 350-test six-suite PASS, self-review conclusion, historical/product-run evidence limits, and R13 handoff at 12/20.
- `CHANGELOG.md` — Record the complete R12 remediation and validation result.
- `docs/PROJECT_CONTEXT.md` — Mark R12 remediation/self-review complete, record 350 passing adjacent tests and historical evidence limits, and set R13 as next.
- `CHANGELOG.md` — Record the updated project context and next review action.
- `.reviews/IP-06E/round_13_prompt.md` — Prepare the fresh full-step review prompt with the exact IP-06E scope, R12 findings/remediation evidence, historical/product-run limits, and focused/adjacent verification commands.
- `.reviews/IP-06E/round_13_candidate_paths.json` and `.reviews/IP-06E/round_13_review_input_paths.json` — Record the 84-file candidate manifest and 130 selected review inputs.
- `.reviews/IP-06E/snapshot_round_13` — Refresh the isolated candidate from the current workspace and R12 snapshot; include the full R12 detail report/assessment/protocol evidence and exclude caches and `docs/PROMPT_METHOD_TEMPLATE`.
- `.reviews/EXECUTION_STATE.md` — Record R13 prompt and snapshot preparation at 12/20 with the final pre-invocation gate pending.
- `docs/PROJECT_CONTEXT.md` — Record R13 snapshot readiness, candidate/input counts, preserved attempt count, and pending final gate.
- `CHANGELOG.md` — Record the R13 review-preparation artifacts and progress checkpoint.
- `.reviews/IP-06E/round_13_integrity_pre_invocation_final.json` — Record the final R13 candidate/review-input hash, repository-state, ignored-cache, unrelated-file, and Copilot-configuration gate before attempt 13.
- `.reviews/EXECUTION_STATE.md` — Record the passed R13 final gate and preserve the 12/20 count before invoking the authorized review.
- `docs/PROJECT_CONTEXT.md` — Record the passed R13 pre-invocation gate and point to its integrity evidence.
- `CHANGELOG.md` — Record the final R13 integrity gate and the synchronized progress records.
- `.reviews/IP-06E/round_13_review.md` — Preserve the complete Copilot stdout report with two findings and one final FAIL verdict; progress narration before the report is recorded as a protocol deviation.
- `.reviews/IP-06E/round_13_exit_status.txt` and `.reviews/IP-06E/round_13_stderr.log` — Record successful CLI exit status 0 and empty stderr.
- `.reviews/IP-06E/round_13_integrity_after.json` and `.reviews/IP-06E/round_13_report_protocol_validation.json` — Record matching post-review candidate/input hashes, repository identity, report verdict protocol, excluded user file, and ignored Ruff cache.
- `.reviews/IP-06E/round_13_assessment.md` — Independently reproduce and classify the report-bearing legacy-migration anchor and duplicate/nonstandard run-start JSON findings; compare R03-F04 and R11-F03, preserve product-run evidence limits, and set the remediation gate before R14.
- `.reviews/EXECUTION_STATE.md` — Record the consumed R13 attempt, assessment, integrity result, protocol deviation, historical comparison, and two-finding remediation gate.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status to R13 FAIL, summarize both independently reproduced findings and historical/product-run limits, and set remediation before R14.
- `CHANGELOG.md` — Record the R13 report, integrity evidence, assessment, and progress updates.
- `.reviews/IP-06E/round_13_assessment.md` — Add the independently reproduced multi-reference run-start bypass found during remediation self-review, compare it with rounds 01–12, and classify it as a pre-existing in-scope defect.
- `peach/state.py` — Begin R13 remediation: bump state schema to version 3 with durable provenance for v1-migrated completions, and strictly reject duplicate JSON keys and nonstandard numeric constants in run-start evidence.
- `peach/report.py` — Prevent a migrated completion from authorizing a report unless the report's accepted-step versions, event types, and evidence exactly match retained audit events.
- `tests/test_workflow.py` — Add legacy report migration rejection/compatibility cases, verify report loading after v2 schema upgrade and raw-log expiry, and reject duplicate-key, NaN, and infinity start evidence while retaining readable non-binding behavior.
- `tests/test_state_store.py` — Update the unsupported-schema regression for schema version 3.
- `.reviews/EXECUTION_STATE.md` — Record the R13 remediation design, eight focused passes, static checks, and the pending multiple-reference fix and adjacent-suite gate.
- `docs/PROJECT_CONTEXT.md` — Summarize the two R13 reviewer findings and the additional self-review finding, preserve historical occurrence limits, and record current remediation progress.
- `CHANGELOG.md` — Record the R13 assessment supplement and initial remediation files/checkpoint.
- `peach/state.py` — Inspect every run-start evidence reference, keep a binding visible when mixed with other evidence, and clarify the missing-report lifecycle error.
- `tests/test_workflow.py` — Add regressions for a plan binding hidden among multiple run-start references and for generic completion with multiple readable non-binding references.
- `.reviews/EXECUTION_STATE.md` — Record the multi-reference fix and its focused/full-suite validation gates.
- `docs/PROJECT_CONTEXT.md` — Record the multi-reference remediation behavior, compatibility control, and pending focused/adjacent validation.
- `CHANGELOG.md` — Record the additional R13 self-review fix and progress checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record all 10 focused regression passes and static validation, with the six-suite adjacent run pending.
- `docs/PROJECT_CONTEXT.md` — Update R13 remediation progress with the focused/static PASS and full adjacent-suite gate.
- `CHANGELOG.md` — Record the updated self-review validation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Clarify the load-path replay experiment outcome and record focused regression/static PASS with the combined suite pending.
- `CHANGELOG.md` — Record the refreshed self-review status and next validation gate.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E R12 remediation status, explain the shared accepted-history validation boundary, preserve lifecycle compatibility and product-run evidence limits, and set the adjacent-suite/R13 handoff.
- `CHANGELOG.md` — Record the refreshed project-context and next-action checkpoint.
- `.reviews/IP-06E/round_12_integrity_preflight_diagnostic.json` — Preserve the preliminary R12 integrity gate before the final progress-document synchronization; the final gate is recorded separately after refreshing candidate and review-input hashes.
- `CHANGELOG.md` — Record R12 review preparation and its integrity artifacts.
- `.reviews/IP-06E/round_11_review.md` — Preserve Copilot's complete IP-06E round 11 report with three findings and one final FAIL verdict.
- `.reviews/IP-06E/round_11_exit_status.txt`, `.reviews/IP-06E/round_11_stderr.log`, `.reviews/IP-06E/round_11_integrity_after.json`, and `.reviews/IP-06E/round_11_report_protocol_validation.json` — Record successful invocation, post-review candidate/review integrity, and report-protocol validation.
- `.reviews/IP-06E/round_11_assessment.md` — Validate the three public report and missing run-start artifact findings, compare them with earlier reviews and the pre-R10 candidate, document the recurring report-schema root cause and no-product-run evidence limit, and authorize bounded remediation before R12.
- `.reviews/EXECUTION_STATE.md` — Record the consumed 11/20 attempt, assessment classifications, historical probe results, report protocol deviation, and remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E status to R11 FAIL and describe the assessment and active remediation without claiming actual product-run occurrence.
- `CHANGELOG.md` — Record the R11 independent review, integrity evidence, assessment, and status updates.
- `.reviews/EXECUTION_STATE.md` — Record the R11 remediation start and regression/compatibility gates after saving the assessment.
- `CHANGELOG.md` — Record the remediation checkpoint before implementation edits.
- `peach/report.py` — Validate candidate-seal artifacts and their workspace/use bindings; parse canonical review envelopes and cross-bind their evaluation/action to each decision; reject limitation values without a provenance source.
- `peach/state.py` — Fail closed when the single immutable `run_started` evidence reference cannot be read during completed-run validation, preserving no-evidence and readable non-binding generic lifecycle behavior.
- `tests/test_workflow.py` — Add regressions for wrong-typed candidate/review artifacts, caller-invented limitations, and a deleted plan-bound run-start artifact.
- `.reviews/EXECUTION_STATE.md` — Record the focused remediation checkpoint and 3-test result with adjacent validation pending.
- `docs/PROJECT_CONTEXT.md` — Update R11 remediation status and preserve the generic-lifecycle and raw-log-expiry regression gates.
- `CHANGELOG.md` — Record the first implementation and focused-test checkpoint.
- `peach/report.py` — Bind decision review and cumulative-attestation digests to retained decision evidence and require a non-empty accepted-decision actor in public report validation.
- `tests/test_workflow.py` — Re-run wrong-type, limitation, missing-start, and full ordered-closure regressions after final binding tightening.
- `.reviews/EXECUTION_STATE.md` — Record completed R11 remediation, the 346-test adjacent run, final focused checks, static validation, and preserved 11/20 count.
- `docs/PROJECT_CONTEXT.md` — Mark R11 remediation complete with the full test/static results and R12 as next.
- `CHANGELOG.md` — Record final R11 remediation self-review and validation evidence.
- `peach/report.py` — Add shared plan-aware closure validation for public report sealing/loading; bind report fields and accepted steps to confirmed plan and sealed records, reconstruct exact source-item closure, and verify referenced structured artifacts.
- `tests/test_workflow.py` — Add regressions for valid-span source changes, forged source identity/order and report bindings, dangling evidence references, and report loading after expired raw-log cleanup.
- `.reviews/EXECUTION_STATE.md` — Record the completed R10 remediation, 343-test adjacent run, static checks, historical evidence limits, preserved 10/20 count, and R11 handoff.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E to show R10 remediation complete and R11 as next, preserving the no-product-run evidence limit.
- `CHANGELOG.md` — Record the R10 remediation and validation files.
- `.reviews/IP-06E/round_11_prompt.md` — Prepare a fresh full-step review prompt for R10's public plan-closure and artifact-reference findings, carrying all previous review history and evidence limits.
- `.reviews/IP-06E/snapshot_round_11` — Prepare an isolated current candidate with 84 candidate files and 105 review inputs, including all R10 artifacts and selected predecessor evidence; exclude caches and the unrelated user document.
- `.reviews/IP-06E/round_11_candidate_paths.json` and `.reviews/IP-06E/round_11_review_input_paths.json` — Record the exact candidate and review-input manifests for the pre-invocation integrity gate.
- `.reviews/EXECUTION_STATE.md` — Record R11 prompt/snapshot preparation and the preserved 10/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record R11 snapshot readiness and the pending final integrity gate.
- `CHANGELOG.md` — Record the R11 review-preparation artifacts and progress updates.
- `.reviews/IP-06E/round_11_integrity_pre_invocation_final.json` — Record the passing final source/snapshot hash, repository-state, cache, user-file, and Copilot-configuration gate before attempt 11.
- `.reviews/EXECUTION_STATE.md` — Record that the R11 pre-invocation integrity gate passed at the preserved 10/20 count.
- `docs/PROJECT_CONTEXT.md` — Update R11 readiness with the passed integrity gate.
- `CHANGELOG.md` — Record the final R11 pre-invocation gate and progress updates.
- `.reviews/IP-06E/round_10_review.md` — Preserve Copilot's complete R10 report with two public report API findings and one final FAIL verdict.
- `.reviews/IP-06E/round_10_assessment.md` — Validate both public report findings, compare them with R04/R09 and historical candidate snapshots, document product-run evidence limits and report-schema recurrence, and approve cohesive remediation before R11.
- `.reviews/IP-06E/round_10_stderr.log` and `.reviews/IP-06E/round_10_exit_status.txt` — Record empty stderr and successful CLI process exit.
- `.reviews/IP-06E/round_10_integrity_after.json` and `.reviews/IP-06E/round_10_report_protocol_validation.json` — Record the valid final verdict protocol, unchanged candidate/review inputs and repository state, and one ignored snapshot Ruff cache.
- `.reviews/IP-06E/round_10_integrity_after_diagnostic.json` and `.reviews/IP-06E/round_10_report_protocol_validation_diagnostic.json` — Preserve the initial integrity-script output before correcting its verdict-line comparison.
- `.reviews/EXECUTION_STATE.md` — Record the R10 FAIL, verification summary, integrity result, and consumed 10/20 attempt before formal assessment.
- `docs/PROJECT_CONTEXT.md` — Record the assessed R10 findings, historical occurrence limits, report-schema root cause, and next remediation gate.
- `CHANGELOG.md` — Record the R10 report, diagnostics, integrity artifacts, and progress checkpoint.

## 2026-12-10

- `.reviews/IP-06E/round_10_prompt.md` — Prepare an independent full-step review of the R09 typed-evidence, role-attempt identity, and plan-bound report-row fixes, including the first-run drift-checkpoint regression and corrected full-suite evidence.
- `.reviews/IP-06E/snapshot_round_10` — Isolate 84 current candidate files and 92 prior-review inputs, excluding generated caches and the unrelated user document.
- `.reviews/IP-06E/round_10_candidate_paths.json` and `.reviews/IP-06E/round_10_review_input_paths.json` — Record the exact candidate and review-input manifests used for the pre-invocation integrity gate.
- `.reviews/IP-06E/round_10_integrity_preflight_diagnostic.json` — Preserve the initial R10 preflight before the final execution-state checkpoint update.
- `.reviews/IP-06E/round_10_integrity_pre_invocation_final.json` — Preserve the final candidate/review-input hashes, repository identity, Copilot configuration, cache scan, and unrelated-user-file exclusion before the R10 review.
- `.reviews/EXECUTION_STATE.md` — Preserve IP-06E's 9/20 attempt count and record the passed round 10 pre-invocation gate.
- `docs/PROJECT_CONTEXT.md` — Record completed R09 remediation, its corrected 340-test adjacent run, the first-run regression/fix, and R10 preparation.
- `CHANGELOG.md` — Record the R10 review preparation and progress-document updates.

- `.reviews/IP-06E/round_09_assessment.md` — Validate the four R09 findings, compare their roots with prior findings and snapshots, distinguish synthetic replay from product-run occurrence, and record focused remediation scope before changing implementation.
- `.reviews/IP-06E/round_09_report_protocol_validation.json` — Correctly record the report's single final verdict and last non-empty line after the original integrity script selected a trailing blank line.
- `.reviews/EXECUTION_STATE.md` — Record R09 verdict, finding classifications, historical limits, protocol note, attempt count, and the F01/F02/F04 remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Summarize the R09 assessment and remediation status.
- `CHANGELOG.md` — Record the R09 assessment checkpoint.
- `peach/runner.py` — Persist canonical self-review and passing-check handback records with run, step, candidate, session, evaluation, attempt, verdict, and evidence bindings before their audit events.
- `peach/report.py` — Replay typed accepted lifecycle records, reject reused accepted role-attempt and session identities, and validate final report step uniqueness, plan order, and lineage before sealing/loading.
- `tests/test_workflow.py` — Add misbound lifecycle-record, same-step/cross-step attempt-reuse, duplicate/reordered report-step regressions, and update the valid ready-handback reuse fixture for typed records.
- `.reviews/EXECUTION_STATE.md` — Record the focused R09 remediation, five focused regressions, 27 passing workflow tests, and pending adjacent-suite gate.
- `docs/PROJECT_CONTEXT.md` — Record focused remediation evidence and the pending adjacent validation.
- `CHANGELOG.md` — Record the focused R09 remediation and validation checkpoint.
- `peach/runner.py` — Retain typed self-review/check record references in subsequent failure and plan-drift checkpoints while preserving the checks event's exact role-evidence order.
- `.reviews/EXECUTION_STATE.md` — Record the three checkpoint failures from the first adjacent run and the focused fix/retest results.
- `docs/PROJECT_CONTEXT.md` — Note the checkpoint-evidence regression and pending adjacent rerun.
- `CHANGELOG.md` — Record the R09 checkpoint-evidence follow-up.
- `peach/runner.py` — Keep typed self-review/check record digests in held and drift checkpoint evidence following passing checks.
- `.reviews/EXECUTION_STATE.md` — Record the successful 340-test adjacent rerun, final self-review, unchanged user file hash, cache cleanup, and R10 handoff.
- `docs/PROJECT_CONTEXT.md` — Mark R09 remediation complete with test/static evidence and R10 as next.
- `CHANGELOG.md` — Record the completed R09 remediation and validation results.

- `.reviews/IP-06E/round_09_prompt.md` — Prepare a fresh full-step review after the incomplete R08 attempt, with bounded focused regression commands, complete historical finding coverage, and explicit product-run evidence limits.
- `.reviews/IP-06E/snapshot_round_09` — Prepare 84 candidate files and 84 R08/R07 and predecessor review inputs for the next isolated review; exclude caches and the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record R09 prompt/snapshot preparation, matching preliminary hashes, preserve the 8/20 attempt count, and carry R08's incomplete/no-verdict status.
- `docs/PROJECT_CONTEXT.md` — Record R09 snapshot readiness and the incomplete R08 result.
- `CHANGELOG.md` — Record the IP-06E round 09 review preparation.
- `.reviews/IP-06E/round_08_review.md` — Preserve Copilot's incomplete inspection transcript; it contains no findings or final verdict.
- `.reviews/IP-06E/round_08_stderr.log` and `.reviews/IP-06E/round_08_exit_status.txt` — Preserve the MCP-disabled policy notice and record that no numeric CLI exit status could be recovered after the command session disappeared.
- `.reviews/IP-06E/round_08_integrity_after.json` — Record unchanged candidate/review-input hashes, repository state, cache scan, and exclusion of the unrelated user file; note the process-presence check's false-positive classification in the assessment.
- `.reviews/IP-06E/round_08_assessment.md` — Classify round 08 as an incomplete review attempt with no assessable findings or content verdict, and preserve the 8/20 count before retry.
- `.reviews/EXECUTION_STATE.md` — Record the incomplete round 08 attempt, passing integrity check, unavailable exit code, and round 09 as next at 8/20.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E to reflect round 08's incomplete output and the next review attempt.
- `CHANGELOG.md` — Record the IP-06E round 08 invocation assessment and integrity artifacts.
- `.reviews/IP-06E/round_08_prompt.md` — Prepare the fresh full-step IP-06E review, directly citing the plan, requirements, design, rounds 01–07 findings, predecessor evidence, remediation coverage, and product-run occurrence limitations.
- `.reviews/IP-06E/snapshot_round_08` — Prepare 84 current candidate files and 77 selected review inputs, including round 07's report, assessment, exit status, and integrity records; exclude the unrelated user file and generated caches.
- `.reviews/EXECUTION_STATE.md` — Record round 08 prompt and snapshot preparation, matching hashes/repository state, preserved 7/20 attempt count, and the final pre-invocation integrity record as pending.
- `docs/PROJECT_CONTEXT.md` — Record round 08 prompt and snapshot readiness and the pending final integrity gate.
- `CHANGELOG.md` — Record the IP-06E round 08 review preparation.
- `peach/report.py` — Replay every accepted step's coder handback, session preflight, self-review, passing checks, review/decision lineage, and inter-step handover; bind final checks to the accepted handback; reject stale plan-completion chronology; preserve the established final-check replay error text.
- `tests/test_workflow.py` — Cover unlinked handback output, omitted or misdirected inter-step handovers, omitted accepted-step lifecycle events, stale completion chronology, and the valid authenticated ready-handback reuse path.
- `.reviews/EXECUTION_STATE.md` — Record the diagnostic-compatibility check, 336 passing adjacent tests, static checks, historical occurrence limits, and round 08 as next at 7/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E round 07 remediation and review authorization status, validation evidence, and the limit on claims about actual product-run occurrence.
- `CHANGELOG.md` — Record the IP-06E round 07 remediation and validation checkpoint.
- `.reviews/IP-06E/round_07_review.md` — Preserve the unmodified Copilot report with four findings, verification results, and one final FAIL verdict.
- `.reviews/IP-06E/round_07_integrity_after.json` — Record matching candidate and review-input hashes, unchanged repository state, and the isolated Ruff cache.
- `.reviews/IP-06E/round_07_assessment.md` — Validate all four findings, distinguish recurring residuals from previously latent replay gaps, record synthetic-evidence limits, and preserve the 7/20 attempt count before remediation.
- `.reviews/EXECUTION_STATE.md` — Record the round 07 result and start the four-finding remediation checkpoint at 7/20.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E verdict, historical finding status, and remediation checkpoint.
- `CHANGELOG.md` — Record round 07 review, integrity, assessment, and status updates.
- `peach/report.py` — Bind final-check report replay to the unique durable success event, exact accepted coder handback and its preflight/session evidence; reject future report times and mismatched terminal timestamps.
- `peach/runner.py` — Persist the final-check attempt against its accepted handback and reuse one canonical completion timestamp for report sealing and run termination.
- `peach/state.py` — Require Runner authorization for final-check success events and repeat complete report/history replay after pre-commit callbacks at the SQLite boundary.
- `peach/decisions.py` — Include successful and failed final-check events in lifecycle replay and require Runner ownership.
- `tests/test_workflow.py` — Add regressions for durable attempt/handback lineage, callback-time artifact mutation, report/terminal timestamp agreement, and exact dispositions for nested/context source items.
- `.reviews/EXECUTION_STATE.md` — Record round 06 remediation, 330 adjacent tests in 890.395 seconds, static checks, historical provenance, and the preserved 6/20 count.
- `docs/PROJECT_CONTEXT.md` — Update IP-06E remediation and round 07 preparation status while retaining product-run evidence limits.
- `.reviews/IP-06E/round_07_prompt.md` — Prepare the fresh full-step review with all prior finding statuses, historical comparisons, and explicit round 06 output-protocol constraints.
- `.reviews/IP-06E/snapshot_round_07` — Prepare 84 candidate files and 70 review inputs, including round 06 results and direct historical source copies; remove caches/untrusted output and exclude the unrelated user file.
- `.reviews/IP-06E/round_07_integrity_pre_invocation_final.json` — Record the final candidate/input hashes, repository identity, prompt hash, CLI configuration, cache scan, and unrelated-file exclusion before invoking Copilot.
- `.reviews/EXECUTION_STATE.md` — Record round 07 preparation, snapshot contents, the pending integrity gate, and the preserved attempt count.
- `docs/PROJECT_CONTEXT.md` — Record the round 07 prompt/snapshot preparation and pending final integrity gate.
- `CHANGELOG.md` — Record per-file details for the IP-06E round 06 remediation and validation.
- `.reviews/IP-06E/round_06_assessment.md` — Assess Copilot's round 06 FAIL, independently validate four findings, classify their historical provenance, record protocol deviations and integrity evidence, and preserve the 6/20 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record the round 06 result, finding classifications, historical status, protocol deviations, and remediation checkpoint at 6/20.
- `docs/PROJECT_CONTEXT.md` — Update the current IP-06E status and summarize the four findings and real-run evidence limitation.
- `CHANGELOG.md` — Record the round 06 assessment and project-status updates.
- `docs/PROJECT_CONTEXT.md` — Updated the round 04 remediation status and stated the evidence limit on real product-run occurrence.
- `.reviews/EXECUTION_STATE.md` — Recorded IP-06E round 05 preparation, the preserved 4/20 attempt count, required historical counter-evidence, and snapshot integrity gate.
- `CHANGELOG.md` — Recorded the IP-06E round 05 review preparation updates.
- `.reviews/IP-06E/round_05_prompt.md` — Prepare a fresh full-step review prompt that carries all four prior rounds, remediation claims, rejected-finding counter-evidence, and historical-occurrence questions.
- `.reviews/IP-06E/snapshot_round_05` — Prepare 84 current candidate files and 49 review inputs, including selected predecessor findings and historical source copies from rounds 01 and 04; exclude the unrelated user document and caches.
- `.reviews/IP-06E/round_05_integrity_preflight_diagnostic.json` — Retain the initial local preflight result, which detected only a version-string parsing mismatch before invocation.
- `.reviews/IP-06E/round_05_integrity_pre_invocation_final.json` — Record the corrected final pre-invocation hash, repository, snapshot, cache, user-file, and Copilot-configuration checks.
- `.reviews/EXECUTION_STATE.md` — Record the passing final pre-invocation gate for 84 candidate files and 49 review inputs, with attempt 5 next at 4/20.
- `docs/PROJECT_CONTEXT.md` — Summarize the round 05 prompt/snapshot readiness, successful integrity gate, and unchanged real-run occurrence limitation.
- `CHANGELOG.md` — Record the round 05 final integrity and review-readiness update.
- `.reviews/IP-06E/round_05_review.md`, `.reviews/IP-06E/round_05_stderr.log`, and `.reviews/IP-06E/round_05_exit_status.txt` — Preserve the empty report, session-store setup error, and exit code 1 from the failed fresh-session invocation.
- `.reviews/IP-06E/round_05_integrity_after.json` — Record unchanged candidate/review-input hashes and repository state, no added caches, and continued unrelated-user-file exclusion.
- `.reviews/IP-06E/round_05_assessment.md` — Classify round 05 as a setup failure without a content verdict or code findings; authorize a fresh retry with managed elevated session registration at attempt 6/20.
- `.reviews/EXECUTION_STATE.md` — Record the round 05 setup failure, integrity result, consumed attempt, and round 06 retry route.
- `docs/PROJECT_CONTEXT.md` — Summarize that round 05 failed before content review and that the candidate remains unchanged.
- `CHANGELOG.md` — Record the round 05 invocation failure and assessment artifacts.
- `.reviews/IP-06E/round_06_prompt.md` — Prepare a fresh full-step review prompt carrying the empty round 05 setup failure and preserving all content-review history and finding counter-evidence.
- `.reviews/EXECUTION_STATE.md` — Record round 06 prompt preparation and the 5/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Summarize round 06 prompt readiness and planned isolated snapshot contents.
- `CHANGELOG.md` — Record the round 06 prompt preparation.
- `.reviews/IP-06E/snapshot_round_06` — Prepare the current candidate, all IP-06E rounds 01–05 artifacts, selected predecessor findings, and historical source samples; exclude caches and the unrelated user document.
- `.reviews/IP-06E/round_06_integrity_pre_invocation.json` — Preserve the preliminary passing pre-update source/snapshot and review-input hash check.
- `.reviews/IP-06E/round_06_integrity_pre_invocation_final.json` — Record the final source/snapshot and review-input hash checks, repository identity, Copilot configuration, attempt count, cache scan, and unrelated-file exclusion.
- `.reviews/EXECUTION_STATE.md` — Record the passing round 06 pre-invocation gate and attempt 6 as next at 5/20.
- `docs/PROJECT_CONTEXT.md` — Summarize the passing round 06 snapshot gate and occurrence limitations.
- `CHANGELOG.md` — Record the round 06 snapshot and integrity preparation.
- `peach/report.py` — Seal and strictly validate a final-check attempt record, bind it to the fresh evaluation, run, outer attempt, cumulative attestation, qualification, receipt/output references and handback evidence, require replay to match the report, and validate typed evaluation bindings and ordered source spans.
- `peach/runner.py` — Seal the final-check attempt before the report and obtain a private plan-completion capability whose commit callback rechecks confirmed plan source, candidate bytes and workspace identity under the existing locks.
- `peach/state.py` — Require the matching Runner capability and run its live-state check immediately before committing a plan-bound completed transition through either public completion route; retain the generic unbound raw-log lifecycle.
- `tests/test_workflow.py` — Add regressions for reused acceptance evidence, substituted attempt IDs, malformed evaluation bindings/source spans, direct end/transition bypass after workspace drift, and late candidate/plan-source mutation at the completion commit boundary.
- `.reviews/EXECUTION_STATE.md` — Record round 04 remediation, 326 adjacent-test and 14 workflow-test results, self-review, attempt count, and snapshot-based historical comparison.
- `docs/PROJECT_CONTEXT.md` — Summarize the round 04 remediation, next review checkpoint, validation evidence, and historical issue provenance.
- `CHANGELOG.md` — Record the round 04 remediation files and validation results.
- `.reviews/IP-06E/round_04_prompt.md` — Prepare a fresh full-step review prompt that independently rechecks the three remediated findings and carries the historical evidence and counter-evidence for the two disputed round 03 findings.
- `.reviews/IP-06E/snapshot_round_04` — Synchronize 84 candidate files and 35 selected review-history inputs, including the exact review prompt and preserving the unrelated user file outside the snapshot.
- `.reviews/IP-06E/round_04_integrity_pre_invocation.json` — Record matching source/snapshot hashes, repository state, empty cache manifest, Copilot configuration, preserved 3/20 count, and exclusion of the unrelated user file before the fresh review.
- `.reviews/IP-06E/round_04_review.md` — Preserve Copilot's unmodified IP-06E round 04 report with four findings and one final FAIL verdict.
- `.reviews/IP-06E/round_04_stderr.log` and `.reviews/IP-06E/round_04_exit_status.txt` — Retain Copilot's diagnostics and successful process exit status.
- `.reviews/IP-06E/round_04_integrity_after.json` — Record unchanged candidate and review-input hashes, repository state, seven ignored cache additions, and exclusion of the unrelated user file after review.
- `.reviews/IP-06E/round_04_assessment.md` — Validate three in-scope findings, classify the unbound generic-run finding as invalid with existing raw-log lifecycle counter-evidence, preserve R03-F04/F05 evidence, and record attempt 4/20 before remediation.
- `.reviews/EXECUTION_STATE.md` — Record the round 04 verdict, finding assessments, local reproductions, history comparison, integrity result, and remediation checkpoint at 4/20.
- `docs/PROJECT_CONTEXT.md` — Summarize round 04's three valid findings, the invalid generic-run finding, test and integrity evidence, occurrence limits, and next remediation action.
- `CHANGELOG.md` — Record round 04 review, assessment, and workflow checkpoint artifacts.
- `.reviews/EXECUTION_STATE.md` — Record completed round 03 remediation, precise targeted test results and limits, static checks, occurrence caveats, and round 04 preparation at 3/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Summarize the remediated round 03 findings, validation scope, historical-occurrence limits, and round 04 as the next gate.
- `CHANGELOG.md` — Record the round 04 review prompt and updated remediation checkpoint.
- `peach/decisions.py` — Reuse the registered cumulative-check verifier for a fresh final-plan check set and revalidate its persisted attestation and receipts during report replay.
- `peach/report.py` — Bind final reports to the final check attempt, candidate, check attestation and run-start plan contract; use the shared run-binding validator for Runner and state replay.
- `peach/runner.py` — Rerun full-plan checks under plan/candidate locks before report sealing, recover the accepted final handback, verify attempt/evaluation bindings, and durably record failed final checks while retaining accepted history for retry.
- `peach/state.py` — Gate completed plan-bound runs at the public terminal transition and accept a nonterminal audit event for failed final checks without changing the accepted stage.
- `tests/test_workflow.py` — Cover fresh final checks and receipt replay, failed/stale/missing/mis-attributed check results, failure recording and retry, direct transition rejection, and mismatched run-start binding rejection.
- `tests/test_step_acceptance.py` — Keep lifecycle replay coverage on the non-completion terminal stage so accepted history remains readable without bypassing the IP-06E final-report gate.
- `.reviews/EXECUTION_STATE.md` — Record IP-06E round 03 remediation, validation, historical comparison, and the 3/20 count before independent re-review.
- `docs/PROJECT_CONTEXT.md` — Summarize the current IP-06E remediation and validation checkpoint.
- `CHANGELOG.md` — Record the IP-06E round 03 remediation and validation files.
- `.reviews/IP-06E/round_03_review.md` — Preserve the unmodified round 03 Copilot report with five findings and one final FAIL verdict.
- `.reviews/IP-06E/round_03_stderr.log` and `.reviews/IP-06E/round_03_exit_status.txt` — Preserve Copilot diagnostics and its successful process exit status.
- `.reviews/IP-06E/round_03_integrity_after.json` — Record unchanged candidate/review-input hashes and repository state after review, with 50 generated ignored cache files in the snapshot.
- `.reviews/IP-06E/round_03_assessment.md` — Validate three defects, classify legacy migration behavior as out of scope, reject exception normalization with source-linked evidence, and retain the 3/20 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record the justified round 03 FAIL, historical comparison, validated findings, and the next remediation checkpoint at 3/20.
- `docs/PROJECT_CONTEXT.md` — Summarize the round 03 defects, counter-evidence, verification, and remediation checkpoint.
- `CHANGELOG.md` — Record the round 03 report and assessment artifacts.
- `.reviews/IP-06E/round_03_prompt.md` — Prepare a fresh full-step review prompt that records both setup failures and the Owner's explicit transfer authorization.
- `.reviews/IP-06E/snapshot_round_03` — Synchronize the current candidate and 25 selected review inputs while excluding `docs/PROMPT_METHOD_TEMPLATE`.
- `.reviews/IP-06E/round_03_integrity_pre_invocation.json` — Preserve the initial source/snapshot check; progress-doc updates require the final synchronized gate record below.
- `.reviews/IP-06E/round_03_integrity_pre_invocation_final.json` — Record matching candidate and review-input hashes, repository identity, cache and user-file exclusions, and the preserved 2/20 count immediately before Copilot starts.
- `.reviews/EXECUTION_STATE.md` — Record the explicitly authorized round 03 preparation and final integrity checkpoint at 2/20.
- `docs/PROJECT_CONTEXT.md` — Record the Owner's explicit transfer authorization and prepared round 03 materials.
- `CHANGELOG.md` — Record the round 03 review preparation.
- `.reviews/EXECUTION_STATE.md` — Record the Owner's explicit approval to send the IP-06E snapshot and prompt to GitHub Copilot after two setup rejections; preserve 2/20 and advance preparation to round 03.
- `docs/PROJECT_CONTEXT.md` — Record explicit transfer authorization and the round 03 continuation checkpoint.
- `CHANGELOG.md` — Record the renewed IP-06E transfer authorization and round 03 preparation.
- `.reviews/EXECUTION_STATE.md` — Record IP-06E continuation, the approval reviewer's rejection of the ambiguous transfer authorization, and the 2/20 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record both setup failures, the transfer-authorization blocker, and the current IP-06E checkpoint at 2/20 attempts.
- `CHANGELOG.md` — Correct the IP-06E transfer-authorization entry after the automatic approval reviewer rejected the attempted send.
- `.reviews/IP-06E/round_02_prompt.md` — Prepare a fresh full-step review prompt with round 01 setup-failure evidence and predecessor review history.
- `.reviews/IP-06E/snapshot_round_02` — Synchronize 84 candidate files and 18 selected review inputs while excluding `docs/PROMPT_METHOD_TEMPLATE`.
- `.reviews/IP-06E/round_02_integrity_pre_invocation.json` — Record matching source/snapshot candidate and review-input hashes, repository identity, cache and unrelated-file exclusions, and the preserved 1/20 attempt count before the fresh Copilot invocation.
- `.reviews/IP-06E/round_02_review.md` — Preserve the empty report path; Copilot did not start and returned no verdict.
- `.reviews/IP-06E/round_02_stderr.log` and `.reviews/IP-06E/round_02_exit_status.txt` — Record the automatic approval rejection and that no Copilot process exit code exists.
- `.reviews/IP-06E/round_02_assessment.md` — Classify the rejected invocation as a setup failure, record no code findings, and retain the 2/20 attempt count.
- `.reviews/IP-06E/round_02_integrity_after_tool_rejection.json` — Confirm the candidate, review inputs, repository state, and unrelated-file exclusion remained unchanged after the rejection.
- `.reviews/EXECUTION_STATE.md` — Record the round 02 preparation, CLI configuration check, pending final integrity gate, and preserved 1/20 count.
- `.reviews/EXECUTION_STATE.md` — Record the round 02 setup rejection, passed pre-invocation gate, no-verdict status, and 2/20 count.
- `docs/PROJECT_CONTEXT.md` — Record the prepared round 02 materials, integrity evidence, and external-transfer blocker.
- `CHANGELOG.md` — Record the round 02 approval rejection and preserved integrity evidence.
- `peach/report.py` — Add canonical final workflow reports that bind the ordered accepted steps, final candidate, evidence references, and a disposition for every confirmed source item; replay the report against accepted history before completion.
- `peach/runner.py` — Add `complete_plan()` to revalidate accepted steps and the final candidate under plan/candidate locks, seal the final report, and only then end the run as completed.
- `peach/state.py` — Require a valid sealed report before completing any run with accepted steps or a confirmed run-plan binding.
- `tests/test_workflow.py` — Cover two-step ordered execution, cumulative whole-plan checks, all mapped item dispositions, report replay, report-seal failure, and direct completion bypasses.
- `tests/test_step_acceptance.py` — Treat the accepted-prefix lifecycle fixture as ended rather than plan-completed, since it has not accepted every plan step or sealed a final report.
- `.reviews/EXECUTION_STATE.md` — Record IP-06E implementation, self-review, targeted and full-suite validation, with independent review pending at 0/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Replace stale authorization text with the current IP-06E review-ready checkpoint and the independent review as next action.
- `CHANGELOG.md` — Record the IP-06E final-report implementation and validation checkpoint.
- `.reviews/IP-06E/round_01_prompt.md` — Prepare a tailored full-step IP-06E review prompt with the plan, requirements, design, source-item closure, report-seal gate, and relevant predecessor-review history.
- `.reviews/IP-06E/snapshot_round_01` — Prepare an isolated candidate snapshot at the source HEAD with current candidate changes and selected prior reports; exclude the unrelated user file.
- `.reviews/IP-06E/round_01_integrity_pre_invocation.json` — Record the initial snapshot check before the subsequent progress-document updates; a fresh final integrity gate is required after resynchronization.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06E round 01 prompt/snapshot preparation and retain the 0/20 review count pending the final integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the prepared review materials and the final pre-invocation integrity gate as the next checkpoint.
- `CHANGELOG.md` — Record IP-06E round 01 review preparation.
- `.reviews/IP-06E/round_01_review.md` — Preserve the empty report path; Copilot did not start and returned no verdict.
- `.reviews/IP-06E/round_01_stderr.log` and `.reviews/IP-06E/round_01_exit_status.txt` — Record the automatic approval rejection and that no Copilot process exit code exists.
- `.reviews/IP-06E/round_01_assessment.md` — Classify the rejection as a setup failure, record no findings, retain the 1/20 attempt count, and pause external review for explicit transfer authorization.
- `.reviews/IP-06E/round_01_integrity_after_tool_rejection.json` — Confirm the candidate, review inputs, branch, status, and tracked diff remained unchanged after the rejected tool call.
- `.reviews/EXECUTION_STATE.md` — Record the round 01 setup rejection, its assessment, unchanged candidate integrity, and the pending Owner authorization.
- `docs/PROJECT_CONTEXT.md` — Change the current IP-06E review status to blocked on the rejected external transfer approval at 1/20 attempts.
- `CHANGELOG.md` — Record the IP-06E round 01 setup rejection and preserved evidence.
- `.reviews/EXECUTION_STATE.md` — Record the Owner's IP-04A–IP-04C completion confirmation, supersede the stale prerequisite pause, and advance IP-06E to implementation at 0/20 review attempts.
- `docs/PROJECT_CONTEXT.md` — Correct stale IP-04A status from the Owner's confirmation, record IP-06E as active, and retain IP-04B's separate product qualification limits.
- `CHANGELOG.md` — Record the corrected IP-04A–C prerequisite status and IP-06E transition.
- `.reviews/IP-06D/round_06_review.md` — Preserve Copilot's final round 06 report with one PASS verdict and the completed independent verification results.
- `.reviews/IP-06D/round_06_review_initial.md` — Preserve the initial report artifact; its SHA-256 matches the final report byte-for-byte.
- `.reviews/IP-06D/round_06_cli_stdout.log`, `.reviews/IP-06D/round_06_stderr.log`, and `.reviews/IP-06D/round_06_exit_status.txt` — Retain the CLI transcript, diagnostics, and successful exit status for round 06.
- `.reviews/IP-06D/round_06_integrity_after.json` — Record unchanged candidate and review-input hashes, matching repository state, the byte-identical final report, and isolated cache additions after review.
- `.reviews/IP-06D/round_06_assessment.md` — Assess the PASS, confirm R05-F01/F03 resolution and R05-F02 invalidity, document historical evidence limits, and preserve the 6/40 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D round 06 PASS, verification and integrity evidence, historical finding comparison, 6/40 attempts, and the IP-06E authorization gate.
- `docs/PROJECT_CONTEXT.md` — Summarize the completed IP-06D independent gate, historical limits, validation results, and IP-06E's pending authorization.
- `CHANGELOG.md` — Record round 06 review evidence, assessment, and workflow status updates.
- `.reviews/IP-06D/round_06_prompt.md` — Prepare a new full-step review carrying all prior rounds, R05 remediation checks, and the requirements/test evidence disputing R05-F02.
- `.reviews/IP-06D/snapshot_round_06` — Synchronize 82 candidate files and 48 review inputs, including round 05's complete report, assessment, diagnostics, and integrity records; exclude caches and the unrelated user document.
- `.reviews/IP-06D/round_06_integrity_pre_invocation.json` — Record matching candidate/review-input hashes, repository state, cache exclusion, user-file exclusion, and the unchanged 5/40 count before invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 06 prompt/snapshot preparation and the passed final integrity gate at 5/40 attempts.
- `docs/PROJECT_CONTEXT.md` — Record round 06 review scope, snapshot contents, counter-evidence, and passed integrity gate.
- `CHANGELOG.md` — Record round 06 review preparation.
- `peach/runner.py` — Require the recovery-destination verifier for every Owner replacement, including same-scope replacements; validate active-resume decision evidence, attestation, exact tail, and all references before plan-drift handling.
- `tests/test_runner_recovery.py` — Add same-scope missing/rejecting-verifier and combined unbound-tail/late-plan-drift regressions; retain positive qualified replacement and both pre-dispatch and sealed-candidate ready-retry cases. Six focused tests and the full 679-test suite pass (two skipped).
- `.reviews/EXECUTION_STATE.md` — Record round 05 remediation, targeted and full-suite validation, static checks, and the round 06 next action at 5/40.
- `docs/PROJECT_CONTEXT.md` — Record the completed round 05 fixes, preserved pre-dispatch retry behavior, and validation results.
- `CHANGELOG.md` — Record the round 05 remediation and validation results.
- `.reviews/IP-06D/round_05_assessment.md` — Assess the round 05 FAIL, validate two latent recovery/evidence defects, reject the pre-dispatch retry claim with requirements and test evidence, and record the 5/40 count before remediation.
- `.reviews/EXECUTION_STATE.md` — Record the round 05 verdict, finding dispositions, historical comparison, verification, and next remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Summarize round 05's two valid findings, one invalid finding, historical status, integrity result, and next authorized action.
- `CHANGELOG.md` — Record the round 05 assessment and current workflow checkpoint.
- `peach/runner.py` — Revalidate fix-recovery instructions against the latest authenticated repair-context event, qualify Owner replacements when coder scope changes, require exact held-checkpoint evidence binding, and preserve prior checkpoint/decision evidence when plan drift races an active resume.
- `tests/test_runner_recovery.py` — Add regressions for tampered repair context, unqualified and qualified changed-scope replacement, late active-resume plan drift, and unbound held-event evidence; all 24 recovery tests pass, as does the 677-test repository suite (two skipped).
- `.reviews/EXECUTION_STATE.md` — Record round 03 remediation, full-suite and recovery validation, historical finding comparison, and the 3/40 attempt count before round 04.
- `docs/PROJECT_CONTEXT.md` — Summarize round 03 remediation and validation, including the three pre-existing candidate defects and one remediation regression.
- `CHANGELOG.md` — Record round 03 remediation, regressions, and validation results, including the final full-suite run (677 tests in 731.896 seconds; two skipped).
- `.reviews/IP-06D/round_04_prompt.md` — Prepare a full-step independent review with round 03 findings, disputed F01 counter-evidence, regression checks, historical candidate paths, and validation results.
- `.reviews/IP-06D/snapshot_round_04` — Synchronize 82 candidate files, 33 review inputs, the round 03 outcome, and direct Runner copies from rounds 01–03; exclude caches and the unrelated user file.
- `.reviews/IP-06D/round_04_integrity_pre_invocation.json` — Record matching candidate and review-input hashes, repository state, user-file exclusion, cache status, and the 3/40 attempt count before review.
- `.reviews/EXECUTION_STATE.md` — Record the round 04 final pre-invocation gate with attempt 04 pending at 3/40.
- `docs/PROJECT_CONTEXT.md` — Record round 04 snapshot and integrity status.
- `CHANGELOG.md` — Record the round 04 review preparation and final integrity gate.
- `.reviews/IP-06D/round_04_review.md` — Preserve the empty report from the setup-only invocation without adding a code verdict.
- `.reviews/IP-06D/round_04_stderr.log` — Preserve the read-only session-store registration error.
- `.reviews/IP-06D/round_04_exit_status.txt` — Record Copilot's exit status 1.
- `.reviews/IP-06D/round_04_integrity_after.json` — Confirm the candidate, review inputs, repository state, and excluded user file remained unchanged after setup failure.
- `.reviews/IP-06D/round_04_assessment.md` — Classify round 04 as setup-only and preserve attempt-count and next-action details.
- `.reviews/EXECUTION_STATE.md` — Record round 04's setup failure, unchanged integrity results, and the 4/40 attempt count.
- `docs/PROJECT_CONTEXT.md` — Record that round 04 failed before content review and round 05 requires managed elevated session registration.
- `CHANGELOG.md` — Record round 04 setup-failure artifacts and assessment.
- `.reviews/IP-06D/round_05_prompt.md` — Prepare a new full-step review that includes round 04's setup failure, complete prior finding history, disputed finding evidence, and regression checks.
- `.reviews/IP-06D/snapshot_round_05` — Refresh 82 candidate files and 40 review inputs, including all round 04 setup-failure artifacts and historical Runner copies; exclude caches and the unrelated user file.
- `.reviews/IP-06D/round_05_integrity_pre_invocation.json` — Record matching candidate and input hashes, repository state, cache/user-file exclusions, and the 4/40 count before invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 05's final pre-invocation gate with attempt 05 pending at 4/40.
- `docs/PROJECT_CONTEXT.md` — Record round 05 snapshot and integrity status.
- `CHANGELOG.md` — Record the round 05 preparation and final integrity gate.
- `peach/state.py` — Preserve held checkpoints when source-linked recovery evidence is added; add a narrow `ready` to `self_review` lifecycle transition for reused coder handbacks.
- `peach/decisions.py` — Require the configured runner actor for the reused-handback audit event.
- `peach/runner.py` — Preserve ready and interrupted-stage evidence, bind legacy and active recovery to exact handback identity, repair context, decision evidence, and switch qualification, and retain source-linked recovery plan drift.
- `tests/test_runner_recovery.py` — Add targeted recovery regressions, including reused-handback provenance and the strict lifecycle transition.
- `tests/test_runner_stages.py` — Update the synthetic coder wrapper to accept and forward the new optional recovery-scope argument.
- `.reviews/EXECUTION_STATE.md` — Record F01/F02 historical comparison, remediation self-review, the stale test-double correction, and passing focused/adjacent suites.
- `.reviews/IP-06D/round_03_prompt.md` — Prepare a fresh full-step review with prior IP-06D findings, remediation checks, and historical candidate comparison.
- `.reviews/IP-06D/snapshot_round_03` — Synchronize 82 candidate files, 21 review inputs, and the historical round 01 Runner source while excluding the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record round 03 preparation at 2/40, correct the review-input count to 23, and record the passing final pre-invocation gate.
- `docs/PROJECT_CONTEXT.md` — Record historical limits, completed self-review, the passing 306-test adjacent suite, and the synchronized round 03 final integrity gate.
- `.reviews/IP-06D/round_03_integrity_pre_invocation.json` — Record matching hashes for 82 candidate files and 23 review inputs, matching repository state, cache exclusion, and user-file exclusion before review.
- `.reviews/IP-06D/snapshot_round_03` — Synchronize the final execution state, project context, changelog, and passing integrity record into the isolated candidate snapshot.
- `CHANGELOG.md` — Record the final IP-06D round 03 pre-invocation integrity gate and corrected review-input count.
- `.reviews/IP-06D/round_03_review.md` — Preserve the unmodified full-step Copilot report with five findings and one final FAIL verdict.
- `.reviews/IP-06D/round_03_stderr.log` — Preserve the independent-review CLI diagnostics.
- `.reviews/IP-06D/round_03_exit_status.txt` — Record the successful Copilot process exit status.
- `.reviews/IP-06D/round_03_integrity_after.json` — Record unchanged candidate and review-input hashes, matching repository state, excluded user file, and isolated cache artifacts after review.
- `.reviews/IP-06D/round_03_assessment.md` — Assess all five findings, reject the per-stage attempt-ID claim with code evidence, validate four defects, compare historical snapshots, and identify the plan-drift evidence-loss regression.
- `.reviews/EXECUTION_STATE.md` — Record round 03 FAIL, the rejected attempt-ID claim, historical probe results, the remediation regression, and the 3/40 attempt count.
- `docs/PROJECT_CONTEXT.md` — Summarize four valid round 03 findings, historical limits, validation evidence, and the next remediation checkpoint.
- `CHANGELOG.md` — Record the round 03 assessment correction and updated execution state.
- `.reviews/EXECUTION_STATE.md` — Record round 03 remediation start after assessment, including the invalid finding, three pre-existing behaviors, and the new regression.
- `docs/PROJECT_CONTEXT.md` — Record the four-finding remediation scope and the transition to round 03 remediation.
- `CHANGELOG.md` — Record the round 03 remediation-start checkpoint.
- `CHANGELOG.md` — Record round 02 remediation/validation and round 03 review preparation.

## 2026-12-10

- `.reviews/IP-06D/round_02_assessment.md` — Assess the full-step independent review as FAIL and validate all ten findings with local reproductions and historical comparison.
- `.reviews/IP-06D/round_02_review.md` — Preserve Copilot's unmodified round 02 report with one final FAIL verdict.
- `.reviews/IP-06D/round_02_stderr.log` — Preserve the independent review invocation diagnostics.
- `.reviews/IP-06D/round_02_exit_status.txt` — Record the successful Copilot CLI exit status.
- `.reviews/IP-06D/round_02_integrity_after.json` — Record that review left candidate and inputs unchanged and kept the unrelated user file excluded.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D round 02 assessment, historical finding classification, and the 2/40 attempt count.
- `.reviews/EXECUTION_STATE.md` — Record the start of IP-06D round 02 remediation after completing assessment and historical comparison.
- `docs/PROJECT_CONTEXT.md` — Record the IP-06D round 02 FAIL and remediation checkpoint.
- `CHANGELOG.md` — Record the round 02 assessment and evidence artifacts.

## 2026-12-10

- `CHANGELOG.md` — Record the final round 02 integrity gate and its state updates.

- `docs/PROJECT_CONTEXT.md` — Record the passing round 02 integrity gate and next action.

- `.reviews/EXECUTION_STATE.md` — Record the passing final integrity gate and the 1/40 pre-invocation counter.

- `.reviews/IP-06D/round_02_integrity_pre_invocation.json` — Record the final synchronized candidate and review-input hashes, matching repository state, and user-file exclusion before invocation.

- `.reviews/IP-06D/round_02_integrity_initial_gate.json` — Preserve the first passing candidate/history/repository hash check before final state synchronization.

- `CHANGELOG.md` — Record the round 02 integrity checkpoint and execution-state update.

- `docs/PROJECT_CONTEXT.md` — Record the prepared round 02 snapshot and pending final integrity artifact.

- `.reviews/EXECUTION_STATE.md` — Record round 02 pre-invocation setup and retain the 1/40 counter.

- `.reviews/IP-06D/round_02_integrity_pre_invocation.json` — Record matching candidate, review-history, repository, and user-file-exclusion hashes before the elevated Copilot invocation.

- `CHANGELOG.md` — Record the round 02 review prompt and snapshot preparation.

- `docs/PROJECT_CONTEXT.md` — Record the round 02 full-step review preparation and pending integrity gate.

- `.reviews/EXECUTION_STATE.md` — Record round 02 prompt/snapshot preparation at 1/40 attempts.

- `.reviews/IP-06D/snapshot_round_02` — Prepare an isolated candidate with complete round 01 artifacts and relevant IP-06C history.

- `.reviews/IP-06D/round_02_prompt.md` — Prepare a fresh full-step review prompt with round 01 setup-failure history.

- `CHANGELOG.md` — Record the corrected IP-06D round 01 status and round 02 handoff.

- `docs/PROJECT_CONTEXT.md` — Record that IP-06D round 01 failed before review and round 02 preparation follows.

- `.reviews/EXECUTION_STATE.md` — Correct the round 01 counter and replace stale pre-invocation wording with the completed setup-failure result.

- `CHANGELOG.md` — Record the IP-06D round 01 setup-failure evidence and assessment.

- `docs/PROJECT_CONTEXT.md` — Record the IP-06D setup failure and next review invocation route.

- `.reviews/EXECUTION_STATE.md` — Record IP-06D attempt 1/40 as a setup failure with no independent verdict.

- `.reviews/IP-06D/round_01_assessment.md` — Classify the setup failure and record the managed-elevation retry route.

- `.reviews/IP-06D/round_01_integrity_after.json` — Confirm the failed invocation left candidate and review inputs unchanged.

- `.reviews/IP-06D/round_01_exit_status.txt` — Record the first invocation exit status (1).

- `.reviews/IP-06D/round_01_stderr.log` — Preserve the read-only session-store error from the failed first invocation.

- `.reviews/IP-06D/round_01_review.md` — Preserve the empty report from the Copilot session-registration failure.

- `CHANGELOG.md` — Record the final IP-06D pre-invocation integrity checkpoint.

- `.reviews/EXECUTION_STATE.md` — Record the passing pre-invocation integrity gate and preserve the IP-06D 0/40 counter until invocation.

- `.reviews/IP-06D/round_01_integrity_pre_invocation.json` — Record the final synchronized snapshot, review-input, repository, cache, and user-file integrity gate before Copilot starts.

- `.reviews/IP-06D/round_01_integrity_preparation_check.json` — Preserve the preliminary snapshot-integrity result that caught misplaced metadata copies before review; resynchronize before the final gate.
- `.reviews/IP-06D/snapshot_round_01/.reviews/WORKFLOW.md` — Include the active workflow in the isolated review snapshot.

- `.reviews/WORKFLOW.md` — Record the Owner-authorized 40-attempt limit for IP-06D only.
- `.reviews/IP-06D/round_01_prompt.md` — Bind the first independent review prompt to the authorized 40-attempt IP-06D limit.
- `.reviews/EXECUTION_STATE.md` — Preserve the zero-used IP-06D counter under its authorized 40-attempt limit.
- `docs/PROJECT_CONTEXT.md` — Record the IP-06D review limit authorization and pending first attempt.
- `CHANGELOG.md` — Record the IP-06D review-limit and execution-state updates.

- `peach/runner.py` — Add authority-bound recovery decisions for held `ready` and `fix_required` checkpoints; revalidate checkpoint/request bindings and preserve candidate, findings, and repair evidence across authorized retry, switch, and Owner-confirmed replacement. Keep unsupported active stages fail-closed.
- `tests/test_runner_recovery.py` — Add ten synthetic recovery tests for retry, switch/replacement, retained fix context, candidate and request drift, legacy checkpoint binding, and unauthorized direct resume.
- `peach/runner.py` — Fix self-review-discovered switch/replacement replay: no-progress history validates prior repair context against its persisted coder handback after an authorized scope change.
- `peach/runner.py` — Preserve the original held checkpoint/evidence when an unauthenticated low-level resume is rejected; resume a `ready` retry from its verified handback instead of reimplementing.
- `tests/test_runner_recovery.py` — Add the retained-handback ready-retry regression and keep the session-boundary cases focused on requests with or without a prior coder handback.
- `tests/test_runner_stages.py` — Update the interrupted-rejection test for authenticated resume semantics and pass the new expected-session argument through its coder-call wrapper.
- `tests/test_runner_stages.py` — Verify unauthenticated recovery preserves rejection findings, repair context, and the original checkpoint through re-holding.
- `.reviews/IP-06D/round_01_prompt.md` — Prepare a full-step IP-06D review prompt carrying R15-F03 and current recovery acceptance boundaries.
- `.reviews/IP-06D/snapshot_round_01` — Prepare an isolated first-round candidate with the workflow, state, and relevant IP-06C reports; exclude unrelated review snapshots and the untracked user file.
- `.reviews/EXECUTION_STATE.md` — Record IP-06D round 01 preparation, the unchanged review counter, reviewer configuration check, and remaining integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the pending first IP-06D review and snapshot boundary.
- `CHANGELOG.md` — Record the IP-06D round 01 prompt and snapshot preparation.
- `.reviews/EXECUTION_STATE.md` — Record self-review defects found by adjacent tests, their remediation, focused validation, and the final 297-test adjacent-suite pass.
- `docs/PROJECT_CONTEXT.md` — Record the adjacent regressions, their fixes, and the 297-test verification gate before independent review.
- `CHANGELOG.md` — Record self-review fixes, 297 passing adjacent tests, and final pre-review validation.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06D implementation/self-review checkpoint and pending adjacent validation.
- `docs/PROJECT_CONTEXT.md` — Record current IP-06D candidate status, the self-review fix, validation limits, and pending gates.
- `CHANGELOG.md` — Record the IP-06D recovery candidate and self-review checkpoint.
- `.reviews/IP-06C/round_23_assessment.md` — Assess Copilot's round 23 PASS, verify prior-finding closures and historical occurrence limits, and authorize the IP-06D transition under the target order.
- `.reviews/IP-06C/round_23_review.md` — Save the independent IP-06C round 23 report with one final PASS verdict and verification results.
- `.reviews/IP-06C/round_23_exit_status.txt` — Record Copilot's successful process exit status.
- `.reviews/IP-06C/round_23_integrity_after.json` — Record unchanged candidate/review inputs and repository identity, plus the two ignored Ruff cache entries added to the snapshot.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06C round 23 PASS at 23/40 attempts, carry R15-F03 to IP-06D, and advance the active checkpoint to IP-06D.
- `docs/PROJECT_CONTEXT.md` — Record IP-06C qualification, the limits on historical occurrence evidence, and the IP-06D handoff.
- `CHANGELOG.md` — Record the round 23 assessment, review evidence, integrity result, and execution-state transition.
- `.reviews/EXECUTION_STATE.md` — Record the IP-06D implementation scope before changing recovery behavior.
- `docs/PROJECT_CONTEXT.md` — Record the R15-F03 implementation boundary and synthetic evidence limits.
- `CHANGELOG.md` — Record the IP-06D implementation checkpoint.
- `.reviews/EXECUTION_STATE.md` — Resume after round 21 assessment and begin the scoped R20-F02 residual remediation at attempt 21/40.
- `peach/decisions.py` — Preserve `PlanReconciliationRequired` through both plan-item loads in accepted-review revalidation when called by final accepted-result replay; retain existing stale-decision conversion for other callers.
- `tests/test_runner_stages.py` — Add a deterministic source-mutation race after accepted-history reconstruction and assert replay retains the source-linked plan-drift checkpoint without role calls.
- `CHANGELOG.md` — Record the scoped late-replay drift fix and regression test.
- `tests/test_runner_stages.py` — Verify the late-drift regression with the existing source-drift replay, successful replay, and candidate-drift cases; the full required suite passes 286 tests.
- `peach/decisions.py` — Pass final Ruff lint/format checks after adding opt-in exception preservation through accepted-review replay.
- `.reviews/EXECUTION_STATE.md` — Record R21-F01 remediation, four focused replay tests, the 286-test result in 536.204 seconds, and static checks.
- `docs/PROJECT_CONTEXT.md` — Record the R21 residual fix and pending round 22 independent review.
- `CHANGELOG.md` — Record the completed round 21 remediation validation.
- `CHANGELOG.md` — Record the round 21 assessment and remediation checkpoint.
- `.reviews/IP-06C/round_22_prompt.md` — Prepare the full-step independent review of the late accepted-replay drift fix, prior run-plan binding/concurrency findings, and historical finding provenance.
- `.reviews/EXECUTION_STATE.md` — Record round 22 prompt preparation at 21/40 attempts and the pending isolated snapshot/integrity checkpoint.
- `CHANGELOG.md` — Record the round 22 review prompt and execution-state update.
- `.reviews/IP-06C/snapshot_round_18` — Copy the current candidate and rounds 01–21 review history into a fresh isolated snapshot; exclude the unrelated user file.
- `.reviews/IP-06C/round_22_integrity_before.json` — Record matching candidate/review-input hashes, repository state, snapshot manifest, and user-file exclusion before the independent invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 22's isolated candidate and final pre-invocation integrity checkpoint while preserving 21 consumed attempts.
- `CHANGELOG.md` — Record round 22 snapshot and integrity preparation.
- `.reviews/EXECUTION_STATE.md` — Record the matching round 22 candidate/review hashes, HEAD and tracked diff, complete snapshot manifest, user-file exclusion, and ignored-artifact check.
- `CHANGELOG.md` — Record the completed round 22 pre-invocation integrity verification.
- `.reviews/IP-06C/round_22_integrity_pre_invocation.json` — Capture the final candidate/review-input hashes, repository identity, complete synchronized snapshot manifest, and user-file exclusion after the final state/changelog checkpoint.
- `.reviews/EXECUTION_STATE.md` — Distinguish the retained initial round 22 integrity check from the authoritative final pre-invocation gate.
- `CHANGELOG.md` — Record the final round 22 pre-invocation integrity artifact and checkpoint clarification.
- `.reviews/IP-06C/round_22_review.md` — Save the complete independent IP-06C round 22 report, including two accepted-replay plan-drift findings and the explicit FAIL verdict.
- `.reviews/IP-06C/round_22_assessment.md` — Assess both findings against source and history; validate the lineage exception-loss residual and classify the post-validation read-only race as optional.
- `.reviews/IP-06C/round_22_exit_status.txt` — Record that exec-wrapper exit-code metadata was unavailable after the completed report session expired.
- `.reviews/IP-06C/round_22_integrity_after.json` — Verify candidate, prior review inputs, HEAD, and tracked diff remained unchanged after review; record two Ruff cache additions to the isolated snapshot.
- `.reviews/EXECUTION_STATE.md` — Record round 22/40, its FAIL assessment, verification results, integrity evidence, and the next remediation checkpoint.
- `docs/PROJECT_CONTEXT.md` — Record the valid R20-F02 residual found in round 22 and keep IP-06C unqualified at 22/40.
- `CHANGELOG.md` — Record round 22's independent review, assessment, execution-status limitation, and post-review integrity.
- `.reviews/EXECUTION_STATE.md` — Record the round 22 assessment and start a root-cause remediation that preserves scoped exception behavior.
- `CHANGELOG.md` — Record the round 22 remediation checkpoint before code changes.
- `peach/review.py` — Add opt-in `PlanReconciliationRequired` preservation through confirmed presentation lineage, review-history loading, and verified-review revalidation.
- `peach/decisions.py` — Propagate scoped plan-drift preservation through accepted replay, nested terminal/review-history validation, and accepted review revalidation while retaining default conversions.
- `tests/test_runner_stages.py` — Add a source mutation during presentation-lineage loading and assert a durable source-linked reconciliation checkpoint, no extra role calls, and unchanged default protocol-error conversion.
- `.reviews/EXECUTION_STATE.md` — Record the round 22 remediation candidate, nine focused passing tests, Ruff checks, and pending full adjacent suite.
- `docs/PROJECT_CONTEXT.md` — Record scoped exception propagation and pending full validation before round 23.
- `CHANGELOG.md` — Record the round 22 residual remediation candidate and focused self-review results.
- `tests/test_runner_stages.py` — Verify accepted replay, source-drift checkpoint, presentation-lineage, candidate-drift, and run-plan binding regressions; nine focused tests pass and the required adjacent suite passes 287 tests in 543.772 seconds.
- `peach/review.py` — Pass Ruff lint and formatting checks after scoped exception-preservation changes.
- `peach/decisions.py` — Pass Ruff lint and formatting checks after accepted-history propagation changes.
- `.reviews/EXECUTION_STATE.md` — Record completion of round 22 residual remediation, self-review, and the 287-test adjacent suite.
- `docs/PROJECT_CONTEXT.md` — Record the validated candidate and next round 23 snapshot checkpoint.
- `CHANGELOG.md` — Record focused and full validation results for the round 22 residual remediation.
- `.reviews/IP-06C/round_23_prompt.md` — Prepare a fresh full-step IP-06C review targeting the complete accepted-replay exception path, R22-F01 counter-evidence, and historical findings.
- `.reviews/EXECUTION_STATE.md` — Record round 23 prompt preparation at 22/40 attempts and the pending isolated snapshot/integrity gate.
- `CHANGELOG.md` — Record the round 23 review prompt and execution-state checkpoint.
- `.reviews/IP-06C/snapshot_round_19` — Prepare the isolated round 23 candidate with current sources and direct round 01–22 review artifacts, excluding the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record the round 23 snapshot and pending final integrity gate while preserving 22 consumed attempts.
- `docs/PROJECT_CONTEXT.md` — Record round 23 prompt/snapshot readiness and the remaining integrity checkpoint.
- `CHANGELOG.md` — Record round 23 snapshot preparation.
- `.reviews/IP-06C/round_23_integrity_pre_invocation.json` — Save the preliminary matching candidate/review hashes, repository state, 42,707-entry snapshot manifest, and user-file exclusion.
- `.reviews/EXECUTION_STATE.md` — Record the preliminary integrity pass and distinguish it from the final state-synchronized integrity gate.
- `docs/PROJECT_CONTEXT.md` — Record the preliminary round 23 manifest and remaining final integrity checkpoint.
- `CHANGELOG.md` — Record the preliminary round 23 integrity artifact.

## 2026-12-09

- `peach/runner.py` — Bind each new `run_started` event to its confirmed plan, execution revision, check-contract digest, and workspace; verify that binding before a later request can dispatch; route substantive plan drift during accepted-step replay into the existing evidence-preserving reconciliation checkpoint.
- `peach/decisions.py` — Preserve `PlanReconciliationRequired` through runner-facing accepted-step history reconstruction and direct accepted-result loading while retaining the existing decision-error behavior for other callers.
- `tests/test_runner_stages.py` — Add regressions for switching an existing ready run to an unrelated confirmed plan, fail-closed handling of an unbound legacy ready run, and source drift during final accepted replay; exercise presentation-only carry-forward from a run bound to its prior plan record.
- `tests/test_step_acceptance.py` — Give synthetic runner-start fixtures canonical plan-binding evidence so they model the new run-start contract.
- `.reviews/EXECUTION_STATE.md` — Record the round 21 remediation checkpoint and pending self-review/validation.
- `docs/PROJECT_CONTEXT.md` — Record that both round 20 findings are implemented and the round 21 review is pending validation.
- `CHANGELOG.md` — Record the round 21 remediation checkpoint.
- `tests/test_runner_stages.py` — Verify the three new regressions and the existing presentation-only carry-forward case; the full IP-06C combined suite passes 284 tests, with Ruff and `git diff --check` also passing.
- `tests/test_step_acceptance.py` — Verify compatibility of canonical run-start binding evidence across the full IP-06B decision/state regression suite.
- `.reviews/EXECUTION_STATE.md` — Record 284 passing combined tests in 525.662 seconds, static checks, and round 21 snapshot preparation as the next checkpoint.
- `docs/PROJECT_CONTEXT.md` — Record successful self-review validation before the next independent review.
- `CHANGELOG.md` — Record the round 21 remediation validation results.
- `peach/runner.py` — Recheck the confirmed run-plan binding at the run-start transition boundary to close the race where another Runner creates the first start event after request validation.
- `tests/test_runner_stages.py` — Add a deterministic two-Runner interleaving regression proving a concurrently validated request cannot dispatch against another request's run binding; update the plan-drift test hook for the validated plan argument.
- `.reviews/EXECUTION_STATE.md` — Record the self-review race discovery, fix, focused regression result, and pending full-suite rerun.
- `docs/PROJECT_CONTEXT.md` — Record the newly covered concurrent first-start race and pending full-suite/snapshot checkpoint.
- `.reviews/EXECUTION_STATE.md` — Record the final 285-test suite result, focused regressions, static checks, and completed self-review before round 21 snapshot preparation.
- `docs/PROJECT_CONTEXT.md` — Record the 285-test and static-check results and the remaining round 21 snapshot/integrity step.
- `.reviews/EXECUTION_STATE.md` — Record the round 21 prompt, isolated snapshot path, and pre-invocation integrity requirements at 20/40 attempts.
- `.reviews/IP-06C/round_21_prompt.md` — Prepare the fresh full-step IP-06C review with R20 remediation checks, complete prior-round history requirements, and a targeted concurrent-start race audit.
- `.reviews/IP-06C/snapshot_round_17` — Prepare the isolated round 21 candidate with current source/tests and rounds 01–20 review artifacts; exclude the unrelated user file.
- `.reviews/IP-06C/round_21_integrity_before.json` — Confirm matching source/snapshot candidate and review hashes, HEAD, tracked diff, and the 35,004-file snapshot manifest before Copilot review.
- `.reviews/EXECUTION_STATE.md` — Record round 21 snapshot integrity, the unchanged 20/40 attempt count, and Owner-authorized Copilot transmission.
- `docs/PROJECT_CONTEXT.md` — Record round 21 snapshot integrity completion and the pending independent review.
- `CHANGELOG.md` — Record round 21 review preparation and integrity evidence.
- `.reviews/IP-06C/round_21_review.md` — Preserve Copilot's complete IP-06C round 21 report: FAIL with a verified late accepted-review replay branch that loses plan-drift evidence; the run-plan binding fix is verified.
- `.reviews/IP-06C/round_21_stderr.log` — Preserve the Copilot CLI organization-policy notice and session completion metadata.
- `.reviews/IP-06C/round_21_exit_status.txt` — Record the required review process exit status, 0.
- `.reviews/IP-06C/round_21_integrity_after.json` — Record matching candidate/review-input hashes, HEAD, tracked diff, unrelated-file exclusion, and two Ruff cache additions in the snapshot.
- `.reviews/IP-06C/round_21_assessment.md` — Validate R21-F01 as a residual of R20-F02, independently reproduce the lost-evidence checkpoint, and record R20-F01 resolved; next is scoped remediation.
- `.reviews/EXECUTION_STATE.md` — Advance the counter to 21/40 and record the justified FAIL, finding classification, direct reproduction, and round 22 gate.
- `docs/PROJECT_CONTEXT.md` — Record round 21 FAIL and retain IP-06D/IP-06E gates.
- `CHANGELOG.md` — Record the round 21 outcome and assessment.
- `CHANGELOG.md` — Record the final candidate validation checkpoint.
- `CHANGELOG.md` — Record the run-start race fix and its regression coverage.
- `.reviews/WORKFLOW.md` — Apply the Owner's authorization as an IP-06C-only extension to 40 total attempts while preserving rounds 01–20; keep the default 20-attempt limits for other steps and integration.
- `.reviews/EXECUTION_STATE.md` — Resume IP-06C at 20/40, record historical evidence that run-plan binding was absent in prior snapshots but the exact request sequence was not tested, and authorize remediation before round 21.
- `docs/PROJECT_CONTEXT.md` — Record the new 40-attempt authorization, historical finding comparison, and remediation/review handoff while keeping IP-06D gated.
- `CHANGELOG.md` — Record the Owner-authorized IP-06C round-limit extension and status update.
- `.reviews/IP-06C/round_20_assessment.md` — Validate both round 20 findings as in-scope defects, document reproductions and integrity, and stop IP-06C at the 20/20 attempt limit without qualification.
- `.reviews/IP-06C/round_20_review.md` — Preserve Copilot's final IP-06C review report: FAIL with missing ready-run plan binding and lost final-replay plan-drift evidence; the 281-test suite and static checks pass.
- `.reviews/IP-06C/round_20_integrity_after.json` — Record unchanged candidate and review-history hashes and the four ignored Ruff cache files added to the isolated snapshot during review.
- `.reviews/EXECUTION_STATE.md` — Record round 20's FAIL, VALID finding assessments, the exhausted limit, and the stop condition before IP-06D/IP-06E.
- `docs/PROJECT_CONTEXT.md` — Record that IP-06C remains unqualified after the final FAIL and requires new Owner authorization for another bounded remediation/review cycle.
- `CHANGELOG.md` — Record the round 20 assessment and final execution status.
- `.reviews/IP-06C/round_20_integrity_before.json` — Record matching source/snapshot HEAD, tracked diff, candidate and review-history hashes, and the 34,993-file snapshot manifest before the final Copilot invocation.
- `.reviews/EXECUTION_STATE.md` — Record the final attempt's pre-review integrity result and authorized fresh-session execution requirement.
- `CHANGELOG.md` — Record the round 20 pre-review integrity checkpoint.
- `.reviews/IP-06C/round_20_prompt.md` — Prepare the final fresh full-step IP-06C review with the round 18 disputed findings/counter-evidence and round 19 setup failure in its history.
- `.reviews/IP-06C/snapshot_round_16` — Create the isolated final-attempt candidate from unchanged round 18 implementation code, including round 19's empty report, stderr, assessment and integrity artifacts; exclude the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Reserve the final independent review attempt at 20/20 and record the required fresh-session execution route.
- `docs/PROJECT_CONTEXT.md` — Record 19 completed review attempts and the final attempt 20/20, retaining the IP-06D gate.
- `CHANGELOG.md` — Record the final round 20 prompt, snapshot, and attempt checkpoint.
- `.reviews/IP-06C/round_19_assessment.md` — Classify round 19 as a fresh-session setup failure after Copilot could not write its session ownership record; no independent verdict or candidate finding was produced.
- `.reviews/IP-06C/round_19_stderr.log` — Preserve Copilot's read-only filesystem error from session registration; stdout report remains empty.
- `.reviews/IP-06C/round_19_integrity_after.json` — Record matching pre/post candidate, history, prompt, HEAD, diff, and 34,987-file snapshot integrity after the failed invocation.
- `.reviews/EXECUTION_STATE.md` — Record round 19's setup-only failure and reserve attempt 20/20 as the final IP-06C review.
- `docs/PROJECT_CONTEXT.md` — Record that round 19 produced no verdict and round 20 is the final authorized attempt, with IP-06D still gated on PASS.
- `CHANGELOG.md` — Record the round 19 setup failure, integrity assessment, and final-attempt handoff.
- `.reviews/IP-06C/round_19_integrity_before.json` — Record matching source/snapshot HEAD, tracked diff, seven candidate files, relevant review-history hashes, and the 34,987-file isolated snapshot manifest before Copilot.
- `.reviews/EXECUTION_STATE.md` — Record the completed round 19 pre-review integrity check and the required fresh-session Copilot invocation.
- `CHANGELOG.md` — Record the round 19 integrity and execution-state checkpoint.
- `.reviews/EXECUTION_STATE.md` — Advance IP-06C to the pending round 19 attempt (19/20) and require final source/snapshot integrity verification immediately before the fresh Copilot invocation.
- `docs/PROJECT_CONTEXT.md` — Record the round 19/20 review handoff and isolated snapshot path while keeping IP-06D gated on a justified IP-06C PASS.
- `CHANGELOG.md` — Record the round 19 invocation checkpoint update.
- `.reviews/IP-06C/round_19_prompt.md` — Prepare the fresh full-step IP-06C round 19 review with round 18 report/assessment history and independently testable counter-evidence for all three disputed findings.
- `.reviews/IP-06C/snapshot_round_15` — Create the isolated round 19 candidate from the reviewed round 18 source, including the round 18 report, assessment, and integrity artifacts while excluding the unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Record round 19 prompt/snapshot preparation and the source/snapshot integrity checkpoint before the next independent review.
- `docs/PROJECT_CONTEXT.md` — Point the IP-06C round 19 handoff to its prepared isolated snapshot.
- `CHANGELOG.md` — Record the round 19 prompt, isolated snapshot, and pre-review state update.
- `.reviews/IP-06C/round_18_assessment.md` — Assess round 18's three reproduced observations against the design and actual runner gates; classify one as optional hardening and two as invalid findings, and request a counter-evidence-based round 19 re-review without changing source.
- `.reviews/IP-06C/round_18_review.md` — Preserve Copilot's original round 18 FAIL report unchanged; the corresponding assessment rejects its verdict based on the distinct historical-read, advancement, and stale-request contracts.
- `.reviews/IP-06C/round_18_integrity_after.json` — Record that the round 18 review left the source and isolated 34,982-file snapshot unchanged.
- `.reviews/EXECUTION_STATE.md` — Record the round 18 FAIL assessment, local reproduction evidence, unchanged candidate integrity, and round 19 re-evaluation checkpoint at 18/20 attempts.
- `docs/PROJECT_CONTEXT.md` — Update IP-06C to 18/20, summarize the round 18 assessment, and retain the IP-06D gate.
- `CHANGELOG.md` — Record the round 18 independent result, assessment, and project-state updates.
- `peach/decisions.py` — Resolve IP-06C round 17 direct-replay identity gaps by sharing the runner command-ID parser and binding review and accepted events to their envelope/decision step; preserve the existing generic `decision` phase only with action and plan-lineage checks.
- `peach/runner.py` — Emit event-specific command-ID phases for accepted and rejected decisions so new replay records identify their lifecycle event.
- `tests/test_runner_stages.py` — Add direct-loader regressions for wrong-step review/acceptance events, the accepted review validator, wrong accepted event type, and compatible legacy decision IDs.
- `tests/test_step_acceptance.py` — Give direct decision fixtures runner-shaped command IDs so their synthetic replay history meets the accepted audit identity contract.
- `.reviews/IP-06C/round_17_assessment.md` — Record the legacy `decision` command-phase compatibility discovered during remediation without changing the original independent report or verdict.
- `.reviews/EXECUTION_STATE.md` — Record completed round 17 remediation, 281 passing combined tests, final self-review, and the round 18 review handoff.
- `docs/PROJECT_CONTEXT.md` — Record the round 17 finding remediation and validation, with IP-06D still gated on an IP-06C PASS.
- `CHANGELOG.md` — Record the round 17 direct-replay remediation and validation.
- `.reviews/EXECUTION_STATE.md` — Record the prepared isolated round 18 snapshot and prompt, the 18/20 attempt checkpoint, and the required before/after integrity checks.
- `CHANGELOG.md` — Record the round 18 review preparation checkpoint.
- `.reviews/IP-06C/round_18_prompt.md` — Prepare the fresh IP-06C round 18 review prompt with the full prior history and direct replay identity checks.
- `.reviews/IP-06C/snapshot_round_14` — Create the isolated round 18 candidate snapshot, including the current seven candidate files and round 17 report/assessment artifacts while excluding the unrelated user file.
- `.reviews/IP-06C/round_18_integrity_before.json` — Record source and snapshot HEAD/status/diff, candidate-file hashes, prompt/history hashes, and the complete snapshot manifest before Copilot review.
- `CHANGELOG.md` — Record the round 18 prompt, isolated snapshot, and pre-review integrity manifest.
- `.reviews/IP-06C/round_17_review.md` — Record Copilot's IP-06C round 17 `VERDICT: FAIL`; the round 17 assessment independently reproduces mismatched command-derived step identities in direct accepted-result replay.
- `.reviews/IP-06C/round_17_assessment.md` — Classify the direct replay command-identity gap as VALID, compare it with rounds 14 and 16, confirm unchanged review integrity, and authorize focused remediation before round 18.
- `.reviews/IP-06C/round_17_integrity_after.json` — Record matching source and isolated snapshot integrity after independent review, including the 34,976-file manifest and unrelated user file.
- `.reviews/EXECUTION_STATE.md` — Advance IP-06C to 17/20, record the round 17 FAIL assessment and reproduced finding, and set remediation plus round 18 as the next checkpoint.
- `docs/PROJECT_CONTEXT.md` — Record the round 17 review result and pending direct replay remediation; keep IP-06D gated on a justified IP-06C PASS.
- `CHANGELOG.md` — Record the round 17 review, assessment, integrity, execution-state, and project-context updates.
- `peach/runner.py` — Remediate IP-06C round 16 by checking handover replay lifecycle ownership, revalidating the candidate after attempt-lease acquisition, retaining complete plan-drift evidence including handover packets and receipts, and routing review/acceptance commit-time plan races to source-linked checkpoints.
- `tests/test_runner_stages.py` — Add seven IP-06C round 16 regressions for forged handover actor/stage/step identity, candidate mutation at self-review/test lease acquisition, reviewer and handover turn drift evidence, and review/acceptance commit drift; all seven new regressions pass and the 280-test combined suite passes.
- `docs/PROJECT_CONTEXT.md` — Record the round 16 FAIL assessment, four valid findings, completed 280-test validation, and round 17 handoff.
- `.reviews/EXECUTION_STATE.md` — Advance IP-06C to the round 16 remediation checkpoint and record focused and 280-test combined results, static checks, and the round 17 next action.
- `CHANGELOG.md` — Record the round 16 remediation, seven regressions, 280 passing combined tests, and passing Ruff, in-memory compilation, whitespace, and diff checks.
- `.reviews/EXECUTION_STATE.md` — Record the prepared round 17 isolated snapshot and prompt, with attempt 17 pending invocation.
- `CHANGELOG.md` — Record the round 17 pre-review execution-state checkpoint.
- `peach/runner.py` — Remediate IP-06C round 15 plan-drift findings by revalidating confirmed plan sources after actor preflights and turns, creating durable fresh-run drift checkpoints, and blocking final handover confirmation when the plan changes.
- `tests/test_runner_stages.py` — Add eleven IP-06C round 15 regressions for fresh-run, implementation, repair, reviewer-family, acceptance, and handover plan drift; all eleven focused tests and the 273-test combined suite pass.
- `docs/PROJECT_CONTEXT.md` — Record the round 15 remediation and validation, the pending round 16 independent review, and the ready-resume carry-forward to IP-06D.
- `CHANGELOG.md` — Record the round 15 implementation, regression coverage, 273 passing combined tests, and passing Ruff, in-memory compilation, whitespace, and diff checks.
- `docs/PROJECT_CONTEXT.md` — Record the current IP-06C round 14 remediation status and the owner's authorization to continue independent reviews under the original 20-round limit.
- `CHANGELOG.md` — Record the project-context status update and the authorized IP-06C review continuation.
- `docs/PROJECT_CONTEXT.md` — Record IP-06C round 15 FAIL assessment, the two plan-drift remediations pending, and the IP-06D resume carry-forward.
- `CHANGELOG.md` — Record the updated project-context handoff and round 15 assessment.
- `peach/decisions.py` — Resolve IP-06C round 14 direct accepted-result replay gaps by binding present review-event attempt IDs to their retained envelopes in both replay validators, while allowing legacy events with no attempt ID.
- `peach/runner.py` — Resolve IP-06C round 14 candidate-boundary and plan-drift findings by checking the sealed candidate after fix and normal/dispute/follow-up reviewer preflights, and preserving source-linked plan-drift previews in blocked reconciliation checkpoints.
- `tests/test_runner_stages.py` — Add six IP-06C round 14 regressions for direct replay attempt IDs, fix preflight drift, all three reviewer preflight paths, and substantive plan-drift checkpoint evidence; all six focused tests and the 262-test combined suite pass.
- `CHANGELOG.md` — Record the IP-06C round 14 remediations, six regressions, 262 passing combined tests, and passing Ruff, in-memory compilation, whitespace, and diff checks.
- `peach/runner.py` — Close IP-06C round 12 findings by aligning merged repair evidence with its audit event, rechecking accepted candidate seals before next-step dispatch and after coder/handover preflight, and pausing dispute-review drift before disposition publication or follow-up review.
- `tests/test_runner_stages.py` — Add five regressions for merged repair-context reload, accepted-prefix and coder-preflight drift, handover preflight drift, and dispute-review mutation with retained findings and submission evidence; the combined 256-test suite passes.
- `CHANGELOG.md` — Record the IP-06C round 12 remediation and validation; Ruff lint/format, in-memory Python compilation, whitespace, and `git diff --check` checks pass. Independent review round 13 is next.
- `peach/runner.py` — Close IP-06C round 11 findings by verifying the accepted candidate seal before final replay, excluding prior accepted coder sessions from normal and dispute reviewer preflights, and pausing repeated candidate/finding disputes with their submission and review evidence retained.
- `tests/test_runner_stages.py` — Add regressions for candidate drift during final replay, prior coder reuse across normal/dispute/follow-up reviewer roles, and no-progress escalation before another dispute cycle. Five focused regressions and the combined 251-test suite pass.
- `CHANGELOG.md` — Record the IP-06C round 11 remediation and validation; Ruff format/check, Python compilation, and `git diff --check` pass. Independent review round 12 is next.
- `peach/runner.py` — Remediate IP-06C round 09 findings by retaining repair obligations across failures and Owner rejection, enforcing fresh reviewer and dispute-review sessions across the run, orchestrating evidence-bound independent dispute review with a fresh follow-up review, pausing repeated candidate/finding states, and preflighting exact coder continuations before repair and handover with replay-checked evidence.
- `peach/state.py` — Add runner-owned dispute submission and dispute-review lifecycle transitions and support the IP-06C stage sequence in durable lifecycle replay.
- `peach/decisions.py` — Gate dispute lifecycle records to the configured runner and retain each review binding's attempt ID on its audit event.
- `tests/test_runner_stages.py` — Cover the round 09 context, reviewer uniqueness, dispute, no-progress, exact continuation, and replay paths, including repeated review findings on an unchanged candidate and tampered review-event attempt IDs; the combined focused suite passes 246 tests.
- `CHANGELOG.md` — Record IP-06C round 09 remediation and validation; Ruff lint/format, Python compilation, and `git diff --check` pass. Independent review attempt 10 is next.
- `peach/runner.py` — Address IP-06C round 05 findings by preflighting and rejecting reused or wrong-scope coder sessions before implementation, verifying the sealed candidate after evaluation preparation and before checks, and carrying repair context plus its artifact reference through repair failures and repair-limit checkpoints.
- `tests/test_runner_stages.py` — Add regressions for prelaunch coder-session reuse/scope, missing implementation handback identity, candidate mutation during evaluation preparation, repair timeout/missing/malformed handbacks, and repair-limit context retention; ten focused regressions and the combined 236-test suite pass.
- `CHANGELOG.md` — Record IP-06C round 05 remediation and verification; Ruff lint/format, in-memory Python compilation, and `git diff --check` pass; independent review round 06 remains pending.
- `peach/runner.py` — Remediate IP-06C round 04 findings by validating the evaluation workspace before checks, rejecting coder-session reuse across accepted steps, persisting and rebuilding rejection repair context, and classifying missing or malformed role outputs in recovery checkpoints.
- `peach/state.py` — Add the runner-owned `repair_context_saved` lifecycle transition so rejection repair context has an authenticated audit reference.
- `peach/decisions.py` — Require the configured runner identity for persisted repair-context lifecycle events.
- `tests/test_runner_stages.py` — Add regressions for wrong-workspace checks, reused coder sessions, rejection-context recovery including interrupted context logging, and explicit missing/malformed self-review output metadata; six focused regressions and the combined 229-test suite pass.
- `CHANGELOG.md` — Record IP-06C round 04 remediation and verification; Ruff lint/format, in-memory Python compilation, and `git diff --check` pass; independent review remains pending.
- `peach/decisions.py` — Close IP-06B round 18's replay blocker by validating every lifecycle event timestamp as parseable, canonical UTC and non-future before accepting lifecycle history.
- `tests/test_step_acceptance.py` — Reject malformed/future timestamps across run-start, evaluation, review, acceptance and held/active resume history, and malformed rejection timestamps; focused suite passes 89 tests.
- `tests/test_raw_log_expiry.py` — Verify schema-v1 migration-restored lifecycle records with malformed or future timestamps are rejected by decision replay; raw-log suite passes 88 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 18 FAIL, its timestamp finding and remediation, 89/134/88 passing suites, and round 19 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record the round 18 timestamp remediation, regression coverage, validation results, and round 19 review handoff.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 19 PASS, its independent results and style-only note, and the combined IP-06A/B gate with 311 passing regression tests and integration review pending.
- `CHANGELOG.md` — Record IP-06B round 19 PASS and the integration-review handoff.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06A/B integration round 01 PASS, the independent 311-test and five-probe results, and two low non-blocking recommendations; close this task's gate and stop before IP-06C.
- `CHANGELOG.md` — Record the completed IP-06A/B integration quality gate and its non-blocking recommendations.
- `peach/runner.py` — Add the IP-06C synchronous candidate-bound stage runner for implementation, same-session self-review and repair, cumulative checks, independent review, evidence-based acceptance or Owner rejection, held checkpoints, and verified next-step handover; reject stale plan/workspace inputs before launch and stop on all configured bounds.
- `peach/state.py` — Add runner-owned lifecycle transitions and resumable active-stage identities for implementation, self-review, checks, and handover.
- `peach/decisions.py` — Require runner ownership of the new stage events when replaying decision history.
- `tests/test_runner_stages.py` — Exercise repair/review/acceptance/handover, Owner feedback, self-review findings and blocked reports, candidate drift, ordered-step validation, single-attempt ownership, configured loop stops, and missing, stale, or incomplete handbacks; 17 tests pass.
- `tests/test_step_acceptance.py` — Allow the runner-stage fixture to bind verified reviews to the exact coder session used by each synthetic attempt.
- `CHANGELOG.md` — Record the IP-06C implementation candidate, 216 passing combined regressions, and self-review result; independent review remains pending.
- `peach/runner.py` — Remediate IP-06C round 02 findings: replay final acceptance without role work, fail closed on interrupted repairs while retaining structured repair context, revalidate retained handover packet and receipt bindings, allow same-revision presentation lineage, and checkpoint bounded provider failure metadata.
- `peach/decisions.py` — Add validated loading of an accepted step result so final-step recovery reuses the immutable review and decision records.
- `tests/test_runner_stages.py` — Add eight round 02 regressions for final replay, held runs, repair recovery, handover replay, presentation lineage, and provider errors; 25 runner-stage tests and the combined 224-test regression run pass.
- `tests/test_step_acceptance.py` — Close the SQLite connection in the malformed-stage regression; the test passes with `ResourceWarning` treated as an error.
- `CHANGELOG.md` — Record IP-06C round 02 remediation and verification; independent round 03 review is pending.
- `peach/decisions.py` — Address IP-06B round 17's automatic-criterion evidence finding with a registered current/persisted authority contract, decision-v3 attestations, replay and commit revalidation, and read compatibility for legacy decision-v2 records; keep the product authority registry empty and fail closed.
- `peach/state.py` — Address IP-06B round 17's lifecycle findings: restrict held `run_resumed` events to `mark_run_resumable()`, bind pause actors to the durable run-start actor inside the transaction, compare idempotent end-retry evidence exactly, and write/validate run-end timestamps against authoritative `ended_at`.
- `tests/test_step_acceptance.py` — Add regressions for unregistered automatic criterion evidence, persisted authority revocation, foreign held-checkpoint actors, authoritative end-time replay, and legacy decision-v2 reads; focused suite passes 87 tests.
- `tests/test_raw_log_expiry.py` — Verify default and explicit run-end event timestamps equal stored `ended_at`, and mismatched end-retry evidence is rejected; raw-log suite passes 87 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 17's four high findings, remediation evidence, 87/134/87 passing suites, and round 18 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record round 17's remediation, regressions, and updated review handoff.
- `peach/state.py` — Close IP-06B round 16 migration and retry findings: schema-v1 terminal history must contain exactly one recognized final event matching the run version/stage and durable runner, with contiguous history and a trustworthy non-future end timestamp; malformed legacy histories now abort migration transactionally. Pause retries validate the original runner, version, command ID, and evidence before returning an existing event.
- `peach/decisions.py` — Reject replay of `run_ended` events with malformed, noncanonical, or future UTC timestamps.
- `tests/test_raw_log_expiry.py` — Cover missing, multiple, post-terminal, mismatched-stage, wrong-actor, malformed-time, and future-time v1 migration evidence, migration rollback, and exact pause-retry parameters; raw-log suite passes 87 tests.
- `tests/test_step_acceptance.py` — Verify malformed, noncanonical, and future run-end timestamps fail both lifecycle validation and accepted-step replay; focused suite passes 83 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 16 FAIL findings and the self-reviewed round 17 candidate, 83/134/87 passing tests, and rounds 17–20 as remaining under the twenty-round authorization.
- `CHANGELOG.md` — Record the round 16 remediation and round 17 review handoff.
- `peach/state.py` — Fix IP-06B round 15 terminal-transition blockers: only the canonical `run_ended` event may target a terminal stage, a run cannot accept another terminal event after it ends, and schema-v1 migration converts recognized legacy terminal events to replayable `run_ended` events while preserving their version, command ID, actor, and timestamp.
- `tests/test_raw_log_expiry.py` — Add direct regressions for generic terminal transitions, duplicate run-end transitions, and schema-v1 terminal migration replay; the raw-log suite passes 85 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 15's FAIL findings and remediation, current 83/134/85 passing tests, and round 16 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record the IP-06B round 15 remediation and round 16 handoff.
- `peach/decisions.py` — Fix IP-06B round 14's review-recording race by locking the sealed candidate and confirmed-plan source and revalidating runtime-review provenance, candidate identity, and plan bytes inside the SQLite commit callback.
- `peach/state.py` — Reject malformed persisted and migrated lifecycle stages without normalization; bind live and direct `run_ended` commits to the durable `run_started` actor and full history; require idempotent end retries to match terminal stage, timestamp, actor, and original expected version.
- `tests/test_step_acceptance.py` — Add commit-boundary regressions for candidate and plan drift during review recording, reviewer-authority revocation, and noncanonical current-state stages; the focused suite passes 83 tests.
- `tests/test_state_store.py` — Verify a whitespace-padded persisted stage blocks reads and transitions.
- `tests/test_raw_log_expiry.py` — Verify original run-end actor and exact retry checks, direct-transition actor rejection, and schema-v1 migration failure on malformed stage data; the raw-log suite passes 85 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 14's FAIL findings and remediation, current 83/134/85 test results, and round 15's pending handoff under the twenty-round authorization.
- `CHANGELOG.md` — Record the IP-06B round 14 remediation and round 15 review handoff.

## 2026-12-08

- `peach/state.py` — Reject normalized stage aliases in public hold/resume APIs and require live resume actors to match the durable `run_started` actor before committing.
- `peach/decisions.py` — Enforce accepted-prefix and next-step history before persisting reviews; carry review history across presentation-only plan records in the same execution revision while retaining exact evaluation binding.
- `peach/review.py` — Validate the confirmed plan's current presentation chain before reusing historical review and disposition evidence; preserve exact evaluation and candidate checks.
- `tests/test_step_acceptance.py` — Add regressions for public stage aliases, future-step live reviews, and review/finding continuity through plan presentation carry-forward and fresh acceptance; focused suite passes 79 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the round 13 FAIL findings, self-reviewed fixes, 79/133/83 passing tests, static checks, and round 14 as pending under the twenty-round authorization.
- `CHANGELOG.md` — Record the round 13 IP-06B fixes, regressions, validation results, and round 14 handoff.
- `peach/state.py` — Reject noncanonical lifecycle stages before transition processing so SQLite state and audit events retain the same lowercase stage.
- `peach/decisions.py` — Fix IP-06B round 12 replay blockers by requiring canonical stages and a runner-bound run end, validating every saved evaluation and its review/runtime evidence, and fencing evaluation commits with candidate/plan locks and final checks.
- `peach/checks.py` — Define and enforce the scratch-root ancestor trust boundary; shared writable ancestors require the sticky bit, including UID-mapped temporary directories.
- `tests/test_step_acceptance.py` — Add regressions for forged lifecycle stages and run-end actors, undecided evaluations with missing candidate seals, and candidate/plan drift before evaluation commits; the focused suite passes 76 tests.
- `tests/test_state_store.py` — Verify transitions reject uppercase and whitespace-padded stage values; included in the 133-test adjacent suite.
- `tests/test_candidate_checks.py` — Verify a writable non-sticky scratch ancestor is rejected; included in the 133-test adjacent suite.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 12 FAIL findings, their remediation and scratch trust boundary, 76/133/83 test results, passing static checks, and round 13 as pending under the 20-round authorization.
- `CHANGELOG.md` — Record the round 12 remediation, regressions, and updated review handoff.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's choice to use the current local OS account (UID 1000, `yu`) as both project Owner and operator under the approved local-control design, and raise the total IP-06B independent-review cap from ten to twenty rounds while retaining the existing Copilot data-export scope.
- `CHANGELOG.md` — Record the current-account identity decision and the additional ten authorized IP-06B review rounds.
- `peach/decisions.py` — Address IP-06B round 10 replay-order and presentation-only plan findings, add the fail-closed human-response authority interface, and fix round 11 so valid final `run_ended` events preserve accepted-prefix replay while malformed or nonfinal end events remain rejected.
- `peach/checks.py` — Reopen confirmed check contracts against the exact immutable plan record they cite so presentation-only carry-forward does not invalidate historical evidence; live execution still reconciles the current plan path.
- `peach/plan.py` — Expose exact immutable confirmed-plan loading for historical evidence validation while retaining current-source reconciliation for live execution.
- `tests/test_step_acceptance.py` — Add replay regressions for accepted-step re-evaluation, future-step skipping, presentation-only carry-forward, human-response enforcement, and run-end replay; update a malformed-history fixture to decision schema v2; focused suite passes 72 tests.
- `tests/test_candidate_checks.py` — Verify historical contracts reopen against exact plan records after presentation carry-forward or source removal while current-plan loading still requires reconciliation; adjacent suites pass 131 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 11 FAIL and its run-end replay finding, the self-reviewed fix, 72/131/83 checks, the shared-object snapshot failure, and the self-contained Git snapshot recipe; rounds 12–20 remain authorized.
- `CHANGELOG.md` — Record the round 11 run-end replay repair, regression tests, validation, environment limitation, and round 12 handoff.
- `peach/decisions.py` — Fix IP-06B round 09's replay runner-policy inconsistency by deriving the canonical runner from `run_started`, requiring explicit live runner IDs to match it, and validating every evaluation actor.
- `tests/test_step_acceptance.py` — Add a replay regression for a runner change after run start and verify the live API rejects the same policy; the focused suite passes 64 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 09 FAIL, its runner-policy finding and probe-output discrepancy, the remediation and 64/131/83 validation results, and round 10 as the final authorized review.
- `CHANGELOG.md` — Record the round 09 replay runner fix, regression coverage, and final review gate.
- `peach/decisions.py` — Fix IP-06B round 08 replay blockers by requiring exact held-checkpoint restoration and a terminal decision before any same-step evaluation replacement.
- `tests/test_step_acceptance.py` — Add regressions for mismatched resume replay and undecided, reviewed, or late-terminal evaluation replacement; the focused suite passes 63 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 08 FAIL and its two replay blockers, the remediation and 63/131/83 validation results, the persistent `TMPDIR` test setup, and round 09 pending under the Owner-authorized ten-round maximum.
- `CHANGELOG.md` — Record the round 08 replay blockers, remediation, validation results, and current review gate.
- `peach/state.py` — Fix the IP-06B round 07 source-stage bypass by sharing the decision lifecycle transition table with transaction-time state validation and requiring resume to restore the exact persisted checkpoint.
- `peach/decisions.py` — Check each proposed review, evaluation, rejection or acceptance against its permitted source stage; validate lifecycle order before accepted-prefix replay so persisted terminal decisions cannot contradict their preceding stage.
- `tests/test_step_acceptance.py` — Add wrong-stage decision and StateStore guards, exact-checkpoint resume and malformed replay regressions; focused suite passes 60 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 07 FAIL and its direct live/replay probe, the remediation candidate and 60/131/83 passing self-review suites, and round 08 pending under the Owner-authorized ten-round maximum.
- `CHANGELOG.md` — Record the round 07 lifecycle-source blocker, fixes, validation results and current review gate.
- `peach/state.py` — Require active resume targets to match the latest persisted active checkpoint, while retaining the explicit restart-at-ready path; verify audit history still matches the held state before committing.
- `peach/decisions.py` — Fix IP-06B round 06 blockers by preventing replacement of undecided evaluations, validating historical rejection candidate/plan/contracts bindings, and fencing rejection commits with candidate/plan locks and transaction-time rechecks.
- `tests/test_step_acceptance.py` — Add regressions for invalid resume targets, unfinished/reviewed evaluation replacement, forged rejection history, and candidate/plan drift at rejection commit; focused suite passes 58 tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the round 06 FAIL findings, remediation and self-review evidence (58/131/83 tests), the reusable Copilot invocation, and round 07 pending under the Owner-authorized ten-round cap.
- `CHANGELOG.md` — Record round 06 blocker remediation, regression coverage and the current review gate.
- `peach/decisions.py` — Fix IP-06B round 05 findings by requiring Owner-covered finding IDs in review order, binding the initial `run_started` actor to the configured runner, and validating decision lifecycle event types and predecessor stages.
- `tests/test_step_acceptance.py` — Add round 05 regressions for override replay ordering, foreign run starts, unknown lifecycle events, and invalid review/rejection transitions; 52 focused tests pass.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's authorization for up to ten total IP-06B review rounds, superseding the original five-round cap while preserving the existing data-export scope.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record round 05 blocker remediation, 52/131/83 passing tests, the revised ten-round ceiling, and round 06 as pending for the current candidate.
- `CHANGELOG.md` — Record the round 05 fixes, regression tests, and updated Owner authorization.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 05 **FAIL**, its three unresolved lifecycle/replay blockers, 46/131/83 passing test results, the final review-round limit, review artifacts, and the verified Copilot CLI invocation through round 05.
- `CHANGELOG.md` — Record the IP-06B round 05 final permitted review and stop condition.
- `peach/state.py` — Make active resume transitions exclusive to `resume_run`, restrict resumable checkpoint markers to held stages, verify the preceding held stage inside the state transaction, and reject direct active-resume transitions.
- `peach/decisions.py` — Revalidate runtime-review and cumulative authorities inside the acceptance transaction; validate the complete terminal/review event order during accepted-prefix replay; bind active resumes to the configured runner.
- `tests/test_step_acceptance.py` — Add round 04 regressions for pause-helper and generic-transition resume bypasses, runner-bound resume, post-acceptance rejection/review history, and authority revocation before commit; 46 focused tests pass.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 04 FAIL, remediation and validation, the remaining non-blocking sticky-directory recommendation, round 05 as the final permitted review, and the Copilot invocation's four completed IP-06B rounds.
- `CHANGELOG.md` — Record IP-06B round 04 fixes, self-review and validation status.
- `peach/decisions.py` — Fix IP-06B round 03 blockers for held-run advancement, runner-bound PASS actors, candidate/plan commit races, quarantined historical seals and malformed accepted-history evidence; add transaction-time rechecks and preserve fail-closed product authorities.
- `peach/candidate.py`, `peach/plan.py`, and `peach/state.py` — Add durable workspace identity and quarantine validation, candidate and confirmed-plan transaction locks, a persisted active resume transition, and a state-transaction pre-commit validation callback.
- `tests/test_step_acceptance.py` — Add round 03 blocker regressions for paused/resumed runs, actor forgery, candidate/plan races, quarantined and wrong-workspace seals, and malformed historical evidence; 39 focused tests pass.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 03 FAIL, the remediation candidate, 39 focused / 131 adjacent / 83 raw-log tests, static checks, review artifacts and the reusable Copilot CLI invocation under the Owner's data-export authorization.
- `CHANGELOG.md` — Record IP-06B round 03 fixes, self-review and validation status.
- `peach/decisions.py` — Fix IP-06B round 02 blockers by validating the complete run lifecycle, persisting evaluation policy, retaining runtime review provenance, and replaying historical review and cumulative-check evidence through the exact registered authorities.
- `tests/test_step_acceptance.py` — Add round 02 regression coverage for repeated run starts, revoked review/check authorities, candidate-mismatched receipts, unapproved historical approvers and reordered acceptance history; 22 focused tests pass.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 02 FAIL, remediation and validation results; clarify the verified Copilot invocation and writable snapshot recipe for rounds 01–03.
- `CHANGELOG.md` — Record the IP-06B round 02 implementation, regression tests and review status.
- `peach/decisions.py` — Fix IP-06B round 01 blockers by requiring exact registered authority instances, sealing cumulative evidence, verifying live candidate seals, requiring started-run history and revalidating full accepted-prefix evidence. Product acceptance remains fail-closed until qualified authorities are registered.
- `tests/test_step_acceptance.py` — Add regression tests for the round 01 blockers, actual candidate seals and the default unregistered-authority boundary; isolate test-only authority registration to transaction-path tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record IP-06B round 01 FAIL, remediation, 16 focused and 131 adjacent tests, fail-closed product authority status, and confirmation that the documented Copilot invocation completed round 01.
- `CHANGELOG.md` — Record the IP-06B round 01 review fixes, regression tests and validation results.
- `peach/decisions.py` — Add IP-06B evaluation, latest-review, cumulative-check, criterion, approval, owner-override and rejection validation with version-guarded decision persistence.
- `tests/test_step_acceptance.py` — Cover zero-finding PASS, dismissed findings followed by a fresh clean review, Owner-only non-PASS, durable rejection, stale responses, cumulative checks, mandatory criteria and approvals.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the IP-06B implementation candidate, self-review checks, review-pending status, and the unqualified product cumulative-check authority boundary.
- `CHANGELOG.md` — Record the IP-06B decision transaction implementation and its validation status.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's scoped authorization to send PEACH review snapshots and prompts to Copilot for IP-06A/B and integration review.
- `peach/review.py` — Address IP-06A round 03 blockers and round 04 recommendations with cross-round identity/evaluation lineage, bound disposition evidence, immutable settled decisions, canonical UTC timestamps and normalized artifact cleanup errors.
- `tests/test_review_protocol.py` — Add negative coverage for reused attempts/sessions, candidate/evaluation reuse, disposition evidence scope, stale/noncanonical records, duplicate IDs, size limits, timestamp normalization and cleanup-error translation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the IP-06A round 03 FAIL, round 04 PASS on its candidate, round 05 PASS on the current candidate, 28/20/83 test results, the non-blocking test-hardening recommendation and the confirmed Copilot invocation/workspace recipe.
- `CHANGELOG.md` — Record the scoped Copilot disclosure authorization, IP-06A review findings/fixes and the round 05 PASS for the current candidate.
- `.gitignore` — Exclude the required `.reviews/` independent-review artifact directory from Git tracking.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's acceptance of the bounded IP-05E account/billing evidence limits and authorization to start IP-06A/B.
- `peach/review.py` — Bind review verdicts and findings to exact evaluations, require complete ordered finding history, and add canonical immutable review artifact persistence with integrity checks.
- `tests/test_review_protocol.py` — Cover current-candidate PASS/FAIL consistency, stale bindings, finding dispositions, fresh review after dismissal, ordered history, evidence retention, and malformed records.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the Owner Review acceptance, IP-06A implementation checks, incomplete Copilot invocations, and the external-review approval blocker.
- `CHANGELOG.md` — Record the review-artifact ignore rule, Owner Review decision, IP-06A implementation/tests, and interim validation status.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the independent IP-05E PASS for a supervised synthetic subscription pilot, preserve its account/billing limits, and hand off to Owner Review before IP-06.
- `docs/HUMAN_DECISIONS.md` — Record the independent pilot-scope PASS and leave Owner acceptance of Copilot's account/billing evidence limits pending.
- `CHANGELOG.md` — Record the IP-05E independent review outcome and Owner Review handoff.
- `docs/SYSTEM_DESIGN_20261203.md` — Align executable-version evidence with the Owner's instruction: record each observed runtime, assess relevant behavior changes, and avoid an implicit user-facing version pin.
- `docs/HUMAN_DECISIONS.md` — Label the decision summary's original V-01 PASS as the 2026-12-03 trial scope.
- `CHANGELOG.md` — Record the runtime-version and historical-scope clarifications.
- `docs/HUMAN_DECISIONS.md` — Clarify that the failed current Copilot attempt remained delivery-unknown, followed only by one bounded same-scope attempt after a read-only quota check.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Mark the original V-01 PASS as limited to its 2026-12-03 trial and point to the separate IP-05E current-runtime applicability review.
- `CHANGELOG.md` — Record the chronology and historical V-01 scope clarification.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the successful current Copilot 1.0.122 synthetic attempt, sequential host/process/I-O and account/usage pre/post observations, reconcile the Codex auth identity, document local account-binding limits, and preserve PBD-02/V-08 boundaries.
- `docs/HUMAN_DECISIONS.md` — Update A-01 with Codex's exact local auth match, Copilot's current-version success and usage evidence, and the remaining provider-side account identity limit.
- `CHANGELOG.md` — Record the current-version Copilot qualification attempt and updated IP-05E account evidence status.
- `docs/HUMAN_DECISIONS.md` — Reconcile A-01 with the successful synthetic Copilot review, current CLI failed attempt, usage summary and attempt/account binding limits.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the successful Copilot 1.0.121 prompt session and usage evidence, the unsuccessful current 1.0.122 attempt, release-note impact assessment, and remaining IP-05E blockers.
- `CHANGELOG.md` — Record the Copilot reviewer evidence and current-runtime failure reconciliation.
- `docs/HUMAN_DECISIONS.md` — Clarify that the Owner's later IP-05E completion instruction superseded the earlier one-shot stop only for the same synthetic scope, with no open-ended retries.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the bounded authorization interpretation for the two later Copilot checks and the renewed stop after the current-runtime failure.
- `CHANGELOG.md` — Record the bounded retry-authorization clarification.
- `docs/HUMAN_DECISIONS.md` — Record the read-only confirmation that Copilot's saved `/tmp` trust covers the synthetic candidate, without treating it as tool permission or isolation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Add attempt-matched saved-folder-trust evidence and keep inherited grants and OS enforcement explicitly unqualified.
- `CHANGELOG.md` — Record the scoped saved-trust evidence update.
- `docs/HUMAN_DECISIONS.md` — Record the zero global-user-settings observation and its limit for inherited managed/repository policy.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Distinguish Copilot saved folder trust and empty global user settings from a full inherited-grant or effective-policy audit.
- `CHANGELOG.md` — Record the narrower saved-trust and policy-layer evidence.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the final IP-05E fixture, adjacent and full-suite reruns, the unchanged nested dummy-project failures, and exact Ruff/compileall/diff-check results.
- `CHANGELOG.md` — Record the final IP-05E validation rerun and pre-existing failures without changing unrelated files.
- `docs/HUMAN_DECISIONS.md` — Record the owner's exact-folder persistent Codex trust authorization, the CLI update and successful bounded synthetic Codex turn; distinguish local session token metadata from account and billing evidence.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the failed pre-Git trust attempts, synthetic-only Git initialization, updated Codex 0.174.0 successful terminal and matched local session metadata, private receipt, and remaining qualification blockers.
- `CHANGELOG.md` — Record the owner-authorized updated-Codex retry and its bounded evidence.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Clarify that Codex project trust is only a suspected cause of the repeated delivery-uncertain failure, not a confirmed blocker.
- `docs/HUMAN_DECISIONS.md` — Make the proposed trust action conditional on confirming a Codex project-trust gate.
- `CHANGELOG.md` — Record the Codex retry wording correction.

## 2026-12-07

- `docs/HUMAN_DECISIONS.md` — Record the owner's temporary manual-equivalent bootstrap authorization: current user/configured CLI, one role at a time, prompt-only reviewer read-only request, and hardening deferred until after first self-iteration.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Replace VM/rootless isolation as an IP-04B bootstrap prerequisite with supervised same-user process ownership; qualify actual manual CLI modes under IP-05E and place hardened V-05/PBD-02 work at new post-IP-09 step IP-09H.
- `docs/SYSTEM_DESIGN_20261203.md` — Distinguish the owner-authorized supervised bootstrap exception from the retained hardened reviewer-isolation target; clarify that prompt-only behavior is not an access-control boundary.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Define HD-15 bootstrap observations separately from hardened V-05/PBD-02 acceptance.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Defer the rootless and VM candidates for bootstrap while retaining them as possible later hardening research.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner's manual-equivalent scope as an authorization only, with no new provider invocation or qualification evidence.
- `CHANGELOG.md` — Record the owner-directed scope and plan amendment.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Resolve the independent review finding by separating IP-08/IP-09 owner-accepted pilot checkpoints from ordinary V-11/V-12 PASS and keeping IP-09H as the hardening gate.
- `docs/SYSTEM_DESIGN_20261203.md` — Align the HD-15 cutoff through IP-09 and before IP-09H.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Keep the HD-15 workflow scope separate from A-01's limited provider-call authorization.
- `CHANGELOG.md` — Record the independent review fixes to the bootstrap acceptance boundary.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Define a guard-only, attempt-scoped QMP endpoint and disk-based input/output transport so the guest has no host control channel or shared host path.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Correct the VM feasibility status to record a partial Clonezilla initramfs boot under QEMU TCG while keeping a complete Ubuntu guest unproven.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the bounded local QEMU TCG boot probe and its non-product limits.
- `CHANGELOG.md` — Record the QMP boundary clarification and partial VM probe.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the QEMU TCG experiment's observed initramfs stage, exact limits and cleanup.
- `CHANGELOG.md` — Record the bounded VM probe result and removal of its temporary ISO.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Clarify that guest networking was not tested by the QEMU TCG probe.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Clarify that the QEMU TCG probe did not test guest networking.
- `CHANGELOG.md` — Record the corrected network-scope description for the VM probe.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Resolve QMP allowlist wording and require isolated parsing of untrusted guest export disks.
- `CHANGELOG.md` — Record the QMP permission clarification and safe guest-export parsing requirement.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Specify the parser sandbox, read-only output disk, hostile input checks and host-side manifest validation required before importing guest output.
- `CHANGELOG.md` — Record the independent review fix for guest export parser isolation.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Record the verified Ubuntu guest boot and observed guest sandbox prerequisites while keeping product qualification gates open.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Update the VM candidate with the verified Ubuntu boot, guest TUN/userns/Bubblewrap observations and exact process lifecycle limits.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Add signed-image, TCG boot, guest prerequisite and QEMU cleanup evidence with explicit qualification limits.
- `CHANGELOG.md` — Record the signed Ubuntu guest feasibility probe and its bounded evidence.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Require host-side QEMU confinement and attempt-bound immutable guest inputs, isolated scratch/work volumes, restart identity checks and host-verified exports in the VM alternative after independent review findings.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Carry mandatory QEMU host confinement and attempt-bound data transfer into the IP-04B alternative investigation gates.
- `CHANGELOG.md` — Record the independent review fixes to the VM candidate design.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Record the owner's authorization to investigate a virtual-machine alternative when the current host cannot support nested sandboxing, while retaining qualification and IP-06 gates.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Describe a host-controlled, attempt-dedicated guest candidate and its ordered feasibility, security, recovery and provider qualification work; record observed host limits without claiming a working guest.
- `CHANGELOG.md` — Record the proposed virtual-machine investigation and its unqualified status.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Record the owner's selection of a same-UID mandatory rootless sandbox direction and distinguish the direction recorded in the plan from a detailed sandbox design accepted for production; independent security acceptance, implementation, and qualification remain open.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Reconcile IP-04B with the owner's selected same-UID rootless direction and retain independent review, control-surface isolation, identity/policy verification, exact recovery and provider-compatibility gates before production reliance.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the exact renewed synthetic V-01 trial scope and safe account preflight outcome; Codex login alone does not establish subscription/billing, automatic review rejected `/usage` while Copilot showed a terminal setup prompt, and neither new provider request was made. Record the selected IP-04B direction without claiming qualification.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the Copilot terminal setup prompt and automatic-review rejection without bypass, plus single-layer/nested Bubblewrap and systemd probe results with explicit non-product qualification limits.
- `docs/HUMAN_DECISIONS.md` — Reconcile A-01 with the owner's 2026-12-07 authorization for one scoped recheck per primary profile, its account/billing precondition, and the fact that neither request was sent.
- `docs/HUMAN_DECISIONS.md` — Update the A-01 preflight record with the exact Copilot terminal setup prompt, safe dismissal and automatic-review refusal to send `/usage`; no provider model request or Copilot setting change followed.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner-authorized official GitHub user AI-credit usage API attempt, its redacted HTTP 404 result, and why it does not establish Copilot account identity or zero-overage eligibility.
- `docs/HUMAN_DECISIONS.md` — Append the official read-only billing API result to A-01 preflight history; keep the account match, entitlement and no-extra-spend conditions unresolved.
- `CHANGELOG.md` — Record the Billing API 404 preflight result and preserve the stop-before-provider-call boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the correctly versioned repeat of the owner-authorized read-only GitHub AI-credit usage query (HTTP 404) and document that the user endpoint cannot establish organization-billed Copilot entitlement or zero extra spend.
- `docs/HUMAN_DECISIONS.md` — Clarify that the version-corrected read-only API retry still did not resolve Copilot account or billing eligibility.
- `CHANGELOG.md` — Record the version-corrected Billing API retry and retain the no-provider-call boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Add the redacted method/path template, explicit GitHub API version header, and HTTP status for the read-only Billing API observation; omit the account name and response body.
- `CHANGELOG.md` — Record the redacted Billing API request details added for independent review.
- `docs/HUMAN_DECISIONS.md` — Record the owner's subscription quota hard-stop assumption, no-loop direction, one-shot scope and read-only Copilot configuration authorization.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner-directed quota handling and the redacted local Copilot config inventory; keep saved trust, account identity and production qualification unresolved.
- `CHANGELOG.md` — Record the owner quota clarification and read-only configuration preflight without elevating fixture or local metadata to qualification evidence.
- `docs/HUMAN_DECISIONS.md` — Clarify that the quota-query waiver does not waive account/route evidence or permit bypassing the production launch boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Clarify that the quota-query waiver leaves account/route and isolation evidence gates intact.
- `CHANGELOG.md` — Record the narrower scope of the quota-query waiver.
- `docs/HUMAN_DECISIONS.md` — Clarify that PEACH uses user-configured CLI authentication and reviewer-agent fallback does not switch accounts, credentials or billing routes.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the owner's distinction between CLI auth configuration and reviewer-agent fallback; keep actual route and account binding unverified.
- `CHANGELOG.md` — Record the auth-route versus reviewer-agent fallback clarification.
- `CHANGELOG.md` — Record the IP-04B plan reconciliation and updated rootless/Copilot feasibility evidence; clarify that the plan records the direction but independent security acceptance, implementation and qualification remain open.
- `CHANGELOG.md` — Record the A-01 decision-ledger reconciliation and clarify that the newly authorized provider calls remain blocked at preflight.
- `CHANGELOG.md` — Record the owner-selected rootless direction and the V-01 account-preflight blocker, with production qualification claims still withheld.
- `tests/test_primary_adapters.py` — Add combined synthetic fixtures for the Codex `exec` and Copilot prompt role targets. Bind attestation, effective policy, account, host, isolation, workspace/candidate, session, run, attempt, stream and terminal evidence; reject mismatches. Fixtures remain unevaluated and do not invoke providers or qualify V-01/V-08/I-O.
- `tests/test_reviewer_policy.py` — Add synthetic PBD-02 cases for inherited grants, saved trust, unknown policy state and exact configuration/candidate/attempt journaling. Verify private fixture journal modes and keep all observations fixture-only; no Copilot configuration or account is accessed.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the 2026-12-07 local CLI version/mode observation and IP-05E applicability limits without changing historical V-01/V-05 verdicts. Production launch remains fail-closed; no current production qualification receipt is issued.
- `CHANGELOG.md` — Record the IP-05E safe fixture/evidence inventory changes and their explicit non-qualification boundary.
- `tests/test_primary_adapters.py` — Final fixture run passed (4 tests); adjacent adapter, profile, policy, stream and launch suites ran 202 tests, with 201 passed and one environment-dependent skip. The full suite ran 439 tests, with 437 passed and two environment-dependent skips. Fixture evidence remains synthetic and unevaluated.
- `tests/test_reviewer_policy.py` — Added explicit unknown grant/layer rejection coverage; final focused fixture run passed (5 tests). Private journal checks cover only synthetic scope and do not qualify PBD-02.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record final IP-05E fixture validation. Changed-file Ruff, compileall and `git diff --check` passed. Repository Ruff retains the pre-existing F401 in `tests/test_raw_log_expiry.py:32`; the full suite ran 439 tests, with 437 passed and two environment-dependent skips.
- `CHANGELOG.md` — Record final IP-05E fixture test counts, full-suite result, static checks and the pre-existing Ruff finding.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the 2026-12-08 focused, adjacent, full-suite and static-check rerun; distinguish the two pre-existing repository Ruff findings and state the remaining IP-05E live-evidence blockers.
- `CHANGELOG.md` — Record the validation rerun and IP-05E acceptance status update.
- `docs/HUMAN_DECISIONS.md` — Append the bounded 2026-12-08 A-01 execution outcome without expanding authorization: one unclassified Codex attempt, no Copilot model call, no retry, and both private receipt references.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the exact Codex attempt result, synthetic candidate reconciliation, Copilot 1.0.121 version drift, declined folder-trust prompt, private receipts, and the remaining IP-05E blockers without claiming V-01 or hardened qualification.
- `CHANGELOG.md` — Record the A-01 execution update and bounded qualification outcome.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Clarify that executable/version observations support traceability and evidence scope; CLI updates alone do not require pinning, downgrade, or block acceptance.
- `docs/HUMAN_DECISIONS.md` — Record the successful read-only Copilot active-account listing from the project path, preserve the no-switch/no-model-call boundary, and leave model/billing route qualification unresolved.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Reconcile the Copilot account-query chronology, apply the owner's version-update direction, and state the limited post-query executable snapshot evidence without extending prior evidence or claiming provider qualification; clarify the receipt's account-entry count.
- `CHANGELOG.md` — Record the version-policy clarification, Copilot account-preflight result, and limited post-query executable snapshot.
- `peach/profiles.py` — Stop pinning an initial role to one CLI release; keep the observed executable version in per-attempt attestation.
- `peach/adapters/base.py` — Require a non-empty per-attempt executable-version observation while comparing it to a profile only when an explicit version pin exists.
- `tests/test_profile_contract.py` — Cover unpinned current CLI versions, required version observations, and optional explicit-version mismatch rejection.
- `tests/test_primary_adapters.py` — Keep primary-role evidence fixtures synthetic while removing fixed Codex/Copilot release expectations.
- `tests/test_codex_adapter.py` — Supply a synthetic observed executable version without imposing an initial profile release pin.
- `tests/test_copilot_adapter.py` — Supply a synthetic observed executable version without imposing an initial profile release pin.
- `CHANGELOG.md` — Record the default CLI-version pin removal and its evidence-contract tests.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record post-adjustment IP-05 test results, the two pre-existing repository Ruff findings, compileall, and the eight unrelated dummy-project failures exposed by root-level collection.
- `CHANGELOG.md` — Record verification results after removing initial fixed CLI release pins.
- `docs/HUMAN_DECISIONS.md` — Record the Owner-directed one-time Copilot retry after the trust update, its failed/incomplete result, and the no-retry boundary.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the single Copilot CLI 1.0.121 attempt at the authorized model/effort, exact process/output/workspace observations, limited trust-flag semantics, and unresolved delivery/qualification evidence.
- `CHANGELOG.md` — Record the Owner-authorized Copilot retry result and its explicit non-qualification boundary.
- `docs/HUMAN_DECISIONS.md` — Record the Owner's additional same-scope Codex retry authorization and the repeated trust-related but unclassified result.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Record the additional Codex attempt, identical stderr digest, host execution boundary, unchanged workspace/config, and need to resolve exact project trust before another attempt.
- `CHANGELOG.md` — Record the additional Codex attempt and pause before any trust-setting change or further provider call.
- `peach/adapters/copilot.py` — Add typed initial and exact-resume Copilot review preparation, mandatory sandbox arguments, policy-conditional exact folder trust, full worktree/Git metadata binding, controller-bound policy lease checks, submission-time policy revalidation, effective candidate-read authorization, exact review-event source/payload checks, and a separate session-history provenance link for resume. Resume now validates the prior review's own history reference, and identical normalized events are idempotent by sequence while conflicting duplicates fail closed. The adapter remains non-launchable and does not qualify a provider path.
- `tests/test_copilot_adapter.py` — Add local policy, linked-worktree metadata, controller lease, candidate grant/rule denial, session, review-event, terminal, stale-policy, and fake LaunchGuard fixtures for IP-05D; add prior-history-link, duplicate-event, and persisted schema-v1 journal regressions. All 23 focused tests pass. Tests do not read real Copilot configuration or start a provider.
- `peach/reviewer_policy.py` — Expose the immutable policy requirements and persist optional exact controller run/attempt bindings in reviewer leases; schema v2 writes these fields while retaining schema v1 journal reads.
- `CHANGELOG.md` — Record the latest IP-05D review repairs and validation: focused tests pass (23); adjacent Copilot/reviewer-policy/Codex/profile/LaunchGuard tests pass (150). The full suite rerun in this workspace with the dummy fixture source on `PYTHONPATH` reports 8 failures in the unfinished `mini_budget.py` implementation and resulting CLI checks, 429 passed, and 2 skipped (systemd user manager unavailable; bind-mount root capability unavailable). The independent review separately reports 430 passed, 8 failed, and 1 skipped in its environment; keep that count attributed to its run. Plain pytest collection without the fixture path reports `ModuleNotFoundError: mini_budget`. Changed-file Ruff, Ruff excluding the pre-existing `tests/test_raw_log_expiry.py` unused import, compileall, tracked diff check, and no-index whitespace checks for both new files pass (no whitespace diagnostics; exit 1 only because each file differs from `/dev/null`).
- `peach/reviewer_policy.py` — Add the IP-05C reviewer rule lifecycle contract with per-configuration locking, durable before-state intents, effective policy/grant/trust/sandbox and control-boundary checks, exact owned-rule cleanup, and fail-closed recovery. No Copilot backend, live launch, or product qualification is provided.
- `tests/test_reviewer_rules.py` — Add local fixtures for lifecycle ordering, identity-scoped locking, policy and grant uncertainty, saved trust, concurrent edits, interrupted apply/cleanup, ownership, quiescence, and unrelated-rule preservation. Fixture results do not establish production authority, isolation, quiescence, or qualification.
- `CHANGELOG.md` — Record the IP-05C reviewer policy lifecycle implementation and its fixture-only evidence boundary.
- `peach/reviewer_policy.py` — Reject stale effective rules after cleanup, unjournaled attempt-owned entries, and non-finite lock timeouts; verify effective identity and fingerprint restoration.
- `tests/test_reviewer_rules.py` — Cover stale effective state, policy identity/fingerprint drift, unjournaled owner tokens, and invalid timeout values.
- `CHANGELOG.md` — Record IP-05C self-review repairs and their regression coverage.
- `docs/PROJECT_REQUIREMENTS.md` — Record the owner-authorized coder self-review and repair gate after implementation and fixes, before independent review.
- `docs/REQUIREMENTS_CHANGE_LOG.md` — Record RC-17 and distinguish the amendment from the historical A-03 baseline and prior review.
- `docs/SYSTEM_DESIGN_20261203.md` — Specify the self-review transition, handback, candidate binding, interruption and independent-review boundaries.
- `docs/IMPLEMENTATION_PLAN_20261203.md` — Assign implementation and regression coverage to IP-06C–E and retain the original baseline review scope.
- `docs/PROJECT_CONTEXT.md` — Record the owner decision, pending implementation and review, and the need to reconcile older status notes.
- `CHANGELOG.md` — Record the self-review product requirement, design and implementation-plan amendment.
- `AGENTS.md` — Require the implementing agent to repeat self-review and fix actionable issues after implementation or repair before handing the candidate to an independent reviewer; report unresolved blockers.
- `CHANGELOG.md` — Record the implementing-agent self-review workflow instruction.
- `peach/sessions.py` — Added full UUID validation and immutable session scope/evidence, phase authorization, content-addressed handover packets, source-session binding, and exact receiver acknowledgment contracts. These interfaces validate supplied records but do not authenticate their issuing authority or establish product qualification.
- `peach/adapters/codex.py` — Added non-launching fresh and exact-resume operation requests, fail-closed runtime/profile/policy/phase checks, read-only handover binding to verified source and recipient scopes, evidence-reference retention, and Codex native session-start/terminal correlation. Resume misses cannot create a replacement session. Operations remain non-launchable and unevaluated; provider behavior and isolation are not qualified.
- `tests/test_codex_adapter.py` — Added 18 synthetic fixture tests for fresh and exact-resume sessions, missing/wrong/truncated IDs, account/store/host/workspace/profile/checkpoint/revision/policy drift, mandatory attestation and requested/effective values, creation-on-miss, phase overrides, read-only source/recipient-scoped handover, and terminal provenance. Fixture results do not establish V-01, V-08, or product qualification.
- `CHANGELOG.md` — Recorded IP-05B implementation and final validation: 18 focused tests passed; the full suite ran 386 tests with two skipped. Changed-file Ruff, repository Ruff excluding the existing `tests/test_raw_log_expiry.py` unused-import finding, and full `compileall` passed. Full `ruff check .` still reports that unrelated existing F401. Validation is fixture-only; V-01 applicability, V-08, POC-07/I-O, PBD-02, same-UID isolation, exact recovery, and provider qualification remain open.
- `peach/adapters/codex.py` — Required an exact acknowledged handover receipt in every preparation path, verified its handover/candidate/recipient bindings and evidence source, retained its reference on the operation, and pinned supplied profiles to the registered Codex target. Runtime evidence cannot fill the registered target's currently unset pins or qualify the adapter.
- `tests/test_codex_adapter.py` — Added regressions for missing, unacknowledged, mismatched-ID/digest/candidate/recipient receipts, receipt references, replacement profile and target-pin substitution, and runtime overlays on an unqualified registered target.
- `CHANGELOG.md` — Recorded the IP-05B review repairs and rerun: 21 focused tests and 389 full-suite tests passed (two environment-dependent skips); changed-file Ruff, repository Ruff excluding the existing `tests/test_raw_log_expiry.py` unused-import finding, compileall, and `git diff --check` passed. Full `ruff check .` still reports that unrelated existing F401. Results are fixture/contract checks only; V-01 applicability, V-08, POC-07/I-O, PBD-02, same-UID isolation, exact recovery, and provider qualification remain open.
- `tests/test_codex_adapter.py` — Expanded receipt regressions so missing, unacknowledged, wrong-ID, digest, candidate, and recipient receipts are rejected through both fresh and resumed handover preparation; added receipt evidence-source mismatch coverage through both entry points.
- `CHANGELOG.md` — Recorded the final receipt-coverage rerun: 21 focused tests and 389 full-suite tests passed (two environment-dependent skips); changed-file Ruff, repository Ruff excluding the pre-existing `tests/test_raw_log_expiry.py` unused-import finding, compileall, and `git diff --check` passed. Unfiltered Ruff continues to report that unrelated F401. Fixture evidence is not V-01, V-08, or product qualification, and the existing POC-07/I-O, V-01 applicability, V-08, PBD-02, same-UID isolation, exact-recovery, and provider gates remain open.
- `peach/profiles.py` — Added versioned Codex coder and GitHub Copilot reviewer target bindings with explicit `declared_unqualified` status. Unknown provider, account, executable identity, host, effective configuration and isolation pins remain unset and block mandatory attestation validation.
- `peach/adapters/base.py` and `peach/adapters/__init__.py` — Added the provider-neutral adapter evidence contract, exact mandatory attestation and policy checks, and versioned normalized-event/terminal correlation bound to run, attempt, role, session, stream and sequence. Requested and effective provider/model/effort must agree. Event input is bounded, strict JSON is required, identical duplicates are idempotent, conflicts and incomplete terminal prefixes fail closed, and late records remain separate audit evidence. Caller identity authority remains outside this contract; these checks do not qualify a profile or product path.
- `tests/test_profile_contract.py` — Added 18 synthetic-fixture tests for declared role targets, missing and mismatched attestation/policy evidence, requested/effective value checks, bounded event data, and exact event/terminal identity and sequence correlation.
- `pyproject.toml` — Included the shared `peach.adapters` package in setuptools packaging.
- `CHANGELOG.md` — Recorded IP-05A implementation, self-review repairs and final validation: 18 focused profile-contract tests passed; the cumulative suite ran 368 tests with two environment-dependent skips; Ruff, compileall and `git diff --check` passed. Evidence is synthetic contract validation only. V-01, V-08, POC-07/I-O, PBD-02, same-UID isolation, exact recovery and provider qualification remain open; no adapters or provider trials were invoked.
- `CHANGELOG.md` — Record the independent review repairs and final validation: 35 focused stream tests passed and 345 full-suite tests ran successfully; the exact skip count is omitted because it varies by environment. Ruff, compileall, and `git diff --check` passed. Evidence remains local I/O only and does not qualify production launch, reattachment, cancellation, POC-07/I-O, V-05/V-06 product paths, adapters, SSH/native attach, PBD-02, or exact recovery.
- `peach/supervisor.py` — Bind each launch intent to a required `run_id` in its persisted payload and define the shared `coder`/`reviewer` role vocabulary, with `coding`/`review` accepted as input aliases. Existing payloads without a run binding do not match the new exact guard binding and remain fail-closed pending reconciliation.
- `peach/launch_guard.py` — Require exact run, attempt, and canonical role matches for output evidence and cancellation requests.
- `peach/streams.py` — Require both reader threads to start before wait can succeed; normalize role aliases; bind cancellation to run/attempt/role; reclaim only expired spools whose two readers ended cleanly; and replace boundary exception text with a content-free cancellation error.
- `tests/test_streams.py` — Cover not-started readers, run-ID persistence and mismatch, shared role aliases, unreclaimable truncated/read-error spools, and sanitized cancellation refusals.
- `tests/test_launch_ownership.py` — Include run ID and valid canonical role mismatches in exact launch-intent binding regressions.
- `tests/test_supervisor.py` — Bind supervisor launch-intent fixtures to an explicit run ID.
- `peach/streams.py` — Keep reader-start failures sticky and incomplete, report a sanitized startup diagnostic, snapshot clean-EOF reclaim eligibility at expiry, and sanitize cancellation-boundary lookup failures.
- `tests/test_streams.py` — Regress first- and second-reader start failures, expiry before later EOF, and cancellation properties that raise sensitive exception text.
- `CHANGELOG.md` — Correct the prior validation entry to omit an environment-dependent exact skip count and record this review round: 39 focused stream tests passed; the full suite ran 349 tests successfully, with its environment-dependent skip count omitted. Ruff, compileall, and `git diff --check` passed. These remain local I/O and fixture results only, not production launch, reattachment, cancellation, POC-07/I-O, V-05/V-06 product, adapter, PBD-02, same-UID, exact-recovery, or provider qualification.
- `peach/streams.py` — Raise sanitized reader-start and cancellation errors only after leaving their exception handlers so the original exception object is not retained as `__context__`. Normalize `BaseException` failures from the cancellation boundary and retain the refusal diagnostic.
- `tests/test_streams.py` — Assert reader-start and cancellation errors have no original exception context; cover a cancellation boundary raising `KeyboardInterrupt`.
- `CHANGELOG.md` — Record the exception-context review validation: 40 focused stream tests passed; the full suite ran 350 tests successfully, with the environment-dependent skip count omitted; Ruff, compileall, and `git diff --check` passed. These results cover local I/O and fixtures only and do not qualify production launch, reattachment, cancellation, POC-07/I-O, adapters, PBD-02, same-UID isolation, exact recovery, or providers.
- `peach/streams.py` — Close second-pass review gaps: reject aliased stdout/stderr pipes; advance output cursors across interior loss and reject future cursors after expiry; hold split terminal introducers and redact multiline environment headers, URL credentials, and AWS access-key IDs; keep reader failures content-free and validate display-safe identities and limits.
- `tests/test_streams.py` — Add regressions for aliased pipe rejection, interior and expired cursor gaps, split OSC prefixes, multiline environment dumps, URL credentials split across polls, AWS key IDs, content-free reader errors, and display-safe identities.
- `CHANGELOG.md` — Record final IP-04C local I/O validation: 31 focused stream tests and 341 full-suite tests passed (2 skipped); Ruff, compileall, and `git diff --check` passed. This covers in-process framing and real local pipes only. The guard exposes an incomplete-output gate, but this slice has no runtime result consumer; production launch/reattachment and cancellation remain disabled, POC-07/I-O remains pending, and real adapter-mode trials carry to IP-05.
- `peach/streams.py` — Harden IP-04C after self-review: redact generic token fields and bearer credentials; redact environment assignments with optional spacing around `=`; flush safe partial frames on observer polls while retaining possible field/token prefixes; make control-event loss require reconciliation; and reclaim only expired spools whose pipes reached EOF while retaining a bounded expiry tombstone.
- `tests/test_streams.py` — Add regressions for generic/exported credential redaction, progress output without a newline, credential labels and provider token prefixes split across polls, control-cursor loss, expired-slot reclamation, and cancellation through a registered local guard.
- `peach/streams.py` — Fix split credential labels across whitespace and ANSI controls; redact common structured key fields, provider tokens, private-key blocks and terminal string payloads; use incremental reads from buffered pipes; reject future cursors; and make spool identity and limits read-only.
- `peach/launch_guard.py` — Add a registered attempt/role boundary for rejecting incomplete output evidence before a caller advances an attempt result.
- `tests/test_streams.py` — Cover whitespace, ANSI, JSON key, provider-token, PEM and OSC redaction; buffered pipe delivery before EOF; future cursors; immutable spool binding; guard output gating; and pipe writes larger than the measured kernel buffer.
- `CHANGELOG.md` — Record the follow-up self-review repairs and keep the local I/O evidence scope explicit.
- `CHANGELOG.md` — Record first-pass self-review validation: 18 focused stream tests and 328 full-suite tests passed (2 skipped); Ruff, compileall, and `git diff --check` passed. These are local I/O and fixture results only; they do not qualify production launch, reattachment, cancellation, cgroups, host probes, or adapter behavior.
- `peach/streams.py` — Add bounded concurrent stdout/stderr draining for separate coding and review role attempts, sanitized cursor-based observation, explicit gap/expiry and framing diagnostics, output completeness checks, and ownership-boundary cancellation requests. The module only observes supplied pipes and does not launch or signal processes.
- `peach/launch_guard.py` — Add an exact attempt/role cancellation boundary that validates registered guard ownership and fails closed without signaling while qualified production containment control is unavailable.
- `tests/test_streams.py` — Cover split and long frames, redaction and terminal escaping, real local pipe backpressure, silent/truncated/late output, bounded retention, cursor gaps and expiry, reconnect without a second reader owner, and cancellation routing through deterministic fixtures. `python3 -m unittest tests.test_streams` passed (14 tests); `python3 -m unittest discover -s tests` passed (324 tests run, 2 skipped). This evidence covers local pipe handling only, not production launch, reattachment, cancellation, cgroups, host probes, or adapter behavior.
- `CHANGELOG.md` — Record the IP-04C local stream implementation, validation results, and evidence scope; POC-07 remains pending and real adapter-mode I/O trials carry to IP-05.
- `peach/supervisor.py` — Add a durable authority sidecar binding the private registry directory, database inode, and database metadata token. Recheck database, authority, metadata, and schema bindings during scoped SQL operations and before commit; roll back the pinned connection when a binding check fails. Revalidate workspace and lock bindings after controller mutations before returning success. Existing registries without matching authority metadata fail closed and need explicit migration/reconciliation. The sidecar is a substitution detector, not a boundary against a malicious same-UID process; cross-resource atomicity still requires a protected authority and remains a product qualification gate.
- `peach/supervisor.py` — Restrict fallback rollback to the active owner thread when registry storage binding fails; revalidate workspace identity after recovery revocation commits while preserving durable revoked evidence on drift.
- `tests/test_launch_ownership.py` — Regress database replacement during an active mutation, rollback of the pinned database, rejection of reopening a substituted database, record/revoke workspace replacement after commit, wrong-thread rollback isolation, and recovery post-commit workspace loss.
- `CHANGELOG.md` — Record registry substitution, owner-thread rollback, and controller/recovery post-commit verification changes, including the remaining same-UID and cross-resource atomicity limits.

## 2026-12-06

- `peach/supervisor.py` — Bind scoped SQLite connection and cursor operations to the registry owner PID and full process identity. Recheck live controller locks/workspace around intent recording and permit revocation; roll back on pre-commit loss and raise after post-commit loss while retaining unresolved state.
- `tests/test_launch_ownership.py` — Cover fork and double-fork attempts to execute, commit, roll back, or fetch through inherited handles, plus lock replacement before mutation and at the commit boundary.
- `CHANGELOG.md` — Record transaction process binding and in-flight lock checks; same-UID lock authority and atomic cross-resource qualification remain open.
- `peach/supervisor.py` — Pin each registry object's SQLite connection and directory/database identities; reject runtime replacement, permission or schema drift, and fork-inherited registry use. Keep connection/cursor views scoped to their transaction, compare lock probes against the held inode, and allow controller close to retry after a partial descriptor release.
- `peach/launch_guard.py` — Require the controller and guard to share the exact registry acquisition, and revalidate duplicated guard descriptors and exclusive locks during registration and binding. Keep partial guard close retryable.
- `tests/test_launch_ownership.py` — Regress database replacement/mode/schema changes, escaped connection handles, cross-registry registration, unlocked guard admission, lock-path replacement, and retry after partial controller close.
- `CHANGELOG.md` — Record registry pinning, exact guard acquisition, lock replacement and retryable close fixes. These changes harden fixture ownership checks and do not qualify same-UID product containment or recovery.
- `peach/launch_guard.py` — Revalidate the complete current process identity before guard registration, binding, launch evaluation, and close; keep duplicated guard lock descriptors close-on-exec. Production launch remains disabled and this does not establish same-UID isolation.
- `peach/supervisor.py` — Require a one-use acquisition capability for controller construction, verify exact held workspace/common-Git locks throughout the lifecycle, bind controllers to their acquisition process identity, and retain bounded permit snapshot parsing and fail-closed revocation.
- `tests/test_launch_ownership.py` — Cover direct and cross-binding controller construction rejection, forked and double-forked controller/guard rejection, lock ownership loss, parent-state preservation, re-exec descriptor closure, and malformed deep/oversized snapshot handling.
- `CHANGELOG.md` — Record controller and guard process binding plus bounded snapshot fixes; same-UID containment and exact recovery remain unqualified.
- `peach/supervisor.py` — Record revocation anomalies explicitly, preserve pre-existing origin/snapshot evidence, fence live permits from inconsistent pending or issued records, and reject inconsistent repeated revocation.
- `tests/test_launch_ownership.py` — Cover matching-but-preexisting origins, malformed snapshots on repeated revoke, and recovery fencing of a pending record that retained permit evidence.
- `CHANGELOG.md` — Record revocation anomaly handling and its fixture-only regression coverage; production containment and recovery remain unqualified.
- `tests/test_launch_ownership.py` — Require a null revocation origin for fixture admission and add inconsistent-origin and repeated-revoke permit-retention regressions.
- `peach/supervisor.py` — Preserve inconsistent revocation origin evidence and reject repeated revocation that encounters a retained permit.
- `CHANGELOG.md` — Record revocation-origin and repeated-revoke invariant fixes.
- `tests/test_launch_ownership.py` — Reject duplicate JSON keys in fixture permit snapshot admission and add revoked-issued missing/malformed snapshot regressions.
- `peach/supervisor.py` — Retain the pre-revocation permit state and validate revoked snapshot evidence during recovery observation.
- `CHANGELOG.md` — Record duplicate-key and revocation-origin fixes.
- `tests/test_launch_ownership.py` — Reject existing fixture permit snapshots during fixture issuance and add malformed, missing and mismatched snapshot regressions.
- `peach/supervisor.py` — Validate permit snapshot presence and contents by permit state during recovery observation, including consumed and revoked records.
- `CHANGELOG.md` — Record snapshot preservation and recovery-diagnostic validation.
- `tests/test_launch_ownership.py` — Snapshot fixture containment at permit issuance, recheck it before consumption and add a post-issuance cgroup-mismatch regression.
- `CHANGELOG.md` — Record the fixture admission permit-snapshot recheck.
- `peach/supervisor.py` — Remove fixture binding and permit APIs from production `Controller`; production permit issuance and reattachment now fail explicitly until independently qualified evidence exists.
- `tests/test_launch_ownership.py` — Move synthetic containment and permit setup to test-only helpers; assert that production controllers expose neither fixture binding nor fixture permit APIs.
- `tests/test_supervisor.py` — Move synthetic supervisor binding setup to test-only SQL fixtures.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Preserve owner decision and PBD-02/provider compatibility as open qualification gates.
- `CHANGELOG.md` — Record the independent review follow-up and the retained production blockers.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Record the same-UID threat model, exact IPC/detached-writer barriers, provider compatibility gates and not-qualified status from the independent security review.
- `peach/supervisor.py` — Persist and require complete exact unit, cgroup, host, boot and explicitly marked fixture-sandbox binding fields; production permit issuance and reattachment remain disabled and partial or mismatched evidence blocks fixture admission.
- `peach/launch_guard.py` — Reject explicitly marked fixture containment and retain the existing fail-closed production-launch denial; no production isolation boundary is claimed.
- `tests/test_launch_ownership.py` — Add exact-binding, mismatched-cgroup, rebind and replay regression coverage.
- `tests/test_supervisor.py` — Add exact synthetic containment binding to supervisor recovery fixtures.
- `CHANGELOG.md` — Record the security-review contract fixes and preserved production-launch blocker.
- `docs/IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md` — Propose an ordinary-user containment architecture and qualification gates, retaining the approved single-writer and recovery requirements and the existing Copilot sandbox decision.
- `CHANGELOG.md` — Record the proposed design correction; no production isolation or validation PASS is claimed.
- `peach/supervisor.py` — Add transactional recovery revocation for an unconsumed permit, bound to the recorded workspace, without requiring locks still held by a surviving guard or clearing the unresolved attempt. This does not implement guard termination, reattachment, or the protected broker.
- `tests/test_launch_ownership.py` — Exercise recovery revocation with a surviving guard, replayed revocation, a consumed permit, a competing admission, and an unrelated workspace.
- `CHANGELOG.md` — Record the recovery revocation work: 28 focused ownership tests passed; the full 268-test suite passed with two skips. Changed-file Ruff, compileall, and `git diff --check` passed. Production launching remains disabled.
- `CHANGELOG.md` — Correct the environment evidence: outside the sandbox, both systemd buses are reachable and the controlled user-scope probe passed, including a detached child and cancellation; the exact test unit subsequently reported `not-found/inactive/dead` and no remaining matching test processes were found. This same-UID probe does not establish the production security boundary. System unit management requires authentication, `sudo -n` requires a password, and no `newuidmap` or `newgidmap` was found. A single-UID user namespace can be created, but that alone does not provide a distinct host role identity.
- `peach/launch_guard.py` — Remove fixture-only process recording from the production guard; production launch remains disabled until an isolated broker and recovery protocol exist.
- `tests/test_launch_ownership.py` — Keep fixture process recording in the test guard and check that a denied production launch retains work and blocks a later controller.
- `tests/test_supervisor.py` — Keep synthetic process evidence in test code and cover missing or unreadable membership and uncertain unit state in the test-only scope probe.
- `CHANGELOG.md` — Record the additional fail-closed and fixture-boundary work. In the current sandbox, both systemd buses returned `Operation not permitted`, cgroup v2 was read-only, and `sudo -n -l` reported no-new-privileges; no production scope, broker, restart, V-06 product receipt, or V-07 trial was established by these checks.
- `CHANGELOG.md` — Record validation: 24 ownership tests passed, 12 supervisor tests ran with one systemd-host skip, and the full 264-test suite passed with two skips. Changed-file Ruff, compileall, and `git diff --check` passed; mocked scope tests and fixture cgroup files are not host containment evidence.

- `peach/supervisor.py` — Remove systemd scope start/cancel code from the production module; retain only durable ownership and process observation primitives. This closes the direct same-UID scope-launch route.
- `peach/launch_guard.py` — Remove the public synthetic fixture factory and arbitrary callback admission; non-fixture guards derive identity from the current process and reject mismatches.
- `tests/test_supervisor.py` — Move systemd user-scope startup, observation and cancellation into test-only host probe code.
- `tests/test_launch_ownership.py` — Move synthetic identities and arbitrary callback execution into a test-only guard subclass; verify production `LaunchGuard` exposes no callback admission API.
- `CHANGELOG.md` — Record removal of production bypass routes. Product launching remains disabled pending a distinct-identity system-service broker and durable exact-scope recovery.
- `peach/supervisor.py` — Normalize unreadable host/boot/proc identity evidence to `OwnershipError`.
- `tests/test_supervisor.py` — Add stop failure with verified unit removal, reset-failed failure, startup verification cleanup, and current-identity I/O failure regressions.
- `CHANGELOG.md` — Record IP-04B cleanup error coverage; production broker isolation and durable restart reattachment remain outstanding.

- `peach/supervisor.py` — Tighten scope cleanup and membership proof: validate exact unit names, stop the named unit after launch verification failures, require complete readable cgroup traversal, and verify systemd's active state and ControlGroup before accepting emptiness.
- `peach/launch_guard.py` — Fail closed before consuming a permit when production launch lacks a distinct-identity system service broker and durable scope recovery.
- `tests/test_launch_ownership.py` — Verify production scope launch is denied without consuming its permit when the isolation broker is unavailable.
- `tests/test_supervisor.py` — Exercise strict cgroup subtree enumeration and uncertain membership handling.
- `CHANGELOG.md` — Record IP-04B review repairs; same-UID user-bus isolation and restart recovery remain qualification blockers.
- `peach/supervisor.py` — Mark user-scope launch as a private host-probe primitive; require active scopes to report an exact ControlGroup and accept an absent scope only with systemd `not-found/inactive/dead` evidence and no stale cgroup directory.
- `peach/launch_guard.py` — Derive production guard identity from the current Linux process, reject caller-supplied mismatches, and restrict arbitrary callback admission to explicit fixture guards.
- `tests/test_launch_ownership.py` — Cover derived guard identity, fixture-only callback admission, and preservation of an unconsumed permit when production launch is unavailable.
- `tests/test_supervisor.py` — Use the private host-probe primitive for the real Ubuntu scope test.
- `CHANGELOG.md` — Record isolation-boundary follow-up; durable exact-scope restart attachment remains unimplemented and product launch remains disabled.

- `peach/supervisor.py` — Add read-only Linux process identity/recovery observations and a systemd user-scope controller that inspects cgroup descendants, cancels only its named scope, and fails closed when membership is uncertain.
- `peach/launch_guard.py` — Add permit-fenced launch into an explicitly named Ubuntu scope; the caller must isolate scope controls from the launched role.
- `tests/test_supervisor.py` — Exercise controlled child exit, PID/boot mismatch, detached cgroup membership, uncertain membership and unresolved ownership after registry reopen.
- `CHANGELOG.md` — Record IP-04B containment and recovery code; actual product qualification remains pending until the guard/control boundary and host restart evidence are established.

- `peach/supervisor.py` — Serialize controller mutations with close, retain workspace/common-Git locks through Guard handoff, release locks after the closed-state transition, and reject incompatible SQLite schemas; preserve full workspace verification and sibling-worktree coordination.
- `peach/launch_guard.py` — Retain controller lock handles for the Guard lifetime and verify workspace identity around permit admission, fixture action, and process recording.
- `tests/test_launch_ownership.py` — Cover controller lifecycle races, Guard lock retention, workspace replacement around admission/actions, release ordering, and stale SQLite schemas.
- `CHANGELOG.md` — Record the IP-04A review repairs and regression coverage.

- `peach/supervisor.py` — Add fixture-scoped durable launch intents, exclusive workspace ownership, identity bindings and one-shot permit issuance and fencing.
- `peach/launch_guard.py` — Register guard identities and serialize durable permit consumption against fencing for controlled fixture actions.
- `tests/test_launch_ownership.py` — Cover alias and duplicate-controller rejection, unresolved intents, stale permits, process identity, failed actions and admission/fencing races.
- `CHANGELOG.md` — Record the IP-04A fixture ownership implementation and tests.

- `docs/PROJECT_CONTEXT.md` — Record the independent no-findings IP-03C re-review, fixture-only V-09 limit, current test evidence and the IP-04A dependency awaiting authorization.
- `CHANGELOG.md` — Record the project-context update after the IP-03C review verdict.
- `peach/checks.py` — Require cumulative selection to match the confirmed plan's contiguous source-order prefix; verify a complete indexed fixture attempt set; issue results as sealed synthetic-fixture evidence; preserve typed plan-drift previews.
- `tests/test_candidate_checks.py` — Cover future steps and skipped predecessors, omitted failed attempts, historical receipts without a current run, fixture evidence separation, and typed drift previews.
- `CHANGELOG.md` — Record the independent-review fixes for the IP-03C integration boundary.
- `peach/checks.py` — Connect confirmed check contracts to explicit accepted-history and current-execution snapshot interfaces for controlled fixtures, verify the complete supplied cumulative receipt set, and keep product authorization unavailable.
- `tests/test_candidate_checks.py` — Exercise the fixture integration with independently captured dispatch bindings, prior regression, missing current evidence, equivalent source references, authority failures and conflicting bindings.
- `CHANGELOG.md` — Record the IP-03C fixture integration boundary and its evidence limitations.
- `peach/checks.py` — Added a bounded verifier for one observed receipt, including candidate, check, evaluation, environment, command, artifact and observed-outcome checks. Cumulative selection and acceptance-history authority remain unimplemented.
- `peach/checks.py` — Fail closed on product-qualified receipts without an IP-04 trust authority; require an exact receipt schema, canonical timestamps, strict field types, and exact canonical document comparison.
- `tests/test_candidate_checks.py` — Cover current receipts, binding mismatches, tampered evidence and schemas, spoofed product qualification, malformed timestamps and exit-code types, and failed, skipped, no-op and uncertain outcomes.
- `CHANGELOG.md` — Recorded the bounded IP-03C receipt verifier, follow-up hardening and the remaining cumulative-authority boundary.
- `peach/checks.py` — Reject duplicate JSON keys and non-standard constants, enforce exact output-manifest schemas, validate optional qualification digests and timestamp ordering, and normalize timestamp overflow.
- `tests/test_candidate_checks.py` — Cover duplicate JSON keys, non-standard constants, extra manifest fields, malformed qualification digests, reversed timestamps, and timestamp overflow.
- `CHANGELOG.md` — Recorded the receipt parser and manifest validation follow-up.
- `peach/checks.py` — Reject non-UTF-8 and BOM-prefixed receipt or output-manifest JSON and normalize excessive JSON nesting; add Owner-confirmed check-contract records bound to mapped plan sources and the confirmed plan revision. Accepted-step history and cumulative evaluation remain unimplemented.
- `tests/test_candidate_checks.py` — Cover UTF-16/32, BOM and deeply nested evidence, plus check-contract approval, exact source coverage, reload and missing-plan behavior.
- `CHANGELOG.md` — Recorded the parser review fixes and check-contract authority work.
- `peach/checks.py` — Require the authenticated check-contract confirmer to match the Owner recorded in the confirmed plan, including when reloading an approval.
- `tests/test_candidate_checks.py` — Cover Owner mismatches, forged confirmation records and safe reconfirmation after presentation-only plan changes.
- `CHANGELOG.md` — Recorded the check-contract Owner binding review fix.
- `peach/checks.py` — Add internal cumulative selection and receipt-set verification calculations with literal contract deduplication, retained source references and fail-closed handling of missing or failed receipts. These calculations do not authenticate accepted history or authorize acceptance.
- `tests/test_candidate_checks.py` — Exercise cumulative selection, equivalent references, missing and stale receipts, and a later passing check alongside an earlier failure using synthetic evidence.
- `CHANGELOG.md` — Recorded the cumulative calculation and fixture coverage; production acceptance history remains outstanding.

## 2026-12-05

- `peach/checks.py` — Added confirmed-check identity and result contracts, fresh test views materialized from sealed candidates, a minimal environment without inherited values, explicit supervisor dispatch and qualification gates, observed outcome classification, replay-blocking attempt markers, captured stdout/stderr/native evidence, and content-addressed check receipts. Product dispatch remains blocked until the qualified supervisor boundary is supplied.
- `tests/test_check_receipts.py` — Covered exact candidate/evaluation/check/attempt/environment bindings, separate output evidence, pass/fail/skipped/no-op/uncertain outcomes, timeouts and non-quiescent execution, restored candidate-input mutation, clean environment handling, attempt replay rejection, scratch-path isolation, and product qualification fail-closed behavior.
- `CHANGELOG.md` — Recorded the IP-03B check execution and receipt deliverables.
- `peach/checks.py` — Hardened IP-03B receipts with atomic attempt reservation; validation of stored qualification records through explicitly fixture-only verifiers; required native evidence and product process identity; explicit no-op handling; credential-path exclusion; declared-output manifests; executable fingerprint checks before and after dispatch; and cleanup-before-publication with uncertain outcomes on cleanup failure. Product qualification remains blocked pending the IP-04 production trust root.
- `tests/test_check_receipts.py` — Added regression coverage for atomic replay rejection, qualification record binding, missing native evidence, declared and undeclared outputs, credential scratch roots, output cleanup failures, and executable changes around dispatch.
- `CHANGELOG.md` — Recorded the IP-03B review repairs and qualification boundaries.
- `peach/checks.py` — Validate positive non-boolean process and process-group IDs and non-empty process-start identities at observation, classification, and receipt boundaries; require explicit credential paths to remain absolute and canonical at policy use.
- `tests/test_check_receipts.py` — Cover malformed process identities, canonical credential-path policy, and a successful receipt through a clearly synthetic accepting verifier fixture.
- `CHANGELOG.md` — Recorded the IP-03B review follow-up and retained the production verifier qualification boundary at IP-04/V-06.
- `peach/checks.py` — Mark qualification verifiers as fixture-only or production authority; allow only fixture-marked verifiers in disposable fixture mode, force those receipts to `product_qualified=False`, block all unregistered caller-supplied verifiers from product dispatch, and normalize verifier identity-access failures to `CheckSupervisorQualificationError`.
- `tests/test_check_receipts.py` — Verify accepting fixture verifiers cannot authorize product dispatch, accepted synthetic fixture receipts remain non-product, and verifier identity errors are normalized.
- `CHANGELOG.md` — Clarified that IP-03B has no registered production verifier and records the fixture-verifier boundary.
- `peach/candidate.py` — Added content-addressed candidate seals bound to a managed-worktree identity, exact caller-authorized input paths, approved base, Git index and review/test uses; coordinated with the common Git lock, protected registered worktrees and mount routes, enforced strict view contents, and quarantined drift found by paired observations.
- `tests/fixtures/candidate_seal_20261205/README.txt` — Added bilingual text input for sealed-candidate fixtures.
- `tests/fixtures/candidate_seal_20261205/src/calculation.py` — Added source input for sealed-candidate fixtures.
- `tests/fixtures/candidate_seal_20261205/assets/payload.bin` — Added binary bytes for exact sealed-file coverage.
- `tests/fixtures/candidate_seal_20261205/tools/run_fixture.sh` — Added an executable input to verify mode binding and reproduction.
- `tests/test_candidate_seal.py` — Covered identical authorized review/test bytes, scoped input isolation, source and index races/restoration, protected destinations and mount checks, strict `.git` rejection, tampered artifacts, unsafe paths, mode changes, wrong workspaces, blocked file types and deterministic seals.
- `CHANGELOG.md` — Recorded the IP-03A candidate-seal implementation and its fixtures and tests.
- `peach/candidate.py` — Rechecked workspace, index and manifest observations around blob/seal publication; quarantined post-publication drift; rechecked quarantine under lock; verified the returned destination inode and repeated protected-path and mount checks before return.
- `tests/test_candidate_seal.py` — Added regressions for drift during blob and seal publication, destination replacement, and quarantine markers arriving after preflight or during view verification.
- `CHANGELOG.md` — Recorded the IP-03A race-hardening changes and focused regressions.
- `peach/candidate.py` — Observe linked-worktree marker and HEAD metadata during source checks, reject selected nested Git metadata, gitlinks and unqualified attributes, recheck final quarantine, and report existing destinations as materialization errors.
- `tests/test_candidate_seal.py` — Cover restored marker and HEAD drift, final quarantine races, nested Git metadata, gitlinks, attributes, and existing or concurrently reserved destinations.
- `CHANGELOG.md` — Recorded the latest candidate review fixes and regressions.
- `peach/candidate.py` — Observe relevant Git policy files and metadata across source checks, reject quarantined reseals and incorrect blob sizes, recheck source and destination before returning a view, and normalize reservation errors.
- `tests/test_candidate_seal.py` — Cover restored policy drift, quarantined resealing, inconsistent blob sizes, late source and destination races, and replacement before destination open.
- `CHANGELOG.md` — Recorded the candidate policy and race review repairs.
- `peach/candidate.py` — Document isolated Git attribute sources and the caller's protected-view obligation; pair final source and pathname checks and make a held-descriptor pathname admission the final filesystem check.
- `tests/test_candidate_seal.py` — Verify that candidate Git commands disable configured external attributes and reject source or destination races after the second pathname check.
- `CHANGELOG.md` — Recorded the candidate final-admission and attribute-policy review follow-up.
- `peach/candidate.py` — Bracket two held-descriptor admission checks with source, policy and quarantine observations, detect restored source drift, and repeat destination protection checks before returning a view.
- `tests/test_candidate_seal.py` — Cover source, restored-source, quarantine and destination changes inside both held-descriptor admission checks.
- `tests/test_raw_log_expiry.py` — Tie raw publication and copy times to a dynamically chosen run end so the expiry test remains valid as the calendar advances.
- `CHANGELOG.md` — Recorded the candidate admission review repair and the raw-log expiry test clock fix.
- `peach/candidate.py` — Recheck candidate source and quarantine after post-loop pathname verification, repeat destination admission, and require an owner-controlled destination parent with trusted ancestors.
- `tests/test_candidate_seal.py` — Cover changes during the post-loop pathname check and reject writable destination parents and ancestors.
- `CHANGELOG.md` — Recorded the latest pathname admission and destination-parent review repairs.

- `peach/plan.py` — Align structural drift tokens by normalized source content and occurrence so repeated heading/list signatures identify the changed item; prevent sibling fan-out while preserving ancestor dependency impact.
- `tests/test_plan.py` — Cover repeated heading/list signatures, exact structural before/after evidence, downstream impact, and pinned-snapshot mismatch previews.
- `CHANGELOG.md` — Recorded repeated-structure alignment and preview coverage.
- `peach/plan.py` — Include structural Markdown changes in direct drift items and attach exact before/after source-line evidence to their mapped items.
- `tests/test_plan.py` — Require heading-level and list-marker drift previews to identify affected items and exact structural evidence.
- `CHANGELOG.md` — Recorded the structural drift preview follow-up.
- `peach/plan.py` — Closed IP-02B review findings by including heading levels and list syntax in safe-carry classification, pinning canonical absolute source paths and rechecking them on reload/refresh, propagating drift through parent and dependency lineage, emitting byte-exact linked evidence for all preview outcomes, and handling invalid Unicode explicitly.
- `tests/test_plan.py` — Added review regressions for heading/list structure, relative-path restart, nested-task downstream impact, exact deleted/unreadable evidence, duplicate IDs, and surrogate text.
- `tests/fixtures/plan_nested_dependency_20261205.md` — Added a nested task and execution-row dependency fixture for downstream impact previews.
- `CHANGELOG.md` — Recorded the IP-02B review repairs and regression coverage.
- `peach/plan.py` — Added Owner-confirmed, content-addressed plan records with exact source and mapping revisions; validate missing references, cycles, and source-order contradictions; reload and revalidate approvals after restart; preview changed, uncertain, partial, and deleted sources; carry the execution revision only when the complete parsed mapping is unchanged.
- `tests/test_plan.py` — Added IP-02B tests for confirmation persistence and restart, nested bilingual and tabular inputs, code fences, the dummy and actual PEACH plans, dispatch boundaries, missing/cyclic/ambiguous and out-of-order dependencies, stale proposals, and all drift classes with linked evidence.
- `tests/fixtures/plan_drift_base_20261205.md` — Added a two-row explicitly designated plan for formatting and drift previews.
- `tests/fixtures/plan_drift_substantive_20261205.md` — Added an acceptance-criterion change for substantive drift coverage.
- `tests/fixtures/plan_drift_uncertain_20261205.md` — Added a natural-language dependency that requires owner reconciliation.
- `tests/fixtures/plan_dependencies_cycle_20261205.md` — Added a two-row dependency cycle for confirmation rejection coverage.
- `tests/fixtures/plan_dependencies_missing_20261205.md` — Added a missing dependency target for confirmation rejection coverage.
- `CHANGELOG.md` — Recorded the IP-02B implementation, fixtures, and focused tests.
- `peach/plan.py` — Added source-ordered Markdown plan mapping with stable item IDs, UTF-8 source spans, explicit dependencies, checks, criteria, gates, and dispatchable-row selection. Preserved escaped table-cell source text, mapped standalone-step fields and dependency ranges, excluded gate IDs as task IDs, and surfaced malformed or ambiguous structures. Kept confirmation and drift handling out of IP-02A.
- `tests/test_plan_mapping.py` — Added coverage for nested bilingual lists, compact and escaped-pipe tables, ambiguous dependencies, gate-ID rejection, malformed tables and checkboxes, linked standalone fields, and the actual plan's milestone, execution-row, and standalone-step selection.
- `tests/fixtures/plan_mapping_nested_20261205.md` — Added nested bilingual list, criterion, check, human-gate, and fenced-context input for mapping tests.
- `tests/fixtures/plan_mapping_table_20261205.md` — Added explicitly designated execution rows with dependency, check, criterion, and owner-gate fields.
- `tests/fixtures/plan_mapping_ambiguous_20261205.md` — Added unsupported and missing dependency references plus a later unmarked table to verify dispatch declarations stay scoped.
- `CHANGELOG.md` — Recorded the IP-02A plan source-mapping implementation and fixtures.

## 2026-12-04

- `peach/artifacts.py` — Record managed-copy completion and rollback intent, recover interrupted rollback, and anchor standalone artifact roots through their parent descriptors.
- `peach/state.py` — Persist managed-copy rollback intent before sidecar recovery.
- `tests/test_raw_log_expiry.py` — Cover interrupted rollback sidecar writes and standalone artifact directory substitution during open.
- `tests/test_raw_log_expiry.py` — Cover interrupted reset of an already completed copy, followed by retry or expiry cleanup.
- `tests/test_raw_log_expiry.py` — Cover standalone copy recovery after an interrupted rollback sidecar write.
- `CHANGELOG.md` — Recorded the latest IP-01C repair.
- `peach/artifacts.py` — Verify managed-copy destination identity through completion, reject pre-expiry cleanup evidence and mismatched copy cleanup fields, and open private control roots through their parent descriptors.
- `peach/state.py` — Anchor control-directory initialization to a validated parent-relative descriptor.
- `tests/test_raw_log_expiry.py` — Cover destination substitution after final verification, pre-expiry cleanup timestamps, and mismatched copy cleanup fields.
- `tests/test_raw_log_expiry.py` — Cover destination substitution immediately after SQLite completion and pending rollback.
- `tests/test_state_store.py` — Cover control-directory replacement between inspection and open.
- `CHANGELOG.md` — Recorded the latest IP-01C review repairs.
- `peach/artifacts.py` — Preserve pending cleanup timestamps, reject mismatched sidecar cleanup times, reconcile removed copy paths, close copy descriptors on wrapping failures, and recheck copy publication before completion.
- `peach/artifacts.py` — Allow expired pending publication intent to be reconciled and remove its staging bytes without synthesizing SQLite raw evidence.
- `peach/artifacts.py` — Reject raw publication timestamps after the durable run end during access and cleanup.
- `peach/state.py` — Open the artifact directory relative to the retained control-directory descriptor.
- `tests/test_raw_log_expiry.py` — Extend interrupted cleanup replay and cover a removed copy that remains on disk.
- `tests/test_raw_log_expiry.py` — Cover cleanup of interrupted pending raw publication without a SQLite raw record.
- `tests/test_raw_log_expiry.py` — Cover expired pending raw publication after SQLite registration has committed.
- `tests/test_raw_log_expiry.py` — Use publication times preceding simulated end times and cover post-end publication evidence.
- `tests/test_raw_log_expiry.py` — Cover substitution after initial managed-copy verification.
- `tests/test_raw_log_expiry.py` — Check copy staging and existing-file descriptors close on fdopen failures.
- `tests/test_raw_log_expiry.py` — Reject stale sidecar cleanup timestamps without deletion or normalization.
- `tests/test_state_store.py` — Cover control-directory replacement during store initialization.
- `tests/test_state_store.py` — Exercise the anchored VFS with an actual mismatched file descriptor.
- `CHANGELOG.md` — Recorded the current review-finding repairs and regression coverage.
- `peach/artifacts.py` — Allow replay when a completed copy's parent directory has already been removed.
- `tests/test_raw_log_expiry.py` — Cover repeated cleanup after removal of an empty copy directory.
- `CHANGELOG.md` — Recorded cleanup replay follow-up.
- `peach/artifacts.py` — Replay staging cleanup for raw artifacts and copies already marked removed, preserving completed audit records.
- `tests/test_raw_log_expiry.py` — Cover staging remnants after completed cleanup and idempotent replay.
- `CHANGELOG.md` — Recorded completed-cleanup staging recovery.
- `peach/state.py` — Qualify the loaded unix VFS with matching and mismatched inode opens instead of limiting SQLite to specific version numbers.
- `tests/test_state_store.py` — Verify that VFS qualification rejects a mocked acceptance of mismatched inode evidence.
- `CHANGELOG.md` — Recorded runtime SQLite VFS qualification.
- `peach/state.py` — Permit the SQLite 3.45.1 unix VFS after exercising its opened-file layout and recovery tests on the Ubuntu system interpreter.
- `CHANGELOG.md` — Recorded SQLite compatibility validation.
- `peach/state.py` — Verify the SQLite unix VFS database descriptor against the pinned inode before accepting each open; fail closed on unsupported SQLite VFS versions.
- `tests/test_state_store.py` — Cover temporary regular-file substitution during SQLite open.
- `tests/test_state_store.py` — Check that a journal symlink cannot modify an external file.
- `CHANGELOG.md` — Recorded the SQLite opened-inode verification follow-up.
- `peach/state.py` — Preserve descriptor-relative SQLite database and journal paths with a no-follow VFS and validate the database identity on each connection.
- `tests/test_state_store.py` — Exercise symlink substitution during SQLite open and journal placement after directory replacement.
- `CHANGELOG.md` — Recorded descriptor-relative SQLite VFS hardening.
- `tests/test_raw_log_expiry.py` — Cover direct lifecycle transition replay after a failed sidecar mirror write.
- `tests/test_raw_log_expiry.py` — Cover rejection of sidecar copy publication ahead of SQLite.
- `CHANGELOG.md` — Recorded direct transition recovery coverage.
- `peach/artifacts.py` — Reconcile legacy anonymous copy staging when every copy in the directory belongs to an expired run; retain ambiguous staging when protected copies share the directory.
- `tests/test_raw_log_expiry.py` — Cover legacy staging cleanup and protection of shared active-copy directories.
- `CHANGELOG.md` — Recorded legacy staging reconciliation.
- `peach/state.py` — Revalidate the database identity using no-follow descriptors before opening SQLite connections.
- `tests/test_state_store.py` — Cover replacement of an initialized database by a symlink.
- `CHANGELOG.md` — Recorded the database connection hardening follow-up.
- `peach/artifacts.py` — Remove private incomplete raw staging files for expired digests during cleanup.
- `tests/test_raw_log_expiry.py` — Cover removal of incomplete raw staging bytes after expiry.
- `peach/artifacts.py` — Associate new copy staging entries with their copy IDs and remove them during expiry cleanup.
- `tests/test_raw_log_expiry.py` — Cover expiry cleanup of attributed copy staging bytes.
- `peach/artifacts.py` — Block cleanup when legacy anonymous copy staging entries require reconciliation.
- `tests/test_raw_log_expiry.py` — Cover fail-closed cleanup for legacy copy staging entries.
- `CHANGELOG.md` — Recorded the raw staging cleanup follow-up.
- `peach/artifacts.py` — Reject sidecar cleanup or copy publication states ahead of SQLite, validate pending standalone raw records, and close duplicated descriptors when file wrapping fails.
- `tests/test_raw_log_expiry.py` — Added regressions for sidecar-ahead cleanup, malformed pending standalone evidence, and descriptor wrapping failures.
- `CHANGELOG.md` — Recorded the partial IP-01C review repair.
- `peach/artifacts.py` — Reconcile interrupted publication hard links, reject multiply linked raw reads, and read the registry through a no-follow descriptor.
- `peach/artifacts.py` — Reconcile raw and managed-copy timestamps, cleanup state, and IDs across SQLite and sidecar evidence; preserve copy creation times on retry.
- `peach/artifacts.py` — Reject managed-copy paths that cross mount identities, malformed standalone lifecycle fields, nonterminal ended states, and cleanup evidence inconsistent with run state.
- `peach/state.py` — Require terminal stages for run-end transitions and validate managed-copy publication status and retry metadata.
- `tests/test_raw_log_expiry.py` — Added regressions for hard-link interruption, registry path swaps, metadata replay, attempt-less evidence, lifecycle stages, and mount crossing.
- `tests/test_state_store.py` — Updated the unsupported-schema regression fixture to use schema version 3.
- `peach/artifacts.py` — Require a durable lifecycle before raw publication, reject new raw evidence for ended runs, and use a pending registration marker to recover safely after SQLite/sidecar write interruptions.
- `peach/state.py` — Reconcile the lifecycle sidecar from committed SQLite state before lifecycle transitions and idempotent end/resume retries.
- `tests/test_raw_log_expiry.py` — Added exact retention-boundary, ended-publication, unknown-run, registration-retry, and lifecycle-mirror recovery regressions.
- `peach/artifacts.py` — Anchor registry, digest, managed-copy and cleanup operations to the opened artifact-root descriptor; reject future replay timestamps and validate standalone raw metadata before cleanup; verify managed-copy bytes and file metadata after publication.
- `tests/test_raw_log_expiry.py` — Added regressions for missing standalone cleanup metadata, future SQLite/sidecar cleanup evidence, live root-path substitution, and managed-copy destination substitution after publication.
- `CHANGELOG.md` — Recorded the IP-01C repair and regression-test follow-up.
- `CHANGELOG.md` — Recorded the IP-01C repair follow-up.
- `CHANGELOG.md` — Recorded the artifact-root, cleanup-metadata, and post-publication verification follow-up.

## 2026-12-03

- `peach/state.py` — Added durable run end/resume lifecycle fields, raw-log evidence registration, schema-v1 replay migration, and 30-day cleanup coordination.
- `peach/state.py` — Made ended runs terminal, blocked contradictory lifecycle transitions, and preserved end timestamps across completed transitions.
- `peach/artifacts.py` — Added raw-log publication, active/resumable and post-end access enforcement, private managed copies, and replay-safe interruption cleanup.
- `peach/artifacts.py` — Rejects date-only or naive end timestamps, validates contradictory lifecycle flags, reconciles stale attempt evidence, and performs no-follow managed-copy cleanup.
- `peach/state.py` — Rejects terminal-stage lifecycle contradictions and serializes lifecycle transitions with copy publication and cleanup.
- `peach/artifacts.py` — Made standalone lifecycle setters terminal and immutable, reconciled SQLite and sidecar raw evidence strictly, preserved retry attempt metadata, and serialized copy/cleanup operations.
- `peach/state.py` — Migrated v1 terminal runs from stage and terminal audit history, preserving valid end times or blocking uncertain terminal runs.
- `peach/artifacts.py` — Enforced stage/flag consistency, exact attempt-ID reconciliation, and single-owner managed-parent descriptor cleanup.
- `peach/state.py` — Made v1 terminal migration irreversible across later pause events and authoritative on the newest terminal event; rejected future end timestamps at recording and migration.
- `peach/artifacts.py` — Added strict sidecar digest reconciliation and unlock-safe lock-descriptor closure.
- `peach/state.py` — Initialized migration terminal-event evidence before audit lookup and migrates terminal stages without audit rows as ended/non-resumable with unknown end time.
- `peach/artifacts.py` — Reconciled sidecar managed-copy IDs against lookup keys and SQLite copy records.
- `peach/artifacts.py` — Serialized raw publication and registration with cleanup/lifecycle locks, rejecting expired publication and preventing cleanup from accepting future caller clocks.
- `tests/test_raw_log_expiry.py` — Added active/resumable, expiry, invalid-end-time, interruption retry, audit-retention, stale-evidence, repeated-operation, and primary-workspace regression coverage.
- `tests/test_raw_log_expiry.py` — Added review regressions for terminal resumes, contradictory flags, strict timestamps, parent-symlink replacement, and partial copy/raw unlink retries.
- `tests/test_raw_log_expiry.py` — Added second-round regressions for terminal stages, standalone lifecycle immutability, missing SQLite evidence, retry metadata, copy/end/cleanup races, and partial-cleanup audit history.
- `tests/test_raw_log_expiry.py` — Added cleanup/publication race and future cleanup clock regressions.
- `tests/test_state_store.py` — Updated the unsupported-schema fixture to reserve the new lifecycle schema version.
- `CHANGELOG.md` — Recorded the IP-01C raw-log lifecycle implementation and directly related test updates.

- `peach/workspace.py` — Bound bootstrap imports to sealed owner approvals, revalidated index and attribute state during exact-result recovery, and rejected file mode or metadata drift.
- `tests/test_state_workspace.py` — Added approval-seal, exact-result recovery, executable-mode, `.gitattributes`, synthetic mountinfo, linked-worktree-source, and optional bind-mount regression coverage.
- `CHANGELOG.md` — Recorded the IP-01B independent review fixes and review-finding closures.

- `AGENTS.md` — Clarified the requirement for detailed, understandable docstrings and comments.
- `CHANGELOG.md` — Recorded the project comment guidance update.

- `peach/state.py` — Expanded class, method and transaction comments to explain state versions, auditing and recovery.
- `peach/artifacts.py` — Explained private storage, digest checks, staging and atomic publication in docstrings and comments.
- `CHANGELOG.md` — Recorded the IP-01A code explanation updates.

- `pyproject.toml` — Added Python package metadata and a setuptools build for PEACH with no runtime dependencies.
- `peach/state.py` — Added versioned SQLite workflow state and atomic audit events with duplicate-command and stale-state checks.
- `peach/artifacts.py` — Added private SHA-256 artifact storage with atomic publication, verified reads, and safe retries after interruption.
- `tests/test_state_store.py` — Added SQLite rollback and reopen checks, artifact interruption and retry checks, and privacy and digest validation checks.
- `CHANGELOG.md` — Recorded the IP-01A storage foundation and its tests.

- `docs/IMPLEMENTATION_PLAN_INDEPENDENT_REVIEW_20261203.md` — Independently reviewed the implementation-plan snapshot, execution slices, dependency graph, bootstrap and self-hosting cutoffs, promotion recovery, qualification gates, and owner-confirmation readiness.
- `CHANGELOG.md` — Recorded the independent implementation-plan review and its changelog entry.

- `docs/IMPLEMENTATION_PLAN_20261203.md` — Divided larger milestones into bounded execution steps for individual GPT-6 Luna sessions. Specified the input brief, cumulative checks, and evidence handoff for each slice.
- `CHANGELOG.md` — Recorded the implementation plan's session-sized breakdown.

- `docs/IMPLEMENTATION_PLAN_20261203.md` — Set the qualified bootstrap cutoff, the first supervised self-hosted step, and PEACH execution through final acceptance. Defined runner promotion, recovery, and the independent review handoff.
- `CHANGELOG.md` — Recorded the implementation plan.

- `docs/PROJECT_CONTEXT.md` — Recorded the owner's requirement for exact self-hosting step boundaries and a planning handoff covering entry evidence, continued self-iteration and runner promotion/recovery.
- `CHANGELOG.md` — Recorded the self-iteration planning clarification.

- `docs/PROJECT_CONTEXT.md` — Recorded the verified design-review PASS, planning readiness, finding dispositions and next planning handoff.
- `CHANGELOG.md` — Recorded the post-design-review context update.

- `docs/SYSTEM_DESIGN_INDEPENDENT_REVIEW_20261203.md` — Independently reviewed the A-03 system design, baseline persistence, staged gates, recovery contracts and implementation-planning readiness.
- `CHANGELOG.md` — Recorded the independent system-design review and its changelog entry.
- `docs/SYSTEM_DESIGN_20261203.md` — Designed the A-03 baseline workflow, evidence and recovery contracts, qualification gates, and independent review handoff.
- `docs/PROJECT_CONTEXT.md` — Recorded the design draft, open qualification obligations and next independent review.
- `CHANGELOG.md` — Recorded the system design and context update.

- `docs/FEASIBILITY_REVIEW.md` — Corrected the IR-01 acceptance wording and clarified the RR-01 raw-log history boundary while retaining pending history decisions.
- `README.md` — Corrected the requirements link and added Agent Arena to the research references for RIR-03.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the documentary corrections and retained B-03 and DC-01 for owner decision.
- `docs/PROJECT_CONTEXT.md` — Updated the handover to reflect the IR-01 and RR-01 wording corrections.
- `CHANGELOG.md` — Recorded the IR-01, RR-01 and RIR-03 corrections.
- `docs/PROJECT_REQUIREMENTS.md` — Persisted the approved, unchanged requirements blob in commit `3aa40f4` for PBD-01.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the PBD-01 baseline commit and pending independent verification.
- `docs/PROJECT_CONTEXT.md` — Recorded the PBD-01 baseline commit and pending independent verification.
- `CHANGELOG.md` — Recorded the baseline persistence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the independent blocker-closure verdict and the remaining PBD-01 and PBD-02 obligations.
- `docs/PROJECT_CONTEXT.md` — Updated the handover for V-05 PASS, independent design readiness, and the outstanding findings.
- `CHANGELOG.md` — Recorded the readiness and context updates.
- `docs/PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md` — Added the independent pre-design blocker closure review with PASS evidence verdict and READY FOR SYSTEM DESIGN readiness verdict.
- `CHANGELOG.md` — Recorded the 20261203 independent blocker closure review.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Closed V-05 as PASS after trusted-folder initial/resume probes confirmed native-sandbox protection with maximum enabled tools.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Marked V-05 PASS and removed it from the system-design blocker list.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded all pre-design technical gates as passed and queued independent readiness reassessment.
- `docs/HUMAN_DECISIONS.md` — Recorded the native-sandbox-first decision and updated the design-gate evidence.
- `CHANGELOG.md` — Recorded V-05 closure and the independent readiness reassessment handoff.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added actual-repository Copilot native-sandbox evidence, project-policy scope, and initial/resume results.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Recorded the Owner's native-sandbox-first decision, user-level policy requirement, and remaining production-role evidence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-05 with the validated native boundary and remaining user-level policy lifecycle checks.
- `docs/HUMAN_DECISIONS.md` — Recorded the Owner's native-sandbox-first path decision with outer Bubblewrap as fallback.
- `CHANGELOG.md` — Recorded the V-05 native-sandbox repository-path probe.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the selected outer Bubblewrap path's nested namespace failure and the unverified Copilot login-state boundary for outer-only runs.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 with the isolation-path decision now required.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the V-05 blocker to require an Owner-selected viable isolation path before production-role checks.
- `CHANGELOG.md` — Recorded the V-05 outer Bubblewrap combination finding.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added Copilot sandbox resume evidence and an actual-repository startup check; clarified the remaining saved-trust and production-launcher gap.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 for native sandbox resume evidence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the remaining V-05 production-launcher blocker.
- `CHANGELOG.md` — Recorded the V-05 resume and actual-repository checks.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded successful native Copilot sandbox checks for protected paths, subprocesses, scratch writes, and file-edit denials; documented remaining production-role evidence.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 with the native sandbox results and remaining role-specific checks.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-05 evidence and remaining blockers after the native sandbox test.
- `CHANGELOG.md` — Recorded the V-05 native sandbox verification.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Completed V-06 with a persistent Ubuntu guest reboot/power-cycle probe and documented its remaining scope limits.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Marked V-06 PASS with links to the process and guest-reboot evidence.
- `docs/SYSTEM_DESIGN_READINESS.md` — Resolved V-06 and recorded V-05 as the remaining pre-design technical blocker.
- `CHANGELOG.md` — Recorded V-06 completion.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the installed QEMU/libvirt versions and the remaining KVM device and privilege blocker for V-06.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the V-06 environment prerequisite.
- `CHANGELOG.md` — Recorded the post-installation V-06 check.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the V-06 probe rerun and the absence of local disposable VM capability for a real reboot test.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-06 with the rerun and its disposable host requirement.
- `docs/SYSTEM_DESIGN_READINESS.md` — Documented the remaining V-06 environment blocker.
- `CHANGELOG.md` — Recorded the V-06 continuation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added the Copilot Bash write-denial test under the external read-only Bubblewrap boundary and documented the native shell runner limitation.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 to include the Bash probe.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the V-05 remaining evidence.
- `CHANGELOG.md` — Recorded the Bash boundary test.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Added the live Copilot Reviewer file-tool test, protected-path denials, allowed scratch write, and unavailable shell runner evidence.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-05 with the live tool test status and shell runner limitation.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-05 partial resolution and remaining boundary checks.
- `CHANGELOG.md` — Recorded the live V-05 test.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the authenticated Copilot model, reasoning setting, subscription preflight, and successful synthetic request.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated V-01 to PASS.
- `docs/SYSTEM_DESIGN_READINESS.md` — Closed V-01 and retained the other design gates.
- `docs/HUMAN_DECISIONS.md` — Updated the status of the authorized V-01 requests.
- `CHANGELOG.md` — Recorded the Copilot validation.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the Copilot authentication preflight retry after the owner's login.
- `CHANGELOG.md` — Recorded the Copilot preflight retry.
- `docs/HUMAN_DECISIONS.md` — Recorded the owner's confirmation of the Copilot validation model.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the Copilot ACP authentication preflight and its isolation limitation.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated the V-01 validation status.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated the remaining V-01 blocker.
- `CHANGELOG.md` — Recorded the Copilot validation update.
- `docs/HUMAN_DECISIONS.md` — Recorded the model condition for the authorized V-01 sample.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded the completed Codex GPT-6 Luna subscription test and remaining Copilot evidence.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated the V-01 execution status.
- `docs/SYSTEM_DESIGN_READINESS.md` — Updated V-01 to partially resolved.
- `CHANGELOG.md` — Recorded the V-01 Codex validation updates.
- `docs/HUMAN_DECISIONS.md` — Recorded the owner's A-03 approval of the complete, hash-pinned requirements baseline.
- `docs/REQUIREMENTS_CHANGE_LOG.md` — Recorded the approved baseline and the trigger for the remaining A-02 decision.
- `docs/SYSTEM_DESIGN_READINESS.md` — Closed A-03 and recorded the three open pre-design validation gates.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Updated the requirements approval status and remaining actions.
- `CHANGELOG.md` — Recorded the A-03 approval updates.
- `docs/TECHNICAL_VALIDATION_RESULTS.md` — Recorded pre-design results for V-01, V-05, and V-06, including authorization boundaries, observed results, and reproducible probes. Used the exact filename requested.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Updated the status and evidence links for the three pre-design validations.
- `docs/SYSTEM_DESIGN_READINESS.md` — Recorded the four unresolved pre-design blockers, their closure criteria, and the effect of the candidate requirements on the stale IR-01 wording.
- `CHANGELOG.md` — Recorded the pre-design validation and readiness updates.
- `AGENTS.md` — Added a rule to include a `YYYYMMDD` creation date in each new documentation filename.
- `CHANGELOG.md` — Recorded the documentation filename rule.
- `docs/FEASIBILITY_INDEPENDENT_REVIEW.md` — Added the independent audit of the technical feasibility review: requirement traceability, claim verification, harness/classification corrections, reliability, human-in-the-loop, security, reference-project research, risk, MVP, validation, and independent verdicts. The filename follows an explicit task instruction and therefore omits the `YYYYMMDD` suffix required by `AGENTS.md`.
- `CHANGELOG.md` — Recorded the independent feasibility audit.
- `docs/FEASIBILITY_REVIEW.md` — Revised the feasibility assessment after independent audit. Restored baseline acceptance and release requirements, incorporated verified harness evidence, and clarified isolation, regression, recovery and validation gates.
- `docs/FEASIBILITY_FINDINGS_RESOLUTION.md` — Recorded dispositions and remaining gates for IR-01 through IR-18. Used the exact filename requested for this deliverable.
- `docs/FEASIBILITY_INDEPENDENT_REVIEW.md` — Appended Round 2: independent re-review of the revised assessment and resolution record, with per-finding verification (17 CLOSED, IR-01 PARTIALLY CLOSED), disputed/deferred assessment, regression checks (RR-01), outstanding validation gates, human decisions, and updated quality and project verdicts.
- `CHANGELOG.md` — Recorded the Round 2 re-review.
- `CHANGELOG.md` — Recorded the feasibility revision and finding resolutions.
- `docs/FEASIBILITY_REVIEW.md` — Recorded 14 owner decisions on step acceptance, release scope, provider use, logging, recovery and worktree defaults. Distinguished confirmed policies from pending qualification and spending authorization.
- `docs/FEASIBILITY_FINDINGS_RESOLUTION.md` — Updated affected audit dispositions and remaining validation gates after the owner decisions.
- `CHANGELOG.md` — Recorded the owner decisions and audit disposition updates.
- `docs/HUMAN_DECISIONS.md` — Consolidated confirmed and pending decisions, proposed requirement refinements, and validation and readiness gates from the Round 2 feasibility review. Used the exact filename requested for the decision register.
- `CHANGELOG.md` — Recorded the human decision register.
- `docs/HUMAN_DECISIONS.md` — Recorded the A-01 choice to use the current local accounts for a paid qualification, with the combined spending cap and currency pending.
- `CHANGELOG.md` — Recorded the A-01 decision update.
- `docs/HUMAN_DECISIONS.md` — Recorded the owner's subscription clarification and the subscription-only authorization for A-01. Updated billing preflight evidence and kept V-01 pending.
- `CHANGELOG.md` — Recorded the A-01 subscription clarification.
- `docs/PROJECT_REQUIREMENTS.md` — Incorporated confirmed owner decisions, clarified step acceptance and recovery, and recorded MVP, 1.0 and deferred scope.
- `docs/REQUIREMENTS_CHANGE_LOG.md` — Recorded original and revised requirements, approved decision mappings, and proposals still pending. Used the exact filename requested.
- `docs/TECHNICAL_VALIDATION_PLAN.md` — Consolidated pending capability checks, minimum evidence and readiness gates. Used the exact filename requested.
- `docs/SYSTEM_DESIGN_READINESS.md` — Assessed Round 2 conditions and remaining design blockers. Used the exact filename requested.
- `CHANGELOG.md` — Recorded the requirements refinement and readiness documents.

## 2026-12-02

- `.gitignore` — Added common Python ignores for caches, virtual environments, build artifacts, and editor files.
- `README.md` — Created as an empty placeholder.
- `AGENTS.md` — Added concise Python project guidance and the changelog maintenance rule.
- `CHANGELOG.md` — Created this per-file change history.
- `README.md` — Updated the license section to MIT and corrected the requirements document link.
- `CHANGELOG.md` — Recorded the README review changes.
- `docs/FEASIBILITY_REVIEW.md` — Added the independent PEACH feasibility review, harness evidence, and conditions for proceeding to system design.
- `CHANGELOG.md` — Recorded the feasibility review.
- `docs/FEASIBILITY_REVIEW.md` — Updated first-version scope to qualify Codex, GitHub Copilot CLI, and Pi; require immediate error reporting and human-directed retries or harness switching; added profile, failure-handling, and state-preservation validation criteria.
- `CHANGELOG.md` — Recorded the first-version scope decision.
- `docs/FEASIBILITY_REVIEW.md` — Clarified that first-version harness CLIs run sequentially; narrowed concurrency concerns to duplicate PEACH workflows, lingering child processes, outside workspace edits, and deferred parallel projects.
- `CHANGELOG.md` — Recorded the sequential execution clarification.
- `docs/FEASIBILITY_REVIEW.md` — Tightened PASS to require zero findings at every severity and passing evidence for all required tests; a clean PASS completes the step. Added a per-step commit/push choice with separate Git-operation status and validation criteria.
- `CHANGELOG.md` — Recorded the review acceptance and Git workflow decision.
- `docs/FEASIBILITY_REVIEW.md` — Prioritized an early self-hosting vertical slice: run one step of PEACH's own confirmed plan in an isolated repository worktree, recover across restart, and exercise the manual error and Git flows before deferred product surfaces.
- `CHANGELOG.md` — Recorded the self-hosting milestone decision.
- `docs/FEASIBILITY_REVIEW.md` — Explicitly deferred quota/credit monitoring and usage reporting so these are not prerequisites for the first self-hosting loop.
- `CHANGELOG.md` — Recorded the quota-reporting scope decision.
- `tests/fixtures/closed_loop_dummy_project/README.md` — Added setup and test instructions for an isolated, dependency-free PEACH end-to-end target.
- `tests/fixtures/closed_loop_dummy_project/PLAN.md` — Added a two-step cents calculator plan with explicit acceptance and test commands.
- `tests/fixtures/closed_loop_dummy_project/mini_budget.py` — Added the intentionally incomplete starter module for the dummy project.
- `tests/fixtures/closed_loop_dummy_project/tests/test_calculator.py` — Added standard-library unit tests for the first planned step.
- `tests/fixtures/closed_loop_dummy_project/tests/test_cli.py` — Added standard-library CLI acceptance tests for the second planned step.
- `tests/fixtures/closed_loop_dummy_project/E2E_SCENARIOS.md` — Added reproducible procedures for clean completion, minor-finding repair, restart, manual switch, and Git safety scenarios.
- `docs/FEASIBILITY_REVIEW.md` — Added the dummy project as the first end-to-end target and moved self-hosting PEACH to the following milestone.
- `CHANGELOG.md` — Recorded the dummy-project fixture and validation sequence.
