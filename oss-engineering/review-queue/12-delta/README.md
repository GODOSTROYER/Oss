# Delta Kernel · share file keys in incremental scans

**Paused handoff · rank 12 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [bfa35448832c3a2abc28e0b7d4ade4a26caee4e7](https://github.com/delta-io/delta-kernel-rs/tree/bfa35448832c3a2abc28e0b7d4ade4a26caee4e7).

## Evidence at the pause

The library test executable built with `adaptive-metadata-in-dev`. The combined unit and incremental scan run was interrupted during compilation. No suite outcome or paired heap measurements are available. The [heap replay](heap/README.md) prepared both fresh trees at the pinned Git revision and generated the local tables. The two archived logs are a build excerpt and a partial compilation log.

## Remaining work

Finish the two test targets. Verify that a pruned newest Add still hides older Removes and that deletion-vector identifiers remain distinct. Build both heap probes and compare append, pruned, mixed and deletion-vector cases. Check exact selected keys and allocations while the stream is alive. Do not reuse figures from the earlier prototype.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0. The heap harness verifies the Git revision and expects an unmodified base and a patched tree with uncommitted changes.

```bash
(cd "$AFTER" && cargo test --locked -p delta_kernel --lib --test incremental_scan --features adaptive-metadata-in-dev --no-fail-fast)
H="$CASE/heap"
R="$OUT/heap"
bash "$H/prepare.sh" "$BASE" "$AFTER" "$R"
python3 "$H/fixtures.py" "$R/tables"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
bash "$H/build.sh" "$R"
python3 "$CASE/../paired.py" "$R/measurements.json" "bash $H/sample.sh $R/base-probe $R/tables" "bash $H/sample.sh $R/after-probe $R/tables"
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
