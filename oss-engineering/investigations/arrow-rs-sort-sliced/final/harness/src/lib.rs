//! Shared input builders for the timing and allocation binaries. Everything is deterministic.
use std::sync::Arc;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer};
use arrow_schema::Field;

pub fn mix(x: u64) -> u64 {
    let z = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    let z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

#[derive(Clone, Copy)]
pub enum Child {
    /// Random i64
    Int,
    /// Random i64 with 10% nulls
    IntNulls,
    /// 0, 1, 2, ... (already sorted)
    IntSorted,
    /// Random booleans
    Bool,
    /// Random lower-case strings of the given length
    Str(usize),
}

pub fn child(kind: Child, len: usize) -> ArrayRef {
    child_salted(kind, len, 0)
}

/// Like [`child`], with different random content for every `salt`. Salt 0 is what `child`
/// returns. The sorted child does not depend on the salt.
pub fn child_salted(kind: Child, len: usize, salt: u64) -> ArrayRef {
    let mix = |x: u64| mix(x ^ (salt << 40));
    match kind {
        Child::Int => Arc::new(Int64Array::from_iter_values(
            (0..len).map(|i| mix(i as u64 + 1) as i64),
        )),
        Child::IntNulls => Arc::new(Int64Array::from_iter(
            (0..len).map(|i| (mix(i as u64) % 10 != 0).then_some(mix(i as u64 + 1) as i64)),
        )),
        Child::IntSorted => Arc::new(Int64Array::from_iter_values(0..len as i64)),
        Child::Bool => Arc::new(
            (0..len)
                .map(|i| Some(mix(i as u64 + 1) % 2 == 0))
                .collect::<BooleanArray>(),
        ),
        Child::Str(n) => Arc::new(StringArray::from_iter_values((0..len).map(|i| {
            let mut s = String::with_capacity(n);
            let mut x = mix(i as u64 + 1);
            while s.len() < n {
                s.push((b'a' + (x % 26) as u8) as char);
                x = mix(x);
            }
            s
        }))),
    }
}

/// A list array of `rows` rows. `len(i)` is the length of row `i`. With `null_rows`, 10% of
/// the rows are null; they keep their elements.
pub fn list(rows: usize, len: impl Fn(usize) -> usize, kind: Child, null_rows: bool) -> ListArray {
    list_salted(rows, len, kind, null_rows, 0)
}

/// Like [`list`], with different child values and null rows for every `salt`. The row
/// lengths are the same for every salt. Salt 0 is what `list` returns.
pub fn list_salted(
    rows: usize,
    len: impl Fn(usize) -> usize,
    kind: Child,
    null_rows: bool,
    salt: u64,
) -> ListArray {
    let offsets = OffsetBuffer::<i32>::from_lengths((0..rows).map(len));
    let values = child_salted(kind, offsets.last() as usize, salt);
    let field = Arc::new(Field::new_list_field(values.data_type().clone(), true));
    let nulls = null_rows.then(|| {
        NullBuffer::from_iter((0..rows).map(|i| mix((i as u64 + 9) ^ (salt << 40)) % 10 != 0))
    });
    ListArray::new(field, offsets, values, nulls)
}

pub fn random_len(i: usize) -> usize {
    (mix(i as u64 + 7) % 9) as usize
}

/// Like [`random_len`], with different lengths for every `salt`. Salt 0 is `random_len`.
pub fn random_len_salted(i: usize, salt: u64) -> usize {
    (mix((i as u64 + 7) ^ (salt << 40)) % 9) as usize
}

/// `rows` rows of `view` picked pseudo-randomly, as `take` returns them. The child is shared.
pub fn taken(view: &ListViewArray, rows: usize) -> ListViewArray {
    let n = view.len() as u64;
    let pick = |s: &[i32]| {
        (0..rows)
            .map(|i| s[(mix(i as u64 + 3) % n) as usize])
            .collect::<Vec<_>>()
    };
    ListViewArray::new(
        Arc::new(Field::new_list_field(view.values().data_type().clone(), true)),
        pick(view.offsets()).into(),
        pick(view.sizes()).into(),
        view.values().clone(),
        None,
    )
}
