# Dictionary LIKE allocation checks

[The probe](sparse.rs) selects 1,024 distinct Int32 keys from a slice starting at offset three. The same rows remain visible as the dictionary grows from 32,768 entries to 32,769 and 262,144. These sizes cross the two-bit cache limit on a 64-bit target. No key repeats. The probes use Utf8 and Utf8View with 256- and 257-byte ASCII values.

The equality pattern `x` matches no visible rows. Prefix `x`, 32 ordered `ab` segments and a regex variant ending in `a_` each match 512. For every case, the program verifies a warmup and three samples against a Boolean array derived from the input strings. All three measured calls must request identical bytes. Counts include the predicate call, pattern compilation and output buffers. Input preparation, expected results, assertions and printing are excluded. This measures allocation requests plus positive realloc growth. Elapsed time, peak memory and retained bytes are unmeasured.

## Reproduce

Use the pinned original and patched Arrow trees for rank 21, Rust 1.101.0 on 64-bit Linux, Bash and Python 3.10 or newer. Set `BASE` and `AFTER` to the checkouts and `OUT` to a scratch directory. The [replay script](replay.sh) places an example in each tree, builds each with a separate locked release target and writes both raw results and a CSV to a new directory. It uses optimization level 2 and 64 codegen units.

```bash
bash replay.sh "$BASE" "$AFTER" "$OUT/sparse"
```

To verify the saved artifacts locally, run from this directory.

```bash
set -eo pipefail
sha256sum -c SHA256SUMS
python3 -B compare.py raw/base.log raw/after.log | diff -u results.csv -
```

The [recorded run](21-sparse.log) used direct rustc linking with the same release dependencies and four Arrow string modules on each side. [compile.sh](compile.sh) documents that build using an existing directory of compatible compiled libraries. The Cargo example uses the full package. Exact counts can vary with the toolchain and allocator.

## Recorded results

The hybrid version used fewer requested bytes in 40 cases and more in eight. All eight increases came from the ordered and regex fixtures at 32,768 entries, with 5,328 extra bytes per call for either string representation and width. The table shows measured bytes per call.

| Predicate | Entries | Original | Hybrid |
|---|---:|---:|---:|
| Ordered | 32,768 | 13,656 | 18,984 |
| Ordered | 32,769 | 13,664 | 10,792 |
| Regex | 32,768 | 625,920 | 631,248 |
| Regex | 32,769 | 625,928 | 623,056 |

At 32,768 entries the hybrid allocates an 8,192-byte bitmap for these two patterns. Above that size it keeps eight recent results in fixed storage. Equality and prefix with the one-byte scalar bypass both caches and request 1,576 bytes throughout. These no-hit cases cannot establish the performance of repeated keys or a larger working set.
