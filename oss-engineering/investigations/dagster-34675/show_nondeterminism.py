"""Existence proof: a policy accepted when it is constructed can fail to deserialize later, because the
1000-tick sampling window starts at now-365d. The cron is deliberately contrived."""
import sys
from datetime import datetime, timedelta, timezone
from dagster import FreshnessPolicy
from dagster._core.test_utils import freeze_time
from dagster._serdes import deserialize_value, serialize_value
from dagster._utils.schedules import get_smallest_cron_interval
CRON = "0,15,30,45,59 0,2,4,6,8,10,12,14,16,18,20,23 15 * 1"  # Mondays OR the 15th
seen, ok, bad = {}, None, None
for m in range(1, 25):
    now = datetime(2026 + (m - 1) // 12, (m - 1) % 12 + 1, 1, tzinfo=timezone.utc)
    with freeze_time(now):
        v = get_smallest_cron_interval(CRON)
    seen[now.date().isoformat()] = str(v)
    if v >= timedelta(minutes=10): ok = ok or now
    else: bad = bad or now
print(seen)
with freeze_time(ok):
    s = serialize_value(FreshnessPolicy.cron(deadline_cron=CRON, lower_bound_delta=timedelta(minutes=10)))
print("constructed OK at", ok.date())
with freeze_time(bad):
    try: deserialize_value(s); print("deserialized fine at", bad.date())
    except Exception as e: print("deserialize at", bad.date(), "->", type(e).__name__, str(e)[:230])
