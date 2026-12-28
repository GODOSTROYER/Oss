use arrow_array::{Array, Int32Array, RunArray, types::Int32Type};
use arrow_data::transform::MutableArrayData;
use std::{hint::black_box, time::Instant};

fn main() {
    for n in [64, 1024, 8192] {
        let ends = Int32Array::from_iter_values(1..=n);
        let values = Int32Array::from_iter_values(0..n);
        let data = RunArray::<Int32Type>::try_new(&ends, &values)
            .unwrap()
            .to_data();
        let n = n as usize;
        for (label, step) in [("one", 1), ("block", 64), ("whole", n)] {
            let run = || {
                let mut output = MutableArrayData::new(vec![&data], false, n);
                for i in (0..n).step_by(step) {
                    output.try_extend(0, i, i + step).unwrap();
                }
                output.freeze()
            };
            let check = run();
            check.validate_full().unwrap();
            assert_eq!(check, data);
            let t = Instant::now();
            let mut count = 0;
            while t.elapsed().as_millis() < 80 {
                black_box(run());
                count += 1;
            }
            println!(
                "{label}-{n} {}",
                t.elapsed().as_secs_f64() * 1e6 / count as f64
            );
        }
    }
}
