// Copy to crates/polars-plan/examples/review_wire.rs and build with --features serde,is_between.
// No arguments run timings. --write NEW_DIR and --read DIR exchange untimed plans.
use std::path::Path;
use std::sync::Arc;
use std::time::Instant;

use polars_core::prelude::{DataFrame, df};
use polars_plan::dsl::DslPlan;

fn measure(name: &str, frame: DataFrame, runs: u32) {
    let expected = Arc::new(frame);
    let plan = DslPlan::DataFrameScan {
        df: expected.clone(),
        schema: expected.schema().clone(),
    };
    let mut reference = None;
    let (mut encode, mut decode) = (0, 0);
    for i in 0..=runs {
        let mut bytes = Vec::new();
        let start = Instant::now();
        plan.serialize_versioned(&mut bytes, Default::default())
            .unwrap();
        let write_ns = start.elapsed().as_nanos();

        let mut input = bytes.as_slice();
        let start = Instant::now();
        let decoded = DslPlan::deserialize_versioned(&mut input).unwrap();
        let read_ns = start.elapsed().as_nanos();

        let DslPlan::DataFrameScan { df, schema } = decoded else {
            panic!("expected DataFrameScan");
        };
        assert!(input.is_empty());
        assert_eq!(&schema, expected.schema());
        assert_eq!(df.schema(), expected.schema());
        assert!(df.equals_missing(&expected));
        let wire = (bytes.len(), blake3::hash(&bytes));
        if i == 0 {
            reference = Some(wire); // Untimed warm-up for both paths.
        } else {
            assert_eq!(Some(wire), reference);
            encode += write_ns;
            decode += read_ns;
        }
    }
    println!("{name}_bytes {}", reference.unwrap().0);
    println!("{name}_encode_ns {}", encode / u128::from(runs));
    println!("{name}_decode_ns {}", decode / u128::from(runs));
}

fn floats(n: usize) -> Vec<f64> {
    let mut seed = 25707_u64;
    (0..n)
        .map(|_| {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            (seed >> 11) as f64 / (1_u64 << 53) as f64
        })
        .collect()
}

fn workloads(mut measure: impl FnMut(&str, DataFrame, u32)) {
    measure("empty", df!("v" => Vec::<i64>::new()).unwrap(), 256);
    // Same 1 MiB payload size, straddling the MessagePack positive fixint limit.
    let rows = 1 << 17;
    for (name, byte) in [("byte127", 127), ("byte128", 128)] {
        let values = vec![i64::from_ne_bytes([byte; 8]); rows];
        measure(name, df!("v" => values).unwrap(), 3);
    }
    measure("f64", df!("v" => floats(rows)).unwrap(), 3);

    let n = 65_536;
    let status = [Some("open"), None, Some("closed"), Some("pending")];
    let mixed = df!(
        "id" => (0..n as i64).collect::<Vec<_>>(),
        "amount" => floats(n),
        "status" => status.into_iter().cycle().take(n).collect::<Vec<_>>(),
    )
    .unwrap();
    measure("mixed", mixed, 2);
    // 20,000,000 raw bytes cross the patched default 16 MiB chunk boundary.
    measure("f64_20mb", df!("v" => floats(2_500_000)).unwrap(), 1);
}

// A nonzero exit alone is not evidence of a rejected plan. cross.py also checks
// the failure category and requires a controlled exit.
fn reject(name: &str, error: impl std::fmt::Display) -> ! {
    eprintln!("rejected {name}: {error}");
    std::process::exit(2);
}

fn exchange(dir: &Path, write: bool, name: &str, frame: DataFrame) {
    let path = dir.join(format!("{name}.wire"));
    let expected = Arc::new(frame);
    let bytes = if write {
        let plan = DslPlan::DataFrameScan {
            df: expected.clone(),
            schema: expected.schema().clone(),
        };
        let mut bytes = Vec::new();
        plan.serialize_versioned(&mut bytes, Default::default())
            .unwrap();
        std::fs::write(&path, &bytes).unwrap();
        bytes
    } else {
        std::fs::read(&path).unwrap()
    };

    let mut input = bytes.as_slice();
    let decoded =
        DslPlan::deserialize_versioned(&mut input).unwrap_or_else(|err| reject(name, err));
    if !input.is_empty() {
        reject(name, "probe found trailing bytes");
    }
    let DslPlan::DataFrameScan { df, schema } = decoded else {
        reject(name, "probe expected a DataFrameScan");
    };
    if &schema != expected.schema() || df.schema() != expected.schema() {
        reject(name, "probe found a schema mismatch");
    }
    if !df.equals_missing(&expected) {
        reject(name, "probe found a data mismatch");
    }
    for (a, b) in df.columns().iter().zip(expected.columns()) {
        if a.get_flags() != b.get_flags() {
            reject(name, "probe found a column flag mismatch");
        }
    }
    println!("{name} {} {}", bytes.len(), blake3::hash(&bytes));
}

fn main() {
    use polars_core::prelude::Column;
    use polars_core::series::IsSorted;

    let args: Vec<_> = std::env::args_os().skip(1).collect();
    match args.as_slice() {
        [] => workloads(measure),
        [mode, directory] if mode == "--write" || mode == "--read" => {
            let dir = Path::new(directory);
            let write = mode == "--write";
            if write {
                std::fs::create_dir(dir).unwrap();
            }
            workloads(|name, frame, _| exchange(dir, write, name, frame));
            // Check an explicitly sorted, small, nonempty column outside timings.
            let mut column = Column::new("id".into(), vec![3_i64, 7, 11]);
            column.set_sorted_flag(IsSorted::Ascending);
            let sorted = DataFrame::new_infer_height(vec![column]).unwrap();
            exchange(dir, write, "sorted", sorted);
        }
        _ => panic!("expected no arguments, --write NEW_DIR or --read DIR"),
    }
}
