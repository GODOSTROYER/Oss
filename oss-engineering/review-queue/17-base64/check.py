"""Check paired.py JSON for the four fixed-width Arrow #17 probes."""
import argparse
import json
import math
from pathlib import Path
from statistics import median


def unique(items):
    d = dict(items)
    if len(d) != len(items):
        raise ValueError("Duplicate key")
    return d


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(data, pairs=6, previous=()):
    # Source width, rows in the view, spacing between visible rows.
    caps = {}
    for label, width, n, step in [
        ("dense", 64, 4096, 1), ("mixed", 64, 4096, 2),
        ("sparse", 1024, 4096, 32), ("sliced", 256, 8, 1),
    ]:
        encoded = 4 * ((width + 2) // 3)
        valid = n // step
        caps[label + "-encode"] = (encoded * n, encoded * valid)
        # Decode is timed on the original A bytes, not the encoded result.
        # The general-purpose estimate 3*width/4 fits the visible reserve.
        caps[label + "-decode"] = (width * 4096, width * valid)
    keys = set(caps) | {k + "-capacity" for k in caps}
    rows = data["rows"]
    require(pairs >= 2 and pairs % 2 == 0 and len(rows) == pairs, "Wrong number of pairs")
    old = {tuple(r[s][k] for k in caps) for r in previous for s in r}
    for i, row in enumerate(rows):
        require(tuple(row) == (("after", "base") if i % 2 else ("base", "after")), f"Order at {i}")
        for side, expected in [("base", 0), ("after", 1)]:
            sample = row[side]
            require(sample.keys() == keys, f"Unexpected metrics at {i} {side}")
            require(all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in sample.values()),
                    f"Invalid sample at {i} {side}")
            require(tuple(sample[k] for k in caps) not in old, "Reused earlier timing vector")
            for k, sizes in caps.items():
                require(sample[k + "-capacity"] == sizes[expected], f"Capacity at {i} {side} {k}")
    require(data["summary"].keys() == keys, "Unexpected summary keys")
    for k in keys:
        base, after = ([r[s][k] for r in rows] for s in ("base", "after"))
        ratios = [a / b for b, a in zip(base, after)]
        stats = dict(base=median(base), after=median(after), ratio=median(ratios),
                     min=min(ratios), max=max(ratios), higher=sum(x > 1 for x in ratios))
        saved = data["summary"][k]
        require(stats == saved and all(type(v) in (float, int) and math.isfinite(v)
                                       for v in saved.values()), f"Stale summary for {k}")
    return caps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--pairs", type=int, default=6)
    parser.add_argument("--earlier", type=Path, help="Reject any complete sample reused from v1")
    args = parser.parse_args()
    data = json.loads(args.file.read_text(), object_pairs_hook=unique)
    old = json.loads(args.earlier.read_text(), object_pairs_hook=unique)["rows"] if args.earlier else ()
    caps = verify(data, args.pairs, old)
    print(f"{args.pairs} alternating pairs. Capacity in bytes. Time in µs per call including disposal.")
    print("workload | bytes base / after | µs base / after | median paired ratio [min, max] | slower")
    for key, (before, after) in caps.items():
        s = data["summary"][key]
        print(f"{key} | {before:,} / {after:,} | {s['base']:.3f} / {s['after']:.3f} | "
              f"{s['ratio']:.4f} [{s['min']:.4f}, {s['max']:.4f}] | {s['higher']}/{args.pairs}")
