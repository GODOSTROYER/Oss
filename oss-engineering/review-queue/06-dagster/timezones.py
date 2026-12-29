"""Isolate UTC validation from changes to the policy's own time zone."""

import sys
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dagster._check import CheckError
from dagster._utils import schedules

import dagster as dg

if not __debug__:
    raise RuntimeError("Enable Python assertions")
if len(sys.argv) != 2 or sys.argv[1] not in {"base", "after"}:
    raise SystemExit("usage: timezones.py base|after")

# UTC dates place the original sampler's starting point near each local change.
cases = [
    ("America/New_York", "2024-03-08", "0 2 * * *", 24, 23 * 60),
    ("America/New_York", "2024-11-01", "30 1 * * *", 24, None),
    ("Australia/Lord_Howe", "2023-09-29", "0 2 * * *", 24, 23 * 60 + 30),
    ("Asia/Kathmandu", "1985-12-29", "15 0 * * *", 24, None),
    ("Pacific/Apia", "2011-12-28", "@daily", 24, None),
    ("Pacific/Chatham", "2024-09-28", "45 2,14 * * *", 12, None),
]
for zone, day, cron, hours, local_minutes in cases:
    now = datetime.fromisoformat(day).replace(tzinfo=UTC) + timedelta(days=365)
    bound = timedelta(hours=hours)
    with patch.object(
        schedules,
        "get_current_datetime",
        side_effect=lambda tz, now=now: now.astimezone(schedules.get_timezone(tz)),
    ) as clock:
        with patch.object(
            schedules,
            "schedule_execution_time_iterator",
            wraps=schedules.schedule_execution_time_iterator,
        ) as it:
            policy = dg.FreshnessPolicy.cron(
                deadline_cron=cron, lower_bound_delta=bound, timezone=zone
            )
            assert dg.deserialize_value(dg.serialize_value(policy)) == policy
            assert policy.timezone == zone
            expected = 2 if sys.argv[1] == "base" else 0
            assert it.call_count == expected, (zone, it.call_count)
            try:
                dg.FreshnessPolicy.cron(
                    deadline_cron=cron,
                    lower_bound_delta=bound + timedelta(microseconds=1),
                    timezone=zone,
                )
            except CheckError as e:
                assert "smallest cron interval" in str(e) and str(
                    bound.total_seconds()
                ) in str(e)
                diagnostic = str(e)
            else:
                raise AssertionError("oversized policy accepted")
            assert it.call_count == expected + 1
            assert all(
                c.kwargs["execution_timezone"] == "UTC" for c in it.call_args_list
            )
            assert all(c.kwargs["tz"] == "UTC" for c in clock.call_args_list)
        if local_minutes is not None:
            assert schedules.get_smallest_cron_interval(cron, zone) == timedelta(
                minutes=local_minutes
            )
        print(zone, day, cron, bound, local_minutes, diagnostic)
print(
    "PASS 6 constructions, 6 round trips, 6 rejections, 2 explicit local sampled minima"
)
