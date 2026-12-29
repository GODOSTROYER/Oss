//! Local arrow-cast example. Timings are median microseconds per cast and drop
//! over five batches. "retained-" rows report Arrow's array memory size in bytes
//! after the inputs are dropped, including array headers and buffer capacities.
use arrow_array::{
    Array, ArrayRef, FixedSizeBinaryArray, LargeStringArray, builder::LargeStringBuilder,
    cast::AsArray,
};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_cast::cast;
use arrow_schema::DataType;
use rand::{RngExt, SeedableRng, rngs::StdRng};
use std::{hint::black_box, sync::Arc, time::Instant};

const ROWS: usize = 32_768;
const TARGETS: [DataType; 3] = [
    DataType::Binary,
    DataType::LargeBinary,
    DataType::BinaryView,
];

fn check(out: &dyn Array, to: &DataType, expected: &[Option<&[u8]>]) {
    assert_eq!(out.data_type(), to);
    assert_eq!(out.len(), expected.len());
    assert_eq!(
        out.null_count(),
        expected.iter().filter(|v| v.is_none()).count()
    );
    out.to_data().validate_full().unwrap();
    let wanted = expected.iter().copied();
    let bytes = || expected.iter().flatten().map(|v| v.len()).sum::<usize>();
    match to {
        DataType::Binary => {
            let a = out.as_binary::<i32>();
            assert!(a.iter().eq(wanted));
            assert_eq!(a.value_data().len(), bytes());
        }
        DataType::LargeBinary => {
            let a = out.as_binary::<i64>();
            assert!(a.iter().eq(wanted));
            assert_eq!(a.value_data().len(), bytes());
        }
        DataType::BinaryView => assert!(out.as_binary_view().iter().eq(wanted)),
        _ => unreachable!(),
    }
}

fn timed(label: &str, input: &dyn Array, to: DataType, expected: &[Option<&[u8]>]) {
    let run = || cast(black_box(input), &to).unwrap();
    check(run().as_ref(), &to, expected);
    let mut samples = [0.0; 5];
    for sample in &mut samples {
        let start = Instant::now();
        let mut count = 0;
        loop {
            drop(black_box(run()));
            count += 1;
            let elapsed = start.elapsed();
            if elapsed.as_millis() >= 18 {
                *sample = elapsed.as_secs_f64() * 1e6 / count as f64;
                break;
            }
        }
    }
    samples.sort_unstable_by(f64::total_cmp);
    println!("{label}-{to:?} {}", samples[2]);
}

fn fixed(label: &str, bytes: &[u8], valid: &[bool]) {
    let width = bytes.len() / valid.len();
    let nulls = valid
        .contains(&false)
        .then(|| valid.iter().copied().collect());
    let input = FixedSizeBinaryArray::new(width as i32, Buffer::from_slice_ref(bytes), nulls);
    let expected: Vec<_> = bytes
        .chunks_exact(width)
        .zip(valid)
        .map(|(v, &ok)| ok.then_some(v))
        .collect();
    for to in TARGETS {
        timed(label, &input, to, &expected);
    }
}

fn text(label: &str, rows: &[Option<&str>]) {
    // Make dense wide text eligible for reuse regardless of allocator growth.
    let bytes = rows.iter().flatten().map(|s| s.len()).sum();
    let mut builder = LargeStringBuilder::with_capacity(rows.len(), bytes);
    builder.extend(rows.iter().copied());
    let input = builder.finish();
    assert_eq!(input.values().len(), bytes);
    assert_eq!(input.values().capacity(), bytes);
    let expected: Vec<_> = rows.iter().map(|v| v.map(str::as_bytes)).collect();
    timed(label, &input, DataType::BinaryView, &expected);
}

fn retention(width: usize, len: usize, nullable: bool) {
    const LARGE: usize = 4 * 1024 * 1024;
    let values = [vec![b'a'; width], vec![b'b'; width], vec![b'c'; width]];
    let expected: Vec<_> = values[..len]
        .iter()
        .enumerate()
        .map(|(i, v)| (!nullable || i != 1).then_some(v.as_slice()))
        .collect();
    // Only the suffix outside the selection grows. Keep identical data, slice
    // offset, validity and output length, including physical bytes under nulls.
    for (size, rows) in [("small", 5), ("4MiB", LARGE / width)] {
        for (kind, to) in TARGETS
            .map(|to| ("fixed", to))
            .into_iter()
            .chain([("text", DataType::BinaryView)])
        {
            let mut data = vec![b'X'; rows * width];
            for (i, v) in values.iter().enumerate() {
                data[(i + 1) * width..(i + 2) * width].copy_from_slice(v);
            }
            let data = Buffer::from_vec(data);
            assert_eq!(data.capacity(), rows * width);
            let origin = data.data_ptr();
            let nulls = nullable.then(|| (0..rows).map(|i| i != 2).collect());
            let parent: ArrayRef = if kind == "fixed" {
                Arc::new(FixedSizeBinaryArray::new(width as i32, data, nulls))
            } else {
                let offsets = OffsetBuffer::from_repeated_length(width, rows);
                Arc::new(LargeStringArray::new(offsets, data, nulls))
            };
            let slice = parent.slice(1, len);
            let out = cast(&slice, &to).unwrap();
            let shared = out
                .to_data()
                .buffers()
                .iter()
                .any(|b| b.data_ptr() == origin);
            drop((parent, slice));
            check(out.as_ref(), &to, &expected);
            let bytes = out.get_array_memory_size();
            if rows > 5 {
                assert_eq!(bytes >= LARGE, shared);
            }
            println!("retained-{kind}-{width}-rows-{len}-nulls-{nullable}-{size}-{to:?} {bytes}");
        }
    }
}

fn main() {
    for (width, nullable) in [(8, false), (128, false), (128, true)] {
        let valid: Vec<_> = (0..ROWS).map(|i| !nullable || i % 3 != 0).collect();
        fixed(
            &format!("fixed-{width}-nulls-{nullable}"),
            &vec![b'A'; ROWS * width],
            &valid,
        );
        let s = "z".repeat(width);
        let rows: Vec<_> = valid.iter().map(|&ok| ok.then_some(s.as_str())).collect();
        text(&format!("text-{width}-nulls-{nullable}"), &rows);
    }

    let mut rng = StdRng::seed_from_u64(22);
    let valid: Vec<_> = (0..ROWS).map(|_| rng.random_bool(2.0 / 3.0)).collect();
    for width in [8, 128] {
        let mut bytes = vec![0u8; ROWS * width];
        rng.fill(&mut bytes);
        fixed(&format!("fixed-{width}-random-nulls"), &bytes, &valid);
    }
    for width in [12, 13] {
        let bytes = vec![0x91; ROWS * width];
        let input = FixedSizeBinaryArray::new(width as i32, Buffer::from_slice_ref(&bytes), None);
        let expected: Vec<_> = bytes.chunks_exact(width).map(Some).collect();
        timed(
            &format!("fixed-{width}-nulls-false"),
            &input,
            DataType::BinaryView,
            &expected,
        );
    }
    let words: Vec<_> = (0..ROWS)
        .map(|i| {
            let length = rng.random_range(0..=25);
            if length < 2 {
                "x".repeat(length)
            } else {
                format!(
                    "é{}",
                    char::from(b'a' + (i % 26) as u8)
                        .to_string()
                        .repeat(length - 2)
                )
            }
        })
        .collect();
    for nullable in [false, true] {
        let rows: Vec<_> = words
            .iter()
            .zip(&valid)
            .map(|(s, &ok)| (!nullable || ok).then_some(s.as_str()))
            .collect();
        text(&format!("text-random-length-nulls-{nullable}"), &rows);
    }

    let zero = FixedSizeBinaryArray::try_new_with_len(0, Buffer::default(), None, 3).unwrap();
    for to in TARGETS {
        check(
            cast(&zero, &to).unwrap().as_ref(),
            &to,
            &[Some(b"".as_slice()); 3],
        );
    }
    for (width, len, nullable) in [
        (8, 3, false),
        (128, 3, false),
        (128, 3, true),
        (128, 0, false),
    ] {
        retention(width, len, nullable);
    }
}
