| case | kernel | rows out | list/dict sorts | child values ranked | values visible | MiB allocated | ms, best of 3 (indicative) |
|---|---|---:|---:|---:|---:|---:|---:|
| mem, one 262144-row batch, avg 4 | stock | 262144 | 32 | 33549600 | 1048425 | 716.4 | 600 |
| mem, one 262144-row batch, avg 4 | Option A | 262144 | 32 | 1048425 | 1048425 | 96.5 | 72 |
| mem, one 262144-row batch, avg 16 | stock | 262144 | 32 | 134277600 | 4196175 | 2818.2 | 2557 |
| mem, one 262144-row batch, avg 16 | Option A | 262144 | 32 | 4196175 | 4196175 | 337.1 | 183 |
| mem, window PARTITION BY tags | stock | 262144 | 32 | 134277600 | 4196175 | 3721.0 | 4251 |
| mem, window PARTITION BY tags | Option A | 262144 | 32 | 4196175 | 4196175 | 1240.0 | 1400 |
| control mem, LIMIT 10 | stock | 10 | 0 | 0 | 0 | 72.7 | 56 |
| control mem, LIMIT 10 | Option A | 10 | 0 | 0 | 0 | 72.7 | 60 |
| control mem, two keys | stock | 262144 | 0 | 0 | 0 | 254.3 | 172 |
| control mem, two keys | Option A | 262144 | 0 | 0 | 0 | 254.3 | 159 |
| IPC file, 65536-row batches, avg 16 | stock | 262144 | 32 | 33569400 | 4196175 | 934.5 | 1010 |
| IPC file, 65536-row batches, avg 16 | Option A | 262144 | 32 | 4196175 | 4196175 | 374.2 | 255 |
| control Parquet file, avg 16 | stock | 262144 | 32 | 4196175 | 4196175 | 462.0 | 303 |
| control Parquet file, avg 16 | Option A | 262144 | 32 | 4196175 | 4196175 | 462.0 | 303 |
| GROUP BY then ORDER BY array_agg, 1 partition | stock | 64280 | 8 | 2097152 | 262144 | 540.6 | 1176 |
| GROUP BY then ORDER BY array_agg, 1 partition | Option A | 64280 | 8 | 262144 | 262144 | 505.6 | 1097 |
| GROUP BY then ORDER BY array_agg, 4 partitions | stock | 64280 | 8 | 524288 | 262144 | 1278.0 | 2900 |
| GROUP BY then ORDER BY array_agg, 4 partitions | Option A | 64280 | 8 | 262144 | 262144 | 1272.0 | 2869 |
| stream ordered by ts, 8 rows per ts | stock | 131072 | 16384 | 1074469888 | 1049287 | 20514.9 | 25016 |
| stream ordered by ts, 8 rows per ts | Option A | 131072 | 16384 | 1049287 | 1049287 | 42.8 | 26 |
| stream, dictionary of 1000, 8 rows per ts | stock | 131072 | 16384 | 16384000 | 131072 | 450.3 | 496 |
| stream, dictionary of 1000, 8 rows per ts | Option A | 131072 | 16384 | 16384000 | 131072 | 450.3 | 539 |
| control stream, three keys | stock | 131072 | 0 | 0 | 0 | 25.1 | 19 |
| control stream, three keys | Option A | 131072 | 0 | 0 | 0 | 25.1 | 19 |
| stream ordered by ts, 100 rows per ts | stock | 131072 | 1311 | 85004083 | 1049287 | 1637.5 | 2343 |
| stream ordered by ts, 100 rows per ts | Option A | 131072 | 1311 | 1049287 | 1049287 | 36.4 | 34 |
| stream, dictionary of 1000, 100 rows per ts | stock | 131072 | 1311 | 1311000 | 131072 | 41.8 | 55 |
| stream, dictionary of 1000, 100 rows per ts | Option A | 131072 | 1311 | 1311000 | 131072 | 41.8 | 54 |
| stream ordered by ts, 1000 rows per ts | stock | 131072 | 132 | 7793352 | 1049287 | 165.5 | 217 |
| stream ordered by ts, 1000 rows per ts | Option A | 131072 | 132 | 1049287 | 1049287 | 36.8 | 38 |
| stream, dictionary of 1000, 1000 rows per ts | stock | 131072 | 132 | 132000 | 131072 | 10.0 | 9 |
| stream, dictionary of 1000, 1000 rows per ts | Option A | 131072 | 132 | 132000 | 131072 | 10.0 | 9 |
