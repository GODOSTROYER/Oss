#!/usr/bin/env bash
# Check that the integration probe catches three independent regressions.
set -euo pipefail
if [[ $# != 1 ]]; then
    echo 'usage: bash controls.sh REPLAY_OUTPUT_DIR' >&2
    exit 2
fi
out=$(realpath "$1")
root="$out/source"
scratch="$out/controls"
: "${UV_PROJECT_ENVIRONMENT:?Set the absolute path to the Airflow test environment}"
umask 077
mkdir "$scratch"
export PYTHONPYCACHEPREFIX="$scratch/pycache" TMPDIR="$scratch"
export UV_CACHE_DIR="$out/files/uv" UV_OFFLINE=1
unset PYTHONOPTIMIZE
model=airflow/models/serialized_dag.py
reader=airflow/sdk/execution_time/supervisor.py
mask=shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py
for scenario in old-model repeated-tail stale-rule; do
    mkdir -p "$scratch/$scenario/$(dirname "$mask")"
    cd "$scratch/$scenario"
    cp "$root/$mask" "$mask"
    cp -a "$out/files/modules-after" modules-after
    case $scenario in
        old-model)
            cp "$out/files/modules-before/$model" "modules-after/$model"
            error="Wrong owner, path or UTF-8 message" ;;
        repeated-tail)
            sed -i '/^                buffer = bytearray()$/d' "modules-after/$reader"
            error="Expected exactly two records" ;;
        stale-rule)
            sed -i 's/if fields != self.sensitive_variables_fields:/if not fields:/' "$mask"
            for path in airflow airflow/sdk; do
                cp "$mask" "modules-after/$path/_shared/secrets_masker/secrets_masker.py"
            done
            error="Logger rule changed in place" ;;
    esac
    export PYTHONPATH="$PWD/modules-after:$PWD/shared/secrets_masker/src:$root/devel-common/src"
    rc=0
    uv run --no-sync --project "$root/airflow-core" python "$root/dev/flow.py" "$PWD" after \
        > flow.log 2>&1 || rc=$?
    [[ $rc == 1 ]]
    grep -Fxq "AssertionError: $error" flow.log
    printf '%s caught by %s\n' "$scenario" "$(tail -1 flow.log)"
done

# Use the retained model results to exercise many complete log records in one read.
echo "stage input_bytes masked_records slice_bytes"
for var in "${!AIRFLOW_@}" "${!_AIRFLOW_@}"; do
    unset "$var"
done
export AIRFLOW__CORE__LOAD_EXAMPLES=False AIRFLOW__CORE__UNIT_TEST_MODE=True
for phase in before after; do
    export AIRFLOW_HOME="$scratch/burst-$phase"
    mkdir -p "$AIRFLOW_HOME"
    export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
    export PYTHONPATH="$out/files/modules-$phase:$root/devel-common/src"
    uv run --no-sync --project "$root/airflow-core" python - "$out/files" "$phase" >"$scratch/burst-$phase.log" 2>&1 <<'PY'
from __future__ import annotations

import csv
import sys
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import msgspec
import structlog

from airflow.sdk import log
from airflow.sdk._shared.secrets_masker import secrets_masker as sdk
from airflow.sdk.execution_time import supervisor

files, label = Path(sys.argv[1]), sys.argv[2]
modules = files / f"modules-{label}"
for module in (log, sdk, supervisor):
    if not Path(module.__file__).resolve().is_relative_to(modules):
        raise RuntimeError(f"Unexpected import for {module.__name__}")


class Meter(bytearray):
    """Count bytes in slices, including slices of previously copied tails."""

    sliced = 0

    def __getitem__(self, key):
        part = super().__getitem__(key)
        if isinstance(key, slice):
            Meter.sliced += len(part)
            return Meter(part)
        return part


with (files / f"flow-{label}.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
if len(rows) != 8:
    raise AssertionError("Missing model observations")
records, expected = [], []
for i, row in enumerate(rows * 24 + rows[:1]):
    prefix = f"{i:03d} {row['last_owner']:>6} café "
    expected.append((prefix + "***", row["last_path"], "***"))
    record = {
        "level": "info",
        "event": prefix + "demo-literal",
        "filename": row["last_path"],
        "extra_credential": "demo-field",
    }
    records.append(msgspec.json.encode(record))

capture = structlog.testing.LogCapture()
logger = structlog.wrap_logger(None, processors=[log.mask_logs, capture]).bind()
masker = sdk._secrets_masker()
masker.reset_masker()
masker.sensitive_variables_fields = sorted(sdk.DEFAULT_SENSITIVE_FIELDS)
masker.hide_sensitive_var_conn_fields = True
masker.add_mask("demo-literal")
payload = b"\n".join(records)
sock = SimpleNamespace(recv_into=BytesIO(payload).readinto)
with patch.object(supervisor, "bytearray", Meter, create=True):
    callback, _ = supervisor.make_buffered_socket_reader(
        supervisor.process_log_messages_from_subprocess((logger,)),
        on_close=lambda sock: None,
        buffer_size=len(payload),
    )
    if callback(sock) is not True or len(capture.entries) != 192:
        raise AssertionError("Incomplete or premature record in the first read")
    if callback(sock) is not False or callback(sock) is not False:
        raise AssertionError("EOF should stop the reader")
observed = [(entry["event"], entry["filename"], entry["extra_credential"]) for entry in capture.entries]
if observed != expected:
    raise AssertionError("Wrong record order, tail or redaction")

# Count the initial read-buffer slice, then either one pass or each remaining suffix.
budget = len(payload)
if label == "before":
    remaining = len(payload)
    for line in records[:-1]:
        budget += remaining
        remaining -= len(line) + 1
else:
    budget += len(payload)
if Meter.sliced != budget:
    raise AssertionError(f"Expected {budget} bytes of slices, got {Meter.sliced}")
print(label, len(payload), len(observed), Meter.sliced)
PY
    grep -E "^$phase [0-9]+ [0-9]+ [0-9]+$" "$scratch/burst-$phase.log"
done
