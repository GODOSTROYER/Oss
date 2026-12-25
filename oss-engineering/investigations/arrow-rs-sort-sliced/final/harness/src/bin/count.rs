//! Runs `sort_to_indices` a fixed number of times on one input, for instruction counting under
//! valgrind (`valgrind --tool=cachegrind --cache-sim=no`). The count for one call is
//! `(Ir(n calls) - Ir(0 calls)) / n`, which removes the cost of building the input.
//!
//! usage: count <case> <calls> [rows, default 4096]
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
    let len: fn(usize) -> usize = if one { |_| 1 } else { random_len };
    let l = list(rows, len, kind, null_rows);
    let a: ArrayRef = if case.starts_with("view-") {
        std::sync::Arc::new(ListViewArray::from(l))
    } else if case.starts_with("list-") {
        std::sync::Arc::new(l)
    } else {
        panic!("case must start with list- or view-")
    };
    for _ in 0..calls {
        black_box(sort_to_indices(black_box(&a), None, None).unwrap());
    }
}
