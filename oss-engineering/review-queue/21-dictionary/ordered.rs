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
static BITMAP_LOOKUPS: AtomicUsize = AtomicUsize::new(0);
static BITMAP_MISSES: AtomicUsize = AtomicUsize::new(0);
static FIFO_HITS: AtomicUsize = AtomicUsize::new(0);
static FIFO_MISSES: AtomicUsize = AtomicUsize::new(0);

const ROWS: usize = 1024;
const LIMIT: usize = ROWS * (usize::BITS as usize / 2);

fn check(side: &str, d: usize, distinct: usize) {
    let pattern = StringViewArray::new_scalar(format!("{}%", "%ab".repeat(32)));
    let mut values = vec![Some("x"); d];
    let hot: Vec<_> = (0..distinct)
        .map(|i| {
            let pairs = if i % 2 == 0 { 127 } else { 31 };
            let s = format!(
                "{}{i:02}",
                "ab".repeat(pairs) + &"x".repeat(254 - 2 * pairs)
            );
            assert_eq!(s.len(), 256);
            s
        })
        .collect();
    for (i, s) in hot.iter().enumerate() {
        values[d - 1 - i] = Some(s);
    }
    // Two hot keys alternate with a null key and a null value. The eight-
    // and nine-key cycles use all 1,024 rows to exercise FIFO replacement.
    let last = d as i32 - 1;
    let key = |i: usize| Some(last - (i % distinct) as i32);
    let keys = if distinct == 2 {
        values[d - 3] = None;
        [key(0), key(1), None, Some(last - 2)].repeat(ROWS / 4)
    } else {
        (0..ROWS).map(key).collect()
    };
    let keys = Int32Array::from_iter([Some(0), Some(1), Some(2)].into_iter().chain(keys));
    let values = Arc::new(StringViewArray::from(values));
    let input = DictionaryArray::new(keys, values).slice(3, ROWS);
    input.to_data().validate_full().unwrap();
    let actual = like::like(&input, &pattern).unwrap();
    assert_eq!(actual.len(), ROWS);
    for (i, answer) in actual.iter().enumerate() {
        let expected = if distinct == 2 {
            [Some(true), Some(false), None, None][i % 4]
        } else {
            Some(i % distinct % 2 == 0)
        };
        assert_eq!(answer, expected, "row {i}");
    }
    let evals = EVALS.swap(0, Relaxed);
    let searches = SEARCHES.swap(0, Relaxed);
    let bitmap_misses = BITMAP_MISSES.swap(0, Relaxed);
    let bitmap_hits = BITMAP_LOOKUPS
        .swap(0, Relaxed)
        .checked_sub(bitmap_misses)
        .unwrap();
    let fifo_hits = FIFO_HITS.swap(0, Relaxed);
    let fifo_misses = FIFO_MISSES.swap(0, Relaxed);
    // Cold slots fail on search one. Every hot value needs all 32 searches.
    let valid = if distinct == 2 { ROWS / 2 } else { ROWS };
    let expected = if side == "base" || d < ROWS * 8 {
        (d, d - distinct + 32 * distinct, 0, 0, 0, 0)
    } else if d <= LIMIT {
        (distinct, 32 * distinct, valid - distinct, distinct, 0, 0)
    } else {
        let calls = if distinct <= 8 { distinct } else { valid };
        (calls, 32 * calls, 0, 0, valid - calls, calls)
    };
    println!(
        "{side} d={d} keys={distinct} rows={ROWS} true={} null={} evaluations={evals} searches={searches} bitmap_hits={bitmap_hits} bitmap_misses={bitmap_misses} fifo_hits={fifo_hits} fifo_misses={fifo_misses}",
        actual.true_count(),
        actual.null_count()
    );
    assert_eq!(
        (
            evals,
            searches,
            bitmap_hits,
            bitmap_misses,
            fifo_hits,
            fifo_misses
        ),
        expected
    );
}

fn main() {
    let side = std::env::args().nth(1).unwrap();
    assert!(matches!(side.as_str(), "base" | "after"));
    for d in [8191, 8192, LIMIT, LIMIT + 1] {
        for distinct in [2, 8, 9] {
            check(&side, d, distinct);
        }
    }
}
