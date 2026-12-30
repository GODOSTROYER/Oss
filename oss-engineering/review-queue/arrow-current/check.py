"""Check the stored rank 1 evidence without a compiler, network or Arrow checkout."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

sys.dont_write_bytecode = True
import measure

HERE = Path(__file__).resolve().parent
FILES = ("inputs.txt", "comparison.txt", "alloc-base.tsv", "alloc-cand.tsv", "timings.json")
INDEX_SHA = "23a5acb532aea86bb0fcf019ae950fb0c3f664b024f7a681b7adce5764805eb2"
COMMITS = {
    "base": "a452a83bbc0e111093ba0fb2093a1a0f0ced952c",
    "cand": "0e67fe17181a81657b6d9d3ff0ce5068c57e65d5",
}
TREES = {
    "base": "de21e4365008ba7785c8e02265d87490acf6c05c",
    "cand": "2d1a90c2c016fff1219f0f6df032c8c36536802e",
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def checksum(root, name):
    return f"{hashlib.sha256((root / name).read_bytes()).hexdigest()}  {name}"


def check_inputs(oss):
    expected = [checksum(HERE, name) for name in FILES]
    require((HERE / "SHA256SUMS").read_text().splitlines() == expected, "result hashes")
    inputs = (HERE / "inputs.txt").read_text().splitlines()
    require("709214ce90abf4ac21c22e593b3a01e8f7be97d7" in inputs, "selected revision")
    for side, commit in COMMITS.items():
        require(any(s.startswith(f"{commit}  {TREES[side]}  ") for s in inputs), f"{side} tree")
    prefix = "implementation/arrow-rs-sort-sliced/list-only"
    fuzz = "reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer"
    timing = "investigations/arrow-rs-sort-sliced/final/harness"
    wanted = [f"{prefix}/0001-bench.diff", f"{prefix}/0002-fix.diff"]
    wanted += [f"{fuzz}/{f}" for f in ("Cargo.toml", "Cargo.lock", "compare.sh", "src/main.rs")]
    wanted += [f"{timing}/{f}" for f in ("Cargo.toml", "Cargo.lock", "build.sh", "src/lib.rs")]
    wanted += [f"{timing}/src/bin/{f}.rs" for f in ("alloc", "count", "mixed", "timing")]
    for name in wanted:
        require(checksum(oss, name) in inputs, name)
    for name in ("prepare.sh", "controls.sh", "limits.rs", "measure.py"):
        require(checksum(HERE, name) in inputs, name)
    lines = (HERE / "comparison.txt").read_text().splitlines()
    require(lines[:2] == ["arrays 400000, oracle mismatches 0, panics 0, first None"] * 2, "oracle")
    require(lines[2:4] == [f"{INDEX_SHA}  {s}.bin" for s in COMMITS], "index hashes")
    for name in ("base.bin", "cand.bin"):
        require(["94774444", name] in [x.split() for x in lines], name)
    require(lines[-1] == "arrays 20000, oracle mismatches 7268, panics 0", "negative control")


def allocations():
    tables = {}
    for side in COMMITS:
        table = {}
        for line in (HERE / f"alloc-{side}.tsv").read_text().splitlines():
            name, size, calls = line.split("\t")
            require(name not in table and int(size) > 0 and int(calls) > 0, name)
            table[name] = int(size), int(calls)
        tables[side] = table
    before, after = tables["base"], tables["cand"]
    require(len(before) == 33 and before.keys() == after.keys(), "allocation controls")
    for kind in ("List", "LargeList"):
        key = f"{kind}<i64>[0-8], 2^12 rows of 2^18"
        require(before[key][0] > after[key][0], key)
    key = "List<i64>[0-8], 2^12 rows of 2^18"
    old, new = before[key], after[key]
    large = "Large" + key
    require(before[large] == old and after[large] == new, "both widths")
    control = "List<i64>[0-8], the same 2^12 rows compact"
    require(before[control] == after[control], "compact allocation control")
    size, calls = before[control]
    return (
        "For the variable Int64 slice at both offset widths, requested bytes per sort changed "
        f"from {old[0]:,} to {new[0]:,} and allocation calls from {old[1]} to {new[1]}. "
        f"The compact List stayed at {size:,} bytes in {calls} calls."
    )


def micros(value):
    return f"{value:,.4f}" if value < 10 else f"{value:,.1f}"


def report(data):
    measure.validate(data)
    require(data["commits"] == COMMITS and data["rounds"] == 10, "timing inputs")
    cases = list(measure.CONTROLS) + ["fixed " + " ".join(case) for case in measure.FIXED]
    labels = [
        ("List, one singleton row", "All"),
        ("List, 8 singleton rows", "All"),
        ("List, 64 singleton rows", "All"),
        ("List, unsliced variable", "All"),
        ("List, sliced variable", "All"),
        ("List, compact variable", "All"),
    ]
    for width, shape, count in measure.FIXED:
        kind = "List" if width == "i32" else "LargeList"
        shape = "sliced" if shape == "slice" else "compact"
        labels.append((f"{kind}, {shape} fixed", count.capitalize()))
    text = [
        "| Shape | Limit | Baseline µs | Revised µs | Paired change | Faster |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    runs = []
    for case, (label, count) in zip(cases, labels, strict=True):
        rows = data["results"][case]
        runs += [r[s] for r in rows for s in COMMITS]
        base, cand = [[r[s]["median_us"] for r in rows] for s in COMMITS]
        ratios = [b / a for a, b in zip(base, cand, strict=True)]
        text.append(
            f"| {label} | {count} | {micros(median(base))} | {micros(median(cand))} | "
            f"{median(ratios)-1:+.1%} | {sum(r < 1 for r in ratios)}/{len(ratios)} |"
        )
    throttle = sum(r["nr_throttled"] > 0 for r in runs)
    memory = sum(r["max"] > 0 for r in runs)
    fraction = median(r["cpu_s"] * 1e9 / r["wall_ns"] for r in runs)
    noise = (
        f"The shared CPU throttling counter advanced in {throttle} of {len(runs)} process windows. "
        f"The memory limit counter advanced in {memory} windows. "
        f"The median process CPU time was {fraction:.1%} of elapsed time."
    )
    return "\n".join(text), noise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--oss", type=Path, default=HERE.parents[1])
    p.add_argument("--print-results", action="store_true")
    args = p.parse_args()
    check_inputs(args.oss)
    allocation = allocations()
    table, noise = report(json.loads((HERE / "timings.json").read_text()))
    if args.print_results:
        print(table, allocation, noise, sep="\n\n")
        return
    readme = (HERE / "README.md").read_text()
    for fragment in (table, allocation, noise):
        require(fragment in readme, "report differs from saved measurements")
    print("Verified source and result hashes, index summaries, 33 allocation cases and 140 timing pairs.")


if __name__ == "__main__":
    main()
