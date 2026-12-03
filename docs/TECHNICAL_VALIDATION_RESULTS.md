# PEACH 设计前技术验证结果

执行日期为 2026-12-03（Australia/Melbourne）。

## 1. 执行摘要

**技术验证门槛 V-01、V-05、V-06 均 PASS；系统设计就绪状态待独立复评。** 独立需求审查的质量结论为 **PASS**，Owner 已通过 A-03 正式批准整稿。V-01 的 Codex 和 Copilot 合成请求、V-06 的进程及 guest power-cycle、V-05 的原生 sandbox 初始／可信目录／恢复边界均已有通过证据。系统设计须等独立就绪复评后再启动。[独立需求审查 §§13–16](REQUIREMENTS_INDEPENDENT_REVIEW.md#13-consolidated-actionable-findings) · [就绪评估](SYSTEM_DESIGN_READINESS.md)

| Validation ID | Assumption | Success Criteria | Observed Result | Verdict | Evidence | Remaining Issues | Blocks System Design |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V-01 | 两个主力 Profile 的实际模型、档位、权益及计费符合要求 | 各一次受权合成请求，有可信运行时模型、档位、退出和用量证据 | Codex 和 Copilot 各完成一次订阅内合成请求。原生运行事件记录目标模型及档位，两个账号均显示订阅用量 | PASS | [V-01](#4-v-01-结果) · [Codex](#74-v-01-codex-订阅内合成请求) · [Copilot](#75-v-01-copilot-订阅内合成请求) | 账单明细未单独取得，运行前订阅有余额并记录同轮用量 | 否 |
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
