"""Verify the Spark artifacts in a classpath file written by build.sh."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from zipfile import BadZipFile, ZipFile

MANIFEST = Path(__file__).with_name("runtime.json")
INFO = "spark-version-info.properties"
OWNER = "spark-common-utils_2.13"


def names(pins):
    """Index both Maven's local alias and the timestamped filename."""
    index = {}
    coordinates = pins["groupId"], pins["baseVersion"], pins["extension"]
    if coordinates != ("org.apache.spark", "5.0.0-SNAPSHOT", "jar"):
        raise ValueError("unexpected Spark coordinates")
    if len(pins["artifacts"]) != 20 or not re.fullmatch("[a-f0-9]{40}", pins["revision"]):
        raise ValueError("expected 20 artifacts and a Spark revision")
    for row in pins["artifacts"]:
        classifier = row.get("classifier", "")
        if classifier not in ("", "tests"):
            raise ValueError("unexpected classifier")
        suffix = "-tests.jar" if classifier else ".jar"
        prefix = row["artifactId"] + "-"
        if not re.fullmatch(r"5\.0\.0-\d{8}\.\d{6}-\d+", row["version"]):
            raise ValueError("expected a timestamped version")
        if row["filename"] != prefix + row["version"] + suffix:
            raise ValueError("filename disagrees with Spark coordinates")
        for name in (row["filename"], prefix + pins["baseVersion"] + suffix):
            if name in index:
                raise ValueError(f"duplicate manifest entry {name}")
            index[name] = row
    return index


def check(classpath, pins):
    index = names(pins)
    required = {row["filename"] for row in pins["artifacts"]}
    text = classpath.read_text(encoding="utf-8").strip()
    if not text or "\n" in text:
        raise ValueError("expected one nonempty classpath line")
    owners = 0
    for number, entry in enumerate(text.split(os.pathsep), 1):
        jar = classpath.parent / entry
        if not jar.is_file() or jar.suffix != ".jar":
            raise ValueError(f"classpath entry {number} must be a JAR file")
        row = index.get(jar.name)
        with ZipFile(jar) as archive:
            files = archive.namelist()
            if not row:
                if jar.name.startswith("spark-") or INFO in files or any(
                    n.startswith("META-INF/maven/org.apache.spark/") for n in files
                ):
                    raise ValueError(f"unexpected Spark artifact at entry {number}")
                continue
            name = row["filename"]
            if name not in required:
                raise ValueError(f"duplicate Spark artifact {name}")
            required.remove(name)
            if row["artifactId"] == OWNER and not row.get("classifier"):
                if files.count(INFO) != 1:
                    raise ValueError("expected one Spark runtime revision resource")
                lines = archive.read(INFO).decode("utf-8").splitlines()
                info = {"revision": pins["revision"], "version": pins["baseVersion"]}
                for key, value in info.items():
                    if [s for s in lines if s.startswith(key + "=")] != [f"{key}={value}"]:
                        raise ValueError(f"unexpected Spark runtime {key}")
                owners += 1
            elif INFO in files:
                raise ValueError(f"unexpected Spark revision resource in {name}")
        digest = hashlib.sha256()
        with jar.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != row["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {name}")
    if required:
        raise ValueError("missing Spark artifacts " + ", ".join(sorted(required)))
    if owners != 1:
        raise ValueError("missing Spark runtime revision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("classpath", type=Path)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    try:
        pins = json.loads(args.manifest.read_text(encoding="utf-8"))
        check(args.classpath, pins)
    except (OSError, BadZipFile, KeyError, TypeError) as exc:
        parser.error(f"cannot read runtime manifest or JARs ({type(exc).__name__})")
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Matched 20 Spark JAR hashes and runtime revision {pins['revision']}.")
