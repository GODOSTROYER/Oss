//! Differential check of `sort_to_indices` on list arrays against an oracle that
//! never reads Arrow buffers: the rows are generated as Rust values first, the
//! arrays are built from them, and the oracle sorts the Rust values.
//!
//! Usage: oracle [cases] [first seed]
use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::fmt::Debug;
use std::sync::Arc;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer};
use arrow_ord::sort::{SortOptions, sort_to_indices};
use arrow_schema::Field;
use sort_sliced_check::Rng;

type Row<T> = Option<Vec<Option<T>>>;
type Seen = BTreeMap<&'static str, usize>;

/// The documented order: element-wise, a prefix sorts first, `descending` reverses
/// values and lengths, and `nulls_first` alone places nulls, at both levels.
fn cmp_opt<T>(a: &Option<T>, b: &Option<T>, o: SortOptions, f: impl Fn(&T, &T) -> Ordering) -> Ordering {
    match (a, b) {
        (None, None) => Ordering::Equal,
        (None, _) => if o.nulls_first { Ordering::Less } else { Ordering::Greater },
        (_, None) => if o.nulls_first { Ordering::Greater } else { Ordering::Less },
        (Some(a), Some(b)) => if o.descending { f(b, a) } else { f(a, b) },
    }
}

fn cmp_row<T>(a: &Row<T>, b: &Row<T>, o: SortOptions, f: &impl Fn(&T, &T) -> Ordering) -> Ordering {
    match (a, b) {
        (Some(a), Some(b)) => {
            for (x, y) in a.iter().zip(b) {
                let c = cmp_opt(x, y, o, f);
                if c != Ordering::Equal {
                    return c;
                }
            }
            let c = a.len().cmp(&b.len());
            if o.descending { c.reverse() } else { c }
        }
        _ => cmp_opt(a, b, o, |_, _| unreachable!()),
    }
}

fn check<T: Clone + Debug>(array: &dyn Array, rows: &[Row<T>], limit: Option<usize>, f: &impl Fn(&T, &T) -> Ordering, seed: u64) {
    assert_eq!(array.len(), rows.len());
    for (descending, nulls_first) in [(false, false), (false, true), (true, false), (true, true)] {
        let o = SortOptions { descending, nulls_first };
        let ctx = || format!("seed {seed} {} {o:?} limit {limit:?}", array.data_type());
        let got = sort_to_indices(array, Some(o), limit).unwrap();
        let mut want: Vec<&Row<T>> = rows.iter().collect();
        want.sort_by(|a, b| cmp_row(a, b, o, f));
        want.truncate(limit.unwrap_or(rows.len()));

        assert_eq!(got.len(), want.len(), "length: {}", ctx());
        assert_eq!(got.null_count(), 0);
        let mut used = vec![false; rows.len()];
        for (g, w) in got.values().iter().zip(want) {
            assert!(!std::mem::replace(&mut used[*g as usize], true), "index twice: {}", ctx());
            let g = &rows[*g as usize];
            assert!(cmp_row(g, w, o, f) == Ordering::Equal, "got {g:?} want {w:?}: {}", ctx());
        }
    }
}

struct Input<T> {
    child: Vec<Option<T>>,
    /// `(valid, start, len)` for each parent row
    rows: Vec<(bool, usize, usize)>,
}

impl<T: Clone> Input<T> {
    fn rows(&self, at: usize, n: usize) -> Vec<Row<T>> {
        let rows = self.rows[at..at + n].iter();
        rows.map(|(v, s, l)| v.then(|| self.child[*s..s + l].to_vec())).collect()
    }
}

fn pick(r: &mut Rng, of: &[usize]) -> usize {
    of[r.below(of.len())]
}

fn input<T>(r: &mut Rng, view: bool, mut value: impl FnMut(&mut Rng) -> T) -> Input<T> {
    let n = 1 + pick(r, &[3, 40, 40, 400]);
    let n = 1 + r.below(n);
    let max_len = 1 + pick(r, &[1, 4, 12]);
    let row_nulls = pick(r, &[0, 25, 90, 100]);
    let value_nulls = pick(r, &[0, 20, 100]);
    // Null rows can hide ranges much longer than those of valid rows
    let hidden = pick(r, &[1, max_len, 60]);
    let valid: Vec<bool> = (0..n).map(|_| r.below(100) >= row_nulls).collect();
    let mut rows = vec![];
    let len;
    if view {
        len = pick(r, &[1, 10, 100, 3000]);
        // Rows from a window, so that a span smaller than the child is common
        let lo = r.below(len);
        let hi = lo + 1 + r.below(len - lo);
        for v in valid {
            let max = if v { max_len } else { hidden };
            // Empty rows and null rows point anywhere
            let l = r.below(max + 1);
            let s = if l == 0 || !v { r.below(len + 1) } else { lo + r.below(hi - lo) };
            let l = l.min(if v { hi.saturating_sub(s) } else { len - s });
            rows.push((v, s, l));
        }
    } else {
        let mut at = r.below(6);
        for v in valid {
            let l = r.below(if v { max_len } else { hidden } + 1);
            rows.push((v, at, l));
            at += l;
        }
        len = at + r.below(6);
    }
    let child = (0..len).map(|_| (r.below(100) >= value_nulls).then(|| value(r))).collect();
    Input { child, rows }
}

fn note(seen: &mut Seen, view: bool, rows: &[(bool, usize, usize)], child: usize, limit: Option<usize>) {
    let mut add = |k, b: bool| *seen.entry(k).or_default() += b as usize;
    let used = rows.iter().filter(|r| r.0 && r.2 > 0);
    let lo = used.clone().map(|r| r.1).min().unwrap_or(0);
    let hi = used.clone().map(|r| r.1 + r.2).max().unwrap_or(0);
    let sum: usize = used.map(|r| r.2).sum();
    add(if view { "ListView or LargeListView" } else { "List or LargeList" }, true);
    add("span smaller than the child", hi - lo < child);
    add("less than half of the span used", sum < (hi - lo) / 2);
    add("null row hiding elements", rows.iter().any(|r| !r.0 && r.2 > 0));
    add("valid empty row with offset outside the span", rows.iter().any(|r| r.0 && r.2 == 0 && (r.1 < lo || r.1 > hi)));
    add("empty slice", rows.is_empty());
    add("all rows null", !rows.is_empty() && rows.iter().all(|r| !r.0));
    add("with limit", limit.is_some());
}

fn case<T: Clone + Debug, A: Array + 'static>(
    seed: u64,
    seen: &mut Seen,
    value: impl FnMut(&mut Rng) -> T,
    build: impl Fn(Vec<Option<T>>) -> A,
    f: impl Fn(&T, &T) -> Ordering,
) {
    let r = &mut Rng(seed);
    let kind = r.below(4);
    let view = kind >= 2;
    let input = input(r, view, value);
    // Sometimes the child itself is a slice with an odd bit offset
    let pad = pick(r, &[0, 0, 3]);
    let mut padded = vec![input.child.first().cloned().flatten(); pad];
    padded.extend(input.child.iter().cloned());
    let child: ArrayRef = Arc::new(build(padded));
    let child = child.slice(pad, input.child.len());

    let n = input.rows.len();
    let nulls = Some(NullBuffer::from_iter(input.rows.iter().map(|x| x.0)));
    let field = Arc::new(Field::new_list_field(child.data_type().clone(), true));
    let mut ends: Vec<usize> = input.rows.iter().map(|x| x.1).collect();
    let starts = ends.clone();
    ends.push(input.rows[n - 1].1 + input.rows[n - 1].2);
    let i32s = |v: &[usize]| v.iter().map(|x| *x as i32).collect::<Vec<_>>();
    let i64s = |v: &[usize]| v.iter().map(|x| *x as i64).collect::<Vec<_>>();
    let sizes: Vec<usize> = input.rows.iter().map(|x| x.2).collect();
    let array: ArrayRef = match kind {
        0 => Arc::new(ListArray::new(field, OffsetBuffer::new(i32s(&ends).into()), child, nulls)),
        1 => Arc::new(LargeListArray::new(field, OffsetBuffer::new(i64s(&ends).into()), child, nulls)),
        2 => Arc::new(ListViewArray::new(field, i32s(&starts).into(), i32s(&sizes).into(), child, nulls)),
        _ => Arc::new(LargeListViewArray::new(field, i64s(&starts).into(), i64s(&sizes).into(), child, nulls)),
    };
    let at = r.below(n);
    let len = r.below(n - at + 1);
    let limit = [None, Some(r.below(len + 3))][r.below(2)];
    note(seen, view, &input.rows[at..at + len], input.child.len(), limit);
    check(array.slice(at, len).as_ref(), &input.rows(at, len), limit, &f, seed);
    // The same rows as the whole parent
    check(array.as_ref(), &input.rows(0, n), None, &f, seed);
}

fn main() {
    let arg = |i, d| std::env::args().nth(i).map_or(d, |s: String| s.parse::<u64>().unwrap());
    let (cases, first) = (arg(1, 20_000), arg(2, 0));
    let mut seen = Seen::new();
    let floats = [f64::NAN, -f64::NAN, 0.0, -0.0, 1.5, f64::INFINITY, f64::NEG_INFINITY];
    let text = |prefix: &'static str| move |r: &mut Rng| format!("{prefix}{}", r.below(30));
    for seed in first..first + cases {
        let s = &mut seen;
        match seed % 8 {
            0 => case(seed, s, |r| r.below(4) as i64, Int64Array::from, Ord::cmp),
            1 => case(seed, s, |r| r.next() as i32, Int32Array::from, Ord::cmp),
            2 => case(seed, s, |r| floats[r.below(7)], Float64Array::from, f64::total_cmp),
            3 => case(seed, s, |r| r.below(2) == 0, BooleanArray::from, Ord::cmp),
            4 => case(seed, s, text("a-common-prefix-"), StringArray::from, Ord::cmp),
            5 => case(seed, s, text("a-common-prefix-"), |v| v.into_iter().collect::<StringViewArray>(), Ord::cmp),
            6 => case(seed, s, text(""), |v| v.into_iter().collect::<StringViewArray>(), Ord::cmp),
            _ => case(seed, s, text(""), LargeStringArray::from, Ord::cmp),
        }
    }
    println!("{cases} cases from seed {first}: slice and parent, 4 option sets each, 0 failures");
    for (k, v) in seen {
        println!("  {k}: {v}");
    }
}
