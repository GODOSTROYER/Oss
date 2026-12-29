"""Check paired.py output for 52 Vortex fixtures and two strategies per fixture.

Use Python 3.10 or newer. A CSV row describes one fixture. Its predicted dispatch
comes from the revised guard. Ratios are paired after/base times. Check recorder
provenance separately. A raw timing file cannot identify the measured binaries.
"""

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from statistics import median

PROBE = "4e51d3079bfb9f04e8cfaf9d2adca185c7634996492ca7b0983de792ca0cf44d"
PATCH = "3083c933e5ca88a1acb31c0beb3fdd06192950a32c3494aaaca129f62f5745a4"
SHAPES = [
    ("16x", 65536, 4096),
    ("2x", 65536, 32768),
    ("plus1", 32769, 32768),
    ("equal", 32768, 32768),
    ("half", 16384, 32768),
    ("16x", 1024, 64),
    ("plus1", 65, 64),
    ("equal", 64, 64),
]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def distinct_fields(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON field")
    return result


def variants(shape):
    yield f"for_{shape}", "FoR"
    yield f"for_{shape}_nn", "FoR"
    if shape == "16x":
        yield "primitive_control_nn", "Primitive"
        yield "for_16x_valid", "FoR"
        yield "for_16x_dense", "FoR"
        yield "bitpacked_control", "BitPacked"
        yield "primitive_control_dense", "Primitive"
        yield "for_16x_both_nulls", "FoR"
    if shape in ("16x", "plus1"):
        yield f"zigzag_{shape}", "ZigZag"
        yield f"zigzag_{shape}_nn", "ZigZag"
        yield f"alp_{shape}_nn", "ALP"
        yield f"alp_{shape}", "ALP"
        yield f"alp_patched_{shape}", "ALP-patched"
        yield f"alprd_{shape}", "ALP-RD"


def keys(count, size):
    state = 0x9E3779B97F4A7C15
    mask = (1 << 64) - 1
    for _ in range(count):
        state ^= (state << 13) & mask
        state ^= state >> 7
        state ^= (state << 17) & mask
        yield state % size


def fixtures():
    for shape, n, size in SHAPES:
        dense = list(keys(n, size))
        nullable = [key for i, key in enumerate(dense) if i % 200 != 13]
        for stem, codec in variants(shape):
            name = ("small_" if size == 64 else "") + stem
            codes = (
                "plain"
                if stem.endswith("_dense")
                else "packed"
                if stem.endswith("_nn")
                else "nullable-all-valid"
                if stem.endswith("_valid")
                else "nullable"
            )
            selected = nullable if codes == "nullable" else dense
            distinct = set(selected)
            value_nulls = selected.count(7) if stem.endswith("_both_nulls") else 0
            patch = codec == "ALP-patched"
            # Among these fixtures only _nn codes are noncanonical, unsigned,
            # nonnullable and free of fallible scalar expressions. The _valid
            # inputs are nullable even though their masks contain no nulls.
            changed = (
                n > size and codes != "packed"
                and codec in {"FoR", "ZigZag", "ALP", "ALP-patched"}
            )
            yield {
                "name": name,
                "codec": codec,
                "shape": shape,
                "rows": n,
                "values": size,
                "codes": codes,
                "null_codes": n - len(selected),
                "distinct_codes": len(distinct),
                "value_null_hits": value_nulls,
                "output_nulls": n - len(selected) + value_nulls,
                "alp_outliers": len(range(7, size, 50)) if patch else 0,
                "distinct_alp_outliers": sum(i % 50 == 7 for i in distinct)
                if patch
                else 0,
                "alp_outlier_hits": sum(i % 50 == 7 for i in selected) if patch else 0,
                "ordinary_expected": "defer" if changed else "unchanged",
                "staged_block_eligible": int(codes == "packed"),
            }


def labels(cases):
    return [f"{c['name']}{suffix}" for c in cases for suffix in ("", "_staged")]


def validate(data, cases, rounds):
    expected = labels(cases)
    require(len(set(expected)) == len(expected) == 104, "fixture table")
    require(set(data) == {"rows", "summary"}, "unexpected fields")
    rows = data["rows"]
    require(len(rows) == rounds and rounds > 0 and rounds % 2 == 0, "wrong pair count")
    for i, pair in enumerate(rows):
        order = ["after", "base"] if i % 2 else ["base", "after"]
        require(list(pair) == order, f"pair {i + 1} side order")
        for side, values in pair.items():
            require(
                list(values) == expected, f"pair {i + 1} {side} workload names or order"
            )
            require(
                all(
                    type(x) in (float, int) and math.isfinite(x) and x > 0
                    for x in values.values()
                ),
                f"pair {i + 1} {side} invalid time",
            )
    require(list(data["summary"]) == expected, "summary names or order")
    for case in cases:
        for strategy, suffix in (("ordinary", ""), ("staged", "_staged")):
            key = case["name"] + suffix
            a = [r["base"][key] for r in rows]
            b = [r["after"][key] for r in rows]
            ratios = [after / base for base, after in zip(a, b, strict=True)]
            require(all(math.isfinite(r) and r > 0 for r in ratios), f"invalid ratio {key}")
            summary = {
                "base": median(a),
                "after": median(b),
                "ratio": median(ratios),
                "min": min(ratios),
                "max": max(ratios),
                "higher": sum(x > 1 for x in ratios),
            }
            saved = data["summary"][key]
            require(
                saved == summary
                and all(type(v) in (int, float) for v in saved.values()),
                f"inconsistent summary {key}",
            )
            case.update({strategy + "_" + k: v for k, v in summary.items()})
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "measurements", type=Path, nargs="?", help="omit to print fixture details only"
    )
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--probe", type=Path, action="append", default=[])
    parser.add_argument("--patch", type=Path, help="check the revised patch fingerprint")
    args = parser.parse_args()
    if args.patch:
        require(
            hashlib.sha256(args.patch.read_bytes()).hexdigest() == PATCH,
            "unexpected patch, expected the revised nonnullable-code guard",
        )
    for path in args.probe:
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == PROBE,
            f"unexpected probe {path}",
        )
    cases = list(fixtures())
    require(len(cases) == 52 and sum(c["ordinary_expected"] == "defer" for c in cases) == 23,
            "expected 23 predicted deferrals and 29 controls")
    if args.measurements:
        data = json.loads(
            args.measurements.read_text(), object_pairs_hook=distinct_fields
        )
        validate(data, cases, args.rounds)
        print(
            f"Verified {args.rounds} pairs, 104 ordered measurements per process and 104 summaries",
            file=sys.stderr,
        )
    output = csv.DictWriter(sys.stdout, list(cases[0]), lineterminator="\n")
    output.writeheader()
    output.writerows(cases)
    for expected in ("defer", "unchanged"):
        group = [r for r in cases if r["ordinary_expected"] == expected]
        print(
            f"{len(group)} ordinary predicted {expected}, {sum(r['values'] == 64 for r in group)} small",
            file=sys.stderr,
        )
        if args.measurements:
            for s in ("ordinary", "staged"):
                lower = sum(r[s + "_max"] < 1 for r in group)
                higher = sum(r[s + "_min"] > 1 for r in group)
                print(
                    f"  {s} lower in all pairs {lower}, higher in all {higher}, "
                    f"mixed or tied {len(group) - lower - higher}",
                    file=sys.stderr,
                )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, AttributeError, OverflowError, TypeError, KeyError, OSError) as exc:
        sys.exit(f"Invalid input: {exc}")
