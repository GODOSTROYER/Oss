"""Exploratory prototype only (NOT for submission): batch whole-node launches in
autoscaler v1 get_nodes_for, plus a randomized equivalence check against master.

Rule: after the normal round picks best type T and packs a multiset P of demands,
the next round is *provably identical* while (a) every shape still has at least as
many copies left as it had... which is only simple for a single remaining shape:
all remaining demands equal => scorer input differs only in list length, and a full
node's packing/score does not change while >= k_max copies remain, where k_max is
the most copies any node type could take. So we may repeat T until fewer than
k_max copies remain, or T hits its max_workers / the global cap.
Valid only for the built-in scorer: a plugin scorer may look at the demand list.
"""
import argparse, collections, random, time
from functools import partial
import ray
from ray.autoscaler._private import resource_demand_scheduler as r

orig = r.get_nodes_for

def copies(node, d):
    node = dict(node); k = 0
    if not any(v > 0 for v in d.values()):
        return None
    while r._fits(node, d):
        r._inplace_subtract(node, d); k += 1
    return k

def fast(node_types, existing, head, max_to_add, resources, utilization_scorer, strict_spread=False):
    if strict_spread or len(resources) < 2 or any(x != resources[0] for x in resources):
        return orig(node_types, existing, head, max_to_add, resources, utilization_scorer, strict_spread)
    d, left = resources[0], len(resources)
    ks = {t: copies(c["resources"], d) for t, c in node_types.items()}
    if None in ks.values():
        return orig(node_types, existing, head, max_to_add, resources, utilization_scorer, strict_spread)
    out = collections.defaultdict(int)
    while left and sum(out.values()) < max_to_add:
        room = {t: c.get("max_workers", 0) + (t == head) - existing.get(t, 0) - out.get(t, 0)
                for t, c in node_types.items()}
        open_ks = [ks[t] for t in node_types if room[t] > 0]
        kmax = max(open_ks, default=0)
        cur = {t: n + out.get(t, 0) for t, n in {**dict.fromkeys(node_types, 0), **existing}.items()}
        # one ordinary round; the scorer never looks past the first kmax copies except for the tail
        probe = [d] * min(left, kmax + 1) if kmax else [d] * left
        one, res = orig(node_types, cur, head, 1, probe, utilization_scorer)
        if not one:
            break
        t = next(iter(one)); k = ks[t]
        # rounds that start with >= kmax copies left are identical to this one
        same = (left - kmax) // k + 1 if left >= kmax else 1
        m = max(1, min(same, room[t], max_to_add - sum(out.values())))
        out[t] += m; left -= m * k if left >= kmax else min(k, left)
    return out, [d] * left

def rnd(rg):
    nt = {}
    for i in range(rg.randint(1, 5)):
        res = {"CPU": rg.choice([0, 1, 2, 3, 4, 8, 16, 0.5])}
        if rg.random() < .4: res["GPU"] = rg.choice([0, 1, 4])
        if rg.random() < .5: res["memory"] = rg.choice([4, 10, 64])
        nt[f"t{i}"] = {"resources": res, "max_workers": rg.choice([0, 1, 3, 10, 1000])}
    d = {"CPU": rg.choice([0, .1, .3, .5, 1, 2, 5])}
    if rg.random() < .3: d["GPU"] = rg.choice([0, .25, 1])
    if rg.random() < .4: d["memory"] = rg.choice([1, 3, 7])
    ex = {t: rg.randint(0, 3) for t in nt if rg.random() < .5}
    return nt, ex, rg.choice(list(nt)), rg.choice([0, 1, 5, 20, 1000]), [dict(d) for _ in range(rg.randint(0, 120))]

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--cases", type=int, default=3000); a = p.parse_args()
    r.logger.disabled = True
    sc = partial(r._default_utilization_scorer, node_availability_summary=None)
    rg = random.Random(0); bad = err = nonempty = 0
    for i in range(a.cases):
        c = rnd(rg)
        def call(f):
            try:
                o, res = f(*c, utilization_scorer=sc); return {k: v for k, v in o.items() if v}, res
            except AssertionError: return "assert"
        x, y = call(orig), call(fast)
        err += x == "assert"; nonempty += x != "assert" and bool(x[0])
        if x != y:
            bad += 1
            if bad < 4: print("DIFF", c[0], c[1], c[2], c[3], len(c[4]), c[4][:1], x if x == "assert" else (x[0], len(x[1])), y if y == "assert" else (y[0], len(y[1])))
    print("ray", ray.__commit__, "cases", a.cases, "mismatches", bad, "launching", nonempty, "orig asserted", err)
    from bench_v1 import NT, W
    for n in (1000, 2000, 10000, 100000):
        d = W["uniform2"](n); t = time.process_time(); o, _ = fast(NT, {}, "head", 10**6, d, sc)
        print("fast uniform2", n, dict(o), f"{(time.process_time()-t)*1e3:.1f} ms")
