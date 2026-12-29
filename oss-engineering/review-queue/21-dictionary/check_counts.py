"""Reconstruct all 24 recorded cases with a set and a fixed-length queue."""

from collections import deque
from itertools import product
from pathlib import Path
from struct import calcsize
import sys


def predict(side, d, n):
    keys = [0, 1, None, None] * 256 if n == 2 else [i % n for i in range(1024)]
    bh = bm = fh = fm = 0
    if side == "base" or d < 8192:
        evals = d
        searches = d + 31 * n
    else:
        bitmap = set()
        fifo = deque(maxlen=8)
        for k in keys:
            if k is None:
                continue
            if d <= 4096 * calcsize("P"):
                if k in bitmap:
                    bh += 1
                else:
                    bm += 1
                    bitmap.add(k)
            elif k in fifo:
                fh += 1
            else:
                fm += 1
                fifo.append(k)
        evals = bm + fm
        searches = evals * 32
    return dict(
        d=d,
        keys=n,
        rows=len(keys),
        true=sum(k is not None and k % 2 == 0 for k in keys),
        null=keys.count(None),
        evaluations=evals,
        searches=searches,
        bitmap_hits=bh,
        bitmap_misses=bm,
        fifo_hits=fh,
        fifo_misses=fm,
    )


limit = 4096 * calcsize("P")
cases = product(("base", "after"), (8191, 8192, limit, limit + 1), (2, 8, 9))
lines = Path(sys.argv[1]).read_text().splitlines()
for line, (side, d, n) in zip(lines, cases, strict=True):
    phase, *items = line.split()
    expected = predict(side, d, n)
    if phase != side or items != [f"{key}={value}" for key, value in expected.items()]:
        raise ValueError(line)
print(
    "PASS 24 records matched the independent set and FIFO model, 12,288 checked rows per side."
)
