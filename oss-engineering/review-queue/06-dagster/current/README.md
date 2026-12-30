# Dagster cron validation on f368dc5f

The existing `change.diff` applied unchanged to [f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12](https://github.com/dagster-io/dagster/tree/f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12). [The checks](checks.log) record file hashes, source imports and the 14 paths changed since the previous pin. All files exported for this replay were unchanged. Running the proposed freshness tests on the original source produced exactly six failures. Each case sampled twice despite the expected shortcut. After the patch, all 33 passed. Both runs emitted five preview warnings.

The patched build passed **354 native tests** across five selections. Alongside the 33 freshness tests, it passed 262 cron utility and iterator tests, eight schedule tests, 35 asset snapshot tests and all 16 freshness evaluator tests. The evaluator module started local gRPC code locations. Three snapshot cases emitted Dagster’s beta warning for backfill policies. Ruff checked formatting and lint on all three patched files.

## What happens above the conservative bound?

[The six-calendar check](edges.py) fixes the UTC clock and compares complete serialized policies and exception messages. Monday deadlines are seven days apart, and first-of-month deadlines can be as close as 28 days. For Friday-only deadlines at 00:00, 00:59, 23:00 and 23:59, the daily bound is one minute. The next active midnight falls a week after Friday began, so the shortest actual gap is 59 minutes.

For each of those three schedules the probe accepts the computed bound, one microsecond above it and the actual sampled minimum. Only the first can bypass sampling. It also checks third Tuesdays, month ends and a January-only schedule, which always use the sampler. Each schedule rejects a duration one microsecond above the sampled minimum.

Across the two builds, [the 12 serialized policies and six error messages](policies.log) matched byte for byte. Sampling calls fell from 30 to 24, accounting for construction and deserialization of the three safe policies. The separate daily probe matched all 49,345 enumerated gaps. Of 25 sampled calendars, 21 bounds were tight and four conservative. Six expressions deferred to the existing sampler.

Validation still uses UTC. The time-zone replay reproduced the existing acceptance of 24 hours across transitions where local sampled minima were 23 hours in New York and 23½ hours on Lord Howe. These checks cover validation behavior. They do not measure process memory or establish that croniter cache growth has been resolved.

## Independent calendar check

[The calendar checker](calendar_check.py) enumerates real dates for the six
UTC schedules for a full 400-year Gregorian cycle, plus January 2400 to
include the wraparound. It constructs occurrences directly from weekdays,
month boundaries and clock times using the Python standard library. The
result matches the [12 serialized policies and six error messages](policies.log)
exactly. This checks those six examples. It does not implement a cron parser
or cover daylight saving.

```bash
python3 -IB calendar_check.py | diff -u policies.log -
```

## Replay

Use a Git clone containing the commit, the `06-dagster` review directory, IANA time-zone data and the Dagster test dependencies. This run used Python 3.12.14, the Dagster, Dagster Shared and Dagster Pipes 1.13.35 dependency set, pytest 9.2.0, pytest-asyncio 1.5.0 and Ruff 0.17.7. The script creates a temporary Git index and exports the selected source including all three packages. It checks imports and does not switch the checkout. Local gRPC sockets are needed for evaluator tests.

From this directory, choose a fresh output path outside any Git tree.

```bash
checkout=/path/to/dagster
case_dir=/path/to/06-dagster
scratch=$(mktemp -d)
bash replay.sh "$checkout" "$case_dir" "$scratch/run"
```

The output directory keeps the complete test logs and both sides of each policy comparison. Earlier CPU samples belong to the original checkout. AI assistance was used for these checks and documentation.
