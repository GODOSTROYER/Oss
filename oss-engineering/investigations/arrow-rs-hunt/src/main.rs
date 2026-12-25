//! Deterministic slice-proportionality harness.
//! Usage: arrow-rs-hunt <case|all>
//! For each case: one N-row array processed whole, then as k equal slices.
//! `bytes` = total bytes requested from the global allocator (deterministic);
//! times are the minimum of REPS runs and only indicative.
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::Instant;

use arrow_array::builder::*;
use arrow_array::cast::AsArray;
use arrow_array::types::*;
use arrow_array::*;
use arrow_buffer::{NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_schema::{DataType, Field, Schema, SortOptions, UnionFields};
use arrow_select::coalesce::BatchCoalescer;
use arrow_select::concat::concat;
use arrow_select::take::take;

struct Counting;
static BYTES: AtomicU64 = AtomicU64::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        BYTES.fetch_add(n.saturating_sub(l.size()) as u64, Relaxed);
        unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static A: Counting = Counting;

const REPS: usize = 3;

/// (bytes, millis)
fn measure<R>(mut f: impl FnMut() -> R) -> (u64, f64) {
    let mut best = f64::MAX;
    let mut bytes = 0;
    for _ in 0..REPS {
        let b0 = BYTES.load(Relaxed);
        let t = Instant::now();
        let r = black_box(f());
        best = best.min(t.elapsed().as_secs_f64() * 1e3);
        bytes = BYTES.load(Relaxed) - b0;
        drop(r);
    }
    (bytes, best)
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
}

fn slices(a: &ArrayRef, k: usize) -> Vec<ArrayRef> {
    let n = a.len();
    (0..k).map(|i| a.slice(i * n / k, (i + 1) * n / k - i * n / k)).collect()
}

fn header(case: &str) {
    println!("\n## {case}");
    println!("| N rows | k slices | bytes | bytes vs k=1 | ms (indicative) | ms vs k=1 |");
    println!("|---:|---:|---:|---:|---:|---:|");
}

/// Apply `op` to every one of k slices, for several (N, k).
fn sweep(case: &str, make: impl Fn(usize) -> ArrayRef, op: impl Fn(&ArrayRef)) {
    header(case);
    for n in [65_536usize, 262_144] {
        let a = make(n);
        let mut base = (0, 0.0);
        for k in [1usize, 8, 32, 128] {
            let s = slices(&a, k);
            let m = measure(|| s.iter().for_each(&op));
            if k == 1 {
                base = m;
            }
            println!(
                "| {n} | {k} | {} | {:.2}x | {:.3} | {:.2}x |",
                m.0, m.0 as f64 / base.0.max(1) as f64, m.1, m.1 / base.1
            );
        }
    }
}

const PER: usize = 4;
fn child(n: usize) -> ArrayRef {
    let mut r = Rng(0x9E3779B97F4A7C15);
    Arc::new(Int64Array::from_iter_values((0..n).map(|_| r.next() as i64)))
}
fn item() -> Arc<Field> {
    Arc::new(Field::new("item", DataType::Int64, true))
}
fn list(n: usize) -> ArrayRef {
    Arc::new(ListArray::new(item(), OffsetBuffer::from_repeated_length(PER, n), child(n * PER), None))
}
fn list_view(n: usize) -> ArrayRef {
    let o: ScalarBuffer<i32> = (0..n).map(|i| (i * PER) as i32).collect();
    let s: ScalarBuffer<i32> = (0..n).map(|_| PER as i32).collect();
    Arc::new(ListViewArray::new(item(), o, s, child(n * PER), None))
}
fn fsl(n: usize) -> ArrayRef {
    Arc::new(FixedSizeListArray::new(item(), PER as i32, child(n * PER), None))
}
fn strings(n: usize) -> impl Iterator<Item = String> {
    let mut r = Rng(0xDEADBEEFCAFEF00D);
    (0..n).map(move |_| format!("value-{:020}", r.next()))
}
/// n rows over a dictionary with n/2 distinct values
fn dict_utf8(n: usize) -> ArrayRef {
    let mut r = Rng(77);
    let d = (n / 2) as u64;
    let keys = Int32Array::from_iter_values((0..n).map(|_| (r.next() % d) as i32));
    Arc::new(DictionaryArray::new(keys, Arc::new(StringArray::from_iter_values(strings(n / 2)))))
}
fn union(n: usize, dense: bool) -> ArrayRef {
    let fields = UnionFields::try_new(
        [0, 1],
        [Field::new("a", DataType::Int64, true), Field::new("b", DataType::Utf8, true)],
    ).unwrap();
    let ids: ScalarBuffer<i8> = (0..n).map(|i| (i % 2) as i8).collect();
    let (len, off) = if dense {
        (n / 2, Some((0..n).map(|i| (i / 2) as i32).collect::<ScalarBuffer<i32>>()))
    } else {
        (n, None)
    };
    let c: Vec<ArrayRef> = vec![child(len), Arc::new(StringArray::from_iter_values(strings(len)))];
    Arc::new(UnionArray::try_new(fields, ids, off, c).unwrap())
}

fn sort_cases() {
    let op = |a: &ArrayRef| {
        black_box(arrow_ord::sort::sort_to_indices(a, Some(SortOptions::default()), None).unwrap());
    };
    sweep("sort_to_indices List<Int64> (4 per row)", list, op);
    sweep("sort_to_indices ListView<Int64>", list_view, op);
    sweep("sort_to_indices FixedSizeList<Int64,4>", fsl, op);
    sweep("sort_to_indices Dictionary<Int32,Utf8> (N/2 values)", dict_utf8, op);
    sweep("CONTROL sort_to_indices Int64", child, op);
}

/// DataFusion PartialSortExec::sort_multiple_prefixes: one 8192-row batch, one
/// lexsort_to_indices call per prefix group on a slice of the single suffix column.
fn partial_sort_cases() {
    use arrow_ord::sort::{SortColumn, lexsort_to_indices};
    println!("\n## partial-sort pattern: one 8192-row batch, P prefix groups, lexsort_to_indices(slice) per group");
    println!("| suffix column | P groups | bytes | bytes vs P=1 | ms (indicative) | ms vs P=1 |");
    println!("|---|---:|---:|---:|---:|---:|");
    let n = 8192;
    for (name, a) in [
        ("List<Int64>", list(n)),
        ("Dictionary<Int32,Utf8> 4096 values", dict_utf8(n)),
        ("CONTROL Int64", child(n)),
        ("CONTROL Utf8", Arc::new(StringArray::from_iter_values(strings(n))) as ArrayRef),
    ] {
        let mut base = (0, 0.0);
        for p in [1usize, 16, 128, 1024] {
            let m = measure(|| {
                for s in slices(&a, p) {
                    black_box(lexsort_to_indices(&[SortColumn { values: s, options: None }], None).unwrap());
                }
            });
            if p == 1 { base = m; }
            println!("| {name} | {p} | {} | {:.2}x | {:.3} | {:.2}x |", m.0, m.0 as f64 / base.0 as f64, m.1, m.1 / base.1);
        }
    }
    // one 8192-row batch whose dictionary has D values (Parquet row-group dictionary)
    println!("\n## sort_to_indices of ONE 8192-row Dictionary<Int32,Utf8> batch, dictionary of D distinct values");
    println!("| D values | dict: bytes | dict: ms | Utf8 same rows: bytes | Utf8: ms | RowConverter+sort on dict: ms |");
    println!("|---:|---:|---:|---:|---:|---:|");
    for d in [1024usize, 8192, 65_536, 262_144, 1_048_576] {
        let mut r = Rng(99);
        let keys = Int32Array::from_iter_values((0..n).map(|_| (r.next() % d as u64) as i32));
        let a: ArrayRef = Arc::new(DictionaryArray::new(keys, Arc::new(StringArray::from_iter_values(strings(d)))));
        let u = arrow_cast::cast(&a, &DataType::Utf8).unwrap();
        let m = measure(|| arrow_ord::sort::sort_to_indices(&a, None, None).unwrap());
        let c = measure(|| arrow_ord::sort::sort_to_indices(&u, None, None).unwrap());
        let w = measure(|| {
            let c = arrow_row::RowConverter::new(vec![arrow_row::SortField::new(a.data_type().clone())]).unwrap();
            let rows = c.convert_columns(std::slice::from_ref(&a)).unwrap();
            let mut v: Vec<_> = rows.iter().enumerate().collect();
            v.sort_unstable_by(|x, y| x.1.cmp(&y.1));
            v.len()
        });
        println!("| {d} | {} | {:.3} | {} | {:.3} | {:.3} |", m.0, m.1, c.0, c.1, w.1);
    }
}

fn concat_cases() {
    // concat the k slices of one array back together
    for (name, make) in [("ListView", list_view as fn(usize) -> ArrayRef), ("CONTROL List", list)] {
        header(&format!("concat(k slices of one {name}<Int64>)"));
        for n in [65_536usize, 262_144] {
            let a = make(n);
            let mut base = (0, 0.0);
            for k in [2usize, 8, 32, 128] {
                let s = slices(&a, k);
                let refs: Vec<&dyn Array> = s.iter().map(|x| x.as_ref()).collect();
                let m = measure(|| concat(&refs).unwrap());
                if k == 2 { base = m; }
                let out = concat(&refs).unwrap();
                let cl = match out.data_type() {
                    DataType::ListView(_) => out.as_list_view::<i32>().values().len(),
                    _ => out.as_list::<i32>().values().len(),
                };
                println!("| {n} | {k} | {} | {:.2}x (vs k=2) | {:.3} | {:.2}x | out child len {cl} (visible {})",
                    m.0, m.0 as f64 / base.0 as f64, m.1, m.1 / base.1, n * PER);
            }
        }
    }
    // hash repartition: B input batches, each taken into P partitions, coalesced per partition
    for (name, make) in [("ListView", list_view as fn(usize) -> ArrayRef), ("CONTROL List", list)] {
        println!("\n## repartition: 32 batches x 8192 rows, take into P partitions, BatchCoalescer(8192) per partition, {name}");
        println!("| P | bytes | ms (indicative) | output child values | visible child values |");
        println!("|---:|---:|---:|---:|---:|");
        for p in [1usize, 4, 16, 64] {
            let schema = Arc::new(Schema::new(vec![Field::new("l", make(1).data_type().clone(), true)]));
            let inputs: Vec<ArrayRef> = (0..32).map(|_| make(8192)).collect();
            let idx: Vec<UInt32Array> = (0..p)
                .map(|q| UInt32Array::from_iter_values((0..8192u32).filter(|i| (i.wrapping_mul(2654435761) >> 16) as usize % p == q)))
                .collect();
            let run = || {
                let mut child_len = 0usize;
                for ix in &idx {
                    let mut c = BatchCoalescer::new(schema.clone(), 8192);
                    let mut drain = |c: &mut BatchCoalescer| while let Some(b) = c.next_completed_batch() {
                        child_len += match b.column(0).data_type() {
                            DataType::ListView(_) => b.column(0).as_list_view::<i32>().values().len(),
                            _ => b.column(0).as_list::<i32>().values().len(),
                        };
                    };
                    for a in &inputs {
                        let t = take(a, ix, None).unwrap();
                        c.push_batch(RecordBatch::try_new(schema.clone(), vec![t]).unwrap()).unwrap();
                        drain(&mut c);
                    }
                    c.finish_buffered_batch().unwrap();
                    drain(&mut c);
                }
                child_len
            };
            let m = measure(run);
            println!("| {p} | {} | {:.2} | {} | {} |", m.0, m.1, run(), 32 * 8192 * PER);
        }
    }
}

fn ipc_cases() {
    for (name, make) in [
        ("ListView<Int64>", list_view as fn(usize) -> ArrayRef),
        ("CONTROL List<Int64>", list),
        ("Union dense", |n| union(n, true)),
        ("CONTROL Union sparse", |n| union(n, false)),
    ] {
        println!("\n## IPC StreamWriter: {name}, k slices of one array as k batches");
        println!("| N | k | stream bytes | vs k=1 | ms (indicative) |");
        println!("|---:|---:|---:|---:|---:|");
        for n in [65_536usize, 262_144] {
            let a = make(n);
            let schema = Arc::new(Schema::new(vec![Field::new("c", a.data_type().clone(), true)]));
            let mut base = 0;
            for k in [1usize, 8, 32] {
                let bs: Vec<_> = slices(&a, k).into_iter()
                    .map(|s| RecordBatch::try_new(schema.clone(), vec![s]).unwrap()).collect();
                let mut sz = 0;
                let m = measure(|| {
                    let mut w = arrow_ipc::writer::StreamWriter::try_new(Vec::new(), &schema).unwrap();
                    for b in &bs { w.write(b).unwrap(); }
                    sz = w.into_inner().unwrap().len();
                });
                if k == 1 { base = sz; }
                println!("| {n} | {k} | {sz} | {:.2}x | {:.2} |", sz as f64 / base as f64, m.1);
            }
        }
    }
}

fn ree(n: usize, run: usize, seed: i64) -> ArrayRef {
    let m = n / run;
    let ends = Int32Array::from_iter_values((1..=m).map(|i| (i * run) as i32));
    let vals = Int64Array::from_iter_values((0..m).map(|i| i as i64 * seed));
    Arc::new(RunArray::<Int32Type>::try_new(&ends, &vals).unwrap())
}

fn ree_cases() {
    println!("\n## zip(mask, a, b) with alternating 8-row mask, time scaling in N");
    println!("| type | N | ms (indicative) | x vs previous N (N doubles) |");
    println!("|---|---:|---:|---:|");
    for (name, f) in [
        ("REE<Int32,Int64> run=4", (|n| (ree(n, 4, 3), ree(n, 4, 5))) as fn(usize) -> (ArrayRef, ArrayRef)),
        ("CONTROL List<Int64>", |n| (list(n), list(n))),
    ] {
        let mut prev = 0.0;
        for n in [8192usize, 16384, 32768, 65536, 131072] {
            let (a, b) = f(n);
            let mask = BooleanArray::from_iter((0..n).map(|i| Some((i / 8) % 2 == 0)));
            let m = measure(|| {
                let (a, b): (&dyn Datum, &dyn Datum) = (&a, &b);
                arrow_select::zip::zip(&mask, a, b).unwrap()
            });
            println!("| {name} | {n} | {:.3} | {:.2} |", m.1, if prev > 0.0 { m.1 / prev } else { 0.0 });
            prev = m.1;
        }
    }
}

fn cast_cases() {
    println!("\n## redundant copies in cast (single array)");
    println!("| cast | N | bytes | ms (indicative) |");
    println!("|---|---:|---:|---:|");
    for n in [65_536usize, 262_144] {
        let u: ArrayRef = Arc::new(StringArray::from_iter_values(strings(n)));
        let l: ArrayRef = Arc::new(LargeStringArray::from_iter_values(strings(n)));
        let mut fb = FixedSizeBinaryBuilder::with_capacity(n, 16);
        for i in 0..n { fb.append_value((i as u128).to_le_bytes()).unwrap(); }
        let f: ArrayRef = Arc::new(fb.finish());
        for (a, t) in [
            (&l, DataType::BinaryView), (&u, DataType::BinaryView), (&l, DataType::Utf8View),
            (&f, DataType::Binary), (&f, DataType::LargeBinary), (&f, DataType::BinaryView),
        ] {
            let m = measure(|| arrow_cast::cast(a, &t).unwrap());
            println!("| {} -> {t} | {n} | {} | {:.3} |", a.data_type(), m.0, m.1);
        }
    }
}

fn dict_cases() {
    sweep("cast Dictionary<Int32,Utf8> -> Utf8 (N/2 values)", dict_utf8, |a| {
        black_box(arrow_cast::cast(a, &DataType::Utf8).unwrap());
    });
    sweep("cast Dictionary<Int32,Utf8> -> Dictionary<Int32,Utf8View>", dict_utf8, |a| {
        let t = DataType::Dictionary(DataType::Int32.into(), DataType::Utf8View.into());
        black_box(arrow_cast::cast(a, &t).unwrap());
    });
    let pat = StringArray::new_scalar("%99%1%");
    sweep("like scalar on Dictionary<Int32,Utf8>", dict_utf8, |a| {
        black_box(arrow_string::like::like(a, &pat).unwrap());
    });
    let needle = StringArray::new_scalar("value-1");
    sweep("cmp::eq scalar on Dictionary<Int32,Utf8>", dict_utf8, |a| {
        black_box(arrow_ord::cmp::eq(a, &needle).unwrap());
    });
    sweep("length() on Dictionary<Int32,Utf8>", dict_utf8, |a| {
        black_box(arrow_string::length::length(a).unwrap());
    });
}

/// One 8192-row batch whose dictionary has D values: predicate kernels vs the same rows as Utf8.
fn dict_predicate_cases() {
    println!("\n## ONE 8192-row Dictionary<Int32,Utf8> batch, dictionary of D values: scalar predicates");
    println!("| D values | like dict ms | like Utf8 same rows ms | eq dict ms | eq Utf8 ms |");
    println!("|---:|---:|---:|---:|---:|");
    let pat = StringArray::new_scalar("%99%1%");
    let needle = StringArray::new_scalar("value-1");
    for d in [1024usize, 8192, 65_536, 262_144, 1_048_576] {
        let mut r = Rng(99);
        let keys = Int32Array::from_iter_values((0..8192).map(|_| (r.next() % d as u64) as i32));
        let a: ArrayRef = Arc::new(DictionaryArray::new(keys, Arc::new(StringArray::from_iter_values(strings(d)))));
        let u = arrow_cast::cast(&a, &DataType::Utf8).unwrap();
        let l = |x: &ArrayRef| measure(|| arrow_string::like::like(x, &pat).unwrap()).1;
        let e = |x: &ArrayRef| measure(|| arrow_ord::cmp::eq(x, &needle).unwrap()).1;
        println!("| {d} | {:.3} | {:.3} | {:.3} | {:.3} |", l(&a), l(&u), e(&a), e(&u));
    }
}

/// Emulates, outside the kernels, what a fix would do: restrict the child to the rows' values.
fn compact(a: &ArrayRef) -> ArrayRef {
    match a.data_type() {
        DataType::List(f) => {
            let l = a.as_list::<i32>();
            let o = l.value_offsets();
            let (s, e) = (o[0], o[l.len()]);
            let off = OffsetBuffer::new(o.iter().map(|x| x - s).collect());
            Arc::new(ListArray::new(f.clone(), off, l.values().slice(s as usize, (e - s) as usize), l.nulls().cloned()))
        }
        DataType::ListView(f) => {
            let l = a.as_list_view::<i32>();
            let it = || l.offsets().iter().zip(l.sizes().iter()).filter(|(_, s)| **s > 0);
            let s = it().map(|(o, _)| *o).min().unwrap_or(0);
            let e = it().map(|(o, z)| o + z).max().unwrap_or(0);
            let off: ScalarBuffer<i32> = l.offsets().iter().zip(l.sizes().iter())
                .map(|(o, z)| if *z > 0 { o - s } else { 0 }).collect();
            Arc::new(ListViewArray::new(f.clone(), off, l.sizes().clone(), l.values().slice(s as usize, (e - s) as usize), l.nulls().cloned()))
        }
        DataType::Dictionary(_, _) => {
            let d = a.as_dictionary::<Int32Type>();
            if d.values().len() <= d.len() { return a.clone(); }
            take(d.values(), d.keys(), None).unwrap()
        }
        _ => a.clone(),
    }
}

fn fix_cases() {
    let sort = |a: &ArrayRef| arrow_ord::sort::sort_to_indices(a, None, None).unwrap();
    println!("\n## emulated fix (compact each slice to its visible child, then call the same kernel), N=65536");
    println!("| kernel / type | k | bytes now | bytes fixed | ms now | ms fixed | logically equal output |");
    println!("|---|---:|---:|---:|---:|---:|---|");
    let n = 65_536;
    for (name, make) in [("sort List", list as fn(usize) -> ArrayRef), ("sort ListView", list_view), ("sort Dictionary", dict_utf8)] {
        let a = make(n);
        for k in [1usize, 8, 128] {
            let s = slices(&a, k);
            let now = measure(|| s.iter().map(&sort).collect::<Vec<_>>());
            let fixed = measure(|| s.iter().map(|x| sort(&compact(x))).collect::<Vec<_>>());
            let flat = |x: ArrayRef| match x.data_type() {
                DataType::Dictionary(_, _) => arrow_cast::cast(&x, &DataType::Utf8).unwrap(),
                _ => x,
            };
            let ok = s.iter().all(|x| flat(take(x, &sort(x), None).unwrap()).as_ref()
                == flat(take(x, &sort(&compact(x)), None).unwrap()).as_ref());
            println!("| {name} | {k} | {} | {} | {:.3} | {:.3} | {ok} |", now.0, fixed.0, now.1, fixed.1);
        }
    }
    let a = list_view(n);
    for k in [2usize, 8, 128] {
        let s = slices(&a, k);
        let cat = |v: &[ArrayRef]| concat(&v.iter().map(|x| x.as_ref()).collect::<Vec<_>>()).unwrap();
        let now = measure(|| cat(&s));
        let fixed = measure(|| cat(&s.iter().map(compact).collect::<Vec<_>>()));
        let ok = cat(&s).as_ref() == cat(&s.iter().map(compact).collect::<Vec<_>>()).as_ref();
        println!("| concat ListView | {k} | {} | {} | {:.3} | {:.3} | {ok} |", now.0, fixed.0, now.1, fixed.1);
    }
}

fn row_cases() {
    for dense in [true, false] {
        sweep(if dense { "RowConverter Union dense" } else { "CONTROL RowConverter Union sparse" },
            |n| union(n, dense), |a| {
                let c = arrow_row::RowConverter::new(vec![arrow_row::SortField::new(a.data_type().clone())]).unwrap();
                black_box(c.convert_columns(std::slice::from_ref(a)).unwrap());
            });
    }
}

fn null_cases() {
    println!("\n## regexp_is_match_scalar: 128-byte strings, bytes retained under nulls");
    println!("| null % | scalar kernel ms (indicative) | array kernel ms (indicative) |");
    println!("|---:|---:|---:|");
    let n = 65_536;
    let vals: Vec<String> = (0..n).map(|i| format!("{:0128}", i)).collect();
    let base = StringArray::from_iter_values(vals.iter());
    let re = StringArray::from_iter_values(std::iter::repeat_n("(1|2)+3.*9$", n));
    for pct in [0usize, 50, 90, 99] {
        let nulls = NullBuffer::from_iter((0..n).map(|i| i % 100 >= pct));
        let a = StringArray::new(base.offsets().clone(), base.values().clone(), Some(nulls));
        let s = measure(|| arrow_string::regexp::regexp_is_match_scalar(&a, "(1|2)+3.*9$", None).unwrap());
        let v = measure(|| arrow_string::regexp::regexp_is_match(&a, &re, None::<&StringArray>).unwrap());
        println!("| {pct} | {:.2} | {:.2} |", s.1, v.1);
    }
}

fn main() {
    let which = std::env::args().nth(1).unwrap_or("all".into());
    for (n, f) in [
        ("sort", sort_cases as fn()), ("partial", partial_sort_cases), ("concat", concat_cases), ("ipc", ipc_cases), ("ree", ree_cases),
        ("cast", cast_cases), ("dict", dict_cases), ("dictpred", dict_predicate_cases), ("fix", fix_cases), ("row", row_cases), ("nulls", null_cases),
    ] {
        if which == "all" || which == n { f(); }
    }
}
