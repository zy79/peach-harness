"""Local-fixture tests for the reviewer rule lifecycle contract.

The fake backend and evidence in this file exercise contracts only. They do
not read or alter a real Copilot configuration, launch a provider, or prove
authority, process quiescence, isolation, or product qualification.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from peach.reviewer_policy import (
    LockTimeoutError,
    Permission,
    PermissionGrant,
    PolicyLayer,
    PolicyObservation,
    PolicyRule,
    PolicyVerificationError,
    QuiescenceEvidence,
    QuiescenceRequiredError,
    ReviewerPolicyError,
    ReviewerRuleManager,
    ReviewerPolicyRequirements,
    UnresolvedIntentError,
)


CONFIGURATION = "fixture:copilot-user-config"
CANDIDATE = "fixture:candidate:sha256:abc123"
WORKSPACE = "/fixture/project"
PROTECTED = (
    Permission("write", WORKSPACE),
    Permission("write", "/fixture/project/.git"),
)
SAFE_READ = Permission("read", CANDIDATE)
UNRELATED = PolicyRule(
    "existing-user-read",
    SAFE_READ,
    "allow",
)


def requirements(configuration_identity: str = CONFIGURATION,
                  *, saved_trust: tuple[str, ...] = ()) -> ReviewerPolicyRequirements:
    """Return a fixture reviewer request with only candidate reads allowed."""
    return ReviewerPolicyRequirements(
        configuration_identity=configuration_identity,
        candidate_scope_id=CANDIDATE,
        required_denials=PROTECTED,
        allowed_grants=(SAFE_READ,),
        allowed_saved_trust_paths=saved_trust,
    )


def quiescence(attempt_id: str,
               configuration_identity: str = CONFIGURATION,
               *, children_stopped: bool = True) -> QuiescenceEvidence:
    """Return explicitly synthetic exact-scope quiescence assertions."""
    return QuiescenceEvidence(
        attempt_id=attempt_id,
        configuration_identity=configuration_identity,
        candidate_scope_id=CANDIDATE,
        attempt_stopped=True,
        children_stopped=children_stopped,
        scope_complete=True,
        source="fixture",
        evidence_reference="fixture:quiescence",
    )


class FixtureBackend:
    """Mutable policy fixture that mutates only entries named by the caller."""

    def __init__(self, configuration_identity: str = CONFIGURATION) -> None:
        self.configuration_identity = configuration_identity
        self.managed_rules: list[PolicyRule] = []
        self.user_rules: list[PolicyRule] = [UNRELATED]
        self.repository_rules: list[PolicyRule] = []
        self.effective_rules: list[PolicyRule] = [UNRELATED]
        self.grants: tuple[PermissionGrant, ...] = (
            PermissionGrant(SAFE_READ, "allow", "inherited_approval", True),
        )
        self.grants_known = True
        self.layers_known = {"managed": True, "user": True, "repository": True}
        self.omit_layer: str | None = None
        self.policy_verified = True
        self.trust_known = True
        self.trust_paths: tuple[str, ...] = ()
        self.trust_effects_confined: bool | None = None
        self.sandbox_prerequisites_known = True
        self.sandbox_enabled = True
        self.sandbox_read_only = True
        self.sandbox_mode = "copilot-native"
        self.policy_control_boundary_known = True
        self.policy_control_isolated = True
        self.suppress_effective_updates = False
        self.leave_effective_rules_on_remove = False
        self.fingerprint_marker = ""
        self.policy_identity_override: tuple[str, int] | None = None
        self.policy_identity_after_remove: tuple[str, int] | None = None
        self.fail_add_after: int | None = None
        self.fail_remove_after: int | None = None

    def observe(self, configuration_identity: str,
                candidate_scope_id: str) -> PolicyObservation:
        """Return the complete current synthetic policy inventory."""
        if configuration_identity != self.configuration_identity:
            raise AssertionError("fixture observed the wrong configuration identity")
        if candidate_scope_id != CANDIDATE:
            raise AssertionError("fixture observed the wrong candidate")
        rules_by_layer = {
            "managed": self.managed_rules,
            "user": self.user_rules,
            "repository": self.repository_rules,
        }
        layers = tuple(
            PolicyLayer(name, self.layers_known[name], tuple(rules_by_layer[name]))
            for name in ("managed", "user", "repository")
            if name != self.omit_layer
        )
        effective = tuple(self.effective_rules)
        state = json.dumps(
            [(rule.rule_id, rule.permission.capability, rule.permission.resource,
              rule.effect, rule.owner_attempt) for rule in effective],
            sort_keys=True,
        ).encode("utf-8")
        fingerprint = hashlib.sha256(state + self.fingerprint_marker.encode("utf-8")).hexdigest()
        policy_id, policy_version = self.policy_identity_override or (
            "reviewer-sealed-read-only", 1
        )
        return PolicyObservation(
            configuration_identity=configuration_identity,
            candidate_scope_id=candidate_scope_id,
            policy_id=policy_id,
            policy_version=policy_version,
            effective_fingerprint=fingerprint,
            policy_verified=self.policy_verified,
            layers=layers,
            effective_rules=effective,
            grants=self.grants,
            grants_known=self.grants_known,
            saved_trust_paths=self.trust_paths,
            trust_known=self.trust_known,
            trust_effects_confined=self.trust_effects_confined,
            sandbox_mode=self.sandbox_mode,
            sandbox_enabled=self.sandbox_enabled,
            sandbox_read_only=self.sandbox_read_only,
            sandbox_prerequisites_known=self.sandbox_prerequisites_known,
            policy_control_boundary_known=self.policy_control_boundary_known,
            policy_control_isolated=self.policy_control_isolated,
            source="fixture",
            evidence_reference="fixture:policy-observation",
        )

    def add_user_rules(self, configuration_identity: str,
                       rules: tuple[PolicyRule, ...]) -> None:
        """Add exact new fixture entries, optionally simulating a partial write."""
        self._require_configuration(configuration_identity)
        added = 0
        for rule in rules:
            if any(existing.rule_id == rule.rule_id for existing in self.user_rules):
                raise ReviewerPolicyError("fixture rule ID already exists")
            self.user_rules.append(rule)
            if not self.suppress_effective_updates:
                self.effective_rules.append(rule)
            added += 1
            if self.fail_add_after is not None and added >= self.fail_add_after:
                self.fail_add_after = None
                raise OSError("synthetic interrupted apply")

    def remove_user_rules(self, configuration_identity: str,
                          rules: tuple[PolicyRule, ...]) -> None:
        """Remove only exact matching fixture entries, optionally partially."""
        self._require_configuration(configuration_identity)
        removed = 0
        for rule in rules:
            if rule not in self.user_rules:
                raise ReviewerPolicyError("fixture refuses to remove a changed rule")
            self.user_rules.remove(rule)
            if rule in self.effective_rules and not self.leave_effective_rules_on_remove:
                self.effective_rules.remove(rule)
            removed += 1
            if self.fail_remove_after is not None and removed >= self.fail_remove_after:
                self.fail_remove_after = None
                raise OSError("synthetic interrupted cleanup")
        if self.policy_identity_after_remove is not None:
            self.policy_identity_override = self.policy_identity_after_remove

    def add_unrelated_user_rule(self, rule: PolicyRule) -> None:
        """Simulate a concurrent user edit without replacing existing rules."""
        self.user_rules.append(rule)
        self.effective_rules.append(rule)

    def _require_configuration(self, configuration_identity: str) -> None:
        if configuration_identity != self.configuration_identity:
            raise AssertionError("fixture mutation used the wrong configuration identity")


class ReviewerRuleLifecycleTests(unittest.TestCase):
    """Exercise prepare/apply/revalidate/close and restart reconciliation."""

    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_directory.name)
        self.backend = FixtureBackend()
        self.manager = ReviewerRuleManager(self.root, lock_timeout=0.05)

    def tearDown(self) -> None:
        self.temp_directory.cleanup()

    def test_successful_lifecycle_persists_intent_then_removes_owned_rules(self) -> None:
        """The before-state precedes mutation and cleanup preserves prior rules."""
        lease = self.manager.prepare(requirements(), self.backend)
        journal = next(self.root.glob("intent-*.json"))
        record = json.loads(journal.read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "prepared")
        self.assertEqual(record["before"]["layers"][1]["rules"][0]["rule_id"],
                         UNRELATED.rule_id)
        self.assertFalse(self.manager.production_eligible)
        self.assertEqual(self.backend.user_rules, [UNRELATED])

        applied = lease.apply()
        self.assertEqual(lease.status, "applied")
        self.assertTrue(set(PROTECTED).issubset({
            rule.permission for rule in applied.effective_rules if rule.effect == "deny"
        }))
        lease.revalidate_before_launch()
        lease.close(quiescence(lease.attempt_id))

        self.assertEqual(lease.status, "closed")
        self.assertEqual(self.backend.user_rules, [UNRELATED])
        self.assertEqual(json.loads(journal.read_text(encoding="utf-8"))["status"],
                         "closed")

    def test_configuration_lock_serializes_same_identity_but_not_other_identity(self) -> None:
        """A held identity blocks another lease while a disjoint config can proceed."""
        first = self.manager.prepare(requirements(), self.backend)
        with self.assertRaises(LockTimeoutError):
            self.manager.prepare(requirements(), self.backend)

        other_backend = FixtureBackend("fixture:second-user-config")
        other = self.manager.prepare(
            requirements("fixture:second-user-config"), other_backend
        )
        other.close(quiescence(other.attempt_id, "fixture:second-user-config"))
        first.close(quiescence(first.attempt_id))

    def test_lock_timeout_rejects_nan_infinity_and_overflow(self) -> None:
        """Lock acquisition timeouts must remain bounded finite values."""
        for index, timeout in enumerate(
            (float("nan"), float("inf"), float("-inf"), 10**10000)
        ):
            with self.subTest(timeout_case=index):
                with self.assertRaises(ValueError):
                    ReviewerRuleManager(self.root, lock_timeout=timeout)

    def test_cleanup_rejects_owned_rule_left_in_effective_policy(self) -> None:
        """Removing a user entry is insufficient if its effective rule remains."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        lease.revalidate_before_launch()
        owned_rules = tuple(rule for rule in self.backend.user_rules if rule.owner_attempt)
        self.backend.leave_effective_rules_on_remove = True

        with self.assertRaisesRegex(ReviewerPolicyError, "cleanup needs reconciliation"):
            lease.close(quiescence(lease.attempt_id))
        self.assertEqual(lease.status, "cleanup_pending")
        self.assertFalse(any(rule.owner_attempt for rule in self.backend.user_rules))
        self.assertTrue(any(rule in self.backend.effective_rules for rule in owned_rules))

        lease._release()
        self.backend.effective_rules = [
            rule for rule in self.backend.effective_rules
            if rule.owner_attempt != lease.attempt_id
        ]
        self.backend.leave_effective_rules_on_remove = False
        self.manager.recover(CONFIGURATION, self.backend, quiescence(lease.attempt_id))

    def test_cleanup_rejects_effective_identity_or_fingerprint_drift(self) -> None:
        """The restored effective policy must match its recorded identity."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        lease.revalidate_before_launch()
        self.backend.fingerprint_marker = "unexpected-drift"

        with self.assertRaisesRegex(ReviewerPolicyError, "cleanup needs reconciliation"):
            lease.close(quiescence(lease.attempt_id))
        self.assertEqual(lease.status, "cleanup_pending")
        self.assertFalse(any(rule.owner_attempt for rule in self.backend.user_rules))
        lease._release()
        self.backend.fingerprint_marker = ""
        self.manager.recover(CONFIGURATION, self.backend, quiescence(lease.attempt_id))

        identity_lease = self.manager.prepare(requirements(), self.backend)
        identity_lease.apply()
        identity_lease.revalidate_before_launch()
        self.backend.policy_identity_after_remove = ("unexpected-policy", 1)
        with self.assertRaisesRegex(ReviewerPolicyError, "cleanup needs reconciliation"):
            identity_lease.close(quiescence(identity_lease.attempt_id))
        self.assertEqual(identity_lease.status, "cleanup_pending")
        identity_lease._release()
        self.backend.policy_identity_override = None
        self.backend.policy_identity_after_remove = None
        self.manager.recover(
            CONFIGURATION, self.backend, quiescence(identity_lease.attempt_id)
        )

    def test_concurrent_unrelated_user_edit_is_preserved(self) -> None:
        """Cleanup removes only owned IDs and keeps a later unrelated user rule."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        extra = PolicyRule("concurrent-deny", Permission("write", "/other"), "deny")
        self.backend.add_unrelated_user_rule(extra)
        lease.revalidate_before_launch()
        lease.close(quiescence(lease.attempt_id))

        self.assertIn(UNRELATED, self.backend.user_rules)
        self.assertIn(extra, self.backend.user_rules)
        self.assertFalse(any(rule.owner_attempt == lease.attempt_id
                             for rule in self.backend.user_rules))

    def test_missing_or_unknown_policy_layers_fail_before_intent_or_mutation(self) -> None:
        """Missing layers and unknown effective policy/grant/trust/sandbox fail closed."""
        cases = (
            ("missing_layer", lambda backend: setattr(backend, "omit_layer", "repository")),
            ("unknown_layer", lambda backend: backend.layers_known.__setitem__("user", False)),
            ("unknown_effective", lambda backend: setattr(backend, "policy_verified", False)),
            ("unknown_grants", lambda backend: setattr(backend, "grants_known", False)),
            ("unknown_trust", lambda backend: setattr(backend, "trust_known", False)),
            ("unknown_sandbox", lambda backend: setattr(
                backend, "sandbox_prerequisites_known", False)),
            ("disabled_sandbox", lambda backend: setattr(backend, "sandbox_enabled", False)),
            ("unknown_control_boundary", lambda backend: setattr(
                backend, "policy_control_boundary_known", False)),
            ("unisolated_control_boundary", lambda backend: setattr(
                backend, "policy_control_isolated", False)),
        )
        for label, change in cases:
            with self.subTest(label=label):
                backend = FixtureBackend()
                change(backend)
                with self.assertRaises(PolicyVerificationError):
                    self.manager.prepare(requirements(), backend)
                self.assertEqual(backend.user_rules, [UNRELATED])
                self.assertEqual(list(self.root.glob("intent-*.json")), [])

    def test_unsafe_inherited_grant_is_rejected_but_scoped_read_grant_is_observed(self) -> None:
        """An inherited approval for a protected path cannot be overridden."""
        backend = FixtureBackend()
        unsafe = PermissionGrant(PROTECTED[0], "allow", "inherited_approval", True)
        backend.grants = backend.grants + (unsafe,)
        with self.assertRaisesRegex(PolicyVerificationError, "inherited grant"):
            self.manager.prepare(requirements(), backend)
        self.assertEqual(backend.user_rules, [UNRELATED])

        safe_lease = self.manager.prepare(requirements(), FixtureBackend())
        safe_lease.close(quiescence(safe_lease.attempt_id))

    def test_effective_allow_rule_is_checked_even_if_grant_inventory_omits_it(self) -> None:
        """The effective permission list cannot broaden a stale grant inventory."""
        backend = FixtureBackend()
        unlisted = PolicyRule("unlisted-shell", Permission("shell", "*"), "allow")
        backend.repository_rules.append(unlisted)
        backend.effective_rules.append(unlisted)
        with self.assertRaisesRegex(PolicyVerificationError, "effective policy rule"):
            self.manager.prepare(requirements(), backend)
        self.assertEqual(backend.user_rules, [UNRELATED])
        self.assertEqual(list(self.root.glob("intent-*.json")), [])

    def test_saved_trust_must_be_known_confined_and_explicitly_scoped(self) -> None:
        """Unknown trust and out-of-scope saved trust block preparation."""
        unknown = FixtureBackend()
        unknown.trust_known = False
        with self.assertRaises(PolicyVerificationError):
            self.manager.prepare(requirements(), unknown)

        unapproved = FixtureBackend()
        unapproved.trust_paths = (WORKSPACE,)
        unapproved.trust_effects_confined = True
        with self.assertRaisesRegex(PolicyVerificationError, "outside the approved"):
            self.manager.prepare(requirements(), unapproved)

        scoped = FixtureBackend()
        scoped.trust_paths = (WORKSPACE,)
        scoped.trust_effects_confined = True
        lease = self.manager.prepare(requirements(saved_trust=(WORKSPACE,)), scoped)
        lease.close(quiescence(lease.attempt_id))

    def test_apply_rechecks_before_state_and_rejects_intervening_policy_edit(self) -> None:
        """A policy change after preparation prevents the first mutation."""
        lease = self.manager.prepare(requirements(), self.backend)
        extra = PolicyRule("late-rule", Permission("deny", "/other"), "deny")
        self.backend.add_unrelated_user_rule(extra)
        with self.assertRaises(PolicyVerificationError):
            lease.apply()
        self.assertEqual(self.backend.user_rules, [UNRELATED, extra])
        lease.close(quiescence(lease.attempt_id))

    def test_apply_fails_when_user_rule_does_not_change_effective_policy(self) -> None:
        """A stored user entry alone is insufficient if effective denial is absent."""
        self.backend.suppress_effective_updates = True
        lease = self.manager.prepare(requirements(), self.backend)
        with self.assertRaisesRegex(ReviewerPolicyError, "application needs reconciliation"):
            lease.apply()
        self.assertTrue(any(rule.owner_attempt == lease.attempt_id
                            for rule in self.backend.user_rules))
        attempt_id = lease.attempt_id
        lease._release()
        self.manager.recover(CONFIGURATION, self.backend, quiescence(attempt_id))
        self.assertEqual(self.backend.user_rules, [UNRELATED])

    def test_interrupted_apply_is_journaled_and_recovered_without_reapplying(self) -> None:
        """Recovery removes only a partial application after exact quiescence."""
        self.backend.fail_add_after = 1
        lease = self.manager.prepare(requirements(), self.backend)
        with self.assertRaisesRegex(ReviewerPolicyError, "application needs reconciliation"):
            lease.apply()
        self.assertEqual(lease.status, "reconcile_required")
        owned = [rule for rule in self.backend.user_rules if rule.owner_attempt]
        self.assertEqual(len(owned), 1)
        attempt_id = lease.attempt_id
        lease._release()  # Simulate the OS releasing locks after a process crash.

        restarted_manager = ReviewerRuleManager(self.root, lock_timeout=0.05)
        with self.assertRaises(UnresolvedIntentError):
            restarted_manager.prepare(requirements(), self.backend)
        restarted_manager.recover(CONFIGURATION, self.backend, quiescence(attempt_id))

        self.assertEqual(self.backend.user_rules, [UNRELATED])
        recovered = json.loads(next(self.root.glob("intent-*.json")).read_text())
        self.assertEqual(recovered["status"], "closed")

    def test_interrupted_cleanup_recovery_finishes_exact_owned_removal(self) -> None:
        """An interrupted close retains an unresolved journal and cleans leftovers."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        lease.revalidate_before_launch()
        self.backend.fail_remove_after = 1
        with self.assertRaisesRegex(ReviewerPolicyError, "cleanup needs reconciliation"):
            lease.close(quiescence(lease.attempt_id))
        self.assertEqual(lease.status, "cleanup_pending")
        self.assertEqual(len([rule for rule in self.backend.user_rules
                              if rule.owner_attempt]), 1)
        attempt_id = lease.attempt_id
        lease._release()  # Simulate restart after a durable partial cleanup.

        restarted_manager = ReviewerRuleManager(self.root, lock_timeout=0.05)
        restarted_manager.recover(CONFIGURATION, self.backend, quiescence(attempt_id))
        self.assertEqual(self.backend.user_rules, [UNRELATED])

    def test_uncertain_quiescence_keeps_rules_and_lease_locked(self) -> None:
        """Cleanup refuses to remove rules while any child may remain active."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        with self.assertRaises(QuiescenceRequiredError):
            lease.close(quiescence(lease.attempt_id, children_stopped=False))
        self.assertEqual(lease.status, "applied")
        self.assertEqual(len([rule for rule in self.backend.user_rules
                              if rule.owner_attempt]), len(PROTECTED))
        with self.assertRaises(LockTimeoutError):
            self.manager.prepare(requirements(), self.backend)
        lease.close(quiescence(lease.attempt_id))

    def test_uncertain_ownership_preserves_rules_and_blocks_reuse_until_repaired(self) -> None:
        """A changed owned rule is not removed until exact ownership is restored."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        owned = next(rule for rule in self.backend.user_rules if rule.owner_attempt)
        changed = replace(owned, effect="allow")
        index = self.backend.user_rules.index(owned)
        self.backend.user_rules[index] = changed
        self.backend.effective_rules[self.backend.effective_rules.index(owned)] = changed
        with self.assertRaises(PolicyVerificationError):
            lease.revalidate_before_launch()
        with self.assertRaises(ReviewerPolicyError):
            lease.close(quiescence(lease.attempt_id))
        self.assertIn(changed, self.backend.user_rules)
        attempt_id = lease.attempt_id
        lease._release()

        with self.assertRaises(UnresolvedIntentError):
            self.manager.prepare(requirements(), self.backend)
        # An operator restores the exact observed ownership state; recovery is
        # then able to remove the launcher entry without touching other rules.
        self.backend.user_rules[index] = owned
        self.backend.effective_rules[self.backend.effective_rules.index(changed)] = owned
        self.manager.recover(CONFIGURATION, self.backend, quiescence(attempt_id))
        self.assertEqual(self.backend.user_rules, [UNRELATED])

    def test_added_unrelated_rule_that_exceeds_policy_scope_blocks_revalidation(self) -> None:
        """Concurrent rule edits are retained, but unsafe grants block launch."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        unsafe = PolicyRule("concurrent-unsafe", PROTECTED[0], "allow")
        self.backend.add_unrelated_user_rule(unsafe)
        with self.assertRaises(PolicyVerificationError):
            lease.revalidate_before_launch()
        self.assertIn(unsafe, self.backend.user_rules)
        with self.assertRaises(ReviewerPolicyError):
            lease.close(quiescence(lease.attempt_id))
        self.assertTrue(any(rule.owner_attempt == lease.attempt_id
                            for rule in self.backend.user_rules))

    def test_unjournaled_attempt_owned_rule_blocks_revalidation_and_cleanup(self) -> None:
        """An extra current-attempt owner marker cannot enter active state unnoticed."""
        lease = self.manager.prepare(requirements(), self.backend)
        lease.apply()
        extra = PolicyRule(
            "unrecorded-current-attempt",
            SAFE_READ,
            "allow",
            owner_attempt=lease.attempt_id,
        )
        effective_only = PolicyRule(
            "unrecorded-effective-attempt",
            SAFE_READ,
            "allow",
            owner_attempt=lease.attempt_id,
        )
        self.backend.add_unrelated_user_rule(extra)
        self.backend.effective_rules.append(effective_only)

        with self.assertRaises(PolicyVerificationError):
            lease.revalidate_before_launch()
        self.assertEqual(lease.status, "blocked")
        with self.assertRaises(ReviewerPolicyError):
            lease.close(quiescence(lease.attempt_id))
        self.assertIn(extra, self.backend.user_rules)
        self.assertIn(effective_only, self.backend.effective_rules)
        self.assertTrue(any(rule.owner_attempt == lease.attempt_id
                            and rule.rule_id != extra.rule_id
                            for rule in self.backend.user_rules))

        self.backend.user_rules.remove(extra)
        self.backend.effective_rules.remove(extra)
        self.backend.effective_rules.remove(effective_only)
        lease.close(quiescence(lease.attempt_id))


if __name__ == "__main__":
    unittest.main()
