//! Mean microseconds and cumulative allocator bytes per pass over all slices.
//! Compare each result, including validity, to the corresponding rows of the
//! decoded array. Construct inputs, decode, and verify outside the timed loop.

use arrow_array::{
    Array, ArrayRef, BooleanArray, Datum, DictionaryArray, Int32Array, Scalar, StringArray,
    types::Int32Type,
};
use arrow_ord::cmp;
use arrow_schema::ArrowError;
use arrow_select::take::take;
use arrow_string::like;
use rand::{RngExt, SeedableRng, rngs::StdRng};
use std::alloc::{GlobalAlloc, Layout, System};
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

const MATCH: &str = "value-09900000000000000001";
const BATCH: usize = 8192;
const CMP_GATE: usize = BATCH * usize::BITS as usize;

#[derive(Clone, Copy, PartialEq)]
enum Shape {
    Uniform,
    Nullable,
    Repeated,
    LongRepeated,
    LongAlternating,
}

struct Input {
    dict: DictionaryArray<Int32Type>,
    decoded: ArrayRef,
}

impl Input {
    fn new(rows: usize, values: ArrayRef, shape: Shape) -> Self {
        let d = values.len();
        let mut rng = StdRng::seed_from_u64(77);
        // Start at a nonzero, unaligned offset, including for single batches.
        let keys = Int32Array::from_iter((0..rows + 6).map(|i| {
            let key = match shape {
                Shape::LongRepeated => d - 1,
                Shape::LongAlternating => d - 1 - i % 2,
                Shape::Repeated => (i % 8) * (d - 1) / 7,
                _ if i == 3 => 0,
                Shape::Nullable if i == 4 => 1,
                Shape::Nullable if i == 5 || rng.random_bool(0.125) => return None,
                _ => rng.random_range(0..d),
            };
            Some(key as i32)
        }));
        let dict = DictionaryArray::new(keys, values).slice(3, rows);
        let decoded = take(dict.values().as_ref(), dict.keys(), None).unwrap();
        if shape == Shape::Nullable {
            assert!(decoded.null_count() > dict.null_count() && dict.null_count() > 0);
        }
        Self { dict, decoded }
    }

    fn text(rows: usize, d: usize, shape: Shape) -> Self {
        let mut rng = StdRng::seed_from_u64(508);
        let values = StringArray::from_iter((0..d).map(|i| {
            if i == 0 {
                return Some(MATCH.to_owned());
            }
            if matches!(shape, Shape::LongRepeated | Shape::LongAlternating) && i >= d - 2 {
                let suffix = if i == d - 1 { "991" } else { "992" };
                return Some(format!("{}{suffix}", "x".repeat(16_384)));
            }
            let number = rng.random::<u64>();
            if shape == Shape::Nullable {
                if i == 1 || rng.random_bool(0.125) {
                    return None;
                }
                let prefix = if rng.random_bool(0.5) { "Ä" } else { "value-" };
                let pad = "x".repeat(rng.random_range(0..64));
                return Some(format!("{prefix}{number}{pad}"));
            }
            Some(format!("value-{number:020}"))
        }));
        Self::new(rows, Arc::new(values), shape)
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

    fn eq_like(&self, name: &str, k: usize) {
        let needle = StringArray::new_scalar(MATCH);
        let pattern = StringArray::new_scalar("%99%1%");
        self.run(&format!("{name}-eq"), k, |a| cmp::eq(a, &needle));
        self.run(&format!("{name}-like"), k, |a| like::like(a, &pattern));
    }
}

// An odd multiplier permutes a power-of-two batch. Both dictionary sizes
// expose the same scattered keys, each used exactly once, even after slicing.
fn unique_text(d: usize, bytes: usize) -> Input {
    let pad = "x".repeat(bytes - 6);
    let values = StringArray::from_iter_values((0..d).map(|i| {
        let prefix = if (i / 8) % 2 == 0 { 'x' } else { 'y' };
        format!("{prefix}{pad}{i:05}")
    }));
    let keys =
        Int32Array::from_iter_values((0..BATCH + 6).map(|i| ((i * 7919 % BATCH) * 8 + 1) as i32));
    let dict = DictionaryArray::new(keys, Arc::new(values)).slice(3, BATCH);
    let decoded = take(dict.values().as_ref(), dict.keys(), None).unwrap();
    Input { dict, decoded }
}

fn main() {
    let parent = Input::text(65_536, 32_768, Shape::Uniform);
    for k in [1, 8, 16, 64, 128, 256] {
        parent.eq_like(&format!("slices-k{k}"), k);
    }

    // At 15 rows both ratios are satisfied just below the shared size floor.
    for d in [1023, 1024] {
        Input::text(15, d, Shape::Uniform).eq_like(&format!("floor-d{d}"), 1);
    }
    let prefix = StringArray::new_scalar("value-1");
    let ascii = StringArray::new_scalar("VALUE-1%");
    for d in [
        1024,
        40_000,
        BATCH * 8 - 1,
        BATCH * 8,
        CMP_GATE - 1,
        CMP_GATE,
        1_048_576,
    ] {
        let batch = Input::text(BATCH, d, Shape::Uniform);
        let name = format!("batch-d{d}");
        batch.eq_like(&name, 1);
        if d == BATCH * 8 || d == 1_048_576 {
            batch.run(&format!("{name}-prefix"), 1, |a| {
                like::starts_with(a, &prefix)
            });
            batch.run(&format!("{name}-ilike"), 1, |a| like::ilike(a, &ascii));
        }
        if d == 1_048_576 {
            batch.run("batch-d1048576-eq-short", 1, |a| cmp::eq(a, &prefix));
        }
    }

    Input::text(BATCH, CMP_GATE, Shape::Repeated).eq_like("repeated-eight", 1);
    // One unusually long, heavily reused value tests the cost of rescanning it.
    let long = Input::text(1024, 8192, Shape::LongRepeated);
    let pattern = StringArray::new_scalar("%99%1%");
    long.run("repeated-long-like", 1, |a| like::like(a, &pattern));
    let alternating = Input::text(1024, 8192, Shape::LongAlternating);
    alternating.run("alternating-long-like", 1, |a| like::like(a, &pattern));
    drop((long, alternating));

    // Exactly at the comparison threshold. Only the two alternating hot
    // entries have the 16 KiB prefix. Each comparison is true for half the rows.
    {
        let rows = 1024;
        let hot = Input::text(rows, rows * usize::BITS as usize, Shape::LongAlternating);
        let upper = StringArray::new_scalar(format!("{}992", "x".repeat(16_384)));
        hot.run("long-prefix-eq", 1, |a| cmp::eq(a, &upper));
        hot.run("long-prefix-lt", 1, |a| cmp::lt(a, &upper));
    }

    let mixed = Input::text(1024, 131_072, Shape::Nullable);
    mixed.eq_like("nullable", 1);
    let needle = StringArray::new_scalar(MATCH);
    let dict_scalar = Scalar::new(mixed.dict.slice(0, 1));
    let unicode = StringArray::new_scalar("ä%");
    mixed.run("nullable-lt-scalar-right", 1, |a| cmp::lt(a, &needle));
    mixed.run("nullable-lt-scalar-left", 1, |a| cmp::lt(&needle, a));
    mixed.run("nullable-distinct-dict-scalar", 1, |a| {
        cmp::distinct(a, &dict_scalar)
    });
    mixed.run("nullable-nlike", 1, |a| like::nlike(a, &pattern));
    mixed.run("nullable-ilike", 1, |a| like::ilike(a, &unicode));
    mixed.run("nullable-contains-scalar-right", 1, |a| {
        like::contains(a, &prefix)
    });
    mixed.run("nullable-contains-scalar-left", 1, |a| {
        like::contains(&needle, a)
    });

    for d in [1024, CMP_GATE - 1, CMP_GATE] {
        let values = Int32Array::from_iter_values(0..d as i32);
        let batch = Input::new(BATCH, Arc::new(values), Shape::Uniform);
        let midpoint = Int32Array::new_scalar((d / 2) as i32);
        batch.run(&format!("int32-d{d}-lt-scalar-left"), 1, |a| {
            cmp::lt(&midpoint, a)
        });
    }

    // A cache gets no hits on distinct keys. Cross both the admission and
    // value-length boundaries for cheap checks and a full substring search.
    let first = StringArray::new_scalar("x");
    for d in [BATCH * 8 - 1, BATCH * 8] {
        for bytes in [256, 257] {
            let input = unique_text(d, bytes);
            let name = format!("unique-l{bytes}-d{d}");
            input.run(&format!("{name}-prefix"), 1, |a| {
                like::starts_with(a, &first)
            });
            input.run(&format!("{name}-like-eq"), 1, |a| like::like(a, &first));
            input.run(&format!("{name}-like"), 1, |a| like::like(a, &pattern));
        }
    }

    // Cycle through keys on either side of the eight-entry cache limit.
    // Check ordered LIKE and comparison with a long common prefix.
    let prefix = "x".repeat(16_384);
    let scalar = StringArray::new_scalar(format!("{prefix}992"));
    let d = 1024 * usize::BITS as usize;
    let make_data = |cycle: usize| -> ArrayRef {
        Arc::new(StringArray::from_iter_values((0..d).map(|i| {
            if i < d - cycle {
                format!("{i:06}")
            } else {
                format!("{prefix}99{}", d - i)
            }
        })))
    };
    for (name, cycle) in [("three", 3), ("eight", 8), ("nine", 9)] {
        let data = make_data(cycle);
        let keys = Int32Array::from_iter_values((0..1024).map(|i| (d - 1 - i % cycle) as i32));
        let dict = DictionaryArray::new(keys, data.clone());
        let decoded = take(data.as_ref(), dict.keys(), None).unwrap();
        let cycling = Input { dict, decoded };
        cycling.run(&format!("{name}-hot-like"), 1, |a| like::like(a, &pattern));
        cycling.run(&format!("{name}-hot-lt"), 1, |a| cmp::lt(a, &scalar));
    }

    // Nulls may hide an invalid key or a long value. Compare all-null
    // results with an explicitly constructed array of null strings.
    let long = StringArray::new_scalar(format!("{prefix}991"));
    let data = make_data(3);
    for null_key in [true, false] {
        let (keys, values, name) = if null_key {
            let keys = Int32Array::new(vec![-1; 1024].into(), Some(vec![false; 1024].into()));
            (keys, data.clone(), "hidden-null-key")
        } else {
            let keys = Int32Array::from(vec![(d - 1) as i32; 1024]);
            let mut valid = vec![true; d];
            valid[d - 1] = false;
            let masked: ArrayRef = Arc::new(StringArray::from(
                data.to_data()
                    .into_builder()
                    .nulls(Some(valid.into()))
                    .build()
                    .unwrap(),
            ));
            (keys, masked, "hidden-null-value")
        };
        let input = Input {
            dict: DictionaryArray::new(keys, values),
            decoded: Arc::new(StringArray::new_null(1024)),
        };
        input.dict.to_data().validate_full().unwrap();
        assert_eq!(input.dict.logical_null_count(), 1024);
        input.run(name, 1, |a| cmp::eq(a, &long));
    }

    // A selective ordered LIKE can repeatedly examine a 256-byte value.
    // Check the neighboring width under the same ordered pattern.
    let ordered = arrow_array::StringViewArray::new_scalar(format!("{}%", "%ab".repeat(32)));
    for d in [8191, 8192] {
        for bytes in [256, 257] {
            let mut hot = "ab".repeat(128);
            if bytes == 257 {
                hot.push('x');
            }
            let values = arrow_array::StringViewArray::from_iter_values(
                (0..d - 1).map(|i| format!("{i:04}")).chain([hot]),
            );
            let input = Input::new(1024, Arc::new(values), Shape::LongRepeated);
            input.run(&format!("repeat-ordered-l{bytes}-d{d}"), 1, |a| {
                like::like(a, &ordered)
            });
        }
    }
}
