# Airflow · Task SDK, model refresh and log fields

[Results](checks.log) · [Replay](replay.sh) · [Integration probe](flow.py)

This earlier comparison includes the model patch now set aside in favor
of [feedback on PR 76706](../model-refresh/review-76706/). Rank 24 selects
[only the log fields](../log-refresh/).

This replay applies three changes together to a local export of
[Airflow f458d605](https://github.com/apache/airflow/tree/f458d6055395772550d19703b51e67251ab05799).

- The Task SDK [reader](../../14-airflow-reader/tail/once.diff) copies the
  partial tail once after delivering all complete lines in a read. The
  [regression test](../../14-airflow-reader/tail/test.diff) measures slices.
- The [model change](../model-refresh/model-refresh.diff) refreshes
  serialized data when the ORM reloads a row.
- The [log field change](../log-fields.diff) reuses sensitivity decisions
  for six standard fields and accounts for changes in configuration.

The reader selection excludes the search cursor covered by
[PR 80165](https://github.com/apache/airflow/pull/80165). The earlier task-read
experiment and [feedback for PR 80068](../warm-path/README.md) are also
outside this run.

## Test results

The runner adds all proposed tests first. It runs each side in one pytest
process with its own SQLite database, then compares the sorted test IDs.
The counts overlap with the individual reviews.

| Cases | Tests added to unchanged sources | All three changes |
|---|---:|---:|
| Core model, Dag bag, API helper and task routes | 177 passed, 4 failed | 181 passed |
| SDK supervisor selection | 18 passed, 1 failed | 19 passed |
| [Additional socket cases](../../14-airflow-reader/current/socket_cases.py) | 3 passed | 3 passed |
| Shared masker | 221 passed, 3 failed, 1 xfailed | 224 passed, 1 xfailed |
| Total | 419 passed, 8 failed, 1 xfailed | 427 passed, 1 xfailed |

On the original sources, the reader sliced 68,832 bytes while processing
a 708-byte buffer with 192 complete lines and a partial tail. The new test
limits the total slice length to 708 bytes. It also checks that repeated
EOF delivers the tail once. The other failures covered four stale reads
and three cases for cached field decisions. All eight passed with the
changes.

Airflow marks `test_exc_tb` as an expected failure because traceback
source can expose test values. That result stayed the same. The shared
suite runs first so its import-avoidance check executes before example
Dags import the Kubernetes client.

## From a refreshed Dag to a masked log record

The [probe](flow.py) uses a private SQLite database, a retained ORM instance
and a second session. It writes a different task owner or moves the Dag to a
different bundle and path. The move preserves the Dag hash. Each replacement
keeps the original Dag version. Each change runs with all four transitions
between raw and compressed storage.

Before and after a session refresh, the probe constructs a synthetic log
record from the task owner and file path. The SDK receives two records through its local
socket reader, with a UTF-8 character split between the initial buffer
and the first read. It delivers the second record at EOF without a trailing
newline. Its log processor must redact the registered value and
`extra_credential` on both records, then react to an in-place configuration
edit that hides `logger` only on the second record.

All eight baseline cases emitted stale metadata after the refresh. The
combined changes emitted the current owner or path in all eight. Both
sides delivered exactly two correctly masked records per case, even with
repeated EOF. The probe also checks the actual import locations and compares
the canonical masker bytes against both vendored imports. The probe is a
local compatibility check with synthetic events. It does not run a scheduler,
launch task workers, measure performance or cover other database engines.

A [second probe](controls.sh) builds 193 structured records from the eight
model results. One in-memory read supplies 192 complete lines and a final
record without a newline. Both sides delivered all records in order with
the expected redactions. For a 21,422-byte input, total slice length went
from 2,099,150 to 42,844 bytes. This includes the initial read-buffer slice.
The counts describe `bytearray` slices. They do not measure elapsed time
or peak memory.

The [negative controls](controls.sh) introduce one fault at a time in fresh
copies of the combined sources. Reverting only the model produced the
wrong task metadata. Retaining the tail after EOF emitted a third record.
Ignoring the changed configuration left the logger visible. Each fault
tripped its intended check.

## Replay

Use Linux, Bash, Git, GNU coreutils, OpenSSL, uv and the prepared
[Airflow dependency environment](../README.md#replay). Include pytest-mock,
time-machine, the Kubernetes Python client and the provider dependencies for
the bundled example Dags. The [log](checks.log) lists tested versions. Set
`UV_PROJECT_ENVIRONMENT` to the absolute path of the Python environment
and `RUFF_ENV` if Ruff lives in a separate one.

```bash
# From this directory, with a local checkout containing the pinned commit.
scratch=$(mktemp -d)
bash replay.sh "$AIRFLOW_CHECKOUT" "$scratch/results"
bash controls.sh "$scratch/results"
```

The offline runner exports the pinned source into a new directory outside
the checkout. It uses `uv run --no-sync`, local sockets and temporary
databases. Logs, CSV records and per-test IDs remain under `results/files`.
The SDK and library test plugins each assume their own process-wide
configuration for database tests and library mode. The runner extracts
fixtures from the pinned plugin and scopes the structured logging override
to SDK tests. Ruff removes unused imports from those fixture extracts. The
focused run emitted the same 35 warnings on both sides, covering
unregistered marks and options, a deprecated fixture, SQLAlchemy session
state and a mapped task. Testing was outside Breeze. OpenAI Codex
assisted with this review evidence.
