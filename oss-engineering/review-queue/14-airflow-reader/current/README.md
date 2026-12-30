# Airflow · Task SDK reader on main

**Archived comparison.** For feedback on PR 80165, use [only the tail copy change](../tail/).

[Original experiment](../change.diff) · [Recorded checks](checks.log) · [Socket cases](socket_cases.py) · [Replay](replay.sh)

The [main snapshot](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f)
has identical Git blobs for both files changed by the [original proposal](../README.md).
Four other SDK source files changed since [the first run](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1).
A fresh export of main accepted the earlier patch. The numbers below
include both the cursor and copy changes.

| Source under test | Selected SDK tests | Additional socket cases |
|---|---:|---:|
| Clean main | 18 passed | 3 passed |
| Main with just the four proposed tests added | 21 passed, 1 expected failure | 3 passed |
| Main with the full patch | 22 passed | 3 passed |

The expected failure was the scan assertion. Adding 65,536 bytes to a six-byte
seed searched 33,593,350 bytes on main. The patched reader searched 65,542.
All 12 reader tests passed with the patch. The other ten SDK cases cover a
short frame header, log levels, malformed timestamps, closed loggers,
unexpected exceptions and cleanup.

## What the extra cases cover

The new [socket cases](socket_cases.py) import the real supervisor and check
its file path. They run separately from the original experiment.
OpenAI Codex assisted with these review checks.

- One case uses the supervisor's selector with four local socket pairs.
  It checks per-stream order, a split UTF-8 character, blank lines, replacement
  of invalid bytes, fragmented JSON, unterminated records and closure of all
  four readers. The process tracker simulates a waiting child.
- Two cases compare every byte and line boundary against the writer's records.
  One sends a single 8 MiB line and the other sends 20,000 short lines. Both
  check seed delivery, nonblocking reads, an unterminated tail and repeated EOF.
- As a negative control, a separate disposable copy omits final delivery on EOF.
  All three cases caught the dropped records. The selector received six of nine
  log events. The stream checks saw two of three and 20,001 of 20,002 records.

The [differential replay](../equivalence.py) matched all 22,500 traces on
the new export. The [probe](../probe.py) measured these logical byte counts
with 4 KiB reads. Both tools compile the reader function in isolation.

| Input | Search spans on main | Search spans with patch | Slice bytes on main | Slice bytes with patch |
|---|---:|---:|---:|---:|
| 20,000 short lines | 4,093,696 | 4,000,000 | 48,867,712 | 8,093,696 |
| 1 MiB line | 134,742,016 | 1,048,576 | 2,097,152 | 2,097,152 |
| 8 MiB line | 8,594,128,896 | 8,388,608 | 16,777,216 | 16,777,216 |

These counts describe calls to `find` and bytearray slices. They cannot
predict elapsed time or memory use. The reader still buffers a full line.
This run excludes the full supervisor suite, a running Airflow deployment,
remote logging, Breeze and upstream CI. It makes no claim about fixing
the intermittent loss reported in [issue 66158](https://github.com/apache/airflow/issues/66158).
See the [original review notes](../README.md) for attribution and timing limits.

## Replay

Use Linux, Bash, Git, GNU coreutils, uv and a prepared Airflow test environment.
Set `UV_PROJECT_ENVIRONMENT` to its absolute path. Set `RUFF_ENV` if Ruff is
in a separate environment. The [checks](checks.log) list the tested versions.
The runner reads the commit from a local Airflow clone and works offline.
It uses `uv run --project … --no-sync` and imports only the upstream logging
fixtures needed by this selection. Use a new output path outside the checkout.

```bash
# Run in this directory. AIRFLOW_CHECKOUT must contain commit 652d7267.
scratch=$(mktemp -d)
bash replay.sh "$AIRFLOW_CHECKOUT" "$scratch/results"
```

The script verifies the original file hashes, the expected scan failure,
the passing counts and the deliberate EOF failure. It leaves the detailed
pytest logs and the isolated source trees in the output directory.
