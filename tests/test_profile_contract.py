"""Contract and exact-correlation tests for declared adapter fixtures.

All observations in this module are synthetic fixtures. Passing these tests
does not establish V-01, provider behavior, or product qualification.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError, asdict, replace
import unittest

from peach.adapters.base import (
    AdapterEvidenceError,
    BASE_ADAPTER_CONTRACT,
    AttemptIdentity,
    MAX_CORRELATED_EVENTS,
    MAX_CORRELATED_PAYLOAD_BYTES,
    MAX_EVENT_PAYLOAD_BYTES,
    NormalizedEvent,
    PolicyEvidence,
    RuntimeAttestation,
    TerminalEvidence,
    correlate_events_and_terminal,
    validate_attestation,
    validate_policy_evidence,
)
from peach.profiles import (
    PROFILE_REGISTRY_VERSION,
    ProfileError,
    ROLE_PROFILE_BINDINGS,
    RoleProfile,
    get_role_profile,
)


def complete_profile(role: str = "coder") -> RoleProfile:
    """Return a fully pinned synthetic profile for evidence-contract tests."""
    profile = get_role_profile(role)
    pins = replace(
        profile.pins,
        executable_identity="fixture-binary-sha256:abc123",
        requested_provider="fixture-provider",
        account_reference="fixture-account",
        target_host_identity="fixture-host-id",
        effective_configuration_fingerprint="fixture-config-sha256:def456",
        isolation_mode="fixture-isolation",
    )
    return replace(profile, pins=pins)


def attestation_for(profile: RoleProfile) -> RuntimeAttestation:
    """Build synthetic matching attestation evidence for ``profile``."""
    pins = asdict(profile.pins)
    executable_version = pins.pop("executable_version") or "fixture-cli-version"
    provider = pins.pop("requested_provider")
    model = pins.pop("requested_model")
    effort = pins.pop("requested_effort")
    return RuntimeAttestation(
        **pins,
        executable_version=executable_version,
        requested_provider=provider,
        effective_provider=provider,
        requested_model=model,
        effective_model=model,
        requested_effort=effort,
        effective_effort=effort,
        source="fixture",
        evidence_reference="fixture://attestation/1",
    )


def policy_evidence_for(profile: RoleProfile) -> PolicyEvidence:
    """Build synthetic matching policy evidence for ``profile``."""
    return PolicyEvidence(
        policy_id=profile.policy.policy_id,
        policy_version=profile.policy.version,
        permission_scope=profile.policy.permission_scope,
        verified=True,
        source="fixture",
        evidence_reference="fixture://policy/1",
    )


def attempt_identity() -> AttemptIdentity:
    """Return a fully specified fixture identity for one attempt stream."""
    return AttemptIdentity(
        run_id="fixture-run-01",
        attempt_id="fixture-attempt-03",
        role="coder",
        session_id="fixture-session-09",
        stream_id="fixture-stream-02",
    )


def event(
    sequence: int,
    kind: str,
    payload: str = "{}",
    *,
    identity: AttemptIdentity | None = None,
) -> NormalizedEvent:
    """Build one normalized fixture event with a native-source reference."""
    return NormalizedEvent(
        identity=identity or attempt_identity(),
        sequence=sequence,
        kind=kind,  # type: ignore[arg-type]
        payload_json=payload,
        source_reference=f"fixture://events/{sequence}",
    )


def terminal_evidence(
    sequence: int = 3,
    status: str = "completed",
    *,
    identity: AttemptIdentity | None = None,
) -> TerminalEvidence:
    """Build matching synthetic terminal evidence."""
    return TerminalEvidence(
        identity=identity or attempt_identity(),
        sequence=sequence,
        status=status,  # type: ignore[arg-type]
        source_reference="fixture://terminal/3",
    )


class ProfileBindingTests(unittest.TestCase):
    """Check declared role targets and fail-closed evidence validation."""

    def test_initial_role_targets_are_versioned_and_remain_unqualified(self) -> None:
        coder = get_role_profile("coder")
        reviewer = get_role_profile("reviewer")

        self.assertEqual(PROFILE_REGISTRY_VERSION, 1)
        self.assertEqual(BASE_ADAPTER_CONTRACT.protocol_version, "1")
        self.assertEqual(coder.profile_id, "codex-primary-coder")
        self.assertEqual(coder.version, 1)
        self.assertIsNone(coder.pins.executable_version)
        self.assertEqual(coder.pins.interface, "exec")
        self.assertEqual(coder.pins.requested_model, "gpt-6-luna")
        self.assertEqual(coder.pins.requested_effort, "xhigh")
        self.assertEqual(reviewer.profile_id, "copilot-primary-reviewer")
        self.assertEqual(reviewer.version, 1)
        self.assertIsNone(reviewer.pins.executable_version)
        self.assertEqual(reviewer.pins.interface, "prompt")
        self.assertEqual(reviewer.pins.requested_model, "mai-code-2-flash")
        self.assertEqual(reviewer.pins.requested_effort, "max")
        self.assertEqual(coder.qualification_status, "declared_unqualified")
        self.assertEqual(reviewer.qualification_status, "declared_unqualified")
        self.assertIsNone(coder.pins.executable_identity)
        self.assertIsNone(coder.pins.target_host_identity)
        self.assertIsNone(coder.pins.effective_configuration_fingerprint)
        self.assertIsNone(coder.pins.account_reference)
        self.assertIsNone(reviewer.pins.isolation_mode)
        with self.assertRaises(TypeError):
            ROLE_PROFILE_BINDINGS["coder"] = reviewer  # type: ignore[index]

    def test_unknown_role_and_qualified_profile_state_are_rejected(self) -> None:
        with self.assertRaises(ProfileError):
            get_role_profile("backup")
        with self.assertRaises(ProfileError):
            replace(get_role_profile("coder"), qualification_status="qualified")

    def test_matching_complete_synthetic_attestation_is_contract_valid(self) -> None:
        profile = complete_profile()
        validate_attestation(profile, attestation_for(profile))
        self.assertEqual(profile.qualification_status, "declared_unqualified")

    def test_missing_attestation_and_unbound_mandatory_pin_fail_closed(self) -> None:
        profile = complete_profile()
        with self.assertRaisesRegex(AdapterEvidenceError, "attestation is missing"):
            validate_attestation(profile, None)

        target_profile = get_role_profile("coder")
        with self.assertRaisesRegex(AdapterEvidenceError, "pin is missing"):
            validate_attestation(
                target_profile,
                attestation_for(complete_profile()),
            )

    def test_missing_and_mismatched_mandatory_attestations_fail(self) -> None:
        profile = complete_profile()
        matching = attestation_for(profile)

        with self.assertRaisesRegex(
            AdapterEvidenceError,
            "is missing: effective_effort",
        ):
            validate_attestation(profile, replace(matching, effective_effort=None))
        with self.assertRaisesRegex(
            AdapterEvidenceError,
            "mismatch: effective_model",
        ):
            validate_attestation(
                profile,
                replace(matching, effective_model="other-model"),
            )
        with self.assertRaisesRegex(AdapterEvidenceError, "reference is required"):
            validate_attestation(profile, replace(matching, evidence_reference=" "))

    def test_cli_version_is_required_per_attempt_but_not_fixed_by_initial_profile(
        self,
    ) -> None:
        profile = complete_profile()
        matching = attestation_for(profile)
        self.assertIsNone(profile.pins.executable_version)

        validate_attestation(
            profile,
            replace(matching, executable_version="newer-fixture-cli-version"),
        )
        with self.assertRaisesRegex(AdapterEvidenceError, "runtime attestation is missing"):
            validate_attestation(profile, replace(matching, executable_version=" "))

        explicitly_pinned = replace(
            profile,
            pins=replace(profile.pins, executable_version="approved-fixture-version"),
        )
        with self.assertRaisesRegex(AdapterEvidenceError, "mismatch: executable_version"):
            validate_attestation(
                explicitly_pinned,
                replace(matching, executable_version="newer-fixture-cli-version"),
            )

    def test_executable_host_and_configuration_pins_are_mandatory(self) -> None:
        profile = complete_profile()
        matching = attestation_for(profile)
        for field_name in (
            "executable_identity",
            "target_host_identity",
            "effective_configuration_fingerprint",
        ):
            with self.subTest(field=field_name):
                missing_observation = replace(matching, **{field_name: None})
                with self.assertRaisesRegex(
                    AdapterEvidenceError,
                    f"runtime attestation is missing: {field_name}",
                ):
                    validate_attestation(profile, missing_observation)

                mismatched_observation = replace(
                    matching,
                    **{field_name: f"different-{field_name}"},
                )
                with self.assertRaisesRegex(
                    AdapterEvidenceError,
                    f"runtime attestation mismatch: {field_name}",
                ):
                    validate_attestation(profile, mismatched_observation)

                missing_pin_profile = replace(
                    profile,
                    pins=replace(profile.pins, **{field_name: None}),
                )
                with self.assertRaisesRegex(
                    AdapterEvidenceError,
                    f"profile attestation pin is missing: {field_name}",
                ):
                    validate_attestation(missing_pin_profile, matching)

    def test_requested_and_effective_provider_model_and_effort_must_match(self) -> None:
        profile = complete_profile()
        matching = attestation_for(profile)
        for field_name in (
            "requested_provider",
            "effective_provider",
            "requested_model",
            "effective_model",
            "requested_effort",
            "effective_effort",
        ):
            with self.subTest(field=field_name):
                with self.assertRaisesRegex(
                    AdapterEvidenceError,
                    f"runtime attestation mismatch: {field_name}",
                ):
                    validate_attestation(
                        profile,
                        replace(matching, **{field_name: f"changed-{field_name}"}),
                    )

    def test_policy_evidence_requires_exact_verified_profile_binding(self) -> None:
        profile = complete_profile()
        matching = policy_evidence_for(profile)
        validate_policy_evidence(profile, matching)

        with self.assertRaisesRegex(AdapterEvidenceError, "policy evidence is missing"):
            validate_policy_evidence(profile, None)
        with self.assertRaisesRegex(AdapterEvidenceError, "not verified"):
            validate_policy_evidence(profile, replace(matching, verified=False))
        with self.assertRaisesRegex(AdapterEvidenceError, "ID does not match"):
            validate_policy_evidence(profile, replace(matching, policy_id="other"))
        with self.assertRaisesRegex(AdapterEvidenceError, "version does not match"):
            validate_policy_evidence(profile, replace(matching, policy_version=2))
        with self.assertRaisesRegex(AdapterEvidenceError, "scope does not match"):
            validate_policy_evidence(
                profile,
                replace(matching, permission_scope="broader-scope"),
            )
        with self.assertRaisesRegex(AdapterEvidenceError, "reference is required"):
            validate_policy_evidence(
                profile,
                replace(matching, evidence_reference=" "),
            )

    def test_profile_binding_version_is_positive_integer(self) -> None:
        with self.assertRaises(ProfileError):
            replace(get_role_profile("coder"), version=0)
        with self.assertRaises(ProfileError):
            replace(get_role_profile("coder").policy, version=0)


class EventCorrelationTests(unittest.TestCase):
    """Check exact identity, sequence, and terminal evidence correlation."""

    def setUp(self) -> None:
        self.identity = attempt_identity()
        self.events = [
            event(1, "session", '{"state":"started"}'),
            event(2, "tool", '{"name":"read_file"}'),
            event(3, "terminal", '{"status":"completed"}'),
        ]
        self.terminal = terminal_evidence()

    def test_fixture_events_and_terminal_correlate_to_exact_attempt(self) -> None:
        correlated = correlate_events_and_terminal(
            self.identity,
            self.events,
            self.terminal,
        )

        self.assertEqual(correlated.identity, self.identity)
        self.assertEqual([item.sequence for item in correlated.events], [1, 2, 3])
        self.assertEqual(correlated.terminal, self.terminal)
        self.assertEqual(correlated.late_events, ())
        self.assertEqual(correlated.qualification_status, "not_evaluated")
        with self.assertRaises(FrozenInstanceError):
            correlated.qualification_status = "qualified"  # type: ignore[misc]

    def test_exact_duplicate_is_idempotent_and_late_event_stays_audit_only(self) -> None:
        late = event(4, "tool", '{"name":"late_tool"}')
        correlated = correlate_events_and_terminal(
            self.identity,
            [self.events[0], self.events[1], self.events[2], self.events[2], late],
            self.terminal,
        )

        self.assertEqual(len(correlated.events), 3)
        self.assertEqual(correlated.late_events, (late,))
        self.assertEqual(correlated.terminal.status, "completed")

    def test_event_identity_must_match_every_attempt_field(self) -> None:
        for field, value in (
            ("run_id", "other-run"),
            ("attempt_id", "other-attempt"),
            ("role", "reviewer"),
            ("session_id", "other-session"),
            ("stream_id", "other-stream"),
        ):
            with self.subTest(field=field):
                wrong_identity = replace(self.identity, **{field: value})
                wrong_event = replace(self.events[0], identity=wrong_identity)
                with self.assertRaisesRegex(AdapterEvidenceError, "event identity"):
                    correlate_events_and_terminal(
                        self.identity,
                        [wrong_event, *self.events[1:]],
                        self.terminal,
                    )

    def test_terminal_identity_and_sequence_must_match_exact_terminal_event(self) -> None:
        wrong_identity = replace(self.identity, stream_id="other-stream")
        with self.assertRaisesRegex(AdapterEvidenceError, "terminal identity"):
            correlate_events_and_terminal(
                self.identity,
                self.events,
                replace(self.terminal, identity=wrong_identity),
            )
        with self.assertRaisesRegex(AdapterEvidenceError, "non-terminal event"):
            correlate_events_and_terminal(
                self.identity,
                self.events,
                replace(self.terminal, sequence=2),
            )
        with self.assertRaisesRegex(AdapterEvidenceError, "disagrees with event"):
            correlate_events_and_terminal(
                self.identity,
                self.events,
                replace(self.terminal, status="failed"),
            )

    def test_missing_terminal_or_incomplete_required_sequence_is_rejected(self) -> None:
        with self.assertRaisesRegex(AdapterEvidenceError, "terminal evidence is missing"):
            correlate_events_and_terminal(self.identity, self.events, None)
        with self.assertRaisesRegex(AdapterEvidenceError, "sequence.*incomplete"):
            correlate_events_and_terminal(
                self.identity,
                [self.events[0], self.events[2]],
                self.terminal,
            )

    def test_conflicting_duplicates_early_terminal_and_unknown_schema_fail(self) -> None:
        conflicting = replace(self.events[1], payload_json='{"name":"write_file"}')
        with self.assertRaisesRegex(AdapterEvidenceError, "conflicting duplicate"):
            correlate_events_and_terminal(
                self.identity,
                [*self.events, conflicting],
                self.terminal,
            )

        early_terminal = event(2, "terminal", '{"status":"completed"}')
        with self.assertRaisesRegex(AdapterEvidenceError, "earlier terminal"):
            correlate_events_and_terminal(
                self.identity,
                [self.events[0], early_terminal, self.events[2]],
                self.terminal,
            )

        unknown_schema = replace(self.events[0], schema_version=2)
        with self.assertRaisesRegex(AdapterEvidenceError, "unknown required event schema"):
            correlate_events_and_terminal(
                self.identity,
                [unknown_schema, *self.events[1:]],
                self.terminal,
            )

    def test_event_payload_must_be_a_json_object(self) -> None:
        with self.assertRaisesRegex(AdapterEvidenceError, "JSON object"):
            event(1, "tool", "[]")
        with self.assertRaisesRegex(AdapterEvidenceError, "valid JSON") as caught:
            event(1, "tool", '{"status":"failed","status":"completed"}')
        self.assertIsNone(caught.exception.__context__)
        with self.assertRaisesRegex(AdapterEvidenceError, "size limit"):
            event(1, "tool", '{"data":"' + "x" * MAX_EVENT_PAYLOAD_BYTES + '"}')

    def test_identity_sequence_and_event_count_limits_are_enforced(self) -> None:
        with self.assertRaisesRegex(AdapterEvidenceError, "size limit"):
            AttemptIdentity(
                run_id="r" * 513,
                attempt_id="attempt",
                role="coder",
                session_id="session",
                stream_id="stream",
            )
        with self.assertRaisesRegex(AdapterEvidenceError, "sequence exceeds"):
            event(MAX_CORRELATED_EVENTS + 1, "tool")
        with self.assertRaisesRegex(AdapterEvidenceError, "event count exceeds"):
            correlate_events_and_terminal(
                self.identity,
                [self.events[0]] * (MAX_CORRELATED_EVENTS + 1),
                self.terminal,
            )

    def test_aggregate_correlated_payload_limit_is_enforced(self) -> None:
        large_event = event(1, "tool", '{"data":"' + "x" * 60_000 + '"}')
        repeated = [large_event] * (
            MAX_CORRELATED_PAYLOAD_BYTES // 60_000 + 1
        )
        with self.assertRaisesRegex(AdapterEvidenceError, "payload exceeds its limit"):
            correlate_events_and_terminal(
                self.identity,
                repeated,
                self.terminal,
            )


if __name__ == "__main__":
    unittest.main()
