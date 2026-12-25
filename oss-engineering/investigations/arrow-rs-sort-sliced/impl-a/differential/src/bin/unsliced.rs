//! Wall-clock check of unsliced inputs where the extra ListView pass is the largest share of the
//! work. Prints `case<TAB>best ms`. Indicative only on a shared machine.
use std::hint::black_box;
use std::sync::Arc;
use std::time::Instant;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer};
use arrow_ord::sort::sort_to_indices;
use arrow_schema::Field;

fn mix(x: u64) -> u64 {
    let z = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    let z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

fn main() {
    let n = 1usize << 18;
    let int = |len: i32| -> ArrayRef {
        Arc::new(Int64Array::from_iter_values(
            (0..len).map(|i| mix(i as u64 + 1) as i64),
        ))
    };
    let int_nulls = |len: i32| -> ArrayRef {
        Arc::new(Int64Array::from_iter((0..len).map(|i| {
            (mix(i as u64) % 10 != 0).then_some(mix(i as u64 + 1) as i64)
        })))
    };
    let boolean = |len: i32| -> ArrayRef {
        Arc::new(
            (0..len)
                .map(|i| Some(mix(i as u64 + 1) % 2 == 0))
                .collect::<BooleanArray>(),
        )
    };
    let random = |i: usize| (mix(i as u64 + 7) % 9) as usize;
    type Child<'a> = &'a dyn Fn(i32) -> ArrayRef;
    let cases: [(&str, &dyn Fn(usize) -> usize, Child, bool); 5] = [
        ("<i64>, all rows empty", &|_| 0, &int, false),
        ("<bool>[1]", &|_| 1, &boolean, false),
        ("<i64>[0-8]", &random, &int, false),
        ("<i64>[0-8], 10% null elements", &random, &int_nulls, false),
        ("<i64>[0-8], 90% null rows", &random, &int, true),
    ];
    for (name, len, child, null_rows) in cases {
        let offsets = OffsetBuffer::<i32>::from_lengths((0..n).map(len));
        let child = child(offsets.last());
        let field = Arc::new(Field::new_list_field(child.data_type().clone(), true));
        let nulls =
            null_rows.then(|| NullBuffer::from_iter((0..n).map(|i| mix(i as u64 + 9) % 10 == 0)));
        let list = ListArray::new(field, offsets, child, nulls);
        let view = ListViewArray::from(list.clone());
        for (kind, a) in [("List", &list as &dyn Array), ("ListView", &view)] {
            let best = (0..15)
                .map(|_| {
                    let t = Instant::now();
                    black_box(sort_to_indices(a, None, None).unwrap());
                    t.elapsed().as_secs_f64() * 1e3
                })
                .fold(f64::MAX, f64::min);
            println!("{kind}{name}\t{best:.3}");
        }
    }
}
