"""Check the saved Polars cross-read matrix or generate it from three Rust executables."""

import argparse
import json
import os
import re
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cross import CASES, MAGIC, VERSION, exchange, require

WRITERS = ("parent", "pull", "local")
FINGERPRINT = "cc7e030d1881c4ecdb825b53359905257f0ad5bc1bb79dd65a5712f5f457a997"
ROWS = dict(zip(CASES, (0, 131072, 131072, 131072, 65536, 2500000, 3), strict=True))


def generate(paths, tmp):
    import inspect_wire as wire
    from chunks import binary_plan

    env = dict(os.environ, POLARS_MAX_THREADS="1")
    env.pop("POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN", None)
    binaries = dict(zip(WRITERS, [p.resolve(strict=True) for p in paths], strict=True))
    result = {"fingerprint": FINGERPRINT, "writers": {}, "ipc": {}}
    for writer, binary in binaries.items():
        folder = tmp / writer
        written = exchange(binary, "--write", folder, env)
        readers = {}
        for name, reader in binaries.items():
            read = exchange(reader, "--read", folder, env)
            require(read == written, f"{name} disagrees with {writer}")
            readers[name] = read
        result["writers"][writer] = {"write": written, "reads": readers}
    header = MAGIC + VERSION + FINGERPRINT.encode()
    for case in CASES:
        file = f"{case}.wire"
        pieces = {}
        reference = None
        for name, limit in [("pull", 256 << 10), ("local", 16 << 20)]:
            prefix, ipc, suffix, offsets = binary_plan(
                tmp / name / file, expected_header=header, limit=limit
            )
            if reference is None:
                reference = (prefix, ipc, suffix)
                wire.match_legacy(tmp / "parent" / file, prefix, ipc, suffix)
            require(reference == (prefix, ipc, suffix), f"different IPC or plan envelope at {file}")
            pieces[name] = len(offsets)
        # The 16 MiB boundary is also a PR chunk boundary (64 × 256 KiB).
        flags = wire.arrow_check(case, ipc)
        result["ipc"][case] = {
            "rows": wire.ROWS[case],
            "flags": flags,
            "pieces": pieces,
            "length": len(ipc),
            "sha256": sha256(ipc).hexdigest(),
        }
    return result


def verify(report):
    require(report["fingerprint"] == FINGERPRINT, "wrong versioned DSL schema")
    require(tuple(report["writers"]) == WRITERS and tuple(report["ipc"]) == CASES, "matrix shape")
    for name, writer in report["writers"].items():
        require(tuple(writer["write"]) == CASES, "missing plans")
        require(tuple(writer["reads"]) == WRITERS, "missing readers")
        for reader, data in writer["reads"].items():
            require(data == writer["write"], f"mismatched {name} to {reader} read")
        for case, (size, digest) in writer["write"].items():
            require(size > report["ipc"][case]["length"], "missing wrapper")
            require(re.fullmatch("[0-9a-f]{64}", digest), "bad BLAKE3")
    for case, item in report["ipc"].items():
        require(item["rows"] == ROWS[case], "row count")
        flags = [0, 0, 0] if case == "mixed" else [int(case == "sorted")]
        require(item["flags"] == flags, "unexpected sorted flags")
        size = item["length"]
        require(size > 0 and re.fullmatch("[0-9a-f]{64}", item["sha256"]), "bad IPC")
        pieces = {"pull": 1 + (size - 1) // (256 << 10), "local": 1 + (size - 1) // (16 << 20)}
        require(pieces == item["pieces"], "wrong chunk boundaries")
        same = report["writers"]["pull"]["write"][case] == report["writers"]["local"]["write"][case]
        require(same == (pieces["pull"] == pieces["local"] == 1), "unexpected wire equality")
        print(
            case, size, "IPC bytes,", pieces["pull"], "PR chunks,", pieces["local"], "local chunks"
        )
    print(f"63 matching plan reads, {sum(ROWS.values()):,} IPC rows across seven fixtures.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", nargs=3, type=Path, metavar=("PARENT", "PULL", "LOCAL"))
    parser.add_argument("--file", type=Path, default=HERE / "matrix.json")
    args = parser.parse_args()
    if args.generate:
        with tempfile.TemporaryDirectory() as tmp:
            data = generate(args.generate, Path(tmp))
        with args.file.open("x") as dest:
            json.dump(data, dest, indent=2)
            dest.write("\n")
    verify(json.loads(args.file.read_bytes()))
