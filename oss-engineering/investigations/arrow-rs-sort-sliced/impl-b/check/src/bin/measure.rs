//! Bytes allocated (deterministic) and best time (indicative) of `sort_to_indices`.
//! Build it in `before` and `after` and compare the two outputs.
//! An argument keeps only the inputs whose name contains it.
use std::sync::Arc;

use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_ord::sort::sort_to_indices;
use arrow_schema::Field;
use arrow_select::take::take;
use sort_sliced_check::*;

#[global_allocator]
static A: Counting = Counting;

fn report(name: &str, a: &dyn Array, reps: usize) {
    if std::env::args().nth(1).is_some_and(|f| !name.contains(&f)) {
        return;
    }
    // Small inputs: time a batch, report one call
    let inner = (20_000 / a.len().max(1)).clamp(1, 2_000);
    let sort = || sort_to_indices(a, None, None).unwrap();
    let b = bytes(sort);
    assert_eq!(b, bytes(sort));
    let t = best(reps, || (0..inner).for_each(|_| drop(std::hint::black_box(sort())))) / inner as f64;
    println!("{name}\t{}\t{b}\t{t:.2}", a.len());
}

fn field(c: &ArrayRef) -> Arc<Field> {
    Arc::new(Field::new_list_field(c.data_type().clone(), true))
}

fn list(lens: &[usize], c: &ArrayRef, nulls: Option<NullBuffer>) -> ListArray {
    ListArray::new(field(c), OffsetBuffer::from_lengths(lens.iter().copied()), c.clone(), nulls)
}

fn view(l: &ListArray) -> ListViewArray {
    let sizes: ScalarBuffer<i32> = l.offsets().lengths().map(|x| x as i32).collect();
    ListViewArray::new(field(l.values()), l.offsets().inner().slice(0, l.len()), sizes, l.values().clone(), l.nulls().cloned())
}

fn main() {
    let r = &mut Rng(42);
    const N: usize = 1 << 18;
    let child = |ty: &str, n: usize, r: &mut Rng| -> ArrayRef {
        match ty {
            "i64" => Arc::new(Int64Array::from_iter_values((0..n).map(|_| r.next() as i64))),
            "i64 constant" => Arc::new(Int64Array::from(vec![7; n])),
            "i64 sorted" => Arc::new(Int64Array::from_iter_values(0..n as i64)),
            "bool" => Arc::new(BooleanArray::from_iter((0..n).map(|_| Some(r.below(2) == 0)))),
            "utf8" => Arc::new(StringArray::from_iter_values((0..n).map(|_| format!("{:016x}", r.next())))),
            "view" => Arc::new(StringViewArray::from_iter_values((0..n).map(|_| format!("{:016x}", r.next())))),
            _ => unreachable!(),
        }
    };
    println!("input\trows\tbytes\tus");
    // Referenced part of a large parent
    for ty in ["i64", "bool", "utf8", "view"] {
        let lens: Vec<usize> = (0..N).map(|_| r.below(8)).collect();
        let c = child(ty, lens.iter().sum(), r);
        let l = list(&lens, &c, None);
        let v = view(&l);
        report(&format!("List<{ty}> 4096-row slice"), &l.slice(N / 2, 4096), 15);
        report(&format!("ListView<{ty}> 4096-row slice"), &v.slice(N / 2, 4096), 15);
        for sel in [1, 2, 3, 16, 64, 256] {
            let idx = UInt32Array::from_iter_values((0..N / sel).map(|_| r.below(N) as u32));
            report(&format!("ListView<{ty}> take 1/{sel}"), &take(&v, &idx, None).unwrap(), 7);
        }
        for pct in [50usize, 60, 90, 99] {
            let nb = NullBuffer::from_iter((0..1 << 14).map(|_| r.below(100) >= pct));
            let own = l.slice(0, 1 << 14);
            let c = own.values().slice(0, own.offsets().last().to_owned() as usize);
            report(&format!("List<{ty}> unsliced, {pct}% null rows hiding values"), &list(&lens[..1 << 14], &c, Some(nb)), 15);
        }
    }
    // Nothing to gain: every child value is used
    for ty in ["i64", "i64 constant", "i64 sorted", "bool", "utf8", "view"] {
        for (shape, max) in [("len 0-7", 8), ("len 1", 0), ("len 0-63", 64)] {
            for n in [1, 8, 64, 4096, 1 << 16] {
                let lens: Vec<usize> = (0..n).map(|_| if max == 0 { 1 } else { r.below(max) }).collect();
                let l = list(&lens, &child(ty, lens.iter().sum(), r), None);
                report(&format!("full List<{ty}> {shape}"), &l, 25);
                report(&format!("full ListView<{ty}> {shape}"), &view(&l), 25);
            }
        }
    }
}
