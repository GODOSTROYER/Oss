# How people become committers in Arrow and DataFusion

Written 2026-12-25 (UTC). This is a plan. See the [contribution log](../portfolio/contribution-log.md) for actual upstream activity.

**Committership is by invitation.** The Project Management Committee (PMC) discusses and votes in private. Nobody can promise it, buy it with a number of pull requests, or put a date on it. This document describes what invited people had done. It does not describe a way to be invited.

**Labels.** *Verified* = in the research files or on a page read on 2026-12-25. *Inferred* = our reading. *Assumption* = a guess to be checked. File paths are relative to `oss-engineering/`. Main source: `research/raw/B-governance.md` (called "B" below).

## 1. Short version

- Arrow and DataFusion have two steps after contributor: committer, then PMC member. arrow-rs and DataFusion have no triage or reviewer role in between.
- Both projects say, in almost the same words, that they look for people who are already "doing the work and exercising the judgment expected of a committer", typically over 6 months or more.
- The two projects share people and working culture, but they are separate Apache projects with separate PMCs. An invitation from one does not carry over to the other. (Separate PMCs: verified. No carry-over: inferred.)
- Every recent example below did far more than one good change. The nearest match for this plan combined benchmarks, optimisation and 134 reviewed pull requests (PRs).
- Reviewing is the scarcest resource and has no cap. Open PRs are capped at three.
- At about 10 hours a week, the owner should expect to be a recognised contributor after a year. An invitation within the year would be a surprise. (Inferred, section 4.)

## 2. The ladder

| Step | What it means | How you get there |
|---|---|---|
| Contributor | Anyone who reviews, reports, tests, documents or writes code | Start |
| Committer | Can merge. In Arrow, rights cover all Arrow repositories | PMC invitation |
| PMC member | Votes on releases and on new committers | PMC invitation. DataFusion says "typically over the course of a year or more" |

- `apache/arrow` (the C++/Python repository) has a triage role with 8 people. `apache/arrow-rs` has no such list, and DataFusion has none (B, sections 3 and 4).
- In the DataFusion process, a private discussion comes first. Then a vote stays open for at least 7 days and needs three +1 and no -1. Source: https://datafusion.apache.org/contributor-guide/inviting.html
- DataFusion's template for that private discussion links two things: the candidate's issue and PR comments, and the candidate's commits. Comments are therefore visible evidence. (Same page; conclusion inferred.)
- Arrow's committer page links to its own process document. We did not read it.

## 3. The written criteria

### Apache Arrow

Source: https://arrow.apache.org/committers/ (read 2026-12-25)

> "While there is no set list of requirements, nor a checklist that entitles one to commit privileges, typical behaviors include:"

- "Contributions beyond pull requests, such as reviewing other pull requests, fixing bugs and documentation, triaging issues, answering community questions, improving usability, reducing technical debt, helping with CI, verifying releases, debugging in strange environments, etc."
- "These contributions to the project should be consistent in quality and sustained over time, typically on the order of 6 months or more."
- "Assistance growing the size and health of the community via constructive, respectful, and consensus driven interactions"

### Apache DataFusion

Source: https://datafusion.apache.org/contributor-guide/governance.html (read 2026-12-25)

The text is nearly the same, including "typically on the order of 6 months or more". It omits technical debt and strange environments. Its review guide adds:

> "In fact, one of the best ways to become a committer is to thoughtfully review other PRs."
> https://datafusion.apache.org/contributor-guide/pr_review.html

Both projects say that someone who feels overlooked may write to a PMC member or to the private list. That is for later, with a long record to point to.

## 4. Five recent promotions

Announcement dates and threads are verified. Tenure runs from first commit to announcement, so earlier reviews and issue work are not counted. Review totals come from GitHub searches and are approximate. The announcements are template texts and do not say why someone was chosen. "What they did" is measured.

| Person | Project, announced | Months since first commit | Commits before | Others' PRs reviewed | What they did |
|---|---|---:|---:|---:|---|
| [Richard Baah](https://lists.apache.org/thread/tj66yqr9shrrzl6qo07bm55cxdw7778s) | Arrow, 2026-10-14 | 5.6 | 85 | 134 | 39 commits with performance words in the title, many benchmark PRs |
| [Kosta Tarasov](https://lists.apache.org/thread/wtp5wqxzrll622vx8lv153xvshrnd0px) | Arrow, 2026-09-03 | 13.2 | 38 | 24 | Mostly one area: 25 of the 38 commit titles mention the Variant type |
| [Matt Butrovich](https://lists.apache.org/thread/904vl7fcgvgjzt7pjtn3h4m4t9ncov26) | Arrow, 2026-11-30 | 20.4 | 31 | not measured | 19 performance-titled; was already on the DataFusion PMC |
| [Martin Grigorov](https://lists.apache.org/thread/yd914fc4t43nsyldfrtcs5z7rdqn9vmm) | DataFusion, 2026-02-14 | 42.4 | 7 (core repository) | 232 | About 225 of the reviews fell in the last 4 to 5 months |
| [Kumar Ujjawal](https://lists.apache.org/thread/n5jr0jgms5v5dpy7yvnm3wty4t5tvg3o) | DataFusion, 2026-04-26 | 5.4 | 77 | 13 | 22 performance-titled, many fast paths for scalar functions |

Source: B, sections 3 and 4. We re-counted the arrow-rs commits for Baah (85), Tarasov (38) and Butrovich (31) in a full clone on 2026-12-25 and they match.

Other tenures in the same research, for scale:
- Neil Conway (DataFusion): 4.3 months, 132 commits. That pace is close to full time.
- Nuno Faria (DataFusion): 9.2 months, 22 commits.
- Ed Seidl (Arrow): 6.5 months, 40 commits.
- Kyle Barron (Arrow): 42.8 months, 20 commits.

### What this implies (all inferred)

1. **Fast promotions came from a very high volume.** Baah averaged about 15 commits and 24 reviews a month. One person with a job or a degree should not plan on that.
2. **The slower profile is the realistic one.** Leaving out the fastest three and Grigorov, the people measured took about 7 to 43 months with 16 to 65 commits.
3. **Reviews can outweigh code.** Grigorov had 7 core commits and 232 reviewed PRs. Reviewing has no cap, while authoring does.
4. **Depth in one area can be enough.** One example, not a rule. Tarasov worked mainly on Variant. "Sorting, selection and row-format kernels on sliced and dictionary data" could be our area, because most of our findings are there. Whether it is of similar size is an assumption.
5. **The plan's one-year volume sits below nearly every commit count in the sample.** About 40 reviews and a handful of changes would be a good start, not a finished case.
6. **The sample has survivor bias.** It only contains people who were invited. It says nothing about how many worked as hard and were not.

## 5. What is valued besides code, and how to start next week

### Limits that apply to everything below

| Rule | Source |
|---|---|
| Without write access: at most **3 open, non-draft PRs** at a time in arrow-rs, and the same in DataFusion | [arrow-rs CONTRIBUTING](https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md), [DataFusion guide](https://datafusion.apache.org/contributor-guide/index.html) |
| arrow-rs: "Be upfront about AI usage and summarise what was AI-generated". The PR template has an AI section | arrow-rs CONTRIBUTING and `.github/pull_request_template.md` |
| Arrow: "AI agents should never tag or ping maintainers" | https://arrow.apache.org/docs/dev/developers/overview.html |
| DataFusion does "not accept contributions from fully autonomous agents". Broad goals such as "get some PRs merged into production codebase" do not count as supervision | [AI policy](https://datafusion.apache.org/contributor-guide/ai-policy.html) |
| DataFusion on replies: "We expect your responses to be in your own words" | Same page |
| **Workspace rule: no automated or AI-written review is ever posted.** This is stricter than DataFusion, which allows AI-assisted reviews that the reviewer has read, trimmed and rewritten in their own words | `DECISIONS.md` D2 says every public step is taken by the human. The wording about reviews is unverified there: the owner should confirm it |
| Accounts with PRs in more than 20 repositories within a month are marked "prolific". Andrew Lamb puts them lower on his list, and another participant would close them outright. Jeffrey Vo said on 2026-12-09 that he will close PRs he takes for "100% AI spam", and Lamb agreed | [arrow-rs #11808](https://github.com/apache/arrow-rs/issues/11808), read through a summarising tool |

AI help is fine for private preparation in arrow-rs: understanding code, running benchmarks, checking a suspicion. The owner reads the diff, forms the opinion and writes the comment.

If the owner is not a student and wants GSoC, settle eligibility before any "Next week" step below (`roadmap/twelve-month-plan.md`, section 2).

### 5.1 Reviewing others' PRs

**Why it counts.** DataFusion: "Review bandwidth is currently our most limited resource". On 2026-12-24 there were 240 open PRs in arrow-rs and 597 in DataFusion (B).

**What a good review looks like.** On [arrow-rs #11872](https://github.com/apache/arrow-rs/pull/11872), a commenter checked a new filter kernel, reported that contiguous selections were slower than on main, and suggested another way to walk the offsets. The author adopted that approach. (Read through a summarising tool.)

**Next week**
1. Open the [arrow-rs performance PRs without a formal review, oldest first](https://github.com/apache/arrow-rs/pulls?q=is%3Apr+is%3Aopen+draft%3Afalse+review%3Anone+label%3Aperformance+sort%3Acreated-asc). It listed 9 on 2026-12-25. Some already have comments, so read the thread first.
2. Pick one in a crate you have built. Read the whole diff.
3. Write down what you checked and what you did not. DataFusion's guide calls this "Narrate What You Verified When Approving", and it works anywhere.
4. Post one comment that asks for one specific thing, or states one checked fact. A partial review is welcome in DataFusion's guide ("I reviewed the tests and they look good").

### 5.2 Benchmarks on others' PRs

**Why it counts.** arrow-rs asks performance authors to name the inputs that get slower, to cover both predictable and random data, and to show which part of the change produces the gain. Changes to `arrow-bit-utils` need results on both x86-64 and aarch64. Authors often have only one machine. (Rules verified, last sentence inferred.)

**Next week**
- Good candidate: [arrow-rs #12770](https://github.com/apache/arrow-rs/pull/12770), which speeds up BYTE_STREAM_SPLIT encoding. On 2026-12-25 it had no formal review, and the author's numbers came from one Apple M5 Pro. Its microbenchmark table had no int32 or int64 rows, although the end-to-end table did. An x86-64 run would add something new (inferred). Re-check the thread first. (Read through a summarising tool.)
- Method: a quiet machine, the author's own benchmark command, `main` and the PR branch, at least three alternating runs (our choice, not a project rule). Report CPU, operating system, Rust version, command, and the full table including rows that did not improve.
- The arrow-rs benchmark bot is triggered by a `run benchmark <bench>` comment. We could not find out who may trigger it. Ask in Discord, or leave it to committers.

### 5.3 Verifying release candidates

**Why it counts.** "Verifying releases" is in both lists of criteria. Votes from non-PMC members do not bind, but DataFusion's vote email says all community members "are encouraged to test the release and vote with '(non-binding)'". Three recent committers (Baah, Butrovich, Tarasov) posted non-binding votes with their platform on arrow-rs 60.3.0 ([thread](https://lists.apache.org/thread/ytpzk29gdkk41z690snor1fptrl8gg6b)).

**Next week**
1. Subscribe to the lists by email: `dev-subscribe@arrow.apache.org` and `dev-subscribe@datafusion.apache.org`.
2. The [60.3.0 release](https://github.com/apache/arrow-rs/issues/12244) was published on December 26. The [61.0.0 tracker](https://github.com/apache/arrow-rs/issues/10527) was open on December 27 with a January 2027 target.
3. The [DataFusion 56.1.0 RC1 vote](https://lists.apache.org/thread/nnnm7ft97tk5jd0fn7bws0skkmq754h2) opened 2026-12-24 08:04 UTC and runs at least 72 hours. If it is still open, it is a real chance to practise.
4. Read the script first, then run it in a throw-away container or virtual machine. It imports signing keys, installs a Rust toolchain in a temporary folder and runs the full test suite.
   - arrow-rs: `./dev/release/verify-release-candidate.sh <version>`
   - DataFusion: `./dev/release/verify-release-candidate.sh <version> <rc>`
5. Reply to the vote email in your own words with `+1 (non-binding)`, the platform, the Rust version, what you ran, and anything odd. If something fails, say so and give the output.

**Limit your effort.** arrow-rs held 10 release votes between 2026-10-11 and 2026-12-22, because patch releases for older versions are voted separately (Arrow dev list archive). Verify the current release line once a month and skip most patch lines.

### 5.4 Issue triage

**Why it counts.** "Triaging issues" is in both lists. arrow-rs had 175 open issues with no assignee and no comments on 2026-12-25 ([search](https://github.com/apache/arrow-rs/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+comments%3A0+sort%3Acreated-desc)).

**Next week**
1. Pick one bug from that list that has a reproducer. Run it on current `main`.
2. Comment only if you add something: it reproduces at commit X, it no longer reproduces since Y, a smaller reproducer, or a link to a duplicate.
3. Do not write `take` unless you will do the work now. `take` assigns the issue to you.

Without write access you cannot label issues or close other people's. A comment is the whole tool.

### 5.5 Helping with CI

**Why it counts.** "Helping with CI" is in both lists, and few newcomers do it (second half inferred).

**Next week**
- Good candidate: [arrow-rs #12875](https://github.com/apache/arrow-rs/issues/12875), a flaky integration test, opened by Jeffrey Vo on 2026-12-23. The Flight client gets "Connection refused" on a localhost port. He suggests retries. On 2026-12-25 it had no assignee, comment or linked PR.
- Read the failing job log and the server start-up code. Work out whether the client connects before the server listens. If you are sure, say so on the issue and ask if a small fix is welcome. Check the assignee again first.
- Before your own first PR, turn on CI in your fork. arrow-rs runs PR tests there.

### 5.6 Answering questions and improving documentation

**Next week:** join the Arrow Rust Discord (link in the arrow-rs README) and read for a week. Note one question that comes up twice. Answer it only if you have checked the answer in the code. Record technical points in a GitHub issue, since the README asks for designs to be written there.

## 6. What reduces trust

- Several PRs opened in a short time. DataFusion may treat these as spam and close them if they show "a lack of understanding or author engagement", especially from a first-time contributor (AI policy).
- Working on something already claimed. arrow-rs's `AGENTS.md` tells AI agents to stop if the issue is assigned to someone else, or if the reporter plans to contribute independently. `CONTRIBUTING.md` is looser for people. Follow the stricter rule.
- A benchmark that shows only the winning case.
- Replies that describe the diff but do not answer the question. DataFusion's AI policy cites a real arrow-rs review thread as the example to avoid.
- Asking maintainers when you will become a committer. (Inferred.)

## 7. Second community: Apache Calcite

| | Arrow / DataFusion | Calcite |
|---|---|---|
| Written criteria | A list of behaviours, about 6 months or more | "After you have made several useful contributions we may invite you to become a committer" ([source](https://calcite.apache.org/develop/)). No time given |
| Roles before committer | None in arrow-rs or DataFusion | None. Jira contributor status only lets you assign issues to yourself |
| Recent tenure | 4.3 to 43 months | 2.7 to 60 months (B, section 2. The longest case described there is about 18 months; the 60 is unverified) |
| What announcements praise | Little; template text | Named work: join ordering, decorrelation, plan optimisation |
| How work starts | GitHub issue, often optional | Jira issue first, then discussion, then code |
| Working language | Rust | Java |
| Scarce resource | Reviewers | Reviewers and release managers |

- Example: Silun Dong became a committer on 2025-12-16, 9.3 months after a first commit, with 11 or more commits. The announcement names "a new hypergraph join order algorithm and a new implementation of the decorrelation algorithm" ([thread](https://lists.apache.org/thread/xobhx5rs0p4bv3qofhky639kp6jh2jfs)).
- **What it means (inferred).** A few deep planner changes carry more weight here than in arrow-rs, so Calcite suits a part-time second track. The project is smaller and few people know the planner well enough to review it.
- **Our opening.** CALCITE-7903 is reproduced and two prototype fixes exist. Nobody has claimed it. No maintainer has commented on the issue either, and it needs two settings that are off by default. Do not open a planner PR before 1.43.0 is out. See `research/dossiers/calcite-7903.verify.md`.
- **Tone matters.** In September 2026 a contributor who filed several performance issues and PRs quickly was publicly criticised, including for relying on "one extremely narrow benchmark" ([thread](https://lists.apache.org/thread/n13jtvdqggpb9wss0nzvs8fwnxqtg5do)). Write one short paragraph, then wait.
- **Easy first help.** Zhen Chen expects to prepare the 1.43.0 release on the weekend of 2026-12-26. No vote was open on 2026-12-25. Mihai Budiu asked that enough people be available to validate it ([thread](https://lists.apache.org/thread/gx9y7tf0bn0jo8ojg7trcx5j6f7qxp18)).

## 8. Weaker routes to maintainer status

These projects can still be worth a single contribution. They are weaker as a place to earn a formal role. Source for all four: B, sections 8 to 11.

**Ray.** There is a written path: at least six months of activity, good code and reviews, and a nomination by a member of the Technical Steering Committee, then more than 67% of that committee. In the last 12 months, 64% of commits carried an Anyscale address. Two of the recent committers are Google engineers. We found no verified case of an unaffiliated volunteer being added. An outsider also needs a committer to add the `go` label before the full test suite runs.

**Hugging Face (tokenizers, datasets).** No ladder is documented, and in practice maintainers appear to be Hugging Face staff (inferred). The `datasets` guide says "we prefer to implement most code changes ourselves". Its agent guide also discourages "verified, works" reports on others' PRs, so the review-first approach does not transfer. Outside performance work does get merged in `tokenizers`, so a credited change is possible, but not a role.

**Karpenter.** The criteria for reviewer are numeric and clear: at least six months as an active member, at least five primary reviews, at least ten substantial PRs reviewed or merged, and a sponsor who is an approver. The three recent promotions we looked at all show Amazon addresses. The approver level ideally wants approval rights in a cloud-provider implementation, which is hard for an independent person (inferred). Its guide also asks for a bias towards coding over reviewing, the reverse of DataFusion.

**Pinot.** We found no written criteria in the pages we read. There is a triage role, refreshed from recent commit history, that has led to commit rights. Recent promotions took 17 to 37 months. Many contributors seem to come from companies that run Pinot (inferred). It is possible, but slow and hard to steer.

## 9. Checklist for the first two weeks

- [ ] Read the arrow-rs `CONTRIBUTING.md` and `AGENTS.md`, and the DataFusion AI policy, in full.
- [ ] Subscribe to both dev lists.
- [ ] Settle the GSoC eligibility question before building a public record (see `roadmap/twelve-month-plan.md`, section 2).
- [ ] Post one review with evidence on an arrow-rs performance PR.
- [ ] Verify one release candidate and reply with a non-binding vote.
- [ ] Confirm or narrow one existing bug report.
- [ ] Start a private log: date, link, what you checked, what the reply was.

## 10. What we could not find out

- Why any given person was invited. PMC discussions are private.
- How many active contributors are never invited.
- Whether Arrow will adopt a "vouch" list or automatic closing of PRs. Both were proposed in December 2026 for `apache/arrow`. On 2026-12-11 Rok Mihevc suggested trying each for two weeks, "vouch" first, if no agreement was reached. We found no decision. Watch the [dev list thread](https://lists.apache.org/thread/94ypp500kqkqmn5dv85mptdxkfy20xx8).
- Who may trigger the arrow-rs benchmark bot. Ask in Discord.

Checked on 2026-12-25 against the workspace sources.
