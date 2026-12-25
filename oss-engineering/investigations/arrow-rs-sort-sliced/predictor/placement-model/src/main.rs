//! Sorts 64 different two-valued inputs in rotation (so the predictor cannot learn them)
//! and moves the start of `valids` relative to `rank` in 16-byte steps.
//! Prints `delta<TAB>ns per row`.
use std::hint::black_box;
use std::time::Instant;

const ROWS: usize = 4096;
const K: usize = 64;

fn main() {
    let mut x = 0x9E3779B97F4A7C15u64;
    let mut next = move || {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        x
    };
    let inputs = (0..K)
        .map(|_| (0..ROWS).map(|_| (next() >> 40) as u32 & 1).collect::<Vec<u32>>())
        .collect::<Vec<_>>();
    let arena = vec![0u64; (1 << 21) / 8];
    let base = arena.as_ptr() as usize;
    let rank_addr = (base + 4096 + 4095) & !4095;
    let rank: &mut [u32] = unsafe { std::slice::from_raw_parts_mut(rank_addr as *mut u32, ROWS) };
    let lo: usize = std::env::args().nth(1).map(|s| s.parse().unwrap()).unwrap_or(0);
    let hi: usize = std::env::args().nth(2).map(|s| s.parse().unwrap()).unwrap_or(4096);
    for delta in (lo..hi).step_by(16) {
        let valids_addr = rank_addr + 64 * 4096 + delta;
        let mut samples = (0..9)
            .map(|_| {
                let t = Instant::now();
                for c in 0..256 {
                    rank.copy_from_slice(&inputs[c % K]);
                    let rank: &[u32] = unsafe { std::slice::from_raw_parts(rank_addr as *const u32, ROWS) };
                    let valids: &mut [(u32, &[u32])] =
                        unsafe { std::slice::from_raw_parts_mut(valids_addr as *mut (u32, &[u32]), ROWS) };
                    for (i, v) in valids.iter_mut().enumerate() {
                        *v = (i as u32, &rank[i..i + 1]);
                    }
                    black_box(&mut *valids).sort_unstable_by(|a, b| a.1.cmp(b.1));
                }
                t.elapsed().as_secs_f64() * 1e9 / (256 * ROWS) as f64
            })
            .collect::<Vec<_>>();
        samples.sort_by(f64::total_cmp);
        println!("{delta}\t{:.2}", samples[4]);
    }
    black_box(arena);
}
