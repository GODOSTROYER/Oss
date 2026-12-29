# Vortex · decode dictionary values before expanding a take

**Checkpoint · retesting packed nonnullable lookup** · Rank 5 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1)

## Draft for discussion

When a dictionary take expands a short table into many output rows, pushing the gather into a wrapper can repeat a decode for every result. Allow a kernel to leave an expanding take with the dictionary executor. It can decode the smaller value table first. The default stays off. The revised proposal opts in ZigZag and ALP for canonical descendants and frame of reference (FoR) for canonical or bit-packed descendants. For chunked ALP patches on nullable input, require both the encoded values and the replacements to be known valid. Full chunked decoding otherwise trusts the encoded bitmap, while taking patches first can replace validity at patched positions. ALP-RD stays on its original path.

The guard checks the entire subtree, including deferred validity. Decoding every dictionary value up front could otherwise fail on an invalid entry that no output row references. A longer output alone is a weak cost signal. For example, a 65-row output with one null code can reference at most 64 distinct entries, even before accounting for repeated keys.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The revised proposal passed **6,886 library tests** with one ignored. The four
suites ran 243 ALP, 5,341 array, 1,251 FastLanes and 51 ZigZag checks.
See `05-narrow-tests.log`. Both the unmodified and patched release builds
passed the five dispatch checks and six error controls. In a separate
[dispatch test](dispatch_plus.rs), all 54 patched results matched,
including 3,786 null rows. The unmodified build pushed down all 54 cases. On the patch,
each codec pushed down six equal-size cases and deferred 12 expansions. The candidate supplemental test linked the release
libraries directly with `rustc`. The replay below uses Cargo.

The [rejected prototype](#reproduce-the-rejected-prototype) failed three
new regression cases. ZigZag tried to read dictionary entry 9 from a
one-entry table even though the take skipped that row. Chunked ALP changed
the results at indices 0 and 2 when either a patch or the encoded value
was null. The other four ALP cases passed. All seven passed on the revised
code. The [checker](verify_controls.py) verifies the failure messages and
test identities in `05-before-guard.log` and `05-before-nullables.log`
against the revised log. Both failing commands used the earlier patch.

[Dispatch checks](dispatch.rs) inspect the parent's first decision and then execute independently. [Error controls](unused.rs) exercise nested dictionary failures, unselected values, invalid active indices and null codes. Run them on both sides with the correct side label.

[The measurement harness](probe.rs) covers 52 input shapes, including 24 with a 64-entry dictionary. Each prints the ordinary executor and a separate `_staged` strategy. Compare the two ordinary results for each shape. The staged version decodes the values before constructing the dictionary. It can also change how codes are materialized and is only a diagnostic.

In the bit-packed FoR cases, even the half-size take exceeds the original
threshold for unpacking the table once. The change can move the addition
of the reference ahead of the gather.

The timer includes context setup, dictionary construction, execution and dropping output. Input preparation, reference comparison and the separate validity check are outside it.

### Release evidence for the first guarded version

The [timings](measurements.json) include 12 alternating process pairs.
The [52-row table](pairs.csv) separates ordinary dispatch and the staged
reference for each input. Its eligibility labels are predictions from the
source. The dispatch tests above examine the actual first rewrite in
separate fixtures. Ratios are medians of the paired times.

For 36 predicted deferrals, the ordinary median fell on 24 inputs.
Eight ran faster in all 12 pairs. Among the other 16 inputs, seven
medians fell and nine rose. No control moved in the same direction in
all 12 pairs. Keep the controls when interpreting this shared-host run.

| Values and codes | Revised / original time | Faster pairs |
|---|---:|---:|
| FoR, 16× nullable | 0.901 | 9/12 |
| FoR, 16× packed nonnullable | 1.318 | 2/12 |
| ZigZag, 16× nullable | 0.662 | 12/12 |
| ZigZag, one extra packed nonnullable code | 1.341 | 0/12 |
| ALP, one extra nullable code | 1.184 | 4/12 |
| ALP, one extra packed nonnullable code | 1.710 | 1/12 |
| Patched ALP, one extra nullable code | 0.362 | 12/12 |
| Patched ALP, 16× nullable | 0.197 | 12/12 |

The 16× cases use 65,536 codes and 4,096 values. The one-row expansions
use 32,769 codes and 32,768 values. Ten of 13 eligible expansions
with nonnullable packed codes had higher median times. Three improved,
including both small FoR expansions. A narrower guard that keeps the
original lookup available is under test.

The [candidate allocation diagnostic](allocations-v1.tsv) ran twice
with identical outputs. The [baseline](allocations-base.tsv) and
[comparison](allocations.csv) use the same generator. The baseline
example ran under Cargo. The candidate linked the earlier release
libraries with `rustc`. All five samples agreed for each of 104 labels
on each build. The staged requests and bytes matched across builds on
all 52 inputs. Ordinary requested bytes fell on 21, rose on 15 and
matched on 16. Eleven of the 13 eligible packed nonnullable cases
requested more bytes. ZigZag with one extra code went from 265,058
to 592,578 bytes. Patched ALP with 16× nullable codes went from
2,057,209 to 840,520.

For each of those 13 packed nonnullable expansions the ordinary
executor made four more requests than the forced staged strategy and
requested an extra `2 × output rows + 807` bytes. This is consistent
with materializing 16-bit codes. The counters cannot identify the
buffer. The two strategies here use the **same patched build**.
The [generator](allocations.py) instruments the global Rust allocator
backed by MiMalloc. It counts allocation and reallocation requests and
sums requested bytes including only positive growth on reallocation.
Growth is included once. Five samples per strategy exclude setup,
warmups, output destruction, printing and validation. These are
cumulative requests, separate from peak or retained memory.

## Owner decision

Review [Vortex #12071](https://github.com/vortex-data/vortex/issues/12071) with the cost of the eligibility traversal in mind. Compare shrinking and equal-sized inputs alongside small expansions, high repetition and nullable data. Keep the unselected-error controls even if the release benchmark improves.

The [earlier review](../../research/dossiers/vortex-12071.verify.md) found a related check inside the Patched kernel in [PR 12823](https://github.com/vortex-data/vortex/pull/12823). In [PR 12048](https://github.com/vortex-data/vortex/pull/12048), the ZigZag-only check was dropped after review. Discuss benchmark evidence and where the check belongs before proposing a shared trait method. The earlier survey found only four affected columns in 174 benchmark columns.

## Replay

Follow the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0. The [standalone crate](Cargo.toml) uses a sibling Vortex checkout. The first build adapts the copied workspace lock to this smaller crate. The second must succeed with `--frozen`. This replay uses separate targets. Choose an allowed CPU in place of 3 if necessary.

```bash
(
  set -e
  export RUSTUP_TOOLCHAIN=1.101.0
  (cd "$AFTER" && cargo test --locked -p vortex-alp -p vortex-zigzag -p vortex-fastlanes -p vortex-array --features vortex-array/_test-harness --lib --no-fail-fast)
  export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=32
  for side in base after; do
    run="$OUT/$side-run"
    mkdir -p "$run/probe/tests"
    ln -s "$OUT/$side" "$run/vortex"
    cp "$CASE"/{Cargo.toml,probe.rs} "$OUT/$side/Cargo.lock" "$run/probe/"
    cp "$CASE/unused.rs" "$run/probe/tests/v05_unused.rs"
    cp "$CASE/dispatch.rs" "$run/probe/tests/v05_dispatch.rs"
    cp "$CASE/dispatch_plus.rs" "$run/probe/tests/v05_dispatch_plus.rs"
    (
      cd "$run/probe"
      export CARGO_TARGET_DIR="$PWD/target"
      cargo build --release
      cargo build --release --frozen
      V05_SIDE="$side" cargo test --release --frozen --no-fail-fast --test v05_unused --test v05_dispatch
      if [ "$side" = after ]; then
        V05_SIDE=v1 cargo test --release --frozen --test v05_dispatch_plus -- --nocapture --test-threads=1
      else
        V05_SIDE=base cargo test --release --frozen --test v05_dispatch_plus -- --nocapture --test-threads=1
      fi
      mkdir -p examples
      python3 -B "$CASE/allocations.py" prepare probe.rs > examples/allocations.rs
      cargo run --release --frozen --example allocations > "$OUT/allocations-$side.tsv"
    )
  done
  python3 -B "$CASE/allocations.py" compare "$OUT/allocations-base.tsv" "$OUT/allocations-after.tsv" > "$OUT/allocations.csv"
  python3 "$CASE/../paired.py" "$OUT/measurements.json" \
    "$OUT/base-run/probe/target/release/probe12071" \
    "$OUT/after-run/probe/target/release/probe12071" --cpu 3 --rounds 12
  python3 -B "$CASE/verify_pairs.py" "$OUT/measurements.json" --rounds 12 \
    --probe "$CASE/probe.rs" > "$OUT/pairs.csv"
)
```

## Reproduce the rejected prototype

These failures explain the eligibility guard. They belong to the [earlier proposal](https://github.com/GODOSTROYER/Oss/blob/9c70c98da618e2b8621a254589ff8a6c55e10ec9/oss-engineering/review-queue/05-vortex/change.diff), which opted in ALP-RD as well. Use the checkout instructions first, with the current patch in `AFTER`. The Oss checkout must contain the linked commit. The following creates a disposable third checkout, keeps the earlier kernels, copies only the revised ALP and ZigZag test modules and verifies all six touched files.

```bash
(
  set -euo pipefail
  old="$OUT/rejected"
  git -C "$BASE" worktree add --detach "$old" dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1
  python3 - "$CASE" "$old" "$AFTER" <<'PY'
from hashlib import sha256
from pathlib import Path
import re, subprocess, sys

case, old, new = map(Path, sys.argv[1:])
rev = "9c70c98da618e2b8621a254589ff8a6c55e10ec9"
patch = subprocess.check_output(
    ["git", "show", rev + ":oss-engineering/review-queue/05-vortex/change.diff"], cwd=case)
subprocess.run(["git", "apply", "--no-index", "-"], cwd=old, input=patch, check=True)
tag = b"#[cfg(test)]\nmod test"
for name in ("encodings/alp/src/alp/compute/take.rs", "encodings/zigzag/src/compute/mod.rs"):
    a, b = (old / name).read_bytes(), (new / name).read_bytes()
    (old / name).write_bytes(a[:a.index(tag)] + b[b.index(tag):])
digest = sha256()
for path in re.findall(rb"^\+\+\+ b/(.+)$", patch, re.M):
    digest.update(path + b"\0" + (old / path.decode()).read_bytes() + b"\0")
if digest.hexdigest() != "4d7578244fbb6bedf310e984d426e529755a52957a6950ffd8fe238455de58b8":
    raise SystemExit("Prototype files differ from the recorded control")
PY
  cd "$old"
  export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TARGET_DIR="$OUT/rejected-target"
  args=(--locked -p vortex-alp -p vortex-zigzag -p vortex-fastlanes -p vortex-array
        --features vortex-array/_test-harness --lib --no-fail-fast)
  z=0 a=0
  cargo test "${args[@]}" expanding_take_skips_unreferenced_dictionary_codes \
    > "$OUT/zigzag.log" 2>&1 || z=$?
  cargo test "${args[@]}" expanding_take_preserves_patch_validity \
    -- --test-threads=1 > "$OUT/alp.log" 2>&1 || a=$?
  python3 "$CASE/verify_controls.py" "$OUT/zigzag.log" "$OUT/alp.log" --exits "$z" "$a"
)
```

Both commands should exit 101. ZigZag must report index 9 out of bounds for length 1. Only the two chunked ALP cases with a null patch or null encoded value should disagree at indices 0 and 2. The other four must pass. The original ALP run invoked its compiled test binary directly, so this Cargo replay includes extra zero-test summaries. The checker compares cases and diagnostics regardless of ordering.
