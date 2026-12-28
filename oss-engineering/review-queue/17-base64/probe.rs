use arrow_array::{Array, BinaryArray};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_cast::base64::{BASE64_STANDARD, b64_decode, b64_encode};
use std::{hint::black_box, time::Instant};

fn time<T>(name: &str, mut f: impl FnMut() -> T) {
    let t = Instant::now();
    let mut count = 0;
    while t.elapsed().as_millis() < 120 {
        black_box(f());
        count += 1;
    }
    println!("{name} {}", t.elapsed().as_secs_f64() * 1e6 / count as f64);
}

fn main() {
    let n = 4096;
    for (label, width, step) in [
        ("dense", 64, 1),
        ("mixed", 64, 2),
        ("sparse", 1024, 32),
        ("sliced", 256, 1),
    ] {
        let data = BinaryArray::new(
            OffsetBuffer::from_lengths(std::iter::repeat_n(width, n)),
            Buffer::from_vec(vec![b'A'; width * n]),
            (step != 1).then(|| (0..n).map(|i| i % step == 0).collect()),
        );
        let data = if label == "sliced" {
            data.slice(n / 2, 8)
        } else {
            data
        };
        let encode = || b64_encode(&BASE64_STANDARD, &data);
        let decode = || b64_decode(&BASE64_STANDARD, &data).unwrap();
        let encoded = encode();
        let decoded = decode();
        assert_eq!(
            b64_decode(&BASE64_STANDARD, &encoded.clone().into()).unwrap(),
            data
        );
        assert_eq!(decoded.null_count(), data.null_count());
        for v in decoded.iter().flatten() {
            assert_eq!(v, vec![0; 3 * width / 4]);
        }
        println!("{label}-encode-capacity {}", encoded.values().capacity());
        println!("{label}-decode-capacity {}", decoded.values().capacity());
        time(&format!("{label}-encode"), encode);
        time(&format!("{label}-decode"), decode);
    }
}
