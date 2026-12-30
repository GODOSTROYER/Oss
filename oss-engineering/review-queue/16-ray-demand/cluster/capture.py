"""Capture actual pending requests in an isolated Ray runtime, then drain the queue."""

import ipaddress
import json
import os
import sys
import time
from pathlib import Path

import ray
from google.protobuf.json_format import MessageToDict
from ray._private import services
from ray._raylet import GcsClient
from ray.autoscaler.v2.sdk import get_cluster_resource_state
from ray.core.generated.autoscaler_pb2 import ClusterResourceState
from ray.util.placement_group import placement_group, remove_placement_group


def projected(state):
    """Keep the three GCS inputs used by the schedulers. Leave the messages intact."""
    return ClusterResourceState(
        pending_resource_requests=state.pending_resource_requests,
        pending_gang_resource_requests=state.pending_gang_resource_requests,
        placement_group_load=state.placement_group_load,
    )


def canonical(state, ids):
    """Drop producer metadata and stabilize IDs/order in the shareable copy only."""
    state = projected(state)
    groups = state.placement_group_load.placement_group_data
    gangs = state.pending_gang_resource_requests
    for group in groups:
        old = group.placement_group_id
        group.placement_group_id = ids[old]
        for bundle in group.bundles:
            assert bundle.bundle_id.placement_group_id == old
            bundle.bundle_id.placement_group_id = ids[old]
        for field in (
            "stats",
            "creator_job_id",
            "creator_actor_id",
            "creator_actor_dead",
            "ray_namespace",
            "soft_target_node_id",
            "placement_group_creation_timestamp_ms",
        ):
            group.ClearField(field)
    for gang in gangs:
        token, suffix = gang.details.split(":", 1)
        replacement = ids[bytes.fromhex(token)].hex()
        gang.details = replacement + ":" + suffix
        for requests in (gang.requests, gang.bundle_selectors[0].resource_requests):
            for request in requests:
                constraint = request.placement_constraints[0].anti_affinity
                assert constraint.label_name == "_PG_" + token
                constraint.label_name = "_PG_" + replacement
    groups.sort(key=lambda x: x.placement_group_id)
    gangs.sort(key=lambda x: x.details)
    return MessageToDict(state, preserving_proto_field_name=True)


def capture(root):
    assert ray.__commit__ == "b0190aefc5fe90096a76fa2a5ed05464aab42206"
    assert not ray.is_initialized()
    assert ipaddress.ip_address(services.get_node_ip_address()).is_loopback
    raw = root / "raw"
    raw.mkdir()
    info = ray.init(
        address="local",
        _temp_dir=str(root),
        num_cpus=0,
        _memory=256 * 1024**2,
        object_store_memory=96 * 1024**2,
        include_dashboard=False,
        log_to_driver=False,
        logging_level="ERROR",
    )
    assert ipaddress.ip_address(info.address_info["node_ip_address"]).is_loopback
    client = GcsClient(address=info.address_info["gcs_address"])
    tasks, groups, trace = [], [], {}

    def snapshot(name):
        ids = {pg.id.binary(): i.to_bytes(18, "big") for i, pg in enumerate(groups, 1)}
        deadline = time.monotonic() + 60
        while True:
            state = get_cluster_resource_state(client)
            assert len(state.node_states) == 1
            assert not state.node_states[0].total_resources.get("CPU", 0)
            demand = sum(r.count for r in state.pending_resource_requests)
            v1 = [
                g.placement_group_id
                for g in state.placement_group_load.placement_group_data
            ]
            v2 = [
                bytes.fromhex(g.details.split(":")[0])
                for g in state.pending_gang_resource_requests
            ]
            if demand == len(tasks) and sorted(v1) == sorted(v2) == sorted(ids):
                break
            if time.monotonic() >= deadline:
                raise TimeoutError((name, demand, len(v1), len(v2)))
            time.sleep(0.25)
        (raw / name).write_bytes(projected(state).SerializeToString())
        trace[name] = canonical(state, ids)
        print(
            f"{name}: {demand} tasks, {len(v1)} placement groups, {len(v2)} gangs",
            file=sys.stderr,
        )

    @ray.remote(num_cpus=1)
    def job(index):
        return index

    snapshot("idle")
    tasks.extend(job.remote(i) for i in range(24))
    snapshot("tasks")
    groups.extend(
        placement_group([{"CPU": 1}, {"CPU": 1}], strategy="STRICT_SPREAD")
        for _ in range(4)
    )
    snapshot("mixed")
    while len(tasks) > 11:
        ray.cancel(tasks.pop())
    while len(groups) > 2:
        remove_placement_group(groups.pop())
    snapshot("reduced")
    while tasks:
        ray.cancel(tasks.pop())
    snapshot("groups")
    while groups:
        remove_placement_group(groups.pop())
    snapshot("drained")
    (root / "trace.json").write_text(json.dumps(trace, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__ or os.environ.get("RAY_USAGE_STATS_ENABLED") != "0":
        raise SystemExit("Enable assertions and disable usage statistics via replay.sh")
    try:
        capture(Path(sys.argv[1]).resolve())
    finally:
        ray.shutdown()
