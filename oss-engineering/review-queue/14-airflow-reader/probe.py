"""Measure the checkout's make_buffered_socket_reader with 4 KiB reads.

Run with Python 3.12 and a path to a trusted Airflow checkout. Each case reports
process CPU milliseconds per stream and the logical bytes searched by find().
Measure search spans separately so instrumentation stays out of the timings.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
from pathlib import Path
from statistics import median
from time import process_time_ns

SOURCE = "task-sdk/src/airflow/sdk/execution_time/supervisor.py"
CHUNK = 4096


def load_reader(root, **overrides):
    # Compile the checkout's unchanged function without importing the SDK.
    path = root / SOURCE
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    name = "make_buffered_socket_reader"
    (reader,) = (
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )
    scope = {"contextlib": contextlib, "suppress": contextlib.suppress, **overrides}
    code = compile(ast.Module(body=[reader], type_ignores=[]), str(path), "exec")
    exec(code, scope)  # noqa: S102 - execute only the target from the trusted checkout.
    assert scope[name].__kwdefaults__["buffer_size"] == CHUNK
    return scope[name]


class CountingBuffer(bytearray):
    searched = 0
    sliced = 0

    def find(self, sub, start=0, end=None):
        assert sub == b"\n" and end is None and 0 <= start <= len(self)
        pos = super().find(sub, start)
        type(self).searched += (len(self) if pos == -1 else pos + 1) - start
        return pos

    def __getitem__(self, key):
        # bytearray slices normally lose their subclass, including the unread tail.
        value = super().__getitem__(key)
        if isinstance(key, slice):
            type(self).sliced += len(value)
            return type(self)(value)
        return value


class Socket:
    def __init__(self, chunks):
        self.chunks = iter(chunks)

    def recv_into(self, target):
        chunk = next(self.chunks)
        target[: len(chunk)] = chunk
        return len(chunk)


def record(size, sequence):
    header = (
        b'{"timestamp":"2026-12-24T00:00:00.000000Z","level":"info","trigger_id":1,'
        b'"logger":"trigger","event":"partition %06d ' % sequence
    )
    tail = b'"}\n'
    word = b"processed 1000 records in batch 0123 "
    length = size - len(header) - len(tail)
    assert length > 0
    return header + (word * (1 + length // len(word)))[:length] + tail


def run(reader, chunks, expected):
    received = []

    def consume():
        while True:
            received.append((yield))

    sock = Socket(chunks)
    callback, _ = reader(consume(), on_close=lambda sock: None)
    start = process_time_ns()
    while callback(sock):
        pass
    elapsed = process_time_ns() - start
    assert next(sock.chunks, None) is None, "returned before EOF"
    assert received == expected, "record contents, order or boundaries changed"
    return elapsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument(
        "--slices",
        action="store_true",
        help="also report the total bytes in bytearray slices",
    )
    args = parser.parse_args()
    reader = load_reader(args.checkout)
    counted = load_reader(args.checkout, bytearray=CountingBuffer)
    for case, count, size in (
        ("short20k", 20_000, 200),
        ("line1MiB", 1, 1 << 20),
        ("line8MiB", 1, 8 << 20),
    ):
        lines = [record(size, i) for i in range(count)]
        stream = b"".join(lines)
        assert len(stream) == size * count
        chunks = [stream[i : i + CHUNK] for i in range(0, len(stream), CHUNK)] + [b""]
        run(reader, chunks, lines)  # Warm up before timing.
        sample = median(run(reader, chunks, lines) for _ in range(5))
        CountingBuffer.searched = CountingBuffer.sliced = 0
        run(counted, chunks, lines)
        assert CountingBuffer.searched >= len(stream)
        print(f"{case}-cpu-ms", sample / 1_000_000)
        print(f"{case}-find-bytes", CountingBuffer.searched)
        if args.slices:
            print(f"{case}-slice-bytes", CountingBuffer.sliced)


if __name__ == "__main__":
    main()
