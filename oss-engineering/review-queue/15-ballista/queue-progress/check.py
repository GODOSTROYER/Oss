"""Read both raw runs and reconcile the queue observations with the published table."""

from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PROBE = r"probe cap=\d+ held=\[.*?\] cancel=\w+ read=\d+ held_rows=\d+ peer_rows=\d+"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expected(window):
    rows = 4 if window else 0
    return [
        f"probe cap=1 held=[0] cancel=false read=12 held_rows=4 peer_rows={rows}",
        f"probe cap=1 held=[0] cancel=true read=12 held_rows=4 peer_rows={rows}",
        "probe cap=1 held=[1] cancel=false read=12 held_rows=4 peer_rows=4",
        "probe cap=2 held=[0] cancel=false read=16 held_rows=8 peer_rows=8",
        "probe cap=1 held=[0, 1] cancel=false read=20 held_rows=4 peer_rows=0",
    ]


def check(archive, summary):
    require(not archive.testzip(), "archive error")
    require(len(archive.namelist()) == len(set(archive.namelist())), "duplicate log")
    require(re.findall(PROBE, summary) == expected(False) + expected(True), "summary")
    upstream = set()
    for sha, adjacent in [("1cbfa362", 74), ("076d1a88", 79)]:
        def read(name):
            return archive.read(f"{sha}/{name}.log").decode()

        require(read("queue") == summary, f"summary for {sha}")
        other = read("shuffle.suite")
        passed = set(re.findall(r"^test (.+) \.\.\. ok$", other, re.M))
        require(len(passed) == adjacent and upstream < passed, f"neighboring tests at {sha}")
        upstream = passed
        require(f"ok. {adjacent} passed; 0 failed; 0 ignored;" in other, "neighbor status")
        for name in ("ordered", "window"):
            rows = expected(name == "window")
            suite = read(name + ".suite")
            require("ok. 28 passed; 0 failed; 2 ignored;" in suite, f"pipeline suite {name}")
            probes = read(name + ".probes")
            require(re.findall(PROBE, probes) == rows * 20, f"probe rows at {sha} {name}")
            require(probes.count("ok. 1 passed; 0 failed; 0 ignored;") == 20, "probe outcomes")
            peer = read(name + ".peer")
            require(re.findall(PROBE, peer) == rows[:1], f"peer rows {name}")
            if name == "ordered":
                require("peer stalled behind output zero" in peer, "unexpected stall reason")
                require("FAILED. 0 passed; 1 failed; 0 ignored;" in peer, "negative control")
            else:
                require("ok. 1 passed; 0 failed; 0 ignored;" in peer, "two-write control")


if __name__ == "__main__":
    with ZipFile(HERE / "evidence.zip") as logs:
        check(logs, (HERE / "results.log").read_text())
    print("Verified 400 observations, peer controls and neighboring test counts at two revisions.")
