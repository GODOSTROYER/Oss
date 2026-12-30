# Ray v2 · reuse unchanged nodes during scheduling trials

**Ready for owner review** · Rank 23 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [b0190aefc5fe90096a76fa2a5ed05464aab42206](https://github.com/ray-project/ray/tree/b0190aefc5fe90096a76fa2a5ed05464aab42206)

[Prior work](../upstream/ray/) already filters exhausted nodes and uses
shallow snapshots in gang search. The remaining change removes a full
copy inside `_try_schedule`. Candidate simulations still copy nodes.

The [local cluster replay](../16-ray-demand/cluster/) adds a workload with
24 pending tasks and four placement groups, plus cancellations and capacity
limits. All 18 comparisons preserved the scheduler's decisions. At cap 64
on the full queue, deep node copies fell from 30 to 22.

[Draft 67120](https://github.com/ray-project/ray/pull/67120) handles
placement groups spanning multiple hosts. It retains the pending-sibling
deep copy. Recheck ownership, labels and retries if that branch or the
[selector](https://github.com/ray-project/ray/pull/68678) and
[fallback](https://github.com/ray-project/ray/pull/68679) changes land.

## Draft for discussion

Placement-group trials repeatedly deep-copy exhausted scheduling nodes.
Use the context's shallow list snapshot. The best-node search already
copies the nodes it simulates. Make private copies before changing desired
capacity, trying a resize or editing a pending sibling's labels. Copy the
label mapping when that is the only mutation. Keep the original nodes for
failed trials and retries.

The key constraint is ownership. A result may still reference an unchanged
context node. Any later mutation must first make its own copy. The added
tests exercise exhausted-node reuse, resize capacity with and without a
resize in progress, and pending replica labels.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The [wheel-based replay](../RAY.md) passed 633 tests across four Python v2
test modules. With the new tests on the baseline scheduler, 632 passed and
the exhausted-node reuse assertion failed.

[Trace comparisons](differential.py) normalize generated action IDs and
request timestamps. For seed 63812 the full traces matched over 1,006
scenarios, 3,036 groups and 1,723 failed placements retried on the same
context. They include 251 resize and 252 replica scenarios. The second seed
(20261229) matched another 1,006 runs with 3,061 groups and 1,742
failed placements retried. Each run includes the same six directed cases.
The per-seed trace files compared byte for byte.

An [independent selector check](retry.py) manually tried a second selector
on the same context after a failed resize or a pending-sibling label update.
Both versions matched a fresh context on the retry. The original nodes,
headroom and availability remained unchanged on failure. No temporary
sibling marker leaked into the selected nodes.

Five [ownership checks](ownership.py) passed on both builds. A later task
could use a previously shared node without changing the original nodes,
the accepted trial or an intervening failed trial. Idle termination also
left the retained trial unchanged. On both builds a failed eight-GPU
request from zero nodes consumed an internal replica ID. After normalizing
only that ID, the retry for four GPUs matched a fresh request in every node
field. Both requested two GPU workers with identical resources.

[The workload](workload.py) counts actual scheduling-node reconstructions
during a separate warm-up using CPython's `copy._reconstruct`. The timing
runs use the original copy functions. Each timing ratio compares process
CPU time after and before the patch across six alternating pairs.

| Input | Deep copies before | Deep copies after | CPU ratio |
|---|---:|---:|---:|
| 500 busy nodes and 40 groups | 23,440 | 2,120 | 0.154 |
| 500 nodes, 40 infeasible strict-spread groups and one feasible group | 23,041 | 2,041 | 0.137 |
| In-place resize | 3,400 | 2,581 | 0.755 |
| Replicas | 1,099 | 219 | 0.659 |

The replica case used 297 copies including shallow copies. Both the resize
and replica cases took more CPU time in one pair each. The largest resize
ratio was 2.044. These are in-process scheduler costs.

## Owner decision

This came from the [v1 investigation](../../research/dossiers/ray-63812.md).
Review production workloads and callers that mutate nodes
returned from a trial. As of 29 December, [PR 68679](https://github.com/ray-project/ray/pull/68679)
adds placement-group selector fallback in the same scheduling path. Its
scope differs from node copying. Recheck isolation across failed selector
attempts if the two changes meet. The pinned scheduler tries only the first selector. The manual retries do not exercise the proposed fallback loop.
Ray [requires human ownership](https://github.com/ray-project/ray/blob/master/AGENTS.md),
local reruns, a duplicate check and disclosure of AI assistance.

## Replay

Use the [checkout instructions](../README.md#replay) first. Follow the [shared Ray setup](../RAY.md) for the matching wheel, isolated home and test runner before running these commands.

```bash
python "$CASE/../ray_run.py" 23 "$BASE" --tests "$AFTER"
python "$CASE/../ray_run.py" 23 "$AFTER"
for seed in 63812 20261229; do
  for side in base after; do
    python "$CASE/../ray_run.py" 23 "$OUT/$side" --probe "$CASE/differential.py" \
      --cases 1000 --seed "$seed" --trace "$OUT/$side-$seed.jsonl"
  done
  cmp "$OUT/base-$seed.jsonl" "$OUT/after-$seed.jsonl"
done
for side in "$BASE" "$AFTER"; do
  python "$CASE/../ray_run.py" 23 "$side" --probe "$CASE/retry.py"
  python "$CASE/../ray_run.py" 23 "$side" --probe "$CASE/ownership.py"
done
runner="python $CASE/../ray_run.py 23"
python "$CASE/../paired.py" "$OUT/measurements.json" "$runner $BASE --probe $CASE/workload.py" "$runner $AFTER --probe $CASE/workload.py" --cpu 1
```
