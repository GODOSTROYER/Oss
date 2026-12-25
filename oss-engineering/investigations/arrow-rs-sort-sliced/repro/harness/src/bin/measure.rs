//! Allocation counts are deterministic; wall times are indicative only.
use std::hint::black_box;
use std::time::Instant;

use arrow_array::{Array, ArrayRef};
use arrow_ord::sort::{SortColumn, SortOptions, lexsort_to_indices, sort_to_indices};
use sort_sliced_repro::*;

#[global_allocator]
static A: Counting = Counting;

const ASC: SortOptions = SortOptions { descending: false, nulls_first: true };

/// Counts from one run (checked against a second), best of `reps` wall times in ms.
fn run(reps: usize, f: impl Fn()) -> (Count, f64) {
    f(); // warm up anything lazily initialised
    let (_, a) = count(&f);
    let (_, b) = count(&f);
    assert_eq!(a, b, "allocation counts must be deterministic");
    let best = (0..reps)
        .map(|_| {
            let t = Instant::now();
            f();
            t.elapsed().as_secs_f64() * 1e3
        })
        .fold(f64::MAX, f64::min);
    (a, best)
}

fn slices(a: &ArrayRef, k: usize) -> Vec<ArrayRef> {
    let n = a.len() / k;
    (0..k).map(|i| a.slice(i * n, n)).collect()
}

fn row(what: &str, kind: &str, n: usize, k: usize, c: Count, base: Count, ms: f64, bms: f64) {
    println!(
        "| {what} | {kind} | {n} | {k} | {} | {:.2} | {} | {} | {ms:.1} | {:.1} |",
        c.bytes,
        c.bytes as f64 / base.bytes as f64,
        c.calls,
        c.peak,
        ms / bms
    );
}

fn main() {
    println!("| call | type | parent rows | slices | bytes allocated | bytes vs k=1 | allocations | peak live bytes | ms (indicative) | ms vs k=1 |");
    println!("|---|---|--:|--:|--:|--:|--:|--:|--:|--:|");
    for n in [65_536, 262_144] {
        for kind in KINDS {
            let a = build(kind, n);
            let mut base = None;
            for k in [1, 8, 32, 128] {
                let s = slices(&a, k);
                let reps = if k >= 32 { 1 } else { 3 };
                let (c, ms) = run(reps, || {
                    for x in &s {
                        black_box(sort_to_indices(x, Some(ASC), None).unwrap());
                    }
                });
                let (b, bms) = *base.get_or_insert((c, ms));
                row("sort_to_indices", kind, n, k, c, b, ms, bms);
            }
        }
    }

    println!("\nVariants, parent 65536 rows\n");
    println!("| call | type | parent rows | slices | bytes allocated | bytes vs k=1 | allocations | peak live bytes | ms (indicative) | ms vs k=1 |");
    println!("|---|---|--:|--:|--:|--:|--:|--:|--:|--:|");
    let n = 65_536;
    for kind in KINDS {
        let a = build(kind, n);
        for (name, lex, descending, nulls_first, limit) in [
            ("lexsort_to_indices, 1 column", true, false, true, None),
            ("desc, nulls_first", false, true, true, None),
            ("desc, nulls_last", false, true, false, None),
            ("asc, nulls_last", false, false, false, None),
            ("asc, limit 10", false, false, true, Some(10)),
        ] {
            let o = Some(SortOptions { descending, nulls_first });
            let mut base = None;
            for k in [1, 32] {
                let s = slices(&a, k);
                let (c, ms) = run(1, || {
                    for x in &s {
                        black_box(if lex {
                            let col = SortColumn { values: x.clone(), options: o };
                            lexsort_to_indices(&[col], limit).unwrap()
                        } else {
                            sort_to_indices(x, o, limit).unwrap()
                        });
                    }
                });
                let (b, bms) = *base.get_or_insert((c, ms));
                row(name, kind, n, k, c, b, ms, bms);
            }
        }
    }

    println!("\nOne slice of 8192 rows from the middle of a 1048576-row parent, against the same rows rebuilt\n");
    println!("| type | limit | slice bytes | fresh bytes | ratio | slice allocs | fresh allocs | slice ms (indicative) | fresh ms (indicative) | same indices |");
    println!("|---|--:|--:|--:|--:|--:|--:|--:|--:|---|");
    for kind in KINDS {
        let a = build(kind, 1 << 20);
        let s = a.slice(1 << 19, 8192);
        let f = compact(&s);
        assert_eq!(s.len(), f.len());
        for limit in [None, Some(10)] {
            let go = |x: &ArrayRef| sort_to_indices(x, Some(ASC), limit).unwrap();
            let (cs, ts) = run(3, || {
                black_box(go(&s));
            });
            let (cf, tf) = run(5, || {
                black_box(go(&f));
            });
            println!(
                "| {kind} | {} | {} | {} | {:.1} | {} | {} | {ts:.2} | {tf:.2} | {} |",
                limit.map_or("none".into(), |l| l.to_string()),
                cs.bytes,
                cf.bytes,
                cs.bytes as f64 / cf.bytes as f64,
                cs.calls,
                cf.calls,
                go(&s) == go(&f)
            );
        }
    }
}
