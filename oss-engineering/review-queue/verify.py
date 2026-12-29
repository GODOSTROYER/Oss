#!/usr/bin/env python3
"""Audit the review packages offline. Use --sources to also apply to clean files."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import paired

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative(name):
    p = PurePosixPath(name)
    require(
        bool(p.parts) and not p.is_absolute() and ".." not in p.parts
        and ".git" not in p.parts and "\\" not in name and str(p) == name,
        f"Unsafe path {name!r}",
    )
    return p


def digest(path):
    if not path.exists():
        return None
    require(path.is_file() and not path.is_symlink(), f"Expected regular file {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changes(patch):
    """These proposals edit or add text files without renames or deletions."""
    names = set()
    for line in patch.read_text().splitlines():
        if line.startswith("diff --git "):
            match = re.fullmatch(r"diff --git a/(.+) b/\1", line)
            require(match, f"Unexpected patch header {line}")
            name = str(relative(match[1]))
            require(name not in names, f"Duplicate change {name}")
            names.add(name)
        require(not line.startswith(("GIT binary patch", "deleted file mode", "new file mode 120000")), line)
    require(names, f"Empty patch {patch}")
    with tempfile.TemporaryDirectory(prefix="parse-review-") as tmp:
        parsed = subprocess.check_output(["git", "apply", "--numstat", "-z", str(patch)], cwd=tmp, text=True)
    paths = {item.split("\t", 2)[2] for item in parsed.split("\0") if item}
    require(paths == names, f"File list differs in {patch}")
    return names


def check_apply(patch, before, after, source):
    # Only copy touched files. This never edits the supplied checkout or index.
    with tempfile.TemporaryDirectory(prefix="verify-review-") as tmp:
        work = Path(tmp)
        for name, expected in before.items():
            actual = source / relative(name)
            require(actual.resolve().is_relative_to(source.resolve()), f"Path outside checkout {name}")
            require(digest(actual) == expected, f"Base differs at {actual}")
            if expected is not None:
                target = work / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(actual.read_bytes())
        subprocess.run(["git", "apply", "--whitespace=error", str(patch)], cwd=work, check=True)
        for name, expected in after.items():
            require(digest(work / name) == expected, f"Applied result differs at {name}")


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON field")
    return obj


def check_measurements(path):
    """Recompute each paired result, including both interleaved Zarr controls."""
    data = json.loads(path.read_text(), object_pairs_hook=unique_fields)
    if path.name == "interleaved.json":
        require(set(data) == {"comparison", "same_codec"}, f"Unexpected comparisons in {path}")
        groups = data.items()
    else:
        groups = [(path.name, data)]
    for name, group in groups:
        calculated = paired.summarize(group["rows"])
        recorded = group["summary"]
        require(calculated == recorded, f"Stale summary in {path} ({name})")
        # True compares equal to 1 in Python. Check the JSON value types as well.
        for label, metrics in recorded.items():
            require(
                type(metrics["higher"]) is int
                and all(type(v) in (int, float) and math.isfinite(v) for v in metrics.values()),
                f"Invalid summary numbers in {path} ({name}, {label})",
            )


# Portable receipts use either sha256sum output or "sha256 HASH NAME".
FINGERPRINT = re.compile(r"^(?:sha256 )?([0-9a-f]{64})[ \t]+\*?([^\r\n]+)\r?$", re.I | re.M)
UPSTREAM = re.compile(r"^upstream revision ([0-9a-f]{40})\r?$", re.I | re.M)


def check_logs(case, archive):
    """Compare explicit receipts with packaged bytes and catalogued patch images."""
    known = dict(case["files"])

    def remember(label, fingerprint):
        require(known.setdefault(label, fingerprint) == fingerprint, f"Conflicting hashes for {label}")

    # The recorded driver is shared by multiple packages in this queue.
    remember("paired.py", digest(Path(paired.__file__)))
    for images in case["patches"].values():
        for prefix, side in (("base", "before"), ("after", "after")):
            for path, expected in images[side].items():
                remember(f"{prefix}/{path}", expected)

    receipts = []
    for name, markers in case["checks"].items():
        relative(name)
        raw = archive.read(name)
        remember(name, hashlib.sha256(raw).hexdigest())
        data = raw.decode()
        require(markers and all(text and text in data for text in markers), f"Missing evidence in {name}")
        for revision in UPSTREAM.findall(data):
            require(revision.lower() == case["revision"], f"Stale upstream revision in {name}")
        receipts.extend((name, value, label) for value, label in FINGERPRINT.findall(data))

    # Logs may name later archive members or dependencies outside this package.
    # Match exact labels only. Never resolve or open a path supplied by a log.
    for name, value, label in receipts:
        if label in known:
            require(value.lower() == known[label], f"Stale SHA-256 in {name} for {label}")


def check_case(case, source=None):
    folder = ROOT / relative(case["folder"])
    require(re.fullmatch(r"[0-9a-f]{40}", case["revision"]), "Invalid revision")
    require(case["revision"] in (folder / "README.md").read_text(), f"Stale revision in {folder}")
    recorded = case["files"]
    actual = {
        p.relative_to(folder).as_posix() for p in folder.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    require(set(recorded) == actual, f"Unlisted or missing files in {folder}")
    for name, expected in recorded.items():
        path = folder / relative(name)
        require(expected and digest(path) == expected, f"Changed file {path}")
        if name.endswith("measurements.json") or name in {"write-control.json", "interleaved.json"}:
            check_measurements(path)
    with zipfile.ZipFile(folder / "checks.zip") as z:
        require(z.testzip() is None, f"Invalid archive in {folder}")
        require(len(z.namelist()) == len(set(z.namelist())), "Duplicate logs")
        require(set(z.namelist()) == set(case["checks"]), f"Unexpected logs in {folder}")
        check_logs(case, z)
    patches = {p.name for p in folder.glob("*.diff")}
    require(patches == set(case["patches"]), f"Unexpected patch list in {folder}")
    for name, images in case["patches"].items():
        patch = folder / relative(name)
        paths = changes(patch)
        require(paths == set(images["before"]) == set(images["after"]), f"Wrong files in {patch}")
        for path in paths:
            old, new = images["before"][path], images["after"][path]
            require(new and old != new, f"Unchanged file {path} in {patch}")
        if source:
            check_apply(patch, images["before"], images["after"], source)
    require(case["patches"], f"No patch in {folder}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sources", type=Path, help="parent of clean trees named as in catalog.json")
    p.add_argument("--source", type=Path, help="one clean checkout, requires --case")
    p.add_argument("--case", type=int, choices=range(2, 25), help="number of one review package")
    args = p.parse_args()
    if args.source and (not args.case or args.sources):
        p.error("Use --source with one --case and without --sources")
    cases = json.loads((ROOT / "catalog.json").read_text(), object_pairs_hook=unique_fields)
    ids = [int(c["folder"].split("-")[0]) for c in cases]
    require(ids == list(range(2, 25)), f"Unexpected cases {ids}")
    for number, case in zip(ids, cases, strict=True):
        if args.case and args.case != number:
            continue
        source = args.source
        if args.sources:
            source = args.sources / relative(case["source_key"])
        if source:
            require(source.is_dir(), f"Missing checkout {source}")
        check_case(case, source)
        print("OK", case["folder"], "including patch replay" if source else "package")


if __name__ == "__main__":
    main()
