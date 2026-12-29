"""Audit two ordinary Callgrind runs of each Vortex probe and report guest instruction counts."""
import argparse
import csv
import re
import sys
from pathlib import Path

import check_ratios
import verify_pairs


def require(ok, message):
    if not ok:
        raise ValueError(message)


def one(pattern, text, path):
    matches = re.findall(pattern, text, re.MULTILINE)
    require(len(matches) == 1, f"Expected one {pattern!r} in {path}")
    return matches[0]


def read_run(path, fixtures):
    names = [f["name"] for f in fixtures]
    labels = [f"{f['name']} {f['values']} {f['rows']}" for f in fixtures]
    require((path / "labels").read_text().splitlines() == labels, f"Wrong inputs in {path}")
    digest, cmd = (path / "binary.sha256").read_text().strip().split("  ", 1)
    require(re.fullmatch("[0-9a-f]{64}", digest), f"Bad binary digest in {path}")
    parts = [path / f"count.{n}" for n in range(1, len(names) + 1)] + [path / "count"]
    require(set(parts) == set(path.glob("count*")), f"Unexpected dump files in {path}")
    triggers = ["Client Request: " + name for name in names] + ["Program termination"]
    log = (path / "log").read_text()
    pid, total = one(r"^==(\d+)== Collected\s*:\s*([\d,]+)$", log, path)
    values = []
    for i, (file, trigger) in enumerate(zip(parts, triggers, strict=True), 1):
        raw = file.read_text(errors="replace")
        for key, value in [("pid", pid), ("cmd", cmd), ("part", str(i)), ("events", "Ir"),
                           ("desc: Trigger", trigger)]:
            require(one("^" + key + r": +(.+)$", raw, file) == value, f"Wrong {key} in {file}")
        count = int(one(r"^summary: (\d+)$", raw, file))
        require(count == int(one(r"^totals: (\d+)$", raw, file)), f"Totals mismatch in {file}")
        require((count == 0) == (file.name == "count"), f"Unexpected collection window in {file}")
        values.append(count)
    require(sum(values) == int(total.replace(",", "")), f"Run total mismatch in {path}")
    print(f"{path.name} pid={pid} sha256={digest} labels={len(names)} Ir={sum(values)}", file=sys.stderr)
    return digest, pid, values[:-1]


def compare(folder, group, fixtures):
    runs = [read_run(folder / f"{group}-{side}-{n}", fixtures)
            for side in ("base", "after") for n in (1, 2)]
    hashes, pids, values = zip(*runs)
    require(hashes[0] == hashes[1] != hashes[2] == hashes[3], f"{group} binary mismatch")
    require(pids[0] != pids[1] and pids[2] != pids[3], f"{group} repeated process")
    rows = []
    deltas = []
    for f, a, b, c, d in zip(fixtures, *values, strict=True):
        route = f["ordinary_expected"] if group == "main" else f["after_route"]
        decision = "defer" if route == "defer" else "control"
        rows.append([group, f["name"], decision, a, b, c, d, f"{(c+d)/(a+b):.8f}"])
        deltas.extend([(abs(a-b), min(a, b)), (abs(c-d), min(c, d))])
    print(f"{group} identical repeats {sum(x == 0 for x, _ in deltas)}/{len(deltas)}, "
          f"largest absolute difference {max(x for x, _ in deltas)} Ir, "
          f"largest relative difference {max(x/y for x, y in deltas):.5%}", file=sys.stderr)
    for decision in ("defer", "control"):
        g = [r for r in rows if r[2] == decision]
        lo = sum(max(r[5:7]) < min(r[3:5]) for r in g)
        hi = sum(min(r[5:7]) > max(r[3:5]) for r in g)
        print(f"{group} {decision} lower {lo}, higher {hi}, overlapping {len(g)-lo-hi}", file=sys.stderr)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    rows = compare(args.folder, "main", list(verify_pairs.fixtures()))
    rows += compare(args.folder, "ratios", list(check_ratios.fixtures()))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["probe", "name", "expected", "base_1", "base_2", "after_1", "after_2", "ratio"])
    writer.writerows(rows)


if __name__ == "__main__":
    main()
