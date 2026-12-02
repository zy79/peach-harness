# PEACH — Project Requirements

**Full name:** Plan Execution and Agent Cross-review Harness  
**Repository:** `peach-harness`  
**Tagline:** One Plan. Multiple Agents. Cross-Reviewed Code.

## 1. 项目定位（Project Objective）

开发一个独立、可复用、开源的 Coding Harness，能够基于详细的 Implementation Plan，调度不同的 Coding Agent，实现自动化的代码开发、交叉审查、迭代修复和人工介入，直至整个 Plan 执行完成。

核心特征：

- Plan-driven Execution
- Multi-harness Orchestration
- Cross-agent Code Review
- Iterative Implementation and Refinement
- Session Management
- Human-in-the-loop
- Real-time Observability
- Resumable Execution

## 2. 基本要求（General Requirements）

- 作为独立项目开发，不依赖任何现有业务项目。
- 可以在不同的 Git Repository 和 Workspace 中复用。
- 不需要在目标项目中添加自动化相关代码或配置文件。
- 后端使用 Python。
- Web 前端可以使用 TypeScript。
- 支持 Ubuntu 和 VS Code 开发环境，包括 Remote SSH。
- 支持独立 CLI、VS Code Task 和 Web 界面操作。
- 核心功能不依赖 Web 前端持续运行。
- 可以参考现有开源项目的成熟功能，但不强制基于某一个项目进行 Fork。

## 3. 多 Harness 支持（Multi-Harness Support）

支持主流 Coding Harness，包括但不限于：

- OpenAI Codex
- GitHub Copilot
- Pi
- Claude Code
- OpenCode

具体要求：

- 使用各 Harness 官方提供的 CLI 或程序化接口。
- 支持 Harness 已有的订阅、OAuth 和 API Key 配置。
- 不强制用户额外购买 LLM API。
- 不绑定特定模型、模型供应商或 Harness。
- 支持不同 Harness 之间的协作。
- 支持未来添加新的 Harness。
- 支持检测 Harness 的安装状态、认证状态和可用能力。
- 支持各 Harness 提供的 Session 管理能力。

## 4. Agent 配置（Agent Configuration）

- Coding Agent 和 Review Agent 可以独立配置。
- 每个 Agent 可以独立选择 Harness。
- 每个 Agent 可以独立选择 Model Provider、Model 和 Thinking Level。
- 支持不同 Harness 使用不同的模型参数。
- 支持保存和复用 Agent 配置。
- 支持针对不同项目使用不同的 Agent 组合。
- 支持为 Coding Agent 和 Review Agent 配置备用 Agent。
- 不允许在未经用户授权的情况下自动更换模型或降低 Thinking Level。

当前主要使用场景：

| Role | Harness | Model | Thinking Level |
|---|---|---|---|
| Coding Agent | Codex | GPT-6 Luna | Extra High |
| Review Agent | GitHub Copilot | MAI Code 2 Flash | Max |
| Backup Reviewer | Pi | DeepSeek / GLM 等 | 可配置 |

## 5. Implementation Plan 管理（Plan Management）

- 接受现有的 Markdown Implementation Plan。
- 不要求所有 Plan 遵循完全相同的 Markdown 格式。
- 能够识别 Plan 中的 Phase、Step、Sub-step 和任务。
- 能够识别任务之间的依赖关系。
- 能够识别每个 Step 的需求、约束和 Acceptance Criteria。
- 能够识别需要人工审查、选择或输入的步骤。
- 保留原始 Plan 的任务粒度和执行顺序。
- 原始 Implementation Plan 始终作为需求的最终依据。
- 支持在正式执行前查看和确认识别出的任务列表。
- 不允许擅自跳过、合并、删除或重新排列任务。
- 能够检测 Plan 在执行期间发生的变化。

## 6. 自动化执行流程（Automated Execution Workflow）

系统需要自动完成目前由人工操作的完整流程：

1. 读取并理解 Implementation Plan。
2. 确定当前需要执行的 Step。
3. 生成当前 Step 的 Implementation Prompt。
4. 创建新的 Coding Agent Session。
5. Coding Agent 完成当前 Step 的 Implementation。
6. Coding Agent 生成 Review Prompt。
7. 将 Review Prompt 自动传递给独立的 Review Agent。
8. Review Agent 审查实际代码并返回 PASS 或 FAIL。
9. 如果 FAIL，提供具体需要修复的问题。
10. 将 Review Findings 自动传递给原来的 Coding Agent Session。
11. Coding Agent 验证并修复问题。
12. Coding Agent 生成更新后的 Review Prompt。
13. Review Agent 重新审查。
14. 重复上述 Review/Fix 流程，直到通过或需要人工介入。
15. 完成当前 Step 所需的人工审批。
16. Coding Agent 生成下一步的 Implementation Prompt 和 Handover Context。
17. 创建新的 Coding Agent Session 执行下一步。
18. 重复以上流程，直到整个 Implementation Plan 完成。
19. 执行最终验证并生成完成报告。

## 7. Session 管理（Session Management）

- 每个 Implementation Step 使用独立的 Coding Agent Session。
- 当前 Step 的 Implementation、Fix 和 Handover 应保留在同一个 Coding Agent Session 中。
- Review FAIL 后能够准确恢复对应的 Coding Agent Session。
- 每轮 Review 默认使用新的独立 Reviewer Session。
- 不同 Step 之间通过 Implementation Prompt 和 Handover Context 传递必要信息。
- 避免整个 Implementation Plan 长期使用同一个 Session，造成 Context 不断膨胀。
- 支持记录、查看和恢复历史 Session。
- 支持在更换 Harness 时通过 Handover Context 继续工作。
- 支持用户在暂停自动化后人工接管 Session。

## 8. 独立交叉审查（Independent Cross-Agent Review）

- Coding Agent 和 Review Agent 必须具有独立的角色和上下文。
- 支持不同 Harness、不同 Provider 或不同 Model 之间的交叉审查。
- Coding Agent 负责 Implementation 和 Fix。
- Review Agent 负责独立审查，不直接修改业务代码。
- Reviewer 必须能够检查实际代码，而不是仅根据 Coding Agent 的描述作出判断。
- Reviewer 必须参考原始 Plan、当前 Step 的 Requirements 和 Acceptance Criteria。
- 每个 Implementation Step 必须独立接受 Review。
- Review 必须提供明确的 PASS 或 FAIL 结论。
- FAIL 时必须提供具体、可执行的 Findings。
- 新一轮 Review 必须验证之前发现的问题是否已经解决。
- 不允许因为 Reviewer 持续返回 FAIL 而自动更换 Reviewer 来获得 PASS。
- 不允许将 Review 执行失败、超时或无效结果视为 PASS。

Review 范围应包括：

- Requirements Completeness
- Functional Correctness
- Logic Errors
- Security Issues
- Regression Risks
- Edge Cases
- Test Coverage
- Architectural Consistency
- Acceptance Criteria Compliance
- Unnecessary or Out-of-scope Changes

## 9. 人工介入（Human-in-the-Loop）

人工介入必须是系统的原生功能。

| 类型 | 要求 |
|---|---|
| Human Review | 用户审查 Implementation Result |
| Human Approval | 用户批准或拒绝当前 Step |
| Human Decision | 用户从多个方案中作出选择 |
| Human Input | 用户补充必要信息或需求 |
| Human Escalation | Agent 无法继续时请求人工指导 |
| Human Takeover | 用户暂停自动化并接管 Agent |
| Human Override | 用户明确覆盖自动化判断，并记录原因 |

其他要求：

- 支持 Plan 中预先定义的人工审批和决策步骤。
- 支持 Agent 在执行过程中主动提出人工介入请求。
- 等待人工响应时暂停相关 Workflow。
- 人工响应后能够恢复原有 Session 和执行上下文。
- 人工拒绝后，能够将 Feedback 传递给 Coding Agent 进行修复。
- 人工要求的修复完成后，需要重新经过自动 Review。
- 不允许自动跳过 Plan 中明确要求的 Human Approval。
- 支持配置每个 Step、每个 Phase 或整个 Plan 的人工审批策略。
- 人工 Override 与 Agent Review PASS 必须明确区分。
- 所有人工决策和审批必须可以追溯。

## 10. Agent Fallback（备用 Agent）

- 支持为每个 Agent Role 配置一个或多个备用 Harness 或 Model。
- 当主要 Agent 无法使用时，可以切换至备用 Agent。
- 支持手动切换和用户授权的自动切换。
- 支持因以下原因触发 Fallback：
  - 使用额度耗尽。
  - 订阅失效。
  - 模型不可用。
  - Harness 不可用。
  - 持续的服务错误。
- 切换 Agent 后必须保留当前 Step 的需求、执行状态和相关上下文。
- Review Agent 切换后必须继续验证此前未解决的 Findings。
- 不允许因 Review FAIL 而触发 Fallback。
- 涉及额外 API 费用的 Fallback 必须经过用户授权。

## 11. 状态管理与断点恢复（State Management and Recovery）

- 持久化整个 Implementation Plan 的执行进度。
- 记录每个 Step 的执行状态。
- 记录当前 Workflow 所处的阶段。
- 记录所有相关 Agent Session。
- 记录 Review 次数、Findings 和 Review Verdict。
- 记录待处理的人工介入请求。
- 支持暂停、继续、停止和恢复。
- 支持在以下情况发生后恢复执行：
  - VS Code 关闭。
  - Web 页面关闭。
  - SSH 连接中断。
  - 网络错误。
  - CLI 执行失败。
  - Agent 额度耗尽。
  - 系统重启。
- 恢复时不应重复执行已经通过验收的 Steps。
- 恢复时不能丢失未完成的任务和 Findings。
- 能够识别中断期间发生的代码或 Plan 变化。
- 避免重复修改或覆盖用户已有工作。

## 12. 实时监控（Real-time Observability）

用户必须能够实时了解系统正在做什么，而不是只能等待最终结果。

需要显示：

- 当前正在执行的项目。
- 当前 Implementation Plan。
- 整体 Plan 完成进度。
- 当前 Phase 和 Step。
- 当前执行阶段，例如 Implementation、Review、Fix 或 Handover。
- 当前正在运行的 Harness。
- 当前使用的 Provider、Model 和 Thinking Level。
- 当前 Agent Session ID。
- 当前 Review Round。
- CLI 实时输出。
- Agent 执行的工具操作和命令（在 Harness 支持的范围内）。
- 文件修改情况。
- 测试执行情况。
- Review Findings 和 Verdict。
- Agent 切换和 Fallback 状态。
- 当前错误、阻塞原因和人工介入请求。
- Token Usage 和费用信息（在 Harness 提供相关数据的情况下）。

支持分别查看 Coding Agent 和 Review Agent 的实时输出，并明确区分 Running、Idle、Waiting、Blocked 和 Failed 等状态。

## 13. Web 用户界面（Web Dashboard）

Web 界面需要支持以下功能：

### Project Management

- 添加和管理不同项目。
- 选择 Workspace。
- 选择 Implementation Plan。
- 查看历史执行记录。

### Workflow Monitoring

- 查看整个 Plan 的任务列表。
- 查看每个 Step 的执行状态。
- 查看当前正在运行的 Agent。
- 查看实时 CLI 输出。
- 查看 Review/Fix 迭代过程。
- 查看整体执行进度。

### Agent Configuration

- 选择 Harness。
- 选择 Provider 和 Model。
- 选择 Thinking Level。
- 配置 Coding Agent 和 Review Agent。
- 配置备用 Agent。
- 管理不同的 Agent Profile。

### Workflow Control

- Start
- Pause
- Resume
- Stop
- Retry
- Manual Takeover

### Human-in-the-Loop

- 接收人工审批请求。
- 查看 Implementation Summary 和 Review Results。
- Approve 或 Reject。
- 选择实现方案。
- 输入补充需求和 Feedback。
- 处理 Agent Escalation。

### History and Audit

- 查看历史 Prompt。
- 查看 Implementation Results。
- 查看 Review Findings。
- 查看 Session History。
- 查看测试结果。
- 查看错误日志。
- 查看人工审批和决策记录。

## 14. VS Code 集成（VS Code Integration）

- 支持从 VS Code 启动整个 Implementation Workflow。
- 支持自动识别当前打开的 Workspace。
- 支持选择当前项目中的 Implementation Plan。
- 支持全局配置，不要求每个项目重复配置。
- 支持查看当前执行进度。
- 支持查看不同 Agent 的实时 CLI 输出。
- 支持暂停、恢复和停止任务。
- 支持人工接管 Agent Session。
- 支持 Remote SSH 环境。
- 关闭 VS Code 不应必然终止正在执行的 Workflow。

## 15. 多项目支持（Multi-Project Support）

- 支持管理多个独立项目。
- 支持不同项目同时执行不同的 Implementation Plan。
- 不同项目的 Agent Session、执行状态、日志和配置相互隔离。
- 支持每个项目单独选择 Agent 组合。
- 支持独立暂停和恢复不同项目。
- 防止多个 Workflow 同时修改同一个 Workspace 而产生冲突。

## 16. 可靠性与安全（Reliability and Safety）

- 支持配置最大 Review/Fix 循环次数。
- 能够检测重复 Findings 和无法收敛的 Review Loop。
- 支持超时、重试和错误处理。
- 遇到无法解决的问题时能够暂停并请求人工介入。
- 不允许 Agent 擅自跳过未完成的 Step。
- 不允许 Agent 擅自扩大当前 Implementation Scope。
- 不允许 Reviewer 未经授权修改代码。
- 不允许未经授权执行破坏性操作。
- 不允许覆盖或丢弃用户已有的代码修改。
- 不允许未经授权自动 Commit、Push 或修改 Git History。
- 支持使用各 Harness 的权限控制能力。
- 支持配置额度或费用限制。
- 不允许因 CLI 错误或无效输出而错误推进 Workflow。

## 17. 验收与完成条件（Completion Criteria）

只有满足以下条件，才能将整个 Implementation Plan 标记为完成：

- 所有原始 Implementation Steps 已完成。
- 所有必要的独立 Agent Reviews 已通过，或存在明确记录的人工 Override。
- 所有必须的 Human Approval 已完成。
- 所有阻塞性的 Review Findings 已解决或获得明确豁免。
- 所有必要的测试和 Acceptance Criteria 已满足。
- 最终验证已完成。
- 完整的执行历史可以追溯。
- 已生成最终 Implementation Report。

## 18. 可扩展性与可维护性（Extensibility and Maintainability）

- 新增 Harness 不应要求重新设计核心 Workflow。
- 新增 Model 或 Provider 不应影响现有功能。
- 支持未来增加新的 Agent Role，例如 Planner、Tester、Security Reviewer 和 Final Validator。
- 支持未来增加不同类型的 Coding Workflow。
- 支持自定义 Implementation Prompt、Review Prompt、Fix Prompt 和 Handover Prompt。
- 支持用户自定义 Review 标准和人工审批策略。
- 保持项目轻量，避免不必要的框架依赖。
- 具备充分的自动化测试和使用文档。

---

## 项目的一句话定义

> A plan-driven, harness-agnostic coding orchestration platform that automates multi-step implementation, independent cross-agent review, iterative refinement, session handover, and human-in-the-loop decision-making, with real-time monitoring and resumable execution.

## 需求范围说明

本文件作为 Requirements Specification，暂不限定具体架构、数据库、通信协议、状态机实现方式或前端框架。

Python 后端、多 Harness 支持、Plan 驱动、交叉 Review、Session 管理、人工介入和实时监控属于核心需求；多项目并行、费用统计、额外 Agent Role 等属于扩展需求，后续可以再划分 Must-have、Should-have 和 Nice-to-have。

文中所列模型及 Thinking Level 为目标配置，其实际可用性需要在实现时根据对应 Harness 和用户账户验证。
