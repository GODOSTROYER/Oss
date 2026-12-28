#!/usr/bin/env python3
"""Compare Karpenter checkouts using real reconcilers and a virtual clock.

Supply base and patched source directories, in that order. No envtest binaries or
cloud credentials are needed. The current checkout of Oss supplies the fixture.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = (
    HERE.parents[1] / "investigations/karpenter-3744/core-callcount/callcount_test.go"
)
SHA256 = "5fd793bd843f7435971fdd33bc15d8a3cae5d99900d3c44e2ee30729bcde4543"
SECOND = 1_000_000_000
PATHS = ("registered", "unknown-after-50s", "unregistered")
# Include the original six durations, the Ready transition, and subsecond
# perturbations across first poll, growth and capped poll boundaries.
DURATIONS_MS = (
    0,
    2000,
    5000,
    5001,
    25000,
    25001,
    30000,
    31249,
    31250,
    31251,
    32000,
    49000,
    61035,
    61036,
    62000,
    122000,
    149011,
    149012,
    302000,
    602000,
)
FIELDS = ("delete", "get", "delete_not_found", "reconciles", "lag_ns")


def prepare(work):
    text = HARNESS.read_text(encoding="utf-8")
    marker = "r.reconciles++"
    if hashlib.sha256(text.encode()).hexdigest() != SHA256 or text.count(marker) != 1:
        raise ValueError(f"Harness changed, review observer insertion in {HARNESS}")
    hook = "checkReconcile(t, ctx, c, cp, nc, node, registered, res)"
    target = work / HARNESS.name
    target.write_text(
        text.replace(marker, marker + "\n\t\t\t\t" + hook), encoding="utf-8"
    )
    probe = work / "probe_test.go"
    shutil.copyfile(HERE / probe.name, probe)
    return target, probe


def run(root, files):
    if not (root / "go.mod").read_text().startswith("module sigs.k8s.io/karpenter\n"):
        raise ValueError(f"Expected the Karpenter module in {root}")
    env = dict(
        os.environ, GOWORK="off", POLL_DURATIONS_MS=",".join(map(str, DURATIONS_MS))
    )
    proc = subprocess.run(
        [
            "go",
            "test",
            "-mod=readonly",
            "-count=1",
            "-v",
            "-run=^TestPollingReplay$",
            *files,
        ],
        cwd=root,
        check=False,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
    )
    if proc.returncode:
        print(proc.stdout)
        proc.check_returncode()
    results = {}
    for line in proc.stdout.splitlines():
        if not line.startswith("POLL "):
            continue
        _, path, ms, *values = line.split()
        key = path, int(ms)
        if key in results:
            raise ValueError(f"Duplicate result for {key}")
        results[key] = dict(zip(FIELDS, map(int, values), strict=True))
    return results


def expected(path, ms, adaptive):
    """Independent schedule in integer nanoseconds. Never supplies Go results."""
    finish = ms * 1_000_000
    elapsed = 0
    polls = [elapsed]
    while elapsed < finish:
        delay = 5 * SECOND
        if adaptive:
            delay = min(30 * SECOND, max(delay, elapsed // 4))
        elapsed += delay
        polls.append(elapsed)
    # The lifecycle controller waits for a registered Node to vanish, then
    # issues one final Delete. A final Get miss in the Node controller skips
    # that controller's last Delete. Each earlier Get is followed by a Delete.
    registered = path != "unregistered"
    gets = sum(t > 50 * SECOND for t in polls) if path == "unknown-after-50s" else 0
    extra_deletes = int(registered) - int(gets > 0)
    return {
        "delete": len(polls) + extra_deletes,
        "get": gets,
        "delete_not_found": 1 + extra_deletes,
        # Two lifecycle passes and five pre-Delete drain passes if registered.
        "reconciles": len(polls) + (7 if registered else 0),
        "lag_ns": elapsed - finish,
    }


def compare(base, candidate):
    rows = []
    for path in PATHS:
        for ms in DURATIONS_MS:
            key = path, ms
            row = {"path": path, "duration_ms": ms}
            for label, actual in (("base", base), ("candidate", candidate)):
                want = expected(path, ms, label == "candidate")
                if actual.get(key) != want:
                    raise ValueError(
                        f"{label} {key}: expected {want}, observed {actual.get(key)}"
                    )
                row[label] = actual[key]
            rows.append(row)
    if len(base) != len(rows) or len(candidate) != len(rows):
        raise ValueError("Unexpected results outside the test matrix")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument(
        "--output", type=Path, help="optional paired JSON with exact lag in ns"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="karpenter-3744-") as tmp:
        files = prepare(Path(tmp).resolve())
        rows = compare(run(args.base, files), run(args.candidate, files))
    print("All columns show base -> candidate. Lag starts at simulated disappearance.")
    print(
        f"{'Path':<18} {'T (ms)':>7}   {'Delete':>10}   {'Get':>10}   {'Delete NF':>10}   {'Removal lag (s)':>21}"
    )
    for row in rows:
        b, c = row["base"], row["candidate"]
        counts = "   ".join(f"{b[key]:4} ->{c[key]:4}" for key in FIELDS[:3])
        lag = f"{b['lag_ns'] / SECOND:9.5f} -> {c['lag_ns'] / SECOND:9.5f}"
        print(f"{row['path']:<18} {row['duration_ms']:7}  {counts}  {lag}")
    print(f"Verified {len(rows)} paired scenarios across both controller paths.")
    if args.output:
        args.output.write_text(
            json.dumps({"rows": rows}, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
