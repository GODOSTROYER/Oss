//! Interleaved timing and allocation sweep over the candidate algorithms.
//! usage: sweep [rows,rows,..] [case-substring] [values/rows,..]
use dict_sort_harness::*;
use rand::distr::Alphanumeric;
use rand::{Rng, SeedableRng, rngs::StdRng};
use std::hint::black_box;
use std::sync::Arc;
use std::time::{Duration, Instant};

use arrow_array::*;
use arrow_ord::ord::make_comparator;
use arrow_schema::SortOptions;

#[global_allocator]
static A: Counting = Counting;

fn string(r: &mut StdRng, len: usize) -> String {
    r.sample_iter(&Alphanumeric).take(len).map(char::from).collect()
}

fn values(kind: &str, n: usize, r: &mut StdRng) -> ArrayRef {
    match kind {
        "i64" => Arc::new(Int64Array::from_iter_values((0..n).map(|_| r.random::<i64>()))),
        "i32sorted" => Arc::new(Int32Array::from_iter_values(0..n as i32)),
        "utf8[10]" => Arc::new(StringArray::from_iter_values((0..n).map(|_| string(r, 10)))),
        "utf8[100]" => Arc::new(StringArray::from_iter_values((0..n).map(|_| string(r, 100)))),
        "bool" => Arc::new(BooleanArray::from_iter((0..n).map(|_| Some(r.random::<bool>())))),
        "i64 dup16" => Arc::new(Int64Array::from_iter_values((0..n).map(|_| r.random_range(0..16)))),
        "utf8 dup16" => Arc::new(StringArray::from_iter_values(
            (0..n).map(|_| format!("value-{:04}", r.random_range(0..16))),
        )),
        "utf8[2000]" => Arc::new(StringArray::from_iter_values((0..n).map(|_| string(r, 2000)))),
        "utf8[4000]" => Arc::new(StringArray::from_iter_values((0..n).map(|_| string(r, 4000)))),
        "utf8[10] sorted" => {
            let mut v: Vec<_> = (0..n).map(|_| string(r, 10)).collect();
            v.sort();
            Arc::new(StringArray::from_iter_values(v))
        }
        "utf8[8000]" => Arc::new(StringArray::from_iter_values((0..n).map(|_| string(r, 8000)))),
        "utf8[1000]" => Arc::new(StringArray::from_iter_values((0..n).map(|_| string(r, 1000)))),
        "utf8 prefix16+8" => Arc::new(StringArray::from_iter_values(
            (0..n).map(|_| format!("abcdefghijklmnop{}", string(r, 8))),
        )),
        "view[10]" => Arc::new(StringViewArray::from_iter_values((0..n).map(|_| string(r, 10)))),
        "view[30]" => Arc::new(StringViewArray::from_iter_values((0..n).map(|_| string(r, 30)))),
        _ => panic!("{kind}"),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let rows: Vec<usize> = args
        .first()
        .map(|s| s.split(',').map(|x| x.parse().unwrap()).collect())
        .unwrap_or_else(|| vec![8192]);
    let filter = args.get(1).cloned().unwrap_or_default();
    // (label, value kind, key null fraction, number of distinct keys used (0 = uniform over all), limit)
    let cases: &[(&str, &str, f64, usize, Option<usize>)] = &[
        ("i64", "i64", 0.0, 0, None),
        ("i32sorted", "i32sorted", 0.0, 0, None),
        ("utf8[10]", "utf8[10]", 0.0, 0, None),
        ("utf8[100]", "utf8[100]", 0.0, 0, None),
        ("utf8 prefix16+8", "utf8 prefix16+8", 0.0, 0, None),
        ("view[10]", "view[10]", 0.0, 0, None),
        ("view[30]", "view[30]", 0.0, 0, None),
        ("i64 nulls50", "i64", 0.5, 0, None),
        ("utf8[10] nulls50", "utf8[10]", 0.5, 0, None),
        ("utf8[10] skew16", "utf8[10]", 0.0, 16, None),
        ("i64 skew16", "i64", 0.0, 16, None),
        ("utf8[10] limit10", "utf8[10]", 0.0, 0, Some(10)),
        ("i64 limit10", "i64", 0.0, 0, Some(10)),
        ("i64 nulls90", "i64", 0.9, 0, None),
        ("utf8[10] nulls90", "utf8[10]", 0.9, 0, None),
        ("i64 nulls99", "i64", 0.99, 0, None),
        ("utf8[10] nulls99", "utf8[10]", 0.99, 0, None),
        ("bool", "bool", 0.0, 0, None),
        ("i64 dup16", "i64 dup16", 0.0, 0, None),
        ("utf8 dup16", "utf8 dup16", 0.0, 0, None),
        ("utf8[2000]", "utf8[2000]", 0.0, 0, None),
        ("utf8[4000]", "utf8[4000]", 0.0, 0, None),
        ("utf8[10] sorted", "utf8[10] sorted", 0.0, 0, None),
        ("utf8[8000]", "utf8[8000]", 0.0, 0, None),
        ("utf8[8000] skew16", "utf8[8000]", 0.0, 16, None),
        ("utf8[1000]", "utf8[1000]", 0.0, 0, None),
        ("utf8[1000] skew16", "utf8[1000]", 0.0, 16, None),
    ];
    let ratios: Vec<f64> = args
        .get(2)
        .map(|s| s.split(',').map(|x| x.parse().unwrap()).collect())
        .unwrap_or_else(|| vec![1.0 / 64.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 16.0, 64.0]);
    let o = SortOptions::default();
    println!("| case | rows | values/rows | {} | ", ALGOS.map(|a| format!("{} us", a.0)).join(" | "));
    println!("|---|---:|---:|{}", "---:|".repeat(ALGOS.len()));
    let mut bytes_table = String::new();
    for &(label, kind, nulls, skew, limit) in cases {
        if !label.contains(&filter) {
            continue;
        }
        for &n in &rows {
            for &ratio in &ratios {
                let d = ((n as f64 * ratio) as usize).max(1);
                if (kind == "utf8[1000]" && d > 100_000) || (["utf8[2000]", "utf8[4000]", "utf8[8000]"].contains(&kind) && d > 50_000) {
                    continue;
                }
                let mut r = StdRng::seed_from_u64(42);
                let vals = values(kind, d, &mut r);
                let pool: Vec<i32> = (0..skew).map(|_| r.random_range(0..d as i32)).collect();
                let keys: Int32Array = (0..n)
                    .map(|_| {
                        let k = match skew {
                            0 => r.random_range(0..d as i32),
                            _ => pool[r.random_range(0..skew)],
                        };
                        (!r.random_bool(nulls)).then_some(k)
                    })
                    .collect();
                let dict = D::new(keys, vals);
                let want = rank_all(&dict, o, limit);
                let cmp = make_comparator(&dict, &dict, o).unwrap();
                let mut line = String::new();
                for (name, f) in ALGOS {
                    let (got, b, c) = counted(|| f(&dict, o, limit));
                    assert_eq!(got.len(), want.len());
                    for i in 0..got.len() {
                        assert!(cmp(got.value(i) as usize, want.value(i) as usize).is_eq(), "{name}");
                    }
                    line += &format!(" {b} / {c} |");
                }
                bytes_table += &format!("| {label} | {n} | {ratio:.3} |{line}\n");
                // Interleave the algorithms so that machine noise hits all of them alike.
                let mut t = vec![vec![]; ALGOS.len()];
                let start = Instant::now();
                while t[0].len() < 7 || (start.elapsed() < Duration::from_millis(250) && t[0].len() < 400) {
                    for (i, (_, f)) in ALGOS.iter().enumerate() {
                        let s = Instant::now();
                        black_box(f(black_box(&dict), o, limit));
                        t[i].push(s.elapsed().as_secs_f64() * 1e6);
                    }
                }
                let med: Vec<f64> = t
                    .iter_mut()
                    .map(|x| {
                        x.sort_by(f64::total_cmp);
                        x[x.len() / 2]
                    })
                    .collect();
                let cells: Vec<String> =
                    med.iter().map(|m| format!("{m:.0} ({:.2}x)", m / med[0])).collect();
                println!("| {label} | {n} | {ratio:.3} | {} |", cells.join(" | "));
            }
        }
    }
    println!("\nBytes requested / allocator calls per call\n");
    println!("| case | rows | values/rows | {} |", ALGOS.map(|a| a.0).join(" | "));
    println!("|---|---:|---:|{}", "---:|".repeat(ALGOS.len()));
    print!("{bytes_table}");
}
