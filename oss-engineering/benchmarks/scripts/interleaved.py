#!/usr/bin/env python3
"""Interleaved A/B runner for criterion benchmark binaries.

Runs a baseline and a candidate benchmark binary alternately for several rounds,
swapping which goes first each round, and stores every criterion estimate and raw
sample so the comparison can be recomputed later.

Usage:
  interleaved.py --base-dir <worktree> --cand-dir <worktree> --bench sort_kernel \
      --filter 'regex' --rounds 6 --out <results dir> [--cargo-args '-p arrow --features test_utils']

Both worktrees must already be built (the script builds with --no-run first, outside
the timed part). Run it on an otherwise idle machine; it records the load average
before every run so noisy rounds can be identified. If it is interrupted, run the same
command again: complete rounds are kept and the rest are run.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time


def sh(cmd, cwd, env=None, capture=False):
    e = dict(os.environ)
    if env:
        e.update(env)
    if capture:
        return subprocess.run(cmd, cwd=cwd, env=e, shell=True, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    subprocess.run(cmd, cwd=cwd, env=e, shell=True, check=True)
    return ""


def find_bench_binary(wt, bench, cargo_args):
    out = subprocess.run(
        f"cargo bench {cargo_args} --bench {bench} --no-run --message-format=json",
        cwd=wt, shell=True, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout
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
                if os.path.exists(p):
                    shutil.copy(p, os.path.join(d, f))
            n += 1
    return n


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

    # The benchmark binary runs in another directory, so every path must be absolute.
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    sides = {"base": a.base_dir, "cand": a.cand_dir}
    exes = {k: find_bench_binary(v, a.bench, a.cargo_args) for k, v in sides.items()}
    meta = dict(args=vars(a), exes=exes, started=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                commits={k: sh("git rev-parse HEAD", v, capture=True).strip() for k, v in sides.items()},
                # Tracked files that differ from the commit; must be empty for the commit to describe the binary
                uncommitted={k: sh("git status --porcelain --untracked-files=no", v, capture=True).strip()
                             for k, v in sides.items()},
                runs=[])
    # Resume: a results directory from an interrupted run of the same commits keeps its
    # complete rounds. A round with only one side is run again, so that the two sides of a
    # round are always adjacent in time.
    meta_path = os.path.join(a.out, "meta.json")
    done = set()
    if os.path.exists(meta_path):
        old = json.load(open(meta_path))
        if old.get("commits") != meta["commits"] or old["args"]["filter"] != a.filter:
            sys.exit(f"{a.out} holds results of a different run")
        done = {r for r in range(1, a.rounds + 1) if sum(1 for x in old["runs"] if x["round"] == r) == 2}
        meta["runs"] = [x for x in old["runs"] if x["round"] in done]
        meta["started"] = old["started"]
        meta["resumed"] = old.get("resumed", []) + [time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())]
    boot = open("/proc/sys/kernel/random/boot_id").read().strip()
    for r in range(1, a.rounds + 1):
        if r in done:
            continue
        shutil.rmtree(os.path.join(a.out, f"round{r:02d}"), ignore_errors=True)
        order = ["base", "cand"] if r % 2 == 1 else ["cand", "base"]
        for side in order:
            # A private criterion home per run so stale results can never be picked up.
            home = os.path.join(a.out, "_criterion_tmp")
            shutil.rmtree(home, ignore_errors=True)
            load = open("/proc/loadavg").read().split()[:3]
            t0 = time.time()
            log = sh(f"{exes[side]} --bench {a.criterion_args} '{a.filter}'",
                     cwd=os.path.join(sides[side], "arrow"), env={"CRITERION_HOME": home}, capture=True)
            dest = os.path.join(a.out, f"round{r:02d}", side)
            os.makedirs(dest, exist_ok=True)
            n = collect(home, dest)
            if n == 0:
                sys.exit(f"no criterion results found under {home}; output was:\n{log[-2000:]}")
            open(os.path.join(dest, "stdout.txt"), "w").write(log)
            meta["runs"].append(dict(round=r, side=side, load_before=load, seconds=round(time.time() - t0, 1),
                                     benches=n, boot=boot))
            print(f"round {r} {side}: {n} benchmarks, load {load}, {time.time() - t0:.0f}s", flush=True)
            shutil.rmtree(home, ignore_errors=True)
            json.dump(meta, open(meta_path, "w"), indent=1)
    meta["runs"].sort(key=lambda x: x["round"])
    meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    json.dump(meta, open(meta_path, "w"), indent=1)


if __name__ == "__main__":
    main()
