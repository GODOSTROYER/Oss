"""Pure arithmetic check of concat_list_view in-memory bounds, no Arrow runtime."""
from collections import Counter
from itertools import product

if not __debug__:
    raise RuntimeError("run with Python assertions enabled")


def candidate(base, child, rows, word_max, offset_max):
    first = child
    last = sum(rows[-1]) if rows and rows[-1][1] else 0
    for offset, size in rows:
        if size:
            first = min(first, offset)
            last = max(last, offset + size)
            if first == 0 and last == child:
                break
    first = min(first, last)
    end = base + (last - first)
    if end > word_max:
        return "length"
    if last - first == child and end <= offset_max:
        offsets = [base + offset for offset, size in rows]
    else:
        offsets = [base + (offset - first) if size else 0 for offset, size in rows]
        if any(x > offset_max for x in offsets):
            return "offset"
    return first, end, offsets


def check(base, child, rows, word_max, offset_max, stats):
    # Independently identify the leftmost and rightmost occupied child slots.
    # Nonempty null rows and valid rows have the same physical requirement.
    occupied = [(o, o + n - 1) for o, n in rows if n]
    left = min((x for x, y in occupied), default=0)
    right = max((y for x, y in occupied), default=-1)
    end = base + right - left + 1
    actual = candidate(base, child, rows, word_max, offset_max)
    if end > word_max:
        assert actual == "length"
        stats["length"] += 1
    elif any(base + x - left > offset_max for x, y in occupied):
        assert actual == "offset"
        stats["offset"] += 1
    else:
        assert actual[:2] == (left, end)
        for (x, n), pos in zip(rows, actual[2], strict=True):
            assert 0 <= pos <= offset_max and pos + n <= end
            if n:
                assert pos - base + left == x
        stats["ok"] += 1


def edges(n):
    return sorted(i for i in {0, 1, 2, n // 2, n - 2, n - 1, n} if 0 <= i <= n)


for width, signed in product((32, 64), repeat=2):
    word_max = 2**width - 1
    offset_max = 2**(signed - 1) - 1
    max_source = min(offset_max, word_max)
    max_base = min(2 * offset_max, word_max)
    bases = sorted(set(edges(max_base) + edges(max_source) + [min(max_source + 1, max_base)]))
    lengths = sorted(set(bases + edges(word_max)))
    stats = Counter()
    for child in lengths:
        choices = [(o, n) for o in edges(min(max_source, child))
                   for n in edges(min(max_source, child - o))]
        for k in range(3):
            for rows, base in product(product(choices, repeat=k), bases):
                check(base, child, rows, word_max, offset_max, stats)
    print(f"usize{width} i{signed} {stats.total()} cases {dict(stats)}")

# Small synthetic 3-bit signed offsets (0..3), 3-bit unsigned words (0..7).
# Exhaust row order, including empty input, zero-size rows, and 3-way overlap.
stats = Counter()
for child in range(8):
    choices = [(o, n) for o, n in product(range(4), repeat=2) if o + n <= child]
    for k in range(4):
        for rows, base in product(product(choices, repeat=k), range(7)):
            check(base, child, rows, 7, 3, stats)
print(f"toy exhaustive {stats.total()} cases {dict(stats)}")
