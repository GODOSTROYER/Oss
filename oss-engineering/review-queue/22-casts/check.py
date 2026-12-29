"""Validate paired.py output for the 72-metric arrow-cast probe, without a build."""
import argparse
import json
import math
from pathlib import Path
from statistics import median


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


# Derive labels, minimum output storage and equal-size controls from probe.rs.
TARGETS = ("Binary", "LargeBinary", "BinaryView")
CASTS = [("fixed", to) for to in TARGETS] + [("text", "BinaryView")]
TIMES, RETAINED, PAYLOADS, SAME = [], {}, set(), []
for width, count, nulls in [(8, 3, "false"), (128, 3, "false"), (128, 3, "true"), (128, 0, "false")]:
    for kind, to in CASTS:
        if count:
            TIMES.append(f"{kind}-{width}-nulls-{nulls}-{to}")
        # A view costs 16 bytes per row, inlining values up to 12 bytes.
        visible = width * (count - int(nulls == "true"))
        floor = (16 * count + (visible if width > 12 else 0) if to == "BinaryView"
                 else (count + 1) * (4 if to == "Binary" else 8) + visible)
        prefix = f"retained-{kind}-{width}-rows-{count}-nulls-{nulls}"
        small, large = (f"{prefix}-{size}-{to}" for size in ("small", "4MiB"))
        RETAINED[small] = RETAINED[large] = floor
        # Only dense fixed nonempty outputs can reuse a small parent here.
        can_share = kind == "fixed" and count and nulls == "false" and (to != "BinaryView" or width > 12)
        SAME.append((small, large, can_share))

TIMES += [f"fixed-{w}-random-nulls-{t}" for w in (8, 128) for t in TARGETS]
TIMES += [f"fixed-{w}-nulls-false-BinaryView" for w in (12, 13)]
TIMES += [f"text-random-length-nulls-{n}-BinaryView" for n in ("false", "true")]
TIMES += [f"text-one-inline-{p}-BinaryView" for p in ("first", "last")]
for suffix in ("", "-at-limit"):
    k = f"text-mostly-inline{suffix}-BinaryView"
    TIMES.append(k)
    PAYLOADS.add("payload-" + k)
    RETAINED["retained-" + k] = 32768 * 16 + 13
for size in ("small", "4MiB"):
    TIMES += [f"slice-{kind}-128-rows-3-{size}-{to}" for kind, to in CASTS + [("text-block", "BinaryView")]]
KEYS = set(TIMES) | RETAINED.keys() | PAYLOADS
require((len(TIMES), len(RETAINED), len(PAYLOADS), len(KEYS)) == (36, 34, 2, 72), "Fixture mismatch")


def verify(data, pairs):
    rows, summary = data["rows"], data["summary"]
    require(pairs > 0 and pairs % 2 == 0 and len(rows) == pairs, "Wrong pair count")
    require(summary.keys() == KEYS, "Unexpected summary metrics")
    for i, row in enumerate(rows):
        require(tuple(row) == (("after", "base") if i % 2 else ("base", "after")), f"Order at pair {i+1}")
        for side, sample in row.items():
            label = f"pair {i+1} {side}"
            require(sample.keys() == KEYS, f"{label} unexpected metrics {sample.keys() ^ KEYS}")
            for key, value in sample.items():
                require(type(value) in (int, float) and math.isfinite(value) and value > 0, f"{label} {key}")
                if key in PAYLOADS:
                    require(value == 13, f"{label} {key} expected 13 bytes")
                if key in RETAINED:
                    require(RETAINED[key] <= value < 4 * 1024**2 and int(value) == value, f"{label} {key} size")
                    require(value == rows[0][side][key], f"{label} {key} unstable size")
            for small, large, can_share in SAME:
                if side == "base" or not can_share:
                    require(sample[small] == sample[large], f"{label} unexpected size change in {large}")
    for k in sorted(KEYS):
        base, after = ([r[s][k] for r in rows] for s in ("base", "after"))
        ratios = [a / b for a, b in zip(after, base)]
        expected = dict(base=median(base), after=median(after), ratio=median(ratios),
                        min=min(ratios), max=max(ratios), higher=sum(x > 1 for x in ratios))
        require(summary[k] == expected and all(type(v) in (int, float) and math.isfinite(v)
                                               for v in summary[k].values()), f"Stale summary for {k}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--pairs", type=int, default=12)
    args = p.parse_args()
    data = json.loads(args.file.read_text(), object_pairs_hook=unique)
    verify(data, args.pairs)
    print(f"PASS {args.pairs} alternating pairs, 36 timings, 34 stable retained sizes, two 13-byte payloads")
    print("All 72 paired summaries match. No retained array estimate reached 4 MiB.")
