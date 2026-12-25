| call | type | parent rows | slices | bytes allocated | bytes vs k=1 | allocations | peak live bytes | ms (indicative) | ms vs k=1 |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| sort_to_indices | List<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 13.8 | 1.0 |
| sort_to_indices | List<Int64> | 65536 | 8 | 44097120 | 6.00 | 48 | 5282708 | 56.0 | 4.1 |
| sort_to_indices | List<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 314.2 | 22.8 |
| sort_to_indices | List<Int64> | 65536 | 128 | 674096640 | 91.75 | 768 | 5251988 | 1050.3 | 76.2 |
| sort_to_indices | LargeList<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 13.9 | 1.0 |
| sort_to_indices | LargeList<Int64> | 65536 | 8 | 44097120 | 6.00 | 48 | 5282708 | 100.0 | 7.2 |
| sort_to_indices | LargeList<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 221.2 | 15.9 |
| sort_to_indices | LargeList<Int64> | 65536 | 128 | 674096640 | 91.75 | 768 | 5251988 | 1026.6 | 73.7 |
| sort_to_indices | List<Utf8> | 65536 | 1 | 9447124 | 1.00 | 6 | 7612060 | 37.4 | 1.0 |
| sort_to_indices | List<Utf8> | 65536 | 8 | 60896928 | 6.45 | 48 | 7382684 | 253.9 | 6.8 |
| sort_to_indices | List<Utf8> | 65536 | 32 | 237296256 | 25.12 | 192 | 7358108 | 1063.3 | 28.4 |
| sort_to_indices | List<Utf8> | 65536 | 128 | 942893568 | 99.81 | 768 | 7351964 | 4158.3 | 111.1 |
| sort_to_indices | ListView<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.5 | 1.0 |
| sort_to_indices | ListView<Int64> | 65536 | 8 | 44097120 | 6.00 | 48 | 5282708 | 85.0 | 8.1 |
| sort_to_indices | ListView<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 250.3 | 23.9 |
| sort_to_indices | ListView<Int64> | 65536 | 128 | 674096640 | 91.75 | 768 | 5251988 | 1337.4 | 127.5 |
| sort_to_indices | Dictionary<Int32,Utf8> | 65536 | 1 | 1966136 | 1.00 | 6 | 1179648 | 3.5 | 1.0 |
| sort_to_indices | Dictionary<Int32,Utf8> | 65536 | 8 | 8389056 | 4.27 | 48 | 950272 | 27.7 | 7.9 |
| sort_to_indices | Dictionary<Int32,Utf8> | 65536 | 32 | 30410496 | 15.47 | 192 | 925696 | 90.8 | 26.0 |
| sort_to_indices | Dictionary<Int32,Utf8> | 65536 | 128 | 118496256 | 60.27 | 768 | 919552 | 329.3 | 94.2 |
| sort_to_indices | FixedSizeList<Int64,4> | 65536 | 1 | 7340088 | 1.00 | 6 | 5505024 | 10.3 | 1.0 |
| sort_to_indices | FixedSizeList<Int64,4> | 65536 | 8 | 7340480 | 1.00 | 48 | 688128 | 8.3 | 0.8 |
| sort_to_indices | FixedSizeList<Int64,4> | 65536 | 32 | 7341824 | 1.00 | 192 | 172032 | 7.6 | 0.7 |
| sort_to_indices | FixedSizeList<Int64,4> | 65536 | 128 | 7347200 | 1.00 | 768 | 43008 | 6.8 | 0.7 |
| sort_to_indices | Int64 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 1.5 | 1.0 |
| sort_to_indices | Int64 | 65536 | 8 | 1573312 | 1.00 | 32 | 163896 | 1.3 | 0.9 |
| sort_to_indices | Int64 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.3 | 0.8 |
| sort_to_indices | Int64 | 65536 | 128 | 1580032 | 1.00 | 512 | 10296 | 1.2 | 0.8 |
| sort_to_indices | Utf8 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 2.7 | 1.0 |
| sort_to_indices | Utf8 | 65536 | 8 | 1573312 | 1.00 | 32 | 163896 | 1.3 | 0.5 |
| sort_to_indices | Utf8 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.3 | 0.5 |
| sort_to_indices | Utf8 | 65536 | 128 | 1580032 | 1.00 | 512 | 10296 | 1.1 | 0.4 |
| sort_to_indices | List<Int64> | 262144 | 1 | 29379124 | 1.00 | 6 | 22039036 | 62.2 | 1.0 |
| sort_to_indices | List<Int64> | 262144 | 8 | 176312736 | 6.00 | 48 | 21121532 | 379.6 | 6.1 |
| sort_to_indices | List<Int64> | 262144 | 32 | 680085120 | 23.15 | 192 | 21023228 | 1706.3 | 27.4 |
| sort_to_indices | List<Int64> | 262144 | 128 | 2695174656 | 91.74 | 768 | 20998652 | 7356.1 | 118.2 |
| sort_to_indices | LargeList<Int64> | 262144 | 1 | 29379124 | 1.00 | 6 | 22039036 | 79.0 | 1.0 |
| sort_to_indices | LargeList<Int64> | 262144 | 8 | 176312736 | 6.00 | 48 | 21121532 | 483.1 | 6.1 |
| sort_to_indices | LargeList<Int64> | 262144 | 32 | 680085120 | 23.15 | 192 | 21023228 | 1587.4 | 20.1 |
| sort_to_indices | LargeList<Int64> | 262144 | 128 | 2695174656 | 91.74 | 768 | 20998652 | 5449.8 | 69.0 |
| sort_to_indices | List<Utf8> | 262144 | 1 | 37775308 | 1.00 | 6 | 30435220 | 178.0 | 1.0 |
| sort_to_indices | List<Utf8> | 262144 | 8 | 243482208 | 6.45 | 48 | 29517716 | 1148.6 | 6.5 |
| sort_to_indices | List<Utf8> | 262144 | 32 | 948763008 | 25.12 | 192 | 29419412 | 4938.5 | 27.7 |
| sort_to_indices | List<Utf8> | 262144 | 128 | 3769886208 | 99.80 | 768 | 29394836 | 18939.1 | 106.4 |
| sort_to_indices | ListView<Int64> | 262144 | 1 | 29379124 | 1.00 | 6 | 22039036 | 58.9 | 1.0 |
| sort_to_indices | ListView<Int64> | 262144 | 8 | 176312736 | 6.00 | 48 | 21121532 | 339.8 | 5.8 |
| sort_to_indices | ListView<Int64> | 262144 | 32 | 680085120 | 23.15 | 192 | 21023228 | 1382.6 | 23.5 |
| sort_to_indices | ListView<Int64> | 262144 | 128 | 2695174656 | 91.74 | 768 | 20998652 | 5389.0 | 91.5 |
| sort_to_indices | Dictionary<Int32,Utf8> | 262144 | 1 | 7864376 | 1.00 | 6 | 4718592 | 16.7 | 1.0 |
| sort_to_indices | Dictionary<Int32,Utf8> | 262144 | 8 | 33554880 | 4.27 | 48 | 3801088 | 94.3 | 5.6 |
| sort_to_indices | Dictionary<Int32,Utf8> | 262144 | 32 | 121636608 | 15.47 | 192 | 3702784 | 347.2 | 20.8 |
| sort_to_indices | Dictionary<Int32,Utf8> | 262144 | 128 | 473963520 | 60.27 | 768 | 3678208 | 1425.5 | 85.3 |
| sort_to_indices | FixedSizeList<Int64,4> | 262144 | 1 | 29360184 | 1.00 | 6 | 22020096 | 57.9 | 1.0 |
| sort_to_indices | FixedSizeList<Int64,4> | 262144 | 8 | 29360576 | 1.00 | 48 | 2752512 | 38.0 | 0.7 |
| sort_to_indices | FixedSizeList<Int64,4> | 262144 | 32 | 29361920 | 1.00 | 192 | 688128 | 32.9 | 0.6 |
| sort_to_indices | FixedSizeList<Int64,4> | 262144 | 128 | 29367296 | 1.00 | 768 | 172032 | 30.0 | 0.5 |
| sort_to_indices | Int64 | 262144 | 1 | 6291512 | 1.00 | 4 | 5242936 | 7.2 | 1.0 |
| sort_to_indices | Int64 | 262144 | 8 | 6291904 | 1.00 | 32 | 655416 | 5.9 | 0.8 |
| sort_to_indices | Int64 | 262144 | 32 | 6293248 | 1.00 | 128 | 163896 | 5.4 | 0.8 |
| sort_to_indices | Int64 | 262144 | 128 | 6298624 | 1.00 | 512 | 41016 | 5.0 | 0.7 |
| sort_to_indices | Utf8 | 262144 | 1 | 6291512 | 1.00 | 4 | 5242936 | 25.3 | 1.0 |
| sort_to_indices | Utf8 | 262144 | 8 | 6291904 | 1.00 | 32 | 655416 | 7.7 | 0.3 |
| sort_to_indices | Utf8 | 262144 | 32 | 6293248 | 1.00 | 128 | 163896 | 5.8 | 0.2 |
| sort_to_indices | Utf8 | 262144 | 128 | 6298624 | 1.00 | 512 | 41016 | 5.0 | 0.2 |

Variants, parent 65536 rows

| call | type | parent rows | slices | bytes allocated | bytes vs k=1 | allocations | peak live bytes | ms (indicative) | ms vs k=1 |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| lexsort_to_indices, 1 column | List<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.4 | 1.0 |
| lexsort_to_indices, 1 column | List<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 240.2 | 23.0 |
| desc, nulls_first | List<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.4 | 1.0 |
| desc, nulls_first | List<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 239.7 | 23.1 |
| desc, nulls_last | List<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.2 | 1.0 |
| desc, nulls_last | List<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 239.1 | 23.5 |
| asc, nulls_last | List<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.3 | 1.0 |
| asc, nulls_last | List<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 241.3 | 23.5 |
| asc, limit 10 | List<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 8.0 | 1.0 |
| asc, limit 10 | List<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 240.6 | 30.2 |
| lexsort_to_indices, 1 column | LargeList<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.3 | 1.0 |
| lexsort_to_indices, 1 column | LargeList<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 241.3 | 23.3 |
| desc, nulls_first | LargeList<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.3 | 1.0 |
| desc, nulls_first | LargeList<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 242.7 | 23.5 |
| desc, nulls_last | LargeList<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.3 | 1.0 |
| desc, nulls_last | LargeList<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 247.0 | 24.0 |
| asc, nulls_last | LargeList<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.3 | 1.0 |
| asc, nulls_last | LargeList<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 248.7 | 24.0 |
| asc, limit 10 | LargeList<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 8.1 | 1.0 |
| asc, limit 10 | LargeList<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 245.4 | 30.1 |
| lexsort_to_indices, 1 column | List<Utf8> | 65536 | 1 | 9447124 | 1.00 | 6 | 7612060 | 31.1 | 1.0 |
| lexsort_to_indices, 1 column | List<Utf8> | 65536 | 32 | 237296256 | 25.12 | 192 | 7358108 | 858.0 | 27.6 |
| desc, nulls_first | List<Utf8> | 65536 | 1 | 9447124 | 1.00 | 6 | 7612060 | 30.8 | 1.0 |
| desc, nulls_first | List<Utf8> | 65536 | 32 | 237296256 | 25.12 | 192 | 7358108 | 834.7 | 27.1 |
| desc, nulls_last | List<Utf8> | 65536 | 1 | 9447124 | 1.00 | 6 | 7612060 | 28.0 | 1.0 |
| desc, nulls_last | List<Utf8> | 65536 | 32 | 237296256 | 25.12 | 192 | 7358108 | 812.9 | 29.0 |
| asc, nulls_last | List<Utf8> | 65536 | 1 | 9447124 | 1.00 | 6 | 7612060 | 30.3 | 1.0 |
| asc, nulls_last | List<Utf8> | 65536 | 32 | 237296256 | 25.12 | 192 | 7358108 | 897.3 | 29.6 |
| asc, limit 10 | List<Utf8> | 65536 | 1 | 9447124 | 1.00 | 6 | 7612060 | 27.9 | 1.0 |
| asc, limit 10 | List<Utf8> | 65536 | 32 | 237296256 | 25.12 | 192 | 7358108 | 900.9 | 32.3 |
| lexsort_to_indices, 1 column | ListView<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.7 | 1.0 |
| lexsort_to_indices, 1 column | ListView<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 244.8 | 22.9 |
| desc, nulls_first | ListView<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.6 | 1.0 |
| desc, nulls_first | ListView<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 252.6 | 23.9 |
| desc, nulls_last | ListView<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.4 | 1.0 |
| desc, nulls_last | ListView<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 228.5 | 22.0 |
| asc, nulls_last | ListView<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 10.6 | 1.0 |
| asc, nulls_last | ListView<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 252.7 | 23.8 |
| asc, limit 10 | ListView<Int64> | 65536 | 1 | 7347148 | 1.00 | 6 | 5512084 | 8.1 | 1.0 |
| asc, limit 10 | ListView<Int64> | 65536 | 32 | 170097024 | 23.15 | 192 | 5258132 | 241.8 | 29.7 |
| lexsort_to_indices, 1 column | Dictionary<Int32,Utf8> | 65536 | 1 | 1966136 | 1.00 | 6 | 1179648 | 3.9 | 1.0 |
| lexsort_to_indices, 1 column | Dictionary<Int32,Utf8> | 65536 | 32 | 30410496 | 15.47 | 192 | 925696 | 74.5 | 19.2 |
| desc, nulls_first | Dictionary<Int32,Utf8> | 65536 | 1 | 1966136 | 1.00 | 6 | 1179648 | 3.6 | 1.0 |
| desc, nulls_first | Dictionary<Int32,Utf8> | 65536 | 32 | 30410496 | 15.47 | 192 | 925696 | 73.9 | 20.4 |
| desc, nulls_last | Dictionary<Int32,Utf8> | 65536 | 1 | 1966136 | 1.00 | 6 | 1179648 | 3.6 | 1.0 |
| desc, nulls_last | Dictionary<Int32,Utf8> | 65536 | 32 | 30410496 | 15.47 | 192 | 925696 | 73.9 | 20.5 |
| asc, nulls_last | Dictionary<Int32,Utf8> | 65536 | 1 | 1966136 | 1.00 | 6 | 1179648 | 3.6 | 1.0 |
| asc, nulls_last | Dictionary<Int32,Utf8> | 65536 | 32 | 30410496 | 15.47 | 192 | 925696 | 73.6 | 20.5 |
| asc, limit 10 | Dictionary<Int32,Utf8> | 65536 | 1 | 1966136 | 1.00 | 6 | 1179648 | 2.5 | 1.0 |
| asc, limit 10 | Dictionary<Int32,Utf8> | 65536 | 32 | 30410496 | 15.47 | 192 | 925696 | 75.8 | 30.2 |
| lexsort_to_indices, 1 column | FixedSizeList<Int64,4> | 65536 | 1 | 7340088 | 1.00 | 6 | 5505024 | 10.3 | 1.0 |
| lexsort_to_indices, 1 column | FixedSizeList<Int64,4> | 65536 | 32 | 7341824 | 1.00 | 192 | 172032 | 7.4 | 0.7 |
| desc, nulls_first | FixedSizeList<Int64,4> | 65536 | 1 | 7340088 | 1.00 | 6 | 5505024 | 10.0 | 1.0 |
| desc, nulls_first | FixedSizeList<Int64,4> | 65536 | 32 | 7341824 | 1.00 | 192 | 172032 | 7.4 | 0.7 |
| desc, nulls_last | FixedSizeList<Int64,4> | 65536 | 1 | 7340088 | 1.00 | 6 | 5505024 | 10.3 | 1.0 |
| desc, nulls_last | FixedSizeList<Int64,4> | 65536 | 32 | 7341824 | 1.00 | 192 | 172032 | 7.4 | 0.7 |
| asc, nulls_last | FixedSizeList<Int64,4> | 65536 | 1 | 7340088 | 1.00 | 6 | 5505024 | 10.0 | 1.0 |
| asc, nulls_last | FixedSizeList<Int64,4> | 65536 | 32 | 7341824 | 1.00 | 192 | 172032 | 7.3 | 0.7 |
| asc, limit 10 | FixedSizeList<Int64,4> | 65536 | 1 | 7340088 | 1.00 | 6 | 5505024 | 7.9 | 1.0 |
| asc, limit 10 | FixedSizeList<Int64,4> | 65536 | 32 | 7341824 | 1.00 | 192 | 172032 | 6.1 | 0.8 |
| lexsort_to_indices, 1 column | Int64 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 1.5 | 1.0 |
| lexsort_to_indices, 1 column | Int64 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.4 | 0.9 |
| desc, nulls_first | Int64 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 1.7 | 1.0 |
| desc, nulls_first | Int64 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.5 | 0.9 |
| desc, nulls_last | Int64 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 1.5 | 1.0 |
| desc, nulls_last | Int64 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.3 | 0.8 |
| asc, nulls_last | Int64 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 1.5 | 1.0 |
| asc, nulls_last | Int64 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.2 | 0.8 |
| asc, limit 10 | Int64 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 0.2 | 1.0 |
| asc, limit 10 | Int64 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 0.2 | 0.9 |
| lexsort_to_indices, 1 column | Utf8 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 2.7 | 1.0 |
| lexsort_to_indices, 1 column | Utf8 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.2 | 0.4 |
| desc, nulls_first | Utf8 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 3.1 | 1.0 |
| desc, nulls_first | Utf8 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.3 | 0.4 |
| desc, nulls_last | Utf8 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 2.7 | 1.0 |
| desc, nulls_last | Utf8 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.2 | 0.5 |
| asc, nulls_last | Utf8 | 65536 | 1 | 1572920 | 1.00 | 4 | 1310776 | 2.6 | 1.0 |
| asc, nulls_last | Utf8 | 65536 | 32 | 1574656 | 1.00 | 128 | 41016 | 1.2 | 0.5 |
| asc, limit 10 | Utf8 | 65536 | 1 | 1310816 | 1.00 | 4 | 1310720 | 0.2 | 1.0 |
| asc, limit 10 | Utf8 | 65536 | 32 | 1313792 | 1.00 | 128 | 40960 | 0.3 | 1.4 |

One slice of 8192 rows from the middle of a 1048576-row parent, against the same rows rebuilt

| type | limit | slice bytes | fresh bytes | ratio | slice allocs | fresh allocs | slice ms (indicative) | fresh ms (indicative) | same indices |
|---|--:|--:|--:|--:|--:|--:|--:|--:|---|
| List<Int64> | none | 84182340 | 919120 | 91.6 | 6 | 6 | 213.78 | 0.98 | true |
| List<Int64> | 10 | 84182340 | 919120 | 91.6 | 6 | 6 | 193.20 | 0.74 | true |
| LargeList<Int64> | none | 84182340 | 919120 | 91.6 | 6 | 6 | 223.35 | 0.99 | true |
| LargeList<Int64> | 10 | 84182340 | 919120 | 91.6 | 6 | 6 | 211.75 | 0.71 | true |
| List<Utf8> | none | 117750396 | 1181888 | 99.6 | 6 | 6 | 1045.08 | 2.42 | true |
| List<Utf8> | 10 | 117750396 | 1181888 | 99.6 | 6 | 6 | 934.38 | 1.78 | true |
| ListView<Int64> | none | 84182340 | 919120 | 91.6 | 6 | 6 | 198.44 | 0.86 | true |
| ListView<Int64> | 10 | 84182340 | 919120 | 91.6 | 6 | 6 | 210.91 | 0.76 | true |
| Dictionary<Int32,Utf8> | none | 14811192 | 358572 | 41.3 | 6 | 6 | 60.63 | 0.61 | true |
| Dictionary<Int32,Utf8> | 10 | 14811192 | 358572 | 41.3 | 6 | 6 | 63.85 | 0.49 | true |
| FixedSizeList<Int64,4> | none | 917560 | 917560 | 1.0 | 6 | 6 | 0.97 | 0.97 | true |
| FixedSizeList<Int64,4> | 10 | 917560 | 917560 | 1.0 | 6 | 6 | 0.75 | 0.74 | true |
| Int64 | none | 196664 | 196664 | 1.0 | 4 | 4 | 0.15 | 0.14 | true |
| Int64 | 10 | 196664 | 196664 | 1.0 | 4 | 4 | 0.02 | 0.02 | true |
| Utf8 | none | 196664 | 196664 | 1.0 | 4 | 4 | 0.15 | 0.14 | true |
| Utf8 | 10 | 163936 | 163936 | 1.0 | 4 | 4 | 0.02 | 0.02 | true |
