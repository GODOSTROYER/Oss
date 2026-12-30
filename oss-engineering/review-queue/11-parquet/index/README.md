# Parquet dictionary index scratch space

[Patch](scratch.diff) · [Test record](checks.log) · [Decoder cases](matrix.csv) · [Reader workload](workload.rs) · [Checker](check.py)

## What changes

[Arrow Rust 709214c](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7)
allocates 1,024 four-byte indices for each new dictionary index decoder.
The patch waits for a read that needs indices. At that point the number
of remaining levels bounds the number of indices, and a known value count
can tighten the bound. The allocation holds the smaller of that bound
and 1,024. It stays available across reads. The size is independent of
the caller's batch size.

This can save the entire allocation for skips and most of it for short
pages. A 1,024-index refill still uses 4 KiB. The boxed slice stores its
length, increasing the decoder object from 128 to 136 bytes on this
64-bit build. A small final read on a large page may still allocate 4 KiB.

## Validation and a regression found during review

The first attempt filled the smaller buffer and returned immediately.
On a two-bit page with a single declared key followed by an incomplete
run, it returned one key where the existing implementation returned an
error. The final patch asks the RLE decoder to skip the unused portion
of a 1,024-value refill when the shorter buffer is full. This preserves
the check before calling the consumer. A shorter buffer can be full
only when it covers every remaining index allowed by the page.

Three patch tests check the allocation after a skip, reuse through
multiple refills and the trailing error. The [additional probe](probe.rs)
tests padding, null levels, truncation and 325 combinations of run lengths,
leading skips and trailers. It checks how many keys reached the callback
before an error. It also compares every decoded key with the generator.

| Axis | Coverage |
|---|---|
| Width and pattern | Width 0 with a single run, then widths 1–32 with runs, random values and mixtures |
| Page length | 19 lengths from 1 to 8,192, including the 1,024 boundary |
| Declared count | Known or inferred from levels |
| Access | Skip, last three, one at a time, batch, mixed reads and skips |

Each run covered 18,430 paths and 8,669,666 returned indices. The probe
checks the 95 aggregate rows against an independent calculation.
The selected patch also applies to the unchanged decoder in
[PR 12947 at dcc9334](https://github.com/apache/arrow-rs/tree/dcc93342b10f6ef22e117f721ae56e17caeab9be).
The experiment addresses the index buffer separately from the value
gather implementation. These finite tests cover specific malformed
pages and cannot establish equivalence for every possible input.

## Reader allocations

The public reader compares every returned batch with the input slice.
It reads 65,536 rows from uncompressed in-memory files, one row group,
without a page offset index. The tests request a full read, the first
three rows, the last three, or 31 near the midpoint. The files contain
non-null binary or nullable UTF-8 dictionaries with 64, 511, 1,024 or
8,192 rows per page. Four plain binary cases serve as controls.

The [six alternating pairs](bytes-measurements.json) count bytes requested
from the Rust global allocator during a read, after warmup. A reallocation
counts its full requested size. The numbers exclude file construction and
metadata loading. They measure neither peak memory nor resident memory.

| Reader case | Before (bytes) | After (bytes) | Saved (bytes) |
|---|---:|---:|---:|
| Binary, 64 rows per page, full | 6,174,392 | 2,242,232 | 3,932,160 |
| UTF-8, 64, full | 6,211,184 | 2,279,024 | 3,932,160 |
| Binary, 511, full | 2,508,472 | 2,242,232 | 266,240 |
| Binary, 1,024, full | 2,242,232 | 2,242,232 | 0 |
| Binary, 8,192, last three | 29,219 | 25,135 | 4,084 |
| UTF-8, 8,192, last three | 29,415 | 28,311 | 1,104 |
| Plain binary, 64, full | 2,484,501 | 2,484,501 | 0 |

All 36 counts were stable across repetitions. The candidate requested
fewer bytes in 24 cases and the same amount in 12. Each difference matched
the page model. For example, 1,024 pages times 960 unused indices times
four bytes yields 3,932,160 bytes saved. On V1 nullable pages only skipped
non-null values consume indices, so the level bound can overestimate
the remaining work.

## Timing controls

Separate binaries with no allocation instrumentation ran 12 alternating
pairs on the [36 cases](time-measurements.json) and the [24 older wide-value
cases](wide-measurements.json). The older cases use the [original reader
harness](../probe.rs) with only this index change. No workload in either
set was faster or slower in all 12 pairs. With the same unmodified binary on
both sides, six-pair median ratios ranged from 0.58 to 1.62 in the
[36 controls](time-control-measurements.json) and from 0.35 to 1.55 in the
[24 wide controls](wide-control-measurements.json). CPU affinity did
not isolate the shared host. Use the allocation differences for review.
Remeasure latency on an isolated machine with representative page sizes.

## Replay

Run `python3 -B check.py` here to check the saved matrix, the page model
and all five measurement files offline. For a fresh run, use Rust 1.101.0,
Git, Bash, Python 3.10+ and the [Arrow prerequisites](../../HANDOFF.md#arrow-rust-replays).
From this directory use an Arrow repository containing the selected commit
and a new output folder outside any Git working tree. Supply an available
CPU number to pin both binaries on Linux, or omit the number.

```bash
bash replay.sh "$ARROW" "$OUT/new" 0
```

Set `CHECK_PR=1` if the repository also contains the PR commit. The
[script](replay.sh) then repeats the decoder probe with the patch on the PR.
It checks the recorded matrix and the predicted differences, allowing
absolute allocator counts and timings to vary. Both reader builds use
release optimization level 2 and 64 codegen units.

For the package tests, apply only the patch to a disposable checkout
with the test submodules initialized. From that checkout, with `HERE`
pointing at this directory, run

```bash
git apply --whitespace=error "$HERE/scratch.diff"
git diff --check
cargo fmt --all -- --check
typos --config typos.toml
cargo test --locked -p parquet --no-fail-fast
cargo clippy --locked -p parquet --lib --tests -- -D warnings
```

AI assistance was used for the patch, probes and review notes.
