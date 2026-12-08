# Project instructions

- Follow PEP 8 and the style already used in the project. Prefer clear names and simple, readable code.
- Add accurate type hints to new or changed public functions and interfaces where practical.
- Write clear, detailed docstrings for modules, classes, and functions to explain their purpose, behavior, inputs, outputs, and important constraints or failures where applicable. Add clear comments that explain non-obvious logic, design decisions, and recovery behavior to help readers understand the code.
- Keep changes focused and reuse existing project patterns. Prefer the standard library over adding dependencies when it fits.
- Include the creation date in the filename of each new documentation file, using the `YYYYMMDD` format (for example, `xxx_20261203.md`).
- Add or update tests when changing behavior. Follow the project's existing test framework and run the relevant checks available in the repository.
- After each implementation or fix, the implementing agent must review its own changes against the task, acceptance criteria, risks, and relevant tests. Fix any actionable issues and repeat self-review until no further issues are found before handing the candidate to an independent review agent. If an issue cannot be resolved, report the blocker rather than presenting the candidate as ready for review. Self-review does not replace independent review or its acceptance criteria.
- Handle errors explicitly. Avoid silently swallowing exceptions or using broad exception handlers without a clear reason.
- Maintain `CHANGELOG.md` with dated, per-file entries for project changes, including changes to the changelog itself.

## Project Context Management

- Read `docs/PROJECT_CONTEXT.md` at the start of each session.
- Verify the current project status against authoritative
  documents, review results, and repository state.
- Treat `PROJECT_CONTEXT.md` as a summary, not a source of truth.
- Only the Technical Advisor / Workflow Coordinator may update
  `PROJECT_CONTEXT.md`, unless explicitly authorized otherwise.
- Update it after material changes to project progress, review
  verdicts, human decisions, blockers, or next actions.
- Keep it concise and reference existing documents rather than
  duplicating their contents.
- When a task is completed, verify its deliverables, determine
  the next appropriate action, update the context, and provide
  a ready-to-use prompt for the responsible agent.
- Do not execute the next task without explicit authorization.
- Do not repeat completed reviews without material justification.

## Active Implementation Workflow

If `.reviews/EXECUTION_STATE.md` exists and indicates
an active implementation workflow:

- Read `.reviews/WORKFLOW.md` and
  `.reviews/EXECUTION_STATE.md` before continuing work.
- Treat WORKFLOW.md as the authoritative workflow
  instructions for the active task.
- Resume from the last recorded execution state.
- Re-read these files after context compaction or
  session interruption.
- Re-read the workflow before each independent review,
  remediation cycle, and implementation step transition.
- Never rely solely on conversation history.
- Never bypass quality gates or reset review counters.
- Update execution state at every workflow checkpoint.