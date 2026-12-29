//! Local compatibility check. Copy into arrow-cast/examples in each saved tree.
#[allow(dead_code)]
#[path = "../src/base64.rs"]
mod subject;

use arrow_array::BinaryArray;
use base64::engine::general_purpose::{GeneralPurpose, STANDARD_NO_PAD};
use base64::engine::{DecodeEstimate, DecodeMetadata};
use base64::{DecodeSliceError, Engine};

// Base64 0.23.1 permits decode_slice to require the full conservative estimate.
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
        println!(
            "estimate={} supplied={}",
            estimate.decoded_len_estimate(),
            output.len()
        );
        if output.len() < estimate.decoded_len_estimate() {
            return Err(DecodeSliceError::OutputSliceTooSmall);
        }
        STANDARD_NO_PAD.internal_decode(input, output, estimate)
    }
}

fn main() {
    let input = BinaryArray::from_iter_values([b"!!!!".as_slice(), b"eA", b"????"]);
    let slice = input.slice(1, 1);
    let builtin = subject::b64_decode(&STANDARD_NO_PAD, &slice).unwrap();
    assert_eq!(builtin.value(0), b"x");
    println!("built-in x");
    match subject::b64_decode(&Strict, &slice) {
        Ok(values) => {
            assert_eq!(values.value(0), b"x");
            println!("strict x");
        }
        Err(err) => {
            assert!(err.to_string().contains("Output slice too small"));
            println!("strict rejected output capacity");
        }
    }
}
