//! Output child lengths in Int32 elements and mean microseconds per concat.
//! Prepare and validate each case outside the timed loop.
use arrow_array::{Array, Int32Array, ListViewArray, cast::AsArray};
use arrow_schema::{DataType, Field};
use arrow_select::concat::concat;
use rand::{RngExt, SeedableRng, rngs::StdRng};
use std::{hint::black_box, sync::Arc, time::Instant};

const N: usize = 65_536;
const CHILD: i32 = 4 * N as i32;

fn measure(name: &str, inputs: &[&dyn Array]) {
    let check = concat(inputs).unwrap();
    check.to_data().validate_full().unwrap();
    let mut start = 0;
    for &input in inputs {
        assert_eq!(check.slice(start, input.len()).as_ref(), input);
        start += input.len();
    }
    assert_eq!(check.len(), start);
    let output_len = check.as_list_view::<i32>().values().len();
    if let Some(pieces) = name.strip_prefix("slices-") {
        println!("child-{pieces} {output_len}");
    } else {
        println!("child-{name} {output_len}");
    }
    drop(check);
    let t = Instant::now();
    let mut count = 0;
    while count < 5 || t.elapsed().as_millis() < 100 {
        drop(black_box(concat(inputs).unwrap()));
        count += 1;
    }
    println!("{name} {}", t.elapsed().as_secs_f64() * 1e6 / count as f64);
}

fn sliced(name: &str, parent: &ListViewArray, pieces: usize) {
    assert_eq!(parent.len() % pieces, 0);
    let len = parent.len() / pieces;
    let parts: Vec<_> = (0..pieces).map(|i| parent.slice(i * len, len)).collect();
    let refs: Vec<_> = parts.iter().map(|p| p as &dyn Array).collect();
    measure(name, &refs);
}

fn random(full: bool) -> ListViewArray {
    let mut rng = StdRng::seed_from_u64(18);
    let mut offsets = Vec::with_capacity(N);
    let mut sizes = Vec::with_capacity(N);
    let mut valid = Vec::with_capacity(N);
    const ROWS: usize = N / 8;
    const SPAN: i32 = CHILD / 8;
    for i in 0..N {
        let start = (i / ROWS) as i32 * SPAN;
        let size = if rng.random_bool(0.5) {
            0
        } else {
            rng.random_range(1..=8)
        };
        let offset = rng.random_range(start..=start + SPAN - size);
        let is_valid = rng.random_bool(0.875);
        // Changing just two rows per slice forces its span to cover either
        // one eighth of the child or the entire child, despite empty rows.
        let row = match i % ROWS {
            1 => (if full { 0 } else { start }, 1, true),
            j if j == ROWS - 2 => (if full { CHILD } else { start + SPAN } - 1, 1, true),
            _ => (offset, size, is_valid),
        };
        offsets.push(row.0);
        sizes.push(row.1);
        valid.push(row.2);
    }
    let child = Int32Array::from_iter((0..CHILD).map(|i| rng.random_bool(0.875).then_some(i)));
    ListViewArray::new(
        Arc::new(Field::new_list_field(DataType::Int32, true)),
        offsets.into(),
        sizes.into(),
        Arc::new(child),
        Some(valid.into()),
    )
}

fn main() {
    let field = Arc::new(Field::new_list_field(DataType::Int32, true));
    let parent = ListViewArray::new(
        field.clone(),
        (0..N as i32).map(|x| 4 * x).collect(),
        vec![4; N].into(),
        Arc::new(Int32Array::from_iter_values(0..CHILD)),
        None,
    );
    for k in [2, 8, 32] {
        sliced(&format!("slices-{k}"), &parent, k);
    }
    measure("unsliced", &[&parent, &parent]);
    sliced("random-local-8", &random(false), 8);
    sliced("random-full-8", &random(true), 8);

    // Two compact full inputs with shuffled empty rows and singletons.
    // An empty final row defeats the contiguous last-view shortcut.
    let mut rng = StdRng::seed_from_u64(180);
    let mut len = 0;
    let mut offsets = Vec::new();
    let mut sizes = Vec::new();
    for i in 0..N / 2 {
        let size = i32::from(i + 1 < N / 2 && rng.random_bool(0.5));
        offsets.push(len);
        sizes.push(size);
        len += size;
    }
    let compact = ListViewArray::new(
        field,
        offsets.into(),
        sizes.into(),
        Arc::new(Int32Array::from_iter_values(0..len)),
        None,
    );
    measure("compact-mixed", &[&compact, &compact]);
}
