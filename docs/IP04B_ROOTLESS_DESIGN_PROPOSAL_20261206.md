# IP-04B Rootless Containment Design Proposal

Date: 2026-12-06 (Australia/Melbourne)  
Status: **Proposed; not qualified or substituted for the approved design.**
Owner decision: **Pending**; the proposal must not replace the approved
distinct-identity/system-service-broker design until it is explicitly approved.

## Decision and scope

PEACH must run as an ordinary user. It must not require root execution, a
root-owned broker, a separate system account, or administrator installation
of a PEACH service. This rules out the root-broker assumption made during the
IP-04B implementation attempt. The approved design already calls for an
unprivileged guard; this proposal clarifies how to investigate that boundary.
It does not relax the approved ownership, recovery, or single-writer criteria.
It does propose changing the previously requested implementation constraint
of a distinct host role identity or a system-service broker: the alternative
is a qualified kernel-enforced sandbox around a same-UID role. That change
must be reviewed and confirmed explicitly before implementation relies on it.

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

The proposal needs independent design/security review and owner confirmation
before replacing the approved design or implementation plan. Subsequent product
implementation and qualification remain IP-04B work; IP-04C is not authorized
by this proposal.

## References

- [Approved design §8](SYSTEM_DESIGN_20261203.md#8-process-ownership-and-recovery)
- [Approved implementation plan, IP-04](IMPLEMENTATION_PLAN_20261203.md#ip-04--own-process-launch-containment-and-cancellation)
- [Validation results, including V-05 and V-06](TECHNICAL_VALIDATION_RESULTS.md)
- [Linux kernel Landlock userspace API](https://docs.kernel.org/userspace-api/landlock.html)
- [Bubblewrap security model](https://github.com/containers/bubblewrap#security-model)
