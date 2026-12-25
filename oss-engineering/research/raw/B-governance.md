# B. Governance and contributor progression

Research date: 2026-12-24 (UTC). Read-only research: nothing was posted, opened, pushed or voted on.

Labels:

- **VERIFIED**: fetched or measured this session, source given.
- **VERIFIED (via summarizer)**: the GitHub page was read through a fetch tool that summarises pages with a model. Quotes and counts are probably right, but re-read the page before quoting it publicly.
- **INFERRED**: my reading of verified facts.
- **UNVERIFIED**: not confirmed.

How tenure was measured:

- Tenure is the time from the first commit on the default branch to the date of the public announcement.
- Commits were matched by author name in bare git clones, so aliases can be missed.
- Issue, review and mailing-list activity before the first commit is not counted, so real involvement is often longer.
- "Perf-titled" is a keyword match on commit titles, not a judgement of the work.
- "Others' PRs reviewed" comes from GitHub `reviewed-by:` search totals.

## 1. Conclusions

1. **DataFusion plus arrow-rs is the best fit.** (INFERRED) Performance work is recognised there, promotions are frequent, and the maintainers publish what they want.
   - Three performance-heavy contributors became committers in 4.3 to 5.6 months, each with 77 to 132 commits first.
   - Most others in the sample took 7 to 13 months with 16 to 50 commits. Some took two years or more.
2. **Review is the scarce resource, and it has no cap.** Both projects limit people without write access to 3 open non-draft PRs. DataFusion's guide says "one of the best ways to become a committer is to thoughtfully review other PRs."
   - The strongest evidence is Martin Grigorov: 7 core commits and 232 reviewed PRs before his invitation.
3. **Neither arrow-rs nor DataFusion has a triage or reviewer role before committer.** Airflow and Pinot do. Airflow's list is full (10 of 10). Pinot refreshes its list from commit history.
4. **Calcite is a credible second community.** Its announcements praise the exact kind of work in scope (decorrelation, join ordering, plan optimisation), and it is short of reviewers and release managers.
5. **Ray has had a written path since January 2026**, but it needs a nomination from a steering committee member. I found Google engineers among the new committers. I found no verified case of an unaffiliated volunteer.
6. **Hugging Face tokenizers and datasets have no ladder.** Treat them as places for a few credited contributions.
7. **Do not promise committership before or during GSoC 2027.** (INFERRED) A realistic goal is to be a name that several maintainers recognise for measured work and careful reviews.

## 2. Comparison

| Ecosystem | Written criteria | Role before committer | Tenure seen in recent examples | Outlook for an unaffiliated engineer |
|---|---|---|---|---|
| DataFusion | Yes, about 6 months or more | None | 4.3 to 42 months | Good |
| arrow-rs | Yes, about 6 months or more | None in arrow-rs; triage role in `apache/arrow` | 5.6 to 43 months | Good |
| Calcite | Thin, no time threshold | None | 2.7 to 60 months | Good, smaller community |
| Airflow | Most detailed, at least 3 months | Issue Triage Team, currently full | 6.4 to 22 months; one under 1 month | Good on process, weaker fit to database performance |
| Ray | Yes, at least 6 months plus TSC nomination | None documented | 15 to 47 months | Limited |
| HF tokenizers / datasets | None | None | No example found | Contributions only |
| karpenter | Yes, numeric | Reviewer | 8 to 27 months to reviewer | Limited; recent promotions are Amazon-linked |
| Pinot | None found | Collaborator (triage) | 17 to 37 months | Possible but slow |

---

## 3. DataFusion

### Ladder

Contributor -> committer -> PMC member. `.asf.yaml` has no `collaborators` list, so there is no triage role. (VERIFIED: https://github.com/apache/datafusion/blob/main/.asf.yaml) Anyone can review, and `take` / `untake` comments self-assign issues.

Size: 63 committers and 24 PMC members (December 2026 board report, https://lists.apache.org/thread/f15qt3k2ks6rlymwlvj6ftld6tx1p07s).

### Written criteria (VERIFIED)

Source: https://datafusion.apache.org/contributor-guide/governance.html

> "the PMC looks for contributors who are already doing the work and exercising the judgment expected of a committer. After all, any contributor can do all of the things a committer does except for merge a PR. While there is no set list of requirements, nor a checklist that entitles one to commit privileges, typical behaviors include:"

- "Contributions beyond pull requests, such as reviewing other pull requests, fixing bugs and documentation, triaging issues, answering community questions, improving usability, helping with CI, verifying releases, etc."
- "Contributions that are consistent in quality and sustained over time, typically on the order of 6 months or more."
- "Assistance growing the size and health of the community via constructive, respectful, and consensus driven interactions".

Someone who feels overlooked may write to a PMC member or the private list. PMC membership follows sustained work, "typically over the course of a year or more".

Process: discussion on the private list, then a vote open at least 7 days needing three +1 and no -1, then the public announcement. Source: https://datafusion.apache.org/contributor-guide/inviting.html

The announcement is a template, so it rarely says why a person was chosen. The "what they did" column below is measured from git and GitHub, not quoted from the PMC.

### Recent committers (VERIFIED dates; tenure measured)

| Person | Announced | First commit | Months | Commits before | What they did | Thread |
|---|---|---|---|---|---|---|
| Neil Conway | 2026-06-14 | 2026-02-04 | 4.3 | 132 | 82 perf-titled; 60 others' PRs reviewed | [link](https://lists.apache.org/thread/v7mo4glc9bf42jy8n8ktmlg7yydk3qzw) |
| Kumar Ujjawal | 2026-04-26 | 2025-11-14 | 5.4 | 77 | 22 perf-titled, many scalar fast paths; 13 reviewed | [link](https://lists.apache.org/thread/n5jr0jgms5v5dpy7yvnm3wty4t5tvg3o) |
| Martin Grigorov | 2026-02-14 | 2022-08-04 | 42.4 | 7 (core) | **232 PRs reviewed**, about 225 of them in the last 4 to 5 months | [link](https://lists.apache.org/thread/yd914fc4t43nsyldfrtcs5z7rdqn9vmm) |
| Nuno Faria | 2026-01-22 | 2025-04-16 | 9.2 | 22 | 3 perf-titled | [link](https://lists.apache.org/thread/vrmygb2zd6mnw54fslqs8vwr0krh7465) |
| Luca Cappelletti | 2026-09-07 | 2024-08-14 (sqlparser) | 24.8 | 65 | sqlparser; the board report cites "fuzz testing and many reviews" | [link](https://lists.apache.org/thread/0olm55r8f5to0ldhrv5qpt0z8bjh4ps5) |

Others measured the same way (announcement dates seen on dev@, thread links not kept):

- Gabriel Musat: 2025-10-27, 9.3 months, 16 commits.
- Raz Luvaton: 2025-10-01, 10.3 months, 17 commits plus 25 in arrow-rs.
- Qi Zhu: 2025-08-05, 7.6 months, 49 commits.
- Adam Gutglick: 2026-07-16, 29.5 months, 44 commits.
- Bhargava Vadlamani: 2026-04-26, 8.4 months, 38 Comet commits.
- Manu Zhang: 2026-08-20, 10.4 months, 37 Comet commits, 18 of them docs, tests or chores.

Notes:

- In Grigorov's thread, Vadlamani wrote: "Thank you for all the code reviews in comet".
- Conway was first announced as a PMC member by mistake and this was corrected the same day.
- Conway's pace was 18 to 34 commits a month from February to June 2026. That is close to full-time output and should not be the planning baseline. (Count VERIFIED, judgement INFERRED)
- Four people moved from committer to PMC in about 9 to 12 months: Yongting You, Marko Milenković, Adrian Garcia Badaracco, Qi Zhu.

### Review capacity (VERIFIED)

- Contributor guide: "With coding agents, the number of open PRs now far exceeds our review capacity. To help reviewers focus on fewer PRs, users without write access are limited to **3 open, non-draft PRs** at a time." https://datafusion.apache.org/contributor-guide/index.html (added by https://github.com/apache/datafusion/pull/25973)
- 597 open PRs on 2026-12-24, against 17,468 closed. 241 were open, not draft and not yet approved.
- Board report: "We spent significant effort this quarter figuring out how to deal with a large increase in contributions, almost certainly due to the rise of AI coding tools."
- Andrew Lamb (PMC chair), 2026-12-01: "Code is now (effectively) free to write, but reviewer capacity from people who understand the system remains scarce. I plan to focus most of my attention on helping develop the humans who use DataFusion, want to understand it better, and drive it forward." https://andrew.nerdnetworks.org/blog/2026/12/01/reviewing-the-ai-pr-deluge-late-2026/
- Roadmap, on finding a "supervising maintainer" before large work: "otherwise, your PRs may remain unreviewed for a very long time." https://datafusion.apache.org/contributor-guide/roadmap.html
- The "Prolific Author" label marks accounts active in more than 20 repositories in 30 days. Lamb expects to review those PRs later. Authors with 10 or more merged DataFusion PRs are exempt. (VERIFIED via summarizer: https://github.com/apache/datafusion/issues/23839) Spreading small PRs over many repositories therefore has a direct cost.

### How newcomers can help most

1. **Review.** "Review bandwidth is currently our most limited resource, and reviews from the broader community are both welcomed and encouraged... you do not need to be a committer to leave valuable review feedback. In fact, one of the best ways to become a committer is to thoughtfully review other PRs." https://datafusion.apache.org/contributor-guide/pr_review.html
   - The guide asks reviewers to say what they checked ("Narrate What You Verified When Approving") and back claims with evidence.
   - For performance PRs it asks reviewers to rerun benchmarks, remove the change to see whether the gain disappears, and look for inputs that get slower. This suits the engineer's skills well. (Fit INFERRED)
   - kosiew reviews the oldest PRs so that none go without feedback, and Lamb has called those reviews "super helpful". (VERIFIED via summarizer: issues #21038 and #23839)
2. **Work on what reviewers already want.** The `vNN-EPIC` label shows "what is more likely to get reviewed". The 2027 Q1 roadmap discussion is https://github.com/apache/datafusion/issues/28297. Jay Zhan listed memory topics there: spilling hash join #24768, memory-limited execution #26711, and blocked memory in hash aggregation #24704. (VERIFIED via summarizer) I did not check whether these are assigned or have open PRs. Check that before planning any of them.
3. **Write good reports.** The AI policy prefers "a high-quality issue with a clear problem statement and a minimal, reproducible example" to a generated PR.
4. **Verify releases.** See section 5.

### Rules that affect trust (VERIFIED)

- "We do not accept contributions from fully autonomous agents."
- "One high-quality PR that you work with maintainers to merge is far more valuable to you and the project than ten PRs you have your agent generate and submit for you." https://github.com/apache/datafusion/blob/main/docs/source/contributor-guide/ai-policy.md
- Performance gains must show in "a real-world scenario" and exceed benchmark noise. A new benchmark goes in its own PR first.
- PRs over 500 lines are discouraged.
- If a PR already exists for an issue, review it before opening another.

---

## 4. Apache Arrow and arrow-rs

### Ladder and criteria (VERIFIED)

Contributor -> committer -> PMC member. Source: https://arrow.apache.org/committers/

- The criteria nearly match DataFusion's, including "typically on the order of 6 months or more". They also name reducing technical debt, helping with CI, verifying releases and "debugging in strange environments".
- Commit rights cover every Arrow repository.
- The main `apache/arrow` repository has a triage role through `collaborators`, now with 8 people. arrow-rs has no such list.

### Recent committers (VERIFIED dates; tenure measured in arrow-rs)

| Person | Announced | First commit | Months | Commits before | What they did | Thread |
|---|---|---|---|---|---|---|
| Richard Baah | 2026-10-14 | 2026-04-27 | 5.6 | 85 | 39 perf-titled, many benchmark PRs; **134 others' PRs reviewed** | [link](https://lists.apache.org/thread/tj66yqr9shrrzl6qo07bm55cxdw7778s) |
| Kosta Tarasov | 2026-09-03 | 2025-07-29 | 13.2 | 38 | Variant work; 24 reviewed | [link](https://lists.apache.org/thread/wtp5wqxzrll622vx8lv153xvshrnd0px) |
| Matt Butrovich | 2026-11-30 | 2025-03-19 | 20.4 | 31 | 19 perf-titled; already on the DataFusion PMC | [link](https://lists.apache.org/thread/904vl7fcgvgjzt7pjtn3h4m4t9ncov26) |
| Ed Seidl | 2025-01-29 | 2024-07-16 | 6.5 | 40 | 4 perf-titled | [link](https://lists.apache.org/thread/lghfyov979905tsoh3wost4ltzw667so) |

- Baah is the closest model: benchmarks, optimisation and heavy reviewing. Ed Seidl replied to his announcement: "thanks for all the help so far".
- Two slower cases: Matthijs Brobbel (2025-03-21, 27.9 months, 25 commits) and Kyle Barron (2025-10-06, 42.8 months, 20 commits).
- Jeffrey Vo joined the PMC on 2026-08-03. He had reviewed 313 others' arrow-rs PRs in the previous 12 months and now manages releases.

### Review capacity (VERIFIED unless noted)

- 240 open PRs on 2026-12-24. Same cap of 3 open non-draft PRs (`max_open_pull_requests: 3`). https://github.com/apache/arrow-rs/blob/main/.asf.yaml
- Issue "[DISCUSSION] Overwhelming number of PRs", https://github.com/apache/arrow-rs/issues/11808 (via summarizer):
  - Lamb, 2026-10-22: "I am trying to figure out how to deal with the overwhelming number of PRs".
  - Baah, 2026-10-24: open PRs rose from about 70 to 80 to 201 since early September. He favours regular contributors.
  - Ed Seidl: small overflow fixes found by fuzzers are easy to clear but push higher-impact PRs back.
  - Vo, 2026-12-09: he will actively close drive-by AI PRs.
  - Lamb, 2026-12-15: he wants to steer contributors to "stuff that reviewers value".
- Arrow dev@ backlog thread, December 2026, about `apache/arrow`: 216 of 492 open PRs came from new contributors. Rok Mihevc: "This 'first review pass time' is where our bottleneck currently is." https://lists.apache.org/thread/94ypp500kqkqmn5dv85mptdxkfy20xx8
  - Automatic closing and a `vouch` allowlist were both proposed for trial. The outcome is UNVERIFIED. If vouching spreads to all Arrow repositories, being known before opening a PR will matter more. (INFERRED)

### How newcomers can help most

- arrow-rs CONTRIBUTING describes a "healthy tradition of community members helping review each other's PRs". https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md
- Performance PRs need evidence: "A benchmark that improves is not enough on its own. State which part of the change produces the gain, for example by removing it and rerunning".
  - Authors must also name inputs that get slower.
  - `arrow-bit-utils` changes need x86-64 and aarch64 results.
  - Independent aarch64 or x86-64 measurements on someone else's PR are therefore useful review work. (INFERRED)

---

## 5. Voting on release candidates

### Mechanics (VERIFIED)

1. The release manager posts `[VOTE]` on the dev list. The vote stays open at least 72 hours.
2. It needs at least three binding +1 votes. Only PMC votes bind.
3. DataFusion's vote email says: "Only votes from PMC members are binding, but all members of the community are encouraged to test the release and vote with '(non-binding)'."
4. Verification is one script: `./dev/release/verify-release-candidate.sh <version> <rc>`. It checks the GPG signature and checksums, then builds and tests. https://github.com/apache/datafusion/blob/main/dev/release/README.md
5. arrow-rs is moving to the Apache Trusted Releases platform. 60.3.0 is its first vote there, and its script downloads from releases.apache.org.

Read the script before running it. The arrow-rs version imports the project KEYS file into the local GPG keyring, downloads and runs the rustup installer inside a temporary directory, clones two test-data repositories and runs the full test suite. A disposable VM or container is sensible. (Contents VERIFIED; advice INFERRED. I did not run either script.)

### Votes open at research time (VERIFIED on the list)

| Release | Opened (UTC) | State when read | Thread |
|---|---|---|---|
| arrow-rs 60.3.0 | 2026-12-22 16:37 | 72 hours end about 2026-12-25 16:37; four binding +1 already | [link](https://lists.apache.org/thread/ytpzk29gdkk41z690snor1fptrl8gg6b) |
| DataFusion 56.1.0 RC1 | 2026-12-24 08:04 | Open at least 72 hours; release manager +1 and one non-binding +1 | [link](https://lists.apache.org/thread/nnnm7ft97tk5jd0fn7bws0skkmq754h2) |

Both may have closed by the time this is read.

### What a useful vote looks like

- State OS, CPU architecture and toolchain, what was checked, and anything odd. Mark it `+1 (non-binding)`.
- Newcomer precedent: Hongye Wan, a university student, introduced himself on 2026-11-12 (https://lists.apache.org/thread/rtzch3co1nfs5nlkgpmd0px3n7pgmxho). He then cast detailed non-binding votes on arrow-rs 59.3.3 RC1 and 60.2.0 RC1.
- Depth counts. On 59.3.3, Xuanwo reported a test that fails on a newer Rust version, and Vo judged it non-blocking.
- An Airflow example: David Blain's non-binding -1 on 3.4.1rc2 exposed a constraints problem. Jarek Potiuk replied "Both remarks were spot on".
- For this engineer, a before/after benchmark of the candidate against the previous release would add something the script does not cover. (INFERRED)
- Limits: a vote gives visibility and practice, but it does not replace reviews or code. "Verifying releases" is one item in both projects' criteria. (INFERRED)

---

## 6. Apache Calcite

**Ladder:** contributor -> committer -> PMC member. No triage or reviewer role. A JIRA contributor role lets people assign issues to themselves.

**Written criteria (VERIFIED, thin):** "After you have made several useful contributions we may invite you to become a committer". https://calcite.apache.org/develop/ There is no time threshold.

**Valued non-code work (VERIFIED):** "We value all contributions that help to build a vibrant community, not just code. You can contribute by testing the code, helping verify a release, writing documentation, improving the web site, or just by answering questions on the list."

### Recent committers: announcements here describe the work (VERIFIED)

| Person | Announced | Measured tenure | Announcement text | Thread |
|---|---|---|---|---|
| Silun Dong | 2025-12-16 | 9.3 months, 11+ commits | "a new hypergraph join order algorithm and a new implementation of the decorrelation algorithm" | [link](https://lists.apache.org/thread/xobhx5rs0p4bv3qofhky639kp6jh2jfs) |
| Weihua Zhang | 2026-02-06 | 3.7 months, 11 commits in git; the announcement says "past year or so" | "lots of emphasis on the query decorrelation components" | [link](https://lists.apache.org/thread/hy3l99f37s8dbrb8tv99z2rm4xg1nccy) |
| Zhen Chen | 2025-05-19 | 2.7 months, 31 commits | "with emphasis on plan optimizations" | [link](https://lists.apache.org/thread/7g856hw9qxtcbcx2h33whzdxmo6o22bl) |
| Xiaojun Wu | 2026-10-17 | About 14.5 months from 2025-08-02; about 17.7 if the earlier `wuxiaojun` commits are his (INFERRED) | "many improvements and bug fixes in the past year" | [link](https://lists.apache.org/thread/r5b31px21cp77vtrkhgf1qyfvhcl9q5b) |

Zhen Chen joined the PMC on 2026-03-12, described as a "consistent and helpful figure".

### State of the project (VERIFIED)

- 612 commits by 83 authors in 2026 up to late November. "there is currently no release manager volunteer for 1.43, which has been ready to release for a while". https://lists.apache.org/thread/751wcn1r7g6qy9n1k126l8xrcht75gc9 The 1.43 vote, when it comes, is a chance to verify a release.
- Ruben (rubenada) on dev@: "Reviewer scarcity is a recurrent topic". Mihai Budiu proposed adding a paragraph on it to the docs.
- Julian Hyde criticised bot-authored work on 2026-09-22, including a performance change justified by "one extremely narrow benchmark". https://lists.apache.org/thread/n13jtvdqggpb9wss0nzvs8fwnxqtg5do Performance claims need broad evidence here.

**Realistic for an outsider:** yes. The bar is a small number of deep planner changes, JIRA first, discussed on dev@.

---

## 7. Apache Airflow

**Ladder:** contributor -> Issue Triage Team (optional) -> committer -> PMC member. A non-committer Translation Owner role also exists.

### Written criteria (VERIFIED)

Source: https://github.com/apache/airflow/blob/main/COMMITTERS.rst

- "Consistent contribution over at least three months".
- Visibility on the dev list, Slack or GitHub, "including casting non-binding votes and testing release candidates".
- Helping others, including code review.
- It is possible to become a committer "without ever having to change a single line of code", but exceptions to the coding requirements "are rare".
- For the PMC: at least 3 months as committer and "Consistent voting on release candidates for at least past 3 releases lifecycles".

### Triage role (VERIFIED)

"Being an active and helpful member of the 'Issue Triage Team' is actually one of the paths towards becoming a committer." https://github.com/apache/airflow/blob/main/ISSUE_TRIAGE_PROCESS.rst

- Members can assign, edit and close, but not merge.
- ASF limits the list to 10, and all 10 places are filled.
- The path has worked: Rahul Vats was on the list in June 2024 and January 2025 (`.asf.yaml` history), then became a committer on 2025-03-31.

### Recent examples (VERIFIED)

- **Aaron Chen**, 2026-12-01: "actively involved in reviewing PRs, testing release candidates and sharing his work at the Airflow Town Hall". 22.4 months, 113 commits, 133 others' PRs reviewed. https://lists.apache.org/thread/cymcyod54v3mhsy44mx58p0r75kvq8x6
- **Rahul Vats**, 2025-03-31: "tremendous impact on Airflow 3, primarily around testing". Only 9 commits, all in under a month, so this was recognition for non-code work. https://lists.apache.org/thread/tsn20rqfj1j3m13kvc094vs6tqg3oymc
- **Jason Liu**, PMC 2026-11-13: SDK work plus "many reviews, issue triage and dev@ discussions". https://lists.apache.org/thread/8n7xlg0hmlmbb7owkq9hom6j151sp8zv
- Also measured: Henry Chen (2026-07-01, 7.8 months, 111 commits) and Guan Ming Chiu (2025-10-15, 6.4 months, 139 commits).

**Load:** the cap is 5 open PRs. In May 2026 Potiuk counted 154 PRs ready for review, over half with no maintainer comment.

**Realistic for an outsider:** yes, with the clearest rules of the seven. The trade-off is fit: less database-engine and memory work than DataFusion or arrow-rs. (INFERRED)

---

## 8. Ray

**Ladder:** contributor -> committer -> Technical Steering Committee (TSC). No triage or reviewer role is documented.

### Written criteria (VERIFIED)

Source: "Becoming a committer", https://docs.ray.io/en/latest/ray-contribute/getting-involved.html

- "Must be active in the project for at least six months"
- "Must be nominated by at least one TSC (Technical Steering Committee) member"
- "High-quality code contributions", "Thorough code reviews", "Active participation in community discussions", and technical expertise in one or more areas.

Governance: https://docs.ray.io/en/latest/ray-governance/index.html (charter added 2026-01-14 in PR #60068). New committers need more than 67% of the TSC. The TSC is Edward Oakes, Ion Stoica, Philipp Moritz, Richard Liaw, Robert Nishihara and Stephanie Wang. The page lists no affiliations; my reading is that it is mostly Anyscale-linked. (INFERRED)

### Who actually gets in

| Person | Added | Measured tenure | Affiliation evidence |
|---|---|---|---|
| Ryan O'Leary | 2026-04-14 ([#62617](https://github.com/ray-project/ray/pull/62617)) | 21.8 months, 51 commits | Google (`@google.com` commits; SIG charter) |
| Andrew Sy Kim | 2026-04-14 (#62617) | 26.2 months, 26 commits | Google (`@google.com` commits) |
| You-Cheng Lin | 2026-09-15 ([#66163](https://github.com/ray-project/ray/pull/66163)) | 15.5 months, 107 commits | Personal address; affiliation UNVERIFIED |
| Rueian Huang | 2026-09-15 (#66163) | 46.6 months, 126 commits | Some trailers use `@anyscale.com` |
| Chi-Sheng Liu | 2026-12-15 ([#69083](https://github.com/ray-project/ray/pull/69083)), "for work on the dashboard, runtime env and token authentication" | 32.1 months, 149 commits | Personal domain; affiliation UNVERIFIED |

Dates are those of the committer-list PRs. Tenure is measured in the main Ray repository only.

### Frank assessment

- There is a path for people outside Anyscale: two Google engineers were added in April 2026. Both worked on Kubernetes and TPU integration, so they came with a partner company's interest behind them. (Affiliation VERIFIED, motive INFERRED)
- In the last 12 months 2,911 of 4,568 commits (64%) carried an Anyscale address in the author field or message. The true share may be higher, because some staff use personal addresses. (Count VERIFIED, last point INFERRED)
- **I found no verified example of an unaffiliated volunteer becoming a committer.** You-Cheng Lin and Chi-Sheng Liu could be such cases, but I could not confirm it.
- A committer must add the `go` label before full CI runs, so an outsider depends on an engaged reviewer for every PR.
- AGENTS.md says "Pure code-agent PRs are **not allowed**" and asks for duplicate-work checks first.

**Realistic for an outsider:** merged fixes and a good relationship with one team, yes. Committership is a multi-year outcome that needs a TSC sponsor. (INFERRED)

---

## 9. Hugging Face tokenizers and datasets

**Ladder:** none documented. I found no governance, CODEOWNERS or MAINTAINERS file in either repository. In practice "maintainer" means Hugging Face staff. (INFERRED from commit shares and missing documents)

**Recent outsider promotions:** none verified. One web search also found nothing.

### datasets (VERIFIED)

Source: https://github.com/huggingface/datasets/blob/main/CONTRIBUTING.md

- "In practice, **we prefer to implement most code changes ourselves**."
- "please open an issue rather than a pull request". PRs are for `help wanted` or pre-agreed issues.
- "Issues and pull requests that originate only from a static analysis of the codebase are not welcome."
- AGENTS.md: "Don't submit performance PRs without proof", meaning a realistic workload.
- AGENTS.md also tells people not to post "verified, works" reports on others' PRs. **The review-first strategy that works at Apache does not transfer here.**
- "some long-standing contributors" are exempt from these rules. That is the only informal status I found.
- Behrooz Azarkhalili had 15 commits in 12 months and Ehsan 10, so repeat contribution is possible. Their affiliations were not checked.

### tokenizers (VERIFIED)

Source: https://github.com/huggingface/tokenizers/blob/main/CONTRIBUTING.md

- Performance claims must use [tokbench](https://github.com/huggingface/tokbench). "Byte-exactness of output ids is non-negotiable".
- "**No AI slop.** Using a model to help is fine. Opening a PR you have not read..." is not.
- Two staff accounts made roughly 276 of 402 commits in 12 months.
- Outside performance work does land. Sebastian Pop merged a per-thread BPE cache (#2028), per-thread scratch pools (#2365) and a byte-to-char table change (#2178) in 2026.

**Realistic for an outsider:** a few well-measured, credited PRs. Not a route to maintainership.

---

## 10. Kubernetes ladder and kubernetes-sigs/karpenter

### Written criteria (VERIFIED)

| Step | Kubernetes general | karpenter |
|---|---|---|
| Member | Several contributions, 2FA, two reviewer sponsors from different companies | Same |
| Reviewer | Member at least 3 months; primary reviewer on 5+ PRs; 20+ substantial PRs reviewed or merged; approver sponsor | "Active Karpenter member for at least 6 months"; 5+ primary reviews; "at least 10 non-trivial substantial PRs" reviewed or merged; approver sponsor |
| Approver | Reviewer at least 3 months; 10+ primary reviews; 30+ PRs; nominated by a subproject owner | Deep cross-controller knowledge, including "major code simplification and/or optimization PRs" |

Sources: https://github.com/kubernetes/community/blob/master/community-membership.md and https://github.com/kubernetes-sigs/karpenter/blob/main/contributing-guidelines.md

- karpenter reviewers should show "an initial bias towards coding over reviews". This is the reverse of DataFusion's advice.
- Mechanical and minor PRs are "valued, but not counted".
- Approvers should ideally hold approval rights in a cloud-provider implementation or an adjacent SIG Autoscaling project. That is hard for an independent. (INFERRED)

### Recent examples (VERIFIED; PR text partly via summarizer)

- **Ryan Mistretta**: reviewer 2026-09-16 ([#3324](https://github.com/kubernetes-sigs/karpenter/pull/3324)), maintainer 2026-12-17 (#3738). 12.7 months and 27 commits before reviewer. His first commit was performance work, and his nomination cites microbenchmarks. Commits use `@amazon.com`.
- **Andrew Sirenko**: reviewer 2026-11-06 (#3565), maintainer 2026-12-18 (#3741). 27.2 months, 12 commits. He cited 62 core issues triaged and 204 provider issues closed, so triage counts as evidence. His sign-off uses `@amazon.com`.
- **Derek Frank**: reviewer 2025-10-24 ([#2568](https://github.com/kubernetes-sigs/karpenter/pull/2568)). 7.8 months, 16 commits, 7 of them perf-titled. Some commits use `@amazon.com`.

**Realistic for an outsider:** Kubernetes org membership is attainable. Reviewer is possible on paper, because the criteria are numeric and self-nominated. I found no verified independent promotion.

---

## 11. Apache Pinot

**Ladder:** contributor -> collaborator (GitHub triage) -> committer -> PMC member.

**Written criteria:** none found in CONTRIBUTING.md or in the first part of the docs site's contribution guidelines. Other docs pages were not searched. The guidelines do say that enhancements start as a GitHub issue, and that a change that "can impact performance" is one of the cases where the PMC may want a design document. https://docs.pinot.apache.org/develop-and-contribute/contributing/contribution-guidelines

**Collaborator role (VERIFIED):** 10 places, refreshed "based on recent commit history" (PRs #16954 and #19413). It has led to commit rights:

- **Hongkun Xu**: collaborator 2026-08-31, committer 2026-12-04 for "materialized views", correctness fixes and backfill work. 37 months since first commit, 28 commits. https://lists.apache.org/thread/ozhrg5lwjjq2w5srzsyvz00s3951sz3s
- **Shaurya Chaturvedi**: collaborator 2025-10-03, committer 2026-02-26. 17 months, 66 commits.
- **Tarun Mavani**: committer 2026-09-02 for "upsert tables, indexing and query processing". 24.4 months, 29 commits. https://lists.apache.org/thread/809fmxzyzy3crs5zp3p37hg4yztzggbt

**Non-code work:** none listed in what I read. Release votes are small: 1.6.1 RC1 passed with three binding votes and one non-binding, so a careful verification would stand out. (Second half INFERRED)

**Realistic for an outsider:** possible but slow. Many contributors seem to come from companies that run Pinot. (INFERRED)

---

## 12. Suggested approach (all INFERRED)

1. **Concentrate on arrow-rs and DataFusion.** They share maintainers and performance culture, so a reputation in one carries to the other. Keep Calcite as a second community. Avoid activity across many repositories.
2. **Start with reviews, not PRs.** Aim for one or two evidence-based reviews a week on others' performance PRs: rerun the benchmark, test the inputs likely to regress, report hardware and commands.
3. **Keep one or two PRs open, below the cap of 3.** Choose work in a current epic, agree it with a maintainer first, and split out the benchmark where the project asks for it.
4. **Verify every arrow-rs and DataFusion release candidate.** Always report the platform and what was checked.
5. **Leave claimed work alone.** If an issue has an assignee, a recent claim or an open PR, offer a review, a reproduction or measurements.
6. **Write and answer everything personally.** The engineer must be able to defend each line and each number. Disclose AI use as each project asks.
7. **Judge progress by trust signals:** maintainers requesting a review, reviews cited in merge decisions, follow-up work offered. Look at six months, then at twelve.

These habits also help a GSoC 2027 application, since a mentor could point to months of visible work. Whether these projects take part in 2027 is covered in the G reports, not here.

## 13. Not checked or not confirmed

- Private-list discussions. The real reasons for ASF invitations are not public.
- Affiliations of Chi-Sheng Liu, You-Cheng Lin, and the leading outside contributors to datasets.
- Outcome of the Arrow `vouch` and auto-close trials, and of Comet's move to a top-level project.
- Whether the memory-related DataFusion issues in section 3 are already claimed.
- Pinot documentation beyond the pages named above.
- Release verification scripts were read, not run. DataFusion's was read only in part.
- The samples are recent announcements I could find, not a complete list. They cover only people who succeeded, so they say nothing about how many tried and were not invited.
