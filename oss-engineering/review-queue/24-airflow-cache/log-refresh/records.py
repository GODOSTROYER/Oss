# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
"""Exercise only the shared masker on synthetic records. Run in each trusted checkout."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

from airflow_shared.secrets_masker import secrets_masker as sm


def require_equal(actual, expected):
    """Check a synthetic observation, leaving any record contents out of the log."""
    if actual != expected:
        raise AssertionError("unexpected result for synthetic log record")


source = Path("shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py")
if not source.samefile(sm.__file__):
    raise SystemExit("expected the local shared masker")
if not __debug__ or sys.argv[1:] not in (["base"], ["after"]):
    raise SystemExit("use Python without -O and pass base or after")
after = sys.argv[1] == "after"
record = {
    "event": "started",
    "filename": "fixture.py",
    "level": "info",
    "lineno": 7,
    "logger": "demo",
    "timestamp": "1",
}
masker = sm.SecretsMasker()
masker.sensitive_variables_fields = sorted(sm.DEFAULT_SENSITIVE_FIELDS)
with patch.object(sm, "_NON_WORD_RE", spec=True, wraps=sm._NON_WORD_RE) as pattern:
    for i in range(32):
        row = {**record, "lineno": i}
        require_equal(masker.redact(row), row)
    print("32 six-field records, substitutions", pattern.sub.call_count)
    require_equal(pattern.sub.call_count, (12 if after else 384))
    pattern.reset_mock()
    for i in range(512):
        require_equal(masker.should_hide_value_for_key(f"partition_{i}"), False)
    print("512 distinct names, substitutions", pattern.sub.call_count)
    require_equal(pattern.sub.call_count, 1024)

fixture = {"extra_credential": "sample", "extra__trino__extra_credential": "sample", "label": "sample"}
expected = {"extra_credential": "***", "extra__trino__extra_credential": "***", "label": "sample"}
for _ in range(2):
    require_equal(masker.redact(fixture), expected)
    require_equal(masker.redact({"event": fixture}), {"event": expected})
    require_equal(masker.merge(expected, fixture), fixture)

if after:
    require_equal(set(masker._log_field_cache[1]), set(record))
masker.add_mask("synthetic-marker")
require_equal(masker.redact({"event": "synthetic-marker"}), {"event": "***"})
masker.sensitive_variables_fields.append("eve")
require_equal(masker.redact(record), {**record, "event": "***", "level": "***"})
masker.sensitive_variables_fields.remove("eve")
require_equal(masker.redact(record), record)
masker.reset_masker()
if after:
    require_equal(masker._log_field_cache, ([], {}))
print("PASS current whole-name fields, nested records, merge, registered values, configuration and reset")
