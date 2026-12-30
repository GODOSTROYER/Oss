"""Check the Spark classpath and replay validators against changed inputs, offline."""

import hashlib
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import check
import classpath


class Dependencies(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("classpath.sha256", "runtime.json"):
            shutil.copyfile(classpath.HERE / name, self.root / name)
        self.manifest = self.root / "classpath.sha256"
        self.rows = self.manifest.read_text().splitlines()
        local = patch.object(classpath, "HERE", self.root)
        local.start()
        self.addCleanup(local.stop)

    def test_inventory(self):
        _, entries = classpath.pins()
        self.assertEqual(len(entries), 201)
        self.assertEqual(sum(p.startswith(classpath.SPARK) for p, _ in entries), 20)

    def test_missing_or_repeated_entry(self):
        for rows in (self.rows[1:], self.rows[:-1] + self.rows[:1]):
            self.manifest.write_text("\n".join(rows))
            with self.assertRaises(ValueError):
                classpath.pins()

    def test_changed_spark_digest(self):
        n = next(i for i, row in enumerate(self.rows) if "  org/apache/spark/" in row)
        self.rows[n] = "0" * 64 + self.rows[n][64:]
        self.manifest.write_text("\n".join(self.rows))
        with self.assertRaisesRegex(ValueError, "Spark hash"):
            classpath.pins()

    def test_wrong_classpath_order(self):
        for name in ("a.jar", "b.jar"):
            (self.root / name).write_bytes(name.encode())
        entries = [(n, hashlib.sha256(n.encode()).hexdigest()) for n in ("a.jar", "b.jar")]
        file = self.root / "order"
        file.write_text("b.jar" + classpath.os.pathsep + "a.jar")
        with self.assertRaisesRegex(ValueError, "Unexpected bytes"):
            classpath.validate(file, {}, entries)

    def test_changed_cached_artifact_stops_before_download(self):
        path = self.root / "existing.jar"
        path.write_bytes(b"other")
        with patch.object(classpath.subprocess, "run") as launch:
            with self.assertRaisesRegex(ValueError, "Unexpected bytes"):
                classpath.obtain(self.root, (path.name, "1" * 64))
            launch.assert_not_called()


class Captures(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        with ZipFile(check.HERE / "master.zip") as saved:
            for name in check.expected_files():
                (self.root / name).write_bytes(saved.read(name))

    def broken(self, name, old, new):
        p = self.root / name
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))
        with self.assertRaises(ValueError), redirect_stdout(io.StringIO()):
            check.verify(self.root, "master")

    def test_baseline_must_fail(self):
        self.broken("status.log", "tests base rc=1", "tests base rc=0")

    def test_both_sides_must_exercise_the_same_names(self):
        self.broken("tests-after.log", "- SPARK-62181:", "- Other test:")

    def test_collapse_evidence_must_match(self):
        self.broken("collapse-after.log", "ADDS int-control 10 1 1", "ADDS int-control 10 2 2")


if __name__ == "__main__":
    unittest.main()
