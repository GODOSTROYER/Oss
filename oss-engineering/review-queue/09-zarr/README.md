# Zarr · reduce worker submissions for raw format 2 chunks

**Paused handoff · rank 9 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84](https://github.com/zarr-developers/zarr-python/tree/57ba26fc3193c6fc3e6e0d6b58860f4d0e31ca84).

## Evidence at the pause

2,768 codec and pipeline tests passed, with 33 skips and two expected failures. The original failed eight of 13 focused tests. A separate CPU LocalStore comparison matched NumPy for 26 arrays, with all 100 stored chunks, metadata and eight truncated-read errors matching across trees. Custom buffers and dtype conversions stayed on workers.

**Unresolved responsiveness regression.** In six paired stress runs, the largest timer gap for repeated F-order writes worsened in every pair. The median paired ratio was 3.11. These direct batches use 32 chunks four times at 1 MiB minus four bytes. The [measurements](measurements.json) cover the current guard. [Earlier timings](earlier-measurements.json) predate the guard for custom buffers and conversions.

## Remaining work

Reconsider the write path. Test a smaller cap, require matching memory order, or retain only the read optimization. Repeat controls for compression, filters, C/F conversion, casts, custom buffers and both sides of any new threshold. Check the real pipeline alongside direct batches before drawing conclusions.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use Python 3.12, NumPy 2.5.5, numcodecs 0.18.0, the project test dependencies and local asyncio sockets. Generate `src/zarr/_version.py` in both trees before replay. The local checkouts used the matching generated version file.

```bash
python "$CASE/compat.py" "$BASE" "$AFTER"
(cd "$AFTER" && PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p pytest_asyncio.plugin -o addopts= tests/test_codecs tests/test_codec_pipeline.py tests/test_decode_limit.py)
for tree in "$BASE" "$AFTER"; do
  PYTHONPATH="$tree/src" python "$CASE/responsiveness.py" --counts
done
for probe in responsiveness probe; do
  python "$CASE/../paired.py" "$OUT/$probe.json" "env PYTHONPATH=$BASE/src python $CASE/$probe.py" "env PYTHONPATH=$AFTER/src python $CASE/$probe.py"
done
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
