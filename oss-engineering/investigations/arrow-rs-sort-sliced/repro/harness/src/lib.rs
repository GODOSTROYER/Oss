//! Shared helpers: a counting allocator, a tiny PRNG and array builders.
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use arrow_array::types::Int32Type;
use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_schema::{DataType, Field};

pub struct Counting;
static BYTES: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);

fn add(n: usize) {
    BYTES.fetch_add(n, Relaxed);
    CALLS.fetch_add(1, Relaxed);
    let live = LIVE.fetch_add(n, Relaxed) + n;
    PEAK.fetch_max(live, Relaxed);
}

unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        add(l.size());
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        add(l.size());
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size(), Relaxed);
        unsafe { System.dealloc(p, l) }
    }
    // A realloc is counted as one call that allocates the new size.
    unsafe fn realloc(&self, p: *mut u8, l: Layout, new: usize) -> *mut u8 {
        LIVE.fetch_sub(l.size(), Relaxed);
        add(new);
        unsafe { System.realloc(p, l, new) }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Count {
    pub bytes: usize,
    pub calls: usize,
    /// Peak live bytes above the live bytes at the start of the measurement
    pub peak: usize,
}

pub fn count<R>(f: impl FnOnce() -> R) -> (R, Count) {
    let (b, c, l) = (BYTES.load(Relaxed), CALLS.load(Relaxed), LIVE.load(Relaxed));
    PEAK.store(l, Relaxed);
    let r = f();
    let n = Count {
        bytes: BYTES.load(Relaxed) - b,
        calls: CALLS.load(Relaxed) - c,
        peak: PEAK.load(Relaxed) - l,
    };
    (r, n)
}

/// splitmix64
pub struct Rng(pub u64);
impl Rng {
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    pub fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
}

pub fn ints(r: &mut Rng, n: usize) -> ArrayRef {
    Arc::new(Int64Array::from_iter_values((0..n).map(|_| r.next() as i64)))
}

pub fn strs(r: &mut Rng, n: usize) -> ArrayRef {
    Arc::new(StringArray::from_iter_values((0..n).map(|_| format!("{:016x}", r.next()))))
}

pub fn field(c: &ArrayRef) -> Arc<Field> {
    Arc::new(Field::new("item", c.data_type().clone(), true))
}

/// List lengths 1..=7, mean 4
fn lens(r: &mut Rng, n: usize) -> Vec<usize> {
    (0..n).map(|_| 1 + r.below(7)).collect()
}

pub const KINDS: [&str; 8] = [
    "List<Int64>",
    "LargeList<Int64>",
    "List<Utf8>",
    "ListView<Int64>",
    "Dictionary<Int32,Utf8>",
    "FixedSizeList<Int64,4>",
    "Int64",
    "Utf8",
];

pub fn build(kind: &str, n: usize) -> ArrayRef {
    let r = &mut Rng(42);
    match kind {
        "List<Int64>" | "List<Utf8>" => {
            let l = lens(r, n);
            let total = l.iter().sum();
            let c = if kind.contains("Utf8") { strs(r, total) } else { ints(r, total) };
            Arc::new(ListArray::new(field(&c), OffsetBuffer::from_lengths(l), c, None))
        }
        "LargeList<Int64>" => {
            let l = lens(r, n);
            let c = ints(r, l.iter().sum());
            Arc::new(LargeListArray::new(field(&c), OffsetBuffer::from_lengths(l), c, None))
        }
        "ListView<Int64>" => {
            let l = lens(r, n);
            let c = ints(r, l.iter().sum());
            let o = OffsetBuffer::<i32>::from_lengths(l.iter().copied());
            let sizes: ScalarBuffer<i32> = l.iter().map(|x| *x as i32).collect();
            Arc::new(ListViewArray::new(field(&c), o.inner().slice(0, n), sizes, c, None))
        }
        "Dictionary<Int32,Utf8>" => {
            let values = strs(r, n / 2);
            let keys = Int32Array::from_iter_values((0..n).map(|_| r.below(n / 2) as i32));
            Arc::new(DictionaryArray::<Int32Type>::new(keys, values))
        }
        "FixedSizeList<Int64,4>" => {
            let c = ints(r, n * 4);
            Arc::new(FixedSizeListArray::new(field(&c), 4, c, None))
        }
        "Int64" => ints(r, n),
        "Utf8" => strs(r, n),
        k => panic!("{k}"),
    }
}

/// Rebuild `a` so that it owns only the rows it shows.
pub fn compact(a: &dyn Array) -> ArrayRef {
    let idx = UInt32Array::from_iter_values(0..a.len() as u32);
    match a.data_type() {
        DataType::Dictionary(_, _) => {
            use arrow_array::cast::AsArray;
            let d = a.as_dictionary::<Int32Type>();
            // Keep only referenced values, in order of first use.
            let mut map = std::collections::HashMap::new();
            let mut used = vec![];
            let keys = Int32Array::from_iter(d.keys().iter().map(|k| {
                k.map(|k| {
                    *map.entry(k).or_insert_with(|| {
                        used.push(k as u32);
                        used.len() as i32 - 1
                    })
                })
            }));
            let values = arrow_select::take::take(d.values(), &UInt32Array::from(used), None).unwrap();
            Arc::new(DictionaryArray::<Int32Type>::new(keys, values))
        }
        DataType::ListView(f) => {
            use arrow_array::cast::AsArray;
            let l = a.as_list_view::<i32>();
            let (mut take, mut off, mut size) = (vec![], vec![], vec![]);
            for i in 0..l.len() {
                off.push(take.len() as i32);
                size.push(l.sizes()[i]);
                take.extend((l.offsets()[i]..l.offsets()[i] + l.sizes()[i]).map(|x| x as u32));
            }
            let c = arrow_select::take::take(l.values(), &UInt32Array::from(take), None).unwrap();
            Arc::new(ListViewArray::new(f.clone(), off.into(), size.into(), c, l.nulls().cloned()))
        }
        _ => arrow_select::take::take(a, &idx, None).unwrap(),
    }
}

pub fn nulls(r: &mut Rng, n: usize, pct: usize) -> Option<NullBuffer> {
    (pct > 0).then(|| NullBuffer::from((0..n).map(|_| r.below(100) >= pct).collect::<Vec<_>>()))
}
