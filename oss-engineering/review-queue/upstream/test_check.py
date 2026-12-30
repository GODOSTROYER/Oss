"""Exercise duplicate detection, metadata handling and cross-rank counting."""

import io
import unittest

import check

REPO = "org/repo"
KEY = (REPO, 12)
ROW = [REPO, 12, "open", "0" * 40, ["a", "b", "c"]]
SELECTED = {(REPO, "a"): {1}, (REPO, "b"): {1, 2}}
PRIOR = {(REPO, "a"): {1, 3}}


class Overlap(unittest.TestCase):
    def test_shared_file_across_ranks(self):
        table, counts = check.matches([ROW], {KEY}, SELECTED, PRIOR)
        self.assertEqual(counts["selected"], 1)
        self.assertEqual(counts["shared"], 1)
        self.assertIn(",1 2,3,3,a | b\n", table)

    def test_archive_only(self):
        table, counts = check.matches([ROW], {KEY}, {}, PRIOR)
        self.assertEqual(counts["selected"], 0)
        self.assertEqual(counts["shared"], 1)
        self.assertIn(",,1 3,3,a\n", table)

    def test_independent_repositories(self):
        table, counts = check.matches([ROW], {KEY}, {("another/repo", "a"): {4}}, {})
        self.assertEqual(counts["shared"], 0)
        self.assertEqual(len(table.splitlines()), 1)

    def test_missing_duplicate_or_incomplete(self):
        for invalid in [[], [ROW, ROW], [ROW[:4] + [[]]], [ROW[:4] + [["a", "a"]]],
                        [ROW[:3] + ["", ["a"]]], [[REPO, 12, "closed", "", ["a"]]]]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                check.matches(invalid, {KEY}, SELECTED, PRIOR)

    def test_issue_and_pr_statuses(self):
        doc = "[12 draft](https://github.com/org/repo/pull/12)"
        rows = "link,state,head\nhttps://github.com/org/repo/pull/12,draft," + "1" * 40 + "\n"
        check.references(doc, io.StringIO(rows))
        with self.assertRaisesRegex(ValueError, "out of date"):
            check.references(doc, io.StringIO(rows.replace("draft", "merged")))
        with self.assertRaisesRegex(ValueError, "missing status"):
            check.references(doc, io.StringIO(rows.replace("pull/12", "pull/21")))

    def test_result_count(self):
        rows = "rank,repository,scope,query,limit,returned,results\n1,org/repo,open_pr,sort,30,2,1\n"
        with self.assertRaisesRegex(ValueError, "missing or repeated"):
            check.queries({1: REPO}, io.StringIO(rows))


if __name__ == "__main__":
    unittest.main()
