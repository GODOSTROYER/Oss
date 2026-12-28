r"""Create a local Parquet fixture for Ballista's shuffle_bench with PyArrow.

    python fixtures.py /tmp/ballista-keys
    shuffle_bench --input /tmp/ballista-keys --writer pipelined --inputs 4 \
        --partitions 16 --hash-columns 1 --queue-capacity 1 --consumer-delay-ms 2

Use one hash column per run on the same files. Column 0 contains consecutive
row IDs, column 1 repeats the hot key on every even row and column 2 repeats
it on every row. Column 3 carries a distinct string payload. With 16 outputs
and no row limit, expect 32,767, 278,527 and 524,288 rows on output 0
respectively under DataFusion 56.0.0 on x86-64. Other keys can also land on 0.

Each file has 16 groups of 8,192 rows. Read back each group and check its size
and values. Each task reads all four files once, or 524,288 rows in total.
"""

import argparse
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

FILES = 4
GROUPS = 16
ROWS = 8192
# DataFusion 56's REPARTITION_RANDOM_STATE uses foldhash 0.2.0 fast::FixedState
# with seed 0. For this Int64, the value XOR the initial accumulator is zero,
# so hash_one returns zero and any positive partition count routes it to 0.
HOT_KEY = 0x082EFA98EC4E6C89


def make_table(file_number: int) -> pa.Table:
    start = file_number * GROUPS * ROWS
    ids = range(start, start + GROUPS * ROWS)
    return pa.table(
        {
            "row_id": pa.array(ids, type=pa.int64()),
            "skew_key": pa.array(
                [i if i % 2 else HOT_KEY for i in ids], type=pa.int64()
            ),
            "constant_key": pa.repeat(pa.scalar(HOT_KEY, pa.int64()), len(ids)),
            "payload": pa.array([f"payload-{i:016x}" for i in ids]),
        }
    )


def write_file(path: Path, table: pa.Table) -> None:
    pq.write_table(
        table, path, row_group_size=ROWS, use_dictionary=False, compression="NONE"
    )
    with pq.ParquetFile(path) as parquet:
        if (
            parquet.num_row_groups != GROUPS
            or parquet.metadata.num_rows != GROUPS * ROWS
        ):
            raise ValueError(f"Unexpected group or row count in {path}")
        for index in range(GROUPS):
            group = parquet.read_row_group(index)
            if group.num_rows != ROWS or not group.equals(
                table.slice(index * ROWS, ROWS)
            ):
                raise ValueError(f"Unexpected rows in {path}, group {index}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("directory", type=Path, help="new or empty fixture directory")
    directory = parser.parse_args().directory
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        parser.error(f"Fixture directory must be empty ({directory})")
    for index in range(FILES):
        write_file(directory / f"part-{index}.parquet", make_table(index))
    print(
        f"Verified {FILES} files × {GROUPS} groups × {ROWS} rows "
        f"= {FILES * GROUPS * ROWS} rows per task in {directory} (PyArrow {pa.__version__})"
    )


if __name__ == "__main__":
    main()
