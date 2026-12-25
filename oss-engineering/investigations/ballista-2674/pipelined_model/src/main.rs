//! Model of `drive_hashed` / `Output::write` from Ballista
//! `ballista/core/src/execution_plans/pipelined/writer.rs` @ dae068a (Apache-2.0),
//! with the registry, Flight and compression removed, so the only costs left are
//! partitioning, coalescing, locking and the bounded queues. This makes lock
//! contention an UPPER bound for the real operator. Research only.
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::sync::{Arc, Mutex, TryLockError};
use std::time::{Duration, Instant};

use arrow::array::*;
use arrow::compute::BatchCoalescer;
use arrow::datatypes::{DataType, Field, Schema, SchemaRef};
use arrow::record_batch::RecordBatch;
use datafusion_physical_expr::Partitioning;
use datafusion_physical_expr::expressions::Column;
use datafusion_physical_plan::metrics::Time;
use datafusion_physical_plan::repartition::BatchPartitioner;
use futures::StreamExt;
use futures::stream::FuturesUnordered;
use rand::{Rng, SeedableRng, rngs::StdRng};
use tokio::sync::mpsc;

struct Counting;
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static TOTAL: AtomicUsize = AtomicUsize::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let live = LIVE.fetch_add(l.size(), Relaxed) + l.size();
        TOTAL.fetch_add(l.size(), Relaxed);
        PEAK.fetch_max(live, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size(), Relaxed);
        unsafe { System.dealloc(p, l) }
    }
}
#[global_allocator]
static A: Counting = Counting;

#[derive(Clone, Copy, PartialEq, Debug)]
enum Variant {
    /// main: one Mutex<BatchCoalescer> per output, grouped take, ordered sends
    Shared,
    /// option 1: a coalescer per (input, output), no lock
    Local,
    /// option 2: shared, but push_batch_with_indices instead of take + push
    Indices,
    /// option 3: shared, sends of one input batch run concurrently
    Fanout,
}

#[derive(Default)]
struct Stats {
    locks: AtomicU64,
    contended: AtomicU64,
    wait_ns: AtomicU64,
    held_ns: AtomicU64,
    /// Same critical section in thread CPU time: insensitive to preemption.
    held_cpu_ns: AtomicU64,
    /// Thread CPU time of everything a producer does outside the lock while
    /// splitting batches (hash, indices, grouped take).
    split_cpu_ns: AtomicU64,
    sent: AtomicU64,
    rows: AtomicU64,
}

struct Output {
    coalescer: Mutex<BatchCoalescer>,
    tx: mpsc::Sender<RecordBatch>,
}

fn thread_cpu_ns() -> u64 {
    unsafe {
        let mut t: libc::timespec = std::mem::zeroed();
        libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut t);
        t.tv_sec as u64 * 1_000_000_000 + t.tv_nsec as u64
    }
}

impl Output {
    fn locked(&self, st: &Stats, f: impl FnOnce(&mut BatchCoalescer)) -> Vec<RecordBatch> {
        st.locks.fetch_add(1, Relaxed);
        let mut g = match self.coalescer.try_lock() {
            Ok(g) => g,
            Err(TryLockError::WouldBlock) => {
                st.contended.fetch_add(1, Relaxed);
                let t = Instant::now();
                let g = self.coalescer.lock().unwrap();
                st.wait_ns.fetch_add(t.elapsed().as_nanos() as u64, Relaxed);
                g
            }
            Err(e) => panic!("{e}"),
        };
        let t = Instant::now();
        let c = thread_cpu_ns();
        f(&mut g);
        let out = drain(&mut g);
        st.held_cpu_ns.fetch_add(thread_cpu_ns() - c, Relaxed);
        st.held_ns.fetch_add(t.elapsed().as_nanos() as u64, Relaxed);
        out
    }
    async fn send(&self, st: &Stats, b: RecordBatch) {
        st.sent.fetch_add(1, Relaxed);
        st.rows.fetch_add(b.num_rows() as u64, Relaxed);
        self.tx.send(b).await.unwrap();
    }
}

fn drain(c: &mut BatchCoalescer) -> Vec<RecordBatch> {
    let mut v = vec![];
    while let Some(b) = c.next_completed_batch() {
        v.push(b);
    }
    v
}

fn schema() -> SchemaRef {
    let mut f = vec![Field::new("k", DataType::Int64, false)];
    f.extend((0..3).map(|i| Field::new(format!("i{i}"), DataType::Int64, false)));
    f.extend((0..4).map(|i| Field::new(format!("d{i}"), DataType::Decimal128(15, 2), false)));
    f.extend((0..3).map(|i| Field::new(format!("t{i}"), DataType::Date32, false)));
    f.extend((0..5).map(|i| Field::new(format!("s{i}"), DataType::Utf8View, false)));
    Arc::new(Schema::new(f))
}

/// 16 columns shaped like TPC-H lineitem as DataFusion reads it from Parquet.
fn batch(schema: &SchemaRef, rows: usize, rng: &mut StdRng) -> RecordBatch {
    let mut c: Vec<ArrayRef> = vec![];
    for _ in 0..4 {
        c.push(Arc::new(Int64Array::from_iter_values(
            (0..rows).map(|_| rng.random_range(0..1_000_000_000i64)),
        )));
    }
    for _ in 0..4 {
        c.push(Arc::new(
            Decimal128Array::from_iter_values((0..rows).map(|_| rng.random_range(0..1_000_000i128)))
                .with_precision_and_scale(15, 2)
                .unwrap(),
        ));
    }
    for _ in 0..3 {
        c.push(Arc::new(Date32Array::from_iter_values(
            (0..rows).map(|_| rng.random_range(0..10_000)),
        )));
    }
    for len in [1usize, 1, 17, 7, 27] {
        c.push(Arc::new(StringViewArray::from_iter_values((0..rows).map(|_| {
            (0..len).map(|_| rng.random_range(b'a'..=b'z') as char).collect::<String>()
        }))));
    }
    RecordBatch::try_new(schema.clone(), c).unwrap()
}

#[derive(Clone)]
struct Args {
    variant: Variant,
    inputs: usize,
    outputs: usize,
    batches: usize,
    batch_size: usize,
    cap: usize,
    threads: usize,
    mode: String,
}

fn index_partitions(b: &RecordBatch, n: usize, out: &mut [Vec<u32>]) {
    // Same hash as BatchPartitioner is not needed: only the split matters.
    let mut h = vec![0u64; b.num_rows()];
    datafusion_common::hash_utils::create_hashes(
        &b.columns()[..1],
        &datafusion_common::hash_utils::RandomState::with_seed(0),
        &mut h,
    )
    .unwrap();
    out.iter_mut().for_each(|v| v.clear());
    for (i, h) in h.iter().enumerate() {
        out[(h % n as u64) as usize].push(i as u32);
    }
}

async fn drive(a: Args, data: Arc<Vec<RecordBatch>>, input: usize, outs: Arc<Vec<Output>>, st: Arc<Stats>, read: Arc<AtomicU64>) {
    let schema = data[0].schema();
    let part = Partitioning::Hash(vec![Arc::new(Column::new("k", 0))], a.outputs);
    let mut p = BatchPartitioner::try_new(part, Time::new(), input, a.inputs).unwrap();
    let mut local: Vec<BatchCoalescer> = if a.variant == Variant::Local {
        (0..a.outputs).map(|_| BatchCoalescer::new(schema.clone(), a.batch_size)).collect()
    } else {
        vec![]
    };
    let mut idx = vec![vec![]; a.outputs];
    for n in 0..a.batches {
        let b = data[(n + input * 7) % data.len()].clone();
        read.fetch_add(b.num_rows() as u64, Relaxed);
        match a.variant {
            Variant::Shared => {
                let c = thread_cpu_ns();
                let pieces = p.partition_iter(b).unwrap();
                st.split_cpu_ns.fetch_add(thread_cpu_ns() - c, Relaxed);
                for r in pieces {
                    let (o, piece) = r.unwrap();
                    for x in outs[o].locked(&st, |c| c.push_batch(piece).unwrap()) {
                        outs[o].send(&st, x).await;
                    }
                }
            }
            Variant::Local => {
                for r in p.partition_iter(b).unwrap() {
                    let (o, piece) = r.unwrap();
                    local[o].push_batch(piece).unwrap();
                    for x in drain(&mut local[o]) {
                        outs[o].send(&st, x).await;
                    }
                }
            }
            Variant::Indices => {
                index_partitions(&b, a.outputs, &mut idx);
                for o in 0..a.outputs {
                    if idx[o].is_empty() {
                        continue;
                    }
                    let ia = UInt32Array::from(std::mem::take(&mut idx[o]));
                    let b = b.clone();
                    for x in outs[o].locked(&st, |c| c.push_batch_with_indices(b, &ia).unwrap()) {
                        outs[o].send(&st, x).await;
                    }
                }
            }
            Variant::Fanout => {
                let mut f = FuturesUnordered::new();
                for r in p.partition_iter(b).unwrap() {
                    let (o, piece) = r.unwrap();
                    let ready = outs[o].locked(&st, |c| c.push_batch(piece).unwrap());
                    if !ready.is_empty() {
                        let (outs, st) = (&outs, &st);
                        f.push(async move {
                            for x in ready {
                                outs[o].send(st, x).await;
                            }
                        });
                    }
                }
                while f.next().await.is_some() {}
            }
        }
    }
    for (o, mut c) in local.into_iter().enumerate() {
        c.finish_buffered_batch().unwrap();
        for x in drain(&mut c) {
            outs[o].send(&st, x).await;
        }
    }
}

fn cpu() -> (f64, i64) {
    unsafe {
        let mut u: libc::rusage = std::mem::zeroed();
        libc::getrusage(libc::RUSAGE_SELF, &mut u);
        let s = |t: libc::timeval| t.tv_sec as f64 + t.tv_usec as f64 / 1e6;
        (s(u.ru_utime) + s(u.ru_stime), u.ru_nvcsw)
    }
}

fn main() {
    let v: Vec<String> = std::env::args().skip(1).collect();
    let g = |k: &str, d: &str| -> String {
        v.iter().find_map(|x| x.strip_prefix(&format!("{k}=")).map(str::to_owned)).unwrap_or(d.into())
    };
    let n = |k: &str, d: usize| g(k, &d.to_string()).parse::<usize>().unwrap();
    let a = Args {
        variant: match g("variant", "shared").as_str() {
            "shared" => Variant::Shared,
            "local" => Variant::Local,
            "indices" => Variant::Indices,
            "fanout" => Variant::Fanout,
            x => panic!("{x}"),
        },
        inputs: n("inputs", 4),
        outputs: n("outputs", 64),
        batches: n("batches", 400),
        batch_size: 8192,
        cap: n("cap", 2),
        threads: n("threads", 4),
        mode: g("mode", "drain"),
    };
    let schema = schema();
    let mut rng = StdRng::seed_from_u64(42);
    let data = Arc::new((0..32).map(|_| batch(&schema, a.batch_size, &mut rng)).collect::<Vec<_>>());
    let rt = tokio::runtime::Builder::new_multi_thread().worker_threads(a.threads).enable_all().build().unwrap();
    let base = LIVE.load(Relaxed);
    PEAK.store(base, Relaxed);
    let t0 = TOTAL.load(Relaxed);
    let (c0, w0) = cpu();
    let start = Instant::now();
    let st = Arc::new(Stats::default());
    let read = Arc::new(AtomicU64::new(0));
    let got = Arc::new((0..a.outputs).map(|_| AtomicU64::new(0)).collect::<Vec<_>>());
    let stalled = Arc::new(AtomicBool::new(false));
    rt.block_on(async {
        let (mut outs, mut cons) = (vec![], vec![]);
        for o in 0..a.outputs {
            let (tx, mut rx) = mpsc::channel(a.cap);
            outs.push(Output { coalescer: Mutex::new(BatchCoalescer::new(schema.clone(), a.batch_size)), tx });
            let (got, stalled, a2) = (got.clone(), stalled.clone(), a.clone());
            cons.push(tokio::spawn(async move {
                if a2.mode == "stall" && o == 0 {
                    // Consumer 0 has opened its partition but does not read
                    // until every other output has gone quiet.
                    while !stalled.load(Relaxed) {
                        tokio::time::sleep(Duration::from_millis(5)).await;
                    }
                }
                let mut k = o;
                while let Some(b) = rx.recv().await {
                    got[o].fetch_add(b.num_rows() as u64, Relaxed);
                    k += 1;
                    if a2.mode == "bursty" && k % 8 == 0 {
                        // Same total pause for every consumer, staggered.
                        tokio::time::sleep(Duration::from_millis(40)).await;
                    }
                }
            }));
        }
        let outs = Arc::new(outs);
        let mut set = tokio::task::JoinSet::new();
        for i in 0..a.inputs {
            set.spawn(drive(a.clone(), data.clone(), i, outs.clone(), st.clone(), read.clone()));
        }
        if a.mode == "stall" {
            let sum = || got.iter().skip(1).map(|x| x.load(Relaxed)).sum::<u64>() + read.load(Relaxed);
            let mut last = u64::MAX;
            let mut quiet = 0;
            while quiet < 10 {
                tokio::time::sleep(Duration::from_millis(100)).await;
                let s = sum();
                quiet = if s == last { quiet + 1 } else { 0 };
                last = s;
            }
            let total = (a.inputs * a.batches * a.batch_size) as u64;
            println!(
                "STALL variant={:?} inputs={} outputs={} cap={} input_rows_read={} of {} ({:.1}%) rows_delivered_to_other_outputs={} live_MiB={:.1}",
                a.variant, a.inputs, a.outputs, a.cap, read.load(Relaxed), total,
                100.0 * read.load(Relaxed) as f64 / total as f64,
                got.iter().skip(1).map(|x| x.load(Relaxed)).sum::<u64>(),
                (LIVE.load(Relaxed) - base) as f64 / 1048576.0
            );
            stalled.store(true, Relaxed);
        }
        while let Some(r) = set.join_next().await {
            r.unwrap();
        }
        if a.variant != Variant::Local {
            for o in outs.iter() {
                for x in o.locked(&st, |c| c.finish_buffered_batch().unwrap()) {
                    o.send(&st, x).await;
                }
            }
        }
        drop(outs);
        for c in cons {
            c.await.unwrap();
        }
    });
    let wall = start.elapsed().as_secs_f64();
    let (c1, w1) = cpu();
    let rows: u64 = got.iter().map(|x| x.load(Relaxed)).sum();
    assert_eq!(rows, (a.inputs * a.batches * a.batch_size) as u64);
    let l = |x: &AtomicU64| x.load(Relaxed);
    println!(
        "variant={:?} mode={} inputs={} outputs={} cap={} threads={} wall_s={:.3} cpu_s={:.2} Mrows/cpu_s={:.2} locks={} contended={} ({:.2}%) wait_ms={:.1} held_ms={:.0} held_cpu_ms={:.0} split_cpu_ms={:.0} batches_out={} avg_rows={:.0} alloc_MiB={:.0} peak_MiB={:.1} vcsw={}",
        a.variant, a.mode, a.inputs, a.outputs, a.cap, a.threads, wall, c1 - c0, rows as f64 / 1e6 / (c1 - c0),
        l(&st.locks), l(&st.contended), 100.0 * l(&st.contended) as f64 / l(&st.locks).max(1) as f64,
        l(&st.wait_ns) as f64 / 1e6, l(&st.held_ns) as f64 / 1e6,
        l(&st.held_cpu_ns) as f64 / 1e6, l(&st.split_cpu_ns) as f64 / 1e6, l(&st.sent),
        rows as f64 / l(&st.sent) as f64, (TOTAL.load(Relaxed) - t0) as f64 / 1048576.0,
        (PEAK.load(Relaxed) - base) as f64 / 1048576.0, w1 - w0
    );
}
