# Zarr format 2 on 0627deec

This is a replay of the cooperative change against [0627deecb24f2c51db3a792525965c535e9b69e2](https://github.com/zarr-developers/zarr-python/tree/0627deecb24f2c51db3a792525965c535e9b69e2). The existing `cooperative/cooperative.diff` applied unchanged and produced the same files as applying `change.diff` followed by `cooperative/extra.diff`.

The [recorded checks](checks.log) show the base failed ten worker-dispatch assertions. The inline patch left one failure where a fused call returned before a pending cancellation. All 21 focused cases passed with the cooperative patch. These are included in the expanded codec and pipeline suite with 3,364 passes, 34 skips and two expected failures. A separate selection passed 18 more tests for buffers, registry entry points and concurrency.

The 12 files changed since the previous pin include `src/zarr/core/array.py`. Both new parameterized append tests passed all 104 cases on a separate copy of the cooperative build. They exercise negative axes and invalid dimensions through sync and async APIs. Together the three disjoint selections passed 3,486 cases. The append tests cover compatibility and use the project’s default codecs.

## Cancellation with several simultaneous views

[The additional probe](in_flight.py) checks sparse batches of 37 and 128 slots. Every fifth slot is missing, starting at zero. The probe queues a callback from the first successful decode, records views completed before that callback and verifies the whole batch on a second read. Each present result must keep its NumPy view, values, dtype and position. Missing slots must stay empty.

| Decode path | Inline | Cooperative |
| --- | --- | --- |
| Codec | 29 or 102 views before cancellation | 2, 4 or 8, matching concurrency |
| Batched, seven slots per group | 5 views before cancellation | 2, 4 or 5, capped by the five present slots in the first group |
| Fused | All 29 or 102 views returned before cancellation | Cancelled after one view |

The [36 observations](in-flight.log) use the default CPython event loop and Fortran-order Int32 data. They extend the existing concurrency-one probe. Counts reflect this scheduling order. They provide no wall-clock guarantee or interruption of a synchronous operation.

## Timing

In the final replay, the cooperative path used less CPU than the original in 68 of 72 paired comparisons. Across the six workloads, median paired CPU ratios ranged from 0.177 to 0.580 against the original and from 1.219 to 2.576 against inline. Those comparisons include the extra cancellation point. The measurements used one logical CPU on a busy shared host, with each ordering tried twice. They describe in-memory decodes only. Worker submissions and equality checks give stronger evidence of the intended behavior than wall time.

## Replay

Use a Git clone containing the exact commit, the `09-zarr` review directory, and the project test environment with local asyncio sockets. The recorded run used Python 3.12.14, NumPy 2.5.5, numcodecs 0.18.0, pytest 9.2.0, pytest-asyncio 1.5.0, Hypothesis 6.179.0, coverage 7.18.1 and Ruff 0.17.8. Install Zarr 3.5.0 for the generated `_version.py`. The script copies the tested source from Git and leaves the checkout unchanged.

From this directory, use a fresh output path outside any Git tree.

```bash
checkout=/path/to/zarr-python
case_dir=/path/to/09-zarr
scratch=$(mktemp -d)
bash replay.sh "$checkout" "$case_dir" "$scratch/run"
python -IB check_views.py "$scratch/run/in-flight.log"
(
    cd "$scratch/run/results/cooperative"
    export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="$PWD/src"
    python -B -m pytest -q -p pytest_asyncio.plugin -o addopts= \
        tests/test_array.py::test_append_axis \
        tests/test_array.py::test_append_rejects_invalid_axis_or_shape
)
python -IB "$case_dir/cooperative/timings.py" --file timings.csv | diff -u summary.log -
```

The [view checker](check_views.py) recreates the expected schedule for this event loop. Run it without arguments to check the saved report. The final command independently recomputes [the summary](summary.log) from the [saved trials](timings.csv). AI assistance was used for these checks and documentation. The original owner review guidance still applies.
