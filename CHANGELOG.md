# Changelog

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
