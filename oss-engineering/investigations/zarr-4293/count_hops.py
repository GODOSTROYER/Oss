"""Deterministic: count asyncio.to_thread calls per chunk for codec vs store work."""
import asyncio, sys, tempfile, collections, warnings
warnings.filterwarnings("ignore")
import numpy as np, zarr, numcodecs
real = asyncio.to_thread
C = collections.Counter()
async def counting(f, /, *a, **k):
    mod = getattr(f, "__module__", "") or type(getattr(f, "__self__", None)).__module__ or ""
    C["store" if "storage" in mod else "codec"] += 1
    return await real(f, *a, **k)
asyncio.to_thread = counting
N, CH = 100_000, 1000
nch = N // CH
data = np.arange(N, dtype="i4")
def cases():
    yield "v2 none", dict(zarr_format=2, compressors=None, filters=None)
    yield "v2 blosc", dict(zarr_format=2, compressors=numcodecs.Blosc(), filters=None)
    yield "v2 delta+blosc", dict(zarr_format=2, compressors=numcodecs.Blosc(), filters=[numcodecs.Delta("i4")])
    yield "v3 none", dict(zarr_format=3, compressors=None)
    yield "v3 zstd(default)", dict(zarr_format=3)
    yield "v3 blosc", dict(zarr_format=3, compressors=zarr.codecs.BloscCodec())
    yield "v3 shard(100 inner) zstd", dict(zarr_format=3, shards=(N,))
print(f"zarr {zarr.__version__}  {zarr.__file__}")
print(f"{'case':26} {'store':7} {'write codec/chunk':>18} {'write store/chunk':>18} {'read codec/chunk':>17} {'read store/chunk':>17}")
for name, kw in cases():
    for sk in ("memory", "local"):
        with tempfile.TemporaryDirectory() as d:
            st = zarr.storage.MemoryStore() if sk == "memory" else d
            a = zarr.create_array(st, shape=(N,), chunks=(CH,), dtype="i4", **kw)
            C.clear(); a[:] = data; w = dict(C)
            C.clear(); r = a[:]; rd = dict(C)
            assert np.array_equal(r, data)
        f = lambda d, k: d.get(k, 0) / nch
        print(f"{name:26} {sk:7} {f(w,'codec'):18.2f} {f(w,'store'):18.2f} {f(rd,'codec'):17.2f} {f(rd,'store'):17.2f}")
