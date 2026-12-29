//! In an Arrow Rust checkout, copy this file to arrow-data/examples/run_oracle.rs
//! and run `cargo run --locked -p arrow-data --example run_oracle`.
use arrow_buffer::{ArrowNativeType, Buffer};
use arrow_data::{ArrayData, transform::MutableArrayData};
use arrow_schema::{DataType, Field};

type Row = (usize, Option<usize>);

// Each set bit marks the last row in a run. Pad the two children differently
// so applying the logical parent offset to either child would be observable.
fn source<T: ArrowNativeType>(
    ty: &DataType,
    n: usize,
    cuts: usize,
    side: usize,
) -> (ArrayData, Vec<Row>) {
    let mut ends = vec![T::default(); 2];
    let mut values = vec![T::default()];
    let mut valid = vec![true];
    let mut rows = Vec::new();
    for i in 0..n {
        if i + 1 != n && (cuts >> i) & 1 == 0 {
            continue;
        }
        let run = ends.len() - 2;
        let value = (run % 3 != side).then_some(10 * side + run);
        rows.resize(i + 1, (run, value));
        ends.push(T::from_usize(i + 1).unwrap());
        values.push(T::from_usize(value.unwrap_or(99)).unwrap());
        valid.push(value.is_some());
    }
    let count = ends.len() - 2;
    ends.push(T::default());
    values.push(T::default());
    valid.push(true);
    let ends = ArrayData::builder(ty.clone())
        .len(ends.len())
        .add_buffer(Buffer::from_vec(ends))
        .build()
        .unwrap()
        .slice(2, count);
    let values = ArrayData::builder(ty.clone())
        .len(values.len())
        .add_buffer(Buffer::from_vec(values))
        .nulls(Some(valid.into()))
        .build()
        .unwrap()
        .slice(1, count);
    let dt = DataType::RunEndEncoded(
        Field::new("run_ends", ty.clone(), false).into(),
        Field::new("values", ty.clone(), true).into(),
    );
    let data = ArrayData::builder(dt)
        .len(n)
        .child_data(vec![ends, values])
        .build()
        .unwrap();
    data.validate_full().unwrap();
    (data, rows)
}

fn check<T: ArrowNativeType>(ty: DataType) {
    let mut seed = 19_u32;
    let (mut sequences, mut requests, mut total_rows) = (0, 0, 0);
    for n in 0_usize..=8 {
        for bits in 0..1 << n.saturating_sub(1) {
            let inputs = [source::<T>(&ty, n, bits, 0), source::<T>(&ty, n, !bits, 1)];
            for offset in 0..=n {
                for len in 0..=n - offset {
                    let slices = inputs.each_ref().map(|(a, _)| a.slice(offset, len));
                    let mut ranges: Vec<_> = (0..=len)
                        .flat_map(|a| (a..=len).flat_map(move |b| [(0, a, b), (1, a, b)]))
                        .collect();
                    for i in (1..ranges.len()).rev() {
                        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
                        ranges.swap(i, seed as usize % (i + 1));
                    }
                    ranges.extend([(1, 0, len), (0, len, len), (0, 0, len)]);
                    let mut out = MutableArrayData::new(slices.iter().collect(), false, 0);
                    let mut expected = Vec::new();
                    let mut expected_ends = Vec::new();
                    for &(side, a, b) in &ranges {
                        out.try_extend(side, a, b).unwrap();
                        let part = &inputs[side].1[offset + a..offset + b];
                        for (j, &(run, value)) in part.iter().enumerate() {
                            expected.push(value);
                            if part.get(j + 1).map(|r| r.0) != Some(run) {
                                expected_ends.push(expected.len());
                            }
                        }
                    }
                    let result = out.freeze();
                    result.validate_full().unwrap();
                    assert_eq!(result.len(), expected.len());
                    let ends = &result.child_data()[0];
                    let values = &result.child_data()[1];
                    assert_eq!(ends.len(), expected_ends.len());
                    assert_eq!(ends.len(), values.len());
                    let mut decoded = Vec::new();
                    for (idx, &expected_end) in expected_ends.iter().enumerate() {
                        let end = ends.buffer::<T>(0)[idx].to_usize().unwrap();
                        assert_eq!(end, expected_end);
                        let value = values
                            .is_valid(idx)
                            .then(|| values.buffer::<T>(0)[idx].to_usize().unwrap());
                        decoded.resize(end, value);
                    }
                    assert_eq!(
                        decoded, expected,
                        "{ty:?} n={n} bits={bits} offset={offset} len={len}"
                    );
                    sequences += 1;
                    requests += ranges.len();
                    total_rows += decoded.len();
                }
            }
        }
    }
    println!("{ty:?} {sequences} outputs, {requests} requests, {total_rows} rows");
}

fn main() {
    check::<i16>(DataType::Int16);
    check::<i32>(DataType::Int32);
    check::<i64>(DataType::Int64);
}
