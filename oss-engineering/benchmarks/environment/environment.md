# Verification environment

Captured: 2026-12-24T22:14:51Z (UTC). Ephemeral cloud container; hardware is shared/virtualized, so absolute timings carry VM noise.

```
kernel:   Linux 6.18.44-fc-v5705 x86_64
os:       Ubuntu 24.04.5 LTS
cpu:      Intel(R) Xeon(R) Processor @ 2.10GHz x 4 vCPU (1 thread/core, 1 socket)
caches:   L1d cache: 192 KiB (4 instances);L2 cache: 8 MiB (4 instances);L3 cache: 260 MiB (1 instance);
memory:   15Gi RAM, no swap
disk:     60G free
gpu:      none
rustc:    rustc 1.97.0 (2d8144b78 2026-07-07)
cargo:    cargo 1.97.0 (c980f4866 2026-06-30)
go:       go version go1.27.5 linux/amd64
java:     openjdk version "21.0.13.1" 2026-11-17
python:   Python 3.13.18
uv:       uv 0.11.32 (x86_64-unknown-linux-gnu)
clang:    Ubuntu clang version 18.1.3 (1ubuntu1)
gcc:      gcc (Ubuntu 13.3.0-6ubuntu2~24.04.2) 13.3.0
perf:     perf version 6.8.12 (Ubuntu linux-tools 6.8 binary on a 6.18 Firecracker guest)
hyperfine: hyperfine 1.18.0
valgrind: valgrind-3.22.0
```

## Measurement limits (verified)

- `perf stat` hardware events (cycles, instructions, cache-misses) are **not supported** in this VM; only software events (task-clock, cpu-clock sampling with call graphs) work.
- No GPU: GPU utilization, GPU memory and tokens/s on accelerators cannot be measured here.
- 4 vCPU / 15 GB: no multi-node cluster behaviour, no large-scale (100 GB+) datasets.
- Deterministic alternatives available: valgrind/cachegrind instruction counts, allocation counters, operation counts (files opened, requests issued, rows scanned).

## Additions for the arrow-rs sort work (2026-12-25)

- **Toolchain.** arrow-rs pins Rust in `rust-toolchain.toml` (1.100.1 at commit `11f2fdb6`). Cargo picks it up inside
  the repository. A Cargo project outside the repository that depends on the crates by path needs a copy of that
  file, or it builds with the machine default (1.97.0) and the two sides of a comparison are not built alike.
- **Timing noise.** The original version 4 run avoided concurrent builds, but a
  [fixed workload](../raw-results/arrow-rs-sort-sliced/machine-steadiness/) varied even at
  low load. Criterion records load per process in `meta.json`. The timing harness records
  it at the start of each round. Small differences need additional evidence.
- **Order.** Baseline and candidate binaries are built once and run alternately; who goes first swaps each round
  (`scripts/interleaved.py`, and `investigations/arrow-rs-sort-sliced/final/harness/measure.sh`).
- **Instruction counts.** `valgrind --tool=cachegrind --cache-sim=no <binary>` gives the same count on every run of
  the same binary and input. The harness runs the sort N times after building its input; the count for building
  the input alone (N = 0) is subtracted and the rest divided by N.
- **Allocations.** A counting global allocator in the harness (`src/bin/alloc.rs`) reports bytes requested and the
  number of allocations for one call. Deterministic.
- **Original run.** One virtual x86-64 host, without hardware counters or Arm measurements. Reviewers installed `typos-cli` using a scratch virtual environment.

## Follow-up environment on December 27–28, 2026

The [follow-up report](../candidate/arrow-rs-sort-sliced-follow-up.md) uses a second
virtualized Linux host. The [narrower comparison](../candidate/arrow-rs-sort-sliced-list-only.md)
uses the same second host. The original, repeat and narrower timings are separate series.

| Component | Configuration |
|---|---|
| OS and kernel | Debian 13.7, Linux 6.18.64, x86-64 |
| CPU | AMD EPYC 7763 reported by KVM, five logical CPUs available, four CPUs of cgroup quota |
| Memory | 16 GiB cgroup limit |
| Original revision | `11f2fdb6`, rustc 1.100.1 (`20ddd0171`), Cargo 1.100.1 |
| Newer revision | `aa1980e4`, rustc 1.101.0 (`4fe83d837`), Cargo 1.101.0 |
| Standalone reproducer | Released Arrow 60.2.0 and 60.3.0, rustc 1.100.1, [separate lockfiles](../../pull-requests/arrow-rs-sort-sliced/reproducer/) |
| Tooling | Valgrind 3.28.1, GCC 14.2.0, Python 3.12.14, typos 1.53.0 |
| Timing | Linux CPU 3 using `taskset` or process affinity. Default release and bench profiles. No native CPU flags. |
| List and LargeList compatibility checks | Rust 1.88.0 for the two library checks. Rust 1.101.0 for the two WebAssembly targets. |
| Local checks | Four Cargo build jobs for the main candidate. Incremental builds disabled, test and dev debug information disabled. |

The standalone harnesses use the toolchain file from each worktree and the dependency
locks captured for this follow-up. Archived December 25 builds may have resolved different
external versions. See [tree IDs](../../repositories/pins.md) for the exact revisions.

Only execution time measurements need a quiet CPU. The builds, tests, allocation counts
and Cachegrind simulations overlapped. Timed programs ran sequentially after that work.
Pinning reduces migration. It does not reserve a core on the physical host. The canary
records short checks before and after the timing session and cannot rule out jitter in
between. Cachegrind's `Bcm` is a simulated conditional branch miss count. No hardware
counter or Arm result is claimed.

The combined ListView and row-count experiments ran in a later session on December 28.
The visible Linux kernel, CPU model, logical CPU count, quota, Rust toolchains
and Valgrind version matched. The underlying physical host was not identified.
Interpret each series against its own baseline.
