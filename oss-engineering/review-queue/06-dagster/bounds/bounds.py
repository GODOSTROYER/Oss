"""Check the proposed UTC bound against enumerated daily schedules and sampled calendars."""

from datetime import UTC, datetime, timedelta
from itertools import pairwise, product
from unittest.mock import patch

from dagster import FreshnessPolicy
from dagster._utils import schedules

if not __debug__:
    raise RuntimeError("Run with assertions enabled")


def fields(n: int) -> dict[str, tuple[int, ...]]:
    """Write expressions and their intended values, independent of croniter expansion."""
    choices = {"*": tuple(range(n))}
    for value in range(n):
        choices[str(value)] = (value,)
        choices[f"{value},{value}"] = (value,)
        if value > 0:
            choices[f"{value},0"] = (0, value)
            choices[f"*/{value}"] = tuple(range(0, n, value))
        if 0 < value < n - 1:
            choices[f"{value}-{n - 1}"] = tuple(range(value, n))
            choices[f"{n - 1},0,{value}"] = (0, value, n - 1)
    return choices


def exact_daily_gap(hours: tuple[int, ...], minutes: tuple[int, ...]) -> timedelta:
    # Enumerate all instants on one day, then append the next day's first instant.
    times = [60 * hour + minute for hour, minute in product(hours, minutes)]
    times.append(times[0] + 1440)
    return timedelta(minutes=min(b - a for a, b in pairwise(times)))


def daily() -> None:
    count = 0
    minutes = fields(60)
    hours = fields(24)
    for mm, hh in product(minutes, hours):
        cron = f"{mm} {hh} * * *"
        gap = schedules.get_cron_interval_lower_bound_utc(cron)
        expected = exact_daily_gap(hours[hh], minutes[mm])
        assert gap == expected, (cron, gap, expected)
        count += 1
    print(
        f"Daily schedules: {count:,} exact matches across {len(minutes)} minute and {len(hours)} hour fields."
    )


def calendars() -> None:
    count = tight = loose = 0
    now = datetime(2025, 2, 28, 23, 59, tzinfo=UTC)
    with patch.object(schedules, "get_current_datetime", return_value=now):
        for clock, days in product(
            ["0 9", "0,59 0,23", "*/7 4-21", "*/13 *", "13,38 7,22"],
            ["* * 0", "* * 1-5", "28 * *", "1,15 * 3", "? * SAT,SUN"],
        ):
            cron = f"{clock} {days}"
            assert schedules.is_valid_cron_string(cron), cron
            bound = schedules.get_cron_interval_lower_bound_utc(cron)
            measured = schedules.get_smallest_cron_interval(cron)
            assert bound is not None and timedelta(0) < bound <= measured, (cron, bound, measured)
            tight += int(bound == measured)
            loose += int(bound < measured)
            with patch.object(schedules, "schedule_execution_time_iterator") as iterator:
                FreshnessPolicy.cron(deadline_cron=cron, lower_bound_delta=bound)
                iterator.assert_not_called()
            count += 1
    assert tight and loose
    print(
        f"Calendar schedules: {count} sampled UTC minima, {tight} tight and {loose} conservative bounds."
    )


def deferred() -> None:
    crons = ["0 10 29 * *", "0 10 L * *", "0 10 * * 2#3", "0 10 * 1 *", "R 10 * * *", "15 R * * *"]
    for cron in crons:
        assert schedules.is_valid_cron_string(cron), cron
        assert schedules.get_cron_interval_lower_bound_utc(cron) is None, cron
    print(f"Fallbacks: {len(crons)} date, weekday, month or randomized expressions deferred.")


if __name__ == "__main__":
    daily()
    calendars()
    deferred()
