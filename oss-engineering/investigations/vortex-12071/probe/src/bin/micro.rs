//! Pushdown (what `Dict::execute` does today) against decode-values-then-gather, per encoding and
//! per codes:values ratio. Prints min/median time and deterministic allocated bytes.
use std::{hint::black_box, time::Instant};

use probe_12071::*;
use vortex_alp::{ALPArrayExt, RDEncoder, RDEncoderExt, alp_encode};
use vortex_array::aggregate_fn::session::AggregateFnSession;
use vortex_array::arrays::{DictArray, PrimitiveArray, WidenArray};
use vortex_array::dtype::{DType, Nullability, PType};
use vortex_array::memory::MemorySession;
use vortex_array::optimizer::kernels::KernelSession;
use vortex_array::session::ArraySession;
use vortex_array::validity::Validity;
use vortex_array::{ArrayRef, ExecutionCtx, IntoArray, VortexSessionExecute};
use vortex_buffer::Buffer;
use vortex_fastlanes::*;
use vortex_session::VortexSession;
use vortex_zigzag::zigzag_encode;

#[global_allocator]
static G: Counting = Counting;

fn times(mut f: impl FnMut()) -> (f64, f64) {
    for _ in 0..10 {
        f()
    }
    let mut v: Vec<f64> = (0..201)
        .map(|_| {
            let t = Instant::now();
            f();
            t.elapsed().as_nanos() as f64 / 1e3
        })
        .collect();
    v.sort_by(|a, b| a.total_cmp(b));
    (v[0], v[100])
}

#[derive(Clone, Copy, Debug)]
enum Codes {
    Uniform,
    Skewed,
    Nullable,
    /// Bit-packed u16 codes, the form the default writer produces.
    Packed,
}

fn codes(kind: Codes, n: usize, k: usize) -> ArrayRef {
    let mut r = Rng(0x9E3779B97F4A7C15);
    let c: Buffer<u32> = (0..n)
        .map(|_| {
            let x = r.next();
            match kind {
                // Product of two uniforms: low codes are hot, as frequency-ordered dictionaries give.
                Codes::Skewed => {
                    let (a, b) = ((x >> 32) as f64 / 2f64.powi(32), (x as u32) as f64 / 2f64.powi(32));
                    ((a * b * a * b) * k as f64) as u32
                }
                _ => (x % k as u64) as u32,
            }
        })
        .collect();
    let validity = match kind {
        Codes::Nullable => Validity::from_iter((0..n).map(|i| i % 10 != 3)),
        _ => Validity::NonNullable,
    };
    if matches!(kind, Codes::Packed) {
        let c: Buffer<u16> = c.iter().map(|&x| x as u16).collect();
        let bw = (usize::BITS - (k - 1).leading_zeros()) as u8;
        let session = VortexSession::empty().with::<ArraySession>().with::<MemorySession>();
        return BitPacked::encode(
            &PrimitiveArray::new(c, validity).into_array(),
            bw,
            &mut session.create_execution_ctx(),
        )
        .unwrap()
        .into_array();
    }
    PrimitiveArray::new(c, validity).into_array()
}

fn prim(c: &mut ExecutionCtx, a: ArrayRef) -> PrimitiveArray {
    a.execute::<PrimitiveArray>(c).unwrap()
}

fn run(name: &str, kind: Codes, vals: &ArrayRef, n: usize, s: &VortexSession) {
    let k = vals.len();
    let codes = codes(kind, n, k);
    let a = DictArray::try_new(codes.clone(), vals.clone()).unwrap().into_array();
    let push = || prim(&mut s.create_execution_ctx(), a.clone());
    let first = || {
        let mut c = s.create_execution_ctx();
        let p = prim(&mut c, vals.clone()).into_array();
        prim(&mut c, DictArray::try_new(codes.clone(), p).unwrap().into_array())
    };
    // Same logical result (compare via the public assert).
    let mut c = s.create_execution_ctx();
    let (l, r) = (push(), first());
    for i in (0..n).step_by(97) {
        assert_eq!(
            l.clone().into_array().execute_scalar(i, &mut c).unwrap(),
            r.clone().into_array().execute_scalar(i, &mut c).unwrap(),
            "{name} row {i}"
        );
    }
    let (pb, _) = allocs(push);
    let (fb, _) = allocs(first);
    let p1 = times(|| {
        black_box(push());
    });
    let f1 = times(|| {
        black_box(first());
    });
    let p2 = times(|| {
        black_box(push());
    });
    let (pm, pd) = (p1.0.min(p2.0), p1.1.min(p2.1));
    println!(
        "{name},{kind:?},{n},{k},{:.4},{pm:.1},{pd:.1},{:.1},{:.1},{:.2},{:.2},{pb},{fb},{:.2}",
        n as f64 / k as f64, f1.0, f1.1, pm / f1.0, pd / f1.1, pb as f64 / fb as f64
    );
}

fn main() {
    let s = VortexSession::empty()
        .with::<ArraySession>()
        .with::<KernelSession>()
        .with::<AggregateFnSession>()
        .with::<MemorySession>();
    vortex_fastlanes::initialize(&s);
    vortex_alp::initialize(&s);
    vortex_zigzag::initialize(&s);
    let filter = std::env::args().nth(1).unwrap_or_default();
    println!("encoding,codes,rows,values,rows_per_value,push_min_us,push_med_us,first_min_us,first_med_us,speedup_min,speedup_med,push_bytes,first_bytes,bytes_ratio");
    let n = 65_536usize;
    for k in [256usize, 1024, 4096, 16_384, 32_768, 65_536, 131_072, 262_144] {
        let mut c = s.create_execution_ctx();
        let ctx = &mut c;
        let perm = |i: usize| (i * 7919) % k;
        let bw = (usize::BITS - (k - 1).leading_zeros()) as u8;
        let nn = Validity::NonNullable;

        let u: Buffer<u64> = (0..k).map(|i| perm(i) as u64).collect();
        let bp = BitPacked::encode(&PrimitiveArray::new(u, nn.clone()).into_array(), bw, ctx).unwrap().into_array();
        let iv: Buffer<i64> = (0..k).map(|i| 1_000_000 + perm(i) as i64).collect();
        let ints = PrimitiveArray::new(iv, nn.clone());
        let f = FoR::encode(ints.clone(), ctx).unwrap();
        let FoRReferences::Global(rf) = f.references() else { panic!() };
        let fbp = BitPacked::encode(f.encoded(), bw, ctx).unwrap().into_array();
        let for_bp = FoR::try_new(fbp, rf.clone()).unwrap().into_array();
        let zv: Buffer<i64> = (0..k).map(|i| perm(i) as i64 - (k / 2) as i64).collect();
        let zz = zigzag_encode(PrimitiveArray::new(zv, nn.clone()).as_view()).unwrap().into_array();
        let small: Buffer<i32> = (0..k).map(|i| perm(i) as i32).collect();
        let widen = WidenArray::try_new(
            PrimitiveArray::new(small, nn.clone()).into_array(),
            DType::Primitive(PType::I64, Nullability::NonNullable),
        ).unwrap().into_array();
        let price: Buffer<f64> = (0..k).map(|i| perm(i) as f64 / 100.0).collect();
        let alp = alp_encode(PrimitiveArray::new(price.clone(), nn.clone()).as_view(), None, ctx).unwrap();
        assert!(alp.patches().is_none());
        let with_exc = |every: usize| -> Buffer<f64> {
            (0..k).map(|i| if i % every == 7 { (i as f64 + 2.0).sqrt() * std::f64::consts::PI } else { perm(i) as f64 / 100.0 }).collect()
        };
        let exc = |every: usize, ctx: &mut ExecutionCtx| {
            let a = alp_encode(PrimitiveArray::new(with_exc(every), nn.clone()).as_view(), None, ctx).unwrap();
            assert!(a.patches().is_some());
            a.into_array()
        };
        let (alp2, alp02) = (exc(50, ctx), exc(250, ctx));
        let mut r = Rng(42);
        let real: Buffer<f64> = (0..k).map(|_| (r.next() >> 11) as f64 / 2f64.powi(53) * 2.0 - 1.0).collect();
        let real = PrimitiveArray::new(real, nn.clone());
        let rd = RDEncoder::new(real.as_slice::<f64>()).encode(real.as_view()).into_array();

        for (name, v) in [
            ("BitPacked(control)", &bp),
            ("FoR(BitPacked)", &for_bp),
            ("ZigZag(Prim)", &zz),
            ("Widen(Prim)", &widen),
            ("ALP(Prim)", &alp.into_array()),
            ("ALP+0.4%exc", &alp02),
            ("ALP+2%exc", &alp2),
            ("ALPRD", &rd),
        ] {
            if !name.contains(&filter) { continue; }
            run(name, Codes::Uniform, v, n, &s);
            if k == 4096 {
                run(name, Codes::Skewed, v, n, &s);
                run(name, Codes::Nullable, v, n, &s);
                run(name, Codes::Packed, v, n, &s);
            }
        }
    }
}
