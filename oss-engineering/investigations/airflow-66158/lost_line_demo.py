"""Does a large final log line reach the trigger's own file when the runner reports the trigger finished?

Same wire order as the real runner: blocking write of the log line, then the TriggerStateChanges frame on the
request socket.  `delay` is the time between the two (the real runner syncs state about once a second, so the
gap is anywhere in 0..1 s).  Runs with the upstream reader and with the cursor reader.
"""
from __future__ import annotations

import contextlib
import json
import os
import selectors
import signal
import sys
import tempfile
import time
from socket import socketpair

import structlog

import e2e_triggerer as e
from airflow.sdk.execution_time.comms import _RequestFrame
from airflow.sdk.execution_time.supervisor import length_prefixed_frame_reader
from airflow.jobs import triggerer_job_runner as tjr
from variants import VARIANTS

log = structlog.get_logger("demo")


def run(variant, size, delay, busy):
    path = tempfile.mktemp(suffix=".log")
    rec = json.dumps({"timestamp": "2026-12-24T00:00:00Z", "level": "info", "event": "x" * size, "trigger_id": 1}).encode() + b"\n"
    body = tjr.messages.TriggerStateChanges(finished=[1], running_ids=set())
    frame = _RequestFrame(id=1, body=body.model_dump()).as_bytes()
    lr, lw = socketpair()
    rr, rw = socketpair()
    pid = os.fork()
    if pid == 0:
        lr.close()
        rr.close()
        os.fdopen(lw.fileno(), "wb", buffering=0).write(rec)
        time.sleep(delay)
        rw.sendall(frame)
        rw.recv(1)
        os._exit(0)
    lw.close()
    rw.close()
    s, _ = e.make_supervisor(path, pid)
    s.stdin = rr
    s.selector = selectors.DefaultSelector()
    s.running_triggers.add(1)
    closed = []
    oc = lambda sock: (s.selector.unregister(sock), closed.append(1))
    s.selector.register(lr, selectors.EVENT_READ, VARIANTS[variant](s._process_log_messages_from_subprocess(), on_close=oc))
    s.selector.register(rr, selectors.EVENT_READ, length_prefixed_frame_reader(s.handle_requests(log), on_close=s.selector.unregister))
    if busy:
        time.sleep(busy)  # main loop busy with DB work before it reads the sockets
    # Count complete lines that upstream routes to the triggerer's own output instead of the trigger's file.
    fallback = 0

    class Cache(dict):
        def get(self, key, default=None):
            nonlocal fallback
            got = super().get(key, default)
            if key == 1 and got is None and sys._getframe(1).f_code.co_name == "get_logger":
                fallback += 1
            return got

    s.logger_cache = Cache(s.logger_cache)
    end = time.time() + 5
    while not closed and time.time() < end:
        s._service_subprocess(0.2)
    s._log_upload_executor.shutdown(wait=True)
    n = os.path.getsize(path) if os.path.exists(path) else 0
    if n:
        os.unlink(path)
    rr.close()
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, signal.SIGKILL)
    with contextlib.suppress(ChildProcessError):
        os.waitpid(pid, 0)
    return n >= size, fallback


if __name__ == "__main__":
    out = []
    real, null = os.dup(1), os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)  # fallback logger prints the payload
    for size in (1024, 64 * 1024, 1 << 20, 4 << 20):
        for delay in (0.0, 0.5):
            for v in ("upstream", "A_cursor", "B_offsets_64KiB"):
                ok = [run(v, size, delay, 0.05) for _ in range(5)]
                out.append({"line_bytes": size, "gap_s": delay, "variant": v, "reached_trigger_file": f"{sum(o for o, _ in ok)}/5",
                            "sent_to_triggerer_output": f"{sum(f for _, f in ok)}/5"})
    sys.stdout.flush()
    os.dup2(real, 1)
    for o in out:
        print(json.dumps(o))
