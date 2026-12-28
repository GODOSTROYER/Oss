//! Mean microseconds and cumulative allocator bytes per pass over all slices.
//! Reuse one RowConverter. Prepare slices, check row bytes against a whole
//! conversion, and verify decoded values outside the timed loop.

use arrow_array::{
    Array, ArrayRef, Int64Array, StringArray, UnionArray, cast::AsArray, types::Int64Type,
};
use arrow_row::{RowConverter, SortField};
use arrow_schema::{DataType, Field, UnionFields};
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

// SAFETY: All calls forward the original pointer and layout to System.
// Count each request and positive realloc growth without tracking frees.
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

const N: usize = 65_536;
const INT: i8 = 3;
const TEXT: i8 = 11;

#[derive(Clone, Copy, PartialEq)]
enum Shape {
    Dense,
    Sparse,
    Grouped,
    Random,
    Repeated,
    FullSpan,
}

fn input(shape: Shape) -> UnionArray {
    let mut rng = StdRng::seed_from_u64(8839);
    let fields = UnionFields::try_new(
        [INT, TEXT],
        [
            Field::new("n", DataType::Int64, true),
            Field::new("s", DataType::Utf8, true),
        ],
    )
    .unwrap();
    let mut ids = Vec::with_capacity(N);
    let mut offsets = Vec::with_capacity(N);
    let mut lengths = [0; 2];
    for i in 0..N {
        let text = match shape {
            Shape::Random => rng.random_bool(0.5),
            Shape::Grouped => i >= N / 2,
            _ => i % 2 != 0,
        };
        ids.push(if text { TEXT } else { INT });
        let next = &mut lengths[usize::from(text)];
        let offset = match shape {
            // Each 256-slot block uses its upper half in reverse order twice.
            Shape::Repeated => *next / 256 * 256 + 255 - *next % 256 / 2,
            // Each slice touches both ends of both children.
            Shape::FullSpan => *next % 2 * (N / 2 - 1),
            _ => *next,
        };
        offsets.push(offset as i32);
        *next += 1;
    }
    let offsets = if shape == Shape::Sparse {
        lengths = [N; 2];
        None
    } else {
        Some(offsets.into())
    };
    let random = shape == Shape::Random;
    let numbers = Int64Array::from_iter(
        (0..lengths[0]).map(|i| (!random || !rng.random_bool(0.125)).then_some(i as i64)),
    );
    let strings = StringArray::from_iter((0..lengths[1]).map(|i| {
        if !random {
            Some(format!("value-{i:020}"))
        } else if rng.random_bool(0.125) {
            None
        } else {
            Some(format!("{i:08x}{}", "s".repeat(rng.random_range(0..=88))))
        }
    }));
    UnionArray::try_new(
        fields,
        ids.into(),
        offsets,
        vec![Arc::new(numbers), Arc::new(strings)],
    )
    .unwrap()
}

#[derive(Debug, PartialEq)]
enum Value<'a> {
    Number(i64),
    Text(&'a str),
}

// Union decoding can change the selected type ID at logical nulls.
fn value(array: &UnionArray, i: usize) -> Option<Value<'_>> {
    let id = array.type_id(i);
    let child = array.child(id);
    let j = array.value_offset(i);
    if child.is_null(j) {
        return None;
    }
    Some(match id {
        INT => Value::Number(child.as_primitive::<Int64Type>().value(j)),
        TEXT => Value::Text(child.as_string::<i32>().value(j)),
        _ => unreachable!(),
    })
}

fn run(name: &str, array: UnionArray, counts: &[usize]) {
    let converter = RowConverter::new(vec![SortField::new(array.data_type().clone())]).unwrap();
    let encode = |a: &ArrayRef| converter.convert_columns(std::slice::from_ref(a)).unwrap();
    let parent: ArrayRef = Arc::new(array);
    let whole = encode(&parent);
    for &k in counts {
        assert_eq!(parent.len() % k, 0);
        let len = parent.len() / k;
        let slices: Vec<_> = (0..k).map(|i| parent.slice(i * len, len)).collect();
        let mut bytes = 0;
        for (batch, slice) in slices.iter().enumerate() {
            let before = BYTES.load(Relaxed);
            let rows = encode(slice);
            bytes += BYTES.load(Relaxed) - before;
            assert_eq!(rows.num_rows(), len);
            let decoded = converter.convert_rows(&rows).unwrap();
            let result = decoded[0].as_union();
            assert_eq!(result.data_type(), parent.data_type());
            assert_eq!(result.len(), len);
            for i in 0..len {
                let j = batch * len + i;
                assert_eq!(rows.row(i).data(), whole.row(j).data(), "{name} row {j}");
                assert_eq!(
                    value(result, i),
                    value(parent.as_union(), j),
                    "{name} row {j}"
                );
            }
        }

        let start = Instant::now();
        let mut passes = 0;
        while passes == 0 || start.elapsed().as_millis() < 90 {
            for slice in &slices {
                drop(black_box(encode(slice)));
            }
            passes += 1;
        }
        let us = start.elapsed().as_secs_f64() * 1e6 / passes as f64;
        println!("{name}-k{k}-us {us}");
        println!("{name}-k{k}-bytes {bytes}");
    }
}

fn main() {
    let dense = input(Shape::Dense);
    run("dense", dense.clone(), &[1, 2, 8, 32, 128]);
    run("sparse", input(Shape::Sparse), &[1, 128]);
    run("random-nullable", input(Shape::Random), &[1, 32]);
    run("grouped", input(Shape::Grouped), &[32]);
    run("repeated", input(Shape::Repeated), &[128]);
    run("full-span", input(Shape::FullSpan), &[8]);
    run("near-full", dense.slice(2, N - 2), &[1]);
}
