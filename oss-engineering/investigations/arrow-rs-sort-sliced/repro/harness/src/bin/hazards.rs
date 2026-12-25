//! Other arrow-ord paths whose cost may follow the parent. Times are indicative only.
use std::hint::black_box;
use std::sync::Arc;
use std::time::Instant;

use arrow_array::types::Int32Type;
use arrow_array::*;
use arrow_ord::sort::{sort, sort_to_indices};
use arrow_ord::{cmp, partition::partition, rank::rank};
use sort_sliced_repro::*;

#[global_allocator]
static A: Counting = Counting;

fn show(name: &str, s: &ArrayRef, f: &ArrayRef, op: impl Fn(&ArrayRef)) {
    let one = |x: &ArrayRef| {
        op(x);
        let (_, c) = count(|| op(x));
        let ms = (0..5)
            .map(|_| {
                let t = Instant::now();
                op(x);
                t.elapsed().as_secs_f64() * 1e3
            })
            .fold(f64::MAX, f64::min);
        (c.bytes, ms)
    };
    let ((sb, st), (fb, ft)) = (one(s), one(f));
    println!("| {name} | {sb} | {fb} | {:.1} | {st:.3} | {ft:.3} |", sb as f64 / fb as f64);
}

fn ree(values: ArrayRef) -> ArrayRef {
    let ends = Int32Array::from_iter_values((1..=values.len() as i32).map(|x| x * 2));
    Arc::new(RunArray::<Int32Type>::try_new(&ends, values.as_ref()).unwrap())
}

fn main() {
    const N: usize = 1 << 20;
    println!("8192-row slice from the middle of a 1048576-row parent, against the same rows rebuilt\n");
    println!("| path | slice bytes | rebuilt bytes | ratio | slice ms (indicative) | rebuilt ms (indicative) |");
    println!("|---|--:|--:|--:|--:|--:|");
    let (from, len) = (N / 2, 8192);
    let dict = build("Dictionary<Int32,Utf8>", N);
    let ds = dict.slice(from, len);
    let df = compact(&ds);
    let list = build("List<Int64>", N);
    let ls = list.slice(from, len);
    let lf = compact(&ls);
    let r = &mut Rng(7);
    // REE parents have N logical rows in N/2 runs; from and len are even
    let rv = ints(r, N / 2);
    let ri = ree(rv.clone()).slice(from, len);
    let rif = ree(compact(&rv.slice(from / 2, len / 2)));
    let lv = build("List<Int64>", N / 2);
    let rl = ree(lv.clone()).slice(from, len);
    let rlf = ree(compact(&lv.slice(from / 2, len / 2)));
    let str1 = StringArray::new_scalar("8000000000000000");
    let int1 = Int64Array::new_scalar(0);

    show("cmp::lt(Dictionary, scalar)", &ds, &df, |x| {
        black_box(cmp::lt(x, &str1).unwrap());
    });
    show("cmp::eq(Dictionary, Dictionary)", &ds, &df, |x| {
        black_box(cmp::eq(x, x).unwrap());
    });
    show("partition(Dictionary)", &ds, &df, |x| {
        black_box(partition(std::slice::from_ref(x)).unwrap());
    });
    show("partition(List)", &ls, &lf, |x| {
        black_box(partition(std::slice::from_ref(x)).unwrap());
    });
    show("cmp::lt(REE<Int64>, scalar)", &ri, &rif, |x| {
        black_box(cmp::lt(x, &int1).unwrap());
    });
    show("cmp::eq(REE<Int64>, REE<Int64>)", &ri, &rif, |x| {
        black_box(cmp::eq(x, x).unwrap());
    });
    show("partition(REE<Int64>)", &ri, &rif, |x| {
        black_box(partition(std::slice::from_ref(x)).unwrap());
    });
    show("sort_to_indices(REE<Int64>)", &ri, &rif, |x| {
        black_box(sort_to_indices(x, None, None).unwrap());
    });
    show("sort_to_indices(REE<List<Int64>>)", &rl, &rlf, |x| {
        black_box(sort_to_indices(x, None, None).unwrap());
    });
    show("sort(REE<Int64>)", &ri, &rif, |x| {
        black_box(sort(x, None).unwrap());
    });
    let i = build("Int64", N).slice(from, len);
    show("rank(Int64) (control)", &i, &compact(&i), |x| {
        black_box(rank(x, None).unwrap());
    });
}
