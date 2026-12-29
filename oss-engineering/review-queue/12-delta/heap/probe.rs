//! Count process-wide requested heap bytes held at stream exhaustion and allocation
//! calls since snapshot construction. Run one local Delta log per process.
use std::alloc::{GlobalAlloc, Layout, System};
use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use delta_kernel::Snapshot;
use delta_kernel::arrow::array::{Array, MapArray, StringArray, StructArray};
use delta_kernel::expressions::{Predicate, expr};
use delta_kernel::incremental_scan::IncrementalScanSummary;
use delta_kernel::log_replay::FileActionKey;
use delta_kernel::object_store::local::LocalFileSystem;
use test_utils::delta_kernel_default_engine::DefaultEngineBuilder;
use test_utils::{get_column, into_record_batch};
use url::Url;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args().skip(1);
    let case = args.next().expect("supply a workload name");
    let path = PathBuf::from(args.next().expect("supply a generated table"));
    // Load the chronological replay and reserve the selection check before sampling.
    let expected: HashMap<String, (String, u64)> = if case == "retag" {
        serde_json::from_slice(&std::fs::read(path.join("expected.json"))?)?
    } else {
        HashMap::new()
    };
    let mut emitted = HashSet::with_capacity(expected.len());
    let filtered = matches!(case.as_str(), "pruned" | "mixed_pruned" | "retag");
    let url = Url::from_directory_path(std::fs::canonicalize(path)?).unwrap();
    let width = args
        .next()
        .map(|arg| arg.parse::<std::num::NonZeroUsize>())
        .transpose()?;
    assert!(args.next().is_none(), "unexpected extra arguments");
    let mut engine = DefaultEngineBuilder::new(Arc::new(LocalFileSystem::new()));
    if let Some(limit) = width {
        engine = engine.with_batch_size(limit);
    }
    let engine = engine.build();

    // GIVEN: The snapshot has only JSON commits. Version zero seeds any removed files.
    let snapshot = Snapshot::builder_for(url).build(&engine)?;
    let version = snapshot.version();
    let live_before = LIVE.load(Relaxed);
    let calls_before = CALLS.load(Relaxed);

    // WHEN: Consume the live Add stream without holding any output batches.
    // Keep the same snapshot live on both sides of the allocation measurement.
    let mut builder = snapshot
        .clone()
        .incremental_scan_builder(0 /* base_version */);
    if filtered {
        builder =
            builder.with_predicate(Arc::new(Predicate::from_expr(expr!(col("value") > 25i32))));
    }
    let mut stream = builder
        .build(&engine)?
        .expect("expected complete JSON range");
    let mut selected = 0;
    let mut batches = 0usize;
    let mut widest = 0usize;
    for batch in stream.by_ref() {
        let batch = batch?;
        batches += 1;
        widest = widest.max(batch.data().len());
        let mask = batch.selection_vector();
        selected += mask.iter().filter(|x| **x).count() + (batch.data().len() - mask.len());
        if case == "retag" {
            // Borrow keys from the oracle. A stale Add has the right path but an older tag.
            let (data, selection) = batch.into_parts();
            let rows = into_record_batch(data);
            let adds = get_column!(rows, "add", StructArray);
            let paths = get_column!(adds, "path", StringArray);
            let tags = get_column!(adds, "tags", MapArray);
            let keys = get_column!(tags.entries(), "key", StringArray);
            let epochs = get_column!(tags.entries(), "value", StringArray);
            for i in 0..rows.num_rows() {
                if !selection.get(i).copied().unwrap_or(true) {
                    continue;
                }
                assert!(adds.is_valid(i) && paths.is_valid(i) && tags.is_valid(i));
                let (path, (kind, version)) = expected.get_key_value(paths.value(i)).unwrap();
                assert_eq!(kind, "add");
                assert!(
                    emitted.insert(path.as_str()),
                    "duplicate selected Add {path}"
                );
                let offsets = tags.value_offsets();
                assert_eq!(offsets[i + 1] - offsets[i], 1);
                let pos = usize::try_from(offsets[i])?;
                assert!(tags.entries().is_valid(pos) && keys.is_valid(pos) && epochs.is_valid(pos));
                assert_eq!(keys.value(pos), "indexEpoch");
                assert_eq!(epochs.value(pos).parse::<u64>()?, *version);
            }
        }
    }
    let live = LIVE.load(Relaxed).checked_sub(live_before).unwrap();
    let calls = CALLS.load(Relaxed) - calls_before;

    // THEN: Verify selection and both summary sets outside the measurement.
    let summary = stream.into_summary()?;
    assert_eq!(summary.base_version, 0);
    assert_eq!(summary.target_version, version);
    assert_eq!(selected, summary.live_adds.len());
    if case == "retag" {
        let mut adds = 0;
        let mut removes = 0;
        for (path, (kind, _)) in &expected {
            let key = FileActionKey::new(path.as_str(), None);
            assert_eq!(summary.live_adds.contains(&key), kind == "add");
            assert_eq!(summary.removes.contains(&key), kind == "remove");
            adds += usize::from(kind == "add");
            removes += usize::from(kind == "remove");
        }
        assert_eq!(emitted.len(), adds);
        assert_eq!(summary.live_adds.len(), adds);
        assert_eq!(summary.removes.len(), removes);
    } else {
        verify_keys(&case, &summary);
    }
    if let Some(limit) = width {
        assert!(batches > 0 && widest > 0 && widest <= limit.get());
        eprintln!(
            "{case} width={limit} batches={batches} widest={widest} selected={selected} exact_tags={}",
            emitted.len()
        );
    }
    println!("{case}_live_bytes {live}");
    println!("{case}_allocation_calls {calls}");
    Ok(())
}

fn verify_keys(case: &str, summary: &IncrementalScanSummary) {
    let actions = usize::try_from(summary.target_version).unwrap() * 1_000;
    let (adds, removes) = match case {
        "append" => (actions, 0),
        "pruned" => (actions / 10, 0),
        "mixed_pruned" => (actions / 20, actions / 2),
        "dv" => (actions / 2, actions / 2),
        _ => panic!("unknown case {case}"),
    };
    assert_eq!(summary.live_adds.len(), adds);
    assert_eq!(summary.removes.len(), removes);
    for n in 0..adds {
        let key = match case {
            "append" => expected_key(n, None),
            "pruned" => expected_key(10 * n, None),
            "mixed_pruned" => expected_key(20 * n, None),
            "dv" => expected_key(n, Some(2)),
            _ => unreachable!(),
        };
        assert!(summary.live_adds.contains(&key), "missing Add {key:?}");
    }
    for n in 0..removes {
        let key = if case == "dv" {
            expected_key(n, Some(1))
        } else {
            expected_key(2 * n + 1, None)
        };
        assert!(summary.removes.contains(&key), "missing Remove {key:?}");
    }
}

fn expected_key(index: usize, generation: Option<u8>) -> FileActionKey {
    let path = format!(
        "event_date=2026-{:02}-{:02}/part-{:05}-{:08x}-1f2e-4d3c-8b7a-{index:012x}-c000.snappy.parquet",
        index % 12 + 1,
        index % 28 + 1,
        index % 200,
        (index as u32).wrapping_mul(2_654_435_761),
    );
    let dv = generation.map(|g| format!("u{g:02}{:018}@{}", index / 100, index % 100 * 48 + 1));
    FileActionKey::new(path, dv)
}

#[global_allocator]
static COUNTING: Counting = Counting;
struct Counting;
static LIVE: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);

fn record(ptr: *mut u8, old_size: usize, new_size: usize) -> *mut u8 {
    if !ptr.is_null() {
        CALLS.fetch_add(1, Relaxed);
        LIVE.fetch_add(new_size.wrapping_sub(old_size), Relaxed);
    }
    ptr
}

// SAFETY: Forward each allocation unchanged to System. Counter updates neither
// allocate nor panic. A failed realloc leaves the original block live.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(unsafe { System.alloc(layout) }, 0, layout.size())
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(unsafe { System.alloc_zeroed(layout) }, 0, layout.size())
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(
            unsafe { System.realloc(ptr, layout, size) },
            layout.size(),
            size,
        )
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(ptr, layout) };
    }
}
