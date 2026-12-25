//! std-only model of the per-row dedup step, for instruction counting under valgrind.
//! rustc -O --edition 2021 dedup.rs && valgrind --tool=none ./dedup ...  (see README)
//! args: <base|a1|a2> <append|churn> <n>
use std::collections::{hash_map::Entry, HashMap, HashSet};
use std::hint::black_box;
#[derive(Hash, Eq, PartialEq, Clone)]
struct Key { path: String, dv: Option<String> }
fn path(id: usize) -> String {
    format!("event_date=2026-{:02}-{:02}/part-{:05}-{:08x}-1f2e-4d3c-8b7a-{:012x}-c000.snappy.parquet",
        id % 12 + 1, id % 28 + 1, id % 200, (id as u32).wrapping_mul(2654435761), id)
}
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n: usize = a[3].parse().unwrap();
    let churn = a[2] == "churn";
    let rows = (0..n).map(|i| (Key { path: path(i), dv: None }, !(churn && i % 2 == 1)));
    let (mut seen, mut live, mut rem) = (HashSet::new(), HashSet::new(), HashSet::new());
    match a[1].as_str() {
        "none" => for r in rows { black_box(r); },
        "base" => for (k, add) in rows {
            let c = k.clone();
            if seen.contains(&c) { continue }
            seen.insert(c);
            if add { live.insert(k); } else { rem.insert(k); }
        },
        "a1" => for (k, add) in rows {
            if live.contains(&k) || rem.contains(&k) || seen.contains(&k) { continue }
            if add { live.insert(k); } else { rem.insert(k); }
        },
        "a2" => {
            let mut m = HashMap::new();
            for (k, add) in rows { if let Entry::Vacant(e) = m.entry(k) { e.insert(add); } }
            let adds = m.values().filter(|v| **v).count();
            live.reserve(adds);
            rem.reserve(m.len() - adds);
            for (k, add) in m { if add { live.insert(k); } else { rem.insert(k); } }
        }
        _ => panic!(),
    }
    println!("{} {} {} -> live={} rem={} seen={}", a[1], a[2], n, live.len(), rem.len(), seen.len());
    std::process::exit(0) // skip drops; they are measured by the harness instead
}
