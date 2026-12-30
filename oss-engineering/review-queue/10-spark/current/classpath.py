"""Verify the overlay classpath and optionally rebuild it from pinned public Maven files."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check_runtime

SPARK = "org/apache/spark/"
RELEASES = "https://repo.maven.apache.org/maven2/"
SNAPSHOTS = "https://repository.apache.org/content/repositories/snapshots/"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pins():
    manifest = json.loads((HERE / "runtime.json").read_text())
    by_name = check_runtime.names(manifest)
    ordered = []
    jars = set()
    spark = set()
    for line in (HERE / "classpath.sha256").read_text().splitlines():
        value, path = line.split("  ")
        require(re.fullmatch("[0-9a-f]{64}", value), f"Invalid digest for {path}")
        require(re.fullmatch(r"[\w+.-]+(?:/[\w+.-]+){3,}\.jar", path), f"Bad path {path}")
        require(not {".", ".."}.intersection(path.split("/")), f"Unexpected path {path}")
        item = PurePosixPath(path)
        require(item.name not in jars, f"Duplicate entry {item.name}")
        jars.add(item.name)
        if path.startswith(SPARK):
            record = by_name[item.name]
            subdir = record["artifactId"] + "/" + manifest["baseVersion"] + "/"
            require(path == SPARK + subdir + record["filename"], f"Spark coordinates for {path}")
            require(value == record["sha256"], f"Spark hash for {path}")
            spark.add(item.name)
        else:
            require("SNAPSHOT" not in path and item.name not in by_name, f"Unknown snapshot {path}")
        ordered.append((path, value))
    require(len(ordered) == 201 and len(spark) == 20, "Incomplete classpath")
    return manifest, ordered


def verify(path, value):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(block)
    require(digest.hexdigest() == value, f"Unexpected bytes at {path}")


def obtain(root, record):
    path, value = record
    target = root / path
    if target.is_file():
        verify(target, value)
        return target
    target.parent.mkdir(exist_ok=True, parents=True)
    repo = SNAPSHOTS if path.startswith(SPARK) else RELEASES
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        temp = Path(tmp) / "jar"
        subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--location",
                "--proto",
                "=https",
                "--retry",
                "3",
                "--connect-timeout",
                "30",
                "--output",
                str(temp),
                repo + path,
            ],
            check=True,
        )
        verify(temp, value)
        os.link(temp, target)
    return target


def validate(path, manifest, entries):
    jars = [path.parent / s for s in path.read_text().strip().split(os.pathsep)]
    for jar, (_, digest) in zip(jars, entries, strict=True):
        verify(jar, digest)
    check_runtime.check(path, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--classpath", type=Path, help="check every resolved JAR in order")
    group.add_argument(
        "--repository", type=Path, help="use the exact timestamped paths in a Maven cache"
    )
    group.add_argument("--download", type=Path, help="download missing JARs into a dedicated cache")
    args = parser.parse_args()
    manifest, entries = pins()
    if args.classpath:
        validate(args.classpath, manifest, entries)
        print("Verified all 201 JARs in classpath order.")
    elif args.repository or args.download:
        root = (args.repository or args.download).resolve()
        require(os.pathsep not in str(root), "Cache path contains the classpath separator")
        if args.download:
            with ThreadPoolExecutor(4) as pool:
                jars = list(pool.map(lambda item: obtain(root, item), entries))
        else:
            jars = [root / name for name, _ in entries]
            for jar, (_, digest) in zip(jars, entries, strict=True):
                verify(jar, digest)
        print(os.pathsep.join(map(str, jars)))
    else:
        print("Checked ordered Maven coordinates for 20 Spark and 181 other JARs.")


if __name__ == "__main__":
    main()
