use arrow_array::cast::AsArray;
use arrow_array::types::*;
use arrow_array::*;
use arrow_buffer::{i256, ArrowNativeType, BooleanBuffer, Buffer, IntervalMonthDayNano, NullBuffer, OffsetBuffer, ScalarBuffer};
use arrow_data::ArrayData;
use arrow_ord::sort::{lexsort_to_indices, sort, sort_limit, sort_to_indices, SortColumn, SortOptions};
use arrow_schema::{DataType, Field};
use std::cmp::Ordering;
use std::collections::{BTreeMap, HashSet};
use std::io::Write;
use std::sync::Arc;

struct R(u64);
impl R {
    fn next(&mut self) -> u64 { // splitmix64
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn n(&mut self, n: usize) -> usize { (self.next() % n as u64) as usize }
    fn p(&mut self, pct: usize) -> bool { self.n(100) < pct }
}

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum K { I(i128), B(Vec<u8>), T(i32, i32, i64) }
type Row = Option<Vec<Option<K>>>;

// own totalOrder key: flip magnitude bits when negative
fn f32k(v: f32) -> K { let b = v.to_bits() as i32; K::I(if b < 0 { b as i128 ^ 0x7fff_ffff } else { b as i128 }) }
fn f64k(v: f64) -> K { let b = v.to_bits() as i64; K::I(if b < 0 { b as i128 ^ 0x7fff_ffff_ffff_ffff } else { b as i128 }) }

const TYPES: [&str; 16] = ["i32", "i64", "u8", "u64", "f32", "f64", "bool", "utf8", "largeutf8", "binary",
    "utf8view_inline", "utf8view_long", "binaryview_long", "decimal128", "decimal256", "interval_mdn"];

fn bytes(r: &mut R, long: bool) -> Vec<u8> {
    let short: [&[u8]; 9] = [b"", b"\0", b"\0\0", b"a", b"a\0", b"ab", b"abcd", b"abcde", b"b"];
    if !long || r.p(35) { return short[r.n(9)].to_vec(); }
    let base = b"0123456789abcdef0123456789abcdef";
    let l = [12, 13, 15, 16, 17, 18, 30][r.n(7)];
    let mut v = base[..l].to_vec();
    if r.p(30) { let i = r.n(l); v[i] = b'z'; }
    if r.p(30) { let i = l - 1; v[i] = 0; }
    v
}

/// returns (array, model). `valid` = validity of slots; garbage stays under nulls
fn child(r: &mut R, t: usize, valid: &[bool], with_nulls: bool) -> (ArrayRef, Vec<Option<K>>) {
    let n = valid.len();
    let nulls = with_nulls.then(|| NullBuffer::from(valid.to_vec()));
    macro_rules! prim { ($A:ty, $k:expr, $g:expr) => {{
        let v: Vec<_> = (0..n).map(|_| $g(r)).collect();
        let ks: Vec<K> = v.iter().map(|x| $k(*x)).collect();
        (Arc::new(PrimitiveArray::<$A>::new(v.into(), nulls)) as ArrayRef, ks)
    }}}
    let (a, ks) = match TYPES[t] {
        "i32" => prim!(Int32Type, |x: i32| K::I(x as i128), |r: &mut R| r.n(6) as i32 - 3),
        "i64" => prim!(Int64Type, |x: i64| K::I(x as i128), |r: &mut R| if r.p(10) { [i64::MIN, i64::MAX][r.n(2)] } else { r.n(1000) as i64 }),
        "u8" => prim!(UInt8Type, |x: u8| K::I(x as i128), |r: &mut R| [0u8, 1, 127, 128, 255][r.n(5)]),
        "u64" => prim!(UInt64Type, |x: u64| K::I(x as i128), |r: &mut R| [0u64, 1, 1 << 63, u64::MAX][r.n(4)]),
        "f32" => prim!(Float32Type, f32k, |r: &mut R| [0.0f32, -0.0, 1.0, -1.0, f32::NAN, -f32::NAN, f32::from_bits(0x7fc00001), f32::INFINITY, f32::NEG_INFINITY][r.n(9)]),
        "f64" => prim!(Float64Type, f64k, |r: &mut R| [0.0f64, -0.0, 1.5, -1.5, f64::NAN, -f64::NAN, f64::from_bits(0x7ff8000000000001), f64::INFINITY, f64::NEG_INFINITY][r.n(9)]),
        "decimal128" => prim!(Decimal128Type, |x: i128| K::I(x), |r: &mut R| r.n(9) as i128 - 4),
        "decimal256" => prim!(Decimal256Type, |x: i256| K::I(x.to_i128().unwrap()), |r: &mut R| i256::from_i128(r.n(9) as i128 - 4)),
        "interval_mdn" => prim!(IntervalMonthDayNanoType, |x: IntervalMonthDayNano| K::T(x.months, x.days, x.nanoseconds),
            |r: &mut R| IntervalMonthDayNano::new(r.n(3) as i32 - 1, r.n(3) as i32 - 1, r.n(3) as i64 - 1)),
        "bool" => {
            let v: Vec<bool> = (0..n).map(|_| r.p(50)).collect();
            (Arc::new(BooleanArray::new(BooleanBuffer::from(v.clone()), nulls)) as ArrayRef, v.iter().map(|b| K::I(*b as i128)).collect())
        }
        ty => {
            let long = ty != "utf8view_inline";
            let v: Vec<Vec<u8>> = (0..n).map(|_| bytes(r, long)).collect();
            let s = || v.iter().map(|b| std::str::from_utf8(b).unwrap());
            let vb = || v.iter().map(|b| b.as_slice());
            // build without nulls, then attach nulls so that garbage stays under null slots
            let a: ArrayRef = match ty {
                "utf8" => { let (o, d, _) = StringArray::from_iter_values(s()).into_parts(); Arc::new(StringArray::new(o, d, nulls)) }
                "largeutf8" => { let (o, d, _) = LargeStringArray::from_iter_values(s()).into_parts(); Arc::new(LargeStringArray::new(o, d, nulls)) }
                "binary" => { let (o, d, _) = BinaryArray::from_iter_values(vb()).into_parts(); Arc::new(BinaryArray::new(o, d, nulls)) }
                "utf8view_inline" | "utf8view_long" => { let (o, d, _) = StringViewArray::from_iter_values(s()).into_parts(); Arc::new(StringViewArray::new(o, d, nulls)) }
                "binaryview_long" => { let (o, d, _) = BinaryViewArray::from_iter_values(vb()).into_parts(); Arc::new(BinaryViewArray::new(o, d, nulls)) }
                x => unreachable!("{x}"),
            };
            (a, v.into_iter().map(K::B).collect())
        }
    };
    let m = ks.into_iter().enumerate().map(|(i, k)| (!with_nulls || valid[i]).then_some(k)).collect();
    (a, m)
}

fn read_child(a: &dyn Array) -> Vec<Option<K>> {
    macro_rules! p { ($A:ty, $k:expr) => { a.as_primitive::<$A>().iter().map(|x| x.map($k)).collect() } }
    match a.data_type() {
        DataType::Int32 => p!(Int32Type, |x| K::I(x as i128)),
        DataType::Int64 => p!(Int64Type, |x| K::I(x as i128)),
        DataType::UInt8 => p!(UInt8Type, |x| K::I(x as i128)),
        DataType::UInt64 => p!(UInt64Type, |x| K::I(x as i128)),
        DataType::Float32 => p!(Float32Type, f32k),
        DataType::Float64 => p!(Float64Type, f64k),
        DataType::Decimal128(_, _) => p!(Decimal128Type, K::I),
        DataType::Decimal256(_, _) => p!(Decimal256Type, |x| K::I(x.to_i128().unwrap())),
        DataType::Interval(_) => p!(IntervalMonthDayNanoType, |x| K::T(x.months, x.days, x.nanoseconds)),
        DataType::Boolean => a.as_boolean().iter().map(|x| x.map(|b| K::I(b as i128))).collect(),
        DataType::Utf8 => a.as_string::<i32>().iter().map(|x| x.map(|b| K::B(b.as_bytes().to_vec()))).collect(),
        DataType::LargeUtf8 => a.as_string::<i64>().iter().map(|x| x.map(|b| K::B(b.as_bytes().to_vec()))).collect(),
        DataType::Binary => a.as_binary::<i32>().iter().map(|x| x.map(|b| K::B(b.to_vec()))).collect(),
        DataType::Utf8View => a.as_string_view().iter().map(|x| x.map(|b| K::B(b.as_bytes().to_vec()))).collect(),
        DataType::BinaryView => a.as_binary_view().iter().map(|x| x.map(|b| K::B(b.to_vec()))).collect(),
        d => unreachable!("{d}"),
    }
}
fn read_rows(a: &dyn Array) -> Vec<Row> {
    (0..a.len()).map(|i| a.is_valid(i).then(|| read_child(&match a.data_type() {
        DataType::List(_) => a.as_list::<i32>().value(i),
        DataType::LargeList(_) => a.as_list::<i64>().value(i),
        DataType::ListView(_) => a.as_list_view::<i32>().value(i),
        DataType::LargeListView(_) => a.as_list_view::<i64>().value(i),
        d => unreachable!("{d}"),
    }))).collect()
}

/// order of two optionals in the OUTPUT: nulls placed by nulls_first, values by `f`, reversed if descending
fn opt<T>(a: &Option<T>, b: &Option<T>, o: SortOptions, f: impl Fn(&T, &T) -> Ordering) -> Ordering {
    match (a, b) {
        (None, None) => Ordering::Equal,
        (None, _) => if o.nulls_first { Ordering::Less } else { Ordering::Greater },
        (_, None) => if o.nulls_first { Ordering::Greater } else { Ordering::Less },
        (Some(a), Some(b)) => f(a, b),
    }
}
fn oracle(a: &Row, b: &Row, o: SortOptions) -> Ordering {
    opt(a, b, o, |a, b| {
        for (x, y) in a.iter().zip(b) {
            let c = opt(x, y, o, |x, y| if o.descending { y.cmp(x) } else { x.cmp(y) });
            if c != Ordering::Equal { return c; }
        }
        if o.descending { b.len().cmp(&a.len()) } else { a.len().cmp(&b.len()) }
    })
}

const OPTS: [SortOptions; 4] = [
    SortOptions { descending: false, nulls_first: true }, SortOptions { descending: false, nulls_first: false },
    SortOptions { descending: true, nulls_first: true }, SortOptions { descending: true, nulls_first: false }];

fn sorted(rows: &[Row], o: SortOptions) -> Vec<Row> { let mut v = rows.to_vec(); v.sort_by(|a, b| oracle(a, b, o)); v }

fn check(rows: &[Row], want: &[Row], got: &UInt32Array, limit: Option<usize>, ctx: &str) -> Result<(), String> {
    let k = limit.unwrap_or(rows.len()).min(rows.len());
    if got.len() != k || got.null_count() != 0 { return Err(format!("{ctx}: length {} want {k}", got.len())); }
    let set: HashSet<u32> = got.values().iter().copied().collect();
    if set.len() != k { return Err(format!("{ctx}: duplicate indices")); }
    for (j, i) in got.values().iter().enumerate() {
        if rows[*i as usize] != want[j] { return Err(format!("{ctx}: position {j} got {:?} want {:?}", rows[*i as usize], want[j])); }
    }
    Ok(())
}

type Cov = BTreeMap<String, u64>;
fn hit(c: &mut Cov, k: &str) { *c.entry(k.to_string()).or_default() += 1; }

fn case(seed: u64, cov: &mut Cov, out: &mut dyn Write, neg: bool) -> Result<(), String> {
    let r = &mut R(seed.wrapping_mul(0x2545F4914F6CDD1D) ^ 0xABCDEF);
    let kind = (seed % 4) as usize;
    let t = ((seed / 4) % 16) as usize;
    let kinds = ["List", "LargeList", "ListView", "LargeListView"];
    hit(cov, &format!("kind {}", kinds[kind])); hit(cov, &format!("child {}", TYPES[t]));
    hit(cov, &format!("pair {}x{}", kinds[kind], TYPES[t]));
    let big = r.p(3);
    let n = if big { 21 + r.n(300) } else { r.n(24) };
    let l = if r.p(4) { 0 } else if big { r.n(800) } else { r.n(50) };
    let shape = r.n(8);
    let (mut off, mut size) = (vec![0usize; n], vec![0usize; n]);
    let view = kind >= 2;
    let mut offs = vec![];
    if !view {
        offs = (0..=n).map(|_| r.n(l + 1)).collect();
        if shape == 0 { let v = offs[0]; offs.fill(v); }
        if shape < 4 && n > 0 { // many empties / repeated
            for i in 1..=n { if r.p(40) { offs[i] = offs[i - 1]; } }
        }
        offs.sort();
        for i in 0..n { off[i] = offs[i]; size[i] = offs[i + 1] - offs[i]; }
    } else {
        let mut cur = r.n(l / 2 + 1);
        for i in 0..n {
            let maxs = if r.p(5) { l } else { 4 };
            match shape {
                0 => { off[i] = r.n(l + 1); size[i] = 0; }                                  // all empty, any offset
                1 => { off[i] = cur; size[i] = r.n(4).min(l - cur); cur += size[i]; }       // contiguous
                _ => { off[i] = r.n(l + 1); size[i] = r.n(maxs + 1).min(l - off[i]); }      // arbitrary
            }
            if i > 0 && shape == 2 && r.p(40) { let j = r.n(i); off[i] = off[j]; size[i] = size[j]; }
            if r.p(20) { off[i] = [0, l, r.n(l + 1)][r.n(3)]; size[i] = 0; }                 // empties at 0, L, anywhere
        }
        if shape == 3 { off.reverse(); size.reverse(); }
    }
    let pn = r.n(6);
    let pmask: Vec<bool> = (0..n).map(|_| match pn { 0 | 1 => true, 2 => false, _ => !r.p(25) }).collect();
    let pnulls = (pn != 0).then(|| NullBuffer::from(pmask.clone())); // pn==1: null buffer with zero nulls
    // slice of slice
    let (mut a0, mut len) = (0, n);
    let nsl = r.n(4);
    let mut sl = vec![];
    for _ in 0..nsl { let o = r.n(len + 1); let ln = if r.p(50) { len - o } else { r.n(len - o + 1) }; sl.push((o, ln)); a0 += o; len = ln; }
    // child nulls
    let used: Vec<bool> = { let mut u = vec![false; l]; for i in a0..a0 + len { for x in off[i]..off[i] + size[i] { u[x] = true; } } u };
    let cn = r.n(5);
    let cvalid: Vec<bool> = (0..l).map(|i| match cn { 0 => true, 1 => used[i] || r.p(20), 2 => false, _ => !r.p(25) }).collect();
    // child itself sliced: pad before and after
    let (pre, post) = if r.p(60) { (r.n(13), r.n(9)) } else { (0, 0) };
    let mut full = (0..pre).map(|_| r.p(50)).collect::<Vec<_>>(); full.extend(&cvalid); full.extend((0..post).map(|_| r.p(50)));
    let (c, m) = child(r, t, &full, cn != 0);
    let c = c.slice(pre, l); let m = &m[pre..pre + l];
    let f = Arc::new(Field::new_list_field(c.data_type().clone(), true));
    let via_data = r.p(25);
    fn mk<O: OffsetSizeTrait>(f: Arc<Field>, view: bool, offs: &[usize], off: &[usize], size: &[usize], c: ArrayRef, nl: Option<NullBuffer>) -> ArrayRef {
        let v = |x: &[usize]| x.iter().map(|x| O::usize_as(*x)).collect::<Vec<_>>();
        if view { Arc::new(GenericListViewArray::<O>::new(f, v(off).into(), v(size).into(), c, nl)) }
        else { Arc::new(GenericListArray::<O>::new(f, OffsetBuffer::new(v(offs).into()), c, nl)) }
    }
    let mut arr = if kind % 2 == 0 { mk::<i32>(f, view, &offs, &off, &size, c, pnulls) } else { mk::<i64>(f, view, &offs, &off, &size, c, pnulls) };
    if via_data { // through ArrayData with an ArrayData offset (validated build)
        hit(cov, "via ArrayData offset");
        let d = arr.to_data();
        let d = ArrayData::builder(d.data_type().clone()).len(len).offset(a0).buffers(d.buffers().to_vec())
            .child_data(d.child_data().to_vec()).null_bit_buffer(d.nulls().map(|n| { assert_eq!(n.offset(), 0); n.buffer().clone() })).build().unwrap();
        arr = make_array(d);
    } else { for (o, ln) in &sl { arr = arr.slice(*o, *ln); } }
    let rows: Vec<Row> = (a0..a0 + len).map(|i| pmask[i].then(|| m[off[i]..off[i] + size[i]].to_vec())).collect();
    if read_rows(&arr) != rows { panic!("harness model mismatch seed {seed}"); }

    // coverage
    let w = a0..a0 + len;
    if len == 0 { hit(cov, "zero-length parent"); } else {
        if nsl >= 2 { hit(cov, "slice of slice"); }
        if nsl >= 1 && a0 > 0 { hit(cov, "sliced parent, offset>0"); }
        if rows.iter().all(|x| x.is_none()) { hit(cov, "all rows null"); }
        if rows.iter().all(|x| x.as_ref().is_some_and(|x| x.is_empty())) { hit(cov, "all rows valid and empty"); }
        if w.clone().all(|i| size[i] == 0 || !pmask[i]) { hit(cov, "every row empty or null"); }
        if w.clone().any(|i| !pmask[i] && size[i] > 0) { hit(cov, "null row with non-empty range"); }
        if pre > 0 { hit(cov, "child itself sliced, offset>0"); }
        if len > 20 { hit(cov, "more than 20 rows"); }
        let ne: Vec<usize> = w.clone().filter(|i| size[*i] > 0).collect();
        let (fi, la) = (ne.iter().map(|i| off[*i]).min().unwrap_or(0), ne.iter().map(|i| off[*i] + size[*i]).max().unwrap_or(0));
        if !ne.is_empty() { if fi > 0 { hit(cov, "range starts after 0"); } if la < l { hit(cov, "range ends before child end"); } }
        if cn != 0 { let inr = (fi..la).any(|i| !cvalid[i]); if !inr && cvalid.iter().any(|v| !v) { hit(cov, "child nulls only outside range"); } if inr { hit(cov, "child nulls inside range"); } }
        if view {
            if w.clone().any(|i| size[i] == 0 && pmask[i] && off[i] < fi) { hit(cov, "view: empty valid row offset before range"); }
            if w.clone().any(|i| size[i] == 0 && pmask[i] && off[i] > la) { hit(cov, "view: empty valid row offset after range"); }
            if w.clone().any(|i| size[i] == 0 && off[i] == l) { hit(cov, "view: empty row offset == child len"); }
            if ne.windows(2).any(|p| off[p[1]] < off[p[0]]) { hit(cov, "view: out of order"); }
            if ne.windows(2).any(|p| off[p[1]] < off[p[0]] + size[p[0]] && off[p[0]] < off[p[1]] + size[p[1]]) { hit(cov, "view: overlapping adjacent"); }
            if ne.iter().any(|i| !pmask[*i] && (off[*i] == fi || off[*i] + size[*i] == la)) { hit(cov, "view: null row at range edge"); }
        }
        if rows.iter().collect::<Vec<_>>().windows(2).any(|p| p[0] == p[1]) { hit(cov, "tied adjacent rows"); }
    }

    // run-end encoded wrapper
    let ree = if len > 0 && r.p(40) { hit(cov, "run-end encoded (list values)");
        let mut ends = vec![]; let mut e = 0; for _ in 0..len { e += 1 + r.n(3); ends.push(e); }
        let o = r.n(e); let ln = 1 + r.n(e - o); let w = r.n(3);
        fn mkr<T: RunEndIndexType>(ends: &[usize], a: &dyn Array, o: usize, l: usize) -> ArrayRef {
            let e = PrimitiveArray::<T>::from_iter_values(ends.iter().map(|x| T::Native::from_usize(*x).unwrap()));
            let x = RunArray::<T>::try_new(&e, a).unwrap(); Arc::new(x.slice(o, l)) }
        let a = match w { 0 => mkr::<Int16Type>(&ends, &arr, o, ln), 1 => mkr::<Int32Type>(&ends, &arr, o, ln), _ => mkr::<Int64Type>(&ends, &arr, o, ln) };
        let lr: Vec<Row> = (o..o + ln).map(|x| rows[ends.iter().position(|e| x < *e).unwrap()].clone()).collect();
        Some((a, lr)) } else { None };
    fn read_ree(a: &dyn Array) -> Vec<Row> {
        fn g<T: RunEndIndexType>(a: &dyn Array) -> Vec<Row> { let a = a.as_any().downcast_ref::<RunArray<T>>().unwrap(); let v = read_rows(a.values()); (0..a.len()).map(|i| v[a.get_physical_index(i)].clone()).collect() }
        let DataType::RunEndEncoded(e, _) = a.data_type() else { unreachable!() };
        match e.data_type() { DataType::Int16 => g::<Int16Type>(a), DataType::Int32 => g::<Int32Type>(a), _ => g::<Int64Type>(a) }
    }

    for (oi, o) in OPTS.iter().enumerate() {
        let want = sorted(&rows, *o);
        let used_opts = if neg { OPTS[(oi + 1) % 4] } else { *o };
        for limit in [None, Some(r.n(len + 3))] {
            let ctx = format!("seed {seed} {} {} {o:?} limit {limit:?}", kinds[kind], TYPES[t]);
            let ix = sort_to_indices(&arr, Some(used_opts), limit).unwrap();
            check(&rows, &want, &ix, limit, &ctx)?;
            out.write_all(&(ix.len() as u32).to_le_bytes()).unwrap();
            for v in ix.values() { out.write_all(&v.to_le_bytes()).unwrap(); }
            hit(cov, "calls sort_to_indices");
            let lx = lexsort_to_indices(&[SortColumn { values: arr.clone(), options: Some(*o) }], limit).unwrap();
            check(&rows, &want, &lx, limit, &format!("{ctx} lexsort"))?;
            hit(cov, "calls lexsort_to_indices");
            let k = limit.unwrap_or(len).min(len);
            let s = sort_limit(&arr, Some(*o), limit).unwrap();
            if read_rows(&s) != want[..k] { return Err(format!("{ctx} sort_limit")); }
            hit(cov, "calls sort_limit");
            if limit.is_none() { if read_rows(&sort(&arr, Some(*o)).unwrap()) != want { return Err(format!("{ctx} sort")); } hit(cov, "calls sort"); }
            if let Some((a, lr)) = &ree {
                let want = sorted(lr, *o);
                let ix = sort_to_indices(a, Some(*o), limit).unwrap();
                check(lr, &want, &ix, limit, &format!("{ctx} ree"))?;
                out.write_all(&(ix.len() as u32).to_le_bytes()).unwrap();
                for v in ix.values() { out.write_all(&v.to_le_bytes()).unwrap(); }
                let k = limit.unwrap_or(lr.len()).min(lr.len());
                let s = sort_limit(a, Some(*o), limit).unwrap();
                if limit == Some(0) { if s.len() != 0 { return Err("ree limit0".into()); } }
                else if read_ree(&s) != want[..k] { return Err(format!("{ctx} ree sort_limit")); }
                hit(cov, "calls REE sort_to_indices + sort_limit");
            }
        }
    }
    Ok(())
}

/// Arrays that violate the constructors' contract. Prints one line per case: category and outcome.
fn unchecked(cases: u64) {
    std::panic::set_hook(Box::new(|_| {}));
    let mut lines = String::new();
    for seed in 0..cases {
        let r = &mut R(seed ^ 0x5555_0000);
        let n = 1 + r.n(6); let l = 1 + r.n(8);
        let vals: Vec<i32> = (0..l).map(|_| r.n(4) as i32).collect();
        let c: ArrayRef = Arc::new(Int32Array::from(vals.clone()));
        let f = Arc::new(Field::new_list_field(DataType::Int32, true));
        let cat = ["view-null-row-bad", "view-valid-row-bad", "view-empty-row-bad-offset", "list-offsets-bad"][(seed % 4) as usize];
        let badv: [i32; 7] = [-1, -5, i32::MIN, i32::MAX, l as i32 + 1, l as i32 + 3, 100];
        let valid: Vec<bool> = (0..n).map(|_| !r.p(35)).collect();
        let nl = Some(NullBuffer::from(valid.clone()));
        let arr: ArrayRef;
        // rows as mathematically meant; None = row reads out of bounds
        let mut rows: Vec<Option<Row>> = vec![];
        if cat != "list-offsets-bad" {
            let (mut o, mut s) = (vec![], vec![]);
            for i in 0..n { let a = r.n(l + 1); let mut a_ = a as i32; let mut z = r.n(l - a + 1) as i32;
                let hitit = match cat { "view-null-row-bad" => !valid[i], "view-valid-row-bad" => valid[i] && r.p(40), _ => { valid[i] && r.p(50) } };
                if hitit { if cat == "view-empty-row-bad-offset" { z = 0; a_ = badv[r.n(7)]; } else { if r.p(70) { a_ = badv[r.n(7)]; } if r.p(70) { z = badv[r.n(7)]; } } }
                o.push(a_); s.push(z);
                rows.push(if !valid[i] { Some(None) } else if z == 0 { Some(Some(vec![])) } else if a_ >= 0 && z > 0 && a_ as i64 + z as i64 <= l as i64 {
                    Some(Some(vals[a_ as usize..(a_ + z) as usize].iter().map(|v| Some(K::I(*v as i128))).collect())) } else { None });
            }
            arr = Arc::new(unsafe { ListViewArray::new_unchecked(f, o.into(), s.into(), c, nl) });
        } else {
            let mut o: Vec<i32> = (0..=n).map(|_| r.n(l + 1) as i32).collect(); o.sort();
            for _ in 0..1 + r.n(2) { let i = r.n(n + 1); o[i] = if r.p(50) { badv[r.n(7)] } else { r.n(l + 1) as i32 }; }
            if o[0] >= 0 && *o.last().unwrap() <= l as i32 && o.windows(2).all(|w| w[0] <= w[1]) { continue; }
            for i in 0..n { let (a, b) = (o[i], o[i + 1]); rows.push(if !valid[i] { Some(None) } else if a >= 0 && a <= b && b <= l as i32 {
                Some(Some(vals[a as usize..b as usize].iter().map(|v| Some(K::I(*v as i128))).collect())) } else { None }); }
            let ob = unsafe { OffsetBuffer::new_unchecked(ScalarBuffer::from(o)) };
            // GenericListArray::new would check the last offset; go through unchecked ArrayData
            let d = unsafe { ArrayData::builder(DataType::List(f)).len(n).add_buffer(ob.inner().inner().clone()).add_child_data(c.to_data()).nulls(nl).build_unchecked() };
            arr = make_array(d);
        }
        let o = OPTS[r.n(4)];
        let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| sort_to_indices(&arr, Some(o), None).unwrap()));
        let out = match res { Err(_) => "panic".to_string(), Ok(ix) => {
            let q = match rows.iter().cloned().collect::<Option<Vec<Row>>>() { None => "ok-but-row-was-out-of-bounds".to_string(),
                Some(rows) => match check(&rows, &sorted(&rows, o), &ix, None, "") { Ok(_) => "ok-correct".into(), Err(_) => "WRONG".into() } };
            q } };
        lines += &format!("{seed} {cat} {out}\n");
    }
    print!("{lines}");
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let _ = Buffer::from(vec![0u8]);
    if a[1] == "unchecked" { return unchecked(a[2].parse().unwrap()); }
    let cases: u64 = a[2].parse().unwrap();
    let mut cov = Cov::new();
    let mut out: Box<dyn Write> = if a.len() > 3 { Box::new(std::io::BufWriter::new(std::fs::File::create(&a[3]).unwrap())) } else { Box::new(std::io::sink()) };
    let neg = a[1] == "neg"; let keep = neg || a[1] == "count";
    if keep { std::panic::set_hook(Box::new(|_| {})); }
    let (mut bad, mut pan) = (0u64, 0u64); let mut first = None;
    for s in 0..cases {
        let res = if keep { std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| case(s, &mut cov, &mut *out, neg))) } else { Ok(case(s, &mut cov, &mut *out, neg)) };
        match res { Ok(Ok(())) => {} Ok(Err(e)) => { bad += 1; first.get_or_insert(e); if !keep { break; } } Err(_) => pan += 1 }
    }
    out.flush().unwrap();
    println!("arrays {cases}, oracle mismatches {bad}, panics {pan}, first {first:?}");
    if !keep { for (k, v) in cov { println!("{v:>9}  {k}"); } }
}
