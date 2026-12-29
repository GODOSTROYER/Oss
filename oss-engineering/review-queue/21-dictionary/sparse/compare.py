"""Check sparse.rs log coverage and output one CSV row per verified case."""
import argparse
import csv
import sys
from itertools import product
from pathlib import Path

cases = tuple(product(("Utf8View", "Utf8"), (32768, 32769, 262144), (256, 257),
                      ("like-eq", "prefix", "ordered", "regex")))


def read(path):
    header, *rows = path.read_text().splitlines()
    if header != "type entries width predicate true_rows bytes":
        raise ValueError(path)
    results = {}
    for line in rows:
        kind, d, width, op, hits, count = line.split()
        key = (kind, int(d), int(width), op)
        if key in results or int(hits) != (0 if op == "like-eq" else 512) or int(count) <= 0:
            raise ValueError(line)
        results[key] = int(count)
    if set(results) != set(cases):
        raise ValueError(f"Missing or unexpected cases in {path}")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    results = {"base_bytes": read(args.base), "after_bytes": read(args.after)}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["storage", "entries", "width", "predicate", "true_rows", *results])
    for key in cases:
        hits = 0 if key[-1] == "like-eq" else 512
        writer.writerow([*key, hits, *(values[key] for values in results.values())])


if __name__ == "__main__":
    main()
