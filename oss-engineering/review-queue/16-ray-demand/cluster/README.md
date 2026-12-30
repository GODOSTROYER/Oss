# Ray scheduler replay with local cluster demand

[Rank 16](../) · [Rank 23](../../23-ray-groups/) · [All outputs](results.log)

A fresh, single-node Ray runtime reported 24 pending one-CPU tasks and four
`STRICT_SPREAD` placement groups, each containing two one-CPU bundles.
Both changes preserved scheduling decisions across six queue states and
three worker limits. These counts show work during one scheduler call.

| Worker cap with the full queue | Workers requested | Unmet tasks | Infeasible gangs in v2 | v1 `_fits` calls, base → patched | v2 deep node copies, base → patched |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 8 | 0 | 0 | 258 → 46 | 30 → 22 |
| 2 | 2 | 24 | 0 | 90 → 17 | 18 → 10 |
| 1 | 1 | 20 | 4 | 88 → 42 | 6 → 6 |

With two workers all eight group bundles fit before regular tasks. With
one worker every group fails the spread requirement and four regular
tasks fit. V1 omits unplaced strict groups from its returned residual,
marked `-` in the log. The groups-only case at cap one requested zero
workers in both versions. V2 deep copies also stayed unchanged for the
tasks-only cases.

## Reproduce

Activate the CPython 3.12 environment in [RAY.md](../../RAY.md). From this
directory on Linux, run with a clean source directory in `BASE` and a
short temporary path for Ray's Unix sockets.

```bash
set -euo pipefail
bash replay.sh "$BASE" recorded | diff -u results.log -
TMPDIR=/tmp bash replay.sh "$BASE" fresh | diff -u results.log -
```

`recorded` uses [the compressed JSON fixture](trace.json.gz) without
starting a cluster. `fresh` starts a new local Ray session with a
zero-CPU head, checks for a loopback node address and disables usage
reporting. [The capture](capture.py) queries the Global Control Store
when idle, after task submission, after group submission, after reducing
the queue to 11 tasks and two groups, after cancelling all remaining
tasks and after removing all groups. An earlier attempt to retain seven
tasks still reported ten after 60 seconds. The replay sets the pending
lease limit to ten and keeps the intermediate count above it.

The fresh run matches the fixture byte for byte after normalizing group
IDs and order and removing producer metadata. It feeds the original
pending requests, gang requests and placement-group records to the
schedulers. The fixture run gave identical output. [The probe](probe.py)
checks bundle contents, anti-affinity labels, launch plans, residuals,
v2 cluster totals, infeasible requests and input preservation. Each
decision runs first without counters, then with `_fits` or CPython's
`copy._reconstruct` instrumented. The latter counts deep reconstructions
of `SchedulingNode` objects. The replay requires fewer operations for
both patches at cap 64 on the full queue.

## Scope

The cluster generated the pending work. Each scheduling decision starts
separately with no workers and one hypothetical four-CPU worker type.
V1 uses the monitor's `parse_resource_demands`, a zero-CPU head stub and
upscaling speed 64 to avoid throttling. V2 uses no current instances.
No workers were provisioned. These are operation counts, with no
wall-time, multi-host or cloud-provider claims.

[All six touched files](sources.sha256), three production modules and
three tests, matched between [the wheel pin](https://github.com/ray-project/ray/tree/b0190aefc5fe90096a76fa2a5ed05464aab42206)
and [the checked master snapshot](https://github.com/ray-project/ray/tree/81b15752d806b82afeb994e14b750aff350af7e8).
The recorded replay used the pin and the fresh replay used the matching
master files. [The runner](../../ray_run.py) loads only the selected
scheduler and, for v2, gang search from source. Native Ray and all
other modules came from the pinned wheel. A full master build remains
outside this check. AI assisted with this local review evidence.
