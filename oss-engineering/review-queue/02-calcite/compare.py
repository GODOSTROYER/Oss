"""Check the JUnit control, reported planner costs, rule attempts and memo counts."""

import math
import re
import sys
from pathlib import Path

REGRESSIONS = {"enforceSortFromUnorderedSubset", "matchOnlySortsWithLimits"}
QUERIES = {
    "sorted2",
    "sorted2key",
    "sorted2keySwap",
    "sorted3",
    "mix3order",
    "mix2key3",
    "aggOrder",
    "left3",
    "orderKeysMixed",
    "limitOrder",
    "star4",
    "corrNotIn",
    "union",
}
MEMO_FIELDS = {
    "sets",
    "subsets",
    "delivered",
    "required",
    "rels",
    "enforcers",
    "sortsFromSortedInput",
    "distinctSortTargets",
    "parentLinks",
    "maxSubsetsPerSet",
}
JOIN_RULES = {
    "JoinAssociateRule",
    "JoinCommuteRule",
    "EnumerableMergeJoinRule(in:NONE,out:ENUMERABLE)",
}


def check_tests(path, expected_failures):
    text = path.read_text(encoding="utf-8")
    failed = len(expected_failures)
    methods = REGRESSIONS | {
        "enumerableLimitOnEmptySort",
        "enforceSortKeepsPrefix",
        "enforceSortKeepsMultipleCollations",
    }
    total = len(methods)
    expected = {
        "found": total,
        "started": total,
        "aborted": 0,
        "skipped": 0,
        "successful": total - failed,
        "failed": failed,
    }
    summary = re.findall(r"^\[ *(\d+) tests (\w+) *\]$", text, re.MULTILINE)
    if len(summary) != len(expected) or {k: int(n) for n, k in summary} != expected:
        raise ValueError(f"Unexpected JUnit totals in {path}")
    listed = re.findall(r"^[^\w\n]*(\w+)\(\)(?: |$)", text, re.MULTILINE)
    if sorted(listed) != sorted(methods):
        raise ValueError(f"Unexpected JUnit methods in {path}: {listed}")
    failures = re.findall(
        r"^  JUnit Jupiter:EnumerableLimitRuleTest:(\w+)\(\)$", text, re.MULTILINE
    )
    sources = re.findall(r"methodName = '(\w+)'", text)
    if (
        sorted(failures) != sorted(expected_failures)
        or sorted(sources) != sorted(failures)
        or text.count("=> java.lang.AssertionError:") != failed
    ):
        raise ValueError(f"Unexpected JUnit failures in {path}: {failures}")


def costs(path, *values):
    numbers = tuple(float(value) for value in values)
    if any(not math.isfinite(n) or n < 0 for n in numbers):
        raise ValueError(f"Invalid cost in {path}: {values}")
    # Compare the exact printed values without rounding them a second time.
    return values


def signature(path):
    queries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if " FAIL " in line:
            raise ValueError(line)
        if " cost=" not in line:
            continue
        result = re.fullmatch(
            r"(\w+) +cost=(\S+) cpu=(\S+) sets=(\d+) subsets=(\d+) rels=(\d+) enforcers=(\d+) *",
            line,
        )
        if not result:
            raise ValueError(f"Malformed query in {path}: {line}")
        name, rows, cpu, sets, subsets, rels, enforcers = result.groups()
        if name in queries or min(map(int, (sets, subsets, rels, enforcers))) == 0:
            raise ValueError(f"Duplicate query or missing memo data in {path}: {name}")
        queries[name] = (*costs(path, rows, cpu), int(sets))
    if queries.keys() != QUERIES:
        raise ValueError(
            f"Unexpected query matrix in {path}: {queries.keys() ^ QUERIES}"
        )
    return queries


def counts(path, fields):
    result = {}
    for item in fields:
        name, _, value = item.rpartition("=")
        if not name or not value.isdecimal() or name in result:
            raise ValueError(f"Invalid or duplicate count in {path}: {item}")
        result[name] = int(value)
    return result


def chain(path):
    text = path.read_text(encoding="utf-8")
    if " FAIL " in text:
        raise ValueError(f"Planning failed in {path}")

    def record(prefix, pattern):
        lines = [line for line in text.splitlines() if line.startswith(prefix)]
        match = len(lines) == 1 and re.fullmatch(pattern, lines[0][len(prefix) :])
        if not match:
            raise ValueError(f"Expected one valid {prefix.strip()} record in {path}")
        return match.groups()

    (header,) = record(
        "tables=",
        r"4 noMergeJoin=false commute=true topdown=true round=0 ms=\d+ cost=(\S+) ok",
    )
    cost = costs(path, *record("  COST ", r"\{(\S+) rows, (\S+) cpu, (\S+) io\}"))
    # JoinChainStats rounds the header to six significant digits.
    if not math.isclose(float(header), float(cost[0]), rel_tol=5e-6):
        raise ValueError(f"Inconsistent reported cost in {path}")
    (memo,) = record("  MEMO ", r"(.+)")
    stats = counts(path, memo.replace("(", "").replace(")", "").split())
    if stats.keys() != MEMO_FIELDS or any(
        stats[k] == 0 for k in MEMO_FIELDS - {"sortsFromSortedInput"}
    ):
        raise ValueError(f"Incomplete memo in {path}")
    if not stats["sortsFromSortedInput"] <= stats["enforcers"] <= stats["rels"]:
        raise ValueError(f"Inconsistent memo totals in {path}")

    total, rules = record("  FIRED ", r"total=(\d+) \{(.+)\}")
    # A rule name can contain commas. Map entries are separated by comma-space.
    attempts = counts(path, rules.split(", "))
    if sum(attempts.values()) != int(total) or any(
        not attempts.get(rule) for rule in JOIN_RULES
    ):
        raise ValueError(f"Incomplete rule attempts in {path}")
    return cost, stats, attempts


def main(before, after):
    check_tests(before / "tests.log", REGRESSIONS)
    check_tests(after / "tests.log", set())
    if signature(before / "matrix.log") != signature(after / "matrix.log"):
        raise ValueError("Query cost or logical set count changed")
    cost, old, old_rules = chain(before / "chain.log")
    new_cost, new, new_rules = chain(after / "chain.log")
    if cost != new_cost or old["sets"] != new["sets"]:
        raise ValueError("The join cost or logical set count changed")
    old_limit = old_rules.pop("EnumerableLimitRule", 0)
    new_limit = new_rules.pop("EnumerableLimitRule", 0)
    if not old_limit or new_limit or old_rules != new_rules:
        raise ValueError("Expected only EnumerableLimitRule attempts to disappear")
    # The narrower change deliberately keeps sorts that extend a prefix.
    if not 0 < new["sortsFromSortedInput"] < old["sortsFromSortedInput"]:
        raise ValueError(
            "Expected fewer sorts over ordered inputs, including retained prefixes"
        )
    if old["rels"] <= new["rels"] or old["enforcers"] <= new["enforcers"]:
        raise ValueError("Expected fewer expressions and enforcers")
    print(
        "JUnit matched the two expected baseline failures and all five patched tests passed."
    )
    print("EnumerableLimitRule attempts", old_limit, new_limit)
    for metric in (
        "sets",
        "rels",
        "subsets",
        "enforcers",
        "sortsFromSortedInput",
        "parentLinks",
    ):
        print(metric, old[metric], new[metric])
    print(
        "All 13 comparison queries and the four-table join kept their reported costs."
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 compare.py BASE_LOG_DIR AFTER_LOG_DIR")
    try:
        main(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
