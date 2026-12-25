//! Wall-clock timings of `sort_to_indices` for inputs the criterion benchmarks do not cover:
//! unsliced and compact arrays where a fixed cost per row would show, very small arrays, a
//! list view produced by `take`, and the alternative of calling `minify` before sorting.
//!
//! Prints `case<TAB>median us<TAB>min us<TAB>samples`. Each sample is the mean of enough
//! calls to fill about 20 ms.
//!
//! Small inputs are sorted in rotation: 64 arrays of the same shape with different values,
//! one per call. Sorting one small array again and again lets the branch predictor learn
//! that array, and how well it learns depends on code and data placement more than on the
//! code being measured (see `../../../../benchmarks/candidate/arrow-rs-sort-sliced.md`).
//! The cases named "one input repeated" keep the old behaviour for comparison.
//!
//! usage: timing            run every case
//!        timing --list     print the case names
//!        timing --exact N  run the case named N
//!        timing S          run the cases whose name contains S
use std::hint::black_box;
use std::time::{Duration, Instant};

use arrow_array::*;
use arrow_ord::sort::sort_to_indices;
use arrow_select::minify::minify;
use sort_sliced_final_harness::*;

/// How many different inputs a small case rotates through
const K: usize = 64;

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

/// Times one call per input, going round the inputs
fn rotate<A: Array>(name: &str, inputs: &[A]) {
    let mut next = 0;
    time(name, &mut || {
        sort(&inputs[next]);
        next = (next + 1) % inputs.len();
    });
}

fn views(lists: &[ListArray]) -> Vec<ListViewArray> {
    lists.iter().cloned().map(ListViewArray::from).collect()
}

enum Mode {
    List,
    Exact(String),
    Contains(String),
}

fn main() {
    let big = 1usize << 18;
    let small = 1usize << 12;
    let mut args = std::env::args().skip(1);
    let mode = match args.next().as_deref() {
        Some("--list") => Mode::List,
        Some("--exact") => Mode::Exact(args.next().expect("case name")),
        other => Mode::Contains(other.unwrap_or_default().to_string()),
    };
    let want = |name: &str| match &mode {
        Mode::List => {
            println!("{name}");
            false
        }
        Mode::Exact(n) => name == n,
        Mode::Contains(s) => name.contains(s),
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
    // 2^18 rows: one input. It is far too large for a predictor to learn.
    for (name, len, kind, null_rows) in shapes {
        let list_name = format!("unsliced List{name} rows={big}");
        let view_name = format!("unsliced ListView{name} rows={big}");
        let (l, v) = (want(&list_name), want(&view_name));
        if l || v {
            let input = list(big, len, kind, null_rows);
            if l {
                time(&list_name, &mut || sort(&input));
            }
            if v {
                let input = ListViewArray::from(input);
                time(&view_name, &mut || sort(&input));
            }
        }
    }
    // 2^12 rows: K inputs in rotation, then one input repeated
    for (inputs, suffix) in [(K, ""), (1, ", one input repeated")] {
        for (name, len, kind, null_rows) in shapes {
            let list_name = format!("unsliced List{name} rows={small}{suffix}");
            let view_name = format!("unsliced ListView{name} rows={small}{suffix}");
            let (l, v) = (want(&list_name), want(&view_name));
            if l || v {
                let lists = (0..inputs as u64)
                    .map(|salt| list_salted(small, len, kind, null_rows, salt))
                    .collect::<Vec<_>>();
                if l {
                    rotate(&list_name, &lists);
                }
                if v {
                    rotate(&view_name, &views(&lists));
                }
            }
        }
    }

    // Very small arrays: the fixed cost per call
    for rows in [1usize, 8, 64] {
        let list_name = format!("tiny List<i64>[1] rows={rows}");
        let view_name = format!("tiny ListView<i64>[1] rows={rows}");
        let (l, v) = (want(&list_name), want(&view_name));
        if l || v {
            let lists = (0..K as u64)
                .map(|salt| list_salted(rows, |_| 1, Child::Int, false, salt))
                .collect::<Vec<_>>();
            if l {
                rotate(&list_name, &lists);
            }
            if v {
                rotate(&view_name, &views(&lists));
            }
        }
    }

    // A list view whose rows are spread over the whole child, as `take` leaves them. The
    // range of the rows is then nearly the whole child, so nothing is gained.
    let name = "taken ListView<i64>[0-8] 2^12 rows from 2^18";
    if want(name) {
        let v = ListViewArray::from(list(big, random_len, Child::Int, false));
        let spread = taken(&v, small);
        time(name, &mut || sort(&spread));
    }

    // K slices of one array sorted directly, sorted after `minify` (which copies the
    // visible values), and the same rows when they are already compact
    for (name, kind) in [
        ("<i64>[0-8]", Child::Int),
        ("<utf8 16>[0-8]", Child::Str(16)),
        ("<utf8 256>[0-8]", Child::Str(256)),
    ] {
        let names = [
            format!("slice List{name} 2^12 of 2^18"),
            format!("slice List{name} 2^12 of 2^18, minify then sort"),
            format!("slice List{name} 2^12 of 2^18, already compact"),
        ];
        let wanted = [want(&names[0]), want(&names[1]), want(&names[2])];
        if wanted.contains(&true) {
            let l = list(big, random_len, kind, false);
            let slices = (0..K)
                .map(|i| l.slice((i * 4099) % (big - small), small))
                .collect::<Vec<_>>();
            if wanted[0] {
                rotate(&names[0], &slices);
            }
            if wanted[1] {
                let mut next = 0;
                time(&names[1], &mut || {
                    sort(&minify(black_box(&slices[next])).unwrap());
                    next = (next + 1) % K;
                });
            }
            if wanted[2] {
                let compact = slices
                    .iter()
                    .map(|s| minify(s).unwrap())
                    .collect::<Vec<_>>();
                rotate(&names[2], &compact);
            }
        }
    }
}
