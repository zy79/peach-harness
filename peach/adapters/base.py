"""Provider-neutral adapter evidence and correlation contracts.

This module validates evidence envelopes and fixture event correlation only.
It does not discover, launch, resume, reattach, or cancel provider processes,
and successful contract validation does not qualify a profile or product path.
Identity correlation checks equality against a caller-supplied expected
identity; authenticating that identity's authority is outside this slice.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from peach.profiles import AttestationPins, RoleProfile

EvidenceSource = Literal["fixture", "runtime"]
EventKind = Literal["session", "tool", "human_request", "terminal"]
TerminalStatus = Literal["completed", "failed", "cancelled", "uncertain"]

_PIN_OBSERVATION_FIELDS = (
    "executable",
    "executable_identity",
    "executable_version",
    "interface",
    ("requested_provider", "effective_provider"),
    ("requested_model", "effective_model"),
    ("requested_effort", "effective_effort"),
    "account_reference",
    "billing_class",
    "target_host_identity",
    "effective_configuration_fingerprint",
    "isolation_mode",
    "adapter_protocol_version",
)
_ATTESTATION_FIELDS = tuple(
    field_name
    for entry in _PIN_OBSERVATION_FIELDS
    for field_name in (entry if isinstance(entry, tuple) else (entry,))
)
_EVENT_KINDS = frozenset(("session", "tool", "human_request", "terminal"))
_TERMINAL_STATUSES = frozenset(("completed", "failed", "cancelled", "uncertain"))
MAX_EVENT_PAYLOAD_BYTES = 64 * 1024
MAX_CORRELATED_EVENTS = 4096
MAX_CORRELATED_PAYLOAD_BYTES = 8 * 1024 * 1024
MAX_IDENTITY_COMPONENT_BYTES = 512
MAX_EVIDENCE_REFERENCE_BYTES = 1024
MAX_ATTESTATION_VALUE_BYTES = 1024


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Build a JSON object while rejecting keys duplicated in source text."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    """Reject non-standard JSON constants such as NaN and Infinity."""
    raise ValueError(f"invalid JSON constant: {value}")


@dataclass(frozen=True)
class AdapterContract:
    """Versioned, provider-neutral requirements for adapter evidence."""

    protocol_version: str
    event_schema_version: int
    mandatory_attestation_fields: tuple[str, ...]
    mandatory_policy_fields: tuple[str, ...]
    event_kinds: tuple[EventKind, ...]
    max_event_payload_bytes: int
    max_correlated_events: int
    max_correlated_payload_bytes: int


BASE_ADAPTER_CONTRACT = AdapterContract(
    protocol_version="1",
    event_schema_version=1,
    mandatory_attestation_fields=_ATTESTATION_FIELDS,
    mandatory_policy_fields=(
        "policy_id",
        "policy_version",
        "permission_scope",
        "verified",
        "source",
        "evidence_reference",
    ),
    event_kinds=("session", "tool", "human_request", "terminal"),
    max_event_payload_bytes=MAX_EVENT_PAYLOAD_BYTES,
    max_correlated_events=MAX_CORRELATED_EVENTS,
    max_correlated_payload_bytes=MAX_CORRELATED_PAYLOAD_BYTES,
)


class AdapterEvidenceError(ValueError):
    """Adapter evidence is missing, inconsistent, or not exactly correlated."""


def _validate_bounded_text(value: object, label: str, maximum_bytes: int) -> None:
    """Require bounded, non-empty UTF-8 text at an evidence boundary."""
    if not isinstance(value, str) or not value.strip():
        raise AdapterEvidenceError(f"{label} is required")
    encoded: bytes | None = None
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        # Do not retain caller text through an encoding exception context.
        pass
    if encoded is None:
        raise AdapterEvidenceError(f"{label} is not valid UTF-8 text")
    if len(encoded) > maximum_bytes:
        raise AdapterEvidenceError(f"{label} exceeds its size limit")


@dataclass(frozen=True)
class RuntimeAttestation:
    """Observed values that must match a profile's mandatory pins.

    The source and reference identify where the observation came from. A
    fixture observation can exercise this contract but cannot qualify a
    provider, account, executable, or product path.
    """

    executable: str | None
    executable_identity: str | None
    executable_version: str | None
    interface: str | None
    requested_provider: str | None
    effective_provider: str | None
    requested_model: str | None
    effective_model: str | None
    requested_effort: str | None
    effective_effort: str | None
    account_reference: str | None
    billing_class: str | None
    target_host_identity: str | None
    effective_configuration_fingerprint: str | None
    isolation_mode: str | None
    adapter_protocol_version: str | None
    source: EvidenceSource
    evidence_reference: str


@dataclass(frozen=True)
class PolicyEvidence:
    """Observed policy identity and effective permission-scope evidence."""

    policy_id: str
    policy_version: int
    permission_scope: str
    verified: bool
    source: EvidenceSource
    evidence_reference: str


@dataclass(frozen=True)
class AttemptIdentity:
    """Exact identity tuple used to correlate one adapter output stream."""

    run_id: str
    attempt_id: str
    role: Literal["coder", "reviewer"]
    session_id: str
    stream_id: str

    def __post_init__(self) -> None:
        """Reject incomplete identities before comparing any evidence."""
        values = (
            self.run_id,
            self.attempt_id,
            self.session_id,
            self.stream_id,
        )
        for field_name, value in zip(
            ("run ID", "attempt ID", "session ID", "stream ID"), values
        ):
            _validate_bounded_text(
                value,
                f"attempt {field_name}",
                MAX_IDENTITY_COMPONENT_BYTES,
            )
        if self.role not in ("coder", "reviewer"):
            raise AdapterEvidenceError("attempt role must be coder or reviewer")


@dataclass(frozen=True)
class NormalizedEvent:
    """One versioned normalized event tied to an exact attempt and sequence."""

    identity: AttemptIdentity
    sequence: int
    kind: EventKind
    payload_json: str
    source_reference: str
    schema_version: int = 1
    reconstructed: bool = False

    def __post_init__(self) -> None:
        """Validate and canonicalize the event's bounded JSON object payload."""
        if not isinstance(self.identity, AttemptIdentity):
            raise AdapterEvidenceError("event attempt identity is required")
        if type(self.sequence) is not int or self.sequence < 1:
            raise AdapterEvidenceError("event sequence must be a positive integer")
        if self.sequence > MAX_CORRELATED_EVENTS:
            raise AdapterEvidenceError("event sequence exceeds its limit")
        if type(self.schema_version) is not int or self.schema_version < 1:
            raise AdapterEvidenceError("event schema version must be positive")
        if not isinstance(self.kind, str) or self.kind not in _EVENT_KINDS:
            raise AdapterEvidenceError("unknown normalized event kind")
        _validate_bounded_text(
            self.source_reference,
            "event source reference",
            MAX_EVIDENCE_REFERENCE_BYTES,
        )
        if type(self.reconstructed) is not bool:
            raise AdapterEvidenceError("reconstructed marker must be boolean")
        _validate_bounded_text(
            self.payload_json,
            "event payload",
            MAX_EVENT_PAYLOAD_BYTES,
        )
        payload: object = None
        parse_failed = False
        try:
            payload = json.loads(
                self.payload_json,
                object_pairs_hook=_unique_json_object,
                parse_constant=_reject_json_constant,
            )
        except (TypeError, ValueError, RecursionError):
            # JSONDecodeError retains the full source document; do not chain it.
            parse_failed = True
        if parse_failed:
            raise AdapterEvidenceError("event payload must be valid JSON")
        if not isinstance(payload, dict):
            raise AdapterEvidenceError("event payload must be a JSON object")
        canonical_payload: str | None = None
        canonicalization_failed = False
        try:
            canonical_payload = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
                sort_keys=True,
            )
        except (TypeError, ValueError, RecursionError):
            canonicalization_failed = True
        if canonicalization_failed or canonical_payload is None:
            raise AdapterEvidenceError("event payload must contain JSON values")
        _validate_bounded_text(
            canonical_payload,
            "canonical event payload",
            MAX_EVENT_PAYLOAD_BYTES,
        )
        object.__setattr__(self, "payload_json", canonical_payload)


@dataclass(frozen=True)
class TerminalEvidence:
    """Independent terminal observation correlated to one normalized event."""

    identity: AttemptIdentity
    sequence: int
    status: TerminalStatus
    source_reference: str

    def __post_init__(self) -> None:
        """Reject malformed terminal identity, sequence, status, or source."""
        if not isinstance(self.identity, AttemptIdentity):
            raise AdapterEvidenceError("terminal attempt identity is required")
        if (
            type(self.sequence) is not int
            or self.sequence < 1
            or self.sequence > MAX_CORRELATED_EVENTS
        ):
            raise AdapterEvidenceError("terminal sequence is outside its allowed range")
        if not isinstance(self.status, str) or self.status not in _TERMINAL_STATUSES:
            raise AdapterEvidenceError("unknown terminal status")
        _validate_bounded_text(
            self.source_reference,
            "terminal source reference",
            MAX_EVIDENCE_REFERENCE_BYTES,
        )


@dataclass(frozen=True)
class CorrelatedAttempt:
    """Validated terminal prefix plus late records retained as audit evidence.

    ``qualification_status`` is intentionally fixed to ``not_evaluated``.
    Correlation is a contract check and cannot produce V-01 or product
    qualification evidence. Its identity is only compared with the identity
    supplied by the caller; this contract does not authenticate that source.
    """

    identity: AttemptIdentity
    events: tuple[NormalizedEvent, ...]
    terminal: TerminalEvidence
    late_events: tuple[NormalizedEvent, ...]

    @property
    def qualification_status(self) -> Literal["not_evaluated"]:
        """Expose a fixed non-qualification state that callers cannot override."""
        return "not_evaluated"


def validate_attestation(
    profile: RoleProfile,
    attestation: RuntimeAttestation | None,
) -> None:
    """Require complete observed attestation matching every mandatory pin.

    An unset mandatory profile pin is itself a failed precondition, except
    ``executable_version``: the observed version is required and retained for
    attempt evidence, while the initial role profiles do not require a fixed
    version string. This keeps a declared target with unknown account or
    isolation details from appearing usable merely because a matching fixture
    was supplied.

    Args:
        profile: The declared role profile whose values must be observed.
        attestation: Runtime or synthetic fixture observation to validate.

    Raises:
        AdapterEvidenceError: If the observation or any expected value is
            absent, malformed, or mismatched.
    """
    if not isinstance(profile, RoleProfile):
        raise AdapterEvidenceError("role profile is required")
    if attestation is None:
        raise AdapterEvidenceError("mandatory runtime attestation is missing")
    if not isinstance(attestation, RuntimeAttestation):
        raise AdapterEvidenceError("runtime attestation has an invalid type")
    if attestation.source not in ("fixture", "runtime"):
        raise AdapterEvidenceError("attestation source is invalid")
    _validate_bounded_text(
        attestation.evidence_reference,
        "attestation evidence reference",
        MAX_EVIDENCE_REFERENCE_BYTES,
    )

    _validate_pins(profile.pins, attestation)


def _validate_pins(
    pins: AttestationPins,
    attestation: RuntimeAttestation,
) -> None:
    """Compare requested pins and every mandatory effective observation."""
    for entry in _PIN_OBSERVATION_FIELDS:
        observed_fields = entry if isinstance(entry, tuple) else (entry,)
        pin_field = observed_fields[0]
        expected = getattr(pins, pin_field)
        if (
            (not isinstance(expected, str) or not expected.strip())
            and pin_field != "executable_version"
        ):
            raise AdapterEvidenceError(
                f"mandatory profile attestation pin is missing: {pin_field}"
            )
        if expected is not None:
            _validate_bounded_text(
                expected,
                f"profile attestation pin {pin_field}",
                MAX_ATTESTATION_VALUE_BYTES,
            )
        for observed_field in observed_fields:
            observed = getattr(attestation, observed_field)
            if not isinstance(observed, str) or not observed.strip():
                raise AdapterEvidenceError(
                    f"runtime attestation is missing: {observed_field}"
                )
            _validate_bounded_text(
                observed,
                f"runtime attestation {observed_field}",
                MAX_ATTESTATION_VALUE_BYTES,
            )
            if expected is not None and observed != expected:
                raise AdapterEvidenceError(
                    "runtime attestation mismatch: "
                    f"{observed_field} (profile pin {pin_field})"
                )


def validate_policy_evidence(
    profile: RoleProfile,
    evidence: PolicyEvidence | None,
) -> None:
    """Require verified evidence for the profile's exact declared policy.

    This checks the policy evidence envelope and its pins. It does not prove
    that a production isolation boundary is effective or qualified.

    Args:
        profile: The role profile containing the expected policy binding.
        evidence: Runtime or synthetic fixture policy evidence.

    Raises:
        AdapterEvidenceError: If evidence is absent, unverified, incomplete,
            or inconsistent with the profile's policy binding.
    """
    if not isinstance(profile, RoleProfile):
        raise AdapterEvidenceError("role profile is required")
    if evidence is None:
        raise AdapterEvidenceError("mandatory policy evidence is missing")
    if not isinstance(evidence, PolicyEvidence):
        raise AdapterEvidenceError("policy evidence has an invalid type")
    if evidence.source not in ("fixture", "runtime"):
        raise AdapterEvidenceError("policy evidence source is invalid")
    if type(evidence.policy_version) is not int or evidence.policy_version < 1:
        raise AdapterEvidenceError("policy evidence version is invalid")
    if type(evidence.verified) is not bool or not evidence.verified:
        raise AdapterEvidenceError("policy evidence is not verified")
    _validate_bounded_text(
        evidence.policy_id,
        "policy evidence ID",
        MAX_ATTESTATION_VALUE_BYTES,
    )
    _validate_bounded_text(
        evidence.permission_scope,
        "policy permission scope",
        MAX_ATTESTATION_VALUE_BYTES,
    )
    _validate_bounded_text(
        evidence.evidence_reference,
        "policy evidence reference",
        MAX_EVIDENCE_REFERENCE_BYTES,
    )
    if evidence.policy_id != profile.policy.policy_id:
        raise AdapterEvidenceError("policy evidence ID does not match profile")
    if evidence.policy_version != profile.policy.version:
        raise AdapterEvidenceError("policy evidence version does not match profile")
    if evidence.permission_scope != profile.policy.permission_scope:
        raise AdapterEvidenceError("policy permission scope does not match profile")


def correlate_events_and_terminal(
    identity: AttemptIdentity,
    events: Sequence[NormalizedEvent],
    terminal: TerminalEvidence | None,
) -> CorrelatedAttempt:
    """Correlate versioned events and terminal evidence to one exact attempt.

    Integrity-identical duplicate sequence records are collapsed. Conflicting
    duplicates, mismatched identities, unknown schemas, gaps before terminal,
    and terminal disagreements fail closed. Events after the matched terminal
    are returned separately as late audit evidence and cannot change its state.

    Args:
        identity: Controller-supplied exact run, attempt, role, session, and
            stream identity expected for this correlation. Its authority must
            be established outside this contract.
        events: Normalized event records in any input order.
        terminal: Independent terminal evidence referencing the terminal
            event's sequence and status.

    Returns:
        The contiguous event prefix through the terminal and any later records
        retained separately as late evidence. Qualification remains unevaluated.

    Raises:
        AdapterEvidenceError: If evidence is absent or cannot be correlated
            exactly and unambiguously.
    """
    if not isinstance(identity, AttemptIdentity):
        raise AdapterEvidenceError("expected attempt identity is required")
    if not isinstance(events, Sequence):
        raise AdapterEvidenceError("normalized events must be a bounded sequence")
    if len(events) > MAX_CORRELATED_EVENTS:
        raise AdapterEvidenceError("normalized event count exceeds its limit")
    if terminal is None:
        raise AdapterEvidenceError("mandatory terminal evidence is missing")
    if not isinstance(terminal, TerminalEvidence):
        raise AdapterEvidenceError("terminal evidence has an invalid type")
    if terminal.identity != identity:
        raise AdapterEvidenceError("terminal identity does not match attempt")

    by_sequence: dict[int, NormalizedEvent] = {}
    payload_bytes = 0
    for event in events:
        if not isinstance(event, NormalizedEvent):
            raise AdapterEvidenceError("normalized event has an invalid type")
        if event.identity != identity:
            raise AdapterEvidenceError("event identity does not match attempt")
        if event.schema_version != BASE_ADAPTER_CONTRACT.event_schema_version:
            raise AdapterEvidenceError("unknown required event schema")
        payload_bytes += len(event.payload_json.encode("utf-8"))
        if payload_bytes > MAX_CORRELATED_PAYLOAD_BYTES:
            raise AdapterEvidenceError("correlated event payload exceeds its limit")
        previous = by_sequence.get(event.sequence)
        if previous is not None and previous != event:
            raise AdapterEvidenceError("conflicting duplicate event sequence")
        by_sequence[event.sequence] = event

    terminal_event = by_sequence.get(terminal.sequence)
    if terminal_event is None:
        raise AdapterEvidenceError("terminal evidence has no matching event")
    if terminal_event.kind != "terminal":
        raise AdapterEvidenceError("terminal evidence points to a non-terminal event")
    terminal_payload: object = None
    terminal_payload_invalid = False
    try:
        terminal_payload = json.loads(terminal_event.payload_json)
    except (TypeError, ValueError, RecursionError):
        terminal_payload_invalid = True
    if terminal_payload_invalid or not isinstance(terminal_payload, dict):
        raise AdapterEvidenceError("terminal event payload is invalid")
    if terminal_payload.get("status") != terminal.status:
        raise AdapterEvidenceError("terminal status disagrees with event")

    terminal_prefix = tuple(
        by_sequence[index] for index in range(1, terminal.sequence + 1)
        if index in by_sequence
    )
    if len(terminal_prefix) != terminal.sequence:
        raise AdapterEvidenceError("required event sequence before terminal is incomplete")
    if any(event.kind == "terminal" for event in terminal_prefix[:-1]):
        raise AdapterEvidenceError("attempt contains an earlier terminal event")

    late_events = tuple(
        by_sequence[index]
        for index in sorted(by_sequence)
        if index > terminal.sequence
    )
    return CorrelatedAttempt(
        identity=identity,
        events=terminal_prefix,
        terminal=terminal,
        late_events=late_events,
    )
