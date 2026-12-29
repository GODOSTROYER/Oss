"""Generate the long-parent example, or compare its two output files."""
import sys
from pathlib import Path


def prepare():
    source = Path(__file__).with_name("allocation-plus.rs").read_text(encoding="utf-8")
    header = source[source.index("fn check("):source.index(" {\n    // The repeated workloads")]
    # Reuse the original table. Skip its full, already-short and below-minimum
    # controls. Test both suffixes for each of the nine remaining cases.
    wrapper = header + """ {
    if len == KEYS - 1 && num_values == VALUES {
        for n in [8192, 16] {
            assert!(KEYS >= 2 * n && VALUES < 4 * KEYS && VALUES >= 4 * n);
            assert_eq!((KEYS - n) % 8, 1);
            check_suffix(&format!("{name}-{n}"), kind, num_values, width, null_stride, n);
        }
    }
}

""" + header.replace("fn check(", "fn check_suffix(")
    changes = [
        ("const KEYS: usize = 8193;", "const KEYS: usize = 16_385;"),
        (header, wrapper),
        ("// Both representations produce 1,024 wide rows and 7,168 empty strings.",
         "// Every eighth parent key is wide, at suffix indices 7, 15, ..."),
        ("assert_eq!(output_bytes, 4_353_024,", "assert_eq!(output_bytes, len / 8 * (4230 + 7 * 3),"),
    ]
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError(f"Unexpected allocation-plus.rs at {old!r}")
        source = source.replace(old, new)
    sys.stdout.buffer.write(source.encode())


def read(path):
    metrics = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        name, value = line.split()
        if name in metrics or not value.isdecimal() or int(value) <= 0:
            raise ValueError(f"Unexpected metric {line!r}")
        metrics[name] = int(value)
    return metrics


def compare(base, after):
    # Expected sizes for each eight-row group, including one null or wide key.
    groups = {
        "utf8-null": 8, "view-valid": 24, "view-null-empty": 8,
        "view-mixed": 1 + 7 * 3, "view-null": 8, "struct-mixed": 8 * 9,
        "run-mixed": 1 + 7 * 12, "view-repeated": 4230 + 7 * 3,
        "utf8-repeated": 4230 + 7 * 3,
    }
    for n in (8192, 16):
        for case, width in groups.items():
            name = f"{case}-{n}"
            size = width * (n // 8)
            for side in (base, after):
                if side.pop(name + "-output-bytes") != size:
                    raise ValueError(f"Incorrect output size for {name}")
            key = name + "-requested-bytes"
            if not base.pop(key) == after.pop(key) >= size:
                raise ValueError(f"Invalid or changed allocation for {name}")
        print(f"PASS suffix={n} cases={len(groups)} rows={n * len(groups)} output_bytes={sum(groups.values()) * (n // 8)}")
    if base or after:
        raise ValueError("Unexpected extra metrics")
    print("PASS 18 longer-parent dictionary controls, matching requested bytes and output sizes")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 4 and sys.argv[1] == "compare":
        compare(read(sys.argv[2]), read(sys.argv[3]))
    else:
        sys.exit("Usage: half.py prepare | half.py compare BASE.txt AFTER.txt")
