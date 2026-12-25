"""How long does one large no-codec v2 chunk write/read block zarr's shared event loop? Heartbeat coroutine every 0.5 ms on the zarr loop; report max gap."""
import asyncio, time, sys, warnings, statistics as s
warnings.filterwarnings("ignore")
import numpy as np, zarr
from zarr.core.sync import _get_loop
lp = _get_loop()
def run(op, reps=7):
    out = []
    for _ in range(reps):
        gaps = []; stop = False
        async def beat():
            last = time.perf_counter()
            while not stop:
                await asyncio.sleep(0.0005); n = time.perf_counter(); gaps.append(n - last); last = n
        f = asyncio.run_coroutine_threadsafe(beat(), lp); time.sleep(0.01); gaps.clear()
        t = time.perf_counter(); op(); el = time.perf_counter() - t; time.sleep(0.005); stop = True; f.result()
        out.append((max(gaps) * 1e3, el * 1e3))
    return s.median(o[0] for o in out), min(o[0] for o in out), s.median(o[1] for o in out)
print(sys.argv[1])
for fmt, order, side in ((2,"C",512),(2,"C",2048),(2,"C",4096),(2,"F",512),(2,"F",2048),(2,"F",4096),(3,"C",4096)):
    kw = dict(order=order) if fmt == 2 else {}
    a = zarr.create_array(zarr.storage.MemoryStore(), shape=(side, side), chunks=(side, side), dtype="i4", zarr_format=fmt, compressors=None, filters=None, fill_value=0, **kw)
    data = np.arange(side * side, dtype="i4").reshape(side, side)
    w = run(lambda: a.__setitem__(slice(None), data)); r = run(lambda: a[:])
    print(f"  v{fmt} {order} {side*side*4/2**20:6.1f} MiB  write: max loop gap med {w[0]:7.1f} min {w[1]:7.1f} ms (op {w[2]:7.1f})   read: gap med {r[0]:6.1f} min {r[1]:6.1f} ms (op {r[2]:6.1f})")
