# GSoC 2027: official programme facts

Checked 2026-12-24 (UTC). Google primary sources, except section 7.3, which quotes organizations' own pages and says so.

**Labels.** VERIFIED = fetched this session at the URL given. INFERRED = my reading of verified text. HISTORICAL 2026 = a past-year fact, not a 2027 fact. Unless marked otherwise, every table row and quotation below is VERIFIED.

**Method note.** Pages were read as raw text, not through a summarizer. The Program Rules page (https://summerofcode.withgoogle.com/rules) renders in JavaScript, so I read the text it loads from the site's public endpoint: https://summerofcode.withgoogle.com/api/tos/rules/content/?version=2027.01&format=html . The programme record is https://summerofcode.withgoogle.com/api/program/2027/ .

## 0. What matters most

1. **Contributor applications run March 15 to March 30, 2027, 18:00 UTC.** Accepted organizations are published February 18, 2027.
2. **Eligibility is the main strategic risk.** The Rules require "a student or a beginner to open source software development". The FAQ says beginners include people with a "small number (<10) of issues or pull requests" and that "Regular contributors to an open source project are not beginners." If the beneficiary is not a student, a large public PR record built before March 2027 could cost them eligibility. See 2.3.
3. **The limit is now two proposals** (it was three in 2026).
4. **AI policy is now in the binding Rules** (new for 2027): accepted contributors must follow the organization's AI policy, and Google may remove them if they do not. Google separately tells applicants not to write the proposal with AI.
5. **No 2027 organization list exists yet.** Participation by any organization is unconfirmed until February 18, 2027.

## 1. Timeline 2027

Main source: https://developers.google.com/open-source/gsoc/timeline (last updated 2026-12-09). The announcement (2026-12-09) confirms the two application windows: https://opensource.googleblog.com/2026/12/collaborate-code-create-gsoc-2027-is-here.html . The programme record matches, and supplies the rows marked [API].

| 2027 date (18:00 UTC where a time is given) | Event |
|---|---|
| Jan 18, 18:00 | Organization applications open |
| Feb 2, 18:00 | Organization application deadline |
| Feb 2 - 17 | Google reviews organizations |
| Feb 17, 18:00 | Organizations notified [API] |
| **Feb 18, 18:00** | **Accepted organizations published** |
| Feb 18 - Mar 14 | Applicants discuss ideas with organizations |
| **Mar 15, 18:00** | **Contributor applications open** |
| **Mar 30, 18:00** | **Contributor application deadline** (no extensions) |
| Apr 20, 18:00 | Organizations' proposal rankings due |
| Apr 28, 18:00 | Projects announced to organizations [API] |
| **Apr 29, 18:00** | **Accepted projects announced publicly** |
| Apr 29 - May 23 | Community bonding (required) |
| **May 24** | **Coding begins** |
| Jul 5 - 9, 18:00 | Midterm evaluations (standard 12-week project) |
| Aug 16 - 23, 18:00 | Contributor final submission (standard) |
| Aug 23 - 30, 18:00 | Mentor final evaluations (standard) |
| Aug 23 - Nov 1 | Extended projects continue |
| Nov 1, 18:00 | Last date for any contributor's final submission |
| Nov 8, 18:00 | Last date for mentor evaluations of extended projects |
| Nov 10 | Programme Period ends (Rules) |

Administrative deadlines that can cost the stipend:
- Tax documentation by **June 30, 2027** (Program Rules).
- Payment-processor account by **July 15, 2027** (Contributor Agreement: https://summerofcode.withgoogle.com/api/tos/contributor_agreement/content/?version=2027.01&format=html).
- Proof of eligibility within **2 business days** of a request, or possible removal (Program Rules).

### Extended timelines
Source: https://developers.google.com/open-source/gsoc/help/project-dates (updated 2026-12-09).

| Length | Allowed for | Midterm | Contributor final submission | Mentor evaluation ends |
|---|---|---|---|---|
| 8 weeks | Small only | Jun 21-25 | Jul 19-26 | Aug 2 |
| 10 weeks | Minimum for medium/large | Jun 28 - Jul 2 | Aug 2-9 | Aug 16 |
| 12 weeks | Default medium/large; maximum for small | Jul 5-9 | Aug 16-23 | Aug 30 |
| 14 weeks | Medium/large (INFERRED from the small-project cap) | Jul 12-16 | Aug 30 - Sep 6 | Sep 13 |
| 16 weeks | same | Jul 19-23 | Sep 13-20 | Sep 27 |
| 18 weeks | same | Jul 26-30 | Sep 27 - Oct 4 | Oct 11 |
| 20 weeks | same | Aug 2-6 | Oct 11-18 | Oct 25 |
| 22 weeks | Longest allowed | Aug 9-13 | Oct 25 - Nov 1 | Nov 8 |

The start date is fixed. The end date can move, up to 22 weeks in total, if mentor and contributor agree; the FAQ says to discuss this during the application period (https://developers.google.com/open-source/gsoc/faq).

### Traps on the timeline page
- Its auto-generated "Page Summary" box still shows old dates (Jan 22 - Feb 6; Mar 18 - Apr 2; May 1). Ignore it.
- Its "General Timing" section says coding begins in June. That is generic text; the 2027 table says May 24.
- The API lists medium-project completion as Nov 9 and large as Nov 8, 19:00 UTC. The published page says Nov 8, 18:00. Work to the published page.

## 2. Contributor eligibility

### 2.1 Binding rules (Program Rules 2027.01, "GSoC Contributors - Eligibility")
A contributor must:
- be 18 or older **upon registration**;
- "for the duration of the Program, be eligible to work in the country in which they reside";
- not be an Organization Administrator or Mentor in the Program;
- "be a student or a beginner to open source software development".

A contributor is ineligible if they:
- reside, or ordinarily reside, in a US-embargoed country, or are otherwise barred by export controls or sanctions;
- are an employee (including intern), contractor, officer or director of **Google or its affiliates, or of "an Organization or any of its affiliates"**;
- are immediate family or in the same household as a mentor or administrator of the same organization;
- have already participated as a GSoC student/contributor **two or more times**.

### 2.2 FAQ clarifications (updated 2026-12-03)
- Russia, Belarus and the DNR/LNR regions: ineligible. (The stipend table still lists Russia and Belarus; the FAQ statement on eligibility is explicit.)
- Once a Mentor or Org Admin, "you can not go back to being a GSoC contributor."
- Individuals only; no group proposals. No exceptions.
- US F-1 students: speak to the school before applying; Google cannot provide CPT/OPT authorization.
- Professional engineers: "While open to various backgrounds, GSoC targets newcomers. Professionals often find the required time commitment difficult to balance."

### 2.3 Who counts as a "beginner" (FAQ, verbatim)
> Someone with minimal open source experience. You would still be considered a beginner if your experience only includes:
> - Personal or class projects, including boot camp projects.
> - Open source projects that are only used at a single institution. [...]
> - Opening a small number (<10) of issues or pull requests against various open source packages.
> - Continued involvement in an open source project that you joined as part of GSoC preparation.
>
> Regular contributors to an open source project are not beginners.

And: "Can current open source contributors participate? Only if they are beginners. GSoC is not for experienced open source developers."

Consequences (INFERRED):
- **Not a student:** the beginner test is the only route. Scattering many PRs across repositories is the pattern most likely to fail it. Sustained work in the project joined to prepare for GSoC is expressly allowed.
- **A student:** the Rules say "student **or** beginner", so student status alone appears sufficient. The FAQ line about current contributors cuts the other way. The official text does not resolve this for an experienced student.
- The Rules do not define "student" or give a date on which student status is tested.
- The beneficiary should settle this directly with gsoc-support@google.com before building a large record.
- An employee or contractor of any participating organization, or its affiliates, is excluded by the wording. This matters for anyone employed by a company or foundation that runs an accepted project.
- HISTORICAL 2026: Google's February 2026 post used a different gloss, "less than 2 years of open source experience" (https://opensource.googleblog.com/2026/02/introducing-the-185-organizations-for-gsoc-2026.html). I did not find it repeated in the 2027 pages.

### 2.4 Application mechanics (Program Rules)
- Up to **two** proposals, one accepted. Comparing the texts, version 2026.01 said three.
- Proposals need not come from the Ideas List.
- If already working on the proposed project, the applicant **must say so** in the proposal. Work done before acceptance does not count for evaluations.
- Documentation-only projects are not allowed.
- Submitting through multiple Google accounts, or submitting non-original content, is grounds for removal.

## 3. Sizes, hours and stipend

| Size | Hours (FAQ) | Base stipend | Min - max |
|---|---|---|---|
| Small | ~90 | $1,500 | $750 - $1,650 |
| Medium | ~175 | $3,000 | $1,500 - $3,300 |
| Large | ~350 | $6,000 | $3,000 - $6,600 |

Source: https://developers.google.com/open-source/gsoc/help/student-stipends (updated 2026-12-09, refers to the GSoC 2027 coding period).
- The base is adjusted for purchasing power by the country of residence during the coding period. The page has a full country table. Examples for a large project: India $3,000; Germany $5,400; United States $6,000; United Kingdom $6,000.
- Paid 45% after the first evaluation and 55% after the final one, through Payoneer. Countries not listed cannot be paid. Payoneer no longer serves account holders in Quebec, Canada.
- The Rules say stipends are "at Google's sole discretion".
- This is not employment or an internship. The "GSoC contributor" title may be used only after passing (FAQ).

## 4. Google's rules and guidance on AI (verbatim)

**Binding, new in 2027** - Program Rules, contributor responsibilities:
> following the policies of the Organization, including any guidelines and/or policies regarding the usage of AI tools and/or agents;

Google may remove a contributor who fails these responsibilities. This clause is absent from the 2026.01 text.

**FAQ** - https://developers.google.com/open-source/gsoc/faq
> Do not Use AI to write your proposal, it's very obvious when you do and many mentors will reject it immediately.

> Always check an organization's specific AI policy before applying. Please be aware that using AI to write your GSoC proposal could result in an automatic rejection by the organization, depending on their individual guidance. Always ensure your proposal is your original work and adheres to the organization's standards for authorship.

> GSoC is about learning and contributing to open source. While AI can be a tool to help you learn and contribute, it shouldn't be the sole basis of your contribution. If your proposal relies heavily on AI-generated code or ideas, it may be rejected. You should be able to demonstrate your own skills and knowledge in your proposal and throughout the project.

**"Guidance for GSoC Contributors using AI tools in GSoC 2027"** - https://developers.google.com/open-source/gsoc/resources/ai_guidance (updated 2026-12-09)
> Each GSoC 2027 Org will have their AI policy available on their GSoC page and in their org documentation. Some organizations do not allow any use of AI tools, including in the writing of proposals. Others won't allow any code generated from LLMs into their code base.

> Never Submit pull requests that contain AI generated code that you do not fully understand and have not fully tested.

> The human contributor retains 100% responsibility for the work, which necessitates complete understanding and verification.

> Use AI for Research and Learning, Not Core Logic

**Contributor Guide** (Google-hosted, written with mentors)
> Almost all GSoC organizations forbid using AI tools for writing the proposal. Yes, they can tell if you used AI. (https://google.github.io/gsocguides/student/finding-the-right-project)

> Using AI-generated materials is an automatic reject for most orgs. (https://google.github.io/gsocguides/student/writing-a-proposal)

**Advice given to organizations:** "We strongly recommend conducting live, real-time interviews with your top candidates ... live interviews allow you to verify their actual understanding and expertise." (https://developers.google.com/open-source/gsoc/help/slot-allocation)

Consequence for this project (INFERRED): the beneficiary must write the proposal personally, check the AI policy of each target **before** any AI-assisted PR reaches it, and be able to explain every line unaided in an interview. AI-assisted research and drafts produced here should be treated as private preparation unless the target's policy allows otherwise.

## 5. Contact and contributing before applying

From the FAQ's "please read first" tips:
> Always review the organization's specific guidelines before opening a pull request (PR). Check initial contact rules: Most projects require you to talk to them using their communication channels BEFORE opening any PRs. Submitting PRs without prior communication will likely result in automatic rejection from an organization.

> Not all organizations want people reaching out months before GSoC applications begin.

> Never reach out to mentors using private social media channels like LinkedIn to ask project questions.

From Contributor Advice (https://developers.google.com/open-source/gsoc/help/student-advice, updated 2026-12-07):
- "NEVER submit a pull request without first contacting the org and reading their welcome guide."
- Research 3-5 organizations in depth, then narrow to 1 or 2 and "TALK TO THE ORG!"
- "An organization won't accept a person based solely on a nice proposal."

From the Contributor Guide:
- "don't wait until the application period to initiate contact - really!" (https://google.github.io/gsocguides/student/making-first-contact). It also notes a high volume of inquiries from December to March.
- "in 2027, the proposal is only part of your application. The contact you have with the community is just as important" (writing-a-proposal).
- Submit an early draft for feedback. The final upload is a PDF.

The two timing messages pull in different directions: engage early, but some organizations do not want early contact. The organization's own page decides.

**Competition, HISTORICAL 2026:** 15,245 applicants, 23,371 proposals, 1,141 contributors accepted (https://opensource.googleblog.com/2026/04/the-journey-begins-meet-the-2026-gsoc-contributors.html). My arithmetic: about 7.5% of applicants. The final statistics page gives 1,135 contributors, 183 organizations and a 96.56% success rate (https://developers.google.com/open-source/gsoc/resources/stats).

**Selection mechanics:** organizations rank proposals, Google allocates slots, and the top-ranked proposals fill them. Organizations are told not to rank two proposals for the same idea, and first-year organizations rarely get more than two slots (slot-allocation page; https://google.github.io/gsocguides/mentor/selecting-students-and-mentors). INFERRED: competing on a popular listed idea is close to winner-takes-all, and returning organizations offer better odds of a slot.

## 6. Not yet known on 2026-12-24

| Unknown | When it resolves |
|---|---|
| The 2027 organization list. https://summerofcode.withgoogle.com/api/program/2027/organizations/ returns an empty list | Feb 18, 2027, 18:00 UTC |
| Whether any given 2026 organization returns. Google sometimes rests veteran organizations, and says 40-50%+ of applicants are rejected (https://google.github.io/gsocguides/mentor/org-application) | Feb 18, 2027 |
| Final 2027 ideas lists. They are part of the organization application | Drafts by about Feb 2; authoritative from Feb 18 |
| Each organization's 2027 AI policy as shown on its GSoC page | Feb 18, 2027 |
| Slots per organization and total contributors | Around the Apr 28-29 announcements |
| How Google treats a student with substantial prior open-source work | Only by asking Google |

Known direction: for 2027 Google is "looking to accept more organizations involved in security and AI/ML" (org-application guide) and aims for about 20 new organizations (announcement post).

HISTORICAL 2026 pattern: applications Jan 19 - Feb 3, organizations announced Feb 19, contributor window Mar 16 - 31, results Apr 30, coding May 25 (https://summerofcode.withgoogle.com/api/program/2026/). The 2027 calendar is the same shape, one day earlier.

## 7. The 2026 organization list and how to read it

### 7.1 Where it is
- Browse: https://summerofcode.withgoogle.com/programs/2026/organizations
- One organization: https://summerofcode.withgoogle.com/programs/2026/organizations/{slug}
- Machine-readable: https://summerofcode.withgoogle.com/api/program/2026/organizations/

The API returned **183** organizations. Google's posts say 185 (February) and 184 (March/April); the final statistics say 183, consistent with withdrawals (INFERRED).

### 7.2 Fields to read, in order
1. `ideas_link` - the ideas page (set for 183 of 183).
2. `contributor_guidance_url` - application steps, required pre-tasks and template (set for 174 of 183).
3. `ai_policy_url` - **set for only 1 of 183 in 2026** (Typelevel). For 2026 organizations the policy must be found in their guidance page, CONTRIBUTING or AGENTS files. Google says every 2027 organization will show one.
4. `direct_comm_methods` - the permitted contact channels.
5. `tech_tags`, `topic_tags`, `source_code`, `license`.

On an ideas page, Google asks organizations to give each idea a 2-3 sentence description, size in hours, prerequisites, difficulty and possible mentors (https://google.github.io/gsocguides/mentor/making-your-ideas-page). Descriptions are now **deliberately short** to deter AI-written proposals, so a brief idea is an invitation to discuss scope with mentors. For umbrella organizations (Apache, PSF, NumFOCUS, CNCF, Linux Foundation) read the sub-project's rules too, and name the sub-project in the proposal title.

2026 organizations closest to the beneficiary's interests, all present in the 2026 API list. **2027 participation is unconfirmed for every one:** Apache Software Foundation, PostgreSQL, MariaDB, CNCF, The Rust Foundation, LLVM, GCC, NumFOCUS, Python Software Foundation, Kubeflow, OpenVINO Toolkit, Ceph, QEMU, Unikraft, KubeVirt, EROFS, Metaflow, The Julia Language, CERN-HSF, dora-rs, Git, Haskell.org, UC OSPO, Linux Foundation.

### 7.3 Early 2027 signals (organizations' own pages, not Google)
Small, non-exhaustive check.
- **CNCF:** a 2027 page exists and asks maintainers for ideas by Jan 13, 2027; no ideas listed yet. https://github.com/cncf/mentoring/blob/main/programs/summerofcode/2027.md
- **Python Software Foundation:** "We're hoping to participate in GSoC 2027." New rules: 3-page maximum, sub-organization name in the title, "All AI use must be disclosed in the application." https://python-gsoc.org/
- **Rust:** the AI rules apply before GSoC starts. LLMs must not write messages, PR descriptions or commit messages; AI-generated code must be disclosed in the PR, and significant use must be pre-arranged with the mentor; proposals that look AI-generated are ignored. https://github.com/rust-lang/google-summer-of-code/blob/main/gsoc/README.md
- **PostgreSQL:** its general GSoC page (still worded for 2026) says to discuss your own project idea with mentors before organization applications, "in January - at the latest". https://wiki.postgresql.org/wiki/GSoC
- **Apache:** its GSoC page has a "Preparing for 2027" section (contents not reviewed). https://community.apache.org/gsoc/
- **No 2027 page at the URL I guessed (404):** NumFOCUS, PostgreSQL ideas, QEMU, Git, Jenkins, Kubeflow. This does not mean they will not take part.

## 8. Suggested dates for the plan (INFERRED)

- **Now:** settle the eligibility category; ask Google if there is any doubt.
- **Now to mid-January:** pick 2-3 likely returning organizations; read their guidance and AI policy; introduce yourself where early contact is welcome. For PostgreSQL-style own ideas, talk to mentors in January.
- **Feb 18:** re-check every target against the published list and its AI policy.
- **By about Mar 8:** share a self-written draft in the channel the organization prefers.
- **Mar 15 - 27:** submit early and revise. In 2026 Google advised submitting at least 3 days before the deadline.
- **Mar 30, 18:00 UTC:** hard deadline.

## 9. Limits of this check
- The Discord server and the announce/discuss mailing lists were not read.
- Organization pages in 7.3 were sampled, not surveyed.
- Google may change the Rules during the programme by posting a revision. Re-check version 2027.01 before applying.
