"""Check the saved integration record with no Airflow dependency."""

import re
from itertools import product
from pathlib import Path


def require(condition, why):
    if not condition:
        raise ValueError(why)


def check(log):
    observed = re.findall(r"^(?:owner|move),.*$", log, re.M)
    expected = []
    for fixed, change, initial, final in product((False, True), ("owner", "move"), (0, 1), (0, 1)):
        owner = "after" if fixed and change == "owner" else "before"
        path = "moved.py" if fixed and change == "move" else "first.py"
        expected.append(f"{change},{initial},{final},{owner},{path},2")
    require(observed == expected, "model and compression transitions")
    require(log.count("8 failed, 419 passed, 1 xfailed, 35 warnings") == 1, "control suite")
    require(log.count("427 passed, 1 xfailed, 35 warnings") == 1, "patched suite")
    require("Same 428 test IDs before and after." in log, "test selection")
    require(len(re.findall(r"^E +\w+Error:", log, re.M)) == 8, "negative controls")
    require("assert 68832 <= 708" in log, "unexpected reader failure")
    require(re.findall(r"^(\S+) caught by AssertionError:", log, re.M) ==
            ["old-model", "repeated-tail", "stale-rule"], "fault controls")
    burst = re.findall(r"^(before|after) (\d+) (\d+) (\d+)$", log, re.M)
    require(burst == [("before", "21422", "193", "2099150"), ("after", "21422", "193", "42844")],
            "record burst")


if __name__ == "__main__":
    check(Path(__file__).with_name("checks.log").read_text())
    print("Verified the 428-test comparison, eight transitions, three faults and 193-record burst.")
