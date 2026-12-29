# Arrow Rust · trim ListView children before concatenation

**Checkpoint · release comparison pending** · Rank 18 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

A ListView slice can retain an entire child array. Concatenating many slices then copies that child repeatedly. This change copies the interval from the least nonempty offset through the largest end of each input, rebasing its offsets with checked arithmetic. It preserves overlapping and out-of-order views, including nonempty null views. It leaves gaps inside an interval in place and does not deduplicate across inputs.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-select` suite passed 652 tests including doc tests. Focused Clippy passed. The [boundary cases](proposals/extra-tests.rs) are now covered in the patch. The tests exercise the last representable nonempty offset, a zero-size row following it and the first unrepresentable offset, plus two windows of a run-end encoded child whose full length would overflow a combined Int16 run end.

The [expanded probe](proposals/controls.rs) passed on both debug builds. All nine workloads ran full validation and compared the logical slices. A separate physical check preserved the payload of a null view while reducing two eight-element children to ten elements total. An extra candidate check used two half-maximum null children followed by a two-element child. The sum exceeded `usize::MAX` and returned the expected memory error without allocating the payload. Reversing the side labels failed as expected.

| Input | Original child elements | Patched child elements |
|---|---:|---:|
| Two slices | 524,288 | 262,144 |
| Eight slices | 2,097,152 | 262,144 |
| 32 slices | 8,388,608 | 262,144 |
| Local random views, eight slices | 2,097,152 | 262,144 |
| Full-span random views, eight slices | 2,097,152 | 2,097,152 |
| Two unsliced inputs | 524,288 | 524,288 |
| Compact mixed views | 32,820 | 32,820 |
| 1,024 windows of 64 from 65 elements | 66,560 | 65,536 |
| 1,024 inputs already trimmed to 64 | 65,536 | 65,536 |

A null row with a nonzero size at the maximum representable source offset
passed for both offset widths on x86-64. In an empty ListView over Utf8View
the child count fell from two to zero, but both versions kept the same
1 MiB out-of-line buffer. Child lengths alone cannot establish memory savings.

A [separate arithmetic model](proposals/bounds.py) matched the expected
outcomes for 643,766 boundary cases across simulated 32-bit and 64-bit
indices with both offset widths, plus 113,036 exhaustive small layouts.
A [32-bit WASI run](../19-run-ends/wasm/) exercised the extracted Rust
loop with checked addition on 9,746 more cases. It used stand-ins for
arrays and offset storage. We also compiled the two Arrow trees for
`wasm32-wasip1`. The nine workloads passed through the public API on
both builds, including the same 8,388,608 to 262,144 reduction for 32 slices.
The candidate rejected the child-length overflow on 32-bit WASI too.
The 65 dependencies matched the pinned lockfile. See `18-public32.log`.
The package test suite ran on x86-64. No native i686 run was performed.

The [saved measurements](measurements.json) used the [original probe](probe.rs) and showed mixed times on smaller cases. A release comparison with the expanded probe is pending.

## Owner decision

Compare the extra scan and allocation cost on the compact and full-span controls. Treat these child counts as physical lengths, separate from retained allocation sizes and process memory. The extreme offset tests establish in-memory arithmetic only.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
python3 -B "$CASE/proposals/bounds.py"
(
  cd "$AFTER"
  cargo test --locked -p arrow-select
  cargo clippy --locked -p arrow-select --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-select/examples"
  cp "$CASE/proposals/controls.rs" "$tree/arrow-select/examples/queue_18.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-select --example queue_18)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_18 base" "$OUT/after-target/release/examples/queue_18 after" --cpu 3
```

For the optional 32-bit replay, follow the [WASI setup](../19-run-ends/wasm/). The first command checks both extracted code paths. The second builds rank 18 against its two Arrow trees.

```bash
python3 -B "$CASE/../19-run-ends/wasm/wasm32.py" "$BASE" "$CASE/.." "$OUT/arrow-wasi"
python3 -B "$CASE/../19-run-ends/wasm/public32.py" "$CASE" "$BASE" "$AFTER" "$OUT/public32"
```
