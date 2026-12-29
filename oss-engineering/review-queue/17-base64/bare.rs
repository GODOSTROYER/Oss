//! Copy into arrow-cast/examples and run with one argument, base or after.
//! No padding, neighbouring rows or parent bytes can conceal an undersized workspace.
#[allow(dead_code)]
#[path = "../src/base64.rs"]
mod subject;

use arrow_array::{Array, GenericBinaryArray, OffsetSizeTrait};
use arrow_schema::ArrowError;
use base64::engine::general_purpose::{GeneralPurpose, STANDARD_NO_PAD};
use base64::engine::{DecodeEstimate, DecodeMetadata};
use base64::{DecodeSliceError, Engine};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

// Require the entire conservative estimate before reading any input symbol.
struct Strict(AtomicUsize);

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
        self.0.store(output.len(), Relaxed);
        assert_eq!(estimate.decoded_len_estimate(), 3);
        if output.len() < estimate.decoded_len_estimate() {
            return Err(DecodeSliceError::OutputSliceTooSmall);
        }
        STANDARD_NO_PAD.internal_decode(input, output, estimate)
    }
}

fn check<O: OffsetSizeTrait>(after: bool) {
    const BAD_LENGTH: &str = "DecodeError: Invalid input length: 1";
    const BAD_BITS: &str =
        "DecodeError: Invalid last symbol 0x42 ('B') at offset 1, decoded as 0b00000001.";
    for (text, malformed) in [
        ("eA", None),
        ("A", Some(BAD_LENGTH)),
        ("AB", Some(BAD_BITS)),
    ] {
        let input = GenericBinaryArray::<O>::from_iter_values([text.as_bytes()]);
        assert_eq!(input.len(), 1);
        assert_eq!(input.values().len(), text.len());
        assert_eq!(
            input.value_offsets(),
            &[O::usize_as(0), O::usize_as(text.len())]
        );
        let engine = Strict(AtomicUsize::new(0));
        let result = subject::b64_decode(&engine, &input);
        let supplied = engine.0.load(Relaxed);
        assert_eq!(supplied, if after { 3 } else { text.len() });
        let expected = if after {
            malformed
        } else {
            Some("Output slice too small")
        };
        let label = format!(
            "{} {text} physical={} estimate=3 supplied={supplied}",
            std::any::type_name::<O>(),
            input.values().len()
        );
        if let Some(reason) = expected {
            let error = result.unwrap_err();
            let message = format!("Failed to decode base64: {reason}");
            assert!(matches!(&error, ArrowError::InvalidArgumentError(text) if text == &message));
            assert_eq!(
                error.to_string(),
                format!("Invalid argument error: {message}")
            );
            println!("{label} {error}");
        } else {
            let decoded = result.unwrap();
            assert_eq!(decoded.value_offsets(), &[O::usize_as(0), O::usize_as(1)]);
            assert_eq!(decoded.value_data(), b"x");
            assert_eq!(decoded.nulls(), input.nulls());
            println!("{label} decoded x");
        }
    }
}

fn main() {
    let after = match std::env::args().nth(1).as_deref() {
        Some("base") => false,
        Some("after") => true,
        _ => panic!("pass base or after"),
    };
    check::<i32>(after);
    check::<i64>(after);
    println!("PASS strict one-slot widths=2 valid=2 malformed=4");
}
