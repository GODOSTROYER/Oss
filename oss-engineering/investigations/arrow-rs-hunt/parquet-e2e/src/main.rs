//! Default-settings Parquet file, column read as Dictionary<Int32, Utf8> in 8192-row
//! batches; every batch is sorted / LIKE-filtered on its own. Compares with reading Utf8.
use std::sync::Arc;
use std::time::Instant;

use arrow_array::cast::AsArray;
use arrow_array::*;
use arrow_schema::{DataType, Field, Schema};
use parquet::arrow::ArrowWriter;
use parquet::arrow::arrow_reader::{ArrowReaderOptions, ParquetRecordBatchReaderBuilder};

fn main() {
    const ROWS: usize = 1 << 20;
    println!("| distinct | read type | batches | max dictionary len per batch | sum(dict len) | sort all batches ms | like all batches ms |");
    println!("|---:|---|---:|---:|---:|---:|---:|");
    for d in [1_000u64, 10_000, 40_000] {
        let mut x = 0x9E3779B97F4A7C15u64;
        let col = StringArray::from_iter_values((0..ROWS).map(|_| {
            x ^= x << 13; x ^= x >> 7; x ^= x << 17;
            format!("user-{:012}", (x % d).wrapping_mul(0x9E3779B97F4A7C15) % 1_000_000_000_000)
        }));
        let batch = RecordBatch::try_from_iter([("s", Arc::new(col) as ArrayRef)]).unwrap();
        let mut w = ArrowWriter::try_new(Vec::new(), batch.schema(), None).unwrap();
        w.write(&batch).unwrap();
        let file = bytes::Bytes::from(w.into_inner().unwrap());
        for t in [DataType::Dictionary(DataType::Int32.into(), DataType::Utf8.into()), DataType::Utf8] {
            let schema = Arc::new(Schema::new(vec![Field::new("s", t.clone(), false)]));
            let o = ArrowReaderOptions::new().with_schema(schema);
            let r = ParquetRecordBatchReaderBuilder::try_new_with_options(file.clone(), o).unwrap()
                .with_batch_size(8192).build().unwrap();
            let cols: Vec<ArrayRef> = r.map(|b| b.unwrap().column(0).clone()).collect();
            let dl: Vec<usize> = cols.iter().map(|c| c.as_any_dictionary_opt().map_or(0, |d| d.values().len())).collect();
            let time = |f: &dyn Fn(&ArrayRef)| (0..3).map(|_| {
                let t = Instant::now(); cols.iter().for_each(f); t.elapsed().as_secs_f64() * 1e3
            }).fold(f64::MAX, f64::min);
            let pat = StringArray::new_scalar("%99%1%");
            let s = time(&|c| { std::hint::black_box(arrow_ord::sort::sort_to_indices(c, None, None).unwrap()); });
            let l = time(&|c| { std::hint::black_box(arrow_string::like::like(c, &pat).unwrap()); });
            println!("| {d} | {t} | {} | {} | {} | {s:.1} | {l:.1} |", cols.len(), dl.iter().max().unwrap(), dl.iter().sum::<usize>());
        }
    }
}
