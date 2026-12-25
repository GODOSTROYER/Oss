"""Prototype regression test for issue 4293: count thread hops made for codec work."""
from __future__ import annotations

import asyncio
from typing import Any

import numcodecs
import numpy as np
import pytest

import zarr


@pytest.mark.parametrize(
    ("side", "compressors", "write_hops", "read_hops"),
    [(16, None, 0, 0), (512, None, 4, 0), (16, numcodecs.Zstd(), 4, 4)],
    ids=["small-no-codec", "large-no-codec", "compressor"],
)
@pytest.mark.parametrize("order", ["C", "F"])
def test_v2_thread_hops(
    monkeypatch: pytest.MonkeyPatch,
    side: int,
    compressors: Any,
    write_hops: int,
    read_hops: int,
    order: Any,
) -> None:
    calls = 0
    to_thread = asyncio.to_thread

    async def counting(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        return await to_thread(*args, **kwargs)

    data = np.arange(4 * side * side, dtype="i4").reshape(2 * side, 2 * side)
    arr = zarr.create_array(
        zarr.storage.MemoryStore(),
        shape=data.shape,
        chunks=(side, side),
        dtype=data.dtype,
        zarr_format=2,
        filters=None,
        compressors=compressors,
        order=order,
    )
    monkeypatch.setattr(asyncio, "to_thread", counting)
    arr[:] = data
    assert calls == write_hops
    calls = 0
    np.testing.assert_array_equal(arr[:], data)
    assert calls == read_hops
