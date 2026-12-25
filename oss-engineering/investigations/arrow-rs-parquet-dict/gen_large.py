"""Write the #10694 file shape with pyarrow defaults: gen_large.py <dir>"""
import os, sys, numpy as np, pyarrow as pa, pyarrow.parquet as pq
d = sys.argv[1]
rng = np.random.default_rng(0)
for name, n, size in (("p256k", 1024, 256 * 1024), ("p64k", 1024, 64 * 1024), ("p4k", 1024, 4096)):
    a = pa.array([rng.bytes(size) for _ in range(n)], pa.binary())
    t = pa.table([a], schema=pa.schema([pa.field("v", pa.binary(), False)]))
    for codec in ("none", "snappy"):
        p = os.path.join(d, f"{name}_{codec}.parquet")
        pq.write_table(t, p, compression=codec, write_page_index=True)
        c = pq.ParquetFile(p).metadata.row_group(0).column(0)
        print(p, c.encodings, "dict page bytes", c.data_page_offset - c.dictionary_page_offset)
