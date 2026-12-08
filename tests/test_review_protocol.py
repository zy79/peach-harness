"""Tests for exact evaluation binding and durable review history (IP-06A)."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from peach.artifacts import ArtifactStore, RawLogCleanupError
from peach.review import (
    FindingDisposition,
    FindingDispositionEvidence,
    FindingDispositionStatus,
    ReviewBinding,
    ReviewEnvelope,
    ReviewExpectation,
    ReviewFinding,
    ReviewProtocolError,
    VerifiedReview,
    _decode_envelope,
    load_review_history,
    load_verified_review,
    publish_verified_review,
    publish_finding_disposition_evidence,
    verify_review_envelope,
)


def _timestamp() -> str:
    """Return a current offset-aware fixture timestamp."""
    return datetime.now(UTC).isoformat()


class ReviewProtocolTests(unittest.TestCase):
    """Exercise the review protocol with disposable content-addressed stores."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = ArtifactStore(Path(temporary.name) / "artifacts")
        self.binding = ReviewBinding(
            run_id="run-1",
            step_id="IP-06A",
            plan_digest="a" * 64,
            candidate_digest="b" * 64,
            evaluation_id="evaluation-1",
            attempt_id="review-attempt-1",
            coder_session_id="coder-session-1",
            reviewer_session_id="reviewer-session-1",
        )

    def _expectation(
        self,
        binding: ReviewBinding | None = None,
        *,
        prior_finding_ids: tuple[str, ...] = (),
        prior_review_digests: tuple[str, ...] = (),
    ) -> ReviewExpectation:
        """Build trusted expected identities for one fixture envelope."""
        return ReviewExpectation(
            binding=binding or self.binding,
            reviewer_profile_id="copilot-reviewer",
            reviewer_profile_version=1,
            prior_finding_ids=prior_finding_ids,
            prior_review_digests=prior_review_digests,
        )

    def _envelope(
        self,
        *,
        binding: ReviewBinding | None = None,
        verdict: str = "PASS",
        findings: tuple[ReviewFinding, ...] = (),
        prior_dispositions: tuple[FindingDisposition, ...] = (),
        prior_review_digests: tuple[str, ...] = (),
        **changes: object,
    ) -> ReviewEnvelope:
        """Build a well-formed fixture envelope with optional corruptions."""
        values: dict[str, object] = {
            "binding": binding or self.binding,
            "reviewer_profile_id": "copilot-reviewer",
            "reviewer_profile_version": 1,
            "verdict": verdict,
            "findings": findings,
            "prior_dispositions": prior_dispositions,
            "source": "fixture",
            "source_reference": "fixture-source-1",
            "received_at": _timestamp(),
            "prior_review_digests": prior_review_digests,
        }
        values.update(changes)
        return ReviewEnvelope(**values)

    @staticmethod
    def _finding(finding_id: str = "finding-1") -> ReviewFinding:
        """Return a representative actionable review finding."""
        return ReviewFinding(
            finding_id=finding_id,
            severity="minor",
            summary="A required edge case is not handled",
            details="The implementation raises for the empty input.",
            affected_paths=("peach/example.py",),
        )

    def _disposition(
        self,
        origin: VerifiedReview,
        binding: ReviewBinding,
        status: FindingDispositionStatus,
        *,
        reviewer_session_id: str | None = None,
        rationale: str = "The retained evidence supports this disposition.",
    ) -> FindingDisposition:
        """Publish a scope-bound disposition record and its support bytes."""
        origin_binding = origin.envelope.binding
        disposition_reviewer = reviewer_session_id or binding.reviewer_session_id
        if status == "dismissed":
            evidence_binding = replace(
                origin_binding,
                attempt_id=f"dispute-attempt-{origin.envelope.findings[0].finding_id}",
                reviewer_session_id=disposition_reviewer,
            )
        else:
            evidence_binding = binding
            disposition_reviewer = binding.reviewer_session_id
        support_digest = self.store.publish(
            f"support:{origin.digest}:{status}".encode("utf-8")
        )
        evidence = FindingDispositionEvidence(
            finding_id=origin.envelope.findings[0].finding_id,
            status=status,
            origin_review_digest=origin.digest,
            binding=evidence_binding,
            rationale=rationale,
            supporting_evidence_reference=support_digest,
            received_at=_timestamp(),
        )
        evidence_digest = publish_finding_disposition_evidence(self.store, evidence)
        return FindingDisposition(
            finding_id=evidence.finding_id,
            status=status,
            evidence_reference=evidence_digest,
            rationale=rationale,
            reviewer_session_id=disposition_reviewer,
        )

    def test_zero_finding_pass_is_bound_and_persisted(self) -> None:
        """A clean PASS survives reload only for its exact evaluation."""
        envelope = self._envelope()
        expected = self._expectation()

        verified = publish_verified_review(self.store, envelope, expected)

        self.assertEqual(verified.evidence_kind, "synthetic_fixture")
        self.assertEqual(verified.digest, hashlib.sha256(
            self.store.read(verified.digest)
        ).hexdigest())
        self.assertEqual(
            load_verified_review(self.store, verified.digest, expected), verified
        )
        stale_binding = replace(envelope.binding, evaluation_id="evaluation-old")
        with self.assertRaisesRegex(ReviewProtocolError, "another evaluation"):
            load_verified_review(
                self.store, verified.digest, self._expectation(stale_binding)
            )

    def test_artifact_cleanup_errors_are_normalized(self) -> None:
        """Artifact publication and verification failures use protocol errors."""
        envelope = self._envelope()
        expected = self._expectation()
        with patch.object(
            self.store,
            "publish",
            side_effect=RawLogCleanupError("injected publish cleanup failure"),
        ):
            with self.assertRaisesRegex(ReviewProtocolError, "could not be retained"):
                publish_verified_review(self.store, envelope, expected)

        stored = publish_verified_review(self.store, envelope, expected)
        with patch.object(
            self.store,
            "read",
            side_effect=RawLogCleanupError("injected read cleanup failure"),
        ):
            with self.assertRaisesRegex(ReviewProtocolError, "unavailable or corrupt"):
                load_verified_review(self.store, stored.digest, expected)

    def test_rejects_stale_candidate_or_review_profile(self) -> None:
        """Candidate and reviewer profile identity are part of the binding."""
        envelope = self._envelope()
        stale_candidate = replace(envelope.binding, candidate_digest="c" * 64)
        with self.assertRaisesRegex(ReviewProtocolError, "another evaluation"):
            verify_review_envelope(envelope, self._expectation(stale_candidate))

        with self.assertRaisesRegex(ReviewProtocolError, "profile differs"):
            verify_review_envelope(
                replace(envelope, reviewer_profile_version=2),
                self._expectation(),
            )

    def test_rejects_verdict_and_finding_contradictions(self) -> None:
        """PASS cannot hide findings and FAIL must contain actionable findings."""
        finding = self._finding()
        with self.assertRaisesRegex(ReviewProtocolError, "PASS cannot contain"):
            verify_review_envelope(
                self._envelope(findings=(finding,)), self._expectation()
            )
        with self.assertRaisesRegex(ReviewProtocolError, "FAIL must contain"):
            verify_review_envelope(
                self._envelope(verdict="FAIL"), self._expectation()
            )

    def test_rejects_duplicate_finding_ids(self) -> None:
        """One review cannot use repeated IDs to collapse distinct findings."""
        with self.assertRaisesRegex(ReviewProtocolError, "duplicate finding IDs"):
            verify_review_envelope(
                self._envelope(
                    verdict="FAIL",
                    findings=(self._finding(), self._finding()),
                ),
                self._expectation(),
            )

    def test_rejects_oversized_review_text_and_envelope(self) -> None:
        """Text fields and the complete canonical envelope have explicit bounds."""
        oversized = self._finding()
        with self.assertRaisesRegex(ReviewProtocolError, "size limit"):
            verify_review_envelope(
                self._envelope(
                    verdict="FAIL",
                    findings=(replace(oversized, details="x" * 16_385),),
                ),
                self._expectation(),
            )

        with patch("peach.review._MAX_REVIEW_BYTES", 128):
            with self.assertRaisesRegex(ReviewProtocolError, "envelope exceeds"):
                verify_review_envelope(self._envelope(), self._expectation())

    def test_resolved_finding_requires_current_reviewer(self) -> None:
        """Resolution is corroborated by the reviewer for this exact envelope."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        support_digest = self.store.publish(b"resolution evidence")
        evidence = FindingDispositionEvidence(
            finding_id="finding-1",
            status="resolved",
            origin_review_digest=first.digest,
            binding=replace(
                second_binding,
                reviewer_session_id="reviewer-session-old",
            ),
            rationale="The repair was verified.",
            supporting_evidence_reference=support_digest,
            received_at=_timestamp(),
        )
        evidence_digest = publish_finding_disposition_evidence(
            self.store, evidence
        )
        disposition = FindingDisposition(
            finding_id="finding-1",
            status="resolved",
            evidence_reference=evidence_digest,
            rationale="The repair was verified.",
            reviewer_session_id="reviewer-session-old",
        )
        with self.assertRaisesRegex(ReviewProtocolError, "bind the current review"):
            publish_verified_review(
                self.store,
                self._envelope(
                    binding=second_binding,
                    prior_dispositions=(disposition,),
                    prior_review_digests=(first.digest,),
                ),
                self._expectation(
                    second_binding,
                    prior_finding_ids=("finding-1",),
                    prior_review_digests=(first.digest,),
                ),
            )

    def test_rejects_malformed_identity_timestamp_and_finding(self) -> None:
        """Invalid evidence and malformed finding fields fail closed."""
        with self.assertRaisesRegex(ReviewProtocolError, "independent"):
            same_session = replace(
                self.binding,
                reviewer_session_id=self.binding.coder_session_id,
            )
            verify_review_envelope(
                self._envelope(binding=same_session), self._expectation(same_session)
            )

        for timestamp in ("", "2026-12-08T00:00:00", "not-a-time"):
            with self.subTest(timestamp=timestamp):
                with self.assertRaises(ReviewProtocolError):
                    verify_review_envelope(
                        self._envelope(received_at=timestamp), self._expectation()
                    )

        bad_finding = replace(self._finding(), severity="urgent")
        with self.assertRaisesRegex(ReviewProtocolError, "severity"):
            verify_review_envelope(
                self._envelope(verdict="FAIL", findings=(bad_finding,)),
                self._expectation(),
            )

    def test_timestamp_requires_one_canonical_utc_spelling(self) -> None:
        """Equivalent instants cannot enter the digest under different forms."""
        canonical = self._envelope(
            received_at="2026-12-08T00:00:00+00:00"
        )
        self.assertEqual(
            verify_review_envelope(canonical, self._expectation()).envelope,
            canonical,
        )
        for timestamp in (
            "2026-12-08T00:00:00Z",
            "2026-12-08T01:00:00+01:00",
            "2026-12-08T00:00:00.000000+00:00",
        ):
            with self.subTest(timestamp=timestamp):
                with self.assertRaisesRegex(ReviewProtocolError, "canonical UTC"):
                    verify_review_envelope(
                        self._envelope(received_at=timestamp),
                        self._expectation(),
                    )

    def test_prior_finding_requires_disposition_and_fresh_clean_review(self) -> None:
        """A dismissed finding is retained and followed by a distinct review."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        disposition = self._disposition(
            first,
            second_binding,
            "dismissed",
            reviewer_session_id="dispute-reviewer-session",
            rationale="The referenced code demonstrates the reported behavior is intentional.",
        )
        envelope = self._envelope(
            binding=second_binding,
            prior_dispositions=(disposition,),
            prior_review_digests=(first.digest,),
        )
        expected = self._expectation(
            second_binding,
            prior_finding_ids=("finding-1",),
            prior_review_digests=(first.digest,),
        )

        second = publish_verified_review(self.store, envelope, expected)

        self.assertEqual(second.envelope.prior_dispositions, (disposition,))
        self.assertEqual(
            load_review_history(
                self.store, (first.digest,), second_binding
            ),
            (first,),
        )
        self.assertEqual(
            load_verified_review(self.store, second.digest, expected), second
        )

    def test_every_prior_finding_needs_one_disposition(self) -> None:
        """Missing, duplicate, and unknown disposition IDs are rejected."""
        expectation = self._expectation(prior_finding_ids=("finding-1",))
        with self.assertRaisesRegex(ReviewProtocolError, "Every prior finding"):
            verify_review_envelope(
                self._envelope(), expectation
            )

        duplicate = FindingDisposition(
            finding_id="finding-1",
            status="resolved",
            evidence_reference="d" * 64,
            rationale="Resolved in the current candidate.",
            reviewer_session_id="reviewer-session-old",
        )
        with self.assertRaisesRegex(ReviewProtocolError, "duplicated"):
            verify_review_envelope(
                self._envelope(prior_dispositions=(duplicate, duplicate)),
                expectation,
            )

        unknown = replace(duplicate, finding_id="finding-unknown")
        with self.assertRaisesRegex(ReviewProtocolError, "unknown prior"):
            verify_review_envelope(
                self._envelope(prior_dispositions=(unknown,)), expectation
            )

    def test_prior_finding_ids_must_be_supported_by_linked_history(self) -> None:
        """A caller cannot invent a prior finding outside retained review records."""
        evidence_digest = self.store.publish(b"claimed prior-finding evidence")
        disposition = FindingDisposition(
            finding_id="finding-invented",
            status="resolved",
            evidence_reference=evidence_digest,
            rationale="The issue is resolved.",
            reviewer_session_id=self.binding.reviewer_session_id,
        )
        with self.assertRaisesRegex(ReviewProtocolError, "does not match prior finding IDs"):
            publish_verified_review(
                self.store,
                self._envelope(prior_dispositions=(disposition,)),
                self._expectation(prior_finding_ids=("finding-invented",)),
            )

    def test_open_prior_finding_must_remain_active_and_be_reconfirmed(self) -> None:
        """An unresolved finding stays visible and is verified by this reviewer."""
        open_disposition = FindingDisposition(
            finding_id="finding-1",
            status="open",
            evidence_reference="d" * 64,
            rationale="The reported edge case is still reproducible.",
            reviewer_session_id=self.binding.reviewer_session_id,
        )
        expectation = self._expectation(prior_finding_ids=("finding-1",))
        valid = self._envelope(
            verdict="FAIL",
            findings=(self._finding(),),
            prior_dispositions=(open_disposition,),
        )
        self.assertEqual(verify_review_envelope(valid, expectation).envelope, valid)

        with self.assertRaisesRegex(ReviewProtocolError, "remain in the current findings"):
            verify_review_envelope(
                self._envelope(prior_dispositions=(open_disposition,)), expectation
            )

        old_reviewer = replace(
            open_disposition, reviewer_session_id="reviewer-session-old"
        )
        with self.assertRaisesRegex(ReviewProtocolError, "current reviewer"):
            verify_review_envelope(
                self._envelope(
                    verdict="FAIL",
                    findings=(self._finding(),),
                    prior_dispositions=(old_reviewer,),
                ),
                expectation,
            )

        resolved_still_active = replace(open_disposition, status="resolved")
        with self.assertRaisesRegex(ReviewProtocolError, "cannot remain active"):
            verify_review_envelope(
                self._envelope(
                    verdict="FAIL",
                    findings=(self._finding(),),
                    prior_dispositions=(resolved_still_active,),
                ),
                expectation,
            )

    def test_dismissal_by_coder_or_same_reviewer_is_rejected(self) -> None:
        """A dismissal must be independent and a later review session must be fresh."""
        evidence_digest = self.store.publish(b"dispute evidence")
        base = FindingDisposition(
            finding_id="finding-1",
            status="dismissed",
            evidence_reference=evidence_digest,
            rationale="Independent evidence supports dismissal.",
            reviewer_session_id=self.binding.coder_session_id,
        )
        expectation = self._expectation(prior_finding_ids=("finding-1",))
        with self.assertRaisesRegex(ReviewProtocolError, "coder cannot decide"):
            verify_review_envelope(
                self._envelope(prior_dispositions=(base,)), expectation
            )

        same_reviewer = replace(
            base, reviewer_session_id=self.binding.reviewer_session_id
        )
        with self.assertRaisesRegex(ReviewProtocolError, "fresh clean review"):
            verify_review_envelope(
                self._envelope(prior_dispositions=(same_reviewer,)), expectation
            )

    def test_review_history_must_be_complete_ordered_and_same_step(self) -> None:
        """History digests cannot be omitted, reordered, or borrowed across steps."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        second = publish_verified_review(
            self.store,
            self._envelope(
                binding=second_binding,
                verdict="FAIL",
                findings=(self._finding("finding-2"),),
                prior_dispositions=(
                    self._disposition(
                        first,
                        second_binding,
                        "resolved",
                        rationale="The exact repair was verified.",
                    ),
                ),
                prior_review_digests=(first.digest,),
            ),
            self._expectation(
                second_binding,
                prior_finding_ids=("finding-1",),
                prior_review_digests=(first.digest,),
            ),
        )

        with self.assertRaisesRegex(ReviewProtocolError, "out of order"):
            load_review_history(
                self.store, (second.digest,), second_binding
            )
        with self.assertRaisesRegex(ReviewProtocolError, "another run, step, or plan"):
            load_review_history(
                self.store,
                (first.digest,),
                replace(second_binding, step_id="IP-OTHER"),
            )
        with self.assertRaisesRegex(ReviewProtocolError, "lineage differs"):
            publish_verified_review(
                self.store,
                replace(second.envelope, prior_review_digests=()),
                self._expectation(
                    second_binding,
                    prior_finding_ids=("finding-1",),
                    prior_review_digests=(first.digest,),
                ),
            )

    def test_history_rejects_reused_attempt_and_reviewer_session(self) -> None:
        """Every review round has a unique attempt and a fresh reviewer session."""
        first = publish_verified_review(
            self.store,
            self._envelope(),
            self._expectation(),
        )
        reused_attempt = replace(
            self.binding,
            reviewer_session_id="reviewer-session-2",
        )
        reused_reviewer = replace(
            self.binding,
            attempt_id="review-attempt-2",
            evaluation_id="evaluation-2",
        )
        for binding, message in (
            (reused_attempt, "attempt is repeated"),
            (reused_reviewer, "fresh reviewer session"),
        ):
            with self.subTest(binding=binding):
                expected = self._expectation(
                    binding,
                    prior_review_digests=(first.digest,),
                )
                with self.assertRaisesRegex(ReviewProtocolError, message):
                    publish_verified_review(
                        self.store,
                        self._envelope(
                            binding=binding,
                            prior_review_digests=(first.digest,),
                        ),
                        expected,
                    )

    def test_resolved_disposition_remains_immutable_in_later_reviews(self) -> None:
        """A verified resolution remains attached to its original evidence."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        resolved = self._disposition(first, second_binding, "resolved")
        second = publish_verified_review(
            self.store,
            self._envelope(
                binding=second_binding,
                prior_dispositions=(resolved,),
                prior_review_digests=(first.digest,),
            ),
            self._expectation(
                second_binding,
                prior_finding_ids=("finding-1",),
                prior_review_digests=(first.digest,),
            ),
        )

        third_binding = replace(
            second_binding,
            evaluation_id="evaluation-3",
            attempt_id="review-attempt-3",
            reviewer_session_id="reviewer-session-3",
        )
        third = publish_verified_review(
            self.store,
            self._envelope(
                binding=third_binding,
                prior_dispositions=(resolved,),
                prior_review_digests=(first.digest, second.digest),
            ),
            self._expectation(
                third_binding,
                prior_finding_ids=("finding-1",),
                prior_review_digests=(first.digest, second.digest),
            ),
        )
        self.assertEqual(third.envelope.prior_dispositions, (resolved,))

    def test_history_rejects_cross_role_session_reuse(self) -> None:
        """A session cannot switch from coder to reviewer or vice versa."""
        first = publish_verified_review(
            self.store,
            self._envelope(),
            self._expectation(),
        )
        reviewer_reuses_coder = replace(
            self.binding,
            attempt_id="review-attempt-2",
            evaluation_id="evaluation-2",
            reviewer_session_id=self.binding.coder_session_id,
        )
        coder_reuses_reviewer = replace(
            self.binding,
            attempt_id="review-attempt-2",
            evaluation_id="evaluation-2",
            coder_session_id=self.binding.reviewer_session_id,
            reviewer_session_id="reviewer-session-2",
        )
        for binding in (reviewer_reuses_coder, coder_reuses_reviewer):
            with self.subTest(binding=binding):
                expected = self._expectation(
                    binding,
                    prior_review_digests=(first.digest,),
                )
                with self.assertRaises(ReviewProtocolError):
                    publish_verified_review(
                        self.store,
                        self._envelope(
                            binding=binding,
                            prior_review_digests=(first.digest,),
                        ),
                        expected,
                    )

    def test_evaluation_cannot_be_reused_for_another_candidate(self) -> None:
        """Candidate changes require a new evaluation identity."""
        first = publish_verified_review(
            self.store,
            self._envelope(),
            self._expectation(),
        )
        changed_candidate = replace(
            self.binding,
            candidate_digest="c" * 64,
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        expected = self._expectation(
            changed_candidate,
            prior_review_digests=(first.digest,),
        )
        with self.assertRaisesRegex(ReviewProtocolError, "another candidate"):
            publish_verified_review(
                self.store,
                self._envelope(
                    binding=changed_candidate,
                    prior_review_digests=(first.digest,),
                ),
                expected,
            )

    def test_noncanonical_stored_review_is_rejected(self) -> None:
        """A valid JSON spelling outside the canonical format is not accepted."""
        canonical = publish_verified_review(
            self.store,
            self._envelope(),
            self._expectation(),
        )
        noncanonical_bytes = self.store.read(canonical.digest).replace(
            b",", b", ", 1
        )
        noncanonical_digest = self.store.publish(noncanonical_bytes)
        with self.assertRaisesRegex(ReviewProtocolError, "not canonical"):
            load_verified_review(
                self.store,
                noncanonical_digest,
                self._expectation(),
            )

    def test_stale_stored_review_digest_is_rejected(self) -> None:
        """The requested content digest must match the canonical envelope."""
        stored = publish_verified_review(
            self.store,
            self._envelope(),
            self._expectation(),
        )
        canonical = self.store.read(stored.digest)
        with patch.object(self.store, "read", return_value=canonical):
            with self.assertRaisesRegex(ReviewProtocolError, "stale digest"):
                load_verified_review(
                    self.store,
                    "e" * 64,
                    self._expectation(),
                )

    def test_unavailable_disposition_evidence_prevents_persistence(self) -> None:
        """A valid-looking digest without retained bytes cannot support history."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        disposition = FindingDisposition(
            finding_id="finding-1",
            status="resolved",
            evidence_reference="d" * 64,
            rationale="The finding was repaired.",
            reviewer_session_id=second_binding.reviewer_session_id,
        )
        envelope = self._envelope(
            binding=second_binding,
            prior_dispositions=(disposition,),
            prior_review_digests=(first.digest,),
        )
        expected = self._expectation(
            second_binding,
            prior_finding_ids=("finding-1",),
            prior_review_digests=(first.digest,),
        )
        with self.assertRaisesRegex(ReviewProtocolError, "evidence is unavailable"):
            publish_verified_review(self.store, envelope, expected)

    def test_disposition_evidence_is_bound_to_its_originating_finding(self) -> None:
        """A valid digest for another finding cannot discharge this obligation."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        support_digest = self.store.publish(b"wrong-finding evidence")
        wrong_evidence = FindingDispositionEvidence(
            finding_id="another-finding",
            status="resolved",
            origin_review_digest=first.digest,
            binding=second_binding,
            rationale="The repair was verified.",
            supporting_evidence_reference=support_digest,
            received_at=_timestamp(),
        )
        evidence_digest = publish_finding_disposition_evidence(
            self.store, wrong_evidence
        )
        disposition = FindingDisposition(
            finding_id="finding-1",
            status="resolved",
            evidence_reference=evidence_digest,
            rationale=wrong_evidence.rationale,
            reviewer_session_id=second_binding.reviewer_session_id,
        )
        with self.assertRaisesRegex(ReviewProtocolError, "does not match its finding"):
            publish_verified_review(
                self.store,
                self._envelope(
                    binding=second_binding,
                    prior_dispositions=(disposition,),
                    prior_review_digests=(first.digest,),
                ),
                self._expectation(
                    second_binding,
                    prior_finding_ids=("finding-1",),
                    prior_review_digests=(first.digest,),
                ),
            )

    def test_noncanonical_disposition_evidence_is_rejected(self) -> None:
        """Disposition evidence uses the same canonical storage requirement."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            candidate_digest="c" * 64,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        valid_disposition = self._disposition(
            first, second_binding, "resolved"
        )
        canonical = self.store.read(valid_disposition.evidence_reference)
        noncanonical_digest = self.store.publish(canonical.replace(b",", b", ", 1))
        noncanonical_disposition = replace(
            valid_disposition,
            evidence_reference=noncanonical_digest,
        )
        with self.assertRaisesRegex(ReviewProtocolError, "not canonical"):
            publish_verified_review(
                self.store,
                self._envelope(
                    binding=second_binding,
                    prior_dispositions=(noncanonical_disposition,),
                    prior_review_digests=(first.digest,),
                ),
                self._expectation(
                    second_binding,
                    prior_finding_ids=("finding-1",),
                    prior_review_digests=(first.digest,),
                ),
            )

    def test_dismissal_requires_separate_dispute_and_clean_review_sessions(self) -> None:
        """A dismissal uses a fresh dispute reviewer, then another clean reviewer."""
        first = publish_verified_review(
            self.store,
            self._envelope(verdict="FAIL", findings=(self._finding(),)),
            self._expectation(),
        )
        second_binding = replace(
            self.binding,
            evaluation_id="evaluation-2",
            attempt_id="review-attempt-2",
            reviewer_session_id="reviewer-session-2",
        )
        support_digest = self.store.publish(b"dismissal support")

        same_as_origin = replace(
            self.binding,
            attempt_id="dispute-attempt-origin-reviewer",
        )
        origin_evidence = FindingDispositionEvidence(
            finding_id="finding-1",
            status="dismissed",
            origin_review_digest=first.digest,
            binding=same_as_origin,
            rationale="An independent review rejects the finding.",
            supporting_evidence_reference=support_digest,
            received_at=_timestamp(),
        )
        origin_ref = publish_finding_disposition_evidence(
            self.store, origin_evidence
        )
        origin_disposition = FindingDisposition(
            finding_id="finding-1",
            status="dismissed",
            evidence_reference=origin_ref,
            rationale=origin_evidence.rationale,
            reviewer_session_id=same_as_origin.reviewer_session_id,
        )
        with self.assertRaisesRegex(
            ReviewProtocolError,
            "distinct independent dispute|fresh clean review",
        ):
            publish_verified_review(
                self.store,
                self._envelope(
                    binding=second_binding,
                    prior_dispositions=(origin_disposition,),
                    prior_review_digests=(first.digest,),
                ),
                self._expectation(
                    second_binding,
                    prior_finding_ids=("finding-1",),
                    prior_review_digests=(first.digest,),
                ),
            )

        current_reviewer_evidence = replace(
            origin_evidence,
            binding=replace(
                same_as_origin,
                attempt_id="dispute-attempt-current-reviewer",
                reviewer_session_id=second_binding.reviewer_session_id,
            ),
        )
        current_ref = publish_finding_disposition_evidence(
            self.store, current_reviewer_evidence
        )
        current_disposition = replace(
            origin_disposition,
            evidence_reference=current_ref,
            reviewer_session_id=second_binding.reviewer_session_id,
        )
        with self.assertRaisesRegex(
            ReviewProtocolError,
            "distinct independent dispute|fresh clean review",
        ):
            publish_verified_review(
                self.store,
                self._envelope(
                    binding=second_binding,
                    prior_dispositions=(current_disposition,),
                    prior_review_digests=(first.digest,),
                ),
                self._expectation(
                    second_binding,
                    prior_finding_ids=("finding-1",),
                    prior_review_digests=(first.digest,),
                ),
            )

    def test_stored_envelope_rejects_duplicate_json_keys(self) -> None:
        """The decoder does not permit ambiguous duplicate fields."""
        payload = b'{"binding":{},"binding":{}}'
        with self.assertRaisesRegex(ReviewProtocolError, "valid JSON"):
            _decode_envelope(payload)

    def test_stored_envelope_rejects_unknown_format_version(self) -> None:
        """A future artifact schema cannot be silently read as the current one."""
        payload = json.dumps(
            {"format": "peach-review-envelope-99", "envelope": {}}
        ).encode("utf-8")
        with self.assertRaisesRegex(ReviewProtocolError, "format is unsupported"):
            _decode_envelope(payload)

    def test_verified_review_cannot_be_constructed_directly(self) -> None:
        """Only the verifier may issue the sealed verified type."""
        with self.assertRaisesRegex(TypeError, "issued by its verifier"):
            VerifiedReview(self._envelope(), "e" * 64, "synthetic_fixture", _seal=None)


if __name__ == "__main__":
    unittest.main()
