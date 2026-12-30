"""Check the portable Catalyst results and XML importer without running Maven."""

import tempfile
import unittest
from pathlib import Path

import native


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jars = native.read(native.HERE / "native-jars.csv", native.JARS)
        cls.cases = native.read(native.HERE / "native-tests.csv", native.RESULTS)
        cls.scala = set(native.expected())

    def test_saved_results(self):
        native.validate_jars(self.jars)
        native.validate_cases(self.cases)

    def test_missing_or_repeated_case(self):
        for changed in (self.cases[:-1], sorted(self.cases + self.cases[:1])):
            with self.assertRaises(ValueError):
                native.validate_cases(changed)

    def test_ignored_case(self):
        changed = [(s, t, "passed") for s, t, _ in self.cases]
        with self.assertRaisesRegex(ValueError, "master overlay"):
            native.validate_cases(changed)

    def test_renamed_case_at_fixed_count(self):
        for is_scala in (True, False):
            cases = list(self.cases)
            i = next(i for i, row in enumerate(cases) if (row in self.scala) == is_scala)
            suite, test, status = cases[i]
            cases[i] = (suite, test + " changed", status)
            with self.subTest(scala=is_scala), self.assertRaises(ValueError):
                native.validate_cases(sorted(cases))

    def test_dependency_order(self):
        jars = list(self.jars)
        jars[0], jars[1] = jars[1], jars[0]
        with self.assertRaisesRegex(ValueError, "classpath entry"):
            native.validate_jars(jars)

    def test_compile_order(self):
        jars = list(self.jars)
        i, j = [n for n, row in enumerate(jars) if row[1]][:2]
        pos, _, sha, name = jars[j]
        jars[j] = (pos, jars[i][1], sha, name)
        with self.assertRaisesRegex(ValueError, "repeated compile"):
            native.validate_jars(jars)

    def test_shared_snapshot_digest(self):
        jars = list(self.jars)
        shared = (native.HERE / "classpath.sha256").read_text()
        i = next(
            n
            for n, row in enumerate(jars)
            if row[-1].startswith(native.SPARK) and row[-1] in shared
        )
        pos, compile_order, _, name = jars[i]
        jars[i] = (pos, compile_order, "0" * 64, name)
        with self.assertRaisesRegex(ValueError, "overlay mismatch"):
            native.validate_jars(jars)

    def test_xml(self):
        sample = (
            '<testsuite name="pkg.Example" tests="2" errors="0" failures="0">'
            '<testcase name="one"/><testcase name="two"><skipped/></testcase></testsuite>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            xml = folder / "TEST-sample.xml"
            xml.write_text(sample)
            self.assertEqual(
                list(native.collect_tests(folder)),
                [("Example", "one", "passed"), ("Example", "two", "ignored")],
            )
            for changed in (
                sample.replace('tests="2"', 'tests="3"'),
                sample.replace('errors="0"', 'errors="1"'),
                sample.replace("<skipped/>", "<failure/>"),
                sample.replace("<skipped/>", "<error/>"),
            ):
                xml.write_text(changed)
                with self.assertRaises(ValueError):
                    list(native.collect_tests(folder))


if __name__ == "__main__":
    unittest.main()
