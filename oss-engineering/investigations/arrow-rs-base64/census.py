"""Census of crates.io crates that directly depend on arrow-cast: which call arrow_cast::base64?
Usage: python3 -I census.py WORKDIR   (downloads latest .crate files, reads them as data only)"""
import json, re, sys, tarfile, time, urllib.request, io
UA = {"User-Agent": "research-script"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
deps = {}
page = 1
while True:
    j = json.loads(get(f"https://crates.io/api/v1/crates/arrow-cast/reverse_dependencies?per_page=100&page={page}"))
    vers = {v["id"]: v for v in j["versions"]}
    for d in j["dependencies"]:
        v = vers[d["version_id"]]
        deps[v["crate"]] = (v["num"], d["kind"], d["downloads"])
    if page * 100 >= j["meta"]["total"]: break
    page += 1; time.sleep(1)
print("crates:", len(deps))
pat = re.compile(rb"arrow_cast::base64|cast::base64|b64_encode|b64_decode|arrow_cast::\{[^}]*base64")
hits = fail = own = 0
for c, (n, kind, dl) in sorted(deps.items(), key=lambda x: -x[1][2]):
    try:
        t = tarfile.open(fileobj=io.BytesIO(get(f"https://static.crates.io/crates/{c}/{c}-{n}.crate")), mode="r:gz")
    except Exception as e:
        fail += 1; print("FAIL", c, n, e); continue
    found, usesb64 = [], False
    for m in t:
        if m.isfile() and m.name.endswith(".rs"):
            b = t.extractfile(m).read()
            usesb64 |= b"base64::" in b
            for i, line in enumerate(b.split(b"\n"), 1):
                if pat.search(line): found.append(f"{m.name}:{i}: {line.strip().decode(errors='replace')[:140]}")
    own += usesb64
    if found:
        hits += 1; print("HIT", c, n, kind, dl); [print("   ", f) for f in found[:12]]
print("scanned", len(deps) - fail, "hits", hits, "crates with any base64:: path", own, "failed", fail)
