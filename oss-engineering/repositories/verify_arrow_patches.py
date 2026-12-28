"""Rebuild the recorded Arrow trees in a temporary Git index, without compiling."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DIFFS = HERE.parent / "implementation/arrow-rs-sort-sliced"
TRIALS = HERE.parent / "investigations/arrow-rs-sort-sliced/final"
ORIGINAL = "11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a"
CURRENT = "aa1980e4f29f03b730d1448a38985508e10cfe28"


def verify(arrow):
    # Borrow only the original checkout's objects. Write the index and all new
    # trees and blobs into a disposable repository, even for a dirty checkout.
    objects = subprocess.check_output(
        ["git", "-C", str(arrow), "rev-parse", "--path-format=absolute", "--git-path", "objects"],
        text=True,
    ).strip()
    records = (HERE / "pins.md").read_text().splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_ALTERNATE_OBJECT_DIRECTORIES=objects, GIT_NO_LAZY_FETCH="1")

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=tmp, env=env, text=True).strip()

        def apply(source, patch, file, description):
            git("read-tree", source)
            git("apply", "--cached", "--whitespace=error", str(patch))
            changed = git("diff-index", "--cached", "--name-only", source)
            if changed != file:
                raise ValueError(f"Unexpected files in {patch}: {changed}")
            tree = git("write-tree")
            matches = [row for row in records if row.startswith(f"| `{pin[:8]}` | {description}")]
            if len(matches) != 1 or not matches[0].endswith(f"| `{tree}` |"):
                raise ValueError(f"Tree {tree} for {patch} on {source} differs from pins.md")
            print(f"{tree}  {patch.relative_to(HERE.parent)}")
            return tree

        git("init", "-q")
        for pin, trials in [(ORIGINAL, ("conditional", "select")), (CURRENT, ("endpoints", "combined"))]:
            print(f"Arrow {pin}")
            for directory in (DIFFS / "list-only", DIFFS):
                name = "benchmark" if directory == DIFFS else "List-only benchmark"
                fix = "version 4" if directory == DIFFS else "fix"
                base = apply(pin, directory / "0001-bench.diff", "arrow/benches/sort_kernel.rs", name + " |")
                after = apply(base, directory / "0002-fix.diff", "arrow-ord/src/sort.rs", f"{name} and {fix} |")
                if directory == DIFFS:
                    for trial in trials:
                        measured = apply(after, TRIALS / f"{trial}.diff", "arrow-ord/src/sort.rs",
                                         f"version 4 plus [{trial}.diff]")
                        if trial == "combined":
                            apply(measured, TRIALS / "bound.diff", "arrow-ord/src/sort.rs",
                                  "combined experiment plus [bound.diff]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arrow", type=Path, help="Arrow checkout containing both revisions in pins.md")
    try:
        verify(parser.parse_args().arrow)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        parser.exit(1, f"{exc}\nCheck that your local Arrow checkout contains both source revisions.\n")
