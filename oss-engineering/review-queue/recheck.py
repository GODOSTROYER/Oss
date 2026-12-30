#!/usr/bin/env python3
"""Check the recorded contribution results offline from a full Oss checkout.

Uses the checked-in verifiers, Python's standard library and Git. No upstream
builds, downloaded fixtures, fresh measurements or network access are needed.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent


def run(folder, *args, matches=None):
    """Keep each project's imports isolated and show the failing command."""
    command = [sys.executable, "-B", *map(str, args)]
    result = subprocess.run(command, cwd=folder, capture_output=True)
    if result.returncode or VERBOSE:
        print(result.stdout.decode(errors="replace"), end="")
        print(result.stderr.decode(errors="replace"), end="", file=sys.stderr)
    if result.returncode:
        raise SystemExit(f"{folder.name}: {args} exited {result.returncode}")
    if matches is not None and result.stdout != (folder / matches).read_bytes():
        raise SystemExit(f"{folder.name}: output differs from {matches}")
    return result.stdout


def logs(folder, scratch, prefix):
    """Copy only flat log files to the temporary output directory."""
    dest = scratch / folder.name
    dest.mkdir()
    with zipfile.ZipFile(folder / "checks.zip") as archive:
        for name in archive.namelist():
            if not name.startswith(prefix) or not name.endswith(".log"):
                continue
            if Path(name).name != name:
                raise ValueError(f"Expected a flat log name: {name}")
            (dest / name).write_bytes(archive.read(name))
    return dest


def vortex(folder, scratch):
    entries = logs(folder, scratch, "05")
    run(folder, "-m", "unittest", "test_pairs")
    # The archive preserves diagnostics. Only a live run can check process exits.
    run(folder, "verify_controls.py", entries / "05-before-guard.log",
        entries / "05-before-nullables.log", "--revised", entries / "05b-tests.log")
    run(folder, "verify_pairs.py", "measurements.json", "--rounds", 12,
        "--probe", "probe.rs", "--patch", "change.diff", matches="pairs.csv")
    run(folder, "compare_versions.py", "previous-measurements.json", "measurements.json",
        "--v1-csv", "previous-pairs.csv", "--probe", "probe.rs")
    for side, expected in (("after", "allocations.csv"), ("v1", "previous-allocations.csv")):
        run(folder, "allocations.py", "compare", "allocations-base.tsv",
            f"allocations-{side}.tsv", matches=expected)
    samples = ("base-ratios.tsv", "after-ratios.tsv")
    run(folder, "ratios.py", "compare", *samples, matches="ratio-allocations.csv")
    run(folder, "check_ratios.py", "ratio-measurements.json", "base-ratios.log",
        "after-ratios.log", *samples, "--rounds", 12, matches="ratio-details.csv")
    run(folder, "control.py", "measurements.json", "control-measurements.json",
        "ratio-measurements.json", "ratio-control-measurements.json", matches="control.csv")
    run(folder, "check_ir_replay.py", ".")


def extra_checks(rank, case, scratch):
    if rank == 2:
        files = logs(case, scratch, "02-final-")
        for side in ("base", "after"):
            (files / side).mkdir()
            for name in ("tests", "matrix", "chain"):
                (files / f"02-final-{side}-{name}.log").rename(files / side / f"{name}.log")
        run(case, "negative.py", "compare.py", files)
    elif rank == 3:
        run(case, "review-9426/check.py", matches="review-9426/results.log")
    elif rank == 4:
        run(case, "review-31832/check.py")
        files = logs(case, scratch, "04-verified-")
        run(case, "check_plans.py", "measurements.json", files / "04-verified-plans.log", "--require-ipc")
    elif rank == 5:
        vortex(case, scratch)
    elif rank == 6:
        run(case, "current/calendar_check.py", matches="current/policies.log")
    elif rank == 7:
        run(case, "current/check.py")
        run(case, "current/native.py")
    elif rank == 8:
        run(case, "word-cache/check.py")
    elif rank == 9:
        run(case, "review-4780/check.py")
        run(case, "cooperative/timings.py", matches="cooperative/summary.log")
        run(case, "cooperative/timings.py", "--file", "current/timings.csv", matches="current/summary.log")
        run(case, "current/check_views.py")
        run(case, "-m", "unittest", "test_check_counts")
        run(case, "check_counts.py", "base-counts.json", "after-counts.json")
    elif rank == 10:
        run(case, "current/classpath.py")
        run(case, "current/check.py")
        run(case, "current/test_inputs.py")
        run(case, "current/native.py")
        run(case, "current/test_native.py")
        run(case, "current/check_qualifiers.py")
        files = logs(case, scratch, "10-v5-")
        outcomes = []
        for side in ("base", "after"):
            for mode in ("tests", "Boundary", "ShapeChecks", "SanityCheck"):
                target = files / f"{mode}-{side}.log"
                (files / f"10-v5-{target.name}").rename(target)
            queries = (files / f"SanityCheck-{side}.log").read_bytes().splitlines()
            for i, line in enumerate(queries, 1):
                outcomes.append(f"{side} {i} ".encode() + line.rpartition(b" => ")[2])
        summary = run(case, "compare.py", files).splitlines()
        if summary + outcomes != (files / "10-v5-sql.log").read_bytes().splitlines():
            raise ValueError("Spark SQL results differ from the saved summary")
        for script in ("compare_scalar.py", "test_compare_scalar.py"):
            run(case, script, files / "10-v5-ScalarChecks-base.log", files / "10-v5-ScalarChecks-after.log")
        for script in ("compare_growth.py", "test_compare_growth.py"):
            run(case, script, files, "--pattern", "10-v5-{mode}-{side}.log")
    elif rank == 11:
        run(case, "index/check.py")
    elif rank == 12:
        run(case, "visitor/check.py")
        files = logs(case, scratch, "12-")
        run(case, "heap/verify_samples.py", "measurements.json", matches=files / "12-verified.log")
        run(case, "model/state_model.py", matches=files / "12-state-model.log")
    elif rank == 13:
        run(case, "current/check.py")
        run(case, "restarts/check.py")
        files = logs(case, scratch, "13-timing")
        run(case, "timing.py", "counts.json", matches=files / "13-timing.log")
    elif rank == 14:
        run(case, "tail/check.py")
    elif rank == 15:
        run(case, "queue-progress/check.py")
        run(case, "-m", "unittest", "test_check")
        files = logs(case, scratch, "15-matrix-")
        names = sorted(f.name for f in files.glob("*.log"))
        raw = run(files, case / "check.py", "--matrix", "all", "--require-partition-stats", *names)
        current, saved = json.loads(raw), json.loads((case / "checked.json").read_bytes())
        for result in (current, saved):
            result["runs"].sort(key=lambda row: row["log"])
        if current != saved:
            raise ValueError("Ballista matrix differs from checked.json")
    elif rank == 17:
        run(case, "oracle/check.py")
        for version in ("", "-65536", "-262144"):
            saved = f"engine/counts{version}.csv"
            run(case, "engine/counts.py", "--saved", saved, matches=saved)
        run(case, "check.py", "measurements.json", "--pairs", 12, "--earlier", "earlier-measurements.json")
    elif rank == 18:
        run(case, "proposals/bounds.py")
    elif rank == 19:
        run(case, "model32.py")
    elif rank == 20:
        run(case, "check20.py", "measurements.json", "--previous", "guarded-measurements.json",
            "--allocation-json", "allocation-measurements.json", "--ree", "20-ree-base.log", "20-ree-after.log")
    elif rank == 21:
        files = logs(case, scratch, "21f-")
        run(case, "check_counts.py", files / "21f-ordered-cargo.log")
        run(case, "pattern_oracle.py", files / "21f-pat-base.log", files / "21f-pat-after.log")
        run(case / "sparse", "compare.py", "raw/base.log", "raw/after.log", matches="results.csv")
    elif rank == 22:
        run(case, "compare-wire.py", "base-wire.csv", "after-wire.csv", matches="wire-comparison.csv")
        run(case, "stability.py", "measurements.json", "baseline-control-measurements.json",
            "--preliminary", "preliminary-measurements.json", matches="stability.csv")
        run(case, "ir/counts.py", ".", "ir/counts.csv", matches="ir/counts.csv")
    elif rank == 24:
        run(case, "model-refresh/check.py")
        run(case, "model-refresh/check.py", "--draft")
        run(case, "warm-path/check.py")
        run(case, "combined/check.py")
    else:
        return False
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="show the individual check outputs")
    VERBOSE = parser.parse_args().verbose
    os.environ.update(PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0")
    run(ROOT, "-m", "unittest", "test_verify")
    run(ROOT, "verify.py")
    run(ROOT, "-m", "unittest", "test_pick", "test_bundle", "test_arrow_checks")
    run(ROOT, "pick.py")
    run(ROOT, "bundle.py")
    run(ROOT, "arrow_checks.py")
    run(ROOT, "arrow-current/check.py")
    run(ROOT, "arrow-current/compat/verify.py")
    run(ROOT, "upstream/check.py")
    run(ROOT, "upstream/followup.py")
    run(ROOT / "upstream", "-m", "unittest", "test_check")
    print("OK selected patches, duplicate search totals, Arrow workspace and PR comparisons", flush=True)
    print("OK 24 handoff links and stages, catalog and evidence for ranks 2–24", flush=True)
    run(ROOT.parent / "benchmarks/scripts", "-m", "unittest",
        "test_report.ReportTest.test_list_only_verification",
        "test_report.ReportTest.test_list_only_report_and_draft")
    print("OK 01 Arrow List and LargeList verification, report and draft", flush=True)
    with tempfile.TemporaryDirectory(prefix="oss-review-") as tmp:
        for item in json.loads((ROOT / "catalog.json").read_bytes()):
            folder = ROOT / item["folder"]
            if extra_checks(int(folder.name[:2]), folder, Path(tmp)):
                print(f"OK additional checks for {folder.name}", flush=True)
    print("Offline checks passed. No upstream projects were built or tested by this command.")
