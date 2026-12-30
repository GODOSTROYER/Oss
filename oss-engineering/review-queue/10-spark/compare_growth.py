"""Validate paired Spark diagnostic logs and report expression counts without speed gates."""

import argparse
import re
from itertools import pairwise
from pathlib import Path

MODES = ("GrowthTrace", "OtherSites", "FailingDefs")
DEPTHS = (4, 6, 8, 10, 12)
COUNT = r"([1-9][0-9]*)"
LOG = re.compile(r"\d{2}/\d{2}/\d{2} \d{2}:\d{2}:\d{2} (?:INFO|WARN|DEBUG|TRACE) ")
CASE = "stacked CASE(4 refs), const"
COLUMN = "DELETE condition, column operand"
FAILING = "failing definition in CASE branch"
SEPARATORS = (
    "TABLESAMPLE between levels",
    "rand() filter between levels",
    "window between levels",
    "GROUP BY between levels",
)

# Pin the depth-8 trace structure for this Spark replay, never the measurements.
# GrowthTrace emits only rules that changed the node count.
REWRITE = [f"RewriteWithExpression#{i}" for i in range(8)]
COLLAPSE = ["CollapseProject#0", "ConstantFolding#0"]
TRACE = {
    "nullif/literal": REWRITE + COLLAPSE,
    "between/literal": ["Optimizer$FinishAnalysis#0"] + REWRITE + COLLAPSE,
    "nullif/literal in CASE branch": [REWRITE[0], "ConstantFolding#0"],
    "nullif/column": [REWRITE[-1], "ColumnPruning#0", "ConstantFolding#0"],
    "stacked IF subqueries, const": [
        "CollapseProject#0",
        "NullPropagation#0",
        "ConstantFolding#0",
    ],
    "stacked IF + LIMIT, const": [
        "RemoveNoopOperators#0",
        "EliminateLimits#0",
        "NullPropagation#0",
        *[
            rule
            for i in range(8)
            for rule in (f"ConstantFolding#{i}", f"ColumnPruning#{i + 1}")
        ],
        "EliminateSorts#0",
    ],
    CASE: COLLAPSE,
}
BATCH = {
    "Optimizer$FinishAnalysis": "Finish Analysis",
    "RewriteWithExpression": "Rewrite With expression",
    "RemoveNoopOperators": "Union",
    "EliminateSorts": "Eliminate Sorts",
}


def records(text):
    # Each measurement is printed with println. A cut through the final integer
    # could otherwise look like a valid but smaller count.
    if not text.endswith("\n"):
        raise ValueError("truncated or empty log")
    for i, line in enumerate(text.splitlines()):
        if i == 0 and re.fullmatch(
            r"Picked up JAVA_TOOL_OPTIONS: -XX:TieredStopAtLevel=1"
            r"(?: -Djava\.io\.tmpdir=/\S+)?",
            line,
        ):
            continue
        if LOG.match(line) or line.startswith("Using Spark's default log4j profile:"):
            continue
        if line.strip():
            yield " ".join(line.split())


def take(lines, label, suffix=""):
    line = next(lines, None)
    if line is None:
        raise ValueError(f"missing {label}")
    match = re.fullmatch(re.escape(label) + suffix, line)
    if not match:
        raise ValueError(f"expected {label}, got {line!r}")
    return match.groups()


def trace(lines):
    (version,) = take(lines, "spark ", r"(\S+ revision [0-9a-f]{40})")
    transitions = {}
    for name, rules in TRACE.items():
        take(
            lines,
            f"== per-rule node growth, {name}, depth 8 (rule#iteration: before -> after)",
        )
        steps = {}
        last = None
        for rule in rules:
            batch = BATCH.get(
                rule.split("#")[0], "Operator Optimization before Inferring Filters"
            )
            start, end = map(
                int, take(lines, f"{batch} {rule} ", COUNT + " -> " + COUNT)
            )
            if (last is not None and start != last) or start == end:
                raise ValueError(f"inconsistent transition in {name} at {rule}")
            steps[rule] = (start, end)
            last = end
        transitions[name] = steps
    take(lines, "== peak expression nodes over the whole optimizer run, by depth")
    take(lines, "shape 4 6 8 10 12")
    peaks = {}
    for name, steps in transitions.items():
        # The four-reference CASE intentionally omits the two largest depths.
        suffix = (
            " ".join([COUNT] * 3) + " - -" if name == CASE else " ".join([COUNT] * 5)
        )
        row = tuple(map(int, take(lines, name + " ", suffix)))
        if row[2] != max(max(pair) for pair in steps.values()):
            raise ValueError(f"depth-8 peak disagrees with trace for {name}")
        peaks[name] = row
    return version, transitions, peaks


def other_sites(lines):
    rows = {}
    for name in SEPARATORS:
        fields = take(
            lines,
            f"P {name} peak nodes d4,6,8,10 = ",
            ", ".join([COUNT] * 4)
            + r" biggest step at d8: [\w$]+#[0-9]+: "
            + COUNT
            + " -> "
            + COUNT,
        )
        # The biggest step comes from a second optimizer run at depth 8.
        rows[name] = tuple(map(int, fields[:4]))
    for name in ("DELETE condition, literal operand", COLUMN):
        label = f"P {name}: nodes after RewriteWithExpression d4..12 = "
        rows[name] = tuple(map(int, take(lines, label, ", ".join([COUNT] * 5))))
    return rows


def parse(mode, text):
    lines = iter(records(text))
    if mode == "GrowthTrace":
        result = trace(lines)
    elif mode == "OtherSites":
        result = other_sites(lines)
    elif mode == "FailingDefs":
        label = f"P {FAILING}, peak nodes d4,6,8,10,12 = "
        result = {FAILING: tuple(map(int, take(lines, label, ", ".join([COUNT] * 5))))}
    else:
        raise ValueError(f"unknown diagnostic {mode}")
    extra = next(lines, None)
    if extra is not None:
        raise ValueError(f"unexpected or duplicate row {extra!r}")
    return result


def read_run(directory, pattern, side):
    results = {}
    for mode in MODES:
        path = directory / pattern.replace("{mode}", mode).replace("{side}", side)
        try:
            results[mode] = parse(mode, path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise ValueError(f"{path} {error}") from error
    version, steps, rows = results["GrowthTrace"]
    rows.update(results["OtherSites"])
    rows.update(results["FailingDefs"])
    return version, steps, rows


def report(base, after):
    version, before_steps, before = base
    new_version, after_steps, candidate = after
    if version != new_version:
        raise ValueError(f"Spark versions differ ({version}, {new_version})")
    print(f"Spark {version}")
    print("Node counts by depth, baseline -> candidate. No performance thresholds.")
    for name, row in before.items():
        unit = "after RewriteWithExpression" if name.startswith("DELETE") else "peak"
        values = "  ".join(
            f"d{d} {old}->{new}" for d, old, new in zip(DEPTHS, row, candidate[name])
        )
        print(f"{name} ({unit})  {values}")
    print("Selected depth-8 rule transitions, baseline and candidate")
    for name, steps in before_steps.items():
        rule = (
            "CollapseProject#0"
            if "CollapseProject#0" in steps
            else "RewriteWithExpression#0"
        )
        if rule in steps:
            a, b = steps[rule]
            c, d = after_steps[name][rule]
            print(f"{name} {rule}  {a}->{b}  {c}->{d}")
    print("Fallback cases in the measured range")
    for name in (FAILING, COLUMN):
        row = candidate[name]
        differences = {b - 4 * a for a, b in pairwise(row)}
        detail = ""
        if len(differences) == 1 and row[-1] > row[0]:
            offset = differences.pop()
            detail = f" Exponential pattern in the sample (4x previous {offset:+d} per two levels)."
        state = "unchanged" if row == before[name] else "changed"
        print(f"{name} {state}. Candidate d4 {row[0]}, d12 {row[-1]}.{detail}")


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--pattern",
        default="{mode}-{side}.log",
        help="pattern containing {mode} and {side}",
    )
    args = parser.parse_args()
    if "{mode}" not in args.pattern or "{side}" not in args.pattern:
        parser.error("pattern needs both {mode} and {side}")
    return parser, args


if __name__ == "__main__":
    parser, args = arguments(__doc__)
    try:
        report(
            *(
                read_run(args.directory, args.pattern, side)
                for side in ("base", "after")
            )
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
