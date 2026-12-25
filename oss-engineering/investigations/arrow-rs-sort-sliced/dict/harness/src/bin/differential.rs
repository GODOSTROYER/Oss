//! Random differential check of arrow_ord::sort_to_indices on dictionaries.
//! usage: differential [cases] [seed]
//!
//! Oracle: materialise each row as Option<Value>, sort with plain Rust, compare VALUES.
//! Second check: the index vector equals the one from a copy of the pre-change algorithm.
use std::cmp::Ordering;
use std::sync::Arc;

use arrow_array::cast::AsArray;
use arrow_array::types::*;
use arrow_array::*;
use arrow_buffer::{ArrowNativeType, NullBuffer, ScalarBuffer};
use arrow_ord::sort::{sort_limit, sort_to_indices};
use arrow_schema::{DataType, SortOptions};
use dict_sort_harness::rank_all;
use rand::{Rng, SeedableRng, rngs::StdRng};

#[derive(Clone, Debug)]
enum V {
    I(i64),
    F(f64),
    B(bool),
    S(Vec<u8>),
}

fn cmp(a: &V, b: &V) -> Ordering {
    match (a, b) {
        (V::I(a), V::I(b)) => a.cmp(b),
        (V::F(a), V::F(b)) => a.total_cmp(b),
        (V::B(a), V::B(b)) => a.cmp(b),
        (V::S(a), V::S(b)) => a.cmp(b),
        _ => unreachable!(),
    }
}

fn random_value(kind: usize, r: &mut StdRng) -> V {
    match kind {
        0 => V::I(r.random_range(-4..4)),
        1 => V::I(r.random()),
        2 => V::F(*[f64::NAN, -f64::NAN, 0.0, -0.0, 1.5, -1.5, f64::INFINITY, f64::NEG_INFINITY]
            .get(r.random_range(0..8))
            .unwrap()),
        3 => V::B(r.random()),
        // short, few distinct bytes: many repeats and prefixes of each other
        4 | 6 | 8 => V::S((0..r.random_range(0..6)).map(|_| r.random_range(b'a'..b'd')).collect()),
        // long, with a shared prefix
        _ => {
            let mut s = b"shared-prefix-16".to_vec();
            s.truncate(r.random_range(0..17));
            s.extend((0..r.random_range(0..12)).map(|_| r.random_range(b'a'..b'c')));
            V::S(s)
        }
    }
}

fn build(kind: usize, v: &[Option<V>]) -> ArrayRef {
    let bytes = || v.iter().map(|x| x.as_ref().map(|x| match x { V::S(s) => s.as_slice(), _ => unreachable!() }));
    let strs = || bytes().map(|x| x.map(|x| std::str::from_utf8(x).unwrap()));
    match kind {
        0 | 1 => Arc::new(Int64Array::from_iter(v.iter().map(|x| x.as_ref().map(|x| match x { V::I(i) => *i, _ => unreachable!() })))),
        2 => Arc::new(Float64Array::from_iter(v.iter().map(|x| x.as_ref().map(|x| match x { V::F(i) => *i, _ => unreachable!() })))),
        3 => Arc::new(BooleanArray::from_iter(v.iter().map(|x| x.as_ref().map(|x| match x { V::B(i) => *i, _ => unreachable!() })))),
        4 | 5 => Arc::new(StringArray::from_iter(strs())),
        6 | 7 => Arc::new(StringViewArray::from_iter(strs())),
        8 | 9 => Arc::new(LargeBinaryArray::from_iter(bytes())),
        _ => unreachable!(),
    }
}

fn read(a: &dyn Array, i: usize) -> Option<V> {
    if a.is_null(i) {
        return None;
    }
    Some(match a.data_type() {
        DataType::Int64 => V::I(a.as_primitive::<Int64Type>().value(i)),
        DataType::Float64 => V::F(a.as_primitive::<Float64Type>().value(i)),
        DataType::Boolean => V::B(a.as_boolean().value(i)),
        DataType::Utf8 => V::S(a.as_string::<i32>().value(i).into()),
        DataType::Utf8View => V::S(a.as_string_view().value(i).into()),
        DataType::LargeBinary => V::S(a.as_binary::<i64>().value(i).into()),
        t => unreachable!("{t}"),
    })
}

#[derive(Default, Debug)]
struct Stats {
    cases: usize,
    calls: usize,
    compacted: usize,
    null_keys: usize,
    null_values_referenced: usize,
    unused_values: usize,
    repeated_values: usize,
    out_of_range_null_keys: usize,
    empty_rows: usize,
    all_null_keys: usize,
}

fn case<K: ArrowDictionaryKeyType>(r: &mut StdRng, st: &mut Stats)
where
    K::Native: KeyMax,
{
    let kind = r.random_range(0..10);
    let max_key = K::Native::MAX_USIZE.min(400);
    let n_values = r.random_range(0..=max_key);
    let value_nulls = *[0.0, 0.1, 0.5].get(r.random_range(0..3)).unwrap();
    let values: Vec<Option<V>> =
        (0..n_values).map(|_| (!r.random_bool(value_nulls)).then(|| random_value(kind, r))).collect();
    let array = build(kind, &values);

    let parent = r.random_range(0..200);
    let key_nulls = if n_values == 0 { 1.0 } else { *[0.0, 0.2, 0.9, 1.0].get(r.random_range(0..4)).unwrap() };
    let mut raw = vec![];
    let mut valid = vec![];
    for _ in 0..parent {
        let ok = !r.random_bool(key_nulls);
        // A null slot may hold anything, including a key past the end of the values.
        let k = if ok { r.random_range(0..n_values) } else { r.random_range(0..=K::Native::MAX_USIZE.min(1000)) };
        st.out_of_range_null_keys += usize::from(!ok && k >= n_values);
        raw.push(K::Native::usize_as(k));
        valid.push(ok);
    }
    let nulls = r.random_bool(0.9).then(|| NullBuffer::from(valid.clone()));
    let nulls = if valid.iter().all(|v| *v) { nulls } else { Some(NullBuffer::from(valid.clone())) };
    let keys = PrimitiveArray::<K>::new(ScalarBuffer::from(raw.clone()), nulls);
    let dict = DictionaryArray::<K>::new(keys, array);
    let offset = r.random_range(0..=parent);
    let len = if r.random_bool(0.5) { r.random_range(0..=(parent - offset).min(20)) } else { r.random_range(0..=parent - offset) };
    let slice = dict.slice(offset, len);

    let rows: Vec<Option<V>> = (offset..offset + len)
        .map(|i| if valid[i] { values[raw[i].as_usize()].clone() } else { None })
        .collect();
    let mut used = vec![false; n_values];
    (offset..offset + len).filter(|i| valid[*i]).for_each(|i| used[raw[i].as_usize()] = true);
    let mut sorted: Vec<&V> = values.iter().flatten().collect();
    sorted.sort_by(|a, b| cmp(a, b));

    st.cases += 1;
    st.empty_rows += usize::from(len == 0);
    st.compacted += usize::from(len > 0 && n_values >= 4 * len);
    st.null_keys += usize::from(valid[offset..offset + len].iter().any(|v| !v));
    st.all_null_keys += usize::from(len > 0 && valid[offset..offset + len].iter().all(|v| !v));
    st.null_values_referenced += usize::from((0..n_values).any(|i| used[i] && values[i].is_none()));
    st.unused_values += usize::from(used.iter().any(|u| !u));
    st.repeated_values += usize::from(sorted.windows(2).any(|w| cmp(w[0], w[1]).is_eq()));

    for descending in [false, true] {
        for nulls_first in [false, true] {
            let o = SortOptions { descending, nulls_first };
            let mut want = rows.clone();
            want.sort_by(|a, b| match (a, b) {
                (None, None) => Ordering::Equal,
                (None, _) => if nulls_first { Ordering::Less } else { Ordering::Greater },
                (_, None) => if nulls_first { Ordering::Greater } else { Ordering::Less },
                (Some(a), Some(b)) => if descending { cmp(b, a) } else { cmp(a, b) },
            });
            for limit in [None, Some(r.random_range(0..=len + 2))] {
                st.calls += 1;
                let ctx = format!("case {} kind {kind} {o:?} limit {limit:?} len {len} values {n_values}", st.cases);
                let got = sort_to_indices(&slice, Some(o), limit).unwrap();
                let expect_len = limit.unwrap_or(len).min(len);
                assert_eq!(got.len(), expect_len, "{ctx}");
                assert_eq!(got.null_count(), 0, "{ctx}");
                let mut seen = vec![false; len];
                for (pos, &i) in got.values().iter().enumerate() {
                    let i = i as usize;
                    assert!(!std::mem::replace(&mut seen[i], true), "index repeated: {ctx}");
                    let same = match (&rows[i], &want[pos]) {
                        (None, None) => true,
                        (Some(a), Some(b)) => cmp(a, b).is_eq(),
                        _ => false,
                    };
                    assert!(same, "wrong value at {pos}: {:?} != {:?}: {ctx}", rows[i], want[pos]);
                }
                if len > 0 && limit != Some(0) {
                    assert_eq!(got, rank_all(&slice, o, limit), "indices differ from before: {ctx}");
                }
                let out = sort_limit(&slice, Some(o), limit).unwrap();
                let out = out.as_dictionary::<K>();
                for pos in 0..expect_len {
                    let v = if out.is_null(pos) { None } else { read(out.values(), out.keys().value(pos).as_usize()) };
                    assert!(match (&v, &want[pos]) {
                        (None, None) => true,
                        (Some(a), Some(b)) => cmp(a, b).is_eq(),
                        _ => false,
                    }, "sort_limit wrong at {pos}: {ctx}");
                }
            }
        }
    }
}

trait KeyMax { const MAX_USIZE: usize; }
macro_rules! key_max { ($($t:ty),*) => { $(impl KeyMax for $t { const MAX_USIZE: usize = { let m = <$t>::MAX as u128; if m > usize::MAX as u128 { usize::MAX } else { m as usize } }; })* } }
key_max!(i8, i16, i32, i64, u8, u16, u32, u64);

fn main() {
    let mut a = std::env::args().skip(1).map(|x| x.parse::<u64>().unwrap());
    let (n, seed) = (a.next().unwrap_or(40_000), a.next().unwrap_or(1));
    let mut r = StdRng::seed_from_u64(seed);
    let mut st = Stats::default();
    for i in 0..n {
        match i % 5 {
            0 => case::<Int8Type>(&mut r, &mut st),
            1 => case::<UInt8Type>(&mut r, &mut st),
            2 => case::<UInt16Type>(&mut r, &mut st),
            3 => case::<Int32Type>(&mut r, &mut st),
            _ => case::<Int64Type>(&mut r, &mut st),
        }
    }
    println!("OK {st:#?}");
}
