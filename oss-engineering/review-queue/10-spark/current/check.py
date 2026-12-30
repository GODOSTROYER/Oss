"""Pack and verify the structured records from both Spark overlays."""

import argparse
import contextlib
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
CASE = HERE.parent
sys.path.insert(0, str(CASE))
import classpath
import compare
import compare_growth
import compare_scalar

PROFILES = ("matched", "master")
SIDES = ("after", "base")
MARKERS = {
    "Boundary": ("CHECK ", "AGG "),
    "ShapeChecks": ("VALUE ", "NODES "),
    "ScalarChecks": ("SCALAR ", "PEAK "),
    "SanityCheck": ("R ",),
    "collapse": ("ADDS ",),
}
MODES = ("tests", *tuple(MARKERS)[:-1], *compare_growth.MODES)
EXPECTED_STATUS = [
    f"{mode} {side} rc={int(mode == 'tests' and side == 'base')}"
    for mode in MODES
    for side in SIDES
]
require = compare.require


def structured(mode, text):
    if mode in compare_growth.MODES:
        return list(compare_growth.records(text))
    lines = text.splitlines()
    if mode == "tests":
        return [
            line
            for line in lines
            if line.startswith(("- ", "Total number of tests run:", "Suites:", "Tests:"))
            or re.fullmatch(r"\w+Suite:", line)
        ]
    return [s for s in lines if s.startswith(MARKERS[mode])]


def expected_files():
    yield "status.log"
    for mode in (*MODES, "collapse"):
        for side in SIDES:
            yield f"{mode}-{side}.log"


def pack(src, dest, profile):
    classpath.validate(src / "build/classpath", *classpath.pins())
    compare.compare(src, profile)
    compare_scalar.compare(
        *[(src / f"ScalarChecks-{side}.log").read_text().splitlines() for side in ("base", "after")]
    )
    for side in SIDES:
        compare_growth.read_run(src, "{mode}-{side}.log", side)
    with ZipFile(dest, "x") as out:
        for name in expected_files():
            if name == "status.log":
                text = (src / name).read_text()
            else:
                mode, side = name[:-4].split("-")
                file = src / "collapse" / f"{side}.log" if mode == "collapse" else src / name
                text = "\n".join(structured(mode, file.read_text())) + "\n"
            out.writestr(ZipInfo(name), text, compress_type=ZIP_DEFLATED)


def collapse(side):
    for depth in (4, 8, 10):
        power = 2**depth
        n = power - 1
        hits = 1 if side == "after" else n
        yield f"ADDS typed-null {depth} {n} 0 0 null"
        yield f"ADDS double-cast {depth} {n} {n} 0 {power}.0"
        yield f"ADDS int-control {depth} {hits} {hits} 0 {power}"


def verify(root, profile):
    def lines(name):
        return (root / (name + ".log")).read_text().splitlines()

    require(lines("status") == EXPECTED_STATUS, "unexpected process status")
    compare.compare(root, profile)
    names = {}
    for side in SIDES:
        tests = [s for s in lines(f"tests-{side}") if s.startswith("- ")]
        names[side] = [s.removesuffix(" *** FAILED ***") for s in tests]
        require(len(tests) == compare.SUITE_COUNTS[profile] + 1, "test count")
        require(sum("!!! IGNORED !!!" in s for s in tests) == 1, "ignored test count")
        require(lines(f"collapse-{side}") == list(collapse(side)), f"collapse {side}")
    require(names["after"] == names["base"], "different tests")
    if profile == "master":
        require(sum("SPARK-62181:" in s for s in names["base"]) == 1, "master test")
    print("Matched all test names and 18 collapse diagnostic records.")
    scalar = compare_scalar.compare(lines("ScalarChecks-base"), lines("ScalarChecks-after"))
    compare_scalar.report(scalar)
    runs = [compare_growth.read_run(root, "{mode}-{side}.log", s) for s in ("base", "after")]
    compare_growth.report(*runs)
    for script, args in [
        ("test_compare_scalar.py", [root / f"ScalarChecks-{s}.log" for s in ("base", "after")]),
        ("test_compare_growth.py", [root]),
    ]:
        print(
            subprocess.check_output(
                [sys.executable, "-B", CASE / script, *args], text=True
            ).rstrip()
        )


def check(archive, profile):
    with tempfile.TemporaryDirectory() as tmp, ZipFile(archive) as saved:
        require(saved.namelist() == list(expected_files()), "missing or unexpected files")
        root = Path(tmp)
        for name in expected_files():
            (root / name).write_bytes(saved.read(name))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            verify(root, profile)
        return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, help="replay directory with collapse/ subdirectory")
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--out", type=Path, help="new output directory for --capture")
    args = parser.parse_args()
    if bool(args.capture) != bool(args.out) or (args.capture and not args.profile):
        parser.error("use --capture, --out and --profile together")
    target = args.out or HERE
    if args.capture:
        target.mkdir()
        pack(args.capture, target / (args.profile + ".zip"), args.profile)
    for profile in [args.profile] if args.profile else PROFILES:
        results = check(target / f"{profile}.zip", profile)
        summary = target / f"{profile}.log"
        if args.capture:
            summary.write_text(results)
        require(summary.read_text() == results, f"summary changed for {profile}")
        print(f"{profile}: {results.splitlines()[0]}")
