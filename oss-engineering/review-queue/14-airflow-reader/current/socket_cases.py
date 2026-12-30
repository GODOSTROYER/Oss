"""Exercise real Task SDK socket callbacks in a local owner-review replay."""

from __future__ import annotations

import os
from contextlib import ExitStack
from pathlib import Path
from socket import SHUT_WR, socketpair
from uuid import UUID

import pytest
import structlog

from airflow.sdk.execution_time import supervisor


@pytest.fixture(scope="module", autouse=True)
def verify_sdk_source():
    """Fail if the dependency environment shadows the source under test."""
    assert Path(supervisor.__file__).resolve() == Path(os.environ["EXPECTED_SUPERVISOR"])


class WaitingChild:
    """Represent a running child without starting or polling a process."""

    TimeoutExpired = TimeoutError

    def wait(self, *, timeout):
        assert timeout == 0
        raise self.TimeoutExpired


def test_selector_delivers_complete_lines_and_drains_all_streams(caplog):
    """Use the supervisor's selector, UTF-8 forwarders and structured log decoder."""
    with ExitStack() as stack:

        def channel():
            read, write = socketpair()
            stack.enter_context(read)
            stack.enter_context(write)
            read.setblocking(False)
            write.settimeout(2)
            return read, write

        stdout, out_writer = channel()
        stderr, err_writer = channel()
        requests, req_writer = channel()
        logs, log_writer = channel()
        watcher = supervisor.WatchedSubprocess(
            id=UUID(int=1),
            pid=12345,
            stdin=requests,
            process=WaitingChild(),
            process_log=structlog.get_logger().bind(),
        )
        stack.enter_context(watcher.selector)
        watcher._register_pipe_readers(
            stdout,
            stderr,
            requests,
            logs,
            data={stdout: b"ready\ncaf\xc3", stderr: b"error-"},
        )
        assert caplog.messages == ["ready"]

        # Complete a split UTF-8 character and a JSON event, then leave each stream unfinished.
        out_writer.sendall(b"\xa9\r\n\n\xffbinary \t\nstdout tail")
        err_writer.sendall(b"one\r\nstderr tail")
        log_writer.sendall(b'{"level":"info","event":"one\\ntwo","seq":1}\n{"level":"warning","event":"')
        watcher._service_subprocess(max_wait_time=0.1)
        assert len(caplog.entries) == 6
        log_writer.sendall(b'last","seq":2}')
        watcher._service_subprocess(max_wait_time=0.1)
        assert len(caplog.entries) == 6

        for writer in (out_writer, err_writer, req_writer, log_writer):
            writer.shutdown(SHUT_WR)
        for _ in range(8):
            watcher._service_subprocess(max_wait_time=0.1)
            if not watcher._open_sockets:
                break
        assert not watcher._open_sockets
        assert not watcher.selector.get_map()
        assert len(caplog.entries) == 9
        assert all(sock.fileno() == -1 for sock in (stdout, stderr, requests, logs))

        # The selector can interleave channels. Each channel must retain its own order.
        def messages(channel):
            return [(e["log_level"], e["event"]) for e in caplog if e.get("logger") == channel]

        assert messages("task.stdout") == [
            ("info", "ready"),
            ("info", "café"),
            ("info", ""),
            ("info", "\ufffdbinary"),
            ("info", "stdout tail"),
        ]
        assert messages("task.stderr") == [("error", "error-one"), ("error", "stderr tail")]
        assert [(e["seq"], e["log_level"], e["event"]) for e in caplog if "seq" in e] == [
            (1, "info", "one\ntwo"),
            (2, "warning", "last"),
        ]


@pytest.mark.parametrize("shape", ["single-8MiB", "20000-lines"])
def test_real_socket_streams_match_original_frames(shape):
    """Validate each byte and each boundary against the producer's records."""
    if shape == "single-8MiB":
        records = [b"x" * ((8 << 20) - 1) + b"\n"]
    else:
        records = [f"{i:06d}".encode() + b"x" * 193 + b"\n" for i in range(20000)]
    tail = b"unterminated"
    expected = [b"ready\n", *records, tail]
    expected_count = len(expected)
    seen = 0

    def receive():
        nonlocal seen
        while True:
            line = yield
            if seen == len(expected) or line != expected[seen]:
                pytest.fail(f"Unexpected frame at index {seen}")
            seen += 1

    def on_close(sock):
        pytest.fail("Only the selector should own the close callback")

    reader, writer = socketpair()
    with reader, writer:
        reader.setblocking(False)
        writer.settimeout(2)
        callback, close = supervisor.make_buffered_socket_reader(
            receive(), data=b"ready\n", on_close=on_close
        )
        assert close is on_close
        assert seen == 1
        stream = b"".join(records) + tail
        for pos in range(0, len(stream), 4096):
            writer.sendall(stream[pos : pos + 4096])
            # Drain each write, including any short kernel reads, until the socket would block.
            while True:
                try:
                    assert callback(reader) is True
                except BlockingIOError:
                    break
        assert seen == expected_count - 1
        writer.shutdown(SHUT_WR)
        assert callback(reader) is False
        assert callback(reader) is False
        assert seen == expected_count
