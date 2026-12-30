# Oss

**[All 24 contributions](oss-engineering/review-queue/HANDOFF.md)** · **20** ready for owner review, **4** ready as feedback on existing PRs.

Open-source performance investigations, measurements and contribution drafts.

[Get the ZIP with all 27 selected patches](oss-engineering/review-queue/selected.zip) or [choose one contribution](oss-engineering/review-queue/SELECTED.md). Each folder includes the source commit and review stage. See [the prior-work check](oss-engineering/review-queue/UPSTREAM.md) for related or competing implementations. The [combined Arrow run](oss-engineering/review-queue/ARROW.md) tested eight changes together.

Run the [offline checks](oss-engineering/review-queue/HANDOFF.md#checking-the-handoff-itself)
from this checkout with Python 3.10+ and Git.

```bash
python3 -B oss-engineering/review-queue/recheck.py
```

The active proposal reduces how much data Apache Arrow Rust ranks when sorting
a sliced List or LargeList. It is ready for owner review. A wider variant also
changes ListView and slows some unsliced inputs. The [current status](oss-engineering/STATUS.md)
covers both proposals, verification and remaining work.

- [Contribution report](oss-engineering/pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
- [List and LargeList patch](oss-engineering/implementation/arrow-rs-sort-sliced/list-only/), [results](oss-engineering/benchmarks/candidate/arrow-rs-sort-sliced-list-only.md) and [checks](oss-engineering/reviews/arrow-rs-sort-sliced/round2/list-only.md)
- [Original four-type report](oss-engineering/benchmarks/candidate/arrow-rs-sort-sliced.md) and [ListView follow-up](oss-engineering/benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
- [Research index](oss-engineering/) and [contribution log](oss-engineering/portfolio/contribution-log.md)

This repository is separate from the upstream projects. The contribution log records
which proposals, if any, have actually been submitted.
