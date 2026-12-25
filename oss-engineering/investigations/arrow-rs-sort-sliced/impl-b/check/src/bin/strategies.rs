//! Compares ways to limit the ranked child, applied to the input before an
//! UNMODIFIED `sort_to_indices`:
//!   whole  - the array as is
//!   span   - child sliced to [min start, max end) of the rows (zero copy)
//!   minify - arrow_select::minify::minify
//!   gather - child = take(child, elements of valid rows), copied row by row
//!   mask   - span, then nullif(child, not referenced by a valid row), as `rank` skips nulls
//! Run it against the benchmark commit.
use std::sync::Arc;

use arrow_array::cast::AsArray;
use arrow_array::*;
use arrow_buffer::{BooleanBufferBuilder, NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_ord::sort::sort_to_indices;
use arrow_schema::{DataType, Field};
use arrow_select::minify::minify;
use arrow_select::nullif::nullif;
use arrow_select::take::take;
use sort_sliced_check::*;

#[global_allocator]
static A: Counting = Counting;

fn child(ty: &str, n: usize, r: &mut Rng) -> ArrayRef {
    match ty {
        "i64" => Arc::new(Int64Array::from_iter_values((0..n).map(|_| r.next() as i64))),
        "utf8" => Arc::new(StringArray::from_iter_values((0..n).map(|_| format!("{:016x}", r.next())))),
        // 1 KiB strings that differ in the first bytes
        "utf8 1KiB" => Arc::new(LargeStringArray::from_iter_values((0..n).map(|_| format!("{:016x}{}", r.next(), "x".repeat(1008))))),
        "view" => Arc::new(StringViewArray::from_iter_values((0..n).map(|_| format!("{:016x}", r.next())))),
        _ => unreachable!(),
    }
}

/// `(valid, start, size)` per row
fn rows(a: &dyn Array) -> (Vec<(bool, usize, usize)>, ArrayRef) {
    match a.data_type() {
        DataType::List(_) => {
            let l = a.as_list::<i32>();
            let o = l.value_offsets();
            let v = (0..l.len()).map(|i| (l.is_valid(i), o[i] as usize, (o[i + 1] - o[i]) as usize)).collect();
            (v, l.values().clone())
        }
        _ => {
            let l = a.as_list_view::<i32>();
            let v = (0..l.len()).map(|i| (l.is_valid(i), l.offsets()[i] as usize, l.sizes()[i] as usize)).collect();
            (v, l.values().clone())
        }
    }
}

fn view(rows: impl Iterator<Item = (usize, usize)>, c: ArrayRef, nulls: Option<NullBuffer>) -> ArrayRef {
    let (o, s): (Vec<i32>, Vec<i32>) = rows.map(|(o, s)| (o as i32, s as i32)).unzip();
    let f = Arc::new(Field::new("item", c.data_type().clone(), true));
    Arc::new(ListViewArray::new(f, o.into(), s.into(), c, nulls))
}

/// Null rows count towards the span when `hidden` is set, as with List offsets.
fn span(a: &dyn Array, hidden: bool) -> ArrayRef {
    let (r, c) = rows(a);
    let used = |x: &&(bool, usize, usize)| (x.0 || hidden) && x.2 > 0;
    let lo = r.iter().filter(used).map(|x| x.1).min().unwrap_or(0);
    let hi = r.iter().filter(used).map(|x| x.1 + x.2).max().unwrap_or(0);
    let it = r.iter().map(|x| if used(&x) { (x.1 - lo, x.2) } else { (0, 0) });
    view(it, c.slice(lo, hi - lo), a.nulls().cloned())
}

fn gather(a: &dyn Array) -> ArrayRef {
    let (r, c) = rows(a);
    let total = r.iter().filter(|x| x.0).map(|x| x.2).sum();
    let mut idx = Vec::<u32>::with_capacity(total);
    let mut out = Vec::with_capacity(r.len());
    for (valid, start, size) in r {
        let size = if valid { size } else { 0 };
        out.push((idx.len(), size));
        idx.extend(start as u32..(start + size) as u32);
    }
    let c = take(&c, &UInt32Array::from(idx), None).unwrap();
    view(out.into_iter(), c, a.nulls().cloned())
}

fn mask(a: &dyn Array) -> ArrayRef {
    let a = span(a, false);
    let (r, c) = rows(&a);
    let mut unused = BooleanBufferBuilder::new(c.len());
    unused.append_n(c.len(), true);
    for (_, start, size) in r.iter().filter(|x| x.0) {
        for i in *start..start + size {
            unused.set_bit(i, false);
        }
    }
    let c = nullif(&c, &BooleanArray::new(unused.finish(), None)).unwrap();
    view(r.into_iter().map(|x| (x.1, x.2)), c, a.nulls().cloned())
}

/// Child elements `rank` sorts
fn child_len(a: &dyn Array) -> usize {
    let c = rows(a).1;
    c.len() - c.null_count()
}

fn report(name: &str, a: &dyn Array, reps: usize) {
    let hidden = matches!(a.data_type(), DataType::List(_));
    let sort = |a: &dyn Array| sort_to_indices(a, None, None).unwrap();
    let whole = sort(a);
    let run = |label: &str, f: &dyn Fn() -> ArrayRef| {
        assert_eq!(whole, sort(&f()), "{name} {label}");
        let b = bytes(|| sort(&f()));
        let t = best(reps, || sort(&f()));
        format!(" {} / {} / {t:.0} |", child_len(&f()), b / 1024)
    };
    let id = a.slice(0, a.len());
    let mut line = format!("| {name} | {} |", a.len());
    line += &run("whole", &|| id.clone());
    line += &run("span", &|| span(a, hidden));
    line += &run("minify", &|| minify(a).unwrap());
    line += &run("gather", &|| gather(a));
    line += &run("mask", &|| mask(a));
    println!("{line}");
}

fn main() {
    println!("cells: child elements ranked / KiB allocated / best time in us (indicative)\n");
    println!("| input | rows | whole child | span | minify | gather | mask |\n|---|--:|--:|--:|--:|--:|--:|");
        let r = &mut Rng(42);
    for (ty, n) in [("i64", 1 << 18), ("utf8", 1 << 18), ("view", 1 << 18), ("utf8 1KiB", 1 << 16)] {
        #[allow(non_snake_case)]
        let N: usize = n;
        let lens: Vec<usize> = (0..N).map(|_| r.below(8)).collect();
        let off = OffsetBuffer::<i32>::from_lengths(lens.iter().copied());
        let c = child(ty, lens.iter().sum(), r);
        let f = Arc::new(Field::new("item", c.data_type().clone(), true));
        let sizes: ScalarBuffer<i32> = lens.iter().map(|x| *x as i32).collect();
        let list = ListArray::new(f.clone(), off.clone(), c.clone(), None);
        let lv = ListViewArray::new(f.clone(), off.inner().slice(0, N), sizes, c.clone(), None);

        for n in [1 << 14, 1 << 12] {
            let reps = 20;
            // Unsliced: a fresh array that owns exactly its rows
            let own = take(&list, &UInt32Array::from_iter_values(0..n as u32), None).unwrap();
            report(&format!("List<{ty}> unsliced"), &own, reps);
            report(&format!("List<{ty}> contiguous slice"), &list.slice(N / 2, n), reps);
            report(&format!("ListView<{ty}> contiguous slice"), &lv.slice(N / 2, n), reps);
        }
        // take / filter of a ListView: rows scattered over the whole child
        for (sel, reps) in [(1, 3), (2, 3), (4, 3), (16, 5), (64, 5), (256, 5)] {
            let idx = UInt32Array::from_iter_values((0..N / sel).map(|_| r.below(N) as u32));
            report(&format!("ListView<{ty}> take 1/{sel}"), &take(&lv, &idx, None).unwrap(), reps);
        }
        // fan-out, as from a join: few distinct rows, each repeated
        let idx = UInt32Array::from_iter_values((0..N / 16).map(|_| (r.below(64) * (N / 64)) as u32));
        report(&format!("ListView<{ty}> take 1/16, 64 distinct rows"), &take(&lv, &idx, None).unwrap(), 5);
        for pct in [10usize, 50, 90, 99] {
            // null rows keep ranges as long as the valid rows have
            let nb = NullBuffer::from((0..N).map(|_| r.below(100) >= pct).collect::<Vec<_>>());
            let a = ListArray::new(f.clone(), off.clone(), c.clone(), Some(nb));
            report(&format!("List<{ty}> slice, {pct}% null rows hiding values"), &a.slice(N / 2, 1 << 14), 10);
        }
    }
}
