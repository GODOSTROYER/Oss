"""One Ray v1 scheduler per process. Print CPU milliseconds and _fits calls per update."""

import argparse
import time
from functools import partial
from unittest.mock import patch

from ray.autoscaler._private import resource_demand_scheduler as r
from ray.core.generated.common_pb2 import Bundle, PlacementStrategy
from ray.core.generated.gcs_pb2 import PlacementGroupTableData

TYPES = {
    "cpu16": {"resources": {"CPU": 16, "memory": 64e9}, "max_workers": 10**6},
    "gpu": {"resources": {"CPU": 16, "memory": 64e9, "GPU": 1}, "max_workers": 10**6},
    "head": {"resources": {"CPU": 0}, "max_workers": 0},
}
SCORE = partial(r._default_utilization_scorer, node_availability_summary=None)


class Provider:
    """Only tag and IP lookup are needed for a scheduler update."""

    def node_tags(self, node):
        return {
            r.TAG_RAY_NODE_KIND: r.NODE_KIND_WORKER,
            r.TAG_RAY_USER_NODE_TYPE: "cpu16",
        }

    def internal_ip(self, node):
        return node


def busy_cluster(n):
    workers = [f"worker-{i}" for i in range(n)]
    free = {w: {"CPU": 0, "memory": 0} for w in workers}
    total = {w: TYPES["cpu16"]["resources"] for w in workers}
    groups = [
        PlacementGroupTableData(
            state=PlacementGroupTableData.PENDING,
            strategy=PlacementStrategy.PACK,
            bundles=[Bundle(unit_resources={"CPU": 8, "memory": 1e9})],
        )
        for _ in range(n)
    ]
    # Build the scheduler outside the timer. The usual min-workers stage
    # adds the missing head to the n saturated workers on every update.
    scheduler = r.ResourceDemandScheduler(Provider(), TYPES, 10**6, "head", 1)
    assert scheduler.utilization_scorer is r._default_utilization_scorer
    return partial(
        scheduler.get_nodes_to_launch, workers, {}, [], free, groups, total, [], None
    )


def measure(name, run, verify):
    original = r._fits
    calls = 0

    def counted(node, resources):
        nonlocal calls
        calls += 1
        return original(node, resources)

    # Count in a separate warmup so the wrapper cannot affect timings.
    with patch.object(r, "_fits", counted):
        verify(*run())
    assert calls and r._fits is original
    elapsed = 0
    repetitions = 0
    while elapsed < 30_000_000:
        start = time.process_time_ns()
        result = run()
        elapsed += time.process_time_ns() - start
        verify(*result)
        repetitions += 1
    print(f"{name}_fits {calls}")
    print(f"{name}_ms {elapsed / repetitions / 1e6:.6f}", flush=True)


def launches(name, types, existing, cap, demands, expected, consumed):
    def verify(added, residual):
        assert added == expected, (name, added)
        assert all(a is b for a, b in zip(residual, demands[consumed:], strict=True))

    run = partial(r.get_nodes_for, types, existing, "head", cap, demands, SCORE)
    measure(name, run, verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=1000)
    n = parser.parse_args().size
    if not __debug__:
        parser.error("Enable Python assertions to verify measurements")
    if n < 40 or n % 4:
        parser.error("Use a multiple of four at least 40")
    half = n // 2
    demands = [{"CPU": 8, "memory": 1e9} for _ in range(n)]
    for size in (half, n):
        launches(
            f"uniform_{size}",
            TYPES,
            {},
            size,
            demands[:size],
            {"cpu16": size // 2},
            size,
        )

    busy = [{"CPU": 0, "memory": 0} for _ in range(n)]

    def verify_pack(residual, remaining):
        assert all(a is b for a, b in zip(residual, demands, strict=True))
        assert remaining == busy

    measure(
        f"busy_pack_{n}", partial(r.get_bin_pack_residual, busy, demands), verify_pack
    )

    # All shapes differ. Each 16-CPU worker can still host exactly two.
    mixed = [{"CPU": 8, "memory": 1e9 + i} for i in range(half)]
    launches(f"distinct_{half}", TYPES, {}, half, mixed, {"cpu16": half // 2}, half)

    # Repeated subtraction fits only 29 copies of 0.1 in 3. Cap launches
    # below demand, checking the exact identity and order of the suffix.
    cap = max(1, n // 50)
    small = {"small": {"resources": {"CPU": 3}, "max_workers": cap + 2}}
    decimal = [{"CPU": 0.1} for _ in range(n)]
    launches(
        f"capped_decimal_{n}",
        small,
        {"small": 2},
        cap,
        decimal,
        {"small": cap},
        29 * cap,
    )

    def verify_update(added, residual):
        assert added == {"head": 1, "cpu16": half // 2} and not residual, (
            added,
            residual,
        )

    measure(f"busy_groups_{half}", busy_cluster(half), verify_update)


if __name__ == "__main__":
    main()
