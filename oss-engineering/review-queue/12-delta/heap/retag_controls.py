"""Check a four-commit correctness fixture. Supply --probe to exercise built examples."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def commit(table, n):
    return table / "_delta_log" / f"{n:020d}.json"


def rows(table, n):
    return [json.loads(s) for s in commit(table, n).read_text().splitlines()]


def write_rows(table, n, data):
    commit(table, n).write_text("".join(json.dumps(x) + "\n" for x in data))


def prepare(small, out):
    # GIVEN: The sampled Add has kept versions 2 and 4. A different path is now pruned.
    original = small / "retag"
    assert len(list((original / "_delta_log").glob("*.json"))) == 5
    earlier = rows(original, 2)[2]["add"]
    latest = rows(original, 4)[2]["add"]
    skipped = rows(original, 4)[1]["add"]
    live, pruned = latest["path"], skipped["path"]
    assert earlier["path"] == live and earlier["tags"] == {"indexEpoch": "2"}
    assert latest["tags"] == {"indexEpoch": "4"}

    # WHEN: Keep every path, predicate, row count and oracle intact. Change one emitted tag.
    for name, value in (("stale", "2"), ("padding", "04")):
        table = shutil.copytree(original, out / name)
        actions = rows(table, 4)
        actions[2]["add"]["tags"]["indexEpoch"] = value
        write_rows(table, 4, actions)

    # A path-only error can have the same count, epoch and histogram of expected states.
    swap = shutil.copytree(original, out / "swap") / "expected.json"
    expected = json.loads(swap.read_text())
    assert (expected[live], expected[pruned]) == (["add", 4], ["pruned", 4])
    expected[live], expected[pruned] = expected[pruned], expected[live]
    swap.write_text(json.dumps(expected) + "\n")

    # Add a duplicate of a DV key later removed, and repeat a different live DV key.
    # Neither metadata-only update should change the target summary or selected count.
    dv = shutil.copytree(small / "dv", out / "duplicates")
    one, two = rows(dv, 1), rows(dv, 2)
    old = rows(dv, 0)[502]["add"]
    new = one[0]["add"]
    for field in ("path", "deletionVector"):
        assert old[field] == two[1]["remove"][field]
    assert old["path"] != new["path"]
    for version, actions, extra in ((1, one, old), (2, two, new)):
        assert len(actions) == 1000
        # Put the Remove first where a 251-row chunk splits a replacement pair.
        assert actions[250]["add"]["path"] == actions[251]["remove"]["path"]
        actions[250], actions[251] = actions[251], actions[250]
        actions.append({"add": dict(extra, dataChange=False, tags={"refresh": str(version)})})
        write_rows(dv, version, actions)


def run(command, cwd, rejection=None):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                            env=dict(os.environ, TMPDIR=str(cwd), RUST_BACKTRACE="0"))
    if rejection is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0, f"mutation accepted by {command}"
        assert re.search(rejection, result.stderr), result.stderr
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checker", type=Path, help="packaged heap/check_retag.py")
    parser.add_argument("small", type=Path, help="fixtures.py output with --commits 4")
    parser.add_argument("--probe", type=Path, action="append", default=[])
    args = parser.parse_args()
    small = args.small.resolve()
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as work:
        out = Path(work)
        prepare(small, out)

        # THEN: Check the original, then require rejection for the intended reason.
        python = [sys.executable, "-B", args.checker.resolve()]
        run([*python, small / "retag"], out)
        for name, reason in (("stale", r"AssertionError: \(4, "),
                             ("padding", r"AssertionError: \(4, "),
                             ("swap", "oracle differs from chronological replay")):
            run([*python, out / name], out, reason)
        print("Python accepted the original, rejected stale epoch, padded tag and swapped paths.")
        for probe in args.probe:
            exe = probe.resolve()
            command = [exe, "retag"]
            clean = run([*command, small / "retag", "251"], out)
            assert "selected=1000 exact_tags=1000" in clean.stderr
            run([*command, out / "stale", "251"], out, r"left: 2\s+right: 4\b")
            run([*command, out / "swap", "251"], out, r'left: "pruned"\s+right: "add"')
            print(exe.name, "accepted original, rejected stale epoch and swapped paths.")
            padded = run([*command, out / "padding", "251"], out)
            assert "selected=1000 exact_tags=1000" in padded.stderr
            print(exe.name, "accepted 04 as numeric epoch 4.")
            result = run([exe, "dv", out / "duplicates", "251"], out)
            assert "selected=2000 exact_tags=0" in result.stderr
            print(exe.name, "verified 2,000 Adds and 2,000 Removes from 4,002 DV actions.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with Python assertions enabled")
    main()
