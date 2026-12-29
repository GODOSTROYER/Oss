"""Check ScalarChecks logs from a replay directory or two explicit log paths."""

import argparse
import re
from pathlib import Path

# Each pair is the ANSI-on and ANSI-off result for a named ScalarChecks query.
# Some decisions about null propagation and overflow are specific to the pinned
# Spark optimizer. These are compatibility checks, not general SQL semantics.
OVERFLOW = "ERR org.apache.spark.SparkArithmeticException [ARITHMETIC_OVERFLOW]"
NULLS = "[null,null]"
BOUNDARIES = {
    "if-null": (OVERFLOW, NULLS),
    "if-add-null": (OVERFLOW, NULLS),
    "if-hidden": (NULLS, NULLS),
    "if-null-left": ("[3,2]", "[3,2]"),
    "if-null-right": ("[3,2]", "[3,2]"),
    "if-and": ("[false,1]", "[false,1]"),
    "case-null": (OVERFLOW, NULLS),
    "and-null": (OVERFLOW, NULLS),
    "and-false": ("[false,false]", "[false,false]"),
    "and-skip": (OVERFLOW, "[false,false]"),
    "or-true": (OVERFLOW, "[false,true]"),
    "if-true": (OVERFLOW, "[false,true]"),
    "if-guard": ("[42,null]", "[42,null]"),
    "branch": ("[42,1]", "[42,1]"),
}

# NULLIF compares 1 with integers starting at 100. BETWEEN over NULL stays NULL.
# The branch condition is true for the only input row (id = 0).
SHAPES = {
    f"{kind} {name} {depth}": "[null]" if name.startswith("between-") else "[1]"
    for kind in ("project", "branch")
    for name in ("bigint", "mixed", "cast", "between-null", "between-if")
    for depth in (4, 8)
}
EXPECTED = {
    f"{ansi} {name}": value
    for name, pair in BOUNDARIES.items()
    for ansi, value in zip(("true", "false"), pair)
}
EXPECTED.update(SHAPES)
RECORD = re.compile(
    r"(SCALAR|PEAK) ((?:true|false) [a-z-]+|(?:project|branch) [a-z-]+ [0-9]+) (.+)"
)


def parse(lines, source):
    scalars, peaks = {}, {}
    for number, line in enumerate(lines, 1):
        if not re.match(r"\s*(SCALAR|PEAK)\b", line):
            continue  # Spark startup and logging
        location = f"{source}:{number}"
        match = RECORD.fullmatch(line)
        if not match:
            raise ValueError(f"{location} malformed record {line!r}")
        tag, key, value = match.groups()
        records, expected = (peaks, SHAPES) if tag == "PEAK" else (scalars, EXPECTED)
        if key not in expected:
            raise ValueError(f"{location} unexpected {tag} {key}")
        if key in records:
            raise ValueError(f"{location} duplicate {tag} {key}")
        if tag == "PEAK":
            if not re.fullmatch(r"[1-9][0-9]*", value):
                raise ValueError(
                    f"{location} expected a positive integer for PEAK {key}, got {value!r}"
                )
            value = int(value)
        records[key] = value
    for tag, expected, records in (
        ("SCALAR", EXPECTED, scalars),
        ("PEAK", SHAPES, peaks),
    ):
        missing = sorted(expected.keys() - records.keys())
        if missing:
            raise ValueError(f"{source} missing {tag} {', '.join(missing)}")
    return scalars, peaks


def compare(base_lines, after_lines):
    base, before = parse(base_lines, "base")
    after, candidate = parse(after_lines, "after")
    changes = [
        f"SCALAR {key} expected {value!r}, base {base[key]!r}, after {after[key]!r}"
        for key, value in EXPECTED.items()
        if not base[key] == after[key] == value
    ]
    if changes:
        raise ValueError("\n".join(changes))
    return {key: (before[key], candidate[key]) for key in SHAPES}


def report(peaks):
    lower = sum(a > b for a, b in peaks.values())
    higher = sum(a < b for a, b in peaks.values())
    equal = len(peaks) - lower - higher
    print(
        f"Matched {len(EXPECTED)} expected SCALAR results per side "
        f"({2 * len(BOUNDARIES)} boundary, {len(SHAPES)} shape)."
    )
    print(
        f"PEAK counts per side {len(peaks)}. {lower} lower, {equal} unchanged, {higher} higher."
    )
    print("PEAK counts are descriptive. No growth or timing thresholds are enforced.")
    print("kind shape depth base after")
    for key, (before, after) in peaks.items():
        print(key, before, after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="replay directory or baseline log")
    parser.add_argument(
        "after", type=Path, nargs="?", help="candidate log for explicit paths"
    )
    args = parser.parse_args()
    base, after = args.base, args.after
    if after is None:
        base, after = base / "ScalarChecks-base.log", base / "ScalarChecks-after.log"
    try:
        counts = compare(
            base.read_text(encoding="utf-8").splitlines(),
            after.read_text(encoding="utf-8").splitlines(),
        )
        report(counts)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
