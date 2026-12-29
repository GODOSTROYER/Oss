//! Measure cumulative bytes requested by one dense union conversion.
//! Build only with local Arrow dependencies. The largest payload is 4 KiB.
use arrow_array::{
    Array, ArrayRef, DictionaryArray, Int32Array, StringArray, StringViewArray, UnionArray,
};
use arrow_row::{RowConverter, SortField};
use arrow_schema::{Field, UnionFields};
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

struct Counting;
#[global_allocator]
static ALLOCATOR: Counting = Counting;
static BYTES: AtomicUsize = AtomicUsize::new(0);

// SAFETY: Delegate each unchanged allocation request to the system allocator.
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

const KEYS: usize = 8193;
const VALUES: usize = 32768;
const WIDTH: usize = 4096;

fn check(name: &str, views: bool, num_values: usize, width: usize, null_stride: usize, len: usize) {
    // Value zero is valid but none of the keys reference it. Non-null keys
    // point to value one. Appending a null key cannot observably change this.
    let payload = "x".repeat(width);
    let words = (0..num_values).map(|i| if i == 0 { payload.as_str() } else { "" });
    let values: ArrayRef = if views {
        Arc::new(StringViewArray::from_iter_values(words))
    } else {
        Arc::new(StringArray::from_iter_values(words))
    };
    let keys = Int32Array::from_iter(
        (0..KEYS).map(|i| (null_stride == 0 || i % null_stride != 0).then_some(1)),
    );
    let child = DictionaryArray::new(keys, values);
    let fields = UnionFields::try_new(
        [127],
        [Field::new("word", child.data_type().clone(), true)],
    )
    .unwrap();
    let union = UnionArray::try_new(
        fields,
        vec![127; KEYS].into(),
        Some((0..KEYS as i32).collect()),
        vec![Arc::new(child)],
    )
    .unwrap();
    let parent: ArrayRef = Arc::new(union);
    parent.to_data().validate_full().unwrap();
    let converter = RowConverter::new(vec![SortField::new(parent.data_type().clone())]).unwrap();
    let whole = converter.convert_columns(std::slice::from_ref(&parent)).unwrap();
    let start = KEYS - len;
    let window = parent.slice(start, len);
    let before = BYTES.load(Relaxed);
    let rows = converter.convert_columns(&[window]).unwrap();
    let bytes = BYTES.load(Relaxed) - before;
    assert_eq!(rows.num_rows(), len);
    let mut output_bytes = 0;
    for i in 0..len {
        let j = i + start;
        let null_key = null_stride > 0 && j % null_stride == 0;
        let row = rows.row(i);
        assert_eq!(row.data(), whole.row(j).data());
        assert_eq!(row.data().len(), if null_key { 1 } else { 3 });
        output_bytes += row.data().len();
    }
    println!("{name} {bytes} {output_bytes}");
}

fn main() {
    check("view-full", true, VALUES, WIDTH, 1, KEYS);
    check("view-below-minimum", true, VALUES - 1, WIDTH, 1, KEYS - 1);
    check("utf8-null", false, VALUES, WIDTH, 1, KEYS - 1);
    check("view-valid", true, VALUES, WIDTH, 0, KEYS - 1);
    check("view-null-empty", true, VALUES, 0, 1, KEYS - 1);
    check("view-null-short", true, VALUES, WIDTH, 1, 16);
    check("view-mixed", true, VALUES, WIDTH, 8, KEYS - 1);
    check("view-null", true, VALUES, WIDTH, 1, KEYS - 1);
}
