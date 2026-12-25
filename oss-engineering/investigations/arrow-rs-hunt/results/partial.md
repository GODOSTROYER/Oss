
## partial-sort pattern: one 8192-row batch, P prefix groups, lexsort_to_indices(slice) per group
| suffix column | P groups | bytes | bytes vs P=1 | ms (indicative) | ms vs P=1 |
|---|---:|---:|---:|---:|---:|
| List<Int64> | 1 | 917704 | 1.00x | 1.188 | 1.00x |
| List<Int64> | 16 | 10751104 | 11.72x | 28.802 | 24.25x |
| List<Int64> | 128 | 84173824 | 91.72x | 152.592 | 128.49x |
| List<Int64> | 1024 | 671555584 | 731.78x | 1209.370 | 1018.36x |
| Dictionary<Int32,Utf8> 4096 values | 1 | 246040 | 1.00x | 0.330 | 1.00x |
| Dictionary<Int32,Utf8> 4096 values | 16 | 1970560 | 8.01x | 3.512 | 10.63x |
| Dictionary<Int32,Utf8> 4096 values | 128 | 14846976 | 60.34x | 43.697 | 132.30x |
| Dictionary<Int32,Utf8> 4096 values | 1024 | 117858304 | 479.02x | 360.285 | 1090.79x |
| CONTROL Int64 | 1 | 196792 | 1.00x | 0.173 | 1.00x |
| CONTROL Int64 | 16 | 199552 | 1.01x | 0.143 | 0.82x |
| CONTROL Int64 | 128 | 220160 | 1.12x | 0.147 | 0.85x |
| CONTROL Int64 | 1024 | 385024 | 1.96x | 0.271 | 1.56x |
| CONTROL Utf8 | 1 | 196816 | 1.00x | 0.599 | 1.00x |
| CONTROL Utf8 | 16 | 199936 | 1.02x | 0.431 | 0.72x |
| CONTROL Utf8 | 128 | 223232 | 1.13x | 0.356 | 0.60x |
| CONTROL Utf8 | 1024 | 409600 | 2.08x | 0.410 | 0.68x |

## sort_to_indices of ONE 8192-row Dictionary<Int32,Utf8> batch, dictionary of D distinct values
| D values | dict: bytes | dict: ms | Utf8 same rows: bytes | Utf8: ms | RowConverter+sort on dict: ms |
|---:|---:|---:|---:|---:|---:|
| 1024 | 159800 | 0.154 | 196664 | 0.723 | 0.558 |
| 8192 | 360504 | 0.616 | 196664 | 0.715 | 0.656 |
| 65536 | 1966136 | 9.566 | 196664 | 0.612 | 0.740 |
| 262144 | 7471160 | 39.513 | 196664 | 0.596 | 0.916 |
| 1048576 | 29491256 | 367.367 | 196664 | 0.611 | 1.102 |
