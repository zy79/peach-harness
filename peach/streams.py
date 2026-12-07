"""Bounded, role-separated observation of already-owned CLI output pipes.

This module only drains streams supplied by an existing attempt owner. It does
not launch, resume, or signal processes. Coder and reviewer output use
separate ``RoleOutput`` objects, and reconnecting observers read the retained
event spool by cursor without changing process ownership.
"""

from __future__ import annotations

import os
import re
import stat
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import BinaryIO, Literal, Protocol

from .supervisor import RoleInput, RoleName, normalize_role

StreamName = Literal["stdout", "stderr"]
_STREAMS: tuple[StreamName, ...] = ("stdout", "stderr")

_SENSITIVE_LABELS = (
    "api_key", "api-key", "api key", "apikey", "access_token",
    "access-token", "access_key", "access-key", "access key",
    "aws_access_key_id", "aws-access-key-id", "refresh_token",
    "refresh-token", "secret_access_key", "secret-access-key",
    "aws_secret_access_key", "aws-secret-access-key", "secret access key",
    "private_key", "private-key", "private key", "signing_key", "signing-key",
    "password", "passwd", "secret", "credential", "authorization",
    "client_secret", "client-secret", "token", "bearer", "key",
)
_SENSITIVE_LABEL_PATTERN = "|".join(
    re.escape(label)
    for label in sorted(_SENSITIVE_LABELS, key=len, reverse=True)
)
_SECRET_FIELD_PREFIX_RE = re.compile(
    rf"(?i)(?:(?:^|[^A-Za-z0-9_])(?:{_SENSITIVE_LABEL_PATTERN})"
    r"[\"']?\s*[:=]\s*|(?:^|--?)(?:"
    rf"{_SENSITIVE_LABEL_PATTERN})[\"']?\s+)"
)
_SENSITIVE_LABEL_SUFFIX_RE = re.compile(
    rf"(?i)[\"']?(?:{_SENSITIVE_LABEL_PATTERN})[\"']?\s*$"
)
_TOKEN_RE = re.compile(
    r"(?i)\b(?:sk-[a-z0-9_-]+|sk_(?:live|test)_[a-z0-9_-]+|"
    r"rk_(?:live|test)_[a-z0-9_-]+|gh[pousr]_[a-z0-9_]+|"
    r"github_pat_[a-z0-9_]+|glpat-[a-z0-9_-]+|"
    r"xox[baprs]-[a-z0-9-]+|npm_[a-z0-9_-]+|pypi-[a-z0-9_-]+|"
    r"(?:akia|asia)[a-z0-9]{16}|"
    r"AIza[a-z0-9_-]{20,}|ya29\.[a-z0-9._-]+|"
    r"eyJ[a-z0-9_-]{8,}\.[a-z0-9_-]+\.[a-z0-9_-]+)\b"
)
_TOKEN_PREFIXES = (
    "sk-", "sk_live_", "sk_test_", "rk_live_", "rk_test_", "ghp_",
    "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "glpat-",
    "xoxb-", "xoxp-", "xoxa-", "xoxr-", "xoxs-", "npm_", "pypi-",
    "akia", "asia", "AIza", "ya29.", "eyJ",
)
_TOKEN_FRAGMENT_RE = re.compile(
    r"(?i)\b(?:sk-|sk_(?:live|test)_|rk_(?:live|test)_|gh[pousr]_|"
    r"github_pat_|glpat-|xox[baprs]-|npm_|pypi-|akia|asia|AIza|ya29\.|eyJ)"
    r"[a-z0-9._-]*$"
)
_PRIVATE_KEY_BEGIN_MARKERS = (
    "-----BEGIN PRIVATE KEY-----",
    "-----BEGIN RSA PRIVATE KEY-----",
    "-----BEGIN EC PRIVATE KEY-----",
    "-----BEGIN DSA PRIVATE KEY-----",
    "-----BEGIN OPENSSH PRIVATE KEY-----",
    "-----BEGIN ENCRYPTED PRIVATE KEY-----",
    "-----BEGIN PGP PRIVATE KEY BLOCK-----",
)
_PRIVATE_KEY_BEGIN_RE = re.compile(
    "|".join(re.escape(marker) for marker in _PRIVATE_KEY_BEGIN_MARKERS),
    re.IGNORECASE,
)
_ANSI_ESCAPE_RE = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|[@-_])"
    r"|\x9b[0-?]*[ -/]*[@-~]"
)
_INCOMPLETE_CSI_SUFFIX_RE = re.compile(
    r"(?:\x1b\[|\x9b)[0-?]*[ -/]*$"
)
_TERMINAL_STRING_CONTROL_RE = re.compile(
    r"\x1b(?:\]|P|X|\^|_)|[\x90\x98\x9d\x9e\x9f]"
)
_TRAILING_TERMINAL_PREFIX_RE = re.compile(r"\x1b$|[\x90\x98\x9d\x9e\x9f]$")
_ENVIRONMENT_DUMP_RE = re.compile(
    r"(?i)\b(?:environment(?:[ _]variables?)?|"
    r"env(?:ironment)?(?:[ _]variables?|_vars)?|(?:os\.)?environ)"
    r"\b[\"']?\s*[:=]\s*(?:[\{\[]|$)"
)
_ENV_ASSIGNMENT_RE = re.compile(
    r"^\s*(?:export\s+)?[A-Za-z_][A-Za-z0-9_]{0,127}\s*="
)
_ENV_ASSIGNMENT_CANDIDATE_RE = re.compile(
    r"^\s*(?:export\s+)?[A-Za-z_][A-Za-z0-9_]{0,127}\s*$|^\s*export\s*$",
    re.IGNORECASE,
)
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/-]+=*")
_URL_CREDENTIAL_RE = re.compile(
    r"(?i)\b[a-z][a-z0-9+.-]{0,31}://[^\s/@:]+:[^\s/@]+@"
)
_URL_CREDENTIAL_CANDIDATE_RE = re.compile(
    r"(?i)\b[a-z][a-z0-9+.-]{0,31}://[^\s]*$"
)


class StreamError(RuntimeError):
    """A stream capture operation cannot safely continue."""


class DuplicateRoleAttemptError(StreamError):
    """A caller tried to create a second observer owner for one role attempt."""


class ExpiredStreamError(StreamError):
    """An expired spool was reclaimed to make room for newer role attempts."""


class InvalidStreamCursorError(StreamError):
    """A cursor is ahead of the event sequence for its selected spool."""


class IncompleteStreamEvidenceError(StreamError):
    """Required local output evidence is missing or needs reconciliation."""


class AttemptCancellationBoundary(Protocol):
    """The owner interface for exact run/attempt/role cancellation requests."""

    def request_cancel(self, *, run_id: str, attempt_id: str,
                       role: RoleName) -> None:
        """Request cancellation for the already-owned run, attempt, and role."""


@dataclass(frozen=True)
class StreamLimits:
    """Memory and framing limits for one role attempt's retained output.

    ``retained_bytes`` bounds UTF-8 bytes held in output event text; the event
    count separately bounds Python object overhead. Each stream buffers at most
    ``max_line_bytes`` for redaction-safe LF framing plus one ``read_bytes``
    chunk. Lines beyond that limit are explicitly dropped and diagnosed.
    """

    frame_bytes: int = 4096
    read_bytes: int = 4096
    max_line_bytes: int = 64 * 1024
    retained_bytes: int = 1024 * 1024
    retained_events: int = 4096
    control_events: int = 128

    def __post_init__(self) -> None:
        """Reject limits that could make framing or retention unbounded."""
        for name, value in (
            ("frame_bytes", self.frame_bytes),
            ("read_bytes", self.read_bytes),
            ("max_line_bytes", self.max_line_bytes),
            ("retained_bytes", self.retained_bytes),
            ("retained_events", self.retained_events),
            ("control_events", self.control_events),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.max_line_bytes < self.frame_bytes:
            raise ValueError("max_line_bytes must be at least frame_bytes")


@dataclass(frozen=True)
class StreamEvent:
    """One bounded, sanitized output frame for a precise role attempt."""

    run_id: str
    attempt_id: str
    role: RoleName
    stream: StreamName
    sequence: int
    text: str
    source_bytes: int
    continued: bool
    line_ended: bool
    redacted: bool

    @property
    def cursor(self) -> int:
        """Return this event's monotonic role-attempt cursor."""
        return self.sequence


@dataclass(frozen=True)
class StreamDiagnostic:
    """A bounded aggregate diagnostic that never includes output contents."""

    code: str
    stream: StreamName | None
    count: int
    affected_bytes: int
    first_sequence: int | None
    last_sequence: int | None


@dataclass(frozen=True)
class ControlEvent:
    """A structured lifecycle event kept outside the output-data spool."""

    run_id: str
    attempt_id: str
    role: RoleName
    sequence: int
    kind: str
    detail: str


@dataclass(frozen=True)
class CursorGap:
    """An inclusive range of output or control cursors no longer retained."""

    first_missing: int
    last_missing: int


@dataclass(frozen=True)
class StreamRead:
    """A bounded cursor response for output data and its separate diagnostics."""

    events: tuple[StreamEvent, ...]
    diagnostics: tuple[StreamDiagnostic, ...]
    next_cursor: int
    gap: CursorGap | None
    expired: bool


@dataclass(frozen=True)
class ControlRead:
    """A bounded cursor response for structured control events only."""

    events: tuple[ControlEvent, ...]
    next_cursor: int
    gap: CursorGap | None


@dataclass(frozen=True)
class StreamStatus:
    """Current capture facts; this is not process-exit qualification."""

    output_complete: bool
    reconciliation_required: bool
    missing_streams: tuple[StreamName, ...]
    silent_streams: tuple[StreamName, ...]
    eof_streams: tuple[StreamName, ...]
    bytes_read: int
    dropped_bytes: int
    late_bytes: int
    truncated_streams: tuple[StreamName, ...]
    expired: bool
    cancellation_requested: bool


@dataclass
class _StreamState:
    """Mutable framing and EOF state for one pipe."""

    attached: bool = False
    eof: bool = False
    truncated: bool = False
    read_error: bool = False
    bytes_read: int = 0
    pending: bytearray | None = None
    discarding_line: bool = False
    discarded_sequence: int | None = None
    suppress_line: bool = False
    suppressing_sensitive_block: bool = False

    def __post_init__(self) -> None:
        """Create a per-stream bounded partial-frame buffer."""
        self.pending = bytearray()


class StreamHub:
    """Own bounded coder/reviewer spools without creating or restarting work.

    A role key can be opened once while its spool or bounded expiry tombstone
    is retained. Reconnection uses :meth:`get_role` and the existing cursor
    spool. At capacity, only expired spools whose readers reached EOF may be
    reclaimed; active or unresolved spools are never evicted.
    """

    def __init__(self, *, limits: StreamLimits | None = None,
                 max_sessions: int = 128) -> None:
        """Create a local in-memory spool with a fixed role-session ceiling."""
        if isinstance(max_sessions, bool) or not isinstance(max_sessions, int):
            raise ValueError("max_sessions must be a positive integer")
        if max_sessions < 1:
            raise ValueError("max_sessions must be a positive integer")
        if limits is not None and not isinstance(limits, StreamLimits):
            raise TypeError("limits must be StreamLimits")
        self._limits = limits if limits is not None else StreamLimits()
        self._max_sessions = max_sessions
        self._lock = threading.RLock()
        self._roles: dict[tuple[str, str, str], RoleOutput] = {}
        self._reclaimed: deque[tuple[str, str, str]] = deque(maxlen=max_sessions)
        self._reclaimed_set: set[tuple[str, str, str]] = set()

    @property
    def limits(self) -> StreamLimits:
        """Return the immutable limits fixed when this hub was created."""
        return self._limits

    @property
    def max_sessions(self) -> int:
        """Return the role-session ceiling fixed when this hub was created."""
        return self._max_sessions

    def open_role(self, run_id: str, attempt_id: str,
                  role: RoleInput) -> "RoleOutput":
        """Create exactly one output spool for this run, attempt, and role."""
        _validate_identity(run_id, "run_id")
        _validate_identity(attempt_id, "attempt_id")
        role = _validate_role(role)
        key = (run_id, attempt_id, role)
        with self._lock:
            if key in self._roles or key in self._reclaimed_set:
                raise DuplicateRoleAttemptError(
                    "Role attempt already exists; reconnect to its existing spool"
                )
            if len(self._roles) >= self.max_sessions:
                expired_key = None
                for candidate, output in self._roles.items():
                    if output._reclaimable:
                        expired_key = candidate
                        break
                if expired_key is None:
                    raise StreamError(
                        "Stream hub is at its bounded role-session limit; "
                        "no expired spool can be reclaimed"
                    )
                del self._roles[expired_key]
                if len(self._reclaimed) == self.max_sessions:
                    oldest = self._reclaimed.popleft()
                    self._reclaimed_set.remove(oldest)
                self._reclaimed.append(expired_key)
                self._reclaimed_set.add(expired_key)
            output = RoleOutput(run_id, attempt_id, role, self.limits)
            self._roles[key] = output
            return output

    def get_role(self, run_id: str, attempt_id: str,
                 role: RoleInput) -> "RoleOutput":
        """Return an existing spool for reconnect without creating a writer."""
        _validate_identity(run_id, "run_id")
        _validate_identity(attempt_id, "attempt_id")
        role = _validate_role(role)
        with self._lock:
            try:
                return self._roles[(run_id, attempt_id, role)]
            except KeyError as exc:
                key = (run_id, attempt_id, role)
                if key in self._reclaimed_set:
                    raise ExpiredStreamError(
                        "Expired stream output was reclaimed from the bounded hub"
                    ) from exc
                raise StreamError("No existing stream spool for this role attempt") from exc


class RoleOutput:
    """Drain and retain bounded output for one coder or reviewer attempt.

    ``start_readers`` begins two daemon reader threads for pipes supplied by an
    existing owner. The reader threads only drain, frame and append to bounded
    memory; observers poll snapshots and never apply pipe backpressure. The
    object does not launch a process or make a complete workflow result.
    """

    def __init__(self, run_id: str, attempt_id: str, role: RoleInput,
                 limits: StreamLimits) -> None:
        """Bind a new output spool to one immutable run, attempt, and role."""
        _validate_identity(run_id, "run_id")
        _validate_identity(attempt_id, "attempt_id")
        role = _validate_role(role)
        if not isinstance(limits, StreamLimits):
            raise TypeError("limits must be StreamLimits")
        self._run_id = run_id
        self._attempt_id = attempt_id
        self._role = role
        self._limits = limits
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._states = {name: _StreamState() for name in _STREAMS}
        self._events: deque[StreamEvent] = deque()
        self._retained_bytes = 0
        self._next_sequence = 0
        self._control: deque[ControlEvent] = deque()
        self._next_control_sequence = 0
        self._diagnostics: dict[tuple[str, StreamName | None], list[int | None]] = {}
        self._readers: dict[StreamName, threading.Thread] = {}
        self._readers_started = False
        self._reader_start_complete = False
        self._reader_start_failed = False
        self._expired = False
        self._reclaimable_at_expiry = False
        self._cancel_requested = False
        self._incomplete = False

    @property
    def run_id(self) -> str:
        """Return this spool's immutable run identifier."""
        return self._run_id

    @property
    def attempt_id(self) -> str:
        """Return this spool's immutable attempt identifier."""
        return self._attempt_id

    @property
    def role(self) -> RoleName:
        """Return this spool's immutable role identifier."""
        return self._role

    @property
    def limits(self) -> StreamLimits:
        """Return the immutable limits fixed when this spool was created."""
        return self._limits

    def start_readers(self, stdout: BinaryIO, stderr: BinaryIO) -> None:
        """Drain both already-open binary pipes concurrently.

        This method accepts pipes but never owns a subprocess. It may be called
        once only; reconnecting clients must use :meth:`read_after` instead.
        The caller owns the pipe objects and must close their write ends so the
        readers can observe EOF.
        """
        if stdout is None or stderr is None:
            raise ValueError("Both stdout and stderr pipes are required")
        if _same_pipe_source(stdout, stderr):
            raise ValueError("stdout and stderr must be separate pipe sources")
        with self._lock:
            if self._readers_started:
                raise StreamError("Readers already started for this role attempt")
            if self._expired:
                raise StreamError("Expired output cannot start new readers")
            self._readers_started = True
            for name in _STREAMS:
                self._states[name].attached = True
            self._append_control_locked("capture_started", "stdout and stderr")
            for name, source in (("stdout", stdout), ("stderr", stderr)):
                reader = threading.Thread(
                    target=self._drain,
                    args=(name, source),
                    name=f"peach-{name}-reader",
                    daemon=True,
                )
                start_failed = False
                try:
                    reader.start()
                except Exception:
                    # Do not expose exception text: a custom thread factory or
                    # runtime error may include sensitive process information.
                    self._reader_start_failed = True
                    self._incomplete = True
                    self._record_diagnostic_locked("reader_start_error", name, 0)
                    self._append_control_locked("reader_start_failed", name)
                    start_failed = True
                if start_failed:
                    raise StreamError(
                        "Could not start both output readers; reconciliation is required"
                    ) from None
                self._readers[name] = reader
            self._reader_start_complete = True

    def wait_for_readers(self, timeout: float | None = None) -> bool:
        """Join capture readers until both pipes reach EOF or timeout expires.

        The return value says only that the local readers exited. Process
        identity, exit status, containment quiescence and workflow reconciliation
        remain responsibilities of the attempt owner.
        """
        if timeout is not None and timeout < 0:
            raise ValueError("timeout must not be negative")
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._lock:
            start_complete = self._reader_start_complete
            readers = tuple(self._readers.values())
        for reader in readers:
            remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
            reader.join(remaining)
        return (
            start_complete
            and len(readers) == len(_STREAMS)
            and all(not reader.is_alive() for reader in readers)
        )

    def accept_chunk(self, stream: StreamName, data: bytes) -> None:
        """Accept a bounded-producer chunk, preserving late/drop diagnostics.

        Adapter-specific sources can use this same framing path in a future
        slice. Calls after EOF are recorded as late output and make the capture
        incomplete; they cannot amend already-retained output silently.
        """
        _validate_stream(stream)
        if not isinstance(data, bytes):
            raise TypeError("stream data must be bytes")
        if not data:
            return
        with self._condition:
            state = self._states[stream]
            state.attached = True
            state.bytes_read += len(data)
            if state.eof:
                self._incomplete = True
                self._record_diagnostic_locked("late_output", stream, len(data))
                self._condition.notify_all()
                return
            if self._expired:
                self._incomplete = True
                self._record_diagnostic_locked("capture_expired", stream, len(data))
                self._condition.notify_all()
                return
            for offset in range(0, len(data), self.limits.read_bytes):
                chunk = data[offset:offset + self.limits.read_bytes]
                self._consume_chunk_locked(stream, state, chunk)
            self._condition.notify_all()

    def finish_stream(self, stream: StreamName, *, truncated: bool = False,
                      read_error: bool = False) -> None:
        """Record EOF or an explicitly incomplete end for one output pipe."""
        _validate_stream(stream)
        with self._condition:
            state = self._states[stream]
            if state.eof:
                self._incomplete = True
                self._record_diagnostic_locked("late_output", stream, 0)
                self._condition.notify_all()
                return
            state.attached = True
            state.eof = True
            state.truncated = truncated
            state.read_error = read_error
            if state.pending:
                pending = bytes(state.pending)
                state.pending.clear()
                if self._expired:
                    self._record_diagnostic_locked(
                        "capture_expired", stream, len(pending)
                    )
                else:
                    self._emit_line_locked(
                        stream, pending, line_ended=False, state=state
                    )
                    self._record_diagnostic_locked("unterminated_frame", stream, 0)
            if state.discarding_line:
                state.discarding_line = False
                state.discarded_sequence = None
            state.suppress_line = False
            if truncated:
                self._incomplete = True
                self._record_diagnostic_locked("output_truncated", stream, 0)
            if read_error:
                self._incomplete = True
                self._record_diagnostic_locked("stream_read_error", stream, 0)
            self._append_control_locked(
                "stream_ended", f"{stream}: {'truncated' if truncated else 'eof'}"
            )
            self._condition.notify_all()

    def read_after(self, cursor: int, *, limit: int | None = None) -> StreamRead:
        """Read retained output after a cursor, explicitly reporting gaps.

        The number of returned frames is capped by this role's retention limit.
        An observer does no subscription work and can disappear between polls;
        a later poll resumes from the same cursor. Polling also flushes safe
        partial frames from live streams. Expired spools return no raw output
        and set ``expired``.
        """
        _validate_cursor(cursor)
        max_events = self.limits.retained_events
        if limit is None:
            limit = max_events
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit, max_events)
        with self._lock:
            if cursor > self._next_sequence:
                raise InvalidStreamCursorError(
                    "Output cursor is ahead of this role-attempt sequence"
                )
            if not self._expired:
                for stream, state in self._states.items():
                    self._flush_pending_partial_locked(stream, state)
            diagnostics = self._diagnostic_snapshot_locked()
            if self._expired:
                gap = _gap_through(cursor, self._next_sequence)
                return StreamRead(
                    (), diagnostics, max(cursor, self._next_sequence), gap, True
                )
            available = [event for event in self._events if event.sequence > cursor]
            events_list: list[StreamEvent] = []
            expected = cursor + 1
            gap = None
            for event in available:
                if event.sequence > expected:
                    gap = CursorGap(expected, event.sequence - 1)
                    break
                events_list.append(event)
                expected = event.sequence + 1
                if len(events_list) >= limit:
                    break
            events = tuple(events_list)
            if (gap is None and len(events_list) < limit
                    and expected <= self._next_sequence):
                gap = CursorGap(expected, self._next_sequence)
            if gap is not None:
                next_cursor = gap.last_missing
            elif events:
                next_cursor = events[-1].sequence
            else:
                next_cursor = cursor
            return StreamRead(events, diagnostics, next_cursor, gap, False)

    def control_after(self, cursor: int, *, limit: int | None = None) -> ControlRead:
        """Read structured control events from their independent cursor space."""
        _validate_cursor(cursor)
        if limit is None:
            limit = self.limits.control_events
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        limit = min(limit, self.limits.control_events)
        with self._lock:
            if cursor > self._next_control_sequence:
                raise InvalidStreamCursorError(
                    "Control cursor is ahead of this role-attempt sequence"
                )
            oldest = (self._control[0].sequence if self._control
                      else self._next_control_sequence + 1)
            gap = _gap(cursor, oldest)
            events = tuple(
                event for event in self._control if event.sequence > cursor
            )[:limit]
            if events:
                next_cursor = events[-1].sequence
            elif gap is not None:
                next_cursor = max(cursor, self._next_control_sequence)
            else:
                next_cursor = cursor
            return ControlRead(events, next_cursor, gap)

    def request_cancel(self, boundary: AttemptCancellationBoundary) -> None:
        """Request cancellation only through the exact attempt ownership API.

        The request is recorded before calling the boundary. A refusal remains
        visible and requires reconciliation. This method never signals a PID,
        process group, pipe, or fallback process; the current production guard
        intentionally refuses the action until qualified containment exists.
        """
        with self._lock:
            if self._cancel_requested:
                raise StreamError("Cancellation was already requested for this attempt")
            self._cancel_requested = True
            self._incomplete = True
            self._append_control_locked("cancel_requested", "attempt owner notified")
        refused = False
        try:
            request = getattr(boundary, "request_cancel", None)
            if not callable(request):
                raise TypeError(
                    "Cancellation requires an attempt ownership boundary"
                )
            request(
                run_id=self.run_id,
                attempt_id=self.attempt_id,
                role=self.role,
            )
        except BaseException:
            # A boundary may raise a non-Exception subclass too. Normalize it
            # so neither its message nor the original exception object escapes.
            with self._lock:
                self._append_control_locked(
                    "cancel_refused", "attempt owner did not authorize cancellation"
                )
            refused = True
        if refused:
            raise StreamError(
                "Attempt owner refused cancellation; reconciliation is required"
            ) from None
        with self._lock:
            self._append_control_locked(
                "cancel_accepted", "attempt owner accepted cancellation request"
            )

    def expire(self) -> None:
        """Erase retained output and make subsequent reads report explicit expiry."""
        with self._lock:
            if self._expired:
                return
            self._reclaimable_at_expiry = (
                not self._reader_start_failed
                and all(
                    state.attached and state.eof
                    and not state.truncated and not state.read_error
                    for state in self._states.values()
                )
            )
            self._expired = True
            self._incomplete = True
            self._events.clear()
            self._retained_bytes = 0
            for name, state in self._states.items():
                if state.pending:
                    self._record_diagnostic_locked(
                        "capture_expired", name, len(state.pending)
                    )
                    state.pending.clear()
            self._record_diagnostic_locked("capture_expired", None, 0)
            self._append_control_locked("output_expired", "retained output erased")
            self._condition.notify_all()

    @property
    def retained_bytes(self) -> int:
        """Return logical UTF-8 bytes currently held in output event text."""
        with self._lock:
            return self._retained_bytes

    @property
    def status(self) -> StreamStatus:
        """Return output completeness and reconciliation facts for this role."""
        with self._lock:
            missing = tuple(
                name for name, state in self._states.items()
                if not state.attached or not state.eof
            )
            eof = tuple(
                name for name, state in self._states.items() if state.eof
            )
            silent = tuple(
                name for name, state in self._states.items()
                if state.eof and state.bytes_read == 0
            )
            truncated = tuple(
                name for name, state in self._states.items() if state.truncated
            )
            dropped_bytes = self._diagnostic_total_locked("output_dropped")
            late_bytes = self._diagnostic_total_locked("late_output")
            output_complete = (
                not missing and not truncated and not self._expired
                and not self._incomplete
            )
            return StreamStatus(
                output_complete=output_complete,
                reconciliation_required=(not output_complete or self._cancel_requested),
                missing_streams=missing,
                silent_streams=silent,
                eof_streams=eof,
                bytes_read=sum(state.bytes_read for state in self._states.values()),
                dropped_bytes=dropped_bytes,
                late_bytes=late_bytes,
                truncated_streams=truncated,
                expired=self._expired,
                cancellation_requested=self._cancel_requested,
            )

    @property
    def _reclaimable(self) -> bool:
        """Return whether expired data came from two cleanly ended readers."""
        with self._lock:
            return self._expired and self._reclaimable_at_expiry

    def require_complete_output(self) -> StreamStatus:
        """Raise while required stdout/stderr capture needs reconciliation.

        Passing this local check only proves complete pipe capture for one role.
        It does not prove process exit, owned-scope quiescence, candidate
        integrity, or product qualification.
        """
        status = self.status
        if not status.output_complete:
            missing = ", ".join(status.missing_streams) or "none"
            raise IncompleteStreamEvidenceError(
                "Role output is incomplete and requires reconciliation "
                f"(missing streams: {missing}; dropped bytes: "
                f"{status.dropped_bytes}; late bytes: {status.late_bytes})"
            )
        return status

    def _drain(self, stream: StreamName, source: BinaryIO) -> None:
        """Read one pipe continuously and turn read failures into evidence."""
        try:
            read_some = getattr(source, "read1", None)
            if not callable(read_some):
                read_some = source.read
        except Exception:
            self.finish_stream(stream, truncated=True, read_error=True)
            return
        while True:
            try:
                chunk = read_some(self.limits.read_bytes)
            except Exception:
                # Pipe wrappers can include untrusted output in their exception
                # text. Record a content-free failure instead of exposing it
                # from a daemon thread's unhandled-exception traceback.
                self.finish_stream(stream, truncated=True, read_error=True)
                return
            if not isinstance(chunk, bytes):
                self.finish_stream(stream, truncated=True, read_error=True)
                return
            if not chunk:
                self.finish_stream(stream)
                return
            self.accept_chunk(stream, chunk)

    def _consume_chunk_locked(self, stream: StreamName, state: _StreamState,
                              chunk: bytes) -> None:
        """Frame complete lines within the redaction-safe configured bound."""
        assert state.pending is not None
        data = bytes(state.pending) + chunk
        state.pending.clear()
        while data:
            if state.suppressing_sensitive_block:
                self._record_diagnostic_locked(
                    "redacted_output", stream, len(data)
                )
                return
            newline = data.find(b"\n")
            if state.discarding_line:
                if newline < 0:
                    self._drop_oversized_line_locked(
                        stream, state, len(data), first=False
                    )
                    return
                self._drop_oversized_line_locked(
                    stream, state, newline + 1, first=False
                )
                state.discarding_line = False
                state.discarded_sequence = None
                data = data[newline + 1:]
                continue
            if state.suppress_line:
                if newline < 0:
                    self._record_diagnostic_locked(
                        "redacted_output", stream, len(data)
                    )
                    return
                self._record_diagnostic_locked(
                    "redacted_output", stream, newline + 1
                )
                state.suppress_line = False
                data = data[newline + 1:]
                continue
            if newline >= 0:
                line = bytes(state.pending) + data[:newline]
                state.pending.clear()
                if len(line) + 1 > self.limits.max_line_bytes:
                    self._drop_oversized_line_locked(
                        stream, state, len(line) + 1, first=True
                    )
                else:
                    self._emit_line_locked(
                        stream, line, line_ended=True, state=state
                    )
                data = data[newline + 1:]
                continue
            if len(state.pending) + len(data) > self.limits.max_line_bytes:
                self._drop_oversized_line_locked(
                    stream, state, len(state.pending) + len(data), first=True
                )
                state.pending.clear()
                state.discarding_line = True
                return
            state.pending.extend(data)
            break

    def _flush_pending_partial_locked(self, stream: StreamName,
                                      state: _StreamState) -> None:
        """Publish a safe, bounded partial frame when an observer polls.

        Retain suffixes that could complete a sensitive field name or known
        token prefix across read boundaries. If a credential marker is found,
        redact the buffered fragment and suppress the rest of that line.
        """
        if (not state.pending or state.eof or state.discarding_line
                or state.suppressing_sensitive_block):
            return
        if state.suppress_line:
            self._record_diagnostic_locked(
                "redacted_output", stream, len(state.pending)
            )
            state.pending.clear()
            return

        raw = bytes(state.pending)
        safe_raw = raw
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.reason == "unexpected end of data" and exc.end == len(raw):
                safe_raw = raw[:exc.start]
        if not safe_raw:
            return

        text = safe_raw.decode("utf-8", errors="surrogateescape")
        redacted_text, redacted = _redact(text)
        if redacted:
            self._emit_line_locked(
                stream, safe_raw, line_ended=False, state=state, continued=True
            )
            remainder = len(state.pending) - len(safe_raw)
            if remainder:
                self._record_diagnostic_locked("redacted_output", stream, remainder)
            state.pending.clear()
            return

        safe_chars = _safe_partial_cut(text)
        if safe_chars <= 0:
            return
        prefix = text[:safe_chars]
        prefix_bytes = len(prefix.encode("utf-8", errors="surrogateescape"))
        if prefix_bytes <= 0:
            return
        self._emit_line_locked(
            stream, safe_raw[:prefix_bytes], line_ended=False,
            state=state, continued=True,
        )
        del state.pending[:prefix_bytes]

    def _emit_line_locked(self, stream: StreamName, line: bytes, *,
                          line_ended: bool, state: _StreamState | None = None,
                          continued: bool = False) -> None:
        """Redact and frame a bounded line or safe partial fragment."""
        if state is not None and state.suppress_line:
            self._record_diagnostic_locked("redacted_output", stream, len(line))
            return
        raw = line
        if line_ended and raw.endswith(b"\r"):
            raw = raw[:-1]
        decoded = raw.decode("utf-8", errors="surrogateescape")
        malformed = any(0xDC80 <= ord(char) <= 0xDCFF for char in decoded)
        projected = _redaction_projection(decoded)
        sensitive_block = (
            _PRIVATE_KEY_BEGIN_RE.search(projected) is not None
            or _TERMINAL_STRING_CONTROL_RE.search(decoded) is not None
            or _ENVIRONMENT_DUMP_RE.search(projected) is not None
        )
        redacted_text, redacted = _redact(decoded)
        source_bytes = len(line) + (1 if line_ended else 0)
        if redacted:
            self._incomplete = True
            self._record_diagnostic_locked("redacted_output", stream, source_bytes)
            if state is not None and not line_ended:
                state.suppress_line = True
        if state is not None and sensitive_block:
            # Do not attempt to parse or display any remaining key material.
            # Suppressing the rest of this stream is conservative and makes
            # the incomplete capture explicit for reconciliation.
            state.suppressing_sensitive_block = True
        if malformed:
            self._record_diagnostic_locked("malformed_utf8", stream, source_bytes)
        visible = _escape_for_terminal(redacted_text)
        parts = _split_display(visible, self.limits.frame_bytes)
        encoded_sizes = [len(part.encode("utf-8")) for part in parts]
        size_total = sum(encoded_sizes)
        remaining_source = source_bytes
        for index, (part, encoded_size) in enumerate(zip(parts, encoded_sizes)):
            is_last = index == len(parts) - 1
            if is_last:
                part_source_bytes = remaining_source
            elif size_total:
                part_source_bytes = min(
                    remaining_source,
                    source_bytes * encoded_size // size_total,
                )
            else:
                part_source_bytes = 0
            remaining_source -= part_source_bytes
            self._next_sequence += 1
            event = StreamEvent(
                run_id=self.run_id,
                attempt_id=self.attempt_id,
                role=self.role,
                stream=stream,
                sequence=self._next_sequence,
                text=part,
                source_bytes=part_source_bytes,
                continued=continued or not is_last,
                line_ended=line_ended and is_last,
                redacted=redacted,
            )
            self._retain_event_locked(event)
        if len(parts) > 1:
            self._record_diagnostic_locked("oversized_frame", stream, source_bytes)

    def _drop_oversized_line_locked(
        self, stream: StreamName, state: _StreamState, affected_bytes: int,
        *, first: bool,
    ) -> None:
        """Record omitted overlong line bytes and reserve a cursor gap."""
        if first:
            self._next_sequence += 1
            state.discarded_sequence = self._next_sequence
            self._incomplete = True
            self._record_diagnostic_locked(
                "output_truncated", stream, affected_bytes,
                sequence=state.discarded_sequence,
            )
        else:
            self._incomplete = True
        self._record_diagnostic_locked(
            "output_dropped", stream, affected_bytes,
            sequence=state.discarded_sequence,
        )

    def _retain_event_locked(self, event: StreamEvent) -> None:
        """Append an event and evict oldest frames under both configured caps."""
        cost = len(event.text.encode("utf-8"))
        if cost > self.limits.retained_bytes:
            self._incomplete = True
            self._record_diagnostic_locked(
                "output_dropped", event.stream, event.source_bytes,
                sequence=event.sequence,
            )
            return
        while self._events and (
            self._retained_bytes + cost > self.limits.retained_bytes
            or len(self._events) >= self.limits.retained_events
        ):
            evicted = self._events.popleft()
            self._retained_bytes -= len(evicted.text.encode("utf-8"))
            self._incomplete = True
            self._record_diagnostic_locked(
                "output_dropped", evicted.stream, evicted.source_bytes,
                sequence=evicted.sequence,
            )
        self._events.append(event)
        self._retained_bytes += cost

    def _append_control_locked(self, kind: str, detail: str) -> None:
        """Append bounded structured metadata outside the output event ring."""
        self._next_control_sequence += 1
        event = ControlEvent(
            self.run_id, self.attempt_id, self.role,
            self._next_control_sequence, kind, detail,
        )
        if len(self._control) >= self.limits.control_events:
            self._control.popleft()
            self._incomplete = True
            self._record_diagnostic_locked("control_events_dropped", None, 0)
        self._control.append(event)

    def _record_diagnostic_locked(
        self, code: str, stream: StreamName | None, affected_bytes: int,
        *, sequence: int | None = None,
    ) -> None:
        """Increment a fixed-key aggregate without retaining untrusted text."""
        key = (code, stream)
        values = self._diagnostics.get(key)
        if values is None:
            values = [0, 0, sequence, sequence]
            self._diagnostics[key] = values
        values[0] = int(values[0] or 0) + 1
        values[1] = int(values[1] or 0) + max(0, affected_bytes)
        if sequence is not None:
            values[2] = sequence if values[2] is None else min(int(values[2]), sequence)
            values[3] = sequence if values[3] is None else max(int(values[3]), sequence)

    def _diagnostic_snapshot_locked(self) -> tuple[StreamDiagnostic, ...]:
        """Return diagnostics in a stable order without exposing raw contents."""
        return tuple(
            StreamDiagnostic(
                code=code,
                stream=stream,
                count=int(values[0] or 0),
                affected_bytes=int(values[1] or 0),
                first_sequence=(None if values[2] is None else int(values[2])),
                last_sequence=(None if values[3] is None else int(values[3])),
            )
            for (code, stream), values in sorted(
                self._diagnostics.items(),
                key=lambda item: (item[0][0], item[0][1] or ""),
            )
        )

    def _diagnostic_total_locked(self, code: str) -> int:
        """Return total affected bytes for one diagnostic code."""
        return sum(
            int(values[1] or 0)
            for (diagnostic_code, _), values in self._diagnostics.items()
            if diagnostic_code == code
        )


def _validate_identity(value: str, field: str) -> None:
    """Require a small, display-safe stable identifier."""
    if (not isinstance(value, str) or not value or len(value) > 256
            or any(not char.isprintable() for char in value)):
        raise ValueError(f"{field} must be a nonempty display-safe identifier")


def _same_pipe_source(first: BinaryIO, second: BinaryIO) -> bool:
    """Detect identical reader objects or descriptors for the two channels."""
    if first is second:
        return True
    first_fileno = getattr(first, "fileno", None)
    second_fileno = getattr(second, "fileno", None)
    if not callable(first_fileno) or not callable(second_fileno):
        return False
    try:
        first_stat = os.fstat(first_fileno())
        second_stat = os.fstat(second_fileno())
    except (OSError, TypeError, ValueError):
        return False
    return (
        stat.S_ISFIFO(first_stat.st_mode)
        and stat.S_ISFIFO(second_stat.st_mode)
        and (first_stat.st_dev, first_stat.st_ino)
        == (second_stat.st_dev, second_stat.st_ino)
    )


def _validate_role(role: str) -> RoleName:
    """Normalize a role alias to the shared coder/reviewer vocabulary."""
    return normalize_role(role)


def _validate_stream(stream: str) -> None:
    """Accept only named stdout and stderr channels."""
    if not isinstance(stream, str) or stream not in _STREAMS:
        raise ValueError("stream must be 'stdout' or 'stderr'")


def _validate_cursor(cursor: int) -> None:
    """Reject invalid cursor values, including booleans masquerading as ints."""
    if isinstance(cursor, bool) or not isinstance(cursor, int) or cursor < 0:
        raise ValueError("cursor must be a nonnegative integer")


def _gap(cursor: int, oldest_available: int) -> CursorGap | None:
    """Return a missing inclusive range when older events were evicted."""
    if cursor < oldest_available - 1:
        return CursorGap(cursor + 1, oldest_available - 1)
    return None


def _gap_through(cursor: int, last_missing: int) -> CursorGap | None:
    """Return a missing inclusive range through the last assigned cursor."""
    if cursor < last_missing:
        return CursorGap(cursor + 1, last_missing)
    return None


def _redact(text: str) -> tuple[str, bool]:
    """Redact common credential forms and environment-style assignment lines."""
    if _TERMINAL_STRING_CONTROL_RE.search(text):
        return "[terminal control payload redacted]", True
    projected = _redaction_projection(text)
    if _PRIVATE_KEY_BEGIN_RE.search(projected):
        return "[private key material redacted]", True
    if _ENVIRONMENT_DUMP_RE.search(projected):
        return "[environment dump redacted]", True
    if _URL_CREDENTIAL_RE.search(projected):
        return "[credential-bearing output redacted]", True
    if _ENV_ASSIGNMENT_RE.match(projected):
        return "[environment assignment redacted]", True
    if _SECRET_FIELD_PREFIX_RE.search(projected):
        return "[credential-bearing output redacted]", True
    if _BEARER_RE.search(projected):
        return "[bearer credential redacted]", True
    if _TOKEN_RE.search(projected) and projected != text:
        return "[credential-bearing output redacted]", True
    redacted = text
    redacted = _TOKEN_RE.sub("[redacted-token]", redacted)
    return redacted, redacted != text


def _redaction_projection(text: str) -> str:
    """Remove terminal controls before scanning for credential patterns."""
    projected: list[str] = []
    incomplete_csi = _INCOMPLETE_CSI_SUFFIX_RE.search(text)
    incomplete_terminal_prefix = _TRAILING_TERMINAL_PREFIX_RE.search(text)
    suffix_starts = [
        match.start()
        for match in (incomplete_csi, incomplete_terminal_prefix)
        if match is not None
    ]
    scan_text = text[:min(suffix_starts)] if suffix_starts else text
    index = 0
    while index < len(scan_text):
        escape = _ANSI_ESCAPE_RE.match(scan_text, index)
        if escape is not None:
            index = escape.end()
            continue
        char = scan_text[index]
        if char.isprintable():
            projected.append(char)
        index += 1
    return "".join(projected)


def _safe_partial_cut(text: str) -> int:
    """Return a prefix length that leaves possible credential markers buffered."""
    incomplete_csi = _INCOMPLETE_CSI_SUFFIX_RE.search(text)
    incomplete_terminal_prefix = _TRAILING_TERMINAL_PREFIX_RE.search(text)
    suffix_starts = [
        match.start()
        for match in (incomplete_csi, incomplete_terminal_prefix)
        if match is not None
    ]
    scan_text = text[:min(suffix_starts)] if suffix_starts else text
    projected: list[str] = []
    source_ends: list[int] = []
    index = 0
    while index < len(scan_text):
        escape = _ANSI_ESCAPE_RE.match(scan_text, index)
        if escape is not None:
            index = escape.end()
            continue
        char = scan_text[index]
        if char.isprintable():
            projected.append(char)
            source_ends.append(index + 1)
        index += 1
    normalized = "".join(projected)
    if not normalized:
        return len(scan_text)
    if _ENV_ASSIGNMENT_CANDIDATE_RE.fullmatch(normalized):
        return 0
    lower = normalized.casefold()
    cut = len(normalized)
    for label in _SENSITIVE_LABELS:
        marker = label.casefold()
        for suffix_size in range(1, min(len(marker), len(lower)) + 1):
            if lower.endswith(marker[:suffix_size]):
                cut = min(cut, len(normalized) - suffix_size)
    possible_field = _SENSITIVE_LABEL_SUFFIX_RE.search(normalized)
    if possible_field is not None:
        cut = min(cut, possible_field.start())
    for marker in _TOKEN_PREFIXES:
        for suffix_size in range(1, min(len(marker), len(lower)) + 1):
            if lower.endswith(marker[:suffix_size]):
                cut = min(cut, len(normalized) - suffix_size)
    for marker in _PRIVATE_KEY_BEGIN_MARKERS:
        lower_marker = marker.casefold()
        for suffix_size in range(1, min(len(lower_marker), len(lower)) + 1):
            if lower.endswith(lower_marker[:suffix_size]):
                cut = min(cut, len(normalized) - suffix_size)
    token_fragment = _TOKEN_FRAGMENT_RE.search(normalized)
    if token_fragment is not None:
        cut = min(cut, token_fragment.start())
    url_candidate = _URL_CREDENTIAL_CANDIDATE_RE.search(normalized)
    if url_candidate is not None:
        cut = min(cut, url_candidate.start())
    if cut >= len(normalized):
        return len(scan_text)
    if cut <= 0:
        return 0
    return source_ends[cut - 1]


def _escape_for_terminal(text: str) -> str:
    """Make control and undecodable bytes visible instead of executable."""
    pieces: list[str] = []
    for char in text:
        codepoint = ord(char)
        if 0xDC80 <= codepoint <= 0xDCFF:
            pieces.append(f"\\x{codepoint - 0xDC00:02x}")
        elif char.isprintable():
            pieces.append(char)
        elif codepoint <= 0xFF:
            pieces.append(f"\\x{codepoint:02x}")
        else:
            pieces.append(f"\\u{codepoint:04x}")
    return "".join(pieces)


def _split_display(text: str, max_bytes: int) -> list[str]:
    """Split escaped text without exceeding a UTF-8 frame cap."""
    if not text:
        return [""]
    parts: list[str] = []
    current: list[str] = []
    current_bytes = 0
    for char in text:
        encoded_size = len(char.encode("utf-8"))
        if encoded_size > max_bytes:
            char = f"\\u{ord(char):04x}"
            for escaped_char in char:
                if current and current_bytes >= max_bytes:
                    parts.append("".join(current))
                    current = []
                    current_bytes = 0
                current.append(escaped_char)
                current_bytes += 1
            continue
        if current and current_bytes + encoded_size > max_bytes:
            parts.append("".join(current))
            current = []
            current_bytes = 0
        current.append(char)
        current_bytes += encoded_size
    if current:
        parts.append("".join(current))
    return parts
