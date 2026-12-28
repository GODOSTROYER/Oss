#!/usr/bin/env python3
"""Fills benchmarks/candidate/arrow-rs-sort-sliced.template.md from the raw results.

Every table is computed here from the files under raw-results/arrow-rs-sort-sliced/.
Placeholders are written @@NAME@@. Prose placeholders (the ones ending in _READING, and
SLOWER_LIST) are taken from arrow-rs-sort-sliced.prose.md next to the template, where each
section starts with a line "@@NAME@@". The script stops if a placeholder is left unfilled.

Usage: fill_report.py [--check]   (run from anywhere; paths are relative to this file)
"""
import argparse
import glob
import os
import random
import re
import statistics
from pathlib import Path

from report_data import change, paired_counts, read_criterion, read_harness, read_mre, require, tsv

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
RAW = os.path.join(BENCH, "raw-results", "arrow-rs-sort-sliced")
CRIT = os.path.join(RAW, "criterion-list")
HARN = os.path.join(RAW, "harness")
TEMPLATE = os.path.join(BENCH, "candidate", "arrow-rs-sort-sliced.template.md")
PROSE = os.path.join(BENCH, "candidate", "arrow-rs-sort-sliced.prose.md")
OUT = os.path.join(BENCH, "candidate", "arrow-rs-sort-sliced.md")


def n(x):
    return f"{x:,}"


def fmt_ns(ns):
    for unit, f in (("s", 1e9), ("ms", 1e6), ("us", 1e3)):
        if ns >= f:
            v = ns / f
            return f"{v:.3g} {unit}" if v >= 100 else f"{v:.2f} {unit}"
    return f"{ns:.0f} ns"


def fmt_us(us):
    if us >= 1000:
        return f"{us / 1000:.2f} ms"
    if us >= 10:
        return f"{us:.1f} us"
    return f"{us:.2f} us"


# ---- criterion -------------------------------------------------------------------------
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check", action="store_true", help="verify the report without writing files")
args = parser.parse_args()
meta, crit, titles = read_criterion(CRIT)
require(meta["args"]["rounds"] == 10, "expected ten rounds for the archived report")
tim = read_harness(HARN, meta["commits"])
order = list(tim)


def crit_key(name):
    t = titles[name]
    new = "2^12" in t and ("[4]" in t or "[0-8]" in t)
    return (0 if new else 1, t.replace("sort sliced ", "sort "), 0 if "sliced" in t else 1)


rng = random.Random(12345)
intervals = ["| Benchmark | Baseline median (min to max) | Proposed median (min to max) | Ratio, median | "
             "Bootstrap 95% interval | Rounds slower |", "|---|---|---|---|---|---|"]
for name in sorted(crit):  # same order as rounds.py, so the random stream matches it
    b, c = crit[name]["base"], crit[name]["cand"]
    rounds = sorted(set(b) & set(c))
    ratios = [c[r] / b[r] for r in rounds]
    boots = sorted(statistics.median(rng.choices(ratios, k=len(ratios))) for _ in range(10000))
    crit[name]["row"] = (
        f"| `{titles[name]}` | {fmt_ns(statistics.median(b.values()))} ({fmt_ns(min(b.values()))} to "
        f"{fmt_ns(max(b.values()))}) | {fmt_ns(statistics.median(c.values()))} ({fmt_ns(min(c.values()))} to "
        f"{fmt_ns(max(c.values()))}) | {statistics.median(ratios):.4f} | {boots[249]:.4f} to {boots[9749]:.4f} | "
        f"{sum(1 for x in ratios if x > 1)} of {len(ratios)} |")
intervals += [crit[name]["row"] for name in sorted(crit, key=crit_key)]

pr = ["| Workload | Baseline | Proposed | Change | Variability (per-round change, min to max) |", "|---|---|---|---|---|"]
for name in sorted(crit, key=crit_key):
    b, c = crit[name]["base"], crit[name]["cand"]
    rounds = sorted(set(b) & set(c))
    ratios = [c[r] / b[r] for r in rounds]
    pr.append(f"| `{titles[name]}` | {fmt_ns(statistics.median(b[r] for r in rounds))} | "
              f"{fmt_ns(statistics.median(c[r] for r in rounds))} | {change(statistics.median(ratios))} | "
              f"{change(min(ratios))} to {change(max(ratios))} |")

loads = [float(r["load_before"][0]) for r in meta["runs"]]
loads += [float(open(f).read().split()[0]) for f in glob.glob(os.path.join(HARN, "timing-*.load"))]


# ---- allocations -----------------------------------------------------------------------
base_rows = tsv(os.path.join(HARN, "alloc-base.tsv"))
cand_rows = tsv(os.path.join(HARN, "alloc-cand.tsv"))
ab = {r[0]: r for r in base_rows}
require(len(ab) == len(base_rows) == 33 and list(ab) == [row[0] for row in cand_rows],
        "incomplete or duplicate allocation cases")
alloc = ["| Input | Baseline bytes | Proposed bytes | Allocations, baseline to proposed |", "|---|---|---|---|"]
for name, bytes_c, count_c in cand_rows:
    alloc.append(f"| `{name}` | {n(int(ab[name][1]))} | {n(int(bytes_c))} | {ab[name][2]} to {count_c} |")

# ---- instructions ----------------------------------------------------------------------
ROWS = 4096
SHAPES = {"i64": "<i64>[0-8]", "i64-nullrows": "<i64>[0-8], 10% null rows", "i64-nullelems": "<i64>[0-8], 10% null elements",
          "sorted1": "<i64>[1], sorted child", "bool1": "<bool>[1]"}
def instruction_tables(root):
    regular = {(f"{kind}-{shape}",) for kind in ("list", "view") for shape in SHAPES}
    small = {(kind, rows) for kind in ("list", "view") for rows in ("1", "8", "64")}
    instr = ["| Input, 4,096 rows, unsliced | Baseline | Proposed | Added per call | Added per row | Change |",
             "|---|---|---|---|---|---|"]
    for (case,), v in paired_counts(root / "instructions.tsv", regular).items():
        kind, shape = case.split("-", 1)
        d = v["cand"] - v["base"]
        instr.append(f"| `{'List' if kind == 'list' else 'ListView'}{SHAPES[shape]}` | {n(v['base'])} | {n(v['cand'])} | "
                     f"{n(d)} | {d / ROWS:.1f} | {d / v['base'] * 100:+.2f}% |")

    tiny = ["| Input, unsliced | Baseline | Proposed | Added per call | Change |", "|---|---|---|---|---|"]
    for (kind, rows), v in paired_counts(root / "instructions-tiny.tsv", small).items():
        d = v["cand"] - v["base"]
        tiny.append(f"| `{'List' if kind == 'list' else 'ListView'}<i64>[0-8], {rows} row{'s' if rows != '1' else ''}` | "
                    f"{n(v['base'])} | {n(v['cand'])} | {n(d)} | {d / v['base'] * 100:+.1f}% |")
    return "\n".join(instr), "\n".join(tiny)


instr, tiny_table = instruction_tables(Path(HARN))
single, tiny_single = instruction_tables(Path(RAW) / "harness-one-codegen-unit")

# How the form of the code was chosen. Two earlier comparisons, same method, same inputs.
# 1: range over valid rows through the index list ("final") against all rows straight from
#    the buffers ("vall"), measured on the first candidate.
# 2: indexing through OffsetBuffer / ScalarBuffer ("v3") against plain slices ("w1" for
#    lists, "w2" for lists and list views), measured on version 3.
var1, var2 = {}, {}
for v, case, ir in tsv(os.path.join(RAW, "superseded", "variants-instructions.tsv")):
    var1.setdefault(case, {})[v] = int(ir)
for v, case, ir in tsv(os.path.join(RAW, "variants-v4-instructions.tsv")):
    var2.setdefault(case, {})[v] = int(ir)
variant = ["| Input, 4,096 rows, not sliced | Baseline | Valid rows through the index list | "
           "All rows, buffers indexed through their wrappers (version 3) | All rows, buffers as plain slices (version 4) |",
           "|---|---|---|---|---|"]
for case in var2:
    base = var1[case]["base"]
    add = lambda x: f"+{n(x - base)} ({(x - base) / ROWS:.1f} per row)"
    kind, shape = case.split("-", 1)
    first = add(var1[case]["final"]) if kind == "view" else "same as the next column"
    variant.append(f"| `{'List' if kind == 'list' else 'ListView'}{SHAPES[shape]}` | {n(base)} | {first} | "
                   f"{add(var2[case]['v3'])} | {add(var2[case]['w2'])} |")

# ---- timing harness --------------------------------------------------------------------
def trow(name):
    b, c = tim[name]["base"], tim[name]["cand"]
    rounds = sorted(set(b) & set(c))
    ratios = [c[r] / b[r] for r in rounds]
    return (f"| `{name}` | {fmt_us(statistics.median(b.values()))} | {fmt_us(statistics.median(c.values()))} | "
            f"{statistics.median(ratios):.3f} ({min(ratios):.3f} to {max(ratios):.3f}) | "
            f"{fmt_us(min(b.values()))} / {fmt_us(min(c.values()))} |")


head = ["| Input | Baseline | Proposed | Proposed / baseline per round, median (min to max) | Fastest medians, baseline / proposed |",
        "|---|---|---|---|---|"]
REPEAT = ", one input repeated"


def table(pick, strip=""):
    rows = [trow(x).replace(strip, "") for x in order if pick(x)]
    return "\n".join(head + rows)


big_t = table(lambda x: x.startswith("unsliced ") and "rows=262144" in x, "unsliced ")
rot_t = table(lambda x: x.startswith("unsliced ") and "rows=4096" in x and REPEAT not in x, "unsliced ")
rep_t = table(lambda x: x.startswith("unsliced ") and REPEAT in x, "unsliced ")
tiny_t = table(lambda x: x.startswith("tiny ") or x.startswith("taken "))
minify = table(lambda x: x.startswith("slice ")).split("\n")
rounds_n = len({r for d in tim.values() for r in d["base"]})

mre = ["| Run | Whole array, 1 call | Same rows, 32 slices |", "|---|---|---|"]
pairs = read_mre(os.path.join(RAW, "reproducer-arrow-60.2.0.txt"))
mre += [f"| {i + 1} | {w} | {s} |" for i, (w, s) in enumerate(pairs)]

fills = {
    "BASE_COMMIT": meta["commits"]["base"][:8],
    "CAND_COMMIT": meta["commits"]["cand"][:8],
    "STARTED": meta["started"][11:16],
    "LOAD_MIN": f"{min(loads):.2f}",
    "LOAD_MAX": f"{max(loads):.2f}",
    "CRITERION_PR_TABLE": "\n".join(pr),
    "CRITERION_INTERVALS": "\n".join(intervals),
    "ALLOC_TABLE": "\n".join(alloc),
    "INSTR_TABLE": instr,
    "INSTR_SINGLE": single,
    "TINY_SINGLE": tiny_single,
    "VARIANT_TABLE": "\n".join(variant),
    "HARNESS_BIG": big_t,
    "HARNESS_ROTATING": rot_t,
    "HARNESS_REPEATED": rep_t,
    "HARNESS_TINY": tiny_t,
    "HARNESS_ROUNDS": str(rounds_n),
    "TINY_INSTR_TABLE": tiny_table,
    "MINIFY_TABLE": "\n".join(minify),
    "MRE_TABLE": "\n".join(mre),
}
for part in re.split(r"(?m)^(?=@@[A-Z_]+@@$)", Path(PROSE).read_text()):
    m = re.match(r"@@([A-Z_]+)@@\n", part)
    if m:
        key, value = m.group(1), part[m.end():].strip()
        require(key not in fills and value, f"duplicate or empty prose section {key}")
        fills[key] = value

text = Path(TEMPLATE).read_text()
for key, value in fills.items():
    text = text.replace(f"@@{key}@@", value)
left = sorted(set(re.findall(r"@@[A-Z_]+@@", text)))
require(not left, f"unfilled placeholders: {left}")

if args.check:
    require(Path(OUT).read_text() == text, "report is stale, run fill_report.py")
    print("Verified", OUT)
else:
    Path(OUT).write_text(text)
    print("Wrote", OUT)
