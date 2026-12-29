# Arrow Rust · skip hidden Base64 payloads

**Comparison only · compatibility regression** · Rank 17 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Null slots may contain physical bytes and a small slice may retain a
large parent. The saved implementation skips encoding null slots and
reserves decode space from the visible non-null input. It truncates the
exposed bytes to the length actually decoded. A custom decoder can reject
that smaller allocation, so keep this version for review of the tradeoff.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The focused Arrow package run passed 91 unit, 381 integration and 18 doc
tests. Clippy passed. The [workload](probe.rs) checks a round trip for
each shape and reports capacities of returned value buffers in bytes.

| Workload | Before | After |
|---|---:|---:|
| Sparse encode, one valid 1,024-byte slot in 32 | 5,603,328 | 175,104 |
| Sparse decode, same shape | 4,194,304 | 131,072 |
| Decode eight 256-byte slots from a 1 MiB parent | 1,048,576 | 2,048 |
| Encode the same slice | 2,752 | 2,752 |

The last case ran slower in four of six pairs, with a median time ratio
of 1.098. The probe uses regular masks and fixed widths. These numbers
do not establish total memory consumption.

### Reproduced compatibility failure

The [strict engine replay](strict.rs) compiled each saved `base64.rs`
against the same Arrow dependencies. The two-character unpadded input
`eA` decodes to `x` using the built-in engine on both sides. An engine
that requires its full three-byte estimate, as permitted by
[base64 0.23.1](https://docs.rs/base64/0.23.1/base64/engine/trait.Engine.html#method.decode_slice),
received ten bytes before and two after. The first call succeeded and
the second returned `OutputSliceTooSmall`. This separate experiment is
in `17-strict.log` inside the checks archive.

## Owner decision

Do not use this patch as submitted code. As of 29 December,
[issue 11082](https://github.com/apache/arrow-rs/issues/11082) has
[open work by tuannx](https://github.com/apache/arrow-rs/pull/12910).
Coordinate with the reporter and contributor first. The failure above
concerns only this repository's saved diff. It has not been tested
against their PR. The [earlier test ideas](proposals/extra-tests.rs)
assume the built-in engine and are excluded from the test count.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch. The strict engine should print `strict x` on the original and `strict rejected output capacity` on the candidate. The second result reproduces the defect.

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
  expected="strict x"
  if [[ $side == after ]]; then expected="strict rejected output capacity"; fi
  grep -Fx "$expected" "$OUT/$side-strict.log"
  cp "$CASE/probe.rs" "$tree/arrow-cast/examples/queue_17.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-cast --example queue_17)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_17" "$OUT/after-target/release/examples/queue_17" --cpu 3
)
```
