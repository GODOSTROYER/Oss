"""Run the ordered LIKE count check in a disposable base/after checkout pair."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def instrument(source, dest, markers):
    text = source.read_text()
    for marker, counter in markers:
        if text.count(marker) != 1:
            raise ValueError(f"Unexpected source in {source}: {marker}")
        indent = marker[:len(marker) - len(marker.lstrip())]
        increment = f"{indent}crate::{counter}.fetch_add(1, crate::Relaxed);\n"
        text = text.replace(marker, increment + marker)
    dest.write_text(text)


def prepare(tree, example, side):
    src = tree / "arrow-string/src"
    for name in ("binary_like.rs", "binary_predicate.rs"):
        shutil.copyfile(src / name, example / name)
    instrument(src / "predicate.rs", example / "predicate.rs", [
        ("    let mut cursor = 0;", "EVALS"),
        ("        let Some(position) = finder.find(&haystack[cursor..]) else {", "SEARCHES"),
    ])
    instrument(src / "like.rs", example / "like.rs", [
        ("                let seen = key * 2;", "BITMAP_LOOKUPS"),
        ("                    packed.set_bit(seen, true);", "BITMAP_MISSES"),
        ("                return Some(*result);", "FIFO_HITS"),
        ("            recent[next] = Some((key, result));", "FIFO_MISSES"),
    ] if side == "after" else [])
    shutil.copyfile(Path(__file__).with_name("ordered.rs"), example / "main.rs")


def run(out):
    for side in ("base", "after"):
        tree = out / side
        examples = tree / "arrow-string/examples"
        examples.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=examples, prefix="queue21_") as path:
            example = Path(path)
            prepare(tree, example, side)
            subprocess.run([
                "cargo", "run", "--locked", "-p", "arrow-string",
                "--target-dir", out / f"{side}-test", "--example", example.name,
                "--", side,
            ], cwd=tree, check=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 order_count.py OUT")
    run(Path(sys.argv[1]).resolve())
