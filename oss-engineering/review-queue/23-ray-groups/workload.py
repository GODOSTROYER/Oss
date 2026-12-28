"""Measure one complete Ray v2 schedule at a time via ../ray_run.py 23."""

import argparse
import copy
import time
from dataclasses import replace
from unittest.mock import patch

from ray.autoscaler.v2 import scheduler as s
from ray.autoscaler.v2.instance_manager.config import (
    NodeTypeConfig,
    WorkerReplicaConfig,
)
from ray.autoscaler.v2.instance_manager.node_provider import CloudInstance
from ray.autoscaler.v2.instance_manager.replica_view import MultiHostReplicaView
from ray.autoscaler.v2.schema import (
    AutoscalerInstance,
    IPPRGroupSpec,
    IPPRSpecs,
    IPPRStatus,
)
from ray.autoscaler.v2.utils import ResourceRequestUtil as Requests
from ray.core.generated.autoscaler_pb2 import (
    BundleSelector,
    GangResourceRequest,
    LocalityConstraint,
    LocalityRequirement,
    NodeState,
    NodeStatus,
)
from ray.core.generated.common_pb2 import PlacementStrategy
from ray.core.generated.instance_manager_pb2 import Instance, NodeKind

CPU = {"CPU": 16, "memory": 64e9}
GPU = {"CPU": 8, "GPU": 4}
POD = {"CPU": 1, "memory": 1024}
RACK = "ray.io/rack"
ANTI = Requests.PlacementConstraintType.ANTI_AFFINITY


def worker(config, i, free, labels=None, replica=None):
    """Use free=None for an allocated worker whose raylet is still starting."""
    cid = f"pod-{i}"
    nid = f"ray-{i}"
    running = free is not None
    return AutoscalerInstance(
        cloud_instance_id=cid,
        cloud_instance_replica_id=replica,
        im_instance=Instance(
            instance_id=f"im-{i}",
            instance_type=config.name,
            cloud_instance_id=cid,
            node_kind=NodeKind.WORKER,
            node_id=nid if running else "",
            status=Instance.RAY_RUNNING if running else Instance.ALLOCATED,
            launch_request_id=replica or "",
        ),
        ray_node=(
            NodeState(
                node_id=nid.encode(),
                instance_id=cid,
                ray_node_type_name=config.name,
                total_resources=config.resources,
                available_resources=free,
                labels=labels or config.labels,
                status=NodeStatus.RUNNING,
            )
            if running
            else None
        ),
    )


def local_group(bundles):
    locality = LocalityRequirement(
        locality_constraint=LocalityConstraint(
            label_name=RACK, placement_strategy=PlacementStrategy.STRICT_PACK
        )
    )
    selector = BundleSelector(resource_requests=bundles, locality_requirement=locality)
    return GangResourceRequest(requests=bundles, bundle_selectors=[selector])


def replicas(n, running=0):
    config = NodeTypeConfig(
        "gpu", 0, n, resources=GPU, replica_config=WorkerReplicaConfig(2)
    )
    instances = [
        worker(
            config,
            i,
            GPU if i < running else None,
            labels={RACK: f"rack-{i // 2}"},
            replica=f"rep-{i // 2}",
        )
        for i in range(n)
    ]
    cloud = {
        w.cloud_instance_id: CloudInstance(
            w.cloud_instance_id,
            "gpu",
            NodeKind.WORKER,
            True,
            replica_id=w.cloud_instance_replica_id,
        )
        for w in instances
    }
    return s.SchedulingRequest(
        disable_launch_config_check=True,
        node_type_configs={"gpu": config},
        current_instances=instances,
        replica_view=MultiHostReplicaView.build(
            [w.im_instance for w in instances], cloud, {"gpu": 2}
        ),
        gang_resource_requests=[
            local_group([Requests.make({"GPU": 4})]) for _ in instances
        ],
    )


def resize(n):
    config = NodeTypeConfig("pod", 0, n, resources=POD)
    spec = IPPRGroupSpec(
        min_cpu=1, max_cpu=4, min_memory=1024, max_memory=4096, resize_timeout=60
    )
    instances = [worker(config, i, POD) for i in range(n)]
    statuses = {
        w.cloud_instance_id: IPPRStatus(
            cloud_instance_id=w.cloud_instance_id,
            spec=spec,
            current_cpu=1,
            current_memory=1024,
            desired_cpu=1,
            desired_memory=1024,
            raylet_id=w.im_instance.node_id,
        )
        for w in instances
    }
    statuses["pod-0"] = replace(
        statuses["pod-0"],
        desired_cpu=4,
        desired_memory=4096,
        resizing_at=100,
        k8s_resize_status="inprogress",
    )
    return s.SchedulingRequest(
        disable_launch_config_check=True,
        node_type_configs={"pod": config},
        current_instances=instances,
        ippr_specs=IPPRSpecs(groups={"pod": spec}),
        ippr_statuses=statuses,
        gang_resource_requests=[
            GangResourceRequest(requests=[Requests.make({"CPU": 4})]) for _ in instances
        ],
    )


def demand(n, groups, *, tasks=False, capped=False):
    config = NodeTypeConfig("cpu", 0, n + groups, resources=CPU)
    req = s.SchedulingRequest(
        disable_launch_config_check=True,
        node_type_configs={
            "cpu": config,
            "gpu": NodeTypeConfig("gpu", 0, n + groups, resources={**CPU, "GPU": 1}),
        },
        current_instances=[worker(config, i, {}) for i in range(n)],
    )
    if tasks:
        req.resource_requests = Requests.group_by_count(
            [Requests.make({"CPU": 8})] * (2 * groups)
        )
        return req

    if capped:
        # Two half-worker bundles fit on the one free node only without
        # strict spread. Every failed group must release the first bundle.
        req.max_num_nodes = n
        req.current_instances[-1] = worker(config, n - 1, CPU)
        for i in range(groups):
            bundle = Requests.make({"CPU": 8}, [(ANTI, f"_PG_{i}", "")])
            req.gang_resource_requests.append(
                GangResourceRequest(requests=[bundle] * 2)
            )
        groups = 1
    req.gang_resource_requests.extend(
        GangResourceRequest(requests=[Requests.make({"CPU": 16})])
        for _ in range(groups)
    )
    return req


def measure(name, request, resources, launches=0, failed=(), resizes=()):
    def check(reply):
        assert reply.cluster_resources == resources, (name, reply)
        assert [(r.instance_type, r.count) for r in reply.to_launch] == (
            [("cpu", launches)] if launches else []
        ), (name, reply)
        assert reply.infeasible_gang_resource_requests == list(failed), (name, reply)
        assert not reply.infeasible_resource_requests
        assert not reply.infeasible_cluster_resource_constraints
        assert not reply.to_terminate
        assert sorted(reply.to_ippr, key=lambda r: r.cloud_instance_id) == sorted(
            resizes, key=lambda r: r.cloud_instance_id
        )

    # CPython passes a memo only for deepcopy. Count actual reconstructed
    # SchedulingNodes, including those nested in lists, once per warmup.
    original = copy._reconstruct
    deep = shallow = 0

    def counted(obj, memo, *args, **kwargs):
        nonlocal deep, shallow
        if isinstance(obj, s.SchedulingNode):
            if memo is None:
                shallow += 1
            else:
                deep += 1
        return original(obj, memo, *args, **kwargs)

    before = copy.deepcopy(request)
    run = s.ResourceDemandScheduler().schedule
    with patch.object(copy, "_reconstruct", counted):
        check(run(request))
    assert copy._reconstruct is original and deep > 0 and request == before
    elapsed = repetitions = 0
    while elapsed < 30_000_000:
        start = time.process_time_ns()
        reply = run(request)
        elapsed += time.process_time_ns() - start
        repetitions += 1
        check(reply)
        assert request == before
    print(f"{name}_deepcopies {deep}")
    if request.replica_view is not None:
        print(f"{name}_all_copies {deep + shallow}")
    else:
        assert not shallow
    print(f"{name}_ms {elapsed / repetitions / 1e6:.6f}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nodes", type=int, default=500)
    parser.add_argument("--groups", type=int, default=40)
    args = parser.parse_args()
    n, g = args.nodes, args.groups
    if not __debug__ or n < 1 or g < 2 or g % 2:
        parser.error(
            "Enable assertions and supply positive nodes and positive even groups"
        )

    def totals(nodes):
        return {key: nodes * amount for key, amount in CPU.items()}

    for count in (g // 2, g):
        measure(
            f"busy_{n}_{count}", demand(n, count), totals(n + count), launches=count
        )
    measure(f"tasks_{n}_{2 * g}", demand(n, g, tasks=True), totals(n + g), launches=g)
    capped = demand(n, g, capped=True)
    measure(
        f"spread_{n}_{g}", capped, totals(n), failed=capped.gang_resource_requests[:-1]
    )

    # Limit secondary cases when scaling the primary experiment.
    m = min(40, g)
    pods = resize(m)
    resizes = [
        replace(status, desired_cpu=4, desired_memory=4096, k8s_resize_status="new")
        for status in pods.ippr_statuses.values()
        if not status.is_in_progress()
    ]
    measure(f"ippr_{m}", pods, {"CPU": 4 * m, "memory": 4096 * m}, resizes=resizes)
    measure(f"replicas_{m}", replicas(m), {"CPU": 8 * m, "GPU": 4 * m})


if __name__ == "__main__":
    main()
