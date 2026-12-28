"""In-memory round trip, median microseconds per array across five batches."""
from statistics import median
from time import perf_counter_ns

import numcodecs
import numpy as np
import zarr

for name, size, chunks, compressor in (
    ("small", 1024, 128, None),
    ("boundary", 262144, 4, None),
    ("blosc", 1024, 128, numcodecs.Blosc()),
):
    data = np.arange(1, size * chunks + 1, dtype="i4")
    arr = zarr.create_array(
        zarr.storage.MemoryStore(), shape=data.shape, chunks=(size,), dtype=data.dtype,
        zarr_format=2, filters=None, compressors=compressor,
    )
    arr[:] = data
    np.testing.assert_array_equal(arr[:], data)
    write, read = [], []
    for _ in range(5):
        t = perf_counter_ns()
        arr[:] = data
        write.append((perf_counter_ns() - t) / 1000)
        t = perf_counter_ns()
        values = arr[:]
        read.append((perf_counter_ns() - t) / 1000)
        np.testing.assert_array_equal(values, data)
    print(f"{name}-write", median(write))
    print(f"{name}-read", median(read))
