"""Run via ../ray_run.py 23 on each checkout. Compare stdout or --trace files."""

import argparse
import copy
import hashlib
import json
import random
import sys
from collections import Counter
from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path

from google.protobuf.message import Message
from ray.autoscaler.v2 import scheduler as s
from ray.autoscaler.v2._gang_search import _TRIAL_SIBLING_KEY, _gang_request_sort_key
from ray.autoscaler.v2.utils import ResourceRequestUtil as Requests
from ray.core.generated.autoscaler_pb2 import (
    ClusterResourceConstraint,
    GangResourceRequest,
)
from ray.core.generated.common_pb2 import LabelSelectorOperator
from ray.core.generated.instance_manager_pb2 import LaunchRequest, TerminationRequest

# ray_run uses runpy.run_path, which does not add the probe directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import workload as w

Scheduler = s.ResourceDemandScheduler
PENDING = s.ResourceRequestSource.PENDING_DEMAND
IN = LabelSelectorOperator.LABEL_OPERATOR_IN


def wire(value):
    """Preserve list order and every field except generated action IDs/timestamps."""
    if isinstance(value, Message):
        if isinstance(value, (LaunchRequest, TerminationRequest)):
            value = copy.deepcopy(value)
            assert value.id
            value.ClearField("id")
            if isinstance(value, LaunchRequest):
                assert value.request_ts_ms > 0
                value.ClearField("request_ts_ms")
        return value.SerializeToString(deterministic=True).hex()
    if is_dataclass(value):
        return {f.name: wire(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, dict):
        return {wire(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def directed():
    yield w.demand(6, 4)
    yield w.demand(6, 4, capped=True)
    yield w.demand(6, 4, tasks=True)
    # An infeasible group can tentatively consume the in-flight resize
    # and queue a second one. Both effects must disappear on failure.
    pods = w.resize(3)
    pods.gang_resource_requests.insert(
        0, GangResourceRequest(requests=[Requests.make({"CPU": c}) for c in (4, 4, 9)])
    )
    yield pods
    yield w.replicas(4)
    # The first rack needs a pending sibling. A second unused replica
    # must remain available to later trials, without a leaked rack label.
    hosts = w.replicas(6, running=2)
    hosts.gang_resource_requests = [
        w.local_group([Requests.make({"GPU": 4})] * n) for n in (3, 2, 1)
    ]
    yield hosts


def generate(rng, i):
    if i % 4 == 0:
        n = rng.choice([2, 4, 6])
        req = w.replicas(n, running=rng.randint(0, n))
    elif i % 4 == 1:
        req = w.resize(rng.randint(2, 5))
        if rng.choice([True, False]):
            req.ippr_statuses["pod-1"].suggested_max_cpu = 2
        if rng.choice([True, False]):
            req.ippr_statuses["pod-0"].resizing_at = None
            req.ippr_statuses["pod-0"].k8s_resize_status = "new"
    else:
        req = w.demand(0, rng.randint(2, 8))
        for j, cfg in enumerate(req.node_type_configs.values()):
            cfg.labels["zone"] = str(j)
            cfg.priority = rng.randint(0, 2)
            for k in range(rng.randint(0, 4)):
                free = dict(cfg.resources, CPU=rng.choice([0, 0.5, 4, 16]))
                if rng.random() < 0.25:
                    free = None
                req.current_instances.append(w.worker(cfg, j * 10 + k, free))
        req.max_num_nodes = rng.randint(1, 10)

    def bundle(constraints=None):
        if req.replica_view:
            shape = {"GPU": rng.choice([1, 2, 4, 5])}
        else:
            shape = {"CPU": rng.choice([0.5, 1, 2, 3, 4, 8, 16, 32])}
            if not req.ippr_specs and rng.random() < 0.3:
                shape["GPU"] = 1
        selectors = []
        if "cpu" in req.node_type_configs and rng.random() < 0.4:
            selectors.append([("zone", IN, [rng.choice(["0", "1", "missing"])])])
            if rng.random() < 0.5:
                selectors.append([])
        return Requests.make(shape, constraints, label_selectors=selectors)

    req.gang_resource_requests = []
    for j in range(rng.randint(1, 5)):
        constraints = [(w.ANTI, f"_PG_{j}", "")] if rng.random() < 0.5 else None
        bundles = [bundle(constraints) for _ in range(rng.randint(1, 3))]
        if req.replica_view:
            gang = w.local_group(bundles)
            if rng.random() < 0.4:
                loc = gang.bundle_selectors[0].locality_requirement
                loc.label_selector.label_constraints.add(
                    label_key=w.RACK, operator=IN, label_values=["rack-0"]
                )
        else:
            gang = GangResourceRequest(requests=bundles)
        req.gang_resource_requests.append(gang)
    req.resource_requests = Requests.group_by_count(
        [bundle() for _ in range(rng.randint(0, 5))]
    )
    if rng.random() < 0.3:
        req.cluster_resource_constraints = [
            ClusterResourceConstraint(
                resource_requests=Requests.group_by_count([bundle()])
            )
        ]
    return req


def observe(req, counts):
    original = copy.deepcopy(req)
    reply = Scheduler().schedule(req)
    assert req == original
    # Replay the scheduling stages with explicit retries. Compare to the
    # public reply as well as recording the internal per-node assignments.
    ctx = Scheduler.ScheduleContext.from_schedule_request(req)
    Scheduler._terminate_outdated_nodes(ctx)
    Scheduler._enforce_min_workers_per_type(ctx)
    Scheduler._enforce_max_workers_per_type(ctx)
    Scheduler._enforce_max_workers_global(ctx)
    constraints = Scheduler._enforce_resource_constraints(
        ctx, req.cluster_resource_constraints
    )
    failed = []
    steps = []
    placed = 0
    for group in sorted(
        req.gang_resource_requests, key=_gang_request_sort_key, reverse=True
    ):
        previous = ctx.peek_nodes()
        before = ctx.get_nodes()
        available = ctx.get_node_type_available(), ctx.get_headroom()
        missed = Scheduler._sched_gang_resource_requests(ctx, [group])
        if missed:
            assert missed == [group] and ctx.peek_nodes() == before
            assert Scheduler._sched_gang_resource_requests(ctx, [group]) == missed
            assert ctx.peek_nodes() == before
            assert (ctx.get_node_type_available(), ctx.get_headroom()) == available
            failed.append(group)
        else:
            placed += len(group.requests)
        assert previous == before
        nodes = ctx.peek_nodes()
        assert all(_TRIAL_SIBLING_KEY not in n.labels for n in nodes)
        assert sum(len(n.get_sched_requests(PENDING)) for n in nodes) == placed
        steps.append(wire(nodes))
    ctx.set_infeasible_gang_requests(failed)
    tasks = Scheduler._sched_resource_requests(
        ctx, Requests.ungroup_by_count(req.resource_requests)
    )
    Scheduler._enforce_idle_termination(ctx)
    replay = s.SchedulingReply(
        to_launch=ctx.get_launch_requests(),
        to_terminate=ctx.get_terminate_requests(),
        to_ippr=ctx.get_ippr_requests(),
        cluster_resources=ctx.get_cluster_resources(),
        infeasible_resource_requests=tasks,
        infeasible_gang_resource_requests=failed,
        infeasible_cluster_resource_constraints=constraints,
    )
    assert wire(reply) == wire(replay), (reply, replay)
    assert req == original
    counts.update(
        cases=1,
        groups=len(steps),
        failed_and_retried=len(failed),
        ippr_cases=int(bool(req.ippr_specs)),
        replica_cases=int(bool(req.replica_view)),
        launches=sum(a.count for a in reply.to_launch),
        resizes=len(reply.to_ippr),
        terminations=len(reply.to_terminate),
    )
    return {
        "reply": wire(reply),
        "groups": steps,
        "final_nodes": wire(ctx.peek_nodes()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=63812)
    parser.add_argument("--cases", type=int, default=300)
    parser.add_argument("--trace", type=argparse.FileType("x"))
    args = parser.parse_args()
    if not __debug__ or args.cases < 1:
        parser.error("Use a positive random case count with Python assertions enabled")
    counts = Counter()
    digest = hashlib.sha256()
    rng = random.Random(args.seed)
    for label, cases in (
        ("directed", directed()),
        ("random", (generate(rng, i) for i in range(args.cases))),
    ):
        for i, req in enumerate(cases):
            try:
                result = observe(req, counts)
            except Exception as exc:
                raise AssertionError(
                    f"{label} case {i}, seed {args.seed}: {req!r}"
                ) from exc
            line = (
                json.dumps([label, i, result], sort_keys=True, separators=(",", ":"))
                + "\n"
            )
            digest.update(line.encode())
            if args.trace:
                args.trace.write(line)
    print(f"seed={args.seed}", *(f"{k}={v}" for k, v in counts.items()))
    print("trace_sha256", digest.hexdigest())


if __name__ == "__main__":
    main()
