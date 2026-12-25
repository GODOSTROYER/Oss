#!/usr/bin/env python3
"""Run a command on one CPU, and only keep the run if the CPU was steady around it.

On a shared or virtual machine the speed of a CPU can change from one second to the next
without the load average showing it (a neighbour on the same physical core, for example).
This wrapper times a fixed workload (canary/canary.c) on the chosen CPU before and after
the command. The command's output is kept only if every canary reading is within
--tol percent of --ref. Otherwise it waits for the CPU to settle and runs the command again.

The decision uses the canary only, never the command's own result, so it cannot favour
one side of a comparison.

Usage:
  steady.py --cpu 3 --canary ./canary --ref 284.0 --tol 2 --log steady.log -- command args...
  steady.py --cpu 3 --canary ./canary --calibrate        # prints a reference level

Every attempt is appended to --log as one tab-separated line:
  kept|redo|gave-up  <attempts so far>  <canary before, ms>  <canary after, ms>  <waits>  <command>
"""
import argparse
import statistics
import subprocess
import sys
import time


def canary(a, reps):
    out = subprocess.run(["taskset", "-c", str(a.cpu), a.canary, str(reps)], check=True,
                         stdout=subprocess.PIPE, text=True).stdout
    return [float(line.split()[0]) for line in out.splitlines()]


def steady(a, values):
    return all(abs(v / a.ref - 1) * 100 <= a.tol for v in values)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpu", type=int, required=True)
    ap.add_argument("--canary", required=True)
    ap.add_argument("--ref", type=float)
    ap.add_argument("--tol", type=float, default=2.0)
    ap.add_argument("--log")
    ap.add_argument("--max-attempts", type=int, default=6)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()

    if a.calibrate:
        # Median of 40 readings; fails if they are not within 2% of it
        v = canary(a, 40)
        ref = statistics.median(v)
        spread = (max(v) - min(v)) / ref * 100
        print(f"{ref:.1f}")
        print(f"cpu {a.cpu}: median {ref:.1f} ms, min {min(v):.1f}, max {max(v):.1f}, spread {spread:.1f}%",
              file=sys.stderr)
        sys.exit(0 if spread <= 4.0 else 1)

    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd or a.ref is None:
        ap.error("need --ref and a command")
    attempt = 0
    while True:
        attempt += 1
        waits = 0
        before = canary(a, 2)
        while not steady(a, before):
            waits += 1
            time.sleep(2)
            before = canary(a, 2)
        p = subprocess.run(["taskset", "-c", str(a.cpu)] + cmd, stdout=subprocess.PIPE)
        after = canary(a, 2)
        ok = steady(a, after)
        verdict = "kept" if ok else ("gave-up" if attempt >= a.max_attempts else "redo")
        if a.log:
            with open(a.log, "a") as f:
                f.write("\t".join([verdict, str(attempt), "/".join(f"{x:.1f}" for x in before),
                                   "/".join(f"{x:.1f}" for x in after), str(waits), " ".join(cmd)]) + "\n")
        if verdict != "redo":
            sys.stdout.buffer.write(p.stdout)
            sys.exit(p.returncode)


if __name__ == "__main__":
    main()
