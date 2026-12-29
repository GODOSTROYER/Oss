"""Generate queue_22_ir.rs from the reviewed probe. Usage: prepare.py probe.rs > queue_22_ir.rs"""
import hashlib
import sys
from pathlib import Path

PROBE = "19704d70f38a653d0e4ec94034c0e91c77c0215e3ff85d225e396c2dd136500a"
HEADER = """//! Count guest instructions for eight casts with output disposal per fixture.
use std::ffi::{CString, c_char, c_int};

unsafe extern "C" {
    fn ir_running() -> c_int;
    fn ir_begin();
    fn ir_end(label: *const c_char);
}

"""
BODY = '''    const CALLS: usize = 8;
    let name = format!("{label}-{to:?}");
    let tag = CString::new(name.as_str()).unwrap();
    // SAFETY: these synchronous requests save no pointers. The C string lives
    // until after the matching end request. Collection starts disabled.
    unsafe { ir_begin() };
    for _ in 0..CALLS {
        drop(black_box(run()));
    }
    unsafe { ir_end(tag.as_ptr()) };
    println!("calls-{name} {CALLS}");
'''

def generate(path):
    original = path.read_bytes()
    if hashlib.sha256(original).hexdigest() != PROBE:
        raise ValueError("Unexpected arrow-cast timing probe")
    text = original.decode("utf-8")
    text = HEADER + text[text.index("use arrow_array::"):]
    text = text.replace(", time::Instant", "")
    start = text.index("    let mut samples =")
    text = text[:start] + BODY + text[text.index("}\n\nfn fixed(", start):]
    return text.replace("fn main() {", 'fn main() {\n    assert_ne!(unsafe { ir_running() }, 0, "run under Callgrind");')

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.stdout.buffer.write(generate(Path(sys.argv[1])).encode())
