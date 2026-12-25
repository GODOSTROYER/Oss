"""Definition-load side: constructing N identical cron policies, with and without a memo on the interval helper."""
import functools, time
from datetime import timedelta
from dagster import FreshnessPolicy
from dagster._core.definitions import freshness
def t(cron, n=100):
    s = time.process_time()
    for _ in range(n): FreshnessPolicy.cron(deadline_cron=cron, lower_bound_delta=timedelta(minutes=5))
    return (time.process_time() - s) * 1e3
o = freshness.get_smallest_cron_interval
for c in ["0 6 * * *", "0 6,12 * * *"]:
    freshness.get_smallest_cron_interval = o; a = t(c)
    freshness.get_smallest_cron_interval = functools.lru_cache(maxsize=1024)(o); b = t(c)
    print(f"{c!r}: 100 constructions, no memo {a:.0f} ms, memo {b:.1f} ms")
