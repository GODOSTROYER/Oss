#!/usr/bin/env python3
"""Compare the cost of empty rows in two ListView sort builds.

Run "count" and "time" separately so simulation can run during other builds.
The timing run needs an idle machine. Each action checks the complete index
vectors before collecting any measurements. See mixed.rs for input generation.
"""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

CASES = ("full", "empty", "alternating", "shuffled", "shuffled-sorted",
         "uniform", "alternating-limit1", "shuffled-limit1", "uniform-limit1")
SIDES = ("base", "cand")
CALLS = 64


def capture(*args):
    return subprocess.run(args, stdout=subprocess.PIPE, check=True).stdout


def simulate(binary, case, calls):
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "cachegrind.out"
        capture("valgrind", "--quiet", "--tool=cachegrind", "--cache-sim=no",
                "--branch-sim=yes", f"--cachegrind-out-file={report}", binary, case, str(calls))
        lines = report.read_text().splitlines()
        events = next(l for l in lines if l.startswith("events:")).split()[1:]
        counts = next(l for l in lines if l.startswith("summary:")).split()[1:]
        return dict(zip(events, map(int, counts), strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("count", "time"))
    parser.add_argument("build", type=Path, help="output of harness/build.sh")
    parser.add_argument("out", type=Path)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2:
        parser.error("use an even number of rounds to balance the order")
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})

    args.out.mkdir(parents=True, exist_ok=True)
    dest = args.out / f"{args.mode}.json"
    if dest.exists():
        parser.error(f"{dest} exists, use a fresh directory")
    binaries = {s: args.build / f"target-{s}/release/mixed" for s in SIDES}
    result = {
        "started": datetime.now(timezone.utc).isoformat(),
        "cpu": args.cpu,
        "commits": {s: (args.build / f"{s}.commit").read_text().strip() for s in SIDES},
        "binaries": {s: hashlib.sha256(b.read_bytes()).hexdigest() for s, b in binaries.items()},
        "indices": {},
        "runs": [],
    }
    for case in CASES:
        before, after = [capture(b, case, "dump") for b in binaries.values()]
        if not before or before != after:
            raise ValueError(f"index vectors differ or empty for {case}")
        result["indices"][case] = hashlib.sha256(before).hexdigest()
    if args.mode == "count":
        result["valgrind"] = capture("valgrind", "--version").decode().strip()
        result["calls"] = CALLS
        for case in CASES:
            print(case, flush=True)
            for side, binary in binaries.items():
                result["runs"].append(dict(case=case, side=side,
                                           setup=simulate(binary, case, 0),
                                           total=simulate(binary, case, CALLS)))
    else:
        result["rounds"] = args.rounds
        for r in range(1, args.rounds + 1):
            print(f"round {r}", flush=True)
            for case in CASES:
                for side in SIDES if r % 2 else reversed(SIDES):
                    lines = capture(binaries[side], case, "time").splitlines()
                    samples = [list(map(int, line.split())) for line in lines]
                    if len(samples) != 21 or any(n <= 0 or ns <= 0 for n, ns in samples):
                        raise ValueError(f"incomplete run for {case}")
                    result["runs"].append(dict(case=case, side=side, round=r, samples=samples))
    result["finished"] = datetime.now(timezone.utc).isoformat()
    with dest.open("x") as stream:
        json.dump(result, stream, separators=(",", ":"))
        stream.write("\n")


if __name__ == "__main__":
    main()
