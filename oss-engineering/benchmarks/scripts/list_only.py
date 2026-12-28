#!/usr/bin/env python3
"""Validate and render the separate List and LargeList experiment."""
import argparse
import re
import zipfile

from follow_up import BENCH, RAW, canary_table, compare, criterion_table, mixed_table, render
from report_data import LIST_TITLES, SIDES, paired_counts, read_json, read_mre, read_timing, require, tsv

DATA = RAW / "list-only"
REPORT = BENCH / "candidate/arrow-rs-sort-sliced-list-only.md"
TIMING = re.compile(r"^(tiny List<|unsliced List<.* rows=4096$)")


def check_profile(directory, commits):
    require((directory / "instructions.done").exists(), "incomplete instruction counts")
    for side in SIDES:
        require((directory / f"{side}.commit").read_text().strip() == commits[side],
                f"unexpected {side} commit in {directory}")


def timing_table(root):
    names = (RAW / "harness/cases.txt").read_text().splitlines()
    selected = [name for name in names if TIMING.search(name)]
    require(len(selected) == 10, "unexpected List case selection")
    data = read_timing(root, selected, 10)
    rows = ["| Input | Baseline µs | Proposed µs | Change (range) | Slower pairs |",
            "|---|---:|---:|---:|---:|"]
    for name, runs in data.items():
        rows.append(f"| `{name}` | {compare(*(runs[s].values() for s in SIDES))} |")
    return "\n".join(rows)


def allocation_table(default, one):
    allocations = {}
    for side in SIDES:
        name = f"alloc-{side}.tsv"
        require((default / name).read_bytes() == (one / name).read_bytes(),
                "allocation totals differ across profiles")
        allocations[side] = tsv(default / name)
    require(allocations["base"] == tsv(RAW / "harness/alloc-base.tsv"),
            "the baseline does not match the original 33 inputs")
    rows = ["| Input | Before bytes | After bytes | Requests before → after |", "|---|---:|---:|---:|"]
    for b, c in zip(allocations["base"], allocations["cand"], strict=True):
        require(b[0] == c[0] and all(int(n) > 0 for n in b[1:] + c[1:]), "invalid allocation pair")
        if b[0].startswith("ListView") or "unsliced" in b[0] or "compact" in b[0]:
            require(b == c, f"changed allocation on a control: {b[0]}")
        rows.append(f"| `{b[0]}` | {int(b[1]):,} | {int(c[1]):,} | {b[2]} → {c[2]} |")
    return "\n".join(rows)


def instruction_table(default, one):
    rows = ["| Input | Default before | After | Change | One unit before | After | Change |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for name in ("instructions.tsv", "instructions-tiny.tsv"):
        cases = {tuple(row[1:-1]) for row in tsv(RAW / "harness" / name)}
        d, o = (paired_counts(root / name, cases) for root in (default, one))
        for key in d:
            cells = []
            for values in (d[key], o[key]):
                b, c = (values[s] for s in SIDES)
                change = "0%" if c == b else f"{100 * (c - b) / b:+.3g}%"
                cells.append(f"{b:,} | {c:,} | {change}")
            rows.append(f"| `{' '.join(key)}` | {cells[0]} | {cells[1]} |")
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    meta, criterion = criterion_table(DATA / "criterion.zip", LIST_TITLES)
    require(meta["args"]["rounds"] == 10, "expected ten List benchmark rounds")
    controls, mixed = mixed_table(DATA / "mixed", unchanged=True)
    require(controls["commits"] == meta["commits"], "different List control and benchmark builds")
    require(controls["indices"] == read_json(RAW / "mixed/count.json")["indices"],
            "the unchanged ListView kernel returned different indices")
    released = read_mre(DATA / "reproducer-arrow-60.3.0.txt")
    with zipfile.ZipFile(DATA / "harness.zip") as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), "duplicate files in harness archive")
        require(archive.testzip() is None, "damaged harness archive")
        default, one = (zipfile.Path(archive, p) for p in ("default/", "one/"))
        for profile in (default, one):
            check_profile(profile, meta["commits"])
        fills = {
            "CRITERION": criterion,
            "TIMING": timing_table(default),
            "MIXED": mixed,
            "ALLOCATIONS": allocation_table(default, one),
            "INSTRUCTIONS": instruction_table(default, one),
            "CANARY": canary_table(DATA),
            "RELEASED": "\n".join(f"| {i} | {a} | {b} |" for i, (a, b) in enumerate(released, 1)),
        }
    render(REPORT, fills, args.check)


if __name__ == "__main__":
    main()
