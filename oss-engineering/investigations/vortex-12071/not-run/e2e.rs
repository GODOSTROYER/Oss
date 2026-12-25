//! Write one-column files with the DEFAULT strategy, then scan and decode every row.
//! Run the binary built from the baseline and from the patched tree and compare.
use std::time::Instant;

use probe_12071::*;
use vortex::VortexSessionDefault;
use vortex::array::arrays::{PrimitiveArray, StructArray};
use vortex::array::stream::ArrayStreamExt;
use vortex::array::validity::Validity;
use vortex::array::{IntoArray, RecursiveCanonical, VortexSessionExecute};
use vortex::buffer::{Buffer, ByteBuffer};
use vortex::file::{OpenOptionsSessionExt, WriteOptionsSessionExt};
use vortex::io::runtime::BlockingRuntime;
use vortex::io::runtime::current::CurrentThreadRuntime;
use vortex::io::session::RuntimeSessionExt;
use vortex::session::VortexSession;

#[global_allocator]
static G: Counting = Counting;

const ROWS: usize = 1 << 20;

fn main() {
    let rt = CurrentThreadRuntime::new();
    let s = VortexSession::default().with_handle(rt.handle());
    let mut r = Rng(0xDEADBEEFCAFE);
    let mut pick = |distinct: usize, f: &dyn Fn(u64) -> i64| -> PrimitiveArray {
        let dict: Vec<i64> = (0..distinct).map(|_| f(r.next())).collect();
        let v: Buffer<i64> = (0..ROWS).map(|_| dict[(r.next() % distinct as u64) as usize]).collect();
        PrimitiveArray::new(v, Validity::NonNullable)
    };
    // > 4096 distinct in the first 8192 rows: the dictionary-layout probe rejects the column and
    // each chunk becomes a chunk-local Dict. 500 distinct: dictionary layout, already decoded once.
    let cols = [
        ("for_values_9000_distinct", pick(9000, &|x| 1_000_000_000_000_000 + (x % 1_000_000_000) as i64)),
        ("zigzag_values_9000_distinct", pick(9000, &|x| (x % 2_000_000_000_000) as i64 - 1_000_000_000_000)),
        ("layout_dict_500_distinct", pick(500, &|x| 1_000_000_000_000_000 + (x % 1_000_000_000) as i64)),
    ];
    for (name, col) in cols {
        let expected = col.clone();
        let table = StructArray::from_fields(&[("a", col.into_array())]).unwrap().into_array();
        let mut file = Vec::new();
        rt.block_on(s.write_options().write(&mut file, table.to_array_stream())).unwrap();
        let bytes = ByteBuffer::from(file);
        let scan = || {
            let f = s.open_options().open_buffer(bytes.clone()).unwrap();
            rt.block_on(f.scan().unwrap().into_array_stream().unwrap().read_all()).unwrap()
        };
        if std::env::args().nth(1).as_deref() == Some("tree") {
            let t = scan().display_tree().to_string();
            for l in t.lines().filter(|l| l.contains("len=")).take(8) {
                println!("{}", &l[..l.len().min(130)]);
            }
        }
        // `scan` keeps the encodings; the decode below is what an engine does with each chunk.
        let decode = || {
            let mut ctx = s.create_execution_ctx();
            let a = scan();
            let mut out = Vec::new();
            for c in vortex::array::arrays::chunked::ChunkedArrayExt::chunks(&a.as_::<vortex::array::arrays::Chunked>()) {
                out.push(c.execute::<RecursiveCanonical>(&mut ctx).unwrap());
            }
            out
        };
        // Check the first chunk against the input.
        let first = decode().remove(0).0.into_array();
        let mut ctx = s.create_execution_ctx();
        for i in (0..first.len()).step_by(1013) {
            let got = first.execute_scalar(i, &mut ctx).unwrap();
            let got = got.as_struct().field("a").unwrap();
            assert_eq!(got, expected.clone().into_array().execute_scalar(i, &mut ctx).unwrap());
        }
        let (b, n) = allocs(decode);
        let (bs, _) = allocs(scan);
        let mut t: Vec<f64> = (0..61).map(|_| { let t = Instant::now(); let o = decode(); let e = t.elapsed().as_secs_f64() * 1e3; drop(o); e }).collect();
        t.sort_by(|a, b| a.total_cmp(b));
        println!("{name}: file={}B decode+scan min={:.3}ms med={:.3}ms alloc={b}B ({n} calls), scan-only alloc={bs}B", bytes.len(), t[0], t[30]);
    }
}
