"""Run the rank 1 controls with one process per side, case and round."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import time

SIDES = ("base", "cand")
CONTROLS = [
    "tiny List<i64>[1] rows=1",
    "tiny List<i64>[1] rows=8",
    "tiny List<i64>[1] rows=64",
    "unsliced List<i64>[0-8] rows=4096",
    "slice List<i64>[0-8] 2^12 of 2^18",
    "slice List<i64>[0-8] 2^12 of 2^18, already compact",
]
WIDTHS = ("i32", "i64")
SHAPES = ("slice", "compact")
FIXED = [(w, s, n) for w in WIDTHS for s in SHAPES for n in ("all", "1")]


def digest(file):
    with file.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def cgroup():
    counters = {}
    for name, counter in (("cpu.stat", "nr_throttled"), ("memory.events", "max")):
        file = Path("/sys/fs/cgroup") / name
        if file.is_file():
            for line in file.read_text().splitlines():
                key, value = line.split()
                if key == counter:
                    counters[key] = int(value)
    return counters


def cpu_seconds():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def timed(exe, case):
    before = cgroup()
    start = time.monotonic_ns()
    child_cpu = cpu_seconds()
    output = run(exe / case[0], *case[1:])
    child_cpu = cpu_seconds() - child_cpu
    wall = time.monotonic_ns() - start
    info = dict(wall_ns=wall, cpu_s=round(child_cpu, 6))
    info.update({k: v - before[k] for k, v in cgroup().items()})
    if case[0] == "timing":
        name, median, minimum, count = output.split("\t")
        if name != case[2] or int(count) != 41 or not 0 < float(minimum) <= float(median):
            raise ValueError(output)
        info.update(median_us=float(median), min_us=float(minimum), samples=41)
    else:
        samples = [list(map(int, line.split())) for line in output.splitlines()]
        if len(samples) != 21 or any(n <= 0 or ns <= 0 for n, ns in samples):
            raise ValueError(output)
        median = statistics.median(ns / n / 1000 for n, ns in samples)
        info.update(median_us=median, samples_calls_ns=samples)
    return info


def validate(data):
    total = data["rounds"]
    names = CONTROLS + ["fixed " + " ".join(case) for case in FIXED]
    if total < 2 or total % 2 or set(data["results"]) != set(names):
        raise ValueError("incomplete or unbalanced workload set")
    for side in SIDES:
        if data["verified"][side] != [[w, s] for w in WIDTHS for s in SHAPES]:
            raise ValueError("missing preflight")
    for name in names:
        rows = data["results"][name]
        if len(rows) != total:
            raise ValueError(f"missing pair for {name}")
        for r, pair in enumerate(rows, 1):
            if pair["round"] != r or pair["first"] != SIDES[(r - 1) % 2]:
                raise ValueError(f"unexpected order for {name}")
            for side in SIDES:
                run = pair[side]
                if name in CONTROLS:
                    valid = run["samples"] == 41 and 0 < run["min_us"] <= run["median_us"]
                else:
                    samples = run["samples_calls_ns"]
                    valid = len(samples) == 21 and all(n > 0 and ns > 0 for n, ns in samples)
                    valid = valid and statistics.median(ns / n / 1000 for n, ns in samples) == run["median_us"]
                if not valid:
                    raise ValueError(f"unexpected measurements for {name}, round {r}, {side}")


def summarize(data):
    validate(data)
    print("case\tbase_us\tcand_us\tpaired_change_pct\tmin_pct\tmax_pct\tfaster\tpairs")
    for name, rows in data["results"].items():
        base, cand = [[r[s]["median_us"] for r in rows] for s in SIDES]
        pct = [(b / a - 1) * 100 for a, b in zip(base, cand, strict=True)]
        print(
            name, f"{statistics.median(base):.4f}", f"{statistics.median(cand):.4f}",
            f"{statistics.median(pct):+.3f}", f"{min(pct):+.3f}", f"{max(pct):+.3f}",
            sum(p < 0 for p in pct), len(pct), sep="\t",
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--build", type=Path, help="historical harness with limits binary")
    p.add_argument("--cpu", type=int)
    p.add_argument("--rounds", type=int, default=10)
    args = p.parse_args()
    if args.build is None:
        return summarize(json.loads(args.output.read_text()))
    if args.output.exists() or args.rounds < 2 or args.rounds % 2:
        p.error("use a fresh output file and a positive even number of rounds")
    cpu = args.cpu if args.cpu is not None else min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    exes = {s: args.build / f"target-{s}/release" for s in SIDES}
    cases = [("timing", "--exact", name) for name in CONTROLS]
    cases.extend(("limits", *args_) for args_ in FIXED)
    names = CONTROLS + ["fixed " + " ".join(case) for case in FIXED]
    data = {
        "cpu": cpu, "rounds": args.rounds, "starts_utc": time.strftime("%FT%TZ", time.gmtime()),
        "commits": {s: (args.build / f"{s}.commit").read_text().strip() for s in SIDES},
        "binaries": {}, "verified": {}, "results": {name: [] for name in names},
    }
    for side, path in exes.items():
        data["binaries"][side] = {bin_: digest(path / bin_) for bin_ in ("limits", "timing", "alloc")}
        if not set(CONTROLS).issubset(run(path / "timing", "--list").splitlines()):
            raise ValueError(f"missing timing control for {side}")
        data["verified"][side] = []
        for width in WIDTHS:
            for shape in SHAPES:
                if run(path / "limits", width, shape, "verify") != "verified":
                    raise ValueError(f"failed verification for {side} {width} {shape}")
                data["verified"][side].append([width, shape])
    for r in range(1, args.rounds + 1):
        print(f"round {r}/{args.rounds}", flush=True)
        order = SIDES if r % 2 else SIDES[::-1]
        for name, args_ in zip(names, cases, strict=True):
            row = {"round": r, "first": order[0]}
            for side in order:
                row[side] = timed(exes[side], args_)
            data["results"][name].append(row)
    data["ends_utc"] = time.strftime("%FT%TZ", time.gmtime())
    with args.output.open("x") as dst:
        json.dump(data, dst, separators=(",", ":"))
        dst.write("\n")
    summarize(data)


if __name__ == "__main__":
    main()
