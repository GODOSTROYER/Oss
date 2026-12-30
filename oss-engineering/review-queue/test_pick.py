"""Exercise the patch selector without any upstream checkout or network."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pick


class SelectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="selection tests ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = "review-queue/08-example"
        self.file = self.root / self.folder / "subdir/cache.diff"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(
            b"diff --git a/src/code b/src/code\n"
            b"--- a/src/code\n+++ b/src/code\n@@ -1 +1 @@\n-old\n+new\n"
        )
        self.tree = self.root / "upstream source"
        self.code = self.tree / "src/code"
        self.code.parent.mkdir(parents=True)
        self.code.write_bytes(b"old\n")
        self.record = {
            "file": self.file.relative_to(self.root).as_posix(),
            "sha256": pick.digest(self.file),
            "before": {"src/code": pick.digest(self.code)},
            "after": {"src/code": hashlib.sha256(b"new\n").hexdigest()},
        }

    def test_disposable_application(self):
        files = pick.check_patch(self.root, self.folder, self.record, self.tree)
        self.assertEqual(files, {"src/code"})
        self.assertEqual(self.code.read_bytes(), b"old\n")
        self.assertFalse((self.tree / ".git").exists())

    def test_changed_base_is_rejected(self):
        self.code.write_bytes(b"different\n")
        with self.assertRaisesRegex(ValueError, "Base differs"):
            pick.check_patch(self.root, self.folder, self.record, self.tree)
        self.assertEqual(self.code.read_bytes(), b"different\n")

    def test_changed_result_is_rejected(self):
        self.record["after"]["src/code"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Applied result differs"):
            pick.check_patch(self.root, self.folder, self.record, self.tree)

    def test_changed_patch_is_rejected(self):
        self.file.write_bytes(self.file.read_bytes().replace(b"+new", b"+other"))
        with self.assertRaisesRegex(ValueError, "Changed patch"):
            pick.check_patch(self.root, self.folder, self.record)

    def test_wrong_case_or_path_is_rejected(self):
        for bad in ("../escape.diff", "review-queue/07-other/change.diff", "/x.diff"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pick.check_patch(self.root, self.folder, dict(self.record, file=bad))

    def test_export_only_once(self):
        dest = self.root / "export"
        row = {"rank": 8, "source": "example", "stage": "Review", "patches": [self.record]}
        entry = {"example": {"repo": "owner/repo", "revision": "a" * 40}}
        with patch.object(pick, "ROOT", self.root):
            pick.export(dest, [row], entry)
            self.assertEqual((dest / "08/01-cache.diff").read_bytes(), self.file.read_bytes())
            self.assertIn("owner/repo/tree/" + "a" * 40, (dest / "08/SOURCE.txt").read_text())
            with self.assertRaisesRegex(ValueError, "Destination exists"):
                pick.export(dest, [row], entry)

    def test_all_ranks(self):
        data = pick.read_json(pick.QUEUE / "current.json")
        cases = pick.read_json(pick.QUEUE / "catalog.json")
        handoff = (pick.QUEUE / "HANDOFF.md").read_text()
        self.assertEqual(len(pick.validate(data, cases, handoff)), 24)
        data["ranks"][0]["stage"] = "Feedback"
        with self.assertRaisesRegex(ValueError, "Handoff disagrees"):
            pick.validate(data, cases, handoff)
        data["ranks"].pop()
        with self.assertRaisesRegex(ValueError, "every rank"):
            pick.validate(data, cases, handoff)

    def test_selected_links_track_revisions_and_patch_order(self):
        data = pick.read_json(pick.QUEUE / "current.json")
        handoff = (pick.QUEUE / "HANDOFF.md").read_text()
        index = (pick.QUEUE / "SELECTED.md").read_text()
        pick.check_index(data, handoff, index)
        first = data["ranks"][0]
        first["patches"].reverse()
        with self.assertRaisesRegex(ValueError, "patch links"):
            pick.check_index(data, handoff, index)
        first["patches"].reverse()
        revision = data["sources"][first["source"]]["revision"]
        with self.assertRaisesRegex(ValueError, "patch links"):
            pick.check_index(data, handoff, index.replace(revision, "f" * 40, 1))
        first["patches"].pop()
        with self.assertRaisesRegex(ValueError, "patch links"):
            pick.check_index(data, handoff, index)

    def test_selected_counts(self):
        data = pick.read_json(pick.QUEUE / "current.json")
        handoff = (pick.QUEUE / "HANDOFF.md").read_text()
        index = (pick.QUEUE / "SELECTED.md").read_text()
        for name in ("patches", "files", "repositories"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "count differs"):
                pick.check_index(data, handoff, index.replace(name + "**", "items**"))

    def test_duplicate_json_field_is_rejected(self):
        file = self.root / "data.json"
        file.write_text('{"rank": 3, "rank": 4}')
        with self.assertRaises(ValueError):
            pick.read_json(file)


if __name__ == "__main__":
    unittest.main()
