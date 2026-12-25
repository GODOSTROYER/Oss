//! Differential check of `sort_to_indices` on sliced list arrays.
//!
//! Each case builds a parent list array from plain Rust values, slices it, and compares the
//! kernel with an oracle that sorts those Rust values. The oracle never reads the Arrow array.
//! Usage: differential [cases] [seed]
use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::Arc;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_ord::sort::{SortOptions, sort_to_indices};
use arrow_schema::Field;

/// splitmix64
struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    /// 0..n
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
    fn pct(&mut self, p: usize) -> bool {
        self.below(100) < p
    }
}

#[derive(Clone, Debug)]
enum V {
    I(i64),
    F(f64),
    B(bool),
    S(String),
}
impl V {
    fn cmp(&self, o: &V) -> Ordering {
        match (self, o) {
            (V::I(a), V::I(b)) => a.cmp(b),
            (V::F(a), V::F(b)) => a.total_cmp(b),
            (V::B(a), V::B(b)) => a.cmp(b),
            (V::S(a), V::S(b)) => a.as_bytes().cmp(b.as_bytes()),
            _ => unreachable!(),
        }
    }
}

type Row = Option<Vec<Option<V>>>;

/// The documented order: lists compare element by element, then by length. `descending` reverses
/// values and lengths. Nulls, of rows and of elements, go where `nulls_first` says in both cases.
fn oracle_cmp(a: &Row, b: &Row, o: SortOptions) -> Ordering {
    let null = if o.nulls_first {
        Ordering::Less
    } else {
        Ordering::Greater
    };
    let dir = |c: Ordering| if o.descending { c.reverse() } else { c };
    let (a, b) = match (a, b) {
        (None, None) => return Ordering::Equal,
        (None, _) => return null,
        (_, None) => return null.reverse(),
        (Some(a), Some(b)) => (a, b),
    };
    for (x, y) in a.iter().zip(b) {
        let c = match (x, y) {
            (None, None) => Ordering::Equal,
            (None, _) => null,
            (_, None) => null.reverse(),
            (Some(x), Some(y)) => dir(x.cmp(y)),
        };
        if c != Ordering::Equal {
            return c;
        }
    }
    dir(a.len().cmp(&b.len()))
}

const CHILDREN: [&str; 6] = [
    "Int64",
    "Int64 few values",
    "Float64",
    "Boolean",
    "Utf8",
    "Utf8View",
];

fn child(r: &mut Rng, kind: usize, len: usize, null_pct: usize) -> (Vec<Option<V>>, ArrayRef) {
    let v: Vec<Option<V>> = (0..len)
        .map(|_| {
            (!r.pct(null_pct)).then(|| match kind {
                0 => V::I(r.next() as i64),
                1 => V::I(r.below(4) as i64),
                2 => V::F([0.0, -0.0, f64::NAN, -f64::NAN, 1.5, -1.5, f64::INFINITY][r.below(7)]),
                3 => V::B(r.pct(50)),
                _ => {
                    let prefix = ["", "a", "ab", "a prefix over twelve bytes "][r.below(4)];
                    V::S(format!("{prefix}{}", r.below(5)))
                }
            })
        })
        .collect();
    // Half the time the child is itself a slice, so its own offset is not zero
    let pad = if r.pct(50) { r.below(5) } else { 0 };
    let padded = std::iter::repeat_n(&None, pad).chain(&v);
    macro_rules! build {
        ($t:ty, $p:path) => {
            Arc::new(<$t>::from_iter(padded.map(|x| match x {
                Some($p(x)) => Some(x.clone()),
                _ => None,
            })))
        };
    }
    let a: ArrayRef = match kind {
        0 | 1 => build!(Int64Array, V::I),
        2 => build!(Float64Array, V::F),
        3 => build!(BooleanArray, V::B),
        4 => build!(StringArray, V::S),
        _ => build!(StringViewArray, V::S),
    };
    (v, a.slice(pad, len))
}

type Stats = BTreeMap<&'static str, usize>;

fn offsets<O: OffsetSizeTrait>(v: &[usize]) -> ScalarBuffer<O> {
    v.iter().map(|&x| O::usize_as(x)).collect()
}

/// Returns the visible rows as Rust values and the sliced Arrow array.
fn case(r: &mut Rng, stats: &mut Stats) -> (String, Vec<Row>, ArrayRef) {
    let max_rows = if r.pct(20) { 200 } else { 30 };
    let n = r.below(max_rows);
    let max = [1, 3, 8][r.below(3)];
    let empty_pct = [0, 20, 60, 100][[0, 1, 1, 1, 2, 2, 3][r.below(7)]];
    let mut sizes: Vec<usize> = (0..n)
        .map(|_| {
            if r.pct(empty_pct) {
                0
            } else {
                1 + r.below(max)
            }
        })
        .collect();
    let (head, tail) = (r.below(6), r.below(6));
    let mut starts = vec![];
    let mut at = head;
    for s in &sizes {
        starts.push(at);
        at += s;
    }
    let child_len = at + tail;

    let kind = r.below(CHILDREN.len());
    let null_pct = [0, 10, 50, 100][[0, 1, 1, 2, 2, 3][r.below(6)]];
    let (values, array) = child(r, kind, child_len, null_pct);

    let row_null_pct = [0, 20, 100][[0, 1, 1, 1, 2][r.below(5)]];
    let valid: Vec<bool> = (0..n).map(|_| !r.pct(row_null_pct)).collect();
    let nulls = (row_null_pct > 0).then(|| NullBuffer::from(valid.clone()));
    let field = Arc::new(Field::new_list_field(array.data_type().clone(), true));

    let ty = r.below(4);
    let mut layout = "monotonic";
    if ty >= 2 {
        match r.below(4) {
            0 => {}
            1 => {
                layout = "random";
                for (o, s) in starts.iter_mut().zip(&mut sizes) {
                    *o = r.below(child_len + 1);
                    *s = (*s).min(child_len - *o);
                }
            }
            2 => {
                layout = "shuffled";
                for i in (1..n).rev() {
                    let j = r.below(i + 1);
                    starts.swap(i, j);
                    sizes.swap(i, j);
                }
            }
            _ => {
                layout = "jitter";
                for (o, s) in starts.iter_mut().zip(&mut sizes) {
                    *o = (*o + r.below(4)).saturating_sub(r.below(4)).min(child_len);
                    *s = (*s).min(child_len - *o);
                }
            }
        }
        // Empty and null rows may point anywhere
        if r.pct(60) {
            for i in 0..n {
                if sizes[i] == 0 || !valid[i] {
                    starts[i] = r.below(child_len + 1);
                    sizes[i] = sizes[i].min(child_len - starts[i]);
                }
            }
        }
    }
    let ends: Vec<usize> = std::iter::once(head)
        .chain((0..n).map(|i| starts[i] + sizes[i]))
        .collect();
    let list = |i: usize| OffsetBuffer::new(offsets::<i32>(&ends[..i]));
    let (name, parent): (_, ArrayRef) = match ty {
        0 => (
            "List",
            Arc::new(ListArray::new(field, list(n + 1), array, nulls)),
        ),
        1 => (
            "LargeList",
            Arc::new(LargeListArray::new(
                field,
                OffsetBuffer::new(offsets(&ends)),
                array,
                nulls,
            )),
        ),
        2 => (
            "ListView",
            Arc::new(ListViewArray::new(
                field,
                offsets(&starts),
                offsets(&sizes),
                array,
                nulls,
            )),
        ),
        _ => (
            "LargeListView",
            Arc::new(LargeListViewArray::new(
                field,
                offsets(&starts),
                offsets(&sizes),
                array,
                nulls,
            )),
        ),
    };

    let mut off = r.below(n + 1);
    let mut len = r.below(n - off + 1);
    let mut sliced = parent.slice(off, len);
    if r.pct(20) {
        let o = r.below(len + 1);
        len = r.below(len - o + 1);
        sliced = sliced.slice(o, len);
        off += o;
    }

    let vis = off..off + len;
    let rows: Vec<Row> = vis
        .clone()
        .map(|i| valid[i].then(|| values[starts[i]..starts[i] + sizes[i]].to_vec()))
        .collect();

    let mut hit = |k, b: bool| *stats.entry(k).or_default() += b as usize;
    hit(name, true);
    hit(CHILDREN[kind], true);
    let used = || vis.clone().filter(|&i| valid[i] && sizes[i] > 0);
    let lo = used().map(|i| starts[i]).min();
    let hi = used().map(|i| starts[i] + sizes[i]).max();
    hit("zero-length slice", len == 0);
    hit("no row with elements", len > 0 && lo.is_none());
    hit("proper slice", len > 0 && len < n);
    hit("whole array", len > 0 && len == n);
    hit(
        "null row hides elements",
        vis.clone().any(|i| !valid[i] && sizes[i] > 0),
    );
    hit(
        "visible null element",
        rows.iter().flatten().flatten().any(|x| x.is_none()),
    );
    if let (Some(lo), Some(hi)) = (lo, hi) {
        hit("used range smaller than child", hi - lo < child_len);
        let empty = |f: &dyn Fn(usize) -> bool| {
            vis.clone()
                .any(|i| valid[i] && sizes[i] == 0 && f(starts[i]))
        };
        if ty >= 2 {
            hit("view: empty row before used range", empty(&|o| o < lo));
            hit("view: empty row after used range", empty(&|o| o > hi));
            hit(
                "view: out of order",
                used()
                    .zip(used().skip(1))
                    .any(|(a, b)| starts[a] > starts[b]),
            );
            let mut u: Vec<_> = used().map(|i| (starts[i], starts[i] + sizes[i])).collect();
            u.sort();
            hit("view: overlapping", u.windows(2).any(|w| w[1].0 < w[0].1));
        }
    }
    let desc = format!(
        "{name}<{}> {layout} n={n} slice={off}+{len}",
        CHILDREN[kind]
    );
    (desc, rows, sliced)
}

fn check(
    rows: &[Row],
    array: &ArrayRef,
    o: SortOptions,
    limit: Option<usize>,
) -> Result<(), String> {
    let got = catch_unwind(AssertUnwindSafe(|| sort_to_indices(array, Some(o), limit)))
        .map_err(|_| "panic".to_string())?
        .map_err(|e| e.to_string())?;
    let mut expected: Vec<&Row> = rows.iter().collect();
    expected.sort_by(|a, b| oracle_cmp(a, b, o));
    expected.truncate(limit.unwrap_or(usize::MAX));

    if got.null_count() != 0 || got.len() != expected.len() {
        return Err(format!(
            "{} indices, expected {}",
            got.len(),
            expected.len()
        ));
    }
    let mut seen = vec![false; rows.len()];
    for (i, &index) in got.values().iter().enumerate() {
        match seen.get_mut(index as usize) {
            Some(s) if !*s => *s = true,
            _ => return Err(format!("index {index} repeated or out of range")),
        }
        let row = &rows[index as usize];
        if oracle_cmp(row, expected[i], o) != Ordering::Equal {
            return Err(format!(
                "position {i}: got {row:?}, expected {:?}",
                expected[i]
            ));
        }
    }
    Ok(())
}

fn main() {
    let mut args = std::env::args().skip(1).map(|x| x.parse::<u64>().unwrap());
    let cases = args.next().unwrap_or(50_000);
    let seed = args.next().unwrap_or(1);
    std::panic::set_hook(Box::new(|_| {}));
    let mut stats = Stats::new();
    let (mut sorts, mut failed) = (0, 0);
    for c in 0..cases {
        let r = &mut Rng(seed.wrapping_mul(1 << 40).wrapping_add(c));
        let (desc, rows, array) = case(r, &mut stats);
        assert_eq!(rows.len(), array.len());
        let limit = r.below(rows.len() + 3);
        let mut error = None;
        for (descending, nulls_first) in
            [(false, false), (false, true), (true, false), (true, true)]
        {
            let o = SortOptions {
                descending,
                nulls_first,
            };
            for limit in [None, Some(limit)] {
                sorts += 1;
                if let Err(e) = check(&rows, &array, o, limit) {
                    error.get_or_insert(format!("case {c}: {desc} {o:?} limit={limit:?}: {e}"));
                }
            }
        }
        if let Some(e) = error {
            failed += 1;
            if failed <= 5 {
                println!("FAIL {e}");
            }
        }
    }
    println!("{cases} arrays, {sorts} sorts, seed {seed}: {failed} arrays failed");
    for (k, v) in stats {
        println!("  {v:>7}  {k}");
    }
    std::process::exit((failed > 0) as i32);
}
