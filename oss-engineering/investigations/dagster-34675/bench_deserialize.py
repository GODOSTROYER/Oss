"""Per-policy deserialization cost + deterministic op counts. Usage: python bench_deserialize.py [out.json]"""
import collections, json, statistics, sys, time
from datetime import timedelta

import dagster
from dagster import FreshnessPolicy
from dagster._serdes import deserialize_value, serialize_value
from dagster._utils import schedules
from dagster._vendored.croniter.croniter import croniter as Croniter

CRONS = ["0 6 * * *", "0 9 * * 1", "0 9 * * 1-5", "0 0 1 * *", "0 * * * *", "*/15 * * * *",
         "0 6,12 * * *", "0 */6 * * *", "*/15 7-18 * * 1-5", "0 9 1,15 * *", "0 9 15 * 1", "0 0 28-31 * *"]
counts = collections.Counter()
_t2d = Croniter.timestamp_to_datetime
def t2d(self, *a, **k):
    counts["croniter_timestamp_to_datetime"] += 1
    return _t2d(self, *a, **k)
_find = schedules._find_schedule_time
def find(*a, **k):
    counts["fast_path_find_schedule_time"] += 1
    return _find(*a, **k)

def run(ser, n):
    out = []
    for _ in range(n):
        t = time.process_time(); deserialize_value(ser); out.append((time.process_time() - t) * 1e3)
    return out

rows = []
pols = [("cron", c, FreshnessPolicy.cron(deadline_cron=c, lower_bound_delta=timedelta(minutes=5))) for c in CRONS]
pols.append(("time_window", "24h", FreshnessPolicy.time_window(fail_window=timedelta(hours=24))))
for kind, c, p in pols:
    ser = serialize_value(p)
    run(ser, 2)
    ms = run(ser, 15 if kind == "cron" else 300)
    Croniter.timestamp_to_datetime = t2d; schedules._find_schedule_time = find
    counts.clear(); deserialize_value(ser); cc = dict(counts)
    Croniter.timestamp_to_datetime = _t2d; schedules._find_schedule_time = _find
    rows.append(dict(kind=kind, spec=c, median_ms=round(statistics.median(ms), 4), min_ms=round(min(ms), 4), **cc))
    print(rows[-1])
if len(sys.argv) > 1:
    json.dump(dict(dagster=dagster.__file__, python=sys.version, rows=rows), open(sys.argv[1], "w"), indent=1)
