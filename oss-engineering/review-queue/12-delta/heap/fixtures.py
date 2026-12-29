#!/usr/bin/env python3
"""Build local Delta commit logs for metadata-only incremental scans."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

PER_COMMIT = 1000


def encode(value) -> str:
    return json.dumps(value, separators=(",", ":"))


def metadata():
    schema = {
        "type": "struct",
        "fields": [
            {"name": name, "type": typ, "nullable": True, "metadata": {}}
            for name, typ in (("value", "integer"), ("payload", "string"), ("event_date", "string"))
        ],
    }
    return {
        "id": "3c688e12-e2f2-411b-93ca-da4cf09bd28e",
        "format": {"provider": "parquet", "options": {}},
        "schemaString": encode(schema),
        "partitionColumns": ["event_date"],
        "configuration": {"delta.enableDeletionVectors": "true"},
        "createdTime": 0,
    }


def stats(keep: bool) -> str:
    return encode({
        "numRecords": 100,
        "minValues": {"value": 20 if keep else 1, "payload": "a" * 180},
        "maxValues": {"value": 30 if keep else 9, "payload": "z" * 180},
        "nullCount": {"value": 0, "payload": 0},
        "tightBounds": False,
    })


STATS = {keep: stats(keep) for keep in [False, True]}


def file_fields(index: int, generation: int | None):
    date = f"2026-{index % 12 + 1:02d}-{index % 28 + 1:02d}"
    path = (
        f"event_date={date}/part-{index % 200:05d}-{index * 2654435761 & 0xFFFFFFFF:08x}"
        f"-1f2e-4d3c-8b7a-{index:012x}-c000.snappy.parquet"
    )
    fields = {
        "path": path,
        "partitionValues": {"event_date": date},
        "size": 1_000_000,
        "dataChange": True,
    }
    if generation is not None:
        fields["deletionVector"] = {
            "storageType": "u",
            "pathOrInlineDv": f"{generation:02d}{index // 100:018d}",
            "offset": (index % 100) * 48 + 1,
            "sizeInBytes": 40,
            "cardinality": generation + 5,
        }
    return fields


def retag_action(version: int, pos: int, commits: int):
    # Alternate two disjoint groups. Only a group's final visit can remove files.
    index = 2 * pos + (version - 1) % 2
    fields = file_fields(index, None)
    last = version + 2 > commits
    if last and pos % 4 == 0:
        fields.update(deletionTimestamp=version + 1, extendedFileMetadata=True)
        return {"remove": fields}

    # Every repeated Add updates metadata for the same active file. The final
    # update fills in missing value bounds on one quarter of the files.
    fields.update(
        dataChange=version <= 2 and pos % 4 != 0,
        modificationTime=1,
        tags={"indexEpoch": str(version)},
        stats=STATS[True],
    )
    if pos % 4 == 1:
        fields["stats"] = STATS[False] if last else '{"numRecords":100}'
    return {"add": fields}


def replay_retags(log: Path):
    """Replay the written actions forwards. Apply the predicate only after reconciliation."""
    active = {}
    latest = {}
    for commit in sorted(log.glob("*.json")):
        version = int(commit.stem)
        visited = set()
        with commit.open() as rows:
            for row in rows:
                (kind, action), = json.loads(row).items()
                if kind in {"metaData", "protocol"}:
                    assert version == 0
                    continue
                path = action["path"]
                assert path not in visited and "deletionVector" not in action
                visited.add(path)
                identity = (action["size"], action["partitionValues"])
                if kind == "remove":
                    previous = active.pop(path)
                    assert action["dataChange"] and previous == identity
                else:
                    assert kind == "add" and action["modificationTime"] == 1
                    if path in active:
                        assert not action["dataChange"] and active[path] == identity
                    else:
                        assert action["dataChange"] and path not in latest
                        active[path] = identity
                    if version:
                        assert action["tags"] == {"indexEpoch": str(version)}
                if version:
                    latest[path] = kind, version, action
        if version:
            assert len(visited) == PER_COMMIT
    expected = {}
    for path, (kind, epoch, action) in latest.items():
        if kind == "add":
            maximum = json.loads(action["stats"]).get("maxValues", {}).get("value")
            if maximum is not None and maximum <= 25:
                kind = "pruned"
        expected[path] = kind, epoch
    assert active.keys() == {path for path, (kind, _) in expected.items() if kind != "remove"}
    return expected


def write_retags(log: Path, base, commits: int):
    # Seed only paths destined for removal. Every other path is introduced in the range.
    for group in range(min(commits, 2)):
        for pos in range(0, PER_COMMIT, 4):
            fields = file_fields(2 * pos + group, None)
            fields.update(modificationTime=1, stats=STATS[True])
            print(encode({"add": fields}), file=base)
    base.flush()
    for version in range(1, commits + 1):
        with (log / f"{version:020d}.json").open("x") as out:
            for pos in range(PER_COMMIT):
                print(encode(retag_action(version, pos, commits)), file=out)

    expected = replay_retags(log)
    quarter = min(commits, 2) * PER_COMMIT // 4
    assert Counter(kind for kind, _ in expected.values()) == {
        "add": 2 * quarter, "remove": quarter, "pruned": quarter,
    }
    (log.parent / "expected.json").write_text(encode(expected) + "\n")


def write_table(root: Path, shape: str, commits: int):
    log = root / shape / "_delta_log"
    log.mkdir(parents=True)
    protocol = {
        "minReaderVersion": 3,
        "minWriterVersion": 7,
        "readerFeatures": ["deletionVectors"],
        "writerFeatures": ["deletionVectors"],
    }
    with (log / f"{0:020d}.json").open("x") as base:
        print(encode({"protocol": protocol}), file=base)
        print(encode({"metaData": metadata()}), file=base)

        if shape == "retag":
            return write_retags(log, base, commits)

        # Seed every removed key in v0, outside the measured range.
        for version in range(1, commits + 1):
            with (log / f"{version:020d}.json").open("x") as out:
                for pos in range(PER_COMMIT):
                    action = (version - 1) * PER_COMMIT + pos
                    index = action // 2 if shape == "dv" else action
                    remove = shape != "append" and action % 2 == 1
                    generation = (1 if remove else 2) if shape == "dv" else None
                    fields = file_fields(index, generation)
                    add_number = action if shape == "append" else action // 2
                    if remove:
                        old = dict(fields, modificationTime=1, stats=STATS[add_number % 10 == 0])
                        print(encode({"add": old}), file=base)
                        fields.update(deletionTimestamp=version + 1, extendedFileMetadata=True)
                        print(encode({"remove": fields}), file=out)
                    else:
                        fields.update(modificationTime=1, stats=STATS[add_number % 10 == 0])
                        print(encode({"add": fields}), file=out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--commits", type=int, default=100)
    args = parser.parse_args()
    if args.commits < 1:
        parser.error("supply a positive commit count")
    args.directory.mkdir()
    for shape in ("append", "mixed", "dv", "retag"):
        write_table(args.directory, shape, args.commits)


if __name__ == "__main__":
    main()
