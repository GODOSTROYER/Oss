"""Differential check: every variant must hand the generator exactly the records upstream does."""
import random

from variants import VARIANTS


class Sock:
    def __init__(self, data, rng):
        self.d, self.p, self.r = data, 0, rng

    def recv_into(self, buf):
        n = min(len(buf), len(self.d) - self.p, self.r.choice((1, 7, 100, 4096, 65536)))
        memoryview(buf)[:n] = self.d[self.p : self.p + n]
        self.p += n
        return n


def run(fn, seed, stop_after=None):
    rng = random.Random(seed)
    alphabet = b"\n" + b"a" * rng.choice((1, 20, 2000))
    data = bytes(rng.choices(alphabet, k=rng.choice((0, 1, 50, 5000, 30000))))
    cut = rng.randint(0, min(len(data), 300))
    got, rets = [], []

    def gen():
        while stop_after is None or len(got) < stop_after:
            got.append(bytes((yield)))

    cb, _ = fn(gen(), data=data[:cut], on_close=lambda s: None)
    s = Sock(data[cut:], rng)
    while cb(s):
        rets.append(1)
    rets.append(cb(s))  # EOF (or stop) seen twice
    return got


n = 0
for seed in range(1500):
    want = run(VARIANTS["upstream"], seed)
    for v, fn in VARIANTS.items():
        if v != "upstream":
            if run(fn, seed) != want:
                raise SystemExit(f"{v} differs at seed {seed}")
            n += 1
print(f"{n} comparisons identical")
