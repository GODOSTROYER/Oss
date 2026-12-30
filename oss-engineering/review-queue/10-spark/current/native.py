"""Check the Catalyst Maven dependencies and named JUnit and ScalaTest outcomes."""

import argparse
import csv
import hashlib
import io
import os
import re
from collections import Counter
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree
from zipfile import ZipFile

from classpath import SPARK, require

HERE = Path(__file__).resolve().parent
JARS = ("test_order", "compile_order", "sha256", "path")
RESULTS = ("suite", "test", "status")
JUNIT_SHA256 = "abc15dbdf99c3a64741f48bebbecfa41d1b7be70011e65ba97a430480cf1e65d"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def collect_jars(log, repository):
    lines = log.read_text().splitlines()
    paths = [
        lines[i + 1].split(os.pathsep)
        for i, line in enumerate(lines)
        if line.strip().endswith("Dependencies classpath:")
    ]
    compile_list, test_list = paths
    require(len(compile_list) == 151 and len(test_list) == 222, "unexpected Maven dependencies")
    compiled = {item: i for i, item in enumerate(compile_list, 1)}
    require(compiled.keys() <= set(test_list), "missing compile artifact")
    for i, item in enumerate(test_list, 1):
        jar = Path(item).resolve()
        relative = jar.relative_to(repository.resolve())
        sha = digest(jar)
        if str(relative).startswith(SPARK):
            pattern = jar.name.replace("5.0.0-SNAPSHOT", "5.0.0-20*")
            copies = [p for p in jar.parent.glob(pattern) if digest(p) == sha]
            require(len(copies) == 1, f"expected one timestamped snapshot for {jar.name}")
            relative = relative.with_name(copies[0].name)
        yield str(i), str(compiled.get(item, "")), sha, relative.as_posix()


def validate_jars(rows):
    require(len(rows) == 222, "Maven test classpath")
    compiled = set()
    snapshots = set()
    paths = set()
    overlays = dict(
        reversed(s.split("  ")) for s in (HERE / "classpath.sha256").read_text().splitlines()
    )
    for i, (pos, other, sha, name) in enumerate(rows, 1):
        p = PurePosixPath(name)
        require(pos == str(i) and name not in paths, f"classpath entry {i}")
        require(not p.is_absolute() and ".." not in p.parts and p.suffix == ".jar", name)
        require(re.fullmatch(r"[0-9a-f]{64}", sha) and "SNAPSHOT" not in p.name, p.name)
        paths.add(name)
        if other:
            require(int(other) not in compiled, "repeated compile position")
            compiled.add(int(other))
        if name.startswith(SPARK):
            require("5.0.0-20261230.012812-" in p.name, f"snapshot at {name}")
            snapshots.add(name)
        if name in overlays:
            require(sha == overlays[name], f"overlay mismatch at {name}")
    require(compiled == set(range(1, 152)), "Maven compile classpath")
    require(len(snapshots) == 17, "Maven snapshot count")
    require(len(paths & overlays.keys()) == 173, "changed classpath overlap")
    require(len(snapshots & overlays.keys()) == 16, "changed Spark artifact overlap")
    print(
        f"Matched {len(paths & overlays.keys())} shared artifacts, including "
        f"{len(snapshots & overlays.keys())} of the 17 Spark dependencies."
    )


def expected():
    with ZipFile(HERE / "master.zip") as archive:
        cases = archive.read("tests-after.log").decode().splitlines()
    for line in cases:
        if line.endswith("Suite:"):
            suite = line[:-1]
        elif line.startswith("- "):
            test = line[2:].removesuffix(" !!! IGNORED !!!")
            yield suite, test, "ignored" if line.endswith(" !!! IGNORED !!!") else "passed"


def collect_tests(reports):
    for file in sorted(reports.glob("TEST-*.xml")):
        root = ElementTree.parse(file).getroot()
        name = root.attrib["name"].rsplit(".", 1)[-1]
        require(root.attrib["failures"] == root.attrib["errors"] == "0", name)
        children = root.findall("testcase")
        require(len(children) == int(root.attrib["tests"]), f"XML test count for {name}")
        for child in children:
            require(child.find("error") is None and child.find("failure") is None, name)
            status = "ignored" if child.find("skipped") is not None else "passed"
            yield name, child.attrib["name"], status


def validate_cases(cases):
    reference = sorted(expected())
    suites = {row[0] for row in reference}
    declared = (HERE / "native-suites.txt").read_text().splitlines()
    require(len(suites) == len(declared) == 13, "unexpected overlay suites")
    require({line.rsplit(".", 1)[-1] for line in declared} == suites, "wrong Maven suites")
    scala = [row for row in cases if row[0] in suites]
    junit = [row for row in cases if row[0] not in suites]
    require(cases == sorted(set(cases)), "unordered or repeated cases")
    require(scala == reference, "Catalyst XML disagrees with the master overlay")
    require(Counter(row[2] for row in scala) == {"passed": 399, "ignored": 1}, "ScalaTest counts")
    require(Counter(row[2] for row in junit) == {"passed": 379}, "JUnit counts")
    require(len({row[0] for row in junit}) == 18, "JUnit suite count")
    data = render(RESULTS, junit).encode()
    require(hashlib.sha256(data).hexdigest() == JUNIT_SHA256, "different JUnit cases")


def render(header, rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([header, *rows])
    return out.getvalue()


def read(path, header):
    with path.open(newline="") as f:
        reader = csv.reader(f)
        require(tuple(next(reader)) == header, f"{path.name} columns")
        return list(map(tuple, reader))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--repository", type=Path)
    parser.add_argument(
        "--out", type=Path, help="save new reports instead of comparing to saved ones"
    )
    args = parser.parse_args()
    if bool(args.log) != bool(args.repository):
        parser.error("--log and --repository must be provided together")
    if args.out and not (args.log and args.reports):
        parser.error("--out requires all inputs")

    jars = (
        list(collect_jars(args.log, args.repository))
        if args.log
        else read(HERE / "native-jars.csv", JARS)
    )
    validate_jars(jars)
    cases = (
        sorted(collect_tests(args.reports))
        if args.reports
        else read(HERE / "native-tests.csv", RESULTS)
    )
    validate_cases(cases)
    print(
        "Verified 151 compile and 222 test dependencies. Matched 379 JUnit and 400 ScalaTest cases."
    )
    if args.out:
        args.out.mkdir()
    for name, values in [
        ("native-jars.csv", render(JARS, jars)),
        ("native-tests.csv", render(RESULTS, cases)),
    ]:
        if args.out:
            (args.out / name).write_text(values)
        else:
            require((HERE / name).read_text() == values, f"different {name}")
