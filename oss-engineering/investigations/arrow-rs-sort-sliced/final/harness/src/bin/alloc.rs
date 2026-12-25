//! Bytes requested from the allocator by `sort_to_indices`. Deterministic: each case is run
//! three times and the last two must agree. Prints `case<TAB>bytes<TAB>allocations`.
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use arrow_array::*;
use arrow_buffer::OffsetBuffer;
use arrow_schema::Field;
use arrow_ord::sort::sort_to_indices;
use arrow_select::minify::minify;
use sort_sliced_final_harness::*;

struct Counting;
static BYTES: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);

// A realloc counts as an allocation of the new size.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size(), Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, new: usize) -> *mut u8 {
        BYTES.fetch_add(new, Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { System.realloc(p, l, new) }
    }
}
#[global_allocator]
static A: Counting = Counting;

fn report(name: &str, mut f: impl FnMut()) {
    let mut run = || {
        let (b, c) = (BYTES.load(Relaxed), CALLS.load(Relaxed));
        f();
        (BYTES.load(Relaxed) - b, CALLS.load(Relaxed) - c)
    };
    run();
    let n = run();
    assert_eq!(n, run(), "{name} is not deterministic");
    println!("{name}\t{}\t{}", n.0, n.1);
}

fn sort(a: &dyn Array) {
    black_box(sort_to_indices(a, None, None).unwrap());
}

fn main() {
    let (big, small) = (1usize << 18, 1usize << 12);
    for (name, kind) in [
        ("<i64>[0-8]", Child::Int),
        ("<i64>[0-8] 10% null elements", Child::IntNulls),
        ("<bool>[0-8]", Child::Bool),
        ("<utf8 16>[0-8]", Child::Str(16)),
    ] {
        let l = list(big, random_len, kind, false);
        let v = ListViewArray::from(l.clone());
        let ll = LargeListArray::new(
            Arc::new(Field::new_list_field(l.value_type(), true)),
            OffsetBuffer::<i64>::from_lengths((0..l.len()).map(|i| l.value_length(i) as usize)),
            l.values().clone(),
            None,
        );
        let ls = l.slice(big / 2, small);
        let lls = ll.slice(big / 2, small);
        let vs = v.slice(big / 2, small);
        report(&format!("List{name}, 2^12 rows of 2^18"), || sort(&ls));
        report(&format!("LargeList{name}, 2^12 rows of 2^18"), || sort(&lls));
        report(&format!("ListView{name}, 2^12 rows of 2^18"), || sort(&vs));
        let c = minify(&ls).unwrap();
        report(&format!("List{name}, the same 2^12 rows compact"), || sort(&c));
        report(
            &format!("List{name}, 2^12 rows of 2^18, minify then sort"),
            || sort(&minify(&ls).unwrap()),
        );
        report(&format!("List{name}, unsliced 2^18"), || sort(&l));
        report(&format!("ListView{name}, unsliced 2^18"), || sort(&v));
    }
    let v = ListViewArray::from(list(big, random_len, Child::Int, false));
    let spread = taken(&v, small);
    report("ListView<i64>[0-8], 2^12 rows taken from 2^18", || sort(&spread));

    // The whole array sorted in k equal slices
    let l = list(big, random_len, Child::Int, false);
    for k in [1usize, 8, 32, 128] {
        report(&format!("List<i64>[0-8], 2^18 rows as {k} slices"), || {
            for i in 0..k {
                sort(&l.slice(i * (big / k), big / k));
            }
        });
    }
}
