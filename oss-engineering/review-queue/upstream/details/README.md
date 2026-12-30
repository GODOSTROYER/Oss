# Six patches and related upstream work

[All 24 assessments](../../UPSTREAM.md) · [Selected revisions](../../current.json) · [PR revisions](../matches.csv)

On 30 December 2026, the six selected patches still addressed distinct
work in the public sources reviewed. Four of nine related open branches
had text conflicts with a patched source file. Two already had conflicts
with the unchanged revision. A clean merge can still change behavior,
especially for Widen.

## What to review

**[2 · Calcite](../../02-calcite/)** — Keep the two planner decisions
separate in review. Merged [#4404](https://github.com/apache/calcite/pull/4404)
changed `EnumerableLimitSortRule` for ordered offset or fetch. For
[CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903),
check the pure-sort exclusion in `EnumerableLimitRule` independently of
sharing inputs to unrelated sorts. Preserve compatible order prefixes,
multiple collations and distribution boundaries.

**[5 · Vortex](../../05-vortex/)** — Lead with the allocation and timing
tradeoffs for [#12071](https://github.com/vortex-data/vortex/issues/12071).
The [#12048 review](https://github.com/vortex-data/vortex/pull/12048#discussion_r4701661251)
confirms removal of the ZigZag guard. Merged
[#12225](https://github.com/vortex-data/vortex/pull/12225) fuses
compressed codes with primitive values. This patch chooses when to
decode encoded values before gathering.

- If #11901 lands, revisit the expanding constant case of
  `test_take_keeps_constant_values`. It expects `taken.is::<Widen>()`.
  The draft [declines expanding takes](https://github.com/vortex-data/vortex/blob/f388b601d37f82550de1ede49ed65c42fb09f27a/vortex-array/src/arrays/widen/compute/take.rs#L22-L27).
  Retain the value check and confirm the representation before keeping
  that assertion. The selected patch leaves Widen's production code alone.
- #11906 stacks on [#11905](https://github.com/vortex-data/vortex/pull/11905).
  Resolve the import conflict and measure blocked FoR separately. Its new
  `take_blocked` path could be bypassed by early decoding. Recheck
  compressed-code fusion against #12674.

**[7 · Pinot](../../07-pinot/)** — Offer a partial alternative for
[issue #20465, part 2](https://github.com/apache/pinot/issues/20465).
Merged [#19408](https://github.com/apache/pinot/pull/19408) and
[#19589](https://github.com/apache/pinot/pull/19589) cover enabled
restriction pushdown. Merged [#20464](https://github.com/apache/pinot/pull/20464)
opts [dictionary expressions](https://github.com/apache/pinot/blob/167b8612b13abc55fd8624b611ac7e5ce6fc19ab/pinot-core/src/main/java/org/apache/pinot/core/operator/filter/FilterOperatorUtils.java#L322-L350)
into null skipping. Ordinary scans still
[default to false](https://github.com/apache/pinot/blob/167b8612b13abc55fd8624b611ac7e5ce6fc19ab/pinot-core/src/main/java/org/apache/pinot/core/operator/filter/ScanBasedFilterOperator.java#L45-L51).
Review selective bitmap filtering of a nested single-value scan with
pushdown disabled. Consider empty-input cleanup independently.
[#20407](https://github.com/apache/pinot/pull/20407) covers multi-value
expressions.

**[10 · Spark](../../10-spark/current/)** — Rebase the two rules
together for [SPARK-62350](https://issues.apache.org/jira/browse/SPARK-62350).
The closed [#60816](https://github.com/apache/spark/pull/60816) and
[#61167](https://github.com/apache/spark/pull/61167) explicitly leave
nested `NULLIF` expansion open. Guarded early folding limits repeated
substitution for eligible scalar trees.

- #60869 conflicts in `RewriteWithExpression` and its suite. Preserve
  lambda evaluation boundaries, its cheap-duplication checks and both
  `KeepWithInPlace` cleanup paths. Rerun skipped and repeated lambdas.
- #61370 introduces `EvaluatesOwnExpressions`. A three-way merge keeps
  the command route. Applying the patch after merging the unmodified
  revision still misses test import context. Recheck command memoization.
- #61650 adds a nondeterministic simple `CASE` guard. Confirm the operand
  is read once alongside the nested `NULLIF` and `BETWEEN` regressions.

**[12 · Delta Kernel](../../12-delta/)** — Keep
[#3235](https://github.com/delta-io/delta-kernel-rs/issues/3235) focused
on key ownership. #4577 records an older Add against a newer Remove for
statistics. Preserve that update before discarding a duplicate. Reconcile
#4102's checkpoint range and newest-first replay. Pruned Adds suppress
older actions within the range. Invalidation of an existing base cache
remains [#4683](https://github.com/delta-io/delta-kernel-rs/issues/4683).
[#4718](https://github.com/delta-io/delta-kernel-rs/pull/4718) handles
ordinary scan replay.

**[13 · Karpenter](../../13-karpenter/)** — Ask whether polling less often
after a successful asynchronous `Delete` justifies extra finalizer delay.
#3610 controls retries on errors. A [provider contributor](https://github.com/aws/karpenter-provider-aws/issues/10048#issuecomment-8166776687)
volunteered to batch termination lookups. Report controller calls separately
from AWS requests and keep [#3744](https://github.com/kubernetes-sigs/karpenter/issues/3744)
open for the broader work.

## File checks on nine open PRs

| PR | Head | Common ancestor | Apply to head | Conflicts before → after |
|---|---|---|---|---|
| [Vortex #11901](https://github.com/vortex-data/vortex/pull/11901) draft | `f388b601` | `0b3ea41f` | Fails | 0 → 0 |
| [Vortex #11906](https://github.com/vortex-data/vortex/pull/11906) draft | `caa8fbf7` | `eff18a38` | Fails | 0 → 1 |
| [Vortex #12674](https://github.com/vortex-data/vortex/pull/12674) | `8f1672d9` | `c9b76795` | Fails | 0 → 0 |
| [Spark #60869](https://github.com/apache/spark/pull/60869) | `b8058c0d` | `38399d4d` | Fails | 1 → 5 |
| [Spark #61370](https://github.com/apache/spark/pull/61370) | `d3fd5392` | `9ef8791d` | Fails | 0 → 0 |
| [Spark #61650](https://github.com/apache/spark/pull/61650) | `25fb44f6` | `5d4e1057` | Passes | 0 → 0 |
| [Delta #4577](https://github.com/delta-io/delta-kernel-rs/pull/4577) | `e025b5a5` | `2b69a729` | Fails | 0 → 1 |
| [Delta #4102](https://github.com/delta-io/delta-kernel-rs/pull/4102) | `e15a099e` | `0a0b62ca` | Fails | 2 → 3 |
| [Karpenter #3610](https://github.com/kubernetes-sigs/karpenter/pull/3610) | `7fef4ab0` | `6dfce3a9` | Passes | 0 → 0 |

Direct application used `git apply --check --whitespace=error` on the
PR head files. Older branches can lack unrelated changes. All three
Vortex heads lack the current fallible-value guard in `dict/take.rs`.

For each row, take the common ancestor of the selected revision and PR
head. Compare each selected path with
`git merge-file -p CURRENT ANCESTOR HEAD` (Git 2.56.1). Sum conflict
regions, first using the unchanged revision for `CURRENT`, then the
same revision with the selected patch applied. The 37 path comparisons
used GitHub blob IDs checked locally and the selected before/after hashes.
These are file checks only. The combined branches were neither built nor
tested here.
