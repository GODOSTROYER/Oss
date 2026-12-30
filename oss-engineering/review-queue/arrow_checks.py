"""Verify the combined Arrow changes and reconcile the saved Cargo results."""

import argparse
import csv
import gzip
import io
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from verify import digest, relative, require

HERE = Path(__file__).resolve().parent
RANKS = (1, 11, 17, 18, 19, 20, 21, 22)
LOCK = "c672ca6cea3ca00800723eae80a20ad8fda52c55cdb59d1eddf2387532cae197"
DATA = {
    "testing": "735ae7128d571398dd798d7ff004adebeb342883",
    "parquet-testing": "3acde70509f990c4ddfe34bf3ab05890657e766c",
}
RESULT = re.compile(
    r"test result: ok\. (\d+) passed; 0 failed; (\d+) ignored; "
    r"0 measured; 0 filtered out; finished in [\d.]+s"
)


def selected():
    manifest = json.loads((HERE / "current.json").read_text())
    rows = [row for row in manifest["ranks"] if row["source"] == "arrow"]
    require(tuple(r["rank"] for r in rows) == RANKS, "Wrong Arrow ranks")
    patches = [p for r in rows for p in r["patches"]]
    require(len(patches) == 10, "Expected ten Arrow patches")
    return manifest["sources"]["arrow"]["revision"], patches


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def tree(root, pin, patches):
    require(git(root, "rev-parse", "HEAD") == pin, "Arrow checkout revision")
    require(digest(root / "Cargo.lock") == LOCK, "Cargo.lock changed")
    for name, rev in DATA.items():
        require(git(root / name, "rev-parse", "HEAD") == rev, f"Wrong {name} revision")
        require(not git(root / name, "status", "--porcelain"), f"Modified {name}")
    expected = {}
    for patch in patches:
        for name, value in patch["after"].items():
            require(name not in expected, f"Repeated target {name}")
            require(digest(root / relative(name)) == value, f"Changed result {name}")
            expected[name] = value
    staged = git(root, "diff", "--name-only", "HEAD").splitlines()
    new = git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    require(set(staged + new) == expected.keys(), "Unexpected files in combined source tree")
    print(f"Verified {len(expected)} patched files, Cargo.lock and two fixture repositories.")


def test_names(patches):
    """Identify the ordinary #[test] functions introduced by these diffs."""
    tests = set()
    for patch in patches:
        file = HERE.parent / relative(patch["file"])
        require(digest(file) == patch["sha256"], f"Patch changed at {file.name}")
        tests.update(re.findall(r"^\+ *#\[test\]\n\+ *fn (\w+)\(", file.read_text(), re.MULTILINE))
    return tests


def records(data):
    # Retain test names and outcomes, dropping host paths, durations and build chatter.
    heading = None
    expected = None
    tests = []
    for raw in data.splitlines():
        line = raw.strip()
        if line.startswith(("Running ", "Doc-tests ")):
            require(heading is None, f"Unfinished target {heading}")
            heading = line.split(" (", 1)[0]
            if line.startswith("Running "):
                exe = Path(line.rsplit(" (", 1)[1].removesuffix(")")).name
                heading += " " + re.sub(r"-[0-9a-f]{16}$", "", exe)
        elif match := re.fullmatch(r"running (\d+) tests?", line):
            require(heading and expected is None, "Missing test target or result")
            expected = int(match[1])
            tests = []
        elif line.startswith("test result:"):
            result = RESULT.fullmatch(line)
            require(result and heading and expected is not None, f"Unexpected result {line}")
            total = Counter(status for _, status in tests)
            passed, ignored = map(int, result.groups())
            require(total["ok"] == passed and total["ignored"] == ignored, f"Count at {heading}")
            require(expected == passed + ignored, f"Missing tests for {heading}")
            yield [heading, sorted(tests)]
            expected = None
            heading = None
        elif expected is not None and (
            match := re.fullmatch(r"test (.+) \.\.\. (ok|ignored)(?:, .*)?", line)
        ):
            tests.append([match[1], match[2]])
        elif line.startswith("error:"):
            raise ValueError(line)
    require(heading is None and expected is None, "Incomplete Cargo output")


def summary(groups, required):
    data = io.StringIO()
    table = csv.writer(data, lineterminator="\n")
    table.writerow(["target", "passed", "ignored"])
    matched = set()
    totals = Counter()
    require(groups, "No test results")
    require(len({target for target, _ in groups}) == len(groups), "Duplicate test target")
    for target, tests in groups:
        require(target.startswith(("Running ", "Doc-tests ")), "Missing Cargo target")
        require(len({name for name, _ in tests}) == len(tests), f"Duplicate test in {target}")
        counts = Counter()
        for name, status in tests:
            require(status in ("ok", "ignored"), f"Unexpected result for {name}")
            counts[status] += 1
            if status == "ok":
                matched.add(name.removesuffix(" - should panic").rsplit("::", 1)[-1])
        table.writerow([target, counts["ok"], counts["ignored"]])
        totals.update(counts)
    require(not required - matched, f"Missing new tests {sorted(required - matched)}")
    print(f"Matched {len(required)} new tests across {len(RANKS)} ranks.")
    print(f"{len(groups)} targets, {totals['ok']} passed, {totals['ignored']} ignored.")
    return data.getvalue()


def compare(saved, fresh):
    old, original = json.loads(gzip.decompress(saved.read_bytes()))
    new, replay = json.loads(gzip.decompress(fresh.read_bytes()))
    require(new == old, "Replay inputs differ")
    require(sorted(original) == sorted(replay), "Replay test names or outcomes differ")
    print("Every test name and outcome matched the saved Arrow run.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree", type=Path, help="check a disposable patched checkout")
    parser.add_argument("--tree-only", action="store_true", help="check source before building")
    parser.add_argument(
        "--capture", type=Path, help="combined stdout and stderr of successful workspace tests"
    )
    parser.add_argument("--out", type=Path, help="new destination for --capture")
    parser.add_argument("--compare", type=Path, help="compare a replay archive to the saved run")
    args = parser.parse_args()
    if args.compare and (args.capture or args.tree_only):
        parser.error("--compare requires the saved report")
    if bool(args.capture) != bool(args.out):
        parser.error("--capture and --out go together")
    if args.tree_only and (not args.tree or args.capture):
        parser.error("--tree-only needs --tree without --capture")
    pin, patches = selected()
    if args.tree:
        tree(args.tree, pin, patches)
    required = test_names(patches)
    require(required, "No added tests found")
    if args.tree_only:
        return
    identity = [pin, LOCK, DATA, [p["sha256"] for p in patches]]
    dest = args.out or HERE
    archive = dest / "arrow-tests.json.gz"
    report = dest / "arrow-suites.csv"
    if args.capture:
        groups = list(records(args.capture.read_text()))
        table = summary(groups, required)
        dest.mkdir()
        payload = json.dumps([identity, groups], separators=(",", ":")).encode()
        archive.write_bytes(gzip.compress(payload, mtime=0))
        report.write_text(table)
    else:
        got, groups = json.loads(gzip.decompress(archive.read_bytes()))
        require(got == identity, "Recorded tests are for a different patch set")
        require(summary(groups, required) == report.read_text(), "Test report changed")
        if args.compare:
            compare(archive, args.compare)


if __name__ == "__main__":
    main()
