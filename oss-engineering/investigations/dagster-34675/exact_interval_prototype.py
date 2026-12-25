"""Option B feasibility: exact UTC minimum cron interval without sampling ticks, compared with master's sampler.
Active calendar days come from croniter's day matcher (midnight cron '0 0 dom mon dow'); a 28-year window
covers every weekday/leap combination between 1901 and 2099. Prototype only, not a proposed patch."""
import functools, time
from datetime import timedelta, datetime, timezone
from dagster._utils.schedules import CroniterShim, get_smallest_cron_interval, cron_string_iterator

def times_of_day(cron):
    parts = CroniterShim.expand(cron)[0]
    M = range(60) if parts[0] == ["*"] else sorted(set(parts[0]))
    H = range(24) if parts[1] == ["*"] else sorted(set(parts[1]))
    return [h * 60 + m for h in H for m in M]

@functools.lru_cache(maxsize=1024)
def exact_utc(cron, years=28):
    tod = times_of_day(cron)
    best = min((b - a for a, b in zip(tod, tod[1:])), default=None)
    parts = cron.split()
    cross = 1440 + tod[0] - tod[-1]
    if parts[2:] == ["*", "*", "*"]:
        return timedelta(minutes=min(x for x in (best, cross) if x is not None))
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    it = cron_string_iterator(start.timestamp(), " ".join(["0", "0", *parts[2:]]), "UTC")
    prev, gap = next(it), None
    while True:
        d = next(it)
        if d.year >= 2000 + years: break
        g = (d - prev).days; prev = d
        if g and (gap is None or g < gap):
            gap = g
            if gap == 1: break
    if gap is not None:
        c = gap * 1440 + tod[0] - tod[-1]
        best = c if best is None else min(best, c)
    return timedelta(minutes=best)

if __name__ == "__main__":
    import itertools
    mins = ["0", "30", "*/15", "0,59", "5,50"]; hrs = ["*", "6", "6,12", "*/6", "7-18", "0,23"]
    days = ["* * *", "* * 1", "* * 1-5", "1 * *", "1,15 * *", "15 * 1", "28-31 * *", "29 2 *", "* 1,2 *", "* * 1#2", "L * *"]
    n = bad = 0; te = ts = 0
    for m, h, d in itertools.product(mins, hrs, days):
        c = f"{m} {h} {d}"; n += 1
        try:
            t = time.process_time(); e = exact_utc(c); te += time.process_time() - t
            t = time.process_time(); s = get_smallest_cron_interval(c); ts += time.process_time() - t
        except Exception as ex:
            print("ERR", c, type(ex).__name__, str(ex)[:80]); bad += 1; continue
        if e != s: bad += 1; print("DIFF", c, "exact", e, "sampled", s)
    print(f"{n} crons, {bad} mismatches/errors, mean ms exact {te/n*1e3:.2f} sampled {ts/n*1e3:.2f}")
    print("contrived:", exact_utc("0,15,30,45,59 0,2,4,6,8,10,12,14,16,18,20,23 15 * 1"))
