//! Cost of skipping empty ListView rows. The input always spans the entire child.
//! Compare two builds on identical inputs, including the order of tied rows.
use std::hint::black_box;
use std::io::{self, Write};
use std::time::{Duration, Instant};

use arrow_array::ListViewArray;
use arrow_ord::sort::sort_to_indices;
use sort_sliced_final_harness::{Child, list_salted, mix, random_len_salted};

const ROWS: usize = 4096;
const INPUTS: usize = 64;

fn input(shape: &str, salt: u64) -> ListViewArray {
    let mut lengths = vec![1; ROWS];
    match shape {
        "full" => {}
        "empty" => lengths.fill(0),
        "alternating" | "shuffled" | "shuffled-sorted" => {
            // Identical child length and values for both empty-row arrangements.
            for i in (0..ROWS).step_by(2) {
                lengths[i] = 0;
            }
            if shape != "alternating" {
                for i in (1..ROWS).rev() {
                    let j = mix((i as u64) ^ (salt << 40)) as usize % (i + 1);
                    lengths.swap(i, j);
                }
            }
        }
        "uniform" => {
            for (i, len) in lengths.iter_mut().enumerate() {
                *len = random_len_salted(i, salt);
            }
        }
        _ => panic!("unknown shape: {shape}"),
    }
    let child = if shape == "shuffled-sorted" {
        Child::IntSorted
    } else {
        Child::Int
    };
    ListViewArray::from(list_salted(ROWS, |i| lengths[i], child, false, salt))
}

fn main() {
    let mut args = std::env::args().skip(1);
    let case = args.next().expect("case name");
    let (shape, limit) = match case.strip_suffix("-limit1") {
        Some(shape) => (shape, Some(1)),
        None => (case.as_str(), None),
    };
    let mode = args.next().expect("dump, time or call count");
    let arrays: Vec<_> = (0..INPUTS as u64).map(|salt| input(shape, salt)).collect();
    let sort = |a: &ListViewArray| sort_to_indices(black_box(a), None, limit).unwrap();
    let mut inputs = arrays.iter().cycle();
    let mut run = || black_box(sort(inputs.next().unwrap()));
    match mode.as_str() {
        "dump" => {
            let mut out = io::BufWriter::new(io::stdout().lock());
            for a in &arrays {
                let ix = sort(a);
                assert_eq!(ix.len(), limit.unwrap_or(ROWS));
                out.write_all(ix.values().inner().as_slice()).unwrap();
            }
            out.flush().unwrap();
        }
        "time" => {
            let start = Instant::now();
            let mut warmup = 0;
            while start.elapsed() < Duration::from_millis(150) {
                run();
                warmup += 1;
            }
            // Use complete rotations so every sample sees each array equally often.
            let rotations = ((warmup as f64 / start.elapsed().as_secs_f64()) * 0.01 / INPUTS as f64)
                .round() as usize;
            let calls = rotations.max(1) * INPUTS;
            for _ in 0..21 {
                let start = Instant::now();
                for _ in 0..calls {
                    run();
                }
                println!("{calls}\t{}", start.elapsed().as_nanos());
            }
        }
        n => {
            for _ in 0..n.parse::<usize>().unwrap() {
                run();
            }
        }
    }
}
