//! Requested bytes for one verified scalar predicate on 1,024 unique keys.
//! Inputs, the expected array, validation and printing are outside the sample.
use arrow_array::{
    Array, ArrayRef, BooleanArray, Datum, DictionaryArray, Int32Array, StringArray,
    StringViewArray, types::Int32Type,
};
use arrow_schema::ArrowError;
use arrow_string::like;
use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::HashSet;
use std::hint::black_box;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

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

const ROWS: usize = 1024;
const SAMPLES: usize = 3;
type Kernel = fn(&dyn Datum, &dyn Datum) -> Result<BooleanArray, ArrowError>;

fn input(d: usize, width: usize, view: bool) -> DictionaryArray<Int32Type> {
    // The same 1,024 slots and visible values occur at all three sizes.
    // An unused "x" makes the equality predicate true on one cold entry.
    let source = (0..d).map(|i| {
        if i == 0 {
            return "x".to_owned();
        }
        let slot = i / 32;
        if i % 32 != 1 || slot >= ROWS {
            return format!("{i}");
        }
        let first = if slot % 2 == 0 { "x" } else { "y" };
        let pairs = if slot & 2 == 0 { 64 } else { 31 };
        let pad = width - 1 - pairs * 2 - 4;
        format!("{first}{}{}{slot:04}", "ab".repeat(pairs), "z".repeat(pad))
    });
    let values: ArrayRef = if view {
        Arc::new(StringViewArray::from_iter_values(source))
    } else {
        Arc::new(StringArray::from_iter_values(source))
    };
    // An odd multiplier permutes the slots. Slice away a non-aligned prefix.
    let keys = Int32Array::from_iter_values(
        [0, 1, 2]
            .into_iter()
            .chain((0..ROWS).map(|row| (1 + 32 * (row * 751 % ROWS)) as i32)),
    );
    let dict = DictionaryArray::new(keys, values).slice(3, ROWS);
    dict.to_data().validate_full().unwrap();
    dict
}

fn check(dict: &DictionaryArray<Int32Type>, width: usize, name: &str, pat: &str, f: Kernel) {
    let values = dict.values().as_any();
    let view = values.downcast_ref::<StringViewArray>();
    let plain = values.downcast_ref::<StringArray>();
    let kind = if view.is_some() { "Utf8View" } else { "Utf8" };
    let mut distinct = HashSet::new();
    let expected = BooleanArray::from(
        (0..ROWS)
            .map(|i| {
                let index = dict.keys().value(i) as usize;
                let s = match view {
                    Some(v) => v.value(index),
                    None => plain.unwrap().value(index),
                };
                assert!(s.is_ascii() && s.len() == width && distinct.insert(s));
                match name {
                    "like-eq" => s == "x",
                    "prefix" => s.starts_with('x'),
                    // Every 'a' consumes exactly one "ab" pair, including the final 'a_'.
                    "ordered" | "regex" => {
                        let pairs = s.matches("ab").count();
                        assert_eq!(pairs, s.matches('a').count());
                        pairs >= 32
                    }
                    _ => unreachable!(),
                }
            })
            .collect::<Vec<_>>(),
    );
    let hits = expected.true_count();
    assert_eq!(hits, if name == "like-eq" { 0 } else { ROWS / 2 });
    let view_pat = StringViewArray::new_scalar(pat);
    let string_pat = StringArray::new_scalar(pat);
    let pattern: &dyn Datum = if view.is_some() {
        &view_pat
    } else {
        &string_pat
    };
    assert_eq!(f(dict, pattern).unwrap(), expected, "{name} warmup");
    let mut samples = [0usize; SAMPLES];
    for sample in &mut samples {
        let before = BYTES.load(Relaxed);
        let result = black_box(f(black_box(dict), black_box(pattern))).unwrap();
        *sample = BYTES.load(Relaxed) - before;
        assert_eq!(result, expected, "{name} sampled result");
    }
    assert!(
        samples[0] > 0 && samples.iter().all(|s| *s == samples[0]),
        "{samples:?}"
    );
    println!(
        "{kind} {} {width} {name} {hits} {}",
        dict.values().len(),
        samples[0]
    );
}

fn main() {
    assert_eq!(usize::BITS, 64);
    let ordered = format!("{}%", "%ab".repeat(32));
    let regex = format!("{}%a_%", "%ab".repeat(31));
    println!("type entries width predicate true_rows bytes");
    for view in [true, false] {
        for d in [32768, 32769, 262144] {
            for width in [256, 257] {
                let dict = input(d, width, view);
                check(&dict, width, "like-eq", "x", like::like);
                check(&dict, width, "prefix", "x", like::starts_with);
                check(&dict, width, "ordered", &ordered, like::like);
                check(&dict, width, "regex", &regex, like::like);
            }
        }
    }
}
