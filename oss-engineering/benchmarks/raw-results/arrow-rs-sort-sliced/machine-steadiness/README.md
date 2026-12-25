# How steady the machine was during the final run

The final timing run (2026-12-25, 07:13 to about 08:30 UTC) came out much noisier than the run
of three hours earlier on the same baseline binary. The same benchmark of the same binary gave
440 us in nine of ten rounds earlier and between 345 and 700 us now, and a 2^18-row sort that
took 54 to 58 ms earlier took 56 to 75 ms. The load average did not show anything: it stayed
at 1, which is the benchmark itself.

To see what the machine was doing, a fixed workload was timed on its own, with the benchmarks
stopped (`../../../scripts/canary/canary.c`: 150 million steps of an arithmetic loop that stays
in registers, then 6 million random reads over 256 MiB; one line per repetition, milliseconds
for each part):

| File | When (UTC) | What it shows |
|---|---|---|
| `canary-unpinned.tsv` | about 07:53 | 220 repetitions, free to move between cores. The arithmetic loop takes about 225 ms for a few seconds, then about 290 ms for longer, sometimes 350 ms. Median 288, fastest 222 |
| `canary-cpu3.tsv` | about 07:56 | The same pinned to core 3, 217 repetitions. Median 301, fastest 220. A 40-repetition run on core 3 two minutes earlier was steady at 284 (within 1%), so a core that looks quiet does not stay quiet |

A loop that touches no memory cannot be slowed by this session's own processes on other
cores. Its speed changing by 28% and more from one few-second stretch to the next means the
physical cores were shared with something outside this virtual machine. Pinning to one core
does not avoid it, and nothing inside the machine can.

What follows from it for the measurements:

- Medians of wall-clock times from this run are loose. They are reported as measured, with
  their ranges.
- The fastest time seen over many alternating runs is less affected, because the interference
  only ever makes a run slower. It is reported next to the medians.
- Bytes requested and instructions executed are not affected at all.
- The run of three hours earlier (`../superseded/fix-v3/`) used the same baseline binary and
  an earlier version of the fix on a steady machine. Its baseline figures are quoted where a
  steady figure for the baseline is needed.
