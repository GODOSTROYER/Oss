"""Reconcile the two socket reader pairs with a model of line boundaries."""

import argparse
import csv
import io
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = {"short20k": (20000, 200), "line1MiB": (1, 1 << 20), "line8MiB": (1, 8 << 20)}
REGRESSION = "test_many_complete_lines_do_not_copy_each_remaining_suffix"


def require(value, message):
    if not value:
        raise ValueError(message)


def counts(records, width, skip_prefix, copy_once):
    """Each record ends in one newline. The probe uses 4096-byte reads."""
    end = records * width
    searched = 0
    sliced = end * 2  # Received bytes and copies passed to the consumer
    for start in range(0, end, 4096):
        stop = min(start + 4096, end)
        searched += stop - start
        if not skip_prefix:
            searched += start % width
        completed = stop // width - start // width
        if completed:
            sliced += stop % width
            if not copy_once:
                sliced += (completed - 1) * (stop % width)
                sliced += width * completed * (completed - 1) // 2
    return searched, sliced


def report():
    text = io.StringIO()
    out = csv.writer(text, lineterminator="\n")
    out.writerow(["checkout", "version", "case", "searched", "sliced"])
    for side in ("main", "pr"):
        for build in ("base", "source"):
            for name, size in CASES.items():
                out.writerow([side, build, name, *counts(*size, side == "pr", build == "source")])
    return text.getvalue()


def tests(path, count):
    results = {}
    for phase in ("red", "green"):
        text = (path / (phase + ".log")).read_text()
        entries = re.findall(r"^(.+?::.+?) (PASSED|FAILED) +\[", text, re.MULTILINE)
        results[phase] = dict(entries)
        require(len(entries) == len(results[phase]) == count, f"incomplete test run {path} {phase}")
        failed = [case.rsplit("::", 1)[-1] for case, result in entries if result == "FAILED"]
        require(failed == ([REGRESSION] if phase == "red" else []), f"unexpected failures {failed}")
        if phase == "red":
            require("assert 68832 <= 708" in text, "wrong failure")
        require(sum("test_reader_sockets.py::" in test for test in results[phase]) == 3, "sockets")
    require(results["red"].keys() == results["green"].keys(), "changed test selection")
    return set(results["green"])


def collect(folder):
    main = tests(folder / "main", 22)
    pull = tests(folder / "pr", 23)
    require(main < pull, "expected an extra test on the PR")
    require(
        (pull - main).pop().endswith("test_long_line_split_over_many_reads_is_not_rescanned"),
        "PR scan test missing",
    )
    rows = []
    for side in ("main", "pr"):
        for build in ("base", "source"):
            log = (folder / side / f"{build}-spans.log").read_text()
            raw = re.findall(r"^(\w+)-(find|slice)-bytes (\d+)$", log, re.MULTILINE)
            require(len(raw) == 6, f"missing or repeated measurement {side} {build}")
            values = {(k, op): int(v) for k, op, v in raw}
            for name, size in CASES.items():
                got = values[name, "find"], values[name, "slice"]
                require(got == counts(*size, side == "pr", build == "source"), (side, build, name))
                rows.append([side, build, name, *got])
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    expected = report()
    if args.collect:
        records = collect(args.collect)
        check = io.StringIO()
        output = csv.writer(check, lineterminator="\n")
        output.writerow(["checkout", "version", "case", "searched", "sliced"])
        output.writerows(records)
        require(expected == check.getvalue(), "measured counts differ from model")
        (args.collect / "counts.csv").write_text(check.getvalue())
    else:
        require((HERE / "counts.csv").read_text() == expected, "recorded counts differ from model")
    print("Verified scan and slice byte counts for 12 socket reader cases.")
