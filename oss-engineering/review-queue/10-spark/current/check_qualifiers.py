"""Check the mixed-qualifier trace and combined ScalaTest results offline."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from native import expected, require

HERE = Path(__file__).resolve().parent


def check_results(records):
    with records.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    target = [["variant", "qualifier", "depth", "adds", "value"]]
    for variant in ("base", "base-59655", "after", "after-59655"):
        for depth in (4, 8, 10):
            for mode in ("same", "mixed"):
                folded = variant == "after-59655" or (variant == "after" and mode == "same")
                value = 1 << depth
                count = 1 if folded else value - 1
                target.append([variant, mode, str(depth), str(count), str(value)])
    require(rows == target, "Unexpected qualifier trace")


def check_suites(log):
    lines = log.read_text(encoding="utf-8").splitlines()
    actual = []
    suite = None
    for line in lines:
        if re.fullmatch(r"\w+Suite:", line):
            suite = line[:-1]
        elif line.startswith("- "):
            require(suite, "Missing suite header")
            test = line[2:].removesuffix(" !!! IGNORED !!!")
            status = "ignored" if line.endswith(" !!! IGNORED !!!") else "passed"
            actual.append((suite, test, status))
    require(Counter(expected()) == Counter(actual), "Unexpected suite, test name or result")
    require(lines[-3:] == [
        "Suites: completed 13, aborted 0",
        "Tests: succeeded 399, failed 0, canceled 0, ignored 1, pending 0",
        "All tests passed.",
    ], "Unexpected ScalaTest summary")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE / "qualifiers.csv")
    parser.add_argument("--log", type=Path, default=HERE / "qualifier-tests.log")
    args = parser.parse_args()
    check_results(args.results)
    check_suites(args.log)
    print("Matched 24 plans and 400 named ScalaTest outcomes.")


if __name__ == "__main__":
    main()
