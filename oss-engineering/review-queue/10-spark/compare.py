"""Validate the baseline and candidate logs produced by the Spark replay."""

import argparse
import re
from itertools import product
from pathlib import Path

REGRESSIONS = {
    "collapse repeated reads of a foldable column without exponential growth",
    "nested NULLIF stays small when its projects collapse",
    "nested BETWEEN stays small in a branch or a command",
}
CONTROLS = {
    "preserve propagation of repeated nulls before ANSI division",
    "early folding preserves null checks around repeated producers",
    "repeated reads preserve metadata inherited from a foldable field",
    "folding a repeated definition defers errors to the selected branch",
    "inlining an impure foldable preserves per-copy evaluation",
}
SANITY = [
    "[1]",
    "[null,null,true]",
    "[z]",
    "[1],[1],[1],[1],[1]",
    "[null],[null]",
    "ERR [DIVIDE_BY_ZERO",
    "ERR [DIVIDE_BY_ZERO",
    "ERR [DIVIDE_BY_ZERO",
    "[false]",
    "[5]",
    "[null,4]",
    "[0,7],[1,null],[2,null]",
    "[true]",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(lines, prefix):
    return [line for line in lines if line.startswith(prefix + " ")]


def keyed(lines, prefix, axes):
    expected = set(product(*axes))
    actual = {}
    for line in rows(lines, prefix):
        parts = line.split(" ", len(axes) + 1)
        key = tuple(parts[1:-1])
        require(key in expected and parts[-1].strip(), f"Unexpected {line}")
        require(key not in actual, f"Duplicate {prefix} {key}")
        actual[key] = parts[-1]
    require(actual.keys() == expected, f"Missing {prefix} {expected - actual.keys()}")
    return actual


# Expected result strings follow the pinned SQL expressions in Boundary and
# ShapeChecks. Compare the full exception class and the reported error code.
DIVIDE = "ERR org.apache.spark.SparkArithmeticException [DIVIDE_BY_ZERO]"
OVERFLOW = "ERR org.apache.spark.SparkArithmeticException [ARITHMETIC_OVERFLOW]"
INVALID = "ERR org.apache.spark.SparkNumberFormatException [CAST_INVALID_INPUT]"
NULL_PAIR = "[null,null],[null,null]"
SUITES = {
    "CollapseProject",
    "RewriteWithExpression",
    "ConstantFolding",
    "FoldablePropagation",
    "Optimizer",
    "PushFoldableIntoBranches",
    "SimplifyConditional",
    "ColumnPruning",
    "FilterPushdown",
    "AggregateOptimize",
    "ConvertToLocalRelation",
    "ConditionalExpression",
    "NullExpressions",
}


def expected_boundary(ansi, operand, consumer):
    # With ANSI disabled, the invalid cast and division produce nulls.
    if ansi == "true":
        if consumer == "0" and operand not in {"1", "2"}:
            return DIVIDE
        if consumer == "1" and operand == "4":
            return DIVIDE
        if operand in {"5", "6"} and consumer != "2":
            return DIVIDE if operand == "5" else INVALID
    if operand == "4":
        non_null = "[null,1],[null,1]"
        return [non_null, non_null, "[1],[1]", "[1],[2]", "[1],[1]", "[1,2],[1,2]"][
            int(consumer)
        ]
    return [NULL_PAIR, NULL_PAIR, "[1],[1]", "[1],[null]", "[9],[9]", NULL_PAIR][
        int(consumer)
    ]


def expected_shape(ansi, query):
    i = int(query)
    if i < 12:
        return OVERFLOW if ansi == "true" and i not in {1, 9} else "[false,true]"
    if i == 13:
        return "[ArraySeq(1),ArraySeq(2)]"
    if 14 <= i <= 17:
        return DIVIDE if ansi == "true" and i < 17 else "[null,null]"
    return OVERFLOW if ansi == "true" and i == 19 else "[false,1]"


SUITE_COUNTS = {"original": 388, "matched": 398, "master": 399}


def check_suites(lines, side, profile="original"):
    total = SUITE_COUNTS[profile]
    found = [line[:-6] for line in lines if re.fullmatch(r"\w+Suite:", line)]
    require(sorted(found) == sorted(SUITES), f"Unexpected {side} suites: {found}")
    failures = REGRESSIONS if side == "base" else set()
    count = len(failures)
    for start, expected in (
        ("Total number of tests run:", f"Total number of tests run: {total}"),
        ("Suites:", "Suites: completed 13, aborted 0"),
        (
            "Tests:",
            f"Tests: succeeded {total - count}, failed {count}, canceled 0, ignored 1, pending 0",
        ),
    ):
        require(rows(lines, start) == [expected], f"{side} expected {expected}")
    expected_names = sorted(
        f"- SPARK-62350: {name}" + (" *** FAILED ***" if name in failures else "")
        for name in REGRESSIONS | CONTROLS
    )
    require(
        sorted(rows(lines, "- SPARK-62350:")) == expected_names,
        f"Unexpected {side} regression test results",
    )
    require(
        sum(line.endswith("*** FAILED ***") for line in lines) == count,
        f"Unexpected {side} failures",
    )


def read_run(directory, side, profile="original"):
    def read(mode):
        path = directory / f"{mode}-{side}.log"
        return path.read_text(encoding="utf-8").splitlines()

    check_suites(read("tests"), side, profile)
    ansi = ("true", "false")
    check = read("Boundary")
    results = keyed(check, "CHECK", [ansi, list("0123456"), list("012345")])
    for key, actual in results.items():
        require(
            actual == expected_boundary(*key),
            f"Unexpected {side} CHECK {key}: {actual}",
        )
    aggregate = rows(check, "AGG")
    require(
        len(aggregate) == 1 and re.fullmatch(r"AGG [1-9][0-9]*", aggregate[0]),
        f"Invalid {side} aggregate",
    )
    sanity = rows(read("SanityCheck"), "R")
    require(
        [s.rpartition(" => ")[-1] for s in sanity] == SANITY,
        f"Unexpected {side} SanityCheck results",
    )
    shapes = read("ShapeChecks")
    values = keyed(shapes, "VALUE", [ansi, [str(i) for i in range(20)]])
    nodes = keyed(
        shapes, "NODES", [("project", "branch"), ("1", "100"), ("4", "8", "10")]
    )
    for key, actual in values.items():
        require(
            actual == expected_shape(*key), f"Unexpected {side} VALUE {key}: {actual}"
        )
    for key, value in nodes.items():
        require(re.fullmatch(r"[1-9][0-9]*", value), f"Bad node count {key}")
    return (
        results,
        sanity,
        values,
        {k: int(v) for k, v in nodes.items()},
        int(aggregate[0].split()[1]),
    )


def compare(directory, profile="original"):
    a, b, c, before, old_peak = read_run(directory, "base", profile)
    d, e, f, after, new_peak = read_run(directory, "after", profile)
    for title, old, new in (("CHECK", a, d), ("VALUE", c, f)):
        mismatch = [k for k in old if old[k] != new[k]]
        require(not mismatch, f"Changed {title} result or exception at {mismatch}")
    require(b == e, "SanityCheck query or outcome changed")
    for key, old in before.items():
        require(after[key] < old, f"Expected fewer nodes at {key}")
    print(f"13 suites, {SUITE_COUNTS[profile]} candidate tests passed. Three expected baseline failures.")
    print("Matched 84 boundary outcomes, 13 sanity and 40 shape outcomes.")
    print("All 12 nested NULLIF plans used fewer nodes.")
    print(f"Aggregate peak nodes (diagnostic): {old_peak} -> {new_peak}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--profile", choices=SUITE_COUNTS, default="original")
    args = parser.parse_args()
    try:
        compare(args.directory, args.profile)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
