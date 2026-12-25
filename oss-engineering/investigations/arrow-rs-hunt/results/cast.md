
## redundant copies in cast (single array)
| cast | N | bytes | ms (indicative) |
|---|---:|---:|---:|
| LargeUtf8 -> BinaryView | 65536 | 4178872 | 1.131 |
| Utf8 -> BinaryView | 65536 | 1048896 | 0.328 |
| LargeUtf8 -> Utf8View | 65536 | 1048896 | 0.289 |
| FixedSizeBinary(16) -> Binary | 65536 | 1310988 | 0.386 |
| FixedSizeBinary(16) -> LargeBinary | 65536 | 1573152 | 0.333 |
| FixedSizeBinary(16) -> BinaryView | 65536 | 3130296 | 0.639 |
| LargeUtf8 -> BinaryView | 262144 | 16762216 | 4.153 |
| Utf8 -> BinaryView | 262144 | 4194624 | 1.336 |
| LargeUtf8 -> Utf8View | 262144 | 4194624 | 1.312 |
| FixedSizeBinary(16) -> Binary | 262144 | 5243148 | 1.955 |
| FixedSizeBinary(16) -> LargeBinary | 262144 | 6291744 | 1.647 |
| FixedSizeBinary(16) -> BinaryView | 262144 | 10470680 | 1.390 |
