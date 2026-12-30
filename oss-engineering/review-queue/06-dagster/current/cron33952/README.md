# Dagster freshness validation if the cron engine changes

[The patch](../../change.diff) applies to [f368dc5f](https://github.com/dagster-io/dagster/tree/f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12). It fails on [sbquinlan’s PR 33952](https://github.com/dagster-io/dagster/pull/33952) at `04a89418`. The policy and test files are byte-identical across both pins. Git rejected the first hunk in `_utils/schedules.py` at line 4. Resolving the import context alone would leave two missing names, `CroniterShim` and `MAX_DAY_OF_MONTH_WITH_GUARANTEED_MONTHLY_INTERVAL`. The [native API](https://github.com/dagster-io/dagster/blob/04a89418f85160d6907f8838ae321ed6e9f9571b/python_modules/libraries/dagster-cron/python/dagster_cron/__init__.pyi) exposes no equivalent of `CroniterShim.expand`.

[Policy construction](https://github.com/dagster-io/dagster/blob/04a89418f85160d6907f8838ae321ed6e9f9571b/python_modules/dagster/dagster/_core/definitions/freshness.py#L205-L213) still requests the minimum interval. The [new sampler](https://github.com/dagster-io/dagster/blob/04a89418f85160d6907f8838ae321ed6e9f9571b/python_modules/dagster/dagster/_utils/schedules.py#L221-L303) requests 1,000 UTC ticks in one native batch and compares adjacent timestamps in Python. Skipping this work could still help. The old CPU measurements cannot establish the benefit on that engine.

If the replacement lands, first measure construction and deserialization again. Count calls to `cron_string_iterator_batch` and confirm a fallback policy invokes it. The current six tests watch `schedule_execution_time_iterator`, which the new sampler bypasses even without the optimization. Consider a bound derived from the native parser only if sampling remains costly.

## Reproduce the application check

Use a Dagster clone containing both commits. Set `PATCH` to the absolute path of `06-dagster/change.diff` and run from the clone root. This checks Git objects in a temporary index. No native extension was built or timed.

```bash
(
  set -eu
  scratch=$(mktemp -d)
  trap 'rm -f "$scratch/index"; rmdir "$scratch"' EXIT
  export GIT_INDEX_FILE="$scratch/index"
  git read-tree f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12
  git apply --cached --check "$PATCH"  # exit 0
  git read-tree 04a89418f85160d6907f8838ae321ed6e9f9571b
  git apply --cached --check --exclude=python_modules/dagster/dagster/_utils/schedules.py "$PATCH"  # exit 0
  git apply --cached --check "$PATCH"  # expected exit 1 at schedules.py:4
)
```
