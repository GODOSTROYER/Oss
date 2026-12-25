"""Synthetic code location. N assets; KIND = none|time_window|cron ; CRON = cron string."""
import os, time
from datetime import timedelta
import dagster as dg
N = int(os.environ.get("N", "1000")); KIND = os.environ.get("KIND", "cron"); CRON = os.environ.get("CRON", "0 6 * * *")
def pol():
    if KIND == "cron": return dg.FreshnessPolicy.cron(deadline_cron=CRON, lower_bound_delta=timedelta(minutes=10))
    if KIND == "time_window": return dg.FreshnessPolicy.time_window(fail_window=timedelta(hours=24))
    return None
t = time.process_time()
def mk(i):
    kw = {} if KIND == "none" else {"freshness_policy": pol()}
    return dg.AssetSpec(key=["group", f"asset_{i}"], description="synthetic", metadata={"owner": "x", "i": i}, **kw)
specs = [mk(i) for i in range(N)]
if os.environ.get("LOAD_LOG"):
    with open(os.environ["LOAD_LOG"], "a") as f: f.write(f"{KIND},{CRON},{N},{time.process_time()-t:.3f}\n")
defs = dg.Definitions(assets=specs)
