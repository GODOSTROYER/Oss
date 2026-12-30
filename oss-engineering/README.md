# oss-engineering

**[All 24 contributions](review-queue/HANDOFF.md)** · **20** ready for owner review, **4** ready as feedback on existing PRs.

[Selected patches and revisions](review-queue/SELECTED.md) · [Combined Arrow tests](review-queue/ARROW.md)

Research and preparation for open-source performance contributions. Start with
[the current status](STATUS.md) and the [Arrow review package](pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md).

GitHub reported this repository as public on 2026-12-27. Historical references to a
private workspace describe the original plan. Keep personal information and credentials
out of this tree. Only the selected diffs and reviewed submission text belong upstream.

| Path | Contents |
|---|---|
| `STATUS.md` | Current objective, selected issue, verified findings, blockers, exact resume instructions |
| `DECISIONS.md` | Dated engineering and process decisions with their reasons |
| `research/` | Repository inventory, ranked opportunities, community analysis, contribution policies, competing work |
| `research/raw/` | Unedited per-agent research reports (evidence trail; may contain errors the orchestrator later corrected) |
| `gsoc/` | GSoC 2027 facts, organization history, preparation roadmap, project ideas |
| `repositories/` | Pinned upstream commits and how to re-create the clones (clones themselves live outside this repo) |
| `investigations/` | Root-cause reports and reproduction scripts per contribution |
| `benchmarks/` | Benchmark scripts, environment description, raw results for baseline and candidate |
| `implementation/` | Plain Git diffs against pinned upstream commits and application instructions |
| `reviews/` | Adversarial review reports, verification records and resolutions |
| `pull-requests/` | Draft PR descriptions and commit messages (not submitted unless stated) |
| `learning/` | Technical briefings and maintainer Q&A preparation |
| `portfolio/` | Evidence-based contribution record and profile drafts |
| `roadmap/` | Sustained-engagement and committer-path plan |

## Ground rules used here

- Every claim is labelled **verified** (fetched or measured in a session, with source), **inferred**, or **unverified**.
- Benchmarks keep their raw data and exact commands; nothing is reported that was not actually run.
- Status vocabulary for contributions, used everywhere in this workspace (definitions in `portfolio/contribution-log.md`):
  Research only → Reproduced → Root cause identified → Prototype ready → Tests passing → Benchmarks complete →
  Ready for owner review → Awaiting owner approval → Submitted → In review → Changes requested → Merged (or Closed).
- No public action (comment, issue, PR, push to a fork or upstream) happens without explicit approval from the repository owner of this workspace.
- AI assistance is disclosed wherever a project requires it; it is never concealed.
