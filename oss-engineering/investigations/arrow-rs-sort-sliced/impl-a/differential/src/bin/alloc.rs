//! Bytes allocated by `sort_to_indices`. Deterministic: no timing, fixed seeds.
//! Prints `case<TAB>bytes<TAB>allocations`.
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use arrow_array::*;
use arrow_buffer::OffsetBuffer;
use arrow_ord::sort::sort_to_indices;
use arrow_schema::{DataType, Field};

struct Counting;
static BYTES: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);

// A realloc counts as an allocation of the new size.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size(), Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, new: usize) -> *mut u8 {
        BYTES.fetch_add(new, Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.realloc(p, l, new) }
    }
}
#[global_allocator]
static A: Counting = Counting;

fn report(name: &str, a: &dyn Array) {
    let run = || {
        let (b, c) = (BYTES.load(Relaxed), CALLS.load(Relaxed));
        black_box(sort_to_indices(a, None, None).unwrap());
        (BYTES.load(Relaxed) - b, CALLS.load(Relaxed) - c)
    };
    run();
    let n = run();
    assert_eq!(n, run());
    println!("{name}\t{}\t{}", n.0, n.1);
}

fn mix(x: u64) -> u64 {
    let z = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    let z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

fn main() {
    let (parent, rows) = (1usize << 18, 1usize << 12);
    let lens = (0..parent).map(|i| (mix(i as u64 + 1) % 9) as usize);
    let offsets = OffsetBuffer::<i32>::from_lengths(lens);
    let child = Int64Array::from_iter_values(
        (0..offsets.last()).map(|i| mix(i as u64 + (1 << 40)) as i64),
    );
    let field = Arc::new(Field::new_list_field(DataType::Int64, true));
    let list = ListArray::new(field.clone(), offsets, Arc::new(child), None);
    let view = ListViewArray::from(list.clone());

    // Same rows, empty rows with offset 0, as in the ListView example of the Arrow format spec
    let zero_empty = view.offsets().iter().zip(view.sizes().iter());
    let zero_empty = zero_empty
        .map(|(o, s)| if *s == 0 { 0 } else { *o })
        .collect();
    let view0 = ListViewArray::new(
        field.clone(),
        zero_empty,
        view.sizes().clone(),
        view.values().clone(),
        None,
    );

    // 2^12 rows spread evenly over the parent's child, as `take` or `filter` leaves them
    let pick = |s: &[i32]| {
        (0..rows)
            .map(|i| s[i * (parent / rows)])
            .collect::<Vec<_>>()
    };
    let sparse = ListViewArray::new(
        field,
        pick(view.offsets()).into(),
        pick(view.sizes()).into(),
        view.values().clone(),
        None,
    );

    report("List, 2^12 rows of 2^18", &list.slice(1 << 17, rows));
    report("ListView, 2^12 rows of 2^18", &view.slice(1 << 17, rows));
    report(
        "ListView, 2^12 rows of 2^18, empty rows at offset 0",
        &view0.slice(1 << 17, rows),
    );
    report("ListView, 2^12 rows spread over the child", &sparse);
    report("List, unsliced 2^18", &list);
    report("ListView, unsliced 2^18", &view);
}
