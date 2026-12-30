# Airflow · Copy the unfinished log line once per read

**Ready for owner feedback on PR 80165** · Rank 14 · [All contributions](../HANDOFF.md) · [Test and follow-up](tail/)

**Source** · apache/airflow [b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1)

[PR 80165](https://github.com/apache/airflow/pull/80165) already avoids
repeated searches for newlines. It still copies the remaining bytes
after each complete line. The [new test](tail/test.diff) failed on main
and on the PR. The [follow-up for that PR](tail/on-80165.diff) passed all
23 selected tests and matched 22,500 traces. It preserves the author's
scan optimization. Discuss this narrower addition with the author.

On 20,000 short lines, the total length of bytearray slices fell from
48,867,712 to 8,093,696 bytes on both main and the PR. The
[main adaptation](tail/once.diff) passed all 22 selected tests.
The [replay](tail/) isolates copying from scanning.

## Local comparison

The original experiment combined the two optimizations.

[Original change](change.diff) · [Tests](checks.zip) · [Samples](measurements.json) · [Investigation](../../research/dossiers/airflow-66158.md)

On [652d7267](current/), the earlier patch passed 22 selected SDK tests
and three checks using real socket pairs. All 22,500 differential traces
matched. The scan test measured 65,542 searched bytes with the patch
and 33,593,350 on the original reader. This checks how much work the
reader does. Process shutdown and end-to-end log loss are separate issues.

## Earlier draft

**Avoid repeated scans and tail copies in the Task SDK socket reader**

The socket reader searches the whole buffered prefix each time another fragment
arrives. Keep a cursor at the first unsearched byte and advance a separate line
start as the consumer receives complete lines. Copy the remaining tail once per
read. Advance the persistent cursor only when processing succeeds. Clear it before passing the mutable tail to the consumer on EOF.
This keeps delivery order, seed data, early consumer termination and close-handler
ownership intact.

AI assistance was used for the implementation, tests, benchmarks and draft.

## Verified locally

- The Task SDK reader test class passed **12 tests** with the patched supervisor.
  The clean supervisor failed the new scan assertion. The 65,536-byte record plus
  six seed bytes required 33,593,350 bytes of search spans before and 65,542 after.
  A synthetic retry checks a consumer that clears the final buffer and raises
  `BlockingIOError`. It preserves callback behavior when retried with new data.
  A real socket cannot supply more bytes after EOF.
- [Differential replay](equivalence.py) matched 22,500 traces across 2,500 seeded
  inputs, nine consumer behaviors, socket errors, repeated EOF and reads after EOF.
  The test class imports the SDK. The replay and [probe](probe.py) compile the
  reader function from each checkout in isolation.
- With 4 KiB reads, the total search span for one 8 MiB line fell from 8,594,128,896
  to 8,388,608 bytes. Median process CPU fell from 523 to 23 ms over six pairs.
  The 1 MiB line also improved in all six. For 20,000 short lines the candidate
  consumed more CPU in two pairs. Timing ratios ranged from 0.54 to 2.70 there,
  too noisy to promise a short-line improvement. The spans count the bytes
  offered to `find` up to each match. They do not measure memory traffic.
  The CPU measurements ran alongside other builds.

**Scope of the earlier proposal.** This changes reader performance. The reader
still accumulates a whole line. The probe excludes kernel latency, JSON handling,
log sinks and task completion. It cannot show that the intermittent log loss in
[#66158](https://github.com/apache/airflow/issues/66158) is fixed. Coordinate
with the separate [trigger finalization work](https://github.com/apache/airflow/pull/79253).
Credit korex-f’s [earlier cursor change](https://github.com/apache/airflow/pull/71669).
That closed proposal also changed EOF behavior. The earlier combined patch keeps the
existing EOF behavior.

## Replay

Follow the [checkout instructions](../README.md#replay). Use a prepared Airflow
Task SDK test environment with `UV_PROJECT_ENVIRONMENT` pointing to it. The
recorded run used Python 3.12.14, the Airflow 3.4.1 and SDK 1.4.1 dependency
sets, pytest 9.2.0 and sources from the pin. It used the existing
[overlay script](../../investigations/airflow-66158/setup_overlay.sh) to combine
the two source trees. It exercised the reader class with local socket pairs.
Breeze and the full supervisor module were outside this run.

```bash
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__UNIT_TEST_MODE=True AIRFLOW_HOME="$OUT/airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$AIRFLOW_HOME/dags"
cd "$AFTER/task-sdk"
reader_run() { uv run --project "$AFTER/task-sdk" --no-sync python "$@"; }
# Run the same patched test file against both source versions.
for tree in "$BASE" "$AFTER"; do
    overlay="$OUT/overlay-$(basename "$tree")"
    bash "$CASE/../../investigations/airflow-66158/setup_overlay.sh" "$tree" "$overlay"
    PYTHONPATH="$overlay:$AFTER/devel-common/src:$PWD/tests" reader_run -m pytest \
      -p pytest_mock -p pytest_asyncio.plugin -q --noconftest -o addopts= \
      tests/task_sdk/execution_time/test_supervisor.py::TestMakeBufferedSocketReader
done
reader_run "$CASE/equivalence.py" "$BASE" "$AFTER"
reader_run "$CASE/../paired.py" "$OUT/reader.json" \
  "python $CASE/probe.py $BASE" "python $CASE/probe.py $AFTER" --cpu 3
```

Expect one failed test on the clean tree. Use a fresh output directory, and
keep the two checkout directory names distinct.
