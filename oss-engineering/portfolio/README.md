# Portfolio

**State on 2026-12-25: there is no public evidence yet.** Everything in this workspace is private preparation.

| File | Use |
|---|---|
| [contribution-log.md](contribution-log.md) | What was done, its status and its proof. Update it first |
| [profile-drafts.md](profile-drafts.md) | Wording for a profile or CV, each with the condition that must be true first |

## What counts as evidence

Something counts when a stranger can open a link and check it. Strongest first (the order is our judgement):

| Evidence | What makes it strong | Link to |
|---|---|---|
| Merged change with a benchmark | The pull request names the benchmark, gives before and after numbers, and says which inputs get slower. arrow-rs asks for this ([CONTRIBUTING.md](https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md)) | The merged pull request |
| Review that caught something | A bug, a slower input or a missing test that the author then fixed | The review comment itself, not the pull request |
| Release verification | States system, CPU, toolchain, what was checked and anything odd | The vote email on [lists.apache.org](https://lists.apache.org) |
| A maintainer's acknowledgement | Public and specific to the work | The comment or email. Reread it before quoting |

Apache Arrow names reviewing pull requests and verifying releases among typical committer behaviours, sustained "typically on the order of 6 months or more" ([Arrow committers page](https://arrow.apache.org/committers/)).

**Does not count:** private research, dossiers, prototypes, open or closed pull requests presented as results, and numbers nobody else can rerun.

## How to link

- Link the exact item, never only the repository or your profile page.
- For an overview use a GitHub search: `is:pr is:merged author:<login> repo:apache/arrow-rs`, or for reviews `is:pr reviewed-by:<login> -author:<login> repo:apache/arrow-rs` ([search syntax](https://docs.github.com/en/search-github/searching-on-github/searching-issues-and-pull-requests)).
- Next to a number, give the benchmark name, the input and the machine.

## The rule for status words

Every status word used anywhere comes from [contribution-log.md](contribution-log.md), section 5. If the log says "In review", the CV says "in review". If an item is not in the log, do not claim it. When the log and another file disagree, check the public link, correct the log, then the other file.

Checked on 2026-12-25 against the workspace sources.
