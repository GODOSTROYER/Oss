"""Reconstruct the six UTC example minima without importing Dagster or croniter."""

import json
from datetime import date, timedelta
from itertools import pairwise

DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)
EPSILON = timedelta(microseconds=1)


def occurrences():
    """Count minutes from 1 January 2000 through the first month of the next cycle."""
    examples = {
        cron: []
        for cron in (
            "0 10 * * MON",
            "0 5 1 * *",
            "0,59 0,23 * * FRI",
            "0 10 * * 2#3",
            "0 10 L * *",
            "0 10 * 1 *",
        )
    }
    start = date(2000, 1, 1)
    for n in range((date(2400, 2, 1) - start).days):
        today = start + n * DAY
        t = n * 24 * 60
        if today.weekday() == 0:
            examples["0 10 * * MON"].append(t + 600)
        if today.day == 1:
            examples["0 5 1 * *"].append(t + 300)
        if today.weekday() == 4:
            examples["0,59 0,23 * * FRI"].extend(t + m for m in (0, 59, 1380, 1439))
        if today.weekday() == 1 and 15 <= today.day <= 21:
            examples["0 10 * * 2#3"].append(t + 600)
        if (today + DAY).day == 1:
            examples["0 10 L * *"].append(t + 600)
        if today.month == 1:
            examples["0 10 * 1 *"].append(t + 600)
    return examples


def result(cron, interval, minimum):
    if interval > minimum:
        return (
            "rejected Invariant failed. Description: lower_bound_delta must be less than or "
            f"equal to the smallest cron interval of ({minimum.total_seconds()} seconds for "
            f"deadline_cron {cron}). Provided lower_bound_delta is {interval.total_seconds()} seconds"
        )
    policy = {
        "__class__": "CronFreshnessPolicy",
        "deadline_cron": cron,
        "lower_bound_delta": {
            "__class__": "SerializableTimeDelta",
            "days": interval.days,
            "microseconds": interval.microseconds,
            "seconds": interval.seconds,
        },
        "timezone": "UTC",
    }
    return "roundtrip " + json.dumps(policy, sort_keys=True)


def main():
    for cron, dates in occurrences().items():
        minimum = min(b - a for a, b in pairwise(dates)) * MINUTE
        nominal = sorted({t % 1440 for t in dates})
        bound = min(b - a for a, b in pairwise(nominal + [nominal[0] + 1440])) * MINUTE
        trials = [minimum, minimum + EPSILON]
        if cron.endswith(("MON", "FRI")) or cron == "0 5 1 * *":
            trials = [bound, bound + EPSILON, *trials]
        for interval in trials:
            print(cron, interval, result(cron, interval, minimum))


if __name__ == "__main__":
    main()
