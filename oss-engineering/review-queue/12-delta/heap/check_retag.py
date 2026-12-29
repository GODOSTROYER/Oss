"""Read a retag table, check its oracle, and model newest-first replay in chunks."""

import json
import sys
from collections import Counter
from pathlib import Path


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def read_history(root):
    files = sorted((root / "_delta_log").glob("*.json"))
    active, latest, paths, history = {}, {}, {}, []
    missing = 0
    for epoch, filename in enumerate(files):
        assert filename.stem == f"{epoch:020d}", filename
        seen, rows = set(), []
        with filename.open() as source:
            for line in source:
                ((action, row),) = json.loads(
                    line, object_pairs_hook=unique_object
                ).items()
                if action in ("metaData", "protocol"):
                    assert epoch == 0
                    continue
                key = row["path"]
                key = paths.setdefault(key, key)
                assert key not in seen and "deletionVector" not in row, (epoch, key)
                seen.add(key)
                identity = row["size"], row["partitionValues"]
                if action == "remove":
                    assert row["dataChange"] and row["extendedFileMetadata"]
                    assert active.pop(key) == identity
                    state = "remove"
                else:
                    assert action == "add" and row["modificationTime"] == 1
                    assert row["dataChange"] is (key not in active), (epoch, key)
                    assert active.setdefault(key, identity) == identity
                    if epoch:
                        assert row["tags"] == {"indexEpoch": str(epoch)}, (epoch, key)
                    stats = json.loads(row["stats"])
                    lo = stats.get("minValues", {}).get("value")
                    hi = stats.get("maxValues", {}).get("value")
                    assert stats["numRecords"] == 100
                    assert (lo is None and hi is None) or lo <= hi
                    missing += hi is None
                    state = "pruned" if hi is not None and hi <= 25 else "add"
                if epoch:
                    latest[key] = [state, epoch]
                    rows.append((key, state, epoch))
        if epoch:
            assert len(rows) == 1000, filename
            history.append(rows)
    assert history
    assert set(active) == {p for p, (kind, _) in latest.items() if kind != "remove"}
    expected = json.loads(
        (root / "expected.json").read_text(), object_pairs_hook=unique_object
    )
    assert latest == expected, "oracle differs from chronological replay"
    print(
        f"{len(history)} commits, {missing} missing upper bounds,",
        Counter(k for k, _ in latest.values()),
    )
    return history, latest


def replay(history, width):
    seen, selected = {}, {}
    shortened = tails = 0
    for commit in reversed(history):
        for start in range(0, len(commit), width):
            chunk = commit[start : start + width]
            tails += len(chunk) < width
            mask = []
            for path, kind, version in chunk:
                mask.append(path not in seen and kind == "add")
                seen.setdefault(path, [kind, version])
            # FilteredEngineData permits a missing suffix when all its rows are selected.
            while mask and mask[-1]:
                mask.pop()
                shortened += 1
            count = sum(mask) + len(chunk) - len(mask)
            before = len(selected)
            for i, (path, kind, version) in enumerate(chunk):
                if i >= len(mask) or mask[i]:
                    assert kind == "add" and path not in selected
                    selected[path] = version
            assert len(selected) - before == count
    return seen, selected, shortened, tails


def main(root):
    history, latest = read_history(root)
    wanted = {p: v for p, (kind, v) in latest.items() if kind == "add"}
    for width in (1, 251, 1000):
        seen, selected, short, tails = replay(history, width)
        assert seen == latest and selected == wanted
        print(
            f"width={width}, {tails} partial batches, {short} implicit selections, {len(selected)} exact tags"
        )
    if len(history) > 2:
        stale = {p: v for rows in reversed(history) for p, k, v in rows if k == "add"}
        assert any(stale[p] != v for p, v in wanted.items())
        leaked = Counter(latest[p][0] for p in stale.keys() - wanted.keys())
        assert leaked["pruned"] and leaked["remove"]
        print(
            "older matching rows would leak",
            leaked,
            "or have stale epochs for",
            sum(stale[p] != v for p, v in wanted.items()),
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with assertions enabled")
    main(Path(sys.argv[1]))
