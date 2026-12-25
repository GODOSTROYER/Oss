# Working method for performance claims

Written 2026-12-25 (UTC). For the owner. Use it as a procedure: do the steps in order and keep the output of each.

**The standard.** A claim is ready when another person can repeat it, knows which inputs it covers, and knows which inputs get slower.

Every dossier in `../research/dossiers/` was checked by a second, sceptical reader (`*.verify.md`). Many claims became weaker. Section 9 lists them. They are the best teaching material here, because each mistake was made by someone who was trying to be careful.

## The procedure on one page

| Step | Do | Do not continue until |
|---|---|---|
| 1 | Write the claim as one sentence that could be false | It names the input, the operation and the measure |
| 2 | Pin the commit and record the environment | Someone else could check out the same code |
| 3 | Reproduce on unmodified code | You see the problem, plus a control that does not have it |
| 4 | Measure deterministic quantities | Two runs give the same number |
| 5 | Profile, to find the cause | You can point to the line |
| 6 | Run a null control | You know the noise of this machine today |
| 7 | Compare baseline and candidate, interleaved | You have several rounds, in alternating order |
| 8 | Remove the key part and rerun | The gain disappears |
| 9 | Look for inputs that get slower | You have tried to break your own claim |
| 10 | Write it up with ranges and limits | Every number has a file behind it |

---

## 1. State the claim so that it can fail

Weak: "Sorting lists is slow."

Usable: "`sort_to_indices` on a `List<Int64>` with 4 values per row, sorted as 128 slices, requests about 92 times the bytes of one sort of the whole array."

Decide in advance what result would prove you wrong. For this example: a FixedSizeList, which slices its child, should show no growth. It showed 1.00x (`../investigations/arrow-rs-hunt/results/sort.md`). That is a control, and it is what makes the claim convincing.

## 2. Pin and record

- [ ] Full commit id of the code under test, and whether the tree is clean (`git rev-parse HEAD`, `git status --short`)
- [ ] Compiler version, build profile, feature flags, allocator
- [ ] CPU, number of cores, memory, virtual or physical machine
- [ ] Load average before each run (`uptime`)
- [ ] The exact command
- [ ] Raw output saved in a file with a unique name

**Check that you test the code you think you test.** Print the version or path from inside the program.

- In `airflow-66158.verify.md` one script in the first attempt ran against an installed release instead of `main`.
- In `pinot-20465.verify.md` a setting was silently ignored, so the first run showed no effect.
- In `dagster-34675.verify.md` the environment had been left patched, so a new "before" run would have measured the fix.

This workspace's machine is described in `../benchmarks/environment/environment.md`. It is a shared virtual machine with 4 virtual CPUs. Hardware counters are not available. Treat all timings from it as indicative. Its `rustc` line shows the default toolchain; inside arrow-rs, `rust-toolchain.toml` selects 1.100.1.

## 3. Reproduce first

Reproduce on unmodified code before designing a fix. Use the smallest program that shows the problem. Always include:

- **The problem case.**
- **A control** that takes the same path but should not have the problem.
- **A size sweep.** Double the input several times. The growth pattern tells you more than any single time.

| When the input doubles, the cost goes up by | Likely growth |
|---|---|
| about 2 | linear |
| slightly more than 2 | n log n |
| about 4 | quadratic |

Example: `zip` on run-end-encoded arrays, which calls `extend` many times, went from 1.7 ms to 533 ms between 8,192 and 131,072 rows, 3.8 to 5.2 times per doubling (`../research/raw/C-arrow-rs-hunt.md`).

## 4. Deterministic measures first

Counts do not depend on machine load. Lead with them.

| Measure | How | Good for |
|---|---|---|
| Bytes requested, number of allocations | A counting global allocator, as in `../investigations/arrow-rs-hunt/src/main.rs` | Extra copies, oversized buffers |
| Peak live bytes | Same, tracking frees | Memory claims |
| Operation counts | Counter in a test copy: comparisons, rows scanned, calls | Growth pattern |
| Instructions | `valgrind --tool=callgrind` or `cachegrind` | Small CPU changes |

Subtract start-up cost by running the work once and eleven times, and dividing the difference by ten. `../investigations/arrow-rs-parquet-dict/icount.sh` does this.

**Limits of these numbers.** Know them before a reviewer tells you.

- **Bytes requested is not memory used.** One case requested 2,817 MiB, while the resident memory growth was the same 12 MiB as with the fix, on glibc (`arrow-rs-base64.md`, 3c).
- **Heap released is not memory returned to the system.** In `tokenizers-2927.verify.md` live heap fell from 1,215 to 17 MiB, but resident memory only from 962 to between 132 and 139 MiB.
- **Fewer instructions is not always less time**, and small differences can be artefacts. In `arrow-rs-parquet-dict` an 8.7% drop came from where the heap was placed, not from the change.
- **"Deterministic" must be tested.** Run twice and compare. Peak heap with four threads was not repeatable (`tokenizers-2927.verify.md`). A column called deterministic in `ballista-2674` was not strictly so.

## 5. Find the cause with perf

Hardware events do not work on this machine. Sampling on the software clock does.

```bash
# in your own copy of arrow-rs; the "profiling" profile keeps debug symbols
cargo bench -p arrow --features test_utils --bench sort_kernel --profile profiling --no-run
perf record -e cpu-clock -F 999 -g -- <printed benchmark binary> --bench --profile-time 10 '<filter>'
perf report --no-children     # time inside each function itself
perf report --children        # time including callees
```

These commands are assembled from arrow-rs `Cargo.toml` (`[profile.profiling]`), the Criterion manual and the sampling options used in the dossiers. They have not been run together in this form.

- `--profile-time` makes Criterion run the code without its analysis, so the profile is cleaner ([Criterion options](https://criterion-rs.github.io/book/user_guide/command_line_options.html)).
- If call stacks look broken, try `--call-graph dwarf`.
- A profile says where time goes. It does not say what a change will save. Two costs can overlap.

**Test the cause by removing it.** The parquet dossier said that a copy was "the largest single cause". The check removed each suspect separately. Keeping freed memory saved 92 ms. Removing the copy saved 88 ms. The two overlap, so no ranking was possible (`arrow-rs-parquet-dict.verify.md`, Problem 1).

## 6. Null control: how noisy is the machine?

Compare the baseline **with itself**, using the same method you will use for the candidate. Whatever difference you see is noise.

Real example from this workspace: the same unmodified benchmark program, run at the start and at the end of one session, gave **124 ms and then 77 ms** (`../investigations/arrow-rs-parquet-dict/results-criterion.txt`, "large values"). A 1.6x "improvement" with no code change.

Rules:

- [ ] Run the null control on the same day and machine, close in time to the real comparison.
- [ ] If the null control moves by X%, do not claim gains near X%.
- [ ] If it moves a lot, stop. Fix the machine or use counts only.

## 7. Compare baseline and candidate

### Interleave, and alternate the order

Do not run all baselines and then all candidates. Load, temperature and memory state drift over time, and the drift then looks like your change.

```text
round 1: baseline, candidate
round 2: candidate, baseline
round 3: baseline, candidate
...
```

Alternating matters as much as interleaving. In `ballista-2674.verify.md` one variant was faster in **12 of 12** pairs when the other always ran first. With alternating order this disappeared; at 64 outputs it was faster in **0 of 6**.

This workspace has scripts for it: `../benchmarks/scripts/interleaved.py` runs two criterion binaries alternately, swaps the order each round, uses a fresh results folder and records the load. `summarize.py` prints the median, the range and the ratio per round.

### How many repetitions

Enough that the answer stops changing. In `delta-kernel-3235.verify.md` three runs showed the candidate with **higher** peak memory. Thirty runs reversed the order (median 48.9 against 52.6 MB), with a spread far larger than the difference. The honest conclusion: do not claim a reliable peak reduction, and do not claim that there is none.

Practical start (a working rule, not a project rule): 6 rounds or more. If the ranges of the two sides overlap, do more rounds or make no timing claim.

### Which statistic

- Report the **median and the full range** over rounds.
- The minimum is useful for CPU-bound code on a noisy machine, but say that it is the minimum.
- Compute the ratio **within each round**, then take the median of the ratios.
- Say how many rounds agreed in direction, for example "slower in 7 of 7".

### Different binaries differ

Two builds can differ in speed for reasons unrelated to your change, such as code placement. In `vortex-12071.verify.md` a control that should not change moved 1.27 to 1.34 times between two binaries. Inside one binary the same control stayed at 0.98 to 1.02. Keep an unaffected benchmark in every comparison. If you can, put both variants in one binary.

### Criterion baselines

| Option | Meaning |
|---|---|
| `--save-baseline NAME` | Compare with NAME if it exists, then **overwrite** it |
| `--baseline NAME` | Compare with NAME, keep it. Fails if it is missing for a benchmark. |
| `--baseline-lenient NAME` | Same, but does not fail on missing results |
| `--load-baseline NAME` | Use a saved baseline as the new data, without running |

Source: [Criterion options](https://criterion-rs.github.io/book/user_guide/command_line_options.html).

```bash
git checkout <benchmark commit>   # contains the new benchmark, not the change
cargo bench -p arrow --features test_utils --bench sort_kernel -- "<filter>" --save-baseline before
git checkout <change commit>
cargo bench -p arrow --features test_utils --bench sort_kernel -- "<filter>" --save-baseline after
critcmp before after
```

`critcmp` is not installed on this machine. Its usage is on [its project page](https://github.com/BurntSushi/critcmp).

What criterion does not tell you:

- Its defaults (version 0.8.2, from its source code) are 3 s warm-up, 5 s measurement, 100 samples, 5% significance and a 1% noise threshold.
- "Performance has improved" means that two sets of samples differ. It cannot know **why**. A busy machine during one of the two runs is enough.
- One baseline run and one candidate run are a sample of one. Use the saved-baseline method for quick checks and for the summary that the project asks for. Use interleaved rounds for your own decision.

## 8. What arrow-rs reviewers ask for

From `CONTRIBUTING.md` ("Performance Improvements") and `AGENTS.md` ("Performance") at commit `11f2fdb6`.

| They ask | You prepare |
|---|---|
| Which benchmark does this target? | Name it. If none exists, add one as the **first commit**. |
| Which part gives the gain? | Remove that part, rerun, show that the gain is gone |
| Predictable and unpredictable input? | Constant lengths with all rows valid, **and** random lengths with random nulls |
| What gets slower? | A list with numbers, and whether real workloads hit it |
| Is it the smallest change? | Nothing tuned to the benchmark's data. Every constant has a reason. |
| Does `unsafe` pay? | A measured gain over the safe version, on the path callers use |
| Both x86-64 and aarch64? | Required if you tune a function in `arrow-bit-utils` |

What reviewers did in recent pull requests, as shown on the pages:

- [#12046](https://github.com/apache/arrow-rs/pull/12046), faster Parquet dictionary expansion, **closed without merging**. A reviewer showed that empty strings got slower (202 to 412 microseconds) and that the result kept more memory. The author then found very short values slower too, wrote that the end-to-end gain on Linux was "well short of what the `arrow_reader` benchmark suggested", and closed the pull request.
- [#12462](https://github.com/apache/arrow-rs/pull/12462), open: "do we have some benchmark numbers to show this is a performance improvement?" and later "the gains are smaller than i expected".
- [#7996](https://github.com/apache/arrow-rs/pull/7996), merged: the reviewer wanted tests or a benchmark, so that a later change would not undo the fix unnoticed.

Quotes came through a page-reading tool. Check the wording on the page before you repeat one.

Other communities ask for similar things. Calcite, from `calcite-7903.md`: "if you make measurements you have to show some variance bars" (Mihai Budiu), and "I need to ascertain whether a change is good for Calcite as a whole" (Julian Hyde).

### Input checklist for a kernel change

- [ ] Typical size (a batch of 8,192 rows), very small, and large
- [ ] No nulls, some random nulls, mostly nulls, all null
- [ ] Null rows with hidden values under them
- [ ] Constant lengths and random lengths; empty values
- [ ] Few distinct values and many distinct values
- [ ] Already sorted, random, reversed (for sorts)
- [ ] Whole array, and slices at the start, middle and end
- [ ] With and without `limit`
- [ ] **The case that already works well today.** It must not get worse.

## 9. How claims became weaker: worked examples

All files are in `../research/dossiers/`.

| Claim before checking | After checking | Lesson | File |
|---|---|---|---|
| Option A is safe for binary columns | 15 to 16% slower on small values, in 7 of 7 rounds | Test the case you listed as "not done" before recommending | `arrow-rs-parquet-dict.verify.md` |
| 228 to 111 ms | That was the uncompressed file. The issue uses snappy, where the gain is 23 to 30%. | Measure the reported configuration | same |
| arrow-rs is about 2x slower than the C++ reader | Largely an allocator difference. With glibc on both sides, arrow-rs was already faster. | Make the comparison equal | same |
| An in-kernel fix is needed | The new `minify` kernel already removes nearly all of the cost | Search for existing answers, including code merged this week | `arrow-rs-base64.verify.md` |
| Slice decoding is quadratic | True for bytes requested. True for time only in some sizes and allocators. | Say which measure is quadratic | `arrow-rs-base64.md`, 3b |
| 2.2x faster | 1.4 to 1.55x on the shape found in real files | Lead with the realistic case | `vortex-12071.verify.md` |
| Regresses in only one shape | Two more found: 1.4 to 2.2x and 1.3 to 2.3x slower | Combine operators, not only single ones | `pinot-20465.verify.md` |
| "Index" benchmark row | The query ran a scan, not an index | Check the executed plan | same |
| Memory held falls by 50% | Only 5% when 90% of the added files are pruned, with 53% more hash calls (from a model, not the real code) | Vary the property the fix relies on | `delta-kernel-3235.verify.md` |
| Lock contention costs 1% or less | Only for evenly spread keys. A simulation with skew went up to 75%. | Uniform random data hides contention | `ballista-2674.verify.md` |
| Quadratic to near constant | One function only. With existing nodes about 3x, and still quadratic. | Measure the whole call, from a realistic start state | `ray-63812.verify.md` |
| 8.03 s | A heavy schedule on every asset. A daily schedule took 0.44 s. | Do not use the worst case as the headline | `dagster-34675.verify.md` |
| 21 to 54% fewer calls | The range mixed two designs. The recommended one gave 0% at 32 s and about 21% at 60 s. | One number per design | `karpenter-3744.verify.md` |
| 3.4x less CPU for planning | About 2.8x when repeated. All counts matched exactly. | Counts survive, timings drift | `calcite-7903.verify.md` |
| Writes cost 1.3 to 1.5x more CPU before the fix | Confirmed, but one of three rounds showed almost no difference (55 against 50 ms) | A true claim can still be noisy. Report the round that disagrees. | `zarr-4293.md`, `zarr-4293.verify.md` |
| The first fix closes the ticket | It does not fix one of the forms in the report | Rerun every example in the issue | `spark-62350.verify.md` |

**The pattern.** The root cause was usually right. The size of the benefit, the range of inputs, and the claim "nobody else has solved this" were usually too optimistic. Check those three hardest.

## 10. How benchmarks mislead

| Trap | What happens | Defence |
|---|---|---|
| Allocator thresholds | By default glibc serves large requests with fresh pages from the kernel and small ones from reused memory. The limit starts at 128 KiB and moves ([mallopt](https://man7.org/linux/man-pages/man3/mallopt.3.html)). In the base64 case, 22 MiB went from 563 to 31 ms, but 88 MiB stayed at about 80 ms. | Test sizes on both sides of the limit, and a second allocator |
| Page faults | The first touch of fresh memory costs kernel time. It can look like a slow copy. | Count minor faults. Repeat with `MALLOC_MMAP_MAX_=0 MALLOC_TRIM_THRESHOLD_=4000000000`, as in `../investigations/arrow-rs-parquet-dict/results-allocator.txt`. Use this for diagnosis only, never for the headline. |
| Counting allocator changes the result | A wrapper adds work to every allocation. If it does not define `realloc`, Rust's default allocates, copies and frees every time. | Take final timings in a build without the wrapper |
| Warm-up | First runs include page faults, cold caches, file cache and, on the JVM, compilation | Discard a warm-up. Say whether the case is cold or warm. |
| Dead-code elimination | The compiler removes work whose result is unused | Pass inputs and results through [`black_box`](https://doc.rust-lang.org/std/hint/fn.black_box.html). It is a best effort, not a guarantee. Suspect any time that does not grow with size. |
| Setup inside the timed part | You measure data generation or dropping | Build inputs outside the timed closure, or use Criterion's `iter_batched` |
| Branch prediction | A small fixed input is learned by the CPU, so branches look free | Random data and larger inputs; compare with constant data |
| Everything fits in cache | A gather looks free at 4,096 rows | Include a size larger than the last-level cache. This machine reports 260 MiB of L3, shared with other virtual machines (assumption), so it is not typical. |
| Unrepresentative data | Uniform keys, identical objects, no nulls, one shape | Look at real files first. Say where the shape comes from. |
| Busy machine | Contention is hidden or exaggerated | Run one job at a time. Record the load. Do not build while measuring. |
| Shared files | Two jobs write to the same log or criterion folder. This happened in this workspace on 2026-12-25: a build wrote into another job's benchmark log and used its CPU while it was timing. | A unique output folder per run; check `ps` and `uptime` first |
| Microbenchmark only | A large kernel gain disappears in the full query | Measure one level up, or say that you did not |

## 11. Reporting

### Template

```text
Claim:       one sentence, with input, operation and measure
Code:        baseline commit / candidate commit
Machine:     CPU, cores, virtual or not, load during runs
Build:       compiler, profile, features, allocator
Counts:      baseline -> candidate (exact)
Timings:     median (min to max), rounds, order, paired ratio
Null control: baseline against itself
Cause:       which part gives the gain; result with that part removed
Slower:      inputs that lose, by how much, how likely in practice
Not tested:  list
Files:       raw results and commands
AI use:      what was generated, what you checked yourself
```

### Wording for noise

| Situation | Write | Do not write |
|---|---|---|
| Ranges overlap | "No difference that we can measure: median 5.2 ms (4.8 to 5.9) against 5.1 (4.7 to 6.0), 7 rounds" | "About 2% faster" |
| Clear and stable | "Faster in 7 of 7 rounds; paired ratio 0.71 (0.68 to 0.75)" | "Up to 32% faster" |
| Shared machine | "Counts are exact. Timings are from a shared virtual machine and only show the direction." | A table of milliseconds without comment |
| One round disagrees | "6 of 7 rounds faster; round 4 showed no change, cause unknown" | Leaving out round 4 |
| Not measured | "Expected from the code, not measured" | A number |

The numbers in this table are invented to show the wording. They are not results.

"Up to" is allowed only beside the typical value.

## 12. Never

- **Never report a number you did not measure.** If it is calculated or expected, say so.
- **Never choose the runs.** Report every round. If a run was invalid, say why and keep the file.
- **Never remove an outlier silently.** `hf-datasets-formatters.verify.md` reports one 88 s run whose cause was not found. That is correct practice.
- **Never mix configurations or designs in one range.**
- **Never quote a speed-up without its input.**
- **Never move from a kernel to a system.** Example: do not say that the sort change speeds up `ORDER BY` in DataFusion. Nobody has measured it.
- **Never present an emulation or a prototype as a patch.** The "fixed" numbers in `../research/raw/C-arrow-rs-hunt.md` are from an emulation outside the kernel.
- **Never tune a constant until your benchmark looks good.**
- **Never say "no regressions".** Say which inputs you tested.
- **Never let a tool's summary replace reading the raw results.** You must be able to defend each number yourself.

## 13. Before showing results to anyone

- [ ] The baseline commit is still current, or I say how old it is.
- [ ] I ran the exact commands from the write-up in a clean copy.
- [ ] Every number can be found in a saved file.
- [ ] A null control and an unaffected control are included.
- [ ] I searched for an existing fix, setting or kernel that gives the same gain.
- [ ] I tried to break the claim, and I list what I tried.
- [ ] The slower inputs are in the text, not only in the raw data.
- [ ] Tests pass, and at least one test fails without the change if behaviour changed.
- [ ] AI help is disclosed.
- [ ] The owner has read all of it and approves. Every public step is taken by the owner personally.

Checked on 2026-12-25 against the workspace sources.
