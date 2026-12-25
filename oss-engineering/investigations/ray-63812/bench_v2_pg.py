"""Compare v2 pg workloads: master vs plugin_v2_peek. usage: bench_v2_pg.py {master|peek}"""
import sys, time
import bench_v2 as b
if sys.argv[1] == "peek": import plugin_v2_peek
for w, n in (("pg_exist", 250), ("pg_exist", 1000), ("pg_exist", 4000), ("pg1", 250), ("pg1", 500), ("pg1", 1000)):
    r = b.req(w, n); t = time.process_time(); rep = b.s.ResourceDemandScheduler().schedule(r); t = time.process_time() - t
    N = [0]
    def rx(self, p, _o=object.__reduce_ex__): N[0] += 1; return _o(self, p)
    b.s.SchedulingNode.__reduce_ex__ = rx; b.s.ResourceDemandScheduler().schedule(b.req(w, n)); del b.s.SchedulingNode.__reduce_ex__
    print(sys.argv[1], w, n, f"cpu={t:.2f}s copies={N[0]}", {x.instance_type: x.count for x in rep.to_launch}, "infeasible", len(rep.infeasible_gang_resource_requests), flush=True)
