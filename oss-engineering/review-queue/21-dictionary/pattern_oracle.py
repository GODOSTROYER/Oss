"""Check the LIKE fixtures independently and validate optional raw stdout files."""
from itertools import product
from math import isfinite
from pathlib import Path
import sys


def matches(value, kind):
    # For a leading, trailing and intervening %, taking the earliest next
    # segment always leaves the largest possible suffix. Each segment uses
    # two ASCII characters. The final segment in the regex fixture is a_.
    cursor = 0
    for segment in range(32):
        token = "a" if kind == "regex" and segment == 31 else "ab"
        pos = value.find(token, cursor)
        if pos < 0 or pos + 2 > len(value):
            return False
        cursor = pos + 2
    return True


def values_for(shape, d, width):
    # Independent construction indexed by visible row. Cold dictionary
    # entries contain only digits and cannot match either expression.
    for row in range(1024):
        if shape == "distinct":
            slot = (751 * row) % 1024  # 7919 modulo 1024
            key = 8 * slot + 1
            suffix = f"{slot:04}"
            hit = slot % 2 == 0
        else:
            hit = shape == "single" or row % 2 == 0
            key = d - 1 if hit else d - 2
            suffix = ""
        if not 0 <= key < d:
            raise ValueError(key)
        pairs = (126 if suffix else 128) if hit else 31
        yield key, ("ab" * pairs).ljust(width - len(suffix), "x") + suffix


def fields():
    shapes = {"single": 1, "alternating": 2, "distinct": 1024}
    names = set()
    for d, width, shape in product((8191, 8192), (256, 257), shapes):
        rows = list(values_for(shape, d, width))
        if (len({k for k, _ in rows}) != shapes[shape]
                or len({v for _, v in rows}) != shapes[shape]
                or any(len(v) != width for _, v in rows)):
            raise ValueError((shape, d, width))
        for kind in ("ordered", "regex"):
            label = f"{shape}-{kind}-l{width}-d{d}"
            expected = [shape == "single" or i % 2 == 0 for i in range(1024)]
            if [matches(value, kind) for _, value in rows] != expected:
                raise ValueError(label)
            names.update((label + "-us", label + "-bytes"))
    return names


def verify(path, expected):
    seen = set()
    for line in path.read_text().splitlines():
        label, raw = line.split()
        value = float(raw)
        if (label in seen or label not in expected or not isfinite(value)
                or value <= 0 or (label.endswith("-bytes") and not value.is_integer())):
            raise ValueError(line)
        seen.add(label)
    if seen != expected:
        raise ValueError(f"Missing {sorted(expected - seen)}")
    print(f"{path.name} passed all {len(seen)} metric checks")


if __name__ == "__main__":
    expected = fields()
    print("Model passed 24 fixtures and 24,576 logical rows.")
    print("Single matched 1,024 rows. Alternating and distinct each matched 512.")
    for path in map(Path, sys.argv[1:]):
        verify(path, expected)
