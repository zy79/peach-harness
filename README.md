# PEACH

**P**lan **E**xecution and **A**gent **C**ross-review **H**arness

> One Plan. Multiple Agents. Cross-Reviewed Code.

```text
                 ,--.
                /   /  _
               /___/.-' /
                  |/___/
             .----'----.
           .'     |     '.
          /       |       \
         |   PLAN | BUILD  |
         |        |        |
          \ REVIEW & FIX  /
           '.     |     .'
             '---------'

                P E A C H
```

PEACH is a planned open-source, harness-agnostic coding orchestrator that turns an existing implementation plan into a controlled, multi-agent development workflow. It coordinates coding, independent cross-agent review, iterative fixes, human decisions, and session handovers until the plan's completion criteria are met.

Rather than building another coding agent, PEACH aims to orchestrate the tools developers already use, including Codex, GitHub Copilot, Pi, Claude Code, and OpenCode.

> **Project status:** Early-stage design. The capabilities described below are project goals, not claims of implemented or tested functionality. Installation and usage instructions will be added once a working release is available.

## Why PEACH?

Coding agents can implement a detailed plan, but developers often still need to manually copy prompts between tools, request independent reviews, relay findings, manage sessions, and decide when to move to the next step.

PEACH aims to automate that coordination while keeping developers in control of the plan, agent selection, review standards, and important decisions.

- **Plan-driven:** Work through an existing Markdown implementation plan, one step at a time.
- **Cross-agent review:** Use an independent agent to check the implementation against the original requirements.
- **Harness-agnostic:** Choose the coding and reviewing tools independently, without locking the workflow to a single vendor.
- **Human-in-the-loop:** Pause for approvals, choices, clarifications, and escalations when necessary.
- **Observable and resumable:** Inspect progress, agent output, review findings, and execution history; resume interrupted workflows safely.

## How It Works

```text
                    +------------------------+
                    | Implementation Plan.md |
                    +-----------+------------+
                                |
                                v
                    +------------------------+
                    | Identify / confirm     |
                    | ordered plan steps     |
                    +-----------+------------+
                                |
             +----------------->v
             |      +------------------------+
             |      | Implement current step |
             |      | New coding session     |
             |      +-----------+------------+
             |                  |
             |                  v
             |      +------------------------+
             |      | Generate review prompt |
             |      +-----------+------------+
             |                  |
             |                  v
             |      +------------------------+
             |      | Independent review     |<--------+
             |      | Fresh reviewer session |         |
             |      +-----------+------------+         |
             |                  |                      |
             |         +--------+--------+             |
             |         |                 |             |
             |       PASS              FAIL            |
             |         |                 |             |
             |         |       +---------v----------+  |
             |         |       | Resume coder       |  |
             |         |       | Fix and re-prompt  +--+
             |         |       +--------------------+
             |         v
             |      +------------------------+
             |      | Human gate, if required |
             |      +-----------+------------+
             |                  |
             |                  v
             |      +------------------------+
             |      | Mark step complete     |
             |      +-----------+------------+
             |                  |
             |           More steps?
             |            /       \
             |          YES        NO
             |           |          |
             |           v          v
             |   +-----------+  +--------------------+
             +---+ Handover  |  | Final validation   |
                 | next step |  | Completion report  |
                 +-----------+  +--------------------+
```

Human decisions and inputs may also be required **before or during** implementation. A rejected human review returns the step to the fix-and-review loop. Errors, unresolved findings, or exhausted review limits pause the workflow rather than being treated as a pass.

### Session Lifecycle

```text
Step 1: Coding session A
  Implement -> Review R1 (FAIL) -> Resume A / Fix
            -> Review R2 (PASS) -> Handover
                                      |
                                      v
Step 2: Coding session B (new)
  Implement -> Review R3 (PASS) -> Handover
                                      |
                                      v
Step 3: Coding session C (new)
  ...
```

Each implementation step starts a fresh coding session. Fixes and handover generation resume that step's original session. Review sessions are independent by default, and subsequent reviews must verify outstanding findings. Cross-harness switching uses explicit handover context rather than assuming native sessions are interchangeable.

## Target Harnesses

PEACH is intended to use official CLI or programmatic interfaces and existing authentication where supported.

| Harness | Planned role support |
| --- | --- |
| OpenAI Codex | Coding, review, planning |
| GitHub Copilot | Coding, review |
| Pi | Coding, review |
| Claude Code | Coding, review, planning |
| OpenCode | Coding, review |

Harness, provider, model, and reasoning effort should be independently configurable for each role. Support will depend on the installed harness version, model capabilities, authentication, and account entitlements. PEACH will not require a separate model API where an existing harness supports the requested operation.

An example intended configuration is Codex with GPT-6 Luna (Extra High) for implementation, GitHub Copilot with MAI Code 2 Flash (Max) for review, and Pi with a configured DeepSeek or GLM model as a backup reviewer. Exact model identifiers and effort levels must be validated against the installed harnesses.

## Planned Capabilities

| Area | Goals |
| --- | --- |
| Plan management | Markdown plans, ordered steps, dependencies, acceptance criteria, human gates, plan-change detection |
| Execution | Automated implementation, independent review, iterative fixes, next-step prompt generation |
| Quality gates | Explicit PASS/FAIL, actionable findings, tests, final validation, convergence limits |
| Session management | Exact-session resume, fresh sessions per step, cross-harness handover |
| Human control | Approve, reject, choose, clarify, pause, take over, and explicitly override with an audit trail |
| Agent fallback | Authorized backup agents for quota exhaustion or service failures; retain unresolved findings |
| Recovery | Persistent progress, interruption recovery, workspace-change detection |
| Observability | Live agent output, current step, model, session, findings, test results, history |
| Integration | Standalone CLI, VS Code tasks, Remote SSH, and web dashboard |
| Multi-project support | Isolated state and logs, concurrent independent workspaces, protection from conflicting writers |

## Developer Control and Observability

PEACH is intended to run independently of the target repository without requiring automation code to be added to that repository. A CLI and VS Code integration will provide lightweight access, while an optional web dashboard will provide a central view of execution.

```text
+------------------------------------------------------------------+
| PEACH                         Project A | Step 4/12 | REVIEWING  |
+--------------------+---------------------+-----------------------+
| PLAN               | CODING AGENT        | REVIEW AGENT          |
|                    |                     |                       |
| [x] 01 Foundation  | Codex               | Copilot               |
| [x] 02 Data model  | Luna / xhigh        | MAI Code 2 Flash / max|
| [x] 03 Repository  | Status: IDLE        | Status: RUNNING       |
| [>] 04 API         |                     |                       |
| [ ] 05 Integration | > Tests completed   | > Inspecting diff     |
| [ ] 06 Validation  | > Prompt generated  | > Checking findings   |
|                    |                     | > Review round 2      |
+--------------------+---------------------+-----------------------+
| [Pause] [Resume] [Stop] [Takeover]           Human requests: 0    |
+------------------------------------------------------------------+
```

*Conceptual dashboard mockup, not a screenshot of an implemented application.*

## Safety and Quality Principles

- The original implementation plan remains the source of truth; agents must not silently skip, merge, or reorder steps.
- Reviewers inspect actual code and acceptance criteria independently and do not modify project source code without authorization.
- Invalid output, timeouts, and failed reviews must never be interpreted as a pass.
- Review failures trigger fixes, not reviewer shopping. Fallback is reserved for authorized availability or service failures.
- Required human approvals cannot be bypassed; explicit overrides remain distinguishable from automated review passes.
- Review loops must have configurable limits and escalation paths.
- Existing user changes must be protected. Destructive operations, commits, pushes, and Git history changes require authorization.
- Workflow completion requires all necessary steps, reviews, approvals, tests, and final validation, with any permitted exceptions recorded explicitly.
- Existing credentials remain under the relevant harness's control where possible; logs and outputs should not expose secrets.

## Project Direction

The project is intended to be built as an independent Python application with an optional TypeScript web frontend. The core execution workflow should run without a browser or VS Code being open. The design should remain extensible so new harnesses, models, agent roles, and workflows can be added without rewriting the core orchestration logic.

### Roadmap

- [ ] Define requirements and architecture.
- [ ] Integrate initial harnesses and validate CLI capabilities.
- [ ] Implement plan execution, cross-review, iterative fixes, and session handover.
- [ ] Add human gates, persistence, recovery, and authorized fallback.
- [ ] Add real-time monitoring, CLI controls, and VS Code integration.
- [ ] Build the web dashboard and expand harness support.
- [ ] Add comprehensive tests, documentation, and release packaging.

The roadmap is indicative; detailed design and implementation sequencing remain to be defined.

## Documentation

- [Project Requirements](docs/PROJECT_REQUIREMENTS.md) — detailed functional and non-functional requirements.

## Inspiration

PEACH is intended to be developed independently while learning from existing open-source projects, including [ralphex](https://github.com/umputun/ralphex), [TAKT](https://github.com/nrslib/takt), [crew](https://github.com/dichovsky/crew), [agent-dashboard](https://github.com/dustinblack/agent-dashboard), [Ralph Workflow](https://github.com/Ralph-Workflow/Ralph-Workflow), and [Agent Arena](https://github.com/Jackallink/agent-arena).

These are research references, not claimed dependencies or code integrations. Any reuse of source code must respect its applicable license and attribution requirements.

## License

This project is licensed under the MIT License.

---

**PEACH — Plan Execution and Agent Cross-review Harness**

*Build with one agent. Review with another. Keep the developer in control.*
