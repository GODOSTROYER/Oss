# Dictionary takes under Callgrind

[Return to the Vortex review](README.md) · [Main and matched counts](ir-counts.csv) · [Plain ALP grid](alp-ir-counts.csv) · [Build and verification logs](checks.zip)

The shared host varied even when comparing a baseline binary to itself.
We counted guest instructions for a fixed amount of work as a separate
check. A lower count does not guarantee a shorter runtime. Memory access
costs, instruction mix and vectorization can differ.

## Ordinary execution

The revision used fewer instructions on 22 of 23 main inputs predicted
to defer and 19 of 20 matched expansions. In both studies the exception
was plain ALP with one extra output row. The revision used 54.9% more
instructions with 32,768 values and 31.4% more with 4,096 values.
With 64 values and one extra row it used 6.2% fewer.

| Matched layout, 4,096 values | One extra row | 16× expansion |
|---|---:|---:|
| FoR | 0.762 | 0.798 |
| ZigZag | 0.920 | 0.629 |
| ALP | 1.314 | 0.539 |
| Patched ALP | 0.371 | 0.125 |

Each cell is revised divided by original, using two launches of each
executable. Across the main and matched studies, 150 of the 160 repeated
counts agreed exactly. The largest difference was 13 instructions. All
13 packed nonnullable expansions that kept pushdown added work, from
262 to 950 instructions. The largest relative increase in that group
was 3.97%, on the 65/64 ZigZag case.

## Replay

Use Linux with Valgrind and its C headers, a C compiler, Python 3.10+
and the two standalone crates from the [release replay](README.md#replay). We used x86-64,
Valgrind 3.28.1 and GCC 14.2.0. Choose an available CPU with `IR_CPU`.
For nonstandard header paths set `C_INCLUDE_PATH` to the directory
containing `valgrind/callgrind.h`.

```bash
IR_CPU=1 bash "$CASE/run_ir.sh" "$OUT"
python3 -B "$CASE/check_ir.py" "$OUT/ir" | cmp - "$OUT/ir/counts.csv"
```

The [generator](ir_probe.py) accepts the two pinned timing sources.
It checks every output row on an ordinary run, warms the same operation
five times, then [enables collection](counter.c) for one ordinary take
including context creation, dictionary construction, primitive execution
and output destruction. Input setup, validation, warmups and printing run
with collection off. No staged strategy runs. Counts include the short
instruction sequences on the measured side of the two client requests.

The [checker](check_ir.py) verifies the ordered labels and sizes,
one dump per label, matching totals, zero residual count at shutdown,
two launches of each executable and matching recorded hashes within
each side. The [counts](ir-counts.csv) report guest instructions
(`Ir`) and the ratio of the two revised counts' sum to the two baseline
counts' sum. Decision labels are expectations based on the fixtures.
The four matching 16× layouts in the two probes are reported separately.
Counts can vary across builds, machines and launches. They measure work
under Callgrind and do not establish a native speedup.

### Plain ALP instruction crossover

Use the same two standalone crates and Callgrind prerequisites. The
[additional example](alp_ir.py) uses the same ordinary counting window,
five warmups, seed, null cadence and unpatched ALP values as the main
probe. Before each measurement it checks the packed nullable codes,
absence of ALP patches, first rewrite and ordinary output.

```bash
IR_CPU=1 bash "$CASE/run_ir.sh" "$OUT" alp
python3 -B "$CASE/alp_ir.py" "$OUT/alp-ir" | cmp - "$OUT/alp-ir/counts.csv"
```

In the first run all three equal-size controls kept pushdown and stayed
within 0.47% of baseline instructions. All 21 expansions deferred. Six fixtures
repeat earlier layouts. Each reproduced the direction of change,
with ratios differing by at most 0.00371 across harnesses.

| Values | Last expansion sampled above baseline | First expansion sampled below baseline |
|---:|---:|---:|
| 64 | None | +1 (0.9375) |
| 4,096 | 1.75× (1.0476) | 2× (0.9882) |
| 32,768 | 2× (1.0252) | 4× (0.7484) |

The [counts](alp-ir-counts.csv) bracket the observed change in guest
instructions at the sampled sizes. The grid leaves intermediate
lengths, other index distributions and wall-clock crossover open.

## Repeatability

We ran both modes of [the replay script](run_ir.sh) again in a separate
directory. Cargo used fresh targets populated with the previously built
dependencies. The six example executables matched byte for byte. The
[main and matched replay](ir-replay-counts.csv) and [ALP replay](alp-ir-replay-counts.csv)
reproduced the direction of change for all 64 deferrals, including
repeated layouts. The three ALP ranges above held. Among the 40 controls,
eight small differences changed direction or moved off equality.

Across both studies and the additional grid, the two launches within
each run matched exactly on 192 of 208 counts in the first run and 186
of 208 in the second. Between runs, only 10 of 416 individual counts
were identical. The largest difference was 1.51% of the first count.
The [offline comparison](check_ir_replay.py) recomputes the ratios
and directions from the four CSVs.

```bash
python3 -B "$CASE/check_ir_replay.py" "$CASE"
```

## Evidence

The [archive](checks.zip) contains `ir-build.log` and `alp-ir-build.log`
with the program, library and source fingerprints. The eight direct
dependency fingerprints for each main and matched example agreed with
the respective timed build. The ALP examples used the same libraries as
the matched runs. `ir-verify.log` and `alp-ir-verify.log` record individual
launches and repeat checks. `ir-replay-comparison.log` records the second
run and all eight controls that changed direction or moved off equality.
The CSVs preserve both raw counts for each
build. Use the replay for complete Callgrind profiles.
