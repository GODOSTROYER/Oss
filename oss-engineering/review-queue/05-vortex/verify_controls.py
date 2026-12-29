"""Check Vortex libtest logs from the rejected prototype and optionally the revision."""
import argparse
import re
from collections import Counter
from pathlib import Path

ZIG = "compute::tests::expanding_take_skips_unreferenced_dictionary_codes"
PREFIX = "alp::compute::take::test::expanding_take_preserves_patch_validity::"
ALP = {
    f"{PREFIX}case_{case}::chunked_{flag}":
    "FAILED" if case != "3_all_valid" and flag == "1_true" else "ok"
    for case in ("1_null_patch", "2_null_encoded", "3_all_valid")
    for flag in ("1_true", "2_false")
}


def require(condition, detail):
    if not condition:
        raise SystemExit(f"FAIL: {detail}")


def check(path, expected, revised=False):
    log = re.sub(r"\x1b\[[0-9;]*m", "", path.read_text(encoding="utf-8"))
    require(not re.search(r"^error(?:\[E\d+\]|: could not compile|: failed to run)", log, re.M),
            f"{path}: build failure")
    rows = re.findall(r"^test (.+?) \.\.\. *(ok|FAILED|ignored|)(?=$|,)", log, re.M)
    starts = re.findall(r"^running (\d+) tests?$", log, re.M)
    reports = re.findall(
        r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured;",
        log, re.M)
    require(starts and len(starts) == len(reports), f"{path}: missing suite or summary")
    counts = Counter()
    for start, (status, passed, failed, ignored, measured) in zip(starts, reports):
        require(int(start) == int(passed) + int(failed) + int(ignored) and measured == "0"
                and status == ("FAILED" if int(failed) else "ok"), f"{path}: inconsistent suite")
        counts.update(ok=int(passed), FAILED=int(failed), ignored=int(ignored))
    # Serial --nocapture can print the panic between the test name and FAILED.
    rows = [(name, outcome or "FAILED") for name, outcome in rows]
    require(Counter(outcome for _, outcome in rows) == +counts, f"{path}: row count mismatch")
    if revised:
        require(len(starts) == 4 and not counts["FAILED"], f"{path}: expected four green suites")
        rows = [(name, outcome) for name, outcome in rows if name in expected]
    require(Counter(rows) == Counter(expected.items()), f"{path}: wrong cases or outcomes: {rows}")
    if revised:
        return

    failures = [name for name, status in expected.items() if status == "FAILED"]
    require(sum(r[0] == "FAILED" for r in reports) == 1, f"{path}: wrong failed suite count")
    listing = re.findall(r"^failures:\n((?:    \S+\n)+)", log, re.M)
    require(len(listing) == 1 and Counter(listing[0].split()) == Counter(failures),
            f"{path}: wrong failure list")
    parts = re.split(r"thread '([^']+)'(?: \(\d+\))? panicked at ", log)
    require(Counter(parts[1::2]) == Counter(failures), f"{path}: wrong panicking tests")
    for name, body in zip(parts[1::2], parts[2::2]):
        if name == ZIG:
            require(re.search(r"\btake index 9 out of bounds for length 1\b", body),
                    f"{path}: missing dictionary bounds error")
        else:
            indices = re.findall(r"^  (left|executed) != right at indices: (.+)$", body, re.M)
            require("assertion failed: arrays do not match:" in body
                    and indices == [("left", "0,2"), ("executed", "0,2")],
                    f"{path}: wrong array mismatch in {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zigzag", type=Path)
    parser.add_argument("alp", type=Path)
    parser.add_argument("--exits", nargs=2, type=int, metavar=("ZIGZAG_RC", "ALP_RC"))
    parser.add_argument("--revised", type=Path, help="full four-crate candidate log")
    args = parser.parse_args()
    if args.exits is not None:
        require(args.exits == [101, 101], f"unexpected exit codes {args.exits}")
    check(args.zigzag, {ZIG: "FAILED"})
    check(args.alp, ALP)
    if args.revised:
        check(args.revised, dict.fromkeys([ZIG, *ALP], "ok"), revised=True)
        print("PASS: all seven witnesses passed in four successful revised suites")
    print("PASS: prototype ZigZag bounds error, two chunked ALP mismatches, four ALP passes")
    print("Exit codes verified" if args.exits is not None else "Exit codes not supplied")


if __name__ == "__main__":
    main()
