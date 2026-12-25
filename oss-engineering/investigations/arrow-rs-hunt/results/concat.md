
## concat(k slices of one ListView<Int64>)
| N rows | k slices | bytes | bytes vs k=1 | ms (indicative) | ms vs k=1 |
|---:|---:|---:|---:|---:|---:|
| 65536 | 2 | 4719088 | 1.00x (vs k=2) | 0.791 | 1.00x | out child len 524288 (visible 262144)
| 65536 | 8 | 17302128 | 3.67x (vs k=2) | 2.677 | 3.38x | out child len 2097152 (visible 262144)
| 65536 | 32 | 67634352 | 14.33x (vs k=2) | 27.084 | 34.25x | out child len 8388608 (visible 262144)
| 65536 | 128 | 268963248 | 56.99x (vs k=2) | 91.814 | 116.09x | out child len 33554432 (visible 262144)
| 262144 | 2 | 18874864 | 1.00x (vs k=2) | 4.082 | 1.00x | out child len 2097152 (visible 1048576)
| 262144 | 8 | 69206640 | 3.67x (vs k=2) | 33.877 | 8.30x | out child len 8388608 (visible 1048576)
| 262144 | 32 | 270533808 | 14.33x (vs k=2) | 98.311 | 24.08x | out child len 33554432 (visible 1048576)
| 262144 | 128 | 1075842480 | 57.00x (vs k=2) | 443.221 | 108.58x | out child len 134217728 (visible 1048576)

## concat(k slices of one CONTROL List<Int64>)
| N rows | k slices | bytes | bytes vs k=1 | ms (indicative) | ms vs k=1 |
|---:|---:|---:|---:|---:|---:|
| 65536 | 2 | 2622112 | 1.00x (vs k=2) | 0.265 | 1.00x | out child len 262144 (visible 262144)
| 65536 | 8 | 2623008 | 1.00x (vs k=2) | 0.223 | 0.84x | out child len 262144 (visible 262144)
| 65536 | 32 | 2626656 | 1.00x (vs k=2) | 0.232 | 0.88x | out child len 262144 (visible 262144)
| 65536 | 128 | 2641248 | 1.01x (vs k=2) | 0.245 | 0.92x | out child len 262144 (visible 262144)
| 262144 | 2 | 10486432 | 1.00x (vs k=2) | 0.953 | 1.00x | out child len 1048576 (visible 1048576)
| 262144 | 8 | 10487328 | 1.00x (vs k=2) | 0.931 | 0.98x | out child len 1048576 (visible 1048576)
| 262144 | 32 | 10490976 | 1.00x (vs k=2) | 0.940 | 0.99x | out child len 1048576 (visible 1048576)
| 262144 | 128 | 10505568 | 1.00x (vs k=2) | 0.944 | 0.99x | out child len 1048576 (visible 1048576)

## repartition: 32 batches x 8192 rows, take into P partitions, BatchCoalescer(8192) per partition, ListView
| P | bytes | ms (indicative) | output child values | visible child values |
|---:|---:|---:|---:|---:|
| 1 | 2118576 | 0.27 | 1048576 | 1048576 |
| 4 | 45695168 | 4.43 | 5177344 | 1048576 |
| 16 | 142481216 | 13.73 | 17432576 | 1048576 |
| 64 | 542103552 | 53.32 | 67108864 | 1048576 |

## repartition: 32 batches x 8192 rows, take into P partitions, BatchCoalescer(8192) per partition, CONTROL List
| P | bytes | ms (indicative) | output child values | visible child values |
|---:|---:|---:|---:|---:|
| 1 | 9459328 | 2.60 | 1048576 | 1048576 |
| 4 | 19978464 | 4.47 | 1064340 | 1048576 |
| 16 | 20135240 | 12.81 | 1061052 | 1048576 |
| 64 | 20998144 | 22.35 | 1048576 | 1048576 |
