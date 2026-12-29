//! Check null payload effects and repeated ordered LIKE segments.
//! Values under null result slots are diagnostics only.
use arrow_array::{
    Array, ArrayRef, BooleanArray, DictionaryArray, Int32Array, RunArray, Scalar, StringArray,
    StringViewArray, UInt64Array, types::Int32Type,
};
use arrow_ord::cmp;
use arrow_string::like;
use std::{hint::black_box, sync::Arc, time::Instant};

const N: usize = 1024;
const D: usize = N * usize::BITS as usize;
const WIDTH: usize = 16 * 1024;

fn check_all_null(name: &str, input: ArrayRef, scalar: &Scalar<StringArray>) {
    input.to_data().validate_full().unwrap();
    assert_eq!(input.logical_null_count(), N);
    let compare = || cmp::eq(&input, scalar).unwrap();
    let result = compare();
    assert_eq!(result.null_count(), N);
    assert!(result.iter().all(|x| x.is_none()));
    assert!(
        cmp::distinct(scalar, &input)
            .unwrap()
            .iter()
            .all(|x| x == Some(true))
    );
    assert!(
        like::like(&input, scalar)
            .unwrap()
            .iter()
            .all(|x| x.is_none())
    );
    let raw = result.values().count_set_bits();
    let elapsed = median_us(compare);
    println!(
        "{name} rows={N} logical_nulls={N} masked_one_bits={raw} median_debug_us={elapsed:.1}"
    );
}

fn median_us(f: impl Fn() -> BooleanArray) -> f64 {
    let mut us = [0.0; 7];
    for t in &mut us {
        let started = Instant::now();
        drop(black_box(f()));
        *t = started.elapsed().as_secs_f64() * 1e6;
    }
    us.sort_by(f64::total_cmp);
    us[us.len() / 2]
}

fn null_keys(values: Arc<StringArray>) {
    let needle = StringArray::new_scalar("x".repeat(WIDTH));
    let valid = || {
        (0..N + 4)
            .map(|i| !(2..N + 2).contains(&i))
            .collect::<Vec<_>>()
    };
    for payload in [0, -1] {
        let keys = Int32Array::new(
            (0..N + 4)
                .map(|i| if (2..N + 2).contains(&i) { payload } else { 0 })
                .collect(),
            Some(valid().into()),
        );
        let dict = DictionaryArray::new(keys, values.clone()).slice(2, N);
        check_all_null(&format!("null-i32-{payload}"), Arc::new(dict), &needle);
    }
    let keys = UInt64Array::new(
        (0..N + 4)
            .map(|i| if (2..N + 2).contains(&i) { u64::MAX } else { 0 })
            .collect(),
        Some(valid().into()),
    );
    let dict = DictionaryArray::new(keys, values.clone()).slice(2, N);
    check_all_null("null-u64-max", Arc::new(dict), &needle);

    // Same 16 KiB slot, now under a null value rather than a null key.
    let (offsets, bytes, _) = values.as_ref().clone().into_parts();
    let mut validity = vec![true; D];
    validity[D - 1] = false;
    let masked = Arc::new(StringArray::new(offsets, bytes, Some(validity.into())));
    let dict = DictionaryArray::new(Int32Array::from(vec![(D - 1) as i32; N]), masked);
    check_all_null("null-value", Arc::new(dict), &needle);
}

fn ordered(d: usize, width: usize) {
    let mut hot = "ab".repeat(128);
    if width == 257 {
        hot.push('x');
    }
    let values: Vec<_> = (0..d - 1).map(|i| format!("{i:04}")).chain([hot]).collect();
    let keys = Int32Array::from(vec![(d - 1) as i32; N]);
    let dict = DictionaryArray::new(keys, Arc::new(StringViewArray::from(values)));
    // A fully matched, increasingly selective sequence of ordered literals.
    let pat = StringViewArray::new_scalar(format!("{}%", "%ab".repeat(32)));
    let apply = || like::like(&dict, &pat).unwrap();
    assert!(apply().iter().all(|x| x == Some(true)));
    let us = median_us(apply);
    println!("ordered-d{d}-l{width} rows={N} matched={N} median_debug_us={us:.1}");
    let run_ends = Int32Array::from_iter_values((1..=N as i32).map(|v| v * 3));
    let runs = RunArray::<Int32Type>::try_new(&run_ends, &dict)
        .unwrap()
        .slice(1, 3 * N - 2);
    assert!(
        like::nlike(&runs, &pat)
            .unwrap()
            .iter()
            .eq(std::iter::repeat_n(Some(false), 3 * N - 2))
    );
}

fn main() {
    let hot = "x".repeat(WIDTH);
    let values = Arc::new(StringArray::from_iter_values(
        (0..D - 1).map(|i| i.to_string()).chain([hot]),
    ));
    null_keys(values);
    for d in [8 * N - 1, 8 * N] {
        for width in [256, 257] {
            ordered(d, width);
        }
    }
}
