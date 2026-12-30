"""Measure source-key work on serialized Airflow rows without a database or cache lookup."""

from __future__ import annotations

import csv
import os
import random
import sys
import zlib
from pathlib import Path
from time import process_time_ns
from unittest.mock import patch

from airflow.models import dagbag, serialized_dag
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import DAG
from airflow.serialization.serialized_objects import LazyDeserializedDAG


def measure(operation, repetitions):
    start = process_time_ns()
    for _ in range(repetitions):
        operation()
    return (process_time_ns() - start) / repetitions / 1000


def fixture(count, extra):
    rng = random.Random(80068)
    with DAG("reader_benchmark", schedule=None) as dag:
        for index in range(count):
            EmptyOperator(task_id=f"task_{index}", doc_md="partition " + rng.randbytes(extra).hex())
    dag.fileloc = "first.py"
    draft = LazyDeserializedDAG.from_dag(dag)
    with patch.object(serialized_dag, "_COMPRESS_SERIALIZED_DAGS", False):
        raw = serialized_dag.SerializedDagModel(draft)
    with patch.object(serialized_dag, "_COMPRESS_SERIALIZED_DAGS", True):
        packed = serialized_dag.SerializedDagModel(draft)
    return raw, packed


def main():
    for module in (serialized_dag, dagbag):
        if not Path(module.__file__).resolve().is_relative_to(Path(os.environ["CONTROL_MODULES"])):
            raise RuntimeError(f"Unexpected source for {module.__name__}")
    with Path(sys.argv[1]).open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "tasks",
                "random_bytes_per_task",
                "raw_bytes",
                "compressed_bytes",
                "round",
                "method",
                "runs",
                "cpu_us",
            ]
        )
        for count, extra in ((10, 0), (100, 128), (500, 512)):
            raw, packed = fixture(count, extra)
            payload = packed._data_compressed
            raw_size = len(zlib.decompress(payload))
            if dagbag._source_key(raw)[0] != "first.py" or len(dagbag._source_key(packed)) != 32:
                raise RuntimeError("Unexpected source key")
            methods = [
                ("raw-key", 5000, lambda row=raw: dagbag._source_key(row)),
                (
                    "compressed-key",
                    min(5000, max(5, 8_000_000 // len(payload))),
                    lambda row=packed: dagbag._source_key(row),
                ),
                (
                    "inflate-json",
                    max(3, 2_000_000 // raw_size),
                    lambda data=payload: serialized_dag.json.loads(zlib.decompress(data)),
                ),
            ]
            for _, _, operation in methods:
                operation()
            for trial in range(1, 8):
                methods = methods[1:] + methods[:1]
                for method, runs, operation in methods:
                    usec = measure(operation, runs)
                    writer.writerow(
                        [count, extra, raw_size, len(payload), trial, method, runs, f"{usec:.3f}"]
                    )


if __name__ == "__main__":
    main()
