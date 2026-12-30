"""Offline tests for paired results and review package evidence."""

import hashlib
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import paired
import verify


def measurement():
    # Median of paired ratios is 1.25, whereas the ratio of the medians is 0.8.
    return {
        "rows": [
            {"base": {"us": 2}, "after": {"us": 4}},
            {"after": {"us": 4.0}, "base": {"us": 8}},
        ],
        "summary": {
            "us": {
                "base": 5,
                "after": 4,
                "ratio": 1.25,
                "min": 0.5,
                "max": 2,
                "higher": 1,
            }
        },
    }


class PairedTests(unittest.TestCase):
    def test_alternating_pairs(self):
        data = measurement()
        self.assertEqual(paired.summarize(data["rows"]), data["summary"])

    def test_incomplete_or_misordered_pairs(self):
        first, second = measurement()["rows"]
        for rows in ([], [first], [first, first], [second, first]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                paired.summarize(rows)

    def test_missing_or_invalid_metrics(self):
        invalid = (0, -1, float("nan"), float("inf"), True, None, "4")
        for metrics in [{}, {"ms": 4}, *({"us": value} for value in invalid)]:
            rows = measurement()["rows"]
            rows[1]["after"] = metrics
            with self.subTest(metrics=metrics), self.assertRaises(ValueError):
                paired.summarize(rows)


def check_package(filename, data, markers=("started", "passed"), *, receipts=""):
    with tempfile.TemporaryDirectory() as tmp, patch.object(verify, "ROOT", Path(tmp)):
        folder = Path(tmp) / "02-example"
        folder.mkdir()
        revision = "a" * 40
        (folder / "README.md").write_text(revision)
        (folder / "change.diff").write_text(
            "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n"
        )
        (folder / filename).write_text(json.dumps(data))
        checks = {}
        with zipfile.ZipFile(folder / "checks.zip", "w") as logs:
            if receipts:
                logs.writestr("fingerprints.log", "recorded\n" + receipts)
                checks["fingerprints.log"] = ["recorded"]
            checks["run.log"] = markers
            logs.writestr("run.log", "started\npassed\n")
        # Recompute outer digests to exercise the summary and receipt checks.
        verify.check_case(
            {
                "folder": folder.name,
                "revision": revision,
                "files": {p.name: verify.digest(p) for p in folder.iterdir()},
                "checks": checks,
                "patches": {
                    "change.diff": {"before": {"x": "1" * 64}, "after": {"x": "2" * 64}}
                },
            }
        )


class PackageTests(unittest.TestCase):
    def test_ordinary_and_write_control_summaries(self):
        for filename in ("measurements.json", "write-control.json"):
            with self.subTest(filename=filename):
                data = measurement()
                check_package(filename, data)
                data["summary"]["us"]["ratio"] = 0.8
                with self.assertRaisesRegex(ValueError, "Stale summary"):
                    check_package(filename, data)

    def test_boolean_cannot_replace_numeric_summary(self):
        data = measurement()
        self.assertEqual(data["summary"]["us"]["higher"], 1)
        data["summary"]["us"]["higher"] = True
        with self.assertRaisesRegex(ValueError, "Invalid summary numbers"):
            check_package("measurements.json", data)

    def test_duplicate_metric_cannot_shadow_another(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "measurements.json"
            text = json.dumps(measurement()).replace('"us": 2', '"us": 8, "us": 2', 1)
            path.write_text(text)
            with self.assertRaisesRegex(ValueError, "Duplicate JSON field"):
                verify.check_measurements(path)

    def test_extra_replay_patch_requires_its_own_source_hashes(self):
        with self.assertRaisesRegex(ValueError, "Unexpected patch list"):
            check_package("extra.diff", measurement())

    def test_interleaved_checks_both_comparisons(self):
        data = {"comparison": measurement(), "same_codec": measurement()}
        check_package("interleaved.json", data)
        for name in data:
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "Stale summary"),
            ):
                bad = measurement()
                bad["summary"]["us"]["higher"] = 0
                check_package("interleaved.json", {**data, name: bad})
        with self.assertRaisesRegex(ValueError, "Unexpected comparisons"):
            check_package("interleaved.json", {"comparison": measurement()})

    def test_exact_log_receipts(self):
        readme = hashlib.sha256(b"a" * 40).hexdigest()
        run = hashlib.sha256(b"started\npassed\n").hexdigest()
        receipts = [
            "Upstream revision " + "a" * 40,
            f"{readme}  README.md",
            f"sha256 {run} run.log",
            f"sha256 {verify.digest(Path(paired.__file__))} paired.py",
            "1" * 64 + " *base/x",
            "2" * 64 + "  after/x",
            # Unknown labels and unrelated local commits are outside the package.
            "0" * 64 + "  ../README.md",
            "0" * 64 + "  shared/run.log",
            "local snapshot commit " + "b" * 40,
        ]
        check_package("measurements.json", measurement(), receipts="\r\n".join(receipts))

    def test_altered_log_receipts(self):
        for label in ("README.md", "run.log", "base/x", "after/x", "paired.py"):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "Stale SHA-256"):
                check_package("measurements.json", measurement(), receipts="0" * 64 + "  " + label)
        with self.assertRaisesRegex(ValueError, "Stale upstream revision"):
            check_package("measurements.json", measurement(), receipts="upstream revision " + "b" * 40)

    def test_log_requires_every_marker(self):
        check_package("measurements.json", measurement())
        with self.assertRaisesRegex(ValueError, "Missing evidence"):
            check_package("measurements.json", measurement(), ("started", "absent"))


class HandoffTests(unittest.TestCase):
    def test_handoff_ranks_links_and_stages(self):
        handoff = (verify.ROOT / "HANDOFF.md").read_text(encoding="utf-8")
        readme = (verify.ROOT / "README.md").read_text(encoding="utf-8")
        catalog = json.loads((verify.ROOT / "catalog.json").read_text(encoding="utf-8"))

        def table(heading):
            block = handoff.split(f"| {heading} |", 1)[1].split("\n\n", 1)[0]
            return [[s.strip() for s in line.strip("|").split("|")] for line in block.splitlines()[2:]]

        # Rank 1 has its own report. Check its link without opening files outside the queue.
        links = ["../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md"]
        for rank, case in enumerate(catalog, 2):
            self.assertRegex(case["folder"], rf"^{rank:02d}-[a-z0-9-]+$")
            links.append(case["folder"] + "/")
        ranks = table("Rank")
        self.assertEqual([r[0] for r in ranks], [str(i) for i in range(1, 25)])
        labels = {
            "Review": "ready for owner review",
            "Feedback": "ready as feedback on existing PRs",
            "Split": "partly ready",
            "Comparison": "for comparison",
        }
        groups = {stage: [] for stage in labels}
        for (rank, link, stage, *_), target in zip(ranks, links, strict=True):
            self.assertRegex(link, rf"^\[[^]]+\]\({re.escape(target)}\)$")
            self.assertIn(stage, groups)
            groups[stage].append(rank)
        self.assertTrue(groups["Review"])
        self.assertEqual(
            [row[:3] for row in table("Stage")],
            [[stage, ", ".join(ids), str(len(ids))] for stage, ids in groups.items() if ids],
        )
        totals = ", ".join(
            f"**{len(ids)}** {labels[stage]}" for stage, ids in groups.items() if ids
        ) + "."
        self.assertIn(totals, handoff)
        self.assertIn(totals, readme)
        self.assertIn(f"## All {len(ranks)} contributions", handoff)
        self.assertIn(f"[All {len(ranks)} contributions and remaining decisions](HANDOFF.md)", readme)


if __name__ == "__main__":
    unittest.main()
