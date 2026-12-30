"""Check the downloadable review bundle or build a copy at a new path."""

import argparse
import hashlib
import re
import stat
import tempfile
from datetime import date
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pick
from verify import require

HERE = Path(__file__).resolve().parent
# The immutable snapshot containing the selection, evidence and prior-work review.
SNAPSHOT = "cbbe80795ae6eb27a005f88813a9a71e4aef83f8"
REPORT = f"https://github.com/GODOSTROYER/Oss/blob/{SNAPSHOT}/oss-engineering/review-queue"


def index(rows, handoff, upstream, when):
    labels = {int(n): title for n, title in re.findall(r"(?m)^\| (\d+) \| \[([^\]]+)\]", handoff)}
    scope = {int(n): kind for n, kind in re.findall(
        r"(?m)^\| \[(\d+) · [^|]+\| ([^|]+) \|", upstream
    )}
    review = sum(row["stage"] == "Review" for row in rows)
    lines = [f"""# Selected contributions · {when}

[Build results]({REPORT}/HANDOFF.md) · [Prior work and credit]({REPORT}/UPSTREAM.md) · [Exact revisions]({REPORT}/SELECTED.md)

{review} items are for owner review and {len(rows) - review} are feedback on existing PRs.
These are AI-assisted local experiments. No upstream submissions were made.
Check the prior work and project rules before proposing any change.

Each directory holds the selected diffs and the source commit in `SOURCE.txt`.
Start from that commit in a disposable checkout. Apply the files for one
rank in numeric order. Use the linked build notes for test commands and
known limits. The feedback tests can deliberately fail on a PR branch.
The ZIP excludes the earlier comparison patches and build dependencies.

Ranks 3, 4, 9 and 14 are feedback for Datasets 9426, Polars 31832, Zarr
4780 and Airflow 80165. Coordinate rank 16 with the Ray issue author.
Rank 24 contains only the log field change. See the handoff for separate
feedback on Airflow 76706. Verify the extracted files with
`sha256sum -c SHA256SUMS`.

| Source | Contribution | Stage | Prior work | Diffs |
|---|---|---|---|---:|"""]
    for row in rows:
        n = row["rank"]
        lines.append(
            f"| [{n:02d}]({n:02d}/SOURCE.txt) | {labels[n]} | {row['stage']} | "
            f"{scope[n]} | {len(row['patches'])} |"
        )
    return ("\n".join(lines) + "\n").encode()


def members():
    data = pick.read_json(HERE / "current.json")
    handoff = (HERE / "HANDOFF.md").read_text(encoding="utf-8")
    upstream = (HERE / "UPSTREAM.md").read_text(encoding="utf-8")
    rows = pick.validate(data, pick.read_json(HERE / "catalog.json"), handoff)
    pick.check_index(data, handoff, (HERE / "SELECTED.md").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch) / "review"
        pick.export(folder, rows, data["sources"])
        files = {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.glob("*/*")}
    files["README.md"] = index(rows, handoff, upstream, data["as_of"])
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(files[name]).hexdigest()}  {name}\n" for name in sorted(files)
    ).encode()
    return files, date.fromisoformat(data["as_of"])


def build(path, files, when):
    with ZipFile(path, "x") as archive:
        for name in sorted(files):
            info = ZipInfo(name, (when.year, when.month, when.day, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, files[name], compress_type=ZIP_DEFLATED, compresslevel=9)


def verify(path, files):
    with ZipFile(path) as archive:
        require(sorted(archive.namelist()) == sorted(files), "Unexpected, missing or duplicate ZIP members")
        for info in archive.infolist():
            expected = files[info.filename]
            require(stat.S_ISREG(info.external_attr >> 16), f"Non-file entry {info.filename}")
            require(info.file_size == len(expected), f"Unexpected size for {info.filename}")
            require(archive.read(info) == expected, f"Changed ZIP entry {info.filename}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, metavar="NEW_ZIP", help="write to a new file, then check it")
    args = parser.parse_args()
    files, when = members()
    if args.build:
        build(args.build, files, when)
    verify(args.build or HERE / "selected.zip", files)
    print(f"Verified {sum(n.endswith('.diff') for n in files)} diffs in {len(files)} ZIP entries.")


if __name__ == "__main__":
    main()
