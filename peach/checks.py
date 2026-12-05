"""Execute confirmed checks on isolated views of sealed candidates.

This module prepares a fresh disposable candidate view, constructs a
minimal environment without inherited values, delegates process execution to
an explicit supervisor, and publishes an observed receipt plus its raw evidence. The
supervisor is the process and operating-system policy boundary; this module
does not launch processes itself. Product execution fails closed unless a
trusted verifier accepts a stored qualification record bound to the supervisor,
host, test mode and required capabilities. The opt-in unqualified mode exists
only for synthetic fixtures and must not be used as product evidence.

Required-check selection and cumulative receipt evaluation belong to IP-03C.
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
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Literal, Mapping, Protocol

from .artifacts import ArtifactStore, ArtifactIntegrityError
from .candidate import (
    CandidateSeal,
    load_candidate_seal,
    materialize_candidate,
    verify_candidate,
)
from .workspace import ManagedWorkspace


CheckOutcome = Literal["passed", "failed", "skipped", "no_op", "uncertain"]
_RECEIPT_FORMAT = "peach-check-receipt-2"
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
        if (
            not isinstance(self.protected_credential_paths, tuple)
            or any(not isinstance(path, Path) for path in self.protected_credential_paths)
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
        if any("/".join(parts[:index]) in output_paths for index in range(1, len(parts))):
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
        _canonical_credential_path(path)
        for path in policy.protected_credential_paths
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
    """Verify scratch ownership and separation from protected inputs."""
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
        raise CheckSupervisorQualificationError(
            "Host machine identity is unavailable"
        )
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
        if (
            not isinstance(evidence_digest, str)
            or not _DIGEST_RE.fullmatch(evidence_digest)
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
    document = {
        "environment_digest": _digest(_json_bytes(dict(sorted(environment.items())))),
        "environment_keys": sorted(environment),
        "executable": executable_identity,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "supervisor": supervisor_identity,
        "qualification_digest": qualification_digest,
        "capabilities": list(capabilities),
        "qualification_verifier": qualification_verifier_identity,
    }
    return _digest(_json_bytes(document))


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
        if (
            _view_metadata(before) != _view_metadata(after)
            or _view_metadata(before) != _view_metadata(current_path)
        ):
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
    if (
        not stat.S_ISDIR(root_after.st_mode)
        or _view_metadata(root_before) != _view_metadata(root_after)
    ):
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
    except ValueError as error:
        raise CheckExecutionError("Supervisor returned an invalid timestamp") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CheckExecutionError("Supervisor timestamp has no UTC offset")
    return parsed.astimezone(UTC).isoformat()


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
        or (
            product_qualified
            and not _has_valid_process_identity(observation)
        )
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
        result.process_id is not None
        and not _valid_process_id(result.process_id)
    ) or (
        result.process_group_id is not None
        and not _valid_process_id(result.process_group_id)
    ) or (
        result.process_start_identity is not None
        and not _valid_process_start_identity(result.process_start_identity)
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
            raise CheckPolicyError(
                "Check executable changed after fingerprinting"
            )
        environment_identity = _environment_identity(
            environment,
            executable_identity,
            supervisor_identity,
            qualification_digest,
            capabilities,
            qualification_verifier_identity,
        )
        try:
            marker_digest = _reserve_attempt(store, attempt_id)
        except DuplicateCheckAttemptError:
            # A competing sequential-workflow violation may have passed the
            # advisory precheck. Discard only this still-unlaunched directory.
            shutil.rmtree(attempt_root)
            raise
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
            environment_integrity = _verify_executable_identity(
                executable_identity
            )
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
