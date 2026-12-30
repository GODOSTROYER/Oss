"""Pair conservative and deferred UTC policy thresholds with the original sampler."""

import sys
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import dagster as dg
from dagster._check import CheckError
from dagster._utils import schedules

if not __debug__:
    raise RuntimeError("Enable assertions")
if len(sys.argv) != 2 or sys.argv[1] not in {"base", "after"}:
    raise SystemExit("usage: edges.py base|after")

day = timedelta(days=1)
minute = timedelta(minutes=1)
epsilon = timedelta(microseconds=1)
# The shortest interval between successive months is 28 days, as is the
# shortest separation between successive third Tuesdays or month ends.
cases = [
    ("0 10 * * MON", day, 7 * day),
    ("0 5 1 * *", day, 28 * day),
    # No Saturday midnight after 23:59 on Friday. The closest ticks are :00 and :59.
    ("0,59 0,23 * * FRI", minute, 59 * minute),
    ("0 10 * * 2#3", None, 28 * day),
    ("0 10 L * *", None, 28 * day),
    ("0 10 * 1 *", None, day),
]

version = sys.argv[1]
accepted = rejected = calls = 0
with patch.object(
    schedules, "get_current_datetime", return_value=datetime(2025, 3, 1, tzinfo=UTC)
):
    for cron, bound, sampled in cases:
        if version == "after":
            assert schedules.get_cron_interval_lower_bound_utc(cron) == bound, cron

        thresholds = [sampled] if bound is None else [bound, bound + epsilon, sampled]
        for delta in thresholds + [sampled + epsilon]:
            with patch.object(
                schedules,
                "schedule_execution_time_iterator",
                wraps=schedules.schedule_execution_time_iterator,
            ) as iterator:
                try:
                    policy = dg.FreshnessPolicy.cron(
                        deadline_cron=cron, lower_bound_delta=delta
                    )
                except CheckError as exc:
                    assert delta == sampled + epsilon, (cron, delta)
                    assert "smallest cron interval" in str(exc)
                    assert f"({sampled.total_seconds()} seconds" in str(exc)
                    print(cron, delta, "rejected", exc)
                    rejected += 1
                    expected = 1
                else:
                    assert delta <= sampled, (cron, delta)
                    assert policy.lower_bound_delta == delta
                    wire = dg.serialize_value(policy)
                    assert dg.deserialize_value(wire) == policy
                    print(cron, delta, "roundtrip", wire)
                    accepted += 1
                    expected = 0 if version == "after" and delta == bound else 2

                assert iterator.call_count == expected, (
                    cron,
                    delta,
                    iterator.call_count,
                )
                assert all(
                    c.kwargs["execution_timezone"] == "UTC"
                    for c in iterator.call_args_list
                )
                calls += iterator.call_count

assert (accepted, rejected) == (12, 6)
assert calls == (30 if version == "base" else 24)
print(
    f"{version} {accepted} round trips, {rejected} rejections, {calls} UTC sampler calls",
    file=sys.stderr,
)
