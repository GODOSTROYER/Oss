use arrow_array::{Array, Int32Array, ListViewArray, cast::AsArray};
use arrow_schema::{DataType, Field};
use arrow_select::concat::concat;
use std::{hint::black_box, sync::Arc, time::Instant};

fn main() {
    let n = 65536_i32;
    let field = Arc::new(Field::new_list_field(DataType::Int32, true));
    let parent = ListViewArray::new(
        field,
        (0..n).map(|x| 4 * x).collect(),
        vec![4; n as usize].into(),
        Arc::new(Int32Array::from_iter_values(0..4 * n)),
        None,
    );
    for pieces in [2usize, 8, 32] {
        let len = n as usize / pieces;
        let slices: Vec<_> = (0..pieces).map(|i| parent.slice(i * len, len)).collect();
        let refs: Vec<&dyn Array> = slices.iter().map(|s| s as &dyn Array).collect();
        let check = concat(&refs).unwrap();
        assert_eq!(check.as_ref(), &parent as &dyn Array);
        let output_len = check.as_list_view::<i32>().values().len();
        println!("child-{pieces} {output_len}");
        let t = Instant::now();
        let mut count = 0;
        while t.elapsed().as_millis() < 100 {
            black_box(concat(&refs).unwrap());
            count += 1;
        }
        println!(
            "slices-{pieces} {}",
            t.elapsed().as_secs_f64() * 1e6 / count as f64
        );
    }
    let start = Instant::now();
    let mut count = 0;
    while start.elapsed().as_millis() < 100 {
        black_box(concat(&[&parent, &parent]).unwrap());
        count += 1;
    }
    println!(
        "unsliced {}",
        start.elapsed().as_secs_f64() * 1e6 / count as f64
    );
}
