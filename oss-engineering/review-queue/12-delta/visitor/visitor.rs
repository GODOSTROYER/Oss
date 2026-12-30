// extract.py includes the exact visitor loop, key and baseline seen-set code.
// Supply already decoded file actions. No log files or engine are involved.
#![allow(dead_code)]

use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::collections::HashSet as StdSet;
use std::hash::{BuildHasher, DefaultHasher};
use std::sync::atomic::AtomicBool;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

const NUM_GETTERS: usize = 9;
const N: usize = 4096;
static HASHES: AtomicUsize = AtomicUsize::new(0);
static READS: AtomicUsize = AtomicUsize::new(0);

// Only allocations requested during visit count. The probe is single-threaded.
static ACTIVE: AtomicBool = AtomicBool::new(false);
static REQUESTS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
struct Allocator;
#[global_allocator]
static ALLOCATOR: Allocator = Allocator;

fn record(size: usize) {
    if ACTIVE.load(Relaxed) {
        REQUESTS.fetch_add(1, Relaxed);
        BYTES.fetch_add(size, Relaxed);
    }
}

// SAFETY: each call forwards the caller's original pointer, layout and size
// unchanged to System. The counters allocate no memory and cannot panic.
unsafe impl GlobalAlloc for Allocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(size);
        unsafe { System.realloc(p, layout, size) }
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        unsafe { System.dealloc(p, layout) }
    }
}

struct Counted;
impl BuildHasher for Counted {
    type Hasher = DefaultHasher;
    fn build_hasher(&self) -> DefaultHasher {
        HASHES.fetch_add(1, Relaxed);
        DefaultHasher::new()
    }
}
type HashSet<T> = StdSet<T, Counted>;
#[derive(Debug, PartialEq)]
enum KernelError {
    InternalError(String),
    Getter(usize),
}
type KernelResult<T> = Result<T, KernelError>;
macro_rules! require {
    ($cond:expr,$error:expr) => {
        if !$cond {
            return Err($error);
        }
    };
}
#[cfg(base)]
macro_rules! trace {
    ($($t:tt)*) => {};
}
include!(env!("DELTA_VISITOR"));

#[cfg(base)]
struct FileActionDeduplicator<'seen> {
    seen_file_keys: &'seen mut HashSet<FileActionKey>,
    is_log_batch: bool,
}
#[cfg(after)]
struct FileActionExtractor;

#[derive(Clone, Copy, Debug, PartialEq)]
enum Action {
    Keep,
    Prune,
    Remove,
    Skip,
    Fault,
}
use Action::*;
type Row = (Action, usize);

fn key(id: usize) -> FileActionKey {
    FileActionKey {
        path: format!("part-{}", id / 3),
        dv_unique_id: match id % 3 {
            0 => None,
            v => Some(format!("dv@{v}")),
        },
    }
}
trait GetData<'a> {
    fn read(&self, i: usize) -> KernelResult<Option<FileActionInfo>>;
}
// Each getter moves an already owned result into the loop exactly once.
struct Batch(Vec<Cell<Option<KernelResult<Option<FileActionInfo>>>>>);
impl Batch {
    fn new(part: &[Row]) -> Self {
        Self(
            part.iter()
                .enumerate()
                .map(|(i, &(kind, id))| {
                    let row = match kind {
                        Skip => Ok(None),
                        Fault => Err(KernelError::Getter(i)),
                        _ => Ok(Some(FileActionInfo {
                            key: key(id),
                            is_add: kind != Remove,
                            size: 0,
                        })),
                    };
                    Cell::new(Some(row))
                })
                .collect(),
        )
    }
}
impl<'a> GetData<'a> for Batch {
    fn read(&self, i: usize) -> KernelResult<Option<FileActionInfo>> {
        READS.fetch_add(1, Relaxed);
        self.0[i].take().expect("record read twice")
    }
}
trait Input {
    fn extract_file_action<'a>(
        &self,
        i: usize,
        getters: &[&'a dyn GetData<'a>],
        skip_removes: bool,
    ) -> KernelResult<Option<FileActionInfo>> {
        assert!(!skip_removes);
        getters[0].read(i)
    }
}
#[cfg(base)]
impl Input for FileActionDeduplicator<'_> {}
#[cfg(after)]
impl Input for FileActionExtractor {}

#[derive(Debug, PartialEq)]
struct ResultRow {
    reads: usize,
    selected: usize,
    hashes: usize,
    requests: usize,
    bytes: usize,
}
fn replay(rows: &[Row], width: usize, populated: bool) -> ResultRow {
    // GIVEN: start empty, or with one live Add, pruned Add and Remove on the same path.
    // Reserve enough capacity to keep table resizing outside the measurement.
    let seed: &[(Action, usize)] = if populated {
        &[(Keep, 0), (Prune, 1), (Remove, 2)]
    } else {
        &[]
    };
    let mut live = HashSet::with_capacity_and_hasher(N + 3, Counted);
    let mut removed = HashSet::with_capacity_and_hasher(N + 3, Counted);
    let mut other = HashSet::with_capacity_and_hasher(N + 3, Counted);
    if populated {
        live.insert(key(0));
        removed.insert(key(2));
        other.insert(key(1));
        #[cfg(base)]
        other.extend([key(0), key(2)]);
    }

    // WHEN: feed newest-first batches, stopping at the first failing getter.
    let mut actual = vec![false; rows.len()];
    REQUESTS.store(0, Relaxed);
    BYTES.store(0, Relaxed);
    HASHES.store(0, Relaxed);
    READS.store(0, Relaxed);
    let mut failure = None;
    for (batch_no, part) in rows.chunks(width).enumerate() {
        let offset = batch_no * width;
        let source = Batch::new(part);
        let keep: Vec<bool> = part.iter().map(|(action, _)| *action == Keep).collect();
        let mut visitor = IncrementalDedupVisitor {
            #[cfg(base)]
            deduplicator: FileActionDeduplicator {
                seen_file_keys: &mut other,
                is_log_batch: true,
            },
            #[cfg(after)]
            extractor: FileActionExtractor,
            #[cfg(after)]
            pruned_adds: &mut other,
            keep_add: &keep,
            adds_sel: &mut actual[offset..offset + part.len()],
            live_adds: &mut live,
            removes: &mut removed,
        };
        ACTIVE.store(true, Relaxed);
        let result = visitor.visit(part.len(), &[&source as &dyn GetData; NUM_GETTERS]);
        ACTIVE.store(false, Relaxed);
        if let Err(e) = result {
            failure = Some(e);
            break;
        }
    }
    let hashes = HASHES.load(Relaxed);
    let requests = REQUESTS.load(Relaxed);
    let bytes = BYTES.load(Relaxed);
    let reads = READS.load(Relaxed);

    // THEN: independent chronological overwrites recover the exact winning positions.
    // The row at the fault is read once. Later actions cannot affect any of the sets.
    let fault = rows.iter().position(|(a, _)| *a == Fault);
    let len = fault.unwrap_or(rows.len());
    assert_eq!(failure, fault.map(|i| KernelError::Getter(i % width)));
    assert_eq!(reads, len + usize::from(fault.is_some()));
    // Every baseline clone copies the path and any DV id, even for a duplicate.
    // Check the observed allocations against those lengths, independent of the visitor.
    let mut expected = (0, 0);
    if cfg!(base) {
        for &(kind, id) in &rows[..len] {
            if kind != Skip {
                let k = key(id);
                expected.0 += 1 + usize::from(k.dv_unique_id.is_some());
                expected.1 += k.path.len() + k.dv_unique_id.as_ref().map_or(0, String::len);
            }
        }
    }
    assert_eq!((requests, bytes), expected);
    let mut winners = vec![None; N + 3];
    for (i, &(kind, id)) in rows[..len].iter().enumerate().rev() {
        if kind != Skip {
            winners[id] = Some((kind, Some(i)))
        }
    }
    for &(kind, id) in seed {
        winners[id] = Some((kind, None))
    }
    let mut selected = vec![false; rows.len()];
    let mut want = [StdSet::new(), StdSet::new(), StdSet::new()];
    for (id, entry) in winners.into_iter().enumerate() {
        if let Some((kind, index)) = entry {
            let k = key(id);
            #[cfg(base)]
            want[2].insert(k.clone());
            match kind {
                Keep => {
                    want[0].insert(k);
                    if let Some(i) = index {
                        selected[i] = true
                    }
                }
                Remove => {
                    want[1].insert(k);
                }
                Prune => {
                    #[cfg(after)]
                    want[2].insert(k);
                }
                _ => unreachable!(),
            }
        }
    }
    assert_eq!(actual, selected);
    for (got, expected) in [live, removed, other].iter().zip(want) {
        assert_eq!(got.len(), expected.len());
        assert!(got.iter().all(|k| expected.contains(k)));
    }
    ResultRow {
        reads,
        selected: selected.iter().filter(|&&x| x).count(),
        hashes,
        requests,
        bytes,
    }
}
fn main() {
    let side = if cfg!(base) { "base" } else { "after" };
    let check = |name: &str, rows: Vec<Row>| {
        for (state, populated) in [("empty", false), ("seeded", true)] {
            let result = replay(&rows, N, populated);
            for width in [1, 31] {
                assert_eq!(replay(&rows, width, populated), result)
            }
            println!(
                "{side} {name} {state} {} {} {} {} {}",
                result.reads, result.selected, result.hashes, result.requests, result.bytes
            );
        }
    };
    for (index, (name, kind)) in [("live", Keep), ("pruned", Prune), ("remove", Remove)]
        .into_iter()
        .enumerate()
    {
        check(
            &format!("new-{name}"),
            (3..N + 3).map(|id| (kind, id)).collect(),
        );
        check(&format!("repeat-{name}"), vec![(kind, index); N]);
    }
    check(
        "cross-kind",
        (0..N)
            .map(|i| ([Keep, Prune, Remove][i % 3], (i / 3) % 3))
            .collect(),
    );
    let mix: Vec<Row> = (0..N)
        .map(|i| ([Keep, Remove, Prune, Keep, Skip][i % 5], i % 257 + 3))
        .collect();
    check("mixed", mix.clone());
    for fault in [0, 1, 30, 31, 32, 256, 257, N - 1] {
        let mut rows = mix.clone();
        rows[fault] = (Fault, 0);
        check(&format!("fault-{fault}"), rows);
    }
}
