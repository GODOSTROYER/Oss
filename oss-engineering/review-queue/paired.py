#!/usr/bin/env python3
"""Alternate two local commands. Each prints one positive number per named input."""
from __future__ import annotations

import argparse
import json
import math
import os
import shlex
import statistics
import subprocess
from pathlib import Path


def sample(command: str) -> dict[str, float]:
    result = subprocess.run(shlex.split(command), text=True, stdout=subprocess.PIPE, check=True)
    row = {}
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        name, raw = line.split()
        value = float(raw)
        if name in row or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid sample {line!r}")
        row[name] = value
    if not row:
        raise ValueError("Empty measurement")
    return row


def summarize(rows):
    if not rows or len(rows) % 2:
        raise ValueError("Expected complete pairs")
    cases = rows[0]["base"].keys()
    if not cases:
        raise ValueError("No cases")
    for i, row in enumerate(rows):
        if tuple(row) != (("after", "base") if i % 2 else ("base", "after")):
            raise ValueError("Expected alternating order")
        for values in row.values():
            if values.keys() != cases or any(
                type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in values.values()
            ):
                raise ValueError("Mismatched cases or invalid number")
    stats = {}
    for key in cases:
        base = [r["base"][key] for r in rows]
        after = [r["after"][key] for r in rows]
        ratio = [a / b for a, b in zip(after, base, strict=True)]
        stats[key] = {
            "base": statistics.median(base),
            "after": statistics.median(after),
            "ratio": statistics.median(ratio),
            "min": min(ratio),
            "max": max(ratio),
            "higher": sum(x > 1 for x in ratio),
        }
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("base")
    p.add_argument("after")
    p.add_argument("--rounds", type=int, default=6)
    p.add_argument("--cpu", type=int)
    args = p.parse_args()
    if args.file.exists() or args.rounds < 2 or args.rounds % 2:
        p.error("Supply a new output file and a positive even number of rounds")
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    rows = []
    for i in range(args.rounds):
        order = ("after", "base") if i % 2 else ("base", "after")
        rows.append({side: sample(getattr(args, side)) for side in order})
    results = summarize(rows)
    with args.file.open("x") as out:
        json.dump({"rows": rows, "summary": results}, out, indent=2)
        out.write("\n")
    for key, stats in results.items():
        print(key, *[f"{v:.4g}" for v in stats.values()])


if __name__ == "__main__":
    main()
