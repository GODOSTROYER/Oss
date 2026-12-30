# Zarr · Keep fused raw v2 batches cancellable

**Ready for owner feedback on PR 4780** · Rank 9 · [All contributions](../HANDOFF.md) · [Tests](review-4780/tests-only.diff)

**Original base** · [57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84](https://github.com/zarr-developers/zarr-python/tree/57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84)

[PR 4780](https://github.com/zarr-developers/zarr-python/pull/4780) already
moves raw reads and small writes inline. The [two proposed tests](review-4780/)
exercise cancellation after a fused batch has started. They passed on main
and failed on the PR head. With one scheduling point in each inline branch,
the PR passed all 97 focused tests. The wider replay passed 3,350 tests
with 34 skips and two expected failures.

Review the tests first. The [small scheduling change](review-4780/checkpoint.diff)
is for that PR alone. Its 1 MiB write threshold is unchanged. Separate PR
[4783](https://github.com/zarr-developers/zarr-python/pull/4783) avoids
a copy when encoding. Both cancellation tests passed there independently.
Follow Zarr's guidance on personal review and communication.

## Local comparison

The following results cover the earlier read-only alternative.

[The replay on 0627deec](current/) passed 3,486 tests across three disjoint
selections, with 34 skips and two expected failures. All 36 sparse-batch
observations matched on two runs. The revised path delivered pending
cancellation on all six fused cases. The inline version completed instead.
The revised version used less CPU than stock in 68 of 72 fresh pairs.

The [cooperative version](cooperative/) was tested separately. It retains the
direct read of a contiguous buffer and yields to the event loop after
each eligible decode. The original inline version could finish an entire
fused batch before handling a pending cancellation. The revised version
stopped after the first chunk at all four tested batch sizes, including
4,096. The expanded suite passed 3,364 tests with 34 skipped and two
expected failures.

The [earlier measurements](cooperative/summary.log) cover six workloads.
The revised version used 18.4% to 44.4% of stock CPU time by median
paired ratio. Yielding cost 5.5% to 62.2% over the first inline version.
Treat these as local measurements. Review cancellation behavior first.

## Earlier draft

The [earlier patch](change.diff), [test archive](checks.zip) and
[paired results](measurements.json) below describe the original
inline experiment. Keep its timings separate from the revised measurements.

[Zarr Python #4293](https://github.com/zarr-developers/zarr-python/issues/4293) reports thread dispatch overhead. This change handles one common case directly on the event loop. The stock V2 codec can construct a view of contiguous, uncompressed, unfiltered CPU bytes for its built-in numeric, Boolean and time types. Subclasses, different buffers, other dtypes, filters, compressors and all writes keep their worker paths. This leaves the existing decoding and validation code in use.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The expanded codec and pipeline suite passed 3,363 tests, skipped 34 and reported two expected failures. All 20 focused tests passed. Ten failed on the original. The focused run covered all seven added executable lines in the codec and both outcomes of each new branch.

* The [LocalStore comparison](compat.py) matched NumPy for 26 arrays and matched all 100 stored chunks, metadata and eight short-read errors between revisions.
* [View checks](views.py) verified 58 read-only views across 16 dtypes, C and F layouts, byte orders and missing chunks. Four other dtype families and custom codecs ran on workers. The checks also covered truncated input, cancellation before the first chunk task started and a subsequent successful read.
* Seven raw read workloads dropped from 233 worker submissions to zero. All 128 filtered or compressed reads and 361 writes retained their worker submissions. The [count checker](check_counts.py) has seven tests. The [base](base-counts.json) and [candidate](after-counts.json) reports use relative source paths.
* In six paired [array runs](array-measurements.json), reading a 32-chunk F-order grid was faster in all pairs, with median after/base time of 0.58. In the [direct batches](measurements.json), repeated F-order reads had a median time ratio of 0.21. Their longest timer gap had a median ratio of 0.62 and worsened in two pairs. Repeated F-order writes took longer in all six pairs (1.47) despite the unchanged write path. In the [separate write-only run](write-control.json) they were slower in eight of ten pairs (1.40).

The [in-process check](write_interleave.py) verified identical source for both write methods and reused inputs and a worker pool. It also ran the original encoder against itself. Over 12 [interleaved pairs](interleaved.json) the candidate/original write time ratio was 0.55, while comparing the original to itself produced 1.66. The direction changed and even the identical-code control varied substantially. These measurements cannot establish a write regression or improvement.

A discarded [write experiment](write-experiment-measurements.json) ran some writes inline and increased the largest timer gap in every repeated F-order pair (3.11 median ratio). [Earlier measurements](earlier-measurements.json) also predate this patch.

## Owner decision

Zarr’s [contribution guide](https://github.com/zarr-developers/zarr-python/blob/57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84/docs/contributing.md#communication-must-be-your-own) requires personal review of every change. Write the proposal and replies in your own words. Use this draft for internal review only.

Keep the earlier read-only change as a comparison for PR 4780. The submission counts and output checks are the strongest evidence. Rerun the timer and mixed workloads on a quiet machine before drawing conclusions about latency or write throughput.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use Python 3.12, NumPy 2.5.5, numcodecs 0.18.0, the project test dependencies and local asyncio sockets. The run used pytest 9.2.0, pytest-asyncio 1.5.0, Hypothesis 6.179.0 and coverage 7.18.1. The replay used the generated version file from the installed `zarr==3.5.0` wheel in both trees. The first test run below should report ten failures and ten passes on the original. The candidate should pass all 20.

```bash
version_file=$(python -I -c 'from importlib.metadata import distribution; print(distribution("zarr").locate_file("zarr/_version.py"))')
for tree in "$BASE" "$AFTER"; do
  cp "$version_file" "$tree/src/zarr/_version.py"
done
focused() {
  (cd "$AFTER" && PYTHONPATH="$1/src" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p pytest_asyncio.plugin -o addopts= tests/test_codecs/test_v2_threading.py)
}
rc=0
focused "$BASE" > "$OUT/before-tests.log" 2>&1 || rc=$?
test "$rc" = 1 && grep -F '10 failed, 10 passed' "$OUT/before-tests.log"
focused "$AFTER"
python "$CASE/compat.py" "$BASE" "$AFTER"
python "$CASE/views.py" "$BASE" "$AFTER"
(cd "$AFTER" && PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p pytest_asyncio.plugin -o addopts= tests/test_codecs tests/test_codec_pipeline.py tests/test_decode_limit.py tests/test_v2.py tests/test_pipeline_parity.py tests/test_fused_pipeline.py tests/test_codec_pipeline_suite.py)
PYTHONPATH="$BASE/src" python "$CASE/responsiveness.py" --counts > "$OUT/base.json"
PYTHONPATH="$AFTER/src" python "$CASE/responsiveness.py" --counts > "$OUT/after.json"
python "$CASE/check_counts.py" "$OUT/base.json" "$OUT/after.json" --trees "$BASE" "$AFTER"
python -B "$CASE/test_check_counts.py"
for probe in responsiveness probe; do
  python "$CASE/../paired.py" "$OUT/$probe.json" "env PYTHONPATH=$BASE/src python $CASE/$probe.py" "env PYTHONPATH=$AFTER/src python $CASE/$probe.py"
done
python "$CASE/../paired.py" "$OUT/write-control.json" \
  "env PYTHONPATH=$BASE/src python $CASE/responsiveness.py --write-control" \
  "env PYTHONPATH=$AFTER/src python $CASE/responsiveness.py --write-control" --rounds 10
PYTHONPATH="$BASE/src" python -B "$CASE/write_interleave.py" "$BASE" "$AFTER" "$OUT/interleaved.json"
```
