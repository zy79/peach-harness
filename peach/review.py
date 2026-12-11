"""Validate and retain independent review results for exact evaluations.

The protocol binds findings, verdicts, dispositions, and review lineage to an
evaluation. Persisted review records are immutable, content-addressed artifacts.
Verification establishes structural consistency only; it does not prove that a
provider produced the observation or that a reviewer obeyed its prompt or
access boundary. Fixture envelopes remain explicitly synthetic.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Literal

from .artifacts import (
    ArtifactIntegrityError,
    ArtifactStore,
    InvalidRunEndTimeError,
    RawEvidenceMismatchError,
    RawLogCleanupError,
    RawLogExpiredError,
    RawLogRegistryError,
    RawLogUnavailableError,
    RunLifecycleConflictError,
)
from .plan import (
    PlanReconciliationRequired,
    load_confirmed_plan,
    load_confirmed_plan_record,
)

ReviewVerdict = Literal["PASS", "FAIL"]
ReviewSource = Literal["fixture", "runtime"]
FindingSeverity = Literal["critical", "major", "minor"]
FindingDispositionStatus = Literal["resolved", "open", "dismissed"]

_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_REVIEW_FORMAT = "peach-review-envelope-1"
_DISPOSITION_EVIDENCE_FORMAT = "peach-finding-disposition-evidence-1"
_MAX_TEXT_BYTES = 16_384
_MAX_FINDINGS = 512
_MAX_REVIEW_HISTORY = 256
_MAX_REVIEW_BYTES = 8 * 1024 * 1024
_VERIFIED_REVIEW_SEAL = object()
_ARTIFACT_STORE_ERRORS = (
    ArtifactIntegrityError,
    InvalidRunEndTimeError,
    OSError,
    RawEvidenceMismatchError,
    RawLogCleanupError,
    RawLogExpiredError,
    RawLogRegistryError,
    RawLogUnavailableError,
    RunLifecycleConflictError,
)


class ReviewProtocolError(ValueError):
    """A review envelope or its retained history is stale or malformed."""


def _require_text(value: object, label: str) -> None:
    """Require nonempty, bounded UTF-8 text without NUL characters."""
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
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


def _validate_utc_timestamp(value: object) -> None:
    """Require canonical UTC ISO-8601 spelling with an explicit offset."""
    _require_text(value, "Review timestamp")
    assert isinstance(value, str)
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        raise ReviewProtocolError("Review timestamp is invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReviewProtocolError("Review timestamp must include a UTC offset")
    canonical = parsed.astimezone(timezone.utc).isoformat()
    if value != canonical:
        raise ReviewProtocolError(
            "Review timestamp must use canonical UTC ISO-8601 spelling"
        )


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
    """Trusted caller expectations for one review result and its lineage."""

    binding: ReviewBinding
    reviewer_profile_id: str
    reviewer_profile_version: int
    prior_finding_ids: tuple[str, ...] = ()
    prior_review_digests: tuple[str, ...] = ()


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
    """Independent verification of a prior finding's current disposition."""

    finding_id: str
    status: FindingDispositionStatus
    evidence_reference: str
    rationale: str
    reviewer_session_id: str


@dataclass(frozen=True)
class FindingDispositionEvidence:
    """Structured, content-addressed evidence for one finding disposition.

    ``binding`` identifies the exact review attempt that resolved or confirmed
    an open finding. A dismissal instead uses a fresh dispute-review binding
    for the original finding's candidate and evaluation. ``origin_review_digest``
    preserves the exact review that first introduced the finding.
    """

    finding_id: str
    status: FindingDispositionStatus
    origin_review_digest: str
    binding: ReviewBinding
    rationale: str
    supporting_evidence_reference: str
    received_at: str


@dataclass(frozen=True)
class ReviewEnvelope:
    """A review result and its provenance claims for later verification.

    ``source`` identifies whether an observation came from a fixture or a
    runtime recorder. Runtime provenance remains a caller-supplied claim until
    a separately trusted adapter authority verifies it. ``prior_review_digests``
    is the ordered, append-only lineage supplied by the trusted caller.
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
    prior_review_digests: tuple[str, ...] = ()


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


def _canonical_bytes(envelope: ReviewEnvelope) -> bytes:
    """Serialize the complete envelope in its one accepted JSON form."""
    try:
        payload = json.dumps(
            {"format": _REVIEW_FORMAT, "envelope": asdict(envelope)},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        raise ReviewProtocolError("Review envelope cannot be normalized") from None
    if len(payload) > _MAX_REVIEW_BYTES:
        raise ReviewProtocolError("Review envelope exceeds its size limit")
    return payload


def _canonical_digest(envelope: ReviewEnvelope) -> str:
    """Hash the complete normalized envelope without retaining source text."""
    return hashlib.sha256(_canonical_bytes(envelope)).hexdigest()


def _validate_disposition_evidence(
    evidence: FindingDispositionEvidence,
) -> None:
    """Validate the typed fields retained for one finding decision."""
    if not isinstance(evidence, FindingDispositionEvidence):
        raise ReviewProtocolError("Finding disposition evidence is malformed")
    _require_text(evidence.finding_id, "Disposition evidence finding ID")
    if evidence.status not in ("resolved", "open", "dismissed"):
        raise ReviewProtocolError("Disposition evidence status is invalid")
    _require_digest(evidence.origin_review_digest, "Origin review reference")
    _validate_binding(evidence.binding)
    _require_text(evidence.rationale, "Disposition evidence rationale")
    _require_digest(
        evidence.supporting_evidence_reference,
        "Supporting disposition evidence reference",
    )
    _validate_utc_timestamp(evidence.received_at)


def _canonical_disposition_evidence_bytes(
    evidence: FindingDispositionEvidence,
) -> bytes:
    """Serialize one disposition evidence record in its canonical form."""
    _validate_disposition_evidence(evidence)
    try:
        payload = json.dumps(
            {
                "format": _DISPOSITION_EVIDENCE_FORMAT,
                "evidence": asdict(evidence),
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError):
        raise ReviewProtocolError(
            "Finding disposition evidence cannot be normalized"
        ) from None
    if len(payload) > _MAX_REVIEW_BYTES:
        raise ReviewProtocolError("Finding disposition evidence exceeds its size limit")
    return payload


def publish_finding_disposition_evidence(
    store: ArtifactStore,
    evidence: FindingDispositionEvidence,
) -> str:
    """Retain structured disposition evidence and return its content digest.

    The referenced supporting bytes must already be retained. This record
    binds those bytes to a finding, its originating review, the disposition,
    and the exact reviewer attempt. It does not prove provider provenance.
    """
    payload = _canonical_disposition_evidence_bytes(evidence)
    try:
        store.verify(
            evidence.supporting_evidence_reference,
            run_id=evidence.binding.run_id,
            attempt_id=evidence.binding.attempt_id,
        )
        digest = store.publish(payload)
    except _ARTIFACT_STORE_ERRORS as error:
        raise ReviewProtocolError(
            "Finding disposition evidence could not be retained"
        ) from error
    return digest


def verify_review_envelope(
    envelope: ReviewEnvelope,
    expected: ReviewExpectation,
) -> VerifiedReview:
    """Check exact evaluation binding, finding history, and verdict consistency.

    This validates the supplied observation's structure and provenance claims.
    It does not establish provider authenticity, reviewer independence beyond
    distinct session IDs, prompt compliance, or hard read-only enforcement.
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
    if (
        envelope.reviewer_profile_id != expected.reviewer_profile_id
        or type(envelope.reviewer_profile_version) is not int
        or envelope.reviewer_profile_version < 1
        or envelope.reviewer_profile_version != expected.reviewer_profile_version
    ):
        raise ReviewProtocolError("Review profile differs from the expected profile")
    _require_text(envelope.source_reference, "Review source reference")
    _validate_utc_timestamp(envelope.received_at)
    if envelope.source not in ("fixture", "runtime"):
        raise ReviewProtocolError("Unknown review evidence source")
    if envelope.verdict not in ("PASS", "FAIL"):
        raise ReviewProtocolError("Review verdict must be PASS or FAIL")
    if (
        not isinstance(envelope.findings, tuple)
        or len(envelope.findings) > _MAX_FINDINGS
    ):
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
        if not isinstance(finding.affected_paths, tuple):
            raise ReviewProtocolError("Finding paths are malformed")
        for path in finding.affected_paths:
            _require_text(path, "Finding path")
    if envelope.verdict == "PASS" and envelope.findings:
        raise ReviewProtocolError("PASS cannot contain active findings")
    if envelope.verdict == "FAIL" and not envelope.findings:
        raise ReviewProtocolError("FAIL must contain at least one finding")

    prior_ids = expected.prior_finding_ids
    if not isinstance(prior_ids, tuple):
        raise ReviewProtocolError("Expected prior finding IDs are malformed")
    for finding_id in prior_ids:
        _require_text(finding_id, "Prior finding ID")
    if len(prior_ids) > _MAX_FINDINGS:
        raise ReviewProtocolError("Prior finding history exceeds its size limit")
    if len(set(prior_ids)) != len(prior_ids):
        raise ReviewProtocolError("Expected prior finding IDs are duplicated")

    expected_history = expected.prior_review_digests
    envelope_history = envelope.prior_review_digests
    if (
        not isinstance(expected_history, tuple)
        or not isinstance(envelope_history, tuple)
        or envelope_history != expected_history
    ):
        raise ReviewProtocolError("Review lineage differs from the expected history")
    for digest in envelope_history:
        _require_digest(digest, "Prior review reference")
    if len(envelope_history) > _MAX_REVIEW_HISTORY:
        raise ReviewProtocolError("Review history exceeds its size limit")
    if len(set(envelope_history)) != len(envelope_history):
        raise ReviewProtocolError("Prior review history contains duplicates")

    dispositions = envelope.prior_dispositions
    if not isinstance(dispositions, tuple):
        raise ReviewProtocolError("Prior finding dispositions are malformed")
    disposition_ids: set[str] = set()
    dismissed_sessions: set[str] = set()
    for disposition in dispositions:
        if not isinstance(disposition, FindingDisposition):
            raise ReviewProtocolError("Prior finding disposition is invalid")
        _require_text(disposition.finding_id, "Disposition finding ID")
        _require_digest(disposition.evidence_reference, "Disposition evidence")
        _require_text(disposition.rationale, "Disposition rationale")
        _require_text(disposition.reviewer_session_id, "Disposition reviewer session")
        if disposition.finding_id in disposition_ids:
            raise ReviewProtocolError("Prior finding disposition is duplicated")
        disposition_ids.add(disposition.finding_id)
        if disposition.status not in ("resolved", "open", "dismissed"):
            raise ReviewProtocolError("Prior finding disposition is invalid")
        if disposition.finding_id not in prior_ids:
            raise ReviewProtocolError("Disposition references an unknown prior finding")
        if disposition.reviewer_session_id == envelope.binding.coder_session_id:
            raise ReviewProtocolError(
                "A coder cannot decide a review finding disposition"
            )
        if disposition.status == "open":
            if disposition.finding_id not in finding_ids:
                raise ReviewProtocolError(
                    "An open prior finding must remain in the current findings"
                )
            if disposition.reviewer_session_id != envelope.binding.reviewer_session_id:
                raise ReviewProtocolError(
                    "An open finding must be confirmed by the current reviewer"
                )
        elif disposition.finding_id in finding_ids:
            raise ReviewProtocolError(
                "Resolved or dismissed prior findings cannot remain active"
            )
        if disposition.status == "dismissed":
            dismissed_sessions.add(disposition.reviewer_session_id)
    if disposition_ids != set(prior_ids):
        raise ReviewProtocolError("Every prior finding needs a disposition")
    if tuple(disposition.finding_id for disposition in dispositions) != prior_ids:
        raise ReviewProtocolError("Prior finding dispositions are out of order")
    if envelope.binding.reviewer_session_id in dismissed_sessions:
        raise ReviewProtocolError(
            "Dismissed findings require a fresh clean review session"
        )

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


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON keys before record validation."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _object(value: object, label: str, keys: set[str]) -> dict[str, object]:
    """Return an object with exactly the expected keys."""
    if not isinstance(value, dict) or set(value) != keys:
        raise ReviewProtocolError(f"Stored {label} has an invalid shape")
    return value


def _array(value: object, label: str) -> tuple[object, ...]:
    """Require an ordered JSON array and expose it immutably."""
    if not isinstance(value, list):
        raise ReviewProtocolError(f"Stored {label} is not an array")
    return tuple(value)


def _decode_disposition_evidence(data: bytes) -> FindingDispositionEvidence:
    """Decode one strict, versioned disposition evidence artifact."""
    if not isinstance(data, bytes) or len(data) > _MAX_REVIEW_BYTES:
        raise ReviewProtocolError(
            "Stored disposition evidence is missing or exceeds its size limit"
        )
    try:
        document = json.loads(data, object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        raise ReviewProtocolError(
            "Stored disposition evidence is not valid JSON"
        ) from None
    wrapper = _object(document, "disposition evidence artifact", {"format", "evidence"})
    if wrapper["format"] != _DISPOSITION_EVIDENCE_FORMAT:
        raise ReviewProtocolError("Stored disposition evidence format is unsupported")
    root = _object(
        wrapper["evidence"],
        "disposition evidence",
        {
            "finding_id",
            "status",
            "origin_review_digest",
            "binding",
            "rationale",
            "supporting_evidence_reference",
            "received_at",
        },
    )
    binding_keys = {
        "run_id",
        "step_id",
        "plan_digest",
        "candidate_digest",
        "evaluation_id",
        "attempt_id",
        "coder_session_id",
        "reviewer_session_id",
    }
    try:
        evidence = FindingDispositionEvidence(
            finding_id=root["finding_id"],
            status=root["status"],
            origin_review_digest=root["origin_review_digest"],
            binding=ReviewBinding(**_object(root["binding"], "binding", binding_keys)),
            rationale=root["rationale"],
            supporting_evidence_reference=root["supporting_evidence_reference"],
            received_at=root["received_at"],
        )
    except TypeError:
        raise ReviewProtocolError(
            "Stored disposition evidence has invalid field types"
        ) from None
    _validate_disposition_evidence(evidence)
    if _canonical_disposition_evidence_bytes(evidence) != data:
        raise ReviewProtocolError("Stored disposition evidence is not canonical")
    return evidence


def _decode_envelope(data: bytes) -> ReviewEnvelope:
    """Parse one strict persisted envelope, rejecting unknown or duplicate keys."""
    if not isinstance(data, bytes) or len(data) > _MAX_REVIEW_BYTES:
        raise ReviewProtocolError("Stored review is missing or exceeds its size limit")
    try:
        document = json.loads(data, object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        raise ReviewProtocolError("Stored review is not valid JSON") from None
    wrapper = _object(document, "review artifact", {"format", "envelope"})
    if wrapper["format"] != _REVIEW_FORMAT:
        raise ReviewProtocolError("Stored review format is unsupported")
    root_keys = {
        "binding",
        "reviewer_profile_id",
        "reviewer_profile_version",
        "verdict",
        "findings",
        "prior_dispositions",
        "source",
        "source_reference",
        "received_at",
        "prior_review_digests",
    }
    root = _object(wrapper["envelope"], "review", root_keys)
    binding_keys = {
        "run_id",
        "step_id",
        "plan_digest",
        "candidate_digest",
        "evaluation_id",
        "attempt_id",
        "coder_session_id",
        "reviewer_session_id",
    }
    binding = ReviewBinding(**_object(root["binding"], "binding", binding_keys))

    finding_keys = {"finding_id", "severity", "summary", "details", "affected_paths"}
    findings = []
    for item in _array(root["findings"], "findings"):
        finding = _object(item, "finding", finding_keys)
        findings.append(
            ReviewFinding(
                finding_id=finding["finding_id"],
                severity=finding["severity"],
                summary=finding["summary"],
                details=finding["details"],
                affected_paths=_array(finding["affected_paths"], "affected paths"),
            )
        )

    disposition_keys = {
        "finding_id",
        "status",
        "evidence_reference",
        "rationale",
        "reviewer_session_id",
    }
    dispositions = []
    for item in _array(root["prior_dispositions"], "prior dispositions"):
        disposition = _object(item, "disposition", disposition_keys)
        dispositions.append(FindingDisposition(**disposition))

    return ReviewEnvelope(
        binding=binding,
        reviewer_profile_id=root["reviewer_profile_id"],
        reviewer_profile_version=root["reviewer_profile_version"],
        verdict=root["verdict"],
        findings=tuple(findings),
        prior_dispositions=tuple(dispositions),
        source=root["source"],
        source_reference=root["source_reference"],
        received_at=root["received_at"],
        prior_review_digests=_array(
            root["prior_review_digests"], "prior review history"
        ),
    )


def _read_stored_review(store: ArtifactStore, digest: str) -> ReviewEnvelope:
    """Read a canonical content-addressed envelope from the artifact store."""
    _require_digest(digest, "Review artifact reference")
    try:
        data = store.read(digest)
    except _ARTIFACT_STORE_ERRORS as error:
        raise ReviewProtocolError(
            "Review history artifact is unavailable or corrupt"
        ) from error
    envelope = _decode_envelope(data)
    if _canonical_bytes(envelope) != data or _canonical_digest(envelope) != digest:
        raise ReviewProtocolError(
            "Review artifact is not canonical or has a stale digest"
        )
    return envelope


def _read_disposition_evidence(
    store: ArtifactStore,
    digest: str,
) -> FindingDispositionEvidence:
    """Read and validate one canonical, content-addressed disposition record."""
    _require_digest(digest, "Disposition evidence reference")
    try:
        data = store.read(digest)
    except _ARTIFACT_STORE_ERRORS as error:
        raise ReviewProtocolError(
            "Finding disposition evidence is unavailable"
        ) from error
    evidence = _decode_disposition_evidence(data)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ReviewProtocolError("Finding disposition evidence has a stale digest")
    try:
        store.verify(
            evidence.supporting_evidence_reference,
            run_id=evidence.binding.run_id,
            attempt_id=evidence.binding.attempt_id,
        )
    except _ARTIFACT_STORE_ERRORS as error:
        raise ReviewProtocolError(
            "Supporting disposition evidence is unavailable"
        ) from error
    return evidence


def _history_context(
    history: tuple[VerifiedReview, ...],
) -> tuple[
    dict[str, VerifiedReview],
    dict[str, str],
    set[str],
    set[str],
    set[str],
    dict[str, FindingDisposition],
    dict[str, str],
]:
    """Index finding origins, identities, evaluations, and settled decisions."""
    origins: dict[str, VerifiedReview] = {}
    evaluation_candidates: dict[str, str] = {}
    attempts: set[str] = set()
    coder_sessions: set[str] = set()
    reviewer_sessions: set[str] = set()
    dispositions: dict[str, FindingDisposition] = {}
    disposition_evidence: dict[str, str] = {}
    for verified in history:
        envelope = verified.envelope
        binding = envelope.binding
        previous_candidate = evaluation_candidates.setdefault(
            binding.evaluation_id, binding.candidate_digest
        )
        if previous_candidate != binding.candidate_digest:
            raise ReviewProtocolError(
                "Review history reuses an evaluation for another candidate"
            )
        if binding.attempt_id in attempts:
            raise ReviewProtocolError("Review history repeats an attempt")
        if binding.reviewer_session_id in reviewer_sessions:
            raise ReviewProtocolError("Review history reuses a reviewer session")
        if binding.reviewer_session_id in coder_sessions:
            raise ReviewProtocolError(
                "Review history reuses a coder session as reviewer"
            )
        if binding.coder_session_id in reviewer_sessions:
            raise ReviewProtocolError(
                "Review history reuses a reviewer session as coder"
            )
        attempts.add(binding.attempt_id)
        coder_sessions.add(binding.coder_session_id)
        reviewer_sessions.add(binding.reviewer_session_id)
        for finding in envelope.findings:
            origins.setdefault(finding.finding_id, verified)
        for disposition in envelope.prior_dispositions:
            old = dispositions.get(disposition.finding_id)
            if old is not None and old.status in ("resolved", "dismissed"):
                if disposition != old:
                    raise ReviewProtocolError(
                        "A settled finding disposition cannot be changed"
                    )
            dispositions[disposition.finding_id] = disposition
            if disposition.status == "dismissed":
                disposition_evidence.setdefault(
                    disposition.finding_id, disposition.evidence_reference
                )
                if (
                    disposition_evidence[disposition.finding_id]
                    != disposition.evidence_reference
                ):
                    raise ReviewProtocolError(
                        "Dismissal evidence changed after it was recorded"
                    )
    return (
        origins,
        evaluation_candidates,
        attempts,
        coder_sessions,
        reviewer_sessions,
        dispositions,
        disposition_evidence,
    )


def _validate_binding_continuation(
    store: ArtifactStore,
    binding: ReviewBinding,
    history: tuple[VerifiedReview, ...],
) -> None:
    """Require a fresh review attempt and role identities after ``history``."""
    (
        _,
        evaluation_candidates,
        attempts,
        coder_sessions,
        reviewer_sessions,
        _,
        _,
    ) = _history_context(history)
    disposition_sessions = {
        disposition.reviewer_session_id
        for review in history
        for disposition in review.envelope.prior_dispositions
    }
    dispute_attempts: dict[str, ReviewBinding] = {}
    for review in history:
        for disposition in review.envelope.prior_dispositions:
            if disposition.status != "dismissed":
                continue
            evidence = _read_disposition_evidence(store, disposition.evidence_reference)
            previous_binding = dispute_attempts.setdefault(
                evidence.binding.attempt_id,
                evidence.binding,
            )
            if previous_binding != evidence.binding:
                raise ReviewProtocolError(
                    "A dispute attempt is reused with another binding"
                )
    if binding.attempt_id in attempts or binding.attempt_id in dispute_attempts:
        raise ReviewProtocolError("Review attempt is repeated in its history")
    if binding.reviewer_session_id in (
        coder_sessions | reviewer_sessions | disposition_sessions
    ):
        raise ReviewProtocolError("Review requires a fresh reviewer session")
    if binding.coder_session_id in (reviewer_sessions | disposition_sessions):
        raise ReviewProtocolError("A reviewer session cannot be reused as the coder")
    previous_candidate = evaluation_candidates.get(binding.evaluation_id)
    if (
        previous_candidate is not None
        and previous_candidate != binding.candidate_digest
    ):
        raise ReviewProtocolError("Review reuses an evaluation for another candidate")


def _validate_review_continuation(
    store: ArtifactStore,
    envelope: ReviewEnvelope,
    history: tuple[VerifiedReview, ...],
    *,
    allowed_plan_digests: frozenset[str],
) -> None:
    """Bind a new review to unique role identities and its exact history."""
    binding = envelope.binding
    _validate_binding_continuation(store, binding, history)
    (
        origins,
        _,
        attempts,
        coder_sessions,
        reviewer_sessions,
        prior_dispositions,
        dismissal_evidence,
    ) = _history_context(history)
    disposition_sessions = {
        disposition.reviewer_session_id
        for review in history
        for disposition in review.envelope.prior_dispositions
    }
    dispute_attempts: dict[str, ReviewBinding] = {}
    for review in history:
        for historical_disposition in review.envelope.prior_dispositions:
            if historical_disposition.status != "dismissed":
                continue
            evidence = _read_disposition_evidence(
                store, historical_disposition.evidence_reference
            )
            previous_binding = dispute_attempts.setdefault(
                evidence.binding.attempt_id,
                evidence.binding,
            )
            if previous_binding != evidence.binding:
                raise ReviewProtocolError(
                    "A dispute attempt is reused with another binding"
                )
    current_dispute_attempts: dict[str, ReviewBinding] = {}
    for disposition in envelope.prior_dispositions:
        old_disposition = prior_dispositions.get(disposition.finding_id)
        if (
            old_disposition is not None
            and old_disposition.status in ("resolved", "dismissed")
            and disposition != old_disposition
        ):
            raise ReviewProtocolError("A settled finding disposition cannot be changed")
        settled_resolution = (
            old_disposition is not None
            and old_disposition.status == "resolved"
            and disposition == old_disposition
        )
        origin = origins.get(disposition.finding_id)
        if origin is None:
            raise ReviewProtocolError("Disposition has no retained originating finding")
        evidence = _read_disposition_evidence(store, disposition.evidence_reference)
        origin_binding = origin.envelope.binding
        evidence_binding = evidence.binding
        if (
            evidence.finding_id != disposition.finding_id
            or evidence.status != disposition.status
            or evidence.origin_review_digest != origin.digest
            or evidence.rationale != disposition.rationale
            or evidence_binding.run_id != binding.run_id
            or evidence_binding.step_id != binding.step_id
            or evidence_binding.plan_digest not in allowed_plan_digests
            or evidence_binding.reviewer_session_id != disposition.reviewer_session_id
        ):
            raise ReviewProtocolError(
                "Disposition evidence does not match its finding or review scope"
            )
        if disposition.status == "open" or (
            disposition.status == "resolved" and not settled_resolution
        ):
            if evidence_binding != binding:
                raise ReviewProtocolError(
                    "Open or new resolution evidence must bind the current review"
                )
            if disposition.reviewer_session_id != binding.reviewer_session_id:
                raise ReviewProtocolError(
                    "Open or newly resolved findings require the current reviewer"
                )
        elif disposition.status == "dismissed":
            old_dismissal = dismissal_evidence.get(disposition.finding_id)
            same_retained_dismissal = old_dismissal == disposition.evidence_reference
            if (
                evidence_binding.candidate_digest != origin_binding.candidate_digest
                or evidence_binding.evaluation_id != origin_binding.evaluation_id
                or evidence_binding.coder_session_id != origin_binding.coder_session_id
            ):
                raise ReviewProtocolError(
                    "Dismissal evidence must bind the originating candidate and coder"
                )
            if (
                evidence_binding.reviewer_session_id
                in coder_sessions | reviewer_sessions
                or (
                    evidence_binding.reviewer_session_id in disposition_sessions
                    and not same_retained_dismissal
                )
                or evidence_binding.reviewer_session_id
                in {binding.coder_session_id, binding.reviewer_session_id}
                or evidence_binding.reviewer_session_id
                == origin_binding.reviewer_session_id
            ):
                raise ReviewProtocolError(
                    "Dismissal requires a distinct independent dispute reviewer"
                )
            if (
                evidence_binding.attempt_id in attempts
                or (
                    evidence_binding.attempt_id in dispute_attempts
                    and dispute_attempts[evidence_binding.attempt_id]
                    != evidence_binding
                )
                or evidence_binding.attempt_id == binding.attempt_id
            ):
                raise ReviewProtocolError("Dismissal requires a fresh dispute attempt")
            previous_binding = current_dispute_attempts.setdefault(
                evidence_binding.attempt_id, evidence_binding
            )
            if previous_binding != evidence_binding:
                raise ReviewProtocolError(
                    "One dispute attempt cannot have multiple bindings"
                )

        old_dismissal = dismissal_evidence.get(disposition.finding_id)
        if (
            old_dismissal is not None
            and disposition.status == "dismissed"
            and disposition.evidence_reference != old_dismissal
        ):
            raise ReviewProtocolError(
                "Dismissal evidence changed after it was recorded"
            )


def load_review_history(
    store: ArtifactStore,
    digests: tuple[str, ...],
    binding: ReviewBinding,
    *,
    allow_presentation_lineage: bool = False,
    preserve_plan_drift: bool = False,
) -> tuple[VerifiedReview, ...]:
    """Load a complete review chain for one run, step and confirmed plan lineage.

    Each record must link exactly to the earlier records in the supplied
    sequence. Candidate and evaluation identities may change between reviews.
    The default requires one exact plan digest. Callers that revalidate durable
    workflow history may opt into verified presentation-only ancestors; the
    artifact store then proves every allowed digest belongs to one unchanged
    execution revision. Accepted-result replay may opt to preserve a
    :class:`PlanReconciliationRequired` exception so its caller can persist
    the source-linked preview instead of treating drift as malformed history.
    """
    if not isinstance(digests, tuple):
        raise ReviewProtocolError("Review history must be an ordered tuple")
    _validate_binding(binding)
    if type(allow_presentation_lineage) is not bool:
        raise ReviewProtocolError("Presentation-lineage policy must be boolean")
    if type(preserve_plan_drift) is not bool:
        raise ReviewProtocolError("Plan-drift preservation policy must be boolean")
    if allow_presentation_lineage:
        allowed_plan_digests = _confirmed_presentation_lineage(
            store,
            binding.plan_digest,
            preserve_plan_drift=preserve_plan_drift,
        )
    else:
        allowed_plan_digests = frozenset({binding.plan_digest})
    for digest in digests:
        _require_digest(digest, "Review history reference")
    if len(set(digests)) != len(digests):
        raise ReviewProtocolError("Review history contains duplicate references")
    verified_history: list[VerifiedReview] = []
    prior_digests: list[str] = []
    prior_finding_ids: list[str] = []
    if len(digests) > _MAX_REVIEW_HISTORY:
        raise ReviewProtocolError("Review history exceeds its size limit")
    for digest in digests:
        envelope = _read_stored_review(store, digest)
        if (
            envelope.binding.run_id != binding.run_id
            or envelope.binding.step_id != binding.step_id
            or envelope.binding.plan_digest not in allowed_plan_digests
        ):
            raise ReviewProtocolError(
                "Review history belongs to another run, step, or plan"
            )
        if envelope.prior_review_digests != tuple(prior_digests):
            raise ReviewProtocolError("Review history is incomplete or out of order")
        envelope_prior_ids = tuple(
            disposition.finding_id for disposition in envelope.prior_dispositions
        )
        if envelope_prior_ids != tuple(prior_finding_ids):
            raise ReviewProtocolError("Review history omits or invents prior findings")
        verified = verify_review_envelope(
            envelope,
            ReviewExpectation(
                binding=envelope.binding,
                reviewer_profile_id=envelope.reviewer_profile_id,
                reviewer_profile_version=envelope.reviewer_profile_version,
                prior_finding_ids=tuple(prior_finding_ids),
                prior_review_digests=tuple(prior_digests),
            ),
        )
        if verified.digest != digest:
            raise ReviewProtocolError(
                "Review history digest does not match its envelope"
            )
        _validate_review_continuation(
            store,
            envelope,
            tuple(verified_history),
            allowed_plan_digests=allowed_plan_digests,
        )
        for finding in envelope.findings:
            if finding.finding_id not in prior_finding_ids:
                prior_finding_ids.append(finding.finding_id)
        if len(prior_finding_ids) > _MAX_FINDINGS:
            raise ReviewProtocolError("Review finding history exceeds its size limit")
        verified_history.append(verified)
        prior_digests.append(digest)
    _validate_binding_continuation(store, binding, tuple(verified_history))
    return tuple(verified_history)


def publish_verified_review(
    store: ArtifactStore,
    envelope: ReviewEnvelope,
    expected: ReviewExpectation,
    *,
    allow_presentation_lineage: bool = False,
) -> VerifiedReview:
    """Validate and durably publish a review and its linked history.

    The returned digest is the artifact digest, so audit events and later
    evaluations can retain the exact review bytes. Repeated publication of the
    same valid envelope is idempotent through :class:`ArtifactStore`.
    """
    verified = verify_review_envelope(envelope, expected)
    history = load_review_history(
        store,
        expected.prior_review_digests,
        expected.binding,
        allow_presentation_lineage=allow_presentation_lineage,
    )
    history_finding_ids = tuple(
        dict.fromkeys(
            finding.finding_id
            for review in history
            for finding in review.envelope.findings
        )
    )
    if history_finding_ids != expected.prior_finding_ids:
        raise ReviewProtocolError("Review history does not match prior finding IDs")
    if allow_presentation_lineage:
        allowed_plan_digests = _confirmed_presentation_lineage(
            store, expected.binding.plan_digest
        )
    else:
        allowed_plan_digests = frozenset({expected.binding.plan_digest})
    _validate_review_continuation(
        store,
        envelope,
        history,
        allowed_plan_digests=allowed_plan_digests,
    )
    try:
        digest = store.publish(_canonical_bytes(envelope))
    except _ARTIFACT_STORE_ERRORS as error:
        raise ReviewProtocolError("Review artifact could not be retained") from error
    if digest != verified.digest:
        raise ReviewProtocolError("Published review digest changed unexpectedly")
    return verified


def load_verified_review(
    store: ArtifactStore,
    digest: str,
    expected: ReviewExpectation,
    *,
    allow_presentation_lineage: bool = False,
    preserve_plan_drift: bool = False,
) -> VerifiedReview:
    """Reload and revalidate a stored review against current expectations.

    When presentation lineage is enabled, callers normally receive
    :class:`ReviewProtocolError` if the confirmed plan source needs Owner
    reconciliation. Accepted-result replay may set ``preserve_plan_drift`` to
    propagate that source-linked exception to its durable checkpoint handler.
    """
    if type(allow_presentation_lineage) is not bool:
        raise ReviewProtocolError("Presentation-lineage policy must be boolean")
    if type(preserve_plan_drift) is not bool:
        raise ReviewProtocolError("Plan-drift preservation policy must be boolean")
    envelope = _read_stored_review(store, digest)
    verified = verify_review_envelope(envelope, expected)
    history = load_review_history(
        store,
        expected.prior_review_digests,
        expected.binding,
        allow_presentation_lineage=allow_presentation_lineage,
        preserve_plan_drift=preserve_plan_drift,
    )
    history_finding_ids = tuple(
        dict.fromkeys(
            finding.finding_id
            for review in history
            for finding in review.envelope.findings
        )
    )
    if history_finding_ids != expected.prior_finding_ids:
        raise ReviewProtocolError("Review history does not match prior finding IDs")
    if allow_presentation_lineage:
        allowed_plan_digests = _confirmed_presentation_lineage(
            store,
            expected.binding.plan_digest,
            preserve_plan_drift=preserve_plan_drift,
        )
    else:
        allowed_plan_digests = frozenset({expected.binding.plan_digest})
    _validate_review_continuation(
        store,
        envelope,
        history,
        allowed_plan_digests=allowed_plan_digests,
    )
    if verified.digest != digest:
        raise ReviewProtocolError("Stored review does not match its expected digest")
    return verified


def _confirmed_presentation_lineage(
    store: ArtifactStore,
    plan_digest: str,
    *,
    preserve_plan_drift: bool = False,
) -> frozenset[str]:
    """Load the current presentation chain containing one bound plan record.

    Reconcile through the normal plan loader first so an older bound record can
    see later safe presentation carry-forwards at its pinned source path. The
    immutable predecessor links then prove every included record has the same
    execution revision.
    """

    if type(preserve_plan_drift) is not bool:
        raise ReviewProtocolError("Plan-drift preservation policy must be boolean")

    try:
        current = load_confirmed_plan(store, plan_digest)
        execution_revision = current.execution_revision
        lineage: set[str] = set()
        while True:
            if current.execution_revision != execution_revision:
                raise ReviewProtocolError(
                    "Confirmed plan history crosses execution revisions"
                )
            if current.artifact_digest in lineage:
                raise ReviewProtocolError("Confirmed plan history contains a cycle")
            lineage.add(current.artifact_digest)
            if current.previous_record_digest is None:
                return frozenset(lineage)
            current = load_confirmed_plan_record(store, current.previous_record_digest)
    except ReviewProtocolError:
        raise
    except PlanReconciliationRequired as error:
        if preserve_plan_drift:
            raise
        raise ReviewProtocolError(
            "Confirmed plan presentation history is unavailable"
        ) from error
    except (OSError, TypeError, ValueError) as error:
        raise ReviewProtocolError(
            "Confirmed plan presentation history is unavailable"
        ) from error
