//! The shape the default compressor actually writes for low-cardinality decimal-like floats:
//! ALP(Dict(codes, ints)). Issue #12071's take kernels never see it. Three ways to decode it:
//!   fused : execute as written (today: scalar block gather fused with the ALP decode)
//!   staged: execute the Dict first (AVX2 gather), then ALP over the primitive result
//!   sunk  : rewrite to Dict(codes, ALP(ints)), decode values once, gather (only valid w/o patches)
use std::{hint::black_box, time::Instant};

use probe_12071::*;
use vortex_alp::{ALP, ALPArrayExt, ALPArraySlotsExt, alp_encode};
use vortex_array::aggregate_fn::session::AggregateFnSession;
use vortex_array::arrays::{DictArray, PrimitiveArray};
use vortex_array::memory::MemorySession;
use vortex_array::optimizer::kernels::KernelSession;
use vortex_array::session::ArraySession;
use vortex_array::validity::Validity;
use vortex_array::{ArrayRef, IntoArray, VortexSessionExecute};
use vortex_buffer::Buffer;
use vortex_session::VortexSession;

#[global_allocator]
static G: Counting = Counting;

fn time(mut f: impl FnMut() -> PrimitiveArray) -> (f64, f64) {
    let mut v: Vec<f64> = (0..401).map(|_| { let t = Instant::now(); let o = black_box(f()); let e = t.elapsed().as_nanos() as f64 / 1e3; drop(o); e }).collect();
    v.sort_by(|a, b| a.total_cmp(b));
    (v[0], v[200])
}

fn main() {
    let s = VortexSession::empty().with::<ArraySession>().with::<KernelSession>().with::<AggregateFnSession>().with::<MemorySession>();
    vortex_fastlanes::initialize(&s);
    vortex_alp::initialize(&s);
    println!("rows,values,codes,fused_min,fused_med,staged_min,staged_med,sunk_min,sunk_med (us)");
    let n = 65_536usize;
    for k in [256usize, 3000, 16_384] {
        let prices: Buffer<f64> = (0..k).map(|i| ((i * 7919) % k) as f64 / 100.0).collect();
        let mut c = s.create_execution_ctx();
        let alp = alp_encode(PrimitiveArray::new(prices, Validity::NonNullable).as_view(), None, &mut c).unwrap();
        assert!(alp.patches().is_none());
        let ints = alp.encoded().clone();
        let mut r = Rng(7);
        let codes: Buffer<u16> = (0..n).map(|_| (r.next() % k as u64) as u16).collect();
        let prim: ArrayRef = PrimitiveArray::new(codes, Validity::NonNullable).into_array();
        let bw = (usize::BITS - (k - 1).leading_zeros()) as u8;
        let packed = vortex_fastlanes::BitPacked::encode(&prim, bw, &mut c).unwrap().into_array();
        for (cn, codes) in [("prim", prim), ("packed", packed)] {
            let dict = DictArray::try_new(codes.clone(), ints.clone()).unwrap().into_array();
            let written = ALP::try_new(dict.clone(), alp.exponents(), None).unwrap().into_array();
            let sunk_arr = DictArray::try_new(codes.clone(), alp.clone().into_array()).unwrap().into_array();
            let _ = &sunk_arr;
            let fused = || written.clone().execute::<PrimitiveArray>(&mut s.create_execution_ctx()).unwrap();
            let staged = || {
                let mut c = s.create_execution_ctx();
                let p = dict.clone().execute::<PrimitiveArray>(&mut c).unwrap().into_array();
                ALP::try_new(p, alp.exponents(), None).unwrap().into_array().execute::<PrimitiveArray>(&mut c).unwrap()
            };
            let sunk = || {
                let mut c = s.create_execution_ctx();
                let v = alp.clone().into_array().execute::<PrimitiveArray>(&mut c).unwrap().into_array();
                DictArray::try_new(codes.clone(), v).unwrap().into_array().execute::<PrimitiveArray>(&mut c).unwrap()
            };
            let (a, b, d) = (fused(), staged(), sunk());
            assert_eq!(a.as_slice::<f64>(), b.as_slice::<f64>());
            assert_eq!(a.as_slice::<f64>(), d.as_slice::<f64>());
            let (f, g, h) = (time(fused), time(staged), time(sunk));
            println!("{n},{k},{cn},{:.1},{:.1},{:.1},{:.1},{:.1},{:.1}", f.0, f.1, g.0, g.1, h.0, h.1);
        }
    }
}
