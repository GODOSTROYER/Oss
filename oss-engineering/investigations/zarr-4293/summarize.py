import json, sys, collections, statistics as s
g = collections.defaultdict(list)
for l in open(sys.argv[1]):
    d = json.loads(l); g[(d["case"], d["store"], d["chunk"], d["label"])].append(d)
m = {k: {f: s.median(x[f] for x in v) for f in ("w_med","r_med","w_cpu","r_cpu")} | {"w_lo": min(x["w_min"] for x in v), "r_lo": min(x["r_min"] for x in v), "nch": v[0]["nch"], "n": len(v)} for k, v in g.items()}
print("median over processes of per-process median; min over everything; ms")
print(f"{'case':8} {'store':6} {'chunk':>9} {'nch':>5} {'variant':8} {'w_med':>8} {'w_min':>8} {'w_cpu':>8} {'r_med':>8} {'r_min':>8} {'r_cpu':>8}  n")
for k in sorted(m): v = m[k]; print(f"{k[0]:8} {k[1]:6} {k[2]:9} {v['nch']:5} {k[3]:8} {v['w_med']:8.1f} {v['w_lo']:8.1f} {v['w_cpu']:8.1f} {v['r_med']:8.1f} {v['r_lo']:8.1f} {v['r_cpu']:8.1f}  {v['n']}")
