# Current Airflow log field checks

The [log field patch](../log-fields.diff) applies unchanged on
[Airflow 652d726](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f).
This run used the shared package alone. The task-read and socket-reader
changes were absent.

Between the [original revision](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1)
and the checked revision, the only changes to the two touched files were
the [new whole-name rule](https://github.com/apache/airflow/blob/652d726721ae359dbdaa91e7cbc368ea23fa229f/shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py#L86)
for `extra_credential` and [two test cases](https://github.com/apache/airflow/blob/652d726721ae359dbdaa91e7cbc368ea23fa229f/shared/secrets_masker/tests/secrets_masker/test_secrets_masker.py#L915)
for that name and `extra__trino__extra_credential`. Both names are outside
the six cached log fields.

| Shared masker suite | Passed | Failed | Expected failure |
|---|---:|---:|---:|
| Base | 221 | 0 | 1 |
| Only the tests from the patch | 221 | 3 | 1 |
| Full log field patch | 224 | 0 | 1 |

The [recorded checks](results.log) include source and test hashes,
the three added tests, and both new upstream cases. The three failures
were the two normalizer call-count checks and the check of which keys are
cached. The existing traceback-source test remained an expected failure
throughout. The [coverage check](check_lines.py) exercised all 22 changed
executable lines and missed no branches starting on changed lines.

The [synthetic record check](records.py) counted 384 non-word substitutions
before and 12 after for 32 records with six standard fields. A control with
512 distinct names needed 1,024 substitutions in both versions. Both builds
redacted the two newly recognized keys directly and inside `event`. The check
also exercised merge, a registered value, an in-place configuration edit and
reset. The [comparison](../mask_equivalence.py) matched 118,000 decisions,
redactions and merges over 2,000 changes to settings.

The checks used synthetic data on the shared implementation. They do not
measure end-to-end log throughput. Pytest reported three warnings. The
focused setup omits the full development plugin, so pytest did not
recognize `forbidden_warnings` or `enable_redact`. A pre-existing class
fixture triggered a deprecation warning.

## Replay

Use a local Airflow Git checkout containing the revision above, an absolute
scratch directory and [the prepared test environment](../README.md#replay).
The run used Python 3.12.14, pytest 9.2.0 and coverage.py 7.18.1.
Set `COVERAGE_PATH` to a directory containing the coverage package if that
package is separate from the environment. The [runner](replay.sh) extracts
the relevant project files from Git into scratch directories and uses
`uv run --project shared/secrets_masker` with the extracted sources.
No network access is needed if the local clone has the objects.

```bash
export AIRFLOW OUT UV_PROJECT_ENVIRONMENT
bash replay.sh
```
