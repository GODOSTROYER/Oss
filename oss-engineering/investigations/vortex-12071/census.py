"""Where do Dict arrays over encoded values come from in files written with default settings?

Writes each table with vortex.io.write (default strategy), reads it back WITHOUT decoding and
classifies every Dict node in the array tree by the encoding of its `values` child:
  shared   -> dictionary LAYOUT: values are wrapped in vortex.shared and are decoded once
  other    -> chunk-local Dict: goes through the take kernels of issue #12071
Usage: census.py OUTDIR
"""
import collections, re, sys, os
import duckdb, numpy as np, pyarrow as pa, vortex as vx

out = sys.argv[1]
ELEMENTWISE = ("fastlanes.for", "vortex.zigzag", "vortex.alp", "vortex.alprd", "fastlanes.delta", "vortex.widen")
LINE = re.compile(r"^(\s*)(\w+)?:? ?(vortex\.[\w.]+|fastlanes\.[\w.]+)\((.*?)\)")

def nodes(tree):
    """(depth, slot, encoding, len) for each array node of a display_tree dump."""
    for ln in tree.splitlines():
        m = re.match(r"^(\s*)([^:\s]+): ((?:vortex|fastlanes)\.[\w.]+)\((.*), len=(\d+)\)", ln)
        if m:
            yield len(m[1]), m[2], m[3], int(m[5]), ln.strip()

def classify(tree):
    ns = list(nodes(tree)); res = collections.Counter(); ex = {}
    for i, (d, slot, enc, n, ln) in enumerate(ns):
        if enc != "vortex.dict":
            continue
        for d2, slot2, enc2, n2, ln2 in ns[i + 1:]:
            if d2 <= d:
                break
            if slot2 == "values" and d2 == min(x[0] for x in ns[i + 1:] if x[0] > d):
                res[enc2] += 1
                ex.setdefault(enc2, []).append((n, n2))
                break
    return res, ex

def census(name, table):
    path = os.path.join(out, name + ".vortex")
    vx.io.write(table, path)
    f = vx.open(path)
    for col in table.column_names:
        tot, ex = collections.Counter(), {}
        nchunks = 0
        for chunk in f.scan([col]):
            nchunks += 1
            r, e = classify(chunk.display_tree())
            tot += r
            for k, v in e.items():
                ex.setdefault(k, []).extend(v)
        if tot:
            print(f"{name}.{col}: chunks={nchunks} dict_values={dict(tot)} rows/values e.g. { {k: v[:2] for k, v in ex.items()} }")
        else:
            print(f"{name}.{col}: chunks={nchunks} no dict")

def synth(n=400_000):
    r = np.random.default_rng(0)
    prices = np.round(r.uniform(1, 9000, 3000), 2)
    ids = r.integers(-10**12, 10**12, 5000)
    late = np.concatenate([r.integers(0, 10**12, n // 4), r.choice(ids, n - n // 4)])
    ts = r.integers(1_600_000_000_000_000, 1_700_000_000_000_000, 3000)
    lens = np.full(n // 8, 8)
    offs = np.concatenate([[0], np.cumsum(lens)]).astype("int32")
    cols = {
        "f64_lowcard": pa.array(r.choice(prices, n)),
        "i64_lowcard": pa.array(r.choice(ids, n)),
        "i64_late_lowcard": pa.array(late),
        "ts_lowcard": pa.array(r.choice(ts, n), pa.timestamp("us")),
    }
    lists = {"list_f64_lowcard": pa.ListArray.from_arrays(offs, pa.array(r.choice(prices, n))),
             "list_i64_lowcard": pa.ListArray.from_arrays(offs, pa.array(r.choice(ids, n))),
             "fsl_f64_lowcard": pa.FixedSizeListArray.from_arrays(pa.array(r.choice(prices, n)), 8)}
    return pa.table(cols), pa.table(lists)

a, b = synth()
census("synth", a); census("synth_nested", b)
try:
    con = duckdb.connect(); con.execute("CALL dbgen(sf=0.3)")
    for t in ("lineitem", "orders", "partsupp", "part"):
        census(t, con.sql(f"SELECT * FROM {t}").to_arrow_table())
    try:
        con = duckdb.connect(); con.execute("CALL dsdgen(sf=0.2)")
        for t in ("store_sales", "catalog_sales", "web_sales", "inventory", "item", "customer"):
            census(t, con.sql(f"SELECT * FROM {t}").to_arrow_table())
    except Exception as e:
        print("tpcds unavailable", str(e)[:200])
except Exception as e:
    print("tpch unavailable:", str(e)[:300])
