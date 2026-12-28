# Polars · serialize LazyFrame bytes in bulk

**Paused handoff · rank 4 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [b520bc63e5d199b9944e0d9465483e35805faed5](https://github.com/pola-rs/polars/tree/b520bc63e5d199b9944e0d9465483e35805faed5).

## Evidence at the pause

66 polars-plan tests passed with one ignored. All 43 polars-utils tests passed. Four cases passed at each override of 1, 19 and 256 bytes. [Compatibility checks](compat/README.md) passed, including the large payload and invalid override controls. The release comparison stopped while compiling the baseline.

## Remaining work

Reproduce cross-version reads in both directions and finish the paired release run. Compare bytes on the wire and round-trip time for small, large and incompressible inputs. Keep compatibility evidence separate from timing claims.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use separate Cargo targets with no global target override.

```bash
export RUSTUP_TOOLCHAIN=nightly-2026-12-16 POLARS_MAX_THREADS=1
unset POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN
(cd "$AFTER" && cargo test --locked -p polars-plan --features serde,is_between --lib && cargo test --locked -p polars-utils --lib)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for tree in "$BASE" "$AFTER"; do
  mkdir -p "$tree/crates/polars-plan/examples"
  cp "$CASE/probe.rs" "$tree/crates/polars-plan/examples/review_wire.rs"
  (cd "$tree" && cargo build --locked --release -p polars-plan --features serde,is_between --example review_wire)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$BASE/target/release/examples/review_wire" "$AFTER/target/release/examples/review_wire"
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
