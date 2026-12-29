"""In-memory round trip, median microseconds per array across five batches."""

from statistics import median
from time import perf_counter_ns

import numcodecs
import numpy as np
import zarr

for name, shape, chunks, order, compressor in (
    ("small", (128 * 1024,), (1024,), "C", None),
    ("boundary", (4 * 262144,), (262144,), "C", None),
    ("blosc", (128 * 1024,), (1024,), "C", numcodecs.Blosc()),
    # C-contiguous input, 32 F-order chunks, each four bytes below 1 MiB.
    ("grid-F", (4 * 511, 8 * 513), (511, 513), "F", None),
):
    data = np.arange(1, np.prod(shape) + 1, dtype="i4").reshape(shape)
    arr = zarr.create_array(
        zarr.storage.MemoryStore(),
        shape=data.shape,
        chunks=chunks,
        order=order,
        dtype=data.dtype,
        zarr_format=2,
        filters=None,
        compressors=compressor,
    )
    assert arr.metadata.order == order
    arr[:] = data
    np.testing.assert_array_equal(arr[:], data, strict=True)
    write, read = [], []
    for _ in range(5):
        t = perf_counter_ns()
        arr[:] = data
        write.append((perf_counter_ns() - t) / 1000)
        t = perf_counter_ns()
        values = arr[:]
        read.append((perf_counter_ns() - t) / 1000)
        np.testing.assert_array_equal(values, data, strict=True)
    print(f"{name}-write", median(write))
    print(f"{name}-read", median(read))
