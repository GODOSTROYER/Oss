//! Runs `sort_to_indices` a fixed number of times, for counting instructions and simulated
//! branch mispredictions under valgrind (`valgrind --tool=cachegrind --cache-sim=no`, with
//! `--branch-sim=yes` for branches). The count for one call is
//! `(count(n calls) - count(0 calls)) / n`, which removes the cost of building the input.
//!
//! With `inputs` above 1 the calls rotate through that many arrays with different values and,
//! for the shapes with random row lengths, different row lengths. A branch that depends on
//! the data cannot be learned from one array to the next then, as it cannot in real use.
//!
//! usage: count <case> <calls> [rows, default 4096] [inputs, default 1]
use std::hint::black_box;

use arrow_array::*;
use arrow_ord::sort::sort_to_indices;
use sort_sliced_final_harness::*;

fn main() {
    let mut args = std::env::args().skip(1);
    let case = args.next().expect("case");
    let calls: usize = args.next().expect("calls").parse().expect("number of calls");
    let rows: usize = args.next().map_or(1 << 12, |r| r.parse().expect("number of rows"));
    let (kind, null_rows, one) = match case.split_once('-').expect("kind-shape").1 {
        "i64" => (Child::Int, false, false),
        "i64-nullrows" => (Child::Int, true, false),
        "i64-nullelems" => (Child::IntNulls, false, false),
        "bool1" => (Child::Bool, false, true),
        "sorted1" => (Child::IntSorted, false, true),
        other => panic!("unknown shape {other}"),
    };
    let inputs: u64 = args.next().map_or(1, |r| r.parse().expect("number of inputs"));
    let arrays: Vec<ArrayRef> = (0..inputs)
        .map(|salt| {
            let len = |i| if one { 1 } else { random_len_salted(i, salt) };
            let l = list_salted(rows, len, kind, null_rows, salt);
            if case.starts_with("view-") {
                std::sync::Arc::new(ListViewArray::from(l)) as ArrayRef
            } else if case.starts_with("list-") {
                std::sync::Arc::new(l)
            } else {
                panic!("case must start with list- or view-")
            }
        })
        .collect();
    for a in arrays.iter().cycle().take(calls) {
        black_box(sort_to_indices(black_box(a), None, None).unwrap());
    }
}
