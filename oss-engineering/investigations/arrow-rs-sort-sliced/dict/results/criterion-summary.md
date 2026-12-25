| benchmark | before us | after us | after/before |
|---|---:|---:|---:|
| `sort i64 dict 2^13 values to indices 2^12` | 185.2 | 307.0 | 1.66 |
| `sort i64 dict 2^14 values to indices 2^12` | 383.9 | 117.2 | 0.31 |
| `sort i64 dict 2^16 values to indices 2^12` | 1641.0 | 142.8 | 0.09 |
| `sort i64 dict 2^6 values to indices 2^12` | 27.4 | 28.5 | 1.04 |
| `sort list<i64>[0-8] nulls to indices 2^12` | 400.3 | 398.8 | 1.00 |
| `sort list<i64>[4] to indices 2^12` | 670.0 | 453.7 | 0.68 |
| `sort list_view<i64>[0-8] nulls to indices 2^12` | 389.0 | 391.3 | 1.01 |
| `sort sliced list<i64>[0-8] nulls to indices 2^12` | 36534.3 | 36441.9 | 1.00 |
| `sort sliced list<i64>[4] to indices 2^12` | 45081.7 | 43333.4 | 0.96 |
| `sort sliced list_view<i64>[0-8] nulls to indices 2^12` | 35178.2 | 35969.9 | 1.02 |
| `sort string[10] dict 2^13 values nulls to indices 2^12` | 491.6 | 539.2 | 1.10 |
| `sort string[10] dict 2^13 values to indices 2^12` | 543.5 | 578.0 | 1.06 |
| `sort string[10] dict 2^14 values nulls to indices 2^12` | 1029.1 | 254.0 | 0.25 |
| `sort string[10] dict 2^14 values to indices 2^12` | 1122.9 | 296.1 | 0.26 |
| `sort string[10] dict 2^16 values nulls to indices 2^12` | 4759.9 | 306.3 | 0.06 |
| `sort string[10] dict 2^16 values to indices 2^12` | 5103.6 | 367.9 | 0.07 |
| `sort string[10] dict 2^6 values nulls to indices 2^12` | 27.6 | 29.3 | 1.06 |
| `sort string[10] dict 2^6 values to indices 2^12` | 28.3 | 29.3 | 1.04 |
| `sort string[10] dict nulls to indices 2^12` | 123.5 | 119.6 | 0.97 |
| `sort string[10] dict to indices 2^12` | 265.6 | 271.2 | 1.02 |
