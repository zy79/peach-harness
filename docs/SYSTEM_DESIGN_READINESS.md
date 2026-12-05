# PEACH 系统设计就绪评估

2026-12-03（Australia/Melbourne）

**系统设计就绪状态：READY FOR SYSTEM DESIGN。** 独立闭合审查的证据结论为 PASS，就绪结论为 READY；该结论受已记录证据范围及后续资格门槛约束。

独立需求审查质量为 **PASS**，Round 2 项目可行性为 **GO WITH CONDITIONS**。A-03 已批准整稿，V-01、V-05、V-06 已通过，随后独立闭合审查确认可以进入系统设计。[独立闭合审查](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md) · [技术验证结果](TECHNICAL_VALIDATION_RESULTS.md)

## 设计前阻塞

| Blocker ID | Original Condition | Resolution Action | Evidence | Current Status | Remaining Blocker |
| --- | --- | --- | --- | --- | --- |
| A-03 | Owner 批准完整需求候选 §§1–19，明确有效基线。RIR-01、Round 2 R2.9–R2.10 | Owner 于 2026-12-03 选 A，批准 Git blob `372d07cdc8fa803d20b8b36db569e32639934f9c` 为正式需求基线 | [台账](HUMAN_DECISIONS.md#a-03-最终需求文稿) · [RIR-01](REQUIREMENTS_INDEPENDENT_REVIEW.md#rir-01-details) | RESOLVED | 无，本项已闭合 |
| V-01 | 主力 Codex 和 Copilot 的实际模型、档位、权益及计费可验证。需求 §§3–4、12、16，C-01、R01/R02、IR-07/16 | 两个主力 Profile 均完成一次合成请求，原生事件及订阅用量已记录 | [V-01](TECHNICAL_VALIDATION_RESULTS.md#4-v-01-结果) | RESOLVED | 无，本项已闭合 |
| V-05 | 初始 Reviewer 在继承批准和启用工具下仍只读准确候选。需求 §§8、16，C-07、R08/R09、IR-05 | Copilot 原生 sandbox 在合成及当前仓库路径、显式可信目录、最大启用工具和精确 session resume 中，view 读 marker 成功；apply_patch、Bash 及子进程均无法写候选、Git 和无关路径；scratch 可写。保存审批文件不存在，当前仓库无 hooks、插件或 agents，组织禁用 MCP | [V-05](TECHNICAL_VALIDATION_RESULTS.md#5-v-05-结果) | RESOLVED | 后续 launcher 必须管理用户级只读规则、初始／恢复均显式 sandbox；无法应用时 fail closed。外层 Bubblewrap 仅作原生方案不满足时的后备 |
| V-06 | 崩溃、身份错配和重启时阻止重复写入并保留未完成修改。需求 §§6、11、15–16，C-06、R05/R06、IR-10 | 本地进程探针和 Ubuntu 24.04.5 持久 guest 的 reboot/power-cycle 均通过；boot ID 改变后进入 `needs_reconciliation`，无自动重启或旧 PID 信号，候选保留 | [V-06](TECHNICAL_VALIDATION_RESULTS.md#6-v-06-结果) | RESOLVED | 无本项设计前阻塞。实体宿主机断电及存储故障未测试，保留为后续运行风险 |

A-02 仅在必须改变受阻 Profile、角色或范围时提交 Owner。真实模型请求必须先满足适用的订阅预检和授权。[A-01、A-02](HUMAN_DECISIONS.md#2-待决项细节)

## 按 Round 2 条件核对

以下编号对应[独立审查 Round 2 R2.10](FEASIBILITY_INDEPENDENT_REVIEW.md#r210-updated-independent-project-feasibility-verdict)。按条件适用的阶段分别判断。项目目前的设计前门槛不能用发布计划或口头确认代替。

| R2.10 条件 | 状态 | 证据和余项 | 类型／截止 |
| --- | --- | --- | --- |
| 1. IR-01、RR-01 的文字更正 | CORRECTED · 待独立核对 | 可行性报告 §16 已区分普通 PASS 和非 PASS 人工接受；§13 已说明 30 天原始日志窗口与保留的审计记录。正式基线 §§9、11、13、17 仍为准。 | 原始文字问题已修正；历史视图具体字段及原生历史设置仍分别待 B-03、DC-01。 |
| 2. 落实 14 项决定及待补运行输入 | PARTIALLY SATISFIED | 14 项结果已逐项映射，HD-07 采用 Owner 指定的 Pi 模型，整稿 A-03 已批准。A-01 已明确使用本机订阅内的额度，Codex 和 Copilot 均已有运行及用量记录。 | B-02 与 DC-01 属对应操作前的输入。 |
| 3. V-01、V-05、V-06 的目标机证据或适用处置 | SATISFIED | V-01、V-05 和 V-06 均为 PASS。 | 设计前技术门槛已通过；后续配置或版本变化时重验适用项目。 |
| 4. 使用 Pi 备用前完成 V-02 | UNSATISFIED（按角色） | 模型 `deepseek/deepseek-flash` 已选定并有目录证据，实际思考档位、账号、计费和 Review 权限未证实。 | B-01 与 V-02 在依赖 Pi 之前完成。未阻断仅采用已验证主力组合的设计前资格检查。 |
| 5. 无人值守真实运行前完成适用控制 | UNSATISFIED（后续门槛） | 未执行 V-03、V-04、V-07、V-08、V-09、V-13、V-15 或适用 POC-07。计划映射、累计回归、恢复、出错、人控及断连需要确定证据。 | 设计时明确可验证行为，实施中补产品证据，真实无人值守前验收。V-05 涵盖初始 reviewer 所依赖的隔离，包括适用恢复边界。 |
| 6. V-16、V-17 保留为 1.0 门槛 | PARTIALLY SATISFIED | §3、§10 和范围表已保留五种 Harness 及经预授权自动切换。V-16/V-17 的实际资格仍待验证。 | 发布阶段门槛。首闭环仍按人工切换。 |

## 已完成的前置工作

- 技术可行性报告与两轮独立审查留档。Round 2 是最新审查结论。
- 需求的主要决策已形成一致的行为定义。严格 PASS、独立误报复核、Owner-only 非 PASS 接受、累计测试和必需批准能够区分。
- 已区分首个 dummy 闭环和之后的 PEACH 自运行、Pi 备用角色及正式 1.0 的能力门槛。可选 Git 操作与步骤验收各自记录。
- Owner 已通过 A-03 批准完整需求基线。尚待另行决定的范围和细节见[变更记录的未应用事项](REQUIREMENTS_CHANGE_LOG.md#未应用的候选和延期事项)。

## 剩余阻塞和后续条件

| 范围 | 行动 |
| --- | --- |
| 设计前 | 独立闭合审查已完成，证据 PASS、系统设计 READY。PBD-01 和 PBD-02 按其适用阶段处理。 |
| 设计阶段 | V-03、V-04、V-07、V-08 和所采用模式的 POC-07/I-O 属对应行为的验证。V-05 已有目标机权限边界证据；生产 launcher 必须复用已通过的规则。 |
| Pi、真实项目和恢复启用 | Pi 使用前取得 B-01 并通过 V-02。真实运行前确认 B-02、B-05。所依赖的原生历史按 DC-01 审核。 |
| 无人值守与早期里程碑 | V-03/04/07/08/09/13/15 及适用的 POC-07 是无人值守条件。V-11 和 V-12 等可运行产品之后执行，顺序为 dummy 后自运行。 |
| 可选能力与 1.0 | Git 发布前执行 V-10 并获 D-01 授权。用量视图、费用限制及 native attach 分别验收。V-16、V-17 在 1.0 前闭合。VS Code、Remote SSH、Web 和多项目的正式交付归属仍待 B-04，现有需求保留。 |

**接受的边界和剩余风险。** 自动 PASS 是对当前候选和记录证据的验收，未发现的缺陷仍可能存在。Markdown 的不明确含义交 Owner 处理。Session 可能失效，新的 Session 需要 Owner 确认并使用完整交接。Worktree 是默认工作空间，Reviewer 只读和进程互斥仍须证明。历史原文有保留期，已过期执行的必要审计记录继续可追溯。当前订阅说明不能证明单次用量与费用，额度耗尽或计费证据不明时不得擅自转入额外费用。

**独立复评状态。** [独立闭合审查](PRE_DESIGN_BLOCKER_INDEPENDENT_REVIEW_20261203.md)给出证据 PASS 和系统设计 READY。PBD-01 的批准需求 blob 已保存于提交 `3aa40f4`，待独立核对；PBD-02 要求在生产 launcher 实现后验证实际启动／恢复配置、继承批准和已保存信任，缺少有效隔离时 fail closed。IR-01、RR-01 的文字及 RIR-03 的 README 链接和参考列表已修正，待独立核对；B-03 和 DC-01 具体选择仍待 Owner。上述事项不阻断设计。
