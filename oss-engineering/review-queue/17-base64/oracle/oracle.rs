//! Copy into arrow-cast/examples to test the checkout's Base64 kernel.
use arrow_cast::base64 as subject;

use arrow_array::{Array, GenericBinaryArray, OffsetSizeTrait};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_schema::ArrowError;
use base64::engine::general_purpose::{
    GeneralPurpose, STANDARD, STANDARD_NO_PAD, URL_SAFE, URL_SAFE_NO_PAD,
};
use base64::engine::{DecodeEstimate, DecodeMetadata, DecodePaddingMode, GeneralPurposeConfig};
use base64::{DecodeSliceError, Engine};
use std::collections::BTreeMap;

// Stress the full estimate even on invalid rows, beyond the built-in engines’ needs.
struct Strict<'a>(&'a GeneralPurpose);

impl Engine for Strict<'_> {
    type Config = <GeneralPurpose as Engine>::Config;
    type DecodeEstimate = <GeneralPurpose as Engine>::DecodeEstimate;

    fn padding(&self) -> base64::alphabet::Symbol {
        self.0.padding()
    }
    fn config(&self) -> &Self::Config {
        self.0.config()
    }
    fn internal_encode(&self, input: &[u8], output: &mut [u8]) -> usize {
        self.0.internal_encode(input, output)
    }
    fn internal_decoded_len_estimate(&self, len: usize) -> Self::DecodeEstimate {
        self.0.internal_decoded_len_estimate(len)
    }
    fn internal_decode(
        &self,
        input: &[u8],
        out: &mut [u8],
        estimate: Self::DecodeEstimate,
    ) -> Result<DecodeMetadata, DecodeSliceError> {
        if out.len() < estimate.decoded_len_estimate() {
            return Err(DecodeSliceError::OutputSliceTooSmall);
        }
        self.0.internal_decode(input, out, estimate)
    }
}

type Row<'a> = (&'a [u8], bool);

#[derive(Clone, Copy)]
enum Layout {
    Direct,
    Tight,
    Guarded,
}

fn input<O: OffsetSizeTrait>(rows: &[Row], layout: Layout) -> GenericBinaryArray<O> {
    // Two sliced views start nine bits into the null bitmap. Tight adds no
    // spare bytes, so a retained parent cannot hide a short output slice.
    let guard: &[u8] = match layout {
        Layout::Guarded => b"!?",
        _ => b"",
    };
    let skip = if matches!(layout, Layout::Direct) {
        0
    } else {
        9
    };
    let mut parent = vec![(guard, false); skip];
    parent.extend_from_slice(rows);
    if skip != 0 {
        parent.push((guard, true));
    }
    let nulls = parent
        .iter()
        .any(|r| !r.1)
        .then(|| parent.iter().map(|r| r.1).collect());
    let data = GenericBinaryArray::<O>::new(
        OffsetBuffer::from_lengths(parent.iter().map(|r| r.0.len())),
        Buffer::from_vec(parent.iter().flat_map(|r| r.0.iter().copied()).collect()),
        nulls,
    );
    data.slice(skip, rows.len())
}

#[derive(Default)]
struct Counts {
    decoded: usize,
    errors: usize,
    short_valid: usize,
    short_bad: usize,
    gap: [usize; 3],
}

struct Trial<'a> {
    reference: &'a GeneralPurpose,
    strict: bool,
    variant: &'a str,
    counts: BTreeMap<&'static str, Counts>,
}

impl Trial<'_> {
    fn check<O: OffsetSizeTrait>(&mut self, family: &'static str, rows: &[Row], layout: Layout) {
        let data = input::<O>(rows, layout);
        let mut expected = Vec::new();
        let mut offsets = vec![O::usize_as(0)];
        let mut failure = None;
        let mut need = 0;
        // Use the original rows and the engine's allocating API, independently
        // of Arrow's iterator, null offsets and shared output buffer.
        for &(raw, valid) in rows {
            if valid {
                need = need.max(expected.len() + 3 * raw.len().div_ceil(4));
                match self.reference.decode(raw) {
                    Ok(bytes) => expected.extend(bytes),
                    Err(e) => {
                        failure = Some(format!(
                            "Failed to decode base64: {}",
                            DecodeSliceError::DecodeError(e)
                        ));
                        break;
                    }
                }
            }
            offsets.push(O::usize_as(expected.len()));
        }
        let raw = data.values().len();
        let rounded = 3 * raw.div_ceil(4);
        let gap = need.saturating_sub(rounded);
        assert!(gap <= 2 && (gap == 0 || rows.len() > 1));
        let n = self.counts.entry(family).or_default();
        n.gap[gap] += 1;
        let actual = if self.strict {
            subject::b64_decode(&Strict(self.reference), &data)
        } else {
            subject::b64_decode(self.reference, &data)
        };
        let short = matches!(&actual, Err(ArrowError::InvalidArgumentError(s))
            if s == "Failed to decode base64: Output slice too small");
        let available = match self.variant {
            "base" => raw,
            "pr" => rows.iter().filter(|r| r.1).map(|r| r.0.len()).sum(),
            "fixed" => rounded + if raw > 0 && rows.len() > 1 { 2 } else { 0 },
            "fixed-pr" => {
                let visible: usize = rows.iter().filter(|r| r.1).map(|r| r.0.len()).sum();
                3 * visible.div_ceil(4) + if visible > 0 && rows.len() > 1 { 2 } else { 0 }
            }
            _ => unreachable!(),
        };
        if self.strict {
            assert_eq!(
                short,
                need > available,
                "{family} {need} required, {available} modeled"
            );
        }
        if short {
            assert!(!self.variant.starts_with("fixed"));
            assert!(need > available);
            if failure.is_none() {
                n.short_valid += 1;
            } else {
                n.short_bad += 1;
            }
        } else if let Some(message) = failure {
            let error = actual.unwrap_err();
            assert!(matches!(&error, ArrowError::InvalidArgumentError(s) if s == &message));
            assert_eq!(
                error.to_string(),
                format!("Invalid argument error: {message}")
            );
            n.errors += 1;
        } else {
            let result = actual.unwrap();
            result.to_data().validate_full().unwrap();
            assert_eq!(result.nulls(), data.nulls());
            assert_eq!(result.value_offsets(), offsets);
            assert_eq!(&result.value_data()[..expected.len()], expected);
            if self.variant != "base" {
                assert_eq!(result.value_data(), expected);
            }
            n.decoded += 1;
        }
    }

    fn run<O: OffsetSizeTrait>(mut self, name: &str) {
        use Layout::*;
        let ref_engine = self.reference;
        let mut test = |family, rows: &[Row], layout| self.check::<O>(family, rows, layout);
        test("single", &[], Direct);
        test("single", &[(b"eA", true)], Direct);
        test("pair", &[(b"eA", true), (b"eA", true)], Direct);
        test("pair", &[(b"eHg", true), (b"A", true)], Direct);
        let chars = b"AB=!/_\xff";
        for len in 0..=4 {
            for mut i in 0..chars.len().pow(len) {
                let mut tail = vec![0; len as usize];
                for c in &mut tail {
                    *c = chars[i % chars.len()];
                    i /= chars.len();
                }
                let row = (tail.as_slice(), true);
                test("single", &[row], Direct);
                for p in [b"eA".as_slice(), b"eHg", b"Zm9v", b"Zm9vZg", b"Zm9vZm8"] {
                    test("pair", &[(p, true), row], Direct);
                }
                test("sliced", &[(b"", false), row], Tight);
                test(
                    "sliced",
                    &[(b"eA", true), (b"", false), (b"eHg", true), row],
                    Tight,
                );
                test(
                    "hidden",
                    &[(b"Zm9v", true), (b"\xff!", false), row, (b"???", true)],
                    Guarded,
                );
                test("hidden", &[(b"!", false), row], Guarded);
            }
        }
        for leading in 0..=4 {
            for byte in 0..=u8::MAX {
                let mut tail = vec![b'A'; leading];
                tail.push(byte);
                test("all_bytes", &[(b"Zm9v", true), (&tail, true)], Direct);
            }
        }
        for size in [
            0, 1, 2, 3, 15, 16, 17, 31, 32, 33, 47, 48, 49, 63, 64, 65, 255, 256, 257, 4095, 4096,
            4097,
        ] {
            let raw: Vec<u8> = (0..size).map(|i| (i * 47 + 233) as u8).collect();
            let encoded = ref_engine.encode(&raw);
            let row = (encoded.as_bytes(), true);
            test("lengths", &[row, row, row], Direct);
            test("lengths", &[row, (b"", false), (b"A", true)], Tight);
            test(
                "lengths",
                &[(b"!!", false), row, (b"AB!!", true), (b"?", true)],
                Guarded,
            );
        }
        let corpus: Vec<_> = (0..=64)
            .chain([255, 256, 257, 1024])
            .map(|n| {
                let bytes: Vec<u8> = (0..n).map(|i| (n * 41 + i * 17) as u8).collect();
                ref_engine.encode(bytes)
            })
            .collect();
        let valid: Vec<Row> = corpus.iter().map(|s| (s.as_bytes(), true)).collect();
        for &left in &valid {
            for &right in &valid {
                test("valid_pairs", &[left, right], Direct);
                test("valid_pairs", &[left, (b"", false), right], Tight);
            }
        }
        for &a in &valid[..8] {
            for &b in &valid[..8] {
                for &c in &valid[..8] {
                    test("valid_triples", &[a, b, c], Direct);
                }
            }
        }
        for len in [0_usize, 1, 2, 3, 8, 9, 31, 32, 127, 257, 4097] {
            for period in [1, 2, 31] {
                let mut rows: Vec<Row> = (0..len)
                    .map(|i| {
                        if !i.is_multiple_of(period) {
                            (b"\xff!".as_slice(), false)
                        } else {
                            (corpus[(i * 31 + 7) % corpus.len()].as_bytes(), true)
                        }
                    })
                    .collect();
                test("dense", &rows, Direct);
                test("dense", &rows, Guarded);
                if !rows.is_empty() {
                    let at = len / 2;
                    rows[at] = (b"!!", true);
                    test("dense", &rows, Direct);
                }
            }
            let hidden = vec![(b"\xff".as_slice(), false); len];
            test("nulls", &hidden, Tight);
            test("nulls", &hidden, Guarded);
        }
        let width = if O::IS_LARGE { 64 } else { 32 };
        let policy = if self.strict { "strict" } else { "builtin" };
        for (family, n) in self.counts {
            println!(
                "{},{width},{name},{policy},{family},{},{},{},{},{},{}",
                self.variant, n.decoded, n.errors, n.short_valid, n.short_bad, n.gap[1], n.gap[2]
            );
        }
    }
}

fn main() {
    let mode = std::env::args()
        .nth(1)
        .expect("base, pr, fixed or fixed-pr");
    let tolerant = GeneralPurpose::new(
        &base64::alphabet::STANDARD,
        GeneralPurposeConfig::new()
            .with_decode_padding_mode(DecodePaddingMode::Indifferent)
            .with_decode_allow_trailing_bits(true),
    );
    println!(
        "variant,width,engine,policy,family,decoded,first_error,short_valid,short_bad,gap1,gap2"
    );
    for (name, reference) in [
        ("standard", &STANDARD),
        ("unpadded", &STANDARD_NO_PAD),
        ("url", &URL_SAFE),
        ("url_unpadded", &URL_SAFE_NO_PAD),
        ("tolerant", &tolerant),
    ] {
        for strict in [false, true] {
            let trial = || Trial {
                reference,
                strict,
                variant: &mode,
                counts: BTreeMap::new(),
            };
            trial().run::<i32>(name);
            trial().run::<i64>(name);
        }
    }
}
