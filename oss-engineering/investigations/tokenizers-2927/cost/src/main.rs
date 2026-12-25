//! Cost of a retention policy. usage: cost <tokenizer.json> <text-file> <bytes-per-encode> <repeats>
//! Prints CPU time (user, sys), minor page faults, and an FNV digest of every id (byte-exactness check).
//! Run under `valgrind --tool=callgrind` for instruction counts on short inputs.
use tokenizers::pipeline::EncodeOptions;
fn ru() -> (f64, f64, i64) { unsafe {
    let mut r: libc::rusage = std::mem::zeroed(); libc::getrusage(libc::RUSAGE_SELF, &mut r);
    let f = |t: libc::timeval| t.tv_sec as f64 + t.tv_usec as f64 * 1e-6; (f(r.ru_utime), f(r.ru_stime), r.ru_minflt) } }
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let tk = tokenizers::from_bytes(&std::fs::read(&a[1]).unwrap()).unwrap();
    let text = std::fs::read_to_string(&a[2]).unwrap();
    let n: usize = a[3].parse().unwrap(); let k: usize = a[4].parse().unwrap();
    let o = EncodeOptions::no_specials();
    let mut out = Vec::with_capacity(n + 16); let mut h = 0xcbf29ce484222325u64;
    let mut one = |i: usize, h: &mut u64| {
        // a sliding start, so a whole-document word is never answered by the word cache
        let mut s = if text.len() > n { (i * 9973) % (text.len() - n) } else { 0 }; while !text.is_char_boundary(s) { s += 1 }
        let mut e = (s + n).min(text.len()); while !text.is_char_boundary(e) { e -= 1 }
        out.clear(); tk.encode_into(&text[s..e], &o, &mut out).unwrap();
        for t in &out { *h = (*h ^ t.id() as u64).wrapping_mul(0x100000001b3); }
    };
    for i in 0..3 { one(i, &mut h) }
    let (u, s, f) = ru();
    for i in 0..k { one(i + 3, &mut h) }
    let (u2, s2, f2) = ru();
    println!("n={n} k={k} user/enc={:.3}ms sys/enc={:.3}ms minflt/enc={:.1} digest={h:016x}", (u2-u)/k as f64*1e3, (s2-s)/k as f64*1e3, (f2-f) as f64/k as f64);
}
