"""Supervisor-side CPU for one large trigger log line, through the real TriggerRunnerSupervisor.

A forked child plays the trigger runner: it writes newline-terminated JSON records to the log socket exactly
as structlog.BytesLogger over an unbuffered fd does. The parent uses the real selector loop
(_service_subprocess), JSON decode, processor chain (masking included) and log file.
Reports parent CPU time (process_time), number of loop passes, and time inside find-loop vs consumer.
"""
from __future__ import annotations

import json
import os
import selectors
import sys
import time
import uuid
from socket import socketpair

import psutil
import structlog

from airflow.sdk.execution_time.supervisor import PsutilTracker
from airflow.jobs import triggerer_job_runner as tjr
from variants import VARIANTS


def make_supervisor(tmp, pid):
    global _keep  # keep the peer open
    parent_stdin, child_stdin = socketpair()
    s = tjr.TriggerRunnerSupervisor(
        process_log=structlog.get_logger("bench"), id=uuid.uuid4(), job=None, pid=pid,
        stdin=parent_stdin, process=PsutilTracker(psutil.Process(pid)), capacity=10,
    )
    s.logger_cache[1] = tjr.TriggerLoggingFactory(log_path=tmp, trigger_id=1)
    _keep = child_stdin
    return s, child_stdin


def bench(variant, line_bytes, n_lines, words):
    import tempfile

    path = tempfile.mktemp(suffix=".log")
    filler = ("pod log line with some words 0123456789 " * (line_bytes // 40 + 1))[:line_bytes] if words else "x" * line_bytes
    rec = json.dumps({"timestamp": "2026-12-24T00:00:00.000000Z", "level": "info", "event": filler,
                      "logger": "t", "trigger_id": 1}).encode() + b"\n"
    r, w = socketpair()
    pid = os.fork()
    if pid == 0:
        r.close()
        f = os.fdopen(w.fileno(), "wb", buffering=0)
        for _ in range(n_lines):
            f.write(rec)
        os._exit(0)
    w.close()
    s, child_stdin = make_supervisor(path, pid)
    s.selector = selectors.DefaultSelector()
    done = []
    consumer = [0.0]

    def timed(gen):
        next(gen)
        while True:
            line = yield
            t = time.process_time()
            gen.send(line)
            consumer[0] += time.process_time() - t

    s.selector.register(r, selectors.EVENT_READ, VARIANTS[variant](
        timed(s._process_log_messages_from_subprocess()), on_close=lambda sock: (s.selector.unregister(sock), done.append(1))))
    passes = 0
    t0, w0 = time.process_time(), time.perf_counter()
    while not done:
        s._service_subprocess(1)
        passes += 1
    cpu, wall = time.process_time() - t0, time.perf_counter() - w0
    s.logger_cache[1].close()
    out = os.path.getsize(path)
    os.unlink(path)
    s._log_upload_executor.shutdown()
    if out < line_bytes * n_lines:
        raise SystemExit(f"lost output: {out}")
    return cpu, consumer[0], wall, passes


if __name__ == "__main__":
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    cases = [("1 x 64 KiB", 65536, 1), ("1 x 256 KiB", 262144, 1), ("1 x 1 MiB", 1 << 20, 1),
             ("1 x 4 MiB", 4 << 20, 1), ("1 x 5 MiB", 5 << 20, 1), ("1 x 16 MiB", 16 << 20, 1), ("20000 x 200 B", 200, 20000)]
    for name, size, n in cases:
        for v in VARIANTS:
            runs = [bench(v, size, n, True) for _ in range(reps)]
            best = min(runs)
            print(json.dumps({"case": name, "variant": v, "cpu_ms_min": round(best[0] * 1e3, 2),
                              "cpu_ms_median": round(sorted(x[0] for x in runs)[reps // 2] * 1e3, 2),
                              "consumer_cpu_ms": round(best[1] * 1e3, 2), "reader_cpu_ms": round((best[0] - best[1]) * 1e3, 2),
                              "wall_ms_min": round(min(x[2] for x in runs) * 1e3, 2), "loop_passes": best[3]}), flush=True)
