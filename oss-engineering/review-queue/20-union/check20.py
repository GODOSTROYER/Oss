#!/usr/bin/env python3
"""Verify the dense union allocation guard, dictionary controls and run-end output sizes."""
import argparse
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

SOURCES = {
    "probe.rs": "67ac73036fc7c4bbd57afa7e41392a783794b4cae27cf5a6f54d1dde492789aa",
    "allocation-plus.rs": "b27c03b4b2038a91e7916a6b0be72cacfd8f3b7ef25af8535f3b6a4bc37c7da7",
    "ree.rs": "c26dab0d975b0511c08ca08b5f9124a47f0fb0627facb6921b5b57267d8ababd",
    "change.diff": "8f53e63f4662f71829dabb32301fc810e42d96ffa8e5a1cbe3a9fbcbbe446e1a",
}
# Only allocation directions are gated. Wall clock variation is reported.
SHAPES = {
    "dense": (1, 2, 8, 32, 128), "sparse": (1, 128), "random-nullable": (1, 32),
    "grouped": (32,), "repeated": (128,), "full-span": (8,), "near-full": (1,),
}
CASES = [f"{name}-k{k}" for name, counts in SHAPES.items() for k in counts]
GUARDED_ROWS = "3d783854dfdd98b88a5dee5614a346ab4597112de8a28b4c85e2a24d6b04bfac"
SAME = {"near-full-k1", "dense-k1", "sparse-k1", "sparse-k128", "random-nullable-k1", "full-span-k8"}
N = 8192
WIDE = (N // 8) * (2 + 4 + 128 * 33) + (7 * N // 8) * 3
OUTPUT = {
    "view-full": N + 1, "view-below-minimum": N, "utf8-null": N,
    "view-valid": N * 3, "view-null-empty": N, "view-null-short": 16,
    "view-mixed": (N // 8) * (1 + 7 * 3), "view-null": N, "struct-mixed": N * 9,
    "run-mixed": (N // 8) * (1 + 7 * 12), "view-repeated": WIDE, "utf8-repeated": WIDE,
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(items):
    out = {}
    for key, value in items:
        require(key not in out, f"duplicate key {key!r}")
        out[key] = value
    return out


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def paired(path, metrics):
    data = json.loads(path.read_text(), object_pairs_hook=unique)
    require(type(data) is dict and set(data) == {"rows", "summary"}, f"{path.name}: JSON structure")
    rows, summary = data["rows"], data["summary"]
    require(type(rows) is list and len(rows) == 6, f"{path.name}: expected six pairs")
    require(type(summary) is dict and set(summary) == metrics, f"{path.name}: summary metric set")
    for i, row in enumerate(rows):
        order = ["after", "base"] if i % 2 else ["base", "after"]
        require(type(row) is dict and list(row) == order, f"pair {i+1}: order")
        for side, sample in row.items():
            label = f"pair {i+1} {side}"
            require(type(sample) is dict and set(sample) == metrics, f"{label}: metric set")
            for key, x in sample.items():
                require(number(x) and x > 0, f"{label}: {key} must be finite and positive")
                if key.endswith("-bytes"):
                    require(x == int(x) and x < 2**53, f"{label}: nonintegral or inexact {key}")
    for key in sorted(metrics):
        b = [r["base"][key] for r in rows]
        a = [r["after"][key] for r in rows]
        ratios = [x / y for x, y in zip(a, b)]
        expected = dict(base=statistics.median(b), after=statistics.median(a),
                        ratio=statistics.median(ratios), min=min(ratios),
                        max=max(ratios), higher=sum(x > 1 for x in ratios))
        item = summary[key]
        require(type(item) is dict and item == expected and all(map(number, item.values()))
                and type(item["higher"]) is int, f"{key}: incorrect summary")
        if key.endswith("-bytes"):
            require(len(set(b)) == len(set(a)) == 1, f"{key}: byte counts vary across pairs")
    return rows, summary


def vectors(samples):
    return {tuple(s[case + "-us"] for case in CASES)
            for row in samples for s in row.values()}


def series(samples, key):
    return {tuple(sorted(r[side][key] for r in samples)) for side in ("base", "after")}


def main_probe(path, previous=None):
    keys = {case + suffix for case in CASES for suffix in ("-us", "-bytes")}
    rows, summary = paired(path, keys)
    current = vectors(rows)
    require(len(current) == 12, "duplicate 13-workload timing vector")
    for case in CASES:
        item = summary[case + "-bytes"]
        if case in SAME:
            require(item["after"] == item["base"], f"{case}: expected equal allocation")
        else:
            require(item["after"] < item["base"], f"{case}: missing allocation improvement")
    if previous:
        old, prior = paired(previous, keys)
        encoded = json.dumps(old, sort_keys=True, separators=(",", ":")).encode()
        require(hashlib.sha256(encoded).hexdigest() == GUARDED_ROWS,
                "expected the archived guarded-measurements.json as --previous")
        for case in CASES:
            kb = case + "-bytes"
            if case == "near-full-k1":
                require(summary[kb]["base"] == prior[kb]["base"], "near-full baseline changed")
            else:
                require(summary[kb] == prior[kb], f"{case}: allocation pair changed")
        require(current.isdisjoint(vectors(old)), "reused guarded process timings")
        for case in CASES:
            key = case + "-us"
            require(series(rows, key).isdisjoint(series(old, key)),
                    f"{case}: reused guarded timing series")
        print("PASS 12 unchanged allocation pairs and the near-full baseline. "
              "No matching process vectors or per-side timing series in guarded samples.")
    print("workload                     requested bytes        delta    wall us ratio [min, max]    lower/6")
    for case in CASES:
        kb, kt = case + "-bytes", case + "-us"
        b, a = (int(summary[kb][side]) for side in ("base", "after"))
        t = summary[kt]
        lower = sum(row["after"][kt] < row["base"][kt] for row in rows)
        print(f"{case:21} {b:>10} -> {a:>10} {100*(a/b-1):+7.2f}%  "
              f"{t['ratio']:.4g} [{t['min']:.4g}, {t['max']:.4g}]  {lower}/6")
    print("PASS six alternating pairs, 26 metrics. Seven allocation decreases and six equal controls.")
    print("65,536 rows per pass except near-full (65,534). Wall times are descriptive only.")


def raw_alloc(path):
    records = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        parts = line.split()
        require(len(parts) == 2 and parts[1].isascii() and parts[1].isdigit(),
                f"{path.name}:{i}: expected metric and unsigned integer")
        records.append((parts[0], int(parts[1])))
    return unique(records)


def allocation(paths, allocation_json):
    keys = {case + suffix for case in OUTPUT for suffix in ("-requested-bytes", "-output-bytes")}
    if allocation_json:
        rows, _ = paired(allocation_json, keys)
        b, a = rows[0]["base"], rows[0]["after"]
    else:
        b, a = map(raw_alloc, paths)
        require(set(a) == set(b) == keys, "allocation metric set")
    for case, size in OUTPUT.items():
        req, out = case + "-requested-bytes", case + "-output-bytes"
        require(a[out] == b[out] == size, f"{case}: encoded width mismatch")
        require(a[req] == b[req] and b[req] >= size, f"{case}: requested bytes {b[req]} -> {a[req]}")
    print(f"PASS 12 dictionary controls, equal requests, {sum(OUTPUT.values()):,} encoded bytes per side")
    print("Counts are cumulative requests plus positive realloc growth, excluding frees and peak memory.")


def ree(path):
    lines = path.read_text().splitlines()
    require(len(lines) == 13 and lines[0] == "case rows output_bytes wall_us", f"{path.name}: REE header or count")
    expected = {}
    for name, width in (("nested-dictionary", 39), ("empty-inner-dictionary", 1),
                        ("runs-mixed-null", 12), ("runs-first", 12), ("runs-last", 12),
                        ("struct-runs-last", 18)):
        for n in (8193, 64 if name == "struct-runs-last" else 1024):
            valid = n // 2 if name in {"nested-dictionary", "runs-mixed-null"} else n
            expected[name, n] = valid * width + (n - valid)
    observed = []
    for line in lines[1:]:
        parts = line.split()
        require(len(parts) == 4 and all(x.isascii() and x.isdigit() for x in parts[1:]),
                f"{path.name}: malformed REE line {line!r}")
        observed.append(((parts[0], int(parts[1])), int(parts[2])))
    require(unique(observed) == expected, f"{path.name}: REE case, length or output bytes mismatch")
    return sum(n for _, n in expected), sum(expected.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path, help="measurements.json from six probe.rs pairs")
    parser.add_argument("--previous", type=Path, metavar="JSON",
                        help="guarded-measurements.json for the original target only")
    parser.add_argument("--sources", type=Path, default=Path(__file__).resolve().parent, metavar="DIR",
                        help="20-union directory with change.diff and three probes (default beside this script)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--allocation-json", type=Path, metavar="JSON",
                       help="allocation-measurements.json from six allocation-plus.rs pairs")
    group.add_argument("--allocation", nargs=2, type=Path, metavar=("BASE", "AFTER"),
                       help="two allocation-plus.rs stdout files")
    parser.add_argument("--ree", nargs=2, type=Path, metavar=("BASE", "AFTER"), required=True,
                        help="20-ree-base.log and 20-ree-after.log from ree.rs")
    args = parser.parse_args()
    for paths in [args.allocation, args.ree]:
        if paths:
            require(not paths[0].samefile(paths[1]), "base and after must be separate files")
    for name, digest in SOURCES.items():
        require(hashlib.sha256((args.sources / name).read_bytes()).hexdigest() == digest,
                f"unexpected source revision: {name}")
    print("PASS change.diff, probe.rs, allocation-plus.rs and ree.rs fingerprints")
    main_probe(args.measurements, args.previous)
    allocation(args.allocation, args.allocation_json)
    for path in args.ree:
        require(ree(path) == (54342, 623277), "REE totals")
    print("PASS 12 REE/nested windows per side, 54,342 rows and 623,277 output bytes. No wall time gate.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, OverflowError) as exc:
        sys.exit(f"FAIL {exc}")
