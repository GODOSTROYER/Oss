# Dagster · Validate common cron freshness policies without sampling ticks

**Ready for owner review** · [Change](change.diff) · [Tests](checks.zip) · [CPU samples](measurements.json) · [Investigation](../../research/dossiers/dagster-34675.md)

**Original source** · dagster-io/dagster [b1e8728e8b179686b32b94b3b5850f93ae5891bc](https://github.com/dagster-io/dagster/tree/b1e8728e8b179686b32b94b3b5850f93ae5891bc)

[The replay on f368dc5f](current/) passed 354 tests, including all 16 local
gRPC evaluator cases. Without the change, six freshness tests reproduced
the extra sampling. An independent calendar check matched all 12 serialized
UTC policies and six error messages across six schedules.

[PR 33952](current/cron33952/) would replace the engine and remove
two names this patch depends on. It still samples intervals through
a new native API. Remeasure that code before considering a port.

The [additional UTC check](bounds/) matched exact gaps for 49,345
daily schedules. Of 25 sampled calendars, the bound matched 21 minima and
was conservative for four. Six more expressions used the original path.

## Draft for discussion

**Avoid sampling cron ticks when the freshness deadline is provably far enough away**

Repeated repository loads reconstruct cron freshness policies. Each construction can
sample up to 1,000 ticks to validate the duration. For a common five-field schedule
the sorted hour and minute fields give a lower bound on the UTC interval. Include
the gaps across the hour and midnight. Treat every day as active because removing
days can only increase the minimum gap. Accept only durations that fit this bound.
For larger durations and unsupported expressions, retain the existing sampler and
its diagnostics. Copy and deserialization still validate the policy. Raw
`replace` bypasses the custom constructor, which lets the tests create an
invalid stored policy and verify that deserialization rejects it.

AI assistance was used for the implementation, tests, benchmarks and draft.

## Verified locally

- The [patch](change.diff) includes a regression that counts calls into the iterator.
  Six examples fail on the original code. The patched freshness module passed
  33 tests. The cron iterator and fixed-minute utilities passed another 262. Ruff
  0.17.7 accepted the three touched files. See the separate logs in [checks.zip](checks.zip).
- The [probe](probe.py) serializes a six-asset repository snapshot, then measures
  the same deferred snapshot decode used by the client. In six alternating pairs
  the median CPU time for a snapshot with six identical daily policies went from
  47,139 to 919 microseconds. With six distinct twice-daily policies it went from
  683,250 to 848 microseconds. Both took less CPU in every pair.
- The seven-day policy deliberately falls back. It cost more in three pairs.
  Time-window policies also moved in both directions. The samples measure local
  construction and decoding, excluding gRPC, serialization and daemon refresh.

The [time-zone replay](timezones.py) passed on both source trees. Six
policies constructed at the limit and survived serialization. Adding one
microsecond produced identical errors. The dates cover both New York
clock changes, Lord Howe, Kathmandu, Apia and Chatham. The pinned code
samples in UTC even for zoned policies. Both versions accepted 24 hours
at 02:00 where sampling in local time returned a minimum of 23 hours in
New York and 23½ hours on Lord Howe. This remains a limitation of the
existing validation rule.

**Owner decision.** This addresses repeated validation work. The [reported cache
growth](https://github.com/dagster-io/dagster/issues/34675) has a wider scope.
The patch leaves croniter's cache intact and establishes no process memory bound.
[PR 34679](https://github.com/dagster-io/dagster/pull/34679) targets timestamp retention.
[PR 34478](https://github.com/dagster-io/dagster/pull/34478) may reduce duplicate objects
and [PR 33952](https://github.com/dagster-io/dagster/pull/33952) changes tick generation.
Recheck all three before estimating the benefit on a newer checkout.
Ask whether a separate performance change is useful. Review the UTC assumption
against the existing call without an explicit timezone, the midnight wrap, the
special-date fallback and the timezone-specific tests before proposing it.

## Replay

Use the [checkout instructions](../README.md#replay) with `BASE`, `AFTER` and
`CASE`. Use a Dagster test environment with IANA time-zone data and the shared `OUT` directory. The recorded run used Python 3.12.14,
the 1.13.35 Dagster, shared and pipes dependency set, pytest 9.2.0 and the
three local source directories first on `PYTHONPATH`. The focused tests do
not start the full integration fixture stack.

```bash
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 DAGSTER_RECORD_DEFENSIVE_CHECKS=true
modules() {
    local p="$1/python_modules"
    printf '%s' "$p/dagster:$p/libraries/dagster-shared:$p/dagster-pipes"
}
PYTHONPATH="$(modules "$BASE")" python -B "$CASE/timezones.py" base > "$OUT/zones-base.log"
PYTHONPATH="$(modules "$AFTER")" python -B "$CASE/timezones.py" after > "$OUT/zones-after.log"
cmp "$OUT/zones-base.log" "$OUT/zones-after.log"
suite="$AFTER/python_modules/dagster/dagster_tests"
# The first invocation is the negative control. Expect six failures.
PYTHONPATH="$(modules "$BASE")" python -m pytest -q -o addopts= --import-mode=importlib \
  --confcutdir="$suite/freshness_tests" "$suite/freshness_tests/test_internal_freshness.py"
export PYTHONPATH="$(modules "$AFTER")"
python -m pytest -q -o addopts= --import-mode=importlib --confcutdir="$suite/freshness_tests" \
  "$suite/freshness_tests/test_internal_freshness.py"
python -m pytest -q -o addopts= --import-mode=importlib --noconftest \
  "$suite/utils_tests/test_cronstring.py" "$suite/scheduler_tests/test_cron_string_iterator.py"
python "$CASE/../paired.py" "$OUT/dagster.json" \
  "env PYTHONPATH=$(modules "$BASE") python $CASE/probe.py" \
  "env PYTHONPATH=$(modules "$AFTER") python $CASE/probe.py" --cpu 3
```
