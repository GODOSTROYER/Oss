# Ballista · measure pipelined shuffle fan-out under backpressure

**Ready for owner review** · Rank 15 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [1cbfa362ad19687112d5c57f682ffda30b5c555f](https://github.com/apache/datafusion-ballista/tree/1cbfa362ad19687112d5c57f682ffda30b5c555f)

The [progress probe](queue-progress/) repeated 400 observations on two
Ballista revisions. With the first queue full, the ordered writer sent
no rows to the ready peer before the first reader resumed. A two-write
experiment sent four. Both stalled with two full queues. The benchmark
is the candidate for review. The experimental writer remains a control.
Draft [PR 2809](https://github.com/apache/datafusion-ballista/pull/2809)
changes the same benchmark for staged compression. The [file comparison](queue-progress/compare-2809.log)
found four conflicts, so coordinate the benchmark edits.

## Draft for discussion

Extend `shuffle_bench` so a reviewer of [Ballista #2674](https://github.com/apache/datafusion-ballista/issues/2674) can vary the number of inputs, the hash column, queue capacity and delay on one consumer. Report rows, batches and the last batch length per output when `--partition-stats` is requested. Check row totals for each writer. Use the reader's directory listing rules for the Parquet metadata count, including Hive partitions.

A separate pipelined test compares each delivered row, key and destination against its expected partition, including the final partial batch. The benchmark itself checks counters. Equal totals alone cannot exclude a duplicated and a dropped row. The changes are confined to the benchmark and tests. The production writer design remains open.

The Hive test gives the root, partition and ignored file one, three and eight rows respectively. Only the intended pair sums to four. An empty sibling checks the size filter.

Use local paths and nonempty, lowercase `.parquet` files with one consistent schema. The metadata pass takes the first sorted file’s schema. A reader may merge schemas. URL and glob inputs are outside this check.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

With PyArrow 27.0.0, the [generator](fixtures.py) wrote four Parquet files with 16 row groups each. We checked all 64 groups and 524,288 rows. For DataFusion 56 on x86-64 with this fixture, the expected counts on output zero of 16 are 32,767 for consecutive IDs, 278,527 for the half-hot column and 524,288 for the constant column. Some ordinary keys also reach output zero in the half-hot case.

Ten [checker tests](test_check.py) passed, including misrouting with an unchanged total, empty peers and a partial tail. The native debug build ran all [nine cases](replay.sh). The checker validated 128 triples of row counts, batch counts and final batch lengths across eight pipelined runs. The [summary](checked.json) records the counters for output zero and the number of outputs checked. The [matrix logs](checks.zip) contain every triple. The limited case delivered sixteen full batches of 8,192 and a seven-row tail on output zero. Its 15 peers stayed empty. The half-hot input delivered 278,527 rows to output zero under all three queue and delay settings. Four active inputs indicate nonempty streams. The counts do not establish parallel execution.

All seven invalid configurations returned the expected errors. Both writers read a single file and preserved markers at the output root and inside `task_0`. Changing one byte in a page of the varying skew key made each writer report a missing page type. An earlier attempt to corrupt the constant column could still succeed, so it was unsuitable for this check. In the debug build the two read failures raised panics and exited with status
101 before producing a results block. See `15-controls.log`.

Both targeted native tests passed. The 23-row core test compared sorted
row IDs, keys and destinations, batch sizes and cumulative Arrow byte
counts across three inputs and three outputs. The readers waited for
12 rows of progress. The Hive test matched the intended four rows.
See `15-regression-tests.log`. The first matrix's exit statuses and
commands are in `15-replay-status.log`. We reran the nine cases and all
11 controls with the same debug binary. All 128 partition triples and
the sort totals matched the independent check again. See
`15-native-recheck.log`.

To recheck the recorded results, extract `checks.zip`, set `EXTRACTED` to the extracted directory, change into that directory and run
`python3 -B "$CASE/check.py" --matrix all --require-partition-stats 15-matrix-*.log`.
The [independent partition check](verify_partitions.py) read all fixture rows
and recomputed their destinations under DataFusion 56 and foldhash 0.2.0 on
x86-64. It matched all 128 output triples and the sort totals. To rerun it
with the archived logs, generate a fresh fixture in an empty directory and
pass that directory and the extracted checks to the script.

```bash
python3 "$CASE/fixtures.py" "$OUT/recheck-keys"
python3 "$CASE/verify_partitions.py" "$OUT/recheck-keys" "$EXTRACTED"
```

The recorded single iterations are for accounting checks. They do not support performance comparisons.

## Owner decision

Confirm that benchmark and regression coverage is useful as its own contribution. The native replay checks delivery and accounting. It does not establish a speedup or quantify queue waits, contention or peak memory. Multiple queue slots can retain batches beyond the configured pool. The last-batch counter adds one field per pipelined output and one update per batch even when printing is disabled.

## Replay

Follow the [checkout instructions](../README.md#replay). Use Rust 1.101.0, protoc, Python 3.10+, GNU timeout and PyArrow. Keep the fixture and logs in fresh directories. These commands run a debug build. Use optimized builds on a quiet machine for a later timing study.

```bash
(
  set -e
  cd "$AFTER"
  export CARGO_TARGET_DIR="$OUT/ballista-target"
  cargo build --locked -p ballista-benchmarks --bin shuffle_bench
  cargo test --locked -p ballista-core skewed_hash_exchange_flushes_every_input_after_backpressure
  cargo test --locked -p ballista-benchmarks --bin shuffle_bench metadata_matches_scan_with_hive_directories
  (cd "$CASE" && python3 -B -m unittest -v test_check)
  bench="$CARGO_TARGET_DIR/debug/shuffle_bench"
  python3 "$CASE/fixtures.py" "$OUT/keys"
  TIMEOUT_SECONDS=600 bash "$CASE/replay.sh" "$bench" "$OUT/results" "$OUT/keys"
  python3 -B "$CASE/verify_partitions.py" "$OUT/keys" "$OUT/results"
  TIMEOUT_SECONDS=600 bash "$CASE/errors.sh" "$bench" "$OUT/keys/part-0.parquet" "$OUT/error-controls"
)
```

Check the selected test names in Cargo's output. The [error controls](errors.sh) check seven invalid configurations and the default output on two successful single-file runs. They repeat both writers on a copy with a damaged page, checking for a read failure and preservation of both markers. The [matrix checker](check.py) requires the reported partition counts and writes the validated result to `checked.json`.
