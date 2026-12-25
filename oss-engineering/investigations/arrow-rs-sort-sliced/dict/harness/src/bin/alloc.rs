//! Bytes requested and allocator calls of the public sort_to_indices, 8,192 rows.
use dict_sort_harness::*;
use rand::distr::Alphanumeric;
use rand::{Rng, SeedableRng, rngs::StdRng};
use std::sync::Arc;

use arrow_array::*;
use arrow_ord::sort::sort_to_indices;

#[global_allocator]
static A: Counting = Counting;

fn main() {
    let n = 8192usize;
    println!("| values | values/rows | Utf8[10] bytes / calls | Int64 bytes / calls |\n|---:|---:|---:|---:|");
    for d in [128, 8192, 16384, 32767, 32768, 50_000, 131_072, 524_288] {
        let mut r = StdRng::seed_from_u64(42);
        let s: ArrayRef = Arc::new(StringArray::from_iter_values((0..d).map(|_| {
            (&mut r).sample_iter(&Alphanumeric).take(10).map(char::from).collect::<String>()
        })));
        let i: ArrayRef = Arc::new(Int64Array::from_iter_values((0..d).map(|_| r.random::<i64>())));
        let keys: Int32Array = (0..n).map(|_| Some(r.random_range(0..d as i32))).collect();
        let cells: Vec<String> = [s, i]
            .into_iter()
            .map(|v| {
                let dict = D::new(keys.clone(), v);
                let (_, b, c) = counted(|| sort_to_indices(&dict, None, None).unwrap());
                format!("{b} / {c}")
            })
            .collect();
        println!("| {d} | {:.2} | {} |", d as f64 / n as f64, cells.join(" | "));
    }
}
