"""Bind review findings and verdicts to one exact workflow evaluation.

The protocol validates structure and candidate/session identity. A verified
envelope is not proof that a provider produced it or that a reviewer obeyed
its prompt; those authorities and role permissions are established elsewhere.
Fixture envelopes remain explicitly synthetic.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Literal

ReviewVerdict = Literal["PASS", "FAIL"]
ReviewSource = Literal["fixture", "runtime"]
FindingSeverity = Literal["critical", "major", "minor"]
FindingDispositionStatus = Literal["resolved", "dismissed"]

_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_MAX_TEXT_BYTES = 16_384
_MAX_FINDINGS = 512
_VERIFIED_REVIEW_SEAL = object()


class ReviewProtocolError(ValueError):
    """A review envelope is missing, stale, malformed, or contradictory."""


def _require_text(value: object, label: str, *, optional: bool = False) -> None:
    """Require bounded UTF-8 text, with empty text allowed only when optional."""
    if optional and value == "":
        return
    if not isinstance(value, str) or not value.strip():
        raise ReviewProtocolError(f"{label} is required")
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise ReviewProtocolError(f"{label} is not valid UTF-8") from None
    if len(encoded) > _MAX_TEXT_BYTES:
        raise ReviewProtocolError(f"{label} exceeds its size limit")


def _require_digest(value: object, label: str) -> None:
    """Require a lowercase SHA-256 digest string."""
    if not isinstance(value, str) or not _DIGEST_RE.fullmatch(value):
        raise ReviewProtocolError(f"{label} must be a SHA-256 digest")


@dataclass(frozen=True)
class ReviewBinding:
    """Exact plan, candidate, evaluation, attempt, and role-session identity."""

    run_id: str
    step_id: str
    plan_digest: str
    candidate_digest: str
    evaluation_id: str
    attempt_id: str
    coder_session_id: str
    reviewer_session_id: str


@dataclass(frozen=True)
class ReviewExpectation:
    """Trusted caller expectations for one review result."""

    binding: ReviewBinding
    reviewer_profile_id: str
    reviewer_profile_version: int
    prior_finding_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReviewFinding:
    """One actionable finding reported against the bound candidate."""

    finding_id: str
    severity: FindingSeverity
    summary: str
    details: str
    affected_paths: tuple[str, ...] = ()


@dataclass(frozen=True)
class FindingDisposition:
    """Evidence that a finding from an earlier review was resolved or dismissed."""

    finding_id: str
    status: FindingDispositionStatus
    evidence_reference: str
    rationale: str
    reviewer_session_id: str


@dataclass(frozen=True)
class ReviewEnvelope:
    """A review result and its provenance claims for later verification.

    ``source`` identifies whether an observation came from a fixture or a
    runtime recorder. Runtime provenance is still a claim supplied by the
    caller until an independently trusted adapter authority verifies it.
    """

    binding: ReviewBinding
    reviewer_profile_id: str
    reviewer_profile_version: int
    verdict: ReviewVerdict
    findings: tuple[ReviewFinding, ...]
    prior_dispositions: tuple[FindingDisposition, ...]
    source: ReviewSource
    source_reference: str
    received_at: str


_VERIFIED_REVIEW_SEAL = object()


@dataclass(frozen=True, init=False)
class VerifiedReview:
    """Structurally verified review with a digest and explicit evidence class."""

    envelope: ReviewEnvelope
    digest: str
    evidence_kind: Literal["synthetic_fixture", "observed_runtime"]

    def __init__(
        self,
        envelope: ReviewEnvelope,
        digest: str,
        evidence_kind: Literal["synthetic_fixture", "observed_runtime"],
        *,
        _seal: object,
    ) -> None:
        """Create a verified review only through ``verify_review_envelope``."""
        if _seal is not _VERIFIED_REVIEW_SEAL:
            raise TypeError("VerifiedReview is issued by its verifier")
        object.__setattr__(self, "envelope", envelope)
        object.__setattr__(self, "digest", digest)
        object.__setattr__(self, "evidence_kind", evidence_kind)


def _validate_binding(binding: ReviewBinding) -> None:
    """Validate all identity fields and require distinct coder/reviewer sessions."""
    if not isinstance(binding, ReviewBinding):
        raise ReviewProtocolError("Review binding is required")
    for label, value in (
        ("run ID", binding.run_id),
        ("step ID", binding.step_id),
        ("evaluation ID", binding.evaluation_id),
        ("attempt ID", binding.attempt_id),
        ("coder session ID", binding.coder_session_id),
        ("reviewer session ID", binding.reviewer_session_id),
    ):
        _require_text(value, label)
    _require_digest(binding.plan_digest, "Plan digest")
    _require_digest(binding.candidate_digest, "Candidate digest")
    if binding.coder_session_id == binding.reviewer_session_id:
        raise ReviewProtocolError("Coder and reviewer sessions must be independent")


def _canonical_digest(envelope: ReviewEnvelope) -> str:
    """Hash the complete normalized envelope without retaining source text on error."""
    encoded: bytes | None = None
    try:
        payload = json.dumps(
            asdict(envelope),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        encoded = payload.encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        raise ReviewProtocolError("Review envelope cannot be normalized") from None
    if len(encoded) > 8 * 1024 * 1024:
        raise ReviewProtocolError("Review envelope exceeds its size limit")
    return hashlib.sha256(encoded).hexdigest()


def verify_review_envelope(
    envelope: ReviewEnvelope,
    expected: ReviewExpectation,
) -> VerifiedReview:
    """Check exact evaluation binding, finding history, and verdict consistency.

    This validates the caller-supplied observation only. It does not establish
    provider authenticity, reviewer independence beyond distinct session IDs,
    prompt compliance, or hard read-only enforcement.
    """
    if not isinstance(envelope, ReviewEnvelope):
        raise ReviewProtocolError("Review envelope is required")
    if not isinstance(expected, ReviewExpectation):
        raise ReviewProtocolError("Review expectations are required")
    _validate_binding(envelope.binding)
    _validate_binding(expected.binding)
    if envelope.binding != expected.binding:
        raise ReviewProtocolError("Review belongs to another evaluation")
    _require_text(envelope.reviewer_profile_id, "Reviewer profile ID")
    if (envelope.reviewer_profile_id != expected.reviewer_profile_id
            or type(envelope.reviewer_profile_version) is not int
            or envelope.reviewer_profile_version < 1
            or envelope.reviewer_profile_version != expected.reviewer_profile_version):
        raise ReviewProtocolError("Review profile differs from the expected profile")
    _require_text(envelope.source_reference, "Review source reference")
    _require_text(envelope.received_at, "Review timestamp")
    if envelope.source not in ("fixture", "runtime"):
        raise ReviewProtocolError("Unknown review evidence source")
    if envelope.verdict not in ("PASS", "FAIL"):
        raise ReviewProtocolError("Review verdict must be PASS or FAIL")
    if not isinstance(envelope.findings, tuple) or len(envelope.findings) > _MAX_FINDINGS:
        raise ReviewProtocolError("Review findings are malformed or exceed their limit")
    finding_ids: set[str] = set()
    for finding in envelope.findings:
        if not isinstance(finding, ReviewFinding):
            raise ReviewProtocolError("Review contains an invalid finding")
        _require_text(finding.finding_id, "Finding ID")
        _require_text(finding.summary, "Finding summary")
        _require_text(finding.details, "Finding details")
        if finding.finding_id in finding_ids:
            raise ReviewProtocolError("Review contains duplicate finding IDs")
        finding_ids.add(finding.finding_id)
        if finding.severity not in ("critical", "major", "minor"):
            raise ReviewProtocolError("Finding severity is invalid")
        if (not isinstance(finding.affected_paths, tuple)
                or any(not isinstance(path, str) or not path for path in finding.affected_paths)):
            raise ReviewProtocolError("Finding paths are malformed")
    if envelope.verdict == "PASS" and envelope.findings:
        raise ReviewProtocolError("PASS cannot contain active findings")
    if envelope.verdict == "FAIL" and not envelope.findings:
        raise ReviewProtocolError("FAIL must contain at least one finding")

    prior_ids = expected.prior_finding_ids
    if (not isinstance(prior_ids, tuple)
            or any(not isinstance(value, str) or not value for value in prior_ids)
            or len(set(prior_ids)) != len(prior_ids)):
        raise ReviewProtocolError("Expected prior finding IDs are malformed")
    dispositions = envelope.prior_dispositions
    if not isinstance(dispositions, tuple):
        raise ReviewProtocolError("Prior finding dispositions are malformed")
    disposition_ids: set[str] = set()
    dismissed_sessions: set[str] = set()
    for disposition in dispositions:
        if not isinstance(disposition, FindingDisposition):
            raise ReviewProtocolError("Prior finding disposition is invalid")
        _require_text(disposition.finding_id, "Disposition finding ID")
        _require_text(disposition.evidence_reference, "Disposition evidence")
        _require_text(disposition.rationale, "Disposition rationale")
        _require_text(disposition.reviewer_session_id, "Disposition reviewer session")
        if disposition.finding_id in disposition_ids:
            raise ReviewProtocolError("Prior finding disposition is duplicated")
        disposition_ids.add(disposition.finding_id)
        if disposition.status not in ("resolved", "dismissed"):
            raise ReviewProtocolError("Prior finding disposition is not final")
        if disposition.finding_id not in prior_ids:
            raise ReviewProtocolError("Disposition references an unknown prior finding")
        if disposition.status == "dismissed":
            if disposition.reviewer_session_id == envelope.binding.coder_session_id:
                raise ReviewProtocolError("A coder cannot dismiss a review finding")
            dismissed_sessions.add(disposition.reviewer_session_id)
    if disposition_ids != set(prior_ids):
        raise ReviewProtocolError("Every prior finding needs a disposition")
    if envelope.binding.reviewer_session_id in dismissed_sessions:
        raise ReviewProtocolError("Dismissed findings require a fresh clean review session")

    digest = _canonical_digest(envelope)
    evidence_kind = (
        "synthetic_fixture" if envelope.source == "fixture" else "observed_runtime"
    )
    return VerifiedReview(
        envelope,
        digest,
        evidence_kind,
        _seal=_VERIFIED_REVIEW_SEAL,
    )
