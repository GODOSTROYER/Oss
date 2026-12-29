"""Compare actual fixture keys with nine saved shuffle_bench stdout logs.

Requires Python 3.10+ and PyArrow. Use after check.py has validated the run
settings and times. Reads only local files. Does not import either generator
or checker. Scope is DataFusion 56 with foldhash 0.2.0 on x86-64.
"""

import argparse
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

BATCH = 8192
TOTAL = 64 * BATCH
TAIL = 16 * BATCH + 7
HOT = 0x082EFA98EC4E6C89
HEADER = "=== Ballista Shuffle Benchmark ==="
# Hash column, writer inputs, queue capacity, delay in ms, expected rows.
CASES = {
    "sort": (0, 1, 0, 0, TOTAL),
    "single": (0, 1, 2, 0, TOTAL),
    "uniform": (0, 4, 2, 0, TOTAL),
    "uniform-slow": (0, 4, 1, 2, TOTAL),
    "skew": (1, 4, 1, 0, TOTAL),
    "skew-slow": (1, 4, 1, 2, TOTAL),
    "skew-wide": (1, 4, 8, 2, TOTAL),
    "constant-slow": (2, 4, 1, 2, TOTAL),
    "tail": (2, 4, 1, 0, TAIL),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def slot(value):
    # REPARTITION_RANDOM_STATE uses seed 0. For a single Int64, foldhash
    # fast::FixedState starts at ARBITRARY3 and multiplies by ARBITRARY6.
    high, low = divmod((value ^ HOT) * 0xC0AC29B7C97C50DD, 1 << 64)
    return (high ^ low) % 16


def read_counts(directory):
    files = [directory / f"part-{i}.parquet" for i in range(4)]
    require(set(directory.iterdir()) == set(files), "Expected four fixture files")
    counts = [[0] * 16 for _ in range(3)]
    index = 0
    for path in files:
        with pq.ParquetFile(path) as source:
            schema = source.schema_arrow
            require(
                schema.names == ["row_id", "skew_key", "constant_key", "payload"], path
            )
            require(schema.types == [pa.int64()] * 3 + [pa.string()], path)
            require(source.num_row_groups == 16, f"Group count in {path}")
            for group in range(16):
                table = source.read_row_group(group, use_threads=False)
                require(table.num_rows == BATCH, f"Row count in {path} group {group}")
                columns = [column.to_pylist() for column in table.columns]
                for row, skew, constant, text in zip(*columns, strict=True):
                    require(
                        row == index
                        and skew == (row if row % 2 else HOT)
                        and constant == HOT
                        and text == f"payload-{row:016x}",
                        f"Unexpected fixture value at row {index}",
                    )
                    counts[0][slot(row)] += 1
                    counts[1][slot(skew)] += 1
                    counts[2][slot(constant)] += 1
                    index += 1
    require(index == TOTAL, "Wrong fixture size")
    print(f"PyArrow {pa.__version__} verified 4 files, 64 groups, {index} rows")
    for i, values in enumerate(counts):
        print(f"column {i} rows by output {values}")
    return counts


def read_logs(path):
    if path.is_dir():
        prefix = "" if (path / "sort.log").is_file() else "15-matrix-"
        paths = [path / f"{prefix}{name}.log" for name in CASES]
    else:
        paths = [path]
    logs = {}
    for source in paths:
        for block in source.read_text(encoding="utf-8").split(HEADER)[1:]:
            fields = {}
            for line in block.splitlines():
                key, sep, value = line.strip().partition(":")
                if sep and not key.startswith("["):
                    require(key not in fields, f"Duplicate field {key} in {source}")
                    fields[key] = value.strip()
            require(block.count("=== Results ===") == 1, f"Incomplete run in {source}")
            key = (
                int(fields["Hash columns"].removeprefix("[").removesuffix("]")),
                int(fields["Inputs/task"]),
                int(fields.get("Queue capacity", "0").partition(" ")[0]),
                int(fields.get("Output 0 delay", "0").partition(" ")[0]),
                int(fields["Total rows"]),
            )
            require(key in CASES.values() and key not in logs, f"Unexpected run {key}")
            logs[key] = fields
    require(len(logs) == len(CASES), "Expected all nine runs")
    return logs


def verify(counts, logs):
    checked = 0
    for name, key in CASES.items():
        column, inputs, _, _, total = key
        fields = logs[key]
        mode = "Sort" if name == "sort" else "Pipelined"
        require(fields["Writer"] == mode and fields["Partitioning"] == "Hash", name)
        require(
            fields["Partitions"] == "16" and fields["Batch size"] == str(BATCH), name
        )
        require(int(fields["output_rows"]) == total, f"Output count in {name}")
        if mode == "Sort":
            require(int(fields["input_rows"]) == total, "Sort input count")
            print(f"sort input and output totals {total}")
            continue
        require(int(fields["active_inputs"]) == inputs, f"Active inputs in {name}")
        # A LIMIT need not choose specific row IDs. Every constant key has the
        # same destination, so any subset of this length gives the same counts.
        expected = counts[column].copy()
        if name == "tail":
            expected[slot(HOT)] = total
        batches = 0
        for i, rows in enumerate(expected):
            full, tail = divmod(rows, BATCH)
            want = (rows, full + bool(tail), tail or min(rows, BATCH))
            got = tuple(
                int(fields[f"output_{i}_{suffix}"])
                for suffix in ("rows", "batches", "last_batch_rows")
            )
            require(got == want, f"{name} output {i} expected {want}, got {got}")
            batches += got[1]
            checked += 1
        print(
            f"{name} active inputs {inputs}, rows {total}, batches {batches}, "
            f"empty outputs {expected.count(0)}"
        )
    print(
        f"Matched {checked} output triples across 8 pipelined runs and the sort totals"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument(
        "logs", type=Path, help="replay directory, unpacked checks or combined stdout"
    )
    args = parser.parse_args()
    try:
        verify(read_counts(args.fixture), read_logs(args.logs))
    except (KeyError, ValueError, OSError) as exc:
        parser.error(str(exc))
