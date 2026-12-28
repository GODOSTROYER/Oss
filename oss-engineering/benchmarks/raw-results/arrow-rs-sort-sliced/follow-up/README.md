# Follow-up data, December 27–28, 2026

The [report](../../../candidate/arrow-rs-sort-sliced-follow-up.md) keeps each pair
separate. Use [follow_up.py](../../../scripts/follow_up.py) with `--check` to verify
the checked-in report. [Tree IDs](../../../../repositories/pins.md) map the scratch
commit labels in this folder to reproducible inputs.

| Files | Content |
|---|---|
| `base.commit`, `cand.commit` and top-level `alloc-*.tsv`, `instructions*.tsv` | Version 4 rebuild on `11f2fdb6` with the default Cargo release profile |
| [current-counts](current-counts/) | Same procedure on `aa1980e4`. `inputs.txt` contains hashes of both commit files and the measurement binaries used for resumption. |
| [criterion.zip](criterion.zip) | Complete `interleaved.py` output on `aa1980e4`, including metadata, stdout, 160 estimates and 16,000 raw samples |
| [Original pin](../mixed/), [newer pin](mixed-current/) | Unmodified kernel with benchmarks vs version 4 |
| [Conditional](mixed-alternative/), [selection hint](mixed-select/) | Separate comparisons against the identical version 4 binary on `11f2fdb6` |
| [Testing endpoints first](mixed-endpoints/) | A third experiment against the benchmark-only checkout of `aa1980e4`. Four additional cases rotate the offset and size pairs. The ZIP contains its package tests, lint and build logs. |
| [Selection and a full-span check](mixed-combined/) | Fourth experiment against the benchmark-only checkout of `aa1980e4`. Five new inputs exercise presorted values and child spans with unused ends. Includes two canary files, allocation and instruction counts, and verification logs. |
| [Skipping the scan on short children](mixed-bound/) | The combined experiment plus a row-count check. Adds seven controls at and just above the threshold, including Boolean children. This also compares against the benchmark-only checkout of `aa1980e4`. |
| [Released-crate runs](reproducer-arrow-60.2.0.txt) | Five pairs on Arrow 60.2.0 with no patch |
| [Before](canary-before.tsv) and [after](canary-after.tsv) | Fixed arithmetic and random memory-read times in milliseconds for the December 27 series. The endpoint test on December 28 includes a separate pair in its folder. |

In each mixed-row directory, `count.json` preserves Cachegrind event totals for
zero and 64 calls, including the identical setup. Subtract then divide by 64.
`time.json` has ten rounds with 21 batches per process. Each batch is
`[number of calls, total nanoseconds]`. One call sorts one array or selects
one row for the limit cases. Every batch covers whole rotations of the 64 inputs.

The pair keys `base` and `cand` mean before and after **within that directory**.
Both JSON files have commit IDs, SHA-256 hashes of the executables and hashes of
the matching index buffers. The driver only writes a file if both binaries returned
the same bytes for every case.
