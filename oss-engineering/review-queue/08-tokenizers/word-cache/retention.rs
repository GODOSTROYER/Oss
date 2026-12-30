// Run as a tokenizers workspace example. One process per scenario, serial BPE.
// The meter counts allocation requests, including the new size on reallocation.
// It tracks requested live bytes, not allocator overhead or resident memory.
use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use tokenizers::EncodeOptions;

static LIVE: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static REQUESTED: AtomicUsize = AtomicUsize::new(0);

struct Meter;
#[global_allocator]
static ALLOC: Meter = Meter;

fn record(p: *mut u8, old: usize, new: usize) -> *mut u8 {
    if !p.is_null() {
        LIVE.fetch_add(new.wrapping_sub(old), Relaxed);
        CALLS.fetch_add(1, Relaxed);
        REQUESTED.fetch_add(new, Relaxed);
    }
    p
}

// SAFETY: Forward the original arguments to System. Counting only touches atomics.
// GlobalAlloc's default alloc_zeroed calls this implementation of alloc.
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(unsafe { System.alloc(layout) }, 0, layout.size())
    }
    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(p, layout) }
    }
    unsafe fn realloc(&self, p: *mut u8, old: Layout, size: usize) -> *mut u8 {
        record(unsafe { System.realloc(p, old, size) }, old.size(), size)
    }
}

const BUDGET: usize = 16 * (65_536 + 16);
const MIB: usize = 1 << 20;
const JSON: &str = r#"{"version":"2.0","added_tokens":[],"model":{"type":"BPE","byte_level":false,"vocab":{"a":0,"b":1},"merges":[]}}"#;

fn main() {
    let scenario = std::env::args().nth(1).unwrap();
    let first = BUDGET * 3 / 4;
    let second = BUDGET - first;
    let lengths: &[(usize, usize)] = match scenario.as_str() {
        "giant" => &[
            (6 * MIB, 1),
            (6 * MIB, 1),
            (1, 10_000),
            (3, 1),
            (6 * MIB, 1),
            (4, 1),
            (4, 1),
        ],
        "fill" => &[(first, 1), (second, 1), (first, 2), (second, 2)],
        "edge" => &[(BUDGET, 1), (BUDGET + 1, 1), (BUDGET + 1, 2), (BUDGET, 1)],
        "mixed" => &[(2 * MIB, 1), (4, 1), (2 * MIB, 1), (4, 1)],
        "shrink" => &[(2 * MIB, 1), (2 * MIB - 1, 1), (2 * MIB, 1)],
        "normal" => &[
            (2, 3),
            (3, 3),
            (4, 3),
            (128, 3),
            (32 * 1024, 3),
            (1, 10_000),
            (32 * 1024, 1),
        ],
        _ => panic!("unknown scenario"),
    };
    let n = lengths.iter().map(|x| x.0).max().unwrap();
    let input = if scenario == "giant" {
        "a".repeat(n)
    } else {
        "ab".repeat(n.div_ceil(2))
    };
    let mut out = Vec::with_capacity(n + 16);
    let tk = tokenizers::from_str(JSON).unwrap();
    let options = EncodeOptions::no_specials();
    tk.encode_into("a", &options, &mut out).unwrap();
    assert_eq!(out[0].id(), 0);
    println!("scenario,step,bytes,repeats,live_delta,calls,requested");
    let warm = LIVE.load(Relaxed) as isize;
    for (step, &(bytes, repeats)) in lengths.iter().enumerate() {
        let calls = CALLS.load(Relaxed);
        let requested = REQUESTED.load(Relaxed);
        for _ in 0..repeats {
            out.clear();
            tk.encode_into(&input[..bytes], &options, &mut out).unwrap();
            assert_eq!(out.len(), bytes);
            assert!(
                out.iter()
                    .zip(input.bytes())
                    .all(|(id, c)| id.id() == u32::from(c - b'a'))
            );
        }
        let delta = LIVE.load(Relaxed) as isize - warm;
        let calls = CALLS.load(Relaxed) - calls;
        let requested = REQUESTED.load(Relaxed) - requested;
        println!("{scenario},{step},{bytes},{repeats},{delta},{calls},{requested}");
    }
    std::hint::black_box((&tk, &input, &out));
}
