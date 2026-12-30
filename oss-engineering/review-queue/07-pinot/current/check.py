"""Compare the selected overlay inputs and nested-scan record with the original run."""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inputs(name, count):
    records = (HERE / name).read_text().splitlines()
    values = {}
    for record in records:
        match = re.fullmatch(r"([0-9a-f]{64})  (pinot-\S+\.java)", record)
        require(match, f"Unexpected source record in {name}")
        values[match[2]] = match[1]
    require(len(values) == len(records) == count, f"Unexpected number of inputs in {name}")
    return values


def main():
    catalog = json.loads((HERE.parents[1] / "catalog.json").read_text())
    (entry,) = (c for c in catalog if c["folder"] == HERE.parent.name)
    change = entry["patches"]["change.diff"]
    base = inputs("base.sha256", 69)
    after = inputs("after.sha256", 3)
    require(after == change["after"], "Unexpected patch output")
    require({path: base[path] for path in after} == change["before"], "Unexpected patch inputs")
    results = (HERE / "results.log").read_text()
    (changed,) = re.findall(r"^Changed input (.*)$", results, flags=re.MULTILINE)
    require(changed not in after and f"Selected {base[changed]}\n" in results, "Changed source")
    require(results.count("FAILED: ") == 3, "Expected three original test failures")
    for passed in (96, 99):
        line = f"Total tests run: 99, Passes: {passed}, Failures: {99 - passed}, Skips: 0"
        require(results.count(line) == 1, "Wrong TestNG totals")
    for side in ("BASE", "AFTER"):
        require(results.count(f"PASS {side} 15 cases,") == 1, f"Mixed scans missing for {side}")
    earlier = (HERE.parent / "nesting/results.log").read_text()
    require(results.endswith(earlier), "Nested scan counts differ between revisions")
    print("Pinot overlay receipts and scan checks agree.")


if __name__ == "__main__":
    main()
