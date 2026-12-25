"""One process = one variant. Prints JSON medians. args: label fmt store chunkbytes reps"""
import sys, json, time, tempfile, statistics as s, warnings, gc
warnings.filterwarnings("ignore")
import numpy as np, zarr, numcodecs
import os, math, asyncio
if os.environ.get("FUSED"):
    zarr.config.set({"codec_pipeline.path": "zarr.core.codec_pipeline.FusedCodecPipeline"})
cut = int(os.environ.get("INLINE_BELOW", "0"))
if cut:  # prototype of option B: any codec runs inline when the decoded chunk is < cut bytes
    from zarr.codecs._v2 import V2Codec
    from zarr.codecs.zstd import ZstdCodec
    def wrap(cls, async_name, sync_name):
        orig = getattr(cls, async_name)
        async def f(self, x, spec):
            if math.prod(spec.shape) * (spec.dtype.item_size or 1) < cut:
                return getattr(self, sync_name)(x, spec)
            return await orig(self, x, spec)
        setattr(cls, async_name, f)
    for c in (V2Codec, ZstdCodec):
        wrap(c, "_decode_single", "_decode_sync"); wrap(c, "_encode_single", "_encode_sync")
label, case, sk, cb, reps = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
total = int(sys.argv[6]) if len(sys.argv) > 6 else 4_000_000   # bytes
order = "F" if case.endswith("F") else "C"
kw = {"v2none": dict(zarr_format=2, compressors=None, filters=None),
      "v2noneF": dict(zarr_format=2, compressors=None, filters=None, order="F"),
      "v2blosc": dict(zarr_format=2, compressors=numcodecs.Blosc(), filters=None),
      "v3none": dict(zarr_format=3, compressors=None),
      "v3zstd": dict(zarr_format=3)}[case]
n = max(cb // 4, 1); nch = max(total // cb, 1)
if case == "v2noneF":
    side = int(round(n ** 0.5)); shape = (side, side * nch); chunks = (side, side)
else:
    shape = (n * nch,); chunks = (n,)
data = (np.arange(np.prod(shape), dtype="i4") % 1000).reshape(shape)
with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
    st = zarr.storage.MemoryStore() if sk == "memory" else d
    a = zarr.create_array(st, shape=shape, chunks=chunks, dtype="i4", **kw)
    a[:] = data; assert np.array_equal(a[:], data)
    W, R, WC, RC = [], [], [], []
    for _ in range(reps):
        gc.collect()
        c = time.process_time(); t = time.perf_counter(); a[:] = data; W.append(time.perf_counter() - t); WC.append(time.process_time() - c)
        c = time.process_time(); t = time.perf_counter(); a[:]; R.append(time.perf_counter() - t); RC.append(time.process_time() - c)
print(json.dumps(dict(label=label, case=case, store=sk, chunk=cb, nch=nch, w_med=s.median(W)*1e3, w_min=min(W)*1e3, r_med=s.median(R)*1e3, r_min=min(R)*1e3, w_cpu=s.median(WC)*1e3, r_cpu=s.median(RC)*1e3)))
