"""Recheck the recorded SQLite observations using only the standard library."""

from __future__ import annotations

import argparse
import csv
import itertools
from pathlib import Path

FIELDS = (
    "change reload initial final before_decodes after_decodes retained latest explicit next_latest "
    "uncached prewarmed"
).split()
CASES = set(itertools.product(("owner", "move"), ("refresh", "expire"), "01", "01"))


def check(path, has_pr, patched, draft=False):
    cases = CASES
    if draft:
        cases = cases | set(itertools.product(("owner", "move"), ("repopulate",), "01", "01"))
    seen = set()
    fresh_rows = fresh_repeat = fresh_warm = 0
    with path.open(newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != FIELDS:
            raise ValueError(f"{path.name}: expected {FIELDS}")
        for line, values in enumerate(reader, 2):
            case = tuple(values[:4])
            if len(values) != len(FIELDS) or case not in cases or case in seen:
                raise ValueError(f"{path.name}:{line}: invalid or duplicate record")
            seen.add(case)
            change, reload, initial, final = case
            old, new = ("before", "after") if change == "owner" else ("first.py", "moved.py")
            fresh = patched or (draft and reload != "repopulate")
            visible = new if fresh else old
            # Only PR 80068 reuses a warm latest lookup based on version and hash.
            repeated = visible if has_pr else new
            prewarmed = old if has_pr and change == "move" else new
            expected = [
                initial,
                final if fresh else "0",
                visible,
                visible,
                visible,
                repeated,
                new,
                prewarmed,
            ]
            for column, observed, wanted in zip(FIELDS[4:], values[4:], expected, strict=True):
                if observed != wanted:
                    raise ValueError(f"{path.name}:{line}: {column} was {observed!r}, expected {wanted!r}")
            fresh_rows += values[6] == new
            fresh_repeat += values[9] == new
            fresh_warm += values[11] == new
    if seen != cases:
        raise ValueError(f"{path.name}: missing {sorted(cases - seen)}")
    print(
        f"{path.stem}: {len(seen)} cases, fresh row {fresh_rows}, "
        f"fresh next latest {fresh_repeat}, fresh prewarmed {fresh_warm}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "records", nargs="?", type=Path, default=None
    )
    parser.add_argument("--draft", action="store_true", help="verify the separate PR 76706 comparison")
    args = parser.parse_args()
    if args.records is None:
        folder = "review-76706" if args.draft else "records"
        args.records = Path(__file__).resolve().with_name(folder)
    if args.draft:
        for side in ("before", "after"):
            check(args.records / f"draft-{side}.csv", False, side == "after", draft=True)
        return
    for pair, side in itertools.product(("main", "base", "pr"), ("before", "after")):
        check(args.records / f"{pair}-{side}.csv", pair == "pr", side == "after")


if __name__ == "__main__":
    main()
