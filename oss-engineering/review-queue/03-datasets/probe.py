"""Synchronized process CPU microseconds per streamed row or recursive_tensorize call.

Run with PYTHONPATH=<checkout>/src. The corpus is the checkout's own public
streaming guide. Model its batched map example with a local UTF-8 byte tokenizer,
so no downloads, model weights or network delays enter the measurements.
"""

import argparse
import os
from math import ceil
from pathlib import Path
from statistics import median
from time import process_time_ns

import numpy as np


os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("JAX_PLATFORMS", "cpu")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

import datasets
from datasets import IterableDataset
from datasets.formatting import get_formatter


WIDTH = 256
ROWS = 12


def encode(batch):
    tokens = [[b + 1 for b in s.encode("utf-8")[:WIDTH]] for s in batch["text"]]
    return {
        "input_ids": [ids + [0] * (WIDTH - len(ids)) for ids in tokens],
        "attention_mask": [[1] * len(ids) + [0] * (WIDTH - len(ids)) for ids in tokens],
    }


def corpus():
    guide = Path(datasets.__file__).resolve().parents[2] / "docs/source/stream.mdx"
    paragraphs = guide.read_text(encoding="utf-8").split("\n\n")
    texts = [p for p in paragraphs if len(p) > 80][:ROWS]
    assert len(texts) == ROWS

    def generate():
        for text in texts:
            yield {"text": text}

    return IterableDataset.from_generator(generate).map(encode, batched=True, batch_size=4, remove_columns=["text"])


def synchronizer(name):
    if name == "jax":
        import jax

        return jax.block_until_ready
    if name == "tensorflow":
        import tensorflow as tf

        def finish(result):
            for tensor in tf.nest.flatten(result, expand_composites=True):
                if tf.is_tensor(tensor):
                    tensor.numpy()

        return finish
    return lambda result: None


def check(actual, expected):
    assert type(actual) is type(expected)
    if isinstance(expected, list):
        for a, b in zip(actual, expected, strict=True):
            check(a, b)
    elif isinstance(expected, np.ndarray) and expected.dtype == object:
        assert actual.shape == expected.shape and actual.dtype == object
        check(list(actual.flat), list(expected.flat))
    elif hasattr(expected, "dtype"):
        assert actual.dtype == expected.dtype and actual.shape == expected.shape
        assert getattr(actual, "weak_type", None) == getattr(expected, "weak_type", None)
        if hasattr(expected, "to_list"):  # tf.RaggedTensor
            assert actual.to_list() == expected.to_list()
        else:
            np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected))
    else:
        assert actual == expected


def scalar_path(formatter, value):
    if isinstance(value, (tuple, list)):
        return formatter._consolidate([scalar_path(formatter, v) for v in value])
    return formatter._tensorize(value)


def micro(name, formatter, finish, case, value):
    def run():
        result = formatter.recursive_tensorize({"x": value})["x"]
        finish(result)
        return result

    check(run(), scalar_path(formatter, value))
    start = process_time_ns()
    run()
    count = min(256, ceil(5_000_000 / max(1, process_time_ns() - start)))
    samples = []
    for _ in range(3):
        start = process_time_ns()
        for _ in range(count):
            run()
        samples.append((process_time_ns() - start) / count / 1000)
    print(f"{name}-{case}-us", median(samples))


def stream(name, dataset, reference, formatter, finish):
    formatted = dataset.with_format(name) if formatter else dataset
    finish(next(iter(formatted)))  # Include lazy map, exclude cold compilation.
    start = process_time_ns()
    rows = list(formatted)
    finish(rows)
    elapsed = process_time_ns() - start
    scalar = formatter._tensorize(1) if formatter else None
    for row, ref in zip(rows, reference, strict=True):
        assert row.keys() == ref.keys()
        for key, values in ref.items():
            if formatter:
                assert type(row[key]) is type(scalar) and row[key].dtype == scalar.dtype
                assert getattr(row[key], "weak_type", None) == getattr(scalar, "weak_type", None)
            np.testing.assert_array_equal(np.asarray(row[key]), values)
    print(f"{name}-stream-row-us", elapsed / ROWS / 1000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--tensorflow", action="store_true", help="also measure TensorFlow")
    group.add_argument("--tensorflow-only", action="store_true", help="use a separate TensorFlow environment")
    args = parser.parse_args()
    dataset = corpus()
    reference = list(dataset)
    assert len(reference) == ROWS
    stream("python", dataset, reference, None, synchronizer("python"))
    backends = ["tensorflow"] if args.tensorflow_only else ["numpy", "jax"]
    if args.tensorflow:
        backends.append("tensorflow")
    for name in backends:
        formatter = get_formatter(name)
        finish = synchronizer(name)
        stream(name, dataset, reference, formatter, finish)
        micro(name, formatter, finish, "tokens512", list(range(512)))
        micro(name, formatter, finish, "grid16x16", [list(range(i, i + 16)) for i in range(16)])
        micro(name, formatter, finish, "short4", [1, 2, 3, 4])
        micro(name, formatter, finish, "ragged", [list(range(i)) for i in range(29, 33)])
        micro(name, formatter, finish, "mixed", list(range(127)) + [0.5])
        micro(name, formatter, finish, "strings", ["text"] * 128)


if __name__ == "__main__":
    main()
