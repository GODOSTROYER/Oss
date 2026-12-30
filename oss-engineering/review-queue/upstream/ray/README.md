# Ray scheduler review · ranks 16 and 23

Both changes refine existing work. Neither complete patch appeared in
the public PRs reviewed against [Ray 81b15752](https://github.com/ray-project/ray/tree/81b15752d806b82afeb994e14b750aff350af7e8)
on 30 December 2026. This search cannot establish priority.

## 16 · Preserve v1 scoring and arithmetic when batching

[dentiny’s issue #63812](https://github.com/ray-project/ray/issues/63812)
already batches full workers, applies worker limits including the head,
rescores the tail and avoids rescanning nodes for identical bundles.
Credit both optimizations to that proposal.

Rank 16 uses the first worker’s actual packing result. It resumes at
the earliest possible node until the shape changes and subtracts each
bundle individually. Only the default scorer batches launches, with
matching numeric types, equal nonnegative demands and no strict spread.

For 40 bundles of 0.1 CPU and 0.05 GPU on two workers with 2 CPU and
1 GPU each, the issue’s division plus epsilon gives 20 per worker.
[Ray’s repeated subtraction](https://github.com/ray-project/ray/blob/81b15752d806b82afeb994e14b750aff350af7e8/python/ray/autoscaler/_private/resource_demand_scheduler.py#L944-L968)
fits 19, leaving two pending as the regression test requires. This is
an arithmetic comparison. Timings use stock Ray as the baseline.

[PR #68421](https://github.com/ray-project/ray/pull/68421) corrected empty
node and zero-GPU handling. [PR #67807](https://github.com/ray-project/ray/pull/67807)
already batches adjacent references to the same request in **v2**.
Confirm interest with the issue author and maintainers given
[prior advice on v1 investment](https://github.com/ray-project/ray/issues/60405#issuecomment-3880974142).

## 23 · Reuse unchanged nodes during v2 scheduling trials

[PR #64175](https://github.com/ray-project/ray/pull/64175) already skips
expensive candidate simulations for exhausted nodes. [PR #65171](https://github.com/ray-project/ray/pull/65171)
refined that filter. [PR #68819](https://github.com/ray-project/ray/pull/68819)
introduced `peek_nodes()` and uses a [shallow snapshot in locality
search](https://github.com/ray-project/ray/blob/81b15752d806b82afeb994e14b750aff350af7e8/python/ray/autoscaler/v2/_gang_search.py#L888-L898).

Rank 23 removes a separate [copy of all nodes inside
`_try_schedule`](https://github.com/ray-project/ray/blob/81b15752d806b82afeb994e14b750aff350af7e8/python/ray/autoscaler/v2/scheduler.py#L2456-L2475),
before the filter runs. It makes private copies for resize trials and
isolates pending siblings’ labels before editing them. Candidate
[simulations still copy nodes](https://github.com/ray-project/ray/blob/81b15752d806b82afeb994e14b750aff350af7e8/python/ray/autoscaler/v2/scheduler.py#L2924-L2930).
The full local queue at cap 64 produced identical decisions with 22 deep
node copies instead of 30. Task-only counts stayed unchanged.

[Draft #67120](https://github.com/ray-project/ray/pull/67120) uses shallow
snapshots in worker-limit checks but retains the [inner node copy](https://github.com/ray-project/ray/blob/cdcdfa256206235a956453fb21bad012544a1e83/python/ray/autoscaler/v2/scheduler.py#L2425)
and [pending-sibling deep copy](https://github.com/ray-project/ray/blob/cdcdfa256206235a956453fb21bad012544a1e83/python/ray/autoscaler/v2/_gang_search.py#L495-L519).
It changes the temporary sibling marker. Recheck cleanup on that design
and retry isolation in [#68679’s selector loop](https://github.com/ray-project/ray/blob/82ab191f5cf075b8ab8f8f48fa036e5edf00c663/python/ray/autoscaler/v2/scheduler.py#L2284-L2312)
if those patches meet. The manual retry tests ran on the pinned scheduler.

Follow [Ray’s contribution policy](https://github.com/ray-project/ray/blob/81b15752d806b82afeb994e14b750aff350af7e8/AGENTS.md#1-contribution-policy-mandatory).
The human owner must recheck overlap, review every line, rerun tests
and disclose AI assistance.
