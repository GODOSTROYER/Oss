# Delta Kernel · share file keys in incremental scans

**Ready for owner review** · Rank 12 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Original base** · [bfa35448832c3a2abc28e0b7d4ade4a26caee4e7](https://github.com/delta-io/delta-kernel-rs/tree/bfa35448832c3a2abc28e0b7d4ade4a26caee4e7)

## Selected revision

On [d2b28655](https://github.com/delta-io/delta-kernel-rs/tree/d2b28655c81b2e893786b1d9780d4c48cd212053)
the same patch passed 10,969 library tests and all 66 incremental scan
tests. The library ignored 15 tests. Both pruned newest-Add cases passed.
Rust 1.101.0 passed Clippy with warnings denied. Formatting passed with
warnings about nightly-only configuration. The heap measurements below
come from the original experiment.

Starting at that clean revision with `HERE` set to this folder, run

```bash
set -euo pipefail
test "$(git rev-parse HEAD)" = d2b28655c81b2e893786b1d9780d4c48cd212053
git apply --whitespace=error "$HERE/change.diff"
git diff --check
cargo fmt -p delta_kernel -- --check
args=(--locked -p delta_kernel --lib --test incremental_scan --features adaptive-metadata-in-dev)
cargo test "${args[@]}" --no-fail-fast
cargo clippy "${args[@]}" -- -D warnings
```

## Draft for discussion

In [Delta Kernel #3235](https://github.com/delta-io/delta-kernel-rs/issues/3235), the incremental scan keeps summary sets for live Adds and Removes alongside a deduplication set. Use the two summary sets for deduplication too. Keep a separate set only for Adds skipped by the predicate, so a skipped newest Add still suppresses older actions. Track a path and its deletion-vector identifier together.

The goal is to avoid retaining two copies of file keys. This can save space at the cost of checking more than one set for a key. Measure allocation calls and retained bytes independently.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The [heap harness](heap/README.md) generated five workloads over four tables. The new `retag` fixture has 100,000 actions on 2,000 paths. The [independent Python replay](heap/check_retag.py) matched the 1,000 selected paths and their version tags at input widths 1, 251 and 1,000. The middle width creates 100 partial input batches. Selecting older matching actions would admit 500 removed and 500 pruned paths and give all 1,000 selected paths stale tags.

On the original revision the Rust library passed 10,964 tests with 15 ignored. All 66 incremental scan tests passed, including pruned newest Adds, deletion vectors and commits split across batches. See `12-native.log`.

Both builds returned all 1,000 selected paths with their expected numeric
epochs at caps of 1, 251 and 1,000 rows on both the four-commit and
100-commit tables. Neither engine exceeded the cap.

| Input commits | Cap of 1 | Cap of 251 | Cap of 1,000 |
|---|---:|---:|---:|
| 4 | 1,000 batches | 8 batches | 2 batches |
| 100 | 1,000 batches | 8 batches | 2 batches |

See `12-retag.log` and `12-width-one.log` in the test archive. The latter
records the 100-commit run at a one-row cap. These are correctness checks
with an explicit limit. The paired measurements below use the default cap.
The Python check validates the fixture separately from the engine.

On the four-commit fixture, both Rust probes rejected stale epoch numbers and swapped expected states for a live path and a pruned path despite unchanged totals. Both accepted `04` as numeric epoch 4. The Python check additionally requires canonical tag strings. Both probes also matched 2,000 Adds and 2,000 Removes in a separate 4,002-action deletion-vector case with duplicate keys. See [mutation controls](heap/retag_controls.py).

The [six paired runs](measurements.json) used fresh dev-profile processes
and the default batch cap. All five workloads requested fewer live bytes
and made fewer allocation calls in every pair. The table shows median
changes within pairs. Live bytes were sampled after stream exhaustion,
before consuming its summary, with the stream still alive.

| Workload | Change in live bytes | Change in allocation calls |
|---|---:|---:|
| Append | −49.9% | −37.5% |
| Append with 90% of files pruned | −5.2% | −34.4% |
| Mixed pruning | −33.9% | −33.9% |
| Deletion vectors | −47.8% | −29.9% |
| Repeated paths and version tags | −39.8% | −34.2% |

The global allocator counts include background threads. These measurements
do not establish peak heap, process memory, CPU cost or latency.

The [visitor replay](visitor/) isolates the cost of key ownership from
the rest of the scan. With preallocated sets and 4,096 copies of a live
key in a seeded stream, the revised visitor made 12,288 hash calls versus
4,096 and avoided 4,096 string allocations. With new live keys and empty
sets, hashes fell from 12,287 to 4,096. The two versions agreed on all
16 streams, including eight getter failures, in both initial states at
three batch widths. These counts cannot predict CPU time.

A [bounded model](model/) compared the previous visitor, the revised
visitor and an independent chronological replay on 219,556 synthetic
inputs. Selection and summaries matched. On 24,278 inputs the documented
cache reconciliation retained a stale key in both visitor models. The
smallest example starts with a visible file, then adds the same identity
at a later version with statistics that exclude it. Neither summary set
masks the cached entry. The [model](model/state_model.py) treats predicates
and deletion-vector identities as inputs. It establishes no query failure
or frequency in production.

## Owner decision

Review the extra set lookups and the smaller savings when predicates exclude 90% of the files. Check the handling of same-path deletion-vector replacements and pruned re-adds. Coordinate with the changes for [tracked Removes](https://github.com/delta-io/delta-kernel-rs/pull/4577) and [incremental checkpoints](https://github.com/delta-io/delta-kernel-rs/pull/4102). Confirm how [issue 4683](https://github.com/delta-io/delta-kernel-rs/issues/4683) affects pruned re-adds. This patch preserves the current scan semantics. Keep the new probe separate from the earlier prototype and leave elapsed time claims to a separate performance run.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0. The heap harness verifies the Git revision and expects an unmodified base and a patched tree with uncommitted changes. The [batch-size checks](heap/README.md#workloads) run separately from the six paired measurements.

```bash
(cd "$AFTER" && cargo test --locked -p delta_kernel --lib --test incremental_scan --features adaptive-metadata-in-dev --no-fail-fast)
H="$CASE/heap"
R="$OUT/heap"
bash "$H/prepare.sh" "$BASE" "$AFTER" "$R"
python3 "$H/fixtures.py" "$R/tables"
python3 "$H/check_retag.py" "$R/tables/retag"
python3 "$CASE/model/state_model.py"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
bash "$H/build.sh" "$R"
python3 "$H/fixtures.py" "$R/small" --commits 4
python3 "$H/retag_controls.py" "$H/check_retag.py" "$R/small" --probe "$R/base-probe" --probe "$R/after-probe"
python3 "$CASE/../paired.py" "$R/measurements.json" "bash $H/sample.sh $R/base-probe $R/tables" "bash $H/sample.sh $R/after-probe $R/tables" --rounds 6
python3 "$H/verify_samples.py" "$R/measurements.json"
```
