"""Turn probe.rs into an untimed row dumper or compare two of its byte streams."""
import hashlib
import struct
import sys
from pathlib import Path

CASES = {
    "dense": (1, 2, 8, 32, 128),
    "sparse": (1, 128),
    "random-nullable": (1, 32),
    "grouped": (32,),
    "repeated": (128,),
    "full-span": (8,),
    "near-full": (1,),
}


def prepare(source):
    # Preserve the fixture, slice traversal, whole-row and decoded-value checks.
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"Unexpected probe.rs at {old!r}")
        source = source.replace(old, new)

    replace("use std::time::Instant;", "use std::io::{self, Write};")
    replace("        let mut bytes = 0;", """        let mut out = io::BufWriter::new(io::stdout().lock());
        writeln!(out, "{name}-k{k} {}", parent.len()).unwrap();
        let mut bytes = 0;""")
    replace("                let j = batch * len + i;", """                let j = batch * len + i;
                let row = rows.row(i);
                let data = row.data();
                out.write_all(&(data.len() as u64).to_le_bytes()).unwrap();
                out.write_all(data).unwrap();""")
    start = source.index("        let start = Instant::now();")
    end = source.index("\n    }\n}\n\nfn main()", start)
    return source[:start] + "        black_box(bytes);\n        out.flush().unwrap();" + source[end:]


def compare(base, after):
    # Bound reads by the input itself, including when both prefixes are corrupt.
    max_size = base.seek(0, 2)
    base.seek(0)
    total = slices = cases = 0
    for shape, counts in CASES.items():
        n = 65_534 if shape == "near-full" else 65_536
        for k in counts:
            name = f"{shape}-k{k}"
            header = f"{name} {n}\n".encode()
            for f in (base, after):
                if f.read(len(header)) != header:
                    raise ValueError(f"Missing or unexpected header for {name}")
            digest = hashlib.sha256()
            size = 0
            for i in range(n):
                prefix = base.read(8)
                if len(prefix) != 8 or prefix != after.read(8):
                    raise ValueError(f"Length mismatch in {name} row {i}")
                length = struct.unpack("<Q", prefix)[0]
                if not 0 < length <= max_size:
                    raise ValueError(f"Invalid row length {length} in {name} row {i}")
                data = base.read(length)
                if len(data) != length or data != after.read(length):
                    raise ValueError(f"Data mismatch in {name} row {i}")
                digest.update(prefix)
                digest.update(data)
                size += length
            print(f"{name} rows={n} payload_bytes={size} sha256={digest.hexdigest()}")
            total += n
            slices += k
            cases += 1
    if base.read(1) or after.read(1):
        raise ValueError("Unexpected trailing bytes")
    print(f"PASS byte-for-byte equality cases={cases} slices={slices} rows={total}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prepare":
        sys.stdout.buffer.write(prepare(Path(sys.argv[2]).read_text(encoding="utf-8")).encode())
    elif len(sys.argv) == 4 and sys.argv[1] == "compare":
        with open(sys.argv[2], "rb") as base, open(sys.argv[3], "rb") as after:
            compare(base, after)
    else:
        sys.exit("Usage: rows.py prepare PROBE.rs | rows.py compare BASE.bin AFTER.bin")
