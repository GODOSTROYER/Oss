# Ray v1 · batch repeated resource demands

**Ready for owner review** · Rank 16 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [b0190aefc5fe90096a76fa2a5ed05464aab42206](https://github.com/ray-project/ray/tree/b0190aefc5fe90096a76fa2a5ed05464aab42206)

The [local cluster replay](cluster/) adds real pending resource requests
and placement groups to the synthetic workload below. The schedulers
made the same decisions in 18 comparisons. On the full queue at cap 64,
the patch reduced fit checks from 258 to 46.

The [issue author](https://github.com/ray-project/ray/issues/63812)
already posted an implementation for batching launches and avoiding repeated
scans, together with measurements. See [the comparison](../upstream/ray/). Treat this
as a refinement of that proposal. Coordinate with the author first.
This version measures how many bundles fit using the default scorer,
retains the existing subtraction path and adds mixed-type and custom
scorer controls. The merged [v2 batching change](https://github.com/ray-project/ray/pull/67807)
affects a different scheduler.

## Draft for discussion

Repeated bundles make the v1 scheduler score the same node type and walk the same
exhausted nodes for each launch. [dentiny’s proposal](https://github.com/ray-project/ray/issues/63812)
motivated batching full nodes. Keep the default scorer's first decision when
every demand has the same nonnegative quantities and numeric types. Limit
the batch by the remaining worker budget, including the head allowance.
Recompute the choice for a partial tail. A mixed queue can become eligible
after earlier launches.

Strict spread and custom scorers retain per-round scoring. The bin packer
remembers the earliest possible node for *consecutive equal* bundles and
starts again at the front on a shape change. A node rejected earlier in the
same run cannot gain capacity while those bundles are being placed.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The [isolated wheel replay](../RAY.md) passed 60 stock tests before and
67 tests after the change. Two new work-count checks failed on the original
scheduler. All seven new tests passed on the candidate with warnings treated
as errors.

The two full runs each reported 322 warnings. Six background updater threads
per run tried to parse the mock Docker image environment as JSON in
`command_runner.py`. Both runs also reported UTC deprecation warnings.
Both runs had 159 and 157 deprecations at the two UTC clock calls and
six thread warnings. The tests that reported those thread warnings differed. A [separate mock replay](16-docker-replay.py)
joined the updater threads in each of three two-worker configurations.
On both revisions the unscripted response led to six failures. Supplying
`[]` for each Docker environment lookup changed all six to up-to-date,
with six recorded worker starts and no JSON errors. The six diagnostic
checks per revision are excluded from the suite totals. The original
suite results retain their warnings.
One earlier baseline run on a busy machine missed a wall-clock assertion.

[Direct comparisons](differential.py) exercise head limits, strict spread,
implicit resources, fractional quantities, mixed types, custom scorers and
queue tails. Seed 63812 matched in 10,009 cases, with 2,001 strict-spread
inputs and 187,284 custom-scorer calls. A second run on seed 20261229 matched all 10,009 cases, including 201,466 custom-scorer calls. Each run includes the same nine directed cases.

[Workload](workload.py) medians below count calls to `_fits`. The last column
is the paired ratio of process CPU time for the candidate to the baseline.

| Input | Before | After | CPU ratio |
|---|---:|---:|---:|
| 1,000 equal demands | 1,002,000 | 3,003 | 0.032 |
| 1,000 busy nodes | 1,000,000 | 1,000 | 0.008 |
| 1,000 fractional demands with a worker cap | 28,980 | 1,030 | 0.088 |
| 500 distinct demands | 251,000 | 251,000 | 1.110 |

The distinct case took more CPU time in four of six pairs, with ratios
from 0.775 to 1.687. The work reduction applies to repeated shapes.

## Owner decision

Confirm interest in v1 before offering this change. Preserve the credit
to dentiny and review the full-node argument for the default score. The
mixed workload and thread warnings deserve a full Ray environment rerun.
The original Python suites run in isolation. Ray [requires human ownership](https://github.com/ray-project/ray/blob/master/AGENTS.md),
a fresh overlap check, local reruns and explicit disclosure of AI assistance.

## Replay

Use the [checkout instructions](../README.md#replay) first. Follow the [shared Ray setup](../RAY.md) for the matching wheel, isolated home and test runner before running these commands.

```bash
selector='test_repeated_demand or test_bin_pack_revisits or test_equal_integer_and_float_demands or test_batch_after_mixed_demands'
python "$CASE/../ray_run.py" 16 "$BASE" --tests "$AFTER" -k "$selector" -W error
python "$CASE/../ray_run.py" 16 "$AFTER" -k "$selector" -W error
python "$CASE/../ray_run.py" 16 "$BASE"
python "$CASE/../ray_run.py" 16 "$AFTER"
for side in "$BASE" "$AFTER"; do
  python "$CASE/../ray_run.py" 16 "$side" --probe "$CASE/16-docker-replay.py"
done
module=python/ray/autoscaler/_private/resource_demand_scheduler.py
for seed in 63812 20261229; do
  python "$CASE/differential.py" "$BASE/$module" "$AFTER/$module" --cases 10000 --seed "$seed"
done
runner="python $CASE/../ray_run.py 16"
python "$CASE/../paired.py" "$OUT/measurements.json" "$runner $BASE --probe $CASE/workload.py" "$runner $AFTER --probe $CASE/workload.py" --cpu 1
```
