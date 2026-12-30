"""Check the two controls, failure identities and dispatch counts without a Zarr install."""

from hashlib import sha256
from itertools import product
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
MODULE = "tests/test_codecs/test_v2_cancellation.py"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def check(log):
    patch = (HERE / "tests-only.diff").read_text(encoding="utf-8")
    src = "".join(line[1:] for line in patch.splitlines(keepends=True) if line.startswith("+")
                  and not line.startswith("+++"))
    require(f"{sha256(src.encode()).hexdigest()}  target/{MODULE}\n" in log, "test patch differs")
    for key, summary in (
        ("parent original", "2 passed"),
        ("target original", "2 passed"),
        ("inline v2", "2 failed, 95 passed"),
        ("projected v2", "2 failed, 95 passed"),
        ("cooperative v2", "97 passed"),
        ("adjusted v2", "97 passed"),
    ):
        require(log.count(f"{key}\n{summary} in ") == 1, key)
    failures = [
        f"FAILED {MODULE}::test_uncompressed_fused_batch_can_be_cancelled[{op}]"
        for op in ("decode", "encode")
    ]
    require([x for x in log.splitlines() if x.startswith(f"FAILED {MODULE}")] == failures * 3,
            "wrong cancellation failures")
    expected = []
    for variant in ("inline", "cooperative"):
        fixed = variant == "cooperative"
        for order, filters, slots in product("CF", ("none", "empty"), (37, 128)):
            calls = 1 if fixed else {37: 29, 128: 102}[slots]
            expected.append(f"{variant} {order} {filters} {slots} {calls} {fixed}")
        for order, delta in product("CF", (-1, 0, 1)):
            expected.append(f"{variant} {order} {1048576 + delta} {int(delta > 0)} 0")
    require(re.findall(r"^(?:inline|cooperative) [CF] .*", log, re.M) == expected, "write counts")
    require("All 36 read rows matched the reference." in log, "read results")
    require("Covered checkpoints [183, 194]" in log, "unexercised checkpoint")
    require("3350 passed, 34 skipped, 2 xfailed in " in log, "expanded run")
    side = log.split("Independent checkout of PR 4783 with the same two tests only\n")
    require(len(side) == 2 and "\n2 passed in " in side[1], "PR 4783 control")


if __name__ == "__main__":
    check((HERE / "checks.log").read_text(encoding="utf-8"))
    print("Verified Zarr cancellation outcomes, 16 fused writes and 12 worker boundary checks.")
