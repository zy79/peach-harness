"""Exact native-session and handover contracts for adapter boundaries.

This module describes evidence that a controller must obtain before it may
resume a native session or deliver a handover. It does not discover session
history, create sessions, launch processes, or authenticate evidence sources.
Fixture evidence exercises the contract only and is never qualification.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Literal

from .profiles import PolicyBinding

EvidenceSource = Literal["fixture", "runtime"]
SessionPhase = Literal["implementation", "fix", "handover"]
_UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z"
)
MAX_SESSION_ID_BYTES = 64
MAX_SCOPE_VALUE_BYTES = 1024
MAX_HANDOVER_PAYLOAD_BYTES = 1024 * 1024


class SessionContractError(ValueError):
    """A session, phase authorization, or handover contract is invalid."""


def _require_text(value: object, label: str, maximum_bytes: int) -> None:
    """Require bounded, non-empty UTF-8 text without retaining bad input."""
    if not isinstance(value, str) or not value.strip():
        raise SessionContractError(f"{label} is required")
    encoded: bytes | None = None
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        pass
    if encoded is None:
        raise SessionContractError(f"{label} is not valid UTF-8 text")
    if len(encoded) > maximum_bytes:
        raise SessionContractError(f"{label} exceeds its size limit")


def validate_native_session_id(session_id: object) -> str:
    """Validate a complete canonical-shape native UUID without shortening it.

    Codex native session IDs are UUIDs in the pinned Exec protocol. Requiring
    the full 36-character form prevents prefix matching, empty IDs, and
    truncated IDs from entering an exact-resume request. Equality checks stay
    byte-for-byte after this shape check.
    """
    if not isinstance(session_id, str):
        raise SessionContractError("native session ID is required")
    _require_text(session_id, "native session ID", MAX_SESSION_ID_BYTES)
    if _UUID_PATTERN.fullmatch(session_id) is None:
        raise SessionContractError("native session ID must be a complete UUID")
    return session_id


@dataclass(frozen=True)
class SessionScope:
    """Durable identity expected for one saved coder checkpoint.

    ``session_store_identity``, ``workspace_identity``, and ``host_identity``
    are opaque controller-owned identities, not paths supplied by the model.
    ``checkpoint_id`` and ``revision`` pin the exact candidate state against
    which the next turn is authorized.
    """

    account_reference: str
    session_store_identity: str
    workspace_identity: str
    host_identity: str
    profile_id: str
    profile_version: int
    checkpoint_id: str
    revision: str
    policy_id: str
    policy_version: int
    permission_scope: str

    def __post_init__(self) -> None:
        """Reject incomplete identity pins and invalid version numbers."""
        for name in (
            "account_reference",
            "session_store_identity",
            "workspace_identity",
            "host_identity",
            "profile_id",
            "checkpoint_id",
            "revision",
            "policy_id",
            "permission_scope",
        ):
            _require_text(getattr(self, name), name.replace("_", " "),
                          MAX_SCOPE_VALUE_BYTES)
        for name in ("profile_version", "policy_version"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise SessionContractError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class SessionEvidence:
    """Controller observation binding a full native ID to one exact scope.

    ``verified`` and ``source`` are evidence-envelope fields. Their authority
    must be established by the caller; a value constructed from fixture data
    cannot establish native history or product qualification.
    """

    native_session_id: str
    scope: SessionScope
    verified: bool
    source: EvidenceSource
    evidence_reference: str

    def __post_init__(self) -> None:
        """Validate the shape and provenance envelope of this observation."""
        validate_native_session_id(self.native_session_id)
        if not isinstance(self.scope, SessionScope):
            raise SessionContractError("session scope is required")
        if type(self.verified) is not bool:
            raise SessionContractError("session evidence verified marker is invalid")
        if self.source not in ("fixture", "runtime"):
            raise SessionContractError("session evidence source is invalid")
        _require_text(self.evidence_reference, "session evidence reference",
                      MAX_SCOPE_VALUE_BYTES)

    def require_exact(self, requested_id: str, expected_scope: SessionScope) -> None:
        """Require a verified exact ID and full scope match before resume."""
        requested = validate_native_session_id(requested_id)
        if not isinstance(expected_scope, SessionScope):
            raise SessionContractError("expected session scope is required")
        if not self.verified:
            raise SessionContractError("native session identity is not verified")
        if self.native_session_id != requested:
            raise SessionContractError("native session ID does not match exactly")
        if self.scope != expected_scope:
            raise SessionContractError("native session scope does not match exactly")


@dataclass(frozen=True)
class PhaseAuthorization:
    """Explicit authorization for one scoped adapter phase and policy.

    The record is a contract input from the workflow authority. This module
    validates its exact binding but does not authenticate who issued it.
    """

    phase: SessionPhase
    scope: SessionScope
    policy: PolicyBinding
    effective_configuration_fingerprint: str
    isolation_mode: str
    authorized: bool
    source: EvidenceSource
    evidence_reference: str

    def __post_init__(self) -> None:
        """Reject malformed phase authorization records."""
        if self.phase not in ("implementation", "fix", "handover"):
            raise SessionContractError("unknown session phase")
        if not isinstance(self.scope, SessionScope):
            raise SessionContractError("phase authorization scope is required")
        if not isinstance(self.policy, PolicyBinding):
            raise SessionContractError("phase authorization policy is required")
        _require_text(self.effective_configuration_fingerprint,
                      "phase configuration fingerprint", MAX_SCOPE_VALUE_BYTES)
        _require_text(self.isolation_mode, "phase isolation mode",
                      MAX_SCOPE_VALUE_BYTES)
        if type(self.authorized) is not bool:
            raise SessionContractError("phase authorization marker is invalid")
        if self.source not in ("fixture", "runtime"):
            raise SessionContractError("phase authorization source is invalid")
        _require_text(self.evidence_reference, "phase authorization reference",
                      MAX_SCOPE_VALUE_BYTES)

    def require_exact(
        self,
        *,
        phase: SessionPhase,
        scope: SessionScope,
        policy: PolicyBinding,
        effective_configuration_fingerprint: str | None = None,
        isolation_mode: str | None = None,
    ) -> None:
        """Check explicit approval against the requested phase and scope."""
        if not self.authorized:
            raise SessionContractError("adapter phase override is unauthorized")
        if self.phase != phase:
            raise SessionContractError("phase authorization does not match request")
        if self.scope != scope:
            raise SessionContractError("phase authorization scope does not match")
        if self.policy != policy:
            raise SessionContractError("phase authorization policy does not match")
        if (effective_configuration_fingerprint is not None
                and self.effective_configuration_fingerprint
                != effective_configuration_fingerprint):
            raise SessionContractError(
                "phase configuration does not match authorization"
            )
        if isolation_mode is not None and self.isolation_mode != isolation_mode:
            raise SessionContractError("phase isolation does not match authorization")


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate keys while decoding a handover payload."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _reject_json_constant(_value: str) -> None:
    """Reject non-standard JSON values such as NaN and Infinity."""
    raise ValueError("non-standard JSON constant")


@dataclass(frozen=True)
class HandoverPacket:
    """Content-addressed, recipient-scoped context for a read-only handover."""

    handover_id: str
    source_session_id: str
    source_scope: SessionScope
    recipient_scope: SessionScope
    candidate_digest: str
    payload_json: str

    def __post_init__(self) -> None:
        """Validate full IDs, exact digest shape, and bounded JSON content."""
        if not isinstance(self.handover_id, str) or _UUID_PATTERN.fullmatch(
            self.handover_id
        ) is None:
            raise SessionContractError("handover ID must be a complete UUID")
        validate_native_session_id(self.source_session_id)
        if not isinstance(self.source_scope, SessionScope):
            raise SessionContractError("handover source scope is required")
        if not isinstance(self.recipient_scope, SessionScope):
            raise SessionContractError("handover recipient scope is required")
        if (not isinstance(self.candidate_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", self.candidate_digest) is None):
            raise SessionContractError("handover candidate digest is invalid")
        _require_text(self.payload_json, "handover payload", MAX_HANDOVER_PAYLOAD_BYTES)
        payload: object = None
        failed = False
        try:
            payload = json.loads(
                self.payload_json,
                object_pairs_hook=_unique_json_object,
                parse_constant=_reject_json_constant,
            )
        except (TypeError, ValueError, RecursionError):
            failed = True
        if failed:
            raise SessionContractError("handover payload must be strict JSON")
        if not isinstance(payload, dict):
            raise SessionContractError("handover payload must be a JSON object")
        canonical: str | None = None
        failed = False
        try:
            canonical = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        except (TypeError, ValueError, RecursionError):
            failed = True
        if failed or canonical is None:
            raise SessionContractError("handover payload contains invalid values")
        _require_text(canonical, "canonical handover payload",
                      MAX_HANDOVER_PAYLOAD_BYTES)
        object.__setattr__(self, "payload_json", canonical)

    @property
    def digest(self) -> str:
        """Return a stable digest over all handover identity and content pins."""
        body = {
            "handover_id": self.handover_id,
            "source_session_id": self.source_session_id,
            "source_scope": self.source_scope.__dict__,
            "recipient_scope": self.recipient_scope.__dict__,
            "candidate_digest": self.candidate_digest,
            "payload_json": self.payload_json,
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class HandoverReceipt:
    """Receiver acknowledgment for an exact handover and candidate."""

    handover_id: str
    handover_digest: str
    candidate_digest: str
    recipient_scope: SessionScope
    acknowledged: bool
    source: EvidenceSource
    evidence_reference: str

    def __post_init__(self) -> None:
        """Validate the acknowledgment's bounded identity and digest fields."""
        if not isinstance(self.handover_id, str) or _UUID_PATTERN.fullmatch(
            self.handover_id
        ) is None:
            raise SessionContractError("receipt handover ID must be a complete UUID")
        for label, value in (
            ("handover digest", self.handover_digest),
            ("candidate digest", self.candidate_digest),
        ):
            if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
                raise SessionContractError(f"{label} is invalid")
        if not isinstance(self.recipient_scope, SessionScope):
            raise SessionContractError("receipt recipient scope is required")
        if type(self.acknowledged) is not bool:
            raise SessionContractError("receipt acknowledgment marker is invalid")
        if self.source not in ("fixture", "runtime"):
            raise SessionContractError("receipt source is invalid")
        _require_text(self.evidence_reference, "handover receipt reference",
                      MAX_SCOPE_VALUE_BYTES)


def verify_handover_receipt(
    packet: HandoverPacket,
    receipt: HandoverReceipt | None,
    expected_recipient_scope: SessionScope,
) -> None:
    """Require acknowledgment of the exact read-scoped handover payload.

    This establishes matching receipt fields only. It does not prove that a
    model understood the packet or that a product reader enforced isolation.
    """
    if not isinstance(packet, HandoverPacket):
        raise SessionContractError("handover packet is required")
    if not isinstance(expected_recipient_scope, SessionScope):
        raise SessionContractError("expected handover recipient scope is required")
    if packet.recipient_scope != expected_recipient_scope:
        raise SessionContractError("handover packet recipient scope does not match")
    if receipt is None:
        raise SessionContractError("handover receipt is missing")
    if not isinstance(receipt, HandoverReceipt):
        raise SessionContractError("handover receipt has an invalid type")
    if not receipt.acknowledged:
        raise SessionContractError("handover was not acknowledged")
    if receipt.handover_id != packet.handover_id:
        raise SessionContractError("handover receipt ID does not match")
    if receipt.handover_digest != packet.digest:
        raise SessionContractError("handover receipt digest does not match")
    if receipt.candidate_digest != packet.candidate_digest:
        raise SessionContractError("handover receipt candidate does not match")
    if receipt.recipient_scope != expected_recipient_scope:
        raise SessionContractError("handover receipt scope does not match")
