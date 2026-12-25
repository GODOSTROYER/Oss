//! Harness for arrow-rs #11303 / #10694. See ../README.md.
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::Instant;

use arrow_array::*;
use arrow_schema::{DataType, Field, Schema};
use bytes::Bytes;
use parquet::arrow::ArrowWriter;
use parquet::arrow::arrow_reader::{
    ArrowReaderOptions, ParquetRecordBatchReaderBuilder, RowSelection, RowSelector,
};
use parquet::basic::{Compression, ZstdLevel};
use parquet::file::metadata::PageIndexPolicy;
use parquet::file::properties::WriterProperties;

/// Counts allocated bytes (reallocs count the new size) and tracks peak live bytes.
struct Counting;
static ALLOC: AtomicU64 = AtomicU64::new(0);
static LIVE: AtomicU64 = AtomicU64::new(0);
static PEAK: AtomicU64 = AtomicU64::new(0);
fn add(n: usize) {
    let l = LIVE.fetch_add(n as u64, Relaxed) + n as u64;
    PEAK.fetch_max(l, Relaxed);
}
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        ALLOC.fetch_add(l.size() as u64, Relaxed);
        add(l.size());
        unsafe { System.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        ALLOC.fetch_add(l.size() as u64, Relaxed);
        add(l.size());
        unsafe { System.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size() as u64, Relaxed);
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        ALLOC.fetch_add(n as u64, Relaxed);
        LIVE.fetch_sub(l.size() as u64, Relaxed);
        add(n);
        unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static A: Counting = Counting;

fn minflt() -> i64 {
    unsafe {
        let mut u: libc::rusage = std::mem::zeroed();
        libc::getrusage(libc::RUSAGE_SELF, &mut u);
        u.ru_minflt
    }
}

/// CPU time of this thread in seconds: far less sensitive to other load than wall time.
fn cpu() -> f64 {
    unsafe {
        let mut t: libc::timespec = std::mem::zeroed();
        libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut t);
        t.tv_sec as f64 + t.tv_nsec as f64 * 1e-9
    }
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0.wrapping_mul(0x2545F4914F6CDD1D)
    }
}

/// Distinct value `i`; lowercase ASCII (or arbitrary bytes for `binary`).
fn value(i: usize, len: usize, binary: bool) -> Vec<u8> {
    let mut r = Rng(i as u64 * 0x9E3779B97F4A7C15 + 1);
    let mut v = format!("{i:08x}").into_bytes();
    v.resize(len.max(8), 0);
    for c in v[8..].chunks_mut(8) {
        let mut b = r.next().to_le_bytes();
        if !binary {
            b.iter_mut().for_each(|x| *x = b'a' + *x % 26);
        }
        c.copy_from_slice(&b[..c.len()]);
    }
    v
}

fn generate(a: &[String]) {
    let (path, kind) = (&a[0], a[1].as_str());
    let n = |i: usize| a[i].parse::<usize>().unwrap();
    let (rows, distinct, len) = (n(2), n(3), n(4));
    let codec = match a[5].as_str() {
        "none" => Compression::UNCOMPRESSED,
        "snappy" => Compression::SNAPPY,
        "zstd" => Compression::ZSTD(ZstdLevel::default()),
        x => panic!("{x}"),
    };
    let binary = kind == "binary";
    let dt = if binary { DataType::Binary } else { DataType::Utf8 };
    let schema = Arc::new(Schema::new(vec![Field::new("v", dt, false)]));
    let mut p = WriterProperties::builder()
        .set_compression(codec)
        .set_max_row_group_row_count(Some(rows));
    // 0 keeps the writer's default dictionary page limit
    if n(6) != 0 {
        p = p.set_dictionary_page_size_limit(n(6));
    }
    let f = std::fs::File::create(path).unwrap();
    let mut w = ArrowWriter::try_new(f, schema.clone(), Some(p.build())).unwrap();
    let mut r = Rng(42);
    let mut done = 0;
    while done < rows {
        let c = (rows - done).min(1024);
        // the first `distinct` rows introduce every value, the rest are random draws
        let vals: Vec<Vec<u8>> = (done..done + c)
            .map(|i| if i < distinct { i } else { (r.next() % distinct as u64) as usize })
            .map(|i| value(i, len, binary))
            .collect();
        let arr: ArrayRef = if binary {
            Arc::new(BinaryArray::from_iter_values(vals.iter()))
        } else {
            let it = vals.iter().map(|v| std::str::from_utf8(v).unwrap());
            Arc::new(StringArray::from_iter_values(it))
        };
        w.write(&RecordBatch::try_new(schema.clone(), vec![arr]).unwrap()).unwrap();
        done += c;
    }
    let m = w.close().unwrap();
    let c = m.row_group(0).column(0);
    let dict = c.data_page_offset() - c.dictionary_page_offset().unwrap_or(c.data_page_offset());
    println!(
        "{path}: rows={rows} chunk={} dict_page_compressed={dict} encodings={:?}",
        c.compressed_size(),
        c.encodings().collect::<Vec<_>>()
    );
}

/// `all`, `first:K`, or `rand:K` (K single rows spread uniformly over the row group)
fn selection(spec: &str, rows: usize) -> Option<RowSelection> {
    if spec == "all" {
        return None;
    }
    let (k, n) = spec.split_once(':').unwrap();
    let n: usize = n.parse().unwrap();
    if k == "first" {
        return Some(vec![RowSelector::select(n), RowSelector::skip(rows - n)].into());
    }
    let mut r = Rng(7);
    let mut s = std::collections::BTreeSet::new();
    while s.len() < n {
        s.insert((r.next() % rows as u64) as usize);
    }
    Some(RowSelection::from_consecutive_ranges(s.into_iter().map(|i| i..i + 1), rows))
}

fn read(a: &[String]) {
    let (path, ty, sel) = (&a[0], a[1].as_str(), &a[2]);
    let iters: usize = a[3].parse().unwrap();
    let batch: usize = a[4].parse().unwrap();
    let dt = match ty {
        "utf8" => DataType::Utf8,
        "binary" => DataType::Binary,
        "utf8view" => DataType::Utf8View,
        "binaryview" => DataType::BinaryView,
        x => panic!("{x}"),
    };
    let schema = Arc::new(Schema::new(vec![Field::new("v", dt, false)]));
    let data = Bytes::from(std::fs::read(path).unwrap());
    let opts = ArrowReaderOptions::new()
        .with_schema(schema)
        .with_page_index_policy(PageIndexPolicy::Required);
    let meta =
        parquet::arrow::arrow_reader::ArrowReaderMetadata::load(&data, opts).unwrap();
    let rows = meta.metadata().file_metadata().num_rows() as usize;
    let (mut t, mut wall) = (vec![], f64::MAX);
    let (mut bytes, mut faults, mut peak, mut out, mut sum) = (0, 0, 0, 0, 0u64);
    for i in 0..iters + 1 {
        let s = selection(sel, rows);
        let (a0, f0, l0) = (ALLOC.load(Relaxed), minflt(), LIVE.load(Relaxed));
        PEAK.store(l0, Relaxed);
        let (t0, c0) = (Instant::now(), cpu());
        let mut b = ParquetRecordBatchReaderBuilder::new_with_metadata(data.clone(), meta.clone())
            .with_batch_size(batch);
        if let Some(s) = s {
            b = b.with_row_selection(s);
        }
        (out, sum) = (0, 0);
        for rb in b.build().unwrap() {
            let rb = rb.unwrap();
            out += rb.num_rows();
            if i == 0 {
                // checksum on the warm-up pass only, to compare trees under test
                let c = rb.column(0);
                let c = arrow_array::cast::AsArray::as_binary_opt::<i32>(c.as_ref());
                if let Some(c) = c {
                    for v in c.iter().flatten().flat_map(|v| v.iter()) {
                        sum = sum.wrapping_mul(31).wrapping_add(*v as u64);
                    }
                }
            }
        }
        if i > 0 {
            t.push((cpu() - c0) * 1e6);
            wall = wall.min(t0.elapsed().as_secs_f64() * 1e6);
        }
        bytes = ALLOC.load(Relaxed) - a0;
        faults = minflt() - f0;
        peak = PEAK.load(Relaxed) - l0;
    }
    let _ = sum;
    t.sort_by(f64::total_cmp);
    let us = |q: f64| t[((t.len() - 1) as f64 * q) as usize];
    println!(
        "{:<34} {ty:<10} {sel:<10} out={out:<8} cpu_min={:>9.1}us cpu_med={:>9.1}us wall_min={wall:>9.1}us alloc={:>12} peak={:>12} minflt={faults}",
        path.rsplit('/').next().unwrap(),
        us(0.0),
        us(0.5),
        bytes,
        peak
    );
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a[0].as_str() {
        "gen" => generate(&a[1..]),
        "read" => read(&a[1..]),
        x => panic!("unknown command {x}"),
    }
}
