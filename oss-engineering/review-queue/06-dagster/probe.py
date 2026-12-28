"""Median process CPU microseconds per construction or deserialization.

Use the checkout's dagster, dagster-shared and dagster-pipes on PYTHONPATH.
Repository cases time a complete six-asset snapshot decode, excluding gRPC,
job fetches, repository construction and serialization.
"""

from datetime import timedelta
from functools import partial
from math import ceil
from statistics import median
from time import process_time_ns

import dagster as dg
from dagster._core.remote_representation.external_data import (
    RepositoryErrorSnap,
    RepositorySnap,
)
from dagster._serdes import deserialize_value, serialize_value


def measure(name, operation):
    operation()  # Warm imports, serializers, timezone and cron expansion caches.
    start = process_time_ns()
    operation()
    elapsed = process_time_ns() - start
    # Aim for at least 3 ms per batch, including when the operation is cheap.
    count = min(512, ceil(3_000_000 / max(1, elapsed)))
    samples = []
    for _ in range(5):
        start = process_time_ns()
        for _ in range(count):
            operation()
        samples.append((process_time_ns() - start) / (1_000 * count))
    print(f"{name}-us", median(samples))


def measure_load(name, value, expected_type):
    wire = serialize_value(value)

    def load():
        return deserialize_value(wire, expected_type)

    restored = load()
    assert restored == value
    assert serialize_value(restored) == wire
    measure(f"{name}-load", load)


def cron(hours, minute=0):
    return dg.FreshnessPolicy.cron(
        deadline_cron=f"{minute} {hours} * * *", lower_bound_delta=timedelta(minutes=10)
    )


def window():
    return dg.FreshnessPolicy.time_window(fail_window=timedelta(days=1))


def snapshot(policies):
    assets = [
        dg.AssetSpec(key=f"asset_{index}", freshness_policy=policy)
        for index, policy in enumerate(policies)
    ]
    repo = dg.Definitions(assets=assets).get_repository_def()
    snap = RepositorySnap.from_def(repo, defer_snapshots=True)
    assert len(snap.asset_nodes) == len(assets)
    assert {n.asset_key: n.freshness_policy for n in snap.asset_nodes} == {
        a.key: a.freshness_policy for a in assets
    }
    return snap


def main():
    # Match the type check used by sync_get_external_repositories_data_grpc.
    response_type = (RepositorySnap, RepositoryErrorSnap)
    measure("window-create", window)
    measure_load("window", window(), dg.FreshnessPolicy)
    measure_load("repo6-window", snapshot([window()] * 6), response_type)
    weekly = dg.FreshnessPolicy.cron(
        deadline_cron="0 6 * * 1", lower_bound_delta=timedelta(days=7)
    )
    measure_load("weekly", weekly, dg.FreshnessPolicy)
    for name, hours in (("daily", "6"), ("twice-daily", "6,12")):
        measure(f"{name}-create", partial(cron, hours))
        policies = [cron(hours, minute) for minute in range(6)]
        measure_load(name, policies[0], dg.FreshnessPolicy)
        measure_load(f"repo6-{name}-same", snapshot([policies[0]] * 6), response_type)
        measure_load(f"repo6-{name}-distinct", snapshot(policies), response_type)


if __name__ == "__main__":
    main()
