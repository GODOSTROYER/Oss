"""Manually retry failed selector trials within the pinned scheduler."""

import sys
from copy import deepcopy
from pathlib import Path

from ray.autoscaler.v2._gang_search import (
    _TRIAL_SIBLING_KEY,
    _try_schedule_bundle_selector,
)
from ray.autoscaler.v2.scheduler import ResourceDemandScheduler as Scheduler
from ray.autoscaler.v2.scheduler import ResourceRequestSource
from ray.core.generated.common_pb2 import LabelSelectorOperator

# ray_run.py invokes this script through runpy from outside this directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import workload as w

if not __debug__:
    raise RuntimeError("Enable assertions")

src = ResourceRequestSource.PENDING_DEMAND
IN = LabelSelectorOperator.LABEL_OPERATOR_IN


def verify(req, first, second):
    gang = w.GangResourceRequest(bundle_selectors=[first, second])
    req.gang_resource_requests = [gang]
    original = deepcopy(req)
    ctx = Scheduler.ScheduleContext.from_schedule_request(req)
    fresh = Scheduler.ScheduleContext.from_schedule_request(deepcopy(req))
    borrowed, snapshot = ctx.peek_nodes(), ctx.get_nodes()
    capacity = (ctx.get_headroom(), ctx.get_node_type_available())
    traces = []

    def trace(trial, requests, source):
        nodes, missing = Scheduler._try_schedule(trial, requests, source)
        traces.append(
            (
                len(missing),
                [
                    (
                        n.cloud_instance_id,
                        n.labels.copy(),
                        bool(
                            n.ippr_status and n.ippr_status.has_resize_request_to_send()
                        ),
                    )
                    for n in nodes
                    if n.get_sched_requests(src)
                ],
            )
        )
        return nodes, missing

    _, failed = _try_schedule_bundle_selector(
        ctx, gang.bundle_selectors[0], try_schedule_fn=trace
    )
    assert failed and any(items for _, items in traces), traces
    print("Infeasible primary partial work", traces)
    assert borrowed == snapshot == ctx.peek_nodes() and req == original
    assert capacity == (ctx.get_headroom(), ctx.get_node_type_available())
    assert ctx.get_ippr_requests() == []
    retry, failed = _try_schedule_bundle_selector(
        ctx, gang.bundle_selectors[1], try_schedule_fn=Scheduler._try_schedule
    )
    direct, missed = _try_schedule_bundle_selector(
        fresh, gang.bundle_selectors[1], try_schedule_fn=Scheduler._try_schedule
    )
    assert not failed and not missed and retry == direct
    assert borrowed == snapshot == ctx.peek_nodes() and req == original
    ctx.update(retry)
    assert borrowed == snapshot
    assert all(_TRIAL_SIBLING_KEY not in n.labels for n in retry)
    print(
        "Fallback equal to fresh trial",
        [
            (n.cloud_instance_id, n.labels, len(n.get_sched_requests(src)))
            for n in retry
        ],
    )
    return ctx, traces


req = w.resize(2)
for i, inst in enumerate(req.current_instances):
    inst.ray_node.labels["slot"] = str(i)


def cpu(slot):
    return w.Requests.make(
        {"CPU": 4}, [(w.ANTI, "pg-cpu", "")], label_selectors=[[("slot", IN, [slot])]]
    )


a = w.BundleSelector(resource_requests=[cpu("1"), cpu("1")])
b = w.BundleSelector(resource_requests=[cpu("1"), cpu("0")])
ctx, traces = verify(req, a, b)
assert any(q for _, items in traces for _, _, q in items)
assert [s.cloud_instance_id for s in ctx.get_ippr_requests()] == ["pod-1"]
assert all(len(n.get_sched_requests(src)) == 1 for n in ctx.peek_nodes())
req = w.replicas(6, running=4)
req.current_instances[1].ray_node.available_resources["GPU"] = 0


def gpu(missing=False):
    return w.Requests.make(
        {"GPU": 4},
        [(w.ANTI, "pg-gpu", "")],
        label_selectors=[[("accel", IN, ["missing"])]] if missing else [],
    )


def local(rack, missing):
    bs = w.local_group([gpu(), gpu(), gpu(missing)]).bundle_selectors[0]
    bs.locality_requirement.label_selector.label_constraints.add(
        label_key=w.RACK, operator=IN, label_values=[rack]
    )
    return bs


ctx, traces = verify(req, local("rack-0", True), local("rack-1", False))
assert any(
    _TRIAL_SIBLING_KEY in labels for _, items in traces for _, labels, _ in items
)
pending = [n for n in ctx.peek_nodes() if not n.is_running]
assert len(pending) == 2 and all(n.labels[w.RACK] == "rack-1" for n in pending)
assert sorted(len(n.get_sched_requests(src)) for n in pending) == [0, 1]
print("Two targeted selector retry checks passed")
