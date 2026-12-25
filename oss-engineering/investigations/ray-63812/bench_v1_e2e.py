"""v1 end to end through ResourceDemandScheduler.get_nodes_to_launch with pending placement groups
(the reporter's path) -> shows how many times get_nodes_for runs per update."""
import time, sys
from ray.autoscaler._private import resource_demand_scheduler as r
from ray.core.generated.common_pb2 import PlacementStrategy
from ray.core.generated.gcs_pb2 import PlacementGroupTableData
from ray.core.generated.common_pb2 import Bundle
from bench_v1 import NT
class P:
    def non_terminated_nodes(self, *_): return []
calls = []
o = r.get_nodes_for
def w(*a, **k):
    t = time.process_time(); x = o(*a, **k); calls.append((len(a[4]), round(time.process_time() - t, 3))); return x
r.get_nodes_for = w
for pgs, bpp in ((1000, 1), (100, 20)):
    pg = [PlacementGroupTableData(state=PlacementGroupTableData.PENDING, strategy=PlacementStrategy.PACK,
          bundles=[Bundle(unit_resources={"CPU": 8, "memory": 1e9}) for _ in range(bpp)]) for _ in range(pgs)]
    calls.clear()
    s = r.ResourceDemandScheduler(P(), NT, 10**6, "head", 1); t = time.process_time()
    out, _ = s.get_nodes_to_launch([], {}, [], {}, pg, {}, [], None)
    print("pgs", pgs, "bundles/pg", bpp, "launch", out, "total cpu", round(time.process_time() - t, 2), "get_nodes_for calls (M, s):", calls, flush=True)
