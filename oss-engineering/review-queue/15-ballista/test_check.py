"""Synthetic logs only. Exercise the parser without invoking Ballista."""

import json
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import check

# Reference vectors for 16 outputs, kept independent of the Python hash loop.
UNIFORM = (
    32767,
    32769,
    32770,
    32769,
    32766,
    32766,
    32768,
    32771,
    32770,
    32767,
    32769,
    32763,
    32769,
    32770,
    32765,
    32769,
)
SKEW = (
    278527,
    16385,
    16385,
    16385,
    16384,
    16381,
    16385,
    16385,
    16384,
    16384,
    16383,
    16384,
    16385,
    16385,
    16382,
    16384,
)


def sample(name="skew-slow", *, detailed=True, tasks=1):
    c = replace(check.CASES[name], tasks=tasks)
    lines = [
        "=== Ballista Shuffle Benchmark ===",
        f"Writer:         {c.writer}",
        f"Inputs/task:    {c.inputs}",
    ]
    if c.writer == "Pipelined":
        lines += [
            f"Queue capacity: {c.capacity} batches",
            f"Output 0 delay: {c.delay_ms} ms/batch",
        ]
    lines += [
        "Partitioning:   Hash",
        f"Hash columns:   [{c.column}]",
        "Input:          /tmp/fixture",
        "Schema:         4 cols (1xstring, 3xint)",
        f"Total rows:     {c.rows}",
        "Partitions:     16",
        "Batch size:     8192",
    ]
    if tasks > 1:
        lines.append(f"Concurrent:     {tasks} tasks")
    lines += [
        "Iterations:     1 (warmup 0)",
        "",
        "  [iter 1/1] write: 0.250s",
        "",
        "=== Results ===",
        "avg time: 0.250s",
        f"throughput: {c.rows * 4 * tasks} rows/s (total across {tasks} tasks)",
    ]
    if tasks == 1:
        lines += ["", "Shuffle metrics (last iteration):"]
        if c.writer == "Pipelined":
            lines.append(f"  active_inputs: {c.inputs}")
            expected = (UNIFORM, SKEW, (c.rows,) + (0,) * 15)[c.column]
            for i, rows in enumerate(expected):
                full, remainder = divmod(rows, 8192)
                lines += [
                    f"  output_{i}_rows: {rows}",
                    f"  output_{i}_batches: {full + bool(remainder)}",
                ]
                if not detailed:
                    break
                lines.append(
                    f"  output_{i}_last_batch_rows: {remainder or min(rows, 8192)}"
                )
            lines += [
                "  Times sum across inputs. write_time includes waits on full queues.",
                "  repart_time: 0.011s (4.4%)",
            ]
        lines += [f"  output_rows: {c.rows}", "  write_time: 0.150s (60.0%)"]
    return "\n".join(lines) + "\n"


class CheckerTests(unittest.TestCase):
    def test_reference_counts(self):
        self.assertEqual(check.distributions(16), (UNIFORM, SKEW))
        for size, first, second in [
            (4, 131072, 327680),
            (8, 65537, 294911),
            (64, 8192, 266239),
            (200, 2637, 263465),
        ]:
            counts = check.distributions(size)
            self.assertEqual((counts[0][0], counts[1][0]), (first, second))
            self.assertEqual(tuple(map(sum, counts)), (524288, 524288))

    def test_both_matrices(self):
        results = check.check_log("".join(sample(name) for name in check.CASES), True)
        for matrix in check.MATRICES.values():
            check.check_matrix(results, matrix)
        self.assertEqual(len(results), 9)
        self.assertEqual(sum(r["checked_outputs"] for r in results), 128)

    def test_summary(self):
        brief = sample(detailed=False)
        self.assertEqual(check.check_log(brief)[0]["checked_outputs"], 1)
        with self.assertRaisesRegex(ValueError, "missing full partition"):
            check.check_log(brief, True)

    def test_two_tasks(self):
        text = sample(tasks=2)
        result = check.check_log(text)[0]
        self.assertEqual(result["rows_per_sec"], 4194304)
        self.assertEqual(result["checked_outputs"], 0)
        with self.assertRaisesRegex(ValueError, "throughput"):
            check.check_log(text.replace("4194304", "2097152"))

    def test_unrounded_rate_and_warmup(self):
        # 0.1014 and 0.3004 seconds print as 0.101 and 0.300. True mean 0.2009.
        source = sample().replace("1 (warmup 0)", "2 (warmup 1)")
        source = source.replace(
            "[iter 1/1] write: 0.250s",
            "[warmup 1/1] write: 0.801s\n  [iter 1/2] write: 0.101s\n  [iter 2/2] write: 0.300s",
        )
        source = source.replace(
            "avg time: 0.250s", "avg time: 0.201s\nmin/max:  0.101s / 0.300s"
        )
        source = source.replace("2097152", str(int(524288 / 0.2009)))
        self.assertEqual(check.check_log(source)[0]["avg_ms"], 201)
        for wrong in (
            source.replace("0.101s /", "0.102s /"),
            source.replace("0.201s", "0.401s"),
            source.replace("[iter 2/2]", "[iter 1/2]"),
        ):
            with self.assertRaises(ValueError):
                check.check_log(wrong)

    def test_bad_runs(self):
        log = sample()
        corruptions = [
            ("active_inputs: 4", "active_inputs: 3", "active_inputs"),
            ("output_rows: 524288", "output_rows: 524287", "output_rows"),
            ("output_0_rows: 278527", "output_0_rows: 262144", "output_0_rows"),
            ("output_4_batches: 2", "output_4_batches: 3", "output_4_batches"),
            (
                "output_8_last_batch_rows: 8192",
                "output_8_last_batch_rows: 0",
                "output_8_last",
            ),
            ("output_15_rows: 16384", "", "missing output_15_rows"),
            (
                "output_13_rows: 16385",
                "output_13_rows: 16385\n  output_13_rows: 16385",
                "duplicate field",
            ),
            (
                "output_15_rows: 16384",
                "output_15_rows: 16384\n  output_16_rows: 0",
                "unexpected partition",
            ),
            ("Hash columns:   [1]", "Hash columns:   [0]", "output_0_rows"),
            ("Output 0 delay: 2", "Output 0 delay: 20", "consumer sleeps"),
            ("2097152 rows/s", "1048576 rows/s", "throughput"),
            ("total across 1 tasks", "total across 2 tasks", "throughput tasks"),
            ("Queue capacity: 1", "Queue capacity: 0", "zero queue"),
            ("=== Results ===", "", "results sections"),
        ]
        for old, new, message in corruptions:
            with self.subTest(old=old):
                self.assertIn(old, log)
                with self.assertRaisesRegex(ValueError, message):
                    check.check_log(log.replace(old, new))

    def test_misrouting_with_unchanged_total(self):
        wrong = (
            sample()
            .replace("output_3_rows: 16385", "output_3_rows: 16384")
            .replace("output_4_rows: 16384", "output_4_rows: 16385")
        )
        with self.assertRaisesRegex(ValueError, "output_3_rows"):
            check.check_log(wrong)

    def test_tail_and_empty_peers(self):
        tail = sample("tail")
        self.assertEqual(check.check_log(tail, True)[0]["output_0_batches"], 17)
        for old, new in [
            ("output_0_last_batch_rows: 7", "output_0_last_batch_rows: 6"),
            ("output_1_last_batch_rows: 0", "output_1_last_batch_rows: 8192"),
            ("output_0_batches: 17", "output_0_batches: 16"),
        ]:
            with self.assertRaises(ValueError):
                check.check_log(tail.replace(old, new))

    def test_pinned_settings_and_missing_logs(self):
        valid = "".join(sample(name) for name in check.MATRICES["readme"])
        for wrong in [
            valid.replace("Queue capacity: 1", "Queue capacity: 2", 1),
            valid.replace("Output 0 delay: 2", "Output 0 delay: 1", 1),
            sample("constant-slow") * 3,
        ]:
            with self.assertRaisesRegex(ValueError, "missing expected cases"):
                check.check_matrix(check.check_log(wrong), check.MATRICES["readme"])
        for bad in (
            "",
            "no benchmark here",
            valid + "thread 'main' panicked",
            valid + check.START + "\n",
        ):
            with self.assertRaises(ValueError):
                check.check_log(bad)

    def test_command_line(self):
        cmd = [
            sys.executable,
            "-B",
            str(Path(check.__file__)),
            "--case",
            "tail",
            "--require-partition-stats",
            "-",
        ]
        good = subprocess.run(
            cmd, text=True, input=sample("tail"), capture_output=True, check=True
        )
        self.assertEqual(json.loads(good.stdout)["validated_runs"], 1)
        bad = subprocess.run(
            cmd,
            text=True,
            input=sample("tail", detailed=False),
            capture_output=True,
            check=False,
        )
        self.assertEqual(bad.returncode, 1)
        self.assertIn("missing full partition", bad.stderr)


if __name__ == "__main__":
    unittest.main()
