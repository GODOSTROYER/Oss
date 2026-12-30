"""Verify the exact tests run in the pinot-core reactor build."""

import argparse
import csv
import io
import re
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
PREFIX = "org.apache.pinot.core.operator."
EXPECTED = {
    "dociditerators.AndDocIdIteratorTest": 2,
    "dociditerators.BitmapDocIdIteratorTest": 1,
    "dociditerators.DocIdIteratorBatchTest": 23,
    "dociditerators.NotDocIdIteratorTest": 4,
    "dociditerators.OrDocIdIteratorTest": 2,
    "dociditerators.RestrictedScanDocIdIteratorTest": 11,
    "dociditerators.SortedDocIdIteratorTest": 4,
    "docidsets.AndDocIdSetPushdownTest": 9,
    "docidsets.AndDocIdSetTest": 2,
    "docidsets.OrDocIdSetTest": 5,
    "filter.AndFilterOperatorTest": 36,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def collect(folder):
    rows = []
    for suite, count in EXPECTED.items():
        name = PREFIX + suite
        doc = ET.parse(folder / ("TEST-" + name + ".xml")).getroot()
        require(doc.tag == "testsuite" and doc.get("name") == name, name)
        require(doc.get("tests") == str(count), f"count for {name}")
        for status in ("failures", "errors", "skipped"):
            require(doc.get(status) == "0", f"{status} in {name}")
        cases = doc.findall("testcase")
        require(len(cases) == count, f"missing cases in {name}")
        for test in cases:
            require(test.get("classname") == name, f"wrong class for {test.attrib}")
            require(not any(test.find(x) is not None for x in ("failure", "error", "skipped")),
                    f"unexpected result for {test.attrib}")
            rows.append((suite, test.attrib["name"], "passed"))
    return sorted(rows)


def validate(rows):
    require(len(set(rows)) == len(rows) == 99, "duplicate or missing test names")
    require(Counter(row[0] for row in rows) == EXPECTED, "unexpected suite totals")
    require(all(name and status == "passed" for _, name, status in rows), "invalid outcome")
    methods = Counter(name.split("(")[0] for suite, name, _ in rows if suite.startswith("filter."))
    patch = (HERE.parent / "change.diff").read_text(encoding="utf-8")
    added = re.findall(r"^\+\s+public void (test\w+)\(", patch, flags=re.M)
    require(len(set(added)) == 8, "changed regression set")
    for name in added:
        require(methods[name] == (4 if name == "testNullableScanWithIndex" else 1), name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, help="pinot-core/target/surefire-reports")
    parser.add_argument("--write", type=Path, help="export a new CSV from reports")
    args = parser.parse_args()
    saved = HERE / "native-tests.csv"
    header = ("suite", "method", "status")
    if args.reports:
        rows = collect(args.reports)
    else:
        if args.write:
            parser.error("--write requires --reports")
        with saved.open(encoding="utf-8", newline="") as source:
            parsed = csv.reader(source)
            require(tuple(next(parsed)) == header, "wrong CSV header")
            rows = [tuple(row) for row in parsed]
    validate(rows)
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(header)
    out.writerows(sorted(rows))
    data = buf.getvalue().encode()
    if args.write:
        with args.write.open("xb") as dest:
            dest.write(data)
    else:
        require(saved.read_bytes() == data, "recorded and measured invocations differ")
    print("Pinot reactor verified 99 passes across 11 suites, including 11 new invocations.")


if __name__ == "__main__":
    main()
