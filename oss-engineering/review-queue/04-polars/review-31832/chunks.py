"""Parse both the PR and local chunk sizes, including arrays with over 15 entries."""

import msgpack

from inspect_wire import check


def binary_plan(path, *, expected_header, limit):
    """Read only the one-frame plan shape produced by review_wire."""
    chunks, offsets = [], []
    with path.open("rb") as f:
        check(f.read(len(expected_header)) == expected_header, "wrong version or schema fingerprint")
        u = msgpack.Unpacker(f, raw=False, strict_map_key=False)
        check(u.read_map_header() == 3 and u.unpack() == "root", "wrong plan")
        key = u.unpack()
        check(u.unpack() == "dataframes" and u.read_array_header() == 2, "frame slots")
        check(u.unpack()["value"] is None, "frame sentinel")
        check(u.read_map_header() == 2 and u.unpack() == "value", "frame slot")
        start = len(expected_header) + u.tell()
        n = u.read_array_header()
        check(n > 0, "missing binary chunks")
        if limit == 16 << 20:
            check(n == (2 if path.stem == "f64_20mb" else 1), "binary chunk count")
        for i in range(n):
            first = len(expected_header) + u.tell()
            chunk = u.unpack()
            check(type(chunk) is bytes, "expected binary, not an integer sequence")
            size = len(chunk)
            check(0 < size <= limit and (i == n - 1 or size == limit), "chunk size")
            end = len(expected_header) + u.tell()
            offsets.append((first, end - size, size))
            chunks.append(chunk)
        stop = len(expected_header) + u.tell()
        check(u.unpack() == "version", "frame version")
        version = u.unpack()
        check(u.unpack() == "dsl_plans", "missing plan nodes")
        slots = u.unpack()
        check(len(slots) == 2 and slots[0]["value"] is None, "plan slots")
        node = slots[1]
        check(key == {"idx": 1, "version": node["version"]}, "wrong root")
        scan = node["value"]["DataFrameScan"]
        check(scan["df"] == {"idx": 1, "version": version}, "wrong frame")
        check(len(expected_header) + u.tell() == path.stat().st_size, "trailing plan bytes")
    with path.open("rb") as f:
        prefix = f.read(start)
        marker = msgpack.Packer().pack_array_header(n)
        check(f.read(len(marker)) == marker, "chunk array marker")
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
