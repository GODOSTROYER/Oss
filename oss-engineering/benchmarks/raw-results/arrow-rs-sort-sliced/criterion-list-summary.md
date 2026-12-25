| Benchmark | Rounds | Baseline median (min-max) | Candidate median (min-max) | Candidate / baseline, median of paired rounds (min-max) |
|---|---|---|---|---|
| `sort list_i64_[0-8] nulls to indices 2_12` | 10 | 377.664 us (295.294 us - 385.763 us) | 382.979 us (379.488 us - 394.447 us) | 1.016 (0.993 - 1.298) |
| `sort list_i64_[4] to indices 2_12` | 10 | 449.117 us (437.159 us - 466.903 us) | 446.255 us (434.926 us - 455.978 us) | 0.993 (0.945 - 1.037) |
| `sort list_view_i64_[0-8] nulls to indices 2_12` | 10 | 378.209 us (369.757 us - 382.580 us) | 397.632 us (310.184 us - 406.462 us) | 1.045 (0.824 - 1.084) |
| `sort sliced list_i64_[0-8] nulls to indices 2_12` | 10 | 34.065 ms (29.419 ms - 36.427 ms) | 383.823 us (299.180 us - 405.289 us) | 0.011 (0.008 - 0.014) |
| `sort sliced list_i64_[4] to indices 2_12` | 10 | 41.482 ms (38.867 ms - 52.934 ms) | 448.385 us (425.858 us - 462.938 us) | 0.011 (0.008 - 0.012) |
| `sort sliced list_view_i64_[0-8] nulls to indices 2_12` | 10 | 34.602 ms (32.978 ms - 35.840 ms) | 395.818 us (392.160 us - 401.867 us) | 0.011 (0.011 - 0.012) |
