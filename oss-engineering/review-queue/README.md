# Owner review packages

**[Paused handoff for all 24 contributions](HANDOFF.md)** · The six previously prepared reviews are listed below. The handoff tracks 18 additional working copies, their saved evidence, open findings and exact next steps. Use [the integrity verifier](HANDOFF.md#checking-the-handoff-itself) to audit the checkpoint without running the upstream suites.

The numbers follow the [ranked opportunities](../research/ranked-opportunities.md).
The [List and LargeList sorting proposal](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
has its own review package at rank 1.

| Rank | Proposal | Main evidence | Owner decision |
|---|---|---|---|
| 3 | [Datasets formatters](03-datasets/) | 676 comparisons matched across three backends | Consider splitting the backends |
| 6 | [Dagster freshness](06-dagster/) | 295 tests passed and repeated cron sampling fell | Review the UTC lower bound |
| 13 | [Karpenter termination polling](13-karpenter/) | 123 Kubernetes test specs, 13 interval cases and 60 simulated comparisons | Agree on the acceptable delay before cleanup |
| 14 | [Airflow socket reader](14-airflow-reader/) | 11 tests and 22,500 equivalent reader traces | Keep separate from trigger finalization |
| 24 | [Airflow task reads and masking](24-airflow-cache/) | Five reads decoded once. Six fields reused sensitivity decisions | Review the two patches separately |

## Replay

Use Bash, Git and Python 3.10 or newer. Run in a scratch directory with sufficient
disk for each upstream project. The examples assume paths without spaces.
Start in this directory. Set `CASE` to any package below it. Read its review
notes before running the commands, especially the prerequisites and any
expected failures on the unmodified version.

```bash
export CASE="$PWD/06-dagster"
export OUT=$(mktemp -d)
export BASE="$OUT/base" AFTER="$OUT/after"
pin=$(grep -oE '[0-9a-f]{40}' "$CASE/README.md" | sed -n '1p')
url=$(grep -oE "https://github.com/[^ /]+/[^ /]+/tree/$pin" "$CASE/README.md" | sed -n '1p')
git clone --filter=blob:none --no-checkout "${url%/tree/*}.git" "$BASE"
git -C "$BASE" checkout --detach "$pin"
git -C "$BASE" worktree add --detach "$AFTER" "$pin"
for patch in "$CASE"/*.diff; do
    git -C "$AFTER" apply --check --whitespace=error "$patch" &&
    git -C "$AFTER" apply --whitespace=error "$patch"
done
git -C "$AFTER" diff --check
```

Use fresh worktrees for each package, even when two cases use the same repository.
Only the files in `*.diff` are proposed upstream edits. The probe, comparisons
and check logs belong here. A source archive may omit test fixtures,
symlinks, submodules or generated files. Prefer a Git checkout for replay.

## Reading the evidence

**Verified locally** means the named build or test ran on the pinned files in
this environment. A focused module run or a source overlay has a smaller scope
than an upstream continuous integration job. The package states which layers
it covers. Negative controls deliberately run the new tests on the unmodified
code. Their failures show what the tests catch. Checks archives contain plain
text logs with local directories shortened. They can be read with `unzip -p`.

The measurements used an AMD EPYC 7763 virtual machine on Linux x86-64, five
visible logical CPUs, a quota of four CPUs and 16 GiB of memory. The host was
shared with other builds. Allocation counts, operation counts and byte sizes
are more reliable than small timing differences. Reported timings apply only
to the supplied inputs and implementations.

[paired.py](paired.py) starts two processes per round, alternating which
runs first. Six rounds give three runs in each order. Both commands must
emit the same names and positive finite numbers. Use an unused file as the
output path. On a different machine choose an available Linux CPU or omit
`--cpu`. Each measurement file includes the observations in execution order.
`base` and `after` are separate medians. `ratio` is the median of the six
after/base ratios. `min` and `max` bound those ratios, and `higher` counts
rounds in which the candidate number was larger. These ranges describe
observations, not confidence intervals.

## Before any upstream action

The owner needs to understand the implementation, rerun the relevant checks
and verify issue ownership, overlapping work and current project policy.
Several entries are best used to discuss a tradeoff or seek an agreed scope.
Keep the AI disclosure and credit prior work. No upstream publication or
maintainer response is implied. See the [contribution log](../portfolio/contribution-log.md)
and [contribution policies](../research/contribution-policies.md).
