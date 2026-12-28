"""Check chosen costs, rule firings, and memo sizes from the planner replay."""
import re
import sys
from pathlib import Path


def signature(path):
    queries = {}
    for line in path.read_text().splitlines():
        if " FAIL " in line:
            raise ValueError(line)
        if " cost=" in line:
            name, rows, cpu, *_ = line.split()
            if name in queries:
                raise ValueError(f"Duplicate query {name}")
            queries[name] = (rows, cpu)
    if len(queries) != 13:
        raise ValueError(f"Incomplete query matrix in {path}")
    return queries


def chain(path):
    text = path.read_text()
    if " ok\n" not in text or " FAIL " in text:
        raise ValueError(f"Planning did not succeed in {path}")
    cost, = re.findall(r"^  COST (.+)$", text, re.M)
    memo, = re.findall(r"^  MEMO (.+)$", text, re.M)
    counts = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", memo)}
    return cost, counts


def main(before, after):
    if signature(before / "matrix.log") != signature(after / "matrix.log"):
        raise ValueError("Plan cost mismatch in query matrix")
    cost, old = chain(before / "chain.log")
    new_cost, new = chain(after / "chain.log")
    if cost != new_cost or old["sets"] != new["sets"]:
        raise ValueError("The join cost or logical set count changed")
    for metric in ("rels", "subsets", "enforcers", "sortsFromSortedInput", "parentLinks"):
        print(metric, old[metric], new[metric])
    if new["sortsFromSortedInput"] or old["rels"] <= new["rels"]:
        raise ValueError("Expected fewer expressions and no redundant sort inputs")
    print("All 13 comparison queries and the four-table join kept their reported costs.")


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
