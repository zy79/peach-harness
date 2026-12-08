# IP-04B Rootless Containment Design Proposal

Date: 2026-12-06 (Australia/Melbourne); owner directions recorded 2026-12-07
Status: **Deferred hardening candidate after the first PEACH self-iteration.
It is not the bootstrap launch path, and its detailed sandbox design is not
accepted as a qualified implementation design.**
Earlier owner direction: **Pursue a same-UID role inside a mandatory rootless
sandbox, prioritizing a simple deployment.** HD-15 later deferred this
candidate for the supervised manual-equivalent bootstrap. Neither direction
establishes a qualified boundary or authorizes unattended launch.

**Bootstrap scope update (HD-15, 2026-12-07).** The owner later authorized a
supervised manual-equivalent path through PEACH's first self-iteration: invoke
the already configured CLI as the current user, one process at a time, and
ask the reviewer to remain read-only in its prompt. This proposal's mandatory
same-UID sandbox and VM alternative are therefore deferred hardening research,
not prerequisites for that temporary path. They remain relevant before
unattended or wider use. The interim path does not qualify hardened isolation,
V-05 or PBD-02.

## Decision and scope

PEACH must run as an ordinary user. It must not require root execution, a
root-owned broker, a separate system account, or administrator installation
of a PEACH service. This rules out the root-broker assumption made during the
IP-04B implementation attempt. The approved design already calls for an
unprivileged guard; this proposal clarifies how to investigate that boundary.
It does not relax the approved ownership, recovery, or single-writer criteria.
It proposes changing the previously requested implementation constraint of a
distinct host role identity or a system-service broker: the alternative is a
qualified kernel-enforced sandbox around a same-UID role. The owner confirmed
this direction on 2026-12-07. The implementation plan originally recorded
that direction and its gates. HD-15 now defers this candidate until after the
first self-iteration; the post-bootstrap hardening architecture remains to be
selected and independently accepted before unattended use.

The existing IP-04B production launch remains disabled. The current registry
and recovery-permit operation are not a protected broker or production recovery
protocol. A user systemd scope and mode-0700 registry alone do not protect
against a role running as the same host UID.

## Security-review disposition

Same-UID execution is not itself an isolation boundary. The role, a trusted
guard, the ordinary-user controller and any cooperating same-UID process may
share host UID authorization until the concrete kernel and IPC policy proves
otherwise. A sandbox that only adds namespaces, Yama, `no_new_privs`, seccomp
or hidden paths is insufficient for this design.

The minimum protected surface is explicit:

- direct and descendant access to the controller, guard, registry, lock files,
  systemd user bus, unit and cgroup controls;
- inherited descriptors and descriptor passing through Unix sockets or other
  IPC, including a cooperating same-UID service or shell;
- `/proc`, signal, ptrace and namespace inspection/interference;
- cgroup migration, alternate execution channels, namespace escape and creation
  of a systemd scope or service outside the owned unit;
- detached writers created by double-fork, `setsid`, re-exec or provider hooks;
- external same-user processes that are outside the sandbox and may proxy or
  launch work. Any such route remains an unresolved writer and must pause
  reconciliation rather than be inferred away.

The mandatory sandbox must be verified as an actual launch-time composition,
not inferred from an earlier outer-sandbox or native-provider probe. The
proposal has no implementation status, and a test-only scope probe must not
be reused as a product control.

## Candidate architecture

Use an ordinary-user controller and trusted guard outside a mandatory,
non-optional role sandbox. The user systemd manager creates an attempt-specific,
nondelegated unit. The guard owns the admission protocol and the control
channel; the role and all of its descendants start only after the guard has
applied and verified the qualified sandbox and the durable permit handshake.
The sandbox, not the UID or directory modes, must prevent role access to the
controller, guard, ownership registry, lock files, cgroup controls, systemd
user bus, and other routes that can cause work outside the unit.

Evaluate an unprivileged Linux sandbox combining the minimum necessary mount,
user and PID namespace isolation, Landlock and syscall restrictions. This is a
candidate composition, not an assertion that any individual mechanism or
current Bubblewrap command supplies the required boundary. Its exact policy,
including network access and native agent integration, must be qualified.
Close or sanitize inherited descriptors, environment and credentials. Deny
filesystem and abstract Unix sockets to untrusted local services, or explicitly
qualify narrowly scoped proxies. Prevent process signalling, inspection and
interference with the controller/guard; user-manager access, cgroup migration,
namespace escape, alternate execution via IPC and access through `/proc` must
be adversarially tested. Do not rely on hiding paths, PID namespaces, Yama,
`no_new_privs`, or seccomp alone as proof of the whole boundary. External
unmanaged same-user processes and remote effects remain outside the automatic
ownership proof; unknown effects must pause for reconciliation.

Where same-UID isolation cannot be proved, retain the approved distinct
host-role/system-service-broker boundary rather than weakening or skipping
the sandbox. A product launcher must prefer a separate role identity or
isolated broker, but cannot silently revert to same-UID launch without a
recorded owner decision and requalification.

If the provider process needs capabilities that the mandatory sandbox cannot
safely grant, that provider/profile is unsupported for production launch until
an independently qualified integration is available. Do not silently remove
the sandbox, change profiles, or substitute a root service. In particular,
the prior Copilot tests showed that a Bubblewrap outer sandbox and the native
Copilot sandbox did not nest on the tested host; exposing the Copilot state
directory to an outer sandbox was also not qualified. PBD-02 and the owner's
native Copilot sandbox decision remain in force. A usable integration must
resolve those constraints, not assume that nesting or credential exposure is
safe.

Provider qualification must cover, at minimum, the exact provider binary,
version, account/profile, model/effort, network route, credentials, session
directory, native sandbox or outer sandbox, initial launch, exact resume,
enabled tools, hooks/plugins/MCP/instructions and fallback behavior. A profile
is unsupported if the required credential or session state cannot be granted
without giving the role a usable copy or IPC route to it. Bubblewrap nested
with the native Copilot sandbox remains incompatible on the recorded target;
this proposal does not authorize exposing `~/.copilot` or switching providers
silently.

PBD-02 remains open: V-05 is not a positive inherited-approval/saved-trust
production receipt, and no product launcher is qualified. Saved trust,
inherited approvals, hooks, plugins, agents, instructions and MCP must be
inventoried and tested for initial launch and exact resume before any provider
profile is enabled. Incompatible combinations are disabled, not retried with
a weaker sandbox or a profile switch hidden from the operator.

## Durable admission and recovery contract

### Virtual-machine alternative to investigate

The owner authorized a plan change when the current host cannot support the
original composition. Investigate an attempt-dedicated Ubuntu guest as the
outer boundary, with the trusted controller, durable ledger and candidate
store on the host. The guest receives only an attempt-specific candidate and
approved inputs; no host home directory, control socket, registry, Git common
directory or credential store is mounted into it. The reviewer receives a
read-only candidate and a separate writable scratch area. Coders need a
separately qualified writable workspace and controlled export of changes.
Copilot's native sandbox remains enabled inside the guest. Provider login and
session state need a supported, explicitly authorized guest provisioning
method and must not be copied or exposed merely to make the trial work.

The host guard must own and identify the exact VM process and persistent
attempt storage, fence admission before guest execution, and establish that
the VM has stopped before accepting exports or starting a replacement writer.
The QEMU monitor is itself host code with the user's host privileges. Run it
inside a mandatory, independently verified host-side sandbox that denies
access to the controller, ledger, all host control sockets except the exact
attempt-scoped QMP endpoint below, home directory, credentials, unrelated
host paths and host systemd/cgroup controls. Expose only read-only
firmware/kernel inputs, the attempt's disk images, and the narrowly scoped
input/output channel. Constrain its devices, syscalls, inherited descriptors
and network routes. A guest boundary alone does not contain QEMU or a QEMU
escape. Test QEMU's host-side denials and cleanup, including attempted access
through guest devices and monitor/control interfaces.

The host guard is the only QMP client. Place the attempt-specific QMP Unix
socket in a guard-owned runtime directory and expose that exact endpoint to
QEMU's host sandbox; do not mount it or its directory into the guest. The
guest receives no QMP endpoint and cannot request launch, resume, cancellation,
or export through it. The host guard verifies peer/process identity before
issuing bounded QMP operations; an unavailable or ambiguous response leaves
the attempt unresolved. Transfer candidate input through an immutable
read-only virtual disk and collect output from an attempt-bound separate disk
only after the guard has verified that QEMU stopped. Parse that untrusted disk
read-only in a separate mandatory host sandbox with no network, credentials or
inherited descriptors and no access to the controller, ledger, candidate
store, host `/proc`, signal targets, Unix sockets, user bus or cgroup controls.
Treat parser output as untrusted too: the host independently validates the
attempt ID, candidate digest, manifest schema, paths, file types and size limits
before applying any export. Test parser denial of host control routes and
malformed disk/filesystem inputs. Do not add host directory shares to provide a
control or export shortcut.

Bind an immutable candidate input, a distinct reviewer scratch volume or
coder work volume, and every disk overlay to the host-ledger attempt ID and
content digest. Never share host candidate paths or Git metadata into the
guest. On restart, verify the host-side VM process identity, disk identity,
attempt generation and candidate digest before resuming; ambiguous or rolled
back state requires reconciliation. The guest cannot authorize an export: the
host accepts output only after the exact VM is stopped and quiescent, then
validates the attempt-bound manifest and permitted paths before applying it to
the candidate. Guest agent output is untrusted until bound to the attempt;
guest-local process claims alone cannot establish host-side quiescence.
Network access, provider authentication, guest escape and the transport for
inputs, output and cancellation all require explicit design and qualification.

Proceed in this order: (1) identify a trusted Ubuntu image and demonstrate
disposable boot, restart and isolated storage on the target host; (2) establish
guest network and native sandbox prerequisites without weakening the host;
(3) design and independently review host-side QEMU confinement, immutable
attempt data, host/guest admission, fencing, recovery, export validation,
credentials and egress; (4) implement the product boundary and run adversarial
and restart tests for V-06/V-07; (5) qualify the exact Codex and Copilot launch
and resume paths, including PBD-02, V-08 and applicable I/O.
Record the exact host, guest, versions and attempts throughout. This route is
viable only if each stage succeeds; an image, user-mode networking, or QEMU's
presence alone does not establish it. A guest account or provider request
requires applicable owner authorization and trial scope before use.

On 2026-12-07 this environment reports QEMU 8.2.2, but `/dev/kvm` and
`/dev/net/tun` are not visible on the host. An Ubuntu 24.04.5 cloud image was
downloaded from the official release repository after verifying the signed
SHA256 manifest with the local Ubuntu cloud image keyring. A disposable qcow2
overlay booted through cloud-init under TCG with QEMU user networking set to
`restrict=on`, a read-only seed disk and no host directory shares. Cloud-init
completed and the guest shut down. A read-only guest probe found
`/dev/net/tun`, `apparmor_restrict_unprivileged_userns=1` and no installed
Bubblewrap binary. No provider request or guest external request was made.

This establishes a basic guest boot and shows that the guest can expose a TUN
device even though the host cannot. It does not qualify Copilot's sandbox:
Bubblewrap is absent and the guest's unprivileged user namespace restriction
still needs a real sandbox test. QEMU host confinement, QMP, guest data
boundaries, egress denial, role sessions, recovery and product integration
remain unverified. An earlier boot was stopped after cloud-init completed;
the QEMU process remained alive after its command session ended and was found
by its exact overlay use and terminated by PID. The follow-up guest used
cloud-init poweroff and QEMU exited normally. This confirms the product
supervisor must prove exact VM process termination rather than infer it from
frontend/session exit. QEMU's QMP socket and port-forward binds were rejected
by the managed execution sandbox, so those host control paths remain untested.
The existing same-UID candidate remains available for comparison; neither
candidate changes the fail-closed production state or existing qualification
requirements.

1. Before any role command executes, persist the attempt and exact preassigned
   unit and expected cgroup, host and boot, and guard identity. Persist the
   systemd-reported ControlGroup and process PID/start time, process group and
   session as soon as authoritatively available. Each partial state stays
   unresolved and blocks a second writer.
   Include an opaque sandbox identity/policy receipt sufficient to prove that
   the verified product policy, not a fixture or a host probe, was installed.
   Binding a permit to a nominal PID, process group or free lock is not sufficient.
2. The trusted guard waits for durable authorization; admission and revocation
   serialize atomically. Verify scope assignment, role sandbox installation,
   workspace identity, and the complete binding before releasing the role.
   Controller loss before admission causes a fence, not an inferred clean exit.
   The guard/control channel must use peer credentials or equivalent isolation;
   mode-0700 plus same-UID SQLite or lock ownership is not an admission boundary.
3. On restart, revoke an unsatisfied permit and fence the original launcher.
   Reattach only after matching the exact recorded unit, cgroup, host/boot,
   guard and process identities. Missing, replaced, unreadable, or ambiguous
   evidence requires reconciliation and preserves the unresolved attempt.
4. Signal only a positively identified owned unit. Normalize query, kill, stop,
   reset and timeout errors. Success requires verified exact-unit inactive/dead
   or not-found state and an empty or absent exact cgroup. A missing PID,
   frontend exit, free lock or empty nominal process group is not sufficient.

The current repository implementation does not implement this contract:
production permit issuance and reattachment are intentionally disabled, and
synthetic fixture bindings are not product evidence. Existing systemd/cgroup
code is test-only unless a separately qualified product authority replaces it.

## Qualification required before enabling

- On the target Ubuntu host, run controlled, disposable tests using the actual
  product guard and sandbox. Demonstrate that role commands and detached
  descendants cannot access or alter the registry, locks, guard/controller,
  user systemd bus, unit, cgroup, or a cooperating service that can launch an
  untracked writer. Include inherited-descriptor, `/proc`, Unix socket,
  signal/ptrace, namespace and user-bus escape attempts.
- The test must cover direct role access, descendant and double-fork attempts,
  `setsid`/re-exec, cgroup migration, inherited FDs, SCM_RIGHTS, `/proc`,
  peer/abstract Unix sockets, D-Bus, namespace escape and cooperating services.
  Positive denials and cleanup must be retained; environment-dependent bus or
  cgroup observations are not positive proof.
- Prove exact pre-execution binding and one-shot permit fencing, controlled
  exit, detached-writer detection, controller crash and exact reattachment,
  stale PID/boot/unit rejection, cancellation and error handling, and
  fail-closed behavior under uncertain membership or unit state. Retain work,
  prevent a second writer, and exercise V-07 failure surfacing with no hidden
  retry or automatic profile switch.
- Test the real intended provider launch and resume configuration, including
  credentials, network and applicable PBD-02 and V-05 requirements. If a
  combination is incompatible, leave it disabled and report the incompatibility.
- Record host and kernel, systemd, sandbox and provider versions, actual
  commands, results, cleanup, and limitations. The existing V-06 pre-design
  PASS remains scoped to its recorded experiments; no product V-06 or V-07
  PASS follows from this proposal or from a same-UID scope probe.

The first independent design/security review (2026-12-07) judged this a
coherent candidate but not implementation-ready: independent guard/policy
verification, exact recovery/quiescence and a supported Copilot integration
remain open. The implementation plan records the owner's direction and gates;
its amendment received independent documentary review, which does not accept
the detailed sandbox design for production. Independent security acceptance
of the sandbox and control design remains required before production reliance.
Product implementation and qualification remain IP-04B work. Until the
same-UID boundary is implemented and qualified, the production launcher
remains fail-closed; this decision does not establish PBD-02, V-06, V-07 or
production readiness. IP-04C is not authorized by this proposal.

## References

- [Approved design §8](SYSTEM_DESIGN_20261203.md#8-process-ownership-and-recovery)
- [Approved implementation plan, IP-04](IMPLEMENTATION_PLAN_20261203.md#ip-04--own-process-launch-containment-and-cancellation)
- [Validation results, including V-05 and V-06](TECHNICAL_VALIDATION_RESULTS.md)
- [Linux kernel Landlock userspace API](https://docs.kernel.org/userspace-api/landlock.html)
- [Bubblewrap security model](https://github.com/containers/bubblewrap#security-model)
