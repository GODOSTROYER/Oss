# delta-kernel-rs #3235 / #3233: heap accounting for incremental scans

Pinned commit: `bfa35448832c3a2abc28e0b7d4ade4a26caee4e7` (main, 2026-12-24, v0.32.0), rustc 1.97, arrow 60, release build.

- `harness/`: standalone crate with a counting global allocator. Path dependencies point at `/home/user/upstream/delta-io__delta-kernel-rs`.
- `patches/`: throwaway prototypes. `apply_*.py <clone>` edits a clone; `*.diff` shows the result. Not PR-ready: some comments are wrong because of search-and-replace.
  - `a1`: no key clone; seen = live_adds + removes + pruned adds, all disjoint
  - `a2`: one classification map, split into the public sets at the end
  - `box`: `Box<str>` fields (#3233)
- `micro/dedup.rs`: std-only model of the dedup step, for instruction counts.
- `results/matrix-bfa3544.txt`: raw output, 3 repetitions.

## Commands

```bash
W=<scratch dir>; R=/home/user/upstream/delta-io__delta-kernel-rs
./build_variant.sh $R $W/ism-base
./build_variant.sh $R $W/ism-a1 apply_a1.py
./build_variant.sh $R $W/ism-a2 apply_a2.py
./build_variant.sh $R $W/ism-box apply_box.py
./build_variant.sh $R $W/ism-a1box apply_a1.py apply_box.py

# gen <dir> <commits> <file actions per commit> <shape> <stats bytes>
$W/ism-base gen $W/tables/append10k  10  1000  append 500
$W/ism-base gen $W/tables/append100k 100 1000  append 500
$W/ism-base gen $W/tables/append1m   100 10000 append 500   # 702 MB on disk
$W/ism-base gen $W/tables/churn100k  100 1000  churn  500
$W/ism-base gen $W/tables/readd100k  100 1000  readd  500
$W/ism-base gen $W/tables/dv100k     100 1000  dv     500
$W/ism-base gen $W/tables/one50k     1   50000 append 500
./run_matrix.sh $W $W/tables 3

rustc -O --edition 2021 -o $W/dedup micro/dedup.rs
valgrind --tool=callgrind --callgrind-out-file=/dev/null $W/dedup base append 100000   # also none, a1, a2; churn

# project tests, with a1 applied to the clone
CARGO_BUILD_JOBS=2 cargo test -p delta_kernel --test incremental_scan
CARGO_BUILD_JOBS=2 cargo test -p delta_kernel --lib --features adaptive-metadata-in-dev -- incremental_scan log_replay
```

`live` and `allocs` repeat to within a few hundredths of a MB and a few hundred counts. `peak` on multi-commit tables varies widely
because the default engine reads commits ahead. `t` is wall time on a loaded shared machine: indicative only.
