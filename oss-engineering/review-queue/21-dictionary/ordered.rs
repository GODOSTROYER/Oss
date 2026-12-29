// Diagnostic on copied modules. Counters measure work and invalidate timing.
#![allow(dead_code)]
mod binary_like;
mod binary_predicate;
mod like;
mod predicate;

use arrow_array::{Array, DictionaryArray, Int32Array, StringViewArray};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

static EVALS: AtomicUsize = AtomicUsize::new(0);
static SEARCHES: AtomicUsize = AtomicUsize::new(0);
static PACKED: AtomicUsize = AtomicUsize::new(0);
static SPARSE: AtomicUsize = AtomicUsize::new(0);

fn main() {
    let side = std::env::args().nth(1).unwrap();
    assert!(matches!(side.as_str(), "base" | "after"));
    let pattern = StringViewArray::new_scalar(format!("{}%", "%ab".repeat(32)));
    let hit = "ab".repeat(128);
    let miss = "ab".repeat(31) + &"x".repeat(194);
    assert_eq!((hit.len(), miss.len()), (256, 256));

    let limit = 1024 * (usize::BITS as usize / 2);
    for d in [8191, 8192, limit, limit + 1] {
        let mut values = vec![Some("x"); d];
        values[d - 3] = None;
        values[d - 2] = Some(&miss);
        values[d - 1] = Some(&hit);
        let values = Arc::new(StringViewArray::from(values));
        let k = d as i32 - 1;
        let cycle = [Some(k), Some(k - 1), None, Some(k - 2)];
        let keys = Int32Array::from_iter(
            [Some(0), Some(1), Some(2)]
                .into_iter()
                .chain(cycle.into_iter().cycle().take(1024)),
        );
        let input = DictionaryArray::new(keys, values).slice(3, 1024);
        input.to_data().validate_full().unwrap();
        let actual = like::like(&input, &pattern).unwrap();
        let answers = [Some(true), Some(false), None, None];
        assert_eq!(actual.len(), 1024);
        for (row, result) in actual.iter().enumerate() {
            assert_eq!(result, answers[row % 4], "row {row}");
        }
        let evals = EVALS.swap(0, Relaxed);
        let searches = SEARCHES.swap(0, Relaxed);
        let packed = PACKED.swap(0, Relaxed);
        let sparse = SPARSE.swap(0, Relaxed);
        // The full scan visits every slot, including the empty physical null.
        // Cold slots fail on search one. Both hot values need all 32 searches.
        let expected = if side == "base" || d < 8192 {
            (d, d - 2 + 64, 0, 0)
        } else if d <= limit {
            (2, 64, 512, 0)
        } else {
            (2, 64, 0, 512)
        };
        println!(
            "{side} d={d} rows=1024 true={} null={} evaluations={evals} searches={searches} packed_lookups={packed} map_lookups={sparse}",
            actual.true_count(),
            actual.null_count()
        );
        assert_eq!((evals, searches, packed, sparse), expected);
    }
}
