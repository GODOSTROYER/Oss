use arrow_array::{Array, FixedSizeBinaryArray, LargeStringArray, cast::AsArray};
use arrow_buffer::Buffer;
use arrow_cast::cast;
use arrow_schema::DataType;
use std::{hint::black_box, time::Instant};

fn timed(label: &str, input: &dyn Array, to: DataType) {
    let run = || cast(black_box(input), &to).unwrap();
    let check = run();
    check.to_data().validate_full().unwrap();
    assert_eq!(check.len(), input.len());
    assert_eq!(check.null_count(), input.null_count());
    if let Some(fixed) = input.as_any().downcast_ref::<FixedSizeBinaryArray>() {
        match to {
            DataType::Binary => assert!(fixed.iter().eq(check.as_binary::<i32>().iter())),
            DataType::LargeBinary => assert!(fixed.iter().eq(check.as_binary::<i64>().iter())),
            _ => assert!(fixed.iter().eq(check.as_binary_view().iter())),
        }
    } else {
        assert!(
            input
                .as_string::<i64>()
                .iter()
                .map(|s| s.map(str::as_bytes))
                .eq(check.as_binary_view().iter())
        );
    }
    let t = Instant::now();
    let mut count = 0;
    while t.elapsed().as_millis() < 90 {
        black_box(run());
        count += 1;
    }
    println!(
        "{label}-{to:?} {}",
        t.elapsed().as_secs_f64() * 1e6 / count as f64
    );
}
fn main() {
    let n = 32768;
    for (width, nullable) in [(8, false), (128, false), (128, true)] {
        let bytes = Buffer::from_vec(vec![b'A'; n * width]);
        let nulls = nullable.then(|| (0..n).map(|i| i % 3 != 0).collect());
        let input = FixedSizeBinaryArray::new(width as i32, bytes, nulls);
        for to in [
            DataType::Binary,
            DataType::LargeBinary,
            DataType::BinaryView,
        ] {
            timed(&format!("fixed-{width}-nulls-{nullable}"), &input, to);
        }
        let text = "z".repeat(width);
        let strings: LargeStringArray = (0..n)
            .map(|i| (!nullable || i % 3 != 0).then_some(text.as_str()))
            .collect();
        timed(
            &format!("text-{width}-nulls-{nullable}"),
            &strings,
            DataType::BinaryView,
        );
    }
}
