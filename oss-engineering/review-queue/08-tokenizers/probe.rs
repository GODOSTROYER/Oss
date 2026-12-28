//! Run with no arguments for paired.py. Each case runs in a fresh process.
//! Each cycle encodes the indicated byte lengths in order on every worker.
//! All byte counts are absolute totals. Subtract warm for retained growth.
use std::{hint::black_box, process::Command, sync::Barrier, thread, time::Instant};

include!("heap.rs");

const K: usize = 1024;
const M: usize = K * K;
const BUDGET: usize = 16 * (65_536 + 16); // default spilled IDs, including the lookup window

// name, byte lengths, callers sharing the tokenizer, timed cycles per caller
type Case = (&'static str, &'static [usize], usize, usize);
const CASES: &[Case] = &[
    ("tiny", &[1], 1, 250_000),
    ("below", &[32 * K], 1, 2_000),
    ("exact_fill", &[3 * BUDGET / 4, BUDGET / 4], 1, 16),
    ("repeat", &[2 * M], 1, 8),
    ("vary", &[2 * M, 2 * M - 1], 1, 4),
    ("alternate", &[2 * M, 128], 1, 8),
    ("four", &[2 * M], 4, 4),
    ("issue", &[6 * M], 1, 2),
    ("split", &[2 * M, 128], 1, 8),
];

fn workers(n: usize, run: impl Fn() + Sync) {
    if n == 1 {
        return run();
    }
    let gate = Barrier::new(n);
    thread::scope(|scope| {
        for _ in 0..n {
            scope.spawn(|| {
                gate.wait();
                run();
            });
        }
    });
}

fn snapshot(name: &str, phase: &str) {
    let bytes = LIVE.load(Relaxed);
    println!("{name}_{phase}_bytes {bytes}");
    #[cfg(target_os = "linux")]
    if let Ok(status) = std::fs::read_to_string("/proc/self/status") {
        let line = status.lines().find(|l| l.starts_with("VmRSS:")).unwrap();
        println!(
            "{name}_{phase}_rss_kib {}",
            line.split_whitespace().nth(1).unwrap()
        );
    }
}

fn measure((name, sizes, threads, cycles): Case) {
    let split = name == "split";
    let model = if split {
        TINY.replace(
            r#""pre_tokenizer":null"#,
            r#""pre_tokenizer":{"type":"Whitespace"}"#,
        )
    } else {
        TINY.to_owned()
    };
    let tk = tokenizers::from_bytes(model.as_bytes()).unwrap();
    drop(model);
    let opts = EncodeOptions::no_specials();
    let input = if split {
        "a ".repeat(sizes[0] / 2)
    } else {
        "a".repeat(sizes[0])
    };
    let tokens = |n| if split { n / 2 } else { n };
    tk.encode("a", &opts).wait().unwrap();
    // Initialize stdout's buffer before the first live-byte reading.
    let _ = std::io::stdout();
    snapshot(name, "warm");
    PEAK.store(LIVE.load(Relaxed), Relaxed);
    workers(threads, || {
        for &n in sizes {
            let output = tk.encode(&input[..n], &opts).wait().unwrap();
            assert_eq!(output.len(), 1);
            let ids = output[0].ids();
            assert_eq!(ids.len(), tokens(n));
            assert!(ids.iter().all(|&id| id == 0));
        }
    });
    println!("{name}_first_peak_bytes {}", PEAK.load(Relaxed));
    snapshot(name, "first");

    // Keep caller storage for the timed cycles. This includes its initial
    // allocation and, for four callers, thread creation, the gate and joins.
    let start = Instant::now();
    workers(threads, || {
        let mut out = Vec::with_capacity(sizes[0] + 16);
        for _ in 0..cycles {
            for &n in sizes {
                out.clear();
                tk.encode_into(&input[..n], &opts, &mut out).unwrap();
                assert_eq!(out.len(), tokens(n));
                black_box(&out);
            }
        }
    });
    let ns = start.elapsed().as_nanos() as f64 / cycles as f64;
    println!("{name}_ns_per_cycle {ns}");
    snapshot(name, "repeated");
    for _ in 0..10_000 {
        let output = tk.encode("a", &opts).wait().unwrap();
        assert_eq!(output[0].ids(), &[0]);
    }
    snapshot(name, "after_short");
    drop(tk);
    snapshot(name, "drop");
    black_box(input);
}

fn main() {
    if let Some(name) = std::env::args().nth(1) {
        measure(*CASES.iter().find(|c| c.0 == name).expect("unknown case"));
    } else {
        let exe = std::env::current_exe().unwrap();
        for case in CASES {
            assert!(Command::new(&exe).arg(case.0).status().unwrap().success());
        }
    }
}
