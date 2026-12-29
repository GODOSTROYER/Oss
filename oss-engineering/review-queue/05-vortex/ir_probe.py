"""Generate a Callgrind example from probe.rs or the ratios.py timing output."""
import hashlib
from pathlib import Path
import sys

SOURCES = {
    "4e51d3079bfb9f04e8cfaf9d2adca185c7634996492ca7b0983de792ca0cf44d": "main",
    "19fc336ed8ec412ebc2fd56c4b2052585c7c4d86ea188308a89114582f9bdcb3": "ratios",
}

WINDOW = r'''    check::<T>(
        name,
        run(false)?,
        &keys.original,
        source,
        &mut session.create_execution_ctx(),
    )?;
    for _ in 0..5 {
        drop(black_box(run(false)?));
    }
    let prefix = if source.len() == 64 { "small_" } else { "" };
    let label = std::ffi::CString::new(format!("{prefix}{name}")).unwrap();
    // SAFETY: The C helper retains no pointers. The label lives through the dump.
    unsafe { take_count_begin() };
    drop(black_box(run(false)?));
    unsafe { take_count_end(label.as_ptr()) };
    println!("{prefix}{name} {} {}", source.len(), keys.input.len());
'''

FFI = '''unsafe extern "C" {
    fn take_count_begin();
    fn take_count_end(label: *const std::ffi::c_char);
}

'''


def render(raw):
    group = SOURCES.get(hashlib.sha256(raw).hexdigest())
    if not group:
        raise ValueError("Expected the pinned Vortex timing probe or its matched ratio variant")
    src = raw.decode()
    src = '//! Count one ordinary take after checking the result and five warmups.\n\n' + src[src.index("use std::"):]
    src = src.replace("use std::time::Instant;\n", "")
    start = src.index("    // With a side argument" if group == "ratios" else "    for staged in [false, true]")
    end = src.index("    Ok(())\n}\n\nfn main", start)
    src = src[:start] + WINDOW + src[end:]
    return src.replace("fn measure<T:", FFI + "fn measure<T:")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: ir_probe.py probe.rs | ir_probe.py examples/ratios.rs")
    sys.stdout.buffer.write(render(Path(sys.argv[1]).read_bytes()).encode())
