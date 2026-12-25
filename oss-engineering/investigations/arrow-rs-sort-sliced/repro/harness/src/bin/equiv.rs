//! Differential check of the sub-range argument, against unmodified upstream code.
//! For each random (sliced) list array it builds the array that a sub-range rank
//! would see: same rows, child = values.slice(first, last - first), offsets rebased.
//! It asserts that sort_to_indices returns the SAME index vector, tie order included,
//! and that the order is right according to make_comparator.
use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::sync::Arc;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_ord::ord::make_comparator;
use arrow_ord::sort::{SortOptions, sort_to_indices};
use sort_sliced_repro::{Rng, field, nulls};

fn child(r: &mut Rng, n: usize, ty: usize) -> ArrayRef {
    let pct = [0, 20, 100][r.below(3)];
    let nb = nulls(r, n, pct);
    let valid = |i: usize| nb.as_ref().is_none_or(|b| b.is_valid(i));
    match ty {
        0 => {
            let v: ScalarBuffer<i64> = (0..n).map(|_| r.below(4) as i64).collect();
            Arc::new(Int64Array::new(v, nb))
        }
        1 => {
            let pool = [f64::NAN, -f64::NAN, 0.0, -0.0, 1.5, f64::INFINITY, f64::NEG_INFINITY];
            let v: ScalarBuffer<f64> = (0..n).map(|_| pool[r.below(7)]).collect();
            Arc::new(Float64Array::new(v, nb))
        }
        2 => Arc::new(BooleanArray::from_iter((0..n).map(|i| valid(i).then_some(r.below(2) == 0)))),
        3 | 4 | 5 => {
            // short values (inline views), or long ones sharing a 16-byte prefix
            let p = if ty == 4 { "" } else { "a-common-prefix-" };
            let v = (0..n).map(|i| valid(i).then(|| format!("{p}{}", r.below(30)))).collect::<Vec<_>>();
            if ty == 3 { Arc::new(StringArray::from(v)) } else { Arc::new(StringViewArray::from(v)) }
        }
        _ => unreachable!(),
    }
}

fn check(a: &dyn Array, b: &dyn Array, limit: Option<usize>, tag: &str) {
    for descending in [false, true] {
        for nulls_first in [false, true] {
            let o = SortOptions { descending, nulls_first };
            let x = sort_to_indices(a, Some(o), limit).unwrap();
            let y = sort_to_indices(b, Some(o), limit).unwrap();
            assert_eq!(x, y, "{tag} {o:?} {limit:?}");
            let cmp = make_comparator(a, a, o).unwrap();
            let v = x.values();
            assert!(v.windows(2).all(|w| cmp(w[0] as usize, w[1] as usize) != Ordering::Greater), "{tag} {o:?}");
            if let (Some(l), false) = (limit, v.is_empty()) {
                assert_eq!(v.len(), l.min(a.len()));
                let last = v[v.len() - 1] as usize;
                let better = (0..a.len()).filter(|i| cmp(*i, last) == Ordering::Less).count();
                assert!(better < v.len(), "{tag} {o:?} not the top rows");
            }
        }
    }
}

fn list<O: OffsetSizeTrait>(r: &mut Rng, ty: usize, seen: &mut BTreeMap<&'static str, usize>) {
    let max_rows = if r.below(4) == 0 { 600 } else { 40 };
    let n = 1 + r.below(max_rows);
    let lens: Vec<usize> = (0..n).map(|_| r.below(5)).collect();
    // unused elements before the first and after the last offset
    let (head, tail) = (r.below(6), r.below(6));
    let c = child(r, head + lens.iter().sum::<usize>() + tail, ty);
    let mut at = head;
    let mut off = vec![O::usize_as(at)];
    for l in &lens {
        at += l;
        off.push(O::usize_as(at));
    }
    let pct = [0, 25, 100][r.below(3)];
    // null rows keep their non-empty ranges
    let nb = nulls(r, n, pct);
    let a = GenericListArray::<O>::new(field(&c), OffsetBuffer::new(off.into()), c, nb);
    let s0 = r.below(n);
    let a = a.slice(s0, r.below(n - s0 + 1));
    let o = a.value_offsets();
    let (first, last) = (o[0].as_usize(), o[a.len()].as_usize());
    let reb: Vec<O> = o.iter().map(|x| O::usize_as(x.as_usize() - first)).collect();
    let sub = a.values().slice(first, last - first);
    if sub.null_count() == 0 && a.values().null_count() > 0 {
        *seen.entry("child nulls only outside the range").or_default() += 1;
    }
    if (0..a.len()).any(|i| a.is_null(i) && o[i] != o[i + 1]) {
        *seen.entry("null list row hiding elements").or_default() += 1;
    }
    let b = GenericListArray::<O>::new(field(a.values()), OffsetBuffer::new(reb.into()), sub, a.nulls().cloned());
    let limit = [None, Some(r.below(a.len() + 3))][r.below(2)];
    check(&a, &b, limit, "list");
    *seen.entry("List/LargeList arrays").or_default() += 1;
}

fn view<O: OffsetSizeTrait>(r: &mut Rng, ty: usize, seen: &mut BTreeMap<&'static str, usize>) {
    let max_rows = if r.below(4) == 0 { 600 } else { 40 };
    let n = 1 + r.below(max_rows);
    let m = r.below(200);
    let c = child(r, m, ty);
    // random ranges: overlapping, out of order, gaps; empty rows anywhere in 0..=m
    let (lo, hi) = (r.below(m + 1), m);
    let (mut off, mut size) = (vec![], vec![]);
    for _ in 0..n {
        let s = if r.below(4) == 0 { r.below(m + 1) } else { lo + r.below(hi - lo + 1) };
        let l = if s < lo { 0 } else { r.below(5).min(hi - s) };
        off.push(O::usize_as(s));
        size.push(O::usize_as(l));
    }
    let pct = [0, 25, 100][r.below(3)];
    let nb: Option<NullBuffer> = nulls(r, n, pct);
    let a = GenericListViewArray::<O>::new(field(&c), off.into(), size.into(), c, nb);
    let s0 = r.below(n);
    let a = a.slice(s0, r.below(n - s0 + 1));
    let vis = |i: usize| a.is_valid(i) && a.sizes()[i] > O::usize_as(0);
    let start = |i: usize| a.offsets()[i].as_usize();
    let end = |i: usize| start(i) + a.sizes()[i].as_usize();
    let min = (0..a.len()).filter(|i| vis(*i)).map(start).min().unwrap_or(0);
    let max = (0..a.len()).filter(|i| vis(*i)).map(end).max().unwrap_or(0);
    if (0..a.len()).any(|i| a.is_valid(i) && !vis(i) && start(i) < min) {
        *seen.entry("ListView empty valid row with offset below min").or_default() += 1;
    }
    if (0..a.len()).any(|i| a.is_valid(i) && !vis(i) && start(i) > max) {
        *seen.entry("ListView empty valid row with offset above max").or_default() += 1;
    }
    let ro: Vec<O> = (0..a.len()).map(|i| O::usize_as(if vis(i) { start(i) - min } else { 0 })).collect();
    let rs: Vec<O> = (0..a.len()).map(|i| if vis(i) { a.sizes()[i] } else { O::usize_as(0) }).collect();
    let b = GenericListViewArray::<O>::new(field(a.values()), ro.into(), rs.into(), a.values().slice(min, max - min), a.nulls().cloned());
    let limit = [None, Some(r.below(a.len() + 3))][r.below(2)];
    check(&a, &b, limit, "view");
    *seen.entry("ListView/LargeListView arrays").or_default() += 1;
}

fn main() {
    let cases: u64 = std::env::args().nth(1).map_or(20_000, |s| s.parse().unwrap());
    let mut seen = BTreeMap::new();
    for seed in 0..cases {
        let r = &mut Rng(seed);
        let ty = (seed % 6) as usize;
        match (seed / 6) % 4 {
            0 => list::<i32>(r, ty, &mut seen),
            1 => list::<i64>(r, ty, &mut seen),
            2 => view::<i32>(r, ty, &mut seen),
            _ => view::<i64>(r, ty, &mut seen),
        }
    }
    println!("{cases} arrays x 4 option sets: identical index vectors, correct order");
    for (k, v) in seen {
        println!("  {k}: {v}");
    }
    // Direct look at rank: a sub-range changes the numbers, not their order.
    let v = Int64Array::from(vec![Some(9), Some(5), None, Some(5), Some(1)]);
    let whole = arrow_ord::rank::rank(&v, None).unwrap();
    let part = arrow_ord::rank::rank(&v.slice(1, 3), None).unwrap();
    println!("rank whole = {whole:?}; whole[1..4] = {:?}; rank of slice(1,3) = {part:?}", &whole[1..4]);
}
