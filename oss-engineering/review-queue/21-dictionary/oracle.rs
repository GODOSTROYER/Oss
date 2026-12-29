//! Deterministic reference checks for scalar dictionary kernels.
//! Expected rows use only the input vectors and Rust string operations.
use arrow_array::{
    Array, ArrayRef, BooleanArray, Datum, DictionaryArray, Int16Array, Int32Array,
    LargeStringArray, RunArray, Scalar, StringArray, StringViewArray, UInt64Array,
    types::Int32Type,
};
use arrow_ord::cmp;
use arrow_schema::ArrowError;
use arrow_string::like;
use std::sync::Arc;

type Kernel = fn(&dyn Datum, &dyn Datum) -> Result<BooleanArray, ArrowError>;
type Pattern = (Kernel, &'static str, fn(&str) -> bool);

fn strings(kind: usize, values: &[Option<&str>]) -> ArrayRef {
    match kind {
        0 => Arc::new(StringArray::from(values.to_vec())),
        1 => Arc::new(LargeStringArray::from(values.to_vec())),
        _ => Arc::new(StringViewArray::from(values.to_vec())),
    }
}

fn scalar(kind: usize, value: Option<&str>, encoded: bool) -> Scalar<ArrayRef> {
    let values = strings(kind, &[Some("skipped"), value]);
    if encoded {
        let dict = DictionaryArray::new(Int16Array::from(vec![0, 1, 0]), values);
        Scalar::new(Arc::new(dict.slice(1, 1)))
    } else {
        Scalar::new(values.slice(1, 1))
    }
}

#[derive(Default)]
struct Counts {
    arrays: usize,
    calls: usize,
    rows: usize,
}

impl Counts {
    fn check(&mut self, col: &dyn Datum, kind: usize, rows: &[Option<&str>], label: &str) {
        self.arrays += 1;
        let mut verify = |name: &str, got: BooleanArray, expected: Vec<Option<bool>>| {
            assert_eq!(got.iter().collect::<Vec<_>>(), expected, "{label} {name}");
            self.calls += 1;
            self.rows += expected.len();
        };
        let comparisons: [Kernel; 8] = [
            cmp::eq,
            cmp::neq,
            cmp::lt,
            cmp::lt_eq,
            cmp::gt,
            cmp::gt_eq,
            cmp::distinct,
            cmp::not_distinct,
        ];
        for needle in [Some("Arrow"), None] {
            for encoded in [false, true] {
                let s = scalar(kind, needle, encoded);
                for (idx, op) in comparisons.iter().enumerate() {
                    for left in [false, true] {
                        let expected = rows
                            .iter()
                            .map(|&v| {
                                let (a, b) = if left { (needle, v) } else { (v, needle) };
                                match idx {
                                    6 => Some(a != b),
                                    7 => Some(a == b),
                                    _ => Some(
                                        [a? == b?, a? != b?, a? < b?, a? <= b?, a? > b?, a? >= b?]
                                            [idx],
                                    ),
                                }
                            })
                            .collect();
                        let got = if left { op(&s, col) } else { op(col, &s) };
                        verify(
                            &format!(
                                "cmp={idx} scalar_left={left} encoded={encoded} needle={needle:?}"
                            ),
                            got.unwrap(),
                            expected,
                        );
                    }
                }
            }
        }
        let cases: &[Pattern] = &[
            (like::like, "%99%1%", |s| {
                s.split_once("99")
                    .is_some_and(|(_, rest)| rest.contains('1'))
            }),
            (like::like, "_", |s| s.chars().count() == 1),
            (like::nlike, r"A\_%", |s| !s.starts_with("A_")),
            (like::ilike, "k%", |s| {
                matches!(s.chars().next(), Some('K' | 'k' | 'K'))
            }),
            (like::nilike, "ä%", |s| {
                !matches!(s.chars().next(), Some('Ä' | 'ä'))
            }),
            (like::contains, "99", |s| s.contains("99")),
            (like::starts_with, "A", |s| s.starts_with('A')),
            (like::ends_with, "1", |s| s.ends_with('1')),
            (like::eq_ignore_ascii_case, "ARROW", |s| {
                s.eq_ignore_ascii_case("ARROW")
            }),
        ];
        for &(op, pattern, test) in cases {
            for encoded in [false, true] {
                let s = scalar(kind, Some(pattern), encoded);
                verify(
                    &format!("{pattern:?} encoded={encoded}"),
                    op(col, &s).unwrap(),
                    rows.iter().map(|v| v.map(test)).collect(),
                );
            }
        }
        let null = scalar(kind, None, true);
        verify(
            "null LIKE pattern",
            like::like(col, &null).unwrap(),
            vec![None; rows.len()],
        );
    }
}

fn check_long_prefix() {
    const ROWS: usize = 1024;
    let d = ROWS * usize::BITS as usize;
    let lower = format!("{}991", "x".repeat(16_384));
    let upper = format!("{}992", "x".repeat(16_384));
    let mut values = vec![""; d];
    values[d - 2] = &lower;
    values[d - 1] = &upper;
    let keys = Int32Array::from_iter_values((0..ROWS).map(|i| (d - 2 + i % 2) as i32));
    let dict = DictionaryArray::new(keys, Arc::new(StringArray::from(values)));
    let low = StringArray::new_scalar(&lower);
    let high = StringArray::new_scalar(&upper);
    for (result, true_on_odd) in [
        (cmp::eq(&dict, &high), true),
        (cmp::eq(&high, &dict), true),
        (cmp::lt(&dict, &high), false),
        (cmp::lt(&low, &dict), true),
    ] {
        let expected = (0..ROWS).map(|i| Some((i % 2 == 1) == true_on_odd));
        assert!(result.unwrap().iter().eq(expected));
    }
}

fn main() {
    let long_true = format!("{}991", "A".repeat(254));
    let long_false = format!("{}992", "A".repeat(254));
    let boundary = format!("{}991", "A".repeat(253));
    let words = [
        "", "A_1", "Arrow", "arrow", "\n", "Kelvin", "K", "Äpfel", "é", "99\n1", "😀", "k9", "991",
    ];
    let mut seed = 0xf0e1_d2c3_4789_ab65_u64;
    let mut next = |n: usize| {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        (seed % n as u64) as usize
    };
    let mut counts = Counts::default();
    let gate = 64 * usize::BITS as usize;
    for (d, n, mode) in [
        (0, 65, "null_keys"),
        (8, 65, "dense"),
        (1023, 15, "mix"),
        (1024, 15, "mix"),
        (1024, 128, "mix"),
        (1024, 129, "mix"),
        (gate - 1, 64, "mix"),
        (gate, 64, "mix"),
        (8192, 0, "mix"),
        (8192, 63, "mix"),
        (8192, 65, "mix"),
        (8192, 65, "repeat"),
        (8192, 65, "null_keys"),
        (8192, 65, "null_values"),
    ] {
        let mut values = vec![Some("prefix")];
        values.extend((0..d).map(|i| match i {
            _ if mode == "null_values" => None,
            0 if mode != "dense" => None,
            1 => Some("Arrow"),
            2 => Some(boundary.as_str()),
            3 => Some(long_true.as_str()),
            4 => Some(long_false.as_str()),
            _ => Some(words[next(words.len())]),
        }));
        values.push(Some("suffix"));
        let keys: Vec<Option<usize>> = (0..n + 9)
            .map(|j| match mode {
                "null_keys" => None,
                "repeat" => Some(3 + j % 2),
                "mix" if j == 5 || (j > 11 && next(8) == 0) => None,
                "mix" if (6..=11).contains(&j) => Some(if j == 11 { d - 1 } else { j - 6 }),
                _ => Some(next(d)),
            })
            .collect();
        let rows: Vec<_> = keys[5..5 + n]
            .iter()
            .map(|k| k.and_then(|i| values[i + 1]))
            .collect();
        let mask: Vec<_> = keys.iter().map(Option::is_some).collect();
        let signed = Int16Array::new(
            keys.iter()
                .map(|k| k.map_or(-1, |i| i as i16))
                .collect::<Vec<_>>()
                .into(),
            mask.contains(&false).then(|| mask.clone().into()),
        );
        let unsigned = UInt64Array::new(
            keys.iter()
                .map(|k| k.map_or(u64::MAX, |i| i as u64))
                .collect::<Vec<_>>()
                .into(),
            mask.contains(&false).then(|| mask.clone().into()),
        );
        for kind in 0..3 {
            let v = strings(kind, &values).slice(1, d);
            let dicts: [ArrayRef; 2] = [
                Arc::new(DictionaryArray::new(signed.clone(), v.clone())),
                Arc::new(DictionaryArray::new(unsigned.clone(), v)),
            ];
            for dict in dicts {
                let col = dict.slice(2, n + 6).slice(3, n);
                let label = format!("{:?} {mode} d={d} n={n}", col.data_type());
                counts.check(&col, kind, &rows, &label);
                if d == 8192 && mode == "mix" && n == 65 {
                    let ends = Int32Array::from_iter_values((1..=n as i32).map(|i| i * 3));
                    let run = RunArray::<Int32Type>::try_new(&ends, col.as_ref())
                        .unwrap()
                        .slice(2, n * 3 - 3)
                        .slice(2, n * 3 - 6);
                    let expanded: Vec<_> = (4..n * 3 - 2).map(|i| rows[i / 3]).collect();
                    counts.check(&run, kind, &expanded, &format!("REE {label}"));
                }
            }
        }
    }
    println!(
        "ok arrays={} calls={} row_assertions={}",
        counts.arrays, counts.calls, counts.rows
    );
    check_long_prefix();
    println!("4 additional comparisons sharing a 16 KiB prefix, 4096 row checks");
}
