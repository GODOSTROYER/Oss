# Incremental scans · hashing and key copies

The sharing change avoids a second owned key in the visitor. The number of hashes depends on which summary sets are populated. The [test harness](visitor.rs) counts both effects separately.

## Results

The [recorded rows](results.log) cover 16 streams, two initial states and three batch widths per implementation. Both implementations agreed with a chronological overwrite model on every selected position and the contents of all three sets. Eight streams injected a getter error. Each visitor stopped at that exact row and retained only the state from earlier successful reads.

Each complete stream contains 4,096 rows. The seeded cases start with one live Add, one pruned Add and one Remove on the same path, distinguished by their deletion-vector identifiers. Counters start after seeding. The first two rows of the table show why the initial state matters.

| Input | Base hashes | Revised hashes | Base allocation requests | Base requested bytes |
| --- | ---: | ---: | ---: | ---: |
| New live Adds, empty sets | 12,287 | 4,096 | 6,826 | 44,463 |
| New live Adds, seeded | 12,288 | 12,288 | 6,826 | 44,463 |
| New pruned Adds, seeded | 8,192 | 12,288 | 6,826 | 44,463 |
| Repeated live key, seeded | 4,096 | 12,288 | 4,096 | 24,576 |
| Repeated pruned key, seeded | 4,096 | 12,288 | 8,192 | 40,960 |
| Repeated removed key, seeded | 4,096 | 12,288 | 8,192 | 40,960 |
| Mixed actions, seeded | 3,740 | 6,591 | 5,457 | 31,313 |

The revision made zero allocation requests **within the measured loops**. The base cloned a key for every file action, including duplicates. The repeated live path `part-0` is six bytes. The other repeated keys also carry a four-byte deletion-vector identifier. Every run checks the observed requests and bytes against the lengths of the strings being copied.

The mixed stream cycles through kept Add, Remove, pruned Add, kept Add and ignored row over 257 keys. In the resulting newest-first input, each build selected 103 rows. The error streams interrupt that same pattern at eight positions. Batch widths of 1, 31 and 4,096 produced identical counts for each input.

## Scope

[The extractor](extract.py) verifies SHA-256 digests for the two source modules in both trees. It copies the exact Rust `visit` body, visitor fields and key definitions. It also copies the original `check_and_record_seen` method. The standalone harness supplies the surrounding types, passes in the predicate mask and moves already owned file-action records out of a single-use getter. Tracing is inactive.

The sets reserve capacity before measurement. During each visit a counting `BuildHasher` creates the standard Rust `DefaultHasher`, while the global allocator counts requests forwarded to `System`. Empty sets can skip hashing. The counts exclude extraction, parsing, string construction in the getter fixture, table growth, setup and the checks themselves. They quantify the cost of deduplication for these rows. See the [engine measurements](../README.md#verified-locally) for allocations in full scans. No CPU, wall-time or peak-memory conclusion follows from these counts.

Each results line records version, input, initial state, attempted reads, selected rows, hashes, allocation requests and requested bytes. Reads include the failing getter.

Run `python3 -B check.py` to rebuild and check all 64 records from the fixture definitions without running Rust.

## Replay

The run used Rust 1.101.0 and the selected [Delta revision](https://github.com/delta-io/delta-kernel-rs/tree/d2b28655c81b2e893786b1d9780d4c48cd212053). Apply [change.diff](../change.diff) to a separate copy. The two input modules also match the original review revision byte for byte. From this directory, with Python 3.10+ and `rustc` available, run the following.

```bash
set -eo pipefail
python3 -B extract.py "$BASE" "$AFTER" | diff -u results.log -
```
