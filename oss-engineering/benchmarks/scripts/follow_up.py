#!/usr/bin/env python3
"""Render the second machine's results and validate the raw trials before writing."""
import argparse
import re
from datetime import datetime
from pathlib import Path
from statistics import median

from report_data import SIDES, TITLES, change, read_criterion, read_json, read_mre, require, tsv

BENCH = Path(__file__).resolve().parents[1]
RAW = BENCH / "raw-results/arrow-rs-sort-sliced"
FOLLOW = RAW / "follow-up"
REPORT = BENCH / "candidate/arrow-rs-sort-sliced-follow-up.md"
CASES = ("full", "empty", "alternating", "shuffled", "shuffled-sorted",
         "uniform", "alternating-limit1", "shuffled-limit1", "uniform-limit1")
ENDPOINT_CASES = (*CASES, "rotated-shuffled", "rotated-shuffled-limit1", "rotated-full", "rotated-uniform")
COMBINED_CASES = (*ENDPOINT_CASES, "shuffled-sorted-limit1", "padded-empty", "padded-shuffled",
                  "padded-shuffled-limit1", "wide-shuffled")
BOUND_CASES = (*COMBINED_CASES, "equal-shuffled", "above-shuffled", "equal-empty", "above-empty",
               "above-empty-bool", "cover-sorted-limit1", "cover-bool-limit1")


def compare(base, candidate):
    ratios = [y / x for x, y in zip(base, candidate, strict=True)]
    return (f"{median(base):,.2f} | {median(candidate):,.2f} | {change(median(ratios))} "
            f"({change(min(ratios))} to {change(max(ratios))}) | {sum(x > 1 for x in ratios)}/{len(ratios)}")


def criterion_table(root, expected_titles=TITLES):
    meta, data, titles = read_criterion(root, expected_titles)
    rows = ["| Criterion case | Baseline µs | Proposed µs | Change (range) | Slower pairs |",
            "|---|---:|---:|---:|---:|"]
    for name in sorted(data, key=lambda k: (titles[k].replace(" sliced", ""), " sliced" not in titles[k])):
        times = [[x / 1000 for x in data[name][side].values()] for side in SIDES]
        rows.append(f"| `{titles[name]}` | {compare(*times)} |")
    return meta, "\n".join(rows)


def mixed_table(root, cases=CASES, *, unchanged=False):
    timing = read_json(root / "time.json")
    counts = read_json(root / "count.json")
    for key in ("indices", "commits", "binaries"):
        require(counts[key] == timing[key], f"different {key} in {root}")
    require(set(timing["indices"]) == set(cases), f"unexpected input cases in {root}")
    for source in (timing, counts):
        require(source.get("finished") and datetime.fromisoformat(source["started"]) <
                datetime.fromisoformat(source["finished"]), f"incomplete mixed-row run in {root}")
    for key, width in (("commits", 40), ("binaries", 64)):
        labels = timing[key]
        require(set(labels) == set(SIDES) and labels["base"] != labels["cand"] and
                all(re.fullmatch(rf"[a-f0-9]{{{width}}}", v) for v in labels.values()),
                f"invalid or identical {key} in {root}")
    require(all(re.fullmatch(r"[a-f0-9]{64}", v) for v in timing["indices"].values()),
            f"invalid index digest in {root}")
    require(counts["calls"] == 64, "expected one complete rotation")
    require(counts["valgrind"] == "valgrind-3.28.1", "unexpected branch simulator")
    events = {}
    for row in counts["runs"]:
        key = row["case"], row["side"]
        require(key not in events, f"duplicate count {key}")
        for group in (row["setup"], row["total"]):
            require(set(group) == {"Ir", "Bc", "Bcm", "Bi", "Bim"} and
                    all(type(n) is int and n >= 0 for n in group.values()) and
                    group["Bcm"] <= group["Bc"] and group["Bim"] <= group["Bi"],
                    f"invalid simulation counts for {key}")
        events[key] = {e: (row["total"][e] - row["setup"][e]) / counts["calls"] for e in ("Ir", "Bcm")}
        require(events[key]["Ir"] > 0 and events[key]["Bcm"] >= 0, f"invalid event delta for {key}")
    require(set(events) == {(case, side) for case in cases for side in SIDES}, "missing counts")
    rounds = timing["rounds"]
    expected = [(r, case, s) for r in range(1, rounds + 1) for case in cases
                for s in (SIDES if r % 2 else reversed(SIDES))]
    require(rounds == 10 and timing["cpu"] == 3 and
            [(row["round"], row["case"], row["side"]) for row in timing["runs"]] == expected,
            f"incomplete or unbalanced timing pairs in {root}")
    runs = {}
    for row in timing["runs"]:
        samples = row["samples"]
        require(len(samples) == 21 and all(type(n) is int and type(ns) is int and n > 0 and
                n % 64 == 0 and ns > 0 for n, ns in samples),
                f"invalid mixed-row timing in {root}")
        us = median(ns / n / 1000 for n, ns in samples)
        runs.setdefault((row["case"], row["side"]), []).append(us)
    rows = ["| Case | Before µs | After µs | Change (range) | Slower pairs | Δ instructions | Δ simulated misses |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for case in cases:
        b, c = (events[case, s] for s in SIDES)
        time = compare(runs[case, "base"], runs[case, "cand"])
        if unchanged:
            require(c["Ir"] == b["Ir"], f"changed instruction total for control {case}")
        diff = c["Ir"] / b["Ir"] - 1
        instructions = f"{diff:+.2%}" if diff else "0.00%"
        delta = round(c["Bcm"] - b["Bcm"])
        misses = f"{delta:+,}" if delta else "0"
        rows.append(f"| `{case}` | {time} | {instructions} | {misses} |")
    return timing, "\n".join(rows)


def extended_comparison(name, cases, previous, candidate):
    """Match the baseline and every earlier output before adding new cases."""
    run, table = mixed_table(FOLLOW / name, cases)
    require(run["commits"] == {"base": previous["commits"]["base"], "cand": candidate},
            f"unexpected source revisions in {name}")
    require(all(run["indices"].get(key) == digest for key, digest in previous["indices"].items()),
            f"changed output indices on earlier controls in {name}")
    return run, table


def compare_counts(repeat, commits, *, borrow_full=False, label="Version 4"):
    for side in SIDES:
        require((repeat / f"{side}.commit").read_text().strip() == commits[side],
                f"different {side} build in count repeat")
    rows = [f"| Input | Baseline | {label} | Extra per row | Change |", "|---|---:|---:|---:|---:|"]
    for side in SIDES:
        name = f"alloc-{side}.tsv"
        expected = tsv(RAW / "harness" / name)
        if borrow_full and side == "cand":
            # A full child can reuse its borrowed array. Other spans still
            # require the same allocation requests as version 4.
            for i, row in enumerate(tsv(repeat / "alloc-base.tsv")):
                if any(k in row[0] for k in ("compact", "unsliced", "minify then sort", "as 1 slices")):
                    expected[i] = row
        require(tsv(repeat / name) == expected, f"repeated allocation totals differ in {name}")
    for file in ("instructions.tsv", "instructions-tiny.tsv"):
        original, new = [tsv(p / file) for p in (RAW / "harness", repeat)]
        require([row[:-1] for row in original] == [row[:-1] for row in new], f"case mismatch in {file}")
        for b, c in zip(new[::2], new[1::2], strict=True):
            require(b[0] == "base" and c[0] == "cand" and b[1:-1] == c[1:-1], "wrong side")
            size = int(b[2]) if len(b) == 4 else 4096
            x, y = int(b[-1]), int(c[-1])
            require(x > 0 and y > 0, "invalid count")
            rows.append(f"| `{' '.join(b[1:-1])}` | {x:,} | {y:,} | {(y - x) / size:.2f} | {y / x - 1:+.2%} |")
    return "\n".join(rows)


def canary_table(directory=FOLLOW):
    rows = ["| Measurement | Samples | Min ms | Median ms | Max ms |", "|---|---:|---:|---:|---:|"]
    for label in ("before", "after"):
        data = tsv(directory / f"canary-{label}.tsv")
        require(len(data) == 20 and all(len(d) == 2 for d in data), "incomplete canary")
        for i, kind in enumerate(("arithmetic", "reads")):
            times = [float(d[i]) for d in data]
            require(all(0 < x < float("inf") for x in times), "bad canary reading")
            rows.append(f"| {kind}, {label} | {len(times)} | {min(times):.1f} | {median(times):.2f} | {max(times):.1f} |")
    return "\n".join(rows)


def render(report, fills, check):
    text = report.with_suffix(".template.md").read_text()
    for name, value in fills.items():
        require(text.count(f"@@{name}@@") == 1, f"missing or repeated section {name}")
        text = text.replace(f"@@{name}@@", value)
    require("@@" not in text, f"unfilled section in {report}")
    if check:
        require(report.read_text() == text, f"report is stale: {report}")
        print("Verified", report)
    else:
        report.write_text(text)
        print("Wrote", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    meta, criterion = criterion_table(FOLLOW / "criterion.zip")
    pinned, first = mixed_table(RAW / "mixed")
    current, second = mixed_table(FOLLOW / "mixed-current")
    alternative, third = mixed_table(FOLLOW / "mixed-alternative")
    select, fourth = mixed_table(FOLLOW / "mixed-select")
    endpoints, extra = extended_comparison("mixed-endpoints", ENDPOINT_CASES, current,
                                           "f8d40d4ac6786868da9c9f27f11179b59c4bd308")
    combined, combined_rows = extended_comparison("mixed-combined", COMBINED_CASES, endpoints,
                                                  "74b22f1428610350120a995c6a9d697a496e00ac")
    bounded, bound_rows = extended_comparison("mixed-bound", BOUND_CASES, combined,
                                              "f007dd333df1a6dbeae404999ce29dd5d3f5bde0")
    for shape in ("empty", "shuffled"):
        require(bounded["indices"][f"equal-{shape}"] == bounded["indices"][f"above-{shape}"],
                f"adding an unused child value changed indices on {shape} rows")
    require(meta["commits"] == current["commits"], "Criterion and mixed tests use different revisions")
    require(meta["args"]["rounds"] == 10, "expected ten Criterion rounds")
    for test in (alternative, select):
        for key in ("binaries", "commits"):
            require(pinned[key]["cand"] == test[key]["base"], f"different version 4 {key}")
    for test in (current, alternative, select):
        require(pinned["indices"] == test["indices"], "mixed cases returned different index vectors")
    mre = read_mre(FOLLOW / "reproducer-arrow-60.2.0.txt")
    fills = {
        "PINNED": first,
        "CURRENT": second,
        "ALTERNATIVE": third,
        "SELECT": fourth,
        "ENDPOINTS": extra,
        "ENDPOINT_CANARY": canary_table(FOLLOW / "mixed-endpoints"),
        "COMBINED": combined_rows,
        "COMBINED_COUNTS": compare_counts(FOLLOW / "mixed-combined/counts", combined["commits"],
                                          borrow_full=True, label="Combined"),
        "COMBINED_CANARY": canary_table(FOLLOW / "mixed-combined"),
        "BOUND": bound_rows,
        "BOUND_COUNTS": compare_counts(FOLLOW / "mixed-bound/counts", bounded["commits"],
                                       borrow_full=True, label="Row-count check"),
        "BOUND_CANARY": canary_table(FOLLOW / "mixed-bound"),
        "CRITERION": criterion,
        "COUNTS": compare_counts(FOLLOW, pinned["commits"]),
        "CURRENT_COUNTS": compare_counts(FOLLOW / "current-counts", current["commits"]),
        "CANARY": canary_table(),
        "MRE": "\n".join(f"| {i} | {a} | {b} |" for i, (a, b) in enumerate(mre, 1)),
    }
    render(REPORT, fills, args.check)


if __name__ == "__main__":
    main()
