# Arrow Rust · seek to the first overlapping run

**Ready for owner review** · Rank 19 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Extending a run-end encoded array from a late offset scans earlier runs repeatedly. This change uses a partition point to find the first exclusive run end above the requested start. It then visits only overlapping runs. An absolute start of zero skips the search. Each call handles its own range, so callers can extend slices in any order.

The search compares run ends at their native width. The copy loop clips an end outside the machine's index range to the requested end. This avoids narrowing a nonvisible Int64 tail before locating the relevant runs. The patch still checks destination run-end overflow before appending the current batch.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-data` package passed 115 tests including doc tests. Focused Clippy passed. Tests cover arbitrary ranges in slices, wide trailing ends, and nullable sliced children with a late Int16 overflow and a successful retry.

The [independent row model](oracle.rs) enumerated every layout through eight logical rows and all parent slices. It used two differently padded nullable inputs, checked raw run boundaries and compared expanded values for Int16, Int32 and Int64. Both versions passed 28,416 outputs and 648,960 requests, including 237,324 empty ranges and 989,196 decoded rows per version. The [wide tail example](wide_tail.rs) also passed on the revised implementation on x86-64. A separate [arithmetic model](model32.py) simulated a 32-bit index limit across 800 layouts. All 44,800 range and destination checks matched an exact interval model, including 11,200 empty ranges and 9,630 requests ending in a run wider than the index limit. Narrowing the ends before the search chose the wrong value in the wide-tail example. This model assumes that the destination length itself fits the index type. The row model and wide-tail example linked existing debug libraries using `rustc`. Their build dependencies differed, so they supply correctness evidence only.

A separate [32-bit WASI check](wasm/) ran the extracted Rust search
and copy helper on 33,600 nonempty ranges. Physical child ranges and
run-end bytes matched the interval reference, including 9,630 requests
with a wide visible end. All three signed destination widths rejected
overflow. A deliberately narrowed search chose the wrong child, confirming
that the test covers the width issue.

A second [WASI check](wasm/#public-arrow-apis-on-wasi) built the public
Arrow crates. Both versions passed all 648,960 ordinary requests on
`wasm32-wasip1`. The wide-tail example uses an Int64 run end larger than
a 32-bit index. The original conversion panicked at `run.rs:90:53` on
`Option::unwrap()`. The revised build produced 14 logical rows across five
physical runs, including two null run values. The checker requires that specific failure on the
original tree. See `19-public32.log`. Full package tests ran on x86-64.

### Release comparison

All 15 [workloads](probe.rs) passed independent decoding and full
validation. The [measurements](measurements.json) retain two sets of
six alternating pairs on the same CPU. There were 360 timed results.
Each result is the median of five batch means, measured in microseconds
per complete output array. The ratio is the median of the 12 paired
after/before ratios, calculated before rounding.

| Source and ranges per output | Original µs | Revised µs | Ratio | Faster pairs |
|---|---:|---:|---:|---:|
| 8 runs, whole | 1.88 | 1.85 | 0.974 | 7/12 |
| 8,192 runs, whole | 61.57 | 50.67 | 0.836 | 8/12 |
| 8,192 runs, 8,192 single rows | 116,806 | 992 | 0.0091 | 12/12 |
| 8,192 runs, 128 blocks of 64 | 1,761.8 | 103.4 | 0.0614 | 12/12 |
| Row 1 repeated 256 times | 25.14 | 31.95 | 1.252 | 4/12 |
| Row 8,191 repeated 256 times | 6,772.2 | 30.36 | 0.0047 | 12/12 |
| Nullable, 8,192 runs, whole | 96.30 | 81.22 | 0.811 | 8/12 |
| Nullable slice, one range | 54.58 | 39.56 | 0.713 | 10/12 |
| Nullable slice, 512 scattered ranges | 9,751.7 | 110.1 | 0.0141 | 12/12 |

The same six cases were faster in every pair in both sets. These were
the 1,024- and 8,192-run single-row and block cases, the late repeat
and nullable scatter. The early repeat was slower in eight pairs. Whole
inputs skip the initial search. The eight-run whole input went from
one win in the first set to six in the repeat. No consistent whole-array
effect emerged. [Earlier timings](earlier-measurements.json) used a
smaller probe and predate the wide-end fix.

The host was shared. Four of 24 process windows overlapped CPU throttling
and eight saw memory-limit activity in the shared control group.
All samples were retained. See `19-pairs.log` for hashes and process
counters. The probe includes output construction and disposal. It does
not measure allocations separately.

## Owner decision

Review the early-range cost against the gains on scattered or late
ranges. The 32-bit evidence is from WASI. A native i686 run would add
platform coverage.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
set -euo pipefail
python3 -B "$CASE/model32.py"
(
  cd "$AFTER"
  cargo test --locked -p arrow-data
  cargo clippy --locked -p arrow-data --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-array/examples" "$tree/arrow-data/examples"
  cp "$CASE/oracle.rs" "$tree/arrow-data/examples/run_oracle.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow-data --example run_oracle)
  if [[ $side == after ]]; then
    cp "$CASE/wide_tail.rs" "$tree/arrow-data/examples/wide_tail.rs"
    (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow-data --example wide_tail)
  fi
  cp "$CASE/probe.rs" "$tree/arrow-array/examples/queue_19.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-array --example queue_19)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_19" "$OUT/after-target/release/examples/queue_19" --cpu 3 --rounds 12
```

For the optional 32-bit replay, follow the [WASI setup](wasm/). The first command checks both extracted code paths. The second builds rank 19 against its two Arrow trees.

```bash
python3 -B "$CASE/wasm/wasm32.py" "$BASE" "$CASE/.." "$OUT/arrow-wasi"
python3 -B "$CASE/wasm/public32.py" "$CASE" "$BASE" "$AFTER" "$OUT/public32"
```
