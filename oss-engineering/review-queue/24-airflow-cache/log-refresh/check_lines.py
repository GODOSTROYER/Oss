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
"""Check production lines changed by log-fields.diff against the fresh source."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import coverage
import pytest

source = Path("shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py")
result = subprocess.run(
    ["git", "diff", "--no-index", "-U0", "--", Path(sys.argv[1]) / source, source],
    check=False,
    capture_output=True,
    text=True,
)
if result.returncode != 1:
    raise SystemExit("expected two different masker files")
changed = set()
for line, count in re.findall(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", result.stdout, re.MULTILINE):
    changed.update(range(int(line), int(line) + int(count or 1)))
print("Coverage", coverage.__version__)
cov = coverage.Coverage(data_file=None, branch=True, include=[f"*/{source}"])
cov.start()
code = pytest.main(
    [
        "-o",
        "addopts=",
        "-q",
        "-p",
        "pytest_asyncio.plugin",
        "-p",
        "no:cacheprovider",
        "-rsx",
        "shared/secrets_masker/tests",
    ]
)
cov.stop()
if code != pytest.ExitCode.OK:
    raise SystemExit(code)
report = Path("files/masker-coverage.json")
cov.json_report(outfile=str(report))
data = json.loads(report.read_text())["files"][str(source)]
hit = sorted(changed.intersection(data["executed_lines"]))
missing = sorted(changed.intersection(data["missing_lines"]))
branches = [branch for branch in data["missing_branches"] if branch[0] in changed]
print("Exercised", len(hit), "changed statements", hit)
print("Missing changed statements", missing, "missing changed branches", branches)
if not hit or missing or branches:
    raise SystemExit("incomplete coverage")
