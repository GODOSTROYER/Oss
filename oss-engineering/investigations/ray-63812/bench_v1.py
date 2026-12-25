"""ray#63812: deterministic work counts + process CPU time for autoscaler v1
get_nodes_for (unmodified code from the installed Ray wheel).

usage: python bench_v1.py [max_n]
Workloads
  uniform2 : N x {CPU:8,memory:1e9}; types cpu16 (2 fit) and gpu node; two per node
  uniform1 : N x {CPU:16}; one per node  (worst case, nodes == N)
  distinct : N distinct {CPU:8,memory:1e9+i}; 2 fit per node (control: no batching possible)
"""
import sys, time, statistics
from functools import partial
import ray
from ray.autoscaler._private import resource_demand_scheduler as r

NT = {
    "cpu16": {"resources": {"CPU": 16, "memory": 64e9}, "max_workers": 10**6},
    "gpu": {"resources": {"CPU": 16, "memory": 64e9, "GPU": 1}, "max_workers": 10**6},
    "head": {"resources": {"CPU": 0}, "max_workers": 0},
}
W = {
    "uniform2": lambda n: [{"CPU": 8, "memory": 1e9} for _ in range(n)],
    "uniform1": lambda n: [{"CPU": 16} for _ in range(n)],
    "distinct": lambda n: [{"CPU": 8, "memory": 1e9 + i} for i in range(n)],
}
SC = partial(r._default_utilization_scorer, node_availability_summary=None)

def run(n, w, count=False):
    c = {"_fits": 0, "sort_keyed": 0, "pack_calls": 0, "score_calls": 0}
    of, og, os_ = r._fits, r.get_bin_pack_residual, r._resource_based_utilization_scorer
    if count:
        def f(a, b): c["_fits"] += 1; return of(a, b)
        def g(a, b, strict_spread=False):
            c["pack_calls"] += 1; c["sort_keyed"] += len(b); return og(a, b, strict_spread)
        def s(*a, **k): c["score_calls"] += 1; return os_(*a, **k)
        r._fits, r.get_bin_pack_residual, r._resource_based_utilization_scorer = f, g, s
    d = W[w](n)
    t = time.process_time()
    try:
        out, res = r.get_nodes_for(NT, {}, "head", 10**6, d, utilization_scorer=SC)
    finally:
        r._fits, r.get_bin_pack_residual, r._resource_based_utilization_scorer = of, og, os_
    return time.process_time() - t, dict(out), len(res), c

if __name__ == "__main__":
    mx = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    print("ray", ray.__version__, ray.__commit__)
    print(f"{'load':9}{'N':>6} {'cpu_s(med3)':>11} {'nodes':>12} {'_fits':>12} {'sort_keyed':>12} score pack")
    for w in W:
        n = 500
        while n <= mx:
            reps = 3 if n <= 2000 else 1
            ts = [run(n, w)[0] for _ in range(reps)]
            _, out, res, c = run(n, w, True)
            print(f"{w:9}{n:6} {statistics.median(ts):11.3f} {sum(out.values()):12} {c['_fits']:12} {c['sort_keyed']:12} {c['score_calls']} {c['pack_calls']}", flush=True)
            n *= 2
