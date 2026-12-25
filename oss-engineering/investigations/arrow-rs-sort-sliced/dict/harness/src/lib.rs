//! Shared: a counting allocator and copies of the candidate algorithms.
use std::alloc::{GlobalAlloc, Layout, System};
use std::cmp::Ordering;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use arrow_array::types::*;
use arrow_array::*;
use arrow_buffer::ArrowNativeType;
use arrow_ord::ord::make_comparator;
use arrow_ord::rank::rank;
use arrow_ord::sort::{partition_validity, sort_to_indices};
use arrow_schema::SortOptions;
use arrow_select::dictionary::garbage_collect_dictionary;
use arrow_select::take::take;

pub struct Counting;
pub static BYTES: AtomicUsize = AtomicUsize::new(0);
pub static CALLS: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size(), Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size(), Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        BYTES.fetch_add(n.saturating_sub(l.size()), Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.realloc(p, l, n) }
    }
}

/// Bytes requested (growth only for realloc) and allocator calls while running `f`.
pub fn counted<R>(f: impl FnOnce() -> R) -> (R, usize, usize) {
    let (b, c) = (BYTES.load(Relaxed), CALLS.load(Relaxed));
    let r = f();
    (r, BYTES.load(Relaxed) - b, CALLS.load(Relaxed) - c)
}

fn sort_unstable_by<T>(a: &mut [T], limit: usize, mut cmp: impl FnMut(&T, &T) -> Ordering) {
    if a.len() == limit {
        a.sort_unstable_by(cmp);
    } else {
        // same as arrow_ord partial_sort
        if let Some(n) = limit.checked_sub(1) {
            let (before, _, _) = a.select_nth_unstable_by(n, &mut cmp);
            before.sort_unstable_by(cmp);
        }
    }
}

// Copy of arrow_ord::sort::sort_impl (private upstream).
#[inline(never)]
fn sort_impl<T: Copy>(
    options: SortOptions,
    valids: &mut [(u32, T)],
    nulls: &[u32],
    limit: Option<usize>,
    mut cmp: impl FnMut(T, T) -> Ordering,
) -> Vec<u32> {
    let v_limit = match (limit, options.nulls_first) {
        (Some(l), true) => l.saturating_sub(nulls.len()).min(valids.len()),
        _ => valids.len(),
    };
    match options.descending {
        false => sort_unstable_by(valids, v_limit, |a, b| cmp(a.1, b.1)),
        true => sort_unstable_by(valids, v_limit, |a, b| cmp(a.1, b.1).reverse()),
    }
    let len = valids.len() + nulls.len();
    let limit = limit.unwrap_or(len).min(len);
    let mut out = Vec::with_capacity(len);
    match options.nulls_first {
        true => {
            out.extend_from_slice(&nulls[..nulls.len().min(limit)]);
            let remaining = limit - out.len();
            out.extend(valids.iter().map(|x| x.0).take(remaining));
        }
        false => {
            out.extend(valids.iter().map(|x| x.0).take(limit));
            let remaining = limit - out.len();
            out.extend_from_slice(&nulls[..remaining])
        }
    }
    out
}

fn child_options(o: SortOptions) -> SortOptions {
    SortOptions { descending: false, nulls_first: o.nulls_first != o.descending }
}

pub type D = DictionaryArray<Int32Type>;

/// Upstream today: rank every dictionary value.
pub fn rank_all<K: ArrowDictionaryKeyType>(
    d: &DictionaryArray<K>,
    o: SortOptions,
    limit: Option<usize>,
) -> UInt32Array {
    let (v, n) = partition_validity(d);
    let keys = d.keys();
    let rank = rank(d.values().as_ref(), Some(child_options(o))).unwrap();
    let mut valids: Vec<(u32, u32)> =
        v.into_iter().map(|i| (i, rank[keys.value(i as usize).as_usize()])).collect();
    sort_impl(o, &mut valids, &n, limit, |a, b| a.cmp(&b)).into()
}

/// (1) sort the keys with a comparator over the values.
pub fn compare(d: &D, o: SortOptions, limit: Option<usize>) -> UInt32Array {
    let (v, n) = partition_validity(d);
    let keys = d.keys();
    let cmp = make_comparator(d.values(), d.values(), child_options(o)).unwrap();
    let mut valids: Vec<(u32, u32)> =
        v.into_iter().map(|i| (i, keys.value(i as usize) as u32)).collect();
    sort_impl(o, &mut valids, &n, limit, |a, b| cmp(a as usize, b as usize)).into()
}

/// (2) drop unreferenced values, then rank.
pub fn gc_rank(d: &D, o: SortOptions, limit: Option<usize>) -> UInt32Array {
    rank_all(&garbage_collect_dictionary(d).unwrap(), o, limit)
}

/// (3) take one value per row and sort the flat array.
pub fn take_sort(d: &D, o: SortOptions, limit: Option<usize>) -> UInt32Array {
    let flat = take(d.values().as_ref(), d.keys(), None).unwrap();
    sort_to_indices(&flat, Some(o), limit).unwrap()
}

/// (3c) like (3), but take Utf8/Binary as views so that no string bytes are copied.
pub fn take_views(d: &D, o: SortOptions, limit: Option<usize>) -> UInt32Array {
    use arrow_array::cast::AsArray;
    use arrow_schema::DataType;
    let v = d.values();
    let v: ArrayRef = match v.data_type() {
        DataType::Utf8 => std::sync::Arc::new(StringViewArray::from(v.as_string::<i32>())),
        _ => v.clone(),
    };
    let flat = take(v.as_ref(), d.keys(), None).unwrap();
    sort_to_indices(&flat, Some(o), limit).unwrap()
}

/// (3b) take one value per valid row, rank those (what arrow-row does), sort by rank.
pub fn take_rank(d: &D, o: SortOptions, limit: Option<usize>) -> UInt32Array {
    let (v, n) = partition_validity(d);
    let keys = d.keys();
    let idx: UInt32Array =
        v.iter().map(|&i| keys.value(i as usize) as u32).collect::<Vec<_>>().into();
    let flat = take(d.values().as_ref(), &idx, None).unwrap();
    let rank = rank(flat.as_ref(), Some(child_options(o))).unwrap();
    let mut valids: Vec<(u32, u32)> = v.into_iter().zip(rank).collect();
    sort_impl(o, &mut valids, &n, limit, |a, b| a.cmp(&b)).into()
}

/// (1b) sort the values themselves, typed, without copying string bytes. Null values are
/// appended to the null rows. Only the types used in the sweep are wired up.
pub fn typed(d: &D, o: SortOptions, limit: Option<usize>) -> UInt32Array {
    use arrow_array::cast::AsArray;
    use arrow_schema::DataType;
    let (v, mut n) = partition_validity(d);
    let keys = d.keys().values();
    let values = d.values();
    if let Some(nulls) = values.nulls() {
        assert_eq!(nulls.null_count(), 0, "sweep has no null values");
    }
    n.shrink_to_fit();
    macro_rules! go {
        ($a:expr, $t:ty, $cmp:expr) => {{
            let a = $a;
            let mut valids: Vec<(u32, $t)> =
                v.into_iter().map(|i| (i, a.value(keys[i as usize] as usize).into())).collect();
            sort_impl(o, &mut valids, &n, limit, $cmp).into()
        }};
    }
    match values.data_type() {
        DataType::Int64 => go!(values.as_primitive::<Int64Type>(), i64, |a, b| a.cmp(&b)),
        DataType::Int32 => go!(values.as_primitive::<Int32Type>(), i32, |a, b| a.cmp(&b)),
        DataType::Boolean => go!(values.as_boolean(), bool, |a, b| a.cmp(&b)),
        DataType::Utf8 => go!(values.as_string::<i32>(), &str, |a, b| a.cmp(b)),
        DataType::Utf8View => go!(values.as_string_view(), &str, |a, b| a.cmp(b)),
        t => panic!("{t}"),
    }
}

pub type Algo = fn(&D, SortOptions, Option<usize>) -> UInt32Array;
pub const ALGOS: [(&str, Algo); 7] = [
    ("rank_all", rank_all::<Int32Type>),
    ("1:compare", compare),
    ("1b:typed", typed),
    ("2:gc_rank", gc_rank),
    ("3:take_sort", take_sort),
    ("3c:take_views", take_views),
    ("3b:take_rank", take_rank),
];
