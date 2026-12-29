"""Read a fresh run.sh directory or recheck the compact CSV. Emit CSV on stdout."""
import argparse
import csv
import json
import re
import runpy
import sys
from pathlib import Path

RUNS = ("base-1", "after-1", "after-2", "base-2")
HEADER = ["case", "casts", *(s + "-Ir" for s in RUNS), "after/base"]


def require(ok, context):
    if not ok:
        raise ValueError(context)


def profile(path, part, label, pid):
    data = path.read_text()
    trigger = "Client Request: " + label if label else "Program termination"
    for field, value in (("pid", pid), ("part", str(part)), ("events", "Ir"), ("desc: Trigger", trigger)):
        require(re.findall("^" + field + ": (.*)$", data, re.M) == [value], (path, field))
    count, = re.findall(r"^summary: (\d+)$", data, re.M)
    require(re.findall(r"^totals: (\d+)$", data, re.M) == [count], (path, "totals"))
    if label:
        require(int(count) > 0, path)
        # The recorded build keeps a non-inlined entry for the public cast method.
        symbol = "arrow_cast::cast::cast"
        ident, = re.findall(rf"^c?fn=\((\d+)\) {symbol}$", data, re.M)
        calls = re.findall(rf"^cfn=\({ident}\)(?: {symbol})?\ncalls=(\d+) ", data, re.M)
        require(calls == ["8"], (path, "cast edge", calls))
    else:
        require(count == "0", path)
    return int(count)


def collect(directory, spec, reference):
    receipts = (directory / "executables.log").read_text().splitlines()
    names, hashes = zip(*(s.split() for s in receipts))
    require(names == RUNS and all(re.fullmatch("[a-f0-9]{64}", h) for h in hashes)
            and hashes[0] == hashes[3] != hashes[1] == hashes[2], "executable hashes")
    wanted = set(spec["TIMES"])
    sizes = spec["RETAINED"].keys() | spec["PAYLOADS"]
    expected = {"calls-" + label for label in wanted} | sizes
    order, memory, counts, pids = [], {}, {}, set()
    for run in RUNS:
        d = directory / run
        side = run.split("-")[0]
        rows = (d / "probe.log").read_text().splitlines()
        metrics = {k: int(v) for k, v in (s.split() for s in rows)}
        require(metrics.keys() == expected and len(rows) == len(expected), (run, "probe labels"))
        labels = [k[6:] for k in metrics if k.startswith("calls-")]
        require(all(metrics["calls-" + k] == 8 for k in labels), (run, "cast count"))
        require(not order or labels == order, (run, "fixture order"))
        order = labels
        observed = {k: metrics[k] for k in sizes}
        require(all(n <= metrics[k] < 2**22 for k, n in spec["RETAINED"].items())
                and all(metrics[k] == 13 for k in spec["PAYLOADS"]), (run, "size bounds"))
        require(memory.setdefault(side, observed) == observed, (run, "unstable sizes"))
        if reference:
            require(all(reference[side][k] == v for k, v in observed.items()), (run, "recorded sizes"))
        log = (d / "valgrind.log").read_text()
        (pid, total), = re.findall(r"^==(\d+)== Collected\s+: (\d+)$", log, re.M)
        require(pid not in pids and "brk segment overflow" not in log, (run, "launch"))
        pids.add(pid)
        require(len(list(d.glob("cg.*"))) == len(labels), (run, "extra or missing dumps"))
        counts[run] = {k: profile(d / f"cg.{i}", i, k, pid) for i, k in enumerate(labels, 1)}
        profile(d / "cg", len(labels) + 1, "", pid)
        require(sum(counts[run].values()) == int(total), (run, "launch total"))
    print("PASS four launches, 144 profiles, eight public casts each, zero residual Ir", file=sys.stderr)
    if reference:
        print("PASS 34 retained sizes and two payloads match the reference on all launches", file=sys.stderr)
    return [[k, 8, *(counts[s][k] for s in RUNS)] for k in order]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", type=Path, help="22-casts directory with check.py")
    p.add_argument("source", type=Path, help="run.sh output directory or counts.csv")
    p.add_argument("--measurements", type=Path, help="also compare probe size counters to a paired run")
    args = p.parse_args()
    spec = runpy.run_path(str(args.case / "check.py"))
    if args.source.is_dir():
        ref = json.loads(args.measurements.read_text())["rows"][0] if args.measurements else None
        rows = collect(args.source, spec, ref)
    else:
        require(not args.measurements, "Size counters need the original run directory")
        with args.source.open(newline="") as f:
            header, *rows = csv.reader(f)
        require(header == HEADER, "CSV header")
    require(len(rows) == 36 and {r[0] for r in rows} == set(spec["TIMES"]), "case coverage")
    result, lower, higher = [], 0, 0
    for name, casts, base, after, repeat, last, *rest in rows:
        b, a = int(base), int(after)
        require(int(casts) == 8 and b == int(last) > 0 and a == int(repeat) > 0, (name, "repeat"))
        ratio = f"{a/b:.8f}"
        require(rest == ([] if args.source.is_dir() else [ratio]), (name, "ratio"))
        result.append([name, 8, b, a, a, b, ratio])
        lower += a < b
        higher += a > b
    csv.writer(sys.stdout, lineterminator="\n").writerows([HEADER, *result])
    print(f"PASS 36 repeat-identical cases, Ir lower {lower}, higher {higher}, equal {36-lower-higher}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
