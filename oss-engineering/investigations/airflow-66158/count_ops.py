"""Deterministic evidence: bytes scanned by find(), bytes copied by slicing, recv calls, per variant. No timing involved."""
from __future__ import annotations

import json
import sys

from variants import VARIANTS

scanned = 0
finds = 0
copied = 0


class Counting(bytearray):
    def find(self, sub, start=0, *rest):
        global scanned, finds
        pos = super().find(sub, start, *rest)
        scanned += (pos + 1 if pos != -1 else len(self)) - start
        finds += 1
        return pos

    def __getitem__(self, item):
        global copied
        out = super().__getitem__(item)
        if isinstance(item, slice):
            copied += len(out)
        return Counting(out) if isinstance(item, slice) else out


class FakeSock:
    """Always has data ready; returns as many bytes as asked for."""

    def __init__(self, data):
        self.view, self.pos, self.recvs = memoryview(data), 0, 0

    def recv_into(self, buf):
        n = min(len(buf), len(self.view) - self.pos)
        memoryview(buf)[:n] = self.view[self.pos : self.pos + n]
        self.pos += n
        self.recvs += 1
        return n


def run(fn, data):
    global scanned, finds, copied
    scanned = finds = copied = 0
    fn.__globals__["bytearray"] = Counting
    got = []

    def gen():
        while True:
            got.append(bytes((yield)))

    try:
        cb, _ = fn(gen(), on_close=lambda s: None)
        sock = FakeSock(data)
        while cb(sock):
            pass
    finally:
        del fn.__globals__["bytearray"]
    if b"".join(got) != data:
        raise SystemExit("output differs")
    return {"recv": sock.recvs, "find_calls": finds, "bytes_scanned": scanned, "bytes_copied_by_slicing": copied,
            "scan_per_payload_byte": round(scanned / len(data), 2)}


KiB, MiB = 1024, 1024 * 1024
cases = {f"one line {n // KiB} KiB": b"x" * (n - 1) + b"\n"
         for n in (KiB, 4 * KiB, 16 * KiB, 64 * KiB, 256 * KiB, MiB, 4 * MiB, 16 * MiB)}
cases["100k lines x 200 B"] = (b"x" * 199 + b"\n") * 100_000
for name, data in cases.items():
    for v in sys.argv[1:] or VARIANTS:
        print(json.dumps({"case": name, "variant": v} | run(VARIANTS[v], data)))
