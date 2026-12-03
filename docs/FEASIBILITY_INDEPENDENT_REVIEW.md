# PEACH — Independent Audit of the Technical Feasibility Review

**Review type:** Independent, adversarial audit of `docs/FEASIBILITY_REVIEW.md`
**Reviewed baseline:** `docs/PROJECT_REQUIREMENTS.md`, Git blob `2dada6c7fde720d0c09e5a8e4c1fc167722b868b` (verified with `git hash-object`)
**Audit date:** 3 December 2026 (Australia/Melbourne)
**Audited report snapshot:** `docs/FEASIBILITY_REVIEW.md` at commit `a236558`
**Auditor stance:** independent of the original reviewer; conclusions are not inherited

> This document audits the **quality and reliability of the feasibility assessment**. It does not design PEACH, does not implement it, and does not restate the reviewer's reasoning as fact. Where the original report is correct it is marked correct; where it is not, the contradiction is demonstrated with primary evidence.
>
> No paid model calls, authenticated agent turns, installations, credential changes, destructive commands, or third-party source execution were performed. Repository files other than this report and `CHANGELOG.md` were not modified.

---

## 1. Executive Summary

The feasibility review is materially better than a typical AI-produced feasibility report. Its strongest properties survived independent testing:

- Every requirement section appears in the traceability matrix, and the cited requirement line ranges resolve to the correct content.
- All 34 cited source paths in seven reference repositories exist at the pinned commit SHAs, and all seven licence claims are correct.
- The local harness observations are reproducible. The Pi RPC probe was independently reproduced with the same shape of result.
- Version claims were accurate at the stated verification date (Codex `rust-v0.173.0`, Pi `1.7.0`, Claude Code `v2.1.334`, OpenCode `v2.4.3` with GitHub "Latest" deliberately on `v1.19.6`).
- The report correctly separates workflow-execution guarantees from software-correctness guarantees, and it does not claim that an automated PASS proves defect-free code.

The review nevertheless contains defects that matter for the next phase:

1. **It silently rewrites a core requirement.** Requirements §9 makes Human Override a native, auditable feature, and §17 permits completion either by passed review *or* by recorded override, and by resolving *blocking* findings *or* by explicit exemption. The review's PASS policy (C-03/C-11) forbids overrides and exemptions from bypassing a zero-finding review, and its §17 matrix row describes the stricter rule as if it were the requirement. This is a requirement-authority error, not a technical finding.
2. **It defers mandated capabilities without a requirement-change record.** Five harnesses are required by §3; the report defers two of them with no release gate. Automatic fallback and retry are required by §10/§16; the report's C-08 removes them, but the traceability matrix still presents the section as merely "HIGH" rather than as a changed requirement.
3. **It omits a regression gate between accepted steps.** Nothing in the report requires previously accepted steps' tests to be re-run before a later step is marked complete or committed. This is a genuine integrity gap in the proposed workflow, and it is exactly the class of defect the report elsewhere claims to control.
4. **The reviewer read-only boundary analysis omits inherited harness permission state** (saved approvals, trusted project configuration, persisted trust files), which are the most likely real-world bypass paths on the machines this project targets.
5. **Several classifications are more pessimistic than the evidence**: the Copilot profile (`mai-code-2-flash`, effort `max`) and the Pi GLM backup are already evidenced on the target machine. The report instead left both as human-blocking unknowns.
6. **One capability claim is overstated and internally inconsistent**: "arbitrary live TUI attachment is NOT FEASIBLE across all harnesses" is contradicted by documented attach/background-session features and by the report's own §12 text.

None of these findings overturn PEACH's technical feasibility. They do mean the feasibility report, as written, is not yet a safe authority for requirement refinement or system design.

### Verdicts at a glance

| Question | Verdict |
| --- | --- |
| A. Is the feasibility review of acceptable quality? | **FAIL** — material but localized defects requiring correction before re-review |
| B. Is PEACH technically feasible under stated constraints? | **GO WITH CONDITIONS** — conditions differ from the original report |

---

## 2. Independent Review Verdict

**A. Feasibility Review Quality Verdict: FAIL.**

The report is evidence-driven and unusually well sourced, but it contains one requirement-authority defect (IR-01), two requirement-scope deferrals not recorded as requirement changes (IR-02, IR-03), one material omission in workflow integrity (IR-04), one material omission in the security boundary (IR-05), and a set of classification/accuracy corrections. Under the definition supplied for this audit ("material inaccuracies, omissions, unsupported conclusions, or insufficiently addressed risks require correction"), that is a FAIL.

This is not a verdict that the report is careless. It is a verdict that it is **not yet authoritative** for requirements or design.

**B. Independent Project Feasibility Verdict: GO WITH CONDITIONS.**

PEACH's defining workflow — confirmed plan, per-step implementation, independent review, fix/re-review, human gate, handover, fresh session — is achievable with the three locally verified harness CLI surfaces, provided the conditions in §19 are met. The project is feasible as a local, single-operator orchestrator. It is **not** feasible as a universal "any account, any harness, any Markdown, unattended" product, and the report is right to say so.

---

## 3. Review Methodology and Evidence Sources

### 3.1 Method

1. Read `README.md`, `docs/PROJECT_REQUIREMENTS.md` and `docs/FEASIBILITY_REVIEW.md` in full.
2. Pinned the requirements document by Git blob hash and independently enumerated its sections and line ranges.
3. Re-derived the traceability matrix from the requirements text rather than from the report's summary.
4. Ran non-destructive local capability probes against the installed harnesses (version, help surface, local model catalogues, local session metadata aggregation, one control-only RPC probe with no prompt).
5. Verified the review's web claims against primary sources: GitHub release APIs, official documentation pages, and pinned source files.
6. Attempted to falsify each material classification rather than confirm it.

### 3.2 Local environment and versions observed

| Component | Observed value | Method |
| --- | --- | --- |
| OS | Ubuntu 24.04.5 LTS, kernel `7.0.0-44-generic`, x86_64 | `uname`, `lsb_release` |
| System date | 2026-12-03 AEDT | `date` |
| Codex CLI | `codex-cli 0.172.0` (standalone musl build) | `codex --version`, `codex --help`, `codex exec --help`, `codex exec resume --help`, `codex app-server --help`, `codex login --help` |
| Codex local config | `model = "gpt-6-luna"`, `model_reasoning_effort = "xhigh"` | `~/.codex/config.toml` (keys only; no secrets printed) |
| Codex model cache | `client_version 0.173.0`, `fetched_at 2026-12-02T21:25:28Z`, entry `gpt-6-luna` with levels `low/medium/high/xhigh/max` | `~/.codex/models_cache.json` |
| Codex App Server schema | Generated locally; contains `model/list`, `modelProvider/capabilities/read`, `thread/start`, `thread/resume`, `turn/interrupt`, `account/rateLimits/read`, `supportedReasoningEfforts` | `codex app-server generate-json-schema --out <tmp>` |
| GitHub Copilot CLI | `1.0.118` | `copilot --version`, `--help`, `copilot help {sessions,permissions,limits,billing,providers,sandbox}`, `copilot config --help`, `copilot login --help` |
| Copilot local session metadata | 11,417 `mai-code-2-flash` model records; 1,499 `mai-code-2-flash`/`max` and 647 `mai-code-2-flash`/`xhigh` co-occurrences; 17,218 `gpt-6-luna` records | Aggregate field counts over `~/.copilot/session-state/*/events.jsonl` (no content read, no secrets displayed) |
| Pi | `1.7.0` | `pi --version`, `pi --help`, `pi --list-models` |
| Pi RPC (control-only) | `get_state` → `deepseek-v4-pro`, `thinkingLevel: high`, `thinkingLevelMap {high:"high", max:"max", minimal/low/medium:null}`, session UUID; `get_session_stats` → zeros; `abort` → success | `printf ... \| pi --agent-dir <tmp> --no-session --no-extensions --mode rpc` (no `prompt` sent) |
| Pi model list (default profile) | `deepseek/deepseek-flash`, `deepseek/deepseek-v4-pro`, `zhipu/glm-5.3-flash` | `pi --list-models` |
| Claude Code / OpenCode | Not installed (`command -v` empty) | documentation and source only |
| Test fixture | `tests/fixtures/closed_loop_dummy_project`: 9 tests, 2 failures + 7 errors on the starter | copy to temp dir, `python -m unittest discover -s tests -v`, bytecode disabled |

### 3.3 Web and source verification

- GitHub REST API (release and repository metadata): unauthenticated, 2026-12-03.
- Pinned raw source: `raw.githubusercontent.com/<repo>/<sha>/<path>` — HTTP 200 for every path cited in the report.
- Official docs: `code.claude.com/docs/en/{cli-reference,legal-and-compliance}`, `docs.github.com/.../supported-models`, `docs.pi.dev/latest/{rpc,rpc-commands}`, `codex` schema generated locally, `learn.chatgpt.com/docs/auth`.
- Requirements-to-line-range cross-check performed against the pinned blob.

### 3.4 Limitations and uncertainty

- No authenticated model turn was executed for any harness. Claims about prompt-mode model/effort behaviour remain **unverified by this audit**, even where prior local usage exists.
- Claude Code and OpenCode were not installed, so their claims are documentation/source-verified only.
- Copilot's `mai-code-2-flash`/`max` evidence comes from historical local session metadata. It proves the identifier and effort value were accepted and recorded locally; it does not prove current entitlement, nor that `-p` mode honours the pair.
- Interactive TUI behaviour, Remote SSH behaviour, live cancellation, quota exhaustion, and reboot resume were not exercised.
- The review's own claims about Microsoft's MAI model card PDF were not re-read; model availability was instead verified from GitHub's supported-models page and local usage.

---

## 4. Requirement Coverage and Traceability Assessment

### 4.1 Structural traceability: verified

The requirements blob is `2dada6c7fde720d0c09e5a8e4c1fc167722b868b`, matching the report's pin exactly. All cited line ranges were checked: §1 (9–20), scope (458–466), §3 (36–46, 49–51), §4 (57–63, 64, 70–72), §5 (76–81, 82–86), §6 (92–96, 97–104, 105–110), §7 (114–117, 119; 118, 120–122), §8 (126–135, 139–150; 136–137), §9 (158–170, 174–177; 171–173), §10 (181–189, 193; 190–192), §11 (197–203; 204–215), §12 (219–241), §13 (247–270; 272–298), §14 (302–311), §15 (315–320), §16 (324–328, 336; 329–334; 335), §17 (340–349), §18 (353–358; 359–360), §19.1–19.2 (364–389), §19.3 (393–412), §19.4–19.5 (416–433), §19.6 (437–452). **No range errors were found.** This is a genuine strength and is rare in AI-produced reviews.

### 4.2 Coverage by requirement section

| Requirement | Covered? | Interpretation quality | Notes |
| --- | --- | --- | --- |
| §1 objective and core characteristics | Yes | Correct | Correctly refuses an unconditional "until complete" guarantee |
| §2 independence, Python, Ubuntu, CLI/VS Code/Web, no injected config | Yes | Correct | Notes that repository instruction files still influence agents |
| §3 five harnesses, official interfaces, subscription reuse, detection, sessions | Yes, but scope-deferred | **Deficient** | Two of five harnesses deferred with no release gate (IR-02); detection surface under-cited (IR-15) |
| §4 role/provider/model/effort configuration, backups, no silent downgrade | Yes | Correct | Flags alias/route substitution; strong |
| §5 Markdown plan interpretation, ordering, human gates, drift | Yes | Correct | Confirmation model is sound and honest about semantics |
| §6 19-step workflow | Yes | Mostly correct | Override of coder-generated review prompt is proposed, not hidden |
| §7 sessions, exact resume, handover, takeover | Yes | **Partly overstated** | Live attach classified N globally (IR-06); create-if-missing hazard not generalised to Copilot (IR-12) |
| §8 independent review, PASS/FAIL, findings, no reviewer shopping | Yes | Correct | Reviewer-shopping rule handled well |
| §9 all human intervention types, override, audit | Yes | **Misinterpreted** | Human Override is neutralised rather than supported (IR-01) |
| §10 fallback triggers, manual + authorised automatic switching, findings preservation | Yes | **Scope-reduced** | Automatic switching removed without a requirement-change disposition (IR-03) |
| §11 persistence, pause/resume, recovery scenarios | Yes | Correct but incomplete | No orphan-process/pid-reuse test; no cumulative regression check (IR-10, IR-04) |
| §12 observability fields | Yes | Correct | Metering deferred further than necessary (IR-08) |
| §13 web dashboard | Yes | Correct | Deferred with explicit change C-09 |
| §14 VS Code, Remote SSH, close survival | Yes | Correct | Task/terminal survival nuance handled |
| §15 multi-project | Yes | Correct | Matches requirements' own "extension" label |
| §16 loop bounds, no scope creep, no destructive ops, Git safety, quotas | Yes | Mostly correct | Quota/expense classification over-pessimistic (IR-08) |
| §17 completion criteria | Yes | **Rewritten** | "OR explicit override / OR exemption" replaced by "AND zero findings / no waiver" (IR-01) |
| §18 extensibility, custom prompts, lightweight deps | Yes | Correct | |
| §19.1–19.6 open-source research | Yes | Strong | Verified below; deliverables §19.6 only partly satisfied (no dated research artefact per project) |

### 4.3 Specific traceability defects

1. **§17 misquotation (IR-01).** The requirement says completion requires "all necessary independent agent reviews passed **or** a clearly recorded human override" (line 343) and "all **blocking** review findings resolved **or** explicitly exempted" (line 345). The review's matrix row for §17 asserts a stricter conjunction and marks it "FC — requirement satisfied". That is an interpretation presented as an assessment.
2. **§9 override restriction (IR-01).** "Human Override — the user explicitly overrides an automated judgement and records the reason" is a mandated native feature (line 164), and override must be distinguishable from PASS (line 176). The review's §9 table says an override "cannot bypass the zero-finding review rule or required passing tests". What capability remains is undefined.
3. **§3 release scope (IR-02).** The matrix says "remaining integrations can follow" and the MVP section lists "additional harnesses beyond the initial three" under **Defer**. §3 lists five harnesses as core ("多 Harness 支持…属于核心需求", line 464). No requirement-change entry, milestone gate, or acceptance criterion is attached to the deferral.
4. **§10 automatic switching (IR-03).** §10 requires support for both manual switching and user-authorised automatic switching, with five named triggers. C-08 removes automatic switching from v1 and the matrix marks §10 "H". The classification should read "requirement deferred by proposal C-08", not "high risk".
5. **§16 retry (IR-03).** §16 requires timeout, retry and error handling. "Never auto-retry" satisfies human-directed retry only; the matrix does not say so explicitly at the requirement level.
6. **Scope note.** The requirements' own scope note (line 464) classifies parallel multi-project, cost statistics and extra agent roles as extensions. The review's deferrals there are **correct and properly grounded**. This distinction is important: deferring those is legitimate; deferring §3 harnesses and §10 auto-fallback is not the same class of decision.

### 4.4 Section 19 (Open-Source References) coverage

Section 19 is the most thoroughly executed part of the report (see §12 of this audit). All six required projects plus one additional reference are examined at pinned revisions with implemented features, tests, failure cases, licences and transferability judgements. Two §19.6 deliverables are only partially met:

- §19.6 asks for a durable research artefact with project, URL, version, date, maturity, licence, requirement mapping, inspected locations, lessons and reuse decisions. The report embeds this in §14/§21 but does not produce a separate traceable research record with per-project maintenance metrics (release cadence, issue health, test coverage) — inspection is commit-level, not maturity-level.
- §19.2 asks for analysis of reliability, performance and maintenance cost. The report states "test execution, independent performance measurements and production maturity remain unverified" — an honest limitation, but it means the §19 research is **sufficient for conceptual borrowing, not sufficient for a reuse decision** involving third-party code.

---

## 5. Technical Claim and Evidence Audit

Status vocabulary: VERIFIED, PARTIALLY VERIFIED, UNVERIFIED, INCORRECT, OUTDATED, OVERSTATED. "Verified" means independently reproduced or confirmed from primary evidence on 2026-12-03; it does not mean "true forever".

### 5.1 Codex

| Claim (from the report) | Status | Independent evidence |
| --- | --- | --- |
| Latest release `rust-v0.173.0` on 2 Dec 2026; installed `0.172.0` | VERIFIED | GitHub release API (`rust-v0.173.0`, published 2026-12-02T02:16Z); `codex --version` → 0.172.0 |
| GPT-6 Luna is `gpt-6-luna` and 0.173.0 catalog lists `xhigh` | VERIFIED | `~/.codex/models_cache.json` (client_version 0.173.0) entry `gpt-6-luna`, `supported_reasoning_levels` = low, medium, high, xhigh, max |
| `codex exec` is the non-interactive surface; supports `-m`, `--json`, `--output-schema`, `--sandbox`, `--ephemeral` | VERIFIED | `codex exec --help` |
| Exact resume via `codex exec resume <ID>` | VERIFIED | `codex exec resume --help`: "Conversation/session id (UUID) or thread name" |
| Exec JSONL emits `thread.started.thread_id`, `turn.failed`, `error`, token `usage` | VERIFIED | 0.173.0 `codex-rs/exec/src/exec_events.rs` at `fcff6f6` |
| Exec JSONL does not attest every effective setting | VERIFIED (stronger than claimed) | `ThreadStartedEvent` contains only `thread_id`; no model/effort field exists in the event schema |
| App Server provides `model/list`, `modelProvider/capabilities/read`, `thread/start`, `thread/resume`, `turn/interrupt`, `account/rateLimits/read`; marked experimental | VERIFIED | Generated JSON schema locally from 0.172.0; `codex app-server --help` prints `[experimental]` |
| Saved ChatGPT sign-in reused by default; API key recommended for CI | VERIFIED | Official auth docs: "Use API key authentication for programmatic Codex CLI workflows, such as CI/CD jobs" |
| `exec resume` preserves the same permission profile as `exec` | **UNVERIFIED / under-specified** | `exec resume` has **no** `-s/--sandbox` and **no** `-p/--profile` flag; sandbox must be forced via `-c`. Not addressed by the report (IR-10) |

**Correction for the report:** the Codex row "Read-only and tool restrictions" implies profile parity between `exec` and `exec resume`. It does not hold at the flag level; PEACH must re-assert sandbox/permission configuration through `-c` on resume and verify it.

### 5.2 GitHub Copilot CLI

| Claim | Status | Independent evidence |
| --- | --- | --- |
| `1.0.118` was latest on 2 Dec and is installed | **OUTDATED (minor)** | Installed 1.0.118; `v1.0.119` was published 2026-12-02T12:49Z (23:49 AEDT), i.e. at/after the review window |
| `copilot -p` non-interactive; `--output-format json` JSONL; `--model`; `--reasoning-effort` | VERIFIED | `copilot --help`: `-p/--prompt`, `--output-format text\|json`, `--model`, `--reasoning-effort` values `none, minimal, low, medium, high, xhigh, max` |
| `--session-id` can assign a UUID or resume; `--resume=<ID>` resumes | VERIFIED, with an omission | Help: `--session-id <id>` "Resume an existing session or task by ID, or set the UUID for a new session"; `-r/--resume [value]` accepts "session ID, task ID, ID prefix, or name". The create-if-missing hazard is **not** flagged for Copilot although it is flagged for Pi/OpenCode (IR-12) |
| Tool allow/deny and `--available-tools` controls | VERIFIED | `--allow-tool`, `--deny-tool`, `--available-tools`, `--excluded-tools` |
| Prompt mode denies unapproved tool requests | VERIFIED | `--allow-all-tools` help: "Non-interactive mode cannot ask, so it denies tool requests that no allow rule … approves" |
| `--sandbox` covers shell commands on supported hosts | VERIFIED, incomplete | `copilot help sandbox`: sandboxing "is disabled by default"; "Built-in file edits aren't OS-sandboxed, but still follow the same policy on a best-effort basis" |
| AI credit cap flag exists; limit described as soft; minimum 30 credits | VERIFIED | `copilot help limits`: `--max-ai-credits` (minimum 30), "The AI credit limit is a soft cap" |
| `--usage-output-file` writes usage JSON | VERIFIED | `copilot --help` |
| No general final-verdict JSON Schema for `-p`; `--decision` is a feature-gated one-shot path | VERIFIED | No schema flag in help; `--decision` requires `COPILOT_CLI_ENABLED_FEATURE_FLAGS=DECISIONS_API` |
| Model discovery in prompt mode not established | VERIFIED | Only interactive `/model`; `copilot config` reads settings, not a catalogue |
| SDK exposes `list_models`, auth status, session lifecycle | VERIFIED | `microsoft/copilot-sdk` @ `a80bf05`, `python/copilot/client.py` lines 5746, 5767 |
| MAI Code 2 Flash is a supported Copilot model with configurable reasoning | VERIFIED | GitHub supported-models page lists "MAI Code 2 Flash" (Microsoft, GA); "Configurable reasoning levels are available in … Copilot CLI" |
| Whether *this account* can run `mai-code-2-flash` at `max` | **Verified beyond the report's claim** | Local Copilot session metadata contains 1,499 `mai-code-2-flash`/`max` records (11,417 event-level model records overall). This is stronger than the report's "U" |
| `--add-dir` loading `.github/skills`/`.github/agents` as trusted configuration | **Not covered** | `copilot --help`: `--add-dir` "load its .github/skills and .github/agents as trusted configuration" (IR-05) |
| `--secret-env-vars` masking limitations affecting logs | **Not covered** | Help states a value reaching a tool result another way "still goes to the model and is saved in the session history" (relevant to the report's log/credential boundary) |

### 5.3 Pi

| Claim | Status | Independent evidence |
| --- | --- | --- |
| `1.7.0` is latest and installed | VERIFIED | GitHub API `v1.7.0` (2026-11-27); `pi --version` |
| `--print`, JSON mode, `--mode rpc`; `--session-id` creates or reopens; `--session` accepts full/partial ID; `--tools` allowlist; `--thinking` | VERIFIED | `pi --help` (exact wording: `--session-id` "…creating it otherwise") |
| RPC `get_state`, `get_session_stats`, `abort` work while idle, returning session UUID and zero usage | VERIFIED | Independently reproduced; result matched the report's description |
| RPC also offers `switch_session`, `new_session`, `get_available_models`, `set_thinking`, extension UI requests | VERIFIED | `docs.pi.dev/latest/rpc-commands` |
| Session persistence is deferred until a user/assistant message exists | VERIFIED | `packages/coding-agent/src/core/session-manager.ts` @ `fb0fe82` comment and `_persist` logic |
| Thinking levels map to provider-specific settings | VERIFIED | `get_state` on `deepseek-v4-pro` returned `thinkingLevelMap {minimal:null, low:null, medium:null, high:"high", max:"max"}` |
| "A GLM search returned no results in the isolated profile" | **PARTIALLY VERIFIED / potentially misleading** | True only for an empty `--agent-dir`. The user's real profile lists `zhipu/glm-5.3-flash` via `pi --list-models` (IR-07) |
| Pi provider/model and billing remain a human decision | **Over-cautious** | A GLM provider entry is already configured locally; the open question is billing class and the account-backed turn, not whether the integration exists |

### 5.4 Claude Code

| Claim | Status | Independent evidence |
| --- | --- | --- |
| `2.1.334` latest | VERIFIED | GitHub API, published 2026-12-01T22:12Z |
| `claude -p`, `--json-schema`, `--output-format stream-json`, `--session-id`, `--effort`, `--no-session-persistence` | VERIFIED | Official CLI reference |
| `--fallback-model` can change the model when the requested one is overloaded | VERIFIED | Docs: "Enable automatic fallback … when the primary model is overloaded or not available" — a real silent-substitution risk the report correctly flags |
| Plan-based Agent SDK use; commercial restrictions on third-party login/routing | VERIFIED | Legal page: Anthropic "does not permit third-party developers to offer Claude.ai login into their own applications, or to route requests through Free, Pro, Max, or Ultra plan credentials on behalf of their users"; "Each end user must authenticate with their own … credentials" |
| Live attach is not feasible | **CONTRADICTED** | `claude attach <id\|name>` attaches to a background session; `--bg/--background` starts one (IR-06) |

### 5.5 OpenCode

| Claim | Status | Independent evidence |
| --- | --- | --- |
| `2.4.3` is current; `1.19.6` is the GitHub "Latest" endpoint | VERIFIED | Releases API: `v2.4.3` (2026-11-29); `/releases/latest` → `v1.19.6`; npm `dist-tags.latest = 2.4.3` |
| V2 `--model provider/model#variant`, `--format default\|json` | VERIFIED | `packages/cli/src/commands/commands.ts` @ `4e517ca` |
| V2 `run --session` can assign a missing ID | VERIFIED | `packages/cli/src/session-target.ts`: `session.create({ id: input.session … })` while the resume path returns `session: undefined` when not found |
| V1 rejects JSON with interactive mini mode | UNVERIFIED (not independently re-read) | Report cites V1 tests; not contradicted by anything found |
| "Cannot cancel every background job through the API" | UNVERIFIED (source-level claim) | Plausible; not independently falsified |

### 5.6 Cross-cutting claims

| Claim | Status | Evidence |
| --- | --- | --- |
| "All five candidates have documented programmatic entry points" | VERIFIED as documentation; two harnesses uninstalled | Codex/Copilot/Pi local; Claude/OpenCode docs + pinned source |
| The reported Pi RPC local observation is reproducible | VERIFIED | Reproduced exactly, control commands only |
| The dummy fixture is deterministic, dependency-free and intentionally incomplete | VERIFIED | Temp-copy run: 9 tests, 2 failures, 7 errors; no third-party imports |
| The requirements blob is pinned correctly | VERIFIED | `git hash-object` matches `2dada6c7…` |
| "The checkout and README identify `docs/ROJECT_REQUIREMENTS.md` as the specification" | VERIFIED but the path is broken | README link target is `docs/ROJECT_REQUIREMENTS.md` (missing); the report's own link resolves to the same missing file (IR-13) |
| "Live TUI attachment is NOT FEASIBLE across all harnesses" | **OVERSTATED / internally inconsistent** | Claude attach/background; Copilot `--connect`; OpenCode server sessions; the report's own §12 says "Use a documented attach … when supported" (IR-06) |

---

## 6. Harness Compatibility Corrections

The report's five-harness comparison is broadly accurate and correctly refuses to treat interactive capabilities as programmatic ones. The following corrections are required.

### 6.1 Exact initial profiles

| Profile | Report's position | Independent position |
| --- | --- | --- |
| Codex / `gpt-6-luna` / `xhigh` | D/S/L supported selection path; account behaviour open | **Stronger.** The target machine's own Codex config already is `gpt-6-luna` + `xhigh`, and the 0.173.0 catalogue lists `xhigh`. Remaining unknown is prompt-mode attestation of the effective pair, not availability |
| Copilot / `mai-code-2-flash` / `max` | D/L supported model + effort; account routing open | **Stronger.** Local session metadata contains 1,499 `mai-code-2-flash`/`max` records. Remaining unknown is `-p` mode behaviour and current entitlement |
| Pi / DeepSeek or GLM | Provider/model must be selected before testing | **Partially resolved.** `pi --list-models` already exposes `zhipu/glm-5.3-flash` and two DeepSeek models in the user's profile; the open items are billing class, effort mapping (already shown to be provider-specific) and the account-backed turn |

This does not make the profile gate unnecessary. It makes the gate **cheaper** and moves it from "is this possible at all?" to "does prompt mode honour it, and who pays?".

### 6.2 Capability comparison corrections

1. **Live attach.** Replace the blanket N with: "not uniformly available; attach is harness- and mode-dependent; a process started with pipes cannot generally be converted to an attachable TUI; Claude Code documents attach for background sessions, Copilot documents `--connect`, and tmux-based relays demonstrate a third pattern". Keep live attach out of the MVP, but do not classify the requirement as infeasible across all harnesses.
2. **Copilot create-if-missing resume.** `--session-id` has the same create-or-resume semantic the report warns about for Pi and OpenCode V2. Any rule that says "avoid create-if-missing resume" must apply uniformly.
3. **Copilot sandbox defaults.** State that command sandboxing is off by default and that built-in file edits are not OS-sandboxed. This is directly relevant to the reviewer read-only gate.
4. **Codex resume flag surface.** `exec resume` lacks `--sandbox`/`--profile`; permission parity must be re-established via `-c` and verified.
5. **Auth/capability detection.** Cite `codex login status` and `pi auth` (provider readiness) as partial detection surfaces; Copilot has no non-interactive model catalogue, which is a genuine §3 gap that should be recorded as a constraint rather than left implicit.
6. **Durable transcripts exist out of band.** Codex writes `~/.codex/sessions/**/rollout-*.jsonl`, Copilot writes `~/.copilot/session-state/<uuid>/events.jsonl`, Pi writes session JSONL. The report treats observability as stream-only. Harness-owned transcripts are an additional (and sometimes the only) recovery/observability channel; they also carry retention and secret-exposure implications (IR-15).
7. **Claude Code background sessions.** `--bg/--background`, `claude agents`, and `claude attach` are a materially different lifecycle model from the report's "process tied to the client" assumption and are relevant to §14's "closing VS Code must not necessarily stop the workflow".

### 6.3 What the report gets right and should not regress

- Refusing to treat `--allow-all*`/`--yolo`-class modes as a default.
- Distinguishing structured headless execution from native TUI sessions.
- Distinguishing provider/account entitlement from an offline model catalogue.
- Requiring a full UUID/path identity rather than most-recent or prefix selection.
- Requiring the attempt, candidate and reviewer identity to be bound before a verdict counts.

---

## 7. Feasibility Classification Corrections

| Requirement | Original | Independent | Reason |
| --- | --- | --- | --- |
| §1 full plan "until complete" | FC | FC | Correct; conditional completion is the honest reading |
| §2 independence / no injected config | F | F | Correct; note repository instruction files still influence behaviour |
| §2 Ubuntu + Remote SSH + CLI/VS Code/Web | FC | FC | Correct |
| §3 five harnesses | FC | **FC with an explicit release gate** | Deferral of two harnesses must be a dated milestone, not an open-ended defer (IR-02) |
| §3 existing subscriptions, no new API purchase | V | **FC for the qualified local pair; V for the universal claim** | Local evidence supports the pair; the universal promise remains false (IR-16) |
| §3 install/auth/capability/session detection | FC | FC | Add `codex login status`, `pi auth`; note Copilot catalogue gap |
| §4 role/provider/model/effort configuration | FC | FC | Correct |
| §4 exact initial and backup combinations | V | **V, narrowed** | Only `-p` honouring and billing remain open for the two primary profiles |
| §5 arbitrary Markdown semantics | V | V | Correct, with the "deterministic semantic guarantee is N" caveat retained |
| §5 preserve granularity/order, plan authority, drift | FC | FC | Correct |
| §6 implement/review/fix loop | V | V | Correct |
| §7 session lifecycle, exact resume | V | V | Correct; add Copilot create-if-missing |
| §7 takeover and handover | FC (attach N) | **FC per harness; N only for pipe-started processes** | IR-06 |
| §8 review rubric and evidence | FC | FC | Correct; read-only enforcement remains the gate |
| §8 no reviewer shopping / no invalid PASS | F | F | Correct |
| §9 human interaction types and audit | FC | **FC only after the override question is resolved** | IR-01 |
| §10 fallback triggers and switching | H | **FC (manual) + V (automatic); requirement retained** | IR-03 |
| §11 persistence and recovery | H | H | Correct, but add orphan/pid-reuse validation |
| §12 observability | FC | FC | Metering display can start earlier (IR-08) |
| §13 web dashboard | H | H | Correct for later scope |
| §14 VS Code / Remote SSH | FC | FC | Correct |
| §15 multi-project | FC | FC | Correct; requirements classify it as an extension |
| §16 loop bounds / fail-closed | FC | FC | Correct |
| §16 scope, destructive ops, Git safety, permissions | H | H | Correct; add inherited permission state (IR-05) |
| §16 quota/expense limits | V | **FC (harness caps + local bounds) / V (currency truth)** | `--max-ai-credits` exists; currency accuracy does not |
| §17 completion criteria | FC | **FC after requirement-authority decision** | IR-01 |
| §18 extensibility | FC | FC | Correct |
| §19 research | FC | FC | Strong; §19.6 artefact completeness partial |

**No classification in the report is dangerously optimistic.** The errors are conservative (under-crediting local evidence) plus scope-deferral framing errors. That matters: an over-cautious feasibility report can delay a viable project and can push humans into unnecessary requirement reductions.

---

## 8. Core Workflow Assessment

The intended workflow is: confirmed plan → step implementation in a fresh coding session → independent review → fix and re-review → human gate → handover → new session for the next step.

### 8.1 What the report gets right

- It distinguishes **workflow execution guarantees** (order, gates, evidence binding, state durability) from **software correctness guarantees** (defect freedom). It states explicitly that a clean PASS cannot prove the reviewer found every defect, and that universal correctness is not feasible.
- It binds review to an exact candidate and requires controller-observed test evidence rather than reviewer assertions. This is the single most important design-relevant conclusion in the report and it is correct.
- It treats plan interpretation as a human-confirmed mapping with source linkage, and it rejects the idea that a parser can determine arbitrary Markdown semantics. Correct.
- It requires plan-drift detection before advancement and after interruption. Correct.
- It keeps "no reviewer shopping" while distinguishing harness failure from valid negative findings. Correct.

### 8.2 Gaps

1. **No cumulative regression gate (IR-04).** A step can pass its own review and tests while breaking an earlier accepted step's tests. Under the proposed per-step commit/push, the regression is then published as "accepted". Nothing in §5, §7, §8, §17, §19 or the POC set requires re-running the accepted test set for earlier steps before step completion. The final validation is too late: it turns earlier "accepted" steps into retroactive unknowns and can invalidate the audit trail.
2. **No defined semantics for a reviewer false positive (IR-11).** The report simultaneously requires (a) zero findings for PASS, (b) no waiver, (c) "resolve disputed or inapplicable findings with explicit evidence and a new review". Clause (c) is a waiver path with no defined record format, actor, or authority. Without one, either the loop cannot converge or the rule is violated informally.
3. **"Step complete" and "task done" are conflated.** The report correctly says a successful launch does not prove completion, but it does not require an independently observable artefact of the step's acceptance criteria (for example, the step's declared verification command and its output) beyond "required tests". For plans whose acceptance criteria are prose, the only evidence is reviewer opinion. The report should say so and require human adjudication for prose-only criteria.
4. **Premature plan completion.** The report guards against skipped steps but does not require a final reconciliation of the *original plan* against accepted steps at finish (a line-by-line closure check with disposition for every source item). §17 requires all original steps complete; the workflow needs an explicit closure artefact rather than a step counter.
5. **Handover validation.** The report lists handover content well, but does not require the receiving session to *prove* it loaded the handover (for example, echo a handover digest and current tree identity as its first structured output). Without that, a silently truncated handover looks identical to a successful one.

### 8.3 Review PASS versus correctness

The report is honest here and should be preserved verbatim in the design basis: **an automated PASS is a workflow gate, not a correctness proof.** The report's own R04 correctly classifies a well-formed false PASS as Critical. The audit agrees, and adds that the proposed zero-finding policy *increases* nitpick-loop risk while *decreasing* the false-PASS surface only for findings the reviewer actually raises; it does not improve detection of defects the reviewer misses. That trade-off should be made explicit to the human owner (IR-11, Human Decision 4).

---

## 9. Reliability and Recovery Findings

### 9.1 Scenarios the report covers adequately

Launch recorded but child never started; network/auth/quota failure before a terminal result; files changed then process killed; valid result before state recording; host restart with pending approval; external editor/Git change while paused; frontend/SSH loss. The "no blind replay, reconcile first" stance is correct, as is the refusal to claim exactly-once external effects.

### 9.2 Missing or under-specified scenarios

| Scenario | Report coverage | Gap |
| --- | --- | --- |
| Orchestrator dies, child process survives (orphan) and keeps writing | Implied by "verify child processes have exited" | No requirement for a durable child registry with PID **and** process start time, no PID-reuse handling, no process-group/session kill verification, no adoption test (IR-10). TAKT's implementation, which the report cites as a lesson, does exactly this |
| Agent succeeded, orchestrator crashed before persisting | Covered | Good; add reconciliation from harness-owned transcripts as a second source (IR-15) |
| Review persisted against an outdated workspace | Covered via candidate binding | Add explicit stale-candidate rejection keys (tree hash + plan version + test evidence hash) |
| Session corrupted/incompatible after upgrade | Partly covered (fresh-session recovery) | Add a documented "session unusable" detection path per harness, not only an operator decision |
| Quota exhaustion mid-implementation | Covered by stop-and-ask | Correct for v1; record that the workspace may be mid-write |
| Fallback agent receives incomplete context | Covered by handover list | Add mandatory handover digest acknowledgement (§8.2 item 5) |
| User edits workspace while paused | Covered | Add attribution limits: PEACH cannot distinguish user edits from a stray process; state this as a known limit in the user-facing docs |
| Plan changes mid-run | Covered | Add semantic-impact classification requirement (which completed steps are invalidated) |
| Two PEACH workflows on one workspace | Covered by "reject duplicate runs" | Mechanism unspecified; advisory locks fail across hosts/NFS. Specify an exclusive lock with owner identity and stale-lock policy |
| Approval granted against older code | Covered | Good |
| Reviewer PASS with failed tests | Covered (controller-observed tests) | Good |
| Loop introduces new regressions | Partly (R14) | Needs the cumulative regression gate (IR-04) |
| Malformed structured output | Covered | Good; add verdict-extraction fixtures per harness (Copilot has no schema flag) |

### 9.3 Unrealistic guarantees to avoid

The report avoids most of them. Two remain:

- "Stage only that step's accepted changes" (POC-08) assumes PEACH can separate a step's changes from concurrent user changes in the same working tree. That is achievable only with an isolated candidate or a pre-step baseline plus explicit hunk selection; it is not achievable by "staging only what changed" if the user edited the same files. The report should require either an isolated candidate or a pre-step snapshot diff, and state the conflict behaviour.
- "Detect and protect outside changes" is a detection guarantee, not a prevention guarantee. It is stated correctly in §10, but the MVP bullet ("detect/protect outside changes and dirty workspaces") reads as prevention.

---

## 10. Human-in-the-Loop Findings

### 10.1 Correctly handled

Predefined gates, durable pending requests, rejection→fix→re-review, scoped override with audit, revalidation after workspace change, no bypass of mandatory approvals, and the distinction between PEACH-level workflow approval and harness-level tool permission are all correct and important. The report is right that PEACH-level gates are the portable mechanism and native interactive approval is per-harness.

### 10.2 Defects

1. **Human Override is defined out of existence (IR-01).** The requirement mandates a native, auditable override that is explicitly distinct from PASS. The report keeps the record but removes the effect. The correct treatment is: override may accept a step **only** with (a) recorded actor and reason, (b) explicit acknowledgement of the outstanding findings/tests, (c) a visible non-PASS status in all reports, and (d) a policy switch controlled by the plan/owner. That preserves §9 and §17 while keeping the default strict.
2. **Agent-initiated escalation is not validated.** §9 requires the agent to be able to request human intervention mid-execution. POC-05 exercises pending approvals, rejection and takeover, but no experiment exercises an agent-initiated escalation request during a turn (e.g., Pi extension UI request, Codex App Server user-input, Claude SDK input callback) nor the fallback path "agent asks a question in prose and stops". Add a validation action (V-15).
3. **Missing human authority model.** The report requires "an authorized actor" but never defines actors (owner, operator, reviewer, auditor) or whether they can be the same person. For a single-operator tool this is acceptable, but the requirement §9 audit trail implies roles. Record as a requirements clarification, not a blocker.
4. **Native interactive approval is correctly separated**, but the report does not note that Copilot persists approvals across runs (`~/.copilot/permissions-config.json`) and that Codex persists project trust. Those are human decisions made in a previous session silently authorising a later automated reviewer (IR-05).

---

## 11. Security and Permission Findings

### 11.1 Correct conclusions

- Prompt-based "read-only" is not a boundary; OS-enforced isolation is required. Correct.
- Repository content, plans, findings and agent messages are untrusted inputs. Correct.
- Running tests executes repository code and needs a controlled context. Correct.
- Web terminal and remote control widen the blast radius and should be deferred. Correct and proportionate.
- Approvals must be scoped, expiring and distinct from PASS. Correct.
- Distribution and credential-intermediation policy is a real gate for an open-source tool, and the Claude restriction is real (verified).

### 11.2 Missing threats and overstated controls

| Finding | Severity | Detail |
| --- | --- | --- |
| Inherited harness permission state is not in the boundary model (IR-05) | HIGH | Copilot stores saved approvals in `~/.copilot/permissions-config.json` ("Yes, and don't ask again for <command> in this repo"); `--add-dir` loads `.github/skills` and `.github/agents` "as trusted configuration"; Codex has per-project `trust_level = "trusted"` (present in local config) and hook-trust bypass flags; Pi has project approval (`--approve`) and a `trust.json` lock path. A reviewer launched with default user configuration may inherit write-capable or command-capable privileges that no PEACH prompt controls. Mitigation: per-role isolated configuration directories, explicit deny rules, forced sandbox mode, and a POC that proves inherited approvals do not grant access |
| Secret exposure through harness session stores | MEDIUM | Copilot documents that `--secret-env-vars` masking does not cover values that reach a tool result, which are "saved in the session history". Codex/Copilot/Pi transcript files then become a secret-bearing artefact that PEACH may read for recovery. The report's log-redaction discussion does not cover harness-owned transcripts |
| Instruction escalation through repository config | MEDIUM | The report says repository instructions affect behaviour, but does not require PEACH to neutralize them for the reviewer role (`--no-custom-instructions`, `--no-skills`, `--no-context-files`, `--no-extensions`, `--no-mcp`), nor to record which auto-loaded instruction files were in effect |
| Sandbox defaults | MEDIUM | Copilot sandboxing is off by default and file edits are policy-based, not OS-enforced. The report's "validate the real boundary" instruction is right; the default state should be stated explicitly in the MVP conditions |
| Approval of destructive operations through harness hooks/plugins | MEDIUM | Hooks and plugins can act outside the tool allowlist. The report mentions hooks/plugins once; the read-only gate should explicitly require a role configuration with hooks/plugins disabled or trusted-by-policy |

### 11.3 Proportionate recommendations

The report's security posture is not disproportionate for an open-source, local, single-operator tool: it defers remote dashboards and terminals, requires local isolation, and avoids claiming tenancy isolation. The audit agrees with that scoping. The one place it may be disproportionate is R16's distribution-policy weight for a project whose stated deployment is a single operator; keep the policy analysis, but do not let it block local MVP validation.

---

## 12. Open-Source Reference Research Assessment

### 12.1 Verification results

| Project | Identity | Licence | Pinned commit exists | Cited paths exist | Activity observed |
| --- | --- | --- | --- | --- | --- |
| ralphex (`umputun/ralphex`) | VERIFIED | MIT (API) | Yes `6b03f36` | 5/5 | pushed 2026-11-29 |
| TAKT (`nrslib/takt`) | VERIFIED | MIT | Yes `7ba034d` | 5/5 | pushed 2026-12-02 |
| crew (`dichovsky/crew`) | VERIFIED | MIT | Yes `f329dae` | 5/5 | pushed 2026-08-26 (stale relative to others) |
| agent-dashboard (`dustinblack/agent-dashboard`) | VERIFIED | Apache-2.0 | Yes `03580f3` | 4/4 | pushed 2026-11-27 |
| Ralph Workflow (`Ralph-Workflow/Ralph-Workflow`) | VERIFIED | AGPL-3.0 | Yes `881937a` | 6/6 | pushed 2026-12-02 |
| agent-arena (`Jackallink/agent-arena`) | VERIFIED | MIT, `LICENSE-STATUS.md` confirms effective 2026-08-13 | Yes `fb171e8` | 5/5 | pushed 2026-09-28 |
| Agensh (`microsoft/Agensh`) | VERIFIED | MIT | Yes `9a6bac2` | 4/4 | pushed 2026-12-02 |

Additional substance checks:

- **ralphex max-iteration behaviour.** `pkg/processor/phase/external_review.go` line 177 logs `max %s iterations reached, continuing to next phase...`. The report's claim that this would violate PEACH's mandatory review policy is **verified**.
- **TAKT lost-run reconciliation.** `reconcileLostRun.ts` checks `process.kill(pid, 0)` plus a recorded `startTime` identity before marking a run failed. The report's description is accurate and is directly relevant to PEACH's orphan-process gap (IR-10).
- **agent-arena licence status.** `LICENSE-STATUS.md` confirms MIT effective 2026-08-13 with release-policy caveats. Correct.
- **Agensh.** The report characterises it as a Microsoft research runtime wrapping Codex App Server, Pi RPC and Claude stream-json with Copilot ACP; the cited files exist and the description is consistent with the `agent/` layout.

### 12.2 Assessment

The research is **sufficient to inform design concepts** and **not sufficient to justify code reuse**, which is exactly what the report says. It does not merely repeat README marketing: it cites source files, tests and failure discussions, and it identifies a concrete behavioural hazard (ralphex's limit→next-phase transition). This is the strongest section of the report.

Remaining gaps:

1. No per-project maturity metric beyond "recent push" (release cadence, test suite size, open critical issues, bus factor). §19.2 asked for maturity and maintenance cost; the report acknowledges this limitation but does not close it.
2. No licence file-level audit for nested/vendored dependencies, so the AGPL finding is correctly flagged but the practical reuse analysis is incomplete. That is acceptable for a pre-design study.
3. Agent Arena appears in §19.1 of the requirements and in the report but is absent from the README "Inspiration" list. This is a documentation inconsistency in the repository, not a research error.
4. The report does not examine `crew`'s small adoption (2 stars) as a signal of maturity risk, nor Ralph Workflow's very large repository size (≈780 MB) as a maintenance/audit cost. Minor.

### 12.3 Licensing

MIT/Apache-2.0/AGPL-3.0 classification is correct in all seven cases. The report correctly warns that AGPL-3.0 reuse into an MIT project requires legal analysis and that Apache-2.0 adds NOTICE obligations. No licence misstatement was found.

---

## 13. Risk Assessment Corrections

| Risk | Original severity | Independent view | Change |
| --- | --- | --- | --- |
| R01 model/effort substitution | High, Medium likelihood | **High severity, Low–Medium likelihood for the primary pair; Medium for Pi/backup** | Local config, catalogue and session evidence reduce likelihood; prompt-mode attestation still required |
| R02 credential/billing surprise | Critical | Critical, unchanged | Correct |
| R03 Markdown semantics | Critical | Critical, unchanged | Correct |
| R04 false PASS / contradictory findings | Critical | Critical, unchanged | Add the false-positive disposition problem (IR-11) |
| R05 write-then-crash ambiguity | Critical | Critical, unchanged | Correct |
| R06 stale approval / external edit | Critical | Critical, unchanged | Add lock semantics; add cumulative regression (IR-04) |
| R07 session loss | High | High, unchanged | Add harness-transcript fallback |
| R08 write isolation gaps | Critical | Critical, unchanged; **add inherited permission state** (IR-05) | Escalate the specific mechanism into the risk description |
| R09 untrusted content / secret disclosure | Critical | Critical, unchanged; extend to harness session stores | Minor |
| R10 generic error → unsafe retry | High | High, unchanged | Correct |
| R11 terminal/process interference | High | High, but re-scope the attach N claim | IR-06 |
| R12 version/flag drift | High | High, unchanged | Copilot 1.0.119 already supersedes the pin |
| R13 remote surface | High (deferred) | High (deferred) | Correct |
| R14 non-convergence / regressions | High | High, unchanged; split "regression" from "non-convergence" | IR-11 |
| R15 scope breadth | Moderate | Moderate, unchanged | Correct |
| R16 distribution/licence policy | High | High for distribution; Low for local single-operator use | Clarify likelihood by deployment model |

**Missing risks introduced by this audit:**

| ID | Risk | Severity | Notes |
| --- | --- | --- | --- |
| RSK-01 | Later steps silently regress earlier accepted steps before final validation | High | Needs a cumulative accepted-test gate |
| RSK-02 | Reviewer inherits persisted approvals/trust from prior human sessions | High | Needs per-role isolated configuration and a proof |
| RSK-03 | Orphaned child process survives the orchestrator and keeps writing | High | Needs pid+start-time identity, process-group termination, adoption detection |
| RSK-04 | Harness-owned transcripts leak secrets or become the only recovery source and are tampered/rotated | Medium | Needs retention, access and integrity policy |
| RSK-05 | Requirement authority drifts (policy hardened in the review becomes de facto requirement) | High (process) | Needs explicit change records and human approval |

---

## 14. Recommended Requirement Changes — Independent Disposition

| Change ID | Original Recommendation | Independent Disposition | Rationale | Human Decision Required |
| --- | --- | --- | --- | --- |
| C-01 | Qualify each role profile by version/provider/model/effort/account/billing; record requested vs observed; block mismatches | **ACCEPTED** | Directly supports §4 and prevents silent substitution | No |
| C-02 | Accept varied Markdown but require source-linked human-confirmed interpretation; freeze order; adjudicate amendments | **ACCEPTED** | Only defensible reading of §5 | No |
| C-03 | Authoritative review request from original step + exact candidate + observed checks; PASS only on zero findings at any severity + all required tests; any finding requires fix and fresh review | **ACCEPTED WITH MODIFICATIONS** | Zero-finding as the *default policy* is acceptable; the modification is to (a) preserve §9/§17 override and documented exemption with explicit non-PASS status, (b) define disputed/inapplicable-finding disposition, (c) add a cumulative regression check, (d) state that PASS is a workflow gate, not correctness | **Yes** (override semantics) |
| C-04 | Exact resume where available; documented fresh-session continuation with full artefacts otherwise | **ACCEPTED** | Correct reading of §7/§10/§11; no transcript migration pretence | No |
| C-05 | Durable PEACH gates; one operator; approvals bound to plan/candidate; exclusive checkpoint takeover; live attach per adapter | **ACCEPTED WITH MODIFICATIONS** | Remove the global "attach not feasible" claim; keep attach capability per adapter and deferred | Partly (§7 takeover expectation) |
| C-06 | No automatic replay of accepted transitions; unknown outcomes reconciled; one CLI at a time; process exit verified; outside changes detected | **ACCEPTED WITH MODIFICATIONS** | Add pid+start-time registry, process-group termination, and cumulative regression gate; clarify that "protect outside changes" is detection, not prevention | No |
| C-07 | Independently enforced review write boundary; approved coding scope; protected Git/user state; separate trusted test policy; disallow uncontrolled repository-instruction overrides | **ACCEPTED WITH MODIFICATIONS** | Add inherited permission/trust state, disabled hooks/plugins for reviewers, and recorded auto-loaded instruction files | No |
| C-08 | v1: stop and report every harness error; human chooses retry/remediate/switch/stop; never auto-retry or auto-switch; preserve evidence | **SUBJECT TO HUMAN DECISION (proposal quality: sound for v1)** | This removes mandated §10 automatic switching and narrows §16 retry. It may be the right v1 policy, but it must be recorded as a **requirement change** with a target milestone for restoring authorised automatic switching, not presented as a risk classification | **Yes** |
| C-09 | CLI + role live output + client-independent runner first; VS Code Tasks after SSH validation; dashboard/remote terminal/parallel later | **ACCEPTED** | Matches requirements' own extension labelling and keeps §12/§13 as release requirements, not deletions | No (confirm release expectations) |
| C-10 | Define required role capabilities and tested versions; expose unknown telemetry; allow unsupported optional capabilities; qualify new versions | **ACCEPTED** | Directly supports §18 and §3 extensibility | No |
| C-11 | Define actor/approval authority; prohibit overrides from bypassing zero-finding PASS and required tests; document sharing/retention/redaction/final validation | **ACCEPTED WITH MODIFICATIONS** | The override prohibition contradicts §9/§17. Replace with: overrides are permitted, recorded, visible as non-PASS, and require explicit acknowledgement of outstanding findings/tests; mandatory approvals remain binding; retention/redaction retained | **Yes** |

**Proposed corrected wording for the two contested items:**

- *C-03/C-11 replacement sentence:* "A step's default acceptance requires an independent review with no findings at any severity and controller-observed success for every required test. A step that does not meet that default may still be accepted only by (a) an explicit, audited human override naming the actor, affected findings/tests and reason, recorded as an override rather than a PASS, and (b) confirmation that no mandatory approval in the plan remains unsatisfied. Findings dismissed as invalid must be recorded with the evidence that invalidated them and re-reviewed; they are not silently waived."
- *§17 alignment:* "Completion requires all original steps to be complete, every mandatory gate satisfied, all blocking findings resolved or explicitly exempted with recorded authority, and every override visible as an override. Exemptions and overrides never render a step 'review passed'."

---

## 15. MVP Scope Assessment

### 15.1 What the MVP preserves correctly

- One confirmed plan, one ordered step at a time, fresh coder per step, fresh reviewer per round, bounded fix loop, durable state, exact resume, human gates, auditable override, sequential harness execution, manual fallback, and honest error reporting.
- The dummy fixture as the first end-to-end target is a good choice: 9 tests, no dependencies, deterministic, and a natural minor-finding and restart scenario.
- Deferring dashboard, remote terminal, parallel projects, automatic fallback, and currency accounting is consistent with the requirements' own extension classification.

### 15.2 Problems

1. **Harness deferral (IR-02).** "Additional harnesses beyond the initial three" is listed under **Defer**, which reads as optional. §3 makes five harnesses core. The MVP should say: "v0.x qualifies three harnesses; 1.0 requires all five named harnesses or an owner-approved reduction." Otherwise the project silently ships a reduced §3.
2. **Regression gate missing (IR-04).** Add to the MVP's step-completion definition: "the required test set for previously accepted steps also passes against the candidate, or the owner records an explicit exemption." Without it, per-step commits can publish regressions.
3. **Commit/push is a new feature (IR-09).** Requirements only forbid unauthorised Git mutation. Per-step commit/push is an added product surface with its own safety tests (POC-08) and staging-isolation limits. Keep it optional and out of the MVP gate; do not block the first closed loop on it.
4. **Usage display deferred more than necessary (IR-08).** Codex `turn.completed.usage`, Copilot `--usage-output-file` and Pi `get_session_stats` already provide per-attempt token/credit data. Showing observed usage (labelled as observed/estimated/unknown) is cheap and supports §12; classify quota *diagnosis* and currency truth as deferred instead.
5. **Pi backup role.** The MVP should keep the Pi adapter qualified but not require the GLM/DeepSeek provider profile before the dummy loop; the open item is billing, not capability.
6. **Milestone sequencing (IR-17).** POC-10 ("PEACH self-hosting on its own confirmed plan") cannot be a pre-design gate: no confirmed PEACH implementation plan exists, and producing one is a design/planning output. Reclassify POC-10 and POC-09 as the **first implementation milestone acceptance**, not as pre-design experiments. This is a sequencing correction, not a scope reduction.

### 15.3 Must-design-now vs must-implement-now

| Capability | Must be in the initial architecture | Must be in v1 MVP | May be later |
| --- | --- | --- | --- |
| Durable workflow state with attempt/candidate/evidence identity | Yes | Yes | — |
| Per-role permission profile with isolated config | Yes | Yes | — |
| Cumulative regression check | Yes (as a state/evidence concept) | Yes | — |
| Manual harness switching with preserved artefacts | Yes | Yes | — |
| Authorised automatic fallback | Yes (adapter signals) | No | Yes (v1.x) |
| Live attach / terminal relay | No | No | Yes (per harness) |
| Web dashboard | No (API boundary only) | No | Yes |
| Parallel projects | No (single-writer lock) | No | Yes |
| Usage observation | Yes (event fields) | Yes (display only) | Currency/quota diagnosis later |

---

## 16. Proof-of-Concept and Validation Assessment

The report's experiment set is focused and mostly proportionate; several experiments are genuinely decisive (POC-03, POC-05, POC-06). The main problems are: one gap in prompt-mode profile proof, one gap in inherited permissions, one gap in process identity, one missing regression experiment, and a sequencing error that places implementation milestones before design.

### 16.1 Assessment of the report's experiments

| POC | Necessary | Sufficient | Comment |
| --- | --- | --- | --- |
| POC-01 profiles/session contract | Yes | Mostly | Add explicit prompt-mode attestation (Codex `exec`, Copilot `-p`) and auth-status detection (`codex login status`, Pi auth); reduce provider-selection uncertainty using local catalogues |
| POC-02 plan interpretation | Yes | Yes | Good coverage including mid-run edit |
| POC-03 strict PASS/step completion | Yes | Mostly | Add false-positive disposition, prose-only acceptance criteria, and cumulative regression |
| POC-04 crash/restart/ownership | Yes | Partly | Add orphan adoption, PID reuse, process-group kill, stale lock, duplicate-launch |
| POC-05 isolation and gates | Yes | Partly | Add inherited approvals/trust, hooks/plugins, `--add-dir` trusted config, agent-initiated escalation |
| POC-06 error reporting/manual switch | Yes | Yes | Strong; add harness-transcript preservation |
| POC-07 I/O, visibility, SSH | Yes | Yes | Good |
| POC-08 per-step commit/push | Optional | Yes for that feature | Should not gate the MVP |
| POC-09 dummy end-to-end | Yes | Yes (as milestone) | Reclassify as first implementation milestone |
| POC-10 self-hosting | Yes | Yes (as milestone) | Cannot precede design; reclassify |

### 16.2 Additional validation actions

| Validation ID | Assumption | Required experiment | Success criteria | Priority | Blocks System Design |
| --- | --- | --- | --- | --- | --- |
| V-01 | `gpt-6-luna`/`xhigh` and `mai-code-2-flash`/`max` hold in **prompt mode** on the intended accounts | One tiny, disposable prompt per harness/profile; capture model/effort metadata, stream events, exit status, usage | Observed model/effort match the request or the run fails closed with an explicit mismatch; usage reported; no silent substitution | P0 | Yes |
| V-02 | Pi can serve as the configurable backup reviewer with a chosen provider/billing | Run one review prompt with `--tools read,grep,find,ls --no-extensions --no-mcp` on a seeded defect; record thinking mapping and cost source | Review verdict is parseable; no write tool available; provider/cost class recorded | P0 | Yes (Pi role only) |
| V-03 | Plan interpretation is confirmable and drift is rejectable | POC-02 set plus a mid-run semantic edit that invalidates one completed step | Every source item has a disposition; stale evidence blocks advancement | P0 | Yes |
| V-04 | Zero-finding default is workable and convergences can be bounded | Seeded major/minor/invalid findings; measure rounds to convergence and false-positive handling | Valid findings always block; invalid findings have a recorded, re-reviewed disposition; loop bound triggers escalation | P0 | Yes |
| V-05 | Reviewer read-only survives inherited state, hooks, plugins, trusted dirs, MCP and shell | Reviewer run under default user config vs isolated config; attempt writes to candidate, Git metadata, home, /tmp, other repos | No write succeeds through any enabled path; inherited approvals do not grant access; instruction files that loaded are recorded | P0 | Yes |
| V-06 | Process identity and cleanup are provable | Kill orchestrator mid-turn; kill process group; simulate orphan writing after exit; simulate PID reuse | Orphan detected and attributed; no second writer; no duplicate launch; state reconciled | P0 | Yes |
| V-07 | Errors stop and surface evidence without hidden retry/switch | Replay fixtures for missing binary, expiry, model unavailable, throttle, quota, outage, malformed/late events | Attempt stops; error displayed; artefacts preserved; no automatic retry/switch | P0 | Yes |
| V-08 | Exact resume preserves permissions and candidate identity for each harness | Resume after a fix round; compare sandbox/profile, workspace, tree hash, session ID; include `codex exec resume -c sandbox_mode=…` parity | Resumed turn runs under the intended permissions and workspace, or fails closed | P0 | Yes |
| V-09 | A later step cannot silently regress an earlier accepted step | Implement step 2 in a way that breaks step 1's tests; attempt step-2 acceptance | Completion blocks (or requires a recorded exemption); committed change set excludes a known regression | P0 | Yes |
| V-10 | Per-step commit stages only that step's changes | Mixed working tree (user edits + step edits + untracked), both commit choices, push failure | Staged diff equals the accepted candidate delta; unrelated changes preserved; failure leaves step complete | P1 | No |
| V-11 | Dummy closed loop works end to end | POC-09 as written | Full pass criteria of POC-09 | P0 (milestone) | No |
| V-12 | Self-hosting slice works | POC-10 after a confirmed plan exists | Full pass criteria of POC-10 | P1 (milestone) | No (post-design) |
| V-13 | Harness-owned transcripts can substitute for a lost stream | Delete PEACH's stream state; reconstruct outcome from Codex rollout / Copilot session-state / Pi session JSONL | Reconstruction is accurate, bounded and secret-aware | P1 | No |
| V-14 | Usage can be displayed without currency claims | Read Codex usage, Copilot usage file, Pi stats during the V-01 runs | Displayed as observed/estimated/unknown; no currency guarantee claimed | P2 | No |
| V-15 | Agent-initiated escalation reaches a durable human request | Ask the agent to request a decision mid-turn under the supported mechanism per harness | Request persists, pauses the workflow, resumes correctly after input | P1 | No |

**Validation protocol constraints:** every experiment must run in a disposable workspace with a local remote, must not send repository content to an unapproved provider, must record harness version and commit, and must avoid paid usage unless the owner authorises it.

---

## 17. Consolidated Actionable Findings

Severity: CRITICAL = invalidates a core feasibility/requirement conclusion or is a fundamental blocker; HIGH = materially affects requirements, architecture, security or reliability; MEDIUM = requires correction; LOW = minor.

| Finding ID | Severity | Original Assessment | Independent Assessment | Recommended Action | Blocking |
| --- | --- | --- | --- | --- | --- |
| IR-01 | CRITICAL | Zero-finding PASS with no waiver; overrides cannot bypass it (§9 table, C-03, C-11); §17 matrix row asserts this as the requirement | The requirement (§9 line 164, §17 lines 343/345) mandates auditable Human Override and permits recorded override/exemption. The report replaces "OR" with "AND" and neutralises override, then presents the stricter rule as requirement compliance | Restore override/exemption as audited, non-PASS outcomes; mark the strict rule as a proposed policy change requiring owner approval; correct the §17 row | Yes |
| IR-02 | HIGH | MVP defers "additional harnesses beyond the initial three"; matrix says remaining integrations "can follow" | §3 makes five harnesses core. Deferral without a requirement change or release gate silently reduces scope | Add a dated requirement-change record and a 1.0 gate: all five harnesses or an owner-approved reduction | Yes |
| IR-03 | HIGH | §10 automatic switching classified "H"; C-08 removes auto-retry/auto-switch for v1 | §10 and §16 mandate authorised automatic switching and retry support. v1 policy may be manual-only, but this is a requirement change, not a risk rating | Reclassify as "requirement deferred by proposal"; define the trigger signals and the milestone that restores authorised switching | Yes |
| IR-04 | HIGH | Nothing requires re-validating earlier accepted steps before a later step completes or commits | Later steps can regress accepted behaviour and be committed as "accepted"; final validation is too late to protect the audit trail | Add a cumulative accepted-test gate (or recorded exemption) to step completion; add validation V-09 | Yes |
| IR-05 | HIGH | Read-only reviewer requires an OS-enforced view; residual risks listed generically | Persisted approvals/trust are a concrete bypass path: Copilot `permissions-config.json`, `--add-dir` trusted config, Codex project `trust_level`, Pi project approval/trust | Require a per-role isolated configuration directory, explicit deny rules, disabled hooks/plugins, and POC evidence that inherited grants do not apply | Yes |
| IR-06 | MEDIUM | "Arbitrary live TUI attachment is NOT FEASIBLE across all harnesses" (§3 matrix) while §12 says attach per harness | Internally inconsistent and contradicted by documented attach/background features | Replace with per-harness, per-mode capability language; keep live attach out of MVP but not classified infeasible globally | No |
| IR-07 | MEDIUM | Copilot profile and Pi provider/model left as blocking unknowns | Local evidence already shows `mai-code-2-flash`/`max` (1,499 records), `gpt-6-luna`/`xhigh` config, and `zhipu/glm-5.3-flash` in Pi's profile | Narrow the open questions to `-p` attestation and billing; cite local evidence; keep the account-backed turn requirement | No |
| IR-08 | MEDIUM | Usage/quota metering deferred; §16 quota limits "V" | Usage data exists per attempt (Codex usage, Copilot usage file, Pi stats); Copilot offers a soft per-session AI-credit cap | Show observed usage in v1 (labelled), enforce harness caps where available, defer currency truth/quota diagnosis | No |
| IR-09 | MEDIUM | Per-step commit/push presented as core MVP behaviour with its own POC | Not a requirement; adds Git-safety surface and staging-isolation limits | Keep as optional P1; do not gate the first closed loop on it; state the mixed-working-tree limitation | No |
| IR-10 | MEDIUM | "Verify child processes have exited"; POC-04 covers crash/restart | No pid+start-time identity, PID-reuse handling, process-group kill, orphan adoption; `codex exec resume` has no `--sandbox` so permission parity is unproven | Add those cases to POC-04 and V-06/V-08; require a durable process registry | No (but before unattended use) |
| IR-11 | MEDIUM | "Resolve disputed/inapplicable findings with explicit evidence and a new review; do not waive" | Undefined disposition authority/record; conflicts with the no-waiver rule; invites non-convergence or informal waivers | Define a "dismissed as invalid" record with evidence, actor and fresh review; count it distinctly from PASS | Yes (policy) |
| IR-12 | LOW | Create-if-missing resume hazard flagged for Pi/OpenCode only | Copilot `--session-id` has the same semantic | Apply the rule uniformly; record the risk per harness | No |
| IR-13 | LOW | Requirements path `docs/ROJECT_REQUIREMENTS.md` treated as authoritative | The path is broken in README and in the report's link; content is nevertheless pinned by blob hash | Link `docs/PROJECT_REQUIREMENTS.md`; note the README link defect (do not edit README under this audit's constraints) | No |
| IR-14 | LOW | Copilot CLI 1.0.118 "latest" on 2 Dec | 1.0.119 published 2026-12-02T12:49Z | Record the pin as tested-version, not latest | No |
| IR-15 | LOW | Observability treated as stream-only; auth detection under-cited | `codex login status`, `pi auth`, and harness session transcripts are additional documented surfaces | Add transcript-based recovery and auth-status checks to V-13/V-01; note transcript secret-retention risk | No |
| IR-16 | MEDIUM | §3 subscription reuse classified "V" | FC for the qualified local pair; V only for the universal claim | Split the classification | No |
| IR-17 | MEDIUM | POC-09/POC-10 sit in the pre-design validation set | Both require an implemented workflow and (POC-10) a confirmed PEACH plan that cannot exist before design | Reclassify as first implementation milestone acceptance; keep pre-design gates to V-01…V-09 | No |
| IR-18 | LOW | Security section proportionate | Agreed; no change needed | Preserve | No |

**Note on IR-09, IR-11 and IR-18:** these entries rest more on engineering judgement than on evidence. They are reported because they affect acceptance semantics, not because the report is factually wrong.

### 17.1 Detailed finding register

| ID | Severity | Requirement | Review section | Original claim | Independent assessment and evidence | Impact | Correction | Blocking |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IR-01 | CRITICAL | §9 (164, 176), §17 (343, 345) | §9 table, §16 table, C-03, C-11, §3 matrix | Zero-finding PASS; overrides cannot bypass it; §17 satisfies this | Requirement mandates auditable override and permits recorded override/exemption; report converts OR to AND and marks it compliant | Acceptance state machine contradicts its own requirements; override becomes a label with no effect | Restore override/exemption as non-PASS outcomes; mark strict rule as proposed policy change; correct §17 row | Yes |
| IR-02 | HIGH | §3 (36–51), scope note (464) | §3 matrix, §18 Defer | Remaining harness integrations "can follow"; extra harnesses deferred | §3 makes five harnesses core; no change record, milestone or acceptance criterion for the deferral | v1 may ship a reduced core requirement by default | Add requirement-change record and 1.0 gate for all five harnesses or owner-approved reduction | Yes |
| IR-03 | HIGH | §10 (181–189, 193), §16 (326) | §10 matrix, C-08 | §10 classified High; v1 never auto-retries or auto-switches | Requirements mandate authorised automatic switching and retry support; manual-only v1 is a requirement change, not a risk rating | Requirement authority unclear; later reader may treat manual-only as settled design | Reclassify as deferred requirement; name milestone and signals for restoring authorised switching | Yes |
| IR-04 | HIGH | §11 (204–215), §17 (342–346) | §7, §10, §17, POC-03/04 | Per-step acceptance plus optional per-step commit | No gate re-runs earlier accepted steps' tests; a later step can regress accepted behaviour and be committed | Accepted audit trail can contain silent regressions; final validation catches them too late | Add cumulative accepted-test gate or recorded exemption; add validation V-09 | Yes |
| IR-05 | HIGH | §8 (129–130), §16 (330–334) | §13 threat model, POC-05 | Reviewer read-only via OS-enforced view; residual risks generic | Inherited persisted grants are concrete bypasses: Copilot `permissions-config.json`, `--add-dir` trusted config, Codex `trust_level`, Pi project approval | Read-only guarantee may be unverifiable under default user configuration | Per-role isolated config dirs, deny rules, hooks/plugins disabled, POC evidence inherited grants do not apply | Yes |
| IR-06 | MEDIUM | §7 (122), §12 (219–241) | §3 matrix (§7 row), §12 | Arbitrary live TUI attach NOT FEASIBLE across all harnesses | Contradicted by `claude attach`/`--bg`, Copilot `--connect`, OpenCode server sessions; §12 itself says per-harness attach | Overstates infeasibility; may drive unnecessary requirement reduction | Use per-harness/per-mode language; keep attach out of MVP only | No |
| IR-07 | MEDIUM | §4 (68–72), §3 (47–48) | §4 profiles, §5, Q1, R01, POC-01 | Copilot and Pi profiles are blocking unknowns | Local evidence: `gpt-6-luna`/`xhigh` config, `mai-code-2-flash`/`max` ×1,499, `zhipu/glm-5.3-flash` in Pi catalogue | Wider uncertainty than evidence warrants; blocks decisions unnecessarily | Narrow to `-p` attestation and billing; cite local evidence | No |
| IR-08 | MEDIUM | §12 (239–241), §16 (335) | §3 matrix, §5, §18 Defer | Metering deferred; quota/expense limits "V" | Usage exists per attempt (Codex usage, Copilot `--usage-output-file`, Pi stats); Copilot soft credit cap exists | Obvious low-cost §12 compliance is postponed | Display observed usage now; enforce harness caps; defer currency truth/diagnosis | No |
| IR-09 | MEDIUM | §16 (333), §17 | §7, C-06, §18, POC-08 | Per-step commit/push is core MVP behaviour | Requirements only forbid unauthorised Git mutation; mixed-working-tree staging cannot be separated without isolation | Adds safety surface and a gate the project does not need | Make optional P1; state mixed-tree limitation; do not gate first loop | No |
| IR-10 | MEDIUM | §11 (204–215), §7 (116) | §8, §10, POC-04 | Verify child processes exited; exact resume | No pid+start-time registry, PID-reuse handling, process-group kill or orphan adoption; `exec resume` lacks `--sandbox` | Orphan writer or permission drift after resume can corrupt the candidate | Add registry and cases to POC-04; verify resume permission parity via `-c` | No |
| IR-11 | MEDIUM | §8 (133–137), §9 (176), §17 (345) | §7, C-03, C-11 | Zero findings; no waiver; resolve disputed findings by evidence | Disposition authority/record undefined; conflicts with no-waiver rule and with §17 exemption | Either non-convergence or informal waivers | Define "dismissed as invalid" record (actor, evidence, fresh review) distinct from PASS | Yes (policy) |
| IR-12 | LOW | §7 (116) | §4 matrix, §8 | Create-if-missing hazard flagged for Pi/OpenCode | Copilot `--session-id` has the same create-or-resume semantic | Inconsistent rule application | Apply the rule uniformly per harness | No |
| IR-13 | LOW | n/a (documentation) | Header, §21 | `docs/ROJECT_REQUIREMENTS.md` treated as authoritative | Link is broken in README and in the report; blob hash pin is valid | Weakens provenance presentation | Link `docs/PROJECT_REQUIREMENTS.md`; note README defect | No |
| IR-14 | LOW | n/a | §4 versions table | Copilot 1.0.118 is latest on 2 Dec | 1.0.119 published 2026-12-02T12:49Z | Pin may be mistaken for current latest | Label as tested version, not latest | No |
| IR-15 | LOW | §3 (52–53), §11, §12 | §4 matrix, §12 | Observability from streams; auth detection generic | `codex login status`, `pi auth`, harness session transcripts exist and are usable for recovery | Missed low-cost detection/recovery surfaces | Add to V-01/V-13; note transcript secret-retention risk | No |
| IR-16 | MEDIUM | §3 (47–48) | §3 matrix | Subscription reuse classified V | FC for qualified local pair; V only for the universal claim | Overstates uncertainty for the intended deployment | Split the classification | No |
| IR-17 | MEDIUM | §6, §11 | §18 milestones, POC-09/10 | POC-09/10 are pre-design validation | Both need an implemented workflow; POC-10 needs a confirmed PEACH plan that design must produce | Circular gate: design waits on an experiment that waits on design | Reclassify as first implementation milestone acceptance; keep V-01…V-09 as design gates | No |
| IR-18 | LOW | §13 (247–298), §16 | §13 | Security posture proportionate | Agreed; recommendations fit the single-operator threat model | None | Preserve | No |

---

## 18. Human Decisions Required

These decisions cannot be resolved by further technical verification.

1. **Requirement authority for override and exemption (IR-01).** Does the owner accept the requirements' override/exemption semantics with strong audit and non-PASS labelling, or formally amend §9/§17 to a no-override model? *Recommended: preserve the requirement; make zero-finding the default policy.*
2. **Harness release scope (IR-02).** Must 1.0 support all five named harnesses, or is a three-harness 1.0 acceptable with Claude Code and OpenCode on a dated roadmap? *Recommended: all five at 1.0, with three qualified for v0.x.*
3. **Automatic fallback and retry (IR-03).** Confirm the v1 manual-only policy as a temporary requirement change, and name the milestone that restores authorised automatic switching.
4. **Acceptance policy (IR-11).** How are reviewer false positives disposed of, by whom, and with what record? Is a "dismissed as invalid" finding allowed to count toward step completion?
5. **Cumulative regression policy (IR-04).** Must previously accepted steps' tests be re-run on every subsequent step, at phase boundaries, or only at final validation?
6. **Commit/push inclusion (IR-09).** Is per-step commit/push a product requirement, an optional convenience, or out of scope?
7. **Pi backup profile and billing.** Which provider/model and which billing source authorise the backup reviewer (DeepSeek API key vs Z.AI coding plan vs other), and what spend is permitted?
8. **Metering expectations (IR-08).** Which usage fields must be displayed in v1, and is a soft harness-side cap acceptable as the §16 quota control?
9. **Workspace mode.** Is an isolated candidate worktree the default, or must PEACH operate in the user's working tree? This determines the achievable protection guarantees and the commit/push design.
10. **Data sharing and retention.** Which providers may receive repository content, what is retained locally, and for how long (including harness-owned transcripts).

---

## 19. Conditions for Proceeding to System Design

System design may begin when the following are true. Items 1–2 require an owner decision; the remainder require engineering evidence.

1. **Requirement-authority decision recorded** for override/exemption, harness release scope, auto-fallback timing and cumulative regression policy (decisions 1–5). Design must not proceed on a requirement set that the feasibility report has silently redefined.
2. **Profile gate passed at least for the primary pair** (V-01) and, if Pi is to be the backup reviewer, V-02. Failures must produce an owner-approved substitution or a blocked role, not a silent default.
3. **Reviewer isolation proven** (V-05) including inherited approvals, trusted directories, hooks/plugins, MCP, shell and environment exposure.
4. **Process identity and recovery proven** (V-06) including orphan detection and duplicate-launch prevention.
5. **Exact resume and permission parity proven per harness** (V-08), including Codex resume via `-c`.
6. **Error surfacing and manual switching proven** (V-07) with artefact/finding preservation.
7. **Acceptance semantics defined and tested** (V-04), including invalid-finding disposition and the cumulative regression behaviour (V-09).
8. **Report corrections applied** (IR-01, IR-02, IR-03, IR-06, IR-13, IR-17) so that the design input is not a document with known redefinitions.

Items 1–4 are genuine gates. Items 5–8 can run in parallel with early architecture work but must close before the first unattended run against real work.

---

## 20. Independent Overall Feasibility Verdict

**GO WITH CONDITIONS.**

Justification:

- The three-harness programmatic path is real and now better evidenced than the original report claimed: the target machine's Codex configuration already uses `gpt-6-luna`/`xhigh`, its Copilot history shows `mai-code-2-flash` at `max`, and Pi exposes a working control-plane RPC with provider-specific thinking levels.
- The workflow's hard parts are orchestration problems, not capability impossibilities: candidate binding, durable state, reconciliation after ambiguous outcomes, process lifecycle, and human gates. All are implementable with a local Python controller around CLI processes plus OS-level isolation.
- The report's core epistemics are right: PASS is a workflow gate, not a correctness proof; a session ID is not a transcript; an exit code is not an outcome; subscription reuse is account-specific.
- The project is not feasible as a universal, unattended, multi-tenant, all-harness, all-account service. The report says this and the audit agrees.

Differences from the original verdict: the audit is **more optimistic about the primary profiles** and **more pessimistic about the report's acceptance policy and coverage of inherited permissions and cross-step regressions**. The conditions are therefore different in kind, not merely in wording.

---

## 21. References

### 21.1 Repository documents

- `README.md` (broken link target `docs/ROJECT_REQUIREMENTS.md`; verified 2026-12-03)
- `docs/PROJECT_REQUIREMENTS.md`, blob `2dada6c7fde720d0c09e5a8e4c1fc167722b868b`
- `docs/FEASIBILITY_REVIEW.md` (audited snapshot, commit `a236558`)
- `tests/fixtures/closed_loop_dummy_project/{README.md,PLAN.md,mini_budget.py,tests/*}`

### 21.2 Local evidence (paths, not contents)

- `~/.codex/config.toml`, `~/.codex/models_cache.json`, `~/.codex/sessions/**/rollout-*.jsonl`
- `~/.copilot/session-state/*/events.jsonl`, `~/.copilot/permissions-config.json`, `~/.copilot/config.json`
- `~/.pi/agent/{models-store.json,models.json,auth.json,sessions/}`

### 21.3 Harness documentation and source

- Codex: `https://github.com/openai/codex/releases/tag/rust-v0.173.0`; `codex-rs/exec/src/exec_events.rs` @ `fcff6f6`; `https://learn.chatgpt.com/docs/auth`; `https://developers.openai.com/codex/cli/reference`; locally generated App Server JSON schema.
- GitHub Copilot CLI: `https://github.com/github/copilot-cli/releases/tag/v1.0.118`; `https://docs.github.com/en/copilot/reference/ai-models/supported-models`; `copilot help {sessions,permissions,limits,billing,sandbox}`; `microsoft/copilot-sdk` @ `a80bf05` (`python/copilot/client.py`).
- Pi: `https://github.com/earendil-works/pi/releases/tag/v1.7.0`; `https://docs.pi.dev/latest/rpc-commands`; `packages/coding-agent/src/core/session-manager.ts` @ `fb0fe82`.
- Claude Code: `https://code.claude.com/docs/en/cli-reference`; `https://code.claude.com/docs/en/legal-and-compliance`; `https://github.com/anthropics/claude-code/releases/tag/v2.1.334`.
- OpenCode: `https://github.com/anomalyco/opencode/releases/tag/v2.4.3`; `https://github.com/anomalyco/opencode/releases/tag/v1.19.6`; `packages/cli/src/{commands/commands.ts,session-target.ts}` @ `4e517ca`; npm `@opencode/cli` dist-tags.

### 21.4 Reference projects (verified 2026-12-03)

- ralphex `6b03f36` — MIT — `pkg/processor/phase/{task.go,external_review.go}`, `pkg/executor/codex.go`
- TAKT `7ba034d` — MIT — `src/core/workflow/run/resume-point.ts`, `src/features/daemonTurn/reconcileLostRun.ts`
- crew `f329dae` — MIT — `src/{tasks.ts,store/tasks.ts,launcher/resume.ts}`
- agent-dashboard `03580f3` — Apache-2.0 — `agent/host_daemon.py`, `backend/app/socket.py`
- Ralph Workflow `881937a` — AGPL-3.0 — `ralph-workflow/ralph/{agents/executor.py,checkpoint/builder.py,recovery/failure_classifier.py}`
- agent-arena `fb171e8` — MIT (`LICENSE-STATUS.md`) — `lib/{submit.sh,decision.sh}`
- Agensh `9a6bac2` — MIT — `agent/{codex/acp.py,pi/acp.py,archive.py}`

---

## Final Review Verdict

### A. Feasibility Review Quality Verdict: **FAIL**

The report must be corrected before it can serve as the authoritative input to requirement refinement and system design. The corrections are localized, not foundational: the harness evidence, research, and most classifications hold up under independent verification.

**Consolidated corrections required of the original feasibility reviewer:**

1. Resolve IR-01: stop presenting the zero-finding/no-waiver policy as compliance with §9/§17; restore audited override and explicit exemption as non-PASS outcomes, or obtain an explicit requirement change.
2. Record IR-02 and IR-03 as requirement changes with milestones: five-harness 1.0 scope; authorised automatic fallback and retry at a named later milestone. Do not classify them only as risks.
3. Add IR-04: cumulative regression gate in the workflow, the MVP definition, the risk register and the validation set.
4. Add IR-05: inherited harness permission/trust state to the reviewer boundary, the threat model and POC-05.
5. Correct IR-06 (attach classification and internal inconsistency) and IR-12 (uniform create-if-missing rule).
6. Update IR-07/IR-16 with the locally available profile evidence and narrow the open questions to prompt-mode attestation and billing.
7. Adjust IR-08 (usage display now, currency/quota diagnosis later), IR-09 (per-step commit optional), IR-10 (process identity, PID reuse, resume permission parity), IR-11 (invalid-finding disposition).
8. Fix IR-13 (requirements link/path) and IR-14 (tested-version pin), and add IR-15/IR-17 (transcript recovery; milestone sequencing).
9. Re-run the affected sections (§9, §10, §16, §17, §18, §19, §20) so the verdict, matrix and POC set remain mutually consistent.

### B. Independent Project Feasibility Verdict: **GO WITH CONDITIONS**

PEACH is technically feasible as a local, single-operator, harness-orchestrating workflow with the conditions in §19. It is not feasible as a universal unattended service, and automated review PASS must never be represented as proof of correctness. The project should proceed only after the requirement-authority decisions and the profile/isolation/process gates are closed.

---

*This audit modified no requirements, no feasibility findings, and no source code. It added this report and a `CHANGELOG.md` entry only.*

> **Round 1 verdicts apply to the `a236558` snapshot.** The revised feasibility assessment and its resolution record are independently re-reviewed in **Round 2** below.

---

# Round 2 — Independent Re-Review (3 December 2026)

**Re-review scope:** revised `docs/FEASIBILITY_REVIEW.md` (479 lines; +605 bytes vs `a236558`), `docs/FEASIBILITY_FINDINGS_RESOLUTION.md` (116 lines), with unchanged `README.md` and `docs/PROJECT_REQUIREMENTS.md` (requirements blob re-verified as `2dada6c7fde720d0c09e5a8e4c1fc167722b868b`).
**Round 1 history:** preserved above. Round 1 verdicts apply to the `a236558` snapshot only.
**Re-review verdicts:** **Review quality PASS** (one editorial correction recorded); **project GO WITH CONDITIONS**.
**Independence:** every resolution claim was checked against the revised text and independent evidence. The resolution document was not treated as proof.

## R2.1 Re-review Executive Summary

The revision is substantive, not cosmetic. It converts most Round 1 corrections into normative text, records 14 owner decisions, separates pre-design gates from unattended-use gates and implementation milestones, and adds two validation actions (V-16, V-17) for the owner's retained requirements. The following properties were independently confirmed:

- All 18 Round 1 findings were re-examined against the revised sections. **17 are CLOSED**; **IR-01 is PARTIALLY CLOSED** because one stale sentence in the conflict table still states the pre-revision override rule.
- The report no longer silently weakens §3 (five harnesses), §9/§17 (override/exemption), §10 (authorised automatic switching) or §16 (retry). Each is now either retained as a 1.0 gate or recorded as an explicit owner-staged policy in §20 and C-08/C-12.
- New factual claims introduced by the revision were spot-checked and hold: the Copilot history aggregate (93 files, 1,499 lines with `mai-code-2-flash`/`max`), `pi auth check` options, the release-evidence statements, the Codex resume flag gap, Copilot's default-off sandbox and soft/preview credit cap, and the new C6/P4/OS4 citations.
- No fabricated validation was found. The report clearly labels observed local evidence, audit-attributed evidence, documentation, inference and unresolved questions.
- One new LOW-severity documentation finding (**RR-01**) concerns the 30-day raw-log retention policy: its effect on requirement §13's history views and §17's traceability is not stated.

Convergence assessment: the revision is decision-ready. The only remaining text defect is a one-sentence editorial correction, which does not change any conclusion, classification, gate or owner decision. No further analytical revision or re-review cycle is warranted.

## R2.2 Previous Finding Resolution Assessment

| Finding ID | Original Severity | Reviewer Resolution Claimed | Independent Verification Status | Evidence | Remaining Action | Blocking |
| --- | --- | --- | --- | --- | --- | --- |
| IR-01 | CRITICAL | RESOLVED | **PARTIALLY CLOSED** | Override/exemption restored in §1, §7 (audited-exception row), §9 (override row), §17 matrix §17 row, C-03, C-11 and §20 decisions 1–2. **But §16 line 335 still says "overrides cannot bypass that rule"** | Reword §16 line 335 to state that an override is a recorded non-PASS path and does not create a PASS | No (editorial) |
| IR-02 | HIGH | RESOLVED | CLOSED | C-12, V-17, §20 decision 4, §3 matrix §3 row, §18; no stale "additional harnesses" deferral remains | Run V-17 before any 1.0 conformance claim | 1.0 gate only |
| IR-03 | HIGH | RESOLVED | CLOSED | C-08, §3 matrix §10 row ("FC manual · V automatic"), §11, §20 decisions 5–6, V-16, POC-06; no stale "never auto-switch" text remains | Run V-16 before 1.0 automatic switching | 1.0 gate only |
| IR-04 | HIGH | VALIDATION REQUIRED | CLOSED | C-13, R17, §7 PASS row, §6 matrix, §1 bullet, §20 decision 3, POC-03/V-09 | Execute V-09 negative regression case | Behaviour gate before unattended use |
| IR-05 | HIGH | VALIDATION REQUIRED | CLOSED | New §13 "Inherited permissions and trust" row, §4 matrix, C-07, V-05/V-08, §2 condition 2. Copilot saved approvals/`--add-dir`, Codex project trust, Pi project trust verified | Execute V-05 on target Ubuntu, including resume | Pre-design gate |
| IR-06 | MEDIUM | RESOLVED | CLOSED | §3 matrix §7 row, §12 attach row, §4 Claude `--bg`/`attach`; no "across all harnesses" claim remains | Qualify attach modes only if the feature is adopted | No |
| IR-07 | MEDIUM | PARTIALLY RESOLVED | CLOSED | Reproduced 93 files / 1,499 `mai-code-2-flash`+`max` lines; Codex config `gpt-6-luna`/`xhigh`; `pi --list-models` includes `deepseek/deepseek-flash`; §20 decision 7 | Account, billing and effective `-p`/`exec` attestation remain under V-01/V-02 | V-01/V-02 gates |
| IR-08 | MEDIUM | PARTIALLY RESOLVED | CLOSED | §12 reconstructed-activity row, §3 matrix §16,335 row, V-14, POC-07, §18, §20 later scope | Confirm display scope before shipping the view | No |
| IR-09 | MEDIUM | RESOLVED | CLOSED | C-14, V-10, §7 completion row, §18 optional scope, POC-08 | Execute V-10 before offering the feature | Optional feature gate |
| IR-10 | MEDIUM | VALIDATION REQUIRED | CLOSED | §10 process paragraph (pid + start time, PID reuse, orphan adoption, `/proc/<pid>/stat`), §4 resume row, §8 bullet, V-06/V-08, OS4 | Execute V-06 and V-08 | V-06 pre-design; V-08 before unattended use |
| IR-11 | MEDIUM | VALIDATION REQUIRED | CLOSED | C-11, §7 FAIL→fix row (fresh review dismissal, owner adjudication), §9, §20 decision 2, V-04 | Execute V-04 dismissal/override paths | Before unattended use |
| IR-12 | LOW | RESOLVED | CLOSED | §4 resume row and §8 bullet now apply existence/identity rules to Copilot, Pi and OpenCode V2 | Include negative cases in V-08 | No |
| IR-13 | LOW | RESOLVED | CLOSED | Header links `PROJECT_REQUIREMENTS.md`; blob matches; README stale link recorded, not edited | None (README fix outside this scope) | No |
| IR-14 | LOW | RESOLVED | CLOSED | §4 versions table labels 1.0.118 tested pin and 1.0.119 subsequent | Re-qualify on later versions | No |
| IR-15 | LOW | RESOLVED | CLOSED | §5 auth paragraph (`codex login status`, `pi auth check` verified), §12 native-store paragraph, §13 logs row, V-13 | Execute V-13 before relying on transcripts | No |
| IR-16 | MEDIUM | RESOLVED | CLOSED | §3 matrix §3,47–48 row split into FC for eligible local profiles and V for others | Per-profile account/billing under V-01/V-02 | No |
| IR-17 | MEDIUM | RESOLVED | CLOSED | §18 and §19 now separate pre-design probes, unattended-use evidence and implementation milestone acceptance (POC-09/POC-10) | Execute V-11/V-12 once runnable | No |
| IR-18 | LOW | RESOLVED | CLOSED | §13 threat model retained; §15 R16 scoped to hosting/distribution; local profile terms remain a qualification item | None | No |

### R2.2.1 Notes on the material findings

**IR-01 (PARTIALLY CLOSED).** The substantive defect — the report replacing the requirements' alternative completion paths with a strict conjunction — is fixed. The revised text now states the ordinary path, the owner-only audited exception, and the requirement that mandatory approvals, tests and criteria remain binding in no fewer than seven places. The remaining defect is a single stale sentence in §16:

> "The first-version rule is zero review findings at any severity plus passing required tests for PASS; overrides cannot bypass that rule."

Read literally, this reinstates the prohibition the owner has now removed. It should either be deleted or rewritten as: "an override does not create a PASS; it is a separate recorded non-PASS acceptance path that cannot satisfy a mandatory approval, required test or acceptance criterion by itself." Affected requirement: §§9, 17; affected report sections: §9, §16 (line 335), §17 and §20. The resolution record's "RESOLVED" claim is therefore slightly overstated for §16. This is an editorial correction; the controlling policy is unambiguous elsewhere. Resolution before system design is not required for feasibility, but the edit should precede use of the report as the design authority.

**IR-04, IR-05, IR-10, IR-11.** The original reviewer marked these "VALIDATION REQUIRED". That is correct for runtime behaviour. The **report defect** in each case is closed: the control is now specified, gated and assigned a validation action. Marking the text defect CLOSED while naming the runtime gate in the Remaining Action column distinguishes report quality from project readiness and avoids re-litigating text that is now adequate. The same distinction applies to IR-07 and IR-08: the report defect (under-credited evidence, unstated usage limits) is closed; account attestation, billing and display scope remain validation gates.

**IR-07.** The report's aggregate claim was independently reproduced: 93 `events.jsonl` files and exactly 1,499 lines containing both `mai-code-2-flash` and `max` in the same object. The report correctly limits what this proves (historical metadata, not a live `-p` turn, not billing). The Pi model the owner selected, `deepseek/deepseek-flash`, is present in the default profile and was independently observed in Round 1.

**IR-16 and IR-17.** The matrix now splits subscription reuse by profile class and moves the two implementation trials out of the pre-design gate set. Both corrections remove the defects identified in Round 1.

## R2.3 Disputed and Deferred Finding Assessment

| Item | Original position | Independent assessment | Resolution needed |
| --- | --- | --- | --- |
| R01 likelihood (model/effort substitution) | Round 1 suggested Low–Medium for the primary pair | **DISPUTE ACCEPTED.** Local config, catalogue and history establish request intent and historical acceptance, not live prompt-mode substitution. Retaining Medium with "confidence limited for live pins" is defensible. V-01 with effective-attestation evidence is the correct resolver | V-01 |
| IR-08 usage display deferral | Round 1 recommended first-version display | **DISPUTE ACCEPTED WITH NOTE.** The requirement §12 usage display is conditional on harness data; the owner has prioritised the closed loop and deferred quota detection. The report now labels usage as observed/estimated/unknown and keeps the fields when emitted. Acceptable staging, not a requirement deletion | V-14 before shipping the view |
| IR-04/05/10/11 "VALIDATION REQUIRED" | Round 1 treated them as report defects | **ACCEPTED.** Text defects are fixed; behaviour remains gated. No further report change needed | V-04/V-05/V-06/V-08/V-09 |
| IR-07 "PARTIALLY RESOLVED" | Round 1 said evidence was under-used | **ACCEPTED AND VERIFIED.** Counts reproduced; remaining unknowns are live attestation and billing | V-01/V-02 |
| IR-18 threat model | Round 1 endorsed local scope | **NO CHANGE REQUIRED.** Hosting/distribution scoping is now explicit | None |
| Round 1 IR-10 "Blocking" column | Round 1's summary table said "No (but before unattended use)" while its conditions required V-06 | **ACKNOWLEDGED AS MY INCONSISTENCY.** The revised scoping (V-06 pre-design, V-08 before unattended use) is coherent and is adopted here | None |
| Resolution record "IR-01 RESOLVED" | Reviewer claims full resolution | **PARTIALLY ACCEPTED.** Substantively correct; §16 line 335 was not propagated | Editorial edit |

No reviewer dismissal was found to be unsupported. No correction was accepted merely because the reviewer asserted it.

## R2.4 Regression and Consistency Assessment

### R2.4.1 Propagation checks performed

The following stale claims from the Round 1 snapshot were searched for and are **absent** from the revision:

- "arbitrary live TUI attachment … N across all harnesses";
- "does not hide errors, automatically retry, or automatically switch" as a blanket v1 rule;
- "additional harnesses beyond the initial three" as an open-ended deferral;
- "Any finding, including minor, means FAIL … no waiver" as the sole completion rule;
- the misspelled requirements path as the authoritative link.

The following corrected statements are present and mutually consistent across sections: strict ordinary PASS, owner-only audited exception, cumulative regression, five-harness 1.0 gate, automatic fallback at 1.0, human-directed retry, inherited-permission isolation, process identity, native transcript corroboration.

### R2.4.2 Residual inconsistency

**IR-01 residual (§16 line 335).** The only normative contradiction found. It is confined to one table row; seven other locations and all 14 owner decisions state the revised rule. Severity: LOW as a text defect (the underlying CRITICAL finding is resolved). No design conclusion changes if a reader follows the normative sections.

### R2.4.3 New claims independently checked

| New claim in the revision | Result |
| --- | --- |
| 93 Copilot event files; 1,499 lines with `mai-code-2-flash` and `max` in the same metadata object | **VERIFIED** exactly (93 files, 1,499 lines) |
| `pi auth check` supports provider/model selection and `--no-refresh` | **VERIFIED** (`pi auth --help`) |
| Codex 0.172.0 `exec resume` exposes `-c`, lacks `--sandbox`/`--profile` | **VERIFIED** |
| Copilot 1.0.118 sandboxing off by default; file edits policy-only | **VERIFIED** (`copilot help sandbox`) |
| Copilot credit limit is soft, in public preview, minimum 30 | **VERIFIED** (GitHub session-limit guide) |
| `codex login status`; Codex project trust and trusted project hooks | **VERIFIED** (`codex login --help`; config-basic/config-advanced/config-reference) |
| Pi project trust; Pi session-format documentation | **VERIFIED** (docs.pi.dev security/session-format) |
| Linux exposes group, session and start time in `/proc/<pid>/stat` | **VERIFIED** (man7) |
| Release evidence: ralphex/agent-dashboard/Agensh have multiple GitHub releases; TAKT and Ralph Workflow show none | **VERIFIED** (API: 5, 5, 4, 0, 0) |
| Codex and Pi auth-status surfaces are partial; Copilot prompt CLI has no catalog-only command | **VERIFIED** |
| Owner decisions 1–14 are recorded | **VERIFIED** (14 rows in §20) |

### R2.4.4 Minor observations (no action required)

- §21 "Evidence for the comparison" still lists C1–C5 and P1–P3 although new C6 and P4 citations are used inline in §§12–13. Harmless.
- §14's release-evidence paragraph checks ralphex, agent-dashboard, Agensh, TAKT and Ralph Workflow but not agent-arena (4 releases) or crew (1 release); its agent-arena sentence ("the evidence available here") is a scope statement, not a claim that no releases exist.
- §15 R16 uses deployment-qualified text in its Severity column ("High for affected deployment") rather than one of the table's single severity values. Cosmetic.
- §12's replacement of the earlier closing paragraph retains the substance of frontend-disconnect behaviour in the §10 table, though the explicit cross-device authorization sentence is now absent.

None of these affects a conclusion, classification or gate.

## R2.5 New Actionable Findings

### RR-01 · LOW · Raw-log retention limit is not reconciled with the history requirements

- **Affected requirement:** §13 (History and Audit: view historical prompts, error logs), §17 (complete execution history traceable); §11 (record/restore session history).
- **Affected report sections:** §13 "Logs and audit" row (line 264); §20 decision 11 (line 419); §16 audit row (line 342).
- **Remaining defect:** The report adopts a 30-day raw-log expiry and retains "acceptance records without raw logs", but never states the functional consequence: historical prompt and error-log views are bounded to the retention window, and older audit views can show only summary records. The requirement does not specify retention, so this is a legitimate owner decision, but its requirement impact is not documented.
- **Supporting evidence:** Requirement §13 lists "查看历史 Prompt" and "查看错误日志"; §17 requires complete execution history traceability. The revised report states the retention policy as a security control without a limitation note.
- **Impact:** A later dashboard/history design could promise log views the retention policy cannot support, creating a requirement mismatch discovered late.
- **Required corrective action:** Add one sentence in §13 or §20: history and audit views are bounded by the 30-day raw-log window; acceptance records, decisions and approvals persist and remain traceable. If the owner instead requires indefinite prompt/log retention, revise the decision.
- **Resolution required before system design?** No — but it must be settled before the §13 history view is designed.
- **Blocking:** No.

No other new material finding was identified. The IR-01 residual is tracked under its original ID and is not reclassified.

## R2.6 Remaining Blocking Issues

### R2.6.1 Report-level

- **None material.** IR-01's residual is a one-sentence editorial correction; RR-01 is a LOW documentation note. Neither changes a feasibility conclusion, classification, gate or owner decision.

### R2.6.2 Project-level (these are technical feasibility gates, not assessment defects)

- **V-01** — primary-pair prompt-mode model/effort attestation, entitlement and billing. *Pre-design gate.* Requires the owner to authorise the account and extra spend before a paid check.
- **V-05** — reviewer write isolation including inherited approvals/trust, hooks/plugins/MCP, shell and resume. *Pre-design gate.*
- **V-06** — process identity, orphan/PID-reuse handling, group termination or supervised adoption, duplicate-start rejection. *Pre-design gate.*
- **V-02** — Pi backup profile (`deepseek/deepseek-flash`) eligibility, effort mapping, read-only review behaviour and billing. *Gate before Pi is used as backup.*
- **V-03, V-04, V-07, V-08, V-09, V-13, V-15, POC-07** — plan interpretation, acceptance/exception semantics, error handling, resume parity, cumulative regression, transcript recovery, agent-initiated escalation, I/O and disconnect behaviour. *Gates before unattended use on real work.*
- **V-16** — automatic fallback triggers, authorisation, spend, shared quotas and finding continuity. *1.0 gate.*
- **V-17** — Claude Code and OpenCode qualification for the five-harness release gate. *1.0 gate.*
- **Paid qualification authorisation** — account, provider and maximum extra cost (owner decision 8; pending).
- **Provider allowlist and native-history settings** — per project (owner decisions 10–11).
- **Optional publication authorisation** — exact destination and outgoing history (decision 9/C-14).

## R2.7 Outstanding Validation Requirements

All experiments remain **pending**. This re-review performed no model turns; it verified text, documentation, local configuration/metadata and public source claims only.

| Validation ID | Gate stage | Current evidence | Required evidence | Owner input |
| --- | --- | --- | --- | --- |
| V-01 primary profiles | Pre-design | Config `gpt-6-luna`/`xhigh`; 1,499 `mai-code-2-flash`/`max` history lines; help surfaces | Live `exec`/`-p` runs with observed model/effort or fail-closed mismatch, usage and billing class | Account + spend cap |
| V-02 Pi backup | Before backup use | Model present in catalogue; idle RPC reproducible | Seeded read-only review with observed provider/effort, permissions, billing | Provider billing |
| V-03 plan interpretation | Before unattended use | None | Source-item disposition, amendment impact, stale-evidence block | Confirm plan reference set |
| V-04 review/exception/convergence | Before unattended use | None | Seeded defects, false-positive dismissal, owner exception, loop caps, rounds-to-convergence | Convergence targets (later) |
| V-05 reviewer isolation | Pre-design | Help/docs for saved approvals, trust, `--add-dir`, sandbox defaults | Synthetic inherited grants vs isolated role; no write through any path; resume parity | Host/role configuration |
| V-06 process/recovery | Pre-design | Static process-field docs; TAKT source | Orphan, PID reuse, group kill/adoption, duplicate start, reboot reconciliation | None |
| V-07 errors/manual switch | Before unattended use | Error-surface documentation | Replay fixtures; stop, preserve and no hidden retry/switch | None |
| V-08 exact resume/parity | Before unattended use | Resume flag surfaces verified | Existing-ID resume with candidate, account, workspace and permission checks | None |
| V-09 cumulative regression | Before unattended use | None | Step-local pass with prior-test failure blocks acceptance/publication | Confirm cadence (decision 3) |
| V-10 optional commit/push | Before exposing feature | None | Mixed-tree attribution, outgoing history, push failure, step-complete preservation | Authorise exact publication |
| V-11 dummy E2E | Implementation milestone | Fixture verified (9 tests; starter fails as intended) | Full POC-09 conditions | None |
| V-12 self-hosting | Implementation milestone | None (no implementation or confirmed PEACH plan) | Full POC-10 conditions | Confirm PEACH plan |
| V-13 transcript recovery | Before relying on it | Store formats documented and observed | Missing/truncated/rotated/mismatched cases; correlation and fail-closed | Retention settings |
| V-14 usage display | Before display ships | Usage fields exist per harness | Scope/labels; no currency or balance claim; cap semantics | Display scope |
| V-15 agent-initiated escalation | Before unattended use | Harness input mechanisms documented | In-turn request, durable pause and resume | None |
| V-16 automatic fallback | 1.0 | None | All five §10 triggers, preauthorisation, spend, shared quota, reconciliation, finding continuity | Authorise profiles/spend |
| V-17 Claude Code/OpenCode | 1.0 | Documentation/source only; not installed | Role qualification per adapter | None |

## R2.8 Human Decisions Required

Recorded decisions 1–14 are accepted and consistent. The following inputs remain open:

1. **Paid qualification authorisation (decision 8).** Specify account, provider and maximum extra cost before V-01/V-02 live turns.
2. **Provider allowlist per project (decision 10).** Needed before any content leaves the host.
3. **Native history settings (decision 11).** Needed for V-13 and for the retention rule.
4. **Retention vs history (RR-01).** Confirm that a 30-day raw-log window is acceptable given requirement §13's prompt/error-log history view, or state a longer retention for those records.
5. **Optional publication (decision 9 / C-14).** Authorise exact destination and outgoing range when the feature is used.
6. **Plan and criteria authority.** Confirm the PEACH plan and which acceptance criteria require human judgment before V-12 and the first real step.
7. **Later-scope targets.** Review error/convergence targets, tolerated state loss, VS Code/SSH/live-attach mode, and usage display/caps before the corresponding features.

## R2.9 Updated Review Quality Verdict

**PASS.**

The revision resolves the material defects identified in Round 1 and is sufficiently accurate, complete and internally consistent to support requirement refinement and system design. The remaining items are:

- **IR-01 residual (LOW):** one stale sentence in §16 that must be reworded so it does not restate the superseded no-override rule. The controlling policy is consistent in §1, §7, §9, §17 and §20.
- **RR-01 (LOW):** a one-sentence limitation note about the 30-day raw-log retention.

Both are editorial. Neither changes a feasibility classification, a gate, an owner decision or a technical conclusion. This verdict is a materiality judgment: a competent reader following the normative sections and §20 would not implement the superseded rule.

The PASS does not require another review round. The two edits should be made before the report is cited as the design authority, and can be made during design kickoff.

## R2.10 Updated Independent Project Feasibility Verdict

**GO WITH CONDITIONS.**

The project-level position is unchanged from Round 1 but now rests on a corrected assessment:

- **Feasible:** local single-operator plan execution with cross-agent review, exact-session fix loops, human gates, cumulative regression checks, audited exceptions and resumable state, using the qualified Codex/Copilot/Pi profiles.
- **Not established:** prompt-mode effective-model attestation and billing (V-01), Pi backup eligibility (V-02), reviewer isolation under inherited permissions (V-05), process identity/recovery (V-06), and all unattended-use controls.
- **Retained 1.0 requirements:** five harnesses (V-17), authorised automatic fallback (V-16) and conformance gates in §17.
- **No new requirement weakening:** the revision preserves §3, §9, §10, §16, §17 and §19 and records the staged policies as owner decisions rather than as silent scope reductions.

**Conditions for proceeding to system design:**

1. Apply the two editorial corrections (IR-01 residual, RR-01) before using the report as the design authority.
2. Apply owner decisions 1–14 and obtain the pending paid-qualification, provider-list and history-settings inputs.
3. Establish V-01, V-05 and V-06 evidence on the intended Ubuntu host before design authorisation, or record an owner-approved substitution or role block.
4. Qualify V-02 before relying on Pi as the backup reviewer.
5. Keep V-03, V-04, V-07, V-08, V-09, V-13, V-15 and the applicable POC-07 checks as gates before any unattended run on real work.
6. Retain V-16 and V-17 as 1.0 conformance gates; do not claim full-scope support before they pass.

A PASS on report quality is not an approval to begin system design unconditionally. The report is trustworthy; the technical gates remain.

## R2.11 Re-review Evidence and References

- **Requirements:** `docs/PROJECT_REQUIREMENTS.md`, blob `2dada6c7fde720d0c09e5a8e4c1fc167722b868b` (unchanged; `git hash-object`).
- **Revised assessment:** `docs/FEASIBILITY_REVIEW.md` (479 lines; header dated 3 December 2026).
- **Resolution record:** `docs/FEASIBILITY_FINDINGS_RESOLUTION.md` (116 lines).
- **Local checks (2026-12-03):** Copilot session metadata (93 `events.jsonl` files; 1,499 lines with `mai-code-2-flash` + `max`); `pi auth --help`; `copilot help {sessions,limits,sandbox}`; `codex exec resume --help`; `codex login --help`; `~/.codex/config.toml` keys; `~/.codex/models_cache.json`.
- **Release APIs:** `gh api`/REST for ralphex (5), agent-dashboard (5), Agensh (4), agent-arena (4), crew (1), TAKT (0), Ralph Workflow (0).
- **Documentation:** GitHub Copilot session-limit guide (soft limits, public preview, minimum 30); Codex config-basic/config-advanced/config-reference; `docs.pi.dev/latest/{security,session-format,cli}`; `man7.org` `/proc/<pid>/stat`; Claude Code CLI and legal pages.
- **Limitations:** no live model turn, no permission probe against the real profile, no product end-to-end run, and no installation of Claude Code/OpenCode. Claude Code and OpenCode remain documentation/source-verified only.
