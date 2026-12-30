# Airflow PR 80068 · Check a warm Dag's source after a bundle move

**For the PR author's review** · [Supplement](warm-path.diff) · [Failing example](../model-refresh/discussion/prewarmed-move.diff) · [Results](checks.log) · [Replay](replay.sh)

This experiment builds on [aashish254's PR 80068](https://github.com/apache/airflow/pull/80068)
at [`03a2ae58`](https://github.com/apache/airflow/tree/03a2ae587f94092ebec7bd076781618143d939d3).
The PR introduces the latest-Dag cache hit and its existing metric tests.
The supplement checks whether a cached Dag still points to the right source.
It belongs with the PR discussion. The [standalone model fix](../model-refresh/)
works independently. Both pieces belong to the same review item.

## What changes

`SerializedDagModel.hash` deliberately excludes `fileloc` and `bundle_name`.
A Dag with no task instances can move to another bundle while retaining its
version ID and hash. After a separate writer commits the move, a fresh model
reads `moved.py` while the PR's warm latest lookup can still return `first.py`.

The supplement adds one value to each private cache entry. For a latest
lookup it compares that value alongside the version and hash, using the row
the PR already fetched.

- For raw JSON, read the two excluded fields from the mapped dictionary.
- For compressed storage, compute a SHA-256 digest of the compressed bytes
  outside the cache lock. The digest takes 32 bytes plus Python object overhead.
  A change in representation can cause a conservative reload.
- A match reuses the Dag. A mismatch follows the PR's existing miss path.
  Version-specific lookups keep their current periodic hash check. An explicit
  lookup after a move can still see an old location until the latest lookup
  refreshes the cache or the entry is evicted.

An earlier timestamp-only experiment missed moves when both writes shared
a timestamp. The supplement reads the stored data directly. Like the PR, it
requires the session to have current mapped columns.

## Evidence

The [writer probe](../model-refresh/probe.py) checks two changes, two ways
to reload a retained row and four transitions between raw and compressed
storage. Each column counts fresh reads across 16 cases.

| PR head and additions | Reloaded row | Next latest read | Previously warm cache |
|---|---:|---:|---:|
| [Original PR](../model-refresh/records/pr-before.csv) | 0 | 0 | 8 |
| [Model fix only](../model-refresh/records/pr-after.csv) | 16 | 16 | 8 |
| [Supplement only](warm.csv) | 0 | 0 | 16 |
| [Both](both.csv) | 16 | 16 | 16 |

The supplement changed exactly the eight stale warm paths in each paired
comparison. A stale dictionary within a retained model still needs the
separate model fix.

The [clock checks](test_latest_controls.py) use three write times and all
four storage transitions. Each of the 12 cases failed at the stale file
location on the original PR and on the PR with only the model fix. All 12
passed with the supplement alone and all 12 passed with both changes.
A stable latest hit issued one SELECT, avoided payload decoding and
inflation, and returned the same Dag object. A version-specific read after
the refreshed latest lookup reused the corrected object.

| Complete selected test files | Serialized Dag | Dag bag | API helper | Task routes | Total |
|---|---:|---:|---:|---:|---:|
| Supplement only | 104 | 57 | 7 | 21 | 189 |
| Both changes | 108 | 57 | 7 | 21 | 193 |

The counts include the [original move diagnostic](../model-refresh/discussion/prewarmed-move.diff).
The supplement adds six cases to the PR's cache miss test for file and bundle
changes under matching hashes.

## Added CPU work

The [measurement](cost.py) uses the actual helper and synthetic Airflow Dags
with 0, 128 or 512 random bytes per task encoded as hex in the documentation.
The paired values show the [first](cost.csv) and [second](cost-repeat.csv)
runs. Compressed sizes varied slightly. Times are medians of seven rounds
in microseconds of process CPU per call. The last
column times decompression and JSON parsing as a reference. A cache hit avoids
that work in both the PR and supplement.

| Tasks | Compressed bytes | Raw field lookup | Compressed digest | Inflate and parse |
|---|---:|---:|---:|---:|
| 10 | 675 / 680 | 1.21 / 0.62 | 2.26 / 2.1 | 74.66 / 126.77 |
| 100 | 17,380 / 17,386 | 0.69 / 0.87 | 14.4 / 40.55 | 1,285.32 / 1,645.9 |
| 500 | 304,529 / 304,533 | 1.12 / 0.64 | 596.08 / 233.33 | 18,698.48 / 13,390.91 |

The digest scans the compressed payload once. Its cost grows with compressed
size, so the author should weigh the extra work on large Dags. These local
measurements varied during concurrent builds. They exclude database I/O,
full Dag reconstruction, cache locking and request latency.

## Replay

Use the [model test environment](../model-refresh/README.md#replay) and a
checkout containing the exact PR commit. The clock controls and CPU sample
also use `time-machine`. Run the commands from this directory.

```bash
set -euo pipefail
scratch=$(mktemp -d)
FULL=1 bash replay.sh "$AIRFLOW_CHECKOUT" "$scratch/replay"
bash controls.sh "$scratch/replay" "$scratch/controls"
```

Omit `FULL=1` to exercise the Dag bag, API helper and task routes only.
The [controls](controls.sh) work on separate copies of the modules.
Both runners expect the demonstrated failures on the two PR variants that
lack the supplement. The control runner records one CPU sample table per
invocation. Run `python3 -B check.py` here with Python 3.10+ to verify the
saved matrices and timing tables. The [checker](check.py) uses only the
standard library.

These results cover SQLite and selected fixtures outside Breeze. PostgreSQL,
MySQL, documentation builds and upstream CI remain unverified. OpenAI Codex
assisted with this supplement and the local checks.
