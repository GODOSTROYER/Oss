# Ray v2 · copy scheduling nodes only on mutation

**Paused handoff · rank 23 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [b0190aefc5fe90096a76fa2a5ed05464aab42206](https://github.com/ray-project/ray/tree/b0190aefc5fe90096a76fa2a5ed05464aab42206).

## Evidence at the pause

633 tests passed across four v2 modules. With the new tests on the original tree, 632 passed and the exhausted-node reuse check failed. Both [trace runs](differential.py) produced the same digest across 1,006 cases, 3,036 groups and 1,723 failed placements retried on the same context. Generated action IDs and request timestamps were normalized. The records include 251 resize cases and 252 replica cases.

For 500 busy nodes and 40 groups, the measured deep-copy count fell from 23,440 to 2,120. A separate warm-up counts reconstructed scheduling nodes via CPython internals. The resize control had a slower pair. The replica case also counts shallow copies.

## Remaining work

Review ownership of borrowed nodes, label changes on pending siblings, resize isolation and context reuse after failed trials. Check overlap with [PR 68679](https://github.com/ray-project/ray/pull/68679) and find an affected user before raising an upstream proposal. This finding came from the [v1 investigation](../../research/dossiers/ray-63812.md).

## Resume

Use the [checkout instructions](../README.md#replay) first. Follow the [shared Ray setup](../RAY.md) for the matching wheel, isolated home and test runner before running these commands.

```bash
python "$CASE/../ray_run.py" 23 "$BASE" --tests "$AFTER"
python "$CASE/../ray_run.py" 23 "$AFTER"
for side in base after; do
  python "$CASE/../ray_run.py" 23 "$OUT/$side" --probe "$CASE/differential.py" --cases 1000 --trace "$OUT/$side.jsonl"
done
cmp "$OUT/base.jsonl" "$OUT/after.jsonl"
runner="python $CASE/../ray_run.py 23"
python "$CASE/../paired.py" "$OUT/measurements.json" "$runner $BASE --probe $CASE/workload.py" "$runner $AFTER --probe $CASE/workload.py" --cpu 1
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
