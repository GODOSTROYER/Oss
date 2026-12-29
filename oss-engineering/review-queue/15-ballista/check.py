"""Validate shuffle_bench stdout against the 15-ballista fixture (Python 3.9+)."""

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

FULL = 4 * 16 * 8192
TAIL = 16 * 8192 + 7
START = "=== Ballista Shuffle Benchmark ==="
METRICS = "Shuffle metrics (last iteration):"
SAMPLE = re.compile(r"\[(iter|warmup) (\d+)/(\d+)\] write: (\d+\.\d{3})s")
PART = re.compile(r"output_(0|[1-9]\d*)_(rows|batches|last_batch_rows)")


@dataclass(frozen=True)
class Case:
    column: int = 0
    inputs: int = 4
    capacity: int = 2
    delay_ms: int = 0
    rows: int = FULL
    outputs: int = 16
    batch: int = 8192
    tasks: int = 1
    writer: str = "Pipelined"


CASES = {
    "sort": Case(inputs=1, capacity=0, writer="Sort"),
    "single": Case(inputs=1),
    "uniform": Case(),
    "skew": Case(1, capacity=1),
    "skew-slow": Case(1, capacity=1, delay_ms=2),
    "skew-wide": Case(1, capacity=8, delay_ms=2),
    "constant-slow": Case(2, capacity=1, delay_ms=2),
    "tail": Case(2, capacity=1, rows=TAIL),
    "uniform-slow": Case(0, capacity=1, delay_ms=2),
}
MATRICES = {
    "readme": ("uniform-slow", "skew-slow", "constant-slow"),
    "review": tuple(name for name in CASES if name != "uniform-slow"),
    "all": tuple(CASES),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def equal(label, actual, expected):
    require(actual == expected, f"{label} expected {expected!r}, got {actual!r}")


@lru_cache(maxsize=8)
def distributions(outputs):
    """DataFusion 56, one Int64, foldhash 0.2.0 fast::FixedState::with_seed(0)."""
    uniform = [0] * outputs
    skew = [0] * outputs
    for row_id in range(FULL):
        product = (row_id ^ 0x082EFA98EC4E6C89) * 0xC0AC29B7C97C50DD
        digest = (product >> 64) ^ (product & 0xFFFFFFFFFFFFFFFF)
        slot = digest % outputs
        uniform[slot] += 1
        # The fixture substitutes the initial accumulator for every even ID.
        # Its product is zero, so it always routes to output 0.
        skew[slot if row_id % 2 else 0] += 1
    return tuple(uniform), tuple(skew)


def fields_for(block):
    fields = {}
    samples = []
    for line in block.splitlines():
        line = line.strip()
        if line.startswith(("[iter ", "[warmup ")):
            match = SAMPLE.fullmatch(line)
            require(match, f"malformed iteration {line!r}")
            phase, index, count, seconds = match.groups()
            samples.append((phase, int(index), int(count), ms(seconds)))
        elif line and not line.startswith("[") and ":" in line:
            key, value = line.split(":", 1)
            if key.startswith("output_") and key[7:8].isdigit():
                require(PART.fullmatch(key), f"bad metric {key!r}")
            require(key not in fields, f"duplicate field {key}")
            fields[key] = value.strip()
    return fields, samples


def field(fields, key, pattern=r"(\d+)"):
    require(key in fields, f"missing {key}")
    match = re.fullmatch(pattern, fields[key])
    require(match, f"malformed {key} {fields[key]!r}")
    return match.groups()


def number(fields, key, pattern=r"(\d+)"):
    return int(field(fields, key, pattern)[0])


def ms(seconds):
    # Rust prints exactly three decimal places.
    return int(seconds.replace(".", ""))


def check_time(fields, samples, case, expected_batches):
    iters, warmups = map(int, field(fields, "Iterations", r"(\d+) \(warmup (\d+)\)"))
    require(iters > 0, "no timed iterations")
    equal("number of samples", len(samples), iters + warmups)
    minimum = expected_batches * case.delay_ms
    for pos, (phase, index, count, elapsed) in enumerate(samples):
        label = (
            ("warmup", pos + 1, warmups)
            if pos < warmups
            else ("iter", pos - warmups + 1, iters)
        )
        equal("iteration label", (phase, index, count), label)
        require(
            elapsed >= minimum,
            f"{phase} {index} shorter than {minimum} ms of consumer sleeps",
        )
    times = [s[3] for s in samples[warmups:]]
    avg = ms(field(fields, "avg time", r"(\d+\.\d{3})s")[0])
    require(min(times) <= avg <= max(times), "average outside timed range")
    if iters > 1:
        bounds = field(fields, "min/max", r"(\d+\.\d{3})s / (\d+\.\d{3})s")
        equal("min/max", list(map(ms, bounds)), [min(times), max(times)])
    else:
        require("min/max" not in fields, "unexpected min/max for one iteration")

    # Elapsed times are rounded to 1 ms. The rate uses the unrounded mean
    # and a truncating Rust cast. The three possible intervals must intersect.
    rate, tasks = map(
        int, field(fields, "throughput", r"(\d+) rows/s \(total across (\d+) tasks\)")
    )
    equal("throughput tasks", tasks, case.tasks)
    require(rate > 0, "zero throughput")
    half = Fraction(1, 2)
    lo = max(avg - half, Fraction(sum(max(t - half, minimum) for t in times), iters))
    hi = min(avg + half, Fraction(sum(times), iters) + half)
    require(lo <= hi, "average inconsistent with timed iterations")
    numerator = case.rows * tasks * 1000
    require(
        lo * rate <= numerator and hi * (rate + 1) > numerator,
        "throughput inconsistent with unrounded elapsed time and row total",
    )
    return {"iterations": iters, "warmup": warmups, "avg_ms": avg, "rows_per_sec": rate}


def check_metrics(fields, case, counts, require_stats):
    parts = {key for key in fields if PART.fullmatch(key)}
    if case.tasks == 1:
        equal("output_rows", number(fields, "output_rows"), case.rows)
    else:
        require("output_rows" not in fields, "unexpected multi-task output_rows")
    if case.writer == "Sort" or case.tasks > 1:
        require(
            not parts and "active_inputs" not in fields, "unexpected partition metrics"
        )
        return {"checked_outputs": 0, "last_sizes_checked": False}

    equal("active_inputs", number(fields, "active_inputs"), case.inputs)
    brief = {"output_0_rows", "output_0_batches"}
    detailed = bool(parts - brief)
    require(detailed or not require_stats, "missing full partition statistics")
    n = case.outputs if detailed else 1
    for slot, rows in enumerate(counts[:n]):
        expected = {"rows": rows, "batches": (rows + case.batch - 1) // case.batch}
        if detailed:
            # Ballista joins all inputs before flushing the coalescer's tail.
            expected["last_batch_rows"] = 1 + (rows - 1) % case.batch if rows else 0
        for suffix, want in expected.items():
            key = f"output_{slot}_{suffix}"
            equal(key, number(fields, key), want)
            parts.remove(key)
    require(not parts, f"unexpected partition metrics {sorted(parts)}")
    return {
        "checked_outputs": n,
        "last_sizes_checked": detailed,
        "output_0_rows": counts[0],
        "output_0_batches": number(fields, "output_0_batches"),
        "output_0_last_batch_rows": number(fields, "output_0_last_batch_rows")
        if detailed
        else None,
    }


def check_block(block, require_stats=False):
    lines = [s.strip() for s in block.splitlines()]
    equal("results sections", lines.count("=== Results ==="), 1)
    fields, samples = fields_for(block)
    equal("Partitioning", fields.get("Partitioning"), "Hash")
    equal("Schema", fields.get("Schema"), "4 cols (1xstring, 3xint)")
    require(fields.get("Input"), "missing Input")
    writer = field(fields, "Writer", r"(Sort|Pipelined)")[0]
    capacity = delay = 0
    if writer == "Pipelined":
        capacity = number(fields, "Queue capacity", r"(\d+) batches")
        delay = number(fields, "Output 0 delay", r"(\d+) ms/batch")
        require(capacity > 0, "zero queue capacity")
    else:
        require(
            "Queue capacity" not in fields and "Output 0 delay" not in fields,
            "sort reported pipelined controls",
        )
    tasks = (
        number(fields, "Concurrent", r"(\d+) tasks") if "Concurrent" in fields else 1
    )
    case = Case(
        number(fields, "Hash columns", r"\[([012])\]"),
        number(fields, "Inputs/task"),
        capacity,
        delay,
        number(fields, "Total rows"),
        number(fields, "Partitions"),
        number(fields, "Batch size"),
        tasks,
        writer,
    )
    require(
        min(case.inputs, case.outputs, case.batch, case.tasks) > 0, "zero dimensions"
    )
    require(
        case.rows == FULL or case.column == 2 and case.rows == TAIL,
        "expected full fixture or constant --limit 131079",
    )
    equal("metrics sections", lines.count(METRICS), int(tasks == 1))
    if case.column == 2:
        counts = (case.rows,) + (0,) * (case.outputs - 1)
    else:
        counts = distributions(case.outputs)[case.column]
    timing = check_time(
        fields, samples, case, (counts[0] + case.batch - 1) // case.batch
    )
    stats = check_metrics(fields, case, counts, require_stats)
    name = next((n for n, c in CASES.items() if c == case), "additional")
    return dict(name=name, **asdict(case), **timing, **stats)


def check_log(text, require_stats=False):
    require(
        not re.search(
            r"(?im)^\s*(?:error:|thread .*panicked|fatal:|shuffle write failed)", text
        ),
        "failure text in log",
    )
    blocks = re.split(r"(?m)^" + re.escape(START) + r"[ \t]*\r?$", text)[1:]
    require(blocks, "missing benchmark header")
    results = []
    for i, block in enumerate(blocks, 1):
        try:
            results.append(check_block(block, require_stats))
        except ValueError as exc:
            raise ValueError(f"run {i}: {exc}") from exc
    return results


def check_matrix(results, names):
    missing = sorted(set(names) - {r["name"] for r in results})
    require(not missing, "missing expected cases: " + ", ".join(missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "logs", nargs="+", help="one or more stdout logs, or - for stdin"
    )
    parser.add_argument(
        "--matrix", choices=MATRICES, help="require coverage of these pinned settings"
    )
    parser.add_argument(
        "--case", action="append", choices=CASES, default=[], help="require a named run"
    )
    parser.add_argument(
        "--require-partition-stats",
        action="store_true",
        help="require all partition metrics on single-task pipelined runs",
    )
    args = parser.parse_args()
    results = []
    for path in args.logs:
        try:
            text = (
                sys.stdin.read()
                if path == "-"
                else Path(path).read_text(encoding="utf-8")
            )
            results.extend(
                dict(log=path, **r)
                for r in check_log(text, args.require_partition_stats)
            )
        except (OSError, ValueError) as exc:
            parser.exit(1, f"{path}: {exc}\n")
    try:
        check_matrix(results, [*MATRICES.get(args.matrix, ()), *args.case])
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps({"validated_runs": len(results), "runs": results}, indent=2))


if __name__ == "__main__":
    main()
