"""Replay pending GCS messages through the scheduler selected by ../../ray_run.py."""

import copy
import gzip
import json
import sys
from pathlib import Path
from unittest.mock import patch

from google.protobuf.json_format import ParseDict
from ray.core.generated.autoscaler_pb2 import ClusterResourceState
from ray.core.generated.common_pb2 import PlacementStrategy
from ray.core.generated.gcs_pb2 import PlacementGroupTableData

PLAN = {
    "idle": (0, 0),
    "tasks": (24, 0),
    "mixed": (24, 4),
    "reduced": (11, 2),
    "groups": (0, 2),
    "drained": (0, 0),
}


def validate(state, tasks, groups):
    demands = state.pending_resource_requests
    assert len(demands) == int(bool(tasks))
    if tasks:
        assert demands[0].count == tasks
        assert dict(demands[0].request.resources_bundle) == {"CPU": 1}
    placements = state.placement_group_load.placement_group_data
    gangs = state.pending_gang_resource_requests
    ids = {pg.placement_group_id.hex() for pg in placements}
    assert len(ids) == len(placements) == len(gangs) == groups
    for pg in placements:
        assert pg.strategy == PlacementStrategy.STRICT_SPREAD
        assert pg.state == PlacementGroupTableData.PENDING
        assert [dict(b.unit_resources) for b in pg.bundles] == [{"CPU": 1}] * 2
        for index, b in enumerate(pg.bundles):
            assert b.bundle_id.placement_group_id == pg.placement_group_id
            assert b.bundle_id.bundle_index == index
    for gang in gangs:
        token, suffix = gang.details.split(":", 1)
        ids.remove(token)
        assert suffix == "STRICT_SPREAD|PENDING"
        assert len(gang.bundle_selectors) == 1
        assert list(gang.bundle_selectors[0].resource_requests) == list(gang.requests)
        assert len(gang.requests) == 2
        for req in gang.requests:
            assert dict(req.resources_bundle) == {"CPU": 1}
            assert len(req.placement_constraints) == 1
            assert (
                req.placement_constraints[0].anti_affinity.label_name == "_PG_" + token
            )


def v1(state, cap, launches, unmet, failed):
    from ray.autoscaler._private import resource_demand_scheduler as s
    from ray.autoscaler._private.monitor import parse_resource_demands

    class Head:
        def node_tags(self, node):
            return {
                s.TAG_RAY_NODE_KIND: s.NODE_KIND_HEAD,
                s.TAG_RAY_USER_NODE_TYPE: "head",
            }

        def internal_ip(self, node):
            return node

    types = {
        "head": {"resources": {"CPU": 0}, "max_workers": 0},
        "cpu": {"resources": {"CPU": 4}, "max_workers": cap},
    }
    args = (
        ["h"],
        {},
        parse_resource_demands(state.pending_resource_requests),
        {"h": {"CPU": 0}},
        list(state.placement_group_load.placement_group_data),
        {"h": {"CPU": 0}},
        [],
        None,
    )
    before = copy.deepcopy(args)

    def run():
        scheduler = s.ResourceDemandScheduler(Head(), types, cap, "head", 64)
        added, residual = scheduler.get_nodes_to_launch(*args)
        assert added == ({"cpu": launches} if launches else {}), added
        # v1 does not include unplaced STRICT_SPREAD groups in this return value.
        assert residual == [{"CPU": 1}] * unmet, residual
        assert args == before

    run()
    with patch.object(s, "_fits", wraps=s._fits) as fits:
        run()
    return "-", fits.call_count


def v2(state, cap, launches, unmet, failed):
    from ray.autoscaler.v2 import scheduler as s
    from ray.autoscaler.v2.instance_manager.config import NodeTypeConfig

    request = s.SchedulingRequest(
        disable_launch_config_check=True,
        node_type_configs={"cpu": NodeTypeConfig("cpu", 0, cap, resources={"CPU": 4})},
        resource_requests=list(state.pending_resource_requests),
        gang_resource_requests=list(state.pending_gang_resource_requests),
    )
    before = copy.deepcopy(request)

    def run():
        reply = s.ResourceDemandScheduler().schedule(request)
        assert request == before
        assert [(r.instance_type, r.count) for r in reply.to_launch] == (
            [("cpu", launches)] if launches else []
        ), reply
        assert reply.cluster_resources == ({"CPU": 4 * launches} if launches else {})
        assert reply.infeasible_resource_requests == (
            [request.resource_requests[0].request] * unmet if unmet else []
        )
        assert reply.infeasible_gang_resource_requests == (
            list(request.gang_resource_requests) if failed else []
        )
        assert not reply.infeasible_cluster_resource_constraints
        assert not reply.to_terminate and not reply.to_ippr

    run()
    original = copy._reconstruct
    deep = 0

    def counted(obj, memo, *args, **kwargs):
        nonlocal deep
        if isinstance(obj, s.SchedulingNode) and memo is not None:
            deep += 1
        return original(obj, memo, *args, **kwargs)

    with patch.object(copy, "_reconstruct", counted):
        run()
    return failed, deep


def main(case, source):
    schedule = {"16": v1, "23": v2}[case]
    if source.is_file():
        with gzip.open(source, "rt") as fixture:
            trace = json.load(fixture)
        assert trace.keys() == PLAN.keys()
    print(
        "phase    tasks groups cap launches unmet failed",
        "fits" if case == "16" else "deep",
    )
    for phase, (tasks, groups) in PLAN.items():
        if source.is_file():
            state = ParseDict(trace[phase], ClusterResourceState())
        else:
            state = ClusterResourceState.FromString((source / phase).read_bytes())
        validate(state, tasks, groups)
        for cap in (64, 2, 1):
            # With 2+ workers all groups can share the same pair of 4-CPU nodes.
            reserved = 2 * groups if cap >= 2 else 0
            failed = groups if cap < 2 else 0
            launches = min(cap, max(2 if reserved else 0, (tasks + reserved + 3) // 4))
            unmet = max(0, tasks + reserved - 4 * launches)
            rejected, work = schedule(state, cap, launches, unmet, failed)
            print(
                f"{phase:<8} {tasks:5} {groups:6} {cap:3} {launches:8} {unmet:5} {rejected:>6} {work:4}"
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    main(sys.argv[1], Path(sys.argv[2]))
