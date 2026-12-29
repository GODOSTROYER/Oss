//! Threshold controls for dictionary children of dense unions.
//!
//! A full child has 8,193 keys and 32,768 values. Removing even one key
//! makes gathering eligible. Last-run lookups have to traverse all 32,768
//! runs in MutableArrayData's current implementation. Bound those checks
//! to a 1,024-row slice. Times are diagnostic only, with no pass threshold.
use arrow_array::types::Int32Type;
use arrow_array::{
    Array, ArrayRef, DictionaryArray, Int32Array, RunArray, StringViewArray, StructArray,
    UnionArray,
};
use arrow_row::{RowConverter, SortField};
use arrow_schema::{DataType, Field, UnionFields, UnionMode};
use std::sync::Arc;
use std::time::Instant;

const KEYS: usize = 8_193;
const VALUES: i32 = 32_768;

fn dictionary(values: ArrayRef, key: i32, null_stride: usize) -> ArrayRef {
    let keys = Int32Array::from_iter(
        (0..KEYS).map(|i| (null_stride == 0 || i % null_stride != 0).then_some(key)),
    );
    Arc::new(DictionaryArray::new(keys, values))
}

fn check(name: &str, child: ArrayRef, window_len: usize) {
    let fields =
        UnionFields::try_new([127], [Field::new("code", child.data_type().clone(), true)]).unwrap();
    let parent: ArrayRef = Arc::new(
        UnionArray::try_new(
            fields,
            vec![127; KEYS].into(),
            Some((0..KEYS as i32).collect()),
            vec![child],
        )
        .unwrap(),
    );
    parent.to_data().validate_full().unwrap();
    let converter = RowConverter::new(vec![SortField::new(parent.data_type().clone())]).unwrap();
    let whole = converter
        .convert_columns(std::slice::from_ref(&parent))
        .unwrap();
    for len in [KEYS, window_len] {
        let window = parent.slice(KEYS - len, len);
        let start = Instant::now();
        let rows = converter.convert_columns(&[window]).unwrap();
        let micros = start.elapsed().as_micros();
        assert_eq!(rows.num_rows(), len);
        let mut bytes = 0;
        for i in 0..len {
            let row = rows.row(i);
            assert_eq!(row.data(), whole.row(KEYS - len + i).data());
            bytes += row.data().len();
        }
        println!("{name} {len} {bytes} {micros}");
    }
}

fn main() {
    // A dictionary of a nested value is rejected by this revision of
    // RowConverter. The opposite nesting, exercised below, is supported.
    let fields =
        UnionFields::try_new([2], [Field::new("integer", DataType::Int32, false)]).unwrap();
    for nested in [
        DataType::Union(fields, UnionMode::Dense),
        DataType::Struct(vec![Field::new("integer", DataType::Int32, false)].into()),
    ] {
        let dtype = DataType::Dictionary(Box::new(DataType::Int32), Box::new(nested));
        assert!(!RowConverter::supports_fields(&[SortField::new(dtype)]));
    }
    println!("case rows output_bytes wall_us");
    let inner = DictionaryArray::<Int32Type>::new(
        Int32Array::from(vec![0; VALUES as usize]),
        Arc::new(StringViewArray::from(vec!["test value longer than a view"])),
    );
    check(
        "nested-dictionary",
        dictionary(Arc::new(inner), VALUES - 1, 2),
        1024,
    );
    let inner = DictionaryArray::<Int32Type>::new(
        Int32Array::new_null(VALUES as usize),
        Arc::new(StringViewArray::new_null(0)),
    );
    check(
        "empty-inner-dictionary",
        dictionary(Arc::new(inner), VALUES - 1, 2),
        1024,
    );
    let runs: ArrayRef = Arc::new(
        RunArray::<Int32Type>::try_new(
            &Int32Array::from_iter_values(1..=VALUES),
            &Int32Array::from_iter_values(0..VALUES),
        )
        .unwrap(),
    );
    check("runs-mixed-null", dictionary(Arc::clone(&runs), 0, 2), 1024);
    check("runs-first", dictionary(Arc::clone(&runs), 0, 0), 1024);
    let last = dictionary(runs, VALUES - 1, 0);
    check("runs-last", Arc::clone(&last), 1024);

    // A wrapper can also shorten the dictionary. A varying sibling column
    // catches an incorrect rebase if the whole child is retained.
    let sequence: ArrayRef = Arc::new(Int32Array::from_iter_values(0..KEYS as i32));
    let wrapped = StructArray::from(vec![
        (
            Arc::new(Field::new("last", last.data_type().clone(), false)),
            last,
        ),
        (
            Arc::new(Field::new("row", DataType::Int32, false)),
            sequence,
        ),
    ]);
    check("struct-runs-last", Arc::new(wrapped), 64);
}
