# Optional Callgrind cross-check

[Per-process counts](counts.csv) cover 36 fixtures. Each count is the guest
instruction total (Ir) for eight casts including output disposal. Each build
gave identical counts on two launches for all 36. The revision used fewer
instructions in 31 cases and more in five. Two reductions were only 368
instructions across eight casts on paths with over 25 million instructions.

All five increases were for fixed inputs converted to BinaryView. The
13-byte dense case rose 9.81%, the 8-byte dense case 1.59%, and the two
128-byte cases with nulls and the three-row slice of a 4 MiB parent each
rose by less than 1%. The dense 12-byte case fell 14.27%. Ir depends on the
compiler, allocator and guest instruction set. One instruction can process
many bytes. Ir does not measure cycles, bandwidth or elapsed time.

[prepare.py](prepare.py) pins the [probe](../probe.rs), keeps its fixtures
and initial checked cast, then replaces the sampling loop. The [client
requests](request.c) enable collection only for the cast loop. Counts
include dispatch, allocations, drops, loop overhead and the edges of the
two request functions. Fixture setup, validation and printing run with
collection off. A separate pilot raised a Valgrind heap growth warning.
All four recorded runs used a fixed glibc mmap threshold and one arena,
with no such warning.

## Check the saved CSV

Run from this directory with Python 3.10 or later. This checks fixture
names, cast counts, repeat equality and ratios. The full Callgrind dumps
are omitted. The [recorded checks](checks.log) additionally verified
each dump, its eight-call edge, the process total, zero residual Ir and
agreement with the first pair's 36 size counters per build.

```bash
set -euo pipefail
python3 -B counts.py .. counts.csv | cmp - counts.csv
```

## Collect fresh profiles

Use the [case replay](../README.md#replay) checkouts and locked release
dependencies, Linux with taskset and sha256sum, a C compiler and Callgrind
with development headers. If the headers have a custom prefix, set
`CPATH` only on the `cc` command to avoid changing the environment of
Cargo's dependency build scripts. Choose an available CPU in place of
CPU 0 if needed. Run in fresh checkouts
without an existing queue_22_ir example.

```bash
set -euo pipefail
ir="$CASE/ir"
work=$(mktemp -d "$OUT/ir.XXXXXX")
cc -O2 -Wall -Werror -c "$ir/request.c" -o "$work/request.o"
python3 -B "$ir/prepare.py" "$CASE/probe.rs" > "$work/queue_22_ir.rs"
export CARGO_BUILD_JOBS=1 CARGO_PROFILE_RELEASE_OPT_LEVEL=2
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64 CARGO_PROFILE_RELEASE_DEBUG=0
for side in base after; do
  tree="$OUT/$side"
  dest="$tree/arrow-cast/examples/queue_22_ir.rs"
  mkdir -p "$tree/arrow-cast/examples"
  (set -C; cat "$work/queue_22_ir.rs" > "$dest")
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo rustc --locked \
    --release -p arrow-cast --example queue_22_ir -- -C link-arg="$work/request.o")
done
taskset -c 0 bash "$ir/run.sh" "$OUT/base-target/release/examples/queue_22_ir" \
  "$OUT/after-target/release/examples/queue_22_ir" "$work/profiles"
python3 -B "$ir/counts.py" "$CASE" "$work/profiles" > "$work/counts.csv"
```

For a local paired run, append `--measurements "$OUT/measurements.json"`
to the last Python command to check the same size counters. The verifier
expects default Callgrind symbol compression and a visible, non-inlined
`arrow_cast::cast::cast`. Other toolchains can change symbols or counts.
Inspect raw dumps if either assertion fails.

The first run used direct rustc with the existing release libraries and
the same profile settings as the Cargo replay above. The five direct
library paths were resolved from the release example's Cargo fingerprints.
[Input hashes](inputs.log) include the patch, both source snapshots'
changed files, lockfile, generated example, linked libraries and
executables. These hashes were stable before and after the four launches.

We also ran the [Cargo replay](cargo-replay.log) offline using the same
sources and lockfile. Both example binaries had different hashes from the
direct rustc builds. All 144 instruction counts matched exactly, and all
34 retained sizes and two payloads matched the reference on each launch.
Both runs produced the same [CSV](counts.csv). To check a new run against
that result on the same toolchain, use `cmp "$work/counts.csv" "$ir/counts.csv"`.
