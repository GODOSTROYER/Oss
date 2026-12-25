//! Wall-clock check of compact 2^12-row lists, the case where a fixed cost per row shows most.
//! Prints `case<TAB>best us` over many repetitions. Indicative only on a shared machine.
use std::hint::black_box;
use std::sync::Arc;
use std::time::Instant;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer};
use arrow_ord::sort::sort_to_indices;
use arrow_schema::{DataType, Field};

fn mix(x: u64) -> u64 {
    let z = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    let z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

fn main() {
    let n = 1usize << 12;
    let field = Arc::new(Field::new_list_field(DataType::Int64, true));
    for (name, fixed, with_nulls) in [("<i64>[4]", true, false), ("<i64>[0-8] nulls", false, true)]
    {
        let valid = |i: usize| !with_nulls || mix(i as u64 + 99) % 10 != 0;
        let len = |i: usize| match (valid(i), fixed) {
            (false, _) => 0,
            (true, true) => 4,
            (true, false) => (mix(i as u64 + 7) % 9) as usize,
        };
        let offsets = OffsetBuffer::<i32>::from_lengths((0..n).map(len));
        let child = (0..offsets.last() as u64)
            .map(|i| (!with_nulls || mix(i + 5) % 10 != 0).then_some(mix(i + 1) as i64));
        let child = Arc::new(Int64Array::from_iter(child));
        let nulls = with_nulls.then(|| NullBuffer::from_iter((0..n).map(valid)));
        let list = ListArray::new(field.clone(), offsets, child, nulls);
        let view = ListViewArray::from(list.clone());
        for (kind, a) in [("List", &list as &dyn Array), ("ListView", &view)] {
            let best = (0..3000)
                .map(|_| {
                    let t = Instant::now();
                    black_box(sort_to_indices(a, None, None).unwrap());
                    t.elapsed().as_secs_f64() * 1e6
                })
                .fold(f64::MAX, f64::min);
            println!("{kind}{name}\t{best:.1}");
        }
    }
}
