"""Check the formatter logs. Use a replay directory for fresh results or the bundled archive offline."""

import argparse
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

JAX = "test_iterable_dataset_jax_weight_promotion"
TF = "test_iterable_dataset_tf_mixed_width_ids"
TREES = ("base", "live", "pr9416", "pr9426", "our", "follow")
NUMPY_TESTS = (
    "test_numpy_formatter_nested_lists_and_arrays_use_fast_paths",
    "test_numpy_formatter_nested_lists_and_arrays_preserve_edge_cases",
    "test_iterable_dataset_map_and_batch_with_format_numpy",
)
CASES = {"numpy": 199, "jax": 163, "jax64": 163, "tf": 151}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tests(text, tree, mode, old=False):
    """Require actual execution of each regression and only the expected failures."""
    rows = re.findall(r"^tests/test_formatting\.py::(.+?) (PASSED|SKIPPED|FAILED)\b", text, re.MULTILINE)
    results = dict(rows)
    counts = Counter(results.values())
    error = f"Unexpected formatter results for {tree} {mode} old={old}"
    require(len(rows) == len(results) > 0 and " ERROR " not in text, error)
    summary = text.strip().splitlines()[-1]
    require(" error" not in summary, error)
    for tag in ("PASSED", "SKIPPED", "FAILED"):
        n = re.findall(rf"\b(\d+) {tag.lower()}\b", summary)
        require(n == ([str(counts[tag])] if counts[tag] else []), error)
    target = TF if mode == "tf" else JAX
    failed = tree == "pr9426"
    require(results.get(target) == ("FAILED" if failed else "PASSED") and counts["FAILED"] == int(failed), error)
    if failed:
        dtype = "float64" if mode == "jax64" else "float32"
        if mode == "tf":
            require("assert isinstance(ids, list)" in text and "shape=(2,), dtype=int64" in text, error)
        else:
            require(f"assert dtype('{dtype}') == dtype('float16')" in text, error)
    if tree == "pr9416":
        require(all(results.get(test) == "PASSED" for test in NUMPY_TESTS), error)
    if tree in ("pr9426", "follow"):
        backend = "tf" if mode == "tf" else "jax"
        for name in [backend] if old else [backend, "numpy"]:
            prefix = f"test_{name}_formatter_nested_python_lists_"
            require(sum(k.startswith(prefix) and v == "PASSED" for k, v in rows) == 2, error)
    return "/".join(str(counts[tag]) for tag in ("PASSED", "SKIPPED", "FAILED"))


def check(names, read):
    print("Formatter module (passed/skipped/failed)    JAX     JAX x64      TF")
    for tree in TREES:
        values = [tests(read(f"{tree}-{m}-pytest.log"), tree, m) for m in ("jax", "jax64", "tf")]
        print(f"{tree:36}", *(v.rjust(9) for v in values))
    if any(name.endswith("-old.log") for name in names):
        print("Earlier JAX (focused tests only)           JAX     JAX x64")
        for tree in ("base", "pr9426", "follow"):
            values = [tests(read(f"{tree}-{m}-old.log"), tree, m, True) for m in ("jax", "jax64")]
            print(f"{tree:36}", *(v.rjust(9) for v in values))
    print("Output comparisons (differences/cases)")
    for tree in ("pr9416", "pr9426", "follow"):
        values = []
        for mode, cases in CASES.items():
            if tree == "pr9416" and mode != "numpy":
                continue
            text = read(f"{tree}-{mode}-equivalence.log")
            totals = re.findall(rf"^{mode} cases (\d+) differences (\d+)$", text, re.MULTILINE)
            diffs = len(re.findall(rf"^DIFF {mode} ", text, re.MULTILINE))
            require(totals == [(str(cases), str(diffs))], f"Missing rows in {tree} {mode}")
            require(bool(diffs) == (tree == "pr9426"), f"Unexpected differences in {tree} {mode}")
            values.append(f"{mode} {diffs}/{cases}")
        print(tree, *values)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="?", type=Path)
    args = parser.parse_args()
    if args.logs is None:
        with ZipFile(Path(__file__).with_name("evidence.zip")) as archive:
            require(len(set(archive.namelist())) == len(archive.namelist()), "Repeated log names")
            check(archive.namelist(), lambda name: archive.read(name).decode())
    else:
        check([p.name for p in args.logs.iterdir()], lambda name: (args.logs / name).read_text())
