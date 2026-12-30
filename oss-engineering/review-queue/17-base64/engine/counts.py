"""Check or reproduce the compact four-run Base64 Callgrind record."""

import argparse
import csv
import re
import sys
from pathlib import Path

RUNS = ("base-1", "after-1", "after-2", "base-2")
HEADER = ("case", "rows", "nulls", "decoded", "base_capacity", "after_capacity", *RUNS, "ratio")
# Rows, null count, decoded payload and input buffer length in bytes.
CASES = {
    "dense": (4096, 0, 196608, 262144),
    "mixed": (4096, 2048, 98304, 262144),
    "sparse": (1024, 992, 24576, 1048576),
    "sliced": (8, 0, 1536, 1048576),
    "short": (4096, 0, 4096, 8192),
    "random": (4096, 843, 101220, 171098),
}


def require(ok, subject):
    if not ok:
        raise ValueError(subject)


def part(file, pid, number, label=None):
    data = file.read_text()
    expected = "Client Request: " + label if label else "Program termination"
    for field, value in (
        ("pid", pid),
        ("part", str(number)),
        ("events", "Ir"),
        ("desc: Trigger", expected),
    ):
        require(re.findall("^" + field + ": (.*)$", data, re.MULTILINE) == [value], (file, field))
    (count,) = re.findall(r"^summary: (\d+)$", data, re.MULTILINE)
    require(re.findall(r"^totals: (\d+)$", data, re.MULTILINE) == [count], (file, "totals"))
    if label:
        symbol = "engine_ir::decode"
        (ident,) = re.findall(rf"^c?fn=\((\d+)\) {symbol}$", data, re.MULTILINE)
        calls = re.findall(rf"^cfn=\({ident}\)(?: {symbol})?\ncalls=(\d+) ", data, re.MULTILINE)
        require(sum(map(int, calls)) == 4 and int(count) > 0, (file, "decode calls", calls))
    else:
        require(count == "0", (file, "residual counts"))
    return int(count)


def measured(root):
    entries = (root / "executables.log").read_text().splitlines()
    runs, hashes = zip(*(s.split() for s in entries), strict=True)
    require(runs == RUNS and all(re.fullmatch("[0-9a-f]{64}", h) for h in hashes), "executables")
    require(hashes[0] == hashes[3] != hashes[1] == hashes[2], "wrong binaries")
    pids = set()
    counts = {k: [] for k in CASES}
    for run in RUNS:
        path = root / run
        log = (path / "valgrind.log").read_text()
        ((pid, total),) = re.findall(r"^==(\d+)== Collected\s+: (\d+)$", log, re.MULTILINE)
        require(pid not in pids and "brk segment overflow" not in log, (run, "launch"))
        pids.add(pid)
        lines = (path / "probe.log").read_text().splitlines()
        require(len(lines) == len(CASES) == len(list(path.glob("cg.*"))), (run, "profile count"))
        for i, (line, label) in enumerate(zip(lines, CASES, strict=True), 1):
            tag, *pieces = line.split()
            rows, nulls, decoded, raw = CASES[label]
            capacity = raw if run.startswith("base") else 3 * ((raw + 3) // 4) + 2
            require(
                tag == label and list(map(int, pieces)) == [rows, nulls, decoded, capacity],
                (run, "output", label),
            )
            counts[label].append(part(path / f"cg.{i}", pid, i, label))
        require(sum(ns[-1] for ns in counts.values()) == int(total), (run, "instruction total"))
        part(path / "cg", pid, len(CASES) + 1)
    return counts


def render(counts):
    out = [list(HEADER)]
    for name, info in CASES.items():
        a, b, c, d = counts[name]
        require(a == d > 0 and b == c > 0, (name, "unstable counts"))
        size = 3 * ((info[-1] + 3) // 4) + 2
        out.append(list(map(str, (name, *info, size, a, b, c, d, f"{b / a:.8f}"))))
    return out


def recorded(path):
    with path.open(newline="") as src:
        data = list(csv.reader(src))
    counts = {row[0]: list(map(int, row[6:10])) for row in data[1:]}
    require(render(counts) == data, "unexpected saved results")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path)
    parser.add_argument("--saved", type=Path, default=Path(__file__).with_name("counts.csv"))
    args = parser.parse_args()
    counts = measured(args.profiles) if args.profiles else recorded(args.saved)
    csv.writer(sys.stdout, lineterminator="\n").writerows(render(counts))
