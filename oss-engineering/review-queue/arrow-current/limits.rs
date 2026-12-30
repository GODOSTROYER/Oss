// Supplement to the unchanged historical differential and timing harnesses.
// Compile only in disposable copies of the local timing harness.
use arrow_array::cast::AsArray;
use arrow_array::{Array, GenericListArray, Int64Array, OffsetSizeTrait};
use arrow_buffer::OffsetBuffer;
use arrow_ord::sort::{SortOptions, sort_to_indices};
use arrow_schema::{DataType, Field};
use arrow_select::minify::minify;
use sort_sliced_final_harness::{Child, child};
use std::hint::black_box;
use std::sync::Arc;
use std::time::{Duration, Instant};

const PARENT: usize = 1 << 18;
const START: usize = 1 << 17;
const ROWS: usize = 1 << 12;
const WIDTH: usize = 4;

fn edges<O: OffsetSizeTrait>() {
    // The child has its own offset. Ignore 99 and 98 at the two ends of
    // the parent, and retain a hidden value (2) in the null row.
    let child = Int64Array::from(vec![
        Some(-1),
        Some(99),
        Some(5),
        Some(2),
        Some(3),
        None,
        Some(3),
        None,
        Some(98),
        Some(-2),
    ]);
    let parent = GenericListArray::<O>::new(
        Arc::new(Field::new_list_field(DataType::Int64, true)),
        OffsetBuffer::from_lengths([1, 1, 0, 1, 2, 1, 1, 1]),
        Arc::new(child.slice(1, 8)),
        Some(vec![true, true, true, false, true, true, true, true].into()),
    );
    let list = parent.slice(1, 7).slice(0, 6);
    for (descending, nulls_first, expected) in [
        (false, true, [2, 1, 5, 4, 3, 0]),
        (false, false, [1, 4, 3, 0, 5, 2]),
        (true, true, [2, 5, 0, 3, 4, 1]),
        (true, false, [0, 3, 4, 5, 1, 2]),
    ] {
        let options = Some(SortOptions {
            descending,
            nulls_first,
        });
        for n in 0..=7 {
            let actual = sort_to_indices(&list, options, Some(n)).unwrap();
            assert_eq!(actual.values(), &expected[..n.min(6)]);
        }
        assert_eq!(
            sort_to_indices(&list, options, None).unwrap().values(),
            &expected
        );
    }
    let empty = list.slice(1, 1);
    assert_eq!(empty.offsets().first(), empty.offsets().last());
    assert_eq!(
        sort_to_indices(&empty, None, Some(1)).unwrap().values(),
        &[0]
    );
    assert_eq!(
        sort_to_indices(&list.slice(1, 0), None, None)
            .unwrap()
            .len(),
        0
    );
}

fn run<O: OffsetSizeTrait>(shape: &str, mode: &str) {
    let values = child(Child::Int, WIDTH * PARENT);
    let parent = GenericListArray::<O>::new(
        Arc::new(Field::new_list_field(DataType::Int64, true)),
        OffsetBuffer::from_lengths(std::iter::repeat_n(WIDTH, PARENT)),
        values,
        None,
    );
    let slice = parent.slice(START, ROWS);
    let compact = minify(&slice).unwrap();
    let compact = compact.as_list::<O>();
    assert_eq!(slice.values().len(), PARENT * WIDTH);
    assert_eq!(compact.values().len(), ROWS * WIDTH);
    let input = match shape {
        "slice" => &slice,
        "compact" => compact,
        _ => panic!("use slice or compact"),
    };
    if mode == "verify" {
        edges::<O>();
        let source = parent
            .values()
            .as_any()
            .downcast_ref::<Int64Array>()
            .unwrap();
        let row = |i: u32| {
            let start = (START + i as usize) * WIDTH;
            &source.values()[start..start + WIDTH]
        };
        let mut expected: Vec<u32> = (0..ROWS as u32).collect();
        expected.sort_unstable_by(|&a, &b| row(a).cmp(row(b)));
        assert!(expected.windows(2).all(|w| row(w[0]) < row(w[1])));
        for limit in [None, Some(0), Some(1), Some(17), Some(ROWS), Some(ROWS + 1)] {
            let ix = sort_to_indices(input, None, limit).unwrap();
            assert_eq!(ix.values(), &expected[..limit.unwrap_or(ROWS).min(ROWS)]);
        }
        println!("verified");
        return;
    }
    let limit = match mode {
        "all" => None,
        "1" => Some(1),
        _ => panic!("use verify, 1 or all"),
    };
    let call = || {
        black_box(sort_to_indices(black_box(input), None, limit).unwrap());
    };
    let t = Instant::now();
    let mut calls = 0_usize;
    while t.elapsed() < Duration::from_millis(200) {
        call();
        calls += 1;
    }
    let batch = (0.012 * calls as f64 / t.elapsed().as_secs_f64()).round() as usize;
    let batch = batch.max(1);
    for _ in 0..21 {
        let t = Instant::now();
        for _ in 0..batch {
            call();
        }
        println!("{batch}\t{}", t.elapsed().as_nanos());
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args[0].as_str() {
        "i32" => run::<i32>(&args[1], &args[2]),
        "i64" => run::<i64>(&args[1], &args[2]),
        _ => panic!("use i32 or i64"),
    }
}
