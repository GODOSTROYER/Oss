#!/usr/bin/env python3
"""Deterministic model of drive_hashed's lock pattern on DEDICATED cores.

Each input repeats: split a batch (split_us), then visit outputs 0..O-1 in
order, holding output o's lock for hold_us. Consumers are infinitely fast.
usage: convoy_sim.py split_us hold_us   (hold_us per piece)
Costs are jittered +-20% (seeded). `rotate` starts input i at output i*O/I.
"""
import heapq, random, sys

def sim(I, O, split, hold, rotate, batches=300, seed=1):
    r = random.Random(seed)
    j = lambda x: x * r.uniform(0.8, 1.2)
    free = [0.0] * O
    heap = [(j(split), i, 0) for i in range(I)]   # (ready time, input, step)
    heapq.heapify(heap)
    wait = 0.0; contended = 0; n = 0; done = [0] * I; end = 0.0; busy = 0.0
    while heap:
        t, i, s = heapq.heappop(heap)
        o = (s + (i * O // I if rotate else 0)) % O
        start = max(t, free[o])
        if start > t: contended += 1; wait += start - t
        h = j(hold); n += 1; t2 = start + h; free[o] = t2; busy += h
        s += 1
        if s == O:
            done[i] += 1; s = 0
            if done[i] == batches: end = max(end, t2); continue
            t2 += j(split)
        heapq.heappush(heap, (t2, i, s))
    return contended / n, wait / (I * end)

split = float(sys.argv[1]); per = {int(a.split(":")[0]): float(a.split(":")[1]) for a in sys.argv[2:]}
sp = {}
for O, hold in per.items():
    for I in (2, 4, 8, 16):
        a = sim(I, O, split, hold, False); b = sim(I, O, split, hold, True)
        print(f"inputs={I:2d} outputs={O:3d} hold_us={hold:5.1f}  in-order: contended={a[0]:6.1%} time_lost={a[1]:6.1%} | rotated start: contended={b[0]:6.1%} time_lost={b[1]:6.1%}")
