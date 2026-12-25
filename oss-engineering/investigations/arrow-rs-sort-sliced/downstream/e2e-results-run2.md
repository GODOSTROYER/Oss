| case | kernel | rows out | list/dict sorts | child values ranked | values visible | MiB allocated | ms, best of 3 (indicative) |
|---|---|---:|---:|---:|---:|---:|---:|
| mem, one 262144-row batch, avg 4 | stock | 262144 | 32 | 33549600 | 1048425 | 716.4 | 1558 |
| mem, one 262144-row batch, avg 4 | Option A | 262144 | 32 | 1048425 | 1048425 | 96.5 | 97 |
| mem, one 262144-row batch, avg 4, 4 partitions | stock | 262144 | 32 | 33549600 | 1048425 | 716.4 | 1112 |
| mem, one 262144-row batch, avg 4, 4 partitions | Option A | 262144 | 32 | 1048425 | 1048425 | 96.5 | 95 |
| mem, one 262144-row batch, avg 16 | stock | 262144 | 32 | 134277600 | 4196175 | 2818.2 | 4602 |
| mem, one 262144-row batch, avg 16 | Option A | 262144 | 32 | 4196175 | 4196175 | 337.1 | 248 |
| mem, one 262144-row batch, avg 16, 4 partitions | stock | 262144 | 32 | 134277600 | 4196175 | 2818.2 | 5056 |
| mem, one 262144-row batch, avg 16, 4 partitions | Option A | 262144 | 32 | 4196175 | 4196175 | 337.1 | 295 |
| mem, window PARTITION BY tags | stock | 262144 | 32 | 134277600 | 4196175 | 3721.1 | 9689 |
| mem, window PARTITION BY tags | Option A | 262144 | 32 | 4196175 | 4196175 | 1240.0 | 1553 |
| control mem, LIMIT 10 | stock | 10 | 0 | 0 | 0 | 72.7 | 54 |
| control mem, LIMIT 10 | Option A | 10 | 0 | 0 | 0 | 72.7 | 53 |
| control mem, two keys | stock | 262144 | 0 | 0 | 0 | 254.3 | 177 |
| control mem, two keys | Option A | 262144 | 0 | 0 | 0 | 254.3 | 177 |
| IPC file, 65536-row batches, avg 16 | stock | 262144 | 32 | 33569400 | 4196175 | 934.5 | 1733 |
| IPC file, 65536-row batches, avg 16 | Option A | 262144 | 32 | 4196175 | 4196175 | 374.2 | 282 |
