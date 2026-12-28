"""Run with python3 -m unittest discover -s benchmarks/scripts from oss-engineering."""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import follow_up
import interleaved
import list_only
from report_data import paired_counts, read_criterion, read_harness, read_json, read_mre

SCRIPTS = Path(__file__).resolve().parent
RAW = SCRIPTS.parent / "raw-results/arrow-rs-sort-sliced"
ENGINEERING = SCRIPTS.parents[1]
DRAFTS = ENGINEERING / "pull-requests/arrow-rs-sort-sliced"


class ReportTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)

    def test_archived_report_and_pr_table(self):
        subprocess.run([sys.executable, SCRIPTS / "fill_report.py", "--check"], cwd=self.tmp, check=True)
        table = subprocess.check_output([sys.executable, SCRIPTS / "pr_table.py", RAW / "criterion-list"],
                                        cwd=self.tmp, text=True)
        report = (SCRIPTS.parent / "candidate/arrow-rs-sort-sliced.md").read_text()
        self.assertIn(table, report)
        self.assertIn(table, (DRAFTS / "pr-description-draft.md").read_text())
        self.assertNotIn("@@", report)

    def test_issue_matches_reproducer_and_recorded_output(self):
        draft = (DRAFTS / "issue-draft.md").read_text()
        self.assertIn((DRAFTS / "reproducer/src/main.rs").read_text(), draft)
        sample = (RAW / "reproducer-arrow-60.2.0.txt").read_text().splitlines()
        self.assertIn("\n".join(sample[:2]), draft)

    def test_reproducer_pins_every_arrow_crate(self):
        root = DRAFTS / "reproducer"
        for manifest, version, count in [(root, "60.2.0", 15), (root / "60.3.0", "60.3.0", 16)]:
            self.assertIn(f'arrow = "={version}"', (manifest / "Cargo.toml").read_text())
            pairs = re.findall(r'^name = "(arrow(?:-[\w-]+)?)"\nversion = "([^"]+)"$',
                               (manifest / "Cargo.lock").read_text(), re.M)
            self.assertEqual(len(pairs), count)
            self.assertIn(("arrow-ord", version), pairs)
            self.assertEqual({pin for _, pin in pairs}, {version})

    def test_follow_up_report(self):
        subprocess.run([sys.executable, SCRIPTS / "follow_up.py", "--check"], cwd=self.tmp, check=True)
        self.assertNotIn("@@", follow_up.REPORT.read_text())
        with zipfile.ZipFile(follow_up.FOLLOW / "mixed-endpoints/checks.zip") as logs:
            self.assertIsNone(logs.testzip())
            self.assertIn(b"278 passed; 0 failed", logs.read("tests.log"))
            self.assertIn(b"Finished", logs.read("clippy.log"))

    @unittest.skipUnless(shutil.which("git"), "requires git apply")
    def test_experiment_harness_patches(self):
        source = ENGINEERING / "investigations/arrow-rs-sort-sliced/final"
        for name, cases in [("rotated", follow_up.ENDPOINT_CASES), ("combined", follow_up.COMBINED_CASES),
                            ("bound", follow_up.BOUND_CASES)]:
            with self.subTest(name=name):
                copy = self.tmp / name
                (copy / "harness/src/bin").mkdir(parents=True)
                for path in ("mixed.py", "harness/src/bin/mixed.rs"):
                    shutil.copyfile(source / path, copy / path)
                for step in (("combined", "bound") if name == "bound" else (name,)):
                    subprocess.run(["git", "apply", "--whitespace=error", source / f"{step}-harness.diff"],
                                   check=True, cwd=copy)
                driver = ast.parse((copy / "mixed.py").read_text())
                names = [ast.literal_eval(node.value) for node in driver.body
                         if isinstance(node, ast.Assign) and node.targets[0].id == "CASES"]
                self.assertEqual(names, [cases])
                self.assertIn("rotate_left", (copy / "harness/src/bin/mixed.rs").read_text())

    def test_combined_variant_logs_and_inputs(self):
        self.verify_experiment("combined", follow_up.COMBINED_CASES)

    def test_row_count_variant_logs_and_inputs(self):
        self.verify_experiment("bound", follow_up.BOUND_CASES)

    def verify_experiment(self, variant, cases):
        trial = follow_up.FOLLOW / f"mixed-{variant}"
        checks, table = follow_up.mixed_table(trial, cases)
        self.assertEqual(len(checks["runs"]), len(cases) * 10 * 2)
        self.assertIn(table, follow_up.REPORT.read_text())
        source = ENGINEERING / "investigations/arrow-rs-sort-sliced/final"
        with zipfile.ZipFile(trial / "checks.zip") as logs:
            self.assertIsNone(logs.testzip())
            provenance = logs.read("source.log").decode()
            for name in (f"{variant}.diff", f"{variant}-harness.diff"):
                self.assertIn(hashlib.sha256((source / name).read_bytes()).hexdigest(), provenance)
            for commit in checks["commits"].values():
                self.assertIn(commit, provenance)
            self.assertIn(b"278 passed; 0 failed", logs.read("tests.log"))
            self.assertIn(b"7 passed; 0 failed", logs.read("tests.log"))
            for name in ("msrv", "clippy"):
                self.assertIn(b"Finished", logs.read(name + ".log"))
            if variant == "bound":
                self.assertIn(b"Finished", logs.read("harness-clippy.log"))
            self.assertEqual(logs.read("fmt.log") + logs.read("typos.log"), b"")
            diff = logs.read(f"diff-{variant}.log").decode()
            self.assertEqual(diff.count("arrays 400000, oracle mismatches 0, panics 0"), 2)
            self.assertIn("arrays 20000, oracle mismatches 7268, panics 0", diff)
            hashes = re.findall(r"^[a-f0-9]{64} ", diff, re.M)
            self.assertEqual(len(hashes), 2)
            self.assertEqual(hashes[0], hashes[1])

    def test_list_only_report_and_draft(self):
        subprocess.run([sys.executable, SCRIPTS / "list_only.py", "--check"], cwd=self.tmp, check=True)
        report = list_only.REPORT.read_text()
        draft = (DRAFTS / "list-only-draft.md").read_text()
        meta, table = follow_up.criterion_table(list_only.DATA / "criterion.zip", list_only.LIST_TITLES)
        self.assertNotIn("@@", report)
        self.assertIn(table, report)
        self.assertIn(table, draft)
        self.assertIn(table, (DRAFTS / "CONTRIBUTION-REPORT.md").read_text())
        self.assertIn((DRAFTS / "reproducer/src/main.rs").read_text(), draft)
        sample = (RAW / "list-only/reproducer-arrow-60.3.0.txt").read_text().splitlines()
        self.assertIn("\n".join(sample[:2]), draft)
        for revision in meta["commits"].values():
            self.assertIn(revision[:8], report)

    def test_mixed_rows_require_matching_binaries_pairs_and_samples(self):
        root = self.tmp / "mixed"
        shutil.copytree(RAW / "mixed", root)
        path = root / "time.json"
        source = read_json(path)
        broken = read_json(path)
        broken["binaries"]["base"] = "another build"
        path.write_text(json.dumps(broken))
        with self.assertRaisesRegex(ValueError, "different binaries"):
            follow_up.mixed_table(root)
        broken = dict(source, runs=source["runs"][:-1])
        path.write_text(json.dumps(broken))
        with self.assertRaisesRegex(ValueError, "unbalanced timing pairs"):
            follow_up.mixed_table(root)
        source["runs"][0]["samples"][0][0] += 1
        path.write_text(json.dumps(source))
        with self.assertRaisesRegex(ValueError, "invalid mixed-row timing"):
            follow_up.mixed_table(root)

    def test_control_requires_complete_and_consistent_event_counts(self):
        root = self.tmp / "controls"
        shutil.copytree(list_only.DATA / "mixed", root)
        path = root / "count.json"
        counts = read_json(path)
        _, table = follow_up.mixed_table(root, unchanged=True)
        self.assertNotIn(" | -0 |", table)
        path.write_text(json.dumps(dict(counts, finished=None)))
        with self.assertRaisesRegex(ValueError, "incomplete mixed-row run"):
            follow_up.mixed_table(root)
        events = counts["runs"][0]["total"]
        events["Ir"] += 1
        path.write_text(json.dumps(counts))
        with self.assertRaisesRegex(ValueError, "changed instruction total"):
            follow_up.mixed_table(root, unchanged=True)
        events["Bcm"] = events["Bc"] + 1
        path.write_text(json.dumps(counts))
        with self.assertRaisesRegex(ValueError, "invalid simulation counts"):
            follow_up.mixed_table(root)

    def test_summary_tools_validate_complete_runs(self):
        for source, count in [(RAW / "criterion-list", 8), (RAW / "superseded/criterion-list", 6),
                              (RAW / "follow-up/criterion.zip", 8), (RAW / "list-only/criterion.zip", 4)]:
            proc = subprocess.run([sys.executable, SCRIPTS / "pr_table.py", source],
                                  text=True, capture_output=True, check=True, cwd=self.tmp)
            self.assertEqual(len(proc.stdout.splitlines()), count + 2)
            self.assertNotIn("-0.0%", proc.stdout)
        proc = subprocess.run([sys.executable, SCRIPTS / "harness_summary.py",
                               RAW / "harness", "--rounds", "8", "--md"],
                              text=True, capture_output=True, check=True, cwd=self.tmp)
        self.assertEqual(len(proc.stdout.splitlines()), 60)
        # A complete prefix must still be rejected if a later round was expected.
        proc = subprocess.run([sys.executable, SCRIPTS / "harness_summary.py",
                               RAW / "harness", "--rounds", "10"], cwd=self.tmp, capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"incomplete timing pairs", proc.stderr)

    def test_ranked_report_matches_generators(self):
        # Regenerate away from the checkout so this remains a read-only check.
        source = ENGINEERING / "research"
        dest = self.tmp / "research"
        data = dest / "data"
        data.mkdir(parents=True)
        for name in ("wave-cde-structured.json", "wave-ab-structured.json"):
            shutil.copyfile(source / "data" / name, data / name)
        for name in ("make_sort_entry.py", "make_adjudication.py", "build_ranked.py"):
            shutil.copyfile(source / "data" / name, data / name)
            subprocess.run([sys.executable, name], cwd=data, check=True, stdout=subprocess.PIPE)
        for name in ("data/arrow-rs-sort-entry.json", "data/adjudication.json", "ranked-opportunities.md"):
            self.assertEqual((source / name).read_bytes(), (dest / name).read_bytes(), name)

    def test_patch_identity_and_workspace_log(self):
        # Tie the recorded test evidence to the exact diffs and source snapshots.
        review = ENGINEERING / "reviews/arrow-rs-sort-sliced/round2"
        verification = (review / "verification.md").read_text()
        for name in ("0001-bench.diff", "0002-fix.diff"):
            diff = ENGINEERING / "implementation/arrow-rs-sort-sliced" / name
            self.assertIn(f"{hashlib.sha256(diff.read_bytes()).hexdigest()}  {name}", verification)
        with zipfile.ZipFile(review / "verification-logs.zip") as logs:
            self.assertIsNone(logs.testzip())
            suite = logs.read("current-workspace-network.log").decode()
            self.assertIn("test sort::tests::test_sort_sliced_list ... ok", suite)
            self.assertNotIn("test result: FAILED", suite)
            results = re.findall(r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;", suite, re.M)
            self.assertEqual(len(results), 80)
            self.assertEqual(tuple(sum(map(int, column)) for column in zip(*results)), (8912, 0, 34))
            for name in ("diff-main.log", "diff-select.log"):
                run = logs.read(name).decode()
                self.assertEqual(run.count("arrays 400000, oracle mismatches 0, panics 0"), 2)
                self.assertIn("arrays 20000, oracle mismatches 7268, panics 0", run)
                digests = re.findall(r"^[a-f0-9]{64} ", run, re.M)
                self.assertEqual(len(digests), 2)
                self.assertEqual(digests[0], digests[1])
                self.assertIn(digests[0].strip(), verification)

    def test_list_only_verification(self):
        review = ENGINEERING / "reviews/arrow-rs-sort-sliced/round2"
        notes = (review / "list-only.md").read_text()
        for name in ("0001-bench.diff", "0002-fix.diff"):
            diff = ENGINEERING / "implementation/arrow-rs-sort-sliced/list-only" / name
            self.assertIn(f"{hashlib.sha256(diff.read_bytes()).hexdigest()}  {name}", notes)
        with zipfile.ZipFile(review / "list-only-logs.zip") as logs:
            self.assertIsNone(logs.testzip())
            suite = logs.read("workspace.log").decode()
            self.assertIn("test sort::tests::test_sort_sliced_list ... ok", suite)
            self.assertNotIn("test result: FAILED", suite)
            results = re.findall(r"^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;", suite, re.M)
            self.assertEqual(len(results), 80)
            self.assertEqual(tuple(sum(map(int, column)) for column in zip(*results)), (8912, 0, 34))
            run = logs.read("diff-list.log").decode()
            self.assertEqual(run.count("arrays 400000, oracle mismatches 0, panics 0"), 2)
            self.assertIn("arrays 20000, oracle mismatches 7268, panics 0", run)
            digest = re.findall(r"^[a-f0-9]{64} ", run, re.M)
            self.assertEqual(len(digest), 2)
            self.assertEqual(digest[0], digest[1])
            self.assertIn(digest[0].strip(), notes)
            for side in ("base", "cand"):
                self.assertEqual(logs.read(f"bench-{side}.log").count(b"Success"), 4)
            mutant = logs.read("mutations.log").decode()
            self.assertEqual(len(re.findall("^verified .* detected$", mutant, re.M)), 6)
            self.assertEqual(len(re.findall("^verified .* pass$", mutant, re.M)), 3)
            self.assertIn("worktree clean", mutant)
            for log in ("wasm32-wasip1", "wasm32-unknown-unknown", "msrv", "ord-clippy", "full-clippy"):
                self.assertIn(b"Finished", logs.read(f"{log}.log"))
            for log in ("fmt", "typos"):
                self.assertEqual(logs.read(f"{log}.log"), b"")

    def test_missing_and_corrupt_samples(self):
        root = self.tmp / "criterion"
        source = RAW / "criterion-list"
        meta = read_json(source / "meta.json")
        meta["args"]["rounds"] = 2
        meta["runs"] = meta["runs"][:4]
        for name in ("round01", "round02"):
            shutil.copytree(source / name, root / name)
        (root / "meta.json").write_text(json.dumps(meta))
        read_criterion(root)
        labels = dict(meta["commits"], cand=meta["commits"]["base"])
        (root / "meta.json").write_text(json.dumps(dict(meta, commits=labels)))
        with self.assertRaisesRegex(ValueError, "identical commits"):
            read_criterion(root)
        (root / "meta.json").write_text(json.dumps(meta))
        path = next(root.glob("round02/cand/*/sample.json"))
        data = read_json(path)
        data["times"] = [2 * t for t in data["times"]]
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "median differs"):
            read_criterion(root)
        shutil.rmtree(path.parent)
        with self.assertRaisesRegex(ValueError, "unexpected cases"):
            read_criterion(root)

    def test_incomplete_timing_and_mismatched_commits(self):
        for name in ("harness", "harness-one-codegen-unit"):
            shutil.copytree(RAW / name, self.tmp / name)
        root = self.tmp / "harness"
        commits = read_json(RAW / "criterion-list/meta.json")["commits"]
        with self.assertRaisesRegex(ValueError, "wrong cand commit"):
            read_harness(root, dict(commits, cand="bad"))
        path = root / "timing-cand-8.tsv"
        path.write_text(path.read_text().splitlines()[0])
        with self.assertRaisesRegex(ValueError, "missing or duplicate"):
            read_harness(root, commits)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "incomplete timing pairs"):
            read_harness(root, commits)

    def test_duplicate_counts_and_truncated_reproducer(self):
        path = self.tmp / "bad.tsv"
        path.write_text("base\tcase\t12\nbase\tcase\t10\n")
        with self.assertRaisesRegex(ValueError, "invalid row"):
            paired_counts(path, {("case",)})
        with self.assertRaisesRegex(ValueError, "five reproducer runs"):
            read_mre(path)
        path.write_text("whole array, 1 call: 1ms\nsame rows, 32 slices: missing\n" * 5)
        with self.assertRaisesRegex(ValueError, "invalid duration"):
            read_mre(path)

    @unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("sha256sum"), "Linux harness")
    def test_harness_filters_times_and_rejects_changed_inputs(self):
        """Exercise the real shell driver with small stand-ins in place of Rust and Cachegrind."""
        program = ENGINEERING / "investigations/arrow-rs-sort-sliced/final/harness/measure.sh"
        tools = self.tmp / "fake tools"
        tools.mkdir()
        build, out = self.tmp / "build dir", self.tmp / "results"
        for side in ("base", "cand"):
            dest = build / f"target-{side}/release"
            dest.mkdir(parents=True)
            (build / f"{side}.commit").write_text(side + "\n")
            for name, body in {
                "count": "exit 1",  # The simulated Valgrind below handles these calls.
                "alloc": "printf 'case\\t200\\t1\\n'",
                "timing": """case "$1" in
    --list) printf 'include this\\nexclude this\\n' ;;
    --exact) printf '%s\\t1.0\\t0.9\\t41\\n' "$2" ;;
    *) exit 1 ;;
esac""",
            }.items():
                (dest / name).write_text("#!/bin/sh\n" + body + "\n")
                (dest / name).chmod(0o755)
        fake = tools / "valgrind"
        fake.write_text("""#!/bin/sh
case " $* " in
    *" 0 "*) echo 'I refs: 1,000' ;;
    *) echo 'I refs: 51,000' ;;
esac
""")
        fake.chmod(0o755)
        env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}")

        def measure(rounds=2, pattern="^include "):
            return subprocess.run(["sh", program, build, out, str(rounds), "50", pattern],
                                  env=env, cwd=self.tmp, capture_output=True, text=True)

        first = measure(0)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual((out / "cases.txt").read_text(), "include this\n")
        self.assertFalse((out / "timing-base-1.tsv").exists())
        result = measure()
        self.assertEqual(result.returncode, 0, result.stderr)
        target = out / "timing-cand-2.tsv"
        self.assertEqual(target.read_text(), "include this\t1.0\t0.9\t41\n")
        (out / "timing-round-2.done").unlink()
        target.write_text("incomplete")
        self.assertEqual(measure().returncode, 0)
        self.assertEqual(target.read_text(), "include this\t1.0\t0.9\t41\n")
        self.assertNotEqual(measure(pattern=".*").returncode, 0)
        (build / "target-base/release/count").write_text("changed")
        self.assertNotEqual(measure().returncode, 0)

    def test_resume_keeps_complete_pairs_only(self):
        # Simulate an interruption on the second side of round two.
        out = self.tmp / "run with spaces"
        dirs = [self.tmp / name for name in ("base", "cand")]
        for d in dirs:
            (d / "arrow").mkdir(parents=True)
            (d / "binary").write_text(d.name)
        calls = []

        def bench(argv, **kwargs):
            calls.append(kwargs["cwd"])
            if len(calls) == 4:
                raise InterruptedError()
            new = Path(kwargs["env"]["CRITERION_HOME"]) / "bench/new"
            new.mkdir(parents=True)
            for f in ("benchmark.json", "estimates.json", "sample.json"):
                (new / f).write_text("{}")
            return subprocess.CompletedProcess(argv, 0, stdout="ok")

        def git(cmd, cwd):
            return Path(cwd).name if "rev-parse" in cmd else ""

        argv = ["interleaved", "--base-dir", str(dirs[0]), "--cand-dir", str(dirs[1]),
                "--out", str(out), "--bench", "sort_kernel", "--rounds", "2"]
        with patch.object(sys, "argv", argv), patch.object(interleaved, "capture", git), \
             patch.object(interleaved, "find_bench_binary", lambda d, *_: str(Path(d) / "binary")), \
             patch.object(subprocess, "run", bench):
            with self.assertRaises(InterruptedError):
                interleaved.main()
            interleaved.main()
            meta = (out / "meta.json").read_bytes()
            interleaved.main()
            self.assertEqual(meta, (out / "meta.json").read_bytes())
            self.assertEqual([Path(p).parent.name for p in calls],
                             ["base", "cand", "cand", "base", "cand", "base"])
            # A finished archive must never be silently replaced. An interrupted
            # run, however, should remeasure both sides of the damaged pair.
            sample = out / "round01/base/bench/sample.json"
            sample.write_text("{")
            with self.assertRaisesRegex(SystemExit, "damaged data"):
                interleaved.main()
            self.assertEqual(sample.read_text(), "{")
            unfinished = json.loads(meta)
            del unfinished["finished"]
            (out / "meta.json").write_text(json.dumps(unfinished))
            interleaved.main()
            self.assertEqual([Path(p).parent.name for p in calls[6:]], ["base", "cand"])
            self.assertEqual(sample.read_text(), "{}")
            self.assertEqual(len(read_json(out / "meta.json")["runs"]), 4)
            (dirs[0] / "binary").write_text("changed")
            with self.assertRaisesRegex(SystemExit, "different run"):
                interleaved.main()


if __name__ == "__main__":
    unittest.main()
