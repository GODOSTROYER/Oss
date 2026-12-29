"""Check two saved responsiveness.py --counts reports for the read-only patch.

Run python check_counts.py BASE.json AFTER.json [--trees BASE_DIR AFTER_DIR].
By default only the reports are needed. With --trees the recorded imports must
also match the specified local checkouts. Run views.py separately for aliasing,
dtype and cancellation checks. Executor counts alone cannot prove those.
"""

import argparse
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

# Independent of the probe and the implementation. Each entry gives the number
# of chunks and the expected patched read submissions for one workload.
WORKLOADS = {
    "small-C": (64, 0),
    "below-C": (10, 0),
    "exact-C": (10, 0),
    "below-F": (10, 0),
    "exact-F": (10, 0),
    "zstd-C": (64, 64),
    "shuffle-C": (64, 64),
    "repeated-F": (128, 0),
    "large-F": (1, 0),
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def exact_keys(obj, expected, where):
    if not isinstance(obj, dict):
        raise TypeError(f"{where} must be an object")
    missing = sorted(expected - obj.keys())
    extra = sorted(obj.keys() - expected)
    if missing or extra:
        raise ValueError(f"{where} missing {missing}, unexpected {extra}")


def load_report(path):
    try:
        report = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=unique_object
        )
        exact_keys(report, {"source", "cases"}, "report")
        source = report["source"]
        if not isinstance(source, str) or "\0" in source:
            raise ValueError("invalid source")
        # Archived reports may come from a different operating system.
        origin = PureWindowsPath(source)
        if not origin.is_absolute():
            origin = PurePosixPath(source)
        if ".." in origin.parts or origin.parts[-3:] != ("src", "zarr", "__init__.py"):
            raise ValueError("expected source ending in src/zarr/__init__.py")
        cases = report["cases"]
        names = {f"{name}-{op}" for name in WORKLOADS for op in ("read", "write")}
        exact_keys(cases, names, "cases")
        for name, row in cases.items():
            exact_keys(row, {"chunks", "submissions"}, name)
            if any(type(value) is not int for value in row.values()):
                raise ValueError(f"{name} counts must be integers")
        return origin, cases
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def check_counts(base, after, trees=None):
    first, before = load_report(base)
    second, patched = load_report(after)
    if first == second:
        raise ValueError("reports must identify different imports")
    if trees is not None:
        imports = [tree / "src/zarr/__init__.py" for tree in trees]
        if imports[0].samefile(imports[1]):
            raise ValueError("expected two distinct source trees")
        for origin, expected in zip((first, second), imports):
            if not Path(origin).samefile(expected):
                raise ValueError(f"recorded source {origin} does not match {expected}")

    groups = {"raw reads": [], "codec reads": [], "writes": []}
    for name, (chunks, read_after) in WORKLOADS.items():
        groups["codec reads" if read_after else "raw reads"].append(name + "-read")
        groups["writes"].append(name + "-write")
        for op, wanted in (("read", read_after), ("write", chunks)):
            case = f"{name}-{op}"
            for label, rows, submissions in (
                ("base", before, chunks),
                ("after", patched, wanted),
            ):
                expected = {"chunks": chunks, "submissions": submissions}
                if rows[case] != expected:
                    raise ValueError(
                        f"{label} {case} expected {expected}, got {rows[case]}"
                    )

    lines = []
    for label, names in groups.items():
        chunks = sum(before[name]["chunks"] for name in names)
        old = sum(before[name]["submissions"] for name in names)
        new = sum(patched[name]["submissions"] for name in names)
        lines.append(
            f"{label} {len(names)} cases, {chunks} chunks, before/after submissions {old} {new}"
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument(
        "--trees", nargs=2, type=Path, metavar=("BASE_DIR", "AFTER_DIR")
    )
    args = parser.parse_args()
    try:
        print(check_counts(args.base, args.after, args.trees))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
