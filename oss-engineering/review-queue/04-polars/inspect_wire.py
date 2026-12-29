"""Independently check review_wire --write directories from both pinned Polars builds."""

import argparse
import hashlib
import json
import struct
from pathlib import Path

import msgpack
import numpy as np
import pyarrow as pa

HEADER = (b"DSL_VERSION" + struct.pack("<HH", 24, 0)
          + b"571b07cccd52b51016d043d01cd9d29b11823d8e669a61169656c665998df175")
LIMIT = 16 << 20
ROWS = {"empty": 0, "byte127": 1 << 17, "byte128": 1 << 17, "f64": 1 << 17,
        "mixed": 65536, "f64_20mb": 2_500_000, "sorted": 3}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def binary_plan(path):
    """Read only the one-frame plan shape produced by review_wire."""
    chunks, offsets = [], []
    with path.open("rb") as f:
        check(f.read(len(HEADER)) == HEADER, "wrong version or schema fingerprint")
        u = msgpack.Unpacker(f, raw=False, strict_map_key=False)
        check(u.read_map_header() == 3 and u.unpack() == "root", "wrong plan")
        key = u.unpack()
        check(u.unpack() == "dataframes" and u.read_array_header() == 2, "frame slots")
        check(u.unpack()["value"] is None, "frame sentinel")
        check(u.read_map_header() == 2 and u.unpack() == "value", "frame slot")
        start = len(HEADER) + u.tell()
        n = u.read_array_header()
        check(n == (2 if path.stem == "f64_20mb" else 1), "binary chunk count")
        for i in range(n):
            first = len(HEADER) + u.tell()
            chunk = u.unpack()
            check(type(chunk) is bytes, "expected binary, not an integer sequence")
            size = len(chunk)
            check(0 < size <= LIMIT and (i == n - 1 or size == LIMIT), "chunk size")
            end = len(HEADER) + u.tell()
            offsets.append((first, end - size, size))
            chunks.append(chunk)
        stop = len(HEADER) + u.tell()
        check(u.unpack() == "version", "frame version")
        version = u.unpack()
        check(u.unpack() == "dsl_plans", "missing plan nodes")
        slots = u.unpack()
        check(len(slots) == 2 and slots[0]["value"] is None, "plan slots")
        node = slots[1]
        check(key == {"idx": 1, "version": node["version"]}, "wrong root")
        scan = node["value"]["DataFrameScan"]
        check(scan["df"] == {"idx": 1, "version": version}, "wrong frame")
        check(len(HEADER) + u.tell() == path.stat().st_size, "trailing plan bytes")
    with path.open("rb") as f:
        prefix = f.read(start)
        check(f.read(1) == bytes([0x90 + n]), "chunk array marker")
        for first, payload, size in offsets:
            check(first == f.tell(), "marker offset")
            header = f.read(payload - first)
            marker = 0xC4 if size < 256 else (0xC5 if size < 65536 else 0xC6)
            check(header == bytes([marker]) + size.to_bytes(1 << (marker - 0xC4), "big"),
                  "unexpected binary marker or size")
            f.seek(size, 1)
        check(f.tell() == stop, "chunk extent")
        suffix = f.read()
    return prefix, b"".join(chunks), suffix, offsets


def match_legacy(path, prefix, ipc, suffix):
    """Prove exact IPC and envelope equality without unpacking 20M Python integers."""
    with path.open("rb") as f:
        check(f.read(len(prefix)) == prefix, "plan header or prefix differs")
        # One outer chunk. Inner sequence uses positive fixints and unsigned u8.
        header = b"\x91" + msgpack.Packer().pack_array_header(len(ipc))
        check(f.read(len(header)) == header, "legacy chunk header")
        payload = f.tell()
        for start in range(0, len(ipc), 262144):
            a = np.frombuffer(ipc, np.uint8, count=min(262144, len(ipc) - start), offset=start)
            extra = np.cumsum(a >= 128, dtype=np.int32)
            wire = np.full(len(a) + int(extra[-1]), 0xCC, dtype=np.uint8)
            wire[np.arange(len(a), dtype=np.int32) + extra] = a
            check(f.read(len(wire)) == wire.tobytes(), f"legacy sequence near IPC byte {start}")
        length = f.tell() - payload
        check(f.read() == suffix, "legacy plan suffix or trailing bytes")
    return (payload, length)


def floats():
    mask = (1 << 64) - 1
    state = 25707
    while True:
        state ^= (state << 13) & mask
        state ^= state >> 7
        state ^= (state << 17) & mask
        yield (state >> 11) / (1 << 53)


def arrow_check(name, ipc):
    schema = ([("id", pa.int64()), ("amount", pa.float64()), ("status", pa.string_view())]
              if name == "mixed" else [("id" if name == "sorted" else "v",
                                        pa.float64() if name.startswith("f64") else pa.int64())])
    expected = floats()
    data = pa.py_buffer(ipc)
    rows = 0
    spans = []
    with pa.BufferReader(data) as source, pa.ipc.open_stream(source) as reader:
        check([(f.name, f.type) for f in reader.schema] == schema, "wrong Arrow schema")
        flags = json.loads(reader.schema.metadata[b"_PL_FLAGS"])
        check(len(flags) == len(schema), "wrong flag count")
        if name == "sorted":
            check(flags[0] & 3 == 1, "missing ascending sort flag")
        for batch in reader:
            batch.validate(full=True)
            size = batch.num_rows
            for field, col in zip(batch.schema, batch.columns):
                if field.name == "status":
                    pattern = ("open", None, "closed", "pending")
                    check(col.to_pylist() == [pattern[j % 4] for j in range(rows, rows + size)],
                          "mixed values or null positions")
                    continue
                check(col.null_count == 0, "unexpected null")
                values = col.to_numpy(zero_copy_only=True)
                if pa.types.is_float64(col.type):
                    reference = np.fromiter(expected, dtype=np.float64, count=size)
                    check(np.array_equal(values.view(np.uint64), reference.view(np.uint64)), "float bits")
                    if name == "f64_20mb" and size:
                        offset = col.buffers()[1].address - data.address + col.offset * 8
                        spans.append((offset, offset + size * 8))
                elif name in ("byte127", "byte128"):
                    byte = int(name[4:])
                    check((values.view(np.uint8) == byte).all(), "repeated bytes")
                elif name == "sorted":
                    check(values.tolist() == [3, 7, 11][rows:rows + size], "sorted IDs")
                else:
                    check(np.array_equal(values, np.arange(rows, rows + size)), "row IDs")
            rows += size
        check(source.tell() == len(ipc), "trailing IPC bytes")
    check(rows == ROWS[name], f"expected {ROWS[name]} rows, got {rows}")
    if name == "f64_20mb":
        check(all(0 <= a <= b <= len(ipc) for a, b in spans), "expected zero-copy Arrow buffers")
        check(any(a < LIMIT < b for a, b in spans), "split missed a float buffer")
    return flags


def inspect(base, after):
    for folder in (base, after):
        check({f.stem for f in folder.glob("*.wire")} == set(ROWS), f"wrong cases in {folder}")
    for name, rows in ROWS.items():
        try:
            prefix, ipc, suffix, offsets = binary_plan(after / f"{name}.wire")
            legacy = match_legacy(base / f"{name}.wire", prefix, ipc, suffix)
            flags = arrow_check(name, ipc)
        except Exception as exc:
            raise ValueError(f"{name} failed: {exc}") from exc
        print(f"{name} rows={rows} flags={flags} ipc={len(ipc)} sha256={hashlib.sha256(ipc).hexdigest()} "
              f"base_offset_length={legacy} after_offset_length={[(p,n) for _,p,n in offsets]}", flush=True)
    print(f"Verified {len(ROWS)} plan pairs and {sum(ROWS.values())} rows with PyArrow {pa.__version__}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    inspect(args.base, args.after)
