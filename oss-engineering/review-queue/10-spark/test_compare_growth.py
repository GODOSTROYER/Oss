"""Mutate a complete paired Spark diagnostic replay in memory to check compare_growth."""

import re
from contextlib import redirect_stdout
from io import StringIO

from compare_growth import (
    COLUMN,
    FAILING,
    MODES,
    arguments,
    parse,
    read_run,
    records,
    report,
)


def reject(mode, text, reason):
    try:
        parse(mode, text)
    except ValueError:
        return 1
    raise AssertionError(f"{mode} accepted {reason}")


def exercise(mode, text):
    parsed = parse(mode, text)
    rows = list(records(text))
    expected = {"GrowthTrace": 68, "OtherSites": 6, "FailingDefs": 1}
    if len(rows) != expected[mode]:
        raise AssertionError(f"Unexpected number of {mode} records")

    def render(lines):
        return "\n".join(lines) + "\n"

    if parse(mode, render(rows)) != parsed:
        raise AssertionError("Spark logging changed the measurements")
    banner = "Picked up JAVA_TOOL_OPTIONS: -XX:TieredStopAtLevel=1"
    for log_banner in (banner, banner + " -Djava.io.tmpdir=/tmp/spark"):
        if parse(mode, render([log_banner] + rows)) != parsed:
            raise AssertionError("The JVM mode changed the measurements")
    rejected = reject(mode, text.rstrip("\r\n")[:-1], "a partial last line")
    rejected += reject(mode, render([banner + " junk"] + rows), "a corrupt JVM banner")
    rejected += reject(mode, render(rows + [banner]), "a misplaced JVM banner")
    for i, row in enumerate(rows):
        head, tail = rows[:i], rows[i + 1 :]
        rejected += reject(mode, render(head), f"truncation before {row!r}")
        rejected += reject(mode, render(head + tail), f"missing {row!r}")
        rejected += reject(mode, render(head + [row, row] + tail), f"duplicate {row!r}")
        rejected += reject(mode, render(head + [row + " junk"] + tail), f"bad {row!r}")

    if mode == "GrowthTrace":
        corruptions = [
            ("shape 4 6 8 10 12", "shape 4 6 8 9 12"),
            ("nullif/column", "nullif/unknown"),
            ("RewriteWithExpression#1", "RewriteWithExpression#0"),
            (" - -", " 1 1"),
        ]
        original = next(
            s for s in rows if s.startswith("nullif/literal ") and "CASE" not in s
        )
        fields = original.split()
        fields[3] = str(int(fields[3]) + 1)
        corruptions.append((original, " ".join(fields)))
        transition = next(s for s in rows if "RewriteWithExpression#1 " in s)
        fields = transition.split()
        fields[-3] = str(int(fields[-3]) + 1)
        corruptions.append((transition, " ".join(fields)))
        prefix = "nullif/literal "
    elif mode == "OtherSites":
        corruptions = [
            ("column operand", "literal operand"),
            ("window between levels", "unknown between levels"),
            ("biggest step at d8:", "biggest step at d9:"),
        ]
        prefix = "peak nodes d4,6,8,10 = "
    else:
        corruptions = [
            ("failing definition", "renamed definition"),
            ("d4,6,8,10,12", "d4,6,8,10,14"),
        ]
        prefix = "peak nodes d4,6,8,10,12 = "

    clean = render(rows)
    for old, new in corruptions:
        rejected += reject(
            mode, clean.replace(old, new), f"replacement {old!r} -> {new!r}"
        )
    for value in ("0", "-1", "1.5", "NaN", "ERR"):
        bad = re.sub(re.escape(prefix) + r"[0-9]+", prefix + value, clean, count=1)
        rejected += reject(mode, bad, f"bad count {value!r}")
    larger = re.sub(re.escape(prefix) + r"[0-9]+", prefix + "99999999", clean, count=1)
    if parse(mode, larger) == parsed:
        raise AssertionError(f"{mode} failed to report a larger count")
    return rejected


def check(directory, pattern):
    rejected = 0
    runs = []
    for side in ("base", "after"):
        runs.append(read_run(directory, pattern, side))
        for mode in MODES:
            path = directory / pattern.replace("{mode}", mode).replace("{side}", side)
            rejected += exercise(mode, path.read_text(encoding="utf-8"))
    output = StringIO()
    with redirect_stdout(output):
        report(*runs)
    for name in (FAILING, COLUMN):
        if f"{name} " not in output.getvalue().split("Fallback cases")[-1]:
            raise AssertionError(f"Missing fallback details for {name}")
    print(f"Rejected {rejected} invalid mutations and accepted larger valid counts.")


if __name__ == "__main__":
    parser, args = arguments(__doc__)
    check(args.directory, args.pattern)
