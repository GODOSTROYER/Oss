//! A public reader check. Build twice, once with --cfg count_bytes and once without it.
use arrow_array::{ArrayRef, BinaryArray, RecordBatch, StringArray};
use bytes::Bytes;
use parquet::arrow::ArrowWriter;
use parquet::arrow::arrow_reader::{
    ArrowReaderMetadata, ParquetRecordBatchReaderBuilder, RowSelectionPolicy,
};
use parquet::basic::{Compression, Encoding};
use parquet::file::properties::{EnabledStatistics, WriterProperties};
use std::{hint::black_box, sync::Arc};

#[cfg(count_bytes)]
mod allocations {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

    static BYTES: AtomicUsize = AtomicUsize::new(0);

    #[global_allocator]
    static GLOBAL: Counter = Counter;

    struct Counter;

    // SAFETY: Forward the unchanged request to System. Accounting never allocates.
    unsafe impl GlobalAlloc for Counter {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            BYTES.fetch_add(layout.size(), Relaxed);
            unsafe { System.alloc(layout) }
        }

        unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
            BYTES.fetch_add(layout.size(), Relaxed);
            unsafe { System.alloc_zeroed(layout) }
        }

        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            BYTES.fetch_add(size, Relaxed);
            unsafe { System.realloc(ptr, layout, size) }
        }

        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) }
        }
    }

    pub(super) fn measure(read: impl Fn()) -> usize {
        let before = BYTES.load(Relaxed);
        read();
        BYTES.load(Relaxed) - before
    }
}

const ROWS: usize = 65_536;

fn run(name: &str, input: ArrayRef, page: usize, dict: bool) {
    let input = RecordBatch::try_from_iter([("v", input)]).unwrap();
    let props = WriterProperties::builder()
        .set_encoding(Encoding::PLAIN)
        .set_compression(Compression::UNCOMPRESSED)
        .set_dictionary_enabled(dict)
        .set_write_batch_size(page)
        .set_data_page_row_count_limit(page)
        .set_statistics_enabled(EnabledStatistics::Chunk)
        .set_offset_index_disabled(true)
        .build();
    let mut bytes = Vec::new();
    let mut writer = ArrowWriter::try_new(&mut bytes, input.schema(), Some(props)).unwrap();
    writer.write(&input).unwrap();
    writer.close().unwrap();
    let file = Bytes::from(bytes);
    let meta = ArrowReaderMetadata::load(&file, Default::default()).unwrap();
    assert_eq!(meta.metadata().num_row_groups(), 1);
    let col = meta.metadata().row_group(0).column(0);
    assert_eq!(col.dictionary_page_offset().is_some(), dict);
    assert!(col.offset_index_offset().is_none());
    let encoding = if dict {
        Encoding::RLE_DICTIONARY
    } else {
        Encoding::PLAIN
    };
    assert!(col.page_encoding_stats_mask().unwrap().is_only(encoding));
    for (mode, skip, limit) in [
        ("full", 0, ROWS),
        ("head", 0, 3),
        ("tail", ROWS - 3, 3),
        ("cross", ROWS / 2 - 13, 31),
    ] {
        let reader = || {
            ParquetRecordBatchReaderBuilder::new_with_metadata(file.clone(), meta.clone())
                .with_batch_size(4096)
                .with_offset(skip)
                .with_row_selection_policy(RowSelectionPolicy::Selectors)
                .with_limit(limit)
                .build()
                .unwrap()
        };
        let mut pos = skip;
        for batch in reader() {
            let batch = batch.unwrap();
            assert_eq!(batch, input.slice(pos, batch.num_rows()), "{name} {pos}");
            pos += batch.num_rows();
        }
        assert_eq!(pos, skip + limit);
        let read = || {
            let mut rows = 0;
            for batch in reader() {
                rows += black_box(batch.unwrap()).num_rows();
            }
            assert_eq!(rows, limit);
        };
        read();
        #[cfg(count_bytes)]
        {
            let bytes = allocations::measure(read);
            assert_eq!(bytes, allocations::measure(read));
            println!("{name}-{page}-{mode} {bytes}");
        }
        #[cfg(not(count_bytes))]
        {
            let start = std::time::Instant::now();
            let mut count = 0;
            while count == 0 || start.elapsed().as_millis() < 60 {
                read();
                count += 1;
            }
            let us = start.elapsed().as_secs_f64() * 1e6 / count as f64;
            println!("{name}-{page}-{mode} {us}");
        }
    }
}

fn main() {
    let keys: Vec<_> = (0..127).map(|i| format!("arrow-{i:04}-λ")).collect();
    let mut seed = 11303u32;
    let uniform: ArrayRef = Arc::new(BinaryArray::from_iter_values((0..ROWS).map(|_| {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        keys[(seed >> 16) as usize % keys.len()].as_bytes()
    })));
    // A mixture of runs and shorter bit-packed regions with nulls.
    let nullable: ArrayRef = Arc::new(StringArray::from_iter((0..ROWS).map(|i| {
        let key = if i % 71 < 56 { i / 71 } else { i };
        (i % 11 != 3).then_some(keys[key % keys.len()].as_str())
    })));
    for page in [64, 511, 1024, 8192] {
        run("binary", uniform.clone(), page, true);
        run("utf8", nullable.clone(), page, true);
    }
    run("plain", uniform, 64, false);
}
