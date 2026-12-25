// cost TYPE NVALS ROWS KEYS ORDER KNULL LIMIT VARIANT MODE ; MODE = cg | alloc | time
use arrow_array::types::*;
use arrow_array::*;
use arrow_ord::sort::{review_sort_dict, sort_to_indices};
use arrow_schema::SortOptions;
use rand::{Rng, SeedableRng, rngs::StdRng, seq::SliceRandom};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::{Arc, atomic::{AtomicUsize, Ordering::Relaxed}};
struct A; static REQ: AtomicUsize = AtomicUsize::new(0); static CUR: AtomicUsize = AtomicUsize::new(0); static PEAK: AtomicUsize = AtomicUsize::new(0);
fn add(n: usize) { REQ.fetch_add(n, Relaxed); let c = CUR.fetch_add(n, Relaxed) + n; PEAK.fetch_max(c, Relaxed); }
unsafe impl GlobalAlloc for A {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 { add(l.size()); unsafe { System.alloc(l) } }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 { add(l.size()); unsafe { System.alloc_zeroed(l) } }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) { CUR.fetch_sub(l.size(), Relaxed); unsafe { System.dealloc(p, l) } }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 { add(n); CUR.fetch_sub(l.size(), Relaxed); unsafe { System.realloc(p, l, n) } }
}
#[global_allocator] static G: A = A;
#[unsafe(no_mangle)] #[inline(never)]
fn measured(a: &dyn Array, limit: Option<usize>, v: u8) -> UInt32Array {
    let o = SortOptions::default();
    if v == 9 { sort_to_indices(a, Some(o), limit).unwrap() } else { review_sort_dict(a, o, limit, v).unwrap() }
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n: usize = a[1].parse().unwrap(); let rows: usize = a[2].parse().unwrap();
    let mut r = StdRng::seed_from_u64(7);
    let mut ids: Vec<u64> = (0..n as u64).map(|x| x * 1000 + 500).collect(); // distinct
    if a[4] == "rand" { ids.shuffle(&mut r); }
    let strs = |w: usize, r: &mut StdRng| -> Vec<Vec<u8>> { ids.iter().map(|x| { let mut s = format!("{x:010}").into_bytes(); while s.len() < w { s.push(b'a' + r.random_range(0..26u8)); } s }).collect() };
    let values: ArrayRef = match a[0].as_str() {
        "i32" => Arc::new(Int32Array::from_iter_values(ids.iter().map(|x| *x as i32))),
        "i64" => Arc::new(Int64Array::from_iter_values(ids.iter().map(|x| *x as i64))),
        "bool" => Arc::new(BooleanArray::from_iter(ids.iter().map(|x| Some(x / 1000 % 2 == 0)))),
        t if t.starts_with('s') => Arc::new(StringArray::from_iter_values(strs(t[1..].parse().unwrap(), &mut r).iter().map(|b| std::str::from_utf8(b).unwrap()))),
        t => Arc::new(StringViewArray::from_iter_values(strs(t[1..].parse().unwrap(), &mut r).iter().map(|b| std::str::from_utf8(b).unwrap()))),
    };
    let kn: f64 = a[5].parse().unwrap();
    let d = match a[3].as_str() { "uni" => n, x => x.parse::<usize>().unwrap() }; // number of distinct keys, spread over the dictionary
    let keys = Int32Array::from_iter((0..rows).map(|_| { let k = (r.random_range(0..d) * (n / d)) as i32; (!r.random_bool(kn)).then_some(k) }));
    let arr = DictionaryArray::<Int32Type>::new(keys, values);
    let limit = a[6].parse().ok(); let v: u8 = a[7].parse().unwrap();
    match a[8].as_str() {
        "cg" => { std::hint::black_box(measured(&arr, limit, v)); }
        "alloc" => { REQ.store(0, Relaxed); let c = CUR.load(Relaxed); PEAK.store(c, Relaxed); std::hint::black_box(measured(&arr, limit, v)); println!("{} {}", REQ.load(Relaxed), PEAK.load(Relaxed) - c); }
        _ => { let mut t: Vec<Vec<u128>> = vec![vec![]; 3]; for _ in 0..41 { for v in 0..3u8 { let s = std::time::Instant::now(); std::hint::black_box(measured(&arr, limit, v)); t[v as usize].push(s.elapsed().as_nanos()); } } let m: Vec<f64> = t.iter_mut().map(|x| { x.sort(); x[20] as f64 / 1000.0 }).collect(); println!("{:.1} {:.1} {:.1}", m[0], m[1], m[2]); }
    }
}
