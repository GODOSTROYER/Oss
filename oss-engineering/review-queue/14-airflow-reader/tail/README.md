# Airflow · Copy the last incomplete line once per read

[Regression](test.diff) · [On main](once.diff) · [On PR 80165](on-80165.diff) · [Counts](counts.csv) · [Test record](checks.log)

[PR 80165](https://github.com/apache/airflow/pull/80165) carries the
search offset between reads of one long record. This solves the repeated
prefix scan in the original investigation. A different cost remains when
one read contains many records. After each newline, the reader slices
off a new copy of everything left in the buffer. It only needs to do that
once, after delivering the complete records.

The [test](test.diff) seeds 192 lines and a partial tail in 708 bytes.
It counts the lengths of the bytearray slices, checks the records byte
for byte and sends EOF twice. With the test alone, main and the PR each
sliced 68,832 bytes before EOF. Both fixes limit these slices to at most
the seed length. Each delivered line still gets its own bytearray.

## Choose one target

| Checkout | Apply in order | Test only | With the fix |
|---|---|---:|---:|
| [Main f458d605](https://github.com/apache/airflow/tree/f458d6055395772550d19703b51e67251ab05799) | [Test](test.diff), [once](once.diff) | 21 passed, 1 failed | 22 passed |
| [PR head 9edde6f7](https://github.com/apache/airflow/tree/9edde6f7d28a1afd70ce1e2ee2044e9fa4cb86f9) | [Test](test.diff), [follow-up](on-80165.diff) | 22 passed, 1 failed | 23 passed |

The PR follow-up preserves the author's scan cursor and additional test.
Use it for discussion with the author. The main adaptation isolates the
copy change on its own. The older [combined change](../change.diff)
is for comparison only. The file-level checks in the portfolio use an
earlier main commit with the same two input files.

Each pytest run included three [real socket cases](../current/socket_cases.py).
A separate [differential run](../equivalence.py) matched 22,500 traces
against each corresponding baseline. It covers exceptions, early stops,
retries and EOF using controlled socket events. The cursor is local to a
call, so a callback interrupted before it returns leaves the previous
buffer available on retry.

## Separate scanning from copying

The [probe](../probe.py) counted search spans and bytearray slices using
4 KiB reads. Each short record was 200 bytes including the newline.

| Version | Slices for 20,000 records | Search for 20,000 records | Search for one 8 MiB line |
|---|---:|---:|---:|
| Main | 48,867,712 | 4,093,696 | 8,594,128,896 |
| Main and copy fix | 8,093,696 | 4,093,696 | 8,594,128,896 |
| PR 80165 | 48,867,712 | 4,000,000 | 8,388,608 |
| PR 80165 and copy fix | 8,093,696 | 4,000,000 | 8,388,608 |

Counts are bytes. The search metric ends at each delimiter. The slice
metric includes bytes read and passed to the consumer. Both long-line
cases have identical slice counts across builds. No timing or peak
memory improvement follows directly from these counts. The reader
still buffers whole lines. This does not establish a fix for intermittent
log loss in [issue 66158](https://github.com/apache/airflow/issues/66158).

## Replay

Use the [prepared SDK environment](../current/README.md#replay). The
local Airflow repository must contain both commits listed above. From
this directory, use a new output directory outside the checkout.

```bash
scratch=$(mktemp -d)
bash replay.sh "$AIRFLOW_CHECKOUT" "$scratch/results"
cmp counts.csv "$scratch/results/counts.csv"
python3 -B check.py
```

The [runner](replay.sh) exports both snapshots, verifies the source
hashes, loads the upstream logging fixtures, checks both expected
failures and compares the selected test IDs. It runs Ruff against the
changed files. The [checker](check.py) computes all 12 pairs of byte
counts independently from read and record sizes. The final command
works offline without an SDK installation.
