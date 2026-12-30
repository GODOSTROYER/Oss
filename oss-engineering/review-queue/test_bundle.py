"""Check the downloadable archive against unpacked changes, without extraction."""

import stat
import tempfile
import unittest
from datetime import date
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from bundle import build, verify


class BundleTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="test bundle ")
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "test.zip"
        self.files = {"01/01-sort.diff": b"patch", "01/SOURCE.txt": b"pin"}
        self.when = date(2026, 12, 30)
        build(self.path, self.files, self.when)

    def test_reproducible_and_exclusive(self):
        verify(self.path, self.files)
        other = self.path.with_name("copy.zip")
        build(other, dict(reversed(self.files.items())), self.when)
        self.assertEqual(self.path.read_bytes(), other.read_bytes())
        with self.assertRaises(FileExistsError):
            build(self.path, {}, self.when)
        verify(self.path, self.files)

    def test_changed_bytes_or_missing_entry(self):
        for changes in ({"01/SOURCE.txt": b"PIN"}, {"extra.diff": b"extra"}):
            with self.assertRaises(ValueError):
                verify(self.path, {**self.files, **changes})

    def test_extra_patch(self):
        with ZipFile(self.path, "a") as archive:
            archive.writestr("01/previous.diff", "earlier version")
        with self.assertRaisesRegex(ValueError, "ZIP members"):
            verify(self.path, self.files)

    def test_link_instead_of_source(self):
        link = ZipInfo("01/SOURCE.txt")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with ZipFile(self.path, "w") as archive:
            archive.writestr(link, b"pin")
        with self.assertRaisesRegex(ValueError, "Non-file"):
            verify(self.path, {link.filename: b"pin"})


if __name__ == "__main__":
    unittest.main()
