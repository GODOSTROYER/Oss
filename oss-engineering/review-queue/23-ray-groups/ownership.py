"""Retain gang trial nodes while the pinned Ray scheduler processes later work."""

import sys
from copy import deepcopy
from pathlib import Path

from ray.autoscaler.v2._gang_search import _try_schedule_bundle_selector
from ray.autoscaler.v2.scheduler import ResourceDemandScheduler as Scheduler
from ray.autoscaler.v2.scheduler import ResourceRequestSource, SchedulingNodeStatus

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workload as w

if not __debug__:
    raise RuntimeError("Enable assertions")

PENDING = ResourceRequestSource.PENDING_DEMAND
context = Scheduler.ScheduleContext.from_schedule_request


def place(ctx, selector):
    return _try_schedule_bundle_selector(
        ctx, selector, try_schedule_fn=Scheduler._try_schedule
    )


def single(resource, amount):
    return w.BundleSelector(resource_requests=[w.Requests.make({resource: amount})])


def follow(req, first, name, resource, amount):
    ctx = context(req)
    original = ctx.peek_nodes()
    before = deepcopy(original)
    placed, missing = place(ctx, first)
    assert not missing and original == before
    saved = deepcopy(placed)
    (spare,) = [n for n in placed if not n.get_sched_requests(PENDING)]
    (prior,) = [n for n in original if n.cloud_instance_id == spare.cloud_instance_id]
    ctx.update(placed)

    # Retain the partial trial as well. The same work later fits by itself.
    later = w.Requests.make({resource: amount}, [(w.ANTI, "second", "yes")])
    extra = w.Requests.make({resource: 100})
    partial, missing = place(ctx, w.BundleSelector(resource_requests=[later, extra]))
    assert missing == [extra] and any(n.labels.get("second") == "yes" for n in partial)
    assert placed == saved and original == before
    partial_saved = deepcopy(partial)

    assert not Scheduler._sched_resource_requests(ctx, [later])
    (current,) = [
        n for n in ctx.peek_nodes() if n.cloud_instance_id == spare.cloud_instance_id
    ]
    assert current is not spare and current.get_sched_requests(PENDING) == [later]
    assert current.labels["second"] == "yes"
    assert current.get_available_resources(PENDING)[resource] == 0
    assert original == before and placed == saved and partial == partial_saved
    shared = spare.available_resources_for_sched is prior.available_resources_for_sched
    print(
        f"{name} shared node={spare is prior} shared resource pools={shared} prior trials unchanged"
    )
    return current


def check_idle():
    req = w.demand(2, 2, capped=True)
    req.idle_timeout_s = 1
    req.current_instances[0].ray_node.available_resources.update(w.CPU)
    for worker in req.current_instances:
        worker.ray_node.idle_duration_ms = 3000
    ctx = context(req)
    placed, missing = place(ctx, single("CPU", 16))
    assert not missing
    saved = deepcopy(placed)
    ctx.update(placed)
    Scheduler._enforce_idle_termination(ctx)
    assert (
        sum(n.status == SchedulingNodeStatus.TO_TERMINATE for n in ctx.peek_nodes())
        == 1
    )
    assert placed == saved
    print("Idle termination left prior trial unchanged")


def check_pending_ids():
    # A failed scale-from-zero trial can consume an internal replica ID.
    cfg = w.NodeTypeConfig(
        "gpu", 0, 2, resources=w.GPU, replica_config=w.WorkerReplicaConfig(2)
    )
    req = w.s.SchedulingRequest(
        disable_launch_config_check=True, node_type_configs={"gpu": cfg}
    )
    trial, fresh = context(req), context(deepcopy(req))
    _, missed = place(trial, single("GPU", 8))
    assert missed and not trial.peek_nodes()
    retry, missed = place(trial, single("GPU", 4))
    direct, failed = place(fresh, single("GPU", 4))
    assert not missed and not failed and len(retry) == len(direct) == 2
    assert retry[0].replica_id == retry[1].replica_id
    assert direct[0].replica_id == direct[1].replica_id
    normalized = deepcopy(retry)
    for node in normalized:
        node.replica_id = direct[0].replica_id
    assert normalized == direct
    for ctx, nodes in ((trial, retry), (fresh, direct)):
        ctx.update(nodes)
        assert [(r.instance_type, r.count) for r in ctx.get_launch_requests()] == [
            ("gpu", 2)
        ]
    assert trial.get_cluster_resources() == fresh.get_cluster_resources()
    print(f"Replica IDs retry={retry[0].replica_id!r} fresh={direct[0].replica_id!r}")
    print("Both trials launch two GPU workers with matching resources")


req = w.demand(2, 2, capped=True)
req.current_instances[0].ray_node.available_resources["CPU"] = 2
follow(req, single("CPU", 16), "Exhausted", "CPU", 2)
resized = follow(w.resize(2), single("CPU", 4), "Resize", "CPU", 4)
assert resized.ippr_status.has_resize_request_to_send()
group = w.local_group([w.Requests.make({"GPU": 4})])
sibling = follow(w.replicas(2), group.bundle_selectors[0], "Pending sibling", "GPU", 4)
assert w.RACK in sibling.labels
check_idle()
check_pending_ids()
print("All five ownership checks passed")
