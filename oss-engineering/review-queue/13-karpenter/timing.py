"""Illustrate timer sensitivity near T=150s. Standard library only. No controller execution."""

from argparse import ArgumentParser
from json import loads
from pathlib import Path

S = 1_000_000_000
MS = S // 1000
END = 150 * S  # baseline's 5-second poll falls exactly on disappearance


def require(test, message):
    if not test:
        raise ValueError(message)


def due(phase_ms):
    """Instant status round trip. Stored transition precedes actual Delete by phase_ms."""
    age = 20 * S + phase_ms * MS  # 0, 5, 10, 15 and 20 s are fixed
    for _ in range(8):
        require(20 * S <= age < 120 * S, "growth assumption failed")
        age += age // 4
    # For phase 0 this step still uses quarter-age. For 159 and 160 ms it caps.
    elapsed = age - phase_ms * MS
    return elapsed + min(age // 4, 30 * S)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("counts", type=Path, help="saved counts.json")
    rows = loads(parser.parse_args().counts.read_text(encoding="utf-8"))["rows"]
    peak = max(rows, key=lambda r: r["candidate"]["lag_ns"])
    added = max(r["candidate"]["lag_ns"] - r["base"]["lag_ns"] for r in rows)
    sample = peak["duration_ms"] * MS
    require(
        sample == 149012 * MS and due(0) < sample < due(0) + 30 * S, "anchor changed"
    )
    require(due(0) + 30 * S - sample == peak["candidate"]["lag_ns"], "anchor mismatch")
    print("Saved max lag and max added lag (ns)", peak["candidate"]["lag_ns"], added)

    before, after = due(159), due(160)
    require(before < END < after, "phase boundary changed")
    retry = before + 30 * S  # pending at 149.998003400 s, delay already capped
    examples = [
        ("159 ms phase, no events", retry, 29_998_003_400),
        ("160 ms phase, no events", after, 2_963_866),
        (
            "159 ms, immediate Node update at 150.025 s",
            min(retry, END + 25 * MS),
            25_000_000,
        ),
        ("159 ms, no worker from 179 s to 183 s", max(retry, 183 * S), 33 * S),
    ]
    require(179 * S <= retry < 183 * S, "worker outage misses requeue")
    for label, observed, expected in examples:
        require(observed - END == expected, label)
        print(f"Modeled lag {expected / S:12.9f} s    {label}")


if __name__ == "__main__":
    main()
