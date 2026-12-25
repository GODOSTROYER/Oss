//! Deterministic heap accounting for delta-kernel-rs incremental scans (issues #3235, #3233).
//! Usage:
//!   inc-scan-mem gen  <dir> <commits> <files_per_commit> <shape> <stats_bytes>
//!       shape: append   = N unique adds
//!              churn    = N/2 adds, N/2 removes of files that predate the range
//!              readd    = the same N/4 paths re-added 4 times (most rows are duplicates)
//!              dv       = N/2 add(P, dv=new) + N/2 remove(P, dv=old)
//!   inc-scan-mem summary|listing|scan <dir>
use std::alloc::{GlobalAlloc, Layout, System};
use std::io::{BufWriter, Write};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::sync::Arc;
use std::time::Instant;

use delta_kernel::log_replay::FileActionKey;
use delta_kernel::object_store::local::LocalFileSystem;
use delta_kernel::Snapshot;
use delta_kernel_default_engine::DefaultEngineBuilder;
use url::Url;

struct Counting;
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static COUNT: AtomicUsize = AtomicUsize::new(0);
static TOTAL: AtomicUsize = AtomicUsize::new(0);
fn add(n: usize) {
    COUNT.fetch_add(1, Relaxed);
    TOTAL.fetch_add(n, Relaxed);
    let l = LIVE.fetch_add(n, Relaxed) + n;
    PEAK.fetch_max(l, Relaxed);
}
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        add(l.size());
        System.alloc(l)
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        add(l.size());
        System.alloc_zeroed(l)
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size(), Relaxed);
        System.dealloc(p, l)
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        add(n);
        LIVE.fetch_sub(l.size(), Relaxed);
        System.realloc(p, l, n)
    }
}
#[global_allocator]
static A: Counting = Counting;
fn mb(b: usize) -> f64 {
    b as f64 / 1e6
}

/// 89-byte partitioned Spark-style path, unique per id.
fn path(id: usize) -> String {
    format!(
        "event_date=2026-{:02}-{:02}/part-{:05}-{:08x}-1f2e-4d3c-8b7a-{:012x}-c000.snappy.parquet",
        id % 12 + 1,
        id % 28 + 1,
        id % 200,
        (id as u32).wrapping_mul(2654435761),
        id
    )
}

fn generate(dir: &str, commits: usize, per: usize, shape: &str, stats_bytes: usize) {
    let log = std::path::Path::new(dir).join("_delta_log");
    std::fs::create_dir_all(&log).unwrap();
    let w = |v: usize| BufWriter::new(std::fs::File::create(log.join(format!("{v:020}.json"))).unwrap());
    let schema = r#"{\"type\":\"struct\",\"fields\":[{\"name\":\"value\",\"type\":\"integer\",\"nullable\":true,\"metadata\":{}},{\"name\":\"event_date\",\"type\":\"string\",\"nullable\":true,\"metadata\":{}}]}"#;
    let mut f = w(0);
    writeln!(f, r#"{{"protocol":{{"minReaderVersion":3,"minWriterVersion":7,"readerFeatures":["deletionVectors"],"writerFeatures":["deletionVectors"]}}}}"#).unwrap();
    writeln!(f, r#"{{"metaData":{{"id":"t","format":{{"provider":"parquet","options":{{}}}},"schemaString":"{schema}","partitionColumns":["event_date"],"configuration":{{}},"createdTime":0}}}}"#).unwrap();
    let pad = "x".repeat(stats_bytes.saturating_sub(100));
    let part = r#""partitionValues":{"event_date":"2026-01-01"},"size":1000000"#;
    let add = |f: &mut dyn Write, p: &str, dv: &str| {
        writeln!(f, r#"{{"add":{{"path":"{p}",{part},"modificationTime":1,"dataChange":true{dv},"stats":"{{\"numRecords\":100,\"minValues\":{{\"value\":1,\"s\":\"{pad}\"}},\"maxValues\":{{\"value\":9}},\"nullCount\":{{\"value\":0}}}}"}}}}"#).unwrap()
    };
    let rm = |f: &mut dyn Write, p: &str, dv: &str| {
        writeln!(f, r#"{{"remove":{{"path":"{p}",{part},"deletionTimestamp":1,"dataChange":true,"extendedFileMetadata":true{dv}}}}}"#).unwrap()
    };
    let dv = |id: usize, g: char| format!(r#","deletionVector":{{"storageType":"u","pathOrInlineDv":"{g}b{:018}","offset":{},"sizeInBytes":40,"cardinality":6}}"#, id / 100, (id % 100) * 48 + 1);
    const OLD: usize = 1 << 32;
    for c in 0..commits {
        let mut f = w(c + 1);
        for i in 0..per {
            let id = c * per + i;
            match shape {
                "append" => add(&mut f, &path(id), ""),
                "churn" if i % 2 == 0 => add(&mut f, &path(id), ""),
                "churn" => rm(&mut f, &path(OLD + id), ""),
                "readd" => add(&mut f, &path(id % (commits * per / 4)), ""),
                "dv" if i % 2 == 0 => add(&mut f, &path(id), &dv(id, 'n')),
                "dv" => rm(&mut f, &path(id - 1), &dv(id, 'o')),
                s => panic!("unknown shape {s}"),
            }
        }
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let a: Vec<String> = std::env::args().collect();
    if a[1] == "gen" {
        generate(&a[2], a[3].parse()?, a[4].parse()?, &a[5], a[6].parse()?);
        return Ok(());
    }
    let url = Url::from_directory_path(std::fs::canonicalize(&a[2])?).unwrap();
    let engine = DefaultEngineBuilder::new(Arc::new(LocalFileSystem::new())).build();
    let snap = Snapshot::builder_for(url).build(&engine)?;
    let (live0, count0, total0) = (LIVE.load(Relaxed), COUNT.load(Relaxed), TOTAL.load(Relaxed));
    PEAK.store(live0, Relaxed);
    let t = Instant::now();
    let since = |what: &str| {
        println!(
            "{what:<28} live={:9.3} MB  peak={:9.3} MB  allocs={:>9}  alloc_bytes={:10.3} MB  t={:.0} ms",
            mb(LIVE.load(Relaxed).saturating_sub(live0)), mb(PEAK.load(Relaxed) - live0),
            COUNT.load(Relaxed) - count0, mb(TOTAL.load(Relaxed) - total0), t.elapsed().as_secs_f64() * 1e3)
    };
    println!("size_of::<FileActionKey>() = {}", std::mem::size_of::<FileActionKey>());
    match a[1].as_str() {
        // Rows are streamed and dropped; only dedup state survives.
        "summary" => {
            let mut s = snap.incremental_scan_builder(0).build(&engine)?.expect("commits available");
            for b in s.by_ref() {
                b?;
            }
            since("stream exhausted, still held");
            let sum = s.into_summary()?;
            since("after into_summary");
            println!("live_adds={} removes={}", sum.live_adds.len(), sum.removes.len());
        }
        // Everything retained: the eager API.
        "listing" => {
            let l = snap.incremental_scan_builder(0).build(&engine)?.expect("commits available").into_listing()?;
            since("after into_listing");
            println!("batches={} live_adds={} removes={}", l.add_files.len(), l.summary.live_adds.len(), l.summary.removes.len());
        }
        // Ordinary full scan replay (#3233 only).
        "scan" => {
            let scan = snap.scan_builder().build()?;
            let mut it = scan.scan_metadata(&engine)?;
            // The iterator frees its seen set on exhaustion, so sample between batches.
            let (mut n, mut max_held) = (0, 0);
            for b in it.by_ref() {
                drop(b?);
                n += 1;
                max_held = max_held.max(LIVE.load(Relaxed).saturating_sub(live0));
            }
            println!("max live between batches = {:.3} MB", mb(max_held));
            since("scan_metadata exhausted, held");
            println!("batches={n}");
        }
        m => panic!("unknown mode {m}"),
    }
    Ok(())
}
