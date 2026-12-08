"""Fixture contracts for Codex session, policy, and event boundaries.

All records in this module are synthetic. Passing these tests does not
establish V-01, V-08, POC-07/I-O, product isolation, or provider qualification.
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
)
from peach.adapters.codex import (
    CODEX_HANDOVER_POLICY,
    CodexAdapter,
    CodexAdapterError,
    CodexPhaseEvidence,
)
from peach.profiles import RoleProfile, get_role_profile
from peach.sessions import (
    HandoverPacket,
    HandoverReceipt,
    PhaseAuthorization,
    SessionContractError,
    SessionEvidence,
    SessionScope,
    verify_handover_receipt,
)

NATIVE_SESSION_ID = "a63a8504-1067-4a3d-9c8f-64a85ec9e5d7"
HANDOVER_ID = "bb1a8504-1067-4a3d-9c8f-64a85ec9e5d7"
OTHER_SESSION_ID = "cc2a8504-1067-4a3d-9c8f-64a85ec9e5d7"
CANDIDATE_DIGEST = "a" * 64


def complete_profile() -> RoleProfile:
    """Return a fully pinned Codex profile for synthetic evidence only."""
    profile = get_role_profile("coder")
    pins = replace(
        profile.pins,
        executable_identity="fixture-codex-sha256:1234",
        requested_provider="openai",
        account_reference="fixture-account-1",
        target_host_identity="fixture-host-1",
        effective_configuration_fingerprint="fixture-config-sha256:5678",
        isolation_mode="fixture-workspace-write",
    )
    return replace(profile, pins=pins)


def scope_for(profile: RoleProfile) -> SessionScope:
    """Return a synthetic exact checkpoint binding for ``profile``."""
    return SessionScope(
        account_reference=profile.pins.account_reference or "",
        session_store_identity="fixture-codex-store:device-1:inode-3",
        workspace_identity="fixture-worktree:device-1:inode-2",
        host_identity=profile.pins.target_host_identity or "",
        profile_id=profile.profile_id,
        profile_version=profile.version,
        checkpoint_id="checkpoint-7",
        revision="candidate-revision-9",
        policy_id=profile.policy.policy_id,
        policy_version=profile.policy.version,
        permission_scope=profile.policy.permission_scope,
    )


def attestation_for(profile: RoleProfile) -> RuntimeAttestation:
    """Build complete matching fixture attestation for a role profile."""
    pins = asdict(profile.pins)
    pins["executable_version"] = pins["executable_version"] or "fixture-codex-version"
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
        evidence_reference="fixture://codex/attestation/1",
    )


def policy_evidence_for(
    policy_id: str,
    version: int,
    permission_scope: str,
) -> PolicyEvidence:
    """Return matching synthetic verified evidence for one policy binding."""
    return PolicyEvidence(
        policy_id=policy_id,
        policy_version=version,
        permission_scope=permission_scope,
        verified=True,
        source="fixture",
        evidence_reference="fixture://codex/policy/1",
    )


def session_evidence(
    scope: SessionScope,
    session_id: str = NATIVE_SESSION_ID,
) -> SessionEvidence:
    """Return a fixture history observation for an exact native session."""
    return SessionEvidence(
        native_session_id=session_id,
        scope=scope,
        verified=True,
        source="fixture",
        evidence_reference="fixture://codex/history/1",
    )


def phase_inputs(
    profile: RoleProfile,
    scope: SessionScope,
    phase: str = "implementation",
) -> tuple[PolicyEvidence, PhaseAuthorization, CodexPhaseEvidence]:
    """Build phase authorization and observation fixtures for Codex."""
    if phase == "handover":
        policy = CODEX_HANDOVER_POLICY
        config_fingerprint = "fixture-handover-config-sha256:99"
        isolation_mode = "read-only"
    else:
        policy = profile.policy
        config_fingerprint = (
            profile.pins.effective_configuration_fingerprint or ""
        )
        isolation_mode = profile.pins.isolation_mode or ""
    policy_evidence = policy_evidence_for(
        policy.policy_id,
        policy.version,
        policy.permission_scope,
    )
    authorization = PhaseAuthorization(
        phase=phase,  # type: ignore[arg-type]
        scope=scope,
        policy=policy,
        effective_configuration_fingerprint=config_fingerprint,
        isolation_mode=isolation_mode,
        authorized=True,
        source="fixture",
        evidence_reference=f"fixture://codex/phase-auth/{phase}",
    )
    observation = CodexPhaseEvidence(
        phase=phase,  # type: ignore[arg-type]
        profile_id=profile.profile_id,
        profile_version=profile.version,
        scope=scope,
        policy=policy,
        effective_configuration_fingerprint=config_fingerprint,
        isolation_mode=isolation_mode,
        verified=True,
        source="fixture",
        evidence_reference=f"fixture://codex/phase/{phase}",
    )
    return policy_evidence, authorization, observation


def handover_packet(scope: SessionScope) -> HandoverPacket:
    """Create a minimal, exact-scope synthetic handover packet."""
    return HandoverPacket(
        handover_id=HANDOVER_ID,
        source_session_id=NATIVE_SESSION_ID,
        source_scope=scope,
        recipient_scope=scope,
        candidate_digest=CANDIDATE_DIGEST,
        payload_json=(
            '{"open_findings":[],"step":"fixture-step",'
            '"task":"read the approved context"}'
        ),
    )


def handover_source_history(packet: HandoverPacket) -> SessionEvidence:
    """Return a verified fixture observation for the packet's source session."""
    return SessionEvidence(
        native_session_id=packet.source_session_id,
        scope=packet.source_scope,
        verified=True,
        source="fixture",
        evidence_reference="fixture://codex/source-history/1",
    )


def handover_receipt_for(
    packet: HandoverPacket,
    *,
    acknowledged: bool = True,
) -> HandoverReceipt:
    """Return the fixture receipt for the packet's exact delivery scope."""
    return HandoverReceipt(
        handover_id=packet.handover_id,
        handover_digest=packet.digest,
        candidate_digest=packet.candidate_digest,
        recipient_scope=packet.recipient_scope,
        acknowledged=acknowledged,
        source="fixture",
        evidence_reference="fixture://codex/handover-receipt/1",
    )


def event(
    identity: AttemptIdentity,
    sequence: int,
    kind: str,
    payload: str,
    source_reference: str,
) -> NormalizedEvent:
    """Build one normalized Codex event fixture."""
    return NormalizedEvent(
        identity=identity,
        sequence=sequence,
        kind=kind,  # type: ignore[arg-type]
        payload_json=payload,
        source_reference=source_reference,
    )


class CodexFreshAndResumeTests(unittest.TestCase):
    """Check new-session creation and exact, no-fallback resume contracts."""

    def setUp(self) -> None:
        self.adapter = CodexAdapter()
        self.profile = complete_profile()
        self.scope = scope_for(self.profile)
        self.attestation = attestation_for(self.profile)
        (
            self.policy_evidence,
            self.authorization,
            self.phase_evidence,
        ) = phase_inputs(self.profile, self.scope)

    def prepare_resume(
        self,
        *,
        session_id: str = NATIVE_SESSION_ID,
        evidence: SessionEvidence | None = None,
        scope: SessionScope | None = None,
    ):
        """Prepare a fixture resume with overridable exact-binding fields."""
        expected_scope = scope or self.scope
        return self.adapter.prepare_resume(
            profile=self.profile,
            scope=expected_scope,
            phase="fix",
            requested_session_id=session_id,
            session_evidence=(
                evidence if evidence is not None else session_evidence(expected_scope)
            ),
            attestation=self.attestation,
            policy_evidence=self.policy_evidence,
            phase_authorization=replace(
                self.authorization,
                phase="fix",
                evidence_reference="fixture://codex/phase-auth/fix",
            ),
            phase_evidence=replace(
                self.phase_evidence,
                phase="fix",
                evidence_reference="fixture://codex/phase/fix",
            ),
        )

    def test_fresh_operation_explicitly_creates_without_a_session_id(self) -> None:
        operation = self.adapter.prepare_fresh(
            profile=self.profile,
            scope=self.scope,
            phase="implementation",
            attestation=self.attestation,
            policy_evidence=self.policy_evidence,
            phase_authorization=self.authorization,
            phase_evidence=self.phase_evidence,
        )

        self.assertEqual(operation.action, "fresh")
        self.assertIsNone(operation.session_id)
        self.assertTrue(operation.creates_new_session)
        self.assertFalse(operation.create_on_resume_miss)
        self.assertFalse(operation.launch_eligible)
        self.assertEqual(operation.qualification_status, "not_evaluated")
        self.assertEqual(operation.requested_provider, "openai")
        self.assertEqual(operation.effective_provider, "openai")
        self.assertEqual(operation.requested_model, "gpt-6-luna")
        self.assertEqual(operation.effective_model, "gpt-6-luna")
        self.assertEqual(operation.requested_effort, "xhigh")
        self.assertEqual(operation.effective_effort, "xhigh")
        self.assertEqual(len(operation.evidence_references), 4)

    def test_exact_resume_keeps_full_id_and_disables_creation_on_miss(self) -> None:
        operation = self.prepare_resume()

        self.assertEqual(operation.action, "resume")
        self.assertEqual(operation.session_id, NATIVE_SESSION_ID)
        self.assertFalse(operation.creates_new_session)
        self.assertFalse(operation.create_on_resume_miss)
        self.assertFalse(operation.launch_eligible)
        self.assertIn(
            "fixture://codex/history/1",
            operation.evidence_references,
        )

    def test_missing_wrong_or_truncated_native_ids_are_rejected(self) -> None:
        for session_id in (None, "", NATIVE_SESSION_ID[:20], OTHER_SESSION_ID):
            with self.subTest(session_id=session_id):
                with self.assertRaises(CodexAdapterError):
                    self.prepare_resume(
                        session_id=session_id,  # type: ignore[arg-type]
                        evidence=session_evidence(self.scope),
                    )

    def test_resume_miss_never_falls_back_to_fresh_creation(self) -> None:
        with self.assertRaisesRegex(CodexAdapterError, "history evidence is missing"):
            self.adapter.prepare_resume(
                profile=self.profile,
                scope=self.scope,
                phase="fix",
                requested_session_id=NATIVE_SESSION_ID,
                session_evidence=None,
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=replace(self.authorization, phase="fix"),
                phase_evidence=replace(self.phase_evidence, phase="fix"),
            )

    def test_wrong_session_account_workspace_profile_checkpoint_revision_and_policy_fail(
        self,
    ) -> None:
        for field, value in (
            ("account_reference", "other-account"),
            ("session_store_identity", "other-codex-store"),
            ("workspace_identity", "other-worktree"),
            ("host_identity", "other-host"),
            ("profile_id", "other-profile"),
            ("profile_version", 2),
            ("checkpoint_id", "other-checkpoint"),
            ("revision", "other-revision"),
            ("policy_id", "other-policy"),
            ("policy_version", 2),
            ("permission_scope", "broader-policy"),
        ):
            with self.subTest(field=field):
                wrong_scope = replace(self.scope, **{field: value})
                with self.assertRaises(CodexAdapterError):
                    self.prepare_resume(
                        evidence=session_evidence(wrong_scope),
                    )

    def test_unverified_session_record_fails_closed(self) -> None:
        unverified = replace(session_evidence(self.scope), verified=False)
        with self.assertRaisesRegex(CodexAdapterError, "not verified"):
            self.prepare_resume(evidence=unverified)

    def test_real_declared_profile_fails_closed_on_unset_mandatory_pins(self) -> None:
        declared = get_role_profile("coder")
        declared_scope = scope_for(replace(
            declared,
            pins=replace(
                declared.pins,
                account_reference="fixture-account-1",
                target_host_identity="fixture-host-1",
            ),
        ))
        with self.assertRaises(AdapterEvidenceError):
            self.adapter.prepare_fresh(
                profile=declared,
                scope=declared_scope,
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=self.authorization,
                phase_evidence=self.phase_evidence,
            )

    def test_replacement_profile_and_changed_codex_target_pins_are_rejected(
        self,
    ) -> None:
        replacements = (
            {"profile_id": "caller-selected-codex"},
            {"version": 2},
            {"pins": replace(self.profile.pins, executable="other-codex")},
            {"pins": replace(self.profile.pins, requested_model="other-model")},
            {"pins": replace(self.profile.pins, requested_effort="high")},
        )
        for changes in replacements:
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(
                    CodexAdapterError,
                    "registered target|target pin",
                ):
                    self.adapter.prepare_fresh(
                        profile=replace(self.profile, **changes),
                        scope=self.scope,
                        phase="implementation",
                        attestation=self.attestation,
                        policy_evidence=self.policy_evidence,
                        phase_authorization=self.authorization,
                        phase_evidence=self.phase_evidence,
                    )


class CodexAttestationAndPhaseTests(unittest.TestCase):
    """Check mandatory runtime pins and authorized phase-specific policy."""

    def setUp(self) -> None:
        self.adapter = CodexAdapter()
        self.profile = complete_profile()
        self.scope = scope_for(self.profile)
        self.attestation = attestation_for(self.profile)
        (
            self.policy_evidence,
            self.authorization,
            self.phase_evidence,
        ) = phase_inputs(self.profile, self.scope)

    def test_missing_and_mismatched_runtime_evidence_fails_closed(self) -> None:
        with self.assertRaisesRegex(AdapterEvidenceError, "attestation is missing"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="implementation",
                attestation=None,  # type: ignore[arg-type]
                policy_evidence=self.policy_evidence,
                phase_authorization=self.authorization,
                phase_evidence=self.phase_evidence,
            )
        for field in (
            "executable",
            "executable_identity",
            "executable_version",
            "interface",
            "target_host_identity",
            "effective_configuration_fingerprint",
            "account_reference",
            "billing_class",
            "isolation_mode",
            "adapter_protocol_version",
        ):
            with self.subTest(field=field):
                with self.assertRaises(AdapterEvidenceError):
                    self.adapter.prepare_fresh(
                        profile=self.profile,
                        scope=self.scope,
                        phase="implementation",
                        attestation=replace(self.attestation, **{field: None}),
                        policy_evidence=self.policy_evidence,
                        phase_authorization=self.authorization,
                        phase_evidence=self.phase_evidence,
                    )

    def test_requested_and_effective_provider_model_and_effort_must_match(self) -> None:
        for field in (
            "requested_provider",
            "effective_provider",
            "requested_model",
            "effective_model",
            "requested_effort",
            "effective_effort",
        ):
            with self.subTest(field=field):
                with self.assertRaises(AdapterEvidenceError):
                    self.adapter.prepare_fresh(
                        profile=self.profile,
                        scope=self.scope,
                        phase="implementation",
                        attestation=replace(
                            self.attestation,
                            **{field: f"mismatch-{field}"},
                        ),
                        policy_evidence=self.policy_evidence,
                        phase_authorization=self.authorization,
                        phase_evidence=self.phase_evidence,
                    )

    def test_runtime_overlay_cannot_qualify_unset_registered_target_pins(self) -> None:
        runtime_attestation = replace(
            self.attestation,
            source="runtime",
            evidence_reference="runtime://codex/attestation/1",
        )
        runtime_policy = replace(
            self.policy_evidence,
            source="runtime",
            evidence_reference="runtime://codex/policy/1",
        )
        runtime_authorization = replace(
            self.authorization,
            source="runtime",
            evidence_reference="runtime://codex/phase-auth/1",
        )
        runtime_phase = replace(
            self.phase_evidence,
            source="runtime",
            evidence_reference="runtime://codex/phase/1",
        )
        with self.assertRaisesRegex(
            CodexAdapterError,
            "registered Codex target remains unqualified",
        ):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="implementation",
                attestation=runtime_attestation,
                policy_evidence=runtime_policy,
                phase_authorization=runtime_authorization,
                phase_evidence=runtime_phase,
            )

    def test_account_and_effective_policy_must_match_exact_scope(self) -> None:
        with self.assertRaisesRegex(CodexAdapterError, "account does not match"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=replace(self.scope, account_reference="other-account"),
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=self.authorization,
                phase_evidence=self.phase_evidence,
            )
        wrong_host_scope = replace(self.scope, host_identity="other-host")
        with self.assertRaisesRegex(CodexAdapterError, "host does not match"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=wrong_host_scope,
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=replace(
                    self.authorization,
                    scope=wrong_host_scope,
                ),
                phase_evidence=replace(
                    self.phase_evidence,
                    scope=wrong_host_scope,
                ),
            )
        with self.assertRaises(AdapterEvidenceError):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=replace(
                    self.policy_evidence,
                    permission_scope="broader-workspace",
                ),
                phase_authorization=self.authorization,
                phase_evidence=self.phase_evidence,
            )

    def test_unauthorized_or_mismatched_phase_override_is_rejected(self) -> None:
        with self.assertRaisesRegex(CodexAdapterError, "unauthorized"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=replace(self.authorization, authorized=False),
                phase_evidence=self.phase_evidence,
            )
        with self.assertRaisesRegex(CodexAdapterError, "configuration is not"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=replace(
                    self.authorization,
                    effective_configuration_fingerprint="unapproved-config",
                ),
                phase_evidence=replace(
                    self.phase_evidence,
                    effective_configuration_fingerprint="unapproved-config",
                ),
            )
        with self.assertRaisesRegex(CodexAdapterError, "phase authorization"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="implementation",
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=replace(
                    self.authorization,
                    policy=CODEX_HANDOVER_POLICY,
                ),
                phase_evidence=self.phase_evidence,
            )
        with self.assertRaisesRegex(CodexAdapterError, "fresh Codex phase"):
            self.adapter.prepare_fresh(
                profile=self.profile,
                scope=self.scope,
                phase="fix",  # type: ignore[arg-type]
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=self.authorization,
                phase_evidence=self.phase_evidence,
            )

    def test_handover_requires_read_only_policy_and_matching_phase_evidence(self) -> None:
        packet = handover_packet(self.scope)
        handover_policy, authorization, evidence = phase_inputs(
            self.profile,
            self.scope,
            phase="handover",
        )
        operation = self.adapter.prepare_handover(
            profile=self.profile,
            scope=self.scope,
            handover_packet=packet,
            attestation=self.attestation,
            policy_evidence=handover_policy,
            phase_authorization=authorization,
            phase_evidence=evidence,
            handover_source_evidence=handover_source_history(packet),
            handover_receipt=handover_receipt_for(packet),
        )
        self.assertEqual(operation.phase, "handover")
        self.assertEqual(operation.isolation_mode, "read-only")
        self.assertEqual(operation.effective_policy, CODEX_HANDOVER_POLICY)
        self.assertEqual(operation.handover_id, packet.handover_id)
        self.assertEqual(operation.handover_digest, packet.digest)
        self.assertFalse(operation.launch_eligible)
        self.assertIn(
            "fixture://codex/source-history/1",
            operation.evidence_references,
        )
        self.assertIn(
            "fixture://codex/handover-receipt/1",
            operation.evidence_references,
        )

        resumed = self.adapter.prepare_handover(
            profile=self.profile,
            scope=self.scope,
            handover_packet=packet,
            attestation=self.attestation,
            policy_evidence=handover_policy,
            phase_authorization=authorization,
            phase_evidence=evidence,
            handover_source_evidence=handover_source_history(packet),
            handover_receipt=handover_receipt_for(packet),
            requested_session_id=NATIVE_SESSION_ID,
            session_evidence=session_evidence(self.scope),
        )
        self.assertEqual(resumed.action, "resume")
        self.assertEqual(resumed.session_id, NATIVE_SESSION_ID)
        self.assertEqual(resumed.isolation_mode, "read-only")

        with self.assertRaisesRegex(CodexAdapterError, "read-only"):
            self.adapter.prepare_handover(
                profile=self.profile,
                scope=self.scope,
                handover_packet=packet,
                attestation=self.attestation,
                policy_evidence=handover_policy,
                phase_authorization=replace(authorization, isolation_mode="workspace-write"),
                phase_evidence=replace(evidence, isolation_mode="workspace-write"),
                handover_source_evidence=handover_source_history(packet),
                handover_receipt=handover_receipt_for(packet),
            )

    def test_handover_packet_recipient_is_exact_and_receipt_is_bound(self) -> None:
        packet = handover_packet(self.scope)
        other_scope = replace(self.scope, revision="different-target-revision")
        policy, authorization, evidence = phase_inputs(
            self.profile,
            self.scope,
            phase="handover",
        )
        with self.assertRaisesRegex(CodexAdapterError, "recipient scope"):
            self.adapter.prepare_handover(
                profile=self.profile,
                scope=other_scope,
                handover_packet=packet,
                attestation=self.attestation,
                policy_evidence=policy,
                phase_authorization=replace(authorization, scope=other_scope),
                phase_evidence=replace(evidence, scope=other_scope),
                handover_source_evidence=handover_source_history(packet),
                handover_receipt=handover_receipt_for(packet),
            )
        wrong_source_scope = replace(
            packet.source_scope,
            checkpoint_id="unrelated-source-checkpoint",
        )
        with self.assertRaisesRegex(CodexAdapterError, "source mismatch"):
            self.adapter.prepare_handover(
                profile=self.profile,
                scope=self.scope,
                handover_packet=packet,
                attestation=self.attestation,
                policy_evidence=policy,
                phase_authorization=authorization,
                phase_evidence=evidence,
                handover_source_evidence=session_evidence(
                    wrong_source_scope,
                    packet.source_session_id,
                ),
                handover_receipt=handover_receipt_for(packet),
            )

        receipt = handover_receipt_for(packet)
        verify_handover_receipt(packet, receipt, self.scope)
        with self.assertRaisesRegex(SessionContractError, "digest does not match"):
            verify_handover_receipt(
                packet,
                replace(receipt, handover_digest="b" * 64),
                self.scope,
            )

    def test_handover_preparation_requires_an_exact_acknowledged_receipt(self) -> None:
        packet = handover_packet(self.scope)
        policy, authorization, evidence = phase_inputs(
            self.profile,
            self.scope,
            phase="handover",
        )
        source_evidence = handover_source_history(packet)
        valid_receipt = handover_receipt_for(packet)
        wrong_recipient = replace(
            self.scope,
            revision="other-recipient-revision",
        )
        invalid_receipts = (
            None,
            replace(valid_receipt, acknowledged=False),
            replace(valid_receipt, handover_id=OTHER_SESSION_ID),
            replace(valid_receipt, handover_digest="b" * 64),
            replace(valid_receipt, candidate_digest="c" * 64),
            replace(valid_receipt, recipient_scope=wrong_recipient),
        )
        source_mismatch = replace(valid_receipt, source="runtime")
        for entry_point in ("fresh", "resume"):
            for receipt in (*invalid_receipts, source_mismatch):
                with self.subTest(entry_point=entry_point, receipt=receipt):
                    with self.assertRaises(CodexAdapterError):
                        if entry_point == "fresh":
                            self.adapter.prepare_fresh(
                                profile=self.profile,
                                scope=self.scope,
                                phase="handover",
                                attestation=self.attestation,
                                policy_evidence=policy,
                                phase_authorization=authorization,
                                phase_evidence=evidence,
                                handover_packet=packet,
                                handover_source_evidence=source_evidence,
                                handover_receipt=receipt,  # type: ignore[arg-type]
                            )
                        else:
                            self.adapter.prepare_resume(
                                profile=self.profile,
                                scope=self.scope,
                                phase="handover",
                                requested_session_id=NATIVE_SESSION_ID,
                                session_evidence=session_evidence(self.scope),
                                attestation=self.attestation,
                                policy_evidence=policy,
                                phase_authorization=authorization,
                                phase_evidence=evidence,
                                handover_packet=packet,
                                handover_source_evidence=source_evidence,
                                handover_receipt=receipt,  # type: ignore[arg-type]
                            )

    def test_handover_policy_cannot_be_used_for_fix_and_fix_policy_cannot_handover(
        self,
    ) -> None:
        packet = handover_packet(self.scope)
        handover_policy, handover_auth, handover_evidence = phase_inputs(
            self.profile,
            self.scope,
            phase="handover",
        )
        with self.assertRaisesRegex(AdapterEvidenceError, "ID does not match"):
            self.adapter.prepare_resume(
                profile=self.profile,
                scope=self.scope,
                phase="fix",
                requested_session_id=NATIVE_SESSION_ID,
                session_evidence=session_evidence(self.scope),
                attestation=self.attestation,
                policy_evidence=handover_policy,
                phase_authorization=replace(handover_auth, phase="fix"),
                phase_evidence=replace(handover_evidence, phase="fix"),
            )
        with self.assertRaisesRegex(CodexAdapterError, "phase policy"):
            self.adapter.prepare_handover(
                profile=self.profile,
                scope=self.scope,
                handover_packet=packet,
                attestation=self.attestation,
                policy_evidence=self.policy_evidence,
                phase_authorization=replace(
                    self.authorization,
                    phase="handover",
                ),
                phase_evidence=replace(
                    self.phase_evidence,
                    phase="handover",
                ),
                handover_source_evidence=handover_source_history(packet),
                handover_receipt=handover_receipt_for(packet),
            )


class CodexTerminalProvenanceTests(unittest.TestCase):
    """Check native thread-start and correlated terminal provenance."""

    def setUp(self) -> None:
        self.adapter = CodexAdapter()
        self.identity = AttemptIdentity(
            run_id="fixture-run-01",
            attempt_id="fixture-attempt-04",
            role="coder",
            session_id=NATIVE_SESSION_ID,
            stream_id="fixture-codex-jsonl-1",
        )
        self.events = [
            event(
                self.identity,
                1,
                "session",
                '{"type":"thread.started","thread_id":"'
                + NATIVE_SESSION_ID
                + '"}',
                "fixture://codex/events/1",
            ),
            event(
                self.identity,
                2,
                "tool",
                '{"name":"read_file"}',
                "fixture://codex/events/2",
            ),
            event(
                self.identity,
                3,
                "terminal",
                '{"type":"turn.completed","status":"completed"}',
                "fixture://codex/events/3",
            ),
        ]
        self.terminal = TerminalEvidence(
            identity=self.identity,
            sequence=3,
            status="completed",
            source_reference="fixture://codex/events/3",
        )

    def test_native_session_start_and_terminal_correlate_exactly(self) -> None:
        correlated = self.adapter.verify_result(
            self.identity,
            self.events,
            self.terminal,
        )
        self.assertEqual(correlated.identity.session_id, NATIVE_SESSION_ID)
        self.assertEqual(correlated.terminal, self.terminal)
        self.assertEqual(correlated.qualification_status, "not_evaluated")

    def test_wrong_missing_or_truncated_native_start_id_is_rejected(self) -> None:
        for payload in (
            '{"type":"thread.started","thread_id":"'
            + OTHER_SESSION_ID
            + '"}',
            '{"type":"thread.started"}',
            '{"type":"thread.started","thread_id":"'
            + NATIVE_SESSION_ID[:20]
            + '"}',
        ):
            with self.subTest(payload=payload):
                wrong_start = replace(self.events[0], payload_json=payload)
                with self.assertRaisesRegex(CodexAdapterError, "native session ID"):
                    self.adapter.verify_result(
                        self.identity,
                        [wrong_start, *self.events[1:]],
                        self.terminal,
                    )

    def test_terminal_must_have_same_native_source_and_exact_attempt(self) -> None:
        with self.assertRaisesRegex(CodexAdapterError, "terminal source"):
            self.adapter.verify_result(
                self.identity,
                self.events,
                replace(self.terminal, source_reference="fixture://other-source"),
            )
        with self.assertRaisesRegex(CodexAdapterError, "native terminal event"):
            self.adapter.verify_result(
                self.identity,
                self.events,
                replace(self.terminal, status="failed"),
            )
        with self.assertRaisesRegex(CodexAdapterError, "terminal provenance"):
            self.adapter.verify_result(self.identity, self.events, None)
        wrong_terminal_type = replace(
            self.events[2],
            payload_json='{"type":"turn.failed","status":"completed"}',
        )
        with self.assertRaisesRegex(CodexAdapterError, "native terminal event"):
            self.adapter.verify_result(
                self.identity,
                [*self.events[:2], wrong_terminal_type],
                self.terminal,
            )
        reconstructed_terminal = replace(self.events[2], reconstructed=True)
        with self.assertRaisesRegex(
            CodexAdapterError,
            "terminal event is reconstructed",
        ):
            self.adapter.verify_result(
                self.identity,
                [*self.events[:2], reconstructed_terminal],
                self.terminal,
            )

    def test_incomplete_prefix_duplicate_start_and_wrong_role_are_rejected(self) -> None:
        with self.assertRaises(AdapterEvidenceError):
            self.adapter.verify_result(
                self.identity,
                [self.events[0], self.events[2]],
                self.terminal,
            )
        with self.assertRaisesRegex(CodexAdapterError, "one native session-start"):
            self.adapter.verify_result(
                self.identity,
                [*self.events, self.events[0]],
                self.terminal,
            )
        with self.assertRaisesRegex(CodexAdapterError, "coder role"):
            self.adapter.verify_result(
                replace(self.identity, role="reviewer"),
                self.events,
                replace(self.terminal, identity=replace(self.identity, role="reviewer")),
            )


if __name__ == "__main__":
    unittest.main()
