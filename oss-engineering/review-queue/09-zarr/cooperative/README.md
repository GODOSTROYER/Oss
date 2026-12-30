# Zarr format 2 · preserve cancellation between raw views

Use [cooperative.diff](cooperative.diff) on [57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84](https://github.com/zarr-developers/zarr-python/tree/57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84). It includes the read optimization, changelog entry and tests. If [the earlier inline patch](../change.diff) is already applied, use only [extra.diff](extra.diff). The two routes produce identical files.

## Why yield after each view?

The inline codec can finish without handing control back to the event loop. In the opt-in fused pipeline, an entire call to `await pipeline.decode(...)` could finish while its cancellation callback waited. The updated codec calls `await asyncio.sleep(0)` after constructing each eligible raw NumPy view. This adds one scheduling point without submitting a worker job. All writes, custom codecs and other fallback paths keep their existing dispatch.

The [probe](cancellation.py) schedules a cancellation callback from the first successful synchronous decode. It sets `async.concurrency` to one and tries batches of 1, 8, 128 and 4,096 views. Each run checks a subsequent decode. The [36 observations](cancellation.log) include these results for 4,096 views.

| Async decode path | Base | Inline | Cooperative |
| --- | --- | --- | --- |
| V2 codec | Cancelled after 1 | Cancelled after 4,096 | Cancelled after 1 |
| Batched pipeline, batch size 1 | Cancelled after 1 | Cancelled after 1 | Cancelled after 1 |
| Fused pipeline | Cancelled after 1 | Returned all 4,096 | Cancelled after 1 |

This tests async decode calls directly. More concurrency may allow several decodes to start before cancellation. Yielding cannot interrupt an individual synchronous operation or stop a worker that is already running.

## Verification

* The [test results](checks.log) include 21 focused passes and 3,364 passes, 34 skips and two expected failures across the broader codec and pipeline suite. The new fused cancellation test passed on the base and failed on inline. The base also failed ten worker-dispatch tests as expected.
* The focused suite covered all nine added executable codec lines and both outcomes of both new branches. Ruff checked the two changed Python files.
* The [LocalStore comparison](../compat.py) matched 26 arrays, 100 stored chunks, metadata and eight short-read errors. The [view probe](../views.py) checked 58 shared read-only views, 16 dtypes, ordering, fallback and recovery.
* Worker submissions fell from 233 to zero on raw reads. The 128 filtered or compressed reads and 361 writes retained their submissions. The cooperative counts match the [inline counts](../after-counts.json) for every workload.

## Timing tradeoff

The [216 timed samples](timings.csv) use one event loop, a shared pipeline implementation and a single worker on one logical CPU. The [collector](timings.py) verifies the three codec source hashes. It warms up each version, then runs all six execution orders twice per workload. Each sample times the whole workload. Afterwards the collector checks dtype, values and memory sharing with the source buffer.

Across the six workloads, median paired CPU ratios were 0.184–0.444 against base and 1.055–1.622 against inline. The yield costs CPU relative to inline while retaining a substantial reduction against base in these trials. The [summary](summary.log) shows median CPU and elapsed microseconds, paired ratios and the number of rounds where the cooperative time beat base. Timings come from a shared build host. They measure these in-memory decodes only. The earlier array and write measurements in the [parent package](../README.md) apply to the earlier patch.

## Replay

Use the [parent environment](../README.md#replay), including the Zarr 3.5.0 wheel for its generated version file and coverage 7.18.1. Start in this directory. Set `BASE` to the clean pinned checkout from the [checkout instructions](../../README.md#replay). The script copies the relevant files to a fresh directory outside the checkout and checks both patch routes. It runs the focused positive and negative tests, coverage, cancellation, compatibility, dispatch counts and timings. `FULL=1` adds the expanded suite.

```bash
python3 -B timings.py | diff -u summary.log -
scratch=$(mktemp -d)
FULL=1 bash replay.sh "$BASE" "$scratch/replay"
```

The first command needs only Python 3.10+ and the saved CSV. A fresh replay writes new timings in the scratch directory. For the same CPU restriction on Linux, use `FULL=1 taskset -c 1 bash replay.sh "$BASE" "$scratch/replay"` if CPU 1 is available.

AI assistance was used for the patch, tests and measurements. Follow the [owner review and communication guidance](../README.md#owner-decision).
