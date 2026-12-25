"""Rewrite a released wheel's LazyFrame payload into the proposed format
(each chunk as msgpack `bin` instead of an integer array) and check that the
UNMODIFIED wheel reads it. Also times the unmodified reader on both formats.
Usage: python 02_wire_compat.py
"""
import io, statistics, sys, time
import msgpack
import numpy as np
import polars as pl
from polars.testing import assert_frame_equal

HDR = 11 + 4 + 64  # magic, version, schema hash


def to_bin(ser: bytes) -> tuple[bytes, int]:
    obj = msgpack.unpackb(ser[HDR:], strict_map_key=False, max_array_len=2**31 - 1)
    n = 0
    for slot in obj["dataframes"]:
        v = slot["value"]
        if v is None:
            continue
        assert isinstance(v, list) and all(isinstance(c, (list, bytes)) for c in v)
        n += len(v)
        slot["value"] = [bytes(c) for c in v]
    return ser[:HDR] + msgpack.packb(obj, use_bin_type=True), n


print("polars", pl.__version__, "msgpack-python", msgpack.version)
rng = np.random.default_rng(0)
base = pl.DataFrame({"a": rng.random(300_000), "b": rng.integers(0, 256, 300_000).astype(np.uint8),
                     "s": [None if i % 7 == 0 else f"row-{i}" for i in range(300_000)]})
cases = {
    "scan": base.lazy(),
    "empty": base.clear().lazy(),
    "zero_col": pl.LazyFrame(),
    "self_join": base.head(1000).lazy().join(base.head(1000).lazy(), on="a"),
    "filter": base.lazy().filter(pl.col("a") > 0.5).select(pl.col("b").sum(), pl.col("s").count()),
}
for chunk in (None, "100"):
    import os
    if chunk:
        os.environ["POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN"] = chunk
    for name, lf in cases.items():
        if chunk and name in ("scan", "filter"):
            continue
        old = lf.serialize()
        new, n = to_bin(old)
        got = pl.LazyFrame.deserialize(io.BytesIO(new)).collect()
        assert_frame_equal(got, lf.collect(), check_row_order=name != "self_join")
        print(f"chunk={chunk} {name:9} chunks={n} int-array={len(old)} bin={len(new)} -> read OK by {pl.__version__}")

os.environ.pop("POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN", None)
big = pl.DataFrame(rng.random((50_000, 50)), schema=[f"c{i}" for i in range(50)])
old = big.lazy().serialize(); new, _ = to_bin(old)
def t(f, k=9):
    r = []
    for _ in range(k):
        s = time.perf_counter(); f(); r.append(time.perf_counter() - s)
    return f"{statistics.median(r):.3f}/{min(r):.3f}"
print("20 MB frame, released reader, load med/min s: int-array", t(lambda: pl.LazyFrame.deserialize(io.BytesIO(old))),
      " bin", t(lambda: pl.LazyFrame.deserialize(io.BytesIO(new))),
      " DataFrame", t(lambda b=big.serialize(): pl.DataFrame.deserialize(io.BytesIO(b))))
# Neighbouring encoder: in-memory file buffers (ScanSources::Buffers)
buf = io.BytesIO(); big.write_parquet(buf); p = buf.getvalue()
try:
    lf = pl.scan_parquet(p); s = lf.serialize()
    print("scan_parquet(bytes): file", len(p), "serialized", len(s), f"ratio {len(s)/len(p):.3f}", "dumps", t(lf.serialize, 5), "loads", t(lambda: pl.LazyFrame.deserialize(io.BytesIO(s)), 5))
except Exception as e:
    print("scan_parquet(bytes) not serializable here:", str(e)[:120])
j = base.head(3).lazy().serialize(format="json") if hasattr(pl.LazyFrame, "serialize") else ""
import json
d = json.loads(j); print("json df value head:", str(d)[:160])
