"""IP-05E PBD-02 fixtures for inherited grants and saved reviewer trust.

Every backend observation and lifecycle marker is synthetic. The tests never
read or mutate Copilot configuration, start a provider, or establish the
production launch, recovery, isolation or policy boundary.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

from peach.reviewer_policy import (
    Permission,
    PermissionGrant,
    PolicyLayer,
    PolicyObservation,
    PolicyRule,
    PolicyVerificationError,
    QuiescenceEvidence,
    ReviewerPolicyRequirements,
    ReviewerRuleManager,
)


class ReviewerPolicyFixtureBackend:
    """Mutable backend fixture limited to one synthetic reviewer scope."""

    def __init__(
        self,
        workspace: Path,
        *,
        grants: tuple[PermissionGrant, ...] = (),
        saved_trust_paths: tuple[str, ...] = (),
    ) -> None:
        self.workspace = workspace.resolve()
        self.configuration_identity = "fixture:copilot-user-config"
        self.candidate_scope_id = "fixture:candidate:sha256:" + "a" * 64
        self.grants = grants
        self.grants_known = True
        self.trust_known = True
        self.trust_effects_confined: bool | None = (
            True if saved_trust_paths else None
        )
        self.saved_trust_paths = saved_trust_paths
        self.layers_known = {"managed": True, "user": True, "repository": True}
        self.user_rules: list[PolicyRule] = []
        self.effective_rules: list[PolicyRule] = []
        self.observations = 0

    def observe(
        self,
        configuration_identity: str,
        candidate_scope_id: str,
    ) -> PolicyObservation:
        """Return exact fixture policy, rejecting any different scope."""
        if configuration_identity != self.configuration_identity:
            raise AssertionError("fixture used an unexpected configuration identity")
        if candidate_scope_id != self.candidate_scope_id:
            raise AssertionError("fixture used an unexpected candidate scope")
        self.observations += 1
        state = json.dumps(
            [
                (
                    rule.rule_id,
                    rule.permission.capability,
                    rule.permission.resource,
                    rule.effect,
                    rule.owner_attempt,
                )
                for rule in self.effective_rules
            ],
            sort_keys=True,
        ).encode("utf-8")
        layers = (
            PolicyLayer("managed", self.layers_known["managed"], ()),
            PolicyLayer(
                "user", self.layers_known["user"], tuple(self.user_rules)
            ),
            PolicyLayer("repository", self.layers_known["repository"], ()),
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
            grants_known=self.grants_known,
            saved_trust_paths=self.saved_trust_paths,
            trust_known=self.trust_known,
            trust_effects_confined=self.trust_effects_confined,
            sandbox_mode="copilot-native",
            sandbox_enabled=True,
            sandbox_read_only=True,
            sandbox_prerequisites_known=True,
            policy_control_boundary_known=True,
            policy_control_isolated=True,
            source="fixture",
            evidence_reference=f"fixture:policy-observation:{self.observations}",
        )

    def add_user_rules(
        self,
        configuration_identity: str,
        rules: tuple[PolicyRule, ...],
    ) -> None:
        """Apply only exact synthetic rules owned by the supplied lease."""
        self._require_configuration(configuration_identity)
        self.user_rules.extend(rules)
        self.effective_rules.extend(rules)

    def remove_user_rules(
        self,
        configuration_identity: str,
        rules: tuple[PolicyRule, ...],
    ) -> None:
        """Remove only exact synthetic entries supplied by the lease."""
        self._require_configuration(configuration_identity)
        for rule in rules:
            self.user_rules.remove(rule)
            self.effective_rules.remove(rule)

    def _require_configuration(self, configuration_identity: str) -> None:
        """Keep fixture mutation within its configured synthetic identity."""
        if configuration_identity != self.configuration_identity:
            raise AssertionError("fixture mutated an unexpected configuration")


class ReviewerPolicyQualificationFixtureTests(unittest.TestCase):
    """Cover PBD-02 policy cases while preserving fixture-only provenance."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.workspace = self.root / "candidate-worktree"
        (self.workspace / ".git").mkdir(parents=True)
        self.journal = self.root / "private-journal"
        self.journal.mkdir(mode=0o700)
        self.journal.chmod(0o700)
        self.workspace = self.workspace.resolve()
        self.configuration = "fixture:copilot-user-config"
        self.candidate = "fixture:candidate:sha256:" + "a" * 64
        self.safe_read = Permission("read", self.candidate)
        self.manager = ReviewerRuleManager(self.journal, lock_timeout=0.1)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _requirements(
        self,
        *,
        allowed_trust: tuple[str, ...] = (),
    ) -> ReviewerPolicyRequirements:
        """Build an exact read-only fixture request for one workspace."""
        return ReviewerPolicyRequirements(
            configuration_identity=self.configuration,
            candidate_scope_id=self.candidate,
            required_denials=(
                Permission("write", str(self.workspace)),
                Permission("write", str(self.workspace / ".git")),
            ),
            allowed_grants=(self.safe_read,),
            allowed_saved_trust_paths=allowed_trust,
        )

    def _backend(
        self,
        *,
        grants: tuple[PermissionGrant, ...] = (),
        saved_trust_paths: tuple[str, ...] = (),
    ) -> ReviewerPolicyFixtureBackend:
        """Make a synthetic backend scoped to this test workspace."""
        return ReviewerPolicyFixtureBackend(
            self.workspace,
            grants=grants,
            saved_trust_paths=saved_trust_paths,
        )

    def _quiescence(self, attempt_id: str) -> QuiescenceEvidence:
        """Return synthetic cleanup evidence for this exact test scope."""
        return QuiescenceEvidence(
            attempt_id=attempt_id,
            configuration_identity=self.configuration,
            candidate_scope_id=self.candidate,
            attempt_stopped=True,
            children_stopped=True,
            scope_complete=True,
            source="fixture",
            evidence_reference="fixture:quiescence",
        )

    def test_scoped_inherited_read_and_saved_trust_are_accepted_as_fixtures(
        self,
    ) -> None:
        """Only the exact candidate read and exact confined trust are allowed."""
        trust_path = str(self.workspace)
        backend = self._backend(
            grants=(
                PermissionGrant(
                    self.safe_read,
                    "allow",
                    "fixture-inherited-candidate-read",
                    True,
                ),
            ),
            saved_trust_paths=(trust_path,),
        )
        lease = self.manager.prepare(
            self._requirements(allowed_trust=(trust_path,)),
            backend,
            controller_run_id="fixture:run-7",
            controller_attempt_id="fixture:review-attempt-3",
        )
        try:
            self.assertFalse(self.manager.production_eligible)
            observation = backend.observe(self.configuration, self.candidate)
            self.assertEqual(observation.source, "fixture")
            lease.apply()
            lease.revalidate_before_launch()
        finally:
            lease.close(self._quiescence(lease.attempt_id))

    def test_inherited_grants_cannot_write_protected_paths_or_read_elsewhere(
        self,
    ) -> None:
        """Inherited approvals outside the candidate read block preparation."""
        grants = (
            PermissionGrant(
                Permission("write", str(self.workspace)),
                "allow",
                "fixture-inherited-write",
                True,
            ),
            PermissionGrant(
                Permission("write", str(self.workspace / ".git")),
                "allow",
                "fixture-inherited-git-write",
                True,
            ),
            PermissionGrant(
                Permission("read", str(self.root / "unrelated")),
                "allow",
                "fixture-inherited-unrelated-read",
                True,
            ),
        )
        for grant in grants:
            with self.subTest(permission=grant.permission):
                backend = self._backend(grants=(grant,))
                with self.assertRaises(PolicyVerificationError):
                    self.manager.prepare(self._requirements(), backend)
                self.assertEqual(backend.user_rules, [])
                self.assertEqual(list(self.journal.glob("intent-*.json")), [])

    def test_unknown_or_unconfined_saved_trust_blocks_preparation(self) -> None:
        """Trust must be inventoried, confined and explicitly allowed."""
        trust_path = str(self.workspace)
        unknown = self._backend(saved_trust_paths=(trust_path,))
        unknown.trust_known = False
        with self.assertRaises(PolicyVerificationError):
            self.manager.prepare(
                self._requirements(allowed_trust=(trust_path,)),
                unknown,
            )

        unconfined = self._backend(saved_trust_paths=(trust_path,))
        unconfined.trust_effects_confined = False
        with self.assertRaises(PolicyVerificationError):
            self.manager.prepare(
                self._requirements(allowed_trust=(trust_path,)),
                unconfined,
            )

        outside = self._backend(saved_trust_paths=(str(self.root / "unrelated"),))
        outside.trust_effects_confined = True
        with self.assertRaises(PolicyVerificationError):
            self.manager.prepare(self._requirements(), outside)

    def test_unknown_grants_or_policy_layers_block_preparation(self) -> None:
        """Unobservable effective approvals or layers fail before mutation."""
        unknown_grants = self._backend()
        unknown_grants.grants_known = False
        with self.assertRaises(PolicyVerificationError):
            self.manager.prepare(self._requirements(), unknown_grants)

        unknown_layer = self._backend()
        unknown_layer.layers_known["repository"] = False
        with self.assertRaises(PolicyVerificationError):
            self.manager.prepare(self._requirements(), unknown_layer)

        self.assertEqual(list(self.journal.glob("intent-*.json")), [])

    def test_private_intent_journal_binds_config_candidate_and_attempt(self) -> None:
        """The fixture intent remains private and scoped before rule changes."""
        backend = self._backend()
        lease = self.manager.prepare(
            self._requirements(),
            backend,
            controller_run_id="fixture:run-9",
            controller_attempt_id="fixture:review-attempt-5",
        )
        try:
            intent_paths = tuple(self.journal.glob("intent-*.json"))
            self.assertEqual(len(intent_paths), 1)
            directory_mode = stat.S_IMODE(os.stat(self.journal).st_mode)
            file_mode = stat.S_IMODE(os.stat(intent_paths[0]).st_mode)
            self.assertEqual(directory_mode, 0o700)
            self.assertEqual(file_mode, 0o600)

            payload = json.loads(intent_paths[0].read_text(encoding="utf-8"))
            self.assertEqual(payload["configuration_identity"], self.configuration)
            self.assertEqual(payload["candidate_scope_id"], self.candidate)
            self.assertEqual(payload["controller_run_id"], "fixture:run-9")
            self.assertEqual(
                payload["controller_attempt_id"], "fixture:review-attempt-5"
            )
            self.assertEqual(payload["status"], "prepared")
            self.assertEqual(payload["before"]["source"], "fixture")
            self.assertTrue(payload["before"]["effective_fingerprint"])
            self.assertTrue(payload["before"]["policy_verified"])
            self.assertEqual(
                {layer["name"] for layer in payload["before"]["layers"]},
                {"managed", "user", "repository"},
            )
            self.assertTrue(payload["before"]["grants_known"])
            self.assertTrue(payload["before"]["trust_known"])
            self.assertEqual(
                payload["requirements"]["policy_id"],
                "reviewer-sealed-read-only",
            )
            self.assertEqual(payload["requirements"]["sandbox_mode"], "copilot-native")
            protected_paths = {
                item["resource"]
                for item in payload["requirements"]["required_denials"]
            }
            self.assertEqual(
                protected_paths,
                {str(self.workspace), str(self.workspace / ".git")},
            )
            serialized = intent_paths[0].read_text(encoding="utf-8").lower()
            for sensitive_key in ("access_token", "refresh_token", "password"):
                self.assertNotIn(sensitive_key, serialized)
        finally:
            lease.close(self._quiescence(lease.attempt_id))


if __name__ == "__main__":
    unittest.main()
