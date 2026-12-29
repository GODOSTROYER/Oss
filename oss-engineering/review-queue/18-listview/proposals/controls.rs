//! Output child lengths in Int32 elements and mean microseconds per concat.
//! Pass base or after. Prepare and validate each case outside the timed loop.
use arrow_array::{
    Array, GenericListViewArray, Int32Array, ListViewArray, NullArray, OffsetSizeTrait,
    StringViewArray, cast::AsArray,
};
use arrow_schema::{DataType, Field};
use arrow_select::concat::concat;
use rand::{RngExt, SeedableRng, rngs::StdRng};
use std::{hint::black_box, sync::Arc, time::Instant};

const N: usize = 65_536;
const CHILD: i32 = 4 * N as i32;

fn measure(name: &str, inputs: &[&dyn Array]) {
    let check = concat(inputs).unwrap();
    check.to_data().validate_full().unwrap();
    let mut start = 0;
    for &input in inputs {
        assert_eq!(check.slice(start, input.len()).as_ref(), input);
        start += input.len();
    }
    assert_eq!(check.len(), start);
    let output_len = check.as_list_view::<i32>().values().len();
    let original: usize = inputs
        .iter()
        .map(|input| input.as_list_view::<i32>().values().len())
        .sum();
    // The local slices partition one parent. Each wide random slice
    // deliberately spans the full child. Compact and whole inputs already fit.
    let expected = match std::env::args().nth(1).as_deref() {
        Some("base") => original,
        Some("after") if name.starts_with("slices-") || name == "random-local-8" => CHILD as usize,
        Some("after") if name == "near-full-1024" => PIECES * ROWS,
        Some("after") => original,
        _ => panic!("specify base or after"),
    };
    assert_eq!(output_len, expected, "child length for {name}");
    if let Some(pieces) = name.strip_prefix("slices-") {
        println!("child-{pieces} {output_len}");
    } else {
        println!("child-{name} {output_len}");
    }
    drop(check);
    let t = Instant::now();
    let mut count = 0;
    while count < 5 || t.elapsed().as_millis() < 100 {
        drop(black_box(concat(inputs).unwrap()));
        count += 1;
    }
    println!("{name} {}", t.elapsed().as_secs_f64() * 1e6 / count as f64);
}

fn sliced(name: &str, parent: &ListViewArray, pieces: usize) {
    assert_eq!(parent.len() % pieces, 0);
    let len = parent.len() / pieces;
    let parts: Vec<_> = (0..pieces).map(|i| parent.slice(i * len, len)).collect();
    let refs: Vec<_> = parts.iter().map(|p| p as &dyn Array).collect();
    measure(name, &refs);
}

fn random(full: bool) -> ListViewArray {
    let mut rng = StdRng::seed_from_u64(18);
    let mut offsets = Vec::with_capacity(N);
    let mut sizes = Vec::with_capacity(N);
    let mut valid = Vec::with_capacity(N);
    const ROWS: usize = N / 8;
    const SPAN: i32 = CHILD / 8;
    for i in 0..N {
        let start = (i / ROWS) as i32 * SPAN;
        let size = if rng.random_bool(0.5) {
            0
        } else {
            rng.random_range(1..=8)
        };
        let offset = rng.random_range(start..=start + SPAN - size);
        let is_valid = rng.random_bool(0.875);
        // Changing just two rows per slice forces its span to cover either
        // one eighth of the child or the entire child, despite empty rows.
        let row = match i % ROWS {
            1 => (if full { 0 } else { start }, 1, true),
            j if j == ROWS - 2 => (if full { CHILD } else { start + SPAN } - 1, 1, true),
            _ => (offset, size, is_valid),
        };
        offsets.push(row.0);
        sizes.push(row.1);
        valid.push(row.2);
    }
    let child = Int32Array::from_iter((0..CHILD).map(|i| rng.random_bool(0.875).then_some(i)));
    ListViewArray::new(
        Arc::new(Field::new_list_field(DataType::Int32, true)),
        offsets.into(),
        sizes.into(),
        Arc::new(child),
        Some(valid.into()),
    )
}

// Logical equality ignores the size and contents of a null view. Check the
// actual offsets, sizes, validity and child values before measuring anything.
fn check_nonempty_null(field: Arc<Field>) {
    let input = ListViewArray::new(
        field,
        vec![4, 1].into(),
        vec![2, 1].into(),
        Arc::new(Int32Array::from_iter_values(0..8)),
        Some(vec![true, false].into()),
    );
    let result = concat(&[&input, &input]).unwrap();
    result.to_data().validate_full().unwrap();
    let output = result.as_list_view::<i32>();
    assert_eq!(output.value_sizes(), &[2, 1, 2, 1]);
    for i in 0..4 {
        assert_eq!(output.is_valid(i), i % 2 == 0);
        assert_eq!(output.value(i).as_ref(), input.value(i % 2).as_ref());
    }
    match std::env::args().nth(1).as_deref() {
        Some("base") => {
            assert_eq!(output.values().len(), 16);
            assert_eq!(output.value_offsets(), &[4, 1, 12, 9]);
        }
        Some("after") => {
            assert_eq!(output.values().len(), 10);
            assert_eq!(output.value_offsets(), &[3, 0, 8, 5]);
        }
        _ => panic!("specify base or after"),
    }
}

// NullArray stores just a length. The third input makes the cumulative
// length overflow usize before its nonempty offset can be converted.
fn check_child_overflow() {
    use arrow_array::LargeListViewArray;
    use arrow_schema::ArrowError;

    let make = |len: usize| {
        LargeListViewArray::new(
            Arc::new(Field::new_list_field(DataType::Null, true)),
            vec![0_i64].into(),
            vec![len as i64].into(),
            Arc::new(NullArray::new(len)),
            None,
        )
    };
    let big = make(usize::MAX / 2);
    let err = concat(&[&big, &big, &make(2)]).unwrap_err();
    assert!(matches!(
        err,
        ArrowError::MemoryError(msg) if msg == "concatenated ListView child length overflow"
    ));
}

const PIECES: usize = 1024;
const ROWS: usize = 64;

// Even a nonempty null can start at MAX. Each source ends at MAX+1, but
// its enclosing interval has length four. The valid empty row is far away.
fn check_source_limit<O: OffsetSizeTrait>() {
    let m = O::MAX_OFFSET;
    let input = GenericListViewArray::<O>::new(
        Arc::new(Field::new_list_field(DataType::Null, true)),
        [m, 0, m - 3].map(O::usize_as).to_vec().into(),
        [1, 0, 1].map(O::usize_as).to_vec().into(),
        Arc::new(NullArray::new(m + 1)),
        Some(vec![false, true, true].into()),
    );
    input.to_data().validate_full().unwrap();
    let result = concat(&[&input, &input]).unwrap();
    result.to_data().validate_full().unwrap();
    let out = result.as_list_view::<O>();
    assert_eq!(out.values().len(), 8);
    assert_eq!(out.value_offsets(), &[3, 0, 0, 7, 0, 4].map(O::usize_as));
    assert_eq!(out.value_sizes(), &[1, 0, 1, 1, 0, 1].map(O::usize_as));
    for i in 0..6 {
        assert_eq!(out.is_valid(i), i % 3 != 0);
    }
}

// Show whether the current Utf8View concat shares out-of-line buffers
// even when the ListView output contains no selected child rows.
fn check_buffer_retention(after: bool) {
    let payload = "x".repeat(1 << 20);
    let values = StringViewArray::from(vec![payload.as_str()]);
    let ptr = values.data_buffers()[0].as_ptr();
    let input = ListViewArray::new(
        Arc::new(Field::new_list_field(DataType::Utf8View, true)),
        vec![0, 1].into(),
        vec![1, 0].into(),
        Arc::new(values),
        None,
    );
    let empty = input.slice(1, 1);
    let result = concat(&[&empty, &empty]).unwrap();
    result.to_data().validate_full().unwrap();
    let out = result.as_list_view::<i32>();
    assert_eq!(out.value_sizes(), &[0, 0]);
    let strings = out.values().as_string_view();
    assert_eq!(strings.len(), if after { 0 } else { 2 });
    let buffers = strings.data_buffers();
    assert_eq!(buffers.len(), 1);
    assert_eq!(buffers[0].as_ptr(), ptr);
    assert_eq!(buffers[0].len(), payload.len());
}

// Both cases expose exactly the same singleton values in the same order.
// The almost-full case drops only the first row from each 65-row input.
fn many_inputs(already_trimmed: bool) -> Vec<ListViewArray> {
    let field = Arc::new(Field::new_list_field(DataType::Int32, true));
    (0..PIECES)
        .map(|i| {
            let start = (i * (ROWS + 1)) as i32;
            let child = Int32Array::from_iter_values(start..start + (ROWS + 1) as i32);
            let child = if already_trimmed {
                child.slice(1, ROWS)
            } else {
                child
            };
            let len = child.len();
            let parent = ListViewArray::new(
                field.clone(),
                (0..len as i32).collect(),
                vec![1; len].into(),
                Arc::new(child),
                None,
            );
            parent.slice(len - ROWS, ROWS)
        })
        .collect()
}

fn main() {
    let field = Arc::new(Field::new_list_field(DataType::Int32, true));
    check_nonempty_null(field.clone());
    let after = std::env::args().nth(1).as_deref() == Some("after");
    if after {
        check_child_overflow();
        check_source_limit::<i32>();
        #[cfg(target_pointer_width = "64")]
        check_source_limit::<i64>();
    }
    check_buffer_retention(after);
    let parent = ListViewArray::new(
        field.clone(),
        (0..N as i32).map(|x| 4 * x).collect(),
        vec![4; N].into(),
        Arc::new(Int32Array::from_iter_values(0..CHILD)),
        None,
    );
    for k in [2, 8, 32] {
        sliced(&format!("slices-{k}"), &parent, k);
    }
    measure("unsliced", &[&parent, &parent]);
    sliced("random-local-8", &random(false), 8);
    sliced("random-full-8", &random(true), 8);

    // Two compact full inputs with shuffled empty rows and singletons.
    // An empty final row defeats the contiguous last-view shortcut.
    let mut rng = StdRng::seed_from_u64(180);
    let mut len = 0;
    let mut offsets = Vec::new();
    let mut sizes = Vec::new();
    for i in 0..N / 2 {
        let size = i32::from(i + 1 < N / 2 && rng.random_bool(0.5));
        offsets.push(len);
        sizes.push(size);
        len += size;
    }
    let compact = ListViewArray::new(
        field,
        offsets.into(),
        sizes.into(),
        Arc::new(Int32Array::from_iter_values(0..len)),
        None,
    );
    measure("compact-mixed", &[&compact, &compact]);

    for (name, trimmed) in [("near-full-1024", false), ("pretrimmed-1024", true)] {
        let parts = many_inputs(trimmed);
        let refs: Vec<_> = parts.iter().map(|p| p as &dyn Array).collect();
        measure(name, &refs);
    }
}
