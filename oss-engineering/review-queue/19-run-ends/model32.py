"""Arithmetic-only model for Int64 run ends with a 32-bit usize. No Arrow runtime."""

from bisect import bisect_right

MOD = 1 << 32
MAX = MOD - 1
I64_MAX = (1 << 63) - 1


def add_u32(a, b):
    if a < 0 or b < 0 or a + b > MAX:
        raise OverflowError("logical length outside 32-bit usize")
    return a + b


def copied_runs(ends, start, size, previous, *, narrow_search=False):
    """Model absolute start, native-width partition point and fallible index conversion."""
    if size == 0:
        return []
    stop = add_u32(start, size)
    # Deliberate mutation: casting the search keys can break monotonicity.
    keys = [e & MAX for e in ends] if narrow_search else ends
    first = bisect_right(keys, start) if start else 0
    result = []
    for i in range(first, len(ends)):
        run_end = ends[i] if ends[i] <= MAX else stop
        copied = min(run_end, stop) - start
        assert 0 < copied <= size
        output_end = previous + copied
        if output_end > I64_MAX:
            raise OverflowError("Int64 run-end overflow")
        result.append((i, output_end))
        if run_end >= stop:
            break
    return result


def intervals(ends, start, size, previous):
    """Independent exact-integer sum of each physical run's overlap with the request."""
    result = []
    left = 0
    for i, right in enumerate(ends):
        overlap = min(right, start + size) - max(left, start)
        if overlap > 0:
            previous += overlap
            result.append((i, previous))
        left = right
    return result


def check_example():
    ends = [8, MOD + 1, MOD + 10]
    values = [11, None, 33]
    result = []
    for a, b in [(2, 3), (7, 10), (8, 10), (10, 10), (0, 8)]:
        previous = result[-1][1] if result else 0
        result.extend(copied_runs(ends, a, b - a, previous))
    assert [end for _, end in result] == [1, 2, 4, 6, 14]
    assert [values[i] for i, _ in result] == [11, 11, None, None, 11]
    bad = copied_runs(ends, 2, 1, 0, narrow_search=True)
    assert bad != [(0, 1)]
    print(f"wide_tail example matched. On 2..3 the narrowed-search model selects {values[bad[0][0]]} instead of 11.")


def layouts(width):
    for offset in (0, (1 << 31) - 3, MAX - width):
        stop = add_u32(offset, width)
        for prefix in ([[], [offset]] if offset else [[]]):
            for mask in range(1 << (width - 1)):
                inner = [offset + k + 1 for k in range(width - 1) if mask >> k & 1]
                for tail in (
                    [stop],                     # No wide end
                    [stop, MOD + 1, MOD + stop],  # All wide ends outside the slice
                    [MOD + 1, MOD + stop],      # Final visible run ends beyond usize
                    [MOD, I64_MAX],
                    [2 * MOD + 1, I64_MAX],
                ):
                    ends = prefix + inner + tail
                    assert ends[0] > 0 and ends[-1] <= I64_MAX
                    assert all(a < b for a, b in zip(ends, ends[1:]))
                    # The pinned check_run_ends tests the final end after an as_usize cast.
                    assert (ends[-1] & MAX) >= stop
                    yield offset, ends


def main():
    check_example()
    width = 6
    cases = checks = empty = clipped = 0
    for offset, ends in layouts(width):
        cases += 1
        for a in range(width + 1):
            for b in range(a, width + 1):
                size = b - a
                start = add_u32(offset, a)
                for previous in (0, MAX - size):
                    expected = intervals(ends, start, size, previous)
                    got = copied_runs(ends, start, size, previous)
                    assert got == expected, (ends, offset, a, b, previous, got, expected)
                    if size:
                        assert got[-1][1] == add_u32(previous, size)
                        clipped += ends[got[-1][0]] > MAX
                    else:
                        empty += 1
                    checks += 1
    assert (cases, checks, empty) == (800, 44_800, 11_200)
    print(f"32-bit index model matched {cases} layouts, {checks} checks, "
          f"{empty} empty and {clipped} with a visible end exceeding usize.")

    # Distinguish the helper's Int64 bound from the outer destination's usize bound.
    half = 1 << 31
    assert copied_runs([half], 0, half, half) == [(0, MOD)]
    try:
        add_u32(half, half)
    except OverflowError:
        print("Separate limit: 2^31 + 2^31 fits Int64 but exceeds a 32-bit logical length.")
    else:
        raise AssertionError("missed overflow")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with Python assertions enabled")
    main()
