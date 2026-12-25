//! Attributes heap memory retained by a pooled `Tokenizer` after one encode.
//! usage: heapattr <tokenizer.json|tiny> <input: a|dna|cjk|file:PATH> <bytes> [threads] [--sites]
//! Deterministic: counts requested bytes in a wrapping global allocator, not RSS (RSS also printed).
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::*};
use std::sync::Mutex;
use tokenizers::pipeline::EncodeOptions;

static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static SITES_ON: AtomicBool = AtomicBool::new(false);
static SITES: Mutex<Option<HashMap<usize, (usize, String)>>> = Mutex::new(None);
const BIG: usize = 64 << 10;
thread_local!(static INSIDE: Cell<bool> = const { Cell::new(false) });

struct A;
fn add(n: usize) { let l = LIVE.fetch_add(n, Relaxed) + n; PEAK.fetch_max(l, Relaxed); }
fn guarded(f: impl FnOnce()) {
    if !SITES_ON.load(Relaxed) { return; }
    let _ = INSIDE.try_with(|i| if !i.replace(true) { f(); i.set(false); });
}
fn site() -> String {
    let bt = std::backtrace::Backtrace::force_capture().to_string();
    let mut out = vec![]; let mut name = "";
    for l in bt.lines() {
        let l = l.trim();
        if let Some(at) = l.strip_prefix("at ") {
            if at.contains("tk-encode") || at.contains("bitcannon") {
                let f = at.rsplit("tokenizers/").next().unwrap_or(at);
                out.push(format!("{} ({})", name.rsplit("::").take(2).collect::<Vec<_>>().into_iter().rev().collect::<Vec<_>>().join("::"), f));
                if out.len() == 2 { break }
            }
        } else if let Some((_, n)) = l.split_once(": ") { name = n; }
    }
    if out.is_empty() { "<harness/other>".into() } else { out.join(" <- ") }
}
unsafe impl GlobalAlloc for A {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 { let p = System.alloc(l); add(l.size()); note(p, l.size()); p }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 { let p = System.alloc_zeroed(l); add(l.size()); note(p, l.size()); p }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        if l.size() >= BIG { forget(p) }
        LIVE.fetch_sub(l.size(), Relaxed); System.dealloc(p, l)
    }
    // Count the transient "old + new" of a moving realloc is not modelled: live = requested bytes.
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        if l.size() >= BIG { forget(p) }
        let q = System.realloc(p, l, n);
        LIVE.fetch_sub(l.size(), Relaxed); add(n); note(q, n); q
    }
}
fn note(p: *mut u8, n: usize) { if n >= BIG { guarded(|| { let s = site(); if let Some(m) = SITES.lock().unwrap().as_mut() { m.insert(p as usize, (n, s)); } }) } }
fn forget(p: *mut u8) { guarded(|| { if let Some(m) = SITES.lock().unwrap().as_mut() { m.remove(&(p as usize)); } }) }
#[global_allocator] static G: A = A;

fn rss() -> (u64, u64) {
    let s = std::fs::read_to_string("/proc/self/status").unwrap();
    let g = |k: &str| s.lines().find(|x| x.starts_with(k)).unwrap().split_whitespace().nth(1).unwrap().parse::<u64>().unwrap();
    (g("VmRSS"), g("VmHWM"))
}
fn report(l: &str) {
    let m = |b: usize| b as f64 / 1048576.0; let (r, h) = rss();
    println!("{l:22} live={:9.2} peak_live={:9.2} | rss={:8.1} hwm={:8.1}  (MiB)", m(LIVE.load(Relaxed)), m(PEAK.load(Relaxed)), r as f64/1024., h as f64/1024.);
}
const TINY: &str = r#"{"version":"1.0","truncation":null,"padding":null,"added_tokens":[],"normalizer":null,"pre_tokenizer":null,"post_processor":null,"decoder":null,"model":{"type":"BPE","dropout":null,"unk_token":null,"continuing_subword_prefix":null,"end_of_word_suffix":null,"fuse_unk":false,"byte_fallback":false,"ignore_merges":false,"vocab":{"a":0},"merges":[]}}"#;
fn input(kind: &str, n: usize) -> String {
    let mut seed = 0x9E3779B97F4A7C15u64;
    let mut r = || { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; seed };
    match kind {
        "a" => "a".repeat(n),
        "dna" => (0..n).map(|_| b"ACGT"[(r() >> 33) as usize & 3] as char).collect(),
        // 3-byte ideographs, sentence-ending punctuation every 20 chars, no ASCII space
        "cjk" => (0..n / 3).map(|i| if i % 20 == 19 { '。' } else { char::from_u32(0x4E00 + (r() >> 33) as u32 % 3000).unwrap() }).collect(),
        f => { let t = std::fs::read_to_string(f.strip_prefix("file:").unwrap()).unwrap();
               let mut o = String::with_capacity(n + t.len()); while o.len() < n { o.push_str(&t) }
               let mut e = n; while !o.is_char_boundary(e) { e -= 1 } o.truncate(e); o.shrink_to_fit(); o }
    }
}
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let sites = a.iter().any(|x| x == "--sites");
    let n: usize = a[3].parse().unwrap();
    let t: usize = a.get(4).and_then(|x| x.parse().ok()).unwrap_or(1);
    let bytes = if a[1] == "tiny" { TINY.as_bytes().to_vec() } else { std::fs::read(&a[1]).unwrap() };
    let tk = tokenizers::from_bytes(&bytes).unwrap(); drop(bytes);
    let o = EncodeOptions::no_specials();
    let x = input(&a[2], n);
    tk.encode("a", &o).wait().unwrap();
    report("warm (input held)");
    let before = LIVE.load(Relaxed); PEAK.store(before, Relaxed);
    if sites { *SITES.lock().unwrap() = Some(HashMap::new()); SITES_ON.store(true, SeqCst); }
    let toks = AtomicUsize::new(0);
    let one = || { let e = tk.encode(x.as_str(), &o).wait().unwrap(); toks.store(e[0].ids().len(), Relaxed); };
    if t == 1 { one() } else { let b = std::sync::Barrier::new(t); std::thread::scope(|s| for _ in 0..t { s.spawn(|| { b.wait(); one() }); }); }
    let after = LIVE.load(Relaxed); report("after long");
    if sites { SITES_ON.store(false, SeqCst);
        let m = SITES.lock().unwrap().take().unwrap(); let mut v: Vec<_> = m.into_values().collect(); v.sort_by(|a, b| b.cmp(a));
        for (sz, s) in v { println!("   {:9.3} MiB  {s}", sz as f64 / 1048576.); } }
    for _ in 0..10_000 { tk.encode("a", &o).wait().unwrap(); }
    report("after 10k short");
    println!("retained={} bytes  = {:.2} bytes per input byte (tokens={}, input={}, threads={t})", after as i64 - before as i64, (after as f64 - before as f64) / x.len() as f64 / t as f64, toks.load(Relaxed), x.len());
    drop(tk); report("after drop");
}
