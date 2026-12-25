"""Cost of the V2 no-codec work itself vs one to_thread round trip, by chunk size. Also: does the thread help parallelism?"""
import asyncio, time, statistics as s, warnings, sys
warnings.filterwarnings("ignore")
import numpy as np, zarr
from concurrent.futures import ThreadPoolExecutor
async def main():
    for order in "CF":
        for side in (32, 128, 512, 2048, 4096):
            a = zarr.create_array(zarr.storage.MemoryStore(), shape=(side, side), chunks=(side, side), dtype="i4", zarr_format=2, compressors=None, filters=None, order=order)
            aa = a._async_array
            codec = aa.codec_pipeline.array_bytes_codec
            spec = aa.get_chunk_spec((0, 0)) if hasattr(aa, "get_chunk_spec") else None
            if spec is None:
                from zarr.core.array_spec import ArraySpec
                from zarr.core.buffer import default_buffer_prototype
                from zarr.core.array_spec import ArrayConfig
                spec = ArraySpec(shape=(side, side), dtype=aa.metadata.dtype, fill_value=0, config=ArrayConfig(order=order, write_empty_chunks=False), prototype=default_buffer_prototype())
            nd = spec.prototype.nd_buffer.from_numpy_array(np.arange(side * side, dtype="i4").reshape(side, side))
            enc = codec._encode_sync(nd, spec)
            n = 300 if side <= 512 else 30
            def T(f):
                out = []
                for _ in range(n):
                    t = time.perf_counter(); f(); out.append(time.perf_counter() - t)
                return s.median(out) * 1e6, min(out) * 1e6
            async def TA(f, *x):
                out = []
                for _ in range(n):
                    t = time.perf_counter(); await asyncio.to_thread(f, *x); out.append(time.perf_counter() - t)
                return s.median(out) * 1e6, min(out) * 1e6
            e, d, h = T(lambda: codec._encode_sync(nd, spec)), T(lambda: codec._decode_sync(enc, spec)), await TA(lambda: None)
            print(f"order={order} chunk={side*side*4:>9} B  encode_sync med/min {e[0]:9.1f}/{e[1]:9.1f} us  decode_sync {d[0]:7.1f}/{d[1]:7.1f} us  empty to_thread {h[0]:7.1f}/{h[1]:7.1f} us")
asyncio.run(main())
