//! Median of five batch means, in microseconds per complete output array.
//! Run as an arrow-array example. The number suffix counts physical source runs.
use arrow_array::{Array, Int32Array, RunArray, types::Int32Type};
use arrow_data::{ArrayData, transform::MutableArrayData};
use rand::{RngExt, SeedableRng, rngs::StdRng};
use std::{hint::black_box, time::Instant};

fn measure(name: &str, data: &ArrayData, flat: &[Option<i32>], ranges: &[(usize, usize)]) {
    assert_eq!(data.len(), flat.len());
    let expected: Vec<_> = ranges
        .iter()
        .flat_map(|&(a, b)| flat[a..b].iter().copied())
        .collect();
    let run = || {
        let mut out = MutableArrayData::new(vec![data], false, expected.len());
        for &(a, b) in ranges {
            out.try_extend(0, a, b).unwrap();
        }
        out.freeze()
    };

    // Decode independently of Arrow's own run lookup and equality routines.
    let check = run();
    check.validate_full().unwrap();
    assert_eq!(check.len(), expected.len());
    let ends = Int32Array::from(check.child_data()[0].clone());
    let values = Int32Array::from(check.child_data()[1].clone());
    assert_eq!(ends.len(), values.len());
    let mut start = 0;
    for (&end, value) in ends.values().iter().zip(values.iter()) {
        let end = end as usize;
        assert!(
            end > start && expected[start..end].iter().all(|&x| x == value),
            "{name} at {start}"
        );
        start = end;
    }
    assert_eq!(start, expected.len());
    drop((check, ends, values));

    let mut samples = [0.0; 5];
    for sample in &mut samples {
        let t = Instant::now();
        let mut count = 0;
        loop {
            drop(black_box(run()));
            count += 1;
            let elapsed = t.elapsed();
            if elapsed.as_millis() >= 10 {
                *sample = elapsed.as_secs_f64() * 1e6 / count as f64;
                break;
            }
        }
    }
    samples.sort_unstable_by(f64::total_cmp);
    println!("{name} {}", samples[2]);
}

fn main() {
    for n in [8, 64, 1024, 8192] {
        let ends = Int32Array::from_iter_values(1..=n as i32);
        let values = Int32Array::from_iter_values(0..n as i32);
        let data = RunArray::<Int32Type>::try_new(&ends, &values)
            .unwrap()
            .to_data();
        let flat: Vec<_> = values.iter().collect();
        measure(&format!("whole-{n}"), &data, &flat, &[(0, n)]);
        let one: Vec<_> = (0..n).map(|i| (i, i + 1)).collect();
        measure(&format!("one-{n}"), &data, &flat, &one);
        if n > 64 {
            let blocks: Vec<_> = (0..n).step_by(64).map(|i| (i, i + 64)).collect();
            measure(&format!("block-{n}"), &data, &flat, &blocks);
        }
        if n == 8192 {
            // Equal work except for the number of source runs before a nonzero start.
            measure("early-8192", &data, &flat, &[(1, 2); 256]);
            measure("late-8192", &data, &flat, &[(n - 1, n); 256]);
        }
    }

    let mut rng = StdRng::seed_from_u64(19);
    let mut flat = Vec::new();
    let mut ends = Vec::new();
    let mut values = Vec::new();
    for i in 0..8192 {
        let value = rng.random_bool(0.75).then_some(i);
        let len = rng.random_range(2..=16);
        flat.extend(std::iter::repeat_n(value, len));
        values.push(value);
        ends.push(flat.len() as i32);
    }
    // Cut both endpoints inside runs and retain the full physical children.
    let offset = ends[2047] as usize + 1;
    let data = RunArray::<Int32Type>::try_new(&Int32Array::from(ends), &Int32Array::from(values))
        .unwrap()
        .to_data();
    measure("nullable-whole-8192", &data, &flat, &[(0, flat.len())]);
    let flat = &flat[offset..flat.len() - 1];
    let slice = data.slice(offset, flat.len());
    measure("nullable-slice-8192", &slice, flat, &[(0, flat.len())]);
    let scatter: Vec<_> = (0..512)
        .map(|_| {
            let len = rng.random_range(1..=32);
            let start = rng.random_range(0..=flat.len() - len);
            (start, start + len)
        })
        .collect();
    measure("nullable-scatter-8192", &slice, flat, &scatter);
}
