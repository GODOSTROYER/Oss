//! SQL queries through the published datafusion 56.0.0, with arrow-ord replaced by a copy
//! that can switch at run time between the unmodified kernel and a quick Option A.
//! usage: e2e [filter]
use arrow_ord::sort::experiment;
use async_trait::async_trait;
use datafusion::arrow::array::*;
use datafusion::arrow::buffer::OffsetBuffer;
use datafusion::arrow::compute::concat_batches;
use datafusion::arrow::datatypes::*;
use datafusion::arrow::ipc::writer::FileWriter;
use datafusion::catalog::streaming::StreamingTable;
use datafusion::common::Result;
use datafusion::dataframe::DataFrameWriteOptions;
use datafusion::datasource::MemTable;
use datafusion::execution::TaskContext;
use datafusion::execution::runtime_env::RuntimeEnvBuilder;
use datafusion::physical_plan::stream::RecordBatchStreamAdapter;
use datafusion::physical_plan::streaming::PartitionStream;
use datafusion::physical_plan::{SendableRecordBatchStream, displayable};
use datafusion::prelude::*;
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::Instant;

struct Counting;
static BYTES: AtomicU64 = AtomicU64::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        BYTES.fetch_add(n.saturating_sub(l.size()) as u64, Relaxed);
        unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static A: Counting = Counting;

struct Rng(u64);
impl Rng {
    fn below(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0 % n
    }
}

/// ts (ascending, `per_ts` rows each), id (shuffled), tags List<Int64> of 0..=2*avg items,
/// d Dictionary<Int32, Utf8> with `dict` values shared by every row
fn batch(rows: usize, avg: u64, per_ts: usize, dict: usize) -> RecordBatch {
    let mut r = Rng(0x9E3779B97F4A7C15);
    let mut offsets = vec![0i32];
    for _ in 0..rows {
        offsets.push(offsets.last().unwrap() + r.below(2 * avg + 1) as i32);
    }
    let n = *offsets.last().unwrap();
    let child = Int64Array::from_iter_values((0..n).map(|_| r.below(1_000_000) as i64));
    let tags = ListArray::new(
        Arc::new(Field::new_list_field(DataType::Int64, true)),
        OffsetBuffer::new(offsets.into()),
        Arc::new(child),
        None,
    );
    let ts = Int64Array::from_iter_values((0..rows).map(|i| (i / per_ts) as i64));
    let id = Int64Array::from_iter_values((0..rows).map(|_| r.below(1 << 40) as i64));
    let d = DictionaryArray::<Int32Type>::new(
        Int32Array::from_iter_values((0..rows).map(|_| r.below(dict as u64) as i32)),
        Arc::new(StringArray::from_iter_values(
            (0..dict).map(|i| format!("value-{:08}", (i * 7919) % dict)),
        )),
    );
    let schema = Schema::new(vec![
        Field::new("ts", DataType::Int64, false),
        Field::new("id", DataType::Int64, false),
        Field::new("tags", tags.data_type().clone(), false),
        Field::new("d", d.data_type().clone(), false),
    ]);
    let cols: Vec<ArrayRef> = vec![Arc::new(ts), Arc::new(id), Arc::new(tags), Arc::new(d)];
    RecordBatch::try_new(Arc::new(schema), cols).unwrap()
}

/// A source declared unbounded and ordered by ts; it ends so that the query can be timed.
#[derive(Debug)]
struct Source(Vec<RecordBatch>);
#[async_trait]
impl PartitionStream for Source {
    fn schema(&self) -> &SchemaRef {
        self.0[0].schema_ref()
    }
    fn execute(&self, _: Arc<TaskContext>) -> SendableRecordBatchStream {
        let b: Vec<Result<RecordBatch>> = self.0.iter().cloned().map(Ok).collect();
        Box::pin(RecordBatchStreamAdapter::new(self.schema().clone(), futures::stream::iter(b)))
    }
}

fn context(partitions: usize, memory: Option<usize>) -> Result<SessionContext> {
    let mut rt = RuntimeEnvBuilder::new();
    if let Some(m) = memory {
        rt = rt.with_memory_limit(m, 1.0);
    }
    let config = SessionConfig::new().with_target_partitions(partitions);
    Ok(SessionContext::new_with_config_rt(config, rt.build_arc()?))
}

/// Runs `sql` in both modes and checks that the sort key column comes out identical.
async fn case(name: &str, ctx: &SessionContext, sql: &str, key: &str) -> Result<()> {
    if std::env::args().nth(1).is_some_and(|f| !name.contains(&f)) {
        return Ok(());
    }
    let plan = ctx.sql(sql).await?.create_physical_plan().await?;
    let mut ops: Vec<String> = vec![];
    for l in displayable(plan.as_ref()).indent(false).to_string().lines() {
        ops.push(l.trim().split([':', ' ']).next().unwrap().to_string());
    }
    eprintln!("[{name}]\n  {sql}\n  {}", ops.join(" <- "));
    let mut keys = vec![];
    for (mode, on) in [("stock", false), ("Option A", true)] {
        experiment::set_option_a(on);
        let (mut best, mut bytes, mut counts, mut out) = (f64::MAX, 0, (0, 0, 0), vec![]);
        for _ in 0..3 {
            let df = ctx.sql(sql).await?;
            experiment::take();
            let b = BYTES.load(Relaxed);
            let t = Instant::now();
            out = df.collect().await?;
            best = best.min(t.elapsed().as_secs_f64() * 1e3);
            bytes = BYTES.load(Relaxed) - b;
            counts = experiment::take();
        }
        let all = concat_batches(&out[0].schema(), &out)?;
        keys.push(all.column_by_name(key).unwrap().clone());
        let (calls, ranked, visible) = counts;
        println!(
            "| {name} | {mode} | {} | {calls} | {ranked} | {visible} | {:.1} | {best:.0} |",
            all.num_rows(),
            bytes as f64 / 1048576.0
        );
    }
    assert_eq!(&keys[0], &keys[1], "{name}");
    Ok(())
}

#[tokio::main]
async fn main() -> Result<()> {
    println!("| case | kernel | rows out | list/dict sorts | child values ranked | values visible | MiB allocated | ms, best of 3 (indicative) |");
    println!("|---|---|---:|---:|---:|---:|---:|---:|");
    let dir = std::env::temp_dir().join("arrow-sort-e2e");
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir)?;

    // ---- one large in-memory batch
    for (label, avg) in [("avg 4", 4), ("avg 16", 16)] {
        let b = batch(262_144, avg, 1, 100).project(&[0, 1, 2])?;
        let table = MemTable::try_new(b.schema(), vec![vec![b]])?;
        let ctx = context(1, None)?;
        ctx.register_table("t", Arc::new(table))?;
        case(&format!("mem, one 262144-row batch, {label}"), &ctx, "SELECT id, tags FROM t ORDER BY tags", "tags").await?;
        let ctx4 = context(4, None)?;
        ctx4.register_table("t", ctx.table_provider("t").await?)?;
        case(&format!("mem, one 262144-row batch, {label}, 4 partitions"), &ctx4, "SELECT id, tags FROM t ORDER BY tags", "tags").await?;
        if avg == 16 {
            case("mem, window PARTITION BY tags", &ctx, "SELECT tags, row_number() OVER (PARTITION BY tags) AS n FROM t", "tags").await?;
            case("control mem, LIMIT 10", &ctx, "SELECT id, tags FROM t ORDER BY tags LIMIT 10", "tags").await?;
            case("control mem, two keys", &ctx, "SELECT id, tags FROM t ORDER BY tags, id", "tags").await?;
        }
    }

    // ---- files holding the same rows: Arrow IPC with 65536-row batches, and Parquet
    let b = batch(262_144, 16, 1, 100).project(&[0, 1, 2])?;
    let ipc = dir.join("t.arrow");
    let mut w = FileWriter::try_new(std::fs::File::create(&ipc)?, &b.schema())?;
    for o in (0..b.num_rows()).step_by(65_536) {
        w.write(&b.slice(o, 65_536))?;
    }
    w.finish()?;
    let ctx = context(1, None)?;
    ctx.register_arrow("ipc", ipc.to_str().unwrap(), Default::default()).await?;
    let pq = dir.join("t.parquet");
    ctx.read_batch(b)?.write_parquet(pq.to_str().unwrap(), DataFrameWriteOptions::new().with_single_file_output(true), None).await?;
    ctx.register_parquet("pq", pq.to_str().unwrap(), Default::default()).await?;
    case("IPC file, 65536-row batches, avg 16", &ctx, "SELECT id, tags FROM ipc ORDER BY tags", "tags").await?;
    case("control Parquet file, avg 16", &ctx, "SELECT id, tags FROM pq ORDER BY tags", "tags").await?;

    // ---- aggregate output, sorted by the aggregated list (262144 rows, 65536 groups, ~4 per group)
    let b = batch(262_144, 1, 1, 100);
    for (parts, label) in [(1, "1 partition"), (4, "4 partitions")] {
        let ctx = context(parts, None)?;
        ctx.register_table("t", Arc::new(MemTable::try_new(b.schema(), vec![vec![b.clone()]])?))?;
        case(&format!("GROUP BY then ORDER BY array_agg, {label}"), &ctx,
            "SELECT id % 65536 AS g, count(*) AS c, repeat('x', 100) || (id % 65536) AS pad, array_agg(id ORDER BY id) AS a FROM t GROUP BY id % 65536 ORDER BY a", "a").await?;
    }

    // ---- unbounded source already ordered by ts: PartialSortExec
    for per_ts in [8, 100, 1000] {
        let b = batch(16 * 8192, 8, per_ts, 1000);
        let parts: Vec<_> = (0..16).map(|i| b.slice(i * 8192, 8192)).collect();
        // rebuild each batch so that nothing upstream of the operator is sliced
        let idx = UInt32Array::from_iter_values(0..8192);
        let parts: Vec<_> = parts.iter().map(|p| datafusion::arrow::compute::take_record_batch(p, &idx).unwrap()).collect();
        let table = StreamingTable::try_new(b.schema(), vec![Arc::new(Source(parts))])?
            .with_infinite_table(true)
            .with_sort_order(vec![col("ts").sort(true, false)]);
        let ctx = context(1, None)?;
        ctx.register_table("s", Arc::new(table))?;
        case(&format!("stream ordered by ts, {per_ts} rows per ts"), &ctx, "SELECT ts, tags FROM s ORDER BY ts, tags", "tags").await?;
        case(&format!("stream, dictionary of 1000, {per_ts} rows per ts"), &ctx, "SELECT ts, d FROM s ORDER BY ts, d", "d").await?;
        if per_ts == 8 {
            case("control stream, three keys", &ctx, "SELECT ts, tags, id FROM s ORDER BY ts, tags, id", "tags").await?;
        }
    }
    std::fs::remove_dir_all(&dir)?;
    Ok(())
}
