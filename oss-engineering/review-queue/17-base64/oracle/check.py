"""Check the Base64 oracle's archived counts or summarize newly recorded CSVs."""

import argparse
import csv
import itertools
from pathlib import Path

TAILS = sum(7**n for n in range(5))
FAMILIES = {
    "single": TAILS + 2,  # Empty array and eA.
    "pair": TAILS * 5 + 2,
    "sliced": TAILS * 2,
    "hidden": TAILS * 2,
    "all_bytes": 5 * 256,
    "lengths": 22 * 3,
    "valid_pairs": 2 * 69**2,
    "valid_triples": 8**3,
    "dense": 3 * (11 * 2 + 10),
    "nulls": 11 * 2,
}
VARIANTS = ("base", "pr", "fixed", "fixed-pr")
ENGINES = ("standard", "unpadded", "url", "url_unpadded", "tolerant")
POLICIES = ("builtin", "strict")
HEADER = [
    "variant",
    "width",
    "engine",
    "policy",
    "family",
    "decoded",
    "first_error",
    "short_valid",
    "short_bad",
    "gap1",
    "gap2",
]


def check(root):
    # Offset widths, capacity policies and revisions must agree on the logical
    # output even when an old build reports an insufficient workspace.
    logical = {}
    for variant in VARIANTS:
        missing = set(itertools.product(("32", "64"), ENGINES, POLICIES, FAMILIES))
        scores = {}
        with (root / (variant + ".csv")).open(newline="") as f:
            rows = csv.reader(f)
            if next(rows) != HEADER:
                raise ValueError("wrong header")
            for mode, width, engine, policy, family, *fields in rows:
                key = width, engine, policy, family
                if mode != variant or key not in missing or not all(v.isdecimal() for v in fields):
                    raise ValueError(f"duplicate or malformed row {variant} {key}")
                missing.remove(key)
                ok, bad, lost, masked, one, two = map(int, fields)
                count = FAMILIES[family]
                if ok + bad + lost + masked != count or one + two > count:
                    raise ValueError(f"count mismatch {variant} {key}")
                if (policy == "builtin" or mode.startswith("fixed")) and (lost or masked):
                    raise ValueError(f"unexpected short-buffer result {variant} {key}")
                if family == "nulls" and ok != count:
                    raise ValueError(f"invalid hidden output {variant} {key}")
                if family.startswith("valid_") and (bad or masked or two):
                    raise ValueError(
                        f"unexpected failure or two-byte deficit on valid data {variant} {key}"
                    )
                if family == "single" and one + two:
                    raise ValueError("single row exceeded rounded estimate")
                record = ok, bad, lost, masked, one, two
                scores[key] = record
                sig = ok + lost, bad + masked, one, two
                if logical.setdefault((engine, family), sig) != sig:
                    raise ValueError(f"logical mismatch {variant} {key}")
        if missing:
            raise ValueError(f"{variant} missing {len(missing)} rows")
        for key, record in scores.items():
            if scores[("32",) + key[1:]] != record:
                raise ValueError(f"width disagreement {variant} {key}")
        if not variant.startswith("fixed"):
            for engine in ("unpadded", "url_unpadded", "tolerant"):
                ok, bad, lost, masked, one, two = scores["32", engine, "strict", "single"]
                if not (lost and masked):
                    raise ValueError(f"missing negative controls {variant} {engine}")
        ok, bad, lost, masked, one, two = map(sum, zip(*scores.values()))
        if not (one and two):
            raise ValueError("missing single-byte or two-byte estimate deficit")
        print(
            variant,
            "arrays",
            ok + bad + lost + masked,
            "decoded",
            ok,
            "input errors",
            bad,
            "short on valid",
            lost,
            "short on invalid",
            masked,
            "gap 1",
            one,
            "gap 2",
            two,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).parent)
    check(parser.parse_args().root)
