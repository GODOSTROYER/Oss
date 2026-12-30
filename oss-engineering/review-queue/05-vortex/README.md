# Vortex · decode dictionary values before expanding a take

**Ready for owner review** · Rank 5 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1)

Draft [PR 11901](https://github.com/vortex-data/vortex/pull/11901)
defers expanding Widen takes. The selected change leaves Widen production
code alone, but its structural control assumes the existing behavior.
Recheck that assertion if the draft lands. Coordinate the FoR kernel with
[PR 11906](https://github.com/vortex-data/vortex/pull/11906).
The [earlier ZigZag change](https://github.com/vortex-data/vortex/pull/12048#discussion_r4701661251)
dropped its take guard during review.

## Draft for discussion

When a dictionary take expands a short table into many rows, pushing the
gather into a wrapper can repeat a decode for every output row. Let each
encoding decide whether it is safe to decode the smaller table first.
Keep the common length check in `TakeExecuteAdaptor`. It can leave the
take with the dictionary executor when the table is nonempty and the
output is longer than the table.

The default stays off. ZigZag and ALP opt in for canonical descendants,
and frame of reference (FoR) allows canonical or bit-packed descendants.
For chunked ALP patches on nullable input, require both the encoded
values and the replacements to be known valid. Full chunked decoding
otherwise trusts the encoded bitmap, while taking patches first can
replace validity at patched positions. ALP-RD stays on its original path.

Keep pushdown available for noncanonical, nonnullable unsigned codes
without a fallible scalar expression. This preserves an opportunity to
fuse decompression with lookup. It does not prove that a particular
kernel will fuse. A declared nullable type with no actual nulls still
counts as nullable. The check can traverse the codes twice on the
preserved path.

The safety check covers deferred children, including validity. Decoding every dictionary value up front could otherwise fail on an invalid entry that no output row references. A longer output alone is a weak cost signal. For example, a 65-row output with one null code can reference at most 64 distinct entries, even before accounting for repeated keys.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The four library suites passed **6,887 tests** with one ignored. See
`05b-tests.log` in [the archive](checks.zip) for 243 ALP, 5,341 array,
1,252 FastLanes and 51 ZigZag checks. The variable-width view offset overflow test requires the CI environment flag and was ignored. The array suite includes 42 Chunked
and 30 RunEnd checks under the `take` and `take_from` compute modules.

Each release build passed five [dispatch tests](dispatch.rs), six
[error controls](unused.rs) and three [additional tests](dispatch_plus.rs).
The last three check the first rewrite and the final values in 54 cases,
including 3,786 nulls across 147,492 rows. The baseline pushed down all 54. For each
codec, the revision kept six equal-size and two packed nonnullable
expanding inputs on the original path and deferred the other ten.

Two additional [structural tests](structural.rs) checked 12 Sparse and
Sequence inputs including eight expansions. Both kept pushdown. See
[replay instructions](#sparse-and-sequence-dispatch) for the exact scope.

The [rejected prototype](#reproduce-the-rejected-prototype) failed three
new regression cases. ZigZag tried to read dictionary entry 9 from a
one-entry table even though the take skipped that row. Chunked ALP changed
the results at indices 0 and 2 when either a patch or the encoded value
was null. The other four ALP cases passed. All seven passed on the revised
code. The [checker](verify_controls.py) verifies the failure messages and
test identities in `05-before-guard.log` and `05-before-nullables.log`
against the revised log. Both failing commands used the earlier patch.
Offline replay checks the recorded diagnostics. The live replay below
also checks each process exit code.

[Dispatch checks](dispatch.rs) inspect the parent's first decision and then execute independently. [Error controls](unused.rs) exercise nested dictionary failures, unselected values, invalid active indices and null codes. Run them on both sides with the correct side label.

[The measurement harness](probe.rs) covers 52 input shapes, including 24 with a 64-entry dictionary. Each prints the ordinary executor and a separate `_staged` strategy. Compare the two ordinary results for each shape. The staged version decodes the values before constructing the dictionary. It can also change how codes are materialized and is only a diagnostic.

In the bit-packed FoR cases, even the half-size take exceeds the original
threshold for unpacking the table once. The change can move the addition
of the reference ahead of the gather.

The timer includes context setup, dictionary construction, execution and dropping output. Input preparation, reference comparison and the separate validity check are outside it.

### Timing and allocation results

Each [main run](measurements.json) and [matched sweep](ratio-measurements.json)
uses 12 alternating process pairs. Time is the median of the 12 ordinary
after/base ratios. A value below 1 favors the revision. The [main
table](pairs.csv) predicts dispatch from the input shapes. The sweep
checks actual first rewrites separately from timing.

Of the 23 main cases predicted to defer, 20 had median time ratios below 1.
Nineteen improved in both six-pair groups and six improved in every pair.
All 23 made fewer allocation requests. Nineteen requested fewer bytes
and 18 improved on all three measures. For the other 29 inputs, ten
medians fell and 19 rose. None of those 29 moved in the same direction
in all 12 pairs.

| Main input | Codes / values | Time ratio | Faster pairs | Change in requested bytes |
|---|---:|---:|---:|---:|
| FoR, nullable codes | 65,536 / 4,096 | 0.727 | 11/12 | −3,525 |
| FoR, packed nonnullable | 65,536 / 4,096 | 1.000 | 6/12 | +80 |
| FoR, packed nonnullable | 65 / 64 | 1.028 | 6/12 | +80 |
| ZigZag, nullable codes | 32,769 / 32,768 | 1.008 | 6/12 | +260,799 |
| ALP, nullable codes | 32,769 / 32,768 | 1.160 | 4/12 | +260,727 |
| ALP, packed nonnullable | 32,769 / 32,768 | 1.029 | 6/12 | +80 |
| Patched ALP, nullable codes | 32,769 / 32,768 | 0.270 | 12/12 | −383,684 |
| Patched ALP, nullable codes | 65,536 / 4,096 | 0.140 | 12/12 | −1,216,689 |

The [allocator probe](allocations.py) runs separately from timing. All
five samples for every input, strategy and build agreed. The
[main comparison](allocations.csv) uses [base](allocations-base.tsv) and
[after](allocations-after.tsv) records, 520 per side. The Rust global
allocator forwards to MiMalloc. Calls count allocations, zeroed allocations
and reallocations. Bytes include positive reallocation growth once.
These are cumulative requests. They do not measure peak or retained
memory. Each call includes context setup, dictionary construction and
execution. It excludes input preparation, warmups, output destruction,
validation and printing.

### Why preserve packed lookup

The [first guarded version](https://github.com/GODOSTROYER/Oss/tree/496aa2539ec029833821da1d015750aefdae42b8/oss-engineering/review-queue/05-vortex)
deferred 36 main shapes. This revision restores the original pushdown
opportunity on 13 packed nonnullable expansions. For 11 of those,
the paired median moved closer to 1. For 32,769 packed nonnullable
codes and 32,768 values, the ALP and ZigZag ratios moved from 1.710
and 1.341 to 1.029 and 1.010 respectively. The 65/64 FoR ratio
rose from 0.679 to 1.028. Nine of 13 revised
ratios still exceed 1. All 13 added two requests and 80 bytes relative
to upstream. In the other 16 controls the counts and bytes matched
exactly. All 52 staged controls matched on both measures.

Compare the [previous measurements](previous-measurements.json),
[shape table](previous-pairs.csv), [previous allocations](previous-allocations.csv)
and [raw candidate samples](allocations-v1.tsv). These are independent
runs. The baseline executable matched byte for byte, yet its median
time fell on 51 of 52 ordinary inputs between runs. Median drift across
inputs was −17.4%. Differences between versions cannot isolate the effect
of the guard.

### Matched expansion ratios

A separate [sweep](ratio-details.csv) holds the table at 4,096 values.
It uses a deterministic sequence of packed unsigned 16-bit codes with
every 200th slot null. FoR uses packed deltas. ZigZag and ALP wrap
primitive children. Patched ALP has one outlier per 50 values. At 4,096
and 4,097 rows, 21 codes are null, 2,592 distinct live codes are selected,
and 60 distinct outliers get 88 hits. The extra row repeats a live entry.

| Output length | FoR | ZigZag | ALP | Patched ALP |
|---|---:|---:|---:|---:|
| Half | 0.983 | 0.981 | 0.971 | 1.070 |
| Equal | 1.371 | 1.106 | 1.023 | 1.164 |
| One extra row | 0.647 | 0.902 | 1.053 | 0.301 |
| 2× | 0.729 | 0.805 | 0.895 | 0.250 |
| 4× | 0.777 | 0.819 | 0.917 | 0.166 |
| 8× | 0.656 | 0.730 | 0.709 | 0.159 |
| 16× | 0.825 | 0.830 | 0.680 | 0.157 |

All 28 cases pushed down on [base](base-ratios.log). The [revision](after-ratios.log)
kept eight controls on that path and deferred 20 expansions. Each build
also checked 532,484 output rows, including 2,672 nulls. The four 16×
cases repeat layouts from the main probe. Keep the two studies separate.

Nineteen of 20 expansion medians fell, 13 fell in both halves and only
the five patched ALP expansions improved in every pair. The
[allocation results](ratio-allocations.csv) use 280 samples each for
[base](base-ratios.tsv) and [after](after-ratios.tsv). All eight controls
and all 28 staged results matched on allocation measures.

| Codec | Change in calls per expanding take | Change in bytes per expanding take |
|---|---:|---:|
| FoR | −19 | −3,525 |
| ZigZag | −9 | +31,423 |
| ALP | −10 | +31,351 |
| Patched ALP | −50 | −55,796 to −1,216,689 |

### Timing limits

On this shared host, 22 of 24 main processes used less than 98% of
elapsed time on CPU. In the sweep four baseline processes fell below
90%. All pairs are included. Even the equal-size FoR control reached
1.371 with unchanged dispatch and allocation counts. An exploratory
check omitting whole pairs 2, 4, 9 and 11 for low baseline CPU use
preserved all 20 expansion directions. It left four pairs of each order.

The [control table](control.csv) compares both halves to six separate
pairs using the identical baseline executable on each side. Median
ratios differed from 1 by more than 10% on 27 of 52 [main
controls](control-measurements.json) and five of 28 [sweep
controls](ratio-control-measurements.json). Small differences are
inconclusive. The control measures host and process variation.
It cannot correct individual ratios.

### Instruction counts

[Callgrind](CALLGRIND.md) recorded fewer guest instructions in 22 of
the 23 main deferrals and 19 of 20 matched expansions. Plain ALP with
one extra row was the exception in each study. A [separate grid](alp-ir-counts.csv)
kept the codec fixed and varied table size. With 64 values, every
tested expansion reduced the count. With 4,096 values the count
first fell below baseline at 2×. With 32,768 values it was still
2.5% above baseline at 2× and 25.2% below at 4×. These observations
do not establish an elapsed-time threshold.

## Owner decision

For [Vortex #12071](https://github.com/vortex-data/vortex/issues/12071),
start with patched ALP. Its repeated time and allocation gains make it
the clearest candidate. Keep the common length check in the adaptor and
let kernels opt in based on their own validity and decoding rules.
Treat output length greater than table length as a provisional gate.
Plain ALP and ZigZag can pay for a full table at nearly equal lengths.
Twice the table length was the first tested expansion with lower medians
for all four layouts. A blanket 2× rule would miss the earlier gains for
FoR and patched ALP. The sweep does not establish one break-even ratio
across sizes, codecs and key distributions. Review the extra traversal and keep the negative
controls before extending the policy.

The [earlier review](../../research/dossiers/vortex-12071.verify.md) found a related check inside the Patched kernel in [PR 12823](https://github.com/vortex-data/vortex/pull/12823). In [PR 12048](https://github.com/vortex-data/vortex/pull/12048), the ZigZag-only check was dropped after review. Discuss benchmark evidence and where the check belongs before proposing a shared trait method. The earlier survey found only four affected columns in 174 benchmark columns.

## Replay

Follow the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0. The [standalone crate](Cargo.toml) uses a sibling Vortex checkout. The first build adapts the copied workspace lock to this smaller crate. The second must succeed with `--frozen`. This replay uses separate targets. Choose an allowed CPU in place of 3 if necessary.

```bash
(
  set -e
  export RUSTUP_TOOLCHAIN=1.101.0
  (cd "$AFTER" && cargo test --locked -p vortex-alp -p vortex-zigzag -p vortex-fastlanes -p vortex-array --features vortex-array/_test-harness --lib --no-fail-fast)
  export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=32
  for side in base after; do
    run="$OUT/$side-run"
    mkdir -p "$run/probe/tests"
    ln -s "$OUT/$side" "$run/vortex"
    cp "$CASE"/{Cargo.toml,probe.rs} "$OUT/$side/Cargo.lock" "$run/probe/"
    cp "$CASE/unused.rs" "$run/probe/tests/v05_unused.rs"
    cp "$CASE/dispatch.rs" "$run/probe/tests/v05_dispatch.rs"
    cp "$CASE/dispatch_plus.rs" "$run/probe/tests/v05_dispatch_plus.rs"
    (
      cd "$run/probe"
      export CARGO_TARGET_DIR="$PWD/target"
      cargo build --release
      cargo build --release --frozen
      V05_SIDE="$side" cargo test --release --frozen --no-fail-fast \
        --test v05_unused --test v05_dispatch --test v05_dispatch_plus \
        -- --nocapture --test-threads=1

      mkdir -p examples
      python3 -B "$CASE/allocations.py" prepare probe.rs > examples/allocations.rs
      cargo run --release --frozen --example allocations > "$OUT/allocations-$side.tsv"
    )
  done
  python3 -B "$CASE/allocations.py" compare "$OUT/allocations-base.tsv" "$OUT/allocations-after.tsv" > "$OUT/allocations.csv"
  python3 "$CASE/../paired.py" "$OUT/measurements.json" \
    "$OUT/base-run/probe/target/release/probe12071" \
    "$OUT/after-run/probe/target/release/probe12071" --cpu 3 --rounds 12
  python3 -B "$CASE/verify_pairs.py" "$OUT/measurements.json" --rounds 12 \
    --probe "$CASE/probe.rs" --patch "$CASE/change.diff" > "$OUT/pairs.csv"
)
```

### Matched ratios

Use the two standalone crates from the main replay. Run the timing executable with a side argument for a separate first-decision check. The check requires all 28 baseline cases to push down. On the revised checkout, the eight shorter or equal-length controls still push down and the twenty expansions defer. It then executes the original dictionary independently and checks every row. Running without arguments produces ordinary and staged timings under the same protocol as the main probe.

```bash
(
  set -euo pipefail
  export RUSTUP_TOOLCHAIN=1.101.0
  export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=32
  for side in base after; do
    crate="$OUT/$side-run/probe"
    mkdir -p "$crate/examples"
    python3 -B "$CASE/ratios.py" timing "$CASE/probe.rs" > "$crate/examples/ratios.rs"
    python3 -B "$CASE/ratios.py" allocations "$CASE/probe.rs" > "$crate/examples/ratios_alloc.rs"
    (
      cd "$crate"
      export CARGO_TARGET_DIR="$PWD/target"
      cargo build --release --frozen --example ratios --example ratios_alloc
      "$CARGO_TARGET_DIR/release/examples/ratios" "$side" > "$OUT/$side-ratios.log"
      "$CARGO_TARGET_DIR/release/examples/ratios_alloc" > "$OUT/$side-ratios.tsv"
    )
  done
  python3 -B "$CASE/../paired.py" "$OUT/ratio-measurements.json" \
    "$OUT/base-run/probe/target/release/examples/ratios" \
    "$OUT/after-run/probe/target/release/examples/ratios" --cpu 3 --rounds 12
  python3 -B "$CASE/ratios.py" compare "$OUT/base-ratios.tsv" "$OUT/after-ratios.tsv" \
    > "$OUT/ratio-allocations.csv"
  python3 -B "$CASE/check_ratios.py" "$OUT/ratio-measurements.json" "$OUT/base-ratios.log" \
    "$OUT/after-ratios.log" "$OUT/base-ratios.tsv" "$OUT/after-ratios.tsv" --rounds 12 > "$OUT/ratio-details.csv"
)
```

### Baseline controls and archived comparisons

Run both baseline executables against themselves. Each command launches
six alternating pairs. Compare the resulting controls with the two
separate sets of 12 measurements.

```bash
(
  set -euo pipefail
  base="$OUT/base-run/probe/target/release"
  python3 -B "$CASE/../paired.py" "$OUT/control-measurements.json" \
    "$base/probe12071" "$base/probe12071" --cpu 3 --rounds 6
  python3 -B "$CASE/../paired.py" "$OUT/ratio-control-measurements.json" \
    "$base/examples/ratios" "$base/examples/ratios" --cpu 3 --rounds 6
  python3 -B "$CASE/control.py" "$OUT/measurements.json" "$OUT/control-measurements.json" \
    "$OUT/ratio-measurements.json" "$OUT/ratio-control-measurements.json" > "$OUT/control.csv"
)
```

The following commands validate saved records without running Rust.
Keep each pair of allocation arguments in baseline, revised order.
The raw allocation files have no side labels.

```bash
(
  set -euo pipefail
  cd "$CASE"
  python3 -B -m unittest -v test_pairs
  python3 -B compare_versions.py previous-measurements.json measurements.json \
    --v1-csv previous-pairs.csv --probe probe.rs
  python3 -B verify_pairs.py measurements.json --rounds 12 \
    --probe probe.rs --patch change.diff | cmp - pairs.csv
  python3 -B allocations.py compare allocations-base.tsv allocations-after.tsv | cmp - allocations.csv
  python3 -B allocations.py compare allocations-base.tsv allocations-v1.tsv | cmp - previous-allocations.csv
  python3 -B ratios.py compare base-ratios.tsv after-ratios.tsv | cmp - ratio-allocations.csv
  python3 -B check_ratios.py ratio-measurements.json base-ratios.log after-ratios.log \
    base-ratios.tsv after-ratios.tsv --rounds 12 | cmp - ratio-details.csv
  python3 -B control.py measurements.json control-measurements.json ratio-measurements.json \
    ratio-control-measurements.json | cmp - control.csv
)
```

### Sparse and Sequence dispatch

Use a disposable checkout at the pinned revision with the amended patch applied.
The umbrella crate already depends on all six crates used by this test.

```sh
cp "$CASE/structural.rs" "$AFTER/vortex/tests/v05_structural.rs"
(cd "$AFTER" && cargo test --locked -p vortex --test v05_structural)
```

Expect two tests to pass. Each uses a three-entry values array and primitive
codes of lengths 3, 4 and 7, both non-nullable and mixed-null. Sparse must
rewrite to Sparse and Sequence to Primitive. The test checks validity and visible
values for both the first rewrite and ordinary dictionary execution. The archived
candidate result used direct `rustc --test` with the pinned debug dependencies.
The Cargo command is a replay recipe. These tests do not measure throughput.

## Reproduce the rejected prototype

These failures explain the eligibility guard. They belong to the [earlier proposal](https://github.com/GODOSTROYER/Oss/blob/9c70c98da618e2b8621a254589ff8a6c55e10ec9/oss-engineering/review-queue/05-vortex/change.diff), which opted in ALP-RD as well. Use the checkout instructions first, with the current patch in `AFTER`. The Oss checkout must contain the linked commit. The following creates a disposable third checkout, keeps the earlier kernels, copies only the revised ALP and ZigZag test modules and verifies all six touched files.

```bash
(
  set -euo pipefail
  old="$OUT/rejected"
  git -C "$BASE" worktree add --detach "$old" dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1
  python3 - "$CASE" "$old" "$AFTER" <<'PY'
from hashlib import sha256
from pathlib import Path
import re, subprocess, sys

case, old, new = map(Path, sys.argv[1:])
rev = "9c70c98da618e2b8621a254589ff8a6c55e10ec9"
patch = subprocess.check_output(
    ["git", "show", rev + ":oss-engineering/review-queue/05-vortex/change.diff"], cwd=case)
subprocess.run(["git", "apply", "--no-index", "-"], cwd=old, input=patch, check=True)
tag = b"#[cfg(test)]\nmod test"
for name in ("encodings/alp/src/alp/compute/take.rs", "encodings/zigzag/src/compute/mod.rs"):
    a, b = (old / name).read_bytes(), (new / name).read_bytes()
    (old / name).write_bytes(a[:a.index(tag)] + b[b.index(tag):])
digest = sha256()
for path in re.findall(rb"^\+\+\+ b/(.+)$", patch, re.M):
    digest.update(path + b"\0" + (old / path.decode()).read_bytes() + b"\0")
if digest.hexdigest() != "4d7578244fbb6bedf310e984d426e529755a52957a6950ffd8fe238455de58b8":
    raise SystemExit("Prototype files differ from the recorded control")
PY
  cd "$old"
  export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TARGET_DIR="$OUT/rejected-target"
  args=(--locked -p vortex-alp -p vortex-zigzag -p vortex-fastlanes -p vortex-array
        --features vortex-array/_test-harness --lib --no-fail-fast)
  z=0 a=0
  cargo test "${args[@]}" expanding_take_skips_unreferenced_dictionary_codes \
    > "$OUT/zigzag.log" 2>&1 || z=$?
  cargo test "${args[@]}" expanding_take_preserves_patch_validity \
    -- --test-threads=1 > "$OUT/alp.log" 2>&1 || a=$?
  python3 "$CASE/verify_controls.py" "$OUT/zigzag.log" "$OUT/alp.log" --exits "$z" "$a"
)
```

Both commands should exit 101. ZigZag must report index 9 out of bounds for length 1. Only the two chunked ALP cases with a null patch or null encoded value should disagree at indices 0 and 2. The other four must pass. The original ALP run invoked its compiled test binary directly, so this Cargo replay includes extra zero-test summaries. The checker compares cases and diagnostics regardless of ordering.
