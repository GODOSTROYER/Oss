@@CRITERION_READING@@
All 40 sliced comparisons favored the patch. Even the smallest reduction was over 98%.
The four compact controls have paired median changes from −1.6% to +18.3%, and each
bootstrap interval crosses 1. For example, the constant-length compact ListView was slower
in seven rounds, but individual changes ranged from −35.3% to +63.4%. This run cannot
establish that compact sorting is free of regressions.

@@VARIANT_READING@@
On the random-length ListView, looking up only valid rows added 19.7 instructions per row.
Scanning the two buffers directly brought that to 12.8. Reading the buffers as slices
brought it to 7.1. For List, the corresponding accessor change saved about three instructions
per row. The final tables above show why the compiler settings matter.

@@HARNESS_READING@@
One-row List sorts were slower in every paired round. The medians were 0.17 and 0.22
microseconds per call. Tiny ListView medians increased too, with wider variation. A scattered
view retained almost the entire child and saved only 0.07% in requested bytes. Even the
direction of its small timing difference depends on how the rounds are summarized.

@@MINIFY_READING@@
On this revision, precompaction avoids ranking the parent's hidden values. For the Int64
case, the baseline with `minify` requested 610,888 bytes across 13 allocations against
461,860 bytes across seven allocations for the patch sorting directly. Both are far below
the unmodified kernel on the slice. No consistent time advantage over precompaction follows
from these measurements. Arrow subsequently changed `minify` in
[#12896](https://github.com/apache/arrow-rs/pull/12896).

@@SLOWER_LIST@@
- A nonempty input with a positive or absent limit now gets a child slice. On an ordinary
  unsliced Int64 List this adds one allocation and 112 requested bytes. For one row the
  default build executes about 20% more instructions for List and 21% more for ListView.
- In 4,096 unsliced rows of random-length Int64, the instruction count increases by 0.26%
  for List and 0.61% for ListView in the default build. With one presorted value per row
  those increases reach 4.05% and 10.66%. A one-codegen-unit build raises the latter to 21.08%.
- The extra ListView scan and empty-row handling remain even when gaps or nonempty null
  rows stretch the range across the whole child. A view from a gather can have this shape.
  The [mixed-row experiment](arrow-rs-sort-sliced-follow-up.md) measures the cost of
  unpredictable empty rows that instruction counts alone miss.
- Splitting a contiguous List into 128 slices reduced total requested bytes
  from 2,697,414,656 to 29,418,072. There were 896 allocation requests with the patch
  versus 768 without it. The saving comes from the size of those requests.
