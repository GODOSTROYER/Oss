#!/usr/bin/env python3
"""Fills benchmarks/candidate/arrow-rs-sort-sliced.template.md from the raw results.

Every table is computed here from the files under raw-results/arrow-rs-sort-sliced/.
Placeholders are written @@NAME@@. Prose placeholders (the ones ending in _READING, and
SLOWER_LIST) are taken from arrow-rs-sort-sliced.prose.md next to the template, where each
section starts with a line "@@NAME@@". The script stops if a placeholder is left unfilled.

Usage: fill_report.py   (run from anywhere; paths are relative to this file)
"""
import glob
import json
import os
import random
import re
import statistics
import subprocess
import sys
import time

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
meta = json.load(open(os.path.join(CRIT, "meta.json")))
for side, dirty in meta.get("uncommitted", {}).items():
    if dirty:
        sys.exit(f"{side} worktree had uncommitted changes: {dirty}")
crit, titles = {}, {}
for rnd in sorted(d for d in os.listdir(CRIT) if d.startswith("round")):
    for side in ("base", "cand"):
        root = os.path.join(CRIT, rnd, side)
        for dp, _dn, fn in os.walk(root):
            if "estimates.json" in fn:
                name = os.path.relpath(dp, root)
                est = json.load(open(os.path.join(dp, "estimates.json")))
                crit.setdefault(name, {}).setdefault(side, {})[rnd] = est["median"]["point_estimate"]
                titles[name] = json.load(open(os.path.join(dp, "benchmark.json")))["title"]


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
    p = lambda r: f"{(r - 1) * 100:+.1f}%"
    pr.append(f"| `{titles[name]}` | {fmt_ns(statistics.median(b[r] for r in rounds))} | "
              f"{fmt_ns(statistics.median(c[r] for r in rounds))} | {p(statistics.median(ratios))} | "
              f"{p(min(ratios))} to {p(max(ratios))} |")

loads = [float(r["load_before"][0]) for r in meta["runs"]]
loads += [float(open(f).read().split()[0]) for f in glob.glob(os.path.join(HARN, "timing-*.load"))]
last = max(os.path.getmtime(f) for f in glob.glob(os.path.join(HARN, "timing-*.tsv")))

# ---- allocations -----------------------------------------------------------------------
def tsv(path):
    return [line.rstrip("\n").split("\t") for line in open(path)]


ab = {r[0]: r for r in tsv(os.path.join(HARN, "alloc-base.tsv"))}
alloc = ["| Input | Baseline bytes | Proposed bytes | Allocations, baseline to proposed |", "|---|---|---|---|"]
for name, bytes_c, count_c in tsv(os.path.join(HARN, "alloc-cand.tsv")):
    alloc.append(f"| {name} | {n(int(ab[name][1]))} | {n(int(bytes_c))} | {ab[name][2]} to {count_c} |")

# ---- instructions ----------------------------------------------------------------------
ROWS = 4096
SHAPES = {"i64": "<i64>[0-8]", "i64-nullrows": "<i64>[0-8], 10% null rows", "i64-nullelems": "<i64>[0-8], 10% null elements",
          "sorted1": "<i64>[1], sorted child", "bool1": "<bool>[1]"}
ins = {}
for side, case, ir in tsv(os.path.join(HARN, "instructions.tsv")):
    ins.setdefault(case, {})[side] = int(ir)
instr = ["| Input, 4,096 rows, not sliced | Baseline | Proposed | Added per call | Added per row | Change |",
         "|---|---|---|---|---|---|"]
for case, v in ins.items():
    kind, shape = case.split("-", 1)
    d = v["cand"] - v["base"]
    instr.append(f"| {'List' if kind == 'list' else 'ListView'}{SHAPES[shape]} | {n(v['base'])} | {n(v['cand'])} | "
                 f"{n(d)} | {d / ROWS:.1f} | {d / v['base'] * 100:+.2f}% |")

tiny = {}
for side, kind, rows, ir in tsv(os.path.join(HARN, "instructions-tiny.tsv")):
    tiny.setdefault((kind, int(rows)), {})[side] = int(ir)
tiny_table = ["| Input, not sliced | Baseline | Proposed | Added per call | Change |", "|---|---|---|---|---|"]
for (kind, rows), v in tiny.items():
    d = v["cand"] - v["base"]
    tiny_table.append(f"| {'List' if kind == 'list' else 'ListView'}<i64>[0-8], {rows} row{'s' if rows > 1 else ''} | "
                      f"{n(v['base'])} | {n(v['cand'])} | {n(d)} | {d / v['base'] * 100:+.1f}% |")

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
    variant.append(f"| {'List' if kind == 'list' else 'ListView'}{SHAPES[shape]} | {n(base)} | {first} | "
                   f"{add(var2[case]['v3'])} | {add(var2[case]['w2'])} |")

# ---- timing harness --------------------------------------------------------------------
tim, order = {}, []
for f in sorted(glob.glob(os.path.join(HARN, "timing-*-*.tsv"))):
    side, rnd = re.match(r"timing-(base|cand)-(\d+)\.tsv", os.path.basename(f)).groups()
    for name, med, _mn, _n in tsv(f):
        if name not in tim:
            tim[name] = {"base": {}, "cand": {}}
            order.append(name)
        tim[name][side][int(rnd)] = float(med)


def trow(name):
    b, c = tim[name]["base"], tim[name]["cand"]
    rounds = sorted(set(b) & set(c))
    ratios = [c[r] / b[r] for r in rounds]
    return (f"| {name} | {fmt_us(statistics.median(b.values()))} | {fmt_us(statistics.median(c.values()))} | "
            f"{statistics.median(ratios):.3f} ({min(ratios):.3f} to {max(ratios):.3f}) |")


head = ["| Input | Baseline | Proposed | Proposed / baseline per round: median (min to max) |", "|---|---|---|---|"]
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
lines = open(os.path.join(RAW, "reproducer-arrow-60.2.0.txt")).read().split("\n")
whole = [l.split(": ")[1] for l in lines if l.startswith("whole array")]
sliced = [l.split(": ")[1] for l in lines if l.startswith("same rows")]
mre += [f"| {i + 1} | {w} | {s} |" for i, (w, s) in enumerate(zip(whole, sliced))]

fills = {
    "BASE_COMMIT": meta["commits"]["base"][:8],
    "CAND_COMMIT": meta["commits"]["cand"][:8],
    "STARTED": meta["started"][11:16],
    "FINISHED": time.strftime("%H:%M", time.gmtime(last)),
    "LOAD_MIN": f"{min(loads):.2f}",
    "LOAD_MAX": f"{max(loads):.2f}",
    "CRITERION_PR_TABLE": "\n".join(pr),
    "CRITERION_INTERVALS": "\n".join(intervals),
    "ALLOC_TABLE": "\n".join(alloc),
    "INSTR_TABLE": "\n".join(instr),
    "VARIANT_TABLE": "\n".join(variant),
    "HARNESS_BIG": big_t,
    "HARNESS_ROTATING": rot_t,
    "HARNESS_REPEATED": rep_t,
    "HARNESS_TINY": tiny_t,
    "HARNESS_ROUNDS": str(rounds_n),
    "TINY_INSTR_TABLE": "\n".join(tiny_table),
    "MINIFY_TABLE": "\n".join(minify),
    "MRE_TABLE": "\n".join(mre),
}
if os.path.exists(PROSE):
    for part in re.split(r"(?m)^(?=@@[A-Z_]+@@$)", open(PROSE).read()):
        m = re.match(r"@@([A-Z_]+)@@\n", part)
        if m:
            fills[m.group(1)] = part[m.end():].strip()

text = open(TEMPLATE).read()
text = text.replace("Generated from `arrow-rs-sort-sliced.template.md` by",
                    "Generated from `arrow-rs-sort-sliced.template.md` and `arrow-rs-sort-sliced.prose.md` by")
for k, v in fills.items():
    text = text.replace(f"@@{k}@@", v)
left = sorted(set(re.findall(r"@@[A-Z_]+@@", text)))
open(OUT, "w").write(text)
for name in ("CRITERION_PR_TABLE", "INSTR_TABLE"):
    open(os.path.join(RAW, name.lower().replace("_", "-") + ".md"), "w").write(fills[name] + "\n")
print("written", OUT)
if left:
    sys.exit("unfilled placeholders: " + ", ".join(left))
