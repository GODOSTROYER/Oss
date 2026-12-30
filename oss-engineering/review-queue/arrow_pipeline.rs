//! Copy to parquet/examples/arrow_pipeline.rs in a disposable Arrow checkout.
//! Route the same dictionary page through the eight public API checks.
use arrow::array::{
    Array, ArrayRef, BinaryArray, BinaryViewArray, DictionaryArray, FixedSizeBinaryArray,
    GenericListArray, GenericListViewArray, Int32Array, LargeBinaryArray, LargeListArray,
    LargeStringArray, ListArray, MutableArrayData, OffsetSizeTrait, RecordBatch, RunArray,
    StringArray, UnionArray, make_array,
};
use arrow::compute::{
    cast, concat,
    kernels::{cmp, comparison::like},
    sort_to_indices,
};
use arrow::datatypes::{DataType, Field, Int32Type, UnionFields};
use arrow::row::{RowConverter, SortField};
use arrow_cast::base64::b64_decode;
use base64::{Engine, engine::general_purpose::STANDARD};
use bytes::Bytes;
use parquet::arrow::{ArrowWriter, arrow_reader::ParquetRecordBatchReaderBuilder};
use parquet::file::properties::WriterProperties;
use std::sync::Arc;

const N: usize = 4096;
const GROUP: usize = 8;

fn key(i: usize) -> Option<usize> {
    (i % 11 != 5).then_some((i / 3 + i % 5) % 4)
}

fn dictionary_page(labels: &[String], page: usize) -> Bytes {
    let encoded: Vec<_> = labels.iter().map(|s| STANDARD.encode(s)).collect();
    let data = BinaryArray::from_iter((0..N).map(|i| key(i).map(|k| encoded[k].as_bytes())));
    let input = RecordBatch::try_from_iter([("label", Arc::new(data) as ArrayRef)]).unwrap();
    let props = WriterProperties::builder()
        .set_dictionary_enabled(true)
        .set_data_page_row_count_limit(page)
        .set_write_batch_size(page)
        .set_offset_index_disabled(true)
        .build();
    let mut out = Vec::new();
    let mut writer = ArrowWriter::try_new(&mut out, input.schema(), Some(props)).unwrap();
    writer.write(&input).unwrap();
    writer.close().unwrap();
    out.into()
}

fn read_labels(file: &Bytes, start: usize, len: usize) -> LargeStringArray {
    let builder = ParquetRecordBatchReaderBuilder::try_new(file.clone()).unwrap();
    let col = builder.metadata().row_group(0).column(0);
    assert!(col.dictionary_page_offset().is_some());
    assert!(col.offset_index_offset().is_none());
    let mut reader = builder
        .with_batch_size(N)
        .with_offset(start)
        .with_limit(len)
        .build()
        .unwrap();
    let batch = reader.next().unwrap().unwrap();
    assert_eq!(batch.num_rows(), len);
    assert!(reader.next().is_none());
    let encoded = batch
        .column(0)
        .as_any()
        .downcast_ref::<BinaryArray>()
        .unwrap();
    let decoded = b64_decode(&STANDARD, encoded).unwrap();
    let wide = cast(encoded, &DataType::LargeBinary).unwrap();
    let wide = wide.as_any().downcast_ref::<LargeBinaryArray>().unwrap();
    let wide = b64_decode(&STANDARD, wide).unwrap();
    assert!(decoded.iter().eq(wide.iter()));
    let strings = cast(&decoded, &DataType::LargeUtf8).unwrap();
    strings
        .as_any()
        .downcast_ref::<LargeStringArray>()
        .unwrap()
        .clone()
}

fn check_lists<O: OffsetSizeTrait>(
    lists: &GenericListArray<O>,
    start: usize,
    len: usize,
    expected: &[u32],
) {
    let views = GenericListViewArray::new(
        Arc::new(Field::new_list_field(DataType::Int32, true)),
        lists.offsets().inner().slice(0, lists.len()),
        vec![O::usize_as(2); lists.len()].into(),
        lists.values().clone(),
        None,
    );
    let split = len / 2;
    let combined = concat(&[
        &views.slice(start, split),
        &views.slice(start + split, len - split),
    ])
    .unwrap();
    let combined = combined
        .as_any()
        .downcast_ref::<GenericListViewArray<O>>()
        .unwrap();
    let order = sort_to_indices(&lists.slice(start, len), None, None).unwrap();
    assert_eq!(order.values().as_ref(), expected);
    let top = sort_to_indices(&lists.slice(start, len), None, Some(split)).unwrap();
    assert_eq!(top.values().as_ref(), &expected[..split]);
    for j in 0..len {
        assert_eq!(combined.value(j).as_ref(), lists.value(start + j).as_ref());
    }
}

fn main() {
    let labels = [
        "".into(),
        "λ".into(),
        "east-".to_owned() + &"x".repeat(308),
        "west-0123456789".into(),
    ];
    let mut pool = labels.to_vec();
    pool.extend((4..2048).map(|i| format!("extra-{i}")));
    let dict = DictionaryArray::<Int32Type>::try_new(
        Int32Array::from_iter((0..N).map(|i| key(i).map(|k| k as i32))),
        Arc::new(StringArray::from_iter_values(&pool)),
    )
    .unwrap();
    let groups = (N / GROUP) as i32;
    let runs = RunArray::<Int32Type>::try_new(
        &Int32Array::from_iter_values((1..=groups).map(|n| n * GROUP as i32)),
        &Int32Array::from_iter_values(0..groups),
    )
    .unwrap()
    .to_data();
    let mut windows = 0;
    let mut rows = 0;
    for page in [64, 511, 1024] {
        let file = dictionary_page(&labels, page);
        let text = read_labels(&file, 0, N);
        let bytes = cast(&text, &DataType::BinaryView).unwrap();
        let view = bytes.as_any().downcast_ref::<BinaryViewArray>().unwrap();
        let lengths = Int32Array::from_iter(view.iter().enumerate().map(|(i, value)| {
            assert_eq!(value, key(i).map(|k| labels[k].as_bytes()));
            value.map(|s| s.len() as i32)
        }));
        // Sort the length and the source row, so every expected order is unique.
        let tuples = || {
            lengths
                .iter()
                .enumerate()
                .map(|(i, n)| Some([Some(n.unwrap_or(-1)), Some(i as i32)]))
        };
        let lists = ListArray::from_iter_primitive::<Int32Type, _, _>(tuples());
        let large = LargeListArray::from_iter_primitive::<Int32Type, _, _>(tuples());
        let fixed =
            FixedSizeBinaryArray::try_from_iter((0..N as i32).map(i32::to_le_bytes)).unwrap();
        let ids = cast(&fixed, &DataType::Binary).unwrap();
        let full_ids = ids.as_any().downcast_ref::<BinaryArray>().unwrap();
        let fields = UnionFields::try_new(
            [2, 7],
            [
                Field::new("size", DataType::Int32, true),
                Field::new("text", DataType::LargeUtf8, true),
            ],
        )
        .unwrap();
        let union: ArrayRef = Arc::new(
            UnionArray::try_new(
                fields,
                (0..N).map(|i| if i % 2 == 0 { 2 } else { 7 }).collect(),
                Some((0..N as i32).collect()),
                vec![Arc::new(lengths), Arc::new(text.clone())],
            )
            .unwrap(),
        );
        let converter = RowConverter::new(vec![SortField::new(union.data_type().clone())]).unwrap();
        let all = converter
            .convert_columns(std::slice::from_ref(&union))
            .unwrap();
        for start in [0, 1, page - 5, 1020, 2027, N - 16] {
            for len in [2, 7, 16] {
                let part = read_labels(&file, start, len);
                assert_eq!(part, text.slice(start, len));
                let out = cast(&text.slice(start, len), &DataType::BinaryView).unwrap();
                assert_eq!(out.as_ref(), &view.slice(start, len) as &dyn Array);
                let keys = dict.slice(start, len);
                let east = cmp::eq(&keys, &StringArray::new_scalar(&labels[2])).unwrap();
                let west = like(&keys, &StringArray::new_scalar("%west%")).unwrap();
                let mut data = MutableArrayData::new(vec![&runs], false, len);
                data.try_extend(0, start, start + len).unwrap();
                let extracted = make_array(data.freeze());
                let ids = extracted
                    .as_any()
                    .downcast_ref::<RunArray<Int32Type>>()
                    .unwrap();
                let values = ids.values().as_any().downcast_ref::<Int32Array>().unwrap();
                let row_ids = cast(&fixed.slice(start, len), &DataType::Binary).unwrap();
                assert_eq!(row_ids.as_ref(), &full_ids.slice(start, len) as &dyn Array);
                let mut expected: Vec<_> = (0..len as u32).collect();
                expected.sort_by_key(|&j| {
                    let i = start + j as usize;
                    (key(i).map_or(-1, |k| labels[k].len() as i32), i)
                });
                check_lists(&lists, start, len, &expected);
                check_lists(&large, start, len, &expected);
                let local = converter
                    .convert_columns(&[union.slice(start, len)])
                    .unwrap();
                let decoded = converter.convert_rows(&local).unwrap();
                let restored = converter.convert_columns(&decoded).unwrap();
                for j in 0..len {
                    let i = start + j;
                    assert_eq!(east.is_null(j), key(i).is_none());
                    assert_eq!(west.is_null(j), key(i).is_none());
                    if let Some(k) = key(i) {
                        assert_eq!(east.value(j), k == 2);
                        assert_eq!(west.value(j), k == 3);
                    }
                    assert_eq!(values.value(ids.get_physical_index(j)), (i / GROUP) as i32);
                    assert_eq!(full_ids.value(i), &(i as i32).to_le_bytes());
                    assert_eq!(local.row(j).data(), all.row(i).data());
                    assert_eq!(restored.row(j).data(), all.row(i).data());
                }
                windows += 1;
                rows += len;
            }
        }
    }
    assert_eq!((windows, rows), (54, 450));
    println!("3 Parquet files, 12288 full rows, {windows} windows, {rows} selected rows matched.");
}
