# Zarr · Cancellation checks for PR 4780

[Tests only](tests-only.diff) · [PR supplement](checkpoint.diff) · [Checks](checks.log) · [Replay](replay.sh)

The primary item for owner review is the self-contained regression test on
[main `0627deec`](https://github.com/zarr-developers/zarr-python/tree/0627deecb24f2c51db3a792525965c535e9b69e2).
The patch adds one test module and leaves production code untouched.
Both cases pass on main and fail on [PR 4780](https://github.com/zarr-developers/zarr-python/pull/4780)
at [`c889a06e`](https://github.com/zarr-developers/zarr-python/tree/c889a06e82fc34cbd62665af4300b770c8d34887).

Jay Christie authored the PR’s inline reads and small writes. Its actual
parent is [`aecf8c5f`](https://github.com/zarr-developers/zarr-python/tree/aecf8c5fc06332046e1c29d33d7eba0e99a6ba79).
The replay also applies the PR’s three-file delta locally to the newer main
snapshot. Those three files match the PR head byte for byte.

| Sources | Log key | Cancellation | Existing `test_v2.py` |
|---|---|---:|---:|
| PR parent | `parent` | 2 passed | Outside selection |
| Main | `target` | 2 passed | Outside selection |
| PR head | `inline` | 2 failed | 95 passed |
| PR head plus checkpoint | `cooperative` | 2 passed | 95 passed |
| Main plus PR delta | `projected` | 2 failed | 95 passed |
| Main plus PR delta and checkpoint | `adjusted` | 2 passed | 95 passed |

## What the tests catch

The fused pipeline awaits each chunk in a loop. For raw v2 chunks the PR
can finish a whole batch without suspending. Each case queues a cancellation callback
just behind the first step of an eight-chunk batch. The PR finishes the task
before the queued callback can interrupt it. This affects both decode and
small encode.

The [three-line supplement](checkpoint.diff) applies on top of PR 4780.
It adds `await asyncio.sleep(0)` before each inline operation, which gives a
queued cancellation a chance to run. It retains the PR’s worker dispatch and
1 MiB input threshold. It adds one scheduling point per inline operation and
does not interrupt synchronous work already in progress. The checks measure
scheduling and correctness. They do not estimate throughput.

## Checks beyond the two tests

- The [read replay](../current/in_flight.py) matched all 36 expected results
  across the codec, batched and fused pipelines. In each of six fused cases,
  the first view queued cancellation. The PR completed all 29 or 102 real
  chunks before the callback ran. With the supplement, each stopped after one.
- The [write replay](writes.py) observed the same pattern in eight fused
  cases per build. It covers C and Fortran order, absent and empty filters,
  and two sizes of sparse batches. A fresh replay after each attempt checked
  missing slots, order and bytes.
- At 1 MiB minus one byte, exactly 1 MiB and 1 MiB plus one byte, both builds
  made 0, 0 and 1 worker calls for encoding in each order. All 12 raw
  decodes shared memory with the encoded buffer and made no worker calls.
- Both added checkpoints executed under coverage. The expanded PR run passed
  3,350 cases including the two new ones. The 34 skipped cases concerned
  optional codecs or backend capabilities. The two expected failures
  involved unavailable PCodec and ZFPY implementations. The totals overlap
  the focused runs.

Jay Christie’s [PR 4783](https://github.com/zarr-developers/zarr-python/pull/4783)
at [`b9d7c6ab`](https://github.com/zarr-developers/zarr-python/tree/b9d7c6ab7ef48129782d8dbd8f0d57f4a8a23376)
changes `_encode_sync` to avoid a copy for eligible NumPy arrays. PR 4780
chooses where that method runs. The checkpoint affects when it runs. Both
test cases passed on PR 4783 in a separate export from the same parent.
A combined build would need fresh checks for aliasing, input lifetime and
the cost of the threshold.

## Replay

The test patch applies directly to any listed revision. Run
`just test tests/test_codecs/test_v2_cancellation.py` in a prepared Zarr
tree after applying it. The supplement is separate and needs the inline
branches from PR 4780.

For the complete offline comparison, use a local clone containing main,
the PR head and its parent. From this directory, use the existing
[review environment](../current/README.md#replay) with pytest-asyncio, coverage.py
and Ruff. The [log](checks.log) lists the tested package versions.

```bash
scratch=$(mktemp -d)
FULL=1 bash replay.sh "$ZARR_CHECKOUT" "$scratch/results"
python -IB ../current/check_views.py "$scratch/results/reads.log"
```

The runner creates disposable exports and uses the installed Zarr
wheel’s generated version file. It also reuses the earlier C and Fortran
view tests and the [recorded read matrix](../current/in-flight.log).
Omitting `FULL=1` skips the expanded suite. Testing used local CPU buffers
and the standard asyncio event loop.

This is internal, AI-assisted evidence for owner review. The
[project guidelines](https://github.com/zarr-developers/zarr-python/blob/0627deecb24f2c51db3a792525965c535e9b69e2/docs/contributing.md#ai-assisted-contributions)
ask contributors to review and understand each line and write any upstream
communication in their own words. No upstream messages or changes were sent.
