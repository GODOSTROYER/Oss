"""Check two local review_wire executables at the pinned Polars revision."""

import argparse
import hashlib
import os
import re
import struct
import subprocess
import tempfile
from pathlib import Path

CASES = ("empty", "byte127", "byte128", "f64", "mixed", "f64_20mb", "sorted")
MAGIC = b"DSL_VERSION"
VERSION = struct.pack("<HH", 24, 0)
HASH_AT = len(MAGIC) + len(VERSION)
HEADER = HASH_AT + 64
# SHA-256 of dsl-schema-hashes.json at b520bc63, after build.rs newline normalization.
SCHEMA = b"571b07cccd52b51016d043d01cd9d29b11823d8e669a61169656c665998df175"


def require(value, reason):
    if not value:
        raise RuntimeError(reason)


def invoke(binary, mode, path, env):
    return subprocess.run(
        [binary, mode, path], env=env, capture_output=True, text=True, check=False
    )


def exchange(binary, mode, path, env):
    run = invoke(binary, mode, path, env)
    require(run.returncode == 0, f"{binary.name} {mode} failed\n{run.stderr}")
    rows = {}
    for line in run.stdout.splitlines():
        name, size, digest = line.split()
        require(name not in rows, f"duplicate case {name}")
        require(re.fullmatch("[0-9a-f]{64}", digest), f"bad BLAKE3 for {name}")
        file = path / f"{name}.wire"
        require(file.stat().st_size == int(size), f"wrong size for {name}")
        rows[name] = (int(size), digest)
    require(tuple(rows) == CASES, f"unexpected cases {tuple(rows)}")
    return rows


def check_header(path):
    with path.open("rb") as f:
        data = f.read(HEADER)
    require(data.startswith(MAGIC + VERSION), f"unexpected DSL version in {path.name}")
    require(data[HASH_AT:] == SCHEMA, f"unexpected schema hash in {path.name}")


def negative_checks(binaries, source, target, env):
    # Use the first fixture, so invalid cases stop before processing large frames.
    target.mkdir()
    empty = (source / "empty.wire").read_bytes()
    first = target / "empty.wire"
    other_digit = b"1" if empty[HASH_AT : HASH_AT + 1] == b"0" else b"0"
    wrong_hash = empty[:HASH_AT] + other_digit + empty[HASH_AT + 1 :]
    rest = empty[HASH_AT:]
    cases = [
        (b"!" + empty[1:], "dsl magic bytes not found"),
        (MAGIC + struct.pack("<HH", 25, 0) + rest, "different major version"),
        (MAGIC + struct.pack("<HH", 24, 1) + rest, "higher minor version"),
        (empty[: HEADER - 1], "failed to read incoming DSL_SCHEMA_HASH"),
        (empty[:HASH_AT] + b"g" + rest[1:], "not a valid hex string"),
        (wrong_hash, "incompatible schema"),
        (empty[:HEADER], "deserialization failed"),
        (empty + b"!", "probe found trailing bytes"),
    ]

    def expect_rejection(name, reason):
        for label, binary in binaries.items():
            run = invoke(binary, "--read", target, env)
            require(
                run.returncode == 2
                and f"rejected {name}:" in run.stderr
                and reason in run.stderr,
                f"{label} expected controlled rejection for {reason!r}, "
                f"exit {run.returncode}\n{run.stderr}",
            )

    for bad, reason in cases:
        first.write_bytes(bad)
        expect_rejection("empty", reason)
    # A valid file with the correct shape, name and dtype but different values.
    first.write_bytes(empty)
    (target / "byte127.wire").write_bytes((source / "byte128.wire").read_bytes())
    expect_rejection("byte127", "probe found a data mismatch")
    print(f"per reader {len(cases) - 1} format rejections, 2 probe rejections")


def check(binaries, root):
    env = os.environ.copy()
    env["POLARS_MAX_THREADS"] = "1"
    for key in (
        "POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN",
        "POLARS_SKIP_DSL_HASH_VERIFICATION",
        "POLARS_VERBOSE",
    ):
        env.pop(key, None)
    for producer, binary in binaries.items():
        source = root / producer
        written = exchange(binary, "--write", source, env)
        for name, (size, digest) in written.items():
            check_header(source / f"{name}.wire")
            print(f"{producer} {name} bytes={size} blake3={digest}")
        delta = written["byte128"][0] - written["byte127"][0]
        expected = (1 << 20) if producer == "base" else 0
        require(
            delta == expected,
            f"{producer} high-bit byte delta {delta}, expected {expected}",
        )
        require(written["f64_20mb"][0] >= 20_000_000, "large plan not exercised")
        for reader, program in binaries.items():
            read = exchange(program, "--read", source, env)
            require(read == written, f"{producer} to {reader} wire mismatch")
            print(f"{producer} to {reader} passed {len(CASES)} complete plans")
    print("DSL 24.0 schema hash", SCHEMA.decode("ascii"))
    negative_checks(binaries, root / "after", root / "invalid", env)
    print("all full-plan checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--check-ipc", action="store_true", help="inspect every IPC stream with PyArrow")
    args = parser.parse_args()
    binaries = {name: getattr(args, name).resolve(strict=True) for name in ("base", "after")}
    for label, binary in binaries.items():
        with binary.open("rb") as f:
            digest = hashlib.sha256()
            for block in iter(lambda: f.read(1 << 20), b""):
                digest.update(block)
            print(f"{label} binary sha256={digest.hexdigest()}", flush=True)
    with tempfile.TemporaryDirectory(prefix="polars-cross-") as work:
        root = Path(work)
        check(binaries, root)
        if args.check_ipc:
            from inspect_wire import inspect

            inspect(root / "base", root / "after")


if __name__ == "__main__":
    main()
