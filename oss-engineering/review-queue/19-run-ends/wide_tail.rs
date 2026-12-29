//! Optional public-API check for the revised branch under a 32-bit or 64-bit target.
use arrow_data::{ArrayData, transform::MutableArrayData};
use arrow_schema::{DataType, Field};

fn main() {
    let ends = ArrayData::builder(DataType::Int64)
        .len(3)
        .add_buffer(vec![8_i64, (1_i64 << 32) + 1, (1_i64 << 32) + 10].into())
        .build()
        .unwrap();
    let values = ArrayData::builder(DataType::Int32)
        .len(3)
        .add_buffer(vec![11_i32, 22, 33].into())
        .nulls(Some(vec![true, false, true].into()))
        .build()
        .unwrap();
    let ty = DataType::RunEndEncoded(
        Field::new("run_ends", DataType::Int64, false).into(),
        Field::new("values", DataType::Int32, true).into(),
    );
    let src = ArrayData::builder(ty)
        .len(10)
        .child_data(vec![ends, values])
        .build()
        .unwrap();
    src.validate_full().unwrap();
    let mut out = MutableArrayData::new(vec![&src], false, 0);
    for (start, end) in [(2, 3), (7, 10), (8, 10), (10, 10), (0, 8)] {
        out.try_extend(0, start, end).unwrap();
    }
    let result = out.freeze();
    result.validate_full().unwrap();
    assert_eq!(result.len(), 14);
    assert_eq!(result.child_data()[0].buffer::<i64>(0), &[1, 2, 4, 6, 14]);
    let vals = &result.child_data()[1];
    let got: Vec<_> = (0..vals.len())
        .map(|idx| vals.is_valid(idx).then(|| vals.buffer::<i32>(0)[idx]))
        .collect();
    assert_eq!(got, [Some(11), Some(11), None, None, Some(11)]);
    println!("Wide Int64 tail passed on {}-bit target", usize::BITS);
}
