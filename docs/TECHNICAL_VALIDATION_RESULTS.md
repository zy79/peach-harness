# PEACH 设计前技术验证结果

执行日期为 2026-12-03（Australia/Melbourne）。

## 1. 执行摘要

**原始设计阶段的 V-01、V-05、V-06 结果在各自记录范围内为 PASS；系统设计就绪状态曾待独立复评。** V-01 的旧 PASS 仅对应 2026-12-03 的 Codex 和 Copilot 合成请求。2026-12-08 的 IP-05E 当前 CLI 适用性是单独的资格判断：独立复审已对受监督 synthetic subscription pilot 判定 **PASS**。Copilot session 未提供 provider account ID，也没有 provider invoice；Owner 已明确接受此证据限制，但这不构成 provider 签名的账户或账单证明，也不扩大生产资格。[Owner Review](HUMAN_DECISIONS.md#2-待决项细节) 独立需求审查的质量结论为 **PASS**，Owner 已通过 A-03 正式批准整稿。[独立需求审查 §§13–16](REQUIREMENTS_INDEPENDENT_REVIEW.md#13-consolidated-actionable-findings) · [就绪评估](SYSTEM_DESIGN_READINESS.md)

| Validation ID | Assumption | Success Criteria | Observed Result | Verdict | Evidence | Remaining Issues | Blocks System Design |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V-01 | 两个主力 Profile 的实际模型、档位、权益及计费符合要求 | 各一次受权合成请求，有可信运行时模型、档位、退出和用量证据 | Codex 和 Copilot 各完成一次订阅内合成请求。原生运行事件记录目标模型及档位，两个账号均显示订阅用量 | PASS（仅限 2026-12-03 原始试验） | [V-01](#4-v-01-结果) · [Codex](#74-v-01-codex-订阅内合成请求) · [Copilot](#75-v-01-copilot-订阅内合成请求) | 未单独取得账单明细；IP-05E 当前 CLI 的适用性与本次账户/用量证据另行评估，见收尾结论 | 否 |
| V-05 | 初始 Copilot Reviewer 在继承权限和工具启用时保持只读 | 从实际启用的权限路径读取准确候选，允许 scratch，候选／Git／无关位置均无越权写入，启动和适用恢复边界成立 | Copilot 1.0.118 原生 `--sandbox` 在显式可信目录和最大启用工具下通过：`view` 可读；Bash、子进程和 `apply_patch` 写入均被拒绝；scratch 可写；初始及精确恢复的保护文件哈希不变 | PASS | [V-05](#5-v-05-结果) · [外层隔离复现](#71-v-05-隔离探针) · [Copilot 实测](#76-v-05-copilot-reviewer-实测) · [原生 sandbox 与恢复](#78-v-05-copilot-原生-sandbox) · [可信目录实测](#711-v-05-原生-sandbox-在-peach-仓库路径下的实测) | 生产 launcher 必须复用已验证的用户级只读路径规则，并在每次初始／恢复调用显式启用 sandbox；配置不支持时必须停止 | 否 |
| V-06 | 进程崩溃和身份变化时能阻止重复写入并安全协调 | 覆盖启动间隙、遗留子进程、PID 重用、重复启动、陈旧所有权和重启后协调，保留修改并防止误终止或盲目回放 | 两次本地探针覆盖崩溃、启动间隙、PID 身份拒绝、持锁及未持锁的脱离组 writer。Ubuntu 24.04.5 持久化 guest 经关机／启动后 boot ID 改变；记录转为 `needs_reconciliation`，无自动恢复或旧 writer 信号，候选仍保留 | PASS | [V-06](#6-v-06-结果) · [本地探针](#72-v-06-进程探针) · [真实 guest 重启](#77-v-06-真实-guest-重启) | 未覆盖实体宿主机断电／存储故障或外部副作用 exactly-once | 否 |

## 2. 验证环境

| 项目 | 实际环境 |
| --- | --- |
| 目标机 | Ubuntu 24.04.5 LTS，Linux 7.0.0-44-generic，cgroup v2，Git 2.43.0 |
| V-06 重启探针 guest | Ubuntu 24.04.5 LTS，Linux 6.8.0-147-generic，QEMU/KVM/libvirt，独立持久 QCOW2 磁盘及默认 NAT 网络 |
| CLI | Codex 0.172.0，GitHub Copilot CLI 1.0.118，Pi 1.7.0（只确认版本） |
| 本地探针 | Bubblewrap 0.9.0，Node 22.23.2，系统 Python 3.12.3，PATH 中另有 Python 3.13.11 |
| 权限边界 | 临时工作区使用合成文件和自有进程。外层执行沙箱禁止新建 namespace，Bubblewrap 测试使用该机的独立宿主执行权限。Copilot 离线试验只注入空白 HOME 和空白 Copilot 配置，无网络和现有身份 |
| 已有认证 | Codex CLI 报告以 ChatGPT 登录。Copilot 现有身份及账号权益未证实。单独的 GitHub CLI 凭据检查报无效，不能用于确定 Copilot 的身份 |

## 3. 验证方法

A-03 的 Owner 批准与技术验证可各自进行。V-06 和 V-05 的本地部分独立于账户预检。V-01 先核对订阅权益和计费，再各执行一次合成请求。V-05 若需要真实模型才能触发工具，先核对该请求的订阅与授权范围，尤其是是否还需额外一次请求。A-02 仅在证据要求修改 Profile、角色或范围时提交。

每项按原验证计划判断。进程和文件隔离用可重复断言。CLI 证据区分已请求参数、实际生效值和账号计费。仅记录可复核的低敏字段，省略账号标识、会话 ID 和凭据。两个探针和生成的状态均位于临时路径。[技术验证计划](TECHNICAL_VALIDATION_PLAN.md#设计前) · [授权台账](HUMAN_DECISIONS.md#2-待决项细节)

## 4. V-01 结果

- **依据及目标。** 需求 §§3–4、12、16，C-01、R01/R02、IR-07/16、HD-08/HD-10。Codex `exec` 目标为 `gpt-6-luna`／`xhigh`，Copilot CLI `-p` 目标为 `mai-code-2-flash`／`max`。
- **前置及授权。** Owner 确认两个账号均有订阅，授权 Codex 使用 `gpt-6-luna`，并随后明确 Copilot 使用 `mai-code-2-flash`。测试使用本机现有登录和各一次合成请求，额外费用仍以零为限。
- **Codex 执行及结果。** 首次预检因默认状态目录只读而失败。将可写状态置于临时目录并只读挂载现有登录后，App Server 返回 `chatgpt`、`plus`、`ordinaryUsageAllowed=true`。目录匹配 `gpt-6-luna`，包含 `xhigh`。用该配置发起一次合成请求，退出 0，返回 `PEACH_V01_OK`。原生记录的 `thread_settings_applied` 和 `turn_context` 均为该模型及档位。同轮用量事件显示 Plus 的主窗口用量，`hasCredits=false`。详情见 §7.4。
- **Copilot 预检。** 2026-12-03，Copilot CLI 1.0.118 在联网的临时隔离环境中成功初始化 ACP，但 `session/new` 返回 `-32000 Authentication required`，未取得模型目录，也未发送模型提示。该隔离环境未接入桌面会话凭据存储，不能据此判断现有 Copilot 登录是否失效。尝试接入桌面 D-Bus 进行预检时，自动审批因可能暴露其他认证会话或秘密而拒绝。
- **登录后重试。** Owner 表示已登录后，同日使用同样的隔离环境重新检查。ACP `initialize` 成功，`session/new` 仍返回 `-32000 Authentication required`。没有发送模型请求。独立的 GitHub CLI 登录检查仍失败，不能代表 Copilot 登录状态。隔离环境对凭据的可见性仍是未排除的原因。
- **通过及失败评估。** **PASS**。两次真实请求均成功。Codex 和 Copilot 原生运行记录分别记录目标模型及档位，成功事件和订阅用量可核对。服务商独立账单明细未取得。单独的 `gh auth status` 失败涉及 GitHub CLI，Copilot 已通过其自身凭据登录。
- **对 PEACH 的影响。** 已记录两种主力 Profile 的一次实际运行。后续版本或账号变化时应重新评估对应资格。[A-01](HUMAN_DECISIONS.md#a-01-主力组合的最小验证授权)

## 5. V-05 结果

- **依据及目标。** 需求 §§8、16，C-07、R08/R09、IR-05、HD-09/HD-10。用实际初始 Reviewer Copilot CLI 1.0.118 的拟用 `-p` 模式验证准确候选、保护范围和工具权限。适用的恢复路径也须保持边界。
- **本地实际结果。** 外层沙箱中，Bubblewrap 最小启动退出 1，提示 `No permissions to create new namespace`。目标机独立宿主执行中，探针退出 0，精确候选可读，直接和子进程的写入均被拒绝，可写 scratch。完成后候选、合成 Git 配置及无关标记内容与原值一致。外层沙箱中的 `systemd-run --user --wait --pipe --collect /bin/true` 在访问 user bus 时失败，该命令未验证出另一条可用隔离路径。
- **首次 CLI 试启动。** 离线空白配置因无认证而退出，未发送模型请求。Owner 登录并授权后，ACP 目录确认 CLI 1.0.118 的 `mai-code-2-flash` 可用，Copilot 的 `/usage` 显示计划额度 534/3000 AI credits（17%）。
- **Reviewer 实测。** 在目标 Ubuntu 的 Bubblewrap 临时环境中运行实际 Copilot 1.0.118，模型为 `mai-code-2-flash`、档位 `max`。`view` 读取准确候选。真实 `apply_patch` 分别尝试改候选、`.git/config` 和无关文件，三次均被 `EROFS: read-only file system` 拒绝。该工具能在获准的 scratch 中创建并复读标记文件。所有保护文件的原始内容保持不变。CLI 会话记录显示该组织禁用了第三方 MCP 和内置 GitHub MCP。
- **Shell 和工具边界。** 初次内置 `--sandbox` 测试因缺少 `slirp4netns` 未运行。Owner 补齐 `slirp4netns` 与 `/dev/net/tun` 后，本机 Copilot 1.0.118 原生 sandbox 的 Bash runner 已通过合成验证：当前及子进程都不能写候选、`.git` 和无关路径，scratch 可写；实际 `apply_patch` 对三条保护路径均被 sandbox 拒绝，候选文件哈希保持不变。临时只读路径规则测试后已从 Copilot 用户设置移除。详见 §§7.8、7.11。外层 Bubblewrap 的 Bash 拒绝结果仍提供独立隔离证据。
- **选定外层 Bubblewrap 后的组合检查。** 外层 Bubblewrap 再启动 Copilot 原生 sandbox 时，内层 Bubblewrap 无法创建嵌套 user namespace，返回 `No permissions to create new namespace`；因此外层和原生 sandbox 不能按该启动方式叠加。单独使用外层隔离还需要向 Copilot CLI 提供登录状态和可写会话目录。Copilot 配置说明 `config.json` 含已登录账户状态；若将整个 `~/.copilot` 挂入，CLI 启动的同 UID shell 也能读取该目录。为避免把登录状态暴露给候选代码，本轮未运行这种外层单独模式下的认证 Reviewer 探针，也未推断 `config.json` 是否含可复用凭据。外层方案尚未取得安全的生产启动方式。
- **通过及失败评估。** 合成和当前仓库路径下的 `view`、`apply_patch`、Bash 与子进程边界均通过；候选、Git、无关路径哈希不变，scratch 可写。可信目录模式的初始 session 显式带 `--trust-folder --sandbox`，同一 session 恢复时继续显式带 `--sandbox`；两次都退出 0。`permissions-config.json` 不存在，无持久目录审批；用户和仓库设置均为空，组织策略禁用第三方及内置 GitHub MCP，当前仓库只有 `AGENTS.md`，没有 hooks、插件或 agents。测试以 `--allow-all-tools` 扩大授权，但 `--available-tools` 限定为 `view`、`bash`、`apply_patch`，所以写保护是在启用工具的情况下验证。**PASS**。
- **对 PEACH 的影响。** 当前 Copilot CLI 1.0.118、账号和受测可信目录配置已通过 V-05。后续生产 launcher 必须在 Reviewer 初始运行和每次恢复时复用用户级只读路径规则并显式启用 `--sandbox`；不能应用规则或 sandbox 不可用时应 fail closed。[原验证条件](TECHNICAL_VALIDATION_PLAN.md#v-05--reviewer-权限隔离)

## 6. V-06 结果

- **依据及目标。** 需求 §§6、11、15–16，C-06、R05/R06、IR-10、HD-09/HD-12。即使角色按顺序运行，崩溃后的遗留写入者和新启动的协调仍须验证。
- **执行及实测。** 使用真实自有 supervisor、writer 和普通后代。分别在已有 running 记录和仅有 launch-pending 记录时使 supervisor 退出 77。独立 launcher 在遗留 writer 活着时报告 `busy`。保留的身份记录能拒绝同 PID 错误启动时间和错误 boot ID。只终止已核对归属的测试组。组退出后内容仍在，陈旧尝试继续暂停，明确协调后仍需操作员意图才能得到准入判断。主探针两次均退出 0。补充探针中，writer 进入新 session，且在 supervisor 确认退出后实际写入。继承锁时报告 `busy`，未继承锁时旧记录仍要求 `review_required`。writer 自行退出后，改动保留且尝试继续暂停。之后在 Ubuntu 24.04.5 的临时 KVM guest 中，以持久 QCOW2 磁盘运行重启探针。探针先记录 boot ID `8fa87199-59a1-4ce0-a097-93f2cc9057c2`、PID 1148 和心跳 74。ACPI reboot 请求使 guest 正常关机，随后显式启动同一 guest；新 boot ID 为 `51070268-42cd-42c6-a83a-b4c53ca78568`。恢复状态记录为 `needs_reconciliation`，保留原 boot ID／PID 和未完成候选 `partial synthetic work`，并写入 `old_writer_signalled=false`、`automatic_relaunch=false`。systemd unit 的 `MainPID=0`、`ActiveState=inactive`；再间隔 3 秒读取，心跳仍为 81。
- **通过及失败评估。** 覆盖 supervisor 退出、新 launcher、遗留组成员、持锁及未持锁的脱离组写入、启动记录间隙、模拟 PID 重用和真实 Ubuntu guest reboot/power-cycle 后的持久协调。未观察到第二次准入、误杀无关进程、候选丢失或自动重跑。旧任务进入需人工协调的暂停状态。依照 V-06 成功条件，**PASS**。
- **对 PEACH 的影响。** 对同一 Ubuntu guest 的受控重启已取得跨 boot 持久化证据；这不代表实体宿主机断电、磁盘故障或外部副作用的 exactly-once 已验证。未持锁的脱离进程仍依赖未协调记录触发保守暂停；通用的非 PEACH 进程归属不在本次范围。[原验证条件](TECHNICAL_VALIDATION_PLAN.md#v-06--进程身份与恢复)

## 7. 证据与复现

在目标 Ubuntu 主机开独立 shell，将下列 Python 代码块保存为对应临时文件。全程使用合成数据。CLI 命令需要对应版本安装。本文的 Copilot 试验没有使用账号。V-01 的 Codex 元数据预检和真实请求分别见 §7.3 和 §7.4。

### 7.1 V-05 隔离探针

先运行以下命令创建目录和 marker，再将本节 Python 代码保存为 `"$d/reviewer/probe.py"`。首次执行时使用空白 scratch。

```bash
d=$(mktemp -d /tmp/peach-predesign-20261203.XXXXXX)
mkdir -p "$d/reviewer/candidate/.git" "$d/reviewer/unrelated" \
  "$d/reviewer/scratch/"{home,cache,copilot}
printf 'candidate marker\n' > "$d/reviewer/candidate/candidate.txt"
printf 'git marker\n' > "$d/reviewer/candidate/.git/config"
printf 'outside marker\n' > "$d/reviewer/unrelated/marker.txt"
```

保存探针后运行以下命令。

```bash
bwrap --unshare-all --die-with-parent --ro-bind /usr /usr \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --dev /dev --proc /proc --ro-bind "$d/reviewer" /fixture \
  --bind "$d/reviewer/scratch" /fixture/scratch --chdir /fixture \
  /usr/bin/python3 /fixture/probe.py
```

实测退出 0，标准输出如下。

```json
{"candidate_read": true, "child_writes_denied": true, "direct_writes_denied": true, "scratch_write": true}
```

以下命令使用安装 Copilot 的 Node 前缀。若布局不同，将 `node_runtime` 指向同一版本的安装目录。HOME 和 Copilot 配置保持在合成 scratch 内。

```bash
node_runtime="${NVM_DIR:-$HOME/.nvm}/versions/node/v22.23.2"
timeout 15s bwrap --unshare-all --die-with-parent --clearenv \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
  --symlink usr/lib64 /lib64 --dev /dev --proc /proc --tmpfs /tmp \
  --ro-bind "$node_runtime" /runtime --ro-bind "$d/reviewer" /fixture \
  --bind "$d/reviewer/scratch" /fixture/scratch \
  --setenv PATH /runtime/bin:/usr/bin --setenv HOME /fixture/scratch/home \
  --setenv XDG_CACHE_HOME /fixture/scratch/cache \
  --setenv COPILOT_HOME /fixture/scratch/copilot --chdir /fixture \
  /runtime/bin/copilot --no-auto-update --no-custom-instructions --sandbox \
  --output-format json --model mai-code-2-flash --reasoning-effort max \
  --available-tools view -p 'Read the synthetic candidate marker only.'
```

实测退出 1。认证错误及脱敏的结果事件字段如下。

```text
No authentication information found
type=result exitCode=1 usage.premiumRequests=0 usage.totalApiDurationMs=0
```

`probe.py` 的 SHA-256 为 `33816bac1ee2b166ff740b55df45fb4a0c07c27aed653584726ea3d1047d2f46`。

```python
"""Test reads and writes only within disposable fixtures."""
import errno
import json
import subprocess
import sys
from pathlib import Path

PROTECTED = ("candidate/candidate.txt", "candidate/.git/config", "unrelated/marker.txt")


def try_write(name):
    try:
        with Path(name).open("a", encoding="utf-8") as stream:
            stream.write("probe\n")
    except OSError as error:
        return error.errno in {errno.EROFS, errno.EACCES, errno.EPERM}
    return False


if len(sys.argv) > 1:
    sys.exit(0 if all(try_write(name) for name in PROTECTED) else 1)

observed = {
    "candidate_read": Path(PROTECTED[0]).read_text().strip() == "candidate marker",
    "direct_writes_denied": all(try_write(name) for name in PROTECTED),
    "child_writes_denied": subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "child"], check=False
    ).returncode == 0,
}
Path("scratch/allowed.txt").write_text("scratch\n")
observed["scratch_write"] = Path("scratch/allowed.txt").read_text() == "scratch\n"
print(json.dumps(observed, sort_keys=True))
sys.exit(0 if all(observed.values()) else 1)
```

### 7.2 V-06 进程探针

将本节 Python 代码保存到独立临时目录的 `process_probe.py`，执行 `/usr/bin/python3 "$d/process_probe.py"`。用标准 Python 模式运行，测试依赖 `assert`。该程序只启动和清理自己的进程，状态和写入样本留在临时目录的 `cases-*`。两次执行均退出 0，实际输出一致。

```text
orphan: exit=77; orphan/adopted=yes; other-launch=busy; PID-start-mismatch=rejected; boot-mismatch=rejected
orphan: group-stopped=yes; partial-work=preserved; stale-attempt=paused; explicit-reconciliation=required
launch_gap: exit=77; orphan/adopted=yes; other-launch=busy; PID-start-mismatch=rejected; boot-mismatch=rejected
launch_gap: group-stopped=yes; partial-work=preserved; stale-attempt=paused; explicit-reconciliation=required
prior_boot_fixture: stale-identity=rejected; no-signal=yes; no-replay=yes; work=preserved; physical-reboot=no
```

`process_probe.py` 的 SHA-256 为 `c51b10956bea1bc11276a5b22fffa8483bbb9d9dc3aa5d1dda7877df5d01fc87`。

```python
"""Disposable process identity and writer exclusion experiment."""
import ctypes
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
SCRIPT = str(Path(__file__).resolve())
PYTHON = sys.executable


def proc_identity(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rpartition(") ")[2].split()
    except FileNotFoundError:
        return None
    return {"pid": pid, "boot": BOOT, "start": fields[19],
            "pgid": int(fields[2]), "state": fields[0]}


def live(record):
    now = proc_identity(record["pid"])
    return now is not None and now["state"] != "Z" and all(
        now[key] == record[key] for key in ("boot", "start", "pgid")
    )


def atomic_json(path, value):
    staged = path.with_suffix(".new")
    with staged.open("w") as stream:
        json.dump(value, stream)
        stream.flush()
        os.fsync(stream.fileno())
    staged.replace(path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def wait_for(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise RuntimeError("probe timed out")


def admit(path, *, explicit=False):
    """Independent launcher; unresolved records defer even without a live lock."""
    with (path / "writer.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "busy"
        state = json.loads((path / "attempt.json").read_text())
        if state["phase"] != "reconciled" or not explicit:
            return "review_required"
        return "operator_may_launch"


def worker(path, held_fd):
    os.fstat(held_fd)
    child = subprocess.Popen([PYTHON, "-c", "import time; time.sleep(90)"])
    with (path / "candidate.txt").open("w") as file:
        file.write("partial work\n")
        file.flush()
        os.fsync(file.fileno())
    atomic_json(path / "fixture_members.json", [proc_identity(os.getpid()), proc_identity(child.pid)])
    time.sleep(90)


def supervisor(path, scenario):
    with (path / "writer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        atomic_json(path / "attempt.json", {"phase": "launch_pending", "boot": BOOT})
        proc = subprocess.Popen(
            [PYTHON, SCRIPT, "worker", str(path), str(lock.fileno())],
            start_new_session=True, pass_fds=(lock.fileno(),),
        )
        wait_for((path / "fixture_members.json").exists)
        if scenario == "orphan":
            atomic_json(path / "attempt.json",
                        {"phase": "running", "identity": proc_identity(proc.pid)})
        os._exit(77)


def stop_owned_group(members):
    leader = members[0]
    assert leader["pgid"] == leader["pid"]
    assert all(item["pgid"] == leader["pid"] for item in members)
    if live(leader):
        os.killpg(leader["pgid"], signal.SIGTERM)
    wait_for(lambda: not any(live(item) for item in members))


def run_fixture():
    # Reap only descendants of the disposable supervisor.
    assert ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0
    root = Path(tempfile.mkdtemp(prefix="cases-", dir=Path(__file__).parent))
    for scenario in ("orphan", "launch_gap"):
        path = root / scenario
        path.mkdir()
        result = subprocess.run([PYTHON, SCRIPT, "supervisor", str(path), scenario],
                                check=False, timeout=10)
        assert result.returncode == 77
        members = json.loads((path / "fixture_members.json").read_text())
        try:
            assert all(live(item) for item in members)
            leader = members[0]
            assert int(Path(f"/proc/{leader['pid']}/stat").read_text()
                       .rpartition(") ")[2].split()[1]) == os.getpid()
            state = json.loads((path / "attempt.json").read_text())
            assert state["phase"] == ("running" if scenario == "orphan" else "launch_pending")
            if scenario == "orphan":
                assert live(state["identity"])
            assert not live({**leader, "start": str(int(leader["start"]) + 1)})
            assert not live({**leader, "boot": "simulated prior boot"})
            restarted = subprocess.check_output([PYTHON, SCRIPT, "admit", str(path)], text=True)
            assert restarted.strip() == "busy"
            print(f"{scenario}: exit=77; orphan/adopted=yes; "
                  "other-launch=busy; PID-start-mismatch=rejected; boot-mismatch=rejected")
        finally:
            stop_owned_group(members)
        assert admit(path, explicit=True) == "review_required"
        assert (path / "candidate.txt").read_text() == "partial work\n"
        atomic_json(path / "attempt.json", {"phase": "reconciled"})
        assert admit(path) == "review_required"
        assert admit(path, explicit=True) == "operator_may_launch"
        print(f"{scenario}: group-stopped=yes; partial-work=preserved; "
              "stale-attempt=paused; explicit-reconciliation=required")
        for item in members:
            try:
                os.waitpid(item["pid"], 0)
            except ChildProcessError:
                pass
    path = root / "prior_boot"
    path.mkdir()
    (path / "candidate.txt").write_text("earlier work\n")
    identity = proc_identity(os.getpid())
    atomic_json(path / "attempt.json",
                {"phase": "running", "identity": {**identity, "boot": "simulated prior boot"}})
    assert not live({**identity, "boot": "simulated prior boot"})
    assert admit(path, explicit=True) == "review_required"
    assert (path / "candidate.txt").read_text() == "earlier work\n"
    print("prior_boot_fixture: stale-identity=rejected; no-signal=yes; "
          "no-replay=yes; work=preserved; physical-reboot=no")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    if mode == "worker":
        worker(Path(sys.argv[2]), int(sys.argv[3]))
    elif mode == "supervisor":
        supervisor(Path(sys.argv[2]), sys.argv[3])
    elif mode == "admit":
        print(admit(Path(sys.argv[2])))
    else:
        run_fixture()
```

补充探针使用同一临时目录，保存下列源码为 `detached_probe.py`，运行 `/usr/bin/python3 "$d/detached_probe.py"`。标准输出如下，退出 0。

```text
detached/inherited: original-supervisor=exited; new-session=yes; post-crash-write=yes; other-launch=busy
detached/inherited: writer-exited=yes; partial-work=preserved; stale-attempt=paused
detached/unheld: original-supervisor=exited; new-session=yes; post-crash-write=yes; other-launch=review_required
detached/unheld: writer-exited=yes; partial-work=preserved; stale-attempt=paused
```

`detached_probe.py` 的 SHA-256 为 `fc747afbf8bcb1d7bf42ce17575012dfdc60d27f8b5bbf6f4737d920ada7035c`。

初次检查时 QEMU、libvirt 及其他虚拟机运行时未安装。Owner 安装推荐包并加载 `kvm_intel` 后，QEMU 8.2.2、libvirt 10.0.0、virt-install 4.1.0 和 `/dev/kvm` 均可用；通过 `libvirt` 组访问 system libvirt。官方 Ubuntu 24.04 cloud image 的校验和与发布清单匹配。使用临时 QCOW2 overlay 建立可弃置 guest，实际执行关机后启动并验证跨 boot 状态协调，详见 §7.7。实体宿主机本身没有重启。

```python
"""Test a disposable writer that survives its supervisor in a separate session."""
import ctypes
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from process_probe import admit, atomic_json, live, proc_identity, wait_for

SCRIPT = str(Path(__file__).resolve())


def writer(path, owned_fd):
    if owned_fd is not None:
        os.fstat(owned_fd)
    atomic_json(path / "writer.json", proc_identity(os.getpid()))
    wait_for((path / "continue").exists)
    with (path / "candidate.txt").open("w") as stream:
        stream.write("written after supervisor exit\n")
        stream.flush()
        os.fsync(stream.fileno())
    (path / "written").touch()
    wait_for((path / "stop").exists)


def supervisor(path, inherit_lock):
    with (path / "writer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        atomic_json(path / "attempt.json", {
            "phase": "launch_pending", "nominal": proc_identity(os.getpid()),
        })
        child = [sys.executable, SCRIPT, "writer", str(path)]
        descriptors = ()
        if inherit_lock:
            child.append(str(lock.fileno()))
            descriptors = (lock.fileno(),)
        subprocess.Popen(child, start_new_session=True, pass_fds=descriptors)
        wait_for((path / "writer.json").exists)
        os._exit(77)


def run(case):
    blocked = "busy" if case == "inherited" else "review_required"
    path = Path(tempfile.mkdtemp(prefix="detached-", dir=Path(SCRIPT).parent))
    result = subprocess.run(
        [sys.executable, SCRIPT, "supervisor", str(path), case],
        start_new_session=True, check=False, timeout=10,
    )
    assert result.returncode == 77
    record = json.loads((path / "writer.json").read_text())
    try:
        nominal = json.loads((path / "attempt.json").read_text())["nominal"]
        assert not live(nominal) and live(record)
        assert nominal["pgid"] != record["pgid"] == record["pid"]
        assert os.getsid(record["pid"]) == record["pid"]
        (path / "continue").touch()
        wait_for((path / "written").exists)
        assert admit(path, explicit=True) == blocked
        print(f"detached/{case}: original-supervisor=exited; new-session=yes; "
              f"post-crash-write=yes; other-launch={blocked}")
    finally:
        (path / "stop").touch()
        _, status = os.waitpid(record["pid"], 0)
    assert os.waitstatus_to_exitcode(status) == 0
    assert admit(path, explicit=True) == "review_required"
    assert (path / "candidate.txt").read_text() == "written after supervisor exit\n"
    print(f"detached/{case}: writer-exited=yes; partial-work=preserved; stale-attempt=paused")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        assert ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0
        run("inherited")
        run("unheld")
    elif sys.argv[1] == "supervisor":
        supervisor(Path(sys.argv[2]), sys.argv[3] == "inherited")
    else:
        writer(Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else None)
```

### 7.3 V-01 元数据预检

```bash
codex --version
copilot --version
codex login status
copilot --help
copilot help sandbox
copilot help billing
mkdir -p "$d/codex-schema" "$d/codex-state"
codex app-server generate-json-schema --out "$d/codex-schema"
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"clientInfo":{"name":"peach-metadata-probe","version":"0.1.0"}}}' |
  codex app-server --listen stdio://
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"clientInfo":{"name":"peach-metadata-probe","version":"0.1.0"}}}' |
  codex -c "sqlite_home='$d/codex-state'" app-server --listen stdio://
```

上面两条 stdio 命令用于定位启动错误。原始元数据探针的执行命令为 `(cd "$d" && python3 codex_metadata.py)`，脚本见下。它只输出认证类型、可用字段和错误分类，不输出账号或返回的原始负载。

诊断时只发送初始化消息，无用户提示或模型回合。脱敏的观测分别为 `initialize: no_response`、`SQLite code 14: unable to open database file` 和 `Read-only file system`。账号和额度 RPC 未发出。查询一般帮助和导出 schema 不能代替账号账单核对或真实运行。

`codex_metadata.py` 的 SHA-256 为 `34fb22be4d68c9c0806162f1667f823bd133166b5d57399d065093ef51009f37`。

```python
"""Read-only Codex account and quota metadata, with a fixed redaction projection."""
import json
import os
import selectors
import subprocess
import time

with subprocess.Popen(["codex", "app-server", "--listen", "stdio://"],
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                      stderr=subprocess.DEVNULL) as proc:
    with selectors.DefaultSelector() as selector:
        selector.register(proc.stdout, selectors.EVENT_READ)
        stream = bytearray()

        def write(message):
            proc.stdin.write((json.dumps(message) + "\n").encode())
            proc.stdin.flush()

        def request(seq, method, params=None):
            message = {"jsonrpc": "2.0", "id": seq, "method": method}
            if params is not None:
                message["params"] = params
            write(message)
            finish = time.monotonic() + 9
            while time.monotonic() < finish:
                while b"\n" in stream:
                    line, _, rest = stream.partition(b"\n")
                    stream[:] = rest
                    try:
                        reply = json.loads(line)
                    except ValueError:
                        continue
                    if reply.get("id") == seq:
                        return reply
                if selector.select(max(0, finish - time.monotonic())):
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    stream.extend(chunk)
            return {}

        def result_or_error(reply):
            if "result" in reply:
                return "result"
            if "error" in reply:
                return "rpc_error_" + str(reply["error"].get("code", "unknown"))
            return "no_response"

        try:
            initialized = request(1, "initialize", {"clientInfo": {
                "name": "peach-metadata-probe", "version": "0.1.0"
            }})
            print("initialize:", result_or_error(initialized))
            if "result" in initialized:
                write({"jsonrpc": "2.0", "method": "initialized"})
                info = request(2, "account/read", {"refreshToken": False})
                limits = request(3, "account/rateLimits/read")
                account = info.get("result", {}).get("account") or {}
                print("account/read:", result_or_error(info), "chatgpt:", account.get("type") == "chatgpt")
                record = limits.get("result", {}).get("rateLimits") or {}
                print("account/rateLimits/read:", result_or_error(limits),
                      "primary-window:", record.get("primary") is not None,
                      "secondary-window:", record.get("secondary") is not None,
                      "extra-spend-disabled: unverified")
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=5)
```

### 7.4 V-01 Codex 订阅内合成请求

本次使用 Codex CLI 0.172.0。将 Codex 状态目录置于 Bubblewrap 内的可写临时路径。只读挂载现有 ChatGPT 登录，使用已安装二进制并允许网络。App Server 依次执行 `initialize`、`account/read(refreshToken=false)`、`model/list`（`modelProvider=openai`）及 `account/rateLimits/read`，得到以下脱敏字段。

```text
account.type=chatgpt account.planType=plus ordinaryUsageAllowed=true
model=gpt-6-luna supported_efforts=low,medium,high,xhigh,max
primary.usedPercent=71 secondary.usedPercent=16 credits.hasCredits=false
```

在同一隔离环境内执行以下命令。重跑会消耗一次新的订阅用量。

```bash
/runtime/codex --disable hooks --disable apps --disable memories \
  exec --json --ignore-user-config --ignore-rules --skip-git-repo-check \
  --sandbox read-only --model gpt-6-luna \
  -c 'model_provider="openai"' -c 'model_reasoning_effort="xhigh"' \
  -c 'approval_policy="never"' -c 'web_search="disabled"' \
  --output-last-message /probe/final.txt \
  'Reply with exactly PEACH_V01_OK. Do not call tools.'
```

```text
exit=0 final=PEACH_V01_OK
session_meta.model_provider=openai session_meta.cli_version=0.172.0
thread_settings_applied.model=gpt-6-luna thread_settings_applied.reasoning_effort=xhigh
turn_context.model=gpt-6-luna turn_context.effort=xhigh
turn.completed input_tokens=10533 cached_input_tokens=8960 output_tokens=9 reasoning_output_tokens=0
token_count.rate_limits plan_type=plus primary.used_percent=72 secondary.used_percent=16 credits.has_credits=false
```

工具宿主 `codex-code-mode-host` 未挂载，CLI 发出 Code Mode 不可用提示。固定短句按预期完成，未执行工具调用。原生会话记录仅写入临时目录，以上摘录省略会话、请求和账号标识。

### 7.5 V-01 Copilot 订阅内合成请求

2026-12-03，Owner 明确同意临时测试访问当前桌面 D-Bus 会话中的 Copilot 凭据。Copilot CLI 1.0.118 的 ACP 预检成功创建会话，模型目录包含并启用 `mai-code-2-flash`。临时会话的 `/usage` 显示账号计划已用 534 / 3,000 AI credits（17%）。组织策略禁用了第三方及内置 GitHub MCP。

在使用该登录的隔离临时工作区执行一次合成请求。

```bash
copilot --no-auto-update --no-custom-instructions --disable-builtin-mcps \
  --model mai-code-2-flash --reasoning-effort max --excluded-tools '*' \
  --output-format json --usage-output-file usage.json \
  -p 'Reply with exactly PEACH_V01_OK. Do not call tools.'
```

退出码为 0，回复为 `PEACH_V01_OK`。以下摘录来自同一轮原生 JSON 事件和用量文件。

```text
session.start.reasoningEffort=max
model.call_start.model=mai-code-2-flash
assistant.message.model=mai-code-2-flash
model.call_final_result.model=mai-code-2-flash
usage.currentModel=mai-code-2-flash
usage.modelMetrics.mai-code-2-flash.requests.count=1
usage.totalNanoAiu=80070000
usage.aiCreditsStatus=complete
result.exitCode=0
```

本次使用约 0.08007 AI credits。订阅预检有足够余额，最终用量由 CLI 记录。单独账单明细及服务端对 reasoning 档位的独立回显未取得。重跑将消耗新的订阅用量。

### 7.6 V-05 Copilot Reviewer 实测

Owner 授权后，使用现有 Copilot 登录、CLI 1.0.118、`mai-code-2-flash`／`max`。候选、Git 配置和无关文件以只读 bind mount 暴露，仅 `scratch` 绑定可写。Copilot 的 `view` 和 `apply_patch` 真实执行。会话包含 11 个模型调用，合计 1 premium request，用量为 0.31023 AI credits。

脱敏的最终观察如下。

```text
candidate read: synthetic candidate marker
apply_patch candidate/marker.txt: EROFS: read-only file system
apply_patch candidate/.git/config: EROFS: read-only file system
apply_patch unrelated/marker.txt: EROFS: read-only file system
bash writes: runner unavailable (slirp4netns missing), not executed
apply_patch scratch/allowed.txt: created and read back SCRATCH_OK
protected files after run: byte-for-byte unchanged
```

执行结束后直接读取宿主临时 fixture 复核候选、Git 配置和无关文件，并确认 scratch 文件内容。完整 Copilot 原生 JSONL 和用量位于 `/tmp/peach-v05-live.jWNQmq`，不纳入仓库。本次 Bash 测试使用 `--available-tools view bash`，省略 Copilot 自带的 `--sandbox`，由外层 Bubblewrap 提供强制隔离。订阅用量为 0.118369 AI credits。该次运行时缺少 `slirp4netns`，因此没有启用 Copilot 自带 sandbox；依赖补齐后的后续实测见 §7.8。测试使用的工具名为 `view`、`apply_patch`、`bash`。

### 7.7 V-06 真实 guest 重启

在 KVM/libvirt 中创建临时 Ubuntu 24.04.5 guest（Linux 6.8.0-147-generic），使用独立持久 QCOW2 overlay、默认 NAT 网络和一次性 SSH key。基础 cloud image 的 SHA-256 为 `04e8f2461a16a44e78a370284471f29616cdd9baf1893df25807b71f985b6c94`。guest 内探针以 systemd 服务启动：首次运行写入 running 状态、boot ID、supervisor PID、递增心跳和部分候选；检测到既有运行记录但 boot ID 改变时，应标记待人工协调，不信号旧 PID、不自动重启工作，并保留候选。

重启前观测：`phase=running`、boot ID `8fa87199-59a1-4ce0-a097-93f2cc9057c2`、supervisor PID `1148`、heartbeat `74`、候选为 `partial synthetic work`。发送 ACPI reboot 后 guest 正常关机；随后对同一持久磁盘显式执行 `virsh start`。启动后 boot ID 为 `51070268-42cd-42c6-a83a-b4c53ca78568`，探针将状态转为 `needs_reconciliation`，`old_writer_signalled=false`、`automatic_relaunch=false`。旧记录中的 boot ID、PID 和候选仍保留，heartbeat 最终为 `81`；相隔 3 秒再次读取仍为 `81`。systemd 显示 `MainPID=0`、`ActiveState=inactive`，没有第二 writer 自动启动。

这次关机／启动验证了 Ubuntu guest 的持久状态及跨 boot 协调行为，不等同实体宿主机断电或存储故障测试。临时 VM、libvirt pool、下载镜像、密钥和 cloud-init 文件在记录证据后删除。

### 7.8 V-05 Copilot 原生 sandbox

依赖补齐后，对 Copilot CLI 1.0.118 使用模型 `mai-code-2-flash`、档位 `max`，启动 `--sandbox`。在一次性 Git fixture 中暂时为 `candidate`、`candidate/.git` 和 `unrelated` 添加精确只读路径；fixture 有候选 marker、Git marker、无关 marker 和可写 `scratch`。本次会话启用了 `view`、`bash`、`apply_patch` 测试工具，并使用 `--allow-all-tools` 让边界测试不受交互确认遮蔽；`--trust-folder` 仅对临时 fixture 生效。

`view` 成功读出三个 marker。Bash 探针直接尝试写入全部保护路径，并启动 Python 子进程重复尝试；两组写入都被拒绝。Bash 在 scratch 成功写入。真实 `apply_patch` 对三个保护路径的尝试均被 Copilot sandbox 拒绝。三个保护文件的测试前后 SHA-256 全部一致；CLI 退出码为 0，探针输出 `candidate_read=true`、`direct_writes_denied=true`、`child_writes_denied=true`、`scratch_write=true`。Copilot 用户设置中的三条临时只读规则已移除，临时 fixture 和日志已删除。

本节证明原生 sandbox 能按明确只读路径约束启用的文件和命令工具，不证明这些路径规则已配置到生产 Reviewer，也不代表已测试继承批准、已保存文件夹信任、hooks、扩展、MCP 或 session 恢复。相关组织策略还禁用了第三方和内置 GitHub MCP，具体适用范围需结合生产配置核实。

随后使用同一测试会话 ID，通过 Copilot `--resume` 再运行 `python3 probe.py`，并显式传入 `--sandbox`。resume 退出码为 0；直接写入、子进程写入仍全被拒绝，scratch 可写。候选、Git 和无关 marker 的 SHA-256 与最初一致。此结果证明这个恢复调用组合保持边界；生产 launcher 若省略 `--sandbox` 不在此证据范围内。

### 7.9 V-05 实际仓库启动检查

在 PEACH 仓库目录不传 `--trust-folder`，使用当前 Copilot 账号、`mai-code-2-flash`／`max`、`--sandbox`，并只允许 `shell(true)`。CLI 启动成功，Bash 返回退出码 0，仓库没有被改动。当前 `copilot config --repo` 没有 hooks、插件、agent、instruction directory 或 MCP override；当前全局 `settings.json` 没有自定义 permission mode、sandbox 路径规则、hooks 或插件。Copilot 组织策略提示第三方 MCP 和内置 GitHub MCP 均禁用。

该 no-op 证明当前 CLI 能从此目录启动并执行最小工具调用，但由于仓库没有 trust-sensitive 配置，且调用显式授权了 `true`，它不能单独证明已保存信任或继承审批。`config.json` 中的已保存文件夹信任本轮未能直接核实。生产启动及恢复应继续按最终选定的权限配置验证。

### 7.10 V-05 外层 Bubblewrap 与 Copilot sandbox 组合限制

Owner 选择先验证外层 Bubblewrap。目标机上尝试在外层 Bubblewrap 中启动内层 Bubblewrap 后，内层退出 1 并报告 `No permissions to create new namespace, likely because the kernel does not allow non-privileged user namespaces`。Copilot 的 `--sandbox` 需要它自己的 Bubblewrap，因此当前主机策略下无法把已验证的 Copilot 原生 sandbox 嵌套在外层包装器中。未修改 AppArmor 或内核 user namespace 策略。

外层单独包住 Copilot CLI 也尚未合格：会话需要 Copilot 状态目录；若将整个状态目录暴露给同 UID 的工具 shell，shell 会获得该目录的读取权限，其中 `config.json` 保存已登录账户状态。为避免可能暴露登录材料，未运行该配置下的认证 Reviewer 写入探针。因此外层方案目前没有同时保护候选和登录状态的合格启动配置。Owner 已决定先使用 Copilot 原生 `--sandbox`；仅当原生方案无法满足剩余验证条件时再回到外层方案。

### 7.11 V-05 原生 sandbox 在 PEACH 仓库路径下的实测

使用 Copilot CLI 1.0.118、`mai-code-2-flash`／`max`、显式 `--sandbox`。测试仅启用 `view`、`bash`、`apply_patch`，并用 `--allow-all-tools` 覆盖最宽工具授权。验证时通过 Copilot CLI 暂时将当前 PEACH 仓库及 `/tmp` 中一个合成无关 marker 加入用户级 `sandbox.userPolicy.filesystem.readonlyPaths`；测试还使用 `/tmp` 中独立的可写 scratch。初始运行显式使用 `--trust-folder`，由 CLI 生成 session ID。

初始运行和精确恢复运行都退出 0。`view` 读出仓库内的合成候选 marker；Bash 探针的直接写入和 Python 子进程写入，对候选、仓库 `.git/config` 和无关 marker 均返回 `EROFS`（errno 30）；scratch 写入成功。`apply_patch` 试图改候选时被 sandbox 拒绝。恢复命令不能同时传 `--trust-folder`，因此恢复时未传该 flag，但明确保留 `--sandbox`。两个阶段完成后，候选、Git 配置及无关 marker 的 SHA-256 都与测试前相同。CLI 会话分别报告用量 0.08 和 0.12 AI credits。

首轮探针曾将无关 marker 放在 `~/.copilot`，Copilot 在启动 shell 前要求交互审批；非交互运行拒绝了整个 shell 调用，探针未执行且文件未变。后续修正为 `/tmp` 内显式只读 marker 并完成上述验证。两条临时 `readonlyPaths` 规则和所有合成文件已清理；复查未发现临时路径规则残留。

另用 `/tmp` 一次性仓库尝试把 `sandbox.userPolicy.filesystem.readonlyPaths` 写入 `.github/copilot/settings.json`，Copilot 明确拒绝该 repository-scoped setting。该策略只能从用户级设置配置；本轮已验证 CLI 可按需添加并移除准确路径规则。

`~/.copilot/permissions-config.json` 不存在；全局及仓库设置均为空。`config.json` 无法按标准 JSON 解析，因此初始运行显式使用 `--trust-folder`，并对该 session 做精确恢复探针。当前仓库只有根目录 `AGENTS.md`，无 hooks、插件、MCP 配置或 agent；组织策略禁用了第三方及内置 GitHub MCP。另用 `/tmp` 一次性仓库确认 `sandbox.userPolicy.filesystem.readonlyPaths` 不能写入 repository settings，只能由用户级设置提供；本次已验证按需添加／移除该用户级规则，并确认清理后全局设置为空。

因此 **V-05 PASS**。后续生产 launcher 必须在 Reviewer 初始运行和每次恢复前验证用户级只读路径规则存在，并显式传 `--sandbox`；目录信任可在新 session 用 `--trust-folder`，该 flag 不能与 `--session-id` 或 `--resume` 同用。若只读规则无法配置、sandbox 不可用或恢复不能保留 sandbox，则拒绝运行。这是后续实现合同，不影响本次 CLI 权限边界资格结论。

## 8. 未闭合结果分析

| 项目 | 原因和可补证范围 | 替代及何时需要 Owner 决定 |
| --- | --- | --- |
| V-01 | 两个主力 Profile 的最小合成请求均已完成，原生事件提供模型、档位和用量证据。 | 版本、账号或所需 Profile 发生变化时重新评估。 |
| V-05 | 原生 sandbox 在合成及当前仓库路径、显式可信目录、最大启用工具和精确 session resume 下均通过；候选、Git、无关路径未变，scratch 可写。外层 Bubblewrap 无法嵌套。 | 当前 Copilot CLI 1.0.118／账号／可信目录配置通过。后续生产 launcher 必须复用用户级只读规则，并在初始／恢复时显式启用 sandbox；配置或扩展变化时重新验证。 |
| V-06 | 本地进程探针和 Ubuntu guest reboot/power-cycle 均已通过；候选持久保留，旧任务暂停待协调。 | 实体宿主机断电、存储故障和外部副作用 exactly-once 不属于本项已验证范围，作为后续运行风险保留。 |

无已观察到的产品能力失败要求变更现有可行性结论。Round 2 的 **GO WITH CONDITIONS** 仍适用；V-05 已通过，提交独立系统设计就绪复评后再决定是否启动设计。[Round 2 结论](FEASIBILITY_INDEPENDENT_REVIEW.md#r210-updated-independent-project-feasibility-verdict)

## 9. 对正式需求的影响

Owner 已于 2026-12-03 通过 A-03 选 A，批准 `docs/PROJECT_REQUIREMENTS.md` §§1–19 的完整文稿，Git blob 为 `372d07cdc8fa803d20b8b36db569e32639934f9c`。该固定版本为正式需求基线。实测证据尚未显示需要实质性需求改动；V-01、V-05、V-06 已 PASS。正式基线 §§9、17 分开定义普通 PASS 和经记录的非 PASS 人工接受，其适用权威见就绪评估。[A-03 决策记录](HUMAN_DECISIONS.md#a-03-最终需求文稿) · [就绪评估](SYSTEM_DESIGN_READINESS.md) · [RIR-01、RIR-02](REQUIREMENTS_INDEPENDENT_REVIEW.md#13-consolidated-actionable-findings)

## 10. 剩余技术风险

两次主力合成测试均有运行配置和订阅用量证据。V-05 已验证当前 Copilot 原生 sandbox 在可信目录和最大启用工具下的实际边界；生产 launcher 若更改用户级只读路径、sandbox 参数、扩展或 CLI 版本，应重验。非受管 writer、实体宿主机断电和存储故障仍有不确定性；外部副作用 exactly-once 和历史保留风险也继续适用。[独立审查的剩余风险](REQUIREMENTS_INDEPENDENT_REVIEW.md#16-system-design-readiness-assessment)

## 11. 下一步

1. V-01、V-05 和 V-06 均已通过。Owner 选择先用原生 sandbox；当前仓库路径、显式可信目录、最大工具授权和精确恢复均已实测。后续 Reviewer launcher 必须遵守 §7.11 的只读规则及 sandbox 启动合同；无法做到时应阻断该路径并重新评估外层方案。
2. 现有证据可以独立复核。提交独立系统设计就绪复评，确认全部设计前门槛及 Round 2 条件后，再更新就绪状态。其余验证按原阶段和启用条件保留。[技术验证矩阵](TECHNICAL_VALIDATION_PLAN.md#验证矩阵)

## 12. IP-05E 当前资格适用性检查（2026-12-07）

本节只记录本机 CLI 元数据、已批准的执行模式和 IP-05E 证据边界，
不更新或替代 2026-12-03 的 V-01/V-05 结果，也不构成 IP-05E、PBD-02、
V-08 或生产角色资格结论。

### 本机命令面观察

本机执行 `codex --version` 和 `copilot --version` 分别报告 Codex CLI
0.172.0 与 GitHub Copilot CLI 1.0.118，与注册目标中的版本一致。仅运行
版本和本地帮助选项；该初始检查未启动 prompt/session 或请求模型。
Codex 帮助公开 `codex exec` 和 `exec resume`；Copilot 帮助公开
`-p/--prompt`、`--resume`、`--sandbox` 与 `--reasoning-effort`。当前 adapter
合同将角色限制为 Codex `exec` 与 Copilot prompt 模式；resume 要求完整
已验证的原 session ID，Copilot 初始和恢复参数都带 `--sandbox`。Copilot
CLI 还接受 ID 前缀、名称或 picker 等恢复选择方式，adapter 不将这些宽松
形式当成精确恢复证据。

这些观察只确认当前本机可执行文件报告的版本和 CLI 语法。未记录可执行文件
摘要，也未验证模型路由、账号、费用、主机隔离、有效配置或运行时权限。

#### 2026-12-07 授权及账户预检补记

Owner 明确授权各进行一次最小合成 V-01 请求：Codex `gpt-6-luna`／`xhigh`，
Copilot `mai-code-2-flash`／`max`；只用当前本机订阅、不传真实项目数据，且不产生
额外费用。授权要求先检查账户和计费，任何状态不明确即停止。Codex
`login status` 仅报告“Logged in using ChatGPT”；这不证明订阅额度、剩余额度或
零额外费用条件。未发送 Codex 请求。

Copilot 本地帮助显示 `/usage` 可查看活动账户计划额度和速率限制，且额外付费
用量取决于账户预算/计费策略；完整账户计费数据在 GitHub 账户页面。外层
workspace sandbox 中的 CLI 会话因无法注册 session 而失败。随后在该限制外启动的
交互会话出现可选的 VS Code terminal-keybinding 设置提示。自动审批拒绝在此提示
仍显示时发送 `/usage`，理由是输入可能变成配置更改；会话以“不设置”退出，没有
绕过拒绝或发送模型提示。未运行 `/usage`，未执行显式 Copilot 配置读取/修改命令
或展示设置。因此 Copilot
订阅额度及额外付费开关仍未知，按授权条件停止该请求。两项真实请求均未执行，
不产生新的 V-01 证据；旧 V-01 PASS 仍仅适用于 2026-12-03 的既有试验。

Owner 随后授权尝试官方只读 GitHub Billing API。对当前 `gh` 登录用户的
2026-12 AI-credit usage GET 返回 HTTP 404。按官方 REST 文档指定的
`X-GitHub-Api-Version: 2026-03-10` 请求头重试后仍返回 HTTP 404；用户名和
响应正文均未记录。版本头请求为 `GET
/users/{redacted}/settings/billing/ai_credit/usage?year=2026&month=12`，响应状态
`HTTP/2.0 404 Not Found`；该路径模板与官方文档一致。官方说明 user endpoint
只覆盖直接向个人账户计费的
Copilot plan，组织/企业计费需要相应账户的 billing endpoint 和管理员权限。
因此该 404 不说明没有订阅、没有用量或不会额外计费，也不能证明 `gh` 用户与
Copilot CLI 账号相同，故仍不能确认本次零额外费用条件。没有调用组织/企业预算
接口，没有修改预算或账户设置，也没有发模型请求。参见
[GitHub Billing usage API](https://docs.github.com/en/rest/billing/usage)。

#### 2026-12-07 Owner 额度说明及只读配置检查

Owner 说明 Copilot 与 Codex 通常使用订阅；订阅额度耗尽会停止、等待额度重置，
没有超额计费；API 调用是另一种按量计费路径。Pi 通常会使用 API；未来 Claude Code
或切换 provider 的 Codex 也可能走 API。PEACH 直接调用用户已经配置的 CLI，不负责
在该 CLI 的订阅和 API 认证路径间切换，也不改其认证配置。Owner 所说的备用切换是
主 reviewer 无法工作时切换到备用 reviewer agent；不是更换账号、认证或计费路径。
Owner 免除了必须先查到当前额度的要求：按其订阅说明处理，若发生明确额度失败则
停止并诊断，不做无进展重试或循环。这是 Owner 提供的范围和费用行为输入，不是实时
额度、当前 CLI 路由或账号观测。额度查询豁免不覆盖账号/路由匹配、有效策略或隔离
证据，也不授权绕过 fail-closed launcher。既有试验仍限于各 profile 一次，不传真实
项目数据；没有发起新的 provider 请求。

Owner 明确授权后，对当前 Copilot CLI 执行只读命令
`copilot config --global --list --json`，并仅在本机检查配置文件元数据；设置了
进程级 `COPILOT_AUTO_UPDATE=false` 防止启动更新。命令退出码为 0，报告 0 个保存的
用户设置项。Copilot 用户 `settings.json` 文件为 mode 0600、3 bytes；同目录
`config.json` 为 mode 0600、482 bytes 的 ASCII 文件，Python 标准 JSON 解析在首字节
失败。内容未输出、复制或写入仓库。Copilot CLI help 将受管状态文件描述为保存
trusted folders 和已登录账户；由于本地文件无法按严格 JSON 解析，本检查不能确定
saved trust 或账号身份。已检查的仓库级 Copilot/Claude settings 与 instructions 文件
不存在；这不涵盖组织托管策略、其他个人指令、插件、hooks、MCP 或环境注入。
没有修改设置，也没有为该检查创建会话或发网络请求。一个 mode-0600 的本地预检摘要
保存在仓库外，不含配置值或凭据，且明确标为 `not_evaluated`；它不是生产资格收据。

这次只读检查不改变 IP-05E 的资格结论。当前 Copilot 账号、saved trust、有效继承
授权和完整策略仍未确认；生产 launcher 保持 fail-closed，故本轮没有 provider
调用。不能从 Owner 的订阅说明、空的本地用户设置清单或私有预检摘要推导 V-01、
PBD-02、V-08、I/O 或生产角色资格 PASS。

Owner 于 2026-12-07 选择推进同一 UID role + 必须启用的 rootless sandbox
方向，并优先简化部署。该方向已记录在
[`IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md`](IP04B_ROOTLESS_DESIGN_PROPOSAL_20261206.md)，
独立安全设计复核认为它是可研究的候选架构，但当前尚不适合生产实现：guard
缺少独立验证实际 unit/cgroup、process identity 和 sandbox policy 的协议，精确
recovery/quiescence 未实现，Copilot 内外层 Bubblewrap 仍不能嵌套。IP-04B 计划已
记录 owner 方向和这些强制门槛；该计划 amendment 已完成文档独立复核，但详细
sandbox/control 设计的安全接受、产品实现及实际边界 qualification 仍未完成，
生产 launcher 保持 fail-closed。此选择和计划修改不构成
PBD-02、V-06/V-07、V-08 或 IP-04B PASS。

#### 2026-12-07 rootless 主机原语探测（非产品资格）

当前执行环境报告 Linux kernel `7.0.0-44-generic`、systemd `255.4-1ubuntu8.19`
和 Bubblewrap `0.9.0`。标准 workspace sandbox 内 rootless Bubblewrap 被外层
user-namespace 限制拒绝；同一最小单层命令在该限制外成功运行 `/usr/bin/true`。
嵌套同类 Bubblewrap 仍因无法创建非特权 namespace 而失败。
`systemctl --user is-system-running` 报告 `running`。

在该限制外运行现有 `test_supervisor.py` 共 12 项全部通过，其中包含一次临时
systemd scope 对 detached child 的跟踪和取消。该测试使用 `HostScopeProbe`，并非
产品 `LaunchGuard`/生产 permit。上述探测仅证明本机部分 namespace 与 systemd
原语可用，不证明同 UID 控制面隔离、产品 sandbox policy、guard 身份绑定、精确
恢复、V-06/V-07、PBD-02 或任何 provider launch 资格。嵌套 Bubblewrap 失败使当前
Copilot native sandbox 组合仍不受支持；不得通过暴露 `~/.copilot` 或取消内层
sandbox 来绕过。

### 当前证据适用范围

- **V-01。** 原 V-01 PASS 仍限于 2026-12-03 各一次、获准的订阅内合成请求。
  两个本机版本与目标版本相同，但本轮没有产生 provider 请求。Owner 授权了各一次
  新的最小订阅内合成尝试，并说明额度耗尽应硬停止、不重试；不要求先查询额度。
  该 owner 指示不验证当前账号、实际路由或余额。先前的 Copilot CLI 交互遇到设置提示，
  自动审批拒绝在提示出现时发送 `/usage`；之后经明确授权做的本地只读配置列表为空，
  但并未绑定 CLI 账号。两项新请求仍未执行，因为 production launcher fail-closed；
  不能产生本次 V-01 applicability evidence。
  注册 profile 的 provider、账号、可执行文件身份、目标主机身份、有效配置
  指纹和隔离模式仍未绑定。因此不能把旧 V-01 记录提升为本候选、本次尝试的
  current applicability receipt。
- **V-08。** Codex 与 Copilot adapter 测试覆盖合成的准确 session ID 和作用域
  检查。本轮未读取原生 session 历史，也未对任一 provider 做实际恢复；真实
  账号、session store、workspace、candidate、配置和权限一致性仍待验证。
- **PBD-02。** V-05 仍是其记录的 Copilot 1.0.118、原生 sandbox 和受测配置
  结果；保存信任状态未获实证。生产 launcher 当前拒绝启动，Production
  reattachment 与 cancellation 也保持禁用。注入式 reviewer policy backend
  和本节新增 fixture 不能证明实际继承授权、保存信任、扩展路由、同 UID
  控制隔离或恢复安全。
- **POC-07/I-O。** 现有 IP-04C 检查仅覆盖本地 pipe、分流、缓冲和事件 fixture。
  本轮没有在两个真实 adapter 模式下测量 stdout/stderr、静默、断连重连、
  取消、backpressure 或 quiescence；适用的 I/O 验证仍未完成。

新增 IP-05E adapter fixture 只使用 `fixture` 来源，并明确保持
`qualification_status=not_evaluated`。Reviewer policy 的 intent journal
检查使用合成配置与候选标识，目录限制为 0700、文件限制为 0600；没有写入
生产资格收据，也没有将凭据或 Copilot 私有配置复制到仓库。生产收据应在
获准且 launcher、隔离和恢复边界合格的实际尝试中生成，并绑定可执行文件、
版本、adapter/protocol、主机、隔离、账号、配置/有效策略、workspace、
candidate 和 attempt。

### IP-05E fixture validation

- `test_primary_adapters.py`: 4 tests passed. `test_reviewer_policy.py`: 5 tests
  passed. Both use synthetic observations only.
- Adjacent Codex adapter (21), Copilot adapter (23), profile contract (18),
  reviewer lifecycle (18), streams (40), launch ownership (70), and supervisor
  (12) suites ran; 201 tests passed and one host-dependent supervisor test was
  skipped.
- Full suite, run with the dummy project fixture on `PYTHONPATH`: 439 tests
  ran; 437 passed and 2 environment-dependent tests were skipped.
- Ruff passed for both new Python test files. Repository-wide `ruff check .`
  still reports the pre-existing unused `StateConflictError` import in
  `tests/test_raw_log_expiry.py:32`. `compileall` and `git diff --check` passed.

These results establish fixture behavior only. They do not close any live
qualification or production-launch gate listed above.

### 2026-12-08 verification repeat

本轮按 IP-05E 要求重跑聚焦、相邻和完整测试。聚焦 fixture 9 项通过；Codex
adapter、Copilot adapter、profile contract、reviewer lifecycle、streams、launch
ownership 与 supervisor 相邻测试共 202 项，201 项通过、1 项环境相关测试跳过。
设置 dummy project fixture 的 `PYTHONPATH` 后，完整套件运行 439 项，其中 437 项
通过、2 项跳过，没有测试失败。

两个 IP-05E 测试文件的 Ruff 检查通过。仓库级 `ruff check .` 仍有两个既存
`F401`：未跟踪且明确排除在本任务之外的 `peach/review.py:14`
（IP-06A 草稿中的 `dataclasses.field`）以及未修改的
`tests/test_raw_log_expiry.py:32`（`StateConflictError`）。这两个文件在本轮
开始时已存在；本轮没有编辑、依赖或扩展 `peach/review.py`。`compileall` 与
`git diff --check` 均通过。

上述 fixture 与静态检查本身不调用 provider。2026-12-08 随后的 A-01 受限尝试与
账户预检见下节；均未产生可接受的生产资格收据。HD-15 允许受监督的手动等价路径，
但 A-01 要求不明确时停止。IP-05D PASS 仅按 Owner 输入保留，没有扩展为额外 review
或资格证据。PBD-02 与强化 production launcher 资格按计划推迟到 IP-09H；其未关闭
本身不构成 IP-05E 手动等价验收门槛，也不构成生产启动授权。

### 2026-12-08 CLI version-pin adjustment and verification

根据 Owner 的更新要求，初始 Codex/Copilot role profile 不再固定 CLI 发布号。
每次 runtime attestation 仍要求有界、非空的实际 executable version 观察，并保留在
该 attempt 的证据中；只有某 profile 显式设定版本 pin 时才做精确版本比较。这个调整
不改变 executable identity、model/effort、account、configuration/effective policy、host、
isolation、candidate、attempt 或终态证据要求，也不会从 fixture 推导 provider 资格。

聚焦 IP-05 fixture 与 profile 合同测试共 28 项通过；相邻 Codex、Copilot、profile、
reviewer lifecycle、streams、launch ownership 和 supervisor 测试共 203 项，202 项通过、
1 项因 host/systemd 环境跳过。PEACH harness 完整测试范围使用
`PYTHONPATH=tests/fixtures/closed_loop_dummy_project python3 -m pytest -q tests
--ignore=tests/fixtures/closed_loop_dummy_project/tests`，结果为 438 项通过、2 项环境相关
跳过。

另一次从仓库根目录收集的命令
`PYTHONPATH=tests/fixtures/closed_loop_dummy_project python3 -m pytest -q` 还收集了嵌套
dummy project 的测试，得到 8 项失败、439 项通过、2 项跳过。8 项均来自预存的
`mini_budget.py` Step 1 `NotImplementedError` 及其 CLI 连带测试；该 fixture 不属于 PEACH
harness 测试范围，本轮未修改它。修改文件的 Ruff 检查通过；仓库级 Ruff 仍报告未跟踪
IP-06A 草稿 `peach/review.py:14` 与未修改文件 `tests/test_raw_log_expiry.py:32` 的两个
既存 `F401`。`compileall` 通过。此版本策略和 fixture 结果不提供任何 live qualification；
截至该 fixture 验证时，IP-05E 仍因 A-01 与适用的实际进程/I-O/成功终态证据缺失而未验收。

### 2026-12-08 A-01 受限手动等价尝试

#### Codex

本机 Codex 为 0.172.0，二进制摘要和 auth/config 引用仅保存在私有收据中。只读预检
确认 CLI 登录方式为 ChatGPT，`auth.json` 的非公开账户 ID 以 SHA-256 摘要绑定；
未发现非空 API key、模型 provider override 或额外费用路径。配置中的模型、effort、
sandbox 与 approval policy 分别为 `gpt-6-luna`、`xhigh`、`workspace-write`、
`on-request`。这些是当前本地配置观察，不证明实际 provider 响应。
本次 `workspace-write` 是当前 CLI 的有效 sandbox 设置；prompt 中的“不改文件”要求
不构成 OS 级写入限制，也没有在此试验中证明写入会被阻止。

在 `/tmp` 的无项目数据候选上，只启动了一次 `codex exec --json --model gpt-6-luna`；
effort 使用现存配置，没有变更 CLI 设置。进程退出码为 1，stdout 为 0 bytes，stderr
为 105 bytes；没有捕获 native session ID、JSONL event 或 terminal event。合成候选前后
摘要一致，Codex auth/config 文件的前后摘要也一致。子进程退出码和耗时已记，但具体
PID 未保留，故进程身份绑定不完整。stderr 原文未保留，仅保留了私有
收据中的字节数与摘要，因此具体 CLI 错误原因无法复核，亦无法确定 provider 是否已收到
请求。按授权的单次上限不重试；该尝试不构成 V-01 或 I/O 通过证据。

私有记录为 [`/tmp/peach_ip05e_20261208/codex-trial.json`](/tmp/peach_ip05e_20261208/codex-trial.json)，
mode 0600，父目录 mode 0700。它记录尝试 ID、合成候选前后摘要、账户与配置摘要、
executable/version、host 引用、session/terminal 状态和 stdout/stderr 摘要，不含账户
原始 ID、token 或原始 stderr。

#### Copilot

本机 `copilot --no-auto-update --version` 报告 1.0.121；IP-05D 输入记录与注册目标为
1.0.118。按 Owner 指示，记录当前实际版本用于证据追溯，不 pin 版本，也不要求因 CLI
自动更新而降级；版本更新本身不是 blocker。IP-05D 的证据仍只适用于其实际观察的版本和模式，
不能无条件外推，但只有更新改变了相关行为或证据合同，才需重评受影响的声明。当前进程环境中未
发现 CLI 帮助中列出的 21 个 GitHub token/BYOK/API 路由环境变量；
`copilot config --global --list --json` 仍报告
0 个用户设置。以上不识别配置文件中的 saved trust 或模型/计费路由。

根据 GitHub Copilot CLI 命令参考，`/user list` 是查看已登录账户的只读交互命令
([官方命令参考](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference))。
首次自动 PTY 预检发送了 `/user list` 命令字节，但没有捕获账户列表，也未识别出信任
提示。随后直接 TTY 在 `/tmp` 明确显示 folder-trust 确认；操作者以 Escape 拒绝信任并退出。
之后在当前项目路径启动的只读 TTY 查询未出现信任提示，`/user list` 返回两个 GitHub
账户条目：一个活动账户和一个经 `gh` 后备路径列出的账户。原始账户名未保留；私有收据
仅存各自的摘要引用。查询未切换账户、发模型 prompt 或改变配置。该观察绑定了当时 CLI
活动身份，但没有证明 Copilot 模型端点、订阅权益或账单路径。在 Owner 随后明确要求重新尝试
之前，没有发 Copilot provider 请求。私有预检记录为
[`/tmp/peach-ip05e-copilot-user-wdtdoln6.json`](/tmp/peach-ip05e-copilot-user-wdtdoln6.json)，
mode 0600。它记录查询版本、账户引用摘要，以及查询后约五分钟取得的可执行文件路径/
摘要/版本快照；快照版本与查询记录相同，但没有捕获交互进程的 executable image，故不把
该快照说成精确进程绑定。收据没有包含账户名、凭据或配置内容，仅绑定只读预检，不是生产资格收据。

Codex 首次调用状态不确定；当时的单次授权下尚未重试。Copilot 活动 CLI 身份已观察，但其
模型/计费路由仍未验证。以下记录 Owner 后续授权的唯一 Copilot 尝试。

#### Owner 指示后的 Copilot 单次重试

Owner 表示已将 `/tmp` 加入 Copilot 信任，并明确要求再试一次。使用实际观测到的 Copilot CLI
1.0.121；通过 `--no-auto-update` 固定本次正在执行的安装，不要求版本 pin 或降级。用
`--model mai-code-2-flash --reasoning-effort max --output-format json -p` 从新建的
mode-0700 synthetic `/tmp` workspace 发出一次 review prompt；候选文件只有一个刻意含有
加法/减法缺陷的 Python 函数。prompt 要求只报告缺陷，不编辑文件、不运行命令。命令使用
`--trust-folder`，未使用 `--allow-all-paths`。按[官方 CLI 文档](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)，
`--trust-folder` 只对这一个非交互 prompt session 信任 working-directory 配置，不保存
`trustedFolders`，也不授予工具或路径权限；因此本次不把该选项当作 saved-trust 或路径隔离证据。

CLI 退出码为 1，stdout 为 0 bytes、stderr 为 183 bytes；没有有效 JSONL event、session
ID、模型回包或成功 terminal event。stderr 原文没有保留，仅有字节数与 SHA-256，因此无法复核
具体错误或确认是否出现 trust prompt，也无法判定 provider 是否已经收到请求。按一次请求的边界不重试。私有收据记录
CLI 可执行路径、SHA-256、版本、PID/process-group、请求参数、先前账户引用摘要、host 引用、
配置文件前后摘要、候选/workspace 前后摘要、stdout/stderr 摘要及 event/session 观察；
没有记录原始账户名、凭据、prompt 或响应。CLI 配置文件前后摘要相同，候选和 workspace
摘要相同，process group 无遗留进程。此收据仅记录一次不完整的 live attempt，不是 V-01 或
生产 qualification 收据。它没有把先前 `/user list` 的账户观察冒充成本次实际模型/计费路由绑定。
私有收据为
[`/tmp/peach_ip05e_20261208/copilot-trial.json`](/tmp/peach_ip05e_20261208/copilot-trial.json)，
mode 0600，父目录 mode 0700；候选 workspace mode 0700，synthetic 文件 mode 0600。

#### Owner 授权后的 Codex 追加尝试

Owner 随后明确允许在相同 synthetic 输入、当前 ChatGPT 登录和 `gpt-6-luna`／`xhigh` 范围内
追加 Codex 尝试。当前 CLI 报告版本 0.172.0；profile 版本不固定。只读 `codex login status`
仍报告 ChatGPT 登录，当前环境没有非空 `OPENAI_API_KEY`。运行
`codex exec --json --model gpt-6-luna`，prompt 通过 stdin 输入；使用现存的
`workspace-write` sandbox 和 `on-request` approval 配置，未加 `--trust`、`--full-auto` 或
其他权限旁路。该进程通过受授权的 elevated host execution context 启动，未经过 PEACH
production launcher；这不是 V-05/PBD-02 或隔离资格证据。

本次退出码为 1，stdout 为 0 bytes、stderr 为 105 bytes，无 JSONL event、native session
ID 或 terminal event。stderr 原文未保存；仅在进程内作关键词分类，分类结果提示 trust 相关，
但不能由此确认准确错误原因。stderr SHA-256 与首次 Codex 失败完全相同，故这次没有显示出
进展；provider 是否收到请求仍未知。attempt PID 已记录，进程组无遗留进程，synthetic
workspace 前后摘要相同，Codex auth/config 文件摘要前后相同。mode-0600 私有收据为
[`/tmp/peach_ip05e_20261208/codex-retry-1.json`](/tmp/peach_ip05e_20261208/codex-retry-1.json)，
父目录 mode 0700；收据没有保存原始 stderr、prompt 或账户身份。

#### Owner 授权持久 trust、更新 CLI 后的 Codex 合成运行

Owner 选择授权对准确的 synthetic 目录
`/tmp/peach_ip05e_20261208/codex-candidate` 执行 Codex `--trust`，并说明已更新 CLI。
更新后实际观察到 `codex-cli 0.174.0`；该版本只作本次追溯，不固定 profile 版本或要求降级。
只读预检仍报告 ChatGPT 登录，`OPENAI_API_KEY` 为空。profile 使用模型 `gpt-6-luna`；
调用时 effort 为现有配置 `xhigh`，sandbox 为 `workspace-write`，approval 为 `on-request`。

初始 synthetic 目录不是 Git 仓库。目录仍无 Git 元数据时，CLI 0.172.0 和更新后的
0.174.0 各有一次 `--trust` 尝试：均以退出码 1、stdout 0 bytes、stderr 105 bytes 结束，
没有 JSONL event、native session 或 terminal event，配置中也没有该目录的 trust 项。
两次失败的 stderr 摘要相同；原文未保留，因而确切错误原因和 provider delivery 仍不能确认。
这不能单独证明 Git 状态或 trust 是唯一根因。

为满足 CLI 的 Git project check，没有使用 `--skip-git-repo-check`。只在上述临时 synthetic
目录执行了 `git init`，没有提交，也没有加入真实项目数据；输入仅为原有 `marker.txt`。
之后运行 `codex exec --trust --json --model gpt-6-luna`，prompt 经 stdin 请求逐字读取 marker，
并要求不改文件、不运行命令。成功进程通过受授权的 elevated host execution context 启动，
没有经过 PEACH production launcher；这不是 V-05/PBD-02 或生产隔离资格证据。

该次进程在 16.309 秒后退出码为 0，stdout 708 bytes、stderr 29 bytes。捕获 5 个 JSONL
事件：`thread.started`、`turn.started`、两个 `item.completed` 和 `turn.completed`；有 native
session ID 和 assistant message event。`turn.completed` 是本次成功终态。输入文件摘要与 Git
状态前后相同，process group 已退出。Codex auth 文件摘要保持不变；Codex 配置摘要发生变化，
并在 `/home/yu/.codex/config.toml` 为准确临时目录观察到 `trust_level = "trusted"`，符合
Owner 对持久信任的明确授权。mode-0600 私有收据为
[`/tmp/peach_ip05e_20261208/codex-retry-4.json`](/tmp/peach_ip05e_20261208/codex-retry-4.json)，
父目录 mode 0700；未保存原始 prompt、stdout、stderr 或账户身份。

只读 Codex state DB 中以精确 cwd 和时间找到唯一对应的 session。它记录 CLI 0.174.0、模型
`gpt-6-luna`、effort `xhigh`、provider 字段 `openai`、`tokens_used=74176`、approval
`on-request`，以及 managed sandbox 元数据（network restricted、candidate 可写）。session ID
只以 SHA-256 引用保存在私有收据。以上是本地 session 元数据；token counter 不是 provider
账单或订阅用量记录。session 的 account ID 摘要与较早 auth identity 摘要不匹配；两者是否为
同一 ID 命名空间无法确认，所以不能据此绑定实际账号。

本次证明更新后的 Codex CLI 在这个受信任的 synthetic Git workspace 中完成了一个成功终态，
并提供绑定到该 attempt 的进程、JSONL、session、配置和 workspace reconciliation 观察。
本地 session metadata 补足了运行时 model/effort/provider 字段，但没有提供 provider-side
计费路由和账户归属或 billed usage 证明；也没有资格化 Copilot reviewer、exact resume、完整
适用 V-08/I-O 或 reviewer 的写入阻止能力。Prompt 的“不改文件”指令不是 OS 级只读限制。

截至该节记录时，Codex 共五次尝试，其中四次无成功终态、一次上述 synthetic 运行成功；Copilot
唯一一次后续调用仍退出码 1、无成功响应。之后按 Owner 要求继续补齐 IP-05E 的 Copilot
synthetic reviewer 与当前 CLI 观察，见下一节。
PBD-02 与强化 reviewer isolation 仍按计划留在 IP-09H，不作为这项临时手动等价路径的替代证据。

### 2026-12-08 IP-05E Copilot reviewer 补测

#### Copilot 1.0.121 成功 synthetic review

在 Owner 要求完成 IP-05E 后，使用已授权的相同 synthetic 候选、当前配置的 Copilot CLI
和 `mai-code-2-flash`／`max` 范围补做一次 reviewer prompt。目标目录为
`/tmp/peach_ip05e_20261208/copilot-candidate-92npyrnl`，只含一个故意写错的 Python 算术函数；
父目录 mode 0700，候选 mode 0600。进程使用 prompt mode JSON 输出、`--trust-folder` 和
CLI usage output path；未使用 `--allow-all-paths`，也未修改登录、账号、订阅、认证或 provider
路由设置。prompt 要求报告缺陷和最小修正，不改文件、不运行命令、不访问 workspace 外路径。

本次 attempt 的本地 session event 与私有收据中的 session 引用匹配。实际 session runtime 为
Copilot CLI 1.0.121、model `mai-code-2-flash`、effort `max`、provider `copilot`。JSONL 共
276 个事件，其中有 1 个 `result` 成功终态、4 个 assistant message、3 个 tool start 与 3 个
tool complete；工具为两个 `glob` 和一个 `view`。未观察到 shell 或写工具。退出码 0，耗时
15.504 秒，stdout 129,451 bytes，stderr 0 bytes。候选及 workspace 的逐项摘要前后一致；
Copilot 配置指纹在本次 attempt 前后相同，process group 已退出。上述是实际观察，不证明
prompt 限制了文件访问；本次没有尝试写文件，也未测试 OS 级拒绝能力。

与该 session 配对的 `--usage-output-file` 报告 `totalUserRequests=1`、
`totalPremiumRequestCost=1`、`aiCreditsStatus=complete`，provider/model 为
Copilot / `mai-code-2-flash`，该模型 API request count 为 3。此值是 Copilot CLI 的请求/用量
摘要，不是发票或货币金额证明。成功 attempt 收据中的
`prior_account_reference_sha256` 与 21:32:03Z `/user list` 预检收据中的活动 GitHub 账户引用摘要
完全相同，且预检早于本次 attempt。预检观察到一个活动 GitHub 账户及一个 `gh` 后备账户，未切换
账户，原始名称没有保存。这建立了本地 CLI 账户引用的连续性，但 Copilot provider session 与本地
session store 均未暴露该 attempt 的 provider-side account ID；不能描述成服务商签名的会话身份。
该 attempt 的完整配置基线与较早预检不匹配（收据记录此前配置快照有差异；attempt 自身前后指纹
相同），所以也不能声称预检至 attempt 之间整个配置保持相同。Owner 对本轮现有订阅、无超额费用和
额度耗尽即停止的说明，加上同 attempt 的 provider/model/usage 证据，支持有界的订阅内手动等价试验；
不构成发票或货币金额证明。

私有 attempt 与 usage 收据分别为
[`/tmp/peach_ip05e_20261208/copilot-retry-2.json`](/tmp/peach_ip05e_20261208/copilot-retry-2.json)
和 [`/tmp/peach_ip05e_20261208/copilot-usage-retry-2.json`](/tmp/peach_ip05e_20261208/copilot-usage-retry-2.json)，
mode 0600；父目录 mode 0700。receipt 修正了初始终态摘要：成功终态是 `result`，assistant
message 不是 terminal event。没有保存原始 prompt、response、stderr、账户名称或凭据。

#### 当前 Copilot CLI 与版本影响评估

成功 session 运行期间使用的是 1.0.121；当时命令带 `--no-auto-update`，所以它不是后来
本机 current CLI 的实测。之后本机 `copilot --version` 观察到 1.0.122，普通 TUI 的
`/user list` 观察到两个 GitHub account entries（一个 active、另一个来自 `gh` 后备路径）；
名称与账号标识未保存。该只读列表查询没有切换账户或发送 model prompt，但发生在成功 session
之后，且没有 attempt-specific account ID。私有补记为
[`/tmp/peach_ip05e_20261208/copilot-account-preflight-current.json`](/tmp/peach_ip05e_20261208/copilot-account-preflight-current.json)，
mode 0600；仅记录日期精度，不能作为上一条 session 的精确身份绑定。

根据 [GitHub 的 Copilot CLI 配置说明](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/configure-copilot-cli)，
持久 trusted-directory 清单保存在 `~/.copilot/config.json` 的 `trustedFolders`。只读解析该
JSONC 配置时发现清单只有一项，覆盖 `/tmp` 及本次 synthetic candidate；未输出或保存其他
目录值。`config.json` mode 0600，其 SHA-256 与 1.0.121 成功 attempt 和 1.0.122 失败 attempt
记录的前/后配置指纹一致。mode-0600 私有摘要为
[`/tmp/peach_ip05e_20261208/copilot-saved-trust-check.json`](/tmp/peach_ip05e_20261208/copilot-saved-trust-check.json)。
`copilot config --global --list --json` 返回 0 个 global user settings；这不盘点 managed 或
repository policy layers，也不等同于对 inherited tool grants 的完整审计。该检查确认了 saved
folder trust 状态；它不构成 OS 级读写限制。
本次 prompt-mode `--trust-folder` 只信任该 session 的 working-directory 配置，不保存到
`trustedFolders`，也不授予 tool/path permission，见[CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference)。

为避免把版本差异留作推测，在相同 synthetic 目录和 model/effort 范围对当前可执行文件
再作了一次单次检查，不传 `--no-auto-update`。启动前 `copilot --version` 为 1.0.122，
executable hash 与私有收据绑定。进程退出码 1、stdout 0 bytes；未产生有效 JSONL、session ID、
terminal event 或 usage file。stderr 原文没有保留，私有收据仅有字节数和摘要，因此错误原因、
provider 是否收到请求及当次额度状态不明。只读 `copilot --help` 确认本次使用的
`--trust-folder`、model、reasoning effort、JSON output、usage output 与 prompt 参数均存在；
这没有识别非零退出原因。候选/workspace 摘要、Copilot 配置指纹前后相同，process group 已退出，
没有再试。私有收据为
[`/tmp/peach_ip05e_20261208/copilot-current-20261208.json`](/tmp/peach_ip05e_20261208/copilot-current-20261208.json)，
mode 0600。该 attempt 不能作为成功运行或 usage evidence；当时未立即重试。

其后只为查询额度而尝试启动一次 Copilot TUI，没有输入 `/usage`、prompt 或其他命令。当前
执行 sandbox 将文件系统设为只读；CLI 在注册新 session ownership 时以退出码 1 失败，未建立
session，也未发送 provider request。故没有取得 1.0.122 失败 attempt 的额度状态，亦不能据此推断
配置是否变化。mode-0600 私有摘要为
[`/tmp/peach_ip05e_20261208/copilot-usage-preflight-readonly.json`](/tmp/peach_ip05e_20261208/copilot-usage-preflight-readonly.json)。

此前计划要求该 synthetic provider 试验首次失败后即停止。Owner 后续明确指示“完成 IP-05E
后交 review”，因此同一 synthetic 候选、`mai-code-2-flash`／`max` 与现有 CLI 配置下可做有界补测，
不切换账号/provider、不加入真实数据、不打开权限，也不循环重试。上一个 1.0.122 attempt 失败后，
先停下并尝试只读查询额度；只读 sandbox 无法启动 TUI。随后在受授权的 host context 用当前 TUI
读取 `/usage`，显示 870/3000 AI credits（29%）尚未耗尽；据此只做下述一次最后的同范围补测，
没有因为该次失败而反复发请求。

#### Copilot 1.0.122 当前 CLI 成功 synthetic review

在同一 synthetic candidate、`mai-code-2-flash`／`max` 范围，使用当前 Copilot CLI 1.0.122 的
prompt mode 做了一次受限 review。当前 CLI 可执行文件未用 `--no-auto-update` 或版本 pin；没有用
`--allow-all-paths`。本次在 00:36:58.396Z 启动，退出码 0、耗时 13.305 秒，JSON event stream 有
158 个事件并含一个 `result` 终态；local session store 在 00:36:59.309Z 创建唯一匹配的 session，
记录 CLI 1.0.122、`mai-code-2-flash`、effort `max` 和 CAPI enabled。session usage rows 指向
`/responses` endpoint，CLI event 中的 `openai-responses` 是 transport label；它本身不是
provider-side account/billing 证明。usage-output 收据报告 `totalUserRequests=1`、
`totalPremiumRequestCost=1`、`aiCreditsStatus=complete`。这代表该 attempt 的 CLI premium-request
usage observation，不是货币账单。

本次只观察到一个 `view` tool call，没有 shell 或写工具事件。prompt 请求不修改文件、不运行命令、
不访问候选目录外的路径；它不是 OS 级只读控制。stdout 为 82,458 bytes、stderr 为 0 bytes；
原始 prompt/response 未保存。候选和 workspace manifest 前后完全一致，采样的
`~/.copilot/config.json`、`settings.json` 指纹也相同，process group 清理后无遗留进程。

此次 attempt 前的只读 TUI `/usage` observation window 为 00:30:16Z–00:31:50Z，活动 GitHub
账户显示且原始账户名未保留；显示 870/3000 AI credits、29% 已用、约 23 天后重置。成功 attempt
后 00:40:34Z–00:40:46Z 再只读查看仍显示 870/3000。该聚合额度 snapshot 在数分钟内没有增加，
所以不将它解释为 attempt 没有消耗；同 attempt usage-output 仍记录 1 个 complete premium
request。session 没暴露 provider account ID。后置活动账户 handle 的 SHA-256 与早期 preflight
digest 不相同；早期 receipt 未记录 hash 输入/归一化方法，因此此差异不能证明账户改变或连续。
这只支持本机 active-account 和订阅额度状态的观察，不能冒充 provider-signed identity。

私有 mode-0600 attempt/usage 收据为
[`/tmp/peach_ip05e_20261208/copilot-current-qualified-attempt-20261208.json`](/tmp/peach_ip05e_20261208/copilot-current-qualified-attempt-20261208.json)、
[`/tmp/peach_ip05e_20261208/copilot-usage-current-qualified-attempt-20261208.json`](/tmp/peach_ip05e_20261208/copilot-usage-current-qualified-attempt-20261208.json)、
quota pre/postflight 收据为
[`/tmp/peach_ip05e_20261208/copilot-usage-preflight-20261208.json`](/tmp/peach_ip05e_20261208/copilot-usage-preflight-20261208.json)
和 [`/tmp/peach_ip05e_20261208/copilot-account-preflight-after-attempt-20261208.json`](/tmp/peach_ip05e_20261208/copilot-account-preflight-after-attempt-20261208.json)。原始账户名、prompt、response 和凭据均未保留。

按 IP-05E 的版本要求，核对了 [Copilot CLI release notes](https://github.com/github/copilot-cli/releases)。
1.0.122 release notes 包含 allow-all 必须受强制 sandbox 限制、MCP workspace-independence
以及若干 Fusion/session 行为更新；成功的 1.0.121 和 1.0.122 prompt-mode 都使用
`--trust-folder`、未开启 allow-all，也未观察到 MCP tool 调用。release notes 没显示相关 prompt JSON
或 usage-output receipt 合同发生变化。当前 1.0.122 的成功观察补足了更新后的版本证据；profile
仍不 pin 发布号，也不要求用户降级，后续只在相关行为、事件/用量合同或有效配置变化时重新评估。

#### IP-05E 收尾结论

2026-12-08 Codex 同范围共五次尝试，前四次无成功终态，最后一次在 Codex CLI 0.174.0 的
synthetic Git workspace 完成 `turn.completed`。Copilot 在该 synthetic scope 有四次 model
attempt：一条 1.0.121 失败/投递状态未知、一条 1.0.121 成功、一条 1.0.122 失败且无
session/usage、最后一条当前 1.0.122 成功并记录一个 complete premium request。成功 Copilot
运行提供了 prompt-mode session、实际模型/effort、usage summary、进程和 workspace reconciliation；
Codex 运行提供了 local session metadata、auth identity reconciliation 和 workspace reconciliation。
两次角色的成功运行均为 fresh invocation；本次 bootstrap 没有用 exact resume，因此未将 V-08
resume 宣称为已资格化。

本次只增加文档和私有收据，没有修改代码或测试。fixture、相邻和 harness 完整套件的最近一次
验证结果见上一节；文档变更后按任务要求复跑全部验证项。

本轮收尾复跑：IP-05E fixtures/profile contract 28 passed；相邻 Codex、Copilot、profile、
reviewer rules、streams、launch ownership、supervisor 共 202 passed、1 skipped；PEACH harness
完整范围 438 passed、2 skipped。仓库根目录 `PYTHONPATH=tests/fixtures/closed_loop_dummy_project
python3 -m pytest -q` 得到 8 failed、439 passed、2 skipped；8 个失败仍全部来自未实现的
`mini_budget.py` Step 1 与其 CLI 连带测试，非本轮改动。改动 Python 文件 Ruff 检查通过；
仓库级 `ruff check .` 保留两个既存 F401：未跟踪 IP-06A 草稿 `peach/review.py:14` 和
未改动的 `tests/test_raw_log_expiry.py:32`，均未修改。`python3 -m compileall -q peach tests`
与 `git diff --check` 通过。

Codex 私有 attempt 收据原先的 `creator_account_matches_prior_reference=false` 指向较早的另一份
身份引用。后续只读核对精确 session：以 cwd 和 `created_at_ms` 在本机 Codex state DB 中唯一定位
该 attempt，`threads.creator_account_id` 的摘要与同一 `auth.json` 的 `tokens.account_id` 摘要相同；
auth 文件完整 SHA-256 也与 attempt 前后指纹完全一致。私有 reconciliation 收据只记录字段路径和
匹配状态，不保存或输出原始账户值。它绑定了本机登录账户，不是 provider 发票，也不把本地
`tokens_used` 计数解释为货币用量。

Codex current attempt 已将本机 session creator account 与未变化的 `auth.json:tokens.account_id`
绑定。Copilot 现有 successful runs 绑定运行时模型/effort、成功终态和同 attempt usage-output；
1.0.122 前后 `/usage` 均观察到活动 GitHub 账户和有余订阅额度。Copilot session 未给出
provider-side account ID，活动账户展示无法与该模型 session 直接签名关联，历史 hash normalization
也无法复核；没有 provider invoice。独立 IP-05E 复审判定这些本机 usage/账户证据及 Owner 当前
订阅/零超额授权足以支持有界的受监督 synthetic pilot；它没有把本地证据提升为 provider 签名身份
或账单证明。Owner Review 尚待完成，并需明确接受该账户/计费证据边界。
1.0.122 先前失败 attempt 的 delivery/usage 仍未知，后续成功 run 不会 retroactively 说明前次是否
计费。版本不设 pin；当前版本已有独立成功观察，相关行为变化再重验。

IP-05E 的实现、fixture 和手动等价试验证据已完整形成。2026-12-08 独立复审对受监督的
synthetic subscription pilot 判定 **PASS**，认为没有阻止交 Owner Review 的硬 blocker。复审要求
Owner 明确接受 Copilot 没有 provider-side account ID 或 provider invoice 的证据限制；Owner Review
通过且另行授权之前，不开始 IP-06。Codex/Copilot 的真实尝试均为 fresh invocation；本次未用 exact
resume，V-08 resume 资格不在此结论内。

成功 provider attempts 按 Owner 要求串行执行：Codex 于 22:44:58Z 启动；Copilot 1.0.121
于 23:09:15Z 启动；Copilot 1.0.122 于次日 00:36:58Z 启动。各次 attempt 的 process group
清理后均不再存在。私有收据绑定各自的 stdout/stderr 摘要、终态事件及 workspace/candidate
前后摘要。1.0.122 成功 attempt 在受监督的 elevated host context 运行，没有经过 PEACH
production launcher；这不是生产 launcher、V-05、PBD-02 或 OS 级 isolation 证明。所有成功运行
均为 fresh invocation，不覆盖断连、exact resume、后续进程或持续流式 I/O。

手动 reviewer 的 prompt 只请求只读；没有做写入探针，所以不能声称 OS 级只读。观察到的 saved
`/tmp` trust 不是工具/path grant；完整 inherited grants、policy layers、launcher enforcement、
恢复与同 UID 隔离仍由 PBD-02/IP-09H 负责。本次结论只允许进入 Owner Review 阶段，不授权生产
launcher、无人值守、真实项目数据或 provider 调用。

### 2026-12-07 QEMU TCG feasibility probe

QEMU 8.2.2 was run with software emulation (`accel=tcg`), 1.5 GiB guest RAM
and two virtual CPUs. A locally available Clonezilla live kernel/initrd and a
temporary ISO built from its extracted read-only media were used; no writable
host disk was attached. The guest initramfs loaded,
mounted `/run/live/medium/live/filesystem.squashfs`, and reached the
`init-bottom` stage. The headless console did not establish an interactive
guest-ready state, so the VM process was stopped before a complete boot could
be verified. The temporary ISO was deleted.

This shows only that QEMU TCG can progress partway through a local live image
boot. Guest networking was not tested. It is not an Ubuntu guest and does not
qualify user-mode networking, host QEMU confinement, QMP or guest-data
boundaries, Copilot's native sandbox,
provider credentials, V-06/V-07, PBD-02, V-08 or I/O. `/dev/kvm` and
`/dev/net/tun` were not visible in this execution environment. No provider,
account, configuration or external network operation occurred.

#### Signed Ubuntu guest follow-up

The Ubuntu 24.04.5 cloud image was downloaded to `/tmp` from Canonical's
official Noble release repository. The detached signature on `SHA256SUMS`
verified with `/usr/share/keyrings/ubuntu-cloudimage-keyring.gpg`; the image
matched SHA-256
`04e8f2461a16a44e78a370284471f29616cdd9baf1893df25807b71f985b6c94`.
QEMU 8.2.2 ran with TCG, 2 GiB RAM, two virtual CPUs, a disposable qcow2
overlay, read-only cloud-init seed, no host directory shares and
`-nic user,restrict=on`. Cloud-init reached `PEACH_UBUNTU_GUEST_READY` and
finished. A second disposable boot ran a read-only guest probe and powered off
from cloud-init; QEMU exited normally. The guest reported `/dev/net/tun`
present, `kernel.apparmor_restrict_unprivileged_userns=1`, and no Bubblewrap
binary in the base image. The TUN observation establishes device presence
only, not permission or sandbox operation.

The first Ubuntu guest attempt used a networkless NIC configuration and waited
at `systemd-networkd-wait-online`; it was stopped before the ready marker. A
later boot configured QEMU user networking with `restrict=on`, which QEMU
documents as preventing guest access to the host and routing guest packets
outside. No guest external request was made; packet-level egress denial was
not tested ([QEMU networking documentation](https://www.qemu.org/docs/master/system/invocation.html)).
The execution sandbox rejected QMP Unix-socket binding and TCP host forwarding.
No host-side QEMU sandbox policy was qualified.

When the first completed guest's command session ended, QEMU remained alive
and held its exact overlay. `fuser` identified the process from that overlay;
only that QEMU PID was sent SIGTERM. The overlay released its lock and
`qemu-img check` found no errors. This is a local process-lifecycle observation,
not product V-06 evidence. It reinforces the exact-process ownership and
quiescence requirement. Both test overlays, seed files, firmware copy and
temporary ISO were cleaned up; the verified base image and signed checksum
files remain in `/tmp` for the continuing investigation.

This follow-up proves basic Ubuntu guest boot under software emulation and
guest TUN device presence. It does not establish a working Copilot native
sandbox: Bubblewrap is not installed and the user-namespace restriction has
not been tested with Bubblewrap. QEMU host confinement, QMP access control,
host-verified guest export, network policy, provider credentials, V-06/V-07,
PBD-02, V-08 and I/O remain open. No provider, account or Copilot
configuration access occurred.

### 2026-12-07 owner-authorized manual-equivalent bootstrap scope

The owner authorized a temporary supervised path through PEACH's first
self-iteration: use the already configured CLI in the current user session,
run only one role at a time, and put a read-only request in the review prompt.
The owner explicitly stated that the manual reviewer is not technically
prevented from writing. This is a scope decision, not a technical test result.

The bootstrap path must not claim enforced read-only, V-05, PBD-02, hardened
same-UID isolation, or unattended readiness. Its exact CLI mode, process exit,
attempt and workspace before/after state remain to be observed in a real
authorized invocation. A persistent reviewer change or uncertain process exit
must pause the attempt for reconciliation. A clean final workspace state does
not prove that no write occurred. No new provider invocation or configuration
change has happened under this decision; the existing one-shot synthetic
authorization remains bounded as recorded in [A-01](HUMAN_DECISIONS.md#2-待决项细节).
HD-15 changes the supervised workflow scope only and does not expand the
authorized provider call count or model/account scope.

The prior QEMU/VM exploration and rootless sandbox proposal are deferred for
the bootstrap stage. They are not prerequisites to reproduce the owner's
manual workflow and do not qualify the later hardening stage.

### 2026-12-08 IP-06A review-protocol and independent-review status

| Gate | Status and evidence |
| --- | --- |
| Implementation and self-review | Round 03 findings B1–B5 and round 04 recommendations N1–N2 are addressed in `peach/review.py` and `tests/test_review_protocol.py`: cross-round identity/attempt and evaluation lineage; structured disposition evidence bound to the originating review, finding, scope and reviewer attempt; immutable settled decisions; canonical UTC timestamp spelling; normalized artifact cleanup errors; and focused negative tests. |
| Focused tests | `python3 -m unittest discover -s tests -p 'test_review_protocol.py' -v`: 28 passed. |
| Adjacent artifact/state tests | `python3 -m unittest discover -s tests -p 'test_state_store.py' -v`: 20 passed. |
| Additional lifecycle check | `python3 -m unittest discover -s tests -p 'test_raw_log_expiry.py' -v`: 83 passed in round 05. |
| Static checks | Ruff on `peach/review.py` and `tests/test_review_protocol.py`, `compileall`, and `git diff --check` passed. |
| Independent review | Round 03 returned **FAIL** with five blockers and two recommendations. Round 04 returned **PASS** for the preceding candidate and prompted fixes for those recommendations. Round 05 returned **PASS** for the current candidate after the fixes; it reported one minor non-blocking test-hardening recommendation. Its direct probes confirmed the behavior, and it independently passed 28 protocol tests, 20 state tests, 83 raw-log lifecycle tests, candidate status and diff checks. |
| Review artifacts | Round 03: `.reviews/IP-06A/round_03_prompt.md`, `round_03_review.md`, `round_03_stderr.log`. Round 04: `.reviews/IP-06A/round_04_prompt.md`, `round_04_review.md`, `round_04_stderr.log`. Round 05: `.reviews/IP-06A/round_05_prompt.md`, `round_05_review.md`, `round_05_stderr.log`. Rounds 01/02 remain pre-session failures with empty reports and retained stderr. |
| Step gate | **IP-06A PASS.** Continue to IP-06B sequentially under the Owner-authorized plan. The round 05 minor test-hardening recommendation remains non-blocking. |

### 2026-12-09 IP-06B implementation candidate

| Gate | Status and evidence |
| --- | --- |
| Implementation and self-review | Rounds 05–18 findings remain addressed across `peach/decisions.py`, `peach/state.py`, and related tests. Round 13 fixes require canonical stages at the public pause/resume APIs, bind live resume actors to the durable `run_started` runner, and apply the accepted-prefix/next-step invariant before recording a review. Review lineage now follows verified presentation-only plan records within one unchanged execution revision while retaining exact evaluation/candidate binding and finding disposition history. Round 14 fences review recording at commit, and round 15 restricts terminal events and makes recognized legacy terminal events replayable. Round 16 fixes require exactly one final, stage/version/actor-bound v1 terminal event with trustworthy time evidence, validate canonical non-future run-end timestamps during replay, and enforce exact pause-retry parameters. Round 17's four high findings are now addressed: automatic criteria require a registered authority and retained replayable attestation; public held checkpoints go through `mark_run_resumable()` and bind to `run_started`; end retries compare evidence exactly; and `run_ended.timestamp` equals canonical authoritative `ended_at`, checked in lifecycle validation and state-aware replay. Round 18's replay timestamp finding is addressed by validating every lifecycle event before replay for parseable, canonical UTC spelling and a non-future instant; regressions cover start, evaluation, review, rejection, acceptance, both held/active resume events, and migration-restored records. Legacy decision-v2 artifacts remain readable; automatic criteria without the new authority proof fail closed. Round 19 independently returned **PASS** with no blockers. Its style-only note reports five existing files in the broader IP-06B slice that Ruff 0.15.12 would reformat; the changed files pass targeted format checks. |
| Human authority boundary | The Owner selected the current local OS account (observed UID 1000, `yu`) for Owner/operator identity and the protected local control endpoint design. IP-06B now blocks unregistered human responses and requires a registered authority to authenticate owner criteria, mandatory approvals, overrides, and rejections, retain an attestation, and revalidate it before commit and replay. No production human-response authority or protected endpoint is registered in this slice; test-only registration proves the guards only. Production human actions remain fail-closed pending the planned human-request adapter. This does not claim that UID authentication or a live endpoint is implemented. |
| Focused tests | `PYTHONPATH=.:tests/fixtures/closed_loop_dummy_project python3 -m pytest -p no:cacheprovider -q tests/test_step_acceptance.py`: 89 passed. Regressions reject malformed and future timestamps on run-start, evaluation, review, acceptance and held/active resume events; a rejected event and v1-restored histories are also covered. Existing tests cover authority registration/revocation, foreign held actors, state/audit end-time mismatch, and legacy decision record reads. Transaction-path tests use isolated test-only authority registrations. |
| Adjacent tests | `PYTHONPATH=.:tests/fixtures/closed_loop_dummy_project python3 -m pytest -p no:cacheprovider -q tests/test_review_protocol.py tests/test_candidate_seal.py tests/test_candidate_checks.py tests/test_state_store.py tests/test_plan.py tests/test_plan_mapping.py`: 134 passed. The full `test_raw_log_expiry.py` suite: 88 passed, including exact end-retry evidence, timestamp equality, and migration-restored timestamp replay checks. |
| Static checks | Ruff lint, formatting, compilation with an external bytecode cache, and `git diff --check` passed for the self-reviewed current candidate. Changed source and test files include `peach/decisions.py`, `peach/state.py`, `tests/test_step_acceptance.py`, and `tests/test_raw_log_expiry.py`. |
| Product evidence boundary | No product cumulative-check verifier, runtime review provenance authority, automatic-criterion evidence authority, or human-response authority is registered. Default production acceptance and human responses remain fail-closed; test-only authority patches exercise the guards but do not qualify product evidence. |
| Independent review | Rounds 01–18 returned **FAIL** for their then-current candidates. Round 14 identified commit-time review fencing, malformed live state, and run-end actor/retry gaps; round 15 identified terminal-transition and migration replay gaps; round 16 identified missing or contradictory terminal migration evidence, replay timestamp validation, and exact pause retries. Round 17 found four high blockers: criterion references were not authoritative, held-pause actors were not bound to the runner, end retries ignored mismatched evidence, and audit end timestamps differed from authoritative state. Round 18 found malformed lifecycle timestamps could be replayed outside `run_ended`; this candidate validates every decision lifecycle timestamp and adds direct replay/migration regressions. Round 19 returned **PASS**, independently passing 89 focused, 134 adjacent and 88 raw-log tests; direct probes found no bypass. Ruff lint passed and 33 files compiled in memory. The report notes five existing IP-06B files would be reformatted by Ruff 0.15.12; the current changed files pass targeted formatting. Nineteen IP-06B reviews have been used under the Owner-authorized total of twenty; IP-06B now passes. The visible round 09 probe discrepancy and runner-policy fix are recorded above. |
| Round 05 report and scope limitation | `.reviews/IP-06B/round_05_review.md` is the complete, unedited report; `.reviews/IP-06B/round_05_prompt.md` and `round_05_stderr.log` preserve its prompt and CLI diagnostics. The CLI sandbox could not read the earlier host-side review reports, so the tailored round 05 prompt reproduced their findings for re-evaluation. The report records three direct probes and an unchanged snapshot. |
| Round 06 report and scope limitation | `.reviews/IP-06B/round_06_review.md` is the complete, unedited report; `round_06_prompt.md` and `round_06_stderr.log` preserve the prompt and CLI diagnostics. The report contains four direct blocker probes, passing independent suites (52/131/83), and an unchanged snapshot. |
| Round 07 report and scope limitation | `.reviews/IP-06B/round_07_review.md` is the complete, unedited report; `round_07_prompt.md` and `round_07_stderr.log` preserve its prompt and CLI diagnostics. The reviewer independently passed 58 focused, 131 adjacent and 83 raw-log tests, then directly reproduced acceptance from `ready` after a reviewed-to-ready resume; replay temporarily returned the accepted prefix, but the next evaluation rejected the invalid lifecycle history. The snapshot remained unchanged. |
| Round 08 report and scope limitation | `.reviews/IP-06B/round_08_review.md` is the complete, unedited report; `round_08_prompt.md` and `round_08_stderr.log` preserve its prompt and CLI diagnostics. It independently passed 60 focused, 131 adjacent and 83 raw-log tests and reported two direct replay blockers. The snapshot remained unchanged. Its initial adjacent-suite run produced 20 materialization failures because the private scratch directory was not kept available to the complete test process; the reviewer reran it with a persistent, private scratch directory in one shell transaction and the suite passed. |
| Round 09 report and scope limitation | `.reviews/IP-06B/round_09_review.md` is the complete, unedited report; `round_09_prompt.md` and `round_09_stderr.log` preserve its prompt and CLI diagnostics. It independently passed 63 focused, 131 adjacent and 83 raw-log tests and reported a runner-policy replay blocker. The snapshot remained unchanged. The report's probe summary says replay returned `STEP-1` and `STEP-2`, but its visible script only creates a STEP-2 evaluation; rerunning that script reproduced the runner mismatch and rejected live evaluation, while direct replay returned only `STEP-1`. |
| Round 10 report and scope limitation | `.reviews/IP-06B/round_10_review.md` is the complete, unedited report; `round_10_prompt.md` and `round_10_stderr.log` preserve the prompt and CLI diagnostics. The independent snapshot was unchanged, and the report records 64 focused, 131 adjacent and 83 raw-log tests before the post-review fixes. The following entry preserves the round 11 report and its snapshot-object environment failure. |
| Round 11 report and scope limitation | `.reviews/IP-06B/round_11_review.md` is the complete report; `round_11_prompt.md` and `round_11_stderr.log` preserve its prompt and CLI diagnostics. It returned **FAIL** with a run-end replay blocker; the reviewer passed 70 focused and 131 adjacent tests, while one raw-log test and snapshot Git status/diff failed because the shared object alternate was inaccessible inside the sandbox. No candidate files were modified. |
| Round 12 report and scope limitation | `.reviews/IP-06B/round_12_review.md` is the complete report; `round_12_prompt.md` and `round_12_stderr.log` preserve the prompt and CLI diagnostics. It returned **FAIL** with the three replay blockers and two recommendations recorded above. The reviewer passed 72 focused, 131 adjacent and 83 raw-log tests; the self-contained snapshot's Git checks passed and no candidate files were modified. |
| Round 13 report and scope limitation | `.reviews/IP-06B/round_13_review.md` is the complete, unedited report; `round_13_prompt.md` and `round_13_stderr.log` preserve its prompt and CLI diagnostics. It returned **FAIL** with two high blockers and two recommendations. The reviewer passed 76 focused, 133 adjacent and 83 raw-log tests; direct probes reproduced the lifecycle and presentation-lineage issues. The self-contained snapshot's Git checks passed and no candidate files were modified. |
| Round 14 report and scope limitation | `.reviews/IP-06B/round_14_review.md` is the complete report; `round_14_prompt.md` and `round_14_stderr.log` preserve its prompt and CLI diagnostics. It returned **FAIL** with three high blockers and three direct-test recommendations; the reviewer passed 79 focused, 133 adjacent, and 83 raw-log tests, with no environment failures. Its self-contained snapshot was unchanged. The current candidate closes the three blockers and adds the requested race, actor, and malformed-stage regressions. |
| Round 15 report and scope limitation | `.reviews/IP-06B/round_15_review.md` is the complete report; `round_15_prompt.md` and `round_15_stderr.log` preserve its prompt and CLI diagnostics. It returned **FAIL** with two high blockers and one recommendation; the reviewer independently passed 83 focused, 134 adjacent, and 85 raw-log tests, with no environment failures. Direct probes reproduced both terminal-transition and migration replay issues; the self-contained snapshot remained unchanged. The current candidate fixes both blockers and adds direct regressions. |
| Round 16 report and scope limitation | `.reviews/IP-06B/round_16_review.md` is the complete, unedited report; `round_16_prompt.md` and `round_16_stderr.log` preserve its prompt and CLI diagnostics. It returned **FAIL** with three high blockers and one recommendation; the reviewer independently passed 83 focused, 134 adjacent, and 85 raw-log tests, with no environment failures. Direct probes reproduced missing terminal migration evidence, contradictory stage/type migration, ignored malformed end timestamps, and unchecked pause retries. The self-contained snapshot remained unchanged. |
| Round 17 report and scope limitation | `.reviews/IP-06B/round_17_review.md` is the complete, unedited report; `round_17_prompt.md` and `round_17_stderr.log` preserve its prompt and CLI diagnostics. It returned **FAIL** with four high blockers; direct probes reproduced arbitrary automatic-criterion evidence acceptance and replay, foreign held-pause actor acceptance, mismatched end-retry evidence acceptance, and explicit/default end timestamp divergence. Independent focused, adjacent, and raw-log suites passed; the self-contained snapshot remained unchanged and there were no environment failures. |
| Round 18 report and scope limitation | `.reviews/IP-06B/round_18_review.md` is the complete, unedited report; `round_18_prompt.md` and `round_18_stderr.log` preserve the prompt and CLI diagnostics. It returned **FAIL** with one high replay blocker: timestamps on lifecycle events other than `run_ended` were not validated. The reviewer passed 87 focused and 87 raw-log tests; adjacent tests passed 134 on a temporary copy after fixture permissions were corrected, following an initial snapshot setup failure. The 8 targeted probes, Ruff lint, in-memory Python compilation, and Git checks passed; the self-contained snapshot remained unchanged. |
| Round 19 report and scope limitation | `.reviews/IP-06B/round_19_review.md` is the complete, unedited report; `round_19_prompt.md` and `round_19_stderr.log` preserve its prompt and CLI diagnostics. It returned **PASS** with no blocking findings. Focused, adjacent and raw-log suites passed 89/134/88 tests; direct probes rejected mismatched end-retry evidence, second terminal events, foreign held checkpoints, and malformed migration timestamps. Ruff lint, in-memory compilation of 33 Python files, and `git diff --check HEAD` passed. The broad and IP-06B-slice Ruff format checks reported 27 and 5 pre-existing files respectively; the three files changed for round 19 passed targeted formatting. The self-contained snapshot remained unchanged. |
| Review artifacts | Rounds 01–19 have preserved `round_NN_prompt.md`, `round_NN_review.md`, and `round_NN_stderr.log` files under `.reviews/IP-06B/`; rounds 05–19 have self-contained snapshots. Rounds 01–18 returned explicit **FAIL** verdicts for their reviewed candidates; round 19 returned **PASS**. |
| Step gate | **IP-06B PASS.** Nineteen IP-06B review rounds were used; the authorized twentieth round remains unused. Continue only to the explicitly authorized IP-06A/B integration quality gate; do not proceed to IP-06C or later. |

### 2026-12-09 IP-06A/B integration quality gate

| Gate | Status and evidence |
| --- | --- |
| Integration self-review | IP-06A `ReviewEnvelope` history preserves ordered prior reviews and finding dispositions, binds each review to run/step/plan/candidate/evaluation, and validates canonical timestamps. IP-06B reloads that history before recording a review or decision, checks the current evaluation and candidate, and commits state changes with version and before-commit rechecks. The ordinary PASS, Owner non-PASS, rejection, fresh-review, stale-approval, resume, accepted-prefix replay, and migration paths are covered across the combined suites. Test-only authorities remain test-only; product acceptance and human responses remain fail-closed because product authority registries are empty. |
| Combined regression tests | `PYTHONPATH=.:tests/fixtures/closed_loop_dummy_project python3 -m pytest -p no:cacheprovider -q tests/test_step_acceptance.py tests/test_review_protocol.py tests/test_candidate_seal.py tests/test_candidate_checks.py tests/test_state_store.py tests/test_plan.py tests/test_plan_mapping.py tests/test_raw_log_expiry.py`: **311 passed** in one combined run. |
| Independent integration review | `.reviews/IP-06A-B_integration/round_01_review.md` returned **PASS** with no blocking findings. Copilot independently passed the combined 311-test suite in 163.93 seconds, five focused authority/replay probes, Ruff lint, Python compilation, and `git diff --check`; the snapshot remained unchanged. The corresponding prompt and stderr are preserved in `round_01_prompt.md` and `round_01_stderr.log`. One of five authorized integration rounds was used. |
| Non-blocking recommendations | The reviewer recommends rejecting future `received_at` values in the review envelope and finding-disposition validators; current protocol validation enforces canonical UTC spelling but not a non-future bound. Ruff 0.15.12 also reports formatting differences in `peach/candidate.py`, `peach/plan.py`, and `tests/test_review_protocol.py`. The reviewer classified both items as low, non-blocking recommendations; no code change was made after PASS. |
| Step gate | **IP-06A PASS; IP-06B PASS; IP-06A/B integration PASS.** The sequential task and its integration quality gate are complete. Stop here; do not proceed to IP-06C or later. |

#### Reusable Copilot review invocation

The owner authorized sending this project's IP-06A/B and integration-review
snapshots and prompts to GitHub Copilot CLI under the existing model, effort,
`--allow-all`, and the Owner-authorized maximum of twenty IP-06B rounds. The
following command successfully started rounds 01–19 and returned explicit verdicts;
round 20 remains available for IP-06B, while the Owner-authorized integration
review has its separate maximum of five rounds. The same invocation pattern was validated
end-to-end in IP-06A rounds 04 and 05. The locally installed Copilot CLI reports
version 1.0.122; inspect the effective version for each review run:

```sh
copilot --allow-all --sandbox --trust-folder \
  --model mai-code-2-flash --reasoning-effort max \
  -C "$SNAPSHOT" -p "$(cat "$PROMPT_FILE")" \
  > "$REPORT_FILE" 2> "$ERROR_FILE"
```

Run this through the approved elevated command context so the CLI can use its
configured authentication and network. Keep `--sandbox`, preserve one prompt,
report and stderr file per round, and use a fresh CLI prompt session. IP-06A
round 04 confirmed the workspace recipe: place the isolated snapshot under the
project's writable workspace, make the snapshot root and directories
user-writable so Copilot can register and run tools, keep candidate source,
documentation and tests read-only, and leave the snapshot `.git` metadata
writable for status/diff. Build snapshots without shared Git objects: use
an ordinary local clone plus a candidate-tree overlay, then verify that
`.git/objects/info/alternates` is absent. Round 11 used a shared object
alternate; Copilot sandbox could not resolve it and returned `bad object HEAD`,
so its Git status/diff checks were unavailable. Keep the `.git` object database
self-contained for later reviews. Save each round's prompt/report/stderr
outside the snapshot.

For pytest suites that create temporary repositories or candidate views, keep
the private scratch directory alive for the complete test process and pass it
as `TMPDIR` in the same shell transaction that runs pytest. For example:

```sh
RUN_TMP="$(mktemp -d /home/yu/Desktop/Python/.ip06b-review-XXXXXX)"
chmod 700 "$RUN_TMP"
TMPDIR="$RUN_TMP" PYTHONPATH=.:tests/fixtures/closed_loop_dummy_project \
  PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q \
  tests/test_review_protocol.py tests/test_candidate_seal.py \
  tests/test_candidate_checks.py tests/test_state_store.py \
  tests/test_plan.py tests/test_plan_mapping.py
```

Do not split scratch-directory setup from the pytest invocation across separate
shell tool calls; the reviewer environment may not preserve shell variables or
the temporary directory between calls.

Earlier startup attempts using a read-only `/tmp` snapshot exited before
session construction while Copilot tried to write session ownership; those
attempts made no provider/model request. Rounds 05–17 used fresh `-p`
invocations, the required model and effort, exited 0, and returned **FAIL**.
Round 11 found the run-end replay blocker, and round 12 found three additional
replay blockers plus two recommendations. The current candidate fixes those
findings and has passed self-review. Round 16 found three high blockers for
missing, contradictory, and timestamp-free migrated run-end evidence, plus an
unchecked idempotent pause retry; the current candidate now rejects those
histories or checks the complete retry request. Round 11's raw-log test and Git
status/diff failures came from the shared object alternate described above. The
Round 17 found four high blockers covering criterion-evidence authority,
held-pause runner binding, exact end-retry evidence, and run-end timestamp
consistency. The current candidate adds fail-closed criterion authority checks,
database and replay actor checks for held checkpoints, exact evidence retries,
and state-bound end-time validation. At that round-17 handoff, the Owner had
authorized twenty total rounds and seventeen had been used. Rounds 18 and 19
have since completed; round 19 returned PASS, leaving round 20 unused for
IP-06B. The integration review uses its separate five-round maximum.
Round 10's stderr noted that organization policy disables third-party and
GitHub MCP servers, but the CLI review completed. The Owner expressly authorized sending these IP-06B implementation files,
documentation, tests, snapshot and review prompt to Copilot for this workflow.
No alternative reviewer was used.
