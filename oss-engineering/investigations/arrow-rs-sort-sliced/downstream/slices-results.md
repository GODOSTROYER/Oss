262144 rows, sorted as 32 pieces of 8192; bytes requested, best-of-3 ms
| type | input | implementation | bytes | ms (indicative) |
|---|---|---|---:|---:|
| List<Int64>, avg 8 | slices | stock crates.io 60.2.0 | 1350674464 | 3545.4 |
| List<Int64>, avg 8 | slices | toggle, stock path | 1350674464 | 3925.4 |
| List<Int64>, avg 8 | slices | toggle, Option A | 50070568 | 89.0 |
| List<Int64>, avg 8 | fresh | stock crates.io 60.2.0 | 47974004 | 131.6 |
| List<Int64>, avg 8 | fresh | toggle, stock path | 47974004 | 104.3 |
| List<Int64>, avg 8 | fresh | toggle, Option A | 47977588 | 63.2 |
| ListView<Int64>, avg 8 | slices | stock crates.io 60.2.0 | 1350952960 | 4176.9 |
| ListView<Int64>, avg 8 | slices | toggle, stock path | 1350952960 | 4398.4 |
| ListView<Int64>, avg 8 | slices | toggle, Option A | 50349064 | 84.2 |
| ListView<Int64>, avg 8 | fresh | stock crates.io 60.2.0 | 50345480 | 93.8 |
| ListView<Int64>, avg 8 | fresh | toggle, stock path | 50345480 | 72.6 |
| ListView<Int64>, avg 8 | fresh | toggle, Option A | 50349064 | 92.9 |
| Dictionary, 100 values | slices | stock crates.io 60.2.0 | 4285696 | 1.8 |
| Dictionary, 100 values | slices | toggle, stock path | 4285696 | 1.8 |
| Dictionary, 100 values | slices | toggle, Option A | 4285696 | 1.9 |
| Dictionary, 100 values | fresh | stock crates.io 60.2.0 | 4285696 | 1.8 |
| Dictionary, 100 values | fresh | toggle, stock path | 4285696 | 1.9 |
| Dictionary, 100 values | fresh | toggle, Option A | 4285696 | 1.8 |
| Dictionary, 131072 values | slices | stock crates.io 60.2.0 | 121636608 | 547.7 |
| Dictionary, 131072 values | slices | toggle, stock path | 121636608 | 483.0 |
| Dictionary, 131072 values | slices | toggle, Option A | 121636608 | 427.2 |
| Dictionary, 131072 values | fresh | stock crates.io 60.2.0 | 11310196 | 20.8 |
| Dictionary, 131072 values | fresh | toggle, stock path | 11310196 | 20.5 |
| Dictionary, 131072 values | fresh | toggle, Option A | 11310196 | 20.9 |
