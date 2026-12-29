"""Compare two Vortex 12-pair runs. Requires the sibling verify_pairs.py and the v1 CSV."""
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from verify_pairs import PROBE, distinct_fields, fixtures, require, validate

V1 = "4c2be96cb47f4683354e34af8f8ec04c377a1956d126a2999d81d74657bf3207"
SWITCH = {"for_2x_nn"} | {
    f"{prefix}{codec}_{shape}_nn" for prefix in ("", "small_")
    for codec in ("for", "zigzag", "alp") for shape in ("16x", "plus1")
}


def load(path):
    data = json.loads(path.read_text(), object_pairs_hook=distinct_fields)
    cases = validate(data, list(fixtures()), 12)
    return data["rows"], cases


def compare(old, new, csv_path):
    rows1, cases1 = old
    rows2, cases2 = new
    with csv_path.open(newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == list(cases1[0]), "unexpected v1 CSV columns")
        saved = list(reader)
    require(len(cases1) == len(cases2) == len(saved) == 52, "fixture count")
    result = []
    for left, right, recorded in zip(cases1, cases2, saved, strict=True):
        name = left["name"]
        switched = name in SWITCH
        defer = right["ordinary_expected"] == "defer"
        require(not (switched and defer), f"unexpected v2 decision for {name}")
        first = dict(left, ordinary_expected="defer" if switched or defer else "unchanged")
        require(recorded == {k: str(v) for k, v in first.items()}, f"v1 CSV mismatch at {name}")
        for k in list(left)[:list(left).index("ordinary_base")]:
            require(left[k] == right[k], f"metadata mismatch at {name} {k}")
        a, b = left["ordinary_ratio"], right["ordinary_ratio"]
        group = "Switched" if switched else "Deferred both" if defer else "Control both"
        drift = right["ordinary_base"] / left["ordinary_base"] - 1
        wins = [sum(r["after"][name] < r["base"][name] for r in rows) for rows in (rows1, rows2)]
        result.append((name, group, a, b, 100 * (b - a), 100 * drift,
                       f"{wins[0]}/{left['ordinary_higher']}", f"{wins[1]}/{right['ordinary_higher']}"))
    require(Counter(r[1] for r in result) == {"Switched": 13, "Deferred both": 23, "Control both": 16},
            "dispatch groups differ")
    return result


def counts(values):
    return "/".join(str(sum(1 for x in values if (x > 0) - (x < 0) == sign)) for sign in (-1, 0, 1))


def report(rows, show_all):
    print("## Vortex ordinary execution, 12 pairs per run\n")
    print("Ratios are median after/base within each run. Δ pp is 100 × (v2 ratio − v1 ratio). "
          "Lower is faster. Baseline drift compares median base times only. The runs are independent. "
          "Dispatch groups are predictions. Staged timings are validated and excluded here.\n")
    print("| Group | Cases | v1 W/T/L | v2 W/T/L | Δ lower/tied/higher | Median Δ pp | Median base drift |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for g in ("Switched", "Deferred both", "Control both", "All"):
        sub = [r for r in rows if g == "All" or r[1] == g]
        a, b, delta, drift = ([r[i] for r in sub] for i in (2, 3, 4, 5))
        print(f"| {g} | {len(sub)} | {counts([x-1 for x in a])} | {counts([x-1 for x in b])} | "
              f"{counts(delta)} | {median(delta):+.2f} | {median(drift):+.1f}% |")
    print("\nW/T/L counts fixtures below, at or above their own base. "
          "Per-fixture W/L counts pairs, with ties omitted. A switch retains pushdown in v2.\n")
    print("| Input | Group | v1 ratio | v2 ratio | Δ pp | Base drift | v1 W/L | v2 W/L |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    switched = sorted((r for r in rows if r[1] == "Switched"), key=lambda r: r[4])
    for n, g, a, b, d, drift, w1, w2 in switched + [r for r in rows if r[1] != "Switched" and show_all]:
        print(f"| `{n}` | {g} | {a:.4f} | {b:.4f} | {d:+.2f} | {drift:+.1f}% | {w1} | {w2} |")
    for label, pred in [
        ("Switched cases already faster in v1", lambda r: r[2] < 1),
        ("Switched cases slower than baseline in v2", lambda r: r[3] > 1),
        ("Switched cases moving from faster to slower", lambda r: r[2] < 1 < r[3]),
    ]:
        print(f"\n{label} — " + (", ".join(f"`{r[0]}`" for r in switched if pred(r)) or "none"))
    control = max((r for r in rows if r[1] == "Control both"), key=lambda r: abs(r[4]))
    print(f"\nLargest absolute movement among the 16 stable controls was {control[4]:+.2f} pp "
          f"on `{control[0]}`. Do not attribute every movement to the guard.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v1", type=Path)
    parser.add_argument("v2", type=Path)
    parser.add_argument("--v1-csv", type=Path)
    parser.add_argument("--probe", action="append", type=Path, default=[])
    parser.add_argument("--all", action="store_true", help="show all 52 inputs")
    parser.add_argument("--self-check", action="store_true", help="require identical timing files")
    args = parser.parse_args()
    for path in args.probe:
        require(hashlib.sha256(path.read_bytes()).hexdigest() == PROBE, f"wrong probe {path}")
    require(hashlib.sha256(args.v1.read_bytes()).hexdigest() == V1, "wrong v1 twelve-pair file")
    old, new = load(args.v1), load(args.v2)
    identical = old[0] == new[0]
    require(identical == args.self_check, "identical paired observations require --self-check and vice versa")
    results = compare(old, new, args.v1_csv or args.v1.with_name("previous-pairs.csv"))
    if identical:
        require(all(r[4] == r[5] == 0 and r[6] == r[7] for r in results), "nonzero self-difference")
        print("PASS self-comparison of 52 fixtures. All differences and baseline drift are zero.")
    else:
        report(results, args.all)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError) as e:
        sys.exit(f"Invalid comparison input: {e}")
