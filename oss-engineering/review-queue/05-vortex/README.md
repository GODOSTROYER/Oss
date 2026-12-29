# Vortex · decode dictionary values before expanding a take

**Narrowed patch under test** · Rank 5 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1)

## Draft for discussion

When a dictionary take expands a short table into many output rows, pushing the gather into a wrapper can repeat a decode for every result. Allow a kernel to leave an expanding take with the dictionary executor. It can decode the smaller value table first. The default stays off. The revised proposal opts in ZigZag and ALP for canonical descendants and frame of reference (FoR) for canonical or bit-packed descendants. For chunked ALP patches on nullable input, require both the encoded values and the replacements to be known valid. Full chunked decoding otherwise trusts the encoded bitmap, while taking patches first can replace validity at patched positions. ALP-RD stays on its original path.

The guard checks the entire subtree, including deferred validity. Decoding every dictionary value up front could otherwise fail on an invalid entry that no output row references. A longer output alone is a weak cost signal. For example, a 65-row output with one null code can reference at most 64 distinct entries, even before accounting for repeated keys.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

An earlier proposal passed 6,879 library tests with one ignored. Those results in `05-tests.log` predate the narrower eligibility rule. The revised native suites, two external test programs and release measurements are pending.

[Dispatch checks](dispatch.rs) inspect the parent's first decision and then execute independently. [Error controls](unused.rs) exercise nested dictionary failures, unselected values, invalid active indices and null codes. Run them on both sides with the correct side label.

[The measurement harness](probe.rs) covers 52 input shapes, including 24 with a 64-entry dictionary. Each prints the ordinary executor and a separate `_staged` strategy. Compare the two ordinary results for each shape. The staged version decodes the values before constructing the dictionary. It can also change how codes are materialized and is only a diagnostic. The timer includes context setup, dictionary construction, execution and dropping output. Input preparation, reference comparison and the separate validity check are outside it.

## Owner decision

Review [Vortex #12071](https://github.com/vortex-data/vortex/issues/12071) with the cost of the eligibility traversal in mind. Compare shrinking and equal-sized inputs alongside small expansions, high repetition and nullable data. Keep the unselected-error controls even if the release benchmark improves.

The [earlier review](../../research/dossiers/vortex-12071.verify.md) found a related check inside the Patched kernel in [PR 12823](https://github.com/vortex-data/vortex/pull/12823). In [PR 12048](https://github.com/vortex-data/vortex/pull/12048), the ZigZag-only check was dropped after review. Discuss benchmark evidence and where the check belongs before proposing a shared trait method. The earlier survey found only four affected columns in 174 benchmark columns.

## Replay

Follow the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0. The [standalone crate](Cargo.toml) uses a sibling Vortex checkout. The first build adapts the copied workspace lock to this smaller crate. The second must succeed with `--frozen`. This replay uses separate targets. Choose an allowed CPU in place of 3 if necessary.

```bash
(
  set -e
  (cd "$AFTER" && cargo test --locked -p vortex-alp -p vortex-zigzag -p vortex-fastlanes -p vortex-array --features vortex-array/_test-harness --lib --no-fail-fast)
  export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=32
  for side in base after; do
    run="$OUT/$side-run"
    mkdir -p "$run/probe/tests"
    ln -s "$OUT/$side" "$run/vortex"
    cp "$CASE"/{Cargo.toml,probe.rs} "$OUT/$side/Cargo.lock" "$run/probe/"
    cp "$CASE/unused.rs" "$run/probe/tests/v05_unused.rs"
    cp "$CASE/dispatch.rs" "$run/probe/tests/v05_dispatch.rs"
    (
      cd "$run/probe"
      export CARGO_TARGET_DIR="$PWD/target"
      cargo build --release
      cargo build --release --frozen
      V05_SIDE="$side" cargo test --release --frozen --no-fail-fast --test v05_unused --test v05_dispatch
    )
  done
  python3 "$CASE/../paired.py" "$OUT/measurements.json" \
    "$OUT/base-run/probe/target/release/probe12071" \
    "$OUT/after-run/probe/target/release/probe12071" --cpu 3
)
```
