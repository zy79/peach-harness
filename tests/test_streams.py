"""Local pipe tests for bounded, role-separated output observation.

These tests qualify only the in-process stream framing and cursor component.
They do not qualify a production launcher, adapter, cgroup, host probe, or
process cancellation path.
"""

from __future__ import annotations

import fcntl
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from typing import BinaryIO
from unittest.mock import patch

from peach.launch_guard import LaunchGuard
from peach.streams import (
    DuplicateRoleAttemptError,
    ExpiredStreamError,
    IncompleteStreamEvidenceError,
    InvalidStreamCursorError,
    RoleOutput,
    StreamHub,
    StreamError,
    StreamLimits,
)
from peach.supervisor import LaunchIntent, LaunchRegistry, OwnershipError


class StreamTests(unittest.TestCase):
    """Exercise local pipe capture and deterministic ownership fixtures."""

    def setUp(self) -> None:
        self.hub = StreamHub()

    def make_pipes(self) -> tuple[BinaryIO, int, BinaryIO, int]:
        """Return unbuffered binary read ends and write descriptors."""
        stdout_read, stdout_write = os.pipe()
        stderr_read, stderr_write = os.pipe()
        return (
            os.fdopen(stdout_read, "rb", buffering=0),
            stdout_write,
            os.fdopen(stderr_read, "rb", buffering=0),
            stderr_write,
        )

    @staticmethod
    def write_all(descriptor: int, chunks: list[bytes]) -> None:
        """Write fixture chunks to a real local pipe, then close its writer."""
        try:
            for chunk in chunks:
                offset = 0
                while offset < len(chunk):
                    offset += os.write(descriptor, chunk[offset:])
        finally:
            os.close(descriptor)

    def run_pipe_output(
        self,
        output: RoleOutput,
        stdout_chunks: list[bytes],
        stderr_chunks: list[bytes],
    ) -> None:
        """Drain two real pipes while independent fixtures write to them."""
        stdout, stdout_write, stderr, stderr_write = self.make_pipes()
        output.start_readers(stdout, stderr)
        stdout_writer = threading.Thread(
            target=self.write_all, args=(stdout_write, stdout_chunks)
        )
        stderr_writer = threading.Thread(
            target=self.write_all, args=(stderr_write, stderr_chunks)
        )
        stdout_writer.start()
        stderr_writer.start()
        stdout_writer.join(5)
        stderr_writer.join(5)
        self.assertFalse(stdout_writer.is_alive(), "stdout fixture blocked on pipe")
        self.assertFalse(stderr_writer.is_alive(), "stderr fixture blocked on pipe")
        self.assertTrue(output.wait_for_readers(5), "pipe readers did not reach EOF")
        stdout.close()
        stderr.close()

    def test_split_stdout_stderr_and_role_identity_remain_separate(self) -> None:
        coding = self.hub.open_role("run-1", "attempt-code", "coding")
        review = self.hub.open_role("run-1", "attempt-review", "review")
        self.run_pipe_output(
            coding,
            [b"cod", b"er\nsecond\n"],
            [b"warn", b"ing\n"],
        )
        self.run_pipe_output(review, [b"PASS\n"], [])

        coding_read = coding.read_after(0)
        by_stream = {
            stream: [event.text for event in coding_read.events if event.stream == stream]
            for stream in ("stdout", "stderr")
        }
        self.assertEqual(
            by_stream,
            {"stdout": ["coder", "second"], "stderr": ["warning"]},
        )
        self.assertTrue(all(event.run_id == "run-1" for event in coding_read.events))
        self.assertTrue(
            all(event.attempt_id == "attempt-code" for event in coding_read.events)
        )
        self.assertTrue(all(event.role == "coder" for event in coding_read.events))
        review_read = review.read_after(0)
        self.assertEqual([event.text for event in review_read.events], ["PASS"])
        self.assertEqual(review_read.events[0].role, "reviewer")
        self.assertEqual(review_read.events[0].attempt_id, "attempt-review")
        self.assertTrue(coding.require_complete_output().output_complete)
        self.assertTrue(review.require_complete_output().output_complete)

    def test_reader_start_rejects_one_source_for_both_channels(self) -> None:
        output = self.hub.open_role("run", "aliased-pipes", "coding")
        shared_pipe = io.BytesIO(b"ambiguous\n")
        with self.assertRaisesRegex(ValueError, "separate pipe sources"):
            output.start_readers(shared_pipe, shared_pipe)
        self.assertEqual(output.status.missing_streams, ("stdout", "stderr"))

    def test_role_aliases_share_the_persisted_coder_reviewer_vocabulary(self) -> None:
        coding = self.hub.open_role("run", "aliases", "coding")
        self.assertEqual(coding.role, "coder")
        self.assertIs(self.hub.get_role("run", "aliases", "coder"), coding)
        with self.assertRaises(DuplicateRoleAttemptError):
            self.hub.open_role("run", "aliases", "coder")

        review = self.hub.open_role("run", "review-alias", "review")
        self.assertEqual(review.role, "reviewer")
        self.assertIs(
            self.hub.get_role("run", "review-alias", "reviewer"), review
        )

    def test_wait_for_readers_never_succeeds_before_both_readers_start(self) -> None:
        output = self.hub.open_role("run", "not-started", "coding")
        self.assertFalse(output.wait_for_readers(timeout=0))
        self.assertFalse(output.status.output_complete)

    def test_first_reader_start_failure_stays_incomplete_after_manual_eof(self) -> None:
        output = self.hub.open_role("run", "first-start-failure", "coding")
        stdout, stdout_write, stderr, stderr_write = self.make_pipes()

        def fail_start(_thread: threading.Thread) -> None:
            raise RuntimeError("credential=thread-start-secret")

        try:
            with patch.object(threading.Thread, "start", fail_start):
                with self.assertRaisesRegex(StreamError, "Could not start") as caught:
                    output.start_readers(stdout, stderr)
            self.assertNotIn("thread-start-secret", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)
            os.close(stdout_write)
            os.close(stderr_write)
            output.finish_stream("stdout")
            output.finish_stream("stderr")

            self.assertFalse(output.wait_for_readers(timeout=0))
            self.assertFalse(output.status.output_complete)
            self.assertTrue(output.status.reconciliation_required)
            self.assertTrue(
                any(item.code == "reader_start_error"
                    for item in output.read_after(0).diagnostics)
            )
            self.assertIn(
                "reader_start_failed",
                [event.kind for event in output.control_after(0).events],
            )
            with self.assertRaises(IncompleteStreamEvidenceError):
                output.require_complete_output()
        finally:
            for descriptor in (stdout_write, stderr_write):
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            stdout.close()
            stderr.close()

    def test_second_reader_start_failure_joins_started_reader_but_stays_incomplete(
        self,
    ) -> None:
        output = self.hub.open_role("run", "second-start-failure", "coding")
        stdout, stdout_write, stderr, stderr_write = self.make_pipes()
        real_start = threading.Thread.start
        start_count = 0

        def start_first_then_fail_second(thread: threading.Thread) -> None:
            nonlocal start_count
            start_count += 1
            if start_count == 2:
                raise RuntimeError("credential=second-thread-secret")
            real_start(thread)

        try:
            with patch.object(threading.Thread, "start", start_first_then_fail_second):
                with self.assertRaisesRegex(StreamError, "Could not start") as caught:
                    output.start_readers(stdout, stderr)
            self.assertNotIn("second-thread-secret", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)
            os.close(stdout_write)
            os.close(stderr_write)

            self.assertFalse(output.wait_for_readers(timeout=2))
            output.finish_stream("stderr")
            self.assertFalse(output.status.output_complete)
            self.assertTrue(output.status.reconciliation_required)
            self.assertTrue(
                any(item.code == "reader_start_error"
                    for item in output.read_after(0).diagnostics)
            )
            with self.assertRaises(IncompleteStreamEvidenceError):
                output.require_complete_output()
        finally:
            for descriptor in (stdout_write, stderr_write):
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            output.wait_for_readers(timeout=2)
            stdout.close()
            stderr.close()

    def test_framing_survives_read_boundaries_and_splits_long_lines(self) -> None:
        hub = StreamHub(limits=StreamLimits(frame_bytes=4, read_bytes=2))
        output = hub.open_role("run", "long-line", "coding")
        self.run_pipe_output(output, [b"ab", b"cd", b"ef", b"gh", b"\n"], [])

        events = output.read_after(0).events
        self.assertEqual([event.text for event in events], ["abcd", "efgh"])
        self.assertTrue(events[0].continued)
        self.assertFalse(events[1].continued)
        self.assertTrue(events[1].line_ended)
        self.assertEqual("".join(event.text for event in events), "abcdefgh")
        self.assertEqual(output.status.dropped_bytes, 0)
        diagnostics = {item.code: item for item in output.read_after(0).diagnostics}
        self.assertGreater(diagnostics["oversized_frame"].count, 0)
        self.assertTrue(output.status.output_complete)

    def test_credential_redaction_happens_before_frame_splitting(self) -> None:
        hub = StreamHub(limits=StreamLimits(frame_bytes=4, read_bytes=3))
        output = hub.open_role("run", "secret-line", "review")
        self.run_pipe_output(
            output,
            [b"prefix credential=super-secret suffix\n"],
            [],
        )

        rendered = "".join(event.text for event in output.read_after(0).events)
        self.assertIn("credential-bearing output redacted", rendered)
        self.assertNotIn("super-secret", rendered)
        self.assertTrue(output.status.reconciliation_required)

    def test_generic_tokens_and_exported_credentials_are_redacted(self) -> None:
        output = self.hub.open_role("run", "generic-secret", "review")
        self.run_pipe_output(
            output,
            [
                b"token=plaincredential\n",
                b"command --token cli-secret\n",
                b"export API_KEY=another-secret\n",
                b"  refresh_token=third-secret\n",
                b"export ACCESS_KEY = fourth-secret\n",
                b'{"AWS_SECRET_ACCESS_KEY":"json-aws-secret"}\n',
                b"\x1b[31mAWS_SECRET_ACCESS_KEY\x1b[0m=ansi-aws-secret\n",
                b"AKIA1234567890ABCDEF\n",
                b"glpat-provider-secret\n",
                b"sk_live_provider_secret\n",
                b"npm_provider_secret\n",
                b"eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signature-secret\n",
            ],
            [],
        )

        rendered = "\n".join(event.text for event in output.read_after(0).events)
        self.assertNotIn("plaincredential", rendered)
        self.assertNotIn("cli-secret", rendered)
        self.assertNotIn("another-secret", rendered)
        self.assertNotIn("third-secret", rendered)
        self.assertNotIn("json-aws-secret", rendered)
        self.assertNotIn("ansi-aws-secret", rendered)
        self.assertNotIn("AKIA1234567890ABCDEF", rendered)
        self.assertNotIn("glpat-provider-secret", rendered)
        self.assertNotIn("sk_live_provider_secret", rendered)
        self.assertNotIn("npm_provider_secret", rendered)
        self.assertNotIn("signature-secret", rendered)
        self.assertGreaterEqual(
            sum(item.count for item in output.read_after(0).diagnostics
                if item.code == "redacted_output"),
            10,
        )

    def test_url_credentials_split_across_observer_polls_are_redacted(self) -> None:
        output = self.hub.open_role("run", "url-secret", "review")
        output.accept_chunk("stdout", b"endpoint https://user:")
        prefix = output.read_after(0)
        self.assertEqual([event.text for event in prefix.events], ["endpoint "])

        output.accept_chunk("stdout", b"url-password@host/path\n")
        secret = output.read_after(prefix.next_cursor)
        rendered = "".join(event.text for event in secret.events)
        self.assertIn("credential-bearing output redacted", rendered)
        self.assertNotIn("url-password", rendered)
        output.finish_stream("stdout")
        output.finish_stream("stderr")

    def test_split_sensitive_labels_with_space_and_bearer_are_redacted(self) -> None:
        output = self.hub.open_role("run", "split-sensitive", "review")
        output.accept_chunk("stdout", b"status token ")
        prefix = output.read_after(0)
        self.assertEqual([event.text for event in prefix.events], ["status "])

        output.accept_chunk("stdout", b"=field-secret\n")
        field_read = output.read_after(prefix.next_cursor)
        field_text = "".join(event.text for event in field_read.events)
        self.assertIn("redacted", field_text)
        self.assertNotIn("field-secret", field_text)

        output.accept_chunk("stdout", b"progress to\x1b[31m")
        ansi_prefix = output.read_after(field_read.next_cursor)
        self.assertEqual([event.text for event in ansi_prefix.events], ["progress "])
        output.accept_chunk("stdout", b"ken=ansi-split-secret\n")
        ansi_read = output.read_after(ansi_prefix.next_cursor)
        ansi_text = "".join(event.text for event in ansi_read.events)
        self.assertIn("redacted", ansi_text)
        self.assertNotIn("ansi-split-secret", ansi_text)

        output.accept_chunk("stdout", b"buffered to\x1b[31")
        incomplete_csi = output.read_after(ansi_read.next_cursor)
        self.assertEqual(
            [event.text for event in incomplete_csi.events], ["buffered "]
        )
        output.accept_chunk("stdout", b"mken=incomplete-csi-secret\n")
        csi_read = output.read_after(incomplete_csi.next_cursor)
        csi_text = "".join(event.text for event in csi_read.events)
        self.assertIn("redacted", csi_text)
        self.assertNotIn("incomplete-csi-secret", csi_text)

        output.accept_chunk("stdout", b"Bearer ")
        bearer_prefix = output.read_after(csi_read.next_cursor)
        self.assertIn(
            "redacted", "".join(event.text for event in bearer_prefix.events)
        )
        output.accept_chunk("stdout", b"opaque-bearer-secret\n")
        bearer_read = output.read_after(bearer_prefix.next_cursor)
        bearer_text = "".join(event.text for event in bearer_read.events)
        self.assertNotIn("opaque-bearer-secret", bearer_text)
        output.finish_stream("stdout")
        output.finish_stream("stderr")

    def test_split_private_key_header_suppresses_remaining_stream(self) -> None:
        output = self.hub.open_role("run", "private-key", "review")
        output.accept_chunk(
            "stdout", b"before key block\n-----BEGIN OPENSSH PRIVATE "
        )
        prefix = output.read_after(0)
        self.assertEqual([event.text for event in prefix.events], ["before key block"])

        output.accept_chunk(
            "stdout",
            b"KEY-----\nPRIVATE-MATERIAL-SECRET\n"
            b"-----END OPENSSH PRIVATE KEY-----\nafter key block\n",
        )
        key_read = output.read_after(prefix.next_cursor)
        rendered = "".join(event.text for event in key_read.events)
        self.assertIn("private key material redacted", rendered)
        self.assertNotIn("PRIVATE-MATERIAL-SECRET", rendered)
        self.assertNotIn("after key block", rendered)
        output.finish_stream("stdout")
        output.finish_stream("stderr")
        self.assertTrue(output.status.reconciliation_required)

    def test_osc_terminal_payload_is_redacted_and_suppresses_stream(self) -> None:
        output = self.hub.open_role("run", "osc-payload", "review")
        output.accept_chunk(
            "stdout",
            b"link \x1b]8;;https://example.invalid/?token=osc-secret\x07"
            b"click\x1b]8;;\x07\n",
        )
        output.accept_chunk("stdout", b"later output\n")
        output.finish_stream("stdout")
        output.finish_stream("stderr")

        rendered = "".join(event.text for event in output.read_after(0).events)
        self.assertIn("terminal control payload redacted", rendered)
        self.assertNotIn("osc-secret", rendered)
        self.assertNotIn("later output", rendered)
        self.assertTrue(output.status.reconciliation_required)

    def test_split_terminal_escape_prefix_is_held_until_control_is_classified(self) -> None:
        output = self.hub.open_role("run", "split-osc", "review")
        output.accept_chunk("stdout", b"before context.\x1b")
        prefix = output.read_after(0)
        self.assertEqual(
            [event.text for event in prefix.events], ["before context."]
        )

        output.accept_chunk(
            "stdout",
            b"]8;;https://example.invalid/?token=split-osc-secret\x07click\n",
        )
        output.accept_chunk("stdout", b"later output\n")
        output.finish_stream("stdout")
        output.finish_stream("stderr")

        rendered = "".join(
            event.text for event in output.read_after(prefix.next_cursor).events
        )
        self.assertIn("terminal control payload redacted", rendered)
        self.assertNotIn("split-osc-secret", rendered)
        self.assertNotIn("later output", rendered)
        self.assertTrue(output.status.reconciliation_required)

    def test_multiline_environment_dump_is_redacted_and_suppressed(self) -> None:
        output = self.hub.open_role("run", "environment-dump", "coding")
        output.accept_chunk(
            "stdout",
            b'{"environment": {\n  "API_TOKEN": "environment-secret"\n}}\n',
        )
        output.accept_chunk("stdout", b"later output\n")
        output.finish_stream("stdout")
        output.finish_stream("stderr")

        rendered = "".join(event.text for event in output.read_after(0).events)
        self.assertIn("environment dump redacted", rendered)
        self.assertNotIn("environment-secret", rendered)
        self.assertNotIn("API_TOKEN", rendered)
        self.assertNotIn("later output", rendered)
        self.assertTrue(output.status.reconciliation_required)

    def test_environment_dump_header_suppresses_following_variables(self) -> None:
        output = self.hub.open_role("run", "environment-header", "coding")
        output.accept_chunk(
            "stdout",
            b"Environment variables:\nPATH=/private/bin\n"
            b"DEPLOY_KEY=header-secret\n",
        )
        output.finish_stream("stdout")
        output.finish_stream("stderr")

        rendered = "".join(event.text for event in output.read_after(0).events)
        self.assertIn("environment dump redacted", rendered)
        self.assertNotIn("/private/bin", rendered)
        self.assertNotIn("header-secret", rendered)
        self.assertTrue(output.status.reconciliation_required)

    def test_buffered_pipe_reader_emits_small_write_before_eof(self) -> None:
        output = self.hub.open_role("run", "buffered-live", "coding")
        stdout_read, stdout_write = os.pipe()
        stderr_read, stderr_write = os.pipe()
        stdout = io.BufferedReader(
            os.fdopen(stdout_read, "rb", buffering=0), buffer_size=8192
        )
        stderr = io.BufferedReader(
            os.fdopen(stderr_read, "rb", buffering=0), buffer_size=8192
        )
        output.start_readers(stdout, stderr)
        release_writer = threading.Event()
        write_finished = threading.Event()

        def write_small_live_fragment() -> None:
            try:
                os.write(stdout_write, b"progress\n")
                release_writer.wait(2)
            finally:
                os.close(stdout_write)
                write_finished.set()

        writer = threading.Thread(target=write_small_live_fragment)
        writer.start()
        os.close(stderr_write)
        try:
            self.assertFalse(write_finished.wait(0.1))
            deadline = time.monotonic() + 1
            observed = ()
            while time.monotonic() < deadline and not observed:
                observed = output.read_after(0).events
                if not observed:
                    time.sleep(0.005)
        finally:
            release_writer.set()
            writer.join(3)
            self.assertTrue(output.wait_for_readers(3))
            stdout.close()
            stderr.close()

        self.assertEqual([event.text for event in observed], ["progress"])
        self.assertTrue(write_finished.is_set())

    def test_reader_errors_are_content_free_incomplete_evidence(self) -> None:
        class FailingPipe:
            """Return an exception that includes a secret-like message."""

            def read1(self, size: int) -> bytes:
                del size
                raise OSError("credential=reader-error-secret")

        output = self.hub.open_role("run", "read-error", "coding")
        output.start_readers(FailingPipe(), io.BytesIO(b"stderr\n"))
        self.assertTrue(output.wait_for_readers(2))

        status = output.status
        self.assertIn("stdout", status.truncated_streams)
        self.assertFalse(status.output_complete)
        diagnostics = output.read_after(0).diagnostics
        self.assertTrue(any(item.code == "stream_read_error" for item in diagnostics))
        self.assertNotIn("reader-error-secret", repr(diagnostics))

    def test_live_poll_flushes_safe_partial_and_withholds_split_credential_key(self) -> None:
        output = self.hub.open_role("run", "partial-live", "coding")
        output.accept_chunk("stdout", b"progress 50%")
        progress = output.read_after(0)
        self.assertEqual([event.text for event in progress.events], ["progress 50%"])
        self.assertTrue(progress.events[0].continued)
        self.assertFalse(progress.events[0].line_ended)

        output.accept_chunk("stdout", b" token")
        held = output.read_after(progress.next_cursor)
        self.assertNotIn("token", "".join(event.text for event in held.events))
        output.accept_chunk("stdout", b"=split-secret")
        secret = output.read_after(held.next_cursor)
        rendered_secret = "".join(event.text for event in secret.events)
        self.assertIn("redacted", rendered_secret)
        self.assertNotIn("split-secret", rendered_secret)

        output.accept_chunk("stdout", b"-tail\nnext\n")
        safe_line = output.read_after(secret.next_cursor)
        self.assertEqual([event.text for event in safe_line.events], ["next"])

        output.accept_chunk("stdout", b"notice ghp")
        provider_prefix = output.read_after(safe_line.next_cursor)
        self.assertNotIn("ghp", "".join(event.text for event in provider_prefix.events))
        output.accept_chunk("stdout", b"_abcdefghijklmnop\n")
        provider_secret = output.read_after(provider_prefix.next_cursor)
        self.assertIn("redacted-token", "".join(
            event.text for event in provider_secret.events
        ))
        self.assertNotIn("ghp_abcdefghijklmnop", "".join(
            event.text for event in provider_secret.events
        ))
        output.finish_stream("stdout")
        output.finish_stream("stderr")
        self.assertTrue(output.status.reconciliation_required)

    def test_overlong_line_is_bounded_dropped_and_leaves_cursor_gap(self) -> None:
        limits = StreamLimits(
            frame_bytes=4,
            read_bytes=4,
            max_line_bytes=8,
            retained_bytes=128,
            retained_events=16,
        )
        output = StreamHub(limits=limits).open_role("run", "overlong", "coding")
        output.accept_chunk("stdout", b"0123456789\nok\n")
        output.finish_stream("stdout")
        output.finish_stream("stderr")

        first_read = output.read_after(0)
        self.assertEqual(first_read.events, ())
        self.assertEqual((first_read.gap.first_missing, first_read.gap.last_missing), (1, 1))
        self.assertEqual(first_read.next_cursor, 1)
        resumed = output.read_after(first_read.next_cursor)
        self.assertEqual([event.text for event in resumed.events], ["ok"])
        self.assertGreater(output.status.dropped_bytes, 0)
        self.assertTrue(any(item.code == "output_truncated" for item in first_read.diagnostics))
        self.assertTrue(output.status.reconciliation_required)

    def test_cursor_advances_past_gap_after_returned_events(self) -> None:
        limits = StreamLimits(
            frame_bytes=4,
            read_bytes=4,
            max_line_bytes=8,
            retained_bytes=128,
            retained_events=16,
        )
        output = StreamHub(limits=limits).open_role("run", "middle-gap", "coding")
        self.run_pipe_output(output, [b"first\n0123456789\nlater\n"], [])

        first_read = output.read_after(0)
        self.assertEqual([event.text for event in first_read.events], ["firs", "t"])
        self.assertEqual(
            (first_read.gap.first_missing, first_read.gap.last_missing), (3, 3)
        )
        self.assertEqual(first_read.next_cursor, 3)

        resumed = output.read_after(first_read.next_cursor)
        self.assertEqual([event.text for event in resumed.events], ["late", "r"])
        self.assertIsNone(resumed.gap)

    def test_pipe_backpressure_does_not_depend_on_observer_reads(self) -> None:
        limits = StreamLimits(
            frame_bytes=64,
            read_bytes=128,
            retained_bytes=256,
            retained_events=32,
        )
        output = StreamHub(limits=limits).open_role("run", "flood", "coding")
        stdout, stdout_write, stderr, stderr_write = self.make_pipes()
        for source in (stdout, stderr):
            try:
                fcntl.fcntl(source.fileno(), fcntl.F_SETPIPE_SZ, 4096)
            except OSError:
                pass
        pipe_capacity = max(
            fcntl.fcntl(stdout.fileno(), fcntl.F_GETPIPE_SZ),
            fcntl.fcntl(stderr.fileno(), fcntl.F_GETPIPE_SZ),
        )
        payload = b"x\n" * (pipe_capacity // 2 + 1)
        output.start_readers(stdout, stderr)
        stdout_writer = threading.Thread(
            target=self.write_all, args=(stdout_write, [payload])
        )
        stderr_writer = threading.Thread(
            target=self.write_all, args=(stderr_write, [payload])
        )
        stdout_writer.start()
        stderr_writer.start()
        stdout_writer.join(5)
        stderr_writer.join(5)
        self.assertFalse(stdout_writer.is_alive(), "stdout writer blocked on pipe")
        self.assertFalse(stderr_writer.is_alive(), "stderr writer blocked on pipe")
        self.assertTrue(output.wait_for_readers(5), "pipe readers did not reach EOF")
        stdout.close()
        stderr.close()

        self.assertLessEqual(output.retained_bytes, limits.retained_bytes)
        self.assertLessEqual(len(output.read_after(0).events), limits.retained_events)
        self.assertEqual(output.status.bytes_read, len(payload) * 2)
        self.assertGreater(output.status.dropped_bytes, 0)
        self.assertFalse(output.status.output_complete)
        self.assertTrue(output.status.reconciliation_required)
        read = output.read_after(0)
        self.assertIsNotNone(read.gap)
        self.assertTrue(any(item.code == "output_dropped" for item in read.diagnostics))
        with self.assertRaises(IncompleteStreamEvidenceError):
            output.require_complete_output()

    def test_invalid_utf8_controls_environment_values_and_secrets_are_safe(self) -> None:
        output = self.hub.open_role("run", "sanitized", "review")
        self.run_pipe_output(
            output,
            [b"bad:\xff \x1b[31mred\x1b[0m\n", b"OPENAI_API_KEY=sk-" + b"a" * 24 + b"\n"],
            [],
        )

        events = output.read_after(0).events
        rendered = "\n".join(event.text for event in events)
        self.assertIn(r"\xff", rendered)
        self.assertIn(r"\x1b[31m", rendered)
        self.assertNotIn("\x1b", rendered)
        self.assertNotIn("OPENAI_API_KEY=", rendered)
        self.assertNotIn("sk-", rendered)
        self.assertTrue(any(item.code == "malformed_utf8" for item in output.read_after(0).diagnostics))
        self.assertTrue(any(item.code == "redacted_output" for item in output.read_after(0).diagnostics))
        self.assertTrue(output.status.reconciliation_required)

    def test_silent_stream_and_unterminated_final_frame_are_explicit(self) -> None:
        output = self.hub.open_role("run", "quiet-stderr", "coding")
        self.run_pipe_output(output, [b"final fragment"], [])

        read = output.read_after(0)
        self.assertEqual([event.text for event in read.events], ["final fragment"])
        self.assertFalse(read.events[0].line_ended)
        self.assertEqual(output.status.silent_streams, ("stderr",))
        self.assertTrue(any(item.code == "unterminated_frame" for item in read.diagnostics))
        self.assertTrue(output.require_complete_output().output_complete)

    def test_truncated_or_missing_output_requires_reconciliation(self) -> None:
        output = self.hub.open_role("run", "truncated", "coding")
        output.accept_chunk("stdout", b"partial")
        output.finish_stream("stdout", truncated=True)

        self.assertEqual([event.text for event in output.read_after(0).events], ["partial"])
        self.assertEqual(output.status.missing_streams, ("stderr",))
        self.assertEqual(output.status.truncated_streams, ("stdout",))
        self.assertTrue(
            any(item.code == "output_truncated" for item in output.read_after(0).diagnostics)
        )
        with self.assertRaises(IncompleteStreamEvidenceError):
            output.require_complete_output()

    def test_late_output_after_eof_is_not_silently_appended(self) -> None:
        output = self.hub.open_role("run", "late", "review")
        output.accept_chunk("stdout", b"first\n")
        output.finish_stream("stdout")
        output.accept_chunk("stdout", b"late\n")
        output.finish_stream("stderr")

        self.assertEqual([event.text for event in output.read_after(0).events], ["first"])
        self.assertEqual(output.status.late_bytes, len(b"late\n"))
        self.assertTrue(any(item.code == "late_output" for item in output.read_after(0).diagnostics))
        with self.assertRaises(IncompleteStreamEvidenceError):
            output.require_complete_output()

    def test_reconnect_uses_existing_spool_and_cursors_do_not_start_readers(self) -> None:
        output = self.hub.open_role("run", "reconnect", "coding")
        self.run_pipe_output(output, [b"one\ntwo\nthree\n"], [])
        first = output.read_after(0, limit=1)

        reconnected = self.hub.get_role("run", "reconnect", "coding")
        self.assertIs(reconnected, output)
        resumed = reconnected.read_after(first.next_cursor)
        self.assertEqual([event.text for event in resumed.events], ["two", "three"])
        with self.assertRaises(DuplicateRoleAttemptError):
            self.hub.open_role("run", "reconnect", "coding")
        stdout, stdout_write, stderr, stderr_write = self.make_pipes()
        os.close(stdout_write)
        os.close(stderr_write)
        with self.assertRaisesRegex(RuntimeError, "already started"):
            reconnected.start_readers(stdout, stderr)
        stdout.close()
        stderr.close()

    def test_future_output_and_control_cursors_are_rejected(self) -> None:
        output = self.hub.open_role("run", "future-cursor", "coding")
        with self.assertRaises(InvalidStreamCursorError):
            output.read_after(1)
        with self.assertRaises(InvalidStreamCursorError):
            output.control_after(1)
        output.expire()
        with self.assertRaises(InvalidStreamCursorError):
            output.read_after(1)

        unexpired = self.hub.open_role("run", "future-cursor-live", "coding")
        unexpired.accept_chunk("stdout", b"visible\n")
        unexpired.finish_stream("stdout")
        unexpired.finish_stream("stderr")
        self.assertEqual(
            [event.text for event in unexpired.read_after(0).events], ["visible"]
        )

    def test_output_identity_and_limits_are_read_only(self) -> None:
        output = self.hub.open_role("run", "immutable", "coding")
        with self.assertRaises(TypeError):
            StreamHub(limits=object())
        with self.assertRaises(ValueError):
            StreamLimits(frame_bytes=0)
        with self.assertRaises(AttributeError):
            output.run_id = "other-run"
        with self.assertRaises(AttributeError):
            output.attempt_id = "other-attempt"
        with self.assertRaises(AttributeError):
            output.role = "review"
        with self.assertRaises(AttributeError):
            output.limits = StreamLimits(retained_bytes=2)
        with self.assertRaisesRegex(ValueError, "display-safe"):
            self.hub.open_role("run\u202e", "attempt", "coding")

    def test_cursor_gap_and_expiry_are_explicit(self) -> None:
        limits = StreamLimits(
            frame_bytes=32, read_bytes=64, retained_bytes=3, retained_events=2
        )
        output = StreamHub(limits=limits).open_role("run", "gap", "coding")
        self.run_pipe_output(output, [b"a\nb\nc\n"], [])
        gap_read = output.read_after(0)
        self.assertIsNotNone(gap_read.gap)
        self.assertEqual(gap_read.gap.first_missing, 1)
        self.assertGreater(gap_read.gap.last_missing, 0)

        output.expire()
        expired_read = output.read_after(gap_read.next_cursor)
        self.assertTrue(expired_read.expired)
        self.assertEqual(expired_read.events, ())
        self.assertTrue(output.status.reconciliation_required)

    def test_hub_reclaims_only_expired_spools_and_reports_their_expiry(self) -> None:
        hub = StreamHub(max_sessions=1)
        old = hub.open_role("run", "old-attempt", "coding")
        old.finish_stream("stdout")
        old.finish_stream("stderr")
        old.expire()

        current = hub.open_role("run", "new-attempt", "coding")
        self.assertIs(hub.get_role("run", "new-attempt", "coding"), current)
        with self.assertRaises(ExpiredStreamError):
            hub.get_role("run", "old-attempt", "coding")
        with self.assertRaises(DuplicateRoleAttemptError):
            hub.open_role("run", "old-attempt", "coding")

    def test_expiry_does_not_become_reclaimable_after_later_clean_eof(self) -> None:
        hub = StreamHub(max_sessions=1)
        old = hub.open_role("run", "expired-live", "coding")
        old.expire()
        old.finish_stream("stdout")
        old.finish_stream("stderr")

        with self.assertRaises(StreamError):
            hub.open_role("run", "new-attempt", "coding")
        self.assertIs(hub.get_role("run", "expired-live", "coding"), old)

    def test_hub_does_not_reclaim_expired_truncated_or_read_error_streams(self) -> None:
        cases = (
            ("truncated", {"truncated": True}),
            ("read-error", {"truncated": True, "read_error": True}),
        )
        for attempt_id, end_options in cases:
            with self.subTest(attempt_id=attempt_id):
                hub = StreamHub(max_sessions=1)
                old = hub.open_role("run", attempt_id, "coding")
                old.finish_stream("stdout", **end_options)
                old.finish_stream("stderr")
                old.expire()

                with self.assertRaises(StreamError):
                    hub.open_role("run", "new-attempt", "coding")
                self.assertIs(hub.get_role("run", attempt_id, "coding"), old)

    def test_control_event_loss_blocks_complete_output(self) -> None:
        output = StreamHub(
            limits=StreamLimits(control_events=1)
        ).open_role("run", "control-gap", "coding")
        output.accept_chunk("stdout", b"captured\n")
        output.finish_stream("stdout")
        output.finish_stream("stderr")

        self.assertFalse(output.status.output_complete)
        self.assertTrue(output.status.reconciliation_required)
        self.assertTrue(
            any(item.code == "control_events_dropped"
                for item in output.read_after(0).diagnostics)
        )
        self.assertIsNotNone(output.control_after(0).gap)
        with self.assertRaises(IncompleteStreamEvidenceError):
            output.require_complete_output()

    def test_cancel_routes_through_owner_and_marks_capture_for_reconciliation(self) -> None:
        output = self.hub.open_role("run", "cancel", "coding")
        stdout, stdout_write, stderr, stderr_write = self.make_pipes()
        output.start_readers(stdout, stderr)
        cancel_event = threading.Event()
        calls = []

        class CooperativeOwner:
            """Fixture boundary that controls only its cooperative pipe writer."""

            def request_cancel(self, *, run_id: str, attempt_id: str,
                               role: str) -> None:
                calls.append((run_id, attempt_id, role))
                cancel_event.set()

        def write_until_cancelled(descriptor: int) -> None:
            try:
                os.write(descriptor, b"running\n")
                cancel_event.wait(2)
            finally:
                os.close(descriptor)

        stdout_writer = threading.Thread(
            target=write_until_cancelled, args=(stdout_write,)
        )
        stderr_writer = threading.Thread(
            target=self.write_all, args=(stderr_write, [])
        )
        stdout_writer.start()
        stderr_writer.start()
        output.request_cancel(CooperativeOwner())
        stdout_writer.join(3)
        stderr_writer.join(3)
        self.assertTrue(output.wait_for_readers(3))
        stdout.close()
        stderr.close()

        self.assertEqual(calls, [("run", "cancel", "coder")])
        self.assertTrue(output.status.cancellation_requested)
        self.assertTrue(output.status.reconciliation_required)
        control = output.control_after(0)
        kinds = [event.kind for event in control.events]
        self.assertIn("capture_started", kinds)
        self.assertLess(kinds.index("cancel_requested"), kinds.index("cancel_accepted"))
        self.assertEqual(kinds.count("stream_ended"), 2)
        self.assertEqual(output.read_after(0).events[0].text, "running")

    def test_cancel_boundary_exception_text_is_not_propagated(self) -> None:
        output = self.hub.open_role("run", "cancel-secret", "coding")

        class RefusingOwner:
            """Raise an exception containing data that must not escape."""

            def request_cancel(self, *, run_id: str, attempt_id: str,
                               role: str) -> None:
                del run_id, attempt_id, role
                raise RuntimeError("credential=boundary-secret")

        with self.assertRaisesRegex(StreamError, "refused cancellation") as caught:
            output.request_cancel(RefusingOwner())
        self.assertNotIn("boundary-secret", str(caught.exception))
        self.assertIsNone(caught.exception.__context__)
        self.assertTrue(caught.exception.__suppress_context__)
        self.assertTrue(output.status.reconciliation_required)
        self.assertTrue(
            any(event.kind == "cancel_refused"
                for event in output.control_after(0).events)
        )

    def test_cancel_boundary_property_lookup_is_sanitized_and_recorded(self) -> None:
        output = self.hub.open_role("run", "cancel-property-secret", "coding")

        class BrokenBoundary:
            """Expose a failing property to exercise lookup error handling."""

            @property
            def request_cancel(self) -> None:
                raise RuntimeError("credential=property-secret")

        with self.assertRaisesRegex(StreamError, "refused cancellation") as caught:
            output.request_cancel(BrokenBoundary())  # type: ignore[arg-type]

        self.assertNotIn("property-secret", str(caught.exception))
        self.assertIsNone(caught.exception.__context__)
        self.assertTrue(caught.exception.__suppress_context__)
        self.assertTrue(output.status.reconciliation_required)
        kinds = [event.kind for event in output.control_after(0).events]
        self.assertIn("cancel_requested", kinds)
        self.assertIn("cancel_refused", kinds)

    def test_cancel_boundary_base_exception_is_normalized_without_context(self) -> None:
        output = self.hub.open_role("run", "cancel-interrupt", "coding")

        class InterruptingBoundary:
            """Raise a BaseException subclass to verify uniform refusal handling."""

            def request_cancel(self, *, run_id: str, attempt_id: str,
                               role: str) -> None:
                del run_id, attempt_id, role
                raise KeyboardInterrupt("credential=interrupt-secret")

        with self.assertRaisesRegex(StreamError, "refused cancellation") as caught:
            output.request_cancel(InterruptingBoundary())

        self.assertNotIn("interrupt-secret", str(caught.exception))
        self.assertIsNone(caught.exception.__context__)
        kinds = [event.kind for event in output.control_after(0).events]
        self.assertIn("cancel_refused", kinds)

    def test_registered_guard_refuses_cancellation_without_production_scope(self) -> None:
        output = self.hub.open_role("run", "guarded-cancel", "coding")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        workspace = root / "workspace"
        workspace.mkdir()
        subprocess.run(["git", "init", "-q", str(workspace)], check=True)
        registry_directory = root / "registry"
        registry_directory.mkdir(mode=0o700)
        registry = LaunchRegistry(registry_directory)
        self.addCleanup(registry.close)
        controller = registry.acquire(workspace)
        self.addCleanup(controller.close)
        intent = LaunchIntent(
            run_id="run",
            attempt="guarded-cancel",
            containment="scope-fixture",
            role="coding",
            mode="fixture",
            checkpoint="cp",
        )
        self.assertEqual(intent.role, "coder")
        controller.record_intent(intent)
        with registry._connect() as database:
            payload = database.execute(
                "SELECT payload FROM intents WHERE attempt=?",
                (intent.attempt,),
            ).fetchone()[0]
        self.assertEqual(json.loads(payload)["run_id"], "run")
        guard = LaunchGuard(registry, intent, controller.workspace)
        self.addCleanup(guard.close)
        guard.register(controller)

        with self.assertRaises(IncompleteStreamEvidenceError):
            guard.require_complete_output(output)
        other_run = self.hub.open_role("other-run", "guarded-cancel", "coding")
        with self.assertRaises(OwnershipError):
            guard.require_complete_output(other_run)
        with self.assertRaises(OwnershipError):
            guard.request_cancel(
                run_id="other-run", attempt_id="guarded-cancel", role="coder"
            )
        other_role = self.hub.open_role("run", "guarded-cancel", "review")
        with self.assertRaises(OwnershipError):
            guard.require_complete_output(other_role)
        output.accept_chunk("stdout", b"complete evidence\n")
        output.finish_stream("stdout")
        output.finish_stream("stderr")
        self.assertTrue(guard.require_complete_output(output).output_complete)

        with self.assertRaisesRegex(StreamError, "refused cancellation"):
            output.request_cancel(guard)
        control = output.control_after(0)
        self.assertEqual(
            [event.kind for event in control.events],
            [
                "stream_ended", "stream_ended",
                "cancel_requested", "cancel_refused",
            ],
        )
        self.assertTrue(output.status.reconciliation_required)

    def test_diagnostics_do_not_contain_output_text(self) -> None:
        output = self.hub.open_role("run", "diagnostic", "review")
        output.accept_chunk("stdout", b"credential=super-secret\n")
        output.finish_stream("stdout", truncated=True)
        diagnostics = output.read_after(0).diagnostics
        self.assertTrue(diagnostics)
        self.assertNotIn("super-secret", repr(diagnostics))
        self.assertTrue(any(item.code == "redacted_output" for item in diagnostics))


if __name__ == "__main__":
    unittest.main()
