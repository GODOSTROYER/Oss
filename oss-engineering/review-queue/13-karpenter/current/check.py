"""Check all three native Ginkgo reports and the Go interval subtests."""

import csv
import json
import re
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

SUITES = {
    "termination": ("Termination", 32),
    "lifecycle": ("Lifecycle", 87),
    "nodeclaim": ("NodeClaimUtils", 4),
}
HEADER = ("suite", "source", "description", "status")
INTERVAL = "TestInstanceTerminationPollInterval"


def collect(run):
    rows = []
    for stem, (suite, expected) in SUITES.items():
        (report,) = json.loads((run / f"{stem}.json").read_text(encoding="utf-8"))
        assert report["SuiteDescription"] == suite
        assert report["SuiteSucceeded"] and not report["SuiteHasProgrammaticFocus"]
        assert not report["SpecialSuiteFailureReasons"]
        assert report["PreRunStats"] == {
            "TotalSpecs": expected,
            "SpecsThatWillRun": expected,
        }
        config = report["SuiteConfig"]
        assert config["RandomSeed"] == 3744 and not config["DryRun"]
        assert config["ParallelTotal"] == 1
        cases = []
        for spec in report["SpecReports"]:
            assert spec["State"] == "passed", (suite, spec["LeafNodeText"])
            if spec["LeafNodeType"] != "It":
                continue
            assert spec["NumAttempts"] == 1
            location = spec["LeafNodeLocation"]
            source = f"{Path(location['FileName']).name}:{location['LineNumber']}"
            description = " / ".join(
                [*spec["ContainerHierarchyTexts"], spec["LeafNodeText"]]
            )
            cases.append((suite, source, description, spec["State"]))
        assert len(cases) == expected, (suite, len(cases))

        def position(row):
            path, line = row[1].rsplit(":", 1)
            return path, int(line), row[2]

        rows.extend(sorted(cases, key=position))

    native = (run / "nodeclaim.log").read_text(encoding="utf-8")
    assert f"--- PASS: {INTERVAL} (" in native
    names = re.findall(rf"--- PASS: {INTERVAL}/(\S+) \(", native)
    assert len(names) == len(set(names)) == 13, names
    rows.extend((INTERVAL, "suite_test.go", name, "passed") for name in sorted(names))
    return rows


def check_saved():
    folder = Path(__file__).resolve().parent
    path = folder / "cases.tsv"
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        assert tuple(next(reader)) == HEADER
        rows = [tuple(row) for row in reader]
    expected = dict(SUITES.values()) | {INTERVAL: 13}
    assert len(rows) == len(set(rows)) == sum(expected.values())
    assert Counter(row[0] for row in rows) == expected
    for suite, location, description, status in rows:
        assert description.strip() and status == "passed"
        if suite == INTERVAL:
            assert location == "suite_test.go"
        else:
            assert re.fullmatch(r"[\w.-]+_test\.go:[1-9]\d*", location), location
    log = (folder / "checks.log").read_text(encoding="utf-8").splitlines()
    for _, count in SUITES.values():
        assert f"SUCCESS! -- {count} Passed | 0 Failed | 0 Pending | 0 Skipped" in log
    assert any(line.startswith(f"--- PASS: {INTERVAL} (") for line in log)
    assert f"{sha256(path.read_bytes()).hexdigest()}  cases.tsv" in log
    print("Verified saved results for 123 Ginkgo specs and 13 Go interval cases")


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    if len(sys.argv) == 1:
        return check_saved()
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -B check.py [RUN_DIR]")
    rows = collect(Path(sys.argv[1]))
    assert len(rows) == len(set(rows)) == 136
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)


if __name__ == "__main__":
    main()
