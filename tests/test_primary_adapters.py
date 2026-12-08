"""Combined role-binding fixtures for the two initial primary adapters.

All identities and observations in this module are synthetic. The tests check
that evidence records can be tied together across profile, session, candidate,
policy, host and attempt contracts; they do not exercise a provider or qualify
a production launch mode.
"""

from __future__ import annotations

from dataclasses import asdict, replace
import unittest

from peach.adapters.base import (
    AdapterEvidenceError,
    AttemptIdentity,
    NormalizedEvent,
    PolicyEvidence,
    RuntimeAttestation,
    TerminalEvidence,
    correlate_events_and_terminal,
    validate_attestation,
    validate_policy_evidence,
)
from peach.profiles import RoleProfile, get_role_profile
from peach.sessions import SessionContractError, SessionEvidence, SessionScope

_TARGETS = (
    ("coder", "codex", "exec", "openai", "gpt-6-luna", "xhigh"),
    (
        "reviewer",
        "github-copilot-cli",
        "prompt",
        "github-copilot",
        "mai-code-2-flash",
        "max",
    ),
)
_CANDIDATE_DIGEST = "a" * 64


def _fixture_profile(role: str, provider: str) -> RoleProfile:
    """Fill unknown pins with visibly synthetic values for one role fixture."""
    profile = get_role_profile(role)
    pins = replace(
        profile.pins,
        executable_identity=f"fixture:{role}:executable-sha256:1234",
        requested_provider=provider,
        account_reference=f"fixture:{role}:account",
        target_host_identity="fixture:host",
        effective_configuration_fingerprint=f"fixture:{role}:config-sha256:5678",
        isolation_mode=(
            "fixture-managed-worktree"
            if role == "coder"
            else "fixture-copilot-native-sandbox"
        ),
    )
    return replace(profile, pins=pins)


def _attestation(profile: RoleProfile) -> RuntimeAttestation:
    """Return a complete but non-authoritative fixture observation."""
    pins = asdict(profile.pins)
    pins["executable_version"] = "fixture-cli-version"
    provider = pins.pop("requested_provider")
    model = pins.pop("requested_model")
    effort = pins.pop("requested_effort")
    return RuntimeAttestation(
        **pins,
        requested_provider=provider,
        effective_provider=provider,
        requested_model=model,
        effective_model=model,
        requested_effort=effort,
        effective_effort=effort,
        source="fixture",
        evidence_reference=f"fixture://{profile.role}/attestation/1",
    )


def _policy_evidence(profile: RoleProfile) -> PolicyEvidence:
    """Return exact profile policy evidence with fixture-only provenance."""
    return PolicyEvidence(
        policy_id=profile.policy.policy_id,
        policy_version=profile.policy.version,
        permission_scope=profile.policy.permission_scope,
        verified=True,
        source="fixture",
        evidence_reference=f"fixture://{profile.role}/effective-policy/1",
    )


def _scope(profile: RoleProfile) -> SessionScope:
    """Bind a fixture session to a candidate, worktree, host and policy."""
    return SessionScope(
        account_reference=profile.pins.account_reference or "",
        session_store_identity=f"fixture:{profile.role}:session-store",
        workspace_identity=f"fixture:{profile.role}:managed-worktree",
        host_identity=profile.pins.target_host_identity or "",
        profile_id=profile.profile_id,
        profile_version=profile.version,
        checkpoint_id=f"fixture:{profile.role}:candidate:{_CANDIDATE_DIGEST}",
        revision=f"sha256:{_CANDIDATE_DIGEST}",
        policy_id=profile.policy.policy_id,
        policy_version=profile.policy.version,
        permission_scope=profile.policy.permission_scope,
    )


def _attempt(profile: RoleProfile) -> AttemptIdentity:
    """Build the fixture run/attempt/session/stream identity tuple."""
    session_id = (
        "a63a8504-1067-4a3d-9c8f-64a85ec9e5d7"
        if profile.role == "coder"
        else "a11ce000-0000-4000-8000-000000000001"
    )
    return AttemptIdentity(
        run_id=f"fixture:{profile.role}:run-1",
        attempt_id=f"fixture:{profile.role}:attempt-1",
        role=profile.role,
        session_id=session_id,
        stream_id=f"fixture:{profile.role}:stream-1",
    )


class PrimaryAdapterEvidenceFixtureTests(unittest.TestCase):
    """Exercise combined synthetic evidence bindings for Codex and Copilot."""

    def test_declared_targets_remain_unqualified(self) -> None:
        """Profiles retain the intended mode and remain explicitly unqualified."""
        for role, harness, mode, provider, model, effort in _TARGETS:
            with self.subTest(role=role):
                profile = get_role_profile(role)
                self.assertEqual(profile.harness, harness)
                self.assertEqual(profile.pins.interface, mode)
                self.assertIsNone(profile.pins.executable_version)
                self.assertEqual(profile.pins.requested_model, model)
                self.assertEqual(profile.pins.requested_effort, effort)
                self.assertIsNone(profile.pins.requested_provider)
                self.assertIsNone(profile.pins.account_reference)
                self.assertIsNone(profile.pins.executable_identity)
                self.assertIsNone(profile.pins.target_host_identity)
                self.assertIsNone(profile.pins.effective_configuration_fingerprint)
                self.assertIsNone(profile.pins.isolation_mode)
                self.assertEqual(profile.qualification_status, "declared_unqualified")

                fixture = _fixture_profile(role, provider)
                attestation = _attestation(fixture)
                validate_attestation(fixture, attestation)
                validate_policy_evidence(fixture, _policy_evidence(fixture))
                self.assertEqual(attestation.source, "fixture")

    def test_fixture_record_binds_profile_policy_session_candidate_and_attempt(
        self,
    ) -> None:
        """A valid fixture record joins every required identity dimension."""
        for role, _, _, provider, _, _ in _TARGETS:
            with self.subTest(role=role):
                profile = _fixture_profile(role, provider)
                attestation = _attestation(profile)
                policy = _policy_evidence(profile)
                scope = _scope(profile)
                identity = _attempt(profile)
                session = SessionEvidence(
                    native_session_id=identity.session_id,
                    scope=scope,
                    verified=True,
                    source="fixture",
                    evidence_reference=f"fixture://{role}/session-history/1",
                )

                validate_attestation(profile, attestation)
                validate_policy_evidence(profile, policy)
                session.require_exact(identity.session_id, scope)
                self.assertEqual(scope.account_reference, attestation.account_reference)
                self.assertEqual(scope.host_identity, attestation.target_host_identity)
                self.assertEqual(scope.profile_id, profile.profile_id)
                self.assertEqual(scope.profile_version, profile.version)
                self.assertEqual(scope.policy_id, policy.policy_id)
                self.assertEqual(scope.policy_version, policy.policy_version)
                self.assertEqual(scope.permission_scope, policy.permission_scope)
                self.assertEqual(
                    scope.checkpoint_id,
                    f"fixture:{role}:candidate:{_CANDIDATE_DIGEST}",
                )
                self.assertEqual(scope.revision, f"sha256:{_CANDIDATE_DIGEST}")
                self.assertEqual(identity.role, role)
                self.assertEqual(session.source, "fixture")

                events = (
                    NormalizedEvent(
                        identity,
                        1,
                        "session",
                        '{"native_session_id":"%s"}' % identity.session_id,
                        f"fixture://{role}/events/1",
                    ),
                    NormalizedEvent(
                        identity,
                        2,
                        "tool",
                        '{"action":"read_candidate","source":"fixture"}',
                        f"fixture://{role}/events/2",
                    ),
                    NormalizedEvent(
                        identity,
                        3,
                        "terminal",
                        '{"status":"completed"}',
                        f"fixture://{role}/events/3",
                    ),
                )
                terminal = TerminalEvidence(
                    identity,
                    3,
                    "completed",
                    f"fixture://{role}/events/3",
                )
                correlated = correlate_events_and_terminal(identity, events, terminal)
                self.assertEqual(correlated.identity, identity)
                self.assertEqual(correlated.qualification_status, "not_evaluated")

    def test_every_attestation_identity_mismatch_blocks_the_fixture(self) -> None:
        """Keep fixed pins exact while retaining CLI version per attempt."""
        for role, _, _, provider, _, _ in _TARGETS:
            profile = _fixture_profile(role, provider)
            attestation = _attestation(profile)
            mismatches = (
                ("executable", "other-cli"),
                ("executable_identity", "fixture:other-executable"),
                ("interface", "other-mode"),
                ("requested_provider", "other-provider"),
                ("effective_provider", "other-provider"),
                ("requested_model", "other-model"),
                ("effective_model", "other-model"),
                ("requested_effort", "other-effort"),
                ("effective_effort", "other-effort"),
                ("account_reference", "fixture:other-account"),
                ("billing_class", "other-billing"),
                ("target_host_identity", "fixture:other-host"),
                (
                    "effective_configuration_fingerprint",
                    "fixture:other-config",
                ),
                ("isolation_mode", "fixture:other-isolation"),
                ("adapter_protocol_version", "other-protocol"),
            )
            for field, value in mismatches:
                with self.subTest(role=role, field=field):
                    with self.assertRaises(AdapterEvidenceError):
                        validate_attestation(
                            profile,
                            replace(attestation, **{field: value}),
                        )

    def test_resume_history_and_events_reject_scope_or_attempt_rebinding(self) -> None:
        """A session or stream cannot be moved to another candidate attempt."""
        profile = _fixture_profile("reviewer", "github-copilot")
        scope = _scope(profile)
        identity = _attempt(profile)
        session = SessionEvidence(
            native_session_id=identity.session_id,
            scope=scope,
            verified=True,
            source="fixture",
            evidence_reference="fixture://reviewer/session-history/1",
        )
        for field, value in (
            ("account_reference", "fixture:other-account"),
            ("session_store_identity", "fixture:other-session-store"),
            ("workspace_identity", "fixture:other-worktree"),
            ("host_identity", "fixture:other-host"),
            ("profile_id", "fixture:other-profile"),
            ("profile_version", 2),
            ("checkpoint_id", "fixture:other-candidate"),
            ("revision", "sha256:" + "b" * 64),
            ("policy_id", "fixture:other-policy"),
            ("policy_version", 2),
            ("permission_scope", "fixture:broader-policy"),
        ):
            with self.subTest(scope_field=field):
                with self.assertRaises(SessionContractError):
                    session.require_exact(
                        identity.session_id,
                        replace(scope, **{field: value}),
                    )

        events = (
            NormalizedEvent(
                identity,
                1,
                "session",
                '{"native_session_id":"%s"}' % identity.session_id,
                "fixture://reviewer/events/1",
            ),
            NormalizedEvent(
                identity,
                2,
                "terminal",
                '{"status":"completed"}',
                "fixture://reviewer/events/2",
            ),
        )
        terminal = TerminalEvidence(
            identity, 2, "completed", "fixture://reviewer/events/2"
        )
        for field, value in (
            ("run_id", "fixture:other-run"),
            ("attempt_id", "fixture:other-attempt"),
            ("role", "coder"),
            ("session_id", "fixture-session-other"),
            ("stream_id", "fixture:other-stream"),
        ):
            with self.subTest(attempt_field=field):
                wrong_identity = replace(identity, **{field: value})
                wrong_event = replace(events[0], identity=wrong_identity)
                with self.assertRaises(AdapterEvidenceError):
                    correlate_events_and_terminal(
                        identity,
                        (wrong_event, events[1]),
                        terminal,
                    )


if __name__ == "__main__":
    unittest.main()
