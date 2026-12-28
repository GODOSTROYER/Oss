# Ray v1 · batch repeated resource demands

**Paused handoff · rank 16 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [b0190aefc5fe90096a76fa2a5ed05464aab42206](https://github.com/ray-project/ray/tree/b0190aefc5fe90096a76fa2a5ed05464aab42206).

## Evidence at the pause

The original stock suite passed 60 tests. The candidate passed 67. Both reported 322 warnings, including six background mock thread JSON exceptions and datetime deprecations. The saved suite summaries retain the module hashes, warnings and totals. The focused run with warnings promoted to errors passed all seven tests after the patch. Two work-count tests failed before it.

The [differential check](differential.py) matched 10,009 cases, including 2,001 strict-spread cases and 187,284 custom-scorer calls. For 1,000 identical bundles, fit checks changed from 1,002,000 to 3,003. With 500 distinct demands the count stayed at 251,000 and the median paired CPU ratio was 1.11. A loaded baseline run also failed a wall-clock assertion. The count comparisons are stronger evidence.

## Remaining work

Credit dentiny's proposal in [issue 63812](https://github.com/ray-project/ray/issues/63812). Confirm that maintainers want more work on v1 before offering a change. Review partial tails, head limits, custom scorers, floats, type identity and the unchanged distinct case. Recheck warning sources with the full Ray test environment.

## Resume

Use the [checkout instructions](../README.md#replay) first. Follow the [shared Ray setup](../RAY.md) for the matching wheel, isolated home and test runner before running these commands.

```bash
selector='test_repeated_demand or test_bin_pack_revisits or test_equal_integer_and_float_demands or test_batch_after_mixed_demands'
python "$CASE/../ray_run.py" 16 "$BASE" --tests "$AFTER" -k "$selector" -W error
python "$CASE/../ray_run.py" 16 "$AFTER" -k "$selector" -W error
python "$CASE/../ray_run.py" 16 "$BASE"
python "$CASE/../ray_run.py" 16 "$AFTER"
module=python/ray/autoscaler/_private/resource_demand_scheduler.py
python "$CASE/differential.py" "$BASE/$module" "$AFTER/$module" --cases 10000
runner="python $CASE/../ray_run.py 16"
python "$CASE/../paired.py" "$OUT/measurements.json" "$runner $BASE --probe $CASE/workload.py" "$runner $AFTER --probe $CASE/workload.py" --cpu 1
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
