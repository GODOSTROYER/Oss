"""Verify matched timing, dispatch and allocation records for the supplemental #12071 sweep."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

import allocations
import ratios


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def fixtures():
    for shape, n in ratios.SHAPES:
        x = 0x9E3779B97F4A7C15
        mask = (1 << 64) - 1
        selected = []
        for i in range(n):
            x ^= (x << 13) & mask
            x ^= x >> 7
            x ^= (x << 17) & mask
            if i % 200 != 13:
                selected.append(x % ratios.SIZE)
        hits = [k for k in selected if k % 50 == 7]
        for codec in ratios.CODECS:
            yield dict(name=f"{codec}_{shape}", values=ratios.SIZE, rows=n, nulls=n-len(selected),
                       distinct=len(set(selected)), patch_hits=len(hits) if codec == "alp_patched" else 0,
                       base_route="push", after_route="defer" if n > ratios.SIZE else "push")


def check(paths, rounds, fixtures):
    timing, base_log, after_log, base_alloc, after_alloc = paths
    for side, log in (("base", base_log), ("after", after_log)):
        lines = [f"{f['name']} {f['values']} {f['rows']} {f[side+'_route']}" for f in fixtures]
        require(log.read_text().splitlines() == lines, f"Unexpected dispatch log for {side}")
    names = list(ratios.names())
    require(len(names) == len(set(names)) == 56, "Expected 56 labels")
    raw = json.loads(timing.read_text(), object_pairs_hook=unique)
    require(set(raw) == {"rows", "summary"} and list(raw["summary"]) == names, "Timing summary labels")
    rows = raw["rows"]
    require(len(rows) == rounds and rounds > 0 and rounds % 2 == 0, "Expected even pair count")
    for i, pair in enumerate(rows):
        order = ["after", "base"] if i % 2 else ["base", "after"]
        require(list(pair) == order, f"Unexpected side order in pair {i+1}")
        for times in pair.values():
            require(list(times) == names, "Timing labels")
            require(all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in times.values()),
                    "Invalid time")
    allocs = [allocations.read(path, names) for path in (base_alloc, after_alloc)]
    for f in fixtures:
        for mode, suffix in (("ordinary", ""), ("staged", "_staged")):
            name = f["name"] + suffix
            base, after = ([r[side][name] for r in rows] for side in ("base", "after"))
            paired = [a/b for b, a in zip(base, after, strict=True)]
            require(all(math.isfinite(r) and r > 0 for r in paired), f"Invalid ratio for {name}")
            stats = dict(base=median(base), after=median(after), ratio=median(paired),
                         min=min(paired), max=max(paired), higher=sum(t > 1 for t in paired))
            saved = raw["summary"][name]
            require(saved == stats and all(type(v) in (float, int) for v in saved.values()),
                    f"Timing summary mismatch for {name}")
            f.update({f"{mode}_{k}": v for k, v in stats.items()})
            for side, table in zip(("base", "after"), allocs, strict=True):
                for field, series in zip(allocations.FIELDS, table[name], strict=True):
                    f[f"{mode}_{field}_{side}"] = median(series)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path,
                        help="timing.json base.log after.log base.tsv after.tsv (omit all for fixtures)")
    parser.add_argument("--rounds", type=int, default=6)
    args = parser.parse_args()
    cases = list(fixtures())
    if args.files:
        if len(args.files) != 5:
            parser.error("Supply all five files or none")
        check(args.files, args.rounds, cases)
    writer = csv.DictWriter(sys.stdout, list(cases[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(cases)
