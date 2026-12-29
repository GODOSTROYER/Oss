# Delta Kernel · share file keys in incremental scans

**Native tests passed · heap comparison pending** · Rank 12 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [bfa35448832c3a2abc28e0b7d4ade4a26caee4e7](https://github.com/delta-io/delta-kernel-rs/tree/bfa35448832c3a2abc28e0b7d4ade4a26caee4e7)

## Draft for discussion

In [Delta Kernel #3235](https://github.com/delta-io/delta-kernel-rs/issues/3235), the incremental scan keeps summary sets for live Adds and Removes alongside a deduplication set. Use the two summary sets for deduplication too. Keep a separate set only for Adds skipped by the predicate, so a skipped newest Add still suppresses older actions. Track a path and its deletion-vector identifier together.

The goal is to avoid retaining two copies of file keys. This can save space at the cost of checking more than one set for a key. Measure allocation calls and retained bytes independently.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The [heap harness](heap/README.md) generated five workloads over four tables. The new `retag` fixture has 100,000 actions on 2,000 paths. The [independent Python replay](heap/check_retag.py) matched the 1,000 selected paths and their version tags at input widths 1, 251 and 1,000. The middle width creates 100 partial input batches. Selecting older matching actions would admit 500 removed and 500 pruned paths and give all 1,000 selected paths stale tags.

The Rust library passed 10,964 tests with 15 ignored. All 66 incremental scan tests passed, including pruned newest Adds, deletion vectors and commits split across batches. See `12-native.log`. Paired heap runs are pending. Earlier compilation excerpts are included for context. The Python check validates the fixture separately from the engine.

## Owner decision

Check memory retained with the stream still alive, total allocation calls, selected versions, same-path deletion-vector replacements and the pruned newest-Add cases. Compare paths and tags at all three batch caps. Keep the new probe separate from the earlier prototype and leave elapsed time claims to a separate performance run.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0. The heap harness verifies the Git revision and expects an unmodified base and a patched tree with uncommitted changes. The [batch-size checks](heap/README.md#workloads) run separately from the six paired measurements.

```bash
(cd "$AFTER" && cargo test --locked -p delta_kernel --lib --test incremental_scan --features adaptive-metadata-in-dev --no-fail-fast)
H="$CASE/heap"
R="$OUT/heap"
bash "$H/prepare.sh" "$BASE" "$AFTER" "$R"
python3 "$H/fixtures.py" "$R/tables"
python3 "$H/check_retag.py" "$R/tables/retag"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
bash "$H/build.sh" "$R"
python3 "$CASE/../paired.py" "$R/measurements.json" "bash $H/sample.sh $R/base-probe $R/tables" "bash $H/sample.sh $R/after-probe $R/tables" --rounds 6
```
