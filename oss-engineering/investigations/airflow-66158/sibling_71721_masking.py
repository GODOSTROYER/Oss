"""Sibling #71721: supervisor-side cost per short task-log line, with and without a cached key check.

Real path: make_buffered_socket_reader -> process_log_messages_from_subprocess -> airflow processor chain -> file.
Counts are deterministic; CPU times are indicative (shared machine).
"""
from __future__ import annotations

import functools
import io
import json
import os
import re
import sys
import time

import structlog

from airflow.sdk._shared.logging import structlog as shared_log
from airflow.sdk._shared.secrets_masker import secrets_masker as sm
from airflow.sdk.execution_time import supervisor as sup
from airflow.sdk.log import configure_logging, logging_processors

N = 20000
line = json.dumps({"timestamp": "2026-12-24T00:00:00.000000Z", "level": "info", "event": "processed record 123 of 456 in batch",
                   "logger": "airflow.task.operators.my_dag.MyOperator", "filename": "my_dag.py", "lineno": 42}).encode() + b"\n"
orig = sm.SecretsMasker.should_hide_value_for_key
calls = 0


def counting(self, name):
    global calls
    calls += 1
    return orig(self, name)


@functools.lru_cache(maxsize=1024)
def _cached(name, fields, enabled):
    return orig(sm._secrets_masker(), name)


def cached(self, name):
    return _cached(name, frozenset(self.sensitive_variables_fields), self.hide_sensitive_var_conn_fields)


def cached_cheap_key(self, name):  # upper bound: key without rebuilding a frozenset per call
    return _cached(name, None, self.hide_sensitive_var_conn_fields)


def run(n):
    out = io.BytesIO()
    logger = structlog.wrap_logger(structlog.BytesLogger(out), processors=logging_processors(json_output=True)).bind()
    gen = sup.process_log_messages_from_subprocess((logger,))
    next(gen)
    t = time.process_time()
    for _ in range(n):
        gen.send(line)
    return time.process_time() - t, out.getvalue()


configure_logging(json_output=True, output=io.BytesIO())
sm.mask_secret("s3cr3t-value-registered", "password")
sm._secrets_masker().enable_log_masking() if hasattr(sm.SecretsMasker, "enable_log_masking") else None
sm.SecretsMasker.should_hide_value_for_key = counting
_, a = run(100)
print(json.dumps({"key_checks_per_line": calls / 100, "regex_subs_per_key_check": 4,
                  "sensitive_fields": len(sm._secrets_masker().sensitive_variables_fields),
                  "output_line": a.splitlines()[0].decode()}))
base = None
for name, fn in (("upstream", orig), ("cached_frozenset_key", cached), ("cached_cheap_key", cached_cheap_key), ("no_key_check", lambda s, n: False)):
    sm.SecretsMasker.should_hide_value_for_key = fn
    runs = sorted(run(N) for _ in range(5))
    base = base or runs[0][1]
    print(json.dumps({"variant": name, "us_per_line_min": round(runs[0][0] / N * 1e6, 2),
                      "us_per_line_median": round(runs[2][0] / N * 1e6, 2), "same_output": runs[0][1] == base}))
