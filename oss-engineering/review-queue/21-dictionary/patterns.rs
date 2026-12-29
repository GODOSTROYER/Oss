//! Supplemental scalar LIKE probe. Each 1,024-row input has an independent
//! expected result and a decoded control. Setup and verification are untimed.

use arrow_array::{
    Array, ArrayRef, BooleanArray, Datum, DictionaryArray, Int32Array, StringViewArray,
    types::Int32Type,
};
use arrow_schema::ArrowError;
use arrow_select::take::take;
use arrow_string::like;
use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::HashSet;
use std::hint::black_box;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::time::Instant;

struct Counting;
#[global_allocator]
static ALLOCATOR: Counting = Counting;
static BYTES: AtomicUsize = AtomicUsize::new(0);

// SAFETY: Forward the original pointers and layouts to System. Count allocation
// requests and positive realloc growth without subtracting frees.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        BYTES.fetch_add(layout.size(), Relaxed);
        unsafe { System.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        BYTES.fetch_add(layout.size(), Relaxed);
        unsafe { System.alloc_zeroed(layout) }
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        BYTES.fetch_add(new_size.saturating_sub(layout.size()), Relaxed);
        unsafe { System.realloc(ptr, layout, new_size) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}

const ROWS: usize = 1_024;

#[derive(Clone, Copy, PartialEq)]
enum Keys {
    Single,
    Alternating,
    Distinct,
}

impl Keys {
    fn key(self, row: usize, d: usize) -> usize {
        match self {
            Self::Single => d - 1,
            Self::Alternating => d - 1 - row % 2,
            // An odd multiplier permutes 1,024 slots, each eight apart.
            // The largest index 8,185 fits in both dictionaries.
            Self::Distinct => (row * 7919 % ROWS) * 8 + 1,
        }
    }
}

struct Input {
    dict: DictionaryArray<Int32Type>,
    decoded: ArrayRef,
    oracle: BooleanArray,
}

impl Input {
    fn patterns(shape: Keys, d: usize, width: usize) -> Self {
        let mut values: Vec<_> = (0..d).map(|i| format!("{i:04}")).collect();
        // The first two shapes use the same dictionary, including an unused
        // miss in the single-key case. A miss fails on the 32nd segment.
        let slots = if shape == Keys::Distinct { ROWS } else { 2 };
        for i in 0..slots {
            let (slot, suffix) = if shape == Keys::Distinct {
                (i * 8 + 1, format!("{i:04}"))
            } else {
                (d - 1 - i, String::new())
            };
            let pairs = if i % 2 == 0 {
                (width - suffix.len()) / 2
            } else {
                31
            };
            let padding = width - 2 * pairs - suffix.len();
            values[slot] = "ab".repeat(pairs) + &"x".repeat(padding) + &suffix;
        }
        let values = Arc::new(StringViewArray::from_iter_values(values));
        let keys = Int32Array::from_iter_values(
            [0, 1, 2]
                .into_iter()
                .chain((0..ROWS).map(|row| shape.key(row, d) as i32))
                .chain([2, 1, 0]),
        );
        let dict = DictionaryArray::new(keys, values).slice(3, ROWS);
        dict.to_data().validate_full().unwrap();
        let decoded = take(dict.values().as_ref(), dict.keys(), None).unwrap();
        let strings = decoded.as_any().downcast_ref::<StringViewArray>().unwrap();
        assert_eq!(strings.len(), ROWS);
        assert_eq!(strings.null_count(), 0);

        // Every 'a' is followed by 'b'. Both patterns therefore require at
        // least 32 copies of "ab". Key order predicts exactly which rows.
        let mut distinct = HashSet::new();
        let expected: Vec<_> = (0..ROWS)
            .map(|row| {
                let value = strings.value(row);
                distinct.insert(value);
                assert_eq!(value.len(), width);
                let pairs = value.matches("ab").count();
                assert_eq!(value.matches('a').count(), pairs);
                let hit = shape == Keys::Single || row % 2 == 0;
                assert_eq!(pairs >= 32, hit, "row {row}");
                hit
            })
            .collect();
        assert_eq!(
            distinct.len(),
            match shape {
                Keys::Single => 1,
                Keys::Alternating => 2,
                Keys::Distinct => ROWS,
            }
        );
        Self {
            dict,
            decoded,
            oracle: BooleanArray::from(expected),
        }
    }

    fn run(
        &self,
        name: &str,
        k: usize,
        op: impl Fn(&dyn Datum) -> Result<BooleanArray, ArrowError>,
    ) {
        assert_eq!(self.dict.len() % k, 0);
        let len = self.dict.len() / k;
        let slices: Vec<_> = (0..k).map(|i| self.dict.slice(i * len, len)).collect();
        let expected = op(&self.decoded).unwrap();
        assert_eq!(expected.len(), self.dict.len());
        assert_eq!(
            expected, self.oracle,
            "{name} decoded vs independent oracle"
        );
        let mut bytes = 0;
        for (i, slice) in slices.iter().enumerate() {
            let before = BYTES.load(Relaxed);
            let result = op(slice).unwrap();
            bytes += BYTES.load(Relaxed) - before;
            assert_eq!(result, expected.slice(i * len, len), "{name} slice {i}");
        }
        let start = Instant::now();
        let mut passes = 0;
        while passes == 0 || start.elapsed().as_millis() < 64 {
            for slice in &slices {
                drop(black_box(op(black_box(slice)).unwrap()));
            }
            passes += 1;
        }
        let us = start.elapsed().as_secs_f64() * 1e6 / passes as f64;
        println!("{name}-us {us}");
        println!("{name}-bytes {bytes}");
    }
}

fn main() {
    // The first pattern takes Predicate::OrderedLiterals. One unescaped '_'
    // forces Predicate::Regex for the second on the pinned Arrow revision.
    let ordered = StringViewArray::new_scalar(format!("{}%", "%ab".repeat(32)));
    let regex = StringViewArray::new_scalar(format!("{}%a_%", "%ab".repeat(31)));
    for d in [8191, 8192] {
        for width in [256, 257] {
            for (shape, label) in [
                (Keys::Single, "single"),
                (Keys::Alternating, "alternating"),
                (Keys::Distinct, "distinct"),
            ] {
                let input = Input::patterns(shape, d, width);
                for (kind, pattern) in [("ordered", &ordered), ("regex", &regex)] {
                    let name = format!("{label}-{kind}-l{width}-d{d}");
                    input.run(&name, 1, |a| like::like(a, pattern));
                }
            }
        }
    }
}
