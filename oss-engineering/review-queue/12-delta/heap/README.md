# Incremental scan heap comparison

This is local review tooling for [Delta Kernel #3235](https://github.com/delta-io/delta-kernel-rs/issues/3235).
The probe calls the real `Snapshot::incremental_scan_builder` with the local
`DefaultEngine`. It adapts the [investigation's counting allocator and file paths](../../../investigations/delta-kernel-3235/harness/src/main.rs)
to the candidate in this package. The earlier prototype used a different lookup
sequence. Its hash counts and heap results do not describe this candidate.

## Replay

Start with the clean and patched worktrees from the [queue replay instructions](../../README.md#replay).
Set `CASE` to the absolute path of `12-delta`. Use Bash, Git, tar, patch, Python 3.10+
and a Rust toolchain capable of building the pinned workspace. Use paths without
spaces. The generator needs about 270 MB of disk at its default size. Allow
additional space for the two source trees and a Cargo development build.

```bash
H="$CASE/heap"
R="$OUT/heap"
bash "$H/prepare.sh" "$BASE" "$AFTER" "$R"
python3 "$H/fixtures.py" "$R/tables"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
bash "$H/build.sh" "$R"
python3 "$CASE/../paired.py" "$R/measurements.json" \
    "bash $H/sample.sh $R/base-probe $R/tables" \
    "bash $H/sample.sh $R/after-probe $R/tables" --rounds 6
```

Use a fresh `R` each time. The scripts leave both worktrees untouched.
`prepare.sh` checks the revision, creates disposable source trees and compares
the relevant files with the inputs. It registers the same example in each copy.
`build.sh` uses `cargo build --locked -p delta_kernel --example heap_3235 --features adaptive-metadata-in-dev`
with the kernel's test dependencies, including Arrow 59 through `test_utils`.
For a warm cache, pass `--offline` after `"$R"` in the build command.
The script shares dependencies in `CARGO_TARGET_DIR` or `$R/target` and touches
the temporary kernel entry point before each build to force recompilation.

For a smaller replay, append `--commits 10` to the generator command. Keep
the commit count with the results. Each non-base commit has 1,000 actions.

## Workloads

The default range is versions 1 through 100. Version 0 contains the schema,
protocol and an Add for each file that will be removed. The log contains
synthetic metadata with 89-byte paths. There are no data files or physical
deletion-vector payloads. This API reads only the log.

| Workload | Input in range | Predicate | Expected live Adds | Expected Removes |
|---|---|---|---:|---:|
| `append` | 100,000 Adds | none | 100,000 | 0 |
| `pruned` | same append log | `value > 25` | 10,000 | 0 |
| `mixed_pruned` | 50,000 Adds and 50,000 Removes | `value > 25` | 5,000 | 50,000 |
| `dv` | 50,000 same-path DV replacements | none | 50,000 | 50,000 |

Every tenth Add has a maximum value of 30. All other Adds have a maximum of 9.
The predicate reads the integer column's JSON stats. It leaves Removes alone.
Each DV pair removes the old descriptor and adds a new one for the same path.
Every run checks the count of selected rows, both summary sizes and membership
of every expected path and DV identifier. A mismatch fails the sample.

## Interpreting the counters

Each workload starts a fresh process. After snapshot construction, the probe
takes initial counters, builds the stream, counts selected rows and drops every
batch. It samples again at exhaustion while the stream remains alive, before
`into_summary()` and key validation.

* `*_live_bytes` measures the net change in bytes requested from the Rust global
  allocator and still live at that point. This includes engine and filter state.
* `*_allocation_calls` counts successful allocation, zeroed allocation and
  reallocation calls across that interval, including calls from background threads.

The measurements exclude allocator bookkeeping and do not establish resident
memory, peak heap, CPU cost or latency. Asynchronous read-ahead can vary between
runs. Pruned Adds already needed only one retained key in the baseline, so a
selective predicate can reduce the savings substantially. The public summary
keeps the same two result sets in both versions.
