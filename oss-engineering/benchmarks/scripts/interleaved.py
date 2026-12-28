#!/usr/bin/env python3
"""Interleaved A/B runner for criterion benchmark binaries.

Runs a baseline and a candidate benchmark binary alternately for several rounds,
swapping which goes first each round, and stores every criterion estimate and raw
sample so the comparison can be recomputed later.

Usage:
  interleaved.py --base-dir <worktree> --cand-dir <worktree> --bench sort_kernel \
      --filter 'regex' --rounds 6 --out <results dir> [--cargo-args '-p arrow --features test_utils']

The script builds both worktrees with --no-run before timing. Use two clean,
committed worktrees with separate target directories. The runner records the load average
before every run so noisy rounds can be identified. If it is interrupted, run the same
command again. Complete pairs are kept on interrupted runs. If a finished run is
damaged, the runner preserves its files and asks for a fresh directory.
"""
import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path


def capture(cmd, cwd, **env):
    return subprocess.run(cmd, cwd=cwd, env={**os.environ, **env}, check=True,
                          stdout=subprocess.PIPE, text=True).stdout


def save_meta(path, meta):
    tmp = path + ".tmp"
    Path(tmp).write_text(json.dumps(meta, indent=1) + "\n")
    os.replace(tmp, path)


def find_bench_binary(wt, bench, cargo_args):
    out = capture(["cargo", "bench", *shlex.split(cargo_args), "--bench", bench,
                   "--no-run", "--message-format=json"], wt)
    exe = None
    for line in out.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("reason") == "compiler-artifact" and m.get("target", {}).get("name") == bench and m.get("executable"):
            exe = m["executable"]
    if not exe:
        sys.exit(f"could not find benchmark binary for {bench} in {wt}")
    return exe


def collect(crit_dir, dest):
    """Copy new/estimates.json and new/sample.json for every benchmark just run."""
    n = 0
    for root, _dirs, files in os.walk(crit_dir):
        if os.path.basename(root) == "new" and "estimates.json" in files:
            rel = os.path.relpath(os.path.dirname(root), crit_dir)
            d = os.path.join(dest, rel)
            os.makedirs(d, exist_ok=True)
            for f in ("estimates.json", "sample.json", "benchmark.json"):
                p = os.path.join(root, f)
                shutil.copy(p, os.path.join(d, f))
            n += 1
    return n


def complete_pair(out, number, runs):
    """A metadata entry alone cannot establish that the results were saved."""
    pair = [run for run in runs if run["round"] == number]
    order = ["base", "cand"] if number % 2 else ["cand", "base"]
    if [run["side"] for run in pair] != order:
        return False
    cases = []
    for run in pair:
        root = Path(out) / f"round{number:02d}" / run["side"]
        if not (root / "stdout.txt").is_file():
            return False
        folders = [p.parent for p in root.rglob("estimates.json")]
        if not folders or len(folders) != run["benches"]:
            return False
        for folder in folders:
            for name in ("estimates.json", "sample.json", "benchmark.json"):
                try:
                    json.loads((folder / name).read_text())
                except (FileNotFoundError, ValueError):
                    return False
        cases.append({folder.relative_to(root) for folder in folders})
    return cases[0] == cases[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-dir", required=True)
    ap.add_argument("--cand-dir", required=True)
    ap.add_argument("--bench", required=True)
    ap.add_argument("--filter", default="")
    ap.add_argument("--rounds", type=int, default=6)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cargo-args", default="-p arrow --features test_utils")
    ap.add_argument("--criterion-args", default="--noplot")
    a = ap.parse_args()
    if a.rounds < 1:
        ap.error("rounds must be positive")

    # The benchmark binary runs in another directory, so every path must be absolute.
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    sides = {"base": a.base_dir, "cand": a.cand_dir}
    commits = {k: capture(["git", "rev-parse", "HEAD"], v).strip() for k, v in sides.items()}
    if commits["base"] == commits["cand"]:
        sys.exit("baseline and candidate must be different commits")
    exes = {k: find_bench_binary(v, a.bench, a.cargo_args) for k, v in sides.items()}
    if os.path.samefile(*exes.values()):
        sys.exit("both sides use the same binary, use separate Cargo target directories")
    meta = dict(args=vars(a), exes=exes, started=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                binaries={k: hashlib.sha256(Path(v).read_bytes()).hexdigest() for k, v in exes.items()},
                commits=commits,
                # Tracked files that differ from the commit; must be empty for the commit to describe the binary
                uncommitted={k: capture(["git", "status", "--porcelain", "--untracked-files=no"], v).strip()
                             for k, v in sides.items()},
                runs=[])
    if meta["binaries"]["base"] == meta["binaries"]["cand"]:
        sys.exit("baseline and candidate benchmark executables are byte-identical")
    if any(meta["uncommitted"].values()):
        sys.exit("commit tracked worktree changes before measuring")
    # Resume: a results directory from an interrupted run of the same commits keeps its
    # complete rounds. A round with only one side is run again, so that the two sides of a
    # round are always adjacent in time.
    meta_path = os.path.join(a.out, "meta.json")
    done = set()
    if os.path.exists(meta_path):
        old = json.loads(Path(meta_path).read_text())
        if (old.get("commits") != meta["commits"] or old.get("binaries") != meta["binaries"]
                or any(old["args"][key] != meta["args"][key]
                       for key in ("filter", "bench", "cargo_args", "criterion_args", "rounds"))
                or any(old["uncommitted"].values())):
            sys.exit(f"{a.out} holds results of a different run")
        done = {r for r in range(1, a.rounds + 1) if complete_pair(a.out, r, old["runs"])}
        if old.get("finished"):
            if len(done) != a.rounds or len(old["runs"]) != 2 * a.rounds:
                sys.exit(f"completed run has missing or damaged data in {a.out}, use a fresh directory")
            return
        meta["runs"] = [x for x in old["runs"] if x["round"] in done]
        meta["started"] = old["started"]
        meta["resumed"] = old.get("resumed", []) + [time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())]
    elif os.listdir(a.out):
        sys.exit(f"{a.out} must be empty or hold metadata from an interrupted run")
    save_meta(meta_path, meta)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for r in range(1, a.rounds + 1):
        if r in done:
            continue
        shutil.rmtree(os.path.join(a.out, f"round{r:02d}"), ignore_errors=True)
        order = ["base", "cand"] if r % 2 == 1 else ["cand", "base"]
        for side in order:
            # A private criterion home per run so stale results can never be picked up.
            home = os.path.join(a.out, "_criterion_tmp")
            shutil.rmtree(home, ignore_errors=True)
            load = Path("/proc/loadavg").read_text().split()[:3]
            t0 = time.time()
            log = subprocess.run([exes[side], "--bench", *shlex.split(a.criterion_args), a.filter],
                                 cwd=os.path.join(sides[side], "arrow"),
                                 env={**os.environ, "CRITERION_HOME": home}, check=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
            dest = os.path.join(a.out, f"round{r:02d}", side)
            os.makedirs(dest, exist_ok=True)
            n = collect(home, dest)
            if n == 0:
                sys.exit(f"no criterion results found under {home}; output was:\n{log[-2000:]}")
            Path(dest, "stdout.txt").write_text(log)
            meta["runs"].append(dict(round=r, side=side, load_before=load, seconds=round(time.time() - t0, 1),
                                     benches=n, boot=boot))
            print(f"round {r} {side}: {n} benchmarks, load {load}, {time.time() - t0:.0f}s", flush=True)
            shutil.rmtree(home, ignore_errors=True)
            save_meta(meta_path, meta)
        if not complete_pair(a.out, r, meta["runs"]):
            sys.exit(f"missing, corrupt or unmatched results in round {r}")
    meta["runs"].sort(key=lambda x: x["round"])
    meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save_meta(meta_path, meta)


if __name__ == "__main__":
    main()
