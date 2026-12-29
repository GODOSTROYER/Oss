//! Measure cumulative bytes requested by one dense union conversion.
//! The largest payload is 4 KiB. Use the same build settings on each side.
//! Allocation counts include positive reallocation growth during conversion.
//! They exclude input setup, validation, output drop, and deallocation.
//! Each scenario also prints its output size and checks every row against
//! both the whole encoding and its expected width in this row format.
use arrow_array::{
    Array, ArrayRef, DictionaryArray, Int32Array, RunArray, StringArray, StringViewArray,
    StructArray, UnionArray, types::Int32Type,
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

#[derive(Clone, Copy, PartialEq)]
enum Kind {
    Utf8,
    View,
    Nested,
    Run,
    RepeatedView,
    RepeatedUtf8,
}

fn check(name: &str, kind: Kind, num_values: usize, width: usize, null_stride: usize, len: usize) {
    // The repeated workloads reference the wide first entry every eighth key.
    // In all other workloads, no key references the first entry.
    let repeated = matches!(kind, Kind::RepeatedView | Kind::RepeatedUtf8);
    let payload = "x".repeat(width);
    let words = (0..num_values).map(|i| if i == 0 { payload.as_str() } else { "" });
    let values: ArrayRef = match kind {
        Kind::Utf8 | Kind::RepeatedUtf8 => Arc::new(StringArray::from_iter_values(words)),
        Kind::View | Kind::Nested | Kind::RepeatedView => {
            Arc::new(StringViewArray::from_iter_values(words))
        }
        Kind::Run => Arc::new(
            RunArray::<Int32Type>::try_new(
                &Int32Array::from(vec![1, num_values as i32]),
                &StringViewArray::from(vec![payload.as_str(), ""]),
            )
            .unwrap(),
        ),
    };
    let keys = Int32Array::from_iter((0..KEYS).map(|i| {
        let key = if repeated && i % 8 == 0 { 0 } else { 1 };
        (null_stride == 0 || i % null_stride != 0).then_some(key)
    }));
    let dictionary: ArrayRef = Arc::new(DictionaryArray::new(keys, values));
    let child = if kind == Kind::Nested {
        let sequence: ArrayRef = Arc::new(Int32Array::from_iter_values(0..KEYS as i32));
        Arc::new(StructArray::from(vec![
            (
                Arc::new(Field::new("word", dictionary.data_type().clone(), true)),
                dictionary,
            ),
            (
                Arc::new(Field::new("sequence", sequence.data_type().clone(), false)),
                sequence,
            ),
        ])) as ArrayRef
    } else {
        dictionary
    };
    let fields =
        UnionFields::try_new([127], [Field::new("item", child.data_type().clone(), true)]).unwrap();
    let union = UnionArray::try_new(
        fields,
        vec![127; KEYS].into(),
        Some((0..KEYS as i32).collect()),
        vec![child],
    )
    .unwrap();
    let parent: ArrayRef = Arc::new(union);
    parent.to_data().validate_full().unwrap();
    let converter = RowConverter::new(vec![SortField::new(parent.data_type().clone())]).unwrap();
    let whole = converter
        .convert_columns(std::slice::from_ref(&parent))
        .unwrap();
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
        assert_eq!(row.data(), whole.row(j).data(), "{name} row {j}");
        let expected_width = match kind {
            Kind::Nested => 9,
            _ if null_key => 1,
            Kind::Run => 12,
            // Two union bytes, four initial markers and 128 blocks of 32
            // payload bytes plus one marker for the 4 KiB entry.
            _ if repeated && j % 8 == 0 => 2 + 4 + 128 * 33,
            _ => 3,
        };
        assert_eq!(row.data().len(), expected_width, "{name} row {j}");
        output_bytes += row.data().len();
    }
    if repeated {
        // Both representations produce 1,024 wide rows and 7,168 empty strings.
        assert_eq!(output_bytes, 4_353_024, "{name}");
    }
    println!("{name}-requested-bytes {bytes}");
    println!("{name}-output-bytes {output_bytes}");
}

fn main() {
    check("view-full", Kind::View, VALUES, WIDTH, 1, KEYS);
    check(
        "view-below-minimum",
        Kind::View,
        VALUES - 1,
        WIDTH,
        1,
        KEYS - 1,
    );
    check("utf8-null", Kind::Utf8, VALUES, WIDTH, 1, KEYS - 1);
    check("view-valid", Kind::View, VALUES, WIDTH, 0, KEYS - 1);
    check("view-null-empty", Kind::View, VALUES, 0, 1, KEYS - 1);
    check("view-null-short", Kind::View, VALUES, WIDTH, 1, 16);
    check("view-mixed", Kind::View, VALUES, WIDTH, 8, KEYS - 1);
    check("view-null", Kind::View, VALUES, WIDTH, 1, KEYS - 1);
    check("struct-mixed", Kind::Nested, VALUES, WIDTH, 8, KEYS - 1);
    check("run-mixed", Kind::Run, VALUES, WIDTH, 8, KEYS - 1);
    check(
        "view-repeated",
        Kind::RepeatedView,
        VALUES,
        WIDTH,
        0,
        KEYS - 1,
    );
    check(
        "utf8-repeated",
        Kind::RepeatedUtf8,
        VALUES,
        WIDTH,
        0,
        KEYS - 1,
    );
}
