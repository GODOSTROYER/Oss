# GSoC 2027 preparation roadmap

Written 2026-12-25 (UTC) for the owner. Covers today to the end of the application window (2027-03-30, 18:00 UTC) and on to the coding period.

- **Labels:** *verified* = read in a source named beside it. *Inferred* = reasoning from verified facts. *Assumption* = not checked.
- See the [contribution log](../portfolio/contribution-log.md) for submission status. The research repository is public. Keep personal eligibility answers outside it. The owner handles all public actions.
- **No proposal text here.** Google's FAQ: "Do not Use AI to write your proposal, it's very obvious when you do and many mentors will reject it immediately." (https://developers.google.com/open-source/gsoc/faq)
- **Companion file:** `gsoc/project-ideas.md` (candidate project themes).

## 1. What matters most

1. **Answer the eligibility questions first (section 2).** They can end the GSoC plan, or limit how much public work the owner should do before March.
2. **Apache Arrow has no GSoC project in 2024-2026, and a maintainer said no in 2026.** Antoine Pitrou wrote on the Arrow dev list on 2026-02-24: "We haven't participated in previous years and I don't think any of the Arrow subprojects or implementations is planning to participate this year, sorry." ([message](https://lists.apache.org/thread/722m8w7x8c8zxrxvd2o3mym840yc3v9z), *verified*; his [earlier reply](https://lists.apache.org/thread/dskxtly8ltcqbvymsxnjs2y9rsvnt322) on February 6 also said Arrow was not planning to take part). The Apache Software Foundation (ASF) umbrella allows an Arrow project only if an Arrow committer agrees to mentor. Nobody has been asked for 2027.
3. **So the biggest risk is having no mentor, not having no idea.** This plan has a mentor decision date (March 5) and a fallback that does not depend on Arrow.
4. **The Arrow Rust work is worth doing even if GSoC fails.** It is the same work that leads towards committer status. If GSoC falls through, sections 8 and 9 still apply without the GSoC steps.

## 2. Eligibility: answer these before any public step

The binding rule is that a contributor must "be a student or a beginner to open source software development" (Program Rules 2027.01, https://summerofcode.withgoogle.com/rules, *verified*).

The FAQ defines "beginner" (last updated 2026-12-03, recorded in `research/raw/G-program-2027.md` section 2.3):

> Someone with minimal open source experience. You would still be considered a beginner if your experience only includes:
> - Personal or class projects, including boot camp projects.
> - Open source projects that are only used at a single institution. [...]
> - Opening a small number (<10) of issues or pull requests against various open source packages.
> - Continued involvement in an open source project that you joined as part of GSoC preparation.
>
> Regular contributors to an open source project are not beginners.

It adds: "Can current open source contributors participate? Only if they are beginners. GSoC is not for experienced open source developers." On exceptions: "No. Requirements are strictly enforced to ensure fairness."

| # | Question | If yes | If no |
|---|---|---|---|
| 1 | Are you an enrolled student now, and will you be one when you register? | The rule says "student **or** beginner", so student status appears to be enough (*inferred*). Keep proof ready: the Rules allow 2 business days to supply it. The Rules do not define "student" or say on which date it is tested. The FAQ says graduating mid-programme is allowed. | You qualify only as a beginner. Question 2 becomes decisive. |
| 2 | Have you opened 10 or more public issues or pull requests across open-source projects, or are you a regular contributor to one? | **Not a student:** probably not eligible (*inferred*). Ask Google before spending time on GSoC. **Student:** the FAQ line on current contributors is unclear for you. Ask Google. | **Not a student:** protect this. Do your public work in the one project you joined to prepare for GSoC. Keep a written count of everything elsewhere and stay well under 10. |
| 3 | Have you taken part in GSoC before as a contributor? | Once: still allowed. Twice or more: excluded. The ASF also says "we much prefer new mentees to repeat mentees". | No effect. |
| 4 | Have you ever been a GSoC mentor or organisation administrator? | Excluded: "you can not go back to being a GSoC contributor." | No effect. |
| 5 | Are you an employee, intern, contractor, officer or director of Google, of an organisation that takes part, or of an affiliate? Is a close relative or household member a mentor or administrator of your target organisation? | Excluded by the Rules. Check your employer against the organisation list on February 18. | No effect. |
| 6 | Will you be 18 or older when you register? | Fine. | Not eligible in 2027. |
| 7 | Which country do you live in, and may you work there from May to November 2027? | The country sets eligibility and stipend. US-embargoed countries, Russia, Belarus and the DNR/LNR regions are excluded. F-1 students in the US should speak to their school first. | Without the right to work there for the whole programme: not eligible. |
| 8 | How many hours a week can you give from May 24 to late August? | About 29 a week for a 350-hour project over 12 weeks, about 15 for 175 hours, about 7.5 for 90 hours (arithmetic). | Choose a smaller size or a longer schedule (up to 22 weeks; small projects at most 12). |

Sources for the table: Program Rules, the FAQ, and `research/raw/G-program-2027.md` sections 2 and 3. The ASF quotation is from https://community.apache.org/gsoc/mentee-ranking-process.html .

**Ask Google in writing** (gsoc-support@google.com, address from `gsoc/organizations.md`) if you are not a student, or if you are a student with a substantial public history. Useful points to raise, in your own words:
- How your existing history is counted.
- Whether work in `arrow-rs`, including code review, counts as "continued involvement" in a project joined for GSoC preparation, and at what point it would make you a "regular contributor".

**A conflict to accept if you are not a student.** The long-term goal is to become a regular contributor to Arrow. The beginner route excludes regular contributors. The FAQ protects continued involvement in one project joined for GSoC, but gives no limit. If Google's answer is unfavourable, decide which goal comes first. Our recommendation is the Arrow work, because it does not expire.

## 3. Timeline

All verified on https://developers.google.com/open-source/gsoc/timeline (updated 2026-12-09, re-read 2026-12-25). Times are 18:00 UTC where one is given. The "Page Summary" box on that page shows old dates; ignore it.

| Date (2027) | Event | What it means for you |
|---|---|---|
| Jan 18 - Feb 2, 18:00 | Organisations apply to Google | The ASF needs project ideas by then. Best time to ask about a mentor. |
| **Feb 18, 18:00** | Accepted organisations published | First day anyone can be sure the ASF takes part. |
| Feb 18 - Mar 14 | Applicants discuss ideas with organisations | Mentor agreed, draft reviewed. |
| **Mar 15, 18:00** | Applications open | Submit a first version early. |
| **Mar 30, 18:00** | Applications close, no extensions | Aim to be finished by March 27. |
| Apr 20, 18:00 | Organisations' rankings due | Be available for interviews and questions. |
| **Apr 29, 18:00** | Accepted projects announced | |
| Apr 29 - May 23 | Community bonding (required) | |
| **May 24** | Coding begins | |
| Jun 30 | Tax documents due | Missing it can cost the stipend. |
| Jul 5 - 9, 18:00 | Midterm evaluations (12-week projects) | |
| Jul 15 | Payment account must exist | Without it the stipend is forfeited. |
| Aug 16 - 23, 18:00 | Final submission (12-week projects) | |
| Nov 1, 18:00 | Last submission date for extended projects | |

June 30 and July 15 are from the Program Rules and Contributor Agreement (`research/raw/G-program-2027.md` section 1).

**Sizes** (*verified*): about 90 hours (small), 175 (medium) or 350 (large), from the FAQ. Medium and large projects default to 12 weeks, and small ones may take up to 12 ([project dates page](https://developers.google.com/open-source/gsoc/help/project-dates)).

## 4. Which organisations are realistic

No organisation is confirmed for 2027. The official list is empty until February 18.

| Host | 2024-2026 record (verified) | 2027 position on 2026-12-25 | Realistic? |
|---|---|---|---|
| **Apache Software Foundation** (umbrella) | Took part every year; 20 / 25 / 34 passed projects. In 2026 it received 448 proposals and selected 34 ([dev@community](https://lists.apache.org/thread/6mq019cybxv92n2bls81fps5lk3tl02c)). | Administrators are collecting ideas and plan to apply. Asked whether the ASF will take part, Maxim Solodovnik, who maintains the ideas list (role *inferred* from his list mails), replied: "Without Ideas list we can't apply :))" ([2026-12-10](https://lists.apache.org/thread/c5d3tpxvgbwgsm010p9lh8g35tp49j2s)). One idea is listed so far: GSOC-336, Maven. | Yes, but only through a specific project with a willing mentor. |
| - Apache Arrow | No project or labelled ticket. The same maintainer said no twice in February 2026 (see section 1). | Unknown. Nobody has been asked. | Best fit for your work. Uncertain. |
| - Apache DataFusion | Its own organisation in 2025 only (2 passed). Did not apply in 2026 because nobody volunteered to run it. | **Undecided.** [#28223](https://github.com/apache/datafusion/issues/28223) is open and unassigned, with four comments, all from December 11. Nobody has offered to administer or mentor. One member is "neutral at this point". | Possible. Shares maintainers with arrow-rs. Owner-led work only (section 7). |
| - Apache Iceberg | One passed project in 2026, "Improving Iceberg Read Performance", mentor Russell Spitzer. | No 2027 ticket or thread found. | Best performance precedent in the ASF. |
| - Apache Calcite | None. | Nothing found on its dev list in the last three years. | A mentor would have to be found from nothing. |
| **MariaDB** (own organisation) | Every year; 4 / 6 / 8 passed. The 2026 list included vector search, streaming window functions and `INFORMATION_SCHEMA` optimisation, with named mentors. | No 2027 page yet (404 on 2026-12-25). | Yes, as a fallback. It is C++, a second codebase for you. Which performance ideas return is unknown; several 2026 ones are already done (theme 7 in `project-ideas.md`). |
| **PostgreSQL** (own organisation) | Every year; 5 / 7 / 6 passed. 193 submissions in 2026. | No 2027 page found. Own ideas must be discussed "in January - at the latest". | Only if you start in January. It would compete with the Arrow work. Not recommended. |
| Polars, DuckDB, ClickHouse, Ray, Delta Lake, vLLM, Hugging Face | Not an organisation in 2024-2026, and no passed project found. | - | No. |

Sources: `research/raw/G-org-history.md`, `gsoc/organizations.md`, and the threads linked above.

**The precedent worth copying** (Iceberg, 2026, *verified*). It started from the contributor's own idea:

| When | Step |
|---|---|
| Early on (dates not recorded) | Five earlier pull requests, then an issue |
| February 16 | Proof-of-concept pull request |
| March 17 | Thread on the project's dev list asking for the idea to be vetted ([thread](https://lists.apache.org/thread/rvbwmcbrlr3syd1movflw3vmprm27nmz)) |
| March 20-21 | Several +1 replies. The later mentor wrote that he would be "glad to support" the work |
| March 31, 12:43 UTC (deadline day) | The contributor was still asking the list for a mentor. One agreed that afternoon and filed the ticket (GSOC-335) at 14:32. |

Copy the early work and the public vetting. Do not copy the last-day search for a mentor. The project that was finally delivered was also smaller than, and different from, the first prototype.

## 5. The two proposals

Limit: "Each GSoC Contributor may submit up to two (2) Project Proposals; however, only one (1) Project Proposal may be accepted" (Program Rules, *verified*). Google also says: "Submitting several weak proposals hurts your chances of being accepted" ([contributor advice](https://developers.google.com/open-source/gsoc/help/student-advice)). One strong proposal is better than two weak ones.

| Slot | Recommendation | Why | Condition |
|---|---|---|---|
| **1. Primary** | A performance project on the Arrow Rust code base under the ASF. Theme 1 in `project-ideas.md`, with the deterministic measurement part of theme 5. | It builds on findings we already hold, your months of visible work are in the same place, and it serves the committer goal. | A committer says yes, publicly, by **March 5**. |
| **2. Fallback** | A listed MariaDB engine-performance idea. | It fails for different reasons: MariaDB applies on its own, publishes ideas with named mentors, and does not depend on Arrow agreeing or on Google accepting the ASF. | MariaDB is on the February 18 list, you can work in C++, a mentor has answered you, and you have made one real bug-fix contribution. |

**If no Arrow committer agrees by March 5,** move slot 1 inside the ASF to the project whose committer has agreed. Try them in this order:
1. A DataFusion host for work that lives mostly in arrow-rs kernels.
2. Iceberg Rust, which is built on arrow-rs and parquet.
3. Calcite.

**If a Calcite or Iceberg committer offers to mentor early,** prefer that over MariaDB for slot 2. A confirmed mentor and less new code to learn outweigh independence. First ask the ASF administrators whether two proposals to one organisation are welcome. The Rules set no such limit, but we found no statement either way.

**If the MariaDB conditions are not met by March 7,** submit one proposal only.

When you submit two, the site lets you state which you prefer. Your preference is considered, not guaranteed (Program Rules).

## 6. How the ASF process works, and when to make contact

Verified on https://community.apache.org/gsoc/ and its sub-pages, re-read 2026-12-25. The pages still say 2026.

1. The ASF applies once, as an umbrella.
2. Ideas are Jira tickets labelled `gsoc2027` and `mentor`, plus `small`, `medium` or `large`. Projects that use GitHub Issues, such as arrow-rs, use the separate **GSOC** Jira project and add the project name as a label.
3. The guide says any ASF member or experienced committer can submit an idea. On December 17 Maxim Solodovnik also told a prospective contributor to "create JIRA with gsoc2027 label" ([message](https://lists.apache.org/thread/rz6sc2ksy4hmcq4bomm4kgzxc0cwhfg8)). A ticket without a mentor does not get you a project.
4. Tickets feed the [2027 ideas list](https://cwiki.apache.org/confluence/display/COMDEV/GSoC+2027+Ideas+list).
5. You may bring your own idea, but "these ideas have to be vetted on the project dev list".
6. In 2026 every proposal needed a potential mentor by April 1, the day after the deadline. Those without one were "down-rated". Proposals without a score are rejected, "no exceptions". The 2027 date is unknown; expect about March 31 (*inferred*).

**How the ASF scores proposals (0-19):** skills 0-4, proposal quality 0-4, interview 0-3, originality 0-2 (2 for the student's own idea), work with the community on public lists 0-2, time commitment 0-2, quick replies 0-2. That ranking page mentions a retired system, so details may have changed.

**When to contact whom.** Two official messages pull in different directions: "NEVER submit a pull request without first contacting the org and reading their welcome guide", and "Not all organizations want people reaching out months before GSoC applications begin." This order respects both:

| Step | Where | When | Purpose |
|---|---|---|---|
| 1. First contact, technical only | An issue on `apache/arrow-rs` | Jan 4 - 17 | Report the sort problem with evidence. Do not mention GSoC. |
| 2. Visible help | Reviews on arrow-rs pull requests; release votes on dev@arrow | From January, every week | Become a known name for careful work. |
| 3. The mentor question | dev@arrow.apache.org, subject tagged `[Rust]` | Jan 25 - 31 | Ask whether any Arrow Rust committer would consider mentoring one project. Say that you read the 2026 answers. One short mail, one time. |
| 4. Process questions | gsoc@community.apache.org ([suggested on dev@community](https://lists.apache.org/thread/6f56l1rx887rbd4gm8c1coro9r071drj)) | When needed | Tickets, labels, deadlines. |
| 5. Idea vetting | The host project's dev list | Mar 1 at the latest | Public agreement on the direction. |

Rules for all contact:
- Write it yourself, in your own words.
- Use public lists and issues. Google says never to contact mentors through "private social media channels like LinkedIn". AI agents "should never tag or ping maintainers" (Arrow guide).
- Accept a "no" at once.

## 7. AI rules: what help is allowed

**Binding on accepted contributors:** "following the policies of the Organization, including any guidelines and/or policies regarding the usage of AI tools and/or agents" (Program Rules 2027.01). Google may remove a contributor who does not.

**Also relevant** (FAQ): "If your proposal relies heavily on AI-generated code **or ideas**, it may be rejected." (Emphasis ours.) The findings in this workspace came from AI-assisted profiling. Before you build a proposal on one, reproduce it yourself, change it where your own reading leads elsewhere, and be ready to say plainly how it was found.

| Allowed | Not allowed |
|---|---|
| Explaining code, papers, build errors and profiler output to you | Writing, rewriting, translating or polishing any proposal text |
| Local reproduction, benchmarks and prototypes that you then study and own | Writing messages to mentors, list posts or review replies |
| Drafting code or tests, if the target project allows it, you understand every line and you disclose it | Any agent posting, claiming issues, tagging people or opening pull requests |
| Checking your own understanding, for example with practice interview questions | Submitting code that you cannot explain or have not tested |
| Preparation notes, briefs and checklists like this one | Copying sentences from these files into a proposal |

The left column is still subject to the organisation's rule. If an organisation publishes a stricter rule on February 18, that rule wins.

| Project | Rule today (`research/contribution-policies.md`) |
|---|---|
| arrow-rs | AI help allowed. "Be upfront about AI usage and summarise what was AI-generated". At most 3 open non-draft pull requests. |
| DataFusion | No contributions from autonomous agents. A broad goal does not count as supervision, so you must choose and direct each task yourself. |
| Calcite | No project rule found. The ASF recommends naming the tool. Long AI-style write-ups were received badly in September 2026. |
| Iceberg | "Never auto-generate replies to review comments." A `Generated-by` token is asked for in commits. |
| MariaDB | Disclose substantial help in a commit trailer. "You must understand the code, be able to explain and debug it" ([policy](https://mariadb.org/?p=40507)). |

Google advises organisations to interview top candidates live. Assume you will have to explain your code and numbers without help.

## 8. Fortnight plan

**Assumption:** 8 to 12 hours a week. With less time, drop new pull requests first and keep the weekly review. Do not use these files as a script for public posts.

**Standing habits from January 4:**
- One careful review a week on someone else's arrow-rs performance pull request. Rerun the benchmark, try the inputs most likely to get slower, and report hardware and commands.
- One pull request open at a time, two at most. The project limit is 3.
- One new issue at a time. A maintainer has asked contributors to pick one issue at a time (`research/dossiers/arrow-rs-parquet-dict.verify.md`, section d).
- Before each public step, check again for assignees, claims and open pull requests.
- Log every public item: date, link, project. This is your eligibility record.

### Dec 25 – Jan 3 · Eligibility and private preparation
- [ ] Answer section 2. Write to Google if there is any doubt.
- [ ] Run the [reproducer](../pull-requests/arrow-rs-sort-sliced/reproducer/) yourself. Explain why the cost grows with the number of slices. Compare both patch scopes in the [review package](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md).
- [ ] Read arrow-rs `CONTRIBUTING.md` and `AGENTS.md`, and `arrow-ord/src/sort.rs` and `arrow-ord/src/rank.rs`.
- [ ] Subscribe to dev@arrow.apache.org.

### Jan 4 - 17: first contact
- [ ] Repeat the duplicate search. If proceeding with the sliced-list change, file one issue covering only your chosen scope, in your own words, with AI help disclosed.
- [ ] Allow time for feedback. Follow the [submission plan](../pull-requests/arrow-rs-sort-sliced/) with a benchmark commit first and a fix second. Reassess the scope if a maintainer has concerns.
- [ ] Two reviews of other people's pull requests.
- [ ] Reading: `arrow-row/src/lib.rs` (the dictionary gate), `arrow-select/src/concat.rs`, `arrow-select/src/minify.rs`.

### Jan 18 - 31: organisations apply; ask the mentor question
- [ ] Answer all review comments within a day or two.
- [ ] Between Jan 25 and 31, ask the mentor question on dev@arrow (section 6, step 3). If your pull request has had no human response at all by then, wait for one, but not past February 7.
- [ ] Check DataFusion #28223 for a volunteer. Comment only if you have something concrete to offer.
- [ ] Verify the next arrow-rs release candidate in a disposable container and vote `+1 (non-binding)` with platform details. Votes on the last two 60.x releases opened on November 18 and December 22, so late January is likely (*inferred*).
- [ ] Optional: one short comment on CALCITE-7903 (section 9, "Calcite work").

### Feb 1 - 14: second piece of work
- [ ] Second arrow-rs contribution. Suggested: the Dictionary variant of the sort problem, with benchmarks on both sides of the size threshold. If the first change is still in review, prepare locally.
- [ ] Two reviews.
- [ ] Build MariaDB once and read its 2026 ideas list. Decide whether C++ is realistic for you.
- [ ] Write one page for yourself, by hand: what interests you most in this code, and why.

### Feb 15 - 28: organisations announced
- [ ] **Feb 18, 18:00 UTC:** check the list. Read the ideas page, contributor guidance and AI policy of the ASF and MariaDB.
- [ ] Choose your theme from `project-ideas.md`, or your own. Check what has been fixed since December.
- [ ] Start your own outline, without AI. The ASF template headings are on https://community.apache.org/gsoc/ .
- [ ] MariaDB: introduce yourself on its Zulip chat or developers list and start one bug fix. Its page says: "To improve your chances of being accepted, it is a good idea to submit a pull request with a bug fix to the server."
- [ ] Two reviews on arrow-rs.

### Mar 1 - 14: vetting and draft
- [ ] **By Mar 1:** open the idea-vetting thread on the host project's dev list.
- [ ] **By Mar 5: decision.** Is there a named mentor? If not, move the primary slot (section 5).
- [ ] **By Mar 7:** decide whether to use the second slot.
- [ ] **By Mar 8:** share your own draft where the mentor prefers.
- [ ] Ask the mentor to register with the ASF programme and to file or label the ticket. Do not leave this to the last week.
- [ ] One small proof of concept that tests the riskiest assumption in your plan.

### Mar 15 - 30: apply
- [ ] Submit a first complete version in the first days, then revise.
- [ ] State clearly any work already started. The Rules say the proposal "must note this", and that work done before acceptance "will not be considered for Evaluations".
- [ ] State your other commitments honestly. The ASF scores this.
- [ ] **By Mar 27:** final version uploaded. Confirm that a mentor has recorded willingness.
- [ ] **Mar 30, 18:00 UTC:** closed.

### Mar 31 - Apr 13 and Apr 14 - 28: ranking
- [ ] Answer mentors the same day. Quick replies are scored.
- [ ] Be ready for a live interview: explain two of your changes, one benchmark that went against you, and the first three weeks of your plan.
- [ ] Keep up the weekly review. Continue small arrow-rs work, but leave the core of the proposed project until acceptance.

### Apr 29 - May 23: community bonding, if accepted
- [ ] Agree milestones, working hours and meeting rhythm with the mentor.
- [ ] Agree how AI use will be handled during the project.
- [ ] Fix the baseline: benchmark set, machine, commit, raw results.
- [ ] Split the work into small pull requests. Reviewer time is the scarce resource, so plan for waiting.
- [ ] Start tax documents and the payment account now.

### May 24 - Aug 23: coding, 12 weeks (default)

| Weeks | Focus |
|---|---|
| 1-2 | Benchmarks and measurement merged first, so later claims can be checked |
| 3-6 | The most valuable change, finished before the midterm (July 5 - 9) |
| 7-10 | Second part. Drop optional items if review is slow |
| 11-12 | Documentation, final report, open items written up as issues |

If review is slow, ask early about extending. Up to 22 weeks is possible if mentor and contributor agree.

### If not accepted
Tell the mentor you are staying, and continue. The Arrow criteria speak of contributions sustained "typically on the order of 6 months or more" (`research/raw/B-governance.md`, section 4). GSoC is not required for that.

## 9. Order of the Arrow Rust work

Details: `research/raw/C-arrow-rs-hunt.md`.

| Order | Item | Condition |
|---|---|---|
| 1 | Sorting sliced lists ranks the whole child | Read the [review](../reviews/arrow-rs-sort-sliced/round2/documents.md). A follow-up found a regression in the wider ListView change. Recheck #12823 and #12434 before opening. |
| 2 | The Dictionary variant of the same problem | After 1 merges. Rework the size threshold under [decision D14](../DECISIONS.md). |
| 3 | Quadratic extend of run-end encoded arrays | Small, low risk. Check open pull requests #12506 and #12852. |
| 4 | `concat` of ListView copies full children | Ask adriangb first. He works on the same problem in neighbouring code. |
| 5 | `RowConverter` encodes full dense-union children | Side issue, small audience |

You do not have to finish this list by March. Work completed before acceptance cannot count towards the project. A few finished pieces show ability, and the larger design questions remain for the project itself.

**Calcite work** covers at most one item before the deadline, CALCITE-7903. Wait until the Arrow change is in review. Recheck ownership and the release, then consider one short Jira comment. Open no planner pull request until version 1.43.0 is out; a freeze of the main branch was proposed for December 26 (`research/dossiers/calcite-7903.verify.md`). If you are not a student, Calcite, Iceberg and MariaDB items probably count towards the "<10" across various packages (*inferred*).

## 10. Risks and what would change the plan

| Risk | Sign | What to do |
|---|---|---|
| Not eligible | Section 2, or Google's reply | Drop GSoC. Keep sections 8 and 9 without the GSoC steps. |
| No Arrow mentor | No reply, or "no", by March 5 | Move slot 1 (section 5). Do not press people. |
| ASF not accepted, or few ideas | February 18 list | MariaDB becomes the primary. Consider submitting only that. |
| Reviews are slow | No human reply after 2-3 weeks. arrow-rs had 240 open pull requests on December 24. | Review more and submit less. One polite reminder, written by you. |
| Someone else fixes our findings first | New pull requests in the same files | Review theirs, add your measurements, take the next item. |
| Seen as a mass AI contributor | Activity in many repositories | Stay in a single project. An arrow-rs maintainer said he will likely give lower priority to accounts that opened pull requests in more than 20 repositories in a month ([#11808](https://github.com/apache/arrow-rs/issues/11808)). |
| Organisation's 2027 AI rule is stricter | February 18 pages | Follow it. Drop any theme that depended on more AI help. |
| Two codebases are too much | Weekly review skipped twice | Drop the fallback, not the reviews. |
| DataFusion decides to take part | News on #28223 | Consider it as host for slot 1, with owner-led work only. Do not take the two ideas already raised there by another contributor. |

**Competition, historical only:** in 2026 Google accepted 1,141 of 15,245 applicants. This says nothing reliable about one applicant's chance, so we give no estimate.

## 11. One-page checklist

**Now, by January 3**
- [ ] Student status, contribution count, earlier GSoC roles, employer, age, country and weekly hours written down
- [ ] Google asked, if there is any doubt
- [ ] Slow sort reproduced and understood by you

**By January 31**
- [ ] First arrow-rs issue filed by you, with AI help disclosed
- [ ] First pull request opened after that contact, benchmark first
- [ ] At least three reviews of other people's work
- [ ] Mentor question asked once on dev@arrow (February 7 at the latest)

**February 18**
- [ ] ASF on the list? MariaDB on the list?
- [ ] AI policy and contributor guidance of each target read that day
- [ ] Your employer is not a participating organisation

**By March 8**
- [ ] Idea vetted on the project's dev list (thread open by March 1)
- [ ] Named mentor agreed in public (March 5), or the primary slot moved
- [ ] Second slot: go or no-go (March 7)
- [ ] Draft written entirely by you and shared with the mentor

**March 15 - 30**
- [ ] Submitted early, final version by March 27
- [ ] Work already started is declared
- [ ] Mentor registered, ticket labelled
- [ ] No more than two proposals. No AI-written text in either.
- [ ] Hard deadline: March 30, 18:00 UTC

**If accepted**
- [ ] Tax documents by June 30, payment account by July 15
- [ ] Midterm July 5 - 9, final submission August 16 - 23
- [ ] No "GSoC contributor" title on a CV until the programme is passed

Checked on 2026-12-25 against the workspace sources.
