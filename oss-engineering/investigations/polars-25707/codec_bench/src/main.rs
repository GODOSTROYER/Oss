//! Isolated model of `DataFrameSerdeWrap` (polars 09801af) using the same serde stack as
//! `serialize_dsl` / `deserialize_dsl`. NOT a Polars build: it takes finished IPC bytes as input.
//! Usage: codec_bench <file with DataFrame.serialize() bytes> [reps]
use std::alloc::{GlobalAlloc, Layout, System};
use std::borrow::Cow;
use std::io::{BufReader, BufWriter, Read, Write};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::time::Instant;

use rmp_serde::config::BytesMode;
use serde::de::{Error, SeqAccess, Visitor};
use serde::{Deserialize, Deserializer, Serialize, Serializer};

struct Counting;
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
fn add(n: usize) {
    let l = LIVE.fetch_add(n, Relaxed) + n;
    PEAK.fetch_max(l, Relaxed);
}
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        add(l.size());
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        LIVE.fetch_sub(l.size(), Relaxed);
        unsafe { System.dealloc(p, l) }
    }
    unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
        if n > l.size() { add(n - l.size()) } else { LIVE.fetch_sub(l.size() - n, Relaxed); }
        unsafe { System.realloc(p, l, n) }
    }
}
#[global_allocator]
static A: Counting = Counting;

/// Current code: chunks as integer sequences.
struct Cur<'a>(&'a [u8], usize);
impl Serialize for Cur<'_> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_seq(self.0.chunks(self.1))
    }
}

struct AsBytes<'a>(&'a [u8]);
impl Serialize for AsBytes<'_> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.serialize_bytes(self.0)
    }
}
/// Option A: chunks as byte strings.
struct New<'a>(&'a [u8], usize);
impl Serialize for New<'_> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_seq(self.0.chunks(self.1).map(AsBytes))
    }
}

/// Option A reader: accepts byte strings and legacy integer sequences, like
/// `polars_utils::pl_serialize::deserialize_map_bytes` + `into_owned`.
#[derive(PartialEq, Debug)]
struct Buf(Vec<u8>);
impl<'de> Deserialize<'de> for Buf {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        struct V;
        impl<'de> Visitor<'de> for V {
            type Value = Buf;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("bytes")
            }
            fn visit_bytes<E: Error>(self, v: &[u8]) -> Result<Buf, E> {
                Ok(Buf(Cow::Borrowed(v).into_owned()))
            }
            fn visit_byte_buf<E: Error>(self, v: Vec<u8>) -> Result<Buf, E> {
                Ok(Buf(v))
            }
            fn visit_seq<S: SeqAccess<'de>>(self, mut s: S) -> Result<Buf, S::Error> {
                let mut v = Vec::new();
                while let Some(b) = s.next_element::<u8>()? { v.push(b) }
                Ok(Buf(v))
            }
        }
        d.deserialize_bytes(V)
    }
}

fn enc<T: Serialize>(v: &T, w: &mut dyn Write, mode: Option<BytesMode>) {
    let mut s = rmp_serde::Serializer::new(w).with_struct_map();
    if let Some(m) = mode { s = s.with_bytes(m) }
    v.serialize(serde_stacker::Serializer::new(&mut s)).unwrap();
}
fn dec<T: for<'a> Deserialize<'a>>(r: &mut dyn Read) -> T {
    let mut d = rmp_serde::Deserializer::new(r);
    d.set_max_depth(usize::MAX);
    T::deserialize(serde_stacker::Deserializer::new(&mut d)).unwrap()
}
fn timed<R>(reps: usize, mut f: impl FnMut() -> R) -> (String, R) {
    let (mut t, mut out, mut peak) = (vec![], None, 0);
    for _ in 0..reps {
        drop(out.take());
        let base = LIVE.load(Relaxed);
        PEAK.store(base, Relaxed);
        let s = Instant::now();
        out = Some(f());
        t.push(s.elapsed().as_secs_f64() * 1e3);
        peak = PEAK.load(Relaxed) - base;
    }
    t.sort_by(f64::total_cmp);
    (format!("med {:8.1} ms  min {:8.1} ms  peak heap {:6.1} MB", t[reps / 2], t[0], peak as f64 / 1e6), out.unwrap())
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let ipc = std::fs::read(&a[1]).unwrap();
    let reps = a.get(2).map_or(7, |x| x.parse().unwrap());
    let c = u32::MAX as usize;
    println!("payload {} bytes, reps {reps}", ipc.len());

    let run_enc = |name: &str, f: &dyn Fn(&mut dyn Write)| {
        let (s, out) = timed(reps, || {
            let mut v = Vec::new();
            f(&mut BufWriter::new(&mut v)); // Python path wraps the file in a BufWriter
            v
        });
        println!("encode {name:34} out {:>11}  {s}", out.len());
        out
    };
    let cur = run_enc("current (collect_seq &[u8])", &|w| enc(&Cur(&ipc, c), w, None));
    let new = run_enc("A: serialize_bytes per chunk", &|w| enc(&New(&ipc, c), w, None));
    let force = run_enc("rmp ForceIterables, code unchanged", &|w| enc(&Cur(&ipc, c), w, Some(BytesMode::ForceIterables)));
    println!("ForceIterables output == A output: {}", force == new);

    for (p, pay) in [("int-array", &cur), ("bin", &new)] {
        let (s, v) = timed(reps, || dec::<Vec<Vec<u8>>>(&mut BufReader::new(&pay[..])));
        assert!(v.concat() == ipc);
        println!("decode {p:10} current reader Vec<Vec<u8>>  {s}");
        drop(v);
        let (s, v) = timed(reps, || dec::<Vec<Buf>>(&mut BufReader::new(&pay[..])));
        assert!(v.iter().flat_map(|b| b.0.iter()).eq(ipc.iter()));
        println!("decode {p:10} A reader (deserialize_bytes) {s}");
    }

    // Chunk size changes only the writer; smaller chunks bound the reader's transient copy.
    for mb in [1usize, 16, 64] {
        let pay = run_enc(&format!("A with {mb} MiB chunks"), &|w| enc(&New(&ipc, mb << 20), w, None));
        let (s, v) = timed(reps, || dec::<Vec<Buf>>(&mut BufReader::new(&pay[..])));
        assert!(v.iter().flat_map(|b| b.0.iter()).eq(ipc.iter()));
        println!("decode bin {mb:3} MiB chunks, A reader           {s}");
    }

    // Correctness matrix over chunk sizes and byte values, incl. JSON.
    let all: Vec<u8> = (0..=255u8).cycle().take(70_001).collect();
    let mut n = 0;
    for data in [&all[..], &all[..1], &all[..256], &all[..65_536]] {
        for chunk in [1, 2, 3, 100, 255, 256, 65_535, 65_536, c] {
            let (mut o, mut w) = (vec![], vec![]);
            enc(&Cur(data, chunk), &mut o, None);
            enc(&New(data, chunk), &mut w, None);
            for p in [&o, &w] {
                assert!(dec::<Vec<Vec<u8>>>(&mut &p[..]).concat() == data);
                let b = dec::<Vec<Buf>>(&mut &p[..]);
                assert!(b.iter().flat_map(|b| b.0.iter()).eq(data.iter()));
                n += 2;
            }
            let (jo, jn) = (serde_json::to_vec(&Cur(data, chunk)).unwrap(), serde_json::to_vec(&New(data, chunk)).unwrap());
            assert!(jo == jn);
            let b: Vec<Buf> = serde_json::from_slice(&jn).unwrap();
            assert!(b.iter().flat_map(|b| b.0.iter()).eq(data.iter()));
            n += 1;
        }
    }
    println!("compat matrix: {n} round trips OK; JSON output identical");
}
