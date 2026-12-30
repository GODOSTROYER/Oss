"""Reconstruct the visitor rows independently from the fixture definitions."""

from pathlib import Path

N = 4096
KINDS = ("live", "pruned", "remove")
PROBES = {
    "live": ("remove", "pruned"),
    "pruned": ("live", "remove"),
    "remove": ("live", "pruned"),
}


def cases():
    for index, kind in enumerate(KINDS):
        yield f"new-{kind}", [(kind, i + 3) for i in range(N)]
        yield f"repeat-{kind}", [(kind, index)] * N
    yield "cross-kind", [(KINDS[i % 3], i // 3 % 3) for i in range(N)]
    pattern = ("live", "remove", "pruned", "live", "skip")
    mixed = [(pattern[i % 5], i % 257 + 3) for i in range(N)]
    yield "mixed", mixed
    for i in (0, 1, 30, 31, 32, 256, 257, N - 1):
        yield f"fault-{i}", mixed[:i] + [("fault", 0)]


def count(rows, state, side):
    # The first action for a key is the newest one.
    newest = dict(enumerate(KINDS)) if state == "seeded" else {}
    occupied = set(newest.values())
    selected = hashes = requests = size = 0
    for reads, (kind, key) in enumerate(rows, 1):
        if kind == "fault":
            break
        if kind == "skip":
            continue
        if side == "base":
            requests += 1 + (key % 3 != 0)
            size += len(f"part-{key // 3}") + (4 if key % 3 else 0)
            # HashSet::contains can return immediately for an empty set.
            hashes += bool(newest)
            if key not in newest:
                hashes += 1 + (kind != "pruned")
        else:
            for other in PROBES[kind]:
                hashes += other in occupied
                if newest.get(key) == other:
                    break
            else:
                hashes += 1  # destination insert
        if key not in newest:
            newest[key] = kind
            occupied.add(kind)
            selected += kind == "live"
    return reads, selected, hashes, requests, size


def main():
    expected = []
    for side in ("base", "after"):
        for label, rows in cases():
            for state in ("empty", "seeded"):
                values = count(rows, state, side)
                expected.append(" ".join(map(str, (side, label, state, *values))))
    actual = Path(__file__).with_name("results.log").read_text().splitlines()
    for result, recorded in zip(expected, actual, strict=True):
        if result != recorded:
            raise ValueError(f"Expected {result!r}, found {recorded!r}")
    print(f"Matched {len(expected)} visitor records, including the eight error positions.")


if __name__ == "__main__":
    main()
