"""Versioned role-profile targets and their declared evidence pins.

The entries in this module are initial targets from the approved
implementation plan. They are configuration declarations only: neither a
profile entry nor evidence that matches its pins establishes runtime or
product qualification.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, Mapping

ProfileRole = Literal["coder", "reviewer"]
QualificationStatus = Literal["declared_unqualified"]


class ProfileError(ValueError):
    """A role profile or binding is malformed or unavailable."""


@dataclass(frozen=True)
class AttestationPins:
    """Requested values and expected runtime identity pins for a role profile.

    ``None`` means that the profile does not have a static expected value.
    Mandatory identity and policy pins still fail closed when unset. The CLI
    executable version is the exception: it must be observed and recorded for
    every attempt, but the initial role profiles do not pin a specific release.
    """

    executable: str | None
    executable_identity: str | None
    executable_version: str | None
    interface: str | None
    requested_provider: str | None
    requested_model: str | None
    requested_effort: str | None
    account_reference: str | None
    billing_class: str | None
    target_host_identity: str | None
    effective_configuration_fingerprint: str | None
    isolation_mode: str | None
    adapter_protocol_version: str | None

    def __post_init__(self) -> None:
        """Allow only explicit unset values or non-empty textual pins."""
        for field_name, value in self.__dict__.items():
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise ProfileError(
                    f"attestation pin must be non-empty text or None: {field_name}"
                )


@dataclass(frozen=True)
class PolicyBinding:
    """A declared role-policy target, without a claim that it is effective."""

    policy_id: str
    version: int
    permission_scope: str

    def __post_init__(self) -> None:
        """Reject incomplete policy declarations and ambiguous versions."""
        if (
            not isinstance(self.policy_id, str)
            or not self.policy_id.strip()
            or not isinstance(self.permission_scope, str)
            or not self.permission_scope.strip()
        ):
            raise ProfileError("policy ID and permission scope are required")
        if type(self.version) is not int or self.version < 1:
            raise ProfileError("policy version must be a positive integer")


@dataclass(frozen=True)
class RoleProfile:
    """A versioned, declared selection for one PEACH role.

    Profile declarations pin only known target values. Unknown account and
    isolation details remain unset and therefore cannot pass mandatory
    runtime attestation validation. ``qualification_status`` is deliberately
    fixed to ``declared_unqualified`` in this slice.
    """

    profile_id: str
    version: int
    role: ProfileRole
    harness: str
    pins: AttestationPins
    policy: PolicyBinding
    qualification_status: QualificationStatus = "declared_unqualified"

    def __post_init__(self) -> None:
        """Validate the profile's stable identity and declared state."""
        if (
            not isinstance(self.profile_id, str)
            or not self.profile_id.strip()
            or not isinstance(self.harness, str)
            or not self.harness.strip()
        ):
            raise ProfileError("profile ID and harness are required")
        if type(self.version) is not int or self.version < 1:
            raise ProfileError("profile version must be a positive integer")
        if self.role not in ("coder", "reviewer"):
            raise ProfileError("profile role must be coder or reviewer")
        if not isinstance(self.pins, AttestationPins):
            raise ProfileError("profile attestation pins are required")
        if not isinstance(self.policy, PolicyBinding):
            raise ProfileError("profile policy binding is required")
        if self.qualification_status != "declared_unqualified":
            raise ProfileError("IP-05A profiles must remain unqualified")


PROFILE_REGISTRY_VERSION = 1

_ROLE_PROFILE_BINDINGS: dict[ProfileRole, RoleProfile] = {
    "coder": RoleProfile(
        profile_id="codex-primary-coder",
        version=1,
        role="coder",
        harness="codex",
        pins=AttestationPins(
            executable="codex",
            executable_identity=None,
            executable_version=None,
            interface="exec",
            requested_provider=None,
            requested_model="gpt-6-luna",
            requested_effort="xhigh",
            account_reference=None,
            billing_class="subscription",
            target_host_identity=None,
            effective_configuration_fingerprint=None,
            isolation_mode=None,
            adapter_protocol_version="1",
        ),
        policy=PolicyBinding(
            policy_id="coder-managed-worktree",
            version=1,
            permission_scope="managed-worktree-target",
        ),
    ),
    "reviewer": RoleProfile(
        profile_id="copilot-primary-reviewer",
        version=1,
        role="reviewer",
        harness="github-copilot-cli",
        pins=AttestationPins(
            executable="copilot",
            executable_identity=None,
            executable_version=None,
            interface="prompt",
            requested_provider=None,
            requested_model="mai-code-2-flash",
            requested_effort="max",
            account_reference=None,
            billing_class="subscription",
            target_host_identity=None,
            effective_configuration_fingerprint=None,
            isolation_mode=None,
            adapter_protocol_version="1",
        ),
        policy=PolicyBinding(
            policy_id="reviewer-sealed-read-only",
            version=1,
            permission_scope="sealed-candidate-and-approved-plan-target",
        ),
    ),
}

ROLE_PROFILE_BINDINGS: Mapping[ProfileRole, RoleProfile] = MappingProxyType(
    _ROLE_PROFILE_BINDINGS
)


def get_role_profile(role: str) -> RoleProfile:
    """Return the declared profile bound to ``role``.

    Args:
        role: Canonical PEACH role name, ``coder`` or ``reviewer``.

    Returns:
        The immutable versioned profile declaration for the role.

    Raises:
        ProfileError: If the role is unknown or is not a string.
    """
    if not isinstance(role, str) or role not in ROLE_PROFILE_BINDINGS:
        raise ProfileError("unknown role profile binding")
    return ROLE_PROFILE_BINDINGS[role]  # type: ignore[index]
