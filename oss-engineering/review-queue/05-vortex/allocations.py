"""Generate an allocation-only version of the pinned Vortex take probe and compare two raw runs."""
import csv
import hashlib
from pathlib import Path
from statistics import median
import sys

PROBE = "4e51d3079bfb9f04e8cfaf9d2adca185c7634996492ca7b0983de792ca0cf44d"
FIELDS = ("requests", "bytes", "realloc_growth")
SAMPLES = 5

ALLOCATOR = r"""struct Counting;
#[global_allocator]
static ALLOCATOR: Counting = Counting;
static INNER: mimalloc::MiMalloc = mimalloc::MiMalloc;
static ACTIVE: AtomicBool = AtomicBool::new(false);
static REQUESTS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);
static GROWTH: AtomicUsize = AtomicUsize::new(0);

fn count(bytes: usize, growth: usize) {
    if ACTIVE.load(Relaxed) {
        REQUESTS.fetch_add(1, Relaxed);
        BYTES.fetch_add(bytes, Relaxed);
        GROWTH.fetch_add(growth, Relaxed);
    }
}

// SAFETY: Forward each pointer, layout and size unchanged to the original
// allocator. The counters use only non-allocating atomic operations.
unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        count(layout.size(), 0);
        unsafe { INNER.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        count(layout.size(), 0);
        unsafe { INNER.alloc_zeroed(layout) }
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let growth = size.saturating_sub(layout.size());
        count(growth, growth);
        unsafe { INNER.realloc(ptr, layout, size) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { INNER.dealloc(ptr, layout) }
    }
}"""

MEASURE = r"""    let prefix = if source.len() == 64 { "small_" } else { "" };
    let mut samples = [[[0usize; 3]; SAMPLES]; 2];
    for i in 0..SAMPLES {
        for staged in [i % 2 == 1, i % 2 == 0] {
            REQUESTS.store(0, Relaxed);
            BYTES.store(0, Relaxed);
            GROWTH.store(0, Relaxed);
            ACTIVE.store(true, SeqCst);
            let result = black_box(run(black_box(staged)));
            ACTIVE.store(false, SeqCst);
            samples[usize::from(staged)][i] = [
                REQUESTS.load(Relaxed),
                BYTES.load(Relaxed),
                GROWTH.load(Relaxed),
            ];
            check::<T>(
                name,
                result?,
                &keys.original,
                source,
                &mut session.create_execution_ctx(),
            )?;
        }
    }
    for (suffix, runs) in ["", "_staged"].into_iter().zip(samples) {
        for (i, [requests, bytes, growth]) in runs.into_iter().enumerate() {
            println!(
                "{prefix}{name}{suffix}\t{}\t{requests}\t{bytes}\t{growth}",
                i + 1
            );
        }
    }
"""


def render(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PROBE:
        raise ValueError("Expected the pinned rank 05 probe.rs")
    text = data.decode()
    text = text.replace("Each stdout row is a case and microseconds per take.",
                        "Each TSV row records allocations in one take.")
    text = text.replace("full Primitive execution and output destruction.",
                        "and full Primitive execution.")
    text = text.replace("Input generation, encoding and comparison against the uncompressed inputs are untimed.",
                        "Setup, warmup, validation, output destruction and printing are uncounted.")
    text = text.replace("use std::hint::black_box;\nuse std::time::Instant;", """use std::alloc::{GlobalAlloc, Layout};
use std::hint::black_box;
use std::sync::atomic::{
    AtomicBool, AtomicUsize,
    Ordering::{Relaxed, SeqCst},
};""")
    text = text.replace("#[global_allocator]\nstatic ALLOCATOR: mimalloc::MiMalloc = mimalloc::MiMalloc;",
                        ALLOCATOR + f"\n\nconst SAMPLES: usize = {SAMPLES};")
    start = text.index("    const BATCHES:")
    end = text.index("    Ok(())", start)
    text = text[:start] + MEASURE + text[end:]
    header = r"\t".join(("name", "sample", *FIELDS))
    text = text.replace("    let session = VortexSession::empty()",
                        f'    println!("{header}");\n    let session = VortexSession::empty()')
    return text


def labels():
    for prefix, shapes in [("", ("16x", "2x", "plus1", "equal", "half")),
                           ("small_", ("16x", "plus1", "equal"))]:
        for s in shapes:
            cases = [f"for_{s}", f"for_{s}_nn"]
            if s == "16x":
                cases += ["primitive_control_nn", "for_16x_valid", "for_16x_dense",
                          "bitpacked_control", "primitive_control_dense", "for_16x_both_nulls"]
            if s in ("16x", "plus1"):
                cases += [f"zigzag_{s}", f"zigzag_{s}_nn", f"alp_{s}_nn", f"alp_{s}",
                          f"alp_patched_{s}", f"alprd_{s}"]
            for name in cases:
                yield prefix + name
                yield prefix + name + "_staged"


def read(path, names):
    rows = iter(path.read_text(encoding="utf-8").splitlines())
    if next(rows, "").split("\t") != ["name", "sample", *FIELDS]:
        raise ValueError(f"Unexpected TSV header in {path}")
    result = {}
    for name in names:
        series = []
        for sample in range(1, SAMPLES + 1):
            line = next(rows, "")
            fields = line.split("\t")
            if (len(fields) != 5 or fields[:2] != [name, str(sample)]
                    or not all(x.isascii() and x.isdigit() for x in fields[2:])):
                raise ValueError(f"{path}: expected {name} sample {sample}, got {line!r}")
            requests, size, growth = map(int, fields[2:])
            if growth > size or (requests == 0 and size != 0):
                raise ValueError(f"{path}: inconsistent counters in {line!r}")
            series.append((requests, size, growth))
        result[name] = tuple(zip(*series))
    if next(rows, None) is not None or len(result) != len(names):
        raise ValueError(f"Unexpected record count in {path}")
    return result


def compare(base, after, names=None):
    names = tuple(labels() if names is None else names)
    left, right = read(base, names), read(after, names)
    out = csv.writer(sys.stdout, lineterminator="\n")
    stats = ("base", "base_min", "base_max", "after", "after_min", "after_max", "delta", "ratio")
    out.writerow(["name"] + [f"{m}_{s}" for m in FIELDS for s in stats])
    for name in names:
        row = [name]
        for a, b in zip(left[name], right[name], strict=True):
            x, y = median(a), median(b)
            row.extend((x, min(a), max(a), y, min(b), max(b), y - x, y / x if x else ""))
        out.writerow(row)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prepare":
        sys.stdout.buffer.write(render(Path(sys.argv[2])).encode())
    elif len(sys.argv) == 4 and sys.argv[1] == "compare":
        compare(*map(Path, sys.argv[2:]))
    else:
        sys.exit("Usage: allocations.py prepare probe.rs | allocations.py compare BASE.tsv AFTER.tsv")
