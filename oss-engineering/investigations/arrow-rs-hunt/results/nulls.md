
## regexp_is_match_scalar: 128-byte strings, bytes retained under nulls
| null % | scalar kernel ms (indicative) | array kernel ms (indicative) |
|---:|---:|---:|
| 0 | 3.43 | 4.37 |
| 50 | 3.16 | 2.47 |
| 90 | 3.13 | 0.92 |
| 99 | 3.18 | 0.41 |
