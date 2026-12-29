"""Verify the four saved Vortex instruction-count tables without Callgrind profiles."""
import argparse
import csv
from pathlib import Path
import re
import sys

import alp_ir
import check_ratios
import verify_pairs


def inputs(grid):
    if grid:
        for f in alp_ir.fixtures():
            yield [str(f["values"]), str(f["rows"]), f["shape"], f["after_route"]]
    else:
        for f in verify_pairs.fixtures():
            yield ["main", f["name"], "defer" if f["ordinary_expected"] == "defer" else "control"]
        for f in check_ratios.fixtures():
            yield ["ratios", f["name"], "defer" if f["after_route"] == "defer" else "control"]


def load(path, grid, expected):
    prefix = ["values", "rows", "shape", "after_route"] if grid else ["probe", "name", "expected"]
    header = prefix + ["base_1", "base_2", "after_1", "after_2", "ratio"]
    with path.open(encoding="utf-8", newline="") as f:
        columns, *rows = csv.reader(f, strict=True)
    if columns != header or len(rows) != len(expected):
        raise ValueError(f"{path.name} has unexpected columns or row count")
    result = []
    for i, (row, labels) in enumerate(zip(rows, expected, strict=True), 2):
        if len(row) != len(header) or row[:-5] != labels:
            raise ValueError(f"{path.name} line {i} changed fixture or order")
        if not all(re.fullmatch(r"[1-9][0-9]*", x) for x in row[-5:-1]):
            raise ValueError(f"{path.name} line {i} expected positive integer counts")
        counts = tuple(map(int, row[-5:-1]))
        base, after = sum(counts[:2]), sum(counts[2:])
        if row[-1] != f"{after / base:.8f}":
            raise ValueError(f"{path.name} line {i} incorrect ratio")
        result.append((counts, (after > base) - (after < base)))
    return result


def verify(folder):
    totals = {"defer": 0, "control": 0}
    changed = []
    matches = count = worst = 0
    for grid, prefix in [(False, "ir"), (True, "alp-ir")]:
        expected = list(inputs(grid))
        old = load(folder / f"{prefix}-counts.csv", grid, expected)
        new = load(folder / f"{prefix}-replay-counts.csv", grid, expected)
        for labels, (a, x), (b, y) in zip(expected, old, new, strict=True):
            group = "defer" if labels[-1] == "defer" else "control"
            totals[group] += 1
            if x != y:
                name = " ".join(labels[:-1])
                if group == "defer":
                    raise ValueError(f"Deferral changed direction on {name}")
                changed.append(name)
            for i, j in zip(a, b, strict=True):
                count += 1
                matches += i == j
                worst = max(worst, abs(j - i) / i)
    print(f"PASS {sum(totals.values())} ordered rows per run, all ratios verified. "
          f"{matches}/{count} raw counts identical. Largest relative change {worst:.5%}.")
    print(f"Direction held for all {totals['defer']} expected deferrals and "
          f"{totals['control']-len(changed)}/{totals['control']} controls.")
    if changed:
        print("Controls changing direction or tie status include " + ", ".join(changed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    try:
        verify(parser.parse_args().folder)
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        sys.exit(f"Invalid replay: {exc}")
