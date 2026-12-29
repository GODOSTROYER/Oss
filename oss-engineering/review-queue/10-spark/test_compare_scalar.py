"""Exercise the comparator against real ScalarChecks baseline and candidate logs."""

import argparse
from pathlib import Path

from compare_scalar import compare


def expect_failure(pair, message):
    try:
        compare(*pair)
    except ValueError as error:
        if message not in str(error):
            raise AssertionError(f"Expected {message!r}, got {error}") from error
    else:
        raise AssertionError(f"Comparator accepted a mutation requiring {message!r}")


def exercise(base, after):
    pair = (base, after)
    peaks = compare(*pair)
    if len(peaks) != 20 or compare(reversed(base), reversed(after)) != peaks:
        raise AssertionError("Expected 20 peaks independent of record order")

    rejected = 0
    for side, lines in enumerate(pair):

        def mutated(replacement, side=side):
            return (base, replacement) if side else (replacement, after)

        records = 0
        for i, line in enumerate(lines):
            if not line.startswith(("SCALAR ", "PEAK ")):
                continue
            records += 1
            tag = line.split(" ", 1)[0]
            expect_failure(mutated(lines[:i] + lines[i + 1 :]), f"missing {tag}")
            expect_failure(mutated(lines + [line]), f"duplicate {tag}")
            key = line.split(" ERR ")[0] if " ERR " in line else line.rsplit(" ", 1)[0]
            value = "0" if tag == "PEAK" else "[unexpected]"
            changed = lines[:i] + [f"{key} {value}"] + lines[i + 1 :]
            expect_failure(mutated(changed), key)
            rejected += 3
        if records != 68:
            raise AssertionError(f"Expected 68 records, found {records}")

    for extra, message in (
        ("PEAK project bigint 16 10", "unexpected PEAK"),
        ("SCALAR true unknown [0]", "unexpected SCALAR"),
        ("PEAK true if-null 1", "unexpected PEAK"),
        ("SCALAR", "malformed"),
        ("  PEAK branch bigint 4 19", "malformed"),
    ):
        expect_failure((base, after + [extra]), message)
        rejected += 1

    # Matching wrong results and changed exceptions must also be rejected.
    for old, new in (
        ("SCALAR false branch [42,1]", "SCALAR false branch [41,1]"),
        ("[ARITHMETIC_OVERFLOW]", "[DIVIDE_BY_ZERO]"),
        ("org.apache.spark.SparkArithmeticException", "java.lang.ArithmeticException"),
    ):
        changed = tuple([line.replace(old, new) for line in lines] for lines in pair)
        expect_failure(changed, "SCALAR")
        rejected += 1

    label = "PEAK project bigint 4"
    for value in ("-1", "1.5", "ERR failure", "0", "NaN", "1 extra"):
        changed = [
            f"{label} {value}" if s.startswith(label + " ") else s for s in after
        ]
        expect_failure((base, changed), "positive integer")
        rejected += 1

    # Any positive count, including one higher than the baseline, is descriptive.
    changed = [f"{label} 99999999" if s.startswith(label + " ") else s for s in after]
    if compare(base, changed)["project bigint 4"][1] != 99999999:
        raise AssertionError("Changed positive peak was lost")
    print(
        f"Rejected {rejected} invalid mutations. Accepted reordered logs and larger peaks."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    exercise(
        args.base.read_text(encoding="utf-8").splitlines(),
        args.after.read_text(encoding="utf-8").splitlines(),
    )
