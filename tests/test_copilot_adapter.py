"""Fixture contracts for Copilot review invocation and event provenance.

All provider output, policy state, session history, and launch-boundary
behavior in this module are synthetic. The fake boundary records arguments
without starting a subprocess or accessing Copilot configuration.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace

from peach.adapters.base import (
    AttemptIdentity,
    NormalizedEvent,
    RuntimeAttestation,
    TerminalEvidence,
)
from peach.adapters.copilot import (
    CopilotAdapter,
    CopilotAdapterError,
    CopilotOperation,
    CopilotReviewProvenance,
    CopilotSessionProvenance,
)
from peach.launch_guard import LaunchGuard
from peach.profiles import RoleProfile, get_role_profile
from peach.reviewer_policy import (
    Permission,
    PermissionGrant,
    PolicyLayer,
    PolicyObservation,
    PolicyRule,
    ReviewerPolicyError,
    ReviewerPolicyRequirements,
    ReviewerRuleManager,
    QuiescenceEvidence,
)
from peach.sessions import SessionEvidence, SessionScope
from peach.workspace import DirectoryIdentity, WorktreeIdentity

SESSION_ID = "a11ce000-0000-4000-8000-000000000001"
OTHER_SESSION_ID = "b22ce000-0000-4000-8000-000000000002"
RUN_ID = "fixture-run-copilot"
ATTEMPT_ID = "fixture-attempt-copilot"
STREAM_ID = "fixture-stream-copilot"
CANDIDATE_ID = "fixture:candidate:sha256:abc123"
CANDIDATE_DIGEST = "a" * 64
ACCOUNT = "fixture-copilot-account"
HOST = "fixture-copilot-host"
CONFIGURATION = "fixture:copilot-configuration"
SAFE_READ = Permission("read", CANDIDATE_ID)


def complete_profile() -> RoleProfile:
    """Return the declared Copilot profile with synthetic-only unset pins."""
    profile = get_role_profile("reviewer")
    return replace(
        profile,
        pins=replace(
            profile.pins,
            executable_identity="fixture-copilot-sha256:1234",
            requested_provider="github-copilot",
            account_reference=ACCOUNT,
            target_host_identity=HOST,
            effective_configuration_fingerprint="fixture-config-sha256:5678",
            isolation_mode="copilot-native",
        ),
    )


def scope_for(profile: RoleProfile) -> SessionScope:
    """Return exact synthetic history scope for the reviewer profile."""
    return SessionScope(
        account_reference=ACCOUNT,
        session_store_identity="fixture:copilot-session-store",
        workspace_identity="fixture:review-worktree",
        host_identity=HOST,
        profile_id=profile.profile_id,
        profile_version=profile.version,
        checkpoint_id="fixture-checkpoint-7",
        revision="fixture-revision-9",
        policy_id=profile.policy.policy_id,
        policy_version=profile.policy.version,
        permission_scope=profile.policy.permission_scope,
    )


def attestation_for(profile: RoleProfile) -> RuntimeAttestation:
    """Return complete matching synthetic Copilot runtime evidence."""
    pins = asdict(profile.pins)
    pins["executable_version"] = (
        pins["executable_version"] or "fixture-copilot-version"
    )
    requested_provider = pins.pop("requested_provider")
    requested_model = pins.pop("requested_model")
    requested_effort = pins.pop("requested_effort")
    return RuntimeAttestation(
        **pins,
        requested_provider=requested_provider,
        effective_provider=requested_provider,
        requested_model=requested_model,
        effective_model=requested_model,
        requested_effort=requested_effort,
        effective_effort=requested_effort,
        source="fixture",
        evidence_reference="fixture:copilot-attestation",
    )


def session_evidence(scope: SessionScope,
                     session_id: str = SESSION_ID,
                     evidence_reference: str = "fixture:copilot-session-history"
                     ) -> SessionEvidence:
    """Return synthetic exact native-history evidence."""
    return SessionEvidence(
        native_session_id=session_id,
        scope=scope,
        verified=True,
        source="fixture",
        evidence_reference=evidence_reference,
    )


class FixturePolicyBackend:
    """Mutable local policy fixture that applies only exact supplied rules."""

    def __init__(self, workspace: Path, *, saved_trust: tuple[str, ...] = ()) -> None:
        self.workspace = workspace
        self.configuration_identity = CONFIGURATION
        self.candidate_scope_id = CANDIDATE_ID
        self.required_denials = (
            Permission("write", str(workspace)),
            Permission("write", str(workspace / ".git")),
        )
        self.allowed_grants = (SAFE_READ,)
        self.grants = (PermissionGrant(SAFE_READ, "allow", "fixture-policy", False),)
        self.saved_trust = saved_trust
        self.trust_effects_confined: bool | None = (
            True if saved_trust else None
        )
        self.user_rules: list[PolicyRule] = [
            PolicyRule("fixture-candidate-read", SAFE_READ, "allow")
        ]
        self.effective_rules = list(self.user_rules)
        self.observation_count = 0

    def observe(self, configuration_identity: str,
                candidate_scope_id: str) -> PolicyObservation:
        """Return complete fixture policy for the exact configured scope."""
        if (configuration_identity != self.configuration_identity
                or candidate_scope_id != self.candidate_scope_id):
            raise AssertionError("fixture observed the wrong policy scope")
        self.observation_count += 1
        state = json.dumps(
            [
                (rule.rule_id, rule.permission.capability,
                 rule.permission.resource, rule.effect, rule.owner_attempt)
                for rule in self.effective_rules
            ],
            sort_keys=True,
        ).encode("utf-8")
        layers = (
            PolicyLayer("managed", True, ()),
            PolicyLayer("user", True, tuple(self.user_rules)),
            PolicyLayer("repository", True, ()),
        )
        return PolicyObservation(
            configuration_identity=configuration_identity,
            candidate_scope_id=candidate_scope_id,
            policy_id="reviewer-sealed-read-only",
            policy_version=1,
            effective_fingerprint=hashlib.sha256(state).hexdigest(),
            policy_verified=True,
            layers=layers,
            effective_rules=tuple(self.effective_rules),
            grants=self.grants,
            grants_known=True,
            saved_trust_paths=self.saved_trust,
            trust_known=True,
            trust_effects_confined=self.trust_effects_confined,
            sandbox_mode="copilot-native",
            sandbox_enabled=True,
            sandbox_read_only=True,
            sandbox_prerequisites_known=True,
            policy_control_boundary_known=True,
            policy_control_isolated=True,
            source="fixture",
            evidence_reference=f"fixture:copilot-policy:{self.observation_count}",
        )

    def add_user_rules(self, configuration_identity: str,
                       rules: tuple[PolicyRule, ...]) -> None:
        """Add the exact temporary rules supplied by the manager."""
        self._require_configuration(configuration_identity)
        for rule in rules:
            self.user_rules.append(rule)
            self.effective_rules.append(rule)

    def remove_user_rules(self, configuration_identity: str,
                          rules: tuple[PolicyRule, ...]) -> None:
        """Remove only exact temporary entries supplied by the manager."""
        self._require_configuration(configuration_identity)
        for rule in rules:
            if rule not in self.user_rules or rule not in self.effective_rules:
                raise ReviewerPolicyError("fixture rule changed before cleanup")
            self.user_rules.remove(rule)
            self.effective_rules.remove(rule)

    def _require_configuration(self, configuration_identity: str) -> None:
        """Reject policy mutations outside the fixture configuration."""
        if configuration_identity != self.configuration_identity:
            raise AssertionError("fixture mutated the wrong configuration")


class FakeLaunchBoundary:
    """Replace one exact LaunchGuard instance's boundary with a recorder."""

    def __init__(self, worktree: WorktreeIdentity) -> None:
        self.calls: list[tuple[str, tuple[str, ...], str]] = []
        self.guard = object.__new__(LaunchGuard)
        self.guard.intent = SimpleNamespace(
            run_id=RUN_ID,
            attempt=ATTEMPT_ID,
            role="reviewer",
        )
        self.guard.workspace = worktree
        self.guard.launch_scoped = self.record  # type: ignore[method-assign]

    def record(self, permit: str, command: list[str], unit: str) -> None:
        """Capture arguments without running any process or provider."""
        self.calls.append((permit, tuple(command), unit))


class SubclassedLaunchGuard(LaunchGuard):
    """A test-only subclass that submission must not accept as a boundary."""


class CopilotAdapterTests(unittest.TestCase):
    """Exercise typed preparation, policy repeats, boundary handoff, and events."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        (self.workspace / ".git").mkdir()
        self.workspace_path = str(self.workspace.resolve())
        root_identity = self._directory_identity(self.workspace)
        git_identity = self._directory_identity(self.workspace / ".git")
        self.worktree = WorktreeIdentity(root_identity, git_identity, git_identity)
        self.profile = complete_profile()
        self.scope = scope_for(self.profile)
        self.attestation = attestation_for(self.profile)
        self.backend = FixturePolicyBackend(self.workspace)
        self.policy_requirements = self._policy_requirements()
        self.manager = ReviewerRuleManager(self.root, lock_timeout=0.1)
        self.lease = self.manager.prepare(
            self.policy_requirements,
            self.backend,
            controller_run_id=RUN_ID,
            controller_attempt_id=ATTEMPT_ID,
        )
        self.lease.apply()
        self.adapter = CopilotAdapter()

    def tearDown(self) -> None:
        if self.lease.status != "closed":
            self.lease.close(
                QuiescenceEvidence(
                    attempt_id=self.lease.attempt_id,
                    configuration_identity=CONFIGURATION,
                    candidate_scope_id=CANDIDATE_ID,
                    attempt_stopped=True,
                    children_stopped=True,
                    scope_complete=True,
                    source="fixture",
                    evidence_reference="fixture:copilot-quiescence",
                )
            )
        self.temporary.cleanup()

    def _policy_requirements(self, *, trust: bool = False) -> ReviewerPolicyRequirements:
        """Build an exact read-only request for this workspace and candidate."""
        protected_paths = dict.fromkeys(
            (
                self.worktree.root.path,
                self.worktree.root.path / ".git",
                self.worktree.git_dir.path,
                self.worktree.common_dir.path,
            )
        )
        return ReviewerPolicyRequirements(
            configuration_identity=CONFIGURATION,
            candidate_scope_id=CANDIDATE_ID,
            required_denials=tuple(
                Permission("write", str(path)) for path in protected_paths
            ),
            allowed_grants=(SAFE_READ,),
            allowed_saved_trust_paths=((self.workspace_path,) if trust else ()),
        )

    def _prepare_initial(self, **overrides: object) -> CopilotOperation:
        """Prepare the common fixture initial operation."""
        arguments: dict[str, object] = {
            "run_id": RUN_ID,
            "attempt_id": ATTEMPT_ID,
            "stream_id": STREAM_ID,
            "profile": self.profile,
            "scope": self.scope,
            "candidate_scope_id": CANDIDATE_ID,
            "candidate_digest": CANDIDATE_DIGEST,
            "workspace_path": self.workspace_path,
            "worktree": self.worktree,
            "prompt": "Review the exact fixture candidate and report findings.",
            "attestation": self.attestation,
            "policy_requirements": self.policy_requirements,
            "policy_lease": self.lease,
        }
        arguments.update(overrides)
        return self.adapter.prepare_initial(**arguments)  # type: ignore[arg-type]

    def _prepare_resume(self, **overrides: object) -> CopilotOperation:
        """Prepare the common fixture exact-resume operation."""
        previous_operation = self._prepare_initial()
        initial_provenance, _, _ = self._events(previous_operation)
        # The history lookup supplies a separate reference after session creation.
        history = session_evidence(self.scope)
        session_provenance = CopilotSessionProvenance(
            prior_review=initial_provenance,
            session_evidence_reference=history.evidence_reference,
        )
        arguments: dict[str, object] = {
            "run_id": RUN_ID,
            "attempt_id": ATTEMPT_ID,
            "stream_id": STREAM_ID,
            "profile": self.profile,
            "scope": self.scope,
            "candidate_scope_id": CANDIDATE_ID,
            "candidate_digest": CANDIDATE_DIGEST,
            "workspace_path": self.workspace_path,
            "worktree": self.worktree,
            "prompt": "Continue review of the same fixture candidate.",
            "requested_session_id": SESSION_ID,
            "session_evidence": history,
            "session_provenance": session_provenance,
            "attestation": self.attestation,
            "policy_requirements": self.policy_requirements,
            "policy_lease": self.lease,
        }
        arguments.update(overrides)
        return self.adapter.prepare_resume(**arguments)  # type: ignore[arg-type]

    @staticmethod
    def _directory_identity(path: Path) -> DirectoryIdentity:
        """Bind a local fixture directory to its device and inode pair."""
        metadata = path.stat()
        return DirectoryIdentity(path.resolve(), metadata.st_dev, metadata.st_ino)

    def test_initial_invocation_is_typed_sandboxed_and_has_no_session_selector(self) -> None:
        """A fresh review starts explicitly, without a resume/create ambiguity."""
        operation = self._prepare_initial()
        argv = operation.argv
        self.assertTrue(operation.creates_new_session)
        self.assertFalse(operation.launch_eligible)
        self.assertEqual(operation.qualification_status, "not_evaluated")
        self.assertIn("--sandbox", argv)
        self.assertNotIn("--resume", argv)
        self.assertNotIn("--session-id", argv)
        self.assertNotIn("--trust-folder", argv)
        self.assertEqual(argv[-2:], ("--prompt", "Review the exact fixture candidate and report findings."))
        self.assertEqual(operation.scope, self.scope)
        self.assertEqual(operation.account_reference, ACCOUNT)

    def test_trust_folder_requires_exact_allowed_observed_confined_path(self) -> None:
        """The trust flag is limited to the exact path represented by policy."""
        trust_requirements = replace(
            self._policy_requirements(trust=True),
            configuration_identity="fixture:copilot-trusted-configuration",
        )
        trusted_backend = FixturePolicyBackend(
            self.workspace,
            saved_trust=(self.workspace_path,),
        )
        trusted_backend.configuration_identity = trust_requirements.configuration_identity
        trusted_manager = ReviewerRuleManager(self.root, lock_timeout=0.1)
        trusted_lease = trusted_manager.prepare(
            trust_requirements,
            trusted_backend,
            controller_run_id=RUN_ID,
            controller_attempt_id=ATTEMPT_ID,
        )
        try:
            trusted_lease.apply()
            operation = self._prepare_initial(
                policy_requirements=trust_requirements,
                policy_lease=trusted_lease,
            )
            self.assertEqual(operation.trust_folder, self.workspace_path)
            trust_index = operation.argv.index("--trust-folder")
            self.assertEqual(operation.argv[trust_index + 1], self.workspace_path)
        finally:
            trusted_lease.close(
                QuiescenceEvidence(
                    attempt_id=trusted_lease.attempt_id,
                    configuration_identity=trust_requirements.configuration_identity,
                    candidate_scope_id=CANDIDATE_ID,
                    attempt_stopped=True,
                    children_stopped=True,
                    scope_complete=True,
                    source="fixture",
                    evidence_reference="fixture:copilot-trust-quiescence",
                )
            )

    def test_resume_uses_full_verified_id_and_repeats_policy_preflight(self) -> None:
        """Resume retains a full ID, sandbox, and the current policy evidence."""
        before = self.backend.observation_count
        operation = self._prepare_resume()
        self.assertGreater(self.backend.observation_count, before)
        self.assertFalse(operation.creates_new_session)
        self.assertFalse(operation.create_on_resume_miss)
        self.assertEqual(operation.session_id, SESSION_ID)
        self.assertEqual(operation.session_evidence_reference,
                         "fixture:copilot-session-history")
        self.assertIn("--sandbox", operation.argv)
        self.assertIn(SESSION_ID, operation.argv)
        self.assertNotIn("--session-id", operation.argv)
        self.assertNotIn("--trust-folder", operation.argv)
        self.assertEqual(operation.argv[operation.argv.index("--resume") + 1], SESSION_ID)

    def test_resume_rejects_missing_truncated_mismatched_and_wrong_scope_history(self) -> None:
        """No lookup failure or stale scope can turn into a fresh operation."""
        invalid_ids = ("", SESSION_ID[:20], OTHER_SESSION_ID)
        for invalid_id in invalid_ids:
            with self.subTest(session_id=invalid_id):
                with self.assertRaises(CopilotAdapterError):
                    self._prepare_resume(requested_session_id=invalid_id)
        with self.assertRaisesRegex(CopilotAdapterError, "evidence is missing"):
            self._prepare_resume(session_evidence=None)
        with self.assertRaisesRegex(CopilotAdapterError, "session provenance is missing"):
            self._prepare_resume(session_provenance=None)
        with self.assertRaisesRegex(CopilotAdapterError, "does not match exactly"):
            self._prepare_resume(
                session_evidence=session_evidence(self.scope, OTHER_SESSION_ID)
            )
        wrong_scope = replace(self.scope, workspace_identity="fixture:other-worktree")
        with self.assertRaisesRegex(CopilotAdapterError, "scope does not match exactly"):
            self._prepare_resume(session_evidence=session_evidence(wrong_scope))

    def test_resume_rejects_prior_provenance_for_another_candidate_or_configuration(self) -> None:
        """A valid native ID cannot reuse history metadata from another review."""
        previous = self._prepare_initial()
        prior_provenance, _, _ = self._events(previous)
        history = session_evidence(self.scope)
        for field, value in (
            ("candidate_digest", "c" * 64),
            ("configuration_identity", "fixture:other-configuration"),
            ("policy_fingerprint", "fixture:other-effective-policy"),
        ):
            with self.subTest(field=field):
                with self.assertRaisesRegex(CopilotAdapterError, "saved session provenance"):
                    self._prepare_resume(
                        session_provenance=CopilotSessionProvenance(
                            prior_review=replace(
                                prior_provenance,
                                **{field: value},
                            ),
                            session_evidence_reference=history.evidence_reference,
                        )
                    )

    def test_resume_requires_session_history_reference_to_match_prior_provenance(self) -> None:
        """A session ID alone cannot substitute for the linked history record."""
        with self.assertRaisesRegex(CopilotAdapterError, "saved session provenance"):
            self._prepare_resume(
                session_evidence=session_evidence(
                    self.scope,
                    evidence_reference="fixture:other-session-history",
                )
            )
        prior_operation = self._prepare_initial()
        prior_review, _, _ = self._events(prior_operation)
        with self.assertRaisesRegex(CopilotAdapterError, "saved session provenance"):
            self._prepare_resume(
                session_provenance=CopilotSessionProvenance(
                    prior_review=prior_review,
                    session_evidence_reference="fixture:other-session-history",
                )
            )
        malformed_initial_review = replace(
            prior_review,
            session_evidence_reference="fixture:forged-initial-history",
        )
        with self.assertRaisesRegex(
            CopilotAdapterError, "initial prior review cannot claim"
        ):
            self._prepare_resume(
                session_provenance=CopilotSessionProvenance(
                    prior_review=malformed_initial_review,
                    session_evidence_reference="fixture:forged-initial-history",
                ),
                session_evidence=session_evidence(
                    self.scope,
                    evidence_reference="fixture:forged-initial-history",
                ),
            )

        prior_resume_operation = self._prepare_resume()
        prior_resume_review, _, _ = self._events(prior_resume_operation)
        with self.assertRaisesRegex(
            CopilotAdapterError, "prior review history differs"
        ):
            self._prepare_resume(
                session_provenance=CopilotSessionProvenance(
                    prior_review=prior_resume_review,
                    session_evidence_reference="fixture:other-session-history",
                ),
                session_evidence=session_evidence(
                    self.scope,
                    evidence_reference="fixture:other-session-history",
                ),
            )

    def test_profile_account_workspace_policy_and_configuration_preflight_fail_closed(self) -> None:
        """Every mandatory review scope input is checked before submission."""
        wrong_account_scope = replace(self.scope, account_reference="fixture:other-account")
        with self.assertRaisesRegex(CopilotAdapterError, "account differs"):
            self._prepare_initial(scope=wrong_account_scope)
        with self.assertRaisesRegex(CopilotAdapterError, "profile does not match"):
            self._prepare_initial(profile=replace(self.profile, profile_id="substitute"))
        with self.assertRaisesRegex(CopilotAdapterError, "candidate scope"):
            self._prepare_initial(candidate_scope_id="fixture:other-candidate")
        with self.assertRaisesRegex(CopilotAdapterError, "worktree differs"):
            self._prepare_initial(workspace_path=str(self.root))
        with self.assertRaisesRegex(CopilotAdapterError, "requirements"):
            self._prepare_initial(
                policy_requirements=self._policy_requirements(trust=True)
            )
        with self.assertRaisesRegex(CopilotAdapterError, "attestation"):
            self._prepare_initial(attestation=replace(
                self.attestation,
                effective_configuration_fingerprint="fixture:wrong-config",
            ))

    def test_missing_policy_requirements_or_lease_is_rejected(self) -> None:
        """Preparation cannot proceed without the active policy contract."""
        with self.assertRaisesRegex(CopilotAdapterError, "requirements are required"):
            self._prepare_initial(policy_requirements=None)
        with self.assertRaisesRegex(CopilotAdapterError, "policy lease is required"):
            self._prepare_initial(policy_lease=None)

    def test_policy_lease_is_bound_to_exact_controller_attempt(self) -> None:
        """A policy lease from another PEACH attempt cannot prepare or submit."""
        self.assertEqual(self.lease.controller_run_id, RUN_ID)
        self.assertEqual(self.lease.controller_attempt_id, ATTEMPT_ID)
        self.assertNotEqual(self.lease.attempt_id, ATTEMPT_ID)
        journal = json.loads(
            next(self.root.glob("intent-*.json")).read_text(encoding="utf-8")
        )
        self.assertEqual(journal["schema_version"], 2)
        self.assertEqual(journal["controller_run_id"], RUN_ID)
        self.assertEqual(journal["controller_attempt_id"], ATTEMPT_ID)
        for field, value in (
            ("run_id", "fixture-other-run"),
            ("attempt_id", "fixture-other-attempt"),
        ):
            with self.subTest(prepare_field=field):
                with self.assertRaisesRegex(
                    CopilotAdapterError, "another review attempt"
                ):
                    self._prepare_initial(**{field: value})

        operation = self._prepare_initial()
        self.lease.close(
            QuiescenceEvidence(
                attempt_id=self.lease.attempt_id,
                configuration_identity=CONFIGURATION,
                candidate_scope_id=CANDIDATE_ID,
                attempt_stopped=True,
                children_stopped=True,
                scope_complete=True,
                source="fixture",
                evidence_reference="fixture:copilot-attempt-binding-close",
            )
        )
        other_lease = self.manager.prepare(
            self.policy_requirements,
            self.backend,
            controller_run_id="fixture-other-run",
            controller_attempt_id="fixture-other-attempt",
        )
        boundary = FakeLaunchBoundary(operation.worktree)
        try:
            other_lease.apply()
            with self.assertRaisesRegex(
                CopilotAdapterError, "another review attempt"
            ):
                self.adapter.submit(
                    operation,
                    boundary.guard,
                    policy_lease=other_lease,
                    permit="fixture-permit",
                    unit="peach-copilot-fixture.scope",
                )
        finally:
            if other_lease.status != "closed":
                other_lease.close(
                    QuiescenceEvidence(
                        attempt_id=other_lease.attempt_id,
                        configuration_identity=CONFIGURATION,
                        candidate_scope_id=CANDIDATE_ID,
                        attempt_stopped=True,
                        children_stopped=True,
                        scope_complete=True,
                        source="fixture",
                        evidence_reference="fixture:copilot-other-attempt-close",
                    )
                )
        self.assertEqual(boundary.calls, [])

    def test_schema_one_policy_intent_loads_unbound_and_fails_closed(self) -> None:
        """Legacy journals remain readable but cannot authorize Copilot use."""
        requirements = replace(
            self.policy_requirements,
            configuration_identity="fixture:copilot-legacy-policy-intent",
        )
        backend = FixturePolicyBackend(self.workspace)
        backend.configuration_identity = requirements.configuration_identity
        manager = ReviewerRuleManager(self.root, lock_timeout=0.1)
        lease = manager.prepare(requirements, backend)
        lease.apply()
        try:
            journal_path = next(
                path for path in self.root.glob("intent-*.json")
                if json.loads(path.read_text(encoding="utf-8"))[
                    "configuration_identity"
                ] == requirements.configuration_identity
            )
            journal = json.loads(journal_path.read_text(encoding="utf-8"))
            journal["schema_version"] = 1
            journal.pop("controller_run_id")
            journal.pop("controller_attempt_id")
            journal_path.write_text(
                json.dumps(journal, sort_keys=True, separators=(",", ":")) + "\n",
                encoding="utf-8",
            )
            pending = manager._pending_intents(requirements.configuration_identity)
            self.assertEqual(len(pending), 1)
            self.assertIsNone(pending[0].controller_run_id)
            self.assertIsNone(pending[0].controller_attempt_id)
            with self.assertRaisesRegex(CopilotAdapterError, "another review attempt"):
                self._prepare_initial(
                    policy_requirements=requirements,
                    policy_lease=lease,
                )
        finally:
            lease.close(
                QuiescenceEvidence(
                    attempt_id=lease.attempt_id,
                    configuration_identity=requirements.configuration_identity,
                    candidate_scope_id=CANDIDATE_ID,
                    attempt_stopped=True,
                    children_stopped=True,
                    scope_complete=True,
                    source="fixture",
                    evidence_reference="fixture:copilot-legacy-policy-quiescence",
                )
            )

    def test_candidate_read_must_be_present_in_effective_policy(self) -> None:
        """An allowed request is insufficient without an observed effective allow."""
        requirements = replace(
            self.policy_requirements,
            configuration_identity="fixture:copilot-no-candidate-read",
        )
        backend = FixturePolicyBackend(self.workspace)
        backend.configuration_identity = requirements.configuration_identity
        backend.user_rules.clear()
        backend.effective_rules.clear()
        backend.grants = ()
        manager = ReviewerRuleManager(self.root, lock_timeout=0.1)
        lease = manager.prepare(
            requirements,
            backend,
            controller_run_id=RUN_ID,
            controller_attempt_id=ATTEMPT_ID,
        )
        lease.apply()
        try:
            with self.assertRaisesRegex(
                CopilotAdapterError, "does not authorize candidate read"
            ):
                self._prepare_initial(
                    policy_requirements=requirements,
                    policy_lease=lease,
                )
        finally:
            lease.close(
                QuiescenceEvidence(
                    attempt_id=lease.attempt_id,
                    configuration_identity=requirements.configuration_identity,
                    candidate_scope_id=CANDIDATE_ID,
                    attempt_stopped=True,
                    children_stopped=True,
                    scope_complete=True,
                    source="fixture",
                    evidence_reference="fixture:copilot-no-read-quiescence",
                )
            )

    def test_candidate_read_deny_in_grants_or_rules_blocks_preparation(self) -> None:
        """Observed candidate read denies override any request-side allow."""
        denial_cases = ("grant", "effective rule")
        for source in denial_cases:
            with self.subTest(source=source):
                requirements = replace(
                    self.policy_requirements,
                    configuration_identity=f"fixture:copilot-candidate-deny-{source}",
                )
                backend = FixturePolicyBackend(self.workspace)
                backend.configuration_identity = requirements.configuration_identity
                if source == "grant":
                    backend.grants = (
                        *backend.grants,
                        PermissionGrant(
                            SAFE_READ,
                            "deny",
                            "fixture-policy-denial",
                            False,
                        ),
                    )
                else:
                    deny_rule = PolicyRule(
                        "fixture-candidate-read-deny",
                        SAFE_READ,
                        "deny",
                    )
                    backend.user_rules.append(deny_rule)
                    backend.effective_rules.append(deny_rule)
                manager = ReviewerRuleManager(self.root, lock_timeout=0.1)
                lease = manager.prepare(
                    requirements,
                    backend,
                    controller_run_id=RUN_ID,
                    controller_attempt_id=ATTEMPT_ID,
                )
                lease.apply()
                try:
                    with self.assertRaisesRegex(
                        CopilotAdapterError, "does not authorize candidate read"
                    ):
                        self._prepare_initial(
                            policy_requirements=requirements,
                            policy_lease=lease,
                        )
                finally:
                    lease.close(
                        QuiescenceEvidence(
                            attempt_id=lease.attempt_id,
                            configuration_identity=requirements.configuration_identity,
                            candidate_scope_id=CANDIDATE_ID,
                            attempt_stopped=True,
                            children_stopped=True,
                            scope_complete=True,
                            source="fixture",
                            evidence_reference=(
                                f"fixture:copilot-candidate-deny-{source}-quiescence"
                            ),
                        )
                    )

    def test_linked_worktree_git_and_common_directories_must_be_protected(self) -> None:
        """The workspace policy must cover linked and shared Git metadata paths."""
        linked_git_dir = self.root / "linked-git-dir"
        common_git_dir = self.root / "common-git-dir"
        linked_git_dir.mkdir()
        common_git_dir.mkdir()
        linked_worktree = WorktreeIdentity(
            self.worktree.root,
            self._directory_identity(linked_git_dir),
            self._directory_identity(common_git_dir),
        )
        with self.assertRaisesRegex(CopilotAdapterError, "Git metadata"):
            self._prepare_initial(worktree=linked_worktree)

    def test_unknown_or_unconfined_saved_trust_blocks_preparation(self) -> None:
        """Policy observations cannot authorize trust with unknown effects."""
        requirements = self._policy_requirements(trust=True)
        bad_backend = FixturePolicyBackend(
            self.workspace,
            saved_trust=(self.workspace_path,),
        )
        requirements = replace(
            requirements,
            configuration_identity="fixture:copilot-bad-trust-configuration",
        )
        bad_backend.configuration_identity = requirements.configuration_identity
        bad_backend.trust_effects_confined = None
        bad_manager = ReviewerRuleManager(self.root, lock_timeout=0.1)
        with self.assertRaises(ReviewerPolicyError):
            bad_manager.prepare(
                requirements,
                bad_backend,
                controller_run_id=RUN_ID,
                controller_attempt_id=ATTEMPT_ID,
            )

    def test_submit_sends_only_the_prepared_argument_vector_to_fake_guard(self) -> None:
        """The adapter hands argv to a LaunchGuard-shaped fixture only."""
        operation = self._prepare_initial()
        boundary = FakeLaunchBoundary(operation.worktree)
        self.adapter.submit(
            operation,
            boundary.guard,
            policy_lease=self.lease,
            permit="fixture-permit",
            unit="peach-copilot-fixture.scope",
        )
        self.assertEqual(
            boundary.calls,
            [("fixture-permit", operation.argv, "peach-copilot-fixture.scope")],
        )

    def test_submit_revalidates_policy_and_rejects_post_prepare_drift(self) -> None:
        """A policy change after preparation prevents boundary submission."""
        operation = self._prepare_initial()
        unrelated_deny = PolicyRule(
            "fixture-unrelated-deny",
            Permission("write", str(self.root / "scratch")),
            "deny",
        )
        self.backend.user_rules.append(unrelated_deny)
        self.backend.effective_rules.append(unrelated_deny)
        boundary = FakeLaunchBoundary(operation.worktree)
        with self.assertRaisesRegex(CopilotAdapterError, "changed after preparation"):
            self.adapter.submit(
                operation,
                boundary.guard,
                policy_lease=self.lease,
                permit="fixture-permit",
                unit="peach-copilot-fixture.scope",
            )
        self.assertEqual(boundary.calls, [])

    def test_submit_rejects_mismatched_guard_bindings_and_guard_subclasses(self) -> None:
        """Only the concrete guard with matching reviewer/workspace pins is used."""
        operation = self._prepare_initial()
        boundary = FakeLaunchBoundary(operation.worktree)
        boundary.guard.intent.attempt = "fixture-other-attempt"
        with self.assertRaisesRegex(CopilotAdapterError, "another review attempt"):
            self.adapter.submit(
                operation,
                boundary.guard,
                policy_lease=self.lease,
                permit="fixture-permit",
                unit="peach-copilot-fixture.scope",
            )

        boundary.guard.intent.attempt = ATTEMPT_ID
        other_common_dir = DirectoryIdentity(
            Path("/fixture/another-common-git-dir"),
            operation.worktree.common_dir.device,
            operation.worktree.common_dir.inode,
        )
        boundary.guard.workspace = WorktreeIdentity(
            operation.worktree.root,
            operation.worktree.git_dir,
            other_common_dir,
        )
        with self.assertRaisesRegex(CopilotAdapterError, "worktree differs"):
            self.adapter.submit(
                operation,
                boundary.guard,
                policy_lease=self.lease,
                permit="fixture-permit",
                unit="peach-copilot-fixture.scope",
            )

        subclass = object.__new__(SubclassedLaunchGuard)
        with self.assertRaisesRegex(CopilotAdapterError, "requires LaunchGuard"):
            self.adapter.submit(
                operation,
                subclass,
                policy_lease=self.lease,
                permit="fixture-permit",
                unit="peach-copilot-fixture.scope",
            )

    def _events(
        self,
        operation: CopilotOperation,
        *,
        session_id: str = SESSION_ID,
    ) -> tuple[CopilotReviewProvenance, list[NormalizedEvent], TerminalEvidence]:
        """Create a synthetic native session, review, and terminal prefix."""
        identity = AttemptIdentity(
            run_id=RUN_ID,
            attempt_id=ATTEMPT_ID,
            role="reviewer",
            session_id=session_id,
            stream_id=STREAM_ID,
        )
        action_type = "session.start" if operation.action == "initial" else "session.resume"
        session_event = NormalizedEvent(
            identity=identity,
            sequence=1,
            kind="session",
            payload_json=json.dumps({
                "type": action_type,
                "native_session_id": session_id,
            }),
            source_reference="fixture:copilot:native-session-event",
        )
        review_event = NormalizedEvent(
            identity=identity,
            sequence=2,
            kind="tool",
            payload_json=json.dumps({
                "type": "review",
                "candidate_scope_id": operation.candidate_scope_id,
                "candidate_digest": operation.candidate_digest,
                "policy_fingerprint": operation.policy_fingerprint,
            }),
            source_reference="fixture:copilot:native-review-event",
        )
        terminal_event = NormalizedEvent(
            identity=identity,
            sequence=3,
            kind="terminal",
            payload_json='{"type":"result","status":"completed"}',
            source_reference="fixture:copilot:native-result-event",
        )
        terminal = TerminalEvidence(
            identity=identity,
            sequence=3,
            status="completed",
            source_reference=terminal_event.source_reference,
        )
        provenance = CopilotReviewProvenance(
            action=operation.action,
            identity=identity,
            scope=operation.scope,
            candidate_scope_id=operation.candidate_scope_id,
            candidate_digest=operation.candidate_digest,
            profile_id=operation.profile_id,
            profile_version=operation.profile_version,
            account_reference=operation.account_reference,
            workspace_path=operation.workspace_path,
            worktree=operation.worktree,
            configuration_identity=operation.configuration_identity,
            effective_configuration_fingerprint=(
                operation.effective_configuration_fingerprint
            ),
            policy=operation.policy,
            policy_fingerprint=operation.policy_fingerprint,
            policy_requirements=operation.policy_requirements,
            attestation_reference=operation.attestation_reference,
            policy_reference=operation.policy_reference,
            session_evidence_reference=operation.session_evidence_reference,
            session_event_reference=session_event.source_reference,
            review_event_reference=review_event.source_reference,
            terminal_event_reference=terminal_event.source_reference,
            source="fixture",
            evidence_reference="fixture:copilot:controller-provenance",
        )
        return provenance, [session_event, review_event, terminal_event], terminal

    def test_review_and_terminal_are_bound_to_attempt_session_and_policy_provenance(self) -> None:
        """A well-formed fixture prefix correlates but remains unevaluated."""
        operation = self._prepare_initial()
        provenance, events, terminal = self._events(operation)
        self.assertIsNone(provenance.session_evidence_reference)
        result = self.adapter.verify_result(operation, provenance, events, terminal)
        self.assertEqual(result.identity, provenance.identity)
        self.assertEqual(len(result.events), 3)
        self.assertEqual(result.qualification_status, "not_evaluated")
        duplicate_result = self.adapter.verify_result(
            operation,
            provenance,
            [events[0], events[0], events[1], events[1], events[2], events[2]],
            terminal,
        )
        self.assertEqual(len(duplicate_result.events), 3)

    def test_terminal_without_review_or_tool_evidence_is_rejected(self) -> None:
        """A session marker plus terminal cannot stand in for review evidence."""
        operation = self._prepare_initial()
        provenance, events, terminal = self._events(operation)
        with self.assertRaisesRegex(CopilotAdapterError, "review event source is missing"):
            self.adapter.verify_result(
                operation,
                provenance,
                [events[0], events[2]],
                terminal,
            )

    def test_review_event_requires_exact_source_payload_and_prefix_sequence(self) -> None:
        """Tool source and review payload must bind to this candidate and policy."""
        operation = self._prepare_initial()
        provenance, events, terminal = self._events(operation)
        wrong_source = replace(events[1], source_reference="fixture:other-review-event")
        with self.assertRaisesRegex(CopilotAdapterError, "source is missing or ambiguous"):
            self.adapter.verify_result(
                operation,
                provenance,
                [events[0], wrong_source, events[2]],
                terminal,
            )

        wrong_candidate = replace(
            events[1],
            payload_json=json.dumps({
                "type": "review",
                "candidate_scope_id": "fixture:other-candidate",
                "candidate_digest": operation.candidate_digest,
                "policy_fingerprint": operation.policy_fingerprint,
            }),
        )
        with self.assertRaisesRegex(CopilotAdapterError, "payload does not match"):
            self.adapter.verify_result(
                operation,
                provenance,
                [events[0], wrong_candidate, events[2]],
                terminal,
            )

        after_terminal = replace(events[1], sequence=4)
        with self.assertRaisesRegex(CopilotAdapterError, "outside the exact native attempt prefix"):
            self.adapter.verify_result(
                operation,
                provenance,
                [events[0], events[2], after_terminal],
                terminal,
            )

    def test_missing_or_mismatched_review_provenance_is_rejected(self) -> None:
        """Attempt metadata cannot drift from the prepared candidate or policy."""
        operation = self._prepare_initial()
        provenance, events, terminal = self._events(operation)
        with self.assertRaisesRegex(CopilotAdapterError, "provenance is missing"):
            self.adapter.verify_result(operation, None, events, terminal)
        for field, value in (
            ("candidate_digest", "b" * 64),
            ("account_reference", "fixture:other-account"),
            ("policy_fingerprint", "fixture:other-policy"),
            ("effective_configuration_fingerprint", "fixture:other-config"),
            ("session_event_reference", "fixture:other-session-event"),
        ):
            with self.subTest(field=field):
                with self.assertRaises(CopilotAdapterError):
                    self.adapter.verify_result(
                        operation,
                        replace(provenance, **{field: value}),
                        events,
                        terminal,
                    )

    def test_native_session_and_terminal_source_mismatches_fail_closed(self) -> None:
        """Reconstructed, wrong-session, or misattributed terminal evidence fails."""
        operation = self._prepare_initial()
        provenance, events, terminal = self._events(operation)
        wrong_start = replace(
            events[0],
            payload_json=json.dumps({
                "type": "session.start",
                "native_session_id": OTHER_SESSION_ID,
            }),
        )
        with self.assertRaisesRegex(CopilotAdapterError, "session ID"):
            self.adapter.verify_result(operation, provenance,
                                       [wrong_start, *events[1:]], terminal)
        reconstructed = replace(events[0], reconstructed=True)
        with self.assertRaisesRegex(CopilotAdapterError, "reconstructed"):
            self.adapter.verify_result(operation, provenance,
                                       [reconstructed, *events[1:]], terminal)
        reconstructed_review = replace(events[1], reconstructed=True)
        with self.assertRaisesRegex(CopilotAdapterError, "required Copilot result events"):
            self.adapter.verify_result(
                operation,
                provenance,
                [events[0], reconstructed_review, events[2]],
                terminal,
            )
        with self.assertRaisesRegex(CopilotAdapterError, "terminal source"):
            self.adapter.verify_result(
                operation,
                provenance,
                events,
                replace(terminal, source_reference="fixture:other-terminal"),
            )
        with self.assertRaisesRegex(CopilotAdapterError, "terminal event provenance"):
            self.adapter.verify_result(
                operation,
                replace(provenance, terminal_event_reference="fixture:other-terminal"),
                events,
                terminal,
            )

    def test_resume_result_must_use_the_exact_prepared_session(self) -> None:
        """A resumed review stream remains attached to the verified session ID."""
        operation = self._prepare_resume()
        provenance, events, terminal = self._events(operation)
        self.assertEqual(
            provenance.session_evidence_reference,
            operation.session_evidence_reference,
        )
        self.adapter.verify_result(operation, provenance, events, terminal)
        with self.assertRaisesRegex(CopilotAdapterError, "session history differs"):
            self.adapter.verify_result(
                operation,
                replace(
                    provenance,
                    session_evidence_reference="fixture:other-session-history",
                ),
                events,
                terminal,
            )
        wrong_provenance, wrong_events, wrong_terminal = self._events(
            operation,
            session_id=OTHER_SESSION_ID,
        )
        with self.assertRaisesRegex(CopilotAdapterError, "exact resume"):
            self.adapter.verify_result(
                operation,
                wrong_provenance,
                wrong_events,
                wrong_terminal,
            )


if __name__ == "__main__":
    unittest.main()
