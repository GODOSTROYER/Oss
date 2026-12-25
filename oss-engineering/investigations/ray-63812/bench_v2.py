"""Autoscaler v2 ResourceDemandScheduler.schedule() scaling, unmodified nightly code.
usage: python bench_v2.py [max_n] [workloads,...]
 tasks2    : N identical {CPU:8} task demands, 2 per new node (v1 'uniform2' analogue)
 pg1       : N pending placement groups, 1 bundle {CPU:16} each => 1 new node per PG
 pg_exist  : 200 pending 1-bundle PGs that fit nowhere existing, N running full nodes
Counts copy.deepcopy(SchedulingNode) (deterministic) as well as process CPU time.
"""
import sys, time, logging
import ray
from ray.autoscaler.v2 import scheduler as s
from ray.autoscaler.v2.schema import AutoscalerInstance, NodeType
from ray.autoscaler.v2.instance_manager.config import NodeTypeConfig
from ray.autoscaler.v2.utils import ResourceRequestUtil as U
from ray.core.generated.autoscaler_pb2 import GangResourceRequest, NodeState, NodeStatus
from ray.core.generated.instance_manager_pb2 import Instance, NodeKind
logging.disable(logging.CRITICAL)
CFG = {
    "cpu16": NodeTypeConfig(name="cpu16", resources={"CPU": 16, "memory": 64e9}, min_worker_nodes=0, max_worker_nodes=10**6),
    "gpu": NodeTypeConfig(name="gpu", resources={"CPU": 16, "memory": 64e9, "GPU": 1}, min_worker_nodes=0, max_worker_nodes=10**6),
}
def inst(i):
    return AutoscalerInstance(
        ray_node=NodeState(node_id=str(i).encode(), ray_node_type_name="cpu16", available_resources={}, total_resources={"CPU": 16, "memory": 64e9}, status=NodeStatus.RUNNING, instance_id=f"c{i}"),
        im_instance=Instance(instance_id=f"i{i}", instance_type="cpu16", status=Instance.RAY_RUNNING, node_kind=NodeKind.WORKER, cloud_instance_id=f"c{i}", node_id=str(i)),
        cloud_instance_id=f"c{i}")
def req(w, n):
    kw = dict(resource_requests=[], gang_resource_requests=[], cluster_resource_constraints=[], current_instances=[], node_type_configs=CFG, max_num_nodes=None, disable_launch_config_check=True)
    if w == "tasks2":
        kw["resource_requests"] = U.group_by_count([U.make({"CPU": 8})] * n)
    else:
        g, e = (n, 0) if w == "pg1" else (200, n)
        kw["gang_resource_requests"] = [GangResourceRequest(requests=[U.make({"CPU": 16})]) for _ in range(g)]
        kw["current_instances"] = [inst(i) for i in range(e)]
    return s.SchedulingRequest(**kw)
N = [0]
if __name__ == "__main__":
    mx = int(sys.argv[1]); ws = sys.argv[2].split(",")
    print("ray", ray.__commit__)
    for w in ws:
        n = 250
        while n <= mx:
            r = req(w, n); t = time.process_time()
            rep = s.ResourceDemandScheduler().schedule(r); t = time.process_time() - t
            N[0] = 0
            def rx(self, p, _o=object.__reduce_ex__): N[0] += 1; return _o(self, p)
            s.SchedulingNode.__reduce_ex__ = rx
            s.ResourceDemandScheduler().schedule(req(w, n)); del s.SchedulingNode.__reduce_ex__
            print(f"{w:9} N={n:6} cpu={t:8.3f}s node_deepcopies={N[0]:9} launch={ {x.instance_type:x.count for x in rep.to_launch} }", flush=True)
            n *= 2
