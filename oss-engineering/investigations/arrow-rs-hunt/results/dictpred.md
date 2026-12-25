
## ONE 8192-row Dictionary<Int32,Utf8> batch, dictionary of D values: scalar predicates
| D values | like dict ms | like Utf8 same rows ms | eq dict ms | eq Utf8 ms |
|---:|---:|---:|---:|---:|
| 1024 | 0.021 | 0.108 | 0.007 | 0.007 |
| 8192 | 0.118 | 0.106 | 0.013 | 0.007 |
| 65536 | 1.095 | 0.104 | 0.063 | 0.007 |
| 262144 | 9.794 | 0.106 | 0.221 | 0.007 |
| 1048576 | 38.210 | 0.104 | 0.950 | 0.007 |
