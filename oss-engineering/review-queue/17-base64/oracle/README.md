# Check each decoded row against the engine

[Driver](oracle.rs) · [Summary check](check.py) · [Replay](../engine/replay.sh)

The driver decodes each non-null row separately through the chosen Base64
engine. It compares these values with the public Arrow array kernel. It also
checks the entire first error message, null bitmap and offsets, validates
the output and checks the physical buffer length on all three versions that
truncate it. Unexpected errors stop the run.

Each CSV covers two offset widths and five engine settings. These include
standard and URL-safe alphabets with and without padding plus a tolerant
configuration. Each setting is tested directly and through a wrapper that
insists on the full conservative estimate. The wrapper delegates to the same
engine once it has enough space. This is an intentionally stricter stress test.
See the [contract discussion](../engine/#what-to-check).

| Kernel | Decoded | Correct input errors | Buffer error on valid data | Buffer error hiding an input error |
|---|---:|---:|---:|---:|
| [Main](base.csv) | 220,436 | 565,858 | 100 | 3,846 |
| [PR 12910](pr.csv) | 220,406 | 565,328 | 130 | 4,376 |
| [Main with the fix](fixed.csv) | 220,536 | 569,704 | 0 | 0 |
| [PR with the adapted fix](fixed-pr.csv) | 220,536 | 569,704 | 0 | 0 |

Each row totals 790,240 array checks. All buffer errors in the first two
rows came from the wrapper. The built-in engines produced the same logical
results on all four builds. The fixtures deliberately stress short inputs.
These counts cannot estimate how often the problem occurs in applications.

The ten fixture families include strings up to four symbols from a
seven-symbol alphabet, variations in the last byte, pairs and triples of
valid rows, nulls with physical data, sliced arrays and larger dense arrays.
`gap1` and `gap2` count cases where rounding the full input backing buffer
to a complete group alone would leave too little space. They are model
outputs, separate from the observed errors.

Run `python3 -B check.py` to validate the saved CSVs or supply a directory
containing a fresh set. The [Cargo replay](../engine/replay.sh) builds
all four variants from the pinned revisions and compares all 800 records.
