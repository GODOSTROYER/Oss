//! Loop one case for a sampling profiler: profile <kind> <parent rows> <slices> <seconds>
use std::hint::black_box;
use std::time::{Duration, Instant};

use arrow_ord::sort::sort_to_indices;
use sort_sliced_repro::build;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (n, k): (usize, usize) = (a[2].parse().unwrap(), a[3].parse().unwrap());
    let arr = build(&a[1], n);
    let end = Instant::now() + Duration::from_secs(a[4].parse().unwrap());
    let mut calls = 0;
    while Instant::now() < end {
        for i in 0..k {
            black_box(sort_to_indices(&arr.slice(i * (n / k), n / k), None, None).unwrap());
            calls += 1;
        }
    }
    println!("{calls} calls");
}
