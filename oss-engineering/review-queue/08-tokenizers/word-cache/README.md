# Tokenizers · Return unused word-cache storage after eviction

**[Cache patch](cache.diff)** · [Test results](checks.log) · [Allocation records](retention.csv) · [Earlier combined experiment](../README.md)

## Draft for owner review

Each `WordCache` stores up to three IDs per slot. Longer results share one
spill vector within that instance. In a 64-slot cache, two words that fit
the 1,280-ID budget can still reserve 1,920 IDs through geometric growth.
A single larger word can also leave its allocation behind long after the
next spill evicts it.

Limit requested growth to the budget unless one word needs more. Reuse
the allocation across oversized words and drop it when an ordinary spill
evicts the oversized result. This preserves admission, eviction order and
repeat hits. The two new tests cover exact fills and oversized eviction.

AI assistance was used for the patch, tests, measurements and draft.

## Independent scope

This patch touches only `tk-encode/src/utils/word_cache.rs`. It applies to
[main at cf454e3](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c)
and [227744f](https://github.com/huggingface/tokenizers/commit/227744f4eb2ba1506c60952197488fda4ca38c6f)
from [AsteriosPanoras's PR 2929](https://github.com/huggingface/tokenizers/pull/2929).
That PR releases temporary encode buffers. Its word-cache file is identical
to main's. The earlier combined experiment in this repository bypasses
oversized cache entries and changes scratch reuse. Apply **only** this
directory's patch for the cache proposal.

[PR 2867 by ArthurZucker](https://github.com/huggingface/tokenizers/pull/2867)
also changes the cache and recalculates the spill budget as its table grows.
The patch passed `git apply --check` on [that revision](https://github.com/huggingface/tokenizers/commit/fadf316a663953c552e659fc7f033cb737ab795f).
Only main and PR 2929 were built here. Recheck the growth rule if PR 2867 lands.

A 6 MiB word followed by 10,000 one-byte inputs, as in
[issue 2927](https://github.com/huggingface/tokenizers/issues/2927), still
keeps its cached IDs. Inline insertions and cache hits do not start a new
spill generation. A succession of oversized results can keep the largest
allocation. This proposal sets no process memory cap and makes no speed claim.

## Checks

Both new tests fail on each unmodified revision at the capacity assertion.
All-feature `tk-encode` library tests passed on main (293), main with the
patch (295), PR 2929 (294) and that PR with the patch (296). On patched
main the default and minimal suites each passed 232. Each suite ignored
one benchmark. Rustfmt and all-feature Clippy passed on patched main.

An [additional cache test](trace.rs) made 86,016 requests per build across
seven table sizes and three seeds. The first unseeded comparison had
different hit counts because the cache randomizes word placement per
process. With [the project's test-only seed control](https://github.com/huggingface/tokenizers/blob/cf454e3fe7a72d5605b421c119a9ad437417284c/tokenizers/tk-encode/src/vocab/bucket_vocab_store.rs#L15-L24)
set to 8, 2927 and 2929, hit flags, generations and live spill lengths
matched byte for byte across main and patched main. The test forced one
generation wrap per size and seed, checking IDs at every hit and after
each insertion. It deliberately stresses oversized words, so these
frequencies are specific to the test. On main, 85,857 requests
left capacity above the budget or the largest result in the current run of
oversized words. Patched main had zero such samples.

The [release probe](retention.rs) uses serial BPE with vocabulary
`{"a":0,"b":1}` and no merges. The giant case repeats `a`. Other cases take
prefixes of alternating `ab`. Every output ID was checked across 240,480
measured calls. The input and preallocated output stayed live. Each of the
six scenarios ran three times per build in fresh processes. All repeats
agreed. Values below are **changes in requested live bytes from warm-up**,
including scratch buffers. A negative number means bytes allocated before
the sample were returned. These counts exclude allocator overhead and RSS.

| After this step | Main | Main + cache | PR 2929 | PR + cache |
|---|---:|---:|---:|---:|
| 6 MiB word twice, then 10,000 one-byte calls | 260,046,592 | 260,046,592 | 25,165,568 | 25,165,568 |
| Then three bytes, another 6 MiB hit and four bytes | 260,046,592 | 234,880,784 | 25,165,584 | −224 |
| Separate run filling the budget with 786,624 + 262,208 IDs | 35,659,008 | 33,561,344 | 6,292,704 | 4,195,040 |

There is an allocation tradeoff. Alternating 2 MiB and four bytes twice
adds three requests totaling 8,388,640 bytes. Crossing from 1,048,833 IDs
to the exact budget of 1,048,832 also requests another 4,195,328 bytes.
The preceding upward crossing saved 4,195,324 requested bytes, so the
round trip costs one extra request and four extra requested bytes.
Two oversized lengths differing by one ID reuse the larger allocation.
The 32 KiB result followed by 10,000 one-byte calls and another 32 KiB
hit showed no change. Review the tradeoff on representative inputs before
submission. Follow [the project's guidelines](https://github.com/huggingface/tokenizers/blob/cf454e3fe7a72d5605b421c119a9ad437417284c/CONTRIBUTING.md)
on draft status, human review and tokbench for any speed claim.

## Replay

From this directory, `python3 -B check.py` checks all 348 saved rows,
repetition, fixture coverage and the changes in live bytes, allocation
counts and requested sizes against a model of the spill buffer. The
[replay script](replay.sh) also builds the four variants and runs the tests.
Use Linux x86-64, Git, Bash, Python 3.10+, Rust 1.101.0 with rustfmt and
Clippy, and the two locked source trees. The checker uses the recorded
toolchain's vector growth behavior. Other toolchains may give different
results. For a repeat run, an optional absolute `REPLAY_TARGET` can point
to a previous disposable output's `target` directory to reuse dependencies.

```bash
set -euo pipefail
work=$(mktemp -d)
git init -q "$work/src"
git -C "$work/src" fetch --depth=1 https://github.com/huggingface/tokenizers.git \
    cf454e3fe7a72d5605b421c119a9ad437417284c 227744f4eb2ba1506c60952197488fda4ca38c6f
export RUSTUP_TOOLCHAIN=1.101.0
bash replay.sh "$work/src" "$work/results"
cmp retention.csv "$work/results/retention.csv"
```
