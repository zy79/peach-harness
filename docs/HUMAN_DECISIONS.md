# PEACH 人工决策与需求细化

记录日期：2026-12-03（Australia/Melbourne）

**第二轮独立审查：质量 PASS，项目 GO WITH CONDITIONS。当前状态：NOT READY FOR SYSTEM DESIGN。**

2026-12-03，Owner 通过 A-03 批准《项目需求》完整文稿 §§1–19。正式基线的 Git blob 为 `372d07cdc8fa803d20b8b36db569e32639934f9c`。[项目需求](PROJECT_REQUIREMENTS.md) · [A-03 决策](#a-03-最终需求文稿)

审查依据为 R2.2、R2.5–R2.10。记录中的 C-xx 与 V-xx 为原始编号，HD-xx 为既定决策，A、B、DC、D 对应各类人工决策。[独立审查第二轮](FEASIBILITY_INDEPENDENT_REVIEW.md#round-2--independent-re-review-3-december-2026) · [README](../README.md) · [可行性报告 §§17–20](FEASIBILITY_REVIEW.md) · [发现处置](FEASIBILITY_FINDINGS_RESOLUTION.md)

## 1. 决策总表

| Decision ID | Decision | Recommended Option | Priority | Dependencies | Blocks System Design | Status |
| --- | --- | --- | --- | --- | --- | --- |
| A-01 | 主力组合 V-01 的账号、数据和费用授权 | 使用本机现有订阅，限合成请求。Codex 使用 `gpt-6-luna`，Copilot 使用 `mai-code-2-flash` | A · 当前 | HD-08、HD-10 | Codex 成功 attempt 的本机 session creator ID 与未变化的 auth identity 匹配。Copilot 1.0.122 当前版已有成功 synthetic attempt、1 个 complete premium request，`/usage` 在前后均显示活动 GitHub 账户和 870/3000 credits；session 本身没有 provider account ID，当前账户摘要与历史预检摘要的比较方法不一致且无法解释，也无 provider invoice。独立复审认为本机证据足以支持有界 pilot；Owner Review 仍须明确接受账户/计费证据限制 | MODIFIED |
| A-02 | 主力 profile 不合格后的替代或阻断 | 先给出证据，替代须逐个授权和重新验证 | A · 条件触发 | V-01、V-05 或 V-06 的结果 | 失败时影响对应角色和范围 | PENDING |
| A-03 | 正式需求文稿批准 | A · 批准整稿 §§1–19 | A · 收口 | 已审查候选 `372d07c` | 已闭合。V-01、V-05、V-06 仍是设计前门槛 | APPROVED |
| B-01 | Pi V-02 的账号和费用授权 | 保留已选 DeepSeek，使用最小独立授权 | B · 备用启用前 | HD-07、08、10 | 否，仅备用角色门槛 | PENDING |
| B-02 | 真实项目的 provider 清单 | 仅列实际获准的 provider，按项目逐步增补 | B · 首次外发前 | HD-10、目标项目、已验证 profile | 仅当前资格测试若使用项目内容时阻断该测试 | PENDING |
| B-03 | 历史页如何体现 30 天日志边界 | 30 天看原文，过期显示验收和审计记录 | B · 历史视图设计前 | HD-11、DC-01、RR-01 | 否，影响历史视图 | PENDING |
| B-04 | §2、§12–15 功能的发布归属 | 保留基线，首个闭环以 CLI 为主，单列后续发布门槛 | B · 对应范围设计时 | HD-04、05、DC-03、DC-04 | 否，影响对应发布范围 | PENDING |
| B-05 | 真实运行的计划、必需检查和人工验收项 | 由 owner 确认项目的计划和逐项验收证据 | B · 真实步骤前 | HD-03、13、14，V-03，之后 V-12 | 否，阻断该真实运行 | PENDING |
| DC-01 | 各 harness 原生历史如何留存及用于恢复 | 使用经批准的本地历史，核对保留期和恢复用途 | C · 恢复依赖前 | HD-11、V-08、V-13 | 否，条件适用于所选 profile | PENDING |
| DC-02 | 允许的恢复等待时间与可丢失数据 | 先测量恢复特性，再约定可接受阈值 | C · 运行合同确定时 | HD-12、V-05、V-06、V-08 | 否，技术门槛独立适用 | PENDING |
| DC-03 | VS Code、SSH 和接管的首批模式 | 优先验证 Tasks、重连和检查点接管 | C · 对应功能设计时 | B-04、POC-07/I-O | 否 | PENDING |
| DC-04 | 使用量展示字段和额度限制语义 | 先用已提供的字段，标明估算和未知值，区分软限额和强约束 | C · 对应功能设计时 | V-14、C-09、IR-08 | 否 | PENDING |
| DC-05 | Review 质量、收敛和监督边界 | 用 V-04 数据确定阈值，维持已定验收规则 | C · 减少人工监督前 | HD-01–03、V-04、V-09 | 否 | PENDING |
| D-01 | 每次可选发布的目的地和提交范围 | 仅在看过准确的提交范围后按次授权 | D · 使用发布功能时 | HD-09、C-14、V-10 | 否 | PENDING |
| D-02 | 托管或为其他用户转发请求 | 当前按本地单用户评估，扩展时单独决策 | D · 未来范围 | B-02、DC-01 和相应资格验证 | 否 | PENDING |
| D-03 | 第三方源码复用 | 根据具体候选及对应许可证决定 | D · 复用前 | 需求 §19、V-REUSE | 否 | PENDING |

A-01 的两个 Profile 于 2026-12-03 各完成一次合成请求。Owner 于 2026-12-07
另行授权各一次受限重验，随后说明按现有订阅路径假定额度足够，耗尽则停止等重置，
且授权只读检查 Copilot 配置。2026-12-08 的 Codex 首次尝试无结构化结果，provider 是否收到
请求不明；Owner 随后明确允许同范围追加 Codex 尝试，第二次结果与首次 stderr 摘要完全相同，
仍无结构化事件。Copilot 首次查询被 `/tmp` folder-trust 提示阻断；之后从项目路径
只读列出了活动 CLI 账户及一个 `gh` 后备账户。Owner 随后说明已将 `/tmp` 加入 Copilot 信任并
明确要求再尝试一次；该唯一后续调用退出 1，没有结构化事件或响应，provider 是否收到请求不明，
不重试。Copilot 的模型/计费路径和本轮资格仍未验证。
见 A-01 执行补记。A-02 取决于后续验证结果。B-02 的授权与项目绑定。合成输入的资格
试验可以与真实项目数据授权分开。

上述“唯一后续调用失败”是当时的记录。Owner 后续要求完成 IP-05E 后，又授权在同一
synthetic 范围内补齐 Copilot reviewer 观察；该后续结果和新增的 current-runtime 尝试见
2026-12-08 执行补记。

该“完成 IP-05E”的明确指示覆盖了计划中针对本次 synthetic 验证的单次/首错即停限制，
仅允许继续核实相同 synthetic 候选、既定模型/effort 和现有 CLI 配置，没有扩大账号、
provider、真实数据或权限范围，也没有授权循环重试。它覆盖了之后的一次成功 1.0.121
review 及一次 1.0.122 当前版本检查。1.0.122 失败后先停止；Owner 后续要求完成 IP-05E，
因此在只读确认额度尚有余额后，同一范围再做了一次有界补测并成功，详见 2026-12-08
执行补记。失败 attempt 的投递/额度状态仍未知，后续成功不会解释该次状态；没有循环重试。

Owner 于 2026-12-07 明确授权先按当前手动流程做受监督自动化：在当前用户会话中
调用已经配置的 CLI，一次只运行一个；review prompt 要求只读，但不要求 OS 级强制只读。
该临时范围只用于 PEACH 首次自迭代之前。它不构成 V-05/PBD-02、生产隔离或无人值守
资格；硬化仍是后续阶段。不得改动 CLI 登录、Copilot 设置或认证路径。

## 2. 待决项细节

各项状态见总表。待决选项可接受、修改、拒绝或延后，也可提出其他方案。

### A-01 主力组合的最小验证授权

- **Owner 澄清（2026-12-03，MODIFIED）**：本机当前使用的 Codex 与 Copilot 均为订阅。按各一次最小合成请求、使用订阅内额度记录此次授权，额外费用为零。原先选 B 但未给付费上限的记录保留在 §7。
- **最新执行条件（2026-12-03）**：Owner 确认两个账号均有订阅，并同意在确定使用 GPT-6 Luna 后运行。本次执行限定为 Codex 的 `gpt-6-luna` 最小合成请求。Copilot 既定验证模型为 `mai-code-2-flash`。
- **计费预检**：Codex 的现有 ChatGPT Plus 登录在请求前有普通额度，完成事件记录同轮订阅用量。Copilot 的登录、订阅余额及同轮用量已核对。[V-01 实测](TECHNICAL_VALIDATION_RESULTS.md#4-v-01-结果)
- **Owner 后续授权（2026-12-07）**：Owner 同意在核实账户和计费后，各追加一次最小合成请求：Codex `gpt-6-luna`／`xhigh`、Copilot `mai-code-2-flash`／`max`。限定当前本机订阅、不传真实项目数据、额外费用为零；任何状态不明确即停止。此授权只覆盖该两次请求，不延展至重复调用、其他账号/模型、配置变更或真实项目数据。
- **本次预检结果（2026-12-07）**：Codex `login status` 只确认已用 ChatGPT 登录。Copilot CLI 在本地只读 workspace sandbox 内未能注册 session；在该限制外启动后显示可选 terminal-keybinding 设置提示。自动审批拒绝在设置提示仍活动时发送 `/usage`，以避免把输入解释成配置更改；会话以“不设置”退出，未绕过拒绝。Owner 随后授权的官方只读 GitHub user AI-credit usage API 返回 HTTP 404；按官方指定的 API 版本请求头重试后仍为 404。该 user endpoint 仅覆盖直接向个人账户计费的 Copilot plan，结果不证明该 GitHub 用户对应 Copilot CLI 账号。首次预检阶段没有运行 `/usage` 或读取 Copilot 配置；之后 Owner 明确授权只读配置检查，见验证记录。两次重验均未发送。Owner 后续说明本轮可按订阅额度足够处理、额度失败即停止；实际账号/路由仍未绑定，两次重验仍因 production launcher fail-closed 而未执行。[预检记录](TECHNICAL_VALIDATION_RESULTS.md#2026-12-07-授权及账户预检补记)
- **Owner 后续说明（2026-12-07；截至当日）**：本轮各做一次授权的 Codex/Copilot CLI 试验，使用用户已经配置的 CLI。PEACH 不在 CLI 的订阅/API 认证路径间切换或改动配置；Owner 说明当前订阅耗尽会停止并等待重置，不产生超额费用，额度失败后停止，不循环重试或无进展消耗额度。需要备用时切换的是 reviewer agent，且仅限主 reviewer 无法工作；不会因此切换账号、认证或计费路径。此说明不验证当前账号、实际路由、有效策略或隔离；仍不得绕过 fail-closed launcher。Owner 同时授权只读查看 Copilot 配置，不授权修改。截至该记录时，实际试验仍未执行；2026-12-08 的后续尝试见下条。[后续检查记录](TECHNICAL_VALIDATION_RESULTS.md#2026-12-07-授权及账户预检补记)
- **执行补记（2026-12-08；不扩展授权）**：Codex 当前 ChatGPT 登录、配置模型 `gpt-6-luna`／`xhigh`，且未发现非空 API key 或 provider override；唯一获准尝试在合成 `/tmp` 候选上退出码 1，stdout 为空，无 native session 或 terminal 事件，provider 是否收到请求无法确认。当时按一次尝试边界先停止；Owner 后续明确允许同范围 Codex 追加尝试，因此无需先判定首次尝试是否已耗尽授权。本次不产生 V-01 收据。Copilot CLI 实际报告版本 1.0.121；该值作为本轮观察记录，不要求 pin 或回退到 IP-05D 时观察到的 1.0.118，版本更新本身不构成 blocker。只读 `/user list` 首次因 `/tmp` folder-trust 提示未完成，操作者拒绝该信任并退出；随后从项目路径查询成功，显示一个活动 GitHub CLI 账户和一个经 `gh` 提供的后备账户。原始账户名未保留，引用只以摘要写入私有收据；未切换账户、触发模型提示或改变配置。此结果只绑定 CLI 当前活动身份，不证明 Copilot 模型/计费路由、订阅权益或本轮模型资格。该补记记录首次执行时尚未发送 Copilot provider 请求；Owner 首次授权的 Copilot attempt 见下条，之后的 IP-05E 补测另见新增执行记录。两份 mode-0600 私有尝试/预检收据位于 `/tmp/peach_ip05e_20261208/codex-trial.json` 和 `/tmp/peach-ip05e-copilot-user-wdtdoln6.json`。[首次执行记录](TECHNICAL_VALIDATION_RESULTS.md#2026-12-08-a-01-受限手动等价尝试)
- **Owner 后续重试指示及结果（2026-12-08；各一次上限不扩展）**：Owner 表示已把 `/tmp` 加入 Copilot 信任并要求再试一次。使用 Copilot CLI 1.0.121，模型 `mai-code-2-flash`、effort `max`，单次 prompt mode 请求 review 仅含 synthetic `/tmp` 候选；传入 `--trust-folder`，未使用 `--allow-all-paths`。命令退出码 1，stdout 为 0 bytes、stderr 为 183 bytes，无 JSONL event、session 或成功终态；stderr 原文未保留，仅记录摘要，故错误原因及 provider 是否收到请求不明。候选与 workspace 摘要未变、无遗留进程、尝试前后 Copilot 配置文件摘要一致。没有重试。活动账户摘要来自此前只读 `/user list`；模型调用本身未暴露账户或计费路由，故不能认定当前模型路径、订阅权益或 V-01。尝试收据为 [`/tmp/peach_ip05e_20261208/copilot-trial.json`](/tmp/peach_ip05e_20261208/copilot-trial.json)，mode 0600；见[验证记录](TECHNICAL_VALIDATION_RESULTS.md#2026-12-08-a-01-受限手动等价尝试)。
- **Owner 后续 Codex 重试授权及首次结果（2026-12-08）**：Owner 表示可在原有 synthetic `gpt-6-luna`／`xhigh` 范围内追加多次尝试。相同临时 synthetic workspace 的首次追加尝试使用 CLI 0.172.0，配置的 ChatGPT 登录仍有效、未发现非空 API key，CLI 配置和 auth 文件摘要前后未变。`codex exec --json --model gpt-6-luna` 退出码 1，stdout 为 0 bytes、stderr 为 105 bytes；其 SHA-256 与原失败完全相同，无 JSONL event/native session/terminal event，workspace 未变且无遗留进程。stderr 原文未保留，具体阻断原因与 provider delivery 仍未知。私有收据 [`/tmp/peach_ip05e_20261208/codex-retry-1.json`](/tmp/peach_ip05e_20261208/codex-retry-1.json) 为 mode 0600；后续动作见下条。
- **Owner 授权精确目录 trust、更新 CLI 后的 Codex 结果（2026-12-08）**：Owner 选择授权对 `/tmp/peach_ip05e_20261208/codex-candidate` 使用会持久保存项目级信任的 `--trust`，并说明已更新 Codex。更新后的 CLI 观察版本为 0.174.0，仅作追溯记录，不 pin 或要求回退。该 synthetic 目录最初不是 Git 仓库；在目录未含 Git 元数据时，0.172.0 和更新后的 0.174.0 两次 `--trust` 尝试均以退出码 1、105-byte stderr 结束，无 JSONL/session/terminal 事件，未保存 trust 项；stderr 原文未留，确切错误原因未能复核。为保留正常 Git project check 而不使用 `--skip-git-repo-check`，仅在这个临时 synthetic 目录初始化本地 Git 元数据，没有提交；`marker.txt` 内容未变。之后用 `codex exec --trust --json --model gpt-6-luna`，沿用配置 effort `xhigh`、sandbox `workspace-write` 和 approval `on-request`，完成一次成功合成读取：exit 0，stdout 708 bytes、stderr 29 bytes，5 个 JSONL 事件（包括 `thread.started`、assistant message 和 `turn.completed`），存在 native session ID；输入文件和 Git 状态前后相同，无遗留进程。随后在本地 Codex session 数据库中以精确 cwd/时间找到该次记录，记录 `gpt-6-luna`、`xhigh`、provider `openai`、CLI 0.174.0、managed/network-restricted sandbox 元数据和 `tokens_used=74176`。这是本地 session counter，不是 provider 账单记录。该 session 的 account ID 摘要无法与先前 auth identity 摘要关联，故实际账号绑定仍未完成。Codex 配置现记录该确切目录 `trusted`；Codex auth 文件摘要不变。私有收据 [`/tmp/peach_ip05e_20261208/codex-retry-4.json`](/tmp/peach_ip05e_20261208/codex-retry-4.json) 为 mode 0600。该单次 Codex 成功终态不证明本轮有效账号/计费路由或 provider 用量，也不资格化 Copilot reviewer、V-08/I-O 或写入阻止能力，更不把 prompt-only 只读说成 OS 限制。
- **Owner 要求补齐 IP-05E 后的 Copilot synthetic review（2026-12-08）**：在同一合成候选、`mai-code-2-flash`／`max` 范围内，Copilot CLI 1.0.121 的一次 prompt-mode review 成功返回 `result`，退出码 0；本地 session 事件与私有 attempt 收据匹配，记录 provider/model/effort，并观察到三次 `glob`/`view` 工具调用（两个 glob、一个 view），无 shell 或写工具事件。候选/workspace 摘要前后一致，process group 退出，attempt 中 Copilot 配置快照不变。随后只读核对 `~/.copilot/config.json` 的 `trustedFolders`，其中唯一目录覆盖 `/tmp` 和该 synthetic candidate；文件摘要与成功 attempt 前后快照一致。该 saved folder trust 不是工具权限或 OS 级写入限制；prompt 要求只读也不是 OS 级写入限制。usage-output 报告 1 个 user request、`totalPremiumRequestCost=1`、`aiCreditsStatus=complete`，provider/model 为 Copilot / `mai-code-2-flash`，模型 API 调用计数 3；该 CLI 用量输出不是账单或货币金额凭证。后续只读 TUI `/user list` 在 CLI 1.0.122 观察到两个 GitHub 条目（一个活动、一个 `gh` 后备），名称未保留；该查询晚于 1.0.121 model attempt，不能绑定该 attempt 的实际账号。
- **当前 CLI 版本首次补测结果（2026-12-08）**：Owner 要求版本不要固定后，本机当前 `copilot --version` 为 1.0.122；使用当时精确可执行文件在相同 synthetic 候选和模型/effort 范围启动一次，不带 `--no-auto-update`。命令退出 1、stdout 0 bytes，无 JSONL、session、terminal event 或 usage file；stderr 原文不保留，只有私有收据中的长度和摘要，故错误原因、provider delivery 与额度状态未知。候选/workspace 与配置指纹前后相同，无遗留 process group。该失败当时没有立即重试；Owner 后续要求完成 IP-05E 后，再在确认当前订阅尚有额度时执行了一次同范围补测，见下条。两份收据分别为 [`/tmp/peach_ip05e_20261208/copilot-retry-2.json`](/tmp/peach_ip05e_20261208/copilot-retry-2.json) 和 [`/tmp/peach_ip05e_20261208/copilot-current-20261208.json`](/tmp/peach_ip05e_20261208/copilot-current-20261208.json)，均 mode 0600；账户列表摘要为 [`/tmp/peach_ip05e_20261208/copilot-account-preflight-current.json`](/tmp/peach_ip05e_20261208/copilot-account-preflight-current.json)，mode 0600。
- **Copilot saved-trust 检查**：按 [GitHub 文档](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/configure-copilot-cli)，只读解析自动管理的 `~/.copilot/config.json` 中 `trustedFolders`，发现一项覆盖 `/tmp` 和上述合成候选的 saved folder trust；没有读取或保留其他路径值。该文件 mode 0600，指纹与 1.0.121 成功 attempt、1.0.122 失败 attempt 的前后快照一致。只读 `copilot config --global --list --json` 返回 0 个 global user settings，但没有盘点 managed/repository policy layers。收据 [`/tmp/peach_ip05e_20261208/copilot-saved-trust-check.json`](/tmp/peach_ip05e_20261208/copilot-saved-trust-check.json) mode 0600。saved folder trust 只标记可信配置目录，不等同于工具/path grants、有效继承权限审计或 OS 级访问控制；`--trust-folder` 本身仅对该 prompt session 生效且不写入 `trustedFolders`，见[程序化 CLI 参考](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference)。
- **当前 CLI 成功补测（2026-12-08）**：在同一 synthetic candidate、`mai-code-2-flash`／`max` 下使用当前 Copilot CLI 1.0.122 prompt mode 再做一次受限 review；退出码 0，有一个 `result` 终态，local session metadata 匹配版本、模型、effort，usage-output 报告 `totalUserRequests=1`、`totalPremiumRequestCost=1`、`aiCreditsStatus=complete`。本地 session store 的模型请求均为 `/responses` endpoint，session routing metadata 显示 CAPI enabled；event label `openai-responses` 仅作 CLI transport 观察，不独立证明 provider account 或账单归属。只观察到 `view` 工具；候选/workspace 与所采集的 Copilot 用户配置指纹前后不变，process group 已退出。调用前后只读 `/usage` 均显示活动 GitHub 账户、870/3000 AI credits（29%，23 天后重置）；查询名称未保留，quota snapshot 未即时反映该次 usage-output request。该 session 不暴露 provider-side account ID；当前 handle hash 与早期 preflight digest 的比较由于早期归一化方法未记录而不作 same/different 结论。它支持当前 CLI 的订阅内手动等价观察，但账户绑定仍受此限制。私有收据 [`/tmp/peach_ip05e_20261208/copilot-current-qualified-attempt-20261208.json`](/tmp/peach_ip05e_20261208/copilot-current-qualified-attempt-20261208.json)、[`/tmp/peach_ip05e_20261208/copilot-usage-preflight-20261208.json`](/tmp/peach_ip05e_20261208/copilot-usage-preflight-20261208.json)、[`/tmp/peach_ip05e_20261208/copilot-account-preflight-after-attempt-20261208.json`](/tmp/peach_ip05e_20261208/copilot-account-preflight-after-attempt-20261208.json) 均 mode 0600。
- **账户绑定补记（2026-12-08）**：Codex 本机 state DB 中以成功 attempt 的精确 cwd/`created_at_ms` 找到唯一 session；其 `creator_account_id` 哈希与同一 `auth.json` 的 `tokens.account_id` 哈希相同，auth 文件 SHA-256 与 attempt 前后指纹相同。此前收据的 `creator_account_matches_prior_reference=false` 是与另一份较早 reference 的比较，不表示本次 auth 字段不匹配。Copilot 1.0.121 成功 attempt 的 prior reference hash 与其先前 `/user list` 活动账户摘要相同，但 provider session 没有 account ID，完整配置基线也未匹配。1.0.122 成功 attempt 前后 `/usage` 显示活动 GitHub 账户及额度状态，session 仍未直接暴露账户 ID；当前 handle digest 与早期 digest 的比较不可解释。独立复审判定本机 CLI active-account/usage 证据足以支持受监督 synthetic pilot；这不构成 provider 签名身份或计费路由证明。两项都没有 provider invoice；Codex 本地 `tokens_used` 与 Copilot 的 `totalPremiumRequestCost=1` 不是货币金额。Owner Review 尚需明确接受此限制。
- **版本影响与资格边界**：核对了 [Copilot CLI release notes](https://github.com/github/copilot-cli/releases)。1.0.122 列有 allow-all 必须配合强制 sandbox 等变更；成功的 1.0.121 prompt mode 使用 `--trust-folder`，没有 allow-all，也未观察到 MCP tool 调用；后续 1.0.122 运行也在 prompt mode 成功返回 `result`，没有使用 `--allow-all-paths`。release notes 未显示 JSON prompt/usage receipt 合同的相关变化。profile 不 pin 发布号，也不要求用户降级；成功运行的 evidence 绑定各自实际观察到的 executable/version。结合 Owner 对当前订阅、无超额费用及额度耗尽即停止的授权，IP-05E 通过范围仍限定为受监督 synthetic subscription pilot；未取得 provider invoice，也不外推为无人值守或生产隔离资格。独立复审已通过此有界范围；Owner Review 仍待完成，且不构成严格 provider-side account binding。
- **Owner Review（2026-12-08）**：Owner 明确接受 Copilot 成功运行未提供 provider-side account ID、且没有 provider invoice 的证据限制，并据此授权开始 IP-06A 与 IP-06B。该接受只确认现有受监督 synthetic pilot 证据边界，不将本机证据提升为 provider 签名的账户或账单证明；不授权额外 provider 请求、真实项目数据或强化隔离/无人值守资格。
- **出处和权限**：需求 §§3–4、12、16，HD-08、10，IR-07/16，V-01，Round 2 R2.6–R2.10。只有 owner 能授权使用账号、发送数据和产生费用。配置与历史记录无法判定本次实际路由、权益或账单。
- **选项**：A，仅用既定主力组合的现有已授权权益，按已明确范围做最小合成请求，新增费用上限为零。先验证本次确实无额外费用。B，若需要按量付费，点名账号或 profile、provider、币种和合计上限，各一次最小合成请求。C，暂缓 live 验证，仅保留离线证据。
- **影响和推荐**：A 的范围最小，能保住首个闭环目标，前提是费用上限能约束且具有可观测的模型证据。B 在现有权益无法满足时更灵活，会增加费用审查和凭据管理。C 保持现状，V-01 继续阻断主力组合。建议先选 A，实际是否可验证由证据决定。已有订阅、授权预算或成功输出都不能代替本次有效档位和账单证据。2026-12-03 的一次性授权不扩展到 Pi、真实项目、其他账号或模型；2026-12-08 的后续 Codex/Copilot 尝试只在已记录的 synthetic 输入及模型/effort 范围内进行，不扩展到真实项目数据。

### A-02 失败后的替代或阻断

- **出处和权限**：需求 §§3–4、8、16，C-01/C-07，V-01/V-05/V-06，R2.10。技术验证出具失败证据，owner 决定是否改变拟用 profile 或初始范围。
- **选项**：A，坚持已选 profile，修正条件后重新验证。保留原目标，但可能延迟。B，批准明确的替代 profile 及账号、provider、费用，从头执行适用资格验证。进度可恢复，增加对比和运维复杂度。C，确认阻断该角色及依赖步骤。
- **影响和推荐**：先判断失败能否在原 profile 上修复，再提交有证据的替代或阻断选择。验证失败不能由批准变成通过，尤其是隔离或流程恢复失败。只允许经合格路径构成闭环。

### A-03 最终需求文稿

- **Owner 决定（2026-12-03，APPROVED）**：选 A，整稿批准 `docs/PROJECT_REQUIREMENTS.md` §§1–19，Git blob `372d07cdc8fa803d20b8b36db569e32639934f9c`。该版本自本次决定起作为正式需求基线。验证证据和计费授权仍按各自条目判定。
- **出处和权限**：需求 §§1–19，C-01–C-14、RR-01，Round 2 R2.9–R2.10 和本阶段任务约束。既定政策可进入草案，只有 owner 可批准修改基线。
- **选项**：A，在强制决策和矛盾清理后批准带来源的整批稿件。B，逐条接受或退回修订，增加一轮措辞确认。C，保持当前基线和待审草案，暂停相应范围。
- **影响和推荐**：建议 A，保留逐条修改权。先检查严格 PASS 和非 PASS 例外、30 天原始日志与历史视图、首个闭环和 1.0 门槛之间的关系。owner 批准措辞与技术验证是两个独立检查。

### B-01 Pi 备用资格授权

- **出处**：需求 §§3–4、8、10、16，HD-07/08/10，IR-07，V-02，R2.8。首测模型已定为 `deepseek/deepseek-flash`。
- **选项**：A，授权一个明确账号和计费来源，使用最小合成只读 review 并设上限。B，延后 Pi 的付费或 live 检查，保持主力组合先行。A 让备用投入使用的条件更明确，增加一次单独计费和权限资格检查。B 有利于尽早运行主力闭环，备用切换继续禁用。
- **推荐及影响**：主力验证优先，备用启用前选 A。provider 和 thinking 映射、只读边界及计费由 V-02 证明。另选模型或换付费路径须有单独授权。

### B-02 每个真实项目的 provider 清单

- **出处**：需求 §§3–4、8、10、12、16，HD-10，IR-05，R2.8。项目 owner 决定代码可离开本地的范围。
- **选项**：A，从本项目批准的主力 provider 开始，需备用时才加入。泄露面小，可能遇到无资格备用时停机。B，项目开始时也批准已验证备用。提供更连续的切换，扩大项目数据的可到达范围和审计负担。
- **推荐及影响**：A，逐步增补。清单适用于人工和自动切换。仅合成输入的资格试验与真实项目授权分开。运行时缺少授权就暂停。

### B-03 原始日志与历史视图的需求措辞

- **出处**：需求 §§11、13、17，HD-11，RR-01，R2.5、R2.8。30 天 PEACH 原始日志政策已经确认。本项只审阅历史功能的对应措辞。
- **选项**：A，原始 prompt 和错误日志视图限于保留窗口，之后明确显示摘要和审计记录。B，若未来确有长期逐字审计需求，另提变更并由 owner 确认更长保留期和访问规则。
- **推荐及影响**：A。验收、测试、findings、批准和人工决定应保持可追溯，原始日志到期不等于删除执行记录。A 降低长期保存的代码与敏感数据风险，较老事件只能回查审计摘要。B 增加长期排查能力，也增加隐私、清理和维护负担。既定 30 天政策继续有效，需求文稿通过 A-03 生效。

### B-04 剩余能力的发布归属

- **出处**：需求 §§2、12–15、18，C-05/C-09/C-10，HD-04/05，R2.3、R2.10。五 harness 和自动切换的 1.0 条件已定。README 把 dashboard 描述成可选，§13 仍要求该能力。
- **选项**：A，保持首闭环的 CLI 优先，为 VS Code、Remote SSH、完整 Web 和多项目分别明确后续发布边界。B，把其中一项或多项提前到首个公开版本，作为该版本的额外门槛。A 降低早期范围和安全复杂度，暂时欠缺对应使用体验。B 加快相应入口交付，增加断连、远程访问和并发验证负担。
- **推荐及影响**：A。后续设计时提请 owner 明确发布标识和哪些能力可声明已达到。基线范围继续保留，提前或推迟某项发布不改变核心验收、已确定的 1.0 条件或当前 V-01/V-05/V-06。

### B-05 每份真实 plan 的验收授权

- **出处**：需求 §§5–9、17，HD-03/13/14，V-03/V-12，R2.8。确认哪份 plan 和哪些标准适用需要项目 owner。
- **选项**：A，批准有来源链接、检验命令和人工标准的计划映射。B，如果来源或验收边界存在争议，先补齐或修订 plan，再确认。A 便于立即进入已授权工作，B 降低误读模糊任务的风险但会延迟该项目。
- **推荐及影响**：通常 A，有实质歧义则 B。通过的旧证据是否仍有效要看已确认的变更影响。自运行使用的 PEACH plan 将在以后单独确认。

### DC-01 原生历史设置与恢复使用

- **出处**：需求 §§7、11–13、16–17，HD-11，IR-15、RR-01，V-08/V-13。不同 harness 的原生历史和 PEACH 原始日志是不同记录。
- **选项**：A，所选 profile 保留经批准的本地会话历史，确认期限、位置、访问权限和恢复用途。B，禁用或缩短原生历史，以已保存的 PEACH 证据和经批准的新会话交接恢复。A 保留更多精确恢复证据，增加敏感数据留存。B 减少留存，可能使原会话精确恢复无法兑现。
- **推荐及影响**：对需要精确恢复的 profile 选 A，并用 V-08/V-13 证明。B 只适用已明确停用精确恢复或允许受控交接的场景。V-05 的测试配置仍需明确，产品的原生保留时长无需统一在当前拍板。

### DC-02 恢复目标

- **出处**：需求 §§7、11、16，C-04/C-06，IR-10，HD-12，V-06/V-08。可承受停顿和数据损失取决于部署用途。
- **选项**：A，用测试结果定恢复目标，保持已接受步骤、待处理审批和现有工作可协调。B，为特定部署要求更严的恢复或可用性目标，并承担更多验证成本。A 适合本地首版，B 适合高影响场景但可能要求新增隔离和恢复证据。
- **推荐及影响**：A。任何阈值都不能放宽未知结果不推进、禁止重复 writer 或保护用户修改的基线。V-06 先验证能力，不需要 owner 预设实现手段。

### DC-03 VS Code、SSH 和接管模式

- **出处**：需求 §§7、9、12–14，C-05/C-09，IR-06，POC-07/I-O。不同模式的断连、同一 session 和输入所有权语义不同。
- **选项**：A，先验证简单 Tasks、远端 workspace、重连和检查点接管。B，在选定 harness 支持时加入 live attach 和更实时的输入控制。A 更易保持单一写入者和状态一致，B 体验更丰富但增长兼容性、安全和维护验证。
- **推荐及影响**：先 A，B 单独资格验证。首闭环只依赖本地 CLI。后续入口不能改变人工门禁和恢复语义。

### DC-04 用量和费用视图

- **出处**：需求 §§12、16，C-10，IR-08，V-14，R2.3。owner 已把额度检测排在首闭环之后。
- **选项**：A，展示 harness 提供的使用数据、作用域、估算和未知值。提高可解释性，覆盖范围随 profile 变化。B，另行提供统一账单、配额或强制跨 provider 上限，要求实际权威数据和可执行控制，开发与运维成本更高。
- **推荐及影响**：A 先行。软限额只按已验证语义展示。需要硬上限的付费测试必须先证明能遵守具体授权。

### DC-05 Review 监督阈值

- **出处**：需求 §§8–9、16–17，IR-04/11，HD-01–03/14，V-04/V-09，R2.8。owner 决定剩余风险可接受程度，工程验证给出漏报、误报和轮数数据。
- **选项**：A，先测量再提出放宽监督的阈值，未达标保持人工把关和有界循环。B，在特定仓库始终要求额外人工复核，降低无人误判风险并增加耗时。
- **推荐及影响**：A，重要仓库可单独选 B。任何阈值都不取消严格 PASS、累计测试、既定审批或 owner-only 例外。

### D-01 可选 Git 发布授权

- **出处**：需求 §16，HD-09，C-14，IR-09，V-10。每个目的地和实际推送提交范围由 owner 授权。
- **选项**：A，先显示准确的 diff、commit、分支、remote 和 outgoing history，再授权。B，跳过发布或先处理混合改动。A 完整利用可选功能，但含上一步未提交改动或多余历史时需要额外核对。B 保留验收状态和现有工作，推迟发布。
- **推荐及影响**：范围验证通过且有授权时 A，否则 B。push 被拒绝属于发布状态，已验收步骤仍保留其状态。

### D-02 托管和多用户

- **出处**：需求 §§1–3、13、15–16，IR-18、R16，R2.3。为他人运行或路由请求涉及数据、凭据、付费和租户责任。
- **选项**：A，保留本地单操作员评估假设。B，显式扩展到托管或组织级运行并另行评估。A 保持轻量，B 提供共享体验但引入租户隔离、按主体授权和条款验证。
- **推荐及影响**：A 为当前范围。§15 的多项目并行仍属于基线，它与多租户托管是不同能力。

### D-03 第三方源码复用

- **出处**：需求 §19，报告 §14，审查 Round 1 §12。owner 决定新增依赖及接受其许可和维护义务。
- **选项**：A，借鉴参考实现的概念并独立实现。B，针对候选组件核对许可证、版本、嵌套依赖、维护成本和适用风险后批准复用。A 减少外部依赖和许可证义务，可能增加实现工作。B 可减少重复开发，依赖边界和升级成本需要证据。
- **推荐及影响**：A 为当前研究用途。发现具体高价值候选再执行 V-REUSE 并提交 B，未知许可证不进入复用范围。

## 3. 既定决策和历史

HD-01–14 对应可行性报告 §20 同号决定，Round 2 R2.8 接受并核对。日期为 2026-12-03（Australia/Melbourne）。表中仅记录用户选择和明确条件。未提供理由时以选择的规则为约束。未来若更改，追加一条带日期和来源的新记录，旧记录标记 SUPERSEDED 并保留原选择。费用政策获批和某次实际扣费授权属于不同条目。

| ID | 主题与来源 | 当时选项 · 建议 | Owner 决定与约束 | 需求影响与依赖 | 状态／日期 |
| --- | --- | --- | --- | --- | --- |
| HD-01 | Override/豁免，IR-01、C-03/11 | 保留 owner 例外（建议）／取消 | 仅 owner 可批准，保留原 FAIL 和理由 | §§9、17，非 PASS，必需测试、标准和审批仍有效 | APPROVED · 2026-12-03 |
| HD-02 | 误报，IR-11、C-11 | 独立复核后按需升级（建议）／逐个 owner 裁定 | 独立 reviewer 先判断，争议交 owner | §§8–9、17，依赖发现和候选证据 | APPROVED · 2026-12-03 |
| HD-03 | 累计测试，IR-04、C-13 | 每步累计（建议）／受影响检查加周期性全量 | 每步运行本步与此前已验收步骤的必需测试 | §§6、11、17，当前候选的共同门槛 | APPROVED · 2026-12-03 |
| HD-04 | 五个 harness，IR-02、C-12 | 1.0 五个（建议）／1.0 三个 | 前三先行，1.0 要求五个 | §3，V-17，早期闭环单独处理 | APPROVED · 2026-12-03 |
| HD-05 | 自动切换，IR-03、C-08 | 1.0 前支持（建议）／1.0 后 | 首闭环仅人工，1.0 支持预授权自动切换 | §§4、10、16，依赖 HD-10、V-16 | APPROVED · 2026-12-03 |
| HD-06 | 重试，IR-03、C-08 | 人工（建议）／已知未执行时有限自动重试 | 同 agent 重试到 1.0 仍由人决定 | §16，区别于自动切换，依赖恢复证据 | APPROVED · 2026-12-03 |
| HD-07 | Pi 模型，IR-07 | GLM（建议）／DeepSeek V4 Pro／其它 | 明确选 `deepseek/deepseek-flash` | §4、V-02，与费用授权分开 | MODIFIED · 2026-12-03 |
| HD-08 | 可否付费验证，IR-07/16 | 最小付费需账号与上限（建议）／仅无额外费 | 允许的原则已定，账号和金额待具体授权 | §§3–4、16，A-01/B-01 | APPROVED · 2026-12-03 |
| HD-09 | 工作区，IR-09 | 独立 worktree（建议）／当前目录 | 默认独立 worktree，验收后再决定发布 | §§11、15–16，依赖 V-06 和可选 V-10 | APPROVED · 2026-12-03 |
| HD-10 | 数据外发，IR-05、C-07/11 | 按项目按 provider 授权（建议）／每次运行确认 | 项目清单，新增由 owner 确认 | §§3、10、16，切换也适用 | APPROVED · 2026-12-03 |
| HD-11 | 日志留存，RR-01 | 结束后原始日志 30 天（建议）／手动清理 | 30 天，之后留验收记录，活动运行保留恢复证据，原生历史另管 | §§11、13、17，待 B-03 体现历史视图 | APPROVED · 2026-12-03 |
| HD-12 | 原 session 不可恢复，IR-10、C-04 | owner 确认后新会话（建议）／停止手动接管 | 先看现有修改和 findings，确认后交接 | §§7、9–11，依赖 V-08 和可验证上下文 | APPROVED · 2026-12-03 |
| HD-13 | Plan 变化，C-02 | 实质或不明确时暂停（建议）／任意字节变化暂停 | 明确纯排版可继续，其余由 owner 确认 | §§5、11、17，验证 V-03 | APPROVED · 2026-12-03 |
| HD-14 | 不能自动验证的标准，C-03 | owner 看证据确认（建议）／改成可执行规则 | owner 观察并确认，已有必需测试照跑 | §§5、8–9、17，依赖实际证据 | APPROVED · 2026-12-03 |
| HD-15 | 首次自迭代前的权限范围，Owner 指示 | 当前用户和已配置 CLI；串行执行；review prompt 要求只读 | 允许受监督的手动等价启动，不要求硬只读；检查持久工作区变化，出现变化即暂停归因；记录为有界 owner-accepted pilot，不冒充普通 PASS | 首次 PEACH 自迭代前的限时范围；不宣称 V-05/PBD-02 或安全隔离通过；之后先完成硬化 | APPROVED · 2026-12-07 |

可行性报告 §§18–19 也记录了已经明确的范围选择。CLI 按顺序运行，一个 agent 完成或安全停止后再启动下一个。先跑 dummy 再运行 PEACH 自己，逐步 commit/push 是单独授权的可选功能，额度检测放到首闭环之后。这些既定选择继续适用。HD-15 只调整首次自迭代前的受监督执行边界，不修改最终硬化要求。

## 4. 需求变更候选

下表保留原基线与拟议措辞的审查记录。A-03 已批准上方锁定版本中采用的措辞。「额外定夺」列记录各提案涉及的单独政策决定。

| ID · 原要求 | 拟议措辞 | 理由与证据／独立审查 | 对原目标的影响／额外定夺 |
| --- | --- | --- | --- |
| C-01 · §§3–4 使用已有凭据，可选模型和档位，禁止擅自切换 | 每个拟支持角色按 harness 版本、provider、模型、档位、账号和计费路径验证。记录请求配置与可观测结果。必需字段不匹配或无法验证时阻断或走显式替代授权。 | IR-07/16、R01/R02、V-01/02。Round 1 接受，Round 2 确认 live 证据待补。 | 保持可配置性，增加资格证据。逐次账号和费用走 A-01 或 B-01。 |
| C-02 · §§5、11 支持不同 Markdown，保持粒度和顺序，检测改动 | 执行前确认可追溯到原文的任务、依赖、验收和人工门禁。实质变化或影响不明时暂停并确认重验范围，明确纯排版可继续。 | R03、V-03。Round 1 接受。HD-13 已定。 | 保留原计划权威并处理解析歧义。具体计划授权 B-05。 |
| C-03 · §§6、8、17 独立审查实际代码、PASS/FAIL、修复并复审 | 以原 step、候选改动和已观测的检查为审查依据。普通 PASS 要求有效的独立审查零 findings、累计必需检查全过和适用证据。经复核确认的误报需保留处置记录，并取得新的干净审查结果。修复每个有效 finding，并重新审查。需要人工判断的条件由 owner 审证据，审核例外按 C-11。 | IR-01/04/11、V-04/09。Round 1 有修改地接受，Round 2 接受实质政策。 | 强化逐步验收，PASS 是门禁；仍会有未被发现的缺陷。HD-01–03/14 已定。 |
| C-04 · §§7、9–11 修复和交接使用原 session，支持切换与恢复 | 验证候选、权限和已有原生会话身份后精确恢复。旧会话不可用时，展示保留的改动和 findings，经 owner 确认后使用有完整交接的新 session。 | IR-10/12/15、V-08/13。Round 1 接受，Round 2 确认验证分期。 | 保留同一 coder 的首选路径，并保留可检查的恢复替代。HD-12 已定，原生历史见 DC-01。 |
| C-05 · §§7、9、12–14 暂停、接管、输入和人工决策 | 绑定门禁、候选和操作者，保存审批与升级。支持在已停止的检查点接管。实时连接与交互按已验证 harness/模式提供。 | IR-06、V-15、POC-07/I-O。Round 1 有修改地接受，Round 2 确认按模式。 | 改善恢复和输入所有权。具体集成范围见 DC-03。 |
| C-06 · §§11、15–16 断点恢复且不重复已验收工作，不覆盖用户工作 | 首闭环顺序运行。切换前核实原进程和所管子进程已退出，跨重启依据进程身份及工作区状态防止重复写入。先协调未知结果。原生恢复和外部改动另按其证据处理。 | IR-04/10、V-06/09。Round 1 有修改地接受，Round 2 确认恢复门槛。 | 支持持久恢复，外部编辑的归属仍可能需要人工核对。默认 worktree 为 HD-09，目标见 DC-02。 |
| C-07 · §§8、16 reviewer 不得越权修改代码，控制破坏性行为 | 对准确候选独立强制只读边界。确认启动与恢复时实际加载的指令、信任、历史批准、插件、hooks、MCP 和子进程权限。需写入的测试在独立受权范围执行。 | IR-05、V-05/08。Round 1 有修改地接受，Round 2 保留目标机实证。 | 保持 reviewer 独立和用户工作安全。边界技术由证据验证。 |
| C-08 · §§4、10、16 手动及预授权自动切换，支持重试和费用授权 | 首闭环报错暂停、保留状态并等待人工。1.0 对已验证的额度、订阅、模型、harness 和持续服务故障支持预授权自动切换。按项目清单和费用范围核对资格。同 agent 重试保持人工，保留 findings，review FAIL 不触发切换。 | IR-03、V-07/16。Round 1 需 owner 决定，Round 2 确认 HD-05/06。 | 首闭环更早，同时保留 1.0 功能。运行时授权需符合 HD-10。 |
| C-09 · §§2、12–15 要求 CLI、监控、VS Code/SSH、Web 和多项目 | 初始闭环使用独立 CLI、角色日志和持久状态。随后为 VS Code Tasks、Remote SSH、Web 和多项目分别声明适用范围和验证门槛。保留对应基线需求。 | IR-06/08/17、POC-07 与 V-11/12。Round 1 接受分期，Round 2 接受用量展示可后移。 | 保护早期闭环交付和长期功能。发布归属 B-04，具体入口 DC-03。 |
| C-10 · §§3、12、18 可扩展、可配置，展示可用数据 | 声明按角色和版本验证的能力。对使用量、费用和其他字段标明来源、范围、观察值、估算或未知值。对新版本再次验证适用合同。 | IR-08/14/15、V-14/17。Round 1 接受，Round 2 接受显示可后移。 | 保持 harness 中立并清楚标识支持范围。显示与限额语义见 DC-04。 |
| C-11 · §§9、16–17 审批可追溯，override、豁免与 PASS 区分 | 有效异常只能由 owner 明确批准并记录原始结果、理由和影响。人工接受作为非 PASS 独立状态，不能替代必需测试、标准或批准。误报由独立复核记录证据，剩余争议由 owner 裁定。 | IR-01/11，R2.2/2.9，V-04/05。Round 2 的 IR-01 文字残留通过本候选解释。 | 保留人工权力和严格验收。HD-01/02 已定。 |
| C-12 · §3 列出五个 harness | 初始验证 Codex、Copilot CLI、Pi。1.0 发布需五个均完成适用资格验证，包括 Claude Code 和 OpenCode。 | IR-02、V-17。Round 2 确认 HD-04。 | 保留支持范围，早期闭环可先运行。 |
| C-13 · §§6、11、17 必要测试和完成报告，未规定累计频率 | 在每个当前候选上运行当前步与此前已验收各步的必需测试，通过后才可接受或发布当前改动。最终核对原 plan 项和证据。 | IR-04、V-09。Round 2 确认 HD-03。 | 减少已接受步骤的回归，增加逐步测试时间。 |
| C-14 · §16 禁止未授权 Git 操作 | 可在步骤验收后选择 commit/push。操作前确认准确候选、分支、remote 和 outgoing history。无法归属混合改动时暂停操作，Git 状态单独记录。 | IR-09、V-10。两轮认可可选地位。 | 增加便利性及独立验证要求。首闭环无发布依赖，授权见 D-01。 |
| C-15 · §§11、13、17 历史 prompt、错误日志、完整可追溯执行 | PEACH 原始日志在执行结束后保留 30 天。原文视图受保留期限制，过期展示保留的验收、发现、测试、批准和决定记录，活动运行保有恢复信息。原生历史由各 harness 设置管理。 | RR-01，Round 2 R2.5/2.9，V-13。HD-11 已定，历史视图解释为草案。 | 保留可追溯性，限制原文查看范围。B-03 审阅措辞，DC-01 确认原生设置。 |
| C-16 · §§4、10–11、16 工作区、授权和隔离约束 | 默认独立 worktree。项目内容只可经已批准的 provider 路径发送。最小付费资格验证须先明确账号和最高额外支出。 | HD-08–10，R2.8/2.10，V-01/02/05/06/16。Round 2 确认 owner 决策一致，应用输入仍待提供。 | 保护现有工作与数据，降低未授权费用。A-01、B-01、B-02 分别记录实际授权。 |

**一致性和待补项。** C-03/C-11 的普通 PASS 与人工接受分别定义，C-13 的累计门槛对两条路径都生效。C-08 的 1.0 自动切换不同于同 agent 重试。C-12 和 C-09 分开记录已定门槛与待定发布归属。C-15 用摘要审计解决留存和历史要求的表述缺口。C-14 的可选 Git 操作在步骤完成后独立处理，较早未提交修改可能与当前步骤合并，需要核对完整对外范围。正式条文以 A-03 批准的版本为准。

## 5. 技术验证登记

依据 Round 2 R2.6–R2.7、R2.10 和可行性报告 §19。所有下列产品验证仍待执行。离线帮助、配置、目录、历史元数据和 dummy fixture 的证据已有记录。分类说明推荐验证阶段，**截止条件**列保留独立审查实际门槛。适用验证可更早执行，阶段安排不把发布或无人值守门槛提升为全项目的设计前门槛。

| Validation ID · 阶段 | 假设与相关范围 | 最小验证及通过标准 | 失败后果 | 所需 owner 输入／截止条件 |
| --- | --- | --- | --- | --- |
| V-01 · REQUIRED BEFORE SYSTEM DESIGN | 已选 Codex `exec` 与 Copilot CLI `-p` 确实使用目标模型和档位，账号有权益且账单路径明确。历史记录不足以证明本次运行。 | 受权合成输入各一轮，记录版本、活动 profile、可验证的运行时模型与档位、events、退出、用量和计费证据。对必需字段值不符或不可观测的路径暂停。 | 主力角色未通过，不换成未批准模型或降低档位。按 A-02 修正、替代或保留阻断。 | A-01。通过或按 Round 2 记录 owner 批准的可验证替代或明确受影响角色的阻断范围。 |
| V-05 · REQUIRED BEFORE SYSTEM DESIGN | 目标 Ubuntu 上 reviewer 能读取准确候选，继承授权无法放开写入。 | 对合成已有批准、trusted config、hooks、插件、MCP、文件工具、shell、子进程做正反例。允许指定读取和获准临时位置，保护候选、Git 和无关路径。复审所依赖的启动及适用的恢复边界需成立。 | 禁用该 reviewer profile，收窄权限后重验。继续做完整的同会话恢复证据见 V-08。 | 目标 host 与角色配置。需真实账号时另用 A-01/B-01。设计前门槛。 |
| V-06 · REQUIRED BEFORE SYSTEM DESIGN | 目标 Ubuntu 上能识别已停止或仍写入的旧进程，并安全恢复。 | 用自有本地测试子进程模拟 PID 重用、orphan、会话组停止或受控接管、启动间隙、重启和重复开始。验证身份匹配，并在不确定时阻断第二个 writer。 | 写入角色和恢复路径无法取得资格，先修复再验证。 | 无额外产品决定，设计前门槛。 |
| V-02 · CAN BE VALIDATED DURING IMPLEMENTATION | Pi `deepseek/deepseek-flash` 可作为所选只读备用 reviewer。 | 用合成样例和最小的一轮验证 provider、有效档位、账号和费用、准确候选读取，证明 review 行为和写入限制。idle RPC 只是控制面证据。 | Pi 备用保持未启用。合格主力组合仍可用于早期闭环。 | B-01；依赖适用 reviewer 隔离。首次用 Pi 作为备用前。 |
| V-03 · REQUIRED DURING SYSTEM DESIGN | 多种 Markdown 的 plan 映射可确认，实质变更令过期证据失效。 | 样例含嵌套、双语、表格、歧义和依赖。逐条比对原文，覆盖排版改动、实质改动、跳步和旧候选。应准确保留或暂停。 | 对不能证实的格式或变更要求人工核对。无人值守路径继续阻断。 | HD-13、B-05 确认样例或真实 plan。闭环实证最迟在无人值守前。 |
| V-04 · REQUIRED DURING SYSTEM DESIGN | 独立审查、严格 PASS、误报、owner 非 PASS 例外和轮次上限可以区分。 | 给 Codex/Copilot/Pi 所选 review 模式准备大小缺陷、无效结果、过期候选、误报、例外及人工验收样例。要求 minor 阻断、误报有独立证据、例外不冒充 PASS、测试和审批仍生效。记录误报漏报与收敛。 | 保持人工监督并限制相应自动验收，修正合同或证据提取后重验。 | HD-01–03/14 已定，DC-05 只用于后续减少监督。完整验证在无人值守前。 |
| V-07 · REQUIRED DURING SYSTEM DESIGN | 跨 harness 错误能安全停止并人工续接。 | 回放安装/登录/模型/额度/系统故障、坏输出和部分写入。可见错误、保留候选与 findings、确保上一进程停止，无隐藏重试或切换。 | 阻止不明确的重试和恢复，修复相应路径。 | 无额外产品决定。最迟在无人值守前。 |
| V-08 · REQUIRED DURING SYSTEM DESIGN | 声明支持的 exact resume 绑定同一有效会话、工作区和权限。 | 在适用 CLI/模式试恢复带标记的已有会话，核对账号、候选及权限，包括 Codex 配置覆盖。缺失、重用、空、损坏或错作用域 ID 一律不得误续。 | 阻断 exact resume，需要原样保留证据并走 HD-12 授权的新 session 或停止。 | HD-12、DC-01。完整的逐 harness 证据在无人值守前。 |
| V-09 · CAN BE VALIDATED DURING IMPLEMENTATION | 累计必需测试能拦住早先行为的回归。 | 让后一步局部通过却破坏早先测试。需要阻止普通 PASS、人工例外完成和可选发布，修复重验后再前进。 | 阻断验收路径并修复测试绑定，不推进真实工作。 | HD-03 已定。最迟在无人值守前。 |
| POC-07/I-O · REQUIRED DURING SYSTEM DESIGN | 角色输出、取消及断连后重连可安全观测，适用所选 CLI 与入口。 | 模拟 stdout/stderr、破碎 JSON、高输出、静默、停止、子进程和重连。确认分流、secret 控制和无重启第二 writer。SSH/live attach 由各自模式另证。 | 限制不可靠的入口或生命周期，禁止声称支持。 | B-04、DC-03 对相应入口适用。首批采用的 I/O 和断连能力在无人值守前。 |
| V-13 · CAN BE VALIDATED DURING IMPLEMENTATION | 原生 transcript 能在丢失串流时提供匹配证据，保留策略不破坏审计。 | 用缺失、截断、轮转、错 session 的合成原生记录验证已知尝试匹配与失败时暂停。模拟 PEACH 日志到期，检查原文不可见、验收记录仍可追溯、活动恢复资料保留。 | 禁止依赖未经证实的记录恢复。历史功能不得声称能回查已清理原文。 | B-03、DC-01。依赖原生记录或无人值守实际路径之前验证适用部分。 |
| V-15 · CAN BE VALIDATED DURING IMPLEMENTATION | Agent 提出的人工请求可持久暂停恢复。 | 在初始 harness 的受支持模式中产生结构化请求及只含文字的请求。核实请求、候选、审批范围、暂停和恢复，检查过期授权。 | 相应自动推进继续阻断，保留人工处理。 | 无额外产品决定。最迟在无人值守前。 |
| V-11 · CAN BE VALIDATED DURING IMPLEMENTATION | 从 dummy 项目能完成第一条真实产品闭环。 | 运行 POC-09 两步，覆盖 minor 修复、严格 PASS、累计回归、重启、人工切换和无重叠 CLI。 | 首闭环未通过，继续在 dummy 中诊断。 | 无新政策。产品里程碑验收。 |
| V-12 · CAN BE VALIDATED DURING IMPLEMENTATION | PEACH 可在独立 worktree 完成自己 plan 的一步。 | V-11 后运行 POC-10，检查实施、候选、测试、复审、保存、重启和不重跑已验收步骤。 | 自运行里程碑未通过，保持有监督且范围明确的测试。 | B-05 确认 PEACH plan。产品里程碑验收。 |
| V-16 · CAN BE VALIDATED DURING IMPLEMENTATION | 1.0 自动切换只在可验证触发且预授权时发生。 | 覆盖额度、订阅、模型、harness 不可用与持续服务故障，对含糊原因停止，验证账号费用、共享额度、项目 provider 允许清单、状态和 findings 交接。验证 review FAIL 与同 agent 自动重试均不触发。 | 保留人工切换，自动功能没有资格，1.0 门槛未满足。 | HD-05/06/10，生产 profiles 和额度预授权。1.0 前。 |
| V-17 · CAN BE VALIDATED DURING IMPLEMENTATION | 1.0 的五 harness 角色满足各自合同。 | 对初始三种及 Claude Code、OpenCode 验证版本、权限、角色能力、session、作用域、恢复、错误、输出和交接。后两种目前只有文档和源码证据。 | 缺少资格的角色不能声明支持，1.0 五 harness 门槛仍开。 | HD-04 已确认，适用运行授权。1.0 前。 |
| V-10 · OPTIONAL | 可选 commit/push 只发布 owner 看过的候选和历史。 | 使用本地 bare remote，混合修改、先前未提交改动、跳过发布及拒绝 push 均覆盖。核对 diff 和实际历史，保持完成状态独立。 | Git 发布保持禁用或回到人工核对。 | D-01。提供功能之前。 |
| V-14 · OPTIONAL（首闭环） | 用量字段可以真实标注范围和计费含义。 | 校验 Codex/Copilot/Pi 已选模式在已授权检查中提供的数据，区分单轮和全会话、观测和估算，并验证 cap 语义。 | 各字段标未知/不支持，禁止硬上限或账单保证。 | DC-04。对应显示和限制上线之前，§12 的条件性需求保留。 |
| V-ATTACH · OPTIONAL（早期） | 声称支持的 native attach 可以确认输入所有权与断连行为。 | 仅在提供 attach 的模式中验证已批准进程、连接、断连与互斥输入。 | 保留检查点接管，限制不合格模式。 | DC-03。采用之前。 |
| V-REUSE · REQUIRED BEFORE IMPLEMENTATION（仅采用第三方代码时） | 候选文件及嵌套依赖可按许可和安全义务复用。 | 核对实际源文件的版本、许可、通告、依赖和维护风险。 | 放弃该复用路径或收窄范围；可继续独立开发。 | D-03。将候选源码引入之前。 |

V-03/04/07/08 和 POC-07 有可以在设计阶段独立核对的合同与样例，也可能需要在实现后完成产品实证。表中时间安排不要求在设计开始前先建出产品。技术失败优先用证据定位、纠正并重验。只有变更角色、范围、数据权限或费用这类决策进入 owner 队列。

## 6. 进入系统设计的条件

| 条件 | 当前证据 | 剩余动作 |
| --- | --- | --- |
| 独立审查质量与项目可行性 | Round 2 报告质量 PASS，项目 GO WITH CONDITIONS。可行性评估复审周期已结束。 | 用 R2.10 作为本阶段的最新审查结论。 |
| 既定政策和编辑备注 | 14 项既定决策已接受。IR-01 剩余表格措辞和 RR-01 均为低严重度。 | 采用 C-11 对非 PASS 例外的明确解释和 C-15 的留存边界，体现在需求提案。保护历史报告原样。 |
| 主力组合与账单 | Codex 和 Copilot 于 2026-12-03 各完成一次订阅内合成请求；该原始范围的 V-01 为 PASS。IP-05E 当前 CLI 的适用性另行核对，见 A-01 最新执行补记。 | Pi 资格 V-02 按备用范围处理。 |
| Reviewer 与进程恢复边界 | V-05 原生 sandbox 的可信目录、最大启用工具和恢复探针已通过；V-06 进程身份与重启恢复也已通过。 | 提交独立系统设计就绪复评；生产 launcher 必须复用 V-05 用户级只读路径规则及显式 sandbox 启动约束。 |
| 需求的批准状态 | A-03 已批准 `372d07c`，该完整版本已生效。 | 本项已闭合。 |
| 后续使用和发布 | 技术门槛已归类，产品尚未验证。 | 无人值守之前完成适用验证。dummy 与自运行按实现里程碑验收。V-16 和 V-17 限于 1.0 门槛。 |

**当前评估：NOT READY FOR SYSTEM DESIGN。** 正式需求已获批。设计仍需要 V-01、V-05、V-06 的主力实证、目标权限和进程恢复证据。每个项目的数据授权、原生历史设置和可选发布授权在其触发时获取。历史日志显示、Remote SSH/live attach、计量与第三方复用的选择可按其对应阶段处理。[就绪评估](SYSTEM_DESIGN_READINESS.md)

## 7. 本轮决策记录

| 日期（Australia/Melbourne） | 项目 | 事件 | 状态 |
| --- | --- | --- | --- |
| 2026-12-03 | A-01 | 提交仅针对主力 Codex/Copilot、合成输入、明确账号和总费用上限的验证授权选项，等待 owner 回复。 | PENDING |
| 2026-12-03 | A-01 | Owner 选 B，使用本机当前登录的 Codex/Copilot 账号，待补合计费用上限和币种。 | PENDING |
| 2026-12-03 | A-01 | Owner 澄清已有订阅。本轮授权按订阅内各一次合成请求记录，额外费用为零。计费预检和 V-01 仍待完成。 | MODIFIED |
| 2026-12-03 | A-03 | Owner 回复「那我选A」，批准完整需求 §§1–19，Git blob `372d07cdc8fa803d20b8b36db569e32639934f9c`。该版本成为正式基线。 | APPROVED |
| 2026-12-03 | A-01 | Owner 确认两个账号有订阅，明确可在确认使用 GPT-6 Luna 后运行。Codex 用现有 Plus 订阅完成一次合成测试，Copilot 未发起请求。 | MODIFIED |
| 2026-12-03 | A-01 | Owner 明确确认 Copilot 使用 `mai-code-2-flash`。仍使用本机现有订阅和一次合成请求的授权范围。 | MODIFIED |
| 2026-12-03 | V-05 隔离路径 | Owner 选择先用 Copilot 原生 `--sandbox`；只有原生方案无法满足 V-05 时才回到外层 Bubblewrap 方案。原生 sandbox 当前仓库路径及 resume 探针已通过，生产启动器和用户级只读规则生命周期仍待验证。 | SELECTED |
| 2026-12-08 | IP-06A/B 与集成审查 | Owner 明确授权将本 PEACH 项目为 IP-06A/B 及集成审查准备的代码、文档、测试、候选快照与提示发送给 GitHub Copilot CLI；原定每步骤最多五轮。该授权不扩展到其他项目或无关运行数据。 | SUPERSEDED (round cap only; data-export scope remains approved) |
| 2026-12-08 | IP-06B 独立审查轮次上限 | Owner 将本次 IP-06B 独立审查总上限从五轮提高到十轮；前五轮已使用，授权继续第 06–10 轮。Copilot 配置及项目数据外发范围不变；IP-06B PASS 前不得开始集成审查或 IP-06C。 | APPROVED |
| 2026-12-08 | IP-06B 人类响应身份与独立审查上限 | Owner 选择当前本地 OS 账号（观察到 UID 1000、用户名 `yu`）同时作为本项目 Owner 和操作员，按系统设计使用 OS 身份及受保护本地控制端点，不另设身份提供方。Owner 将 IP-06B 独立审查总上限从十轮提高到二十轮；前十轮已用，授权最多继续第 11–20 轮。既有 Copilot 数据外发范围不变；IP-06B PASS 前不得开始集成审查或 IP-06C。 | APPROVED |
