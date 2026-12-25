| Input | Rounds | Baseline | Candidate | Candidate / baseline per round: median (min-max) |
|---|---|---|---|---|
| unsliced List<i64>[0-8] rows=262144 | 6 | 57.00 ms | 57.50 ms | 1.019 (0.940-1.041) |
| unsliced ListView<i64>[0-8] rows=262144 | 6 | 59.38 ms | 57.89 ms | 0.979 (0.895-1.012) |
| unsliced List<i64>[0-8] 10% null elements rows=262144 | 6 | 56.35 ms | 55.09 ms | 0.986 (0.913-1.050) |
| unsliced ListView<i64>[0-8] 10% null elements rows=262144 | 6 | 55.83 ms | 56.50 ms | 1.011 (0.931-1.071) |
| unsliced List<i64>[0-8] 10% null rows rows=262144 | 6 | 55.92 ms | 56.07 ms | 0.988 (0.706-1.044) |
| unsliced ListView<i64>[0-8] 10% null rows rows=262144 | 6 | 56.73 ms | 56.86 ms | 0.989 (0.897-1.058) |
| unsliced List<i64>[1] sorted child rows=262144 | 6 | 2.09 ms | 2.08 ms | 0.976 (0.875-1.018) |
| unsliced ListView<i64>[1] sorted child rows=262144 | 6 | 2.10 ms | 2.46 ms | 1.156 (1.126-1.288) |
| unsliced List<bool>[1] rows=262144 | 6 | 3.66 ms | 3.56 ms | 0.965 (0.956-1.040) |
| unsliced ListView<bool>[1] rows=262144 | 6 | 3.60 ms | 4.00 ms | 1.104 (1.053-1.679) |
| unsliced List<i64> all rows empty rows=262144 | 6 | 1.12 ms | 1.19 ms | 1.087 (0.996-1.128) |
| unsliced ListView<i64> all rows empty rows=262144 | 6 | 1.22 ms | 1.41 ms | 1.136 (1.113-1.238) |
| unsliced List<utf8 16>[0-8] rows=262144 | 6 | 180.21 ms | 173.96 ms | 0.960 (0.941-1.098) |
| unsliced ListView<utf8 16>[0-8] rows=262144 | 6 | 178.93 ms | 174.90 ms | 0.987 (0.933-1.015) |
| unsliced List<i64>[0-8] rows=4096 | 6 | 453.0 us | 448.3 us | 0.993 (0.958-1.047) |
| unsliced ListView<i64>[0-8] rows=4096 | 6 | 455.5 us | 462.8 us | 1.020 (0.984-1.091) |
| unsliced List<i64>[0-8] 10% null elements rows=4096 | 6 | 442.9 us | 431.7 us | 0.990 (0.964-1.106) |
| unsliced ListView<i64>[0-8] 10% null elements rows=4096 | 6 | 443.3 us | 446.9 us | 1.014 (0.925-1.595) |
| unsliced List<i64>[0-8] 10% null rows rows=4096 | 6 | 439.7 us | 432.2 us | 0.985 (0.973-1.548) |
| unsliced ListView<i64>[0-8] 10% null rows rows=4096 | 6 | 438.4 us | 444.0 us | 1.017 (0.989-1.592) |
| unsliced List<i64>[1] sorted child rows=4096 | 6 | 15.8 us | 16.0 us | 1.017 (0.999-2.000) |
| unsliced ListView<i64>[1] sorted child rows=4096 | 6 | 16.8 us | 21.7 us | 1.293 (1.258-2.336) |
| unsliced List<bool>[1] rows=4096 | 6 | 40.9 us | 48.4 us | 1.164 (1.022-1.974) |
| unsliced ListView<bool>[1] rows=4096 | 6 | 41.8 us | 54.8 us | 1.476 (1.008-1.965) |
| unsliced List<i64> all rows empty rows=4096 | 6 | 8.57 us | 8.94 us | 1.042 (0.977-1.334) |
| unsliced ListView<i64> all rows empty rows=4096 | 6 | 9.66 us | 11.2 us | 1.158 (1.146-1.258) |
| unsliced List<utf8 16>[0-8] rows=4096 | 6 | 1.17 ms | 1.17 ms | 0.998 (0.917-1.007) |
| unsliced ListView<utf8 16>[0-8] rows=4096 | 6 | 1.17 ms | 1.18 ms | 1.007 (0.840-1.028) |
| tiny List<i64>[1] rows=1 | 6 | 0.15 us | 0.20 us | 1.401 (1.036-1.455) |
| tiny ListView<i64>[1] rows=1 | 6 | 0.15 us | 0.21 us | 1.455 (1.331-1.473) |
| tiny List<i64>[1] rows=8 | 6 | 0.22 us | 0.28 us | 1.284 (1.257-1.301) |
| tiny ListView<i64>[1] rows=8 | 6 | 0.22 us | 0.29 us | 1.319 (1.041-1.335) |
| tiny List<i64>[1] rows=64 | 6 | 1.44 us | 1.50 us | 1.047 (0.787-1.070) |
| tiny ListView<i64>[1] rows=64 | 6 | 1.45 us | 1.61 us | 1.113 (0.853-1.117) |
| taken ListView<i64>[0-8] 2^12 rows from 2^18 | 6 | 43.06 ms | 41.55 ms | 0.976 (0.766-1.017) |
| slice List<i64>[0-8] 2^12 of 2^18 | 6 | 43.49 ms | 445.3 us | 0.010 (0.007-0.011) |
| slice List<i64>[0-8] 2^12 of 2^18, minify then sort | 6 | 454.0 us | 448.6 us | 0.984 (0.774-1.001) |
| slice List<i64>[0-8] 2^12 of 2^18, already compact | 6 | 451.3 us | 449.6 us | 0.988 (0.765-1.000) |
| slice List<utf8 16>[0-8] 2^12 of 2^18 | 6 | 153.75 ms | 1.18 ms | 0.008 (0.007-0.008) |
| slice List<utf8 16>[0-8] 2^12 of 2^18, minify then sort | 6 | 1.19 ms | 1.20 ms | 1.005 (0.997-1.056) |
| slice List<utf8 16>[0-8] 2^12 of 2^18, already compact | 6 | 1.17 ms | 1.18 ms | 1.013 (1.006-1.466) |
| slice List<utf8 256>[0-8] 2^12 of 2^18 | 6 | 303.90 ms | 1.47 ms | 0.005 (0.005-0.007) |
| slice List<utf8 256>[0-8] 2^12 of 2^18, minify then sort | 6 | 1.91 ms | 1.92 ms | 0.999 (0.699-1.083) |
| slice List<utf8 256>[0-8] 2^12 of 2^18, already compact | 6 | 1.51 ms | 1.54 ms | 1.010 (0.672-1.186) |
