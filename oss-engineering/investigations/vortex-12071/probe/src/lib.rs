//! Counting allocator (deterministic bytes / calls) around mimalloc, and shared fixtures.
use std::alloc::{GlobalAlloc, Layout};
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

pub struct Counting;
pub static BYTES: AtomicU64 = AtomicU64::new(0);
pub static CALLS: AtomicU64 = AtomicU64::new(0);
static M: mimalloc::MiMalloc = mimalloc::MiMalloc;

unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { M.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { M.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { M.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        BYTES.fetch_add(n.saturating_sub(l.size()) as u64, Relaxed);
        CALLS.fetch_add(1, Relaxed);
        unsafe { M.realloc(p, l, n) }
    }
}

/// (bytes requested, allocation calls) while running `f`.
pub fn allocs<T>(f: impl FnOnce() -> T) -> (u64, u64) {
    let (b, c) = (BYTES.load(Relaxed), CALLS.load(Relaxed));
    let out = f();
    let r = (BYTES.load(Relaxed) - b, CALLS.load(Relaxed) - c);
    drop(out);
    r
}

pub struct Rng(pub u64);
impl Rng {
    pub fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
}
