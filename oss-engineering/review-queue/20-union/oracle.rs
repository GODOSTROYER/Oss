//! Dense union slice equivalence with a pre-sliced dictionary child.
//! The reference explicitly materializes dictionary values as Utf8.
use arrow_array::{
    Array, ArrayRef, DictionaryArray, Int32Array, StringArray, UnionArray, cast::AsArray,
    types::Int32Type,
};
use arrow_row::{RowConverter, SortField};
use arrow_schema::{DataType, Field, SortOptions, UnionFields};
use std::sync::Arc;

const TEXT: i8 = 127;
const INT: i8 = 0;
const EXTRA: i8 = 23;

fn union(index: &[(i8, usize)], text: ArrayRef, integers: ArrayRef, extra: ArrayRef) -> ArrayRef {
    let fields = UnionFields::try_new(
        [TEXT, INT, EXTRA],
        [
            Field::new("word", text.data_type().clone(), true),
            Field::new("number", DataType::Int32, true),
            Field::new("other", DataType::Utf8, true),
        ],
    )
    .unwrap();
    let ids = index.iter().map(|p| p.0).collect::<Vec<_>>();
    let offsets = index.iter().map(|p| p.1 as i32).collect::<Vec<_>>();
    Arc::new(
        UnionArray::try_new(
            fields,
            ids.into(),
            Some(offsets.into()),
            vec![text, integers, extra],
        )
        .unwrap(),
    )
}

#[derive(PartialEq, Debug)]
enum Value<'a> {
    Number(i32),
    Text(i8, &'a str),
}

// A logical null may decode into a different nullable field.
fn value(col: &ArrayRef, i: usize) -> Option<Value<'_>> {
    let u = col.as_union();
    let id = u.type_id(i);
    let child = u.child(id);
    let offset = u.value_offset(i);
    if child.is_null(offset) {
        return None;
    }
    Some(match id {
        INT => Value::Number(child.as_primitive::<Int32Type>().value(offset)),
        TEXT | EXTRA => Value::Text(id, child.as_string::<i32>().value(offset)),
        _ => unreachable!(),
    })
}

fn converter(first: &ArrayRef, a: SortOptions, b: SortOptions) -> RowConverter {
    RowConverter::new(vec![
        SortField::new_with_options(first.data_type().clone(), a),
        SortField::new_with_options(DataType::Utf8, b),
    ])
    .unwrap()
}

#[derive(Default)]
struct Counts {
    pairs: usize,
    slices: usize,
    whole_rows: usize,
    slice_rows: usize,
}

fn run(d: usize, k: usize, nullable: bool, counts: &mut Counts) {
    let values = (0..d)
        .map(|i| {
            if nullable && i == 0 {
                None
            } else {
                Some(format!("λ-{i:05}\0{}", "x".repeat(i % 35)))
            }
        })
        .collect::<Vec<_>>();
    let keys = (0..k)
        .map(|i| match i % 17 {
            0 if nullable => None,
            1 if nullable => Some(0),
            2 => Some((d - 1) as i32),
            _ => Some(((i * 101 + 37) % d) as i32),
        })
        .collect::<Vec<_>>();
    let flat = StringArray::from_iter(
        keys.iter()
            .map(|key| key.and_then(|j| values[j as usize].as_deref())),
    );
    let pad = [Some(1); 5];
    let padded_keys = Int32Array::from_iter(pad.into_iter().chain(keys).chain(pad));
    let dict = DictionaryArray::new(padded_keys.slice(5, k), Arc::new(StringArray::from(values)));
    let ints: ArrayRef = Arc::new(Int32Array::from_iter(
        (0..31).map(|i| (!nullable || i % 7 != 0).then_some(201 - i * 53)),
    ));
    let extra: ArrayRef =
        Arc::new(StringArray::from_iter((0..11).map(|i| {
            (!nullable || i % 3 != 0).then(|| format!("extra-{i}"))
        })));

    // Whole encoding takes the compact path. The final block is deliberately
    // out of order and touches either a narrow range or both endpoints.
    let mut index: Vec<_> = (0..k)
        .map(|i| (TEXT, i))
        .chain((0..31).map(|i| (INT, i)))
        .chain((0..11).map(|i| (EXTRA, i)))
        .collect();
    let p = index.len();
    index.extend([
        (TEXT, 86),
        (INT, 14),
        (TEXT, 85),
        (EXTRA, 9),
        (TEXT, 89),
        (INT, 13),
        (TEXT, 87),
        (TEXT, 89),
        (EXTRA, 8),
        (INT, 14),
        (TEXT, 88),
        (TEXT, 87),
        (TEXT, k - 1),
        (TEXT, 0),
        (INT, 30),
        (INT, 0),
        (EXTRA, 10),
        (EXTRA, 0),
    ]);
    let n = index.len();
    let encoded = union(&index, Arc::new(dict), ints.clone(), extra.clone());
    let plain = union(&index, Arc::new(flat), ints, extra);
    let tail: ArrayRef =
        Arc::new(StringArray::from_iter((0..n).map(|i| {
            (i % 11 != 1).then(|| format!("{i}\0{}", "尾".repeat(i % 19)))
        })));
    let ranges = [
        (0, 0),
        (k, 0),
        (n, 0),
        (0, 19),
        (85, 2),
        (85, 17),
        (k - 7, 18),
        (k, 31),
        (k + 31, 11),
        (p, 4),
        (p, 12),
        (p + 12, 6),
        (n - 1, 1),
        (1, n - 2),
    ];
    let options = [false, true]
        .map(|descending| {
            [false, true].map(|nulls_first| SortOptions {
                descending,
                nulls_first,
            })
        })
        .as_flattened()
        .to_vec();
    for &a in &options {
        for &b in &options {
            counts.pairs += 1;
            let actual = converter(&encoded, a, b);
            let reference = converter(&plain, a, b);
            let whole = actual
                .convert_columns(&[encoded.clone(), tail.clone()])
                .unwrap();
            let flat = reference
                .convert_columns(&[plain.clone(), tail.clone()])
                .unwrap();
            assert_eq!(whole.num_rows(), n);
            assert_eq!(flat.num_rows(), n);
            for j in 0..n {
                assert_eq!(
                    whole.row(j).data(),
                    flat.row(j).data(),
                    "whole {j} d={d} {a:?} {b:?}"
                );
            }
            counts.whole_rows += n;
            for (start, len) in ranges {
                let prefix = start.min(3);
                let window = |c: &ArrayRef| c.slice(prefix, n - prefix).slice(start - prefix, len);
                let rows = actual
                    .convert_columns(&[window(&encoded), window(&tail)])
                    .unwrap();
                assert_eq!(rows.num_rows(), len);
                let decoded = actual.convert_rows(&rows).unwrap();
                assert_eq!(decoded[0].data_type(), plain.data_type());
                assert_eq!(decoded[0].len(), len);
                assert_eq!(decoded[1].to_data(), tail.slice(start, len).to_data());
                for i in 0..len {
                    let j = start + i;
                    assert_eq!(
                        rows.row(i).data(),
                        whole.row(j).data(),
                        "slice {start}+{i} d={d} {a:?} {b:?}"
                    );
                    assert_eq!(value(&decoded[0], i), value(&plain, j), "decoded {j}");
                }
                counts.slices += 1;
                counts.slice_rows += len;
            }
        }
    }
}

fn main() {
    let mut counts = Counts::default();
    for nullable in [false, true] {
        run(31, 127, nullable, &mut counts);
        // A narrow slice crosses arrow-row's dictionary gather gate.
        run(32768, 8193, nullable, &mut counts);
    }
    println!(
        "ok sort_pairs={} slices={} whole_rows={} sliced_rows={}",
        counts.pairs, counts.slices, counts.whole_rows, counts.slice_rows
    );
}
