//! Mean microseconds per read with a cached footer. Writing, checking every
//! decoded batch and loading metadata happen outside the timed loop.

use arrow_array::{Array, ArrayRef, BinaryArray, RecordBatch, StringArray};
use bytes::Bytes;
use parquet::arrow::ArrowWriter;
use parquet::arrow::arrow_reader::{
    ArrowReaderMetadata, ParquetRecordBatchReaderBuilder, RowSelectionPolicy,
};
use parquet::basic::{Compression, Encoding};
use parquet::file::properties::{DEFAULT_DICTIONARY_PAGE_SIZE_LIMIT, WriterProperties};
use rand::{RngExt, SeedableRng, rngs::StdRng};
use std::{hint::black_box, sync::Arc, time::Instant};

// Introduce every entry exactly once, then sample keys independently.
fn draws<T>(pool: &[T], rows: usize, nullable: bool) -> impl Iterator<Item = Option<&T>> {
    let mut rng = StdRng::seed_from_u64(11303);
    (0..rows).map(move |i| {
        if i < pool.len() {
            Some(&pool[i])
        } else if nullable && rng.random_bool(0.125) {
            None
        } else {
            Some(&pool[rng.random_range(0..pool.len())])
        }
    })
}

fn binary(rows: usize, distinct: usize, width: usize) -> BinaryArray {
    let mut rng = StdRng::seed_from_u64(10694);
    let pool: Vec<_> = (0..distinct)
        .map(|key| {
            let mut value = vec![0u8; width];
            value[..4].copy_from_slice(&(key as u32).to_le_bytes());
            rng.fill(&mut value[4..]);
            value
        })
        .collect();
    BinaryArray::from_iter(draws(&pool, rows, false))
}

fn utf8(rows: usize, distinct: usize, fixed_width: Option<usize>) -> StringArray {
    let mut rng = StdRng::seed_from_u64(10694);
    let pool: Vec<_> = (0..distinct)
        .map(|key| {
            let mut text = format!("{key:08x}");
            let width = fixed_width.unwrap_or_else(|| {
                text.push('é');
                rng.random_range(64..=127)
            });
            while text.len() < width {
                text.push(rng.random_range(b'a'..=b'z') as char);
            }
            text
        })
        .collect();
    StringArray::from_iter(draws(&pool, rows, fixed_width.is_none()))
}

fn run(name: &str, values: impl Array + 'static, dict_limit: Option<usize>) {
    run_codec(name, values, dict_limit, Compression::SNAPPY);
}

fn run_codec(
    name: &str,
    values: impl Array + 'static,
    dict_limit: Option<usize>,
    codec: Compression,
) {
    let input = RecordBatch::try_from_iter([("v", Arc::new(values) as ArrayRef)]).unwrap();
    let props = WriterProperties::builder()
        .set_compression(codec)
        .set_encoding(Encoding::PLAIN)
        .set_dictionary_enabled(dict_limit.is_some())
        .set_dictionary_page_size_limit(dict_limit.unwrap_or(DEFAULT_DICTIONARY_PAGE_SIZE_LIMIT))
        .build();
    let mut buf = Vec::new();
    let mut writer = ArrowWriter::try_new(&mut buf, input.schema(), Some(props)).unwrap();
    writer.write(&input).unwrap();
    writer.close().unwrap();
    let file = Bytes::from(buf);
    let meta = ArrowReaderMetadata::load(&file, Default::default()).unwrap();
    assert_eq!(meta.metadata().num_row_groups(), 1);
    let col = meta.metadata().row_group(0).column(0);
    assert_eq!(col.compression(), codec);
    assert_eq!(col.dictionary_page_offset().is_some(), dict_limit.is_some());
    let encodings = col.page_encoding_stats_mask().unwrap();
    let selective = if dict_limit.is_some() {
        assert!(encodings.is_only(Encoding::RLE_DICTIONARY), "{name}");
        ("limit2", 0, Some(2))
    } else {
        // Start inside the first data page to exercise the PLAIN skip loop.
        assert!(encodings.is_only(Encoding::PLAIN), "{name}");
        ("skip7997-limit2", 7997, Some(2))
    };

    for (mode, skip, limit) in [selective, ("full", 0, None)] {
        let reader = || {
            let builder =
                ParquetRecordBatchReaderBuilder::new_with_metadata(file.clone(), meta.clone())
                    .with_batch_size(8192);
            match limit {
                Some(n) if skip > 0 => builder
                    .with_offset(skip)
                    .with_row_selection_policy(RowSelectionPolicy::Selectors)
                    .with_limit(n),
                Some(n) => builder.with_limit(n),
                None => builder,
            }
            .build()
            .unwrap()
        };
        let expected = limit.unwrap_or(input.num_rows());
        let mut offset = 0;
        for batch in reader() {
            let batch = batch.unwrap();
            assert!(
                batch == input.slice(skip + offset, batch.num_rows()),
                "{name}-{mode} mismatch at row {offset}"
            );
            offset += batch.num_rows();
        }
        assert_eq!(offset, expected);

        let start = Instant::now();
        let mut reads = 0;
        while reads == 0 || start.elapsed().as_millis() < 50 {
            let mut rows = 0;
            for batch in reader() {
                rows += black_box(batch.unwrap()).num_rows();
            }
            assert_eq!(rows, expected);
            reads += 1;
        }
        let us = start.elapsed().as_secs_f64() * 1e6 / reads as f64;
        println!("{name}-{mode} {us}");
    }
}

fn main() {
    let default = Some(DEFAULT_DICTIONARY_PAGE_SIZE_LIMIT);
    let short = binary(1_000_000, 1_000, 12);
    run("binary-12", short.clone(), default);
    // A single cold entry raises the mean dictionary width above 64 bytes.
    let outlier = vec![0u8; 256 * 1024];
    let skewed = BinaryArray::from_iter_values(short.iter().flatten().chain([outlier.as_slice()]));
    run("binary-12-outlier", skewed, default);
    drop(short);
    run("binary-16", binary(1_000_000, 50_000, 16), default);
    run("binary-64-hot", binary(200_000, 1_000, 64), default);
    run("binary-64", binary(200_000, 15_000, 64), default);
    run("binary-1KiB", binary(16_384, 900, 1024), default);
    // Even 32 distinct 256 KiB values exceed the Rust writer's default limit.
    run("binary-256KiB", binary(32, 32, 256 * 1024), Some(16 << 20));
    run("utf8-16", utf8(1_000_000, 50_000, Some(16)), default);
    let strings = utf8(200_000, 15_000, Some(64));
    run("utf8-64", strings.clone(), default);
    run_codec(
        "utf8-64-uncompressed",
        strings,
        default,
        Compression::UNCOMPRESSED,
    );
    run("utf8-64-127-nullable", utf8(128_000, 7_500, None), default);
    run("plain-binary-16", binary(200_000, 50_000, 16), None);
}
