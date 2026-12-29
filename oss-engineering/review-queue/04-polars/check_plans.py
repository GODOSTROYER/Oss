"""Check paired.py samples and cross.py records offline. No binaries or saved plans are read."""
import argparse
from collections import deque
import json
import math
from pathlib import Path
import re
from statistics import median

SIDES = ("base", "after")
ROWS = {"empty": 0, "byte127": 131072, "byte128": 131072, "f64": 131072,
        "mixed": 65536, "f64_20mb": 2500000, "sorted": 3}
METRICS = [f"{case}_{field}" for case in ROWS if case != "sorted"
           for field in ("bytes", "encode_ns", "decode_ns")]
SCHEMA = "571b07cccd52b51016d043d01cd9d29b11823d8e669a61169656c665998df175"
HEX = r"[0-9a-f]{64}"
HEADER = len("DSL_VERSION") + 4 + len(SCHEMA)
LIMIT = 16 << 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate JSON field")
    return data


def exchange(path, require_ipc):
    lines = deque(path.read_text(encoding="utf-8").splitlines())

    def read(pattern):
        line = lines.popleft() if lines else ""
        match = re.fullmatch(pattern, line)
        require(match, f"expected {pattern}, got {line!r}")
        return match.groups()

    binaries = {read(f"{side} binary sha256=({HEX})")[0] for side in SIDES}
    require(len(binaries) == 2, "identical binary hashes")
    sizes = {}
    for side in SIDES:
        for case in ROWS:
            (size,) = read(fr"{side} {case} bytes=([1-9][0-9]*) blake3={HEX}")
            sizes[side, case] = int(size)
        delta = sizes[side, "byte128"] - sizes[side, "byte127"]
        require(delta == (1 << 20 if side == "base" else 0), f"{side} high-bit size delta")
        require(sizes[side, "f64_20mb"] >= 20_000_000, f"{side} large frame too small")
        for reader in SIDES:
            read(f"{side} to {reader} passed 7 complete plans")
    read(fr"DSL 24\.0 schema hash {SCHEMA}")
    read("per reader 7 format rejections, 2 probe rejections")
    read("all full-plan checks passed")
    if not require_ipc and not lines:
        return sizes, False
    for case, n in ROWS.items():
        flags = [1] if case == "sorted" else [0, 0, 0] if case == "mixed" else [0]
        size, start, length, chunks = read(
            fr"{case} rows={n} flags={re.escape(str(flags))} ipc=([1-9][0-9]*) sha256={HEX} "
            r"base_offset_length=\(([0-9]+), ([0-9]+)\) after_offset_length=(.+)")
        size, start, length = map(int, (size, start, length))
        require(start > HEADER and size <= length <= 2 * size, f"{case} legacy extent")
        require((size > LIMIT) == (case == "f64_20mb"), f"{case} chunk count")
        # For these fixtures the legacy array and first binary headers have equal widths.
        expected = [(start, min(size, LIMIT))]
        if size > LIMIT:
            require(20_000_000 <= size <= 2 * LIMIT, "large IPC size")
            expected.append((start + LIMIT + 5, size - LIMIT))  # Second bin32 header
        require(chunks == str(expected), f"{case} binary extents")
        suffix = sizes["base", case] - start - length
        require(suffix == sizes["after", case] - sum(expected[-1]) > 0, f"{case} envelope")
    read(r"Verified 7 plan pairs and 2958755 rows with PyArrow [0-9][\w.+-]*")
    require(not lines, "unexpected trailing records")
    return sizes, True


def measurements(path, sizes):
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(type(data) is dict and set(data) == {"rows", "summary"}, "unexpected JSON structure")
    rows, summary = data["rows"], data["summary"]
    require(type(rows) is list and rows and len(rows) % 2 == 0, "expected positive even pairs")
    require(type(summary) is dict and list(summary) == METRICS, "summary labels or order")
    for i, pair in enumerate(rows):
        require(type(pair) is dict and tuple(pair) == (SIDES[::-1] if i % 2 else SIDES), f"pair {i+1} side order")
        for side, values in pair.items():
            require(type(values) is dict and list(values) == METRICS, f"pair {i+1} {side} metric order")
            for key, value in values.items():
                require(type(value) in (int, float) and math.isfinite(value) and value > 0,
                        f"pair {i+1} {side} invalid {key}")
                if key.endswith("_bytes"):
                    require(value == sizes[side, key.removesuffix("_bytes")], f"pair {i+1} {side} {key} wire size")
    for key in METRICS:
        b, a = ([r[side][key] for r in rows] for side in SIDES)
        ratios = [y / x for x, y in zip(b, a)]
        require(all(math.isfinite(x) and x > 0 for x in ratios), f"invalid ratio for {key}")
        expected = dict(base=median(b), after=median(a), ratio=median(ratios),
                        min=min(ratios), max=max(ratios), higher=sum(r > 1 for r in ratios))
        item = summary[key]
        require(item == expected and type(item["higher"]) is int
                and all(type(x) in (int, float) and math.isfinite(x) for x in item.values()),
                f"incorrect summary for {key}")
    return len(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("samples", type=Path)
    p.add_argument("log", type=Path)
    p.add_argument("--require-ipc", action="store_true", help="require the optional PyArrow records")
    args = p.parse_args()
    try:
        sizes, ipc = exchange(args.log, args.require_ipc)
        count = measurements(args.samples, sizes)
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        p.exit(1, f"FAIL {exc}\n")
    print(f"PASS {count} alternating pairs, 18 summaries, six timed plan sizes per side")
    print("PASS exchange records for seven fixtures, four writer/reader outcomes, DSL and rejection counts")
    if ipc:
        print("PASS PyArrow records for seven plan pairs and 2,958,755 rows")
