8192-row slice from the middle of a 1048576-row parent, against the same rows rebuilt

| path | slice bytes | rebuilt bytes | ratio | slice ms (indicative) | rebuilt ms (indicative) |
|---|--:|--:|--:|--:|--:|
| cmp::lt(Dictionary, scalar) | 66776 | 2256 | 29.6 | 1.617 | 0.025 |
| cmp::eq(Dictionary, Dictionary) | 132152 | 132152 | 1.0 | 0.058 | 0.021 |
| partition(Dictionary) | 132552 | 132552 | 1.0 | 0.065 | 0.026 |
| partition(List) | 1448 | 1448 | 1.0 | 0.045 | 0.045 |
| cmp::lt(REE<Int64>, scalar) | 66672 | 1648 | 40.5 | 0.366 | 0.031 |
| cmp::eq(REE<Int64>, REE<Int64>) | 8389688 | 66616 | 125.9 | 0.488 | 0.024 |
| partition(REE<Int64>) | 1416 | 1416 | 1.0 | 0.389 | 0.218 |
| sort_to_indices(REE<Int64>) | 164064 | 164064 | 1.0 | 0.076 | 0.063 |
| sort_to_indices(REE<List<Int64>>) | 42165288 | 524168 | 80.4 | 92.949 | 0.461 |
| sort(REE<Int64>) | 165128 | 165128 | 1.0 | 0.067 | 0.060 |
| rank(Int64) (control) | 163840 | 163840 | 1.0 | 0.146 | 0.134 |
