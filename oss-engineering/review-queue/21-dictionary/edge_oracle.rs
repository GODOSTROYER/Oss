//! Supplement the string oracle with IEEE total order and sliced run scalars.
use arrow_array::{
    Array, ArrayRef, BooleanArray, Datum, DictionaryArray, Float64Array, Int32Array, RunArray,
    Scalar, StringArray, types::Int32Type,
};
use arrow_ord::cmp;
use arrow_schema::ArrowError;
use arrow_string::like;
use std::sync::Arc;

type Op = fn(&dyn Datum, &dyn Datum) -> Result<BooleanArray, ArrowError>;

fn expected(op: usize, a: Option<f64>, b: Option<f64>) -> Option<bool> {
    if op >= 6 {
        let same = a.map(f64::to_bits) == b.map(f64::to_bits);
        return Some(same == (op == 7));
    }
    let order = a?.total_cmp(&b?);
    Some([
        order.is_eq(),
        order.is_ne(),
        order.is_lt(),
        order.is_le(),
        order.is_gt(),
        order.is_ge(),
    ][op])
}

fn scalar_keys(null: bool) -> Int32Array {
    Int32Array::new(
        vec![0, if null { -1 } else { 1 }, 0].into(),
        null.then(|| vec![true, false, true].into()),
    )
}

fn main() {
    let words = [
        Some(f64::NEG_INFINITY),
        Some(-0.0),
        Some(0.0),
        Some(1.0),
        Some(f64::INFINITY),
        Some(f64::from_bits(0xfff8_0000_0000_0001)),
        Some(f64::from_bits(0x7ff8_0000_0000_0001)),
        Some(f64::from_bits(0x7ff8_0000_0000_0002)),
        None,
    ];
    let ops: [Op; 8] = [
        cmp::eq, cmp::neq, cmp::lt, cmp::lt_eq, cmp::gt, cmp::gt_eq, cmp::distinct,
        cmp::not_distinct,
    ];
    let strings: [Op; 8] = [
        like::like, like::nlike, like::ilike, like::nilike, like::contains, like::starts_with,
        like::ends_with, like::eq_ignore_ascii_case,
    ];
    let n = 65;
    let gate = n * usize::BITS as usize;
    let ends = Int32Array::from(vec![2, 5, 7]);
    let mut calls = 0;
    let mut rows = 0;
    for d in [gate - 1, gate] {
        let mut values = vec![Some(0.0); d];
        values[..words.len()].copy_from_slice(&words);
        let keys = Int32Array::from_iter((0..n).map(|i| {
            (i % 10 != 9).then_some((i % 10) as i32)
        }));
        let dict = DictionaryArray::new(keys, Arc::new(Float64Array::from(values)));
        for needle in words {
            let dictionary = DictionaryArray::new(
                scalar_keys(needle.is_none()),
                Arc::new(Float64Array::from(vec![Some(42.0), needle])),
            );
            let runs = RunArray::<Int32Type>::try_new(&ends, &dictionary).unwrap();
            let scalar = Scalar::new(runs.slice(3, 1));
            for (op, compare) in ops.iter().enumerate() {
                for left in [false, true] {
                    let got = if left { compare(&scalar, &dict) } else { compare(&dict, &scalar) };
                    let want = (0..n).map(|i| {
                        let v = words.get(i % 10).copied().flatten();
                        if left { expected(op, needle, v) } else { expected(op, v, needle) }
                    });
                    assert!(got.unwrap().iter().eq(want), "d={d} op={op} left={left} {needle:?}");
                    calls += 1;
                    rows += n;
                }
            }
        }
        // The scalar's only logical key is null with an invalid unused payload.
        let dictionary = DictionaryArray::new(
            scalar_keys(true),
            Arc::new(StringArray::from(vec!["x", "%"])),
        );
        let runs = RunArray::<Int32Type>::try_new(&ends, &dictionary).unwrap();
        let patterns: [ArrayRef; 2] = [
            Arc::new(dictionary.slice(1, 1)),
            Arc::new(runs.slice(3, 1)),
        ];
        let text = DictionaryArray::new(
            Int32Array::from(vec![1; n]),
            Arc::new(StringArray::from(vec!["x"; d])),
        );
        for pattern in patterns {
            let scalar = Scalar::new(pattern);
            for test in strings {
                let result = test(&text, &scalar).unwrap();
                assert_eq!((result.len(), result.null_count()), (n, n));
                calls += 1;
                rows += n;
            }
        }
    }
    assert_eq!((calls, rows), (320, 20_800));
    println!("ok additional calls={calls} rows={rows}");
}
