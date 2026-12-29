"""Audit the recorded evidence with proof.py CASE REPLAY ORDER CALCITE_CHECKOUT."""

import json
import math
import re
import sys
from pathlib import Path

case, replay, order, checkout = map(Path, sys.argv[1:])


def require(valid, message):
    if not valid:
        raise ValueError(message)


def literal(source, name):
    definition = source.split("String " + name + " =", 1)[1].split(";", 1)[0]
    return "".join(json.loads(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', definition))


upstream = (
    checkout / "core/src/test/java/org/apache/calcite/tools/PlannerTest.java"
).read_text(encoding="utf-8")
upstream = upstream.split("void testThreeWayJoinWithJoinAssociate()", 1)[1]
probe = (case / "PlannerOrderCheck.java").read_text(encoding="utf-8")
for field in ("sql", "expected"):
    require(
        literal(upstream, field) == literal(probe, field.upper()), "Different " + field
    )
require("assertEquals(EXPECTED, plan)" in probe, "Missing exact plan assertion")
print(
    "The three-table SQL and expected plan literals match PlannerTest.testThreeWayJoinWithJoinAssociate."
)
orders = []
matrices = []
for side in ("base", "after"):
    report = (order / (side + ".log")).read_text(encoding="utf-8")
    records = sorted(line for line in report.splitlines() if line.startswith("ORDER "))
    require(
        records == (order / (side + ".orders")).read_text().splitlines(),
        "Order log mismatch",
    )
    require(
        [s.split()[1] for s in records] == ["ORIGINAL", "REQUESTED", "SQL_ORDER_BY"],
        "Order coverage",
    )
    require(
        "3 tests successful" in report and "0 tests failed" in report,
        "Order tests failed",
    )
    for line in records:
        _, name, required, delivered, winner, cumulative = line.split()
        require(
            required
            == "required=ENUMERABLE." + ("[]" if name == "ORIGINAL" else "[2]"),
            "Required order",
        )
        require(delivered == "delivered=ENUMERABLE.[2]", "Delivered order")
        for part, label in ((winner, "winner"), (cumulative, "cumulative")):
            key, value = part.split("=")
            costs = value.split(",")
            require(
                key == label
                and len(costs) == 3
                and all(math.isfinite(float.fromhex(s)) for s in costs),
                "Invalid cost",
            )
    orders.append(records)
    matrix = (replay / side / "matrix.log").read_text(encoding="utf-8")
    rows = [s.split() for s in matrix.splitlines() if " cost=" in s]
    matrices.append({row[0]: dict(pair.split("=") for pair in row[1:]) for row in rows})
    lines = (replay / side / "chain.log").read_text(encoding="utf-8").splitlines()
    (memo,) = (s for s in lines if s.startswith("  MEMO "))
    stats = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", memo)}
    require(
        stats["sortsFromSortedInput"] <= stats["enforcers"] <= stats["rels"],
        "Impossible memo counts",
    )
    require(
        stats["sortsFromSortedInput"] == (56792 if side == "base" else 2585),
        "Unexpected recorded sort count",
    )
require(orders[0] == orders[1], "Different root traits or exact costs")
print(
    "On each side all three order tests passed. Required and delivered traits and both hexadecimal cost triples agree across sides."
)
a, b = matrices
require(a.keys() == b.keys() and len(a) == 13, "Invalid matrix")
require(
    all(a[q][k] == b[q][k] for q in a for k in ("cost", "cpu", "sets")),
    "Changed matrix cost",
)
for key in ("rels", "subsets", "enforcers"):
    delta = {q: int(b[q][key]) - int(a[q][key]) for q in a}
    print(
        key,
        "lower",
        sum(v < 0 for v in delta.values()),
        "same",
        sum(v == 0 for v in delta.values()),
        "higher",
        [q for q, v in delta.items() if v > 0],
    )
print(
    "The two chain logs record 56,792 and 2,585 sorts over ordered inputs. Both totals are within their respective enforcer counts."
)
