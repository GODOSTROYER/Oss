# Tokenizers · Bound retained storage in the word cache

**Ready for owner review** · Rank 8 · [All contributions](../HANDOFF.md) · [Word cache patch](word-cache/cache.diff)

**Original base** · [cf454e3fe7a72d5605b421c119a9ad437417284c](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c)

Review the [word cache follow-up](word-cache/) on
[main cf454e3](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c).
It keeps oversized words cacheable. An ordinary spill that evicts the last
oversized entry can release its storage. The all-feature library tests
passed on main with the patch (295) and on
[PR 2929](https://github.com/huggingface/tokenizers/pull/2929) with the
patch (296). The tradeoff is additional allocation when oversized and
ordinary spills alternate.

[PR 2867](https://github.com/huggingface/tokenizers/pull/2867) and
[PR 2868](https://github.com/huggingface/tokenizers/pull/2868) both change
the word table and its spill budget. They leave the retained allocation on
ordinary eviction. Coordinate the storage change with those authors before
proposing it. The result covers one source of retained bytes in issue 2927.

## Original buffer experiment

The [earlier patch](change.diff), [checks](checks.zip) and
[paired measurements](measurements.json) below are for comparison with
PR 2929. The word cache follow-up can be applied on its own.

## Draft for discussion

After a rare long input, the encoder can keep its largest scratch allocations
for the lifetime of a pooled worker. This experiment returns vectors larger
than 1 MiB to the allocator when the scratch guard is released. It also
declines individual cache entries larger than the spilled-ID budget and
caps requested growth of the spill buffer. Ordinary scratch and small cache
entries stay reusable.

The limit applies to each covered vector separately. Split bitmaps that
share a length check reset together. Several buffers, workers, cache slots
and the caller's output can remain live at once. There is no 1 MiB bound
on the process or the entire pool.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The default and minimal builds each passed 234 tests. The all-feature
build passed 297. Each ignored one test. All-feature Clippy passed. The
[Linux probe](probe.rs) used a fresh process per input shape. It checked
every output ID on the first pass, checked the length on timed calls and
encoded one short input 10,000 times before the final live sample.
The split workload times a cycle of one 2 MiB input followed by 128 bytes.

| Workload | Live bytes after short calls, before → after | Process RSS at that point, KiB | Time ratio per repeated cycle |
|---|---:|---:|---:|
| 6 MiB single word | 269,105,457 → 9,058,609 | 232,422 → 11,362 | 40.59 |
| 2 MiB single word | 88,750,386 → 4,864,306 | 82,920 → 9,308 | 20.77 |
| 2 MiB split input | 24,787,513 → 5,914,297 | 24,552 → 26,600 | 1.57 |
| Four callers, 2 MiB each | 346,899,568 → 11,355,248 | 322,710 → 89,178 | 15.42 |

For the 6 MiB word, subtracting the warm sample gives **260,072,805 → 25,957**
bytes of retained growth. The first peak fell from 300,563,049 to
275,397,225 bytes. The input stayed live. These measurements separate peak
allocation, requested live bytes and resident pages. After dropping the
tokenizer in the split case, both runs still tracked 2,125,078 bytes, while
RSS was higher for the candidate in all six pairs.

The 6 MiB repeated word was slower in every pair, with a paired ratio range
of 1.79–140.14 on the shared host. The candidate bypasses its oversized
cache entry, so subsequent calls redo the work. The timing includes output
allocation and thread management. The figures cannot isolate the cost of
releasing scratch alone.

## Owner decision

[Issue 2927](https://github.com/huggingface/tokenizers/issues/2927) has an
[open implementation by AsteriosPanoras](https://github.com/huggingface/tokenizers/pull/2929)
as of 29 December. It keeps the word cache unchanged. Coordinate there
before proposing changes. Keep this version as a workload comparison.
The repeat penalty rules it out as a general speed improvement. Measure
any cache-policy change separately with the project's benchmark suite.
The [probe lockfile](probe.lock) is for this experiment only.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use Linux for the RSS controls, Rust 1.101.0 and separate Cargo targets.

```bash
(
  cd "$AFTER/tokenizers"
  cargo test --locked -p tk-encode --lib
  cargo test --locked -p tk-encode --lib --no-default-features
  cargo test --locked -p tk-encode --lib --all-features
  cargo clippy --locked -p tk-encode --lib --tests --all-features -- -D warnings
)
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64 CARGO_PROFILE_RELEASE_OPT_LEVEL=2
for side in base after; do
  bash "$CASE/prepare.sh" "$OUT/$side" "$OUT/$side-probe"
  cp "$CASE/probe.lock" "$OUT/$side-probe/Cargo.lock"
  cargo build --locked --release --manifest-path "$OUT/$side-probe/Cargo.toml"
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-probe/target/release/heapattr" "$OUT/after-probe/target/release/heapattr"
```
