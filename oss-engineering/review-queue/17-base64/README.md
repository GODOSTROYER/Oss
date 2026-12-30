# Arrow Rust · size Base64 decode storage by output groups

**Ready for owner review** · Rank 17 · [All contributions](../HANDOFF.md) · [Current proposal and tests](engine/) · [Row checks](oracle/)

**Original source** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

The [package runs](engine/checks.log) passed 850 tests on main and 498
on the adapted PR, with no ignores. Strict Clippy passed with each
checkout's pinned toolchain. The [replay notes](engine/#replay)
explain a dependency warning when using newer Rust on the PR.

## Draft for owner review

Use the [selected change](engine/) on Arrow main to reserve fewer
output bytes for dense Base64 data. Keep a small allowance for partial
groups and truncate the result to the decoded length. A separate
[adaptation](engine/on-12910.diff) preserves the null and slice logic of
[PR 12910](https://github.com/apache/arrow-rs/pull/12910). Use only one
of the implementations. Both have the same [tests](engine/regression.diff).

The [row checks](oracle/) exercise 790,240 arrays on each of four builds.
Direct built-in engines produced the same logical results on all four.
An intentionally stricter wrapper stresses the conservative estimate.
The [dependency's exact-size behavior](engine/#what-to-check) matters when
interpreting its errors. There is no evidence of a built-in decoding failure.

In [six allocation profiles](engine/#instruction-counts) the selected
change reserved fewer bytes throughout. One comparison used 7.34% more
instructions at a particular glibc allocation threshold. Evaluate memory
and CPU together. No speedup is assumed.

## Earlier null-payload comparison

[Original patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

These older results concern a separate approach that overlaps the open PR.

Null slots may contain physical bytes and a small slice may retain a
large parent. Skip encoding null slots and reserve decode space from
the visible non-null input. Let the engine append to the output vector
using its own per-value estimate. Preserve the existing format for
decode errors and check offsets before creating the output. Supplying
sufficient workspace can change which error the engine reports.

AI assistance was used for the implementation, tests, measurements and draft.

### Tests of the earlier patch

The revised patch passed 93 unit, 381 integration and 18 documentation
tests in `arrow-cast`. Focused Clippy passed. Two additional native tests
adapt the [earlier suggestions](proposals/extra-tests.rs). The first patch’s
two-byte workspace is too small for the strict engine below.

### Unpadded input and custom engines

The [strict wrapper](strict.rs) deliberately requires the entire conservative estimate.
The slice `eA` decodes to `x` but may require three bytes of workspace.
The pinned code supplied ten bytes from its retained parent. Our
[first patch](https://github.com/GODOSTROYER/Oss/blob/6140cfa2e43db00f278b26739d3d483164df7b64/oss-engineering/review-queue/17-base64/change.diff)
supplied two and failed. The revision supplies three and succeeds.
`17-strict-original.log` records the earlier failure.

The [differential check](differential.rs) passed 24 value, offset and
validity checks and 24 exact error comparisons on each build, across
both offset widths and three engines. With only `eA` in the source buffer,
the strict engine failed on the pinned code. The revision decoded `x`
for both widths. The returned vector had capacity eight on this host,
separate from the three-byte slice passed to the engine. Both checks
compiled the source module with the same cached debug dependencies
using `rustc`. The commands below use Cargo for replay.

A [one-slot check](bare.rs) used exact one- and two-byte buffers with
both offset widths. On the original code the strict engine reported a
short output slice for valid `eA`, invalid `A` and invalid `AB`. With
the revised workspace, `eA` decoded to `x`, `A` reported invalid length
and `AB` reported invalid trailing bits. The 24 error comparisons above
use larger retained buffers. See `17-bare.log`.

### Release results

The [workload](probe.rs) checks round trips, null counts and visible
decoded values. It times encoding and decoding separately. Decode uses
a string of `A` bytes at each valid input slot. All timed widths are
divisible by four. The [12 paired runs](measurements.json) therefore
match the returned buffer capacities of the [first patch](earlier-measurements.json).
The strict engine cases above exercise the workspace change separately.

| Layout and operation | Baseline capacity | Revised capacity | Median time ratio | Faster pairs |
|---|---:|---:|---:|---:|
| Dense encode | 360,448 | 360,448 | 1.025 | 5/12 |
| Dense decode | 262,144 | 262,144 | 1.101 | 4/12 |
| Alternating nulls, encode | 360,448 | 180,224 | 0.582 | 11/12 |
| Alternating nulls, decode | 262,144 | 131,072 | 1.122 | 3/12 |
| Sparse encode | 5,603,328 | 175,104 | 0.027 | 12/12 |
| Sparse decode | 4,194,304 | 131,072 | 0.606 | 12/12 |
| Sliced encode | 2,752 | 2,752 | 0.987 | 7/12 |
| Sliced decode | 1,048,576 | 2,048 | 0.102 | 12/12 |

The sparse layout has one valid 1,024-byte slot in 32. The slice covers
eight 256-byte slots from a 1 MiB parent. Capacities count bytes in the
returned value buffer. They exclude temporary space and other allocations.
Ratios compare elapsed time per call, including output disposal, within
each pair. The dense and alternating decodes were slower in eight and
nine pairs respectively. Timing varied on this shared host. See
`17-comparison.log` and `17-twelve-pairs.log` in the checks archive for
ranges and resource counters.

## Owner decision

[Issue 11082](https://github.com/apache/arrow-rs/issues/11082) has
[open work by tuannx](https://github.com/apache/arrow-rs/pull/12910).
Keep the earlier null-payload implementation as a comparison. Discuss
output sizing with the PR author. The original measurements linked
above used only the local patches and the original pin. The [new
matrix](oracle/) includes the PR itself.

## Replay the earlier comparison

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch. The strict engine should print `strict x` for both versions of the sliced case.

```bash
(
set -e
(
  cd "$AFTER"
  cargo test --locked -p arrow-cast
  cargo clippy --locked -p arrow-cast --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-cast/examples"
  cp "$CASE/strict.rs" "$tree/arrow-cast/examples/strict.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo run --locked -p arrow-cast --example strict) > "$OUT/$side-strict.log"
  grep -Fx "strict x" "$OUT/$side-strict.log"
  cp "$CASE/bare.rs" "$tree/arrow-cast/examples/bare.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo run --locked -p arrow-cast --example bare -- "$side")
  cp "$CASE/differential.rs" "$tree/arrow-cast/examples/differential.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo run --locked -p arrow-cast --example differential -- "$side")
  cp "$CASE/probe.rs" "$tree/arrow-cast/examples/queue_17.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-cast --example queue_17)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_17" "$OUT/after-target/release/examples/queue_17" --cpu 3 --rounds 12
python3 -B "$CASE/check.py" "$OUT/measurements.json" --pairs 12 --earlier "$CASE/earlier-measurements.json"
)
```
