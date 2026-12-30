"""Recreate the expected sparse-batch observations for this CPython replay."""

import sys
from pathlib import Path


def observations():
    yield "variant path slots concurrency views_before_callback outcome"
    for version in ("inline", "cooperative"):
        for concurrency in (2, 4, 8):
            for path in ("codec", "batched", "fused"):
                for slots in (37, 128):
                    # Slot zero and then every fifth slot are empty. Only the
                    # current group is live in the seven-slot batched path.
                    width = 7 if path == "batched" else slots
                    work = sum(i % 5 != 0 for i in range(width))
                    outcome = "cancelled"
                    if version == "cooperative":
                        work = min(work, 1 if path == "fused" else concurrency)
                    elif path == "fused":
                        outcome = "completed"
                    yield f"{version} {path} {slots} {concurrency} {work} {outcome}"


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("in-flight.log")
    if p.read_text().splitlines() != list(observations()):
        raise SystemExit(f"Unexpected cancellation results in {p}")
    print("Matched all 36 sparse-batch scheduling observations.")
