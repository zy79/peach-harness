"""Copilot reviewer invocation and result contracts.

This adapter prepares exact, sandboxed Copilot CLI invocations and correlates
already normalized review evidence. It delegates submission to the existing
``LaunchGuard`` boundary, which remains production-disabled until the isolated
broker and recovery protocol are qualified. Local fixtures exercise contract
behavior only; they do not launch Copilot or establish V-01, V-08, PBD-02, or
product qualification.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Literal, Sequence

from ..launch_guard import LaunchGuard
from ..profiles import PolicyBinding, RoleProfile, get_role_profile
from ..reviewer_policy import (
    Permission,
    PolicyObservation,
    ReviewerPolicyError,
    ReviewerPolicyRequirements,
    ReviewerRuleLease,
)
from ..sessions import (
    SessionContractError,
    SessionEvidence,
    SessionScope,
    validate_native_session_id,
)
from ..workspace import WorktreeIdentity
from .base import (
    MAX_CORRELATED_EVENTS,
    AdapterEvidenceError,
    AttemptIdentity,
    CorrelatedAttempt,
    NormalizedEvent,
    RuntimeAttestation,
    TerminalEvidence,
    correlate_events_and_terminal,
    validate_attestation,
)

CopilotAction = Literal["initial", "resume"]
EvidenceSource = Literal["fixture", "runtime"]
COPILOT_ADAPTER_PROTOCOL_VERSION = "1"
MAX_PROMPT_BYTES = 64 * 1024
_DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")


class CopilotAdapterError(ValueError):
    """A Copilot request, policy preflight, or review result is invalid."""


def _require_text(value: object, label: str, maximum_bytes: int = 4096) -> str:
    """Return bounded non-empty UTF-8 text without retaining bad input."""
    if not isinstance(value, str) or not value.strip():
        raise CopilotAdapterError(f"{label} is required")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise CopilotAdapterError(f"{label} is not valid UTF-8") from None
    if len(encoded) > maximum_bytes:
        raise CopilotAdapterError(f"{label} exceeds its size limit")
    return value


def _canonical_workspace_path(value: object) -> str:
    """Require an existing canonical directory for policy and trust binding."""
    if not isinstance(value, str) or not value.strip():
        raise CopilotAdapterError("Copilot workspace path is required")
    path = Path(value)
    if not path.is_absolute():
        raise CopilotAdapterError("Copilot workspace path must be absolute")
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError):
        raise CopilotAdapterError("Copilot workspace path cannot be resolved") from None
    if not resolved.is_dir() or str(resolved) != value:
        raise CopilotAdapterError("Copilot workspace path must be a canonical directory")
    return value


@dataclass(frozen=True)
class CopilotOperation:
    """A fully preflighted, non-qualifying Copilot review invocation.

    Initial operations omit all session selectors, so the CLI creates a new
    session. Resume operations carry the complete verified UUID with
    ``--resume``; they never use ``--session-id`` and cannot create on a miss.
    ``launch_eligible`` stays false because this slice supplies contracts, not
    a qualified production launcher.
    """

    action: CopilotAction
    session_id: str | None
    run_id: str
    attempt_id: str
    stream_id: str
    scope: SessionScope
    candidate_scope_id: str
    candidate_digest: str
    workspace_path: str
    worktree: WorktreeIdentity
    configuration_identity: str
    profile_id: str
    profile_version: int
    account_reference: str
    effective_configuration_fingerprint: str
    policy: PolicyBinding
    policy_fingerprint: str
    policy_requirements: ReviewerPolicyRequirements
    model: str
    reasoning_effort: str
    prompt: str
    trust_folder: str | None
    attestation_reference: str
    policy_reference: str
    session_evidence_reference: str | None
    evidence_source: EvidenceSource

    def __post_init__(self) -> None:
        """Keep invocation identity, flags, and retained evidence consistent."""
        if self.action not in ("initial", "resume"):
            raise CopilotAdapterError("unknown Copilot operation")
        if not isinstance(self.scope, SessionScope):
            raise CopilotAdapterError("Copilot session scope is required")
        _require_text(self.run_id, "run ID", 512)
        _require_text(self.attempt_id, "attempt ID", 512)
        _require_text(self.stream_id, "stream ID", 512)
        if (self.scope.profile_id, self.scope.profile_version) != (
            self.profile_id,
            self.profile_version,
        ):
            raise CopilotAdapterError("Copilot profile scope is inconsistent")
        if not isinstance(self.policy, PolicyBinding):
            raise CopilotAdapterError("effective Copilot policy is required")
        if (self.scope.policy_id, self.scope.policy_version,
                self.scope.permission_scope) != (
            self.policy.policy_id,
            self.policy.version,
            self.policy.permission_scope,
        ):
            raise CopilotAdapterError("Copilot policy scope is inconsistent")
        if self.scope.account_reference != self.account_reference:
            raise CopilotAdapterError("Copilot account scope is inconsistent")
        if self.action == "initial":
            if self.session_id is not None or self.session_evidence_reference is not None:
                raise CopilotAdapterError("initial Copilot operation cannot reuse a session")
        else:
            try:
                validate_native_session_id(self.session_id)
            except SessionContractError as exc:
                raise CopilotAdapterError(str(exc)) from None
            _require_text(self.session_evidence_reference, "session evidence reference")
        _require_text(self.candidate_scope_id, "candidate scope ID")
        if not isinstance(self.candidate_digest, str) or not _DIGEST_RE.fullmatch(
            self.candidate_digest
        ):
            raise CopilotAdapterError("candidate digest is invalid")
        _canonical_workspace_path(self.workspace_path)
        if not isinstance(self.worktree, WorktreeIdentity):
            raise CopilotAdapterError("Copilot worktree identity is required")
        if self.worktree.root.path != Path(self.workspace_path):
            raise CopilotAdapterError("Copilot worktree differs from workspace path")
        _require_text(self.configuration_identity, "configuration identity")
        _require_text(self.profile_id, "profile ID")
        _require_text(self.account_reference, "account reference")
        _require_text(self.effective_configuration_fingerprint,
                       "effective configuration fingerprint")
        _require_text(self.policy_fingerprint, "effective policy fingerprint")
        if not isinstance(self.policy_requirements, ReviewerPolicyRequirements):
            raise CopilotAdapterError("effective reviewer policy requirements are required")
        _require_text(self.model, "effective model")
        _require_text(self.reasoning_effort, "effective reasoning effort")
        _require_text(self.prompt, "review prompt", MAX_PROMPT_BYTES)
        for label, reference in (
            ("attestation", self.attestation_reference),
            ("policy", self.policy_reference),
        ):
            _require_text(reference, f"{label} evidence reference", 1024)
        if self.trust_folder is not None:
            if self.action != "initial":
                raise CopilotAdapterError("resume cannot request folder trust")
            if _canonical_workspace_path(self.trust_folder) != self.workspace_path:
                raise CopilotAdapterError("trusted folder differs from the exact workspace")
        if self.evidence_source not in ("fixture", "runtime"):
            raise CopilotAdapterError("Copilot evidence source is invalid")

    @property
    def argv(self) -> tuple[str, ...]:
        """Return the fixed Copilot argument vector for the prepared operation."""
        arguments = [
            "copilot",
            "--no-auto-update",
            "--no-custom-instructions",
            "--output-format",
            "json",
            "--model",
            self.model,
            "--reasoning-effort",
            self.reasoning_effort,
            "--sandbox",
        ]
        if self.trust_folder is not None:
            arguments.extend(("--trust-folder", self.trust_folder))
        if self.action == "resume":
            arguments.extend(("--resume", self.session_id or ""))
        arguments.extend(("--prompt", self.prompt))
        return tuple(arguments)

    @property
    def creates_new_session(self) -> bool:
        """Return whether this invocation explicitly asks Copilot to create."""
        return self.action == "initial"

    @property
    def create_on_resume_miss(self) -> Literal[False]:
        """Prohibit fallback to a new session when exact resume fails."""
        return False

    @property
    def launch_eligible(self) -> Literal[False]:
        """Expose that this adapter slice cannot enable production launch."""
        return False

    @property
    def qualification_status(self) -> Literal["not_evaluated"]:
        """Keep local request and correlation checks outside qualification."""
        return "not_evaluated"


@dataclass(frozen=True)
class CopilotReviewProvenance:
    """Independent controller provenance expected for one Copilot review.

    The caller must authenticate this record and its native source references.
    Its fields bind the review stream to the prepared attempt, candidate,
    account, workspace, profile, configuration, policy, review event, and
    session history. Initial provenance omits prior-session history; exact
    resume provenance carries the required session-history reference.
    """

    action: CopilotAction
    identity: AttemptIdentity
    scope: SessionScope
    candidate_scope_id: str
    candidate_digest: str
    profile_id: str
    profile_version: int
    account_reference: str
    workspace_path: str
    worktree: WorktreeIdentity
    configuration_identity: str
    effective_configuration_fingerprint: str
    policy: PolicyBinding
    policy_fingerprint: str
    policy_requirements: ReviewerPolicyRequirements
    attestation_reference: str
    policy_reference: str
    session_evidence_reference: str | None
    session_event_reference: str
    review_event_reference: str
    terminal_event_reference: str
    source: EvidenceSource
    evidence_reference: str

    def __post_init__(self) -> None:
        """Reject incomplete provenance before comparing it to an operation."""
        if self.action not in ("initial", "resume"):
            raise CopilotAdapterError("review provenance action is invalid")
        if not isinstance(self.identity, AttemptIdentity):
            raise CopilotAdapterError("review attempt identity is required")
        if self.identity.role != "reviewer":
            raise CopilotAdapterError("Copilot provenance must identify reviewer role")
        try:
            validate_native_session_id(self.identity.session_id)
        except SessionContractError as exc:
            raise CopilotAdapterError(str(exc)) from None
        if not isinstance(self.scope, SessionScope):
            raise CopilotAdapterError("review provenance scope is required")
        _require_text(self.candidate_scope_id, "provenance candidate scope ID")
        if not isinstance(self.candidate_digest, str) or not _DIGEST_RE.fullmatch(
            self.candidate_digest
        ):
            raise CopilotAdapterError("provenance candidate digest is invalid")
        _require_text(self.profile_id, "provenance profile ID")
        if type(self.profile_version) is not int or self.profile_version < 1:
            raise CopilotAdapterError("provenance profile version is invalid")
        _require_text(self.account_reference, "provenance account reference")
        if self.scope.account_reference != self.account_reference:
            raise CopilotAdapterError("provenance account differs from session scope")
        if (self.scope.profile_id, self.scope.profile_version) != (
            self.profile_id,
            self.profile_version,
        ):
            raise CopilotAdapterError("provenance profile differs from session scope")
        _canonical_workspace_path(self.workspace_path)
        if not isinstance(self.worktree, WorktreeIdentity):
            raise CopilotAdapterError("provenance worktree identity is required")
        if self.worktree.root.path != Path(self.workspace_path):
            raise CopilotAdapterError("provenance worktree differs from workspace path")
        _require_text(self.configuration_identity,
                      "provenance configuration identity")
        _require_text(self.effective_configuration_fingerprint,
                       "provenance configuration fingerprint")
        if not isinstance(self.policy, PolicyBinding):
            raise CopilotAdapterError("provenance policy is required")
        if not isinstance(self.policy_requirements, ReviewerPolicyRequirements):
            raise CopilotAdapterError("provenance policy requirements are required")
        if (self.scope.policy_id, self.scope.policy_version,
                self.scope.permission_scope) != (
            self.policy.policy_id,
            self.policy.version,
            self.policy.permission_scope,
        ):
            raise CopilotAdapterError("provenance policy differs from session scope")
        _require_text(self.policy_fingerprint, "provenance policy fingerprint")
        for label, reference in (
            ("attestation", self.attestation_reference),
            ("policy", self.policy_reference),
            ("session event", self.session_event_reference),
            ("review event", self.review_event_reference),
            ("terminal event", self.terminal_event_reference),
            ("provenance", self.evidence_reference),
        ):
            _require_text(reference, f"{label} evidence reference", 1024)
        if self.session_evidence_reference is not None:
            _require_text(self.session_evidence_reference,
                          "session history evidence reference", 1024)
        if self.source not in ("fixture", "runtime"):
            raise CopilotAdapterError("provenance evidence source is invalid")


@dataclass(frozen=True)
class CopilotSessionProvenance:
    """Bind a prior review result to the session store's exact history record.

    A new review result has no prior history reference. When its session is
    later selected for resume, the session catalog supplies a separately
    verified history reference that is linked here to that prior result.
    """

    prior_review: CopilotReviewProvenance
    session_evidence_reference: str

    def __post_init__(self) -> None:
        """Reject a missing prior review or session-history reference."""
        if not isinstance(self.prior_review, CopilotReviewProvenance):
            raise CopilotAdapterError("prior Copilot review provenance is required")
        _require_text(self.session_evidence_reference,
                      "session history evidence reference", 1024)


class CopilotAdapter:
    """Prepare initial/exact-resume requests and verify correlated results."""

    def prepare_initial(
        self,
        *,
        run_id: str,
        attempt_id: str,
        stream_id: str,
        profile: RoleProfile,
        scope: SessionScope,
        candidate_scope_id: str,
        candidate_digest: str,
        workspace_path: str,
        worktree: WorktreeIdentity,
        prompt: str,
        attestation: RuntimeAttestation,
        policy_requirements: ReviewerPolicyRequirements,
        policy_lease: ReviewerRuleLease,
    ) -> CopilotOperation:
        """Prepare a new review after exact profile, workspace, and policy checks.

        The returned argument vector always enables ``--sandbox``. Folder
        trust is included only when the locked policy request permits this
        exact path and the immediately revalidated observation proves its
        trust effects are confined. No session is created here.
        """
        return self._prepare(
            action="initial",
            run_id=run_id,
            attempt_id=attempt_id,
            stream_id=stream_id,
            profile=profile,
            scope=scope,
            candidate_scope_id=candidate_scope_id,
            candidate_digest=candidate_digest,
            workspace_path=workspace_path,
            worktree=worktree,
            prompt=prompt,
            attestation=attestation,
            policy_requirements=policy_requirements,
            policy_lease=policy_lease,
        )

    def prepare_resume(
        self,
        *,
        run_id: str,
        attempt_id: str,
        stream_id: str,
        profile: RoleProfile,
        scope: SessionScope,
        candidate_scope_id: str,
        candidate_digest: str,
        workspace_path: str,
        worktree: WorktreeIdentity,
        prompt: str,
        requested_session_id: str,
        session_evidence: SessionEvidence | None,
        session_provenance: CopilotSessionProvenance | None,
        attestation: RuntimeAttestation,
        policy_requirements: ReviewerPolicyRequirements,
        policy_lease: ReviewerRuleLease,
    ) -> CopilotOperation:
        """Prepare only a verified full-ID resume, with no create-on-miss path.

        The exact session and all fresh policy/profile/account/candidate/
        workspace/permission/configuration preflight is repeated for resumes.
        A missing, stale, or mismatched session record is a hard error.
        """
        try:
            full_session_id = validate_native_session_id(requested_session_id)
        except SessionContractError as exc:
            raise CopilotAdapterError(str(exc)) from None
        if not isinstance(session_evidence, SessionEvidence):
            raise CopilotAdapterError("verified Copilot session evidence is missing")
        if not isinstance(session_provenance, CopilotSessionProvenance):
            raise CopilotAdapterError("verified Copilot session provenance is missing")
        try:
            session_evidence.require_exact(full_session_id, scope)
        except SessionContractError as exc:
            raise CopilotAdapterError(str(exc)) from None
        operation = self._prepare(
            action="resume",
            session_id=full_session_id,
            run_id=run_id,
            attempt_id=attempt_id,
            stream_id=stream_id,
            session_evidence_reference=session_evidence.evidence_reference,
            profile=profile,
            scope=scope,
            candidate_scope_id=candidate_scope_id,
            candidate_digest=candidate_digest,
            workspace_path=workspace_path,
            worktree=worktree,
            prompt=prompt,
            attestation=attestation,
            policy_requirements=policy_requirements,
            policy_lease=policy_lease,
        )
        if session_evidence.source != operation.evidence_source:
            raise CopilotAdapterError("session evidence source is inconsistent")
        self._validate_resume_provenance(
            session_provenance=session_provenance,
            operation=operation,
            session_id=full_session_id,
            session_evidence=session_evidence,
        )
        return operation

    def submit(
        self,
        operation: CopilotOperation,
        launch_guard: LaunchGuard,
        *,
        policy_lease: ReviewerRuleLease,
        permit: str,
        unit: str,
    ) -> None:
        """Send the prepared argv through the existing fail-closed guard.

        The production ``LaunchGuard`` currently rejects starts because no
        isolated broker/recovery boundary is installed. Tests may replace it
        with a local fake that records arguments and never starts a process.
        """
        if not isinstance(operation, CopilotOperation):
            raise CopilotAdapterError("prepared Copilot operation is required")
        if type(launch_guard) is not LaunchGuard:
            raise CopilotAdapterError("Copilot submission requires LaunchGuard")
        if not isinstance(permit, str) or not permit.strip():
            raise CopilotAdapterError("launch permit is required")
        if not isinstance(unit, str) or not unit.strip():
            raise CopilotAdapterError("launch unit is required")
        if not isinstance(policy_lease, ReviewerRuleLease):
            raise CopilotAdapterError("active reviewer policy lease is required")
        if policy_lease.requirements != operation.policy_requirements:
            raise CopilotAdapterError("launch policy lease differs from prepared request")
        if (policy_lease.controller_run_id != operation.run_id
                or policy_lease.controller_attempt_id != operation.attempt_id):
            raise CopilotAdapterError(
                "launch policy lease is bound to another review attempt"
            )
        if (launch_guard.intent.run_id != operation.run_id
                or launch_guard.intent.attempt != operation.attempt_id
                or launch_guard.intent.role != "reviewer"):
            raise CopilotAdapterError("launch guard is bound to another review attempt")
        if launch_guard.workspace != operation.worktree:
            raise CopilotAdapterError("launch guard worktree differs from review candidate")
        try:
            observation = policy_lease.revalidate_before_launch()
        except ReviewerPolicyError as exc:
            raise CopilotAdapterError("reviewer policy preflight failed at submission") from exc
        self._validate_policy_observation(
            observation=observation,
            requirements=operation.policy_requirements,
            profile=get_role_profile("reviewer"),
            candidate_scope_id=operation.candidate_scope_id,
            evidence_source=operation.evidence_source,
        )
        if observation.effective_fingerprint != operation.policy_fingerprint:
            raise CopilotAdapterError("reviewer policy changed after preparation")
        launch_guard.launch_scoped(permit, list(operation.argv), unit)

    def verify_result(
        self,
        operation: CopilotOperation,
        provenance: CopilotReviewProvenance | None,
        events: Sequence[NormalizedEvent],
        terminal: TerminalEvidence | None,
    ) -> CorrelatedAttempt:
        """Correlate normalized review and terminal records to exact provenance.

        The first event must independently identify the full native session;
        terminal evidence must point to the exact native result event. The
        supplied controller provenance must match the prepared policy,
        candidate, account, workspace, configuration, profile, review event,
        and any exact-resume history reference.
        """
        if not isinstance(operation, CopilotOperation):
            raise CopilotAdapterError("prepared Copilot operation is required")
        if not isinstance(provenance, CopilotReviewProvenance):
            raise CopilotAdapterError("independent review provenance is missing")
        self._validate_provenance(operation, provenance)
        if (not isinstance(events, Sequence) or not events
                or len(events) > MAX_CORRELATED_EVENTS):
            raise CopilotAdapterError("Copilot normalized events are missing")
        if any(not isinstance(event, NormalizedEvent) for event in events):
            raise CopilotAdapterError("Copilot normalized event has an invalid type")
        events_by_sequence: dict[int, NormalizedEvent] = {}
        for event in events:
            previous = events_by_sequence.get(event.sequence)
            if previous is not None and previous != event:
                raise CopilotAdapterError(
                    "Copilot stream has conflicting duplicate sequence records"
                )
            events_by_sequence[event.sequence] = event
        # Match the generic correlator's idempotence contract before exact
        # session and review-source cardinality checks.
        events = tuple(events_by_sequence.values())
        if terminal is None or not isinstance(terminal, TerminalEvidence):
            raise CopilotAdapterError("Copilot terminal provenance is missing")
        starts = [event for event in events if event.kind == "session"]
        if len(starts) != 1 or starts[0].sequence != 1:
            raise CopilotAdapterError("Copilot stream must have one sequence-1 session event")
        start = starts[0]
        if start.reconstructed:
            raise CopilotAdapterError("Copilot native session event is reconstructed")
        if start.source_reference != provenance.session_event_reference:
            raise CopilotAdapterError("Copilot session event provenance does not match")
        payload = _event_payload(start, "Copilot native session event")
        expected_event_type = (
            "session.start" if operation.action == "initial" else "session.resume"
        )
        if (payload.get("type") != expected_event_type
                or payload.get("native_session_id") != provenance.identity.session_id):
            raise CopilotAdapterError(
                "Copilot native session ID or operation does not match provenance"
            )
        terminal_event = next(
            (event for event in events if event.sequence == terminal.sequence),
            None,
        )
        if terminal_event is None or terminal_event.kind != "terminal":
            raise CopilotAdapterError("Copilot native terminal event is missing")
        if terminal_event.reconstructed:
            raise CopilotAdapterError("Copilot native terminal event is reconstructed")
        if terminal_event.source_reference != provenance.terminal_event_reference:
            raise CopilotAdapterError("Copilot terminal event provenance does not match")
        if terminal.source_reference != terminal_event.source_reference:
            raise CopilotAdapterError("Copilot terminal source does not match its native event")
        review_events = [
            event for event in events
            if event.source_reference == provenance.review_event_reference
        ]
        if len(review_events) != 1:
            raise CopilotAdapterError(
                "Copilot review event source is missing or ambiguous"
            )
        review_event = review_events[0]
        if review_event.reconstructed:
            raise CopilotAdapterError("required Copilot result events are reconstructed")
        if (review_event.kind != "tool"
                or not start.sequence < review_event.sequence < terminal.sequence
                or review_event.identity != provenance.identity):
            raise CopilotAdapterError(
                "Copilot review event source is outside the exact native attempt prefix"
            )
        review_payload = _event_payload(review_event, "Copilot review event")
        if (review_payload.get("type") != "review"
                or review_payload.get("candidate_scope_id")
                != operation.candidate_scope_id
                or review_payload.get("candidate_digest") != operation.candidate_digest
                or review_payload.get("policy_fingerprint")
                != operation.policy_fingerprint):
            raise CopilotAdapterError(
                "Copilot review event payload does not match candidate or policy"
            )
        if any(
            event.reconstructed
            for event in events
            if event.sequence <= terminal.sequence
        ):
            raise CopilotAdapterError("required Copilot result events are reconstructed")
        terminal_payload = _event_payload(terminal_event, "Copilot terminal event")
        if terminal_payload.get("type") != "result":
            raise CopilotAdapterError("Copilot native terminal event type is invalid")
        try:
            return correlate_events_and_terminal(
                provenance.identity,
                events,
                terminal,
            )
        except AdapterEvidenceError as exc:
            raise CopilotAdapterError(str(exc)) from None

    def _prepare(
        self,
        *,
        action: CopilotAction,
        run_id: str,
        attempt_id: str,
        stream_id: str,
        profile: RoleProfile,
        scope: SessionScope,
        candidate_scope_id: str,
        candidate_digest: str,
        workspace_path: str,
        worktree: WorktreeIdentity,
        prompt: str,
        attestation: RuntimeAttestation,
        policy_requirements: ReviewerPolicyRequirements,
        policy_lease: ReviewerRuleLease,
        session_id: str | None = None,
        session_evidence_reference: str | None = None,
    ) -> CopilotOperation:
        """Run common initial/resume preflight and retain its exact evidence."""
        self._validate_profile_scope(profile, scope)
        if not isinstance(policy_requirements, ReviewerPolicyRequirements):
            raise CopilotAdapterError("reviewer policy requirements are required")
        try:
            validate_attestation(profile, attestation)
        except AdapterEvidenceError as exc:
            raise CopilotAdapterError(str(exc)) from None
        registered = get_role_profile("reviewer")
        if attestation.source == "runtime":
            for pin_field in fields(registered.pins):
                if getattr(registered.pins, pin_field.name) is None:
                    raise CopilotAdapterError(
                        "registered Copilot target remains unqualified: "
                        f"{pin_field.name}"
                    )
        if scope.account_reference != attestation.account_reference:
            raise CopilotAdapterError("review session account differs from attestation")
        if scope.host_identity != attestation.target_host_identity:
            raise CopilotAdapterError("review session host differs from attestation")
        if attestation.isolation_mode != "copilot-native":
            raise CopilotAdapterError("Copilot native sandbox is not the attested mode")
        candidate = _require_text(candidate_scope_id, "candidate scope ID")
        if candidate != policy_requirements.candidate_scope_id:
            raise CopilotAdapterError("policy request does not match the candidate scope")
        if (policy_requirements.profile_id, policy_requirements.profile_version,
                policy_requirements.policy_id, policy_requirements.policy_version,
                policy_requirements.sandbox_mode) != (
            profile.profile_id,
            profile.version,
            profile.policy.policy_id,
            profile.policy.version,
            "copilot-native",
        ):
            raise CopilotAdapterError("reviewer policy request differs from profile pins")
        if (scope.policy_id, scope.policy_version, scope.permission_scope) != (
            profile.policy.policy_id,
            profile.policy.version,
            profile.policy.permission_scope,
        ):
            raise CopilotAdapterError("review session policy differs from profile pins")
        if not isinstance(policy_lease, ReviewerRuleLease):
            raise CopilotAdapterError("active reviewer policy lease is required")
        if policy_lease.requirements != policy_requirements:
            raise CopilotAdapterError("policy lease does not match invocation requirements")
        if (policy_lease.controller_run_id != run_id
                or policy_lease.controller_attempt_id != attempt_id):
            raise CopilotAdapterError(
                "policy lease is bound to another review attempt"
            )
        canonical_workspace = _canonical_workspace_path(workspace_path)
        if not isinstance(worktree, WorktreeIdentity):
            raise CopilotAdapterError("review worktree identity is required")
        if worktree.root.path != Path(canonical_workspace):
            raise CopilotAdapterError("review worktree differs from workspace path")
        required_protections = {
            Permission("write", str(path))
            for path in (
                worktree.root.path,
                worktree.root.path / ".git",
                worktree.git_dir.path,
                worktree.common_dir.path,
            )
        }
        if not required_protections.issubset(
            set(policy_requirements.required_denials)
        ):
            raise CopilotAdapterError(
                "reviewer policy does not protect the exact workspace and Git metadata"
            )
        if Permission("read", candidate) not in policy_requirements.allowed_grants:
            raise CopilotAdapterError("reviewer policy does not authorize the candidate read")
        _require_text(run_id, "run ID", 512)
        _require_text(attempt_id, "attempt ID", 512)
        _require_text(stream_id, "stream ID", 512)
        _require_text(prompt, "review prompt", MAX_PROMPT_BYTES)
        if not isinstance(candidate_digest, str) or not _DIGEST_RE.fullmatch(
            candidate_digest
        ):
            raise CopilotAdapterError("candidate digest is invalid")
        if not isinstance(scope, SessionScope):
            raise CopilotAdapterError("review session scope is required")

        try:
            observation = policy_lease.revalidate_before_launch()
        except ReviewerPolicyError as exc:
            raise CopilotAdapterError("reviewer policy preflight failed") from exc
        self._validate_policy_observation(
            observation=observation,
            requirements=policy_requirements,
            profile=profile,
            candidate_scope_id=candidate,
            evidence_source=attestation.source,
        )
        trust_folder: str | None = None
        if action == "initial":
            if (canonical_workspace in policy_requirements.allowed_saved_trust_paths
                    and canonical_workspace in observation.saved_trust_paths
                    and observation.trust_effects_confined is True):
                trust_folder = canonical_workspace
        if action == "resume" and session_evidence_reference is None:
            raise CopilotAdapterError("resume history evidence reference is missing")
        return CopilotOperation(
            action=action,
            session_id=session_id,
            run_id=run_id,
            attempt_id=attempt_id,
            stream_id=stream_id,
            scope=scope,
            candidate_scope_id=candidate,
            candidate_digest=candidate_digest,
            workspace_path=canonical_workspace,
            worktree=worktree,
            configuration_identity=policy_requirements.configuration_identity,
            profile_id=profile.profile_id,
            profile_version=profile.version,
            account_reference=attestation.account_reference or "",
            effective_configuration_fingerprint=(
                attestation.effective_configuration_fingerprint or ""
            ),
            policy=profile.policy,
            policy_fingerprint=observation.effective_fingerprint,
            policy_requirements=policy_requirements,
            model=attestation.effective_model or "",
            reasoning_effort=attestation.effective_effort or "",
            prompt=prompt,
            trust_folder=trust_folder,
            attestation_reference=attestation.evidence_reference,
            policy_reference=observation.evidence_reference,
            session_evidence_reference=session_evidence_reference,
            evidence_source=attestation.source,
        )

    @staticmethod
    def _validate_profile_scope(profile: RoleProfile, scope: SessionScope) -> None:
        """Pin the supplied profile to the declared Copilot reviewer target."""
        if not isinstance(profile, RoleProfile):
            raise CopilotAdapterError("Copilot reviewer profile is required")
        if not isinstance(scope, SessionScope):
            raise CopilotAdapterError("Copilot reviewer session scope is required")
        registered = get_role_profile("reviewer")
        if (profile.profile_id, profile.version, profile.role, profile.harness,
                profile.policy) != (
            registered.profile_id,
            registered.version,
            registered.role,
            registered.harness,
            registered.policy,
        ):
            raise CopilotAdapterError("profile does not match the registered Copilot target")
        for pin_field in fields(registered.pins):
            expected = getattr(registered.pins, pin_field.name)
            if expected is not None and getattr(profile.pins, pin_field.name) != expected:
                raise CopilotAdapterError(
                    "Copilot profile target pin does not match: "
                    f"{pin_field.name}"
                )
        if (profile.role != "reviewer" or profile.harness != "github-copilot-cli"
                or profile.pins.interface != "prompt"
                or profile.pins.adapter_protocol_version
                != COPILOT_ADAPTER_PROTOCOL_VERSION):
            raise CopilotAdapterError("Copilot adapter requires the registered prompt profile")
        if (scope.profile_id, scope.profile_version) != (
            profile.profile_id,
            profile.version,
        ):
            raise CopilotAdapterError("session profile differs from Copilot profile")

    @staticmethod
    def _validate_policy_observation(
        *,
        observation: PolicyObservation,
        requirements: ReviewerPolicyRequirements,
        profile: RoleProfile,
        candidate_scope_id: str,
        evidence_source: EvidenceSource,
    ) -> None:
        """Recheck the returned policy identity and exact attempt scope."""
        if not isinstance(observation, PolicyObservation):
            raise CopilotAdapterError("reviewer policy observation is missing")
        if (observation.configuration_identity != requirements.configuration_identity
                or observation.candidate_scope_id != candidate_scope_id):
            raise CopilotAdapterError("reviewer policy observation has the wrong scope")
        if (observation.policy_id, observation.policy_version) != (
            profile.policy.policy_id,
            profile.policy.version,
        ):
            raise CopilotAdapterError("effective reviewer policy differs from profile")
        if not observation.policy_verified or not observation.effective_fingerprint.strip():
            raise CopilotAdapterError("effective reviewer policy is unverified")
        if observation.source != evidence_source:
            raise CopilotAdapterError("reviewer policy evidence source is inconsistent")
        if (not observation.grants_known or not observation.trust_known
                or not observation.sandbox_prerequisites_known
                or not observation.policy_control_boundary_known
                or not observation.policy_control_isolated
                or not observation.sandbox_enabled
                or not observation.sandbox_read_only
                or observation.sandbox_mode != "copilot-native"):
            raise CopilotAdapterError("reviewer permission preflight is incomplete")
        candidate_read = Permission("read", candidate_scope_id)
        has_candidate_allow = any(
            grant.permission == candidate_read and grant.effect == "allow"
            for grant in observation.grants
        ) or any(
            rule.permission == candidate_read and rule.effect == "allow"
            for rule in observation.effective_rules
        )
        has_candidate_deny = any(
            grant.permission == candidate_read and grant.effect == "deny"
            for grant in observation.grants
        ) or any(
            rule.permission == candidate_read and rule.effect == "deny"
            for rule in observation.effective_rules
        )
        if not has_candidate_allow or has_candidate_deny:
            raise CopilotAdapterError(
                "effective reviewer policy does not authorize candidate read"
            )
        if observation.saved_trust_paths and observation.trust_effects_confined is not True:
            raise CopilotAdapterError("saved Copilot trust effects are not confined")
        allowed_trust = set(requirements.allowed_saved_trust_paths)
        if not set(observation.saved_trust_paths).issubset(allowed_trust):
            raise CopilotAdapterError("saved Copilot trust exceeds the policy request")

    @staticmethod
    def _validate_provenance(
        operation: CopilotOperation,
        provenance: CopilotReviewProvenance,
    ) -> None:
        """Require attempt provenance to match every prepared review pin."""
        identity = provenance.identity
        if identity.role != "reviewer":
            raise CopilotAdapterError("review provenance role differs from reviewer")
        if provenance.action != operation.action:
            raise CopilotAdapterError("review provenance action differs from operation")
        if (identity.run_id, identity.attempt_id, identity.stream_id) != (
            operation.run_id,
            operation.attempt_id,
            operation.stream_id,
        ):
            raise CopilotAdapterError("review provenance attempt or stream differs")
        if operation.action == "resume" and identity.session_id != operation.session_id:
            raise CopilotAdapterError("review provenance session differs from exact resume")
        if (operation.action == "initial"
                and provenance.session_evidence_reference is not None):
            raise CopilotAdapterError(
                "initial review provenance cannot claim prior session history"
            )
        if (operation.action == "resume"
                and provenance.session_evidence_reference
                != operation.session_evidence_reference):
            raise CopilotAdapterError(
                "review provenance session history differs from exact resume"
            )
        if (provenance.scope, provenance.candidate_scope_id,
                provenance.candidate_digest, provenance.profile_id,
                provenance.profile_version, provenance.account_reference,
                provenance.workspace_path, provenance.worktree,
                provenance.configuration_identity,
                provenance.effective_configuration_fingerprint,
                provenance.policy, provenance.policy_fingerprint,
                provenance.policy_requirements,
                provenance.attestation_reference, provenance.policy_reference,
                provenance.source) != (
            operation.scope,
            operation.candidate_scope_id,
            operation.candidate_digest,
            operation.profile_id,
            operation.profile_version,
            operation.account_reference,
            operation.workspace_path,
            operation.worktree,
            operation.configuration_identity,
            operation.effective_configuration_fingerprint,
            operation.policy,
            operation.policy_fingerprint,
            operation.policy_requirements,
            operation.attestation_reference,
            operation.policy_reference,
            operation.evidence_source,
        ):
            raise CopilotAdapterError(
                "review provenance does not match prepared policy or candidate"
            )

    @staticmethod
    def _validate_resume_provenance(
        *,
        session_provenance: CopilotSessionProvenance,
        operation: CopilotOperation,
        session_id: str,
        session_evidence: SessionEvidence,
    ) -> None:
        """Match prior session metadata to this candidate and current preflight."""
        prior_review = session_provenance.prior_review
        if prior_review.identity.session_id != session_id:
            raise CopilotAdapterError("saved provenance session ID differs exactly")
        if session_evidence.native_session_id != session_id:
            raise CopilotAdapterError("session history ID differs exactly")
        if (prior_review.action == "initial"
                and prior_review.session_evidence_reference is not None):
            raise CopilotAdapterError(
                "initial prior review cannot claim previous session history"
            )
        if (prior_review.action == "resume"
                and prior_review.session_evidence_reference
                != session_provenance.session_evidence_reference):
            raise CopilotAdapterError(
                "prior review history differs from the exact session history"
            )
        if (prior_review.scope != operation.scope
                or prior_review.candidate_scope_id != operation.candidate_scope_id
                or prior_review.candidate_digest != operation.candidate_digest
                or prior_review.profile_id != operation.profile_id
                or prior_review.profile_version != operation.profile_version
                or prior_review.account_reference != operation.account_reference
                or prior_review.workspace_path != operation.workspace_path
                or prior_review.worktree != operation.worktree
                or prior_review.configuration_identity
                != operation.configuration_identity
                or prior_review.effective_configuration_fingerprint
                != operation.effective_configuration_fingerprint
                or prior_review.policy != operation.policy
                or prior_review.policy_fingerprint != operation.policy_fingerprint
                or prior_review.policy_requirements
                != operation.policy_requirements
                or session_evidence.evidence_reference
                != session_provenance.session_evidence_reference
                or prior_review.source != operation.evidence_source
                or session_evidence.scope != prior_review.scope
                or session_evidence.source != prior_review.source):
            raise CopilotAdapterError(
                "saved session provenance differs from current candidate or policy"
            )


def _event_payload(event: NormalizedEvent, label: str) -> dict[str, object]:
    """Decode an already validated normalized event object payload."""
    try:
        payload = json.loads(event.payload_json)
    except (TypeError, ValueError, RecursionError):
        raise CopilotAdapterError(f"{label} payload is invalid") from None
    if not isinstance(payload, dict):
        raise CopilotAdapterError(f"{label} payload is invalid")
    return payload
