# Airflow · Refresh retained serialized Dags after an in-place write

**Earlier comparison for draft 76706** · [Standalone patch and tests](model-refresh.diff) · [Replay](replay.sh) · [Probe](probe.py) · [Saved checks](checks.log)

**Use the [draft-specific feedback](review-76706/) for review.** The
[existing draft](https://github.com/apache/airflow/pull/76706) already
passes the four original tests below. Keep this standalone implementation
for comparison with the two cache invalidation strategies. It is excluded
from the selected patches.

This patch fixes a stale read in `SerializedDagModel.data`. It applies independently
of the task endpoint optimization, the log masker and
[PR 80068](https://github.com/apache/airflow/pull/80068) by aashish254.
It changes two files. Neither appears in that PR.

## Original draft for comparison

**Fix stale task data after refreshing a serialized Dag**

A session can keep a serialized Dag row while `write_dag` updates its payload
in place. Refreshing the row updates the mapped columns. The cached Python
dictionary can still describe the old task owner or file location. The latter
can happen on a bundle move that preserves both the version ID and Dag hash.

Read uncompressed data from the mapped column. For compressed data, keep
the decoded dictionary alongside the exact bytes object it came from.
Reloading different bytes invalidates that dictionary, even when the hash
stays the same. Repeated reads of the same bytes still reuse the dictionary.

The four added SQLite tests fail on the original code and pass with the
patch. They exercise a changed task owner and a same-hash move in both
storage formats. An additional check with a separate writer also covers
expiration and switches between raw and compressed data.

##### Was generative AI tooling used to co-author this PR?

- [X] Yes, OpenAI Codex (GPT-6)

Generated-by: OpenAI Codex (GPT-6) following [the Airflow guidelines](https://github.com/apache/airflow/blob/main/contributing-docs/05_pull_requests.rst#gen-ai-assisted-contributions)

## Results

The same patch applied to all three revisions. Each CSV contains 16 checks.
The counts below show how many reads returned the new value, before and
after applying this patch. The three revisions share the same two files.

| Airflow revision | Samples | Reloaded row | Next latest read | Previously warm cache |
|---|---|---:|---:|---:|
| [Main `652d7267`](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f) | [Before](records/main-before.csv) · [After](records/main-after.csv) | 0 → 16 | 16 → 16 | 16 → 16 |
| [PR base `b7dc9ed9`](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1) | [Before](records/base-before.csv) · [After](records/base-after.csv) | 0 → 16 | 16 → 16 | 16 → 16 |
| [PR head `03a2ae58`](https://github.com/apache/airflow/tree/03a2ae587f94092ebec7bd076781618143d939d3) | [Before](records/pr-before.csv) · [After](records/pr-after.csv) | 0 → 16 | 0 → 16 | 8 → 8 |

The [expanded run](checks.log) passed all four selected Airflow test files
on each patched revision. The totals overlap with the focused tests above.

| Patched checkout | Serialized Dag | Dag bag | API helper | Task routes | Total |
|---|---:|---:|---:|---:|---:|
| Main | 108 | 45 | 7 | 21 | 181 |
| PR base | 108 | 41 | 7 | 21 | 177 |
| PR head | 108 | 50 | 7 | 21 | 186 |

Early runs omitted the example timetable or the `mocker` fixture. The
full replay enables the example plugin and loads pytest-mock explicitly.
Three existing tests on unmodified main reproduced every distinct warning
from the patched main suite. The [separate diagnostic](#separate-test-for-pr-80068)
is outside these totals.

The [probe](probe.py) combines two changes, two ways of reloading a row and
four storage transitions. `0` means raw and `1` means compressed. It checks
the task owner through the task route directly and file location through
the Dag bag. Each case has two independent cache histories.

- An empty bag first reads the retained row. The next session requests the
  explicit version, then the latest Dag. The retained, first latest and
  explicit reads all returned old values before the patch and new values
  after it. A new bag in a new session always returned the new value.
- Another bag loads the Dag before the write. On PR 80068 this bag still
  serves the old file location on all eight same-hash moves. That cache
  returns the earlier Dag without reading `SerializedDagModel.data`.
  This is a separate question for the PR author.

For each group of eight reads of a refreshed row, the corrected code
decompressed a compressed payload once and a raw payload zero times.
A reload that supplies a different bytes object can require decoding again
even when its contents match. The cached pair keeps the old bytes and
decoded value until the next read or until the model is released. A session
must reload the payload columns to observe an external write.

[PR 78854](https://github.com/apache/airflow/pull/78854) changes an adjacent
deserializer. The patch also passed `git apply --check` on the two files at
[`273dc63e`](https://github.com/apache/airflow/tree/273dc63ec3fe73edc6c4484fd9b9175286ed42dc).
That check covers patch applicability only.

## Separate test for PR 80068

[This test-only patch](discussion/prewarmed-move.diff) exercises the second
cache history in isolation. It uses three fresh sessions. The first primes
a long-lived Dag bag. The second moves a Dag without task instances to a
different bundle and updates the file path. The third confirms the version
and hash stayed constant, reads `moved.py` directly from the database model,
then asks the warm bag for the same Dag.

The [test outcomes](discussion/prewarmed-move.log) show `first.py` from
the PR's warm cache. This failure is expected on the PR with or without
the model fix. On main and the PR base the test passes in both cases.
Keep this diagnostic separate from the proposed model patch.
The [PR-only supplement](../warm-path/) fixes the warm latest lookup
and includes tests for moves with identical timestamps.

To reproduce the example in an Airflow development checkout of the PR
head, set `PACKAGE` to the absolute path of this directory. From that
checkout run the following with the project's test database prepared.

```bash
git apply --check "$PACKAGE/discussion/prewarmed-move.diff"
git apply "$PACKAGE/discussion/prewarmed-move.diff"
uv run --project airflow-core pytest -q \
  airflow-core/tests/unit/models/test_dagbag.py::TestDBDagBag::test_latest_lookup_follows_same_hash_bundle_move
```

## Replay

Run the [offline checker](check.py) in this directory with Python 3.10+
to validate all 96 CSV records, including the stale controls.

```bash
python3 -B check.py
```

For a fresh SQLite run, use Linux, Git, Bash, uv, Ruff and OpenSSL.
Prepare an Airflow test environment and set `UV_PROJECT_ENVIRONMENT`
to its absolute path. If Ruff is installed separately, set `RUFF_ENV`
to that environment's absolute path. The recorded run used Python 3.12.14,
SQLAlchemy 2.1.10, SQLite 3.53.1, pytest 9.2.0, pytest-asyncio, pytest-mock,
pytest-timeout and pytest-unordered. The dependencies were installed for
Airflow Core 3.4.1 and Task SDK 1.4.1 with the standard and Git providers
and the Kubernetes Python client.

The two input checkouts must contain the indicated Git objects. The second
contains the PR head and its parent. Both arguments can point to the same
repository. The script reads the commits directly, exports the relevant
source trees and uses a new database and source overlay for each variant.
Run from this directory. Set `FULL=1` to include the complete four test
files for each patched revision.

```bash
set -euo pipefail
scratch=$(mktemp -d)
git init -q "$scratch/airflow"
git -C "$scratch/airflow" fetch --no-tags --depth=2 https://github.com/apache/airflow.git \
  652d726721ae359dbdaa91e7cbc368ea23fa229f \
  03a2ae587f94092ebec7bd076781618143d939d3
FULL=1 bash replay.sh "$scratch/airflow" "$scratch/airflow" "$scratch/results"
```

The runner checks source hashes before extracting selected fixtures from
`devel-common`. It uses the pinned core and SDK files with `uv run --no-sync`.
These checks cover SQLite outside Breeze. They leave upstream CI,
PostgreSQL and MySQL unverified.
