"""Regression cases for the Cargo result extractor. No Rust installation is needed."""

import gzip
import io
import json
import tempfile
from pathlib import Path
import unittest
from contextlib import redirect_stdout

import arrow_checks as checks

SAMPLE = """    Finished test profile
     Running unittests src/lib.rs (/a folder/target/debug/deps/arrow_ord-0123456789abcdef)

running 3 tests
test sort::parent_offset ... ok
test sort::ignored_control ... ignored, needs a fixture
test sort::panic_control - should panic ... ok

test result: ok. 2 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.03s

   Doc-tests arrow_ord

running 1 test
test src/sort.rs - sort (line 175) ... ok
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
"""


def table(log, *expected):
    with redirect_stdout(io.StringIO()):
        return checks.summary(list(checks.records(log)), set(expected))


class CargoReport(unittest.TestCase):
    def test_target_names_and_counts(self):
        self.assertEqual(
            table(SAMPLE, "parent_offset", "panic_control"),
            "target,passed,ignored\nRunning unittests src/lib.rs arrow_ord,2,1\nDoc-tests arrow_ord,1,0\n",
        )

    def test_requires_an_executed_test(self):
        for name in ("missing", "ignored_control"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                table(SAMPLE, name)

    def test_replay_names_and_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            origin, current = (Path(directory) / f for f in ("archive", "new"))
            groups = list(checks.records(SAMPLE))

            def store(path, identity, results):
                path.write_bytes(gzip.compress(json.dumps([identity, results]).encode()))

            store(origin, "same", groups)
            store(current, "same", list(reversed(groups)))
            with redirect_stdout(io.StringIO()):
                checks.compare(origin, current)
            store(current, "changed", groups)
            with self.assertRaisesRegex(ValueError, "inputs differ"):
                checks.compare(origin, current)
            renamed = list(checks.records(SAMPLE.replace("parent_offset", "other_test")))
            store(current, "same", renamed)
            with self.assertRaisesRegex(ValueError, "names or outcomes"):
                checks.compare(origin, current)

    def test_incomplete_or_failed_runs(self):
        cases = [
            "",
            SAMPLE[: SAMPLE.index("test result:")],
            SAMPLE.replace("3 tests", "2 tests"),
            SAMPLE * 2,
            SAMPLE.replace("ignored_control", "parent_offset"),
            SAMPLE.replace("0 failed", "1 failed"),
            SAMPLE.replace(" ... ok", " ... FAILED"),
            SAMPLE.replace("2 passed", "1 passed"),
            SAMPLE.replace("1 ignored", "0 ignored"),
            SAMPLE.replace("0 filtered out", "1 filtered out"),
            SAMPLE.replace("   Doc-tests arrow_ord", ""),
            SAMPLE + "error: doctest failed\n",
        ]
        for n, data in enumerate(cases):
            with self.subTest(case=n), self.assertRaises(ValueError):
                table(data)


if __name__ == "__main__":
    unittest.main()
