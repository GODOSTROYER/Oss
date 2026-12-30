# Polars · Cross-reading LazyFrame data on PR 31832

[Compatibility test](chunks.diff) · [Recorded tests](checks.log) · [Read matrix](matrix.json) · [Replay](replay.sh)

**Owner feedback for [PR 31832](https://github.com/pola-rs/polars/pull/31832).**
All 63 full-plan reads passed. The PR and its parent read each other's
MessagePack payloads for these fixtures, including a 20 MB frame. The
proposed test covers the decoding paths regardless of the writer default.
No second implementation is proposed.

## What was checked

Three writers produced the same seven fixtures. Each of the three readers
loaded each file, checked schema, values, column flags and end of input,
then reported file length and BLAKE3 digest.

| Writer | Revision | Treatment of embedded IPC | Chunks for 20,001,864 bytes |
|---|---|---|---:|
| Parent | [8f3ca4f](https://github.com/pola-rs/polars/tree/8f3ca4faae9175d048fdd8b4f11508041fa7869e) | Integer sequences | 1 |
| PR | [63faf28](https://github.com/pola-rs/polars/tree/63faf28938a10a44443d905904bd3114b87521dd) | Binary, 256 KiB | 77 |
| Local comparison | Parent with the [archived change](../change.diff) | Binary, 16 MiB | 2 |

The [chunk parser](chunks.py) and [independent reader](../inspect_wire.py) checked the MessagePack
markers, chunk lengths and the full plan envelope. The three writers
produced identical Arrow IPC bytes for each fixture. PyArrow checked
2,958,755 rows across the seven distinct payloads, including exact
floating-point bits and a sorted column. A split crossed a float buffer.
The largest frame occupied 29,980,364 bytes on the parent, 20,002,511
on the PR and 20,002,134 in the local comparison. These lengths include
the envelope. The check does not address peak memory or throughput.

All three builds use DSL 24.0 with the same schema fingerprint, beginning
`cc7e030d`. The [earlier experiment](../README.md) at `b520bc6` has
a different fingerprint. Using those binaries with the PR failed the
schema check, so the comparison was rebuilt at the PR's parent. The
reader's version check remained enabled throughout. This result only
covers the matched schema.

## Small regression test

[The test](chunks.diff) constructs both integer sequences and binary
chunks from one IPC frame with nulls, Unicode and a sorted column. It
tries chunks of 1 byte, 19 bytes, one byte short of the full length and
the full length. It checks exact input consumption, schema, missing
values and sorted flags in all eight cases. It changes no production
code, process settings or public APIs. On the PR and its parent, the
`polars-plan` library passed 64 tests with one ignored after adding the
test. The unmodified PR passed 63 with one ignored. The selected
feature set emits unused-code warnings.

## Check on the selected main revision

On [5017d1e8](https://github.com/pola-rs/polars/tree/5017d1e882882dcc40a643eb09437b5fa7622104),
the selected test also passed in the `polars-plan` library run. There
were 64 passes and one ignored case (`test_alp_size`). Both tests in
`dsl::serializable_plan::tests` passed with each of three writer limits.
The new test sets its own input splits. Only the surrounding serialization
path depends on the writer setting.

From that clean checkout with `HERE` set to this folder, use the pinned
nightly toolchain and the locked dependencies.

```bash
set -euo pipefail
test "$(git rev-parse HEAD)" = 5017d1e882882dcc40a643eb09437b5fa7622104
git apply --whitespace=error "$HERE/chunks.diff"
export RUSTUP_TOOLCHAIN=nightly-2026-12-16 POLARS_MAX_THREADS=1
unset POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN
args=(--locked -p polars-plan --lib --features serde,is_between)
cargo test "${args[@]}"
for n in 1 19 256; do
    POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN="$n" cargo test "${args[@]}" dsl::serializable_plan::tests
done
```

## Replay

For a local check of the saved table run `python3 -B check.py`.
To regenerate it, supply Git repositories containing the two revisions
above. They can be the same repository. Use Linux x86-64, Rust
`nightly-2026-12-16` and Python with PyArrow 27.0.0, NumPy 2.5.5 and
msgpack 1.2.4. The replay builds the example at each revision, runs
the two test suites and regenerates the matrix in a new directory.

```bash
CARGO_BUILD_JOBS=1 bash replay.sh "$PARENT_REPO" "$PR_REPO" "$OUT"
```

For already compiled copies of [the Rust driver](../probe.rs), run
the following with a fresh output path.

```bash
python3 -B check.py --generate "$PARENT" "$PULL" "$LOCAL" --file "$OUT/matrix.json"
cmp matrix.json "$OUT/matrix.json"
```

OpenAI Codex generated and tested the proposed code and prepared
these local records. Follow [Polars' AI policy](https://github.com/pola-rs/polars/blob/63faf28938a10a44443d905904bd3114b87521dd/AI_POLICY.md).
The owner must review and verify any code, check issue eligibility,
disclose tool use and personally write any upstream communication.
Keep this page in the portfolio.
