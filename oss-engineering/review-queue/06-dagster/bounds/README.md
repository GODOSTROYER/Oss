# Dagster UTC gap checks

[The check](bounds.py) constructs 355 minute fields and 139 hour fields
using single values, duplicates, lists, ranges, steps and wildcards. For
each combination it enumerates every daily tick plus the next day's first
tick. The expected values come from the field generator, independently
of Croniter's expansion and the proposed bound.

All 49,345 exact daily gaps matched. On 25 additional calendar schedules,
the bound equaled the existing UTC sampler's minimum in 21 cases and
was shorter in four. Every duration equal to the bound was accepted
without calling the sampler. Six expressions with unusual dates, weekdays,
month restrictions or random fields deferred to the original path.
See [the recorded output](results.log).

The calendar comparisons use a fixed UTC clock. They cover the sampler's
existing horizon. The daily cases establish exact gaps for the listed
inputs without making a claim about local daylight transitions.

## Replay

Use the [Dagster setup](../README.md#replay) with the patched checkout first
on `PYTHONPATH`, then run the following with assertions enabled.

```bash
python -B "$CASE/bounds/bounds.py"
```
