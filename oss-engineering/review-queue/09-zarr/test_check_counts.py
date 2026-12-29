"""Run python test_check_counts.py with the standard library only."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from check_counts import check_counts


class CountTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.trees = [root / "base", root / "after"]
        self.files = [root / "base.json", root / "after.json"]
        self.data = []
        for i, tree in enumerate(self.trees):
            source = tree / "src/zarr/__init__.py"
            source.parent.mkdir(parents=True)
            source.touch()
            cases = {}
            for name, chunks in (
                ("small-C", 64),
                ("below-C", 10),
                ("below-F", 10),
                ("exact-C", 10),
                ("exact-F", 10),
                ("repeated-F", 128),
                ("large-F", 1),
                ("shuffle-C", 64),
                ("zstd-C", 64),
            ):
                read = 0 if i and name not in ("shuffle-C", "zstd-C") else chunks
                cases[name + "-read"] = {"chunks": chunks, "submissions": read}
                cases[name + "-write"] = {"chunks": chunks, "submissions": chunks}
            self.data.append({"source": str(source), "cases": cases})
        self.save()

    def save(self):
        for path, report in zip(self.files, self.data):
            path.write_text(json.dumps(report), encoding="utf-8")

    def test_valid_pair(self):
        summary = check_counts(*self.files, trees=self.trees)
        self.assertEqual(
            summary.splitlines(),
            [
                "raw reads 7 cases, 233 chunks, before/after submissions 233 0",
                "codec reads 2 cases, 128 chunks, before/after submissions 128 128",
                "writes 9 cases, 361 chunks, before/after submissions 361 361",
            ],
        )

    def test_same_change_in_both_reports(self):
        for report in self.data:
            report["cases"].pop("large-F-read")
        self.save()
        with self.assertRaisesRegex(ValueError, "missing .*large-F-read"):
            check_counts(*self.files)

    def test_extra_case(self):
        self.data[1]["cases"]["another-read"] = {"chunks": 1, "submissions": 0}
        self.save()
        with self.assertRaisesRegex(ValueError, "unexpected .*another-read"):
            check_counts(*self.files)

    def test_each_integer_is_checked(self):
        for i, report in enumerate(self.data):
            for case, row in report["cases"].items():
                for field, original in row.items():
                    with self.subTest(side=i, case=case, field=field):
                        row[field] = original + 1
                        self.save()
                        with self.assertRaisesRegex(ValueError, case):
                            check_counts(*self.files)
                        row[field] = original

    def test_totals_can_hide_a_change(self):
        self.data[1]["cases"]["zstd-C-read"]["submissions"] -= 1
        self.data[1]["cases"]["shuffle-C-read"]["submissions"] += 1
        self.save()
        with self.assertRaisesRegex(ValueError, "after zstd-C-read"):
            check_counts(*self.files)

    def test_duplicate_keys_and_wrong_types(self):
        for value in ("false", "0.0", '"0"', "null", '0, "submissions": 0'):
            with self.subTest(value=value):
                invalid = json.dumps(self.data[1]).replace(
                    '"submissions": 0', '"submissions": ' + value, 1
                )
                self.files[1].write_text(invalid, encoding="utf-8")
                with self.assertRaises(ValueError):
                    check_counts(*self.files)

    def test_reversed_or_reused_sources(self):
        with self.assertRaisesRegex(ValueError, "base small-C-read"):
            check_counts(*reversed(self.files))
        with self.assertRaisesRegex(ValueError, "does not match"):
            check_counts(*self.files, trees=self.trees[::-1])
        self.data[1]["source"] = self.data[0]["source"]
        self.save()
        with self.assertRaisesRegex(ValueError, "different imports"):
            check_counts(*self.files)


if __name__ == "__main__":
    unittest.main()
