"""Execute confirmed checks on isolated views of sealed candidates.

This module prepares a fresh disposable candidate view, constructs a
minimal environment without inherited values, delegates process execution to
an explicit supervisor, and publishes an observed receipt plus its raw evidence. The
supervisor is the process and operating-system policy boundary; this module
does not launch processes itself. Product execution fails closed unless a
trusted verifier accepts a stored qualification record bound to the supervisor,
host, test mode and required capabilities. The opt-in unqualified mode exists
only for synthetic fixtures and must not be used as product evidence.

Required-check selection and cumulative receipt evaluation connect confirmed
contracts to explicit history and execution interfaces. Only synthetic fixture
adapters are integrated here; product acceptance remains unavailable.
Process containment and recovery qualification belong to IP-04. Callers must
keep the workspace at a quiet sequential checkpoint and prevent another PEACH
writer from using it until dispatch and reconciliation finish.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import platform
import re
import shutil
import stat
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Literal, Mapping, Protocol

from .artifacts import ArtifactStore, ArtifactIntegrityError
from .candidate import (
    CandidateError,
    CandidateSeal,
    load_candidate_seal,
    materialize_candidate,
    verify_candidate,
)
from .plan import (
    PlanMapping,
    PlanReconciliationRequired,
    SourceSpan,
    SourceText,
    load_confirmed_plan,
    load_confirmed_plan_record,
)
from .workspace import ManagedWorkspace


CheckOutcome = Literal["passed", "failed", "skipped", "no_op", "uncertain"]
# V3 adds a retained command/environment context; v2 lacks enough data for
# offline replay to verify those receipt bindings, so it fails closed.
_RECEIPT_FORMAT = "peach-check-receipt-3"
_EXECUTION_CONTEXT_FORMAT = "peach-check-execution-context-2"
_ATTEMPT_FORMAT = "peach-check-attempt-1"
_QUALIFICATION_FORMAT = "peach-supervisor-qualification-1"
_OUTPUT_FORMAT = "peach-check-outputs-1"
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SENSITIVE_ENV_RE = re.compile(
    r"(?:SECRET|TOKEN|PASSWORD|CREDENTIAL|AUTH|API.?KEY|PRIVATE.?KEY|"
    r"AWS|AZURE|GCP|GITHUB|GITLAB|OPENAI|CODEX|COPILOT|SSH|GPG)",
    re.IGNORECASE,
)
_SUPERVISOR_ENV_KEYS = frozenset(
    {
        "HOME",
        "TMPDIR",
        "TMP",
        "TEMP",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "PEACH_TEST_OUTPUT",
    }
)
_SENSITIVE_DIRECTORY_NAMES = frozenset(
    {
        ".ssh",
        ".gnupg",
        ".aws",
        ".azure",
        ".codex",
        ".password-store",
        ".pki",
        "keyrings",
        "credentials",
        "secrets",
    }
)
_PRODUCT_CAPABILITIES = frozenset(
    {
        "candidate_view_isolation",
        "credential_isolation",
        "network_restriction",
        "process_containment",
        "evidence_store_isolation",
        "effective_policy_verification",
    }
)


class CheckExecutionError(RuntimeError):
    """A confirmed check could not be prepared or its receipt published."""


class CheckPolicyError(CheckExecutionError, ValueError):
    """A test policy or requested execution boundary is invalid."""


class CheckSupervisorQualificationError(CheckPolicyError):
    """The selected supervisor is not qualified for the requested use."""


class DuplicateCheckAttemptError(CheckExecutionError):
    """An attempt ID was already reserved and cannot be replayed."""


class CheckReceiptPublicationError(CheckExecutionError):
    """Execution was observed but durable evidence could not be published."""


class CheckContractConfirmationError(CheckExecutionError, ValueError):
    """A proposed check contract cannot be bound to a confirmed plan."""


class CheckReceiptVerificationError(CheckExecutionError):
    """A receipt or its referenced evidence cannot establish a passing run."""


class SupervisorQualificationVerifier(Protocol):
    """Authority adapter for stored supervisor qualification artifacts.

    Fixture verifiers must set ``fixture_only=True``. IP-03B intentionally has
    no registered production verifier, so caller-provided implementations can
    never authorize product dispatch in this step.
    """

    @property
    def identity(self) -> str:
        """Stable identifier for the qualification authority implementation."""

    @property
    def fixture_only(self) -> bool:
        """Whether this verifier is synthetic and barred from product use."""

    def verify(
        self,
        store: ArtifactStore,
        digest: str,
        document: Mapping[str, object],
    ) -> bool:
        """Verify the qualification record's authority and provenance."""


@dataclass(frozen=True)
class CheckDefinition:
    """An owner-confirmed command and its observable result contract.

    ``command`` is an argument vector; shell strings are not accepted.
    ``working_directory`` is a relative directory inside the sealed candidate.
    ``success_pattern`` must match actual test-runner output for a successful
    run. ``skipped_pattern`` identifies output that means required tests were
    skipped, while ``no_op_pattern`` identifies test-runner reports with no
    executed tests. All result expressions are included in the check identity.
    """

    check_id: str
    command: tuple[str, ...]
    success_pattern: str
    working_directory: str = "."
    environment: tuple[tuple[str, str], ...] = ()
    skipped_pattern: str = (
        r"(?im)(?:\bSKIPPED\s*[=:]\s*[1-9][0-9]*\b|"
        r"\b[1-9][0-9]*\s+skipped\b|\bskipped\s*=\s*[1-9][0-9]*\b|"
        r"\btests? skipped\b)"
    )
    no_op_pattern: str = (
        r"(?im)(?:\bRan\s+0\s+tests?\b|\b0\s+(?:tests?|items?)\b|"
        r"\bno tests? (?:ran|found|collected)\b|\bcollected 0 items?\b)"
    )
    declared_outputs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Reject ambiguous commands and malformed output contracts."""
        if (
            not isinstance(self.check_id, str)
            or not self.check_id.strip()
            or "\x00" in self.check_id
        ):
            raise CheckPolicyError("Check ID must be non-empty text")
        if not isinstance(self.command, tuple) or not self.command:
            raise CheckPolicyError("Check command must be a non-empty tuple")
        if any(
            not isinstance(part, str) or not part or "\x00" in part
            for part in self.command
        ):
            raise CheckPolicyError("Check command arguments must be valid text")
        if any(
            not isinstance(pattern, str) or not pattern
            for pattern in (
                self.success_pattern,
                self.skipped_pattern,
                self.no_op_pattern,
            )
        ):
            raise CheckPolicyError("Check result evidence patterns are required")
        try:
            re.compile(self.success_pattern, re.MULTILINE)
            re.compile(self.skipped_pattern, re.MULTILINE | re.IGNORECASE)
            re.compile(self.no_op_pattern, re.MULTILINE | re.IGNORECASE)
        except re.error as error:
            raise CheckPolicyError("Invalid check evidence pattern") from error
        _validate_relative_directory(self.working_directory)
        _validate_environment(self.environment)
        _validate_declared_outputs(self.declared_outputs)

    @property
    def identity(self) -> str:
        """Return the stable SHA-256 identity of the complete check contract."""
        return _digest(_json_bytes(self.document()))

    def document(self) -> dict[str, object]:
        """Return the canonical, secret-free check definition document."""
        return {
            "check_id": self.check_id,
            "command": list(self.command),
            "environment_keys": [key for key, _ in self.environment],
            "environment_digest": _digest(_json_bytes(dict(self.environment))),
            "working_directory": self.working_directory,
            "success_pattern": self.success_pattern,
            "skipped_pattern": self.skipped_pattern,
            "no_op_pattern": self.no_op_pattern,
            "declared_outputs": list(self.declared_outputs),
        }


@dataclass(frozen=True)
class CheckContractSource:
    """Bind one executable check definition to an exact mapped check field."""

    step_id: str
    source: SourceText
    check: CheckDefinition


def confirm_check_contracts(
    store: ArtifactStore,
    plan_digest: str,
    contracts: tuple[CheckContractSource, ...],
    *,
    confirmed_by: str,
) -> str:
    """Persist owner-confirmed executable contracts for every mapped check field.

    The caller must authenticate the Owner, display the exact definitions and
    source references, and retain the resulting digest as the approval record.
    This has the same external Owner-authentication boundary as ``confirm_plan``.
    The authenticated Owner must match the Owner who confirmed the plan.
    Each dispatchable step must have mapped check fields and each field must be
    covered by at least one contract. Several contracts may cite the same field.
    This record establishes neither accepted-step history nor test execution.

    A plan path that has changed since this record's referenced confirmation
    requires a fresh confirmation; no applicability across amendments is inferred.
    """
    document = _check_contract_document(store, plan_digest, contracts, confirmed_by)
    return store.publish(_json_bytes(document))


def _check_contract_document(
    store: ArtifactStore,
    plan_digest: str,
    contracts: tuple[CheckContractSource, ...],
    confirmed_by: str,
    *,
    exact_plan_record: bool = False,
) -> dict[str, object]:
    """Validate coverage and build the exact owner confirmation document.

    Confirmation uses the current authoritative source. Reopening an existing
    artifact uses its exact immutable plan record, leaving current-path drift
    checks to the live execution caller.
    """
    if not isinstance(confirmed_by, str) or not confirmed_by.strip():
        raise CheckContractConfirmationError("A verified Owner identity is required")
    load_plan = load_confirmed_plan_record if exact_plan_record else load_confirmed_plan
    plan = load_plan(store, plan_digest)
    if plan.artifact_digest != plan_digest:
        raise CheckContractConfirmationError(
            "Confirm contracts against the current plan record"
        )
    if confirmed_by.strip() != plan.confirmed_by:
        raise CheckContractConfirmationError(
            "Check contracts must be confirmed by the plan Owner"
        )
    if not isinstance(contracts, tuple) or not contracts:
        raise CheckContractConfirmationError("Confirmed check contracts are required")
    required: set[tuple[str, bytes]] = set()
    for item in plan.mapping.dispatchable_items:
        if not item.checks:
            raise CheckContractConfirmationError(f"Step {item.id} has no mapped checks")
        required.update(
            (item.id, _json_bytes(asdict(source))) for source in item.checks
        )
    if not required:
        raise CheckContractConfirmationError(
            "The plan has no dispatchable check fields"
        )
    covered: set[tuple[str, bytes]] = set()
    entries = []
    seen: set[CheckContractSource] = set()
    for contract in contracts:
        if (
            not isinstance(contract, CheckContractSource)
            or not isinstance(contract.check, CheckDefinition)
            or not isinstance(contract.source, SourceText)
            or not isinstance(contract.source.source_span, SourceSpan)
            or not isinstance(contract.step_id, str)
        ):
            raise CheckContractConfirmationError("Invalid check contract")
        source_key = (contract.step_id, _json_bytes(asdict(contract.source)))
        if source_key not in required or contract in seen:
            raise CheckContractConfirmationError(
                "Invalid or duplicate check source reference"
            )
        seen.add(contract)
        covered.add(source_key)
        entries.append(
            {
                "step_id": contract.step_id,
                "source": asdict(contract.source),
                "check": asdict(contract.check),
            }
        )
    if covered != required:
        raise CheckContractConfirmationError(
            "Every mapped check field requires confirmation"
        )
    return {
        "format": "peach-confirmed-check-contracts-1",
        "plan_digest": plan_digest,
        "execution_revision": plan.execution_revision,
        "confirmed_by": confirmed_by.strip(),
        "contracts": entries,
    }


def load_check_contracts(
    store: ArtifactStore, digest: str
) -> tuple[str, tuple[CheckContractSource, ...]]:
    """Reopen historical contracts against their exact immutable plan record.

    The caller must obtain ``digest`` from the trusted Owner approval record;
    content addressing alone does not authenticate who approved an artifact.
    Live execution must separately load the current plan so path drift is
    detected before using these source-bound contracts.

    Returns the referenced plan digest and source-bound contracts.
    """
    try:
        document = _strict_json_loads(store.read(digest))
        if (
            not isinstance(document, dict)
            or set(document)
            != {
                "format",
                "plan_digest",
                "execution_revision",
                "confirmed_by",
                "contracts",
            }
            or document["format"] != "peach-confirmed-check-contracts-1"
        ):
            raise CheckContractConfirmationError("Invalid check confirmation document")
        if not isinstance(document["contracts"], list):
            raise CheckContractConfirmationError("Invalid check contract list")
        contracts = []
        for entry in document["contracts"]:
            if not isinstance(entry, dict) or set(entry) != {
                "step_id",
                "source",
                "check",
            }:
                raise CheckContractConfirmationError("Invalid check contract entry")
            source = entry["source"]
            check = dict(entry["check"])
            check["command"] = tuple(check["command"])
            check["environment"] = tuple(tuple(pair) for pair in check["environment"])
            check["declared_outputs"] = tuple(check["declared_outputs"])
            contracts.append(
                CheckContractSource(
                    step_id=entry["step_id"],
                    source=SourceText(
                        text=source["text"],
                        source_span=SourceSpan(**source["source_span"]),
                    ),
                    check=CheckDefinition(**check),
                )
            )
        result = tuple(contracts)
        expected = _check_contract_document(
            store,
            document["plan_digest"],
            result,
            document["confirmed_by"],
            exact_plan_record=True,
        )
        if _json_bytes(expected) != _json_bytes(document):
            raise CheckContractConfirmationError(
                "Check confirmation does not match its source"
            )
        return document["plan_digest"], result
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        raise CheckContractConfirmationError(
            "Cannot reopen check confirmation"
        ) from error


@dataclass(frozen=True)
class RequiredCheck:
    """A complete check contract and every confirmed source that requires it."""

    check: CheckDefinition
    sources: tuple[CheckContractSource, ...]


def _select_cumulative_checks(
    contracts: tuple[CheckContractSource, ...],
    mapping: PlanMapping,
    current_step: str,
    accepted_steps: tuple[str, ...],
) -> tuple[RequiredCheck, ...]:
    """Calculate a check set from source-bound contracts and supplied history.

    The source order in the confirmed mapping determines the contiguous prefix:
    every earlier dispatchable item must be accepted and the current item must
    be the next unresolved one. This calculation does not authenticate the plan
    or acceptance history. Product integration must obtain the mapping from the
    confirmed plan and accepted steps from the transactional authority.
    """
    if (
        not isinstance(contracts, tuple)
        or not contracts
        or not isinstance(mapping, PlanMapping)
        or mapping.ambiguities
        or not isinstance(current_step, str)
        or not current_step.strip()
        or not isinstance(accepted_steps, tuple)
        or any(not isinstance(step, str) or not step.strip() for step in accepted_steps)
        or len(set(accepted_steps)) != len(accepted_steps)
        or current_step in accepted_steps
    ):
        raise CheckContractConfirmationError("Invalid cumulative check inputs")
    if any(not isinstance(contract, CheckContractSource) for contract in contracts):
        raise CheckContractConfirmationError("Invalid check contract source")
    ordered_steps = tuple(item.id for item in mapping.dispatchable_items)
    if not ordered_steps or len(set(ordered_steps)) != len(ordered_steps):
        raise CheckContractConfirmationError("Invalid confirmed plan step order")
    try:
        current_index = ordered_steps.index(current_step)
    except ValueError as error:
        raise CheckContractConfirmationError(
            "Current step is absent from confirmed plan"
        ) from error
    if accepted_steps != ordered_steps[:current_index]:
        raise CheckContractConfirmationError(
            "Accepted history must be the contiguous prefix before the current step"
        )
    available = {contract.step_id for contract in contracts}
    selected_steps = {current_step, *accepted_steps}
    if not selected_steps.issubset(available):
        raise CheckContractConfirmationError("A required step has no check contracts")
    grouped: dict[CheckDefinition, list[CheckContractSource]] = {}
    for contract in contracts:
        if contract.step_id in selected_steps:
            grouped.setdefault(contract.check, []).append(contract)
    return tuple(
        RequiredCheck(check, tuple(sources)) for check, sources in grouped.items()
    )


@dataclass(frozen=True)
class CheckReceiptBinding:
    """One receipt and expected bindings supplied by an execution record."""

    receipt: CheckReceipt
    environment_identity: str
    executed_command_digest: str


@dataclass(frozen=True)
class FixtureAcceptedHistorySnapshot:
    """Synthetic complete history for one confirmed plan fixture.

    This value records test input only and provides no proof of product
    acceptance or of the provider's completeness.
    """

    plan_digest: str
    current_step: str
    accepted_steps: tuple[str, ...]


@dataclass(frozen=True)
class FixtureCurrentExecutionSnapshot:
    """Synthetic complete observed attempts for one candidate evaluation.

    The fixture attempt index must enumerate each supplied observation,
    including failures. This synthetic index provides no product authority.
    """

    plan_digest: str
    candidate_digest: str
    evaluation_id: str
    bindings: tuple[CheckReceiptBinding, ...]
    attempt_ids: tuple[str, ...]
    attempt_set_digest: str
    complete: bool


class FixtureAcceptedHistoryAuthority(Protocol):
    """Provide controlled synthetic history; this adapter is not product authority."""

    def snapshot(self) -> FixtureAcceptedHistorySnapshot:
        """Return fixture history or raise if unavailable."""


class FixtureCurrentExecutionAuthority(Protocol):
    """Provide controlled synthetic execution records and a completeness index."""

    def snapshot(self) -> FixtureCurrentExecutionSnapshot:
        """Return fixture execution records or raise if unavailable."""


_FIXTURE_EVIDENCE_SEAL = object()


@dataclass(frozen=True, init=False)
class FixtureCumulativeEvidence:
    """Sealed result for tests; it cannot stand in for product acceptance evidence."""

    plan_digest: str
    candidate_digest: str
    evaluation_id: str
    attempt_set_digest: str
    required_checks: tuple[RequiredCheck, ...]
    evidence_kind: Literal["synthetic_fixture"]

    def __init__(
        self,
        plan_digest: str,
        candidate_digest: str,
        evaluation_id: str,
        attempt_set_digest: str,
        required_checks: tuple[RequiredCheck, ...],
        *,
        _seal: object,
    ) -> None:
        """Create fixture evidence only through the fixture verifier."""
        if _seal is not _FIXTURE_EVIDENCE_SEAL:
            raise TypeError("Fixture cumulative evidence is issued by its verifier")
        object.__setattr__(self, "plan_digest", plan_digest)
        object.__setattr__(self, "candidate_digest", candidate_digest)
        object.__setattr__(self, "evaluation_id", evaluation_id)
        object.__setattr__(self, "attempt_set_digest", attempt_set_digest)
        object.__setattr__(self, "required_checks", required_checks)
        object.__setattr__(self, "evidence_kind", "synthetic_fixture")


def _attempt_set_digest(attempt_ids: tuple[str, ...]) -> str:
    """Return the canonical digest of an ordered complete attempt index."""
    return _digest(_json_bytes(list(attempt_ids)))


def verify_fixture_cumulative_checks(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    contract_digest: str,
    history_authority: FixtureAcceptedHistoryAuthority,
    execution_authority: FixtureCurrentExecutionAuthority,
) -> FixtureCumulativeEvidence:
    """Verify cumulative checks using controlled synthetic authority adapters.

    The fixture harness controls the contract approval digest, history, ordered
    complete-attempt index and execution records. The adapters are synthetic and
    never product authorities. The result has a separate sealed type so it
    cannot be supplied as product cumulative evidence. Product integration must
    use real plan, acceptance, execution and qualification authorities.
    """
    try:
        plan_digest, contracts = load_check_contracts(store, contract_digest)
        history = history_authority.snapshot()
        execution = execution_authority.snapshot()
    except PlanReconciliationRequired:
        raise
    except Exception as error:
        # Adapter failures are an unavailable authority, never an empty history.
        raise CheckReceiptVerificationError(
            "Fixture authority or plan unavailable"
        ) from error
    if (
        not isinstance(history, FixtureAcceptedHistorySnapshot)
        or not isinstance(execution, FixtureCurrentExecutionSnapshot)
        or history.plan_digest != plan_digest
        or execution.plan_digest != plan_digest
    ):
        raise CheckReceiptVerificationError("Ambiguous plan or authority snapshot")
    try:
        required = _select_cumulative_checks(
            contracts,
            load_confirmed_plan(store, plan_digest).mapping,
            history.current_step,
            history.accepted_steps,
        )
        _verify_attempt_index(execution)
        _verify_cumulative_checks(
            store,
            workspace,
            required,
            execution.bindings,
            candidate_digest=execution.candidate_digest,
            evaluation_id=execution.evaluation_id,
        )
    except CheckContractConfirmationError as error:
        raise CheckReceiptVerificationError("Invalid applicable history") from error
    try:
        reloaded_plan, reloaded_contracts = load_check_contracts(store, contract_digest)
    except PlanReconciliationRequired:
        raise
    except Exception as error:
        # Source availability and plan drift must still hold after verification.
        raise CheckReceiptVerificationError(
            "Fixture plan became unavailable"
        ) from error
    if reloaded_plan != plan_digest or reloaded_contracts != contracts:
        raise CheckReceiptVerificationError("Fixture plan changed during verification")
    return FixtureCumulativeEvidence(
        plan_digest=plan_digest,
        candidate_digest=execution.candidate_digest,
        evaluation_id=execution.evaluation_id,
        attempt_set_digest=execution.attempt_set_digest,
        required_checks=required,
        _seal=_FIXTURE_EVIDENCE_SEAL,
    )


def _verify_attempt_index(snapshot: FixtureCurrentExecutionSnapshot) -> None:
    """Require the fixture execution index to enumerate every supplied attempt."""
    if (
        snapshot.complete is not True
        or not isinstance(snapshot.attempt_ids, tuple)
        or not snapshot.attempt_ids
        or any(
            not isinstance(item, str) or not item.strip()
            for item in snapshot.attempt_ids
        )
        or len(set(snapshot.attempt_ids)) != len(snapshot.attempt_ids)
        or not isinstance(snapshot.bindings, tuple)
        or any(
            not isinstance(binding, CheckReceiptBinding)
            or not isinstance(binding.receipt, CheckReceipt)
            for binding in snapshot.bindings
        )
        or tuple(binding.receipt.attempt_id for binding in snapshot.bindings)
        != snapshot.attempt_ids
        or snapshot.attempt_set_digest != _attempt_set_digest(snapshot.attempt_ids)
    ):
        raise CheckReceiptVerificationError(
            "Fixture execution snapshot is incomplete or has an invalid attempt index"
        )


def _verify_cumulative_checks(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    required: tuple[RequiredCheck, ...],
    bindings: tuple[CheckReceiptBinding, ...],
    *,
    candidate_digest: str,
    evaluation_id: str,
) -> None:
    """Verify all supplied attempts and require one current pass per check.

    This fixture calculation assumes selection and execution bindings come
    from controlled test authorities. It does not establish product acceptance
    or qualification. Every indexed supplied attempt is checked, so a later
    pass cannot erase a failure in a complete fixture evidence set.
    """
    if (
        not isinstance(required, tuple)
        or not required
        or not isinstance(bindings, tuple)
    ):
        raise CheckReceiptVerificationError(
            "Cumulative checks and receipts are required"
        )
    if any(
        not isinstance(item, RequiredCheck) or not item.sources for item in required
    ):
        raise CheckReceiptVerificationError("Invalid required check set")
    checks = {item.check.identity: item.check for item in required}
    if len(checks) != len(required):
        raise CheckReceiptVerificationError("Ambiguous required check identities")
    seen: set[str] = set()
    attempts: set[str] = set()
    for binding in bindings:
        if not isinstance(binding, CheckReceiptBinding) or not isinstance(
            binding.receipt, CheckReceipt
        ):
            raise CheckReceiptVerificationError("Invalid cumulative receipt binding")
        receipt = binding.receipt
        check = checks.get(receipt.check_identity)
        if check is None or receipt.attempt_id in attempts:
            raise CheckReceiptVerificationError("Unexpected or duplicate check attempt")
        attempts.add(receipt.attempt_id)
        verify_check_receipt(
            store,
            workspace,
            receipt,
            check,
            candidate_digest=candidate_digest,
            evaluation_id=evaluation_id,
            environment_identity=binding.environment_identity,
            executed_command_digest=binding.executed_command_digest,
        )
        seen.add(receipt.check_identity)
    if seen != set(checks):
        raise CheckReceiptVerificationError("Missing required check receipts")


@dataclass(frozen=True)
class CheckExecutionPolicy:
    """Policy for one disposable check dispatch.

    The scratch root must already exist, be canonical, and be private to the
    current OS user. The process receives no inherited environment variables;
    only the fixed environment here, the check's explicit values, and private
    HOME/XDG/TMP paths are provided. Credential-file access and network denial
    require a qualified supervisor. Set ``allow_unqualified_fixture`` only for
    synthetic local fixtures. Product use remains disabled in IP-03B because
    no production verifier is registered. A ``fixture_only`` verifier may
    validate synthetic artifacts only in fixture mode; its receipts always
    have ``product_qualified=False``. Process-launch and host-containment
    qualification remain later IP-04/V-06 work.
    """

    scratch_root: Path
    timeout_seconds: float = 300.0
    fixed_environment: tuple[tuple[str, str], ...] = (
        ("LANG", "C.UTF-8"),
        ("LC_ALL", "C.UTF-8"),
        ("PATH", os.defpath),
        ("PYTHONDONTWRITEBYTECODE", "1"),
        ("TZ", "UTC"),
    )
    allow_unqualified_fixture: bool = False
    protected_credential_paths: tuple[Path, ...] = ()
    qualification_verifier: SupervisorQualificationVerifier | None = field(
        default=None,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        """Validate values that do not depend on the candidate or store."""
        if not isinstance(self.scratch_root, Path):
            raise CheckPolicyError("Scratch root must be a pathlib.Path")
        if (
            not isinstance(self.timeout_seconds, (int, float))
            or isinstance(self.timeout_seconds, bool)
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise CheckPolicyError("Check timeout must be a positive number")
        if not isinstance(self.allow_unqualified_fixture, bool):
            raise CheckPolicyError("Fixture policy flag must be boolean")
        if not isinstance(self.protected_credential_paths, tuple) or any(
            not isinstance(path, Path) for path in self.protected_credential_paths
        ):
            raise CheckPolicyError(
                "Protected credential paths must be a tuple of pathlib.Path values"
            )
        for path in self.protected_credential_paths:
            _canonical_credential_path(path)
        _validate_environment(self.fixed_environment)


@dataclass(frozen=True)
class CheckExecutionRequest:
    """Exact dispatch inputs sent to a process supervisor."""

    attempt_id: str
    check_id: str
    check_identity: str
    candidate_digest: str
    evaluation_id: str
    command: tuple[str, ...]
    working_directory: Path
    candidate_view: Path
    output_directory: Path
    environment: Mapping[str, str]
    timeout_seconds: float


@dataclass(frozen=True)
class ObservedExecution:
    """Execution facts and captured bytes returned by the supervisor.

    A supervisor must return actual process and native test-runner output.
    A caller-supplied prose summary is not an execution observation. If the
    process timed out, returned no terminal exit status, or could still have
    writers, PEACH records the attempt as uncertain.
    """

    command: tuple[str, ...]
    stdout: bytes
    stderr: bytes
    return_code: int | None
    started_at: str | None
    ended_at: str | None
    timed_out: bool = False
    process_tree_quiescent: bool = False
    process_id: int | None = None
    process_group_id: int | None = None
    process_start_identity: str | None = None
    native_evidence: bytes = b""


class CheckSupervisor(Protocol):
    """Dispatch one check under an independently qualified process policy."""

    @property
    def identity(self) -> str:
        """Stable identifier for the supervisor implementation and mode."""

    @property
    def qualification_digest(self) -> str | None:
        """Digest of applicable qualification evidence, if qualified."""

    @property
    def capabilities(self) -> frozenset[str]:
        """Isolation capabilities actually established for this dispatch."""

    def execute(self, request: CheckExecutionRequest) -> ObservedExecution:
        """Run the supplied command and return observed process evidence."""


@dataclass(frozen=True)
class CheckReceipt:
    """Immutable summary of one observed or uncertain check attempt."""

    digest: str
    attempt_marker_digest: str
    check_id: str
    check_identity: str
    candidate_digest: str
    evaluation_id: str
    attempt_id: str
    environment_identity: str
    executed_command_digest: str
    execution_context_reference: str
    environment_keys: tuple[str, ...]
    process_id: int | None
    candidate_view_digest: str | None
    supervisor_identity: str
    qualification_verifier_identity: str | None
    supervisor_qualification_digest: str | None
    supervisor_capabilities: tuple[str, ...]
    product_qualified: bool
    outcome: CheckOutcome
    exit_code: int | None
    timed_out: bool
    process_tree_quiescent: bool
    process_group_id: int | None
    process_start_identity: str | None
    candidate_input_integrity: bool | None
    execution_environment_integrity: bool | None
    output_integrity: bool | None
    output_manifest_digest: str | None
    stdout_digest: str
    stderr_digest: str
    native_evidence_digest: str
    started_at: str | None
    ended_at: str | None
    error_type: str | None
    reconciliation_path: str | None


def verify_check_receipt(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    receipt: CheckReceipt,
    check: CheckDefinition,
    *,
    candidate_digest: str,
    evaluation_id: str,
    environment_identity: str,
    executed_command_digest: str,
) -> None:
    """Verify one observed passing receipt and its content-addressed evidence.

    The caller must obtain the expected check, environment and command bindings
    from a trusted dispatch context, and the receipt reference from a trusted
    execution record. A digest or a caller-created receipt alone does not prove
    execution provenance. This operation does not select required checks,
    establish accepted-step history, or authorize acceptance. Fixture receipts
    remain fixture evidence and must not be promoted to product evidence.

    Raises CheckReceiptVerificationError for missing, inconsistent, stale or
    non-passing evidence; candidate verification errors also block use.
    """
    if not isinstance(receipt, CheckReceipt) or not isinstance(check, CheckDefinition):
        raise CheckReceiptVerificationError("Invalid receipt or check definition")
    _validate_receipt_summary(receipt)
    if receipt.product_qualified:
        raise CheckReceiptVerificationError(
            "Product receipt verification requires the IP-04 trusted qualification authority"
        )
    if (
        any(
            not isinstance(value, str) or not _DIGEST_RE.fullmatch(value)
            for value in (
                candidate_digest,
                environment_identity,
                executed_command_digest,
            )
        )
        or not isinstance(evaluation_id, str)
        or not evaluation_id.strip()
    ):
        raise CheckReceiptVerificationError("Invalid expected receipt bindings")
    if (
        receipt.check_id != check.check_id
        or receipt.check_identity != check.identity
        or receipt.candidate_digest != candidate_digest
        or receipt.evaluation_id != evaluation_id
        or receipt.environment_identity != environment_identity
        or receipt.executed_command_digest != executed_command_digest
    ):
        raise CheckReceiptVerificationError("Receipt bindings do not match")
    try:
        seal = verify_candidate(store, candidate_digest, workspace)
        files, directories = _expected_view(seal)
        if receipt.candidate_view_digest != _view_digest(files, directories):
            raise CheckReceiptVerificationError("Candidate view does not match seal")
        document = _strict_json_loads(store.read(receipt.digest))
        expected = asdict(receipt)
        del expected["digest"]
        expected["supervisor_capabilities"] = list(receipt.supervisor_capabilities)
        expected["environment_keys"] = list(receipt.environment_keys)
        expected["format"] = _RECEIPT_FORMAT
        if (
            not isinstance(document, dict)
            or set(document) != set(expected)
            or document.get("format") != _RECEIPT_FORMAT
        ):
            raise CheckReceiptVerificationError("Invalid receipt document")
        if _json_bytes(document) != _json_bytes(expected):
            raise CheckReceiptVerificationError("Receipt summary differs from artifact")
        marker = _attempt_marker(receipt.attempt_id)
        if (
            receipt.attempt_marker_digest != _digest(marker)
            or store.read(receipt.attempt_marker_digest) != marker
        ):
            raise CheckReceiptVerificationError("Invalid attempt marker")
        stdout = store.read(receipt.stdout_digest)
        stderr = store.read(receipt.stderr_digest)
        native = store.read(receipt.native_evidence_digest)
        manifest = _strict_json_loads(store.read(receipt.output_manifest_digest))
        if (
            not isinstance(manifest, dict)
            or set(manifest) != {"format", "declared_outputs", "directories", "files"}
            or manifest.get("format") != _OUTPUT_FORMAT
            or manifest.get("declared_outputs") != list(check.declared_outputs)
            or manifest.get("directories")
            != sorted(
                {
                    "/".join(path.split("/")[:index])
                    for path in check.declared_outputs
                    for index in range(1, len(path.split("/")))
                }
            )
            or not isinstance(manifest.get("files"), list)
            or any(not isinstance(entry, dict) for entry in manifest["files"])
            or [entry.get("path") for entry in manifest["files"]]
            != list(check.declared_outputs)
        ):
            raise CheckReceiptVerificationError("Invalid output manifest")
        for entry in manifest["files"]:
            if (
                set(entry) != {"path", "digest", "size", "executable"}
                or not isinstance(entry.get("digest"), str)
                or not _DIGEST_RE.fullmatch(entry["digest"])
            ):
                raise CheckReceiptVerificationError("Invalid output manifest entry")
            content = store.read(entry["digest"])
            if (
                type(entry.get("size")) is not int
                or entry["size"] != len(content)
                or type(entry.get("executable")) is not bool
            ):
                raise CheckReceiptVerificationError("Output artifact size mismatch")
        observation = ObservedExecution(
            command=check.command,
            stdout=stdout,
            stderr=stderr,
            return_code=receipt.exit_code,
            started_at=receipt.started_at,
            ended_at=receipt.ended_at,
            timed_out=receipt.timed_out,
            process_tree_quiescent=receipt.process_tree_quiescent,
            process_id=receipt.process_id,
            process_group_id=receipt.process_group_id,
            process_start_identity=receipt.process_start_identity,
            native_evidence=native,
        )
        if (
            receipt.outcome != "passed"
            or _classify(
                check,
                observation,
                candidate_integrity=receipt.candidate_input_integrity,
                environment_integrity=receipt.execution_environment_integrity,
                output_integrity=receipt.output_integrity,
                product_qualified=receipt.product_qualified,
                dispatch_error=receipt.error_type,
            )
            != "passed"
            or receipt.reconciliation_path is not None
        ):
            raise CheckReceiptVerificationError(
                "Receipt does not establish a passing check"
            )
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RecursionError,
        CheckExecutionError,
    ) as error:
        raise CheckReceiptVerificationError(
            "Receipt evidence is unavailable or invalid"
        ) from error


def _validate_receipt_summary(receipt: CheckReceipt) -> None:
    """Reject malformed in-memory receipt summaries before trusting fields."""
    digest_fields = (
        "digest",
        "attempt_marker_digest",
        "check_identity",
        "candidate_digest",
        "environment_identity",
        "executed_command_digest",
        "execution_context_reference",
        "candidate_view_digest",
        "output_manifest_digest",
        "stdout_digest",
        "stderr_digest",
        "native_evidence_digest",
    )
    for name in digest_fields:
        value = getattr(receipt, name)
        if not isinstance(value, str) or not _DIGEST_RE.fullmatch(value):
            raise CheckReceiptVerificationError(f"Invalid receipt digest: {name}")
    for name in ("check_id", "evaluation_id", "attempt_id", "supervisor_identity"):
        value = getattr(receipt, name)
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise CheckReceiptVerificationError(f"Invalid receipt field: {name}")
    for name in (
        "qualification_verifier_identity",
        "supervisor_qualification_digest",
        "process_start_identity",
        "error_type",
        "reconciliation_path",
    ):
        value = getattr(receipt, name)
        if value is not None and (
            not isinstance(value, str) or not value or "\x00" in value
        ):
            raise CheckReceiptVerificationError(f"Invalid receipt field: {name}")
    if receipt.supervisor_qualification_digest is not None and not _DIGEST_RE.fullmatch(
        receipt.supervisor_qualification_digest
    ):
        raise CheckReceiptVerificationError("Invalid supervisor qualification digest")
    if (
        not isinstance(receipt.environment_keys, tuple)
        or any(not isinstance(key, str) or not key for key in receipt.environment_keys)
        or tuple(sorted(set(receipt.environment_keys))) != receipt.environment_keys
    ):
        raise CheckReceiptVerificationError("Invalid receipt environment keys")
    if (
        not isinstance(receipt.supervisor_capabilities, tuple)
        or any(
            not isinstance(capability, str) or not capability
            for capability in receipt.supervisor_capabilities
        )
        or tuple(sorted(set(receipt.supervisor_capabilities)))
        != receipt.supervisor_capabilities
    ):
        raise CheckReceiptVerificationError("Invalid receipt supervisor capabilities")
    if type(receipt.product_qualified) is not bool:
        raise CheckReceiptVerificationError("Invalid product qualification flag")
    for name in ("timed_out", "process_tree_quiescent"):
        if type(getattr(receipt, name)) is not bool:
            raise CheckReceiptVerificationError(f"Invalid receipt boolean: {name}")
    for name in (
        "candidate_input_integrity",
        "execution_environment_integrity",
        "output_integrity",
    ):
        value = getattr(receipt, name)
        if value is not None and type(value) is not bool:
            raise CheckReceiptVerificationError(f"Invalid receipt boolean: {name}")
    for name in ("process_id", "process_group_id"):
        value = getattr(receipt, name)
        if value is not None and not _valid_process_id(value):
            raise CheckReceiptVerificationError(f"Invalid receipt process ID: {name}")
    if receipt.exit_code is not None and type(receipt.exit_code) is not int:
        raise CheckReceiptVerificationError("Invalid receipt exit code")
    if receipt.outcome not in {"passed", "failed", "skipped", "no_op", "uncertain"}:
        raise CheckReceiptVerificationError("Invalid receipt outcome")
    parsed_timestamps: dict[str, datetime] = {}
    for name in ("started_at", "ended_at"):
        value = getattr(receipt, name)
        if not isinstance(value, str):
            raise CheckReceiptVerificationError(f"Missing receipt timestamp: {name}")
        try:
            canonical = _timestamp(value)
        except CheckExecutionError as error:
            raise CheckReceiptVerificationError(
                f"Invalid receipt timestamp: {name}"
            ) from error
        if canonical != value:
            raise CheckReceiptVerificationError(
                f"Non-canonical receipt timestamp: {name}"
            )
        try:
            parsed_timestamps[name] = datetime.fromisoformat(value)
        except (ValueError, OverflowError) as error:
            raise CheckReceiptVerificationError(
                f"Invalid receipt timestamp: {name}"
            ) from error
    if parsed_timestamps["ended_at"] < parsed_timestamps["started_at"]:
        raise CheckReceiptVerificationError("Receipt end precedes its start")
    if receipt.outcome == "passed" and (
        receipt.exit_code != 0
        or receipt.timed_out
        or not receipt.process_tree_quiescent
        or receipt.candidate_input_integrity is not True
        or receipt.execution_environment_integrity is not True
        or receipt.output_integrity is not True
        or receipt.error_type is not None
        or receipt.reconciliation_path is not None
    ):
        raise CheckReceiptVerificationError(
            "Passing receipt has inconsistent status fields"
        )


def _validate_persisted_check_receipt(
    store: ArtifactStore,
    digest: str,
    check: CheckDefinition,
    *,
    candidate_digest: str,
    evaluation_id: str,
    attempt_id: str,
) -> CheckReceipt:
    """Revalidate a retained passing receipt without a live workspace.

    Public workflow-report replay cannot repeat process qualification or
    inspect a disposable candidate view that no longer exists. It can still
    enforce the existing receipt contract against the confirmed check,
    candidate seal, evaluation, attempt marker, captured output and declared
    output manifest. This validates retained structure and bindings; it does
    not independently prove which external process produced those bytes.

    Raises:
        CheckReceiptVerificationError: If the receipt is missing, malformed,
            stale, or does not establish a passing result for ``check``.
    """
    if (
        not isinstance(digest, str)
        or not _DIGEST_RE.fullmatch(digest)
        or not isinstance(check, CheckDefinition)
        or any(
            not isinstance(value, str) or not value.strip()
            for value in (candidate_digest, evaluation_id, attempt_id)
        )
        or not _DIGEST_RE.fullmatch(candidate_digest)
    ):
        raise CheckReceiptVerificationError("Invalid persisted receipt binding")
    receipt = _read_persisted_check_receipt(store, digest)
    if (
        receipt.check_id != check.check_id
        or receipt.check_identity != check.identity
        or receipt.candidate_digest != candidate_digest
        or receipt.evaluation_id != evaluation_id
        or receipt.attempt_id != attempt_id
        or receipt.outcome != "passed"
    ):
        raise CheckReceiptVerificationError(
            "Persisted check receipt differs from its confirmed binding"
        )
    try:
        _validate_persisted_check_execution_context(store, receipt, check)
        seal = load_candidate_seal(store, candidate_digest)
        files, directories = _expected_view(seal)
        if receipt.candidate_view_digest != _view_digest(files, directories):
            raise CheckReceiptVerificationError(
                "Persisted receipt candidate view differs from the sealed candidate"
            )
        marker = _attempt_marker(attempt_id)
        if (
            receipt.attempt_marker_digest != _digest(marker)
            or store.read(receipt.attempt_marker_digest) != marker
        ):
            raise CheckReceiptVerificationError(
                "Persisted receipt attempt marker is invalid"
            )
        stdout = store.read(receipt.stdout_digest)
        stderr = store.read(receipt.stderr_digest)
        native = store.read(receipt.native_evidence_digest)
        manifest_bytes = store.read(receipt.output_manifest_digest)
        manifest = _strict_json_loads(manifest_bytes)
        expected_directories = sorted(
            {
                "/".join(path.split("/")[:index])
                for path in check.declared_outputs
                for index in range(1, len(path.split("/")))
            }
        )
        if (
            not isinstance(manifest, dict)
            or set(manifest) != {"format", "declared_outputs", "directories", "files"}
            or manifest.get("format") != _OUTPUT_FORMAT
            or manifest.get("declared_outputs") != list(check.declared_outputs)
            or manifest.get("directories") != expected_directories
            or not isinstance(manifest.get("files"), list)
            or [
                entry.get("path") if isinstance(entry, dict) else None
                for entry in manifest["files"]
            ]
            != list(check.declared_outputs)
            or _json_bytes(manifest) != manifest_bytes
        ):
            raise CheckReceiptVerificationError(
                "Persisted check output manifest is invalid"
            )
        for entry in manifest["files"]:
            if (
                not isinstance(entry, dict)
                or set(entry) != {"path", "digest", "size", "executable"}
                or not isinstance(entry.get("digest"), str)
                or not _DIGEST_RE.fullmatch(entry["digest"])
            ):
                raise CheckReceiptVerificationError(
                    "Persisted check output entry is malformed"
                )
            output = store.read(entry["digest"])
            if (
                type(entry.get("size")) is not int
                or entry["size"] != len(output)
                or type(entry.get("executable")) is not bool
            ):
                raise CheckReceiptVerificationError(
                    "Persisted check output size or mode is invalid"
                )
        observation = ObservedExecution(
            command=check.command,
            stdout=stdout,
            stderr=stderr,
            return_code=receipt.exit_code,
            started_at=receipt.started_at,
            ended_at=receipt.ended_at,
            timed_out=receipt.timed_out,
            process_tree_quiescent=receipt.process_tree_quiescent,
            process_id=receipt.process_id,
            process_group_id=receipt.process_group_id,
            process_start_identity=receipt.process_start_identity,
            native_evidence=native,
        )
        if (
            _classify(
                check,
                observation,
                candidate_integrity=receipt.candidate_input_integrity,
                environment_integrity=receipt.execution_environment_integrity,
                output_integrity=receipt.output_integrity,
                product_qualified=receipt.product_qualified,
                dispatch_error=receipt.error_type,
            )
            != "passed"
            or receipt.reconciliation_path is not None
        ):
            raise CheckReceiptVerificationError(
                "Persisted check receipt does not establish a passing result"
            )
    except CheckReceiptVerificationError:
        raise
    except (
        OSError,
        RuntimeError,
        UnicodeError,
        TypeError,
        ValueError,
        KeyError,
        RecursionError,
        CandidateError,
    ) as error:
        raise CheckReceiptVerificationError(
            "Persisted check receipt evidence is unavailable or invalid"
        ) from error
    return receipt


def _read_persisted_check_receipt(
    store: ArtifactStore,
    digest: str,
) -> CheckReceipt:
    """Read one canonical receipt and validate its summary without a workspace."""
    if not isinstance(digest, str) or not _DIGEST_RE.fullmatch(digest):
        raise CheckReceiptVerificationError("Invalid persisted receipt reference")
    try:
        encoded = store.read(digest)
        document = _strict_json_loads(encoded)
    except (OSError, RuntimeError, TypeError, ValueError, RecursionError) as error:
        raise CheckReceiptVerificationError(
            "Persisted check receipt is unavailable"
        ) from error
    expected_fields = {
        *(set(CheckReceipt.__dataclass_fields__) - {"digest"}),
        "format",
    }
    if (
        not isinstance(document, dict)
        or set(document) != expected_fields
        or document.get("format") != _RECEIPT_FORMAT
        or _json_bytes(document) != encoded
        or _digest(encoded) != digest
    ):
        raise CheckReceiptVerificationError(
            "Persisted check receipt has an invalid format"
        )
    values = {key: value for key, value in document.items() if key != "format"}
    values["digest"] = digest
    for name in ("environment_keys", "supervisor_capabilities"):
        value = values.get(name)
        if isinstance(value, list):
            values[name] = tuple(value)
    try:
        receipt = CheckReceipt(**values)
        _validate_receipt_summary(receipt)
    except (CheckReceiptVerificationError, TypeError, ValueError) as error:
        raise CheckReceiptVerificationError(
            "Persisted check receipt summary is malformed"
        ) from error
    return receipt


def _validate_persisted_check_execution_context(
    store: ArtifactStore,
    receipt: CheckReceipt,
    check: CheckDefinition,
) -> None:
    """Bind receipt command and environment summaries to retained context."""
    try:
        encoded = store.read(receipt.execution_context_reference)
        context = _strict_json_loads(encoded)
    except (OSError, RuntimeError, TypeError, ValueError, RecursionError) as error:
        raise CheckReceiptVerificationError(
            "Persisted check execution context is unavailable"
        ) from error
    expected_fields = {
        "format",
        "check_identity",
        "candidate_digest",
        "evaluation_id",
        "attempt_id",
        "resolved_command_digest",
        "identity_document",
    }
    if (
        not isinstance(context, dict)
        or set(context) != expected_fields
        or context.get("format") != _EXECUTION_CONTEXT_FORMAT
        or _json_bytes(context) != encoded
        or _digest(encoded) != receipt.execution_context_reference
    ):
        raise CheckReceiptVerificationError(
            "Persisted check execution context has an invalid format"
        )
    identity = context.get("identity_document")
    resolved_command_digest = context.get("resolved_command_digest")
    identity_fields = {
        "environment_digest",
        "environment_keys",
        "executable",
        "platform",
        "python",
        "supervisor",
        "qualification_digest",
        "capabilities",
        "qualification_verifier",
    }
    if (
        context.get("check_identity") != receipt.check_identity
        or context.get("candidate_digest") != receipt.candidate_digest
        or context.get("evaluation_id") != receipt.evaluation_id
        or context.get("attempt_id") != receipt.attempt_id
        or not isinstance(resolved_command_digest, str)
        or not _DIGEST_RE.fullmatch(resolved_command_digest)
        or resolved_command_digest != receipt.executed_command_digest
        or not isinstance(identity, dict)
        or set(identity) != identity_fields
        or not isinstance(identity.get("environment_digest"), str)
        or not _DIGEST_RE.fullmatch(identity["environment_digest"])
        or not isinstance(identity.get("environment_keys"), list)
        or any(not isinstance(key, str) for key in identity["environment_keys"])
        or identity.get("environment_keys") != sorted(set(identity["environment_keys"]))
        or not {key for key, _value in check.environment}.issubset(
            identity["environment_keys"]
        )
        or identity.get("environment_keys") != list(receipt.environment_keys)
        or _digest(_json_bytes(identity)) != receipt.environment_identity
    ):
        raise CheckReceiptVerificationError(
            "Persisted check execution context differs from its receipt"
        )

    executable = identity.get("executable")
    if (
        not isinstance(executable, dict)
        or set(executable) != {"path", "file_metadata", "parent_metadata", "digest"}
        or not isinstance(executable.get("path"), str)
        or not Path(executable["path"]).is_absolute()
        or not isinstance(executable.get("file_metadata"), list)
        or len(executable["file_metadata"]) != 9
        or any(type(value) is not int for value in executable["file_metadata"])
        or not isinstance(executable.get("parent_metadata"), list)
        or len(executable["parent_metadata"]) != 9
        or any(type(value) is not int for value in executable["parent_metadata"])
        or not isinstance(executable.get("digest"), str)
        or not _DIGEST_RE.fullmatch(executable["digest"])
        or not isinstance(identity.get("platform"), str)
        or not identity["platform"]
        or not isinstance(identity.get("python"), str)
        or not identity["python"]
        or not isinstance(identity.get("supervisor"), str)
        or identity["supervisor"] != receipt.supervisor_identity
        or identity.get("qualification_digest")
        != receipt.supervisor_qualification_digest
        or identity.get("qualification_verifier")
        != receipt.qualification_verifier_identity
        or identity.get("capabilities") != list(receipt.supervisor_capabilities)
        or _digest(_json_bytes([executable["path"], *check.command[1:]]))
        != receipt.executed_command_digest
    ):
        raise CheckReceiptVerificationError(
            "Persisted check execution context is inconsistent"
        )


def _validate_persisted_check_attempt_receipt(
    store: ArtifactStore,
    digest: str,
    check: CheckDefinition,
    *,
    candidate_digest: str,
    evaluation_id: str,
) -> CheckReceipt:
    """Validate a retained per-command attempt without requiring a pass."""
    try:
        receipt = _read_persisted_check_receipt(store, digest)
        if (
            receipt.check_id != check.check_id
            or receipt.check_identity != check.identity
            or receipt.candidate_digest != candidate_digest
            or receipt.evaluation_id != evaluation_id
        ):
            raise CheckReceiptVerificationError(
                "Persisted check attempt differs from its confirmed binding"
            )
        _validate_persisted_check_execution_context(store, receipt, check)
        marker = _attempt_marker(receipt.attempt_id)
        if (
            receipt.attempt_marker_digest != _digest(marker)
            or store.read(receipt.attempt_marker_digest) != marker
        ):
            raise CheckReceiptVerificationError(
                "Persisted check attempt marker is invalid"
            )
        for reference in (
            receipt.execution_context_reference,
            receipt.attempt_marker_digest,
            receipt.stdout_digest,
            receipt.stderr_digest,
            receipt.native_evidence_digest,
            receipt.output_manifest_digest,
        ):
            store.verify(reference)
    except CheckReceiptVerificationError:
        raise
    except (
        KeyError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
        RecursionError,
    ) as error:
        raise CheckReceiptVerificationError(
            "Persisted check attempt evidence is unavailable or invalid"
        ) from error
    return receipt


def _digest(data: bytes) -> str:
    """Return the lowercase SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value: object) -> bytes:
    """Encode canonical JSON for check identities and private artifacts."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _strict_json_loads(data: bytes) -> object:
    """Parse UTF-8 JSON without BOM, duplicate keys or non-standard constants."""

    def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
        parsed: dict[str, object] = {}
        for key, value in pairs:
            if key in parsed:
                raise ValueError(f"Duplicate JSON object key: {key}")
            parsed[key] = value
        return parsed

    def reject_constant(value: str) -> object:
        raise ValueError(f"Non-standard JSON constant: {value}")

    decoded = data.decode("utf-8", errors="strict")
    if decoded.startswith("\ufeff"):
        raise ValueError("JSON byte order mark is not permitted")
    return json.loads(
        decoded,
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )


def _validate_environment(values: tuple[tuple[str, str], ...]) -> None:
    """Require sorted, unique, non-secret environment assignments."""
    if not isinstance(values, tuple):
        raise CheckPolicyError("Environment assignments must be a tuple")
    previous: str | None = None
    for entry in values:
        if (
            not isinstance(entry, tuple)
            or len(entry) != 2
            or not all(isinstance(value, str) for value in entry)
        ):
            raise CheckPolicyError("Invalid environment assignment")
        key, value = entry
        if (
            not _ENV_KEY_RE.fullmatch(key)
            or "\x00" in value
            or "=" in key
            or _SENSITIVE_ENV_RE.search(key)
            or key in _SUPERVISOR_ENV_KEYS
        ):
            raise CheckPolicyError(
                f"Environment key is unsafe or credential-related: {key!r}"
            )
        if previous is not None and key <= previous:
            raise CheckPolicyError("Environment assignments must be sorted and unique")
        previous = key


def _canonical_credential_path(path: Path) -> Path:
    """Require an absolute path without traversal or unresolved aliases."""
    if not path.is_absolute() or ".." in path.parts:
        raise CheckPolicyError(
            "Protected credential paths must be absolute and normalized"
        )
    try:
        resolved = path.resolve(strict=False)
    except (OSError, RuntimeError, ValueError) as error:
        raise CheckPolicyError(
            "Protected credential path cannot be resolved safely"
        ) from error
    if path != resolved:
        raise CheckPolicyError(
            "Protected credential path must use its canonical filesystem path"
        )
    return resolved


def _validate_relative_directory(value: str) -> None:
    """Reject absolute, empty-component, or traversal working directories."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise CheckPolicyError("Working directory must be relative text")
    path = Path(value)
    if (
        "\\" in value
        or ".git" in value.split("/")
        or path.is_absolute()
        or any(part in {"", ".", ".."} for part in value.split("/"))
    ):
        if value != ".":
            raise CheckPolicyError(
                "Working directory must stay inside the candidate view"
            )


def _validate_declared_outputs(outputs: tuple[str, ...]) -> None:
    """Require an ordered, unique set of portable relative output file paths."""
    if not isinstance(outputs, tuple):
        raise CheckPolicyError("Declared outputs must be a tuple")
    output_paths: set[str] = set()
    previous: str | None = None
    for output in outputs:
        if (
            not isinstance(output, str)
            or not output
            or "\x00" in output
            or "\\" in output
            or output.startswith("/")
        ):
            raise CheckPolicyError("Declared output path is invalid")
        parts = output.split("/")
        if any(part in {"", ".", "..", ".git"} for part in parts):
            raise CheckPolicyError("Declared output path is unsafe")
        try:
            output.encode("utf-8")
        except UnicodeEncodeError as error:
            raise CheckPolicyError("Declared output path is not valid UTF-8") from error
        if previous is not None and output <= previous:
            raise CheckPolicyError("Declared outputs must be sorted and unique")
        output_paths.add(output)
        previous = output
    for output in output_paths:
        parts = output.split("/")
        if any(
            "/".join(parts[:index]) in output_paths for index in range(1, len(parts))
        ):
            raise CheckPolicyError(
                "A declared output file cannot also be a parent directory"
            )


def _credential_roots(policy: CheckExecutionPolicy) -> tuple[Path, ...]:
    """Return known credential roots plus caller-specified protected paths."""
    try:
        home = Path.home().resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as error:
        raise CheckPolicyError("Cannot resolve the current credential home") from error
    known = (
        ".ssh",
        ".gnupg",
        ".aws",
        ".azure",
        ".codex",
        ".password-store",
        ".pki",
        ".config/gcloud",
        ".config/gh",
        ".config/github-copilot",
        ".config/Copilot",
        ".local/share/keyrings",
        ".docker/config.json",
        ".git-credentials",
        ".netrc",
        ".npmrc",
    )
    paths = [home / name for name in known]
    paths.extend(
        _canonical_credential_path(path) for path in policy.protected_credential_paths
    )
    try:
        return tuple(path.resolve(strict=False) for path in paths)
    except (OSError, RuntimeError, ValueError) as error:
        raise CheckPolicyError("Credential path policy cannot be resolved") from error


def _private_scratch_root(
    policy: CheckExecutionPolicy,
    store: ArtifactStore,
    workspace: ManagedWorkspace,
) -> Path:
    """Verify a private scratch root and its trusted ancestor chain.

    The root must be owned by the current account and inaccessible to group
    and other users. Ancestors that are not writable by group or other users
    are safe regardless of their displayed UID. A shared writable ancestor
    must have the sticky bit, which protects entries even when UID mapping
    displays its owner as ``nobody``; a writable non-sticky ancestor is rejected.
    """
    root = policy.scratch_root
    try:
        canonical = root.resolve(strict=True)
        metadata = canonical.stat(follow_symlinks=False)
    except OSError as error:
        raise CheckPolicyError("Scratch root is unavailable") from error
    if root != canonical or not stat.S_ISDIR(metadata.st_mode):
        raise CheckPolicyError("Scratch root must be a canonical directory")
    if metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077:
        raise CheckPolicyError("Scratch root must be private to the current user")
    for ancestor in canonical.parents:
        try:
            ancestor_metadata = ancestor.stat(follow_symlinks=False)
        except OSError as error:
            raise CheckPolicyError("Scratch ancestor is unavailable") from error
        writable_to_others = ancestor_metadata.st_mode & 0o022
        protected_sticky_directory = bool(ancestor_metadata.st_mode & stat.S_ISVTX)
        if not stat.S_ISDIR(ancestor_metadata.st_mode) or (
            writable_to_others and not protected_sticky_directory
        ):
            raise CheckPolicyError(
                "Scratch ancestors must be trusted and not writable by others"
            )

    protected = [Path(store._directory).resolve(strict=True)]
    protected.extend(
        identity.path.resolve(strict=True)
        for identity in (
            workspace.identity.root,
            workspace.identity.git_dir,
            workspace.identity.common_dir,
        )
    )
    for path in protected:
        if root == path or root.is_relative_to(path) or path.is_relative_to(root):
            raise CheckPolicyError(
                "Scratch root overlaps a candidate, Git, or evidence path"
            )
    if any(part in _SENSITIVE_DIRECTORY_NAMES for part in root.parts):
        raise CheckPolicyError("Scratch root is inside a credential-bearing path")
    for path in _credential_roots(policy):
        if root == path or root.is_relative_to(path) or path.is_relative_to(root):
            raise CheckPolicyError("Scratch root overlaps a credential path")
    return root


def _host_identity() -> str:
    """Return a stable, non-reversible identity for the current Linux host."""
    try:
        machine_id = Path("/etc/machine-id").read_text().strip()
    except OSError as error:
        raise CheckSupervisorQualificationError(
            "Cannot verify host identity for supervisor qualification"
        ) from error
    if not machine_id:
        raise CheckSupervisorQualificationError("Host machine identity is unavailable")
    return _digest(
        _json_bytes(
            {
                "machine_id": machine_id,
                "node": platform.node(),
                "system": platform.system(),
                "release": platform.release(),
            }
        )
    )


def _check_supervisor(
    store: ArtifactStore,
    supervisor: CheckSupervisor,
    policy: CheckExecutionPolicy,
) -> tuple[str, str | None, tuple[str, ...], bool, str | None]:
    """Check fixture qualification while blocking unregistered product trust."""
    identity = supervisor.identity
    qualification_digest = supervisor.qualification_digest
    capabilities = supervisor.capabilities
    if not isinstance(identity, str) or not identity.strip():
        raise CheckSupervisorQualificationError("Supervisor has no stable identity")
    if qualification_digest is not None and not _DIGEST_RE.fullmatch(
        qualification_digest
    ):
        raise CheckSupervisorQualificationError(
            "Supervisor qualification digest is malformed"
        )
    if not isinstance(capabilities, frozenset) or any(
        not isinstance(value, str) for value in capabilities
    ):
        raise CheckSupervisorQualificationError(
            "Supervisor capabilities are not a verified set"
        )
    sorted_capabilities = tuple(sorted(capabilities))
    verifier = policy.qualification_verifier
    verifier_identity: str | None = None
    verifier_method = None
    fixture_only = False
    if verifier is not None:
        try:
            verifier_identity = verifier.identity
        except Exception as error:
            raise CheckSupervisorQualificationError(
                "Qualification verifier has no stable identity"
            ) from error
        if not isinstance(verifier_identity, str) or not verifier_identity.strip():
            raise CheckSupervisorQualificationError(
                "Qualification verifier has no stable identity"
            )
        try:
            fixture_only = verifier.fixture_only
            verifier_method = verifier.verify
        except Exception as error:
            raise CheckSupervisorQualificationError(
                "Qualification verifier configuration is unavailable"
            ) from error
        if not isinstance(fixture_only, bool) or not callable(verifier_method):
            raise CheckSupervisorQualificationError(
                "Qualification verifier configuration is invalid"
            )

    if not policy.allow_unqualified_fixture:
        if verifier is None:
            raise CheckSupervisorQualificationError(
                "No trusted qualification verifier is configured"
            )
        if fixture_only:
            raise CheckSupervisorQualificationError(
                "A fixture-only verifier cannot authorize product dispatch"
            )
        # IP-03B has no production verifier registry. Do not promote an
        # arbitrary caller-injected implementation into a trust root.
        raise CheckSupervisorQualificationError(
            "No production qualification verifier is registered; "
            "IP-04/V-06 integration is required"
        )

    if verifier is None or qualification_digest is None:
        return (
            identity,
            qualification_digest,
            sorted_capabilities,
            False,
            verifier_identity,
        )
    if not fixture_only:
        raise CheckSupervisorQualificationError(
            "Fixture execution requires a verifier marked fixture-only"
        )

    try:
        encoded = store.read(qualification_digest)
        document = json.loads(encoded)
    except (OSError, ValueError, TypeError) as error:
        raise CheckSupervisorQualificationError(
            "Stored supervisor qualification is unavailable or malformed"
        ) from error

    required_fields = {
        "format",
        "supervisor_identity",
        "host_identity",
        "execution_modes",
        "capabilities",
        "evidence_digests",
        "qualified",
    }
    if not isinstance(document, dict) or set(document) != required_fields:
        raise CheckSupervisorQualificationError(
            "Stored supervisor qualification has an invalid shape"
        )
    record_capabilities = document["capabilities"]
    execution_modes = document["execution_modes"]
    evidence_digests = document["evidence_digests"]
    if (
        document["format"] != _QUALIFICATION_FORMAT
        or document["qualified"] is not True
        or document["supervisor_identity"] != identity
        or document["host_identity"] != _host_identity()
        or not isinstance(execution_modes, list)
        or any(not isinstance(item, str) for item in execution_modes)
        or execution_modes != sorted(set(execution_modes))
        or "test" not in execution_modes
        or not isinstance(record_capabilities, list)
        or any(not isinstance(item, str) for item in record_capabilities)
        or record_capabilities != sorted(set(record_capabilities))
        or tuple(record_capabilities) != sorted_capabilities
        or not _PRODUCT_CAPABILITIES.issubset(capabilities)
        or not isinstance(evidence_digests, list)
        or not evidence_digests
        or any(not isinstance(item, str) for item in evidence_digests)
        or len(set(evidence_digests)) != len(evidence_digests)
    ):
        raise CheckSupervisorQualificationError(
            "Stored supervisor qualification does not match this dispatch"
        )
    for evidence_digest in evidence_digests:
        if not isinstance(evidence_digest, str) or not _DIGEST_RE.fullmatch(
            evidence_digest
        ):
            raise CheckSupervisorQualificationError(
                "Stored qualification has an invalid evidence digest"
            )
        try:
            store.read(evidence_digest)
        except (OSError, ValueError) as error:
            raise CheckSupervisorQualificationError(
                "Stored supervisor qualification evidence is unavailable"
            ) from error
    try:
        assert verifier_method is not None
        verified = verifier_method(store, qualification_digest, document)
    except Exception as error:
        raise CheckSupervisorQualificationError(
            "Trusted qualification verification failed"
        ) from error
    if verified is not True:
        raise CheckSupervisorQualificationError(
            "Stored supervisor qualification is not trusted"
        )
    return (
        identity,
        qualification_digest,
        sorted_capabilities,
        False,
        verifier_identity,
    )


def _resolve_command(
    command: tuple[str, ...],
    working_directory: Path,
    environment: Mapping[str, str],
) -> tuple[tuple[str, ...], dict[str, object]]:
    """Resolve and fingerprint the executable selected by the confirmed check."""
    program = command[0]
    if os.sep in program:
        candidate_program = Path(program)
        if not candidate_program.is_absolute():
            candidate_program = working_directory / candidate_program
        executable = candidate_program.resolve(strict=True)
    else:
        located = shutil.which(program, path=environment.get("PATH", os.defpath))
        if located is None:
            raise CheckPolicyError(f"Check executable was not found: {program}")
        executable = Path(located).resolve(strict=True)
    try:
        before = executable.stat(follow_symlinks=False)
        parent_before = executable.parent.stat(follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or not os.access(executable, os.X_OK):
            raise CheckPolicyError("Check executable is not a regular executable")
        if not stat.S_ISDIR(parent_before.st_mode):
            raise CheckPolicyError("Check executable parent is not a directory")
        content = executable.read_bytes()
        after = executable.stat(follow_symlinks=False)
        parent_after = executable.parent.stat(follow_symlinks=False)
    except OSError as error:
        raise CheckPolicyError("Could not inspect check executable") from error
    if (
        _view_metadata(before) != _view_metadata(after)
        or _view_metadata(parent_before) != _view_metadata(parent_after)
        or len(content) != after.st_size
    ):
        raise CheckPolicyError("Check executable changed during inspection")
    identity = {
        "path": os.fspath(executable),
        "file_metadata": list(_view_metadata(after)),
        "parent_metadata": list(_view_metadata(parent_after)),
        "digest": _digest(content),
    }
    return (os.fspath(executable), *command[1:]), identity


def _verify_executable_identity(identity: Mapping[str, object]) -> bool:
    """Require the executable and its parent directory to retain the fingerprint."""
    path_value = identity.get("path")
    file_metadata = identity.get("file_metadata")
    parent_metadata = identity.get("parent_metadata")
    digest = identity.get("digest")
    if (
        not isinstance(path_value, str)
        or not isinstance(file_metadata, list)
        or not isinstance(parent_metadata, list)
        or not isinstance(digest, str)
    ):
        return False
    executable = Path(path_value)
    try:
        before = executable.stat(follow_symlinks=False)
        parent_before = executable.parent.stat(follow_symlinks=False)
        content = executable.read_bytes()
        current_file = executable.stat(follow_symlinks=False)
        current_parent = executable.parent.stat(follow_symlinks=False)
    except OSError:
        return False
    return (
        _view_metadata(before) == _view_metadata(current_file)
        and _view_metadata(parent_before) == _view_metadata(current_parent)
        and stat.S_ISREG(current_file.st_mode)
        and stat.S_ISDIR(current_parent.st_mode)
        and list(_view_metadata(current_file)) == file_metadata
        and list(_view_metadata(current_parent)) == parent_metadata
        and _DIGEST_RE.fullmatch(digest) is not None
        and _digest(content) == digest
    )


def _environment_identity(
    environment: Mapping[str, str],
    executable_identity: dict[str, object],
    supervisor_identity: str,
    qualification_digest: str | None,
    capabilities: tuple[str, ...],
    qualification_verifier_identity: str | None,
) -> str:
    """Bind declared variables, executable bytes, host ABI and supervisor."""
    document = _environment_identity_document(
        environment,
        executable_identity,
        supervisor_identity,
        qualification_digest,
        capabilities,
        qualification_verifier_identity,
        platform_name=platform.platform(),
        python_version=platform.python_version(),
    )
    return _digest(_json_bytes(document))


def _environment_identity_document(
    environment: Mapping[str, str],
    executable_identity: dict[str, object],
    supervisor_identity: str,
    qualification_digest: str | None,
    capabilities: tuple[str, ...],
    qualification_verifier_identity: str | None,
    *,
    platform_name: str,
    python_version: str,
) -> dict[str, object]:
    """Return the canonical inputs used to identify one check environment."""
    return {
        "environment_digest": _digest(_json_bytes(dict(sorted(environment.items())))),
        "environment_keys": sorted(environment),
        "executable": executable_identity,
        "platform": platform_name,
        "python": python_version,
        "supervisor": supervisor_identity,
        "qualification_digest": qualification_digest,
        "capabilities": list(capabilities),
        "qualification_verifier": qualification_verifier_identity,
    }


def _build_check_execution_context_document(
    check: CheckDefinition,
    *,
    candidate_digest: str,
    evaluation_id: str,
    attempt_id: str,
    resolved_command: tuple[str, ...],
    environment: Mapping[str, str],
    executable_identity: dict[str, object],
    supervisor_identity: str,
    qualification_digest: str | None,
    capabilities: tuple[str, ...],
    qualification_verifier_identity: str | None,
    platform_name: str,
    python_version: str,
) -> dict[str, object]:
    """Build the durable, offline-checkable context for one receipt.

    The record preserves digests and environment key names observed at
    dispatch time. Raw environment values and command arguments are omitted so
    durable evidence does not become an environment dump or expose command
    arguments. Historical report loading validates against this retained
    context instead of consulting the current host or executable search path.
    """
    environment_document = dict(sorted(environment.items()))
    identity_document = _environment_identity_document(
        environment_document,
        executable_identity,
        supervisor_identity,
        qualification_digest,
        capabilities,
        qualification_verifier_identity,
        platform_name=platform_name,
        python_version=python_version,
    )
    if (
        not resolved_command
        or resolved_command[1:] != check.command[1:]
        or executable_identity.get("path") != resolved_command[0]
    ):
        raise CheckReceiptVerificationError(
            "Resolved check command differs from the confirmed command"
        )
    return {
        "format": _EXECUTION_CONTEXT_FORMAT,
        "check_identity": check.identity,
        "candidate_digest": candidate_digest,
        "evaluation_id": evaluation_id,
        "attempt_id": attempt_id,
        "resolved_command_digest": _digest(_json_bytes(list(resolved_command))),
        "identity_document": identity_document,
    }


def _expected_view(
    seal: CandidateSeal,
) -> tuple[dict[str, tuple[str, int, bool]], set[str]]:
    """Derive exact file and directory expectations from a candidate seal."""
    files = {
        entry.path: (entry.digest, entry.size, entry.executable) for entry in seal.files
    }
    directories: set[str] = set()
    for name in files:
        parts = name.split("/")
        for index in range(1, len(parts)):
            directories.add("/".join(parts[:index]))
    return files, directories


def _view_metadata(metadata: os.stat_result) -> tuple[int, ...]:
    """Return stable file identity and mutation fields for a test view."""
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_nlink,
        metadata.st_mode,
        metadata.st_size,
        metadata.st_uid,
        metadata.st_gid,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _observe_view(
    root: Path,
) -> tuple[
    dict[str, tuple[str, int, bool, tuple[int, ...]]],
    dict[str, tuple[int, ...]],
    tuple[int, ...],
]:
    """Hash a quiescent candidate tree without following links or special files."""
    root_before = root.lstat()
    if not stat.S_ISDIR(root_before.st_mode):
        raise OSError("Candidate view root is not a directory")
    observed_files: dict[str, tuple[str, int, bool, tuple[int, ...]]] = {}
    observed_directories: dict[str, tuple[int, ...]] = {}
    for current, directory_names, file_names in os.walk(root, followlinks=False):
        current_path = Path(current)
        for name in tuple(directory_names):
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            metadata = path.lstat()
            if not stat.S_ISDIR(metadata.st_mode):
                raise OSError("Candidate view contains a link or non-directory")
            observed_directories[relative] = _view_metadata(metadata)
        for name in file_names:
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise OSError("Candidate view contains an unsafe file")
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                opened = os.fstat(descriptor)
                if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
                    raise OSError("Candidate file changed during observation")
                chunks: list[bytes] = []
                while chunk := os.read(descriptor, 1024 * 1024):
                    chunks.append(chunk)
                after = os.fstat(descriptor)
                current_path_metadata = path.lstat()
            finally:
                os.close(descriptor)
            before_identity = _view_metadata(before)
            if before_identity != _view_metadata(
                after
            ) or before_identity != _view_metadata(current_path_metadata):
                raise OSError("Candidate file changed during observation")
            content = b"".join(chunks)
            observed_files[relative] = (
                _digest(content),
                len(content),
                bool(stat.S_IMODE(after.st_mode) & 0o111),
                before_identity,
            )
    for relative, initial_metadata in observed_directories.items():
        current = (root / relative).lstat()
        if (
            not stat.S_ISDIR(current.st_mode)
            or _view_metadata(current) != initial_metadata
        ):
            raise OSError("Candidate directory changed during observation")
    root_after = root.lstat()
    if not stat.S_ISDIR(root_after.st_mode) or _view_metadata(
        root_before
    ) != _view_metadata(root_after):
        raise OSError("Candidate view root changed during observation")
    return observed_files, observed_directories, _view_metadata(root_after)


def _view_digest(files: dict[str, tuple[str, int, bool]], directories: set[str]) -> str:
    """Return a stable digest for the complete disposable view observation."""
    return _digest(
        _json_bytes(
            {
                "files": [
                    [path, digest, size, executable]
                    for path, (digest, size, executable) in sorted(files.items())
                ],
                "directories": sorted(directories),
            }
        )
    )


def _raise_walk_error(error: OSError) -> None:
    """Propagate traversal errors rather than treating an incomplete scan as empty."""
    raise error


def _capture_declared_outputs(
    store: ArtifactStore,
    output_directory: Path,
    declared_outputs: tuple[str, ...],
) -> tuple[bool, str | None]:
    """Seal exactly the declared output files and reject extras or unsafe entries."""
    root_before = output_directory.lstat()
    if not stat.S_ISDIR(root_before.st_mode):
        return False, None
    expected_directories: set[str] = set()
    for output in declared_outputs:
        parts = output.split("/")
        for index in range(1, len(parts)):
            expected_directories.add("/".join(parts[:index]))

    observed_files: set[str] = set()
    observed_directories: dict[str, tuple[int, ...]] = {}
    for current, directory_names, file_names in os.walk(
        output_directory,
        followlinks=False,
        onerror=_raise_walk_error,
    ):
        current_path = Path(current)
        for name in tuple(directory_names):
            path = current_path / name
            relative = path.relative_to(output_directory).as_posix()
            metadata = path.lstat()
            if not stat.S_ISDIR(metadata.st_mode):
                return False, None
            observed_directories[relative] = _view_metadata(metadata)
        for name in file_names:
            path = current_path / name
            observed_files.add(path.relative_to(output_directory).as_posix())

    if (
        observed_files != set(declared_outputs)
        or set(observed_directories) != expected_directories
    ):
        return False, None

    entries = []
    for relative in declared_outputs:
        path = output_directory / relative
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            return False, None
        descriptor = os.open(
            path,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
        )
        try:
            opened = os.fstat(descriptor)
            if _view_metadata(opened) != _view_metadata(before):
                return False, None
            chunks: list[bytes] = []
            while chunk := os.read(descriptor, 1024 * 1024):
                chunks.append(chunk)
            after = os.fstat(descriptor)
            current_path = path.lstat()
        finally:
            os.close(descriptor)
        if _view_metadata(before) != _view_metadata(after) or _view_metadata(
            before
        ) != _view_metadata(current_path):
            return False, None
        content = b"".join(chunks)
        entries.append(
            {
                "path": relative,
                "digest": store.publish(content),
                "size": len(content),
                "executable": bool(stat.S_IMODE(after.st_mode) & 0o111),
            }
        )

    for relative, initial_metadata in observed_directories.items():
        current = (output_directory / relative).lstat()
        if (
            not stat.S_ISDIR(current.st_mode)
            or _view_metadata(current) != initial_metadata
        ):
            return False, None
    root_after = output_directory.lstat()
    if not stat.S_ISDIR(root_after.st_mode) or _view_metadata(
        root_before
    ) != _view_metadata(root_after):
        return False, None
    manifest = {
        "format": _OUTPUT_FORMAT,
        "declared_outputs": list(declared_outputs),
        "directories": sorted(observed_directories),
        "files": entries,
    }
    return True, store.publish(_json_bytes(manifest))


def _timestamp(value: str | None) -> str | None:
    """Normalize an observed ISO timestamp to UTC or reject it."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise CheckExecutionError("Supervisor returned an invalid timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OverflowError) as error:
        raise CheckExecutionError("Supervisor returned an invalid timestamp") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CheckExecutionError("Supervisor timestamp has no UTC offset")
    try:
        return parsed.astimezone(UTC).isoformat()
    except (ValueError, OverflowError) as error:
        raise CheckExecutionError("Supervisor returned an invalid timestamp") from error


def _now() -> str:
    """Return the current UTC timestamp for dispatch error evidence."""
    return datetime.now(UTC).isoformat()


def _valid_process_id(value: object) -> bool:
    """Return whether a process or process-group ID is a positive integer."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _valid_process_start_identity(value: object) -> bool:
    """Return whether a process-start identity is non-empty text."""
    return isinstance(value, str) and bool(value.strip())


def _has_valid_process_identity(observation: ObservedExecution) -> bool:
    """Require complete PID, process-group, and start-identity evidence."""
    return (
        _valid_process_id(observation.process_id)
        and _valid_process_id(observation.process_group_id)
        and _valid_process_start_identity(observation.process_start_identity)
    )


def _classify(
    check: CheckDefinition,
    observation: ObservedExecution | None,
    *,
    candidate_integrity: bool | None,
    environment_integrity: bool | None,
    output_integrity: bool | None,
    product_qualified: bool,
    dispatch_error: str | None,
) -> CheckOutcome:
    """Apply the confirmed result contract to the actual observed run."""
    if (
        observation is None
        or dispatch_error is not None
        or observation.timed_out
        or observation.return_code is None
        or not observation.process_tree_quiescent
        or candidate_integrity is not True
        or environment_integrity is not True
        or output_integrity is not True
        or not observation.native_evidence
        or (product_qualified and not _has_valid_process_identity(observation))
    ):
        return "uncertain"
    if observation.return_code != 0:
        return "failed"
    output = observation.stdout + b"\n" + observation.stderr
    text = output.decode("utf-8", errors="replace")
    if check.skipped_pattern and re.search(
        check.skipped_pattern, text, re.MULTILINE | re.IGNORECASE
    ):
        return "skipped"
    if check.no_op_pattern and re.search(
        check.no_op_pattern, text, re.MULTILINE | re.IGNORECASE
    ):
        return "no_op"
    if re.search(check.success_pattern, text, re.MULTILINE):
        return "passed"
    if not observation.stdout and not observation.stderr:
        return "no_op"
    return "uncertain"


def _attempt_marker(attempt_id: str) -> bytes:
    """Build the deterministic one-time marker for an attempt ID."""
    return _json_bytes({"format": _ATTEMPT_FORMAT, "attempt_id": attempt_id})


def _reserve_attempt(store: ArtifactStore, attempt_id: str) -> str:
    """Atomically reserve a retry-blocking marker before process dispatch."""
    marker = _attempt_marker(attempt_id)
    digest = _digest(marker)
    lock_name = f".check-attempt-{digest}.lock"
    descriptor = os.open(
        lock_name,
        os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC,
        0o600,
        dir_fd=store._directory_fd,
    )
    try:
        metadata = os.fstat(descriptor)
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != os.geteuid()
            or metadata.st_mode & 0o077
            or metadata.st_nlink != 1
        ):
            raise CheckExecutionError("Attempt reservation lock is unsafe")
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        try:
            try:
                existing = store.read(digest)
            except FileNotFoundError:
                existing = None
            if existing is not None:
                if existing != marker:
                    raise ArtifactIntegrityError(
                        "Check attempt marker digest collision"
                    )
                raise DuplicateCheckAttemptError(
                    f"Check attempt {attempt_id!r} has already been reserved"
                )
            published = store.publish(marker)
            if published != digest:
                raise ArtifactIntegrityError("Check attempt marker digest changed")
            return digest
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


def _check_attempt_available(store: ArtifactStore, attempt_id: str) -> None:
    """Reject a previous attempt before creating disposable files."""
    marker = _attempt_marker(attempt_id)
    digest = _digest(marker)
    try:
        existing = store.read(digest)
    except FileNotFoundError:
        return
    if existing != marker:
        raise ArtifactIntegrityError("Check attempt marker digest collision")
    raise DuplicateCheckAttemptError(
        f"Check attempt {attempt_id!r} has already been reserved"
    )


def _validate_supervisor_observation(
    result: object,
    expected_command: tuple[str, ...],
    *,
    require_process_identity: bool = False,
) -> ObservedExecution:
    """Reject malformed or command-mismatched supervisor evidence."""
    if not isinstance(result, ObservedExecution):
        raise CheckExecutionError("Supervisor returned no observed execution")
    if result.command != expected_command:
        raise CheckExecutionError("Supervisor executed a different command")
    if (
        not isinstance(result.stdout, bytes)
        or not isinstance(result.stderr, bytes)
        or not isinstance(result.native_evidence, bytes)
        or not isinstance(result.timed_out, bool)
        or not isinstance(result.process_tree_quiescent, bool)
        or (
            result.return_code is not None
            and (
                not isinstance(result.return_code, int)
                or isinstance(result.return_code, bool)
            )
        )
    ):
        raise CheckExecutionError("Supervisor returned malformed observations")
    if (
        (result.process_id is not None and not _valid_process_id(result.process_id))
        or (
            result.process_group_id is not None
            and not _valid_process_id(result.process_group_id)
        )
        or (
            result.process_start_identity is not None
            and not _valid_process_start_identity(result.process_start_identity)
        )
    ):
        raise CheckExecutionError("Supervisor returned malformed process identity")
    if require_process_identity and not _has_valid_process_identity(result):
        raise CheckExecutionError("Supervisor omitted product process identity")
    started_at = _timestamp(result.started_at)
    ended_at = _timestamp(result.ended_at)
    if started_at is None or ended_at is None:
        raise CheckExecutionError("Supervisor omitted execution timestamps")
    if datetime.fromisoformat(ended_at) < datetime.fromisoformat(started_at):
        raise CheckExecutionError("Supervisor returned reversed timestamps")
    return result


def execute_check(
    store: ArtifactStore,
    workspace: ManagedWorkspace,
    candidate_digest: str,
    evaluation_id: str,
    attempt_id: str,
    check: CheckDefinition,
    policy: CheckExecutionPolicy,
    supervisor: CheckSupervisor,
) -> CheckReceipt:
    """Run one confirmed check on a fresh view of an exact candidate seal.

    The source seal is verified before materialization. The check receives a
    fresh writable candidate copy and separate output, temporary, and HOME
    directories under the private scratch root. Environment inheritance is
    disabled. The supervisor sees only the confirmed argument vector and must
    return actual process/test-runner evidence; an agent summary cannot issue
    a receipt.

    A receipt is issued for success, failure, skipped/no-op output, or an
    uncertain attempt. Timeouts, a non-quiescent process tree, malformed
    observations, dispatch errors, and any candidate-input mutation are
    uncertain. Each attempt ID is reserved before dispatch and cannot be
    replayed. An uncertain view is preserved at ``reconciliation_path``.

    By default dispatch requires a trusted verifier to accept the stored
    supervisor qualification record. Synthetic unit tests may opt into
    ``allow_unqualified_fixture``; their receipts are explicitly marked
    ``product_qualified=False``. The verifier must be supplied by trusted
    runner integration, never by a check definition or agent. Real process
    launch, host containment, credential isolation and network qualification
    remain IP-04/V-06 integration work.
    """
    if not isinstance(check, CheckDefinition):
        raise TypeError("Expected a CheckDefinition")
    if not isinstance(policy, CheckExecutionPolicy):
        raise TypeError("Expected a CheckExecutionPolicy")
    for name, value in (("evaluation ID", evaluation_id), ("attempt ID", attempt_id)):
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise CheckPolicyError(f"{name} must be non-empty text")

    (
        supervisor_identity,
        qualification_digest,
        capabilities,
        product_qualified,
        qualification_verifier_identity,
    ) = _check_supervisor(store, supervisor, policy)
    if policy.allow_unqualified_fixture and product_qualified:
        # It is harmless to use a qualified supervisor in fixture mode, but
        # this receipt remains explicitly non-product evidence by policy.
        receipt_product_qualified = False
    else:
        receipt_product_qualified = product_qualified

    seal = load_candidate_seal(store, candidate_digest)
    verify_candidate(store, candidate_digest, workspace)
    scratch_root = _private_scratch_root(policy, store, workspace)
    _check_attempt_available(store, attempt_id)

    attempt_root = Path(tempfile.mkdtemp(prefix="peach-check-", dir=scratch_root))
    view_path = attempt_root / "candidate"
    output_directory = attempt_root / "output"
    home_directory = attempt_root / "home"
    temp_directory = attempt_root / "tmp"
    for directory in (
        output_directory,
        home_directory,
        temp_directory,
        home_directory / ".config",
        home_directory / ".cache",
        home_directory / ".local" / "share",
    ):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        materialized = materialize_candidate(
            store,
            candidate_digest,
            workspace,
            view_path,
            use="test",
        )
        if materialized.path != view_path:
            raise CheckExecutionError("Candidate materialized at an unexpected path")
        expected_files, expected_directories = _expected_view(seal)
        initial_file_observation, initial_directories, initial_root = _observe_view(
            view_path
        )
        initial_files = {
            path: observation[:3]
            for path, observation in initial_file_observation.items()
        }
        if (
            initial_files != expected_files
            or set(initial_directories) != expected_directories
        ):
            raise CheckExecutionError(
                "Materialized candidate changed before check dispatch"
            )
        work_directory = (view_path / check.working_directory).resolve(strict=True)
        if not work_directory.is_relative_to(view_path) or not work_directory.is_dir():
            raise CheckPolicyError("Check working directory escapes the candidate")

        environment = dict(policy.fixed_environment)
        environment.update(dict(check.environment))
        environment.update(
            {
                "HOME": os.fspath(home_directory),
                "TMPDIR": os.fspath(temp_directory),
                "TMP": os.fspath(temp_directory),
                "TEMP": os.fspath(temp_directory),
                "XDG_CONFIG_HOME": os.fspath(home_directory / ".config"),
                "XDG_CACHE_HOME": os.fspath(home_directory / ".cache"),
                "XDG_DATA_HOME": os.fspath(home_directory / ".local" / "share"),
                "PEACH_TEST_OUTPUT": os.fspath(output_directory),
            }
        )
        resolved_command, executable_identity = _resolve_command(
            check.command,
            work_directory,
            environment,
        )
        if not _verify_executable_identity(executable_identity):
            raise CheckPolicyError("Check executable changed after fingerprinting")
        context_document = _build_check_execution_context_document(
            check,
            candidate_digest=candidate_digest,
            evaluation_id=evaluation_id,
            attempt_id=attempt_id,
            resolved_command=resolved_command,
            environment=environment,
            executable_identity=executable_identity,
            supervisor_identity=supervisor_identity,
            qualification_digest=qualification_digest,
            capabilities=capabilities,
            qualification_verifier_identity=qualification_verifier_identity,
            platform_name=platform.platform(),
            python_version=platform.python_version(),
        )
        environment_identity = _digest(
            _json_bytes(context_document["identity_document"])
        )
        try:
            marker_digest = _reserve_attempt(store, attempt_id)
        except DuplicateCheckAttemptError:
            # A competing sequential-workflow violation may have passed the
            # advisory precheck. Discard only this still-unlaunched directory.
            shutil.rmtree(attempt_root)
            raise
        try:
            execution_context_reference = store.publish(_json_bytes(context_document))
        except (OSError, PermissionError, ArtifactIntegrityError) as error:
            raise CheckReceiptPublicationError(
                "The check attempt was reserved but its execution context could "
                "not be retained; reconcile it before dispatching another attempt"
            ) from error
        request = CheckExecutionRequest(
            attempt_id=attempt_id,
            check_id=check.check_id,
            check_identity=check.identity,
            candidate_digest=candidate_digest,
            evaluation_id=evaluation_id,
            command=resolved_command,
            working_directory=work_directory,
            candidate_view=view_path,
            output_directory=output_directory,
            environment=MappingProxyType(dict(environment)),
            timeout_seconds=float(policy.timeout_seconds),
        )

        observation: ObservedExecution | None = None
        dispatch_error: str | None = None
        error_type: str | None = None
        environment_integrity: bool | None = None
        if not _verify_executable_identity(executable_identity):
            environment_integrity = False
            dispatch_error = "Check executable changed before dispatch"
            error_type = "CheckExecutableChanged"
        else:
            try:
                raw_observation = supervisor.execute(request)
                if isinstance(raw_observation, ObservedExecution):
                    # Retain actual output even if command or timing metadata
                    # is invalid and the result must be uncertain.
                    observation = raw_observation
                observation = _validate_supervisor_observation(
                    raw_observation,
                    resolved_command,
                    require_process_identity=receipt_product_qualified,
                )
            except Exception as error:
                # A supervisor can fail after launch. Preserve the attempt as
                # uncertain instead of retrying or treating it as test output.
                dispatch_error = "Supervisor dispatch or observation failed"
                error_type = type(error).__name__
            environment_integrity = _verify_executable_identity(executable_identity)
            if not environment_integrity:
                dispatch_error = "Check executable changed during dispatch"
                error_type = "CheckExecutableChanged"

        candidate_integrity: bool | None = None
        post_view_digest: str | None = None
        if observation is not None and observation.process_tree_quiescent is True:
            try:
                actual_file_observation, actual_directories, actual_root = (
                    _observe_view(view_path)
                )
                actual_files = {
                    path: file_observation[:3]
                    for path, file_observation in actual_file_observation.items()
                }
                candidate_integrity = (
                    actual_files == expected_files
                    and set(actual_directories) == expected_directories
                    and actual_file_observation == initial_file_observation
                    and actual_directories == initial_directories
                    and actual_root == initial_root
                )
                post_view_digest = _view_digest(
                    actual_files,
                    set(actual_directories),
                )
            except OSError:
                candidate_integrity = False
        output_integrity: bool | None = None
        output_manifest_digest: str | None = None
        if observation is not None and observation.process_tree_quiescent is True:
            try:
                output_integrity, output_manifest_digest = _capture_declared_outputs(
                    store,
                    output_directory,
                    check.declared_outputs,
                )
            except (OSError, ArtifactIntegrityError) as error:
                output_integrity = False
                error_type = error_type or type(error).__name__
        outcome = _classify(
            check,
            observation,
            candidate_integrity=candidate_integrity,
            environment_integrity=environment_integrity,
            output_integrity=output_integrity,
            product_qualified=receipt_product_qualified,
            dispatch_error=dispatch_error,
        )
        if (
            receipt_product_qualified
            and observation is not None
            and not _has_valid_process_identity(observation)
        ):
            outcome = "uncertain"
            error_type = error_type or "MalformedProcessIdentity"
        process_id = (
            observation.process_id
            if observation is not None and _valid_process_id(observation.process_id)
            else None
        )
        process_group_id = (
            observation.process_group_id
            if observation is not None
            and _valid_process_id(observation.process_group_id)
            else None
        )
        process_start_identity = (
            observation.process_start_identity
            if observation is not None
            and _valid_process_start_identity(observation.process_start_identity)
            else None
        )

        stdout = (
            observation.stdout
            if observation is not None and isinstance(observation.stdout, bytes)
            else b""
        )
        stderr = (
            observation.stderr
            if observation is not None and isinstance(observation.stderr, bytes)
            else b""
        )
        native_evidence = (
            observation.native_evidence
            if observation is not None
            and isinstance(observation.native_evidence, bytes)
            else b""
        )
        try:
            stdout_digest = store.publish(stdout)
            stderr_digest = store.publish(stderr)
            native_evidence_digest = store.publish(native_evidence)
        except (OSError, PermissionError, ArtifactIntegrityError) as error:
            raise CheckReceiptPublicationError(
                "Execution was observed but output evidence could not be stored; "
                f"preserve and reconcile {attempt_root}"
            ) from error

        try:
            started_at = _timestamp(observation.started_at) if observation else None
            ended_at = _timestamp(observation.ended_at) if observation else _now()
        except CheckExecutionError as error:
            outcome = "uncertain"
            error_type = error_type or type(error).__name__
            started_at = None
            ended_at = _now()
        quiescent = bool(observation and observation.process_tree_quiescent is True)
        timed_out = bool(observation and observation.timed_out is True)
        exit_code = (
            observation.return_code
            if observation is not None
            and isinstance(observation.return_code, int)
            and not isinstance(observation.return_code, bool)
            else None
        )
        if outcome != "uncertain":
            try:
                shutil.rmtree(attempt_root)
            except OSError as error:
                outcome = "uncertain"
                error_type = type(error).__name__
        reconciliation_path = (
            os.fspath(attempt_root) if outcome == "uncertain" else None
        )
        document = {
            "format": _RECEIPT_FORMAT,
            "attempt_marker_digest": marker_digest,
            "check_id": check.check_id,
            "check_identity": check.identity,
            "candidate_digest": candidate_digest,
            "evaluation_id": evaluation_id,
            "attempt_id": attempt_id,
            "environment_identity": environment_identity,
            "executed_command_digest": _digest(_json_bytes(list(resolved_command))),
            "execution_context_reference": execution_context_reference,
            "process_id": process_id,
            "process_group_id": process_group_id,
            "process_start_identity": process_start_identity,
            "environment_keys": sorted(environment),
            "supervisor_identity": supervisor_identity,
            "qualification_verifier_identity": qualification_verifier_identity,
            "supervisor_qualification_digest": qualification_digest,
            "supervisor_capabilities": list(capabilities),
            "product_qualified": receipt_product_qualified,
            "outcome": outcome,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "process_tree_quiescent": quiescent,
            "candidate_input_integrity": candidate_integrity,
            "candidate_view_digest": post_view_digest,
            "execution_environment_integrity": environment_integrity,
            "output_integrity": output_integrity,
            "output_manifest_digest": output_manifest_digest,
            "stdout_digest": stdout_digest,
            "stderr_digest": stderr_digest,
            "native_evidence_digest": native_evidence_digest,
            "started_at": started_at,
            "ended_at": ended_at,
            "error_type": error_type,
            "reconciliation_path": reconciliation_path,
        }
        try:
            if (
                receipt_product_qualified
                and observation is not None
                and not _has_valid_process_identity(observation)
            ):
                outcome = "uncertain"
                error_type = error_type or "MalformedProcessIdentity"
                reconciliation_path = os.fspath(attempt_root)
                document["outcome"] = outcome
                document["error_type"] = error_type
                document["reconciliation_path"] = reconciliation_path
            receipt_digest = store.publish(_json_bytes(document))
        except (OSError, PermissionError, ArtifactIntegrityError) as error:
            raise CheckReceiptPublicationError(
                "Execution evidence is stored but the receipt could not be "
                "published; the attempt marker prevents replay, so reconcile "
                "the stored evidence before continuing"
            ) from error

        receipt = CheckReceipt(
            digest=receipt_digest,
            attempt_marker_digest=marker_digest,
            check_id=check.check_id,
            check_identity=check.identity,
            candidate_digest=candidate_digest,
            evaluation_id=evaluation_id,
            attempt_id=attempt_id,
            environment_identity=environment_identity,
            executed_command_digest=_digest(_json_bytes(list(resolved_command))),
            execution_context_reference=execution_context_reference,
            environment_keys=tuple(sorted(environment)),
            process_id=process_id,
            process_group_id=process_group_id,
            process_start_identity=process_start_identity,
            candidate_view_digest=post_view_digest,
            supervisor_identity=supervisor_identity,
            qualification_verifier_identity=qualification_verifier_identity,
            supervisor_qualification_digest=qualification_digest,
            supervisor_capabilities=capabilities,
            product_qualified=receipt_product_qualified,
            outcome=outcome,
            exit_code=exit_code,
            timed_out=timed_out,
            process_tree_quiescent=quiescent,
            execution_environment_integrity=environment_integrity,
            output_integrity=output_integrity,
            output_manifest_digest=output_manifest_digest,
            candidate_input_integrity=candidate_integrity,
            stdout_digest=stdout_digest,
            stderr_digest=stderr_digest,
            native_evidence_digest=native_evidence_digest,
            started_at=started_at,
            ended_at=ended_at,
            error_type=error_type,
            reconciliation_path=reconciliation_path,
        )
        return receipt
    except CheckExecutionError:
        raise
    except Exception as error:
        # Keep the private attempt directory for reconciliation whenever
        # preparation or publication fails before a receipt is issued.
        raise CheckExecutionError(
            "Check execution did not produce a receipt; preserve and "
            f"reconcile {attempt_root}"
        ) from error
