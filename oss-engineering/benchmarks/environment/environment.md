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
