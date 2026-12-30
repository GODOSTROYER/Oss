//! Diagnostic driver. Compile as an arrow-cast example linked to request.o.
use arrow_array::{Array, BinaryArray};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_cast::base64::{BASE64_STANDARD, BASE64_STANDARD_NO_PAD, b64_decode};
use base64::Engine;
use std::{ffi::CString, hint::black_box, os::raw::c_char};

unsafe extern "C" {
    fn ir_running() -> i32;
    fn ir_begin();
    fn ir_end(label: *const c_char);
}

#[inline(never)]
fn decode(engine: &base64::engine::GeneralPurpose, data: &BinaryArray) -> BinaryArray {
    b64_decode(engine, data).unwrap()
}

fn main() {
    assert_ne!(unsafe { ir_running() }, 0);
    for (label, width, step) in [
        ("dense", 64, 1),
        ("mixed", 64, 2),
        ("sparse", 1024, 32),
        ("sliced", 256, 1),
        ("short", 2, 1),
        ("random", 0, 5),
    ] {
        let n = if label == "sparse" { 1024 } else { 4096 };
        let mut seed = 1729_u32;
        let mut raw = Vec::new();
        let mut valid = Vec::new();
        let engine = if label == "short" || label == "random" {
            &BASE64_STANDARD_NO_PAD
        } else {
            &BASE64_STANDARD
        };
        let mut lengths = Vec::new();
        for i in 0..n {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            let len = if label == "random" {
                let size = (seed >> 26) as usize;
                base64::encoded_len(size, false).unwrap()
            } else {
                width
            };
            lengths.push(len);
            raw.extend(std::iter::repeat_n(b'A', len));
            valid.push(if label == "random" {
                !seed.is_multiple_of(step)
            } else {
                i % step == 0
            });
        }
        let data = BinaryArray::new(
            OffsetBuffer::from_lengths(lengths),
            Buffer::from_vec(raw),
            (step != 1).then(|| valid.into()),
        );
        let data = if label == "sliced" {
            data.slice(2048, 8)
        } else {
            data
        };
        let sample = decode(engine, &data);
        sample.to_data().validate_full().unwrap();
        assert_eq!(sample.nulls(), data.nulls());
        for (got, input) in sample.iter().zip(&data) {
            assert_eq!(got, input.map(|v| engine.decode(v).unwrap()).as_deref());
        }
        let c = CString::new(label).unwrap();
        println!(
            "{label} {} {} {} {}",
            data.len(),
            data.null_count(),
            sample.value_offsets().last().unwrap(),
            sample.values().capacity()
        );
        // SAFETY: the C helpers only toggle Callgrind, and the label is
        // NUL-terminated and lives through the call.
        unsafe { ir_begin() }
        for _ in 0..4 {
            black_box(decode(black_box(engine), black_box(&data)));
        }
        unsafe { ir_end(c.as_ptr()) }
    }
}
