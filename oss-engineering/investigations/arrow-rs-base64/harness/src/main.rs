//! Usage: b64-harness <slices|nulls|retained|equiv|overflow|perf>
mod kernels;
use arrow_array::{Array, BinaryArray, BooleanArray, GenericBinaryArray, StringArray};
use arrow_buffer::NullBuffer;
use arrow_cast::base64::*;
use arrow_select::nullif::nullif;
use kernels::*;
use std::alloc::{GlobalAlloc, Layout};
use std::hint::black_box;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::time::Instant;

#[cfg(feature = "mimalloc")]
static INNER: mimalloc::MiMalloc = mimalloc::MiMalloc;
#[cfg(feature = "jemalloc")]
static INNER: tikv_jemallocator::Jemalloc = tikv_jemallocator::Jemalloc;
#[cfg(not(any(feature = "mimalloc", feature = "jemalloc")))]
static INNER: std::alloc::System = std::alloc::System;

struct Counting;
static BYTES: AtomicU64 = AtomicU64::new(0);
static LIVE: AtomicU64 = AtomicU64::new(0);
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        LIVE.fetch_add(l.size() as u64, Relaxed);
        unsafe { INNER.alloc(l) }
    }
    unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
        BYTES.fetch_add(l.size() as u64, Relaxed);
        LIVE.fetch_add(l.size() as u64, Relaxed);
        unsafe { INNER.alloc_zeroed(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size() as u64, Relaxed);
        unsafe { INNER.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        BYTES.fetch_add(n as u64, Relaxed);
        LIVE.fetch_add(n as u64, Relaxed);
        LIVE.fetch_sub(l.size() as u64, Relaxed);
        unsafe { INNER.realloc(p, l, n) }
    }
}
#[global_allocator]
static A: Counting = Counting;

fn rss_kb() -> u64 {
    let s = std::fs::read_to_string("/proc/self/status").unwrap();
    let l = s.lines().find(|l| l.starts_with("VmRSS")).unwrap();
    l.split_whitespace().nth(1).unwrap().parse().unwrap()
}
fn minflt() -> u64 {
    let s = std::fs::read_to_string("/proc/self/stat").unwrap();
    s.rsplit(')').next().unwrap().split_whitespace().nth(7).unwrap().parse().unwrap()
}

/// Deterministic pseudo-random bytes (xorshift), `rows` values of `width` bytes.
fn raw(rows: usize, width: usize) -> BinaryArray {
    let mut x = 0x9E3779B97F4A7C15u64;
    let mut v = vec![0u8; rows * width];
    for b in v.iter_mut() {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        *b = x as u8;
    }
    BinaryArray::from_iter_values(v.chunks_exact(width))
}
fn encoded(rows: usize, width: usize) -> BinaryArray {
    let s: StringArray = b64_encode(&BASE64_STANDARD, &raw(rows, width));
    s.into()
}
fn mask(rows: usize, pct_null: u64) -> Vec<bool> {
    let mut x = 88172645463325252u64;
    (0..rows)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            (x >> 20) % 100 < pct_null
        })
        .collect()
}
fn retained(a: &BinaryArray, pct: u64) -> BinaryArray {
    // the real `nullif` kernel: keeps the payload bytes under the new nulls
    let m = BooleanArray::from(mask(a.len(), pct));
    let r = nullif(a, &m).unwrap();
    r.as_any().downcast_ref::<BinaryArray>().unwrap().clone()
}
fn compact(a: &BinaryArray) -> BinaryArray {
    a.iter().collect()
}

type Dec = fn(&GeneralPurpose, &BinaryArray) -> Result<BinaryArray, arrow_schema::ArrowError>;
use base64::engine::GeneralPurpose;

fn median(mut f: impl FnMut(), n: usize) -> f64 {
    f();
    let mut t: Vec<f64> = (0..n)
        .map(|_| {
            let s = Instant::now();
            f();
            s.elapsed().as_secs_f64()
        })
        .collect();
    t.sort_by(|a, b| a.total_cmp(b));
    t[n / 2]
}

fn slices() {
    let kernels: [(&str, Dec); 3] = [
        ("current", b64_decode),
        ("window", decode_window),
        ("valid", decode_valid),
    ];
    println!("rows,parent_mb,slices,kernel,alloc_bytes,alloc_over_input,ms_median5,minor_faults");
    for log in [16usize, 17, 18, 19, 20, 21] {
        let rows = 1 << log;
        let a = encoded(rows, 32);
        let input = a.values().len();
        for k in [1usize, 4, 16, 64, 256] {
            for (name, f) in kernels {
                let w = rows / k;
                let run = || {
                    for s in 0..k {
                        black_box(f(&BASE64_STANDARD, &a.slice(s * w, w)).unwrap());
                    }
                };
                run();
                let (b0, m0) = (BYTES.load(Relaxed), minflt());
                run();
                let (b1, m1) = (BYTES.load(Relaxed), minflt());
                let ms = median(run, 5) * 1e3;
                println!(
                    "{rows},{:.1},{k},{name},{},{:.2},{ms:.2},{}",
                    input as f64 / 1048576.0,
                    b1 - b0,
                    (b1 - b0) as f64 / input as f64,
                    m1 - m0
                );
            }
        }
    }
}

/// Keep every decoded slice alive: what does the output cost?
fn retained_out() {
    let which = std::env::args().nth(2).unwrap_or("current".into());
    let f: Dec = if which == "current" { b64_decode } else { decode_valid };
    let rows = 1 << 18;
    let a = encoded(rows, 32);
    println!("kernel,slices,parent_mb,live_mb,rss_delta_mb,sum_array_memory_size_mb,logical_output_mb");
    let k: usize = std::env::args().nth(3).unwrap().parse().unwrap();
    let w = rows / k;
    let (l0, r0) = (LIVE.load(Relaxed), rss_kb());
    let out: Vec<_> = (0..k)
        .map(|s| f(&BASE64_STANDARD, &a.slice(s * w, w)).unwrap())
        .collect();
    let (l1, r1) = (LIVE.load(Relaxed), rss_kb());
    let mb = 1048576.0;
    println!(
        "{which},{k},{:.1},{:.1},{:.1},{:.1},{:.1}",
        a.values().len() as f64 / mb,
        (l1 - l0) as f64 / mb,
        r1.saturating_sub(r0) as f64 / 1024.0,
        out.iter().map(|x| x.get_array_memory_size()).sum::<usize>() as f64 / mb,
        (rows * 32) as f64 / mb
    );
}

fn nulls() {
    println!("op,width,shape,pct_null,kernel,alloc_bytes,us_median31");
    for (rows, width) in [(16384usize, 1024usize), (16384, 24)] {
        let r = raw(rows, width);
        let e = encoded(rows, width);
        for pct in [0u64, 10, 50, 90, 99] {
            for shape in ["retained", "compact"] {
                let mk = |a: &BinaryArray| {
                    if pct == 0 {
                        a.clone()
                    } else if shape == "retained" {
                        retained(a, pct)
                    } else {
                        compact(&retained(a, pct))
                    }
                };
                if pct == 0 && shape == "compact" {
                    continue;
                }
                let (ra, ea) = (mk(&r), mk(&e));
                let row = |op: &str, kernel: &str, f: &mut dyn FnMut()| {
                    let b0 = BYTES.load(Relaxed);
                    f();
                    let b = BYTES.load(Relaxed) - b0;
                    let us = median(f, 31) * 1e6;
                    println!("{op},{width},{shape},{pct},{kernel},{b},{us:.1}");
                };
                row("encode", "current", &mut || {
                    black_box(b64_encode(&BASE64_STANDARD, black_box(&ra)));
                });
                row("encode", "valid", &mut || {
                    black_box(encode_valid(&BASE64_STANDARD, black_box(&ra)));
                });
                row("decode", "current", &mut || {
                    black_box(b64_decode(&BASE64_STANDARD, black_box(&ea)).unwrap());
                });
                row("decode", "window", &mut || {
                    black_box(decode_window(&BASE64_STANDARD, black_box(&ea)).unwrap());
                });
                row("decode", "valid", &mut || {
                    black_box(decode_valid(&BASE64_STANDARD, black_box(&ea)).unwrap());
                });
            }
        }
    }
}

/// Logical equivalence of prototypes and the current kernels over slices, nulls and small widths.
fn equiv() {
    let mut n = 0;
    for width in 0..12usize {
        let vals: Vec<Vec<u8>> = (0..200)
            .map(|i| (0..(i * 7 + width) % (width + 1)).map(|j| (i * 31 + j) as u8).collect())
            .collect();
        let r = BinaryArray::from_iter_values(vals.iter());
        for pct in [0u64, 10, 50, 99, 100] {
            let r = if pct == 0 { r.clone() } else { retained(&r, pct) };
            for (off, len) in [(0, 200), (0, 0), (1, 1), (13, 100), (63, 65), (199, 1), (200, 0)] {
                let r = r.slice(off, len);
                let e0 = b64_encode(&BASE64_STANDARD, &r);
                let e1 = encode_valid(&BASE64_STANDARD, &r);
                assert_eq!(e0, e1);
                for (no_pad, engine) in [(false, &BASE64_STANDARD), (true, &BASE64_STANDARD_NO_PAD)] {
                    let _ = no_pad;
                    let e: BinaryArray = b64_encode(engine, &r).into();
                    let back = b64_decode(engine, &e).unwrap();
                    assert_eq!(back, r);
                    assert_eq!(decode_window(engine, &e).unwrap(), r);
                    // hidden payload under null must also be allowed to be garbage
                    assert_eq!(decode_valid(engine, &e).unwrap(), r);
                    n += 1;
                }
            }
        }
    }
    // garbage under nulls is ignored by current and prototype alike
    let g = GenericBinaryArray::<i32>::new(
        arrow_buffer::OffsetBuffer::from_lengths([4, 3, 4]),
        b"AAAA!!!BBBB".to_vec().into(),
        Some(NullBuffer::from(vec![true, false, true])),
    );
    assert_eq!(
        b64_decode(&BASE64_STANDARD, &g).unwrap(),
        decode_valid(&BASE64_STANDARD, &g).unwrap()
    );
    println!("equivalence ok: {n} (array, slice, engine) cases");
}

/// One all-null row hiding 1.65e9 bytes: encoded length exceeds i32::MAX though the logical output is empty.
/// The input is an untouched zeroed allocation, so almost no physical memory is used.
fn overflow() {
    let n = 1_650_000_000usize;
    let a = GenericBinaryArray::<i32>::new(
        arrow_buffer::OffsetBuffer::from_lengths([n]),
        vec![0u8; n].into(),
        Some(NullBuffer::new_null(1)),
    );
    let ok = encode_valid(&BASE64_STANDARD, &a);
    println!("prototype: ok, len={} nulls={} bytes={}", ok.len(), ok.null_count(), ok.values().len());
    let r = std::panic::catch_unwind(|| b64_encode(&BASE64_STANDARD, &a));
    println!("current: panicked={}", r.is_err());
}

fn sweep_one() {
    // perf target: 2^19 rows (22 MiB) decoded in 256 slices, 20 times, current kernel
    let a = encoded(1 << 19, 32);
    let w = (1 << 19) / 256;
    for _ in 0..20 {
        for s in 0..256 {
            black_box(b64_decode(&BASE64_STANDARD, &a.slice(s * w, w)).unwrap());
        }
    }
}

fn main() {
    match std::env::args().nth(1).as_deref() {
        Some("slices") => slices(),
        Some("nulls") => nulls(),
        Some("retained") => retained_out(),
        Some("equiv") => equiv(),
        Some("overflow") => overflow(),
        Some("perf") => sweep_one(),
        _ => eprintln!("slices | nulls | retained <current|valid> <k> | equiv | overflow | perf"),
    }
}
