"""Run with python3 negative.py path/to/compare.py REPLAY_DIRECTORY."""

import re
import runpy
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory


def mutations(name, text, original_sorts):
    yield ""
    if name == "tests":
        # Each of the five methods must be present, including both order guards.
        methods = re.findall(r"^[^\w\n]*(\w+)\(\)", text, re.MULTILINE)
        if len(methods) != 5:
            raise ValueError("Expected the five-method replay")
        for method in methods:
            yield text.replace(method + "()", "missing()", 1)
        for label in ("found", "started", "successful", "failed", "aborted", "skipped"):
            yield re.sub(r"\d+ tests " + label, "99 tests " + label, text)
        for failure in re.findall(r"methodName = '(\w+)'", text):
            yield text.replace("methodName = '" + failure + "'", "methodName = 'other'")
        if "java.lang.AssertionError" in text:
            yield text.replace(
                "java.lang.AssertionError", "java.lang.IllegalStateException"
            )
    elif name == "matrix":
        for row in text.splitlines(keepends=True):
            if " cost=" in row:
                yield text.replace(row, "")
                yield text.replace(row, row + row)
                for field in ("cost", "cpu", "sets"):
                    altered = re.sub(field + r"=\S+", field + "=999999", row, count=1)
                    yield text.replace(row, altered)
    else:
        for prefix in ("tables=", "  MEMO ", "  COST ", "  FIRED "):
            (line,) = (
                line
                for line in text.splitlines(keepends=True)
                if line.startswith(prefix)
            )
            yield text.replace(line, "")
            yield text.replace(line, line + line)
        for token in (
            "tables=4",
            "noMergeJoin=false",
            "commute=true",
            "topdown=true",
            "round=0",
        ):
            yield text.replace(token, token.split("=")[0] + "=wrong")
        for field in (
            "sets",
            "rels",
            "enforcers",
            "parentLinks",
            "total",
            "JoinAssociateRule",
        ):
            yield re.sub(r"\b" + field + r"=\d+", field + "=0", text)
        # Check impossible totals even when all counts are positive.
        n = int(re.search(r"enforcers=(\d+)", text)[1])
        yield re.sub(r"sortsFromSortedInput=\d+", f"sortsFromSortedInput={n + 1}", text)
        yield re.sub(r"enforcers=\d+", "enforcers=1", text)
        yield re.sub(r"rels=\d+", "rels=1", text)
        yield re.sub(r"\S+ cpu,", "NaN cpu,", text)
        yield text.replace(" ok\n", " FAIL planning\n")
        yield re.sub(r"sortsFromSortedInput=\d+", "sortsFromSortedInput=0", text)
        if "EnumerableLimitRule=" in text:
            yield text.replace("EnumerableLimitRule=", "OtherRule=")
            yield re.sub(r"sortsFromSortedInput=\d+", "sortsFromSortedInput=1", text)
        else:
            yield text.replace("BindableTableScanRule=", "EnumerableLimitRule=")
            for value in (original_sorts, original_sorts + 1):
                yield re.sub(
                    r"sortsFromSortedInput=\d+", f"sortsFromSortedInput={value}", text
                )


def run(comparator, replay):
    check = runpy.run_path(str(comparator))["main"]
    check(replay / "base", replay / "after")
    chain = (replay / "base" / "chain.log").read_text(encoding="utf-8")
    old = int(re.search(r"sortsFromSortedInput=(\d+)", chain)[1])
    rejected = Counter()
    with TemporaryDirectory() as directory:
        for side in ("base", "after"):
            scratch = Path(directory) / side
            scratch.mkdir()
            for name in ("tests", "matrix", "chain"):
                path = Path(name + ".log")
                (scratch / path).write_bytes((replay / side / path).read_bytes())
        for log in sorted(Path(directory).glob("*/*.log")):
            clean = log.read_text(encoding="utf-8")
            for index, changed in enumerate(mutations(log.stem, clean, old)):
                label = f"{log.parent.name}/{log.name} mutation {index}"
                if changed == clean:
                    raise ValueError("No change for " + label)
                log.write_text(changed, encoding="utf-8")
                try:
                    check(Path(directory) / "base", Path(directory) / "after")
                except ValueError:
                    rejected[log.stem] += 1
                else:
                    raise AssertionError("Comparator accepted " + label)
            log.write_text(clean, encoding="utf-8")
    print(f"Rejected {sum(rejected.values())} altered replays {dict(rejected)}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    run(*map(Path, sys.argv[1:]))
