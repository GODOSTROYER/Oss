"""List or export the selected patches. Optionally verify them against a local checkout."""

import argparse
import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

from verify import changes, check_apply, digest, relative, require, unique_fields

QUEUE = Path(__file__).resolve().parent
ROOT = QUEUE.parent
FIRST = "implementation/arrow-rs-sort-sliced/list-only"
RANKS = tuple(range(1, 25))


def read_json(file):
    return json.loads(file.read_bytes(), object_pairs_hook=unique_fields)


def sha(value, length=64):
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value)


def check_patch(root, folder, record, source=None):
    """Validate the whole path, diff headers and both sets of file hashes."""
    name = relative(record["file"])
    require(name.is_relative_to(folder) and name.suffix == ".diff", f"Patch outside {folder}")
    patch = root / name
    require(patch.resolve() == root.resolve() / name, f"Unexpected symlink at {name}")
    require(sha(record["sha256"]) and digest(patch) == record["sha256"], f"Changed patch {name}")
    before, after = record["before"], record["after"]
    paths = changes(patch)
    require(set(before) == set(after) == paths, f"Files do not match {name}")
    for path in paths:
        old, new = before[path], after[path]
        require((old is None or sha(old)) and sha(new) and old != new, f"Bad hashes for {path}")
    if source is not None:
        require(source.is_dir(), f"No source directory at {source}")
        check_apply(patch, before, after, source)
    return paths


def validate(data, catalog, handoff, rank=None, source=None, sources=None):
    date.fromisoformat(data["as_of"])
    upstream = data["sources"]
    expected = {"arrow": "apache/arrow-rs"}
    folders = {1: FIRST}
    keys = {1: "arrow"}
    for item in catalog:
        n = int(item["folder"][:2])
        folders[n] = "review-queue/" + item["folder"]
        keys[n] = item["source_key"]
        expected[keys[n]] = item["repo"]
    require(sorted(keys) == list(RANKS), "Catalog must describe ranks 2 through 24")
    require(set(expected) == set(upstream), "Wrong set of repositories")
    for key, repo in expected.items():
        entry = upstream[key]
        relative(key)
        require(entry["repo"] == repo and sha(entry["revision"], 40), f"Bad source {key}")
        require(entry["branch"] in {"main", "master", "develop"}, f"Unexpected branch for {key}")

    rows = data["ranks"]
    require([r["rank"] for r in rows] == list(RANKS), "Expected every rank exactly once, in order")
    selected = []
    seen = set()
    for row in rows:
        n, key, stage = row["rank"], row["source"], row["stage"]
        require(keys[n] == key, f"Wrong checkout for rank {n}")
        require(stage in {"Review", "Feedback"}, f"Invalid selection stage for {n}")
        prefix = f"| {n} | "
        lines = [s for s in handoff.splitlines() if s.startswith(prefix)]
        require(
            len(lines) == 1 and lines[0].split("|")[3].strip() == stage,
            f"Handoff disagrees for rank {n}",
        )
        require(row["patches"], f"No patches for rank {n}")
        if rank is not None and n != rank:
            continue
        tree = sources / key if sources else source
        for patch in row["patches"]:
            paths = check_patch(ROOT, folders[n], patch, tree)
            files = {(key, p) for p in paths}
            require(not seen.intersection(files), f"Two patches edit the same file at rank {n}")
            seen.update(files)
        selected.append(row)
    require(selected, f"Unknown rank {rank}")
    return selected


def check_index(data, handoff, index):
    """Match each clickable review link, source revision and ordered patch list."""
    cases = {
        int(line.split("|")[1]): line.split("|")[2].strip()
        for line in handoff.splitlines()
        if re.match(r"^\| [0-9]+ \| ", line)
    }
    expected = []
    patches = files = 0
    for row in data["ranks"]:
        n = row["rank"]
        source = data["sources"][row["source"]]
        repo, revision = source["repo"], source["revision"]
        upstream = f"[{repo} `{revision[:8]}`](https://github.com/{repo}/tree/{revision})"
        names = []
        for patch in row["patches"]:
            path = ROOT / relative(patch["file"])
            link = Path(os.path.relpath(path, QUEUE)).as_posix()
            names.append(f"[{path.name}]({link})")
            patches += 1
            files += len(patch["before"])
        expected.append(f"| {n} | {cases[n]} | {row['stage']} | {upstream} | {' · '.join(names)} |")
    actual = [line for line in index.splitlines() if re.match(r"^\| [0-9]+ \| ", line)]
    require(actual == expected, "Selected patch links or revisions disagree with the manifest")
    for number, label in [
        (patches, "patches"),
        (files, "files"),
        (len(data["sources"]), "repositories"),
    ]:
        require(f"**{number} {label}**" in index, f"Selected count differs for {label}")


def export(folder, rows, sources):
    """Publish complete per-rank sets to a new directory. Leave existing paths alone."""
    require(not folder.exists() and not folder.is_symlink(), f"Destination exists at {folder}")
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        root = Path(tmp)
        for row in rows:
            dest = root / f"{row['rank']:02d}"
            dest.mkdir()
            upstream = sources[row["source"]]
            (dest / "SOURCE.txt").write_text(
                f"{row['stage']}\nhttps://github.com/{upstream['repo']}/tree/{upstream['revision']}\n"
            )
            for i, patch in enumerate(row["patches"], 1):
                name = relative(patch["file"])
                output = dest / f"{i:02d}-{name.name}"
                output.write_bytes((ROOT / name).read_bytes())
                require(digest(output) == patch["sha256"], f"Export hash mismatch for {name}")
        root.rename(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=int, choices=RANKS, help="one rank, defaults to all")
    trees = parser.add_mutually_exclusive_group()
    trees.add_argument("--source", type=Path, help="checkout to verify for --case")
    trees.add_argument("--sources", type=Path, help="parent directory of the named source trees")
    parser.add_argument("--export", type=Path, metavar="NEW_DIR", help="copy only selected diffs")
    args = parser.parse_args()
    if args.source and args.case is None:
        parser.error("--source needs --case")
    try:
        data = read_json(QUEUE / "current.json")
        entries = data["sources"]
        handoff = (QUEUE / "HANDOFF.md").read_text()
        rows = validate(
            data,
            read_json(QUEUE / "catalog.json"),
            handoff,
            args.case,
            args.source,
            args.sources,
        )
        check_index(data, handoff, (QUEUE / "SELECTED.md").read_text())
        if args.export:
            for src in (args.source, args.sources):
                if src:
                    require(
                        not args.export.resolve().is_relative_to(src.resolve()),
                        "Export outside the source checkout",
                    )
            export(args.export, rows, entries)
        for row in rows:
            key = row["source"]
            entry = entries[key]
            print(f"{row['rank']:02d} {row['stage']:8} {key} {entry['repo']}@{entry['revision']}")
            for patch in row["patches"]:
                print("   ", patch["file"])
        totals = Counter(row["stage"] for row in rows)
        count = sum(len(row["patches"]) for row in rows)
        stage = ", ".join(f"{v} {k}" for k, v in totals.items())
        ranks = "rank" if len(rows) == 1 else "ranks"
        patches = "patch" if count == 1 else "patches"
        print(f"Checked {len(rows)} {ranks} ({stage}), {count} {patches} as of {data['as_of']}.")
        if args.source or args.sources:
            print("Matched touched source files and verified patch results on temporary copies.")
        if args.export:
            print(f"Exported to {args.export}")
    except (ValueError, TypeError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
