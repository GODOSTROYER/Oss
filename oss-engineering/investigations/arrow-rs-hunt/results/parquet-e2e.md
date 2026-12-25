| distinct | read type | batches | max dictionary len per batch | sum(dict len) | sort all batches ms | like all batches ms |
|---:|---|---:|---:|---:|---:|---:|
| 1000 | Dictionary(Int32, Utf8) | 128 | 1000 | 128000 | 40.1 | 3.6 |
| 1000 | Utf8 | 128 | 0 | 0 | 150.1 | 20.6 |
| 10000 | Dictionary(Int32, Utf8) | 128 | 10000 | 1280000 | 140.2 | 18.9 |
| 10000 | Utf8 | 128 | 0 | 0 | 140.2 | 22.9 |
| 40000 | Dictionary(Int32, Utf8) | 128 | 40000 | 5120000 | 691.8 | 62.6 |
| 40000 | Utf8 | 128 | 0 | 0 | 104.9 | 22.6 |
