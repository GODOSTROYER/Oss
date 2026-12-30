"""Check recorded inputs, or replay the Arrow patch checks in temporary directories."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
LIST = "implementation/arrow-rs-sort-sliced/list-only"
PATCHES = {
    1: [f"{LIST}/0001-bench.diff", f"{LIST}/0002-fix.diff"],
    20: ["review-queue/20-union/change.diff"],
    21: ["review-queue/21-dictionary/change.diff"],
    22: ["review-queue/22-casts/current/casts.diff"],
}
CASES = [
    (1, "main", "selected"), (1, "12823", "selected"), (1, "13012", "selected"),
    (20, "main", "selected"), (20, "12235", "selected"), (20, "12235", "adapted"),
    (21, "main", "selected"), (21, "12933", "selected"), (21, "12950", "selected"),
    (21, "12950", "cmp-only"),
    (22, "main", "selected"), (22, "13012", "selected"), (22, "13012", "imports"),
]


def git(root, *args, payload=None, check=True):
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", root, *args],
        input=payload, capture_output=True, check=check,
        env={**os.environ, "LC_ALL": "C", "GIT_NO_LAZY_FETCH": "1"},
    )


def hashes(oss):
    files = {f"../../../{name}": oss / name for paths in PATCHES.values() for name in paths}
    for name in ("verify.py", "refs.json", "on-12235.diff", "on-13012.diff", "apply.tsv"):
        files[name] = HERE / name
    return "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {n}\n" for n, p in files.items())


def inputs(arrow):
    verified = {}
    refs = json.loads((HERE / "refs.json").read_text())["refs"]
    for ref, info in refs.items():
        verified[ref] = {}
        for path, blob in info["blobs"].items():
            obj = info["commit"] + ":" + path
            result = git(arrow, "cat-file", "blob", obj, check=False)
            if result.returncode:
                raise ValueError(f"missing {ref} input {obj}, see README.md")
            data = result.stdout
            actual = git(arrow, "hash-object", "--stdin", payload=data).stdout.decode().strip()
            if actual != blob:
                raise ValueError(f"wrong blob for {ref} {path}: {actual}")
            verified[ref][path] = data
    return verified


def patch_for(oss, rank, mode):
    if mode == "adapted":
        return (HERE / "on-12235.diff").read_bytes()
    patch = b"".join((oss / name).read_bytes() for name in PATCHES[rank])
    if mode == "imports":
        # The only permitted differences are the imports and two diff headers.
        changes = (
            (b"index cb459eb..ee011e4", b"index 5a02721..6396e66"),
            (b"-use arrow_buffer::{Buffer, OffsetBuffer};", b"-use arrow_buffer::OffsetBuffer;"),
            (b"-use arrow_data::{ArrayData, ByteView};", b"-use arrow_data::ByteView;"),
            (b"+use arrow_data::{ArrayData, ByteView, MAX_INLINE_VIEW_LEN};",
             b"+use arrow_data::{ByteView, MAX_INLINE_VIEW_LEN};"),
            (b"@@ -196,3 +303,56 @@ where", b"@@ -192,3 +299,56 @@ where"),
        )
        for old, new in changes:
            if patch.count(old) != 1:
                raise ValueError(f"unrecognized cast patch context {old}")
            patch = patch.replace(old, new)
        if patch != (HERE / "on-13012.diff").read_bytes():
            raise ValueError("unexpected change in the cast adaptation")
    return patch


def apply_case(files, patch, mode):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        git(root, "init", "--object-format=sha1", "-q")
        for name, data in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        opts = ["--include=arrow-ord/src/cmp.rs"] if mode == "cmp-only" else []
        result = git(root, "apply", "--check", *opts, "-", payload=patch, check=False)
        if result.returncode:
            conflict = re.search(rb"error: patch failed: (.+?:[0-9]+)", result.stderr)
            if conflict is None:
                raise ValueError(result.stderr.decode())
            return "conflict\t" + conflict[1].decode()
        git(root, "apply", *opts, "-", payload=patch)
        results = []
        for name, data in sorted(files.items()):
            if (root / name).read_bytes() != data:
                blob = git(root, "hash-object", name).stdout.decode().strip()
                results.append(f"{name}={blob}")
        if not results:
            raise ValueError("no files changed")
        return "applies\t" + " ".join(results)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--oss", type=Path, default=HERE.parents[2])
    p.add_argument("--arrow", type=Path, help="Arrow clone containing pinned commits")
    args = p.parse_args()
    patch_for(args.oss, 22, "imports")
    if hashes(args.oss) != (HERE / "SHA256SUMS").read_text():
        raise ValueError("input or recorded result hashes changed")
    if not args.arrow:
        print("Verified the selected patches, recorded refs, replay code and saved compatibility results.")
        return
    sources = inputs(args.arrow)
    lines = ["rank\tref\tmode\tresult\tchanged_blobs_or_conflict"]
    for rank, ref, mode in CASES:
        result = apply_case(sources[ref], patch_for(args.oss, rank, mode), mode)
        lines.append(f"{rank}\t{ref}\t{mode}\t{result}")
    if lines != (HERE / "apply.tsv").read_text().splitlines():
        raise ValueError("compatibility results differ from apply.tsv")
    print(f"Verified {sum(map(len, sources.values()))} commit/path pairs and replayed {len(CASES)} cases.")


if __name__ == "__main__":
    main()
