//! Research prototypes only. NOT intended for submission.
use arrow_array::{Array, GenericBinaryArray, GenericStringArray, OffsetSizeTrait};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_cast::base64::Engine;
use arrow_schema::ArrowError;
use base64::engine::Config;

/// Decode, buffer sized to the array's own offset window (slice fix only).
pub fn decode_window<E: Engine, O: OffsetSizeTrait>(
    e: &E,
    a: &GenericBinaryArray<O>,
) -> Result<GenericBinaryArray<O>, ArrowError> {
    let o = a.offsets();
    decode_with(e, a, o.last().as_usize() - o.first().as_usize())
}

/// Decode, buffer sized to the encoded bytes of valid rows only.
pub fn decode_valid<E: Engine, O: OffsetSizeTrait>(
    e: &E,
    a: &GenericBinaryArray<O>,
) -> Result<GenericBinaryArray<O>, ArrowError> {
    let o = a.offsets();
    let len = match a.nulls().filter(|n| n.null_count() > 0) {
        None => o.last().as_usize() - o.first().as_usize(),
        Some(n) => n
            .valid_slices()
            .map(|(s, t)| o[t].as_usize() - o[s].as_usize())
            .sum(),
    };
    decode_with(e, a, len)
}

fn decode_with<E: Engine, O: OffsetSizeTrait>(
    e: &E,
    a: &GenericBinaryArray<O>,
    cap: usize,
) -> Result<GenericBinaryArray<O>, ArrowError> {
    let mut buffer = vec![0; cap];
    let mut offsets = Vec::with_capacity(a.len() + 1);
    offsets.push(O::usize_as(0));
    let mut offset = 0;
    for v in a {
        if let Some(v) = v {
            offset += e
                .decode_slice(v, &mut buffer[offset..])
                .map_err(|x| ArrowError::InvalidArgumentError(format!("Failed to decode base64: {x}")))?;
        }
        offsets.push(O::usize_as(offset));
    }
    GenericBinaryArray::try_new(
        OffsetBuffer::new(offsets.into()),
        Buffer::from_vec(buffer),
        a.nulls().cloned(),
    )
}

/// Encode, null rows get zero length and are not encoded.
pub fn encode_valid<E: Engine, O: OffsetSizeTrait>(
    e: &E,
    a: &GenericBinaryArray<O>,
) -> GenericStringArray<O> {
    let pad = e.config().encode_padding();
    let enc_len = |n: usize| base64::encoded_len(n, pad).unwrap();
    let o = a.offsets();
    let nulls = a.nulls().filter(|n| n.null_count() > 0);
    let offsets = OffsetBuffer::<O>::from_lengths((0..a.len()).map(|i| {
        if nulls.is_some_and(|n| n.is_null(i)) {
            0
        } else {
            enc_len(o[i + 1].as_usize() - o[i].as_usize())
        }
    }));
    let total = offsets.last().as_usize();
    let mut buffer = vec![0u8; total];
    let mut pos = 0;
    let mut one = |i: usize| pos += e.encode_slice(a.value(i), &mut buffer[pos..]).unwrap();
    match nulls {
        None => (0..a.len()).for_each(&mut one),
        Some(n) => n.valid_indices().for_each(&mut one),
    }
    assert_eq!(pos, total);
    GenericStringArray::try_new(offsets, Buffer::from_vec(buffer), a.nulls().cloned()).unwrap()
}
