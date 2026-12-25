//! One large RecordBatch, sorted 8192 rows at a time, with no query engine.
//! Compares slices of the batch with freshly built arrays holding the same rows.
use arrow_array::{cast::AsArray, types::*, *};
use arrow_buffer::{NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_schema::{DataType, Field};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::{Arc, atomic::{AtomicU64, Ordering::Relaxed}};
use std::time::Instant;

struct Counting;
static BYTES: AtomicU64 = AtomicU64::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 { BYTES.fetch_add(l.size() as u64, Relaxed); unsafe { System.alloc(l) } }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) { unsafe { System.dealloc(p, l) } }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        BYTES.fetch_add(n.saturating_sub(l.size()) as u64, Relaxed); unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static A: Counting = Counting;

struct Rng(u64);
impl Rng { fn next(&mut self) -> u64 { self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17; self.0 } }

const ROWS: usize = 262_144;
const SLICE: usize = 8192;

type SortFn = fn(&dyn Array) -> UInt32Array;
fn stock(a: &dyn Array) -> UInt32Array { stock::sort::sort_to_indices(a, None, None).unwrap() }
fn toggled(a: &dyn Array) -> UInt32Array { toggle::sort::sort_to_indices(a, None, None).unwrap() }

fn run(parts: &[ArrayRef], f: SortFn) -> (u64, f64) {
    let (mut bytes, mut best) = (0, f64::MAX);
    for _ in 0..3 {
        let b = BYTES.load(Relaxed);
        let t = Instant::now();
        for p in parts { std::hint::black_box(f(p.as_ref())); }
        best = best.min(t.elapsed().as_secs_f64() * 1e3);
        bytes = BYTES.load(Relaxed) - b;
    }
    (bytes, best)
}

fn main() {
    let mut r = Rng(0x9E3779B97F4A7C15);
    let mut offsets = vec![0i32];
    for _ in 0..ROWS { offsets.push(offsets.last().unwrap() + (r.next() % 17) as i32); }
    let child: ArrayRef = Arc::new(Int64Array::from_iter_values((0..*offsets.last().unwrap()).map(|_| (r.next() % 1_000_000) as i64)));
    let nulls: NullBuffer = (0..ROWS).map(|_| r.next() % 20 != 0).collect();
    let field = Arc::new(Field::new_list_field(DataType::Int64, true));
    let list = ListArray::new(field.clone(), OffsetBuffer::new(offsets.clone().into()), child.clone(), Some(nulls));
    let sizes: ScalarBuffer<i32> = offsets.windows(2).map(|w| w[1] - w[0]).collect();
    let view = ListViewArray::new(field, offsets[..ROWS].to_vec().into(), sizes, child, None);
    let dict = |n: usize, r: &mut Rng| DictionaryArray::<Int32Type>::new(
        Int32Array::from_iter_values((0..ROWS).map(|_| (r.next() % n as u64) as i32)),
        Arc::new(StringArray::from_iter_values((0..n).map(|i| format!("value-{:08}", (i * 7919) % n)))));
    let (small, large) = (dict(100, &mut r), dict(131_072, &mut r));
    let cases: Vec<(&str, ArrayRef)> = vec![
        ("List<Int64>, avg 8", Arc::new(list)), ("ListView<Int64>, avg 8", Arc::new(view)),
        ("Dictionary, 100 values", Arc::new(small)), ("Dictionary, 131072 values", Arc::new(large))];
    println!("{ROWS} rows, sorted as {} pieces of {SLICE}; bytes requested, best-of-3 ms", ROWS / SLICE);
    println!("| type | input | implementation | bytes | ms (indicative) |\n|---|---|---|---:|---:|");
    for (name, a) in cases {
        let slices: Vec<_> = (0..ROWS).step_by(SLICE).map(|o| a.slice(o, SLICE)).collect();
        // the same rows with nothing shared: rebuilt through take, and for views and
        // dictionaries (whose take keeps the child) from the values the rows use
        let fresh: Vec<ArrayRef> = slices.iter().map(|s| rebuild(s)).collect();
        for (input, parts) in [("slices", &slices), ("fresh", &fresh)] {
            let (b, t) = run(parts, stock);
            println!("| {name} | {input} | stock crates.io 60.2.0 | {b} | {t:.1} |");
            toggle::sort::experiment::set_option_a(false);
            let (b2, t) = run(parts, toggled);
            println!("| {name} | {input} | toggle, stock path | {b2} | {t:.1} |");
            toggle::sort::experiment::set_option_a(true);
            let (b, t) = run(parts, toggled);
            println!("| {name} | {input} | toggle, Option A | {b} | {t:.1} |");
            for p in parts {
                let (x, y) = (stock(p), toggled(p));
                let take = |i| arrow_select::take::take(p, i, None).unwrap();
                assert_eq!(take(&x).to_data(), take(&y).to_data(), "{name} {input}");
            }
        }
    }
}

fn rebuild(s: &ArrayRef) -> ArrayRef {
    let idx = UInt32Array::from_iter_values(0..s.len() as u32);
    match s.data_type() {
        DataType::ListView(f) => {
            let v = s.as_list_view::<i32>();
            let (lo, hi) = (v.offsets()[0], v.offsets()[v.len() - 1] + v.sizes()[v.len() - 1]);
            Arc::new(ListViewArray::new(f.clone(), v.offsets().iter().map(|o| o - lo).collect(), v.sizes().clone(),
                v.values().slice(lo as usize, (hi - lo) as usize), None))
        }
        DataType::Dictionary(_, _) => {
            let d = s.as_dictionary::<Int32Type>();
            let v = d.values().as_string::<i32>();
            Arc::new(DictionaryArray::<Int32Type>::from_iter(d.keys().values().iter().map(|k| Some(v.value(*k as usize)))))
        }
        _ => arrow_select::take::take(s, &idx, None).unwrap(),
    }
}
