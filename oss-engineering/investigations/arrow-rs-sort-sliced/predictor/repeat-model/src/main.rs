//! Does the time of the standard library's unstable sort on a small input depend on whether
//! the same input is sorted again and again? `rank` holds one u32 per row with two distinct
//! values (what a Boolean child produces); `valids` holds (row, &rank[row..row + 1]), as in
//! `sort_list`. With K = 1 every sort sees the same data. With K > 1 the sorts cycle through
//! K different random inputs of the same shape.
//! Prints `rows<TAB>K<TAB>ns per row (median of 21 samples)`.
use std::hint::black_box;
use std::time::Instant;

fn main() {
    let mut x = 0x9E3779B97F4A7C15u64;
    let mut next = move || {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        x
    };
    for rows in [1024usize, 4096, 16384, 65536] {
        for k in [1usize, 2, 4, 16, 64, 256] {
            let ranks = (0..k)
                .map(|_| (0..rows).map(|_| (next() >> 40) as u32 & 1).collect::<Vec<u32>>())
                .collect::<Vec<_>>();
            let mut valids: Vec<(u32, &[u32])> = Vec::with_capacity(rows);
            let calls = ((1 << 22) / rows).max(k);
            let mut samples = (0..21)
                .map(|_| {
                    let t = Instant::now();
                    for c in 0..calls {
                        let rank = &ranks[c % k];
                        valids.clear();
                        valids.extend((0..rows).map(|i| (i as u32, &rank[i..i + 1])));
                        black_box(&mut valids).sort_unstable_by(|a, b| a.1.cmp(b.1));
                    }
                    t.elapsed().as_secs_f64() * 1e9 / (calls * rows) as f64
                })
                .collect::<Vec<_>>();
            samples.sort_by(f64::total_cmp);
            println!("{rows}\t{k}\t{:.2}", samples[10]);
        }
    }
}
