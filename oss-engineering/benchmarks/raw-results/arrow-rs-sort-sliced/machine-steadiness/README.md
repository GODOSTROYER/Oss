# Timing noise in the December 25 run

The version 4 run began at 07:13 UTC. The log shows a restart at 07:58 while the
timing harness was running. The [final checkpoint](https://github.com/GODOSTROYER/Oss/commit/89374c8f5d8026847206374b0a07a552d59bb110)
recorded the remaining output by 08:23 UTC. The exact end time of the harness was not
recorded. The one-minute load readings were 0.76–1.19.

During the pause the [canary](../../../scripts/canary/canary.c) timed 150 million arithmetic
steps, then six million pseudo-random reads over 256 MiB. Each TSV line gives milliseconds for
the two parts in that order. The values below use every line of the archived files. An earlier
note reported 217 readings for CPU 3.

| File | CPU selection | Readings | Arithmetic minimum | Median | Maximum |
|---|---|---:|---:|---:|---:|
| [canary-unpinned.tsv](canary-unpinned.tsv) | Any | 220 | 222.2 ms | 287.5 ms | 351.3 ms |
| [canary-cpu3.tsv](canary-cpu3.tsv) | CPU 3 | 316 | 220.1 ms | 292.15 ms | 343.2 ms |

The fixed workload varied even on one CPU. Host contention or frequency changes are
possible explanations. The measurements do not identify a cause or a correction factor.
The [report](../../../candidate/arrow-rs-sort-sliced.md) retains every paired round,
shows ranges and treats the fastest medians as descriptive. Earlier timings from superseded
patches are excluded. Allocation and instruction counts give separate evidence about the work
performed by each binary.
