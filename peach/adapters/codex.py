"""Codex Exec request, phase-policy, and native-event contracts.

The adapter prepares typed operation requests and validates already captured
evidence. It deliberately does not discover, launch, resume, attach to, or
cancel Codex processes. Fixture results exercise contract behavior only; they
do not establish V-01, V-08, POC-07/I-O, isolation, or provider qualification.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, fields
from typing import Literal, Sequence

from .base import (
    MAX_CORRELATED_EVENTS,
    AttemptIdentity,
    CorrelatedAttempt,
    NormalizedEvent,
    PolicyEvidence,
    RuntimeAttestation,
    TerminalEvidence,
    correlate_events_and_terminal,
    validate_attestation,
    validate_policy_evidence,
)
from ..profiles import PolicyBinding, RoleProfile, get_role_profile
from ..sessions import (
    HandoverPacket,
    HandoverReceipt,
    PhaseAuthorization,
    SessionContractError,
    SessionEvidence,
    SessionPhase,
    SessionScope,
    validate_native_session_id,
    verify_handover_receipt,
)

CodexAction = Literal["fresh", "resume"]
CODEX_ADAPTER_PROTOCOL_VERSION = "1"
CODEX_HANDOVER_POLICY = PolicyBinding(
    policy_id="codex-handover-read-only",
    version=1,
    permission_scope="handover-packet-read-only",
)


class CodexAdapterError(ValueError):
    """A Codex request or its observed session evidence is invalid."""


@dataclass(frozen=True)
class CodexPhaseEvidence:
    """Observed effective policy/configuration for one exact Codex phase."""

    phase: SessionPhase
    profile_id: str
    profile_version: int
    scope: SessionScope
    policy: PolicyBinding
    effective_configuration_fingerprint: str
    isolation_mode: str
    verified: bool
    source: Literal["fixture", "runtime"]
    evidence_reference: str

    def __post_init__(self) -> None:
        """Reject malformed phase observations before policy comparison."""
        if self.phase not in ("implementation", "fix", "handover"):
            raise CodexAdapterError("unknown Codex phase")
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise CodexAdapterError("phase profile ID is required")
        if type(self.profile_version) is not int or self.profile_version < 1:
            raise CodexAdapterError("phase profile version is invalid")
        if not isinstance(self.scope, SessionScope):
            raise CodexAdapterError("phase evidence scope is required")
        if not isinstance(self.policy, PolicyBinding):
            raise CodexAdapterError("phase effective policy is required")
        for label, value in (
            ("phase profile ID", self.profile_id),
            ("phase configuration fingerprint",
             self.effective_configuration_fingerprint),
            ("phase isolation mode", self.isolation_mode),
            ("phase evidence reference", self.evidence_reference),
        ):
            if not isinstance(value, str) or not value.strip():
                raise CodexAdapterError(f"{label} is required")
            try:
                encoded = value.encode("utf-8", errors="strict")
            except UnicodeEncodeError:
                raise CodexAdapterError(f"{label} is not valid UTF-8") from None
            if len(encoded) > 1024:
                raise CodexAdapterError(f"{label} exceeds its size limit")
        if type(self.verified) is not bool:
            raise CodexAdapterError("phase verified marker is invalid")
        if self.source not in ("fixture", "runtime"):
            raise CodexAdapterError("phase evidence source is invalid")


@dataclass(frozen=True)
class CodexOperation:
    """Validated, non-launching request for a Codex fresh or resume turn.

    A fresh operation explicitly creates a new native session. A resume has a
    full, verified ID and never falls back to creation. ``launch_eligible`` is
    permanently false in this slice because no production launcher or
    provider qualification is installed.
    """

    action: CodexAction
    phase: SessionPhase
    session_id: str | None
    scope: SessionScope
    profile_id: str
    profile_version: int
    requested_provider: str
    effective_provider: str
    requested_model: str
    effective_model: str
    requested_effort: str
    effective_effort: str
    effective_policy: PolicyBinding
    effective_configuration_fingerprint: str
    isolation_mode: str
    evidence_source: Literal["fixture", "runtime"]
    evidence_references: tuple[str, ...]
    handover_id: str | None = None
    handover_digest: str | None = None
    candidate_digest: str | None = None

    def __post_init__(self) -> None:
        """Keep public operation values internally consistent and bounded."""
        if self.action not in ("fresh", "resume"):
            raise CodexAdapterError("unknown Codex operation action")
        if self.phase not in ("implementation", "fix", "handover"):
            raise CodexAdapterError("unknown Codex operation phase")
        if not isinstance(self.scope, SessionScope):
            raise CodexAdapterError("Codex operation scope is required")
        if (self.scope.profile_id, self.scope.profile_version) != (
            self.profile_id,
            self.profile_version,
        ):
            raise CodexAdapterError("Codex operation profile scope is inconsistent")
        if self.action == "fresh" and self.session_id is not None:
            raise CodexAdapterError("fresh Codex operation cannot reuse a session ID")
        if self.action == "fresh" and self.phase == "fix":
            raise CodexAdapterError("Codex fix phase must resume its existing session")
        if self.action == "resume":
            try:
                validate_native_session_id(self.session_id)
            except SessionContractError as exc:
                raise CodexAdapterError(str(exc)) from None
        for label, value in (
            ("profile ID", self.profile_id),
            ("requested provider", self.requested_provider),
            ("effective provider", self.effective_provider),
            ("requested model", self.requested_model),
            ("effective model", self.effective_model),
            ("requested effort", self.requested_effort),
            ("effective effort", self.effective_effort),
            ("effective configuration fingerprint",
             self.effective_configuration_fingerprint),
            ("isolation mode", self.isolation_mode),
        ):
            if not isinstance(value, str) or not value.strip():
                raise CodexAdapterError(f"Codex operation {label} is required")
        if type(self.profile_version) is not int or self.profile_version < 1:
            raise CodexAdapterError("Codex operation profile version is invalid")
        if (self.requested_provider, self.requested_model, self.requested_effort) != (
            self.effective_provider,
            self.effective_model,
            self.effective_effort,
        ):
            raise CodexAdapterError(
                "Codex operation requested and effective values must match"
            )
        if not isinstance(self.effective_policy, PolicyBinding):
            raise CodexAdapterError("Codex operation effective policy is required")
        if self.phase == "handover":
            if self.effective_policy != CODEX_HANDOVER_POLICY:
                raise CodexAdapterError("Codex handover policy is not read-scoped")
            if self.isolation_mode != "read-only":
                raise CodexAdapterError("Codex handover operation must be read-only")
        elif (
            self.effective_policy.policy_id != self.scope.policy_id
            or self.effective_policy.version != self.scope.policy_version
            or self.effective_policy.permission_scope != self.scope.permission_scope
        ):
            raise CodexAdapterError("Codex operation policy scope is inconsistent")
        if self.evidence_source not in ("fixture", "runtime"):
            raise CodexAdapterError("Codex operation evidence source is invalid")
        expected_reference_count = (
            4 + (self.action == "resume") + 2 * (self.phase == "handover")
        )
        if (not isinstance(self.evidence_references, tuple)
                or len(self.evidence_references) != expected_reference_count):
            raise CodexAdapterError("Codex operation evidence references are incomplete")
        for reference in self.evidence_references:
            if not isinstance(reference, str) or not reference.strip():
                raise CodexAdapterError("Codex operation evidence reference is missing")
            try:
                encoded = reference.encode("utf-8", errors="strict")
            except UnicodeEncodeError:
                raise CodexAdapterError(
                    "Codex operation evidence reference is invalid UTF-8"
                ) from None
            if len(encoded) > 1024:
                raise CodexAdapterError(
                    "Codex operation evidence reference exceeds its size limit"
                )
        has_handover = self.phase == "handover"
        handover_values = (
            self.handover_id,
            self.handover_digest,
            self.candidate_digest,
        )
        if has_handover != all(value is not None for value in handover_values):
            raise CodexAdapterError("Codex operation handover binding is incomplete")
        if not has_handover and any(value is not None for value in handover_values):
            raise CodexAdapterError("Codex operation has an unexpected handover binding")
        if has_handover:
            try:
                validate_native_session_id(self.handover_id)
            except SessionContractError:
                raise CodexAdapterError("Codex handover ID is invalid") from None
            for value in (self.handover_digest, self.candidate_digest):
                if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
                    raise CodexAdapterError("Codex handover digest is invalid")

    @property
    def creates_new_session(self) -> bool:
        """Return whether this operation explicitly requests a new session."""
        return self.action == "fresh"

    @property
    def create_on_resume_miss(self) -> Literal[False]:
        """Prohibit silent creation if an exact resume lookup misses."""
        return False

    @property
    def launch_eligible(self) -> Literal[False]:
        """Expose the fixed disabled state of the production launch path."""
        return False

    @property
    def qualification_status(self) -> Literal["not_evaluated"]:
        """Keep fixture correlation and request validation non-qualifying."""
        return "not_evaluated"


class CodexAdapter:
    """Prepare exact Codex requests and validate their captured event records.

    All operations require complete profile, runtime, phase, and policy
    evidence. The configured IP-05A Codex target is intentionally
    ``declared_unqualified`` and lacks some mandatory pins, so production
    requests fail closed until an authorized configuration/qualification
    decision supplies them.
    """

    def prepare_fresh(
        self,
        *,
        profile: RoleProfile,
        scope: SessionScope,
        phase: Literal["implementation", "handover"],
        attestation: RuntimeAttestation,
        policy_evidence: PolicyEvidence,
        phase_authorization: PhaseAuthorization,
        phase_evidence: CodexPhaseEvidence,
        handover_packet: HandoverPacket | None = None,
        handover_source_evidence: SessionEvidence | None = None,
        handover_receipt: HandoverReceipt | None = None,
    ) -> CodexOperation:
        """Prepare a new Codex session with no existing ID or implicit resume.

        ``handover`` is a read-only receiving phase and requires a packet
        addressed to this exact scope plus verified evidence for the packet's
        source session. The method only returns a typed request; it does not
        invoke Codex or create the session.
        """
        if phase not in ("implementation", "handover"):
            raise CodexAdapterError("fresh Codex phase is not permitted")
        if phase == "handover":
            self._validate_handover_packet(
                handover_packet,
                scope,
                handover_source_evidence,
                handover_receipt,
            )
        elif (handover_packet is not None
              or handover_source_evidence is not None
              or handover_receipt is not None):
            raise CodexAdapterError("handover packet supplied to another phase")
        return self._prepare(
            action="fresh",
            phase=phase,
            profile=profile,
            scope=scope,
            attestation=attestation,
            policy_evidence=policy_evidence,
            phase_authorization=phase_authorization,
            phase_evidence=phase_evidence,
            handover_packet=handover_packet,
            handover_receipt=handover_receipt,
            handover_source_evidence=handover_source_evidence,
        )

    def prepare_resume(
        self,
        *,
        profile: RoleProfile,
        scope: SessionScope,
        phase: SessionPhase,
        requested_session_id: str,
        session_evidence: SessionEvidence | None,
        attestation: RuntimeAttestation,
        policy_evidence: PolicyEvidence,
        phase_authorization: PhaseAuthorization,
        phase_evidence: CodexPhaseEvidence,
        handover_packet: HandoverPacket | None = None,
        handover_source_evidence: SessionEvidence | None = None,
        handover_receipt: HandoverReceipt | None = None,
    ) -> CodexOperation:
        """Prepare an exact resume only after the full ID and scope verify.

        A missing ID, absent history record, creation-on-miss interface, or
        any account/store/host/workspace/profile/checkpoint/revision/policy
        mismatch is a hard error. The adapter never turns a failed resume into
        a fresh call.
        """
        if phase not in ("implementation", "fix", "handover"):
            raise CodexAdapterError("unknown Codex resume phase")
        try:
            full_session_id = validate_native_session_id(requested_session_id)
        except SessionContractError as exc:
            raise CodexAdapterError(str(exc)) from None
        if session_evidence is None:
            raise CodexAdapterError("native session history evidence is missing")
        if not isinstance(session_evidence, SessionEvidence):
            raise CodexAdapterError("native session history evidence is invalid")
        try:
            session_evidence.require_exact(full_session_id, scope)
        except SessionContractError as exc:
            raise CodexAdapterError(str(exc)) from None
        if phase == "handover":
            self._validate_handover_packet(
                handover_packet,
                scope,
                handover_source_evidence,
                handover_receipt,
            )
        elif (handover_packet is not None
              or handover_source_evidence is not None
              or handover_receipt is not None):
            raise CodexAdapterError("handover packet supplied to another phase")
        operation = self._prepare(
            action="resume",
            session_id=full_session_id,
            session_evidence_reference=session_evidence.evidence_reference,
            phase=phase,
            profile=profile,
            scope=scope,
            attestation=attestation,
            policy_evidence=policy_evidence,
            phase_authorization=phase_authorization,
            phase_evidence=phase_evidence,
            handover_packet=handover_packet,
            handover_receipt=handover_receipt,
            handover_source_evidence=handover_source_evidence,
        )
        if session_evidence.source != operation.evidence_source:
            raise CodexAdapterError("Codex session evidence source is inconsistent")
        return operation

    def prepare_handover(
        self,
        *,
        profile: RoleProfile,
        scope: SessionScope,
        handover_packet: HandoverPacket,
        attestation: RuntimeAttestation,
        policy_evidence: PolicyEvidence,
        phase_authorization: PhaseAuthorization,
        phase_evidence: CodexPhaseEvidence,
        handover_source_evidence: SessionEvidence,
        handover_receipt: HandoverReceipt,
        requested_session_id: str | None = None,
        session_evidence: SessionEvidence | None = None,
    ) -> CodexOperation:
        """Prepare a read-only handover turn, fresh or exact-resumed.

        Resume evidence must be supplied as a pair. The packet's source must
        match a verified source-session record, and preparation requires a
        receiver receipt bound to the exact packet, candidate, and scope. A
        handover policy cannot be substituted into implementation/fix phases.
        """
        if (requested_session_id is None) != (session_evidence is None):
            raise CodexAdapterError(
                "handover resume requires both exact ID and session evidence"
            )
        if requested_session_id is None:
            return self.prepare_fresh(
                profile=profile,
                scope=scope,
                phase="handover",
                attestation=attestation,
                policy_evidence=policy_evidence,
                phase_authorization=phase_authorization,
                phase_evidence=phase_evidence,
                handover_packet=handover_packet,
                handover_source_evidence=handover_source_evidence,
                handover_receipt=handover_receipt,
            )
        return self.prepare_resume(
            profile=profile,
            scope=scope,
            phase="handover",
            requested_session_id=requested_session_id,
            session_evidence=session_evidence,
            attestation=attestation,
            policy_evidence=policy_evidence,
            phase_authorization=phase_authorization,
            phase_evidence=phase_evidence,
            handover_packet=handover_packet,
            handover_source_evidence=handover_source_evidence,
            handover_receipt=handover_receipt,
        )

    def verify_result(
        self,
        expected_identity: AttemptIdentity,
        events: Sequence[NormalizedEvent],
        terminal: TerminalEvidence | None,
    ) -> CorrelatedAttempt:
        """Require Codex's native session-start and terminal provenance.

        Events must already have been decoded and normalized by a qualified
        source reader. The native ``thread.started`` record must contain the
        exact full session ID, sequence 1 must identify that session, and the
        independent terminal reference must point to its matching terminal
        event. Generic correlation then checks the contiguous attempt prefix.
        """
        if not isinstance(expected_identity, AttemptIdentity):
            raise CodexAdapterError("expected Codex attempt identity is required")
        if expected_identity.role != "coder":
            raise CodexAdapterError("Codex primary adapter is bound to coder role")
        try:
            validate_native_session_id(expected_identity.session_id)
        except SessionContractError as exc:
            raise CodexAdapterError(str(exc)) from None
        if (not isinstance(events, Sequence) or not events
                or len(events) > MAX_CORRELATED_EVENTS):
            raise CodexAdapterError("Codex native event sequence is missing")
        if any(not isinstance(event, NormalizedEvent) for event in events):
            raise CodexAdapterError("Codex native event has an invalid type")
        starts = [event for event in events if event.kind == "session"]
        if len(starts) != 1 or starts[0].sequence != 1:
            raise CodexAdapterError(
                "Codex result must begin with one native session-start event"
            )
        payload: object = None
        parse_failed = False
        try:
            payload = json.loads(starts[0].payload_json)
        except (TypeError, ValueError, RecursionError):
            parse_failed = True
        if parse_failed or not isinstance(payload, dict):
            raise CodexAdapterError("Codex session-start payload is invalid")
        if starts[0].reconstructed:
            raise CodexAdapterError("Codex session-start event is reconstructed")
        if (payload.get("type") != "thread.started"
                or payload.get("thread_id") != expected_identity.session_id):
            raise CodexAdapterError(
                "Codex native session ID does not match the expected session"
            )
        if terminal is None:
            raise CodexAdapterError("Codex terminal provenance is missing")
        if not isinstance(terminal, TerminalEvidence):
            raise CodexAdapterError("Codex terminal provenance has an invalid type")
        terminal_event = next(
            (event for event in events if event.sequence == terminal.sequence),
            None,
        )
        if terminal_event is None or terminal_event.kind != "terminal":
            raise CodexAdapterError("Codex terminal event is missing")
        if terminal_event.reconstructed:
            raise CodexAdapterError("Codex terminal event is reconstructed")
        if terminal.source_reference != terminal_event.source_reference:
            raise CodexAdapterError(
                "Codex terminal source does not match its native event"
            )
        terminal_payload: object = None
        parse_failed = False
        try:
            terminal_payload = json.loads(terminal_event.payload_json)
        except (TypeError, ValueError, RecursionError):
            parse_failed = True
        if (parse_failed or not isinstance(terminal_payload, dict)
                or terminal_payload.get("type") != {
                    "completed": "turn.completed",
                    "failed": "turn.failed",
                }.get(terminal.status)):
            raise CodexAdapterError("Codex native terminal event is invalid")
        return correlate_events_and_terminal(expected_identity, events, terminal)

    def _prepare(
        self,
        *,
        action: CodexAction,
        phase: SessionPhase,
        profile: RoleProfile,
        scope: SessionScope,
        attestation: RuntimeAttestation,
        policy_evidence: PolicyEvidence,
        phase_authorization: PhaseAuthorization,
        phase_evidence: CodexPhaseEvidence,
        handover_packet: HandoverPacket | None,
        handover_receipt: HandoverReceipt | None,
        session_id: str | None = None,
        session_evidence_reference: str | None = None,
        handover_source_evidence: SessionEvidence | None = None,
    ) -> CodexOperation:
        """Validate all profile, identity, authorization, and phase evidence."""
        self._validate_profile_scope(profile, scope)
        if not isinstance(phase_authorization, PhaseAuthorization):
            raise CodexAdapterError("Codex phase authorization is missing")
        if not isinstance(phase_evidence, CodexPhaseEvidence):
            raise CodexAdapterError("Codex phase runtime evidence is missing")
        validate_attestation(profile, attestation)
        if attestation.source == "runtime":
            registered = get_role_profile("coder")
            for pin_field in fields(registered.pins):
                if getattr(registered.pins, pin_field.name) is None:
                    raise CodexAdapterError(
                        "registered Codex target remains unqualified: "
                        f"{pin_field.name}"
                    )
        if scope.account_reference != attestation.account_reference:
            raise CodexAdapterError("session account does not match attestation")
        if scope.host_identity != attestation.target_host_identity:
            raise CodexAdapterError("session host does not match attestation")
        expected_policy = (
            CODEX_HANDOVER_POLICY if phase == "handover" else profile.policy
        )
        self._validate_effective_policy(profile, expected_policy, policy_evidence)
        expected_configuration = (
            phase_authorization.effective_configuration_fingerprint
        )
        expected_isolation = "read-only" if phase == "handover" else (
            attestation.isolation_mode
        )
        if phase == "handover" and phase_authorization.isolation_mode != "read-only":
            raise CodexAdapterError("Codex handover must be read-only")
        if phase != "handover" and expected_configuration != (
            attestation.effective_configuration_fingerprint
        ):
            raise CodexAdapterError(
                "coding phase configuration is not the pinned configuration"
            )
        try:
            phase_authorization.require_exact(
                phase=phase,
                scope=scope,
                policy=expected_policy,
                effective_configuration_fingerprint=expected_configuration,
                isolation_mode=expected_isolation,
            )
        except SessionContractError as exc:
            raise CodexAdapterError(str(exc)) from None
        self._validate_phase_evidence(
            profile=profile,
            scope=scope,
            phase=phase,
            policy=expected_policy,
            phase_authorization=phase_authorization,
            phase_evidence=phase_evidence,
            attestation=attestation,
            policy_evidence=policy_evidence,
            handover_source_evidence=handover_source_evidence,
        )
        if ((phase == "handover") != (handover_packet is not None)
                or (phase == "handover") != (
                    handover_source_evidence is not None
                )
                or (phase == "handover") != (handover_receipt is not None)):
            raise CodexAdapterError("handover packet and phase do not match")
        if (handover_receipt is not None
                and not isinstance(handover_receipt, HandoverReceipt)):
            raise CodexAdapterError("Codex handover receipt is invalid")
        if (handover_receipt is not None
                and handover_receipt.source != attestation.source):
            raise CodexAdapterError("Codex handover receipt source is inconsistent")
        if action not in ("fresh", "resume"):
            raise CodexAdapterError("unknown Codex operation")
        if (action == "resume") != (session_evidence_reference is not None):
            raise CodexAdapterError("Codex resume evidence reference is incomplete")
        return CodexOperation(
            action=action,
            phase=phase,
            session_id=session_id,
            scope=scope,
            profile_id=profile.profile_id,
            profile_version=profile.version,
            requested_provider=attestation.requested_provider or "",
            effective_provider=attestation.effective_provider or "",
            requested_model=attestation.requested_model or "",
            effective_model=attestation.effective_model or "",
            requested_effort=attestation.requested_effort or "",
            effective_effort=attestation.effective_effort or "",
            effective_policy=expected_policy,
            effective_configuration_fingerprint=(
                phase_evidence.effective_configuration_fingerprint
            ),
            isolation_mode=phase_evidence.isolation_mode,
            evidence_source=attestation.source,
            evidence_references=(
                attestation.evidence_reference,
                policy_evidence.evidence_reference,
                phase_authorization.evidence_reference,
                phase_evidence.evidence_reference,
                *((handover_source_evidence.evidence_reference,)
                  if handover_source_evidence is not None else ()),
                *((handover_receipt.evidence_reference,)
                  if handover_receipt is not None else ()),
                *((session_evidence_reference,)
                  if session_evidence_reference is not None else ()),
            ),
            handover_id=(handover_packet.handover_id
                         if handover_packet is not None else None),
            handover_digest=(handover_packet.digest
                             if handover_packet is not None else None),
            candidate_digest=(handover_packet.candidate_digest
                              if handover_packet is not None else None),
        )

    @staticmethod
    def _validate_profile_scope(
        profile: RoleProfile,
        scope: SessionScope,
    ) -> None:
        """Require the registered Codex target and persisted policy pins.

        Unknown registered pins may be completed by evidence-bearing fixture
        data or a future authorized configuration. Every known target pin,
        profile identity, version, and policy remains fixed to the registry.
        """
        if not isinstance(profile, RoleProfile):
            raise CodexAdapterError("Codex role profile is required")
        registered = get_role_profile("coder")
        if (profile.profile_id, profile.version, profile.role, profile.harness,
                profile.policy) != (
            registered.profile_id,
            registered.version,
            registered.role,
            registered.harness,
            registered.policy,
        ):
            raise CodexAdapterError(
                "Codex profile does not match the registered target"
            )
        for pin_field in fields(registered.pins):
            expected = getattr(registered.pins, pin_field.name)
            if (expected is not None
                    and getattr(profile.pins, pin_field.name) != expected):
                raise CodexAdapterError(
                    "Codex profile target pin does not match: "
                    f"{pin_field.name}"
                )
        if profile.role != "coder" or profile.harness != "codex":
            raise CodexAdapterError("Codex adapter requires the Codex coder profile")
        if profile.pins.interface != "exec":
            raise CodexAdapterError("Codex profile interface is not exec")
        if profile.pins.adapter_protocol_version != CODEX_ADAPTER_PROTOCOL_VERSION:
            raise CodexAdapterError("Codex adapter protocol pin does not match")
        if not isinstance(scope, SessionScope):
            raise CodexAdapterError("Codex session scope is required")
        if (scope.profile_id, scope.profile_version) != (
            profile.profile_id,
            profile.version,
        ):
            raise CodexAdapterError("session profile does not match Codex profile")
        if (scope.policy_id, scope.policy_version, scope.permission_scope) != (
            profile.policy.policy_id,
            profile.policy.version,
            profile.policy.permission_scope,
        ):
            raise CodexAdapterError("session policy pin does not match profile")

    @staticmethod
    def _validate_effective_policy(
        profile: RoleProfile,
        expected_policy: PolicyBinding,
        evidence: PolicyEvidence,
    ) -> None:
        """Require exact observed policy for coding or read-only handover."""
        if expected_policy == profile.policy:
            validate_policy_evidence(profile, evidence)
            return
        if not isinstance(evidence, PolicyEvidence):
            raise CodexAdapterError("Codex phase policy evidence is missing")
        if evidence.source not in ("fixture", "runtime"):
            raise CodexAdapterError("Codex phase policy evidence source is invalid")
        if type(evidence.verified) is not bool or not evidence.verified:
            raise CodexAdapterError("Codex phase policy is not verified")
        if type(evidence.policy_version) is not int or evidence.policy_version < 1:
            raise CodexAdapterError("Codex phase policy version is invalid")
        if (evidence.policy_id, evidence.policy_version,
                evidence.permission_scope) != (
            expected_policy.policy_id,
            expected_policy.version,
            expected_policy.permission_scope,
        ):
            raise CodexAdapterError("Codex phase policy does not match read scope")
        if (not isinstance(evidence.evidence_reference, str)
                or not evidence.evidence_reference.strip()):
            raise CodexAdapterError("Codex phase policy reference is missing")

    @staticmethod
    def _validate_phase_evidence(
        *,
        profile: RoleProfile,
        scope: SessionScope,
        phase: SessionPhase,
        policy: PolicyBinding,
        phase_authorization: PhaseAuthorization,
        phase_evidence: CodexPhaseEvidence,
        attestation: RuntimeAttestation,
        policy_evidence: PolicyEvidence,
        handover_source_evidence: SessionEvidence | None,
    ) -> None:
        """Match observed phase policy/configuration to its exact authority."""
        if not isinstance(phase_evidence, CodexPhaseEvidence):
            raise CodexAdapterError("Codex phase runtime evidence is missing")
        if not phase_evidence.verified:
            raise CodexAdapterError("Codex phase runtime evidence is not verified")
        if (phase_evidence.phase, phase_evidence.profile_id,
                phase_evidence.profile_version, phase_evidence.scope,
                phase_evidence.policy) != (
            phase,
            profile.profile_id,
            profile.version,
            scope,
            policy,
        ):
            raise CodexAdapterError("Codex phase evidence scope or policy mismatch")
        if (phase_evidence.effective_configuration_fingerprint
                != phase_authorization.effective_configuration_fingerprint):
            raise CodexAdapterError(
                "Codex effective phase configuration does not match authorization"
            )
        if phase_evidence.isolation_mode != phase_authorization.isolation_mode:
            raise CodexAdapterError(
                "Codex effective phase isolation does not match authorization"
            )
        sources = {
            attestation.source,
            policy_evidence.source,
            phase_authorization.source,
            phase_evidence.source,
        }
        if handover_source_evidence is not None:
            sources.add(handover_source_evidence.source)
        if len(sources) != 1:
            raise CodexAdapterError("Codex evidence sources are inconsistent")
        if phase == "handover":
            if phase_evidence.isolation_mode != "read-only":
                raise CodexAdapterError("Codex handover must be read-only")
        elif (
            phase_evidence.effective_configuration_fingerprint
            != attestation.effective_configuration_fingerprint
            or phase_evidence.isolation_mode != attestation.isolation_mode
        ):
            raise CodexAdapterError(
                "Codex coding phase differs from pinned runtime configuration"
            )

    @staticmethod
    def _validate_handover_packet(
        packet: HandoverPacket | None,
        expected_scope: SessionScope,
        source_evidence: SessionEvidence | None,
        receipt: HandoverReceipt | None,
    ) -> None:
        """Bind both ends of a handover packet to verified session scopes."""
        if packet is None:
            raise CodexAdapterError("Codex handover packet is missing")
        if not isinstance(packet, HandoverPacket):
            raise CodexAdapterError("Codex handover packet has an invalid type")
        if packet.recipient_scope != expected_scope:
            raise CodexAdapterError("Codex handover recipient scope mismatch")
        if not isinstance(source_evidence, SessionEvidence):
            raise CodexAdapterError(
                "Codex handover source session evidence is missing"
            )
        try:
            source_evidence.require_exact(
                packet.source_session_id,
                packet.source_scope,
            )
        except SessionContractError as exc:
            raise CodexAdapterError(
                f"Codex handover source mismatch: {exc}"
            ) from None
        if not isinstance(receipt, HandoverReceipt):
            raise CodexAdapterError("Codex handover receipt is missing")
        try:
            verify_handover_receipt(packet, receipt, expected_scope)
        except SessionContractError as exc:
            raise CodexAdapterError(
                f"Codex handover receipt invalid: {exc}"
            ) from None
