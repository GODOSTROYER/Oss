use arrow_array::{Array, Int64Array, ListArray};
use arrow_buffer::OffsetBuffer;
use arrow_ord::sort::sort_to_indices;
use arrow_schema::{DataType, Field};
use std::{sync::Arc, time::Instant};

fn main() {
    const ROWS: usize = 262_144;
    const SLICES: usize = 32;
    // Lists of 4 pseudo-random values
    let child = (0..ROWS as i64 * 4).map(|i| i.wrapping_mul(0x9E37_79B9_7F4A_7C15_u64 as i64));
    let child = Arc::new(Int64Array::from_iter_values(child));
    let field = Arc::new(Field::new("item", DataType::Int64, true));
    let offsets = OffsetBuffer::from_lengths(vec![4; ROWS]);
    let list = ListArray::new(field, offsets, child, None);

    let t = Instant::now();
    sort_to_indices(&list, None, None).unwrap();
    println!("whole array, 1 call: {:?}", t.elapsed());

    let rows = ROWS / SLICES;
    let t = Instant::now();
    for i in 0..SLICES {
        let slice = list.slice(i * rows, rows);
        // The slice shows rows * 4 child values but still carries all of them
        assert_eq!(slice.values().len(), ROWS * 4);
        sort_to_indices(&slice, None, None).unwrap();
    }
    println!("same rows, {SLICES} slices: {:?}", t.elapsed());
}
