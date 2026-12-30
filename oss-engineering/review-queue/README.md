# Owner review packages

**[All 24 contributions and remaining decisions](HANDOFF.md)** · **20** ready for owner review, **4** ready as feedback on existing PRs.

The [original ranking](../research/ranked-opportunities.md) numbered the first
17 opportunities. Ranks 18–22 here correspond to Arrow findings H2–H6 in
that order. Rank 23 is the Ray v2 finding and rank 24 covers both Airflow
findings from the two unnumbered entries that follow H6. Use the
[dated handoff](HANDOFF.md) for current review stages.
Rank 1 has its own [List and LargeList review package](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md).
The [download](selected.zip), [selected patches](SELECTED.md) and [offline checks](HANDOFF.md#checking-the-handoff-itself) cover all 24 ranks. See the [Arrow workspace run](ARROW.md) for combined tests and [the current sorting replay](arrow-current/) for rank 1.
The stand-alone Ray setup is in [RAY.md](RAY.md).

For an [offline check of all 24 ranks](HANDOFF.md#checking-the-handoff-itself),
run `python3 -B recheck.py` here in a full checkout with Python 3.10+ and Git.

## Replay

For current review, use [the selected patches](SELECTED.md), including
the feedback packages for 3, 4, 9 and 14. Run `python3 -B pick.py`
here to check the selection. The [export instructions](SELECTED.md)
show how to check a local source tree and extract the requested diffs.

### Reproduce the original experiments

The commands below use the original revision and top-level diffs for
ranks 2–24. These can differ from the current selection. Use them only
when reproducing the corresponding historical results. This also applies
to earlier replay sections inside individual packages.

Use Bash, Git and Python 3.10 or newer. Run in a scratch directory with sufficient
disk for each upstream project. The examples assume paths without spaces.
Start in this directory. Set `CASE` to any package below it. Read its review
notes before running the commands, especially the prerequisites and any
expected failures on the unmodified version.

```bash
export CASE="$PWD/06-dagster"
export OUT=$(mktemp -d)
export BASE="$OUT/base" AFTER="$OUT/after"
(
    set -eo pipefail
    pin=$(grep -oE '[0-9a-f]{40}' "$CASE/README.md" | sed -n '1p')
    url=$(grep -oE "https://github.com/[^ /]+/[^ /]+/tree/$pin" "$CASE/README.md" | sed -n '1p')
    [[ ${#pin} == 40 && -n "$url" ]]
    git clone --filter=blob:none --no-checkout "${url%/tree/*}.git" "$BASE"
    git -C "$BASE" checkout --detach "$pin"
    git -C "$BASE" worktree add --detach "$AFTER" "$pin"
    for patch in "$CASE"/*.diff; do
        git -C "$AFTER" apply --check --whitespace=error "$patch"
        git -C "$AFTER" apply --whitespace=error "$patch"
    done
    git -C "$AFTER" diff --check
)
```

Continue only after the checkout block succeeds. Use fresh worktrees for each package, even when two cases use the same repository.
This checkout reproduces the original patch set. The probe, comparisons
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
runs first. Six rounds are the default, with three in each order.
Some packages use 12 rounds or combine two six-pair runs. Check each
package for the actual number of pairs. Both commands must
emit the same names and positive finite numbers. Use an unused file as the
output path. On a different machine choose an available Linux CPU or omit
`--cpu`. Each measurement file includes the observations in execution order.
`base` and `after` are separate medians. `ratio` is the median of the paired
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
