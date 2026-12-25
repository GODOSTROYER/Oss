
## zip(mask, a, b) with alternating 8-row mask, time scaling in N
| type | N | ms (indicative) | x vs previous N (N doubles) |
|---|---:|---:|---:|
| REE<Int32,Int64> run=4 | 8192 | 1.716 | 0.00 |
| REE<Int32,Int64> run=4 | 16384 | 6.701 | 3.91 |
| REE<Int32,Int64> run=4 | 32768 | 26.744 | 3.99 |
| REE<Int32,Int64> run=4 | 65536 | 139.183 | 5.20 |
| REE<Int32,Int64> run=4 | 131072 | 532.848 | 3.83 |
| CONTROL List<Int64> | 8192 | 0.043 | 0.00 |
| CONTROL List<Int64> | 16384 | 0.091 | 2.13 |
| CONTROL List<Int64> | 32768 | 0.354 | 3.91 |
| CONTROL List<Int64> | 65536 | 0.644 | 1.82 |
| CONTROL List<Int64> | 131072 | 1.506 | 2.34 |
