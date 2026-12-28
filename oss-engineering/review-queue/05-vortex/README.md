# Vortex · decode dictionary values before expanding a take

**Paused handoff · rank 5 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1).

## Evidence at the pause

The four affected libraries passed 6,879 tests in total, with one ignored. This patch opts FoR, ZigZag, ALP and ALP-RD into a different order of operations for expanding takes. A fallible expression must preserve its existing error behavior. The baseline release probe was still compiling at the pause.

## Remaining work

Finish both probes. Compare shrinking, equal and expanding cases, dictionary cardinality, repeated and null codes, and unreferenced invalid values. Review nested dictionary errors in addition to scalar-function fallibility. Check that the opt-in leaves other encodings alone.

## Resume

Use the [checkout instructions](../README.md#replay) first. The [probe manifest](Cargo.toml) explains the sibling paths and lockfile. Use separate Cargo targets and Rust 1.101.0.

```bash
(cd "$AFTER" && cargo test --locked -p vortex-alp -p vortex-zigzag -p vortex-fastlanes -p vortex-array --features vortex-array/_test-harness --lib --no-fail-fast)
for side in base after; do
  mkdir -p "$OUT/$side-run/probe"
  ln -s "$OUT/$side" "$OUT/$side-run/vortex"
  cp "$CASE"/{Cargo.toml,probe.rs} "$OUT/$side/Cargo.lock" "$OUT/$side-run/probe/"
  (cd "$OUT/$side-run/probe" && cargo build --release && cargo build --release --frozen)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-run/probe/target/release/probe12071" "$OUT/after-run/probe/target/release/probe12071"
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
