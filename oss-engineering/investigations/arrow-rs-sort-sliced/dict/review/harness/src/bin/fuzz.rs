// Independent randomized check. Logical rows are kept as plain Rust data; the oracle never reads an Arrow array.
use arrow_array::types::*;
use arrow_array::*;
use arrow_buffer::{BooleanBuffer, NullBuffer, ScalarBuffer, i256, OffsetBuffer};
use arrow_ord::sort::{review_sort_dict, sort, sort_limit, sort_to_indices};
use arrow_schema::{DataType, SortOptions};
use rand::{Rng, SeedableRng, rngs::StdRng};
use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::sync::Arc;

#[derive(Clone, Debug, PartialEq)]
enum V { I(i128), F(f64), B(Vec<u8>), T(bool) }
fn cmp(a: &V, b: &V) -> Ordering {
    match (a, b) {
        (V::I(a), V::I(b)) => a.cmp(b),
        (V::F(a), V::F(b)) => a.total_cmp(b),
        (V::B(a), V::B(b)) => a.cmp(b),
        (V::T(a), V::T(b)) => a.cmp(b),
        _ => unreachable!(),
    }
}
const KINDS: usize = 14;
fn gen_val(r: &mut StdRng, kind: usize, card: u32) -> V {
    let n = r.random_range(0..card) as i128 - (card / 2) as i128;
    match kind {
        0 => V::I(n.rem_euclid(256) - 128),
        1..=5 => V::I(n),
        6 => V::F(match r.random_range(0..8) { 0 => f64::NAN, 1 => -f64::NAN, 2 => 0.0, 3 => -0.0, 4 => f64::INFINITY, 5 => f64::NEG_INFINITY, _ => n as f64 / 3.0 }),
        7 => V::T(n & 1 == 0),
        _ => {
            let mut s = match r.random_range(0..4) { 0 => String::new(), 1 => "a shared prefix of more than 16 bytes ".into(), 2 => "p\0".into(), _ => "x".into() };
            if r.random_range(0..6) != 0 { s += &n.to_string(); }
            V::B(s.into_bytes())
        }
    }
}
fn prim<T: ArrowPrimitiveType>(v: &[V], nb: Option<NullBuffer>, f: impl Fn(i128) -> T::Native) -> ArrayRef {
    let b: Vec<T::Native> = v.iter().map(|v| match v { V::I(i) => f(*i), _ => unreachable!() }).collect();
    Arc::new(PrimitiveArray::<T>::new(b.into(), nb))
}
fn bytes<T: ByteArrayType>(v: &[V], nb: Option<NullBuffer>) -> ArrayRef {
    let s: Vec<&[u8]> = v.iter().map(|v| match v { V::B(b) => &b[..], _ => unreachable!() }).collect();
    let off = OffsetBuffer::<T::Offset>::from_lengths(s.iter().map(|s| s.len()));
    Arc::new(GenericByteArray::<T>::new(off, s.concat().into(), nb))
}
fn build(kind: usize, v: &[V], nb: Option<NullBuffer>) -> ArrayRef {
    let raw = || v.iter().map(|v| match v { V::B(b) => &b[..], _ => unreachable!() });
    match kind {
        0 => prim::<Int8Type>(v, nb, |i| i as i8),
        1 => prim::<Int32Type>(v, nb, |i| i as i32),
        2 => prim::<Int64Type>(v, nb, |i| i as i64),
        3 => prim::<Decimal128Type>(v, nb, |i| i),
        4 => prim::<Decimal256Type>(v, nb, |i| i256::from_i128(i)),
        5 => prim::<Date32Type>(v, nb, |i| i as i32),
        6 => Arc::new(Float64Array::new(v.iter().map(|v| match v { V::F(f) => *f, _ => unreachable!() }).collect(), nb)),
        7 => Arc::new(BooleanArray::new(BooleanBuffer::from_iter(v.iter().map(|v| matches!(v, V::T(true)))), nb)),
        8 => bytes::<Utf8Type>(v, nb),
        9 => bytes::<LargeUtf8Type>(v, nb),
        10 => bytes::<BinaryType>(v, nb),
        11 => bytes::<LargeBinaryType>(v, nb),
        12 => { let a = StringViewArray::from_iter_values(raw().map(|b| std::str::from_utf8(b).unwrap())); let (x, y, _) = a.into_parts(); Arc::new(StringViewArray::new(x, y, nb)) }
        _ => { let a = BinaryViewArray::from_iter_values(raw()); let (x, y, _) = a.into_parts(); Arc::new(BinaryViewArray::new(x, y, nb)) }
    }
}
type St = BTreeMap<String, u64>;
fn hit(st: &mut St, k: &str) { *st.entry(k.into()).or_default() += 1; }

fn case<K: ArrowDictionaryKeyType>(r: &mut StdRng, st: &mut St, bits: u32, signed: bool, nat: impl Fn(u64) -> K::Native) {
    let kind = r.random_range(0..KINDS);
    let max_keys = if bits == 8 { if signed { 128 } else { 256 } } else { 400 };
    let nvals = match r.random_range(0..5) { 0 => r.random_range(1..=4), 1 => max_keys, _ => r.random_range(1..=max_keys) };
    let len = match r.random_range(0..6) { 0 => 1, 1 => (nvals / 4).max(1), 2 => nvals / 4 + 1, 3 => r.random_range(1..=nvals * 2), _ => r.random_range(1..=(nvals / 4).max(1)) };
    let card = [2u32, 8, 60, 5000][r.random_range(0..4)];
    // values, physically inside a larger array
    let (vpre, vpost) = if r.random() { (r.random_range(0..70), r.random_range(0..20)) } else { (0, 0) };
    let phys: Vec<V> = (0..vpre + nvals + vpost).map(|_| gen_val(r, kind, card)).collect();
    let vnull = [0.0, 0.0, 0.2, 0.9, 1.0][r.random_range(0..5)];
    let vvalid: Vec<bool> = phys.iter().map(|_| !r.random_bool(vnull)).collect();
    let nb = if vnull > 0.0 || r.random_bool(0.3) { Some(NullBuffer::from(vvalid.clone())) } else { None };
    let values = build(kind, &phys, nb).slice(vpre, nvals);
    // keys, physically inside a larger array
    let (kpre, kpost) = if r.random() { (r.random_range(0..70), r.random_range(0..20)) } else { (0, 0) };
    let total = kpre + len + kpost;
    let knull = [0.0, 0.0, 0.2, 0.95, 1.0][r.random_range(0..5)];
    let kvalid: Vec<bool> = (0..total).map(|_| !r.random_bool(knull)).collect();
    let hot = r.random_range(1..=nvals);
    let base = r.random_range(0..=nvals - hot);
    let dist = r.random_range(0..3);
    let mut oob = false;
    let raw: Vec<u64> = (0..total).map(|i| {
        if !kvalid[i] && r.random_bool(0.7) {
            let x: u64 = if r.random_bool(0.3) { u64::MAX } else { r.random() };
            if i >= kpre && i < kpre + len { let m = if bits == 64 { x } else { x & ((1 << bits) - 1) }; oob |= m >= nvals as u64; }
            return x;
        }
        (match dist { 0 => r.random_range(0..nvals), 1 => base + r.random_range(0..hot), _ => (i * 7) % nvals }) as u64
    }).collect();
    let keys_buf: ScalarBuffer<K::Native> = raw.iter().map(|x| nat(*x)).collect::<Vec<_>>().into();
    let knb = if knull > 0.0 || r.random_bool(0.3) { Some(NullBuffer::from(kvalid.clone())) } else { None };
    let dict = DictionaryArray::<K>::new(PrimitiveArray::new(keys_buf, knb), values.clone()).slice(kpre, len);
    // logical rows: (key null, value)
    let rows: Vec<(bool, Option<V>)> = (kpre..kpre + len).map(|i| {
        if !kvalid[i] { return (true, None); }
        let p = vpre + raw[i] as usize;
        (false, vvalid[p].then(|| phys[p].clone()))
    }).collect();

    hit(st, "arrays"); hit(st, &format!("key {}", K::DATA_TYPE)); hit(st, &format!("value {}", values.data_type()));
    let gate = nvals >= 4 * len;
    let mut seen = vec![false; nvals]; (kpre..kpre + len).filter(|i| kvalid[*i]).for_each(|i| seen[raw[i] as usize] = true);
    for (c, n) in [
        (gate, "gate open"), (nvals == 4 * len, "exactly at gate"), (gate && rows.iter().any(|r| r.0), "gate: null key"), (gate && rows.iter().all(|r| r.0), "gate: all keys null"),
        (gate && rows.iter().any(|r| !r.0 && r.1.is_none()), "gate: referenced null value"),
        (gate && rows.iter().any(|r| r.0) && rows.iter().any(|r| !r.0 && r.1.is_none()), "gate: null key and referenced null value"),
        (gate && oob, "gate: out-of-range key under null"), (gate && vpre > 0, "gate: sliced values"), (gate && kpre > 0, "gate: sliced keys"),
        (gate && { let mut x: Vec<&V> = (0..nvals).filter(|i| seen[*i] && vvalid[vpre + *i]).map(|i| &phys[vpre + i]).collect(); let n = x.len(); x.sort_by(|a, b| cmp(a, b)); x.dedup_by(|a, b| cmp(a, b).is_eq()); x.len() < n }, "gate: referenced duplicate values"),
        (gate && nvals == max_keys && bits == 8, "gate: full key space (8-bit)"),
    ] { if c { hit(st, n); } }

    for o in 0..4 {
        let opt = SortOptions { descending: o & 1 == 1, nulls_first: o & 2 == 2 };
        let mut want: Vec<&(bool, Option<V>)> = rows.iter().collect();
        want.sort_by(|a, b| match (&a.1, &b.1) {
            (Some(x), Some(y)) => if opt.descending { cmp(y, x) } else { cmp(x, y) },
            (None, None) => if opt.nulls_first { b.0.cmp(&a.0) } else { a.0.cmp(&b.0) }, // null keys are outermost
            (None, _) => if opt.nulls_first { Ordering::Less } else { Ordering::Greater },
            (_, None) => if opt.nulls_first { Ordering::Greater } else { Ordering::Less },
        });
        for limit in [None, Some(r.random_range(0..=len + 2)), Some(1)] {
            let ctx = || format!("{} {} nvals={nvals} len={len} {opt:?} {limit:?}", K::DATA_TYPE, values.data_type());
            let got = sort_to_indices(&dict, Some(opt), limit).unwrap_or_else(|e| panic!("{e} {}", ctx()));
            hit(st, "sort_to_indices calls"); if gate { hit(st, "sort_to_indices calls, gate open"); }
            let n = limit.unwrap_or(len).min(len);
            assert_eq!(got.len(), n, "length {}", ctx());
            let mut used = vec![false; len];
            for (g, w) in got.values().iter().zip(&want) {
                assert!(!std::mem::replace(&mut used[*g as usize], true), "repeat {}", ctx());
                let g = &rows[*g as usize];
                assert!(g.0 == w.0 && match (&g.1, &w.1) { (None, None) => true, (Some(a), Some(b)) => cmp(a, b).is_eq(), _ => false }, "order {}", ctx());
            }
            for v in 0..3 {
                let other = review_sort_dict(&dict, opt, limit, v).unwrap();
                assert_eq!(got, other, "variant {v} differs {}", ctx());
            }
            if o == 0 { let s = if limit.is_none() { sort(&dict, Some(opt)) } else { sort_limit(&dict, Some(opt), limit) }.unwrap(); assert_eq!(s.len(), n); s.to_data().validate_full().unwrap(); }
        }
    }
    let _ = DataType::Null;
}
fn main() {
    let a: Vec<u64> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let mut r = StdRng::seed_from_u64(a[1]);
    let mut st = St::new();
    for i in 0..a[0] { let (r, st) = (&mut r, &mut st); match i % 8 {
        0 => case::<Int8Type>(r, st, 8, true, |x| x as i8), 1 => case::<UInt8Type>(r, st, 8, false, |x| x as u8),
        2 => case::<Int16Type>(r, st, 16, true, |x| x as i16), 3 => case::<UInt16Type>(r, st, 16, false, |x| x as u16),
        4 => case::<Int32Type>(r, st, 32, true, |x| x as i32), 5 => case::<UInt32Type>(r, st, 32, false, |x| x as u32),
        6 => case::<Int64Type>(r, st, 64, true, |x| x as i64), _ => case::<UInt64Type>(r, st, 64, false, |x| x),
    } }
    println!("seed {} OK", a[1]); for (k, v) in st { println!("{k}: {v}"); }
}
