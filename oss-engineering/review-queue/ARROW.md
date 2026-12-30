# Arrow Rust · Eight contributions in one checkout

[Selected patches](SELECTED.md) · [Test totals](arrow-suites.csv) · [Individual outcomes](arrow-tests.json.gz) · [Replay](arrow_replay.sh)

All eight changes applied together on [Arrow Rust 709214ce](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7).
The 10 diffs change 13 files. The workspace test run passed **9,655 tests**
with 34 ignored and no failures. All 34 ordinary Rust tests added in
the selected diffs ran and passed. Those 34 passes are included in the total.

| Cargo target type | Targets | Passed | Ignored |
|---|---:|---:|---:|
| Unit tests | 34 | 7,657 | 17 |
| Integration tests | 19 | 1,252 | 1 |
| Documentation tests | 28 | 746 | 16 |
| **Total** | **81** | **9,655** | **34** |

The [workspace summary](arrow-suites.csv) breaks down the ignored cases by
target. The [compressed record](arrow-tests.json.gz) preserves the test names
and statuses with identifiers for the commit, lockfile, submodules and patches.
The [checker](arrow_checks.py) validates these inputs and totals. It rejects
incomplete targets, duplicate names and missing new tests.

## What ran together

| Rank | Change | Independent check |
|---:|---|---|
| [1](arrow-current/) | Sort sliced List and LargeList arrays using the visible child span | Two release builds compared sort indices for 400,000 cases. ListView remained a control. |
| [11](11-parquet/index/) | Defer the dictionary index buffer until needed | 18,430 decoder paths, including early skips and a malformed trailing run |
| [17](17-base64/engine/) | Reserve decode capacity by output groups | Public array kernels compared with row-by-row decoding on main, PR 12910 and both adaptations |
| [18](18-listview/) | Concatenate sliced ListViews using the referenced span | Sliced, repeated and overlapping views |
| [19](19-run-ends/) | Extend run-end encoded arrays over a bounded range | Slices crossing runs and offset boundaries |
| [20](20-union/) | Bound dense union child encoding to the relevant spans | Encoded row bytes and dictionary children |
| [21](21-dictionary/) | Avoid full dictionary evaluation for sparse scalar comparisons and LIKE | Predicate results, including nulls |
| [22](22-casts/) | Reduce retained binary storage in casts | Cast results and retained bytes |

The independent checks have their own baselines and limits. They are
separate from the totals above. The older Arrow sorting report and the
per-package counts share tests with this workspace run.

The [pull request comparisons](arrow-current/compat/) check five upstream
branches and two conditional adaptations. They use different commits and
are excluded from the workspace total.

## One dataset through eight changes

The [integration program](arrow_pipeline.rs) wrote three in-memory Parquet
files with dictionary data, nulls and different page limits. It verified the
dictionary metadata and read the files both in full and by offset and limit.
Each full read had 4,096 records. The program decoded Base64, converted
the labels to byte views and derived sortable List and LargeList rows.

For each window it compared the order with a reference sort, checked
ListView concatenation against the original lists, inspected run values
and validated dictionary predicates. Dense union rows had to agree with
the corresponding full-column row bytes, including after a round trip.
Fixed-size binary identifiers had to retain their original row numbers.
[All 12,288 full rows and 450 selected rows across 54 windows matched](arrow-pipeline.log).
The views overlap. The 450 observations reuse records in the three files.

This program checks interoperability on one synthetic dataset. Individual
probes cover the allocation limits, malformed input and performance
tradeoffs. A successful build gives no throughput guarantee.

## Reproduce

The run used Linux x86-64, Rust 1.101.0 with Clippy and rustfmt, typos-cli
1.53.0, Python 3.12.14 and PyArrow 27.0.0. Use an interpreter with
development libraries and PyArrow available. The source checkout must
contain the recorded commit. The script copies both fixture repositories
from that checkout if available, otherwise Git may fetch them.

| Input | Identifier |
|---|---|
| Cargo.lock, SHA-256 | `c672ca6cea3ca00800723eae80a20ad8fda52c55cdb59d1eddf2387532cae197` |
| testing | [735ae712](https://github.com/apache/arrow-testing/tree/735ae7128d571398dd798d7ff004adebeb342883) |
| parquet-testing | [3acde705](https://github.com/apache/parquet-testing/tree/3acde70509f990c4ddfe34bf3ab05890657e766c) |

Run in this folder with `ARROW` set to the local repository and `OUT`
pointing to an existing parent directory outside it. The output path
`$OUT/combined` must be new.

```bash
# Saved outcomes only, no compiler or checkout required
python3 -B arrow_checks.py
python3 -B -m unittest test_pick test_arrow_checks

# A clean export, build, tests, strict lint and integration run
bash arrow_replay.sh "$ARROW" "$OUT/combined"
```

Append `--prepare-only` to stop after verifying the combined checkout.
The full script checks formatting and spelling, runs
`cargo test --locked --workspace --no-fail-fast` with default features,
then uses Clippy across the workspace with all targets, all features and
warnings treated as errors. These checks passed. The script compares
test names and outcomes with the saved record and runs the integration
program separately. It does not exercise every feature combination,
platform, benchmark or upstream CI job.
