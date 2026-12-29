//! Copy into arrow-cast/examples and run with one argument, base or after.
//! Compare decoded values and complete public errors against the given engine.
#[allow(dead_code)]
#[path = "../src/base64.rs"]
mod subject;

use arrow_array::{Array, GenericBinaryArray, OffsetSizeTrait};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_schema::ArrowError;
use base64::engine::general_purpose::{GeneralPurpose, STANDARD, STANDARD_NO_PAD};
use base64::engine::{DecodeEstimate, DecodeMetadata};
use base64::{DecodeSliceError, Engine};

// Same conservative engine as strict.rs, without per-call diagnostic output.
struct Strict;

impl Engine for Strict {
    type Config = <GeneralPurpose as Engine>::Config;
    type DecodeEstimate = <GeneralPurpose as Engine>::DecodeEstimate;

    fn padding(&self) -> base64::alphabet::Symbol {
        STANDARD_NO_PAD.padding()
    }

    fn config(&self) -> &Self::Config {
        STANDARD_NO_PAD.config()
    }

    fn internal_encode(&self, input: &[u8], output: &mut [u8]) -> usize {
        STANDARD_NO_PAD.internal_encode(input, output)
    }

    fn internal_decoded_len_estimate(&self, len: usize) -> Self::DecodeEstimate {
        STANDARD_NO_PAD.internal_decoded_len_estimate(len)
    }

    fn internal_decode(
        &self,
        input: &[u8],
        output: &mut [u8],
        estimate: Self::DecodeEstimate,
    ) -> Result<DecodeMetadata, DecodeSliceError> {
        if output.len() < estimate.decoded_len_estimate() {
            return Err(DecodeSliceError::OutputSliceTooSmall);
        }
        STANDARD_NO_PAD.internal_decode(input, output, estimate)
    }
}

// Invalid payloads are hidden on both sides and in a null slot.
// Keep the null bitmap sliced so a zero-based validity lookup would fail.
fn window<O: OffsetSizeTrait>(rows: &[(&[u8], bool)]) -> GenericBinaryArray<O> {
    let mut parent: Vec<(&[u8], bool)> = vec![(b"!!!!", true)];
    parent.extend_from_slice(rows);
    parent.push((b"????", true));
    GenericBinaryArray::<O>::new(
        OffsetBuffer::from_lengths(parent.iter().map(|(v, _)| v.len())),
        Buffer::from_vec(parent.iter().flat_map(|(v, _)| v.iter().copied()).collect()),
        Some(parent.iter().map(|(_, valid)| *valid).collect()),
    )
    .slice(1, rows.len())
}

fn check<O: OffsetSizeTrait>(engine: &impl Engine, padded: bool, after: bool) {
    let x: &[u8] = if padded { b"eA==" } else { b"eA" };
    let xy: &[u8] = if padded { b"eHk=" } else { b"eHk" };
    let data = window::<O>(&[
        (b"!!!!", false),
        (x, true),
        (b"", true),
        (b"!!!!", false),
        (xy, true),
        (b"Zm9v", true),
    ]);
    for slice in [
        data.clone(),
        data.slice(1, 1),
        data.slice(3, 1),
        data.slice(2, 0),
    ] {
        let decoded = subject::b64_decode(engine, &slice).unwrap();
        decoded.to_data().validate_full().unwrap();
        assert_eq!(decoded.nulls(), slice.nulls());
        assert_eq!(decoded.len(), slice.len());
        let mut expected = Vec::new();
        let mut offsets = vec![O::usize_as(0)];
        for v in &slice {
            if let Some(v) = v {
                expected.extend(engine.decode(v).unwrap());
            }
            offsets.push(O::usize_as(expected.len()));
        }
        assert_eq!(decoded.value_offsets(), offsets.as_slice());
        assert_eq!(&decoded.value_data()[..expected.len()], expected);
        if after {
            assert_eq!(decoded.value_data(), expected);
        }
    }
    let bad_symbol: &[u8] = if padded { b"AB==" } else { b"AB" };
    let bad_padding: &[u8] = if padded { b"AA" } else { b"AA==" };
    for bad in [b"AA!A".as_slice(), b"A", bad_symbol, bad_padding] {
        // The first visible error follows a valid slot and a hidden invalid one.
        // A second invalid slot ensures the first error is returned.
        let input = window::<O>(&[
            (b"Zm9v", true),
            (b"!!!!", false),
            (bad, true),
            (b"????", true),
        ]);
        let reference = engine.decode_slice(bad, &mut [0; 16]).unwrap_err();
        assert!(matches!(reference, DecodeSliceError::DecodeError(_)));
        let error = subject::b64_decode(engine, &input).unwrap_err();
        let message = format!("Failed to decode base64: {reference}");
        assert!(matches!(&error, ArrowError::InvalidArgumentError(text) if text == &message));
        assert_eq!(
            error.to_string(),
            format!("Invalid argument error: {message}")
        );
        if !padded && std::mem::size_of::<O>() == 4 {
            println!("{error}");
        }
    }
}

fn width<O: OffsetSizeTrait>(after: bool) {
    check::<O>(&STANDARD, true, after);
    check::<O>(&STANDARD_NO_PAD, false, after);
    check::<O>(&Strict, false, after);
    // With no extra parent bytes, even the original output slice is too small.
    let bare = GenericBinaryArray::<O>::from_iter_values([b"eA"]);
    let result = subject::b64_decode(&Strict, &bare);
    if after {
        let decoded = result.unwrap();
        assert_eq!(decoded.value_data(), b"x");
        println!(
            "strict bare decoded x, capacity {}",
            decoded.values().capacity()
        );
    } else {
        let error = result.unwrap_err();
        assert_eq!(
            error.to_string(),
            "Invalid argument error: Failed to decode base64: Output slice too small"
        );
        println!("strict bare {error}");
    }
}

fn main() {
    let after = match std::env::args().nth(1).as_deref() {
        Some("base") => false,
        Some("after") => true,
        _ => panic!("pass base or after"),
    };
    width::<i32>(after);
    width::<i64>(after);
    println!("PASS widths=2 engines=3 visible_and_hidden=24 exact_errors=24 strict_bare=2");
}
