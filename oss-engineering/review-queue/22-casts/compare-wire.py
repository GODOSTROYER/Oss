# SPDX-License-Identifier: Apache-2.0
"""Usage: python3 compare-wire.py base.csv after.csv > comparison.csv"""

import csv
import sys

N = 32_768
SHORT = (N, 128 * (N - 1) + 1, 0, 128 * (N - 1))
# Each tuple gives rows, logical bytes, spare capacity and out-of-line bytes.
CASES = {
    "tiny": (3, 48, 0, 24),
    "tiny-spare": (3, 48, 1, 24),
    "empty-and-wide": (3, 13, 0, 13),
    "empty-at-cap": (3, 13, 13, 13),
    "empty-over-cap": (3, 13, 14, 13),
    "all-wide": (N, 128 * N, 0, 128 * N),
    "all-thirteen": (N, 13 * N, 0, 13 * N),
    "short-first": SHORT,
    "short-middle": SHORT,
    "short-last": SHORT,
    "half-inline": (N, 24 * (N - 1), 0, 12 * (N - 1)),
    "alternating": (N, 140 * (N // 2), 0, 128 * (N // 2)),
    "mostly-inline": (N, 12 * N + 1, 0, 13),
}
INPUT = ["rows", "input_bytes", "input_capacity", "external_bytes"]
METRICS = ["shared", "blocks", "block_capacity", "payload_bytes", "ipc_bytes"]


def read(path):
    data = {}
    with open(path, newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["case", *INPUT, *METRICS]:
            raise SystemExit(f"Unexpected columns in {path}")
        for row in reader:
            name = row.pop("case")
            if name not in CASES or name in data or None in row:
                raise SystemExit(f"Unexpected or duplicate row {name!r} in {path}")
            values = {key: int(value) for key, value in row.items()}
            count, span, spare, external = CASES[name]
            if [values[k] for k in INPUT] != [count, span, span + spare, external]:
                raise SystemExit(f"Unexpected fixture {name} in {path}")
            data[name] = values
    if data.keys() != CASES.keys():
        raise SystemExit(f"Missing rows in {path} {sorted(CASES.keys() - data.keys())}")
    return data


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    base, after = map(read, sys.argv[1:])
    output = csv.writer(sys.stdout, lineterminator="\n")
    pairs = [f"{s}_{k}" for k in METRICS for s in ("base", "after")]
    output.writerow(["case", *INPUT, *pairs, "ipc_delta_bytes"])
    errors = []
    for name, (_, span, spare, external) in CASES.items():
        before, now = base[name], after[name]
        delta = now["ipc_bytes"] - before["ipc_bytes"]
        fields = [r[k] for k in METRICS for r in (before, now)]
        output.writerow([name, *(now[k] for k in INPUT), *fields, delta])
        eligible = span == external and span + spare <= 2 * external
        for side, row, share in [("base", before, False), ("after", now, eligible)]:
            if row["shared"] != int(share):
                errors.append(f"{name} {side} unexpected sharing")
            if row["payload_bytes"] != external:
                errors.append(f"{name} {side} unexpected out-of-line byte count")
            if row["blocks"] < 1 or row["block_capacity"] < row["payload_bytes"]:
                errors.append(f"{name} {side} invalid block accounting")
            if share and (row["blocks"], row["block_capacity"]) != (1, span + spare):
                errors.append(f"{name} {side} unexpected shared buffer")
            if row["ipc_bytes"] < row["payload_bytes"]:
                errors.append(f"{name} {side} invalid uncompressed stream size")
        if delta > 0:
            errors.append(f"{name} IPC grew by {delta} bytes")
    if errors:
        raise SystemExit("\n".join(errors))
    shared = sum(row["shared"] for row in after.values())
    print(
        f"{len(CASES)} cases passed, {shared} shared after, no IPC growth",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
