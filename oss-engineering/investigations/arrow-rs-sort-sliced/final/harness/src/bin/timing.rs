//! Wall-clock timings of `sort_to_indices` for inputs the criterion benchmarks do not cover:
//! unsliced and compact arrays where a fixed cost per row would show, very small arrays, a
//! list view produced by `take`, and the alternative of calling `minify` before sorting.
//!
//! Prints `case<TAB>median us<TAB>min us<TAB>samples`. Each sample is the mean of enough
//! calls to fill about 20 ms. An optional argument keeps only the cases whose name contains it.
use std::hint::black_box;
use std::time::{Duration, Instant};

use arrow_array::*;
use arrow_ord::sort::sort_to_indices;
use arrow_select::minify::minify;
use sort_sliced_final_harness::*;

fn time(name: &str, f: &mut dyn FnMut()) {
    // Warm up and choose how many calls make one sample
    let t = Instant::now();
    let mut calls = 0u32;
    while t.elapsed() < Duration::from_millis(300) {
        f();
        calls += 1;
    }
    let per_call = t.elapsed().as_secs_f64() / calls as f64;
    let batch = ((0.02 / per_call) as u32).max(1);
    let mut samples = (0..41)
        .map(|_| {
            let t = Instant::now();
            for _ in 0..batch {
                f();
            }
            t.elapsed().as_secs_f64() * 1e6 / batch as f64
        })
        .collect::<Vec<_>>();
    samples.sort_by(f64::total_cmp);
    println!(
        "{name}\t{:.3}\t{:.3}\t{}",
        samples[samples.len() / 2],
        samples[0],
        samples.len()
    );
}

fn sort(a: &dyn Array) {
    black_box(sort_to_indices(black_box(a), None, None).unwrap());
}

fn main() {
    let big = 1usize << 18;
    let small = 1usize << 12;
    let filter = std::env::args().nth(1).unwrap_or_default();
    let run = |name: &str, f: &mut dyn FnMut()| {
        if name.contains(&filter) {
            time(name, f);
        }
    };

    // Unsliced arrays: the child holds exactly what the rows use
    type Len = fn(usize) -> usize;
    let shapes: [(&str, Len, Child, bool); 7] = [
        ("<i64>[0-8]", random_len, Child::Int, false),
        ("<i64>[0-8] 10% null elements", random_len, Child::IntNulls, false),
        ("<i64>[0-8] 10% null rows", random_len, Child::Int, true),
        ("<i64>[1] sorted child", |_| 1, Child::IntSorted, false),
        ("<bool>[1]", |_| 1, Child::Bool, false),
        ("<i64> all rows empty", |_| 0, Child::Int, false),
        ("<utf8 16>[0-8]", random_len, Child::Str(16), false),
    ];
    for rows in [big, small] {
        for (name, len, kind, null_rows) in shapes {
            let l = list(rows, len, kind, null_rows);
            let v = ListViewArray::from(l.clone());
            run(&format!("unsliced List{name} rows={rows}"), &mut || sort(&l));
            run(&format!("unsliced ListView{name} rows={rows}"), &mut || sort(&v));
        }
    }

    // Very small arrays: the fixed cost per call
    for rows in [1usize, 8, 64] {
        let l = list(rows, |_| 1, Child::Int, false);
        let v = ListViewArray::from(l.clone());
        run(&format!("tiny List<i64>[1] rows={rows}"), &mut || sort(&l));
        run(&format!("tiny ListView<i64>[1] rows={rows}"), &mut || sort(&v));
    }

    // A list view whose rows are spread over the whole child, as `take` leaves them. The
    // range of the rows is then nearly the whole child, so nothing is gained.
    let v = ListViewArray::from(list(big, random_len, Child::Int, false));
    let spread = taken(&v, small);
    run("taken ListView<i64>[0-8] 2^12 rows from 2^18", &mut || sort(&spread));

    // A slice sorted directly, sorted after `minify` (which copies the visible values), and
    // the same rows when they are already compact
    for (name, kind) in [
        ("<i64>[0-8]", Child::Int),
        ("<utf8 16>[0-8]", Child::Str(16)),
        ("<utf8 256>[0-8]", Child::Str(256)),
    ] {
        let l = list(big, random_len, kind, false);
        let s = l.slice(big / 2, small);
        run(&format!("slice List{name} 2^12 of 2^18"), &mut || sort(&s));
        run(
            &format!("slice List{name} 2^12 of 2^18, minify then sort"),
            &mut || sort(&minify(black_box(&s)).unwrap()),
        );
        let c = minify(&s).unwrap();
        run(
            &format!("slice List{name} 2^12 of 2^18, already compact"),
            &mut || sort(&c),
        );
    }
}
