//! Copy to arrow/examples/check_cast_buffers.rs and run
//! `cargo run --locked -p arrow --features ipc --example check_cast_buffers`.
use arrow_array::{
    Array, ArrayRef, FixedSizeBinaryArray, LargeStringArray, RecordBatch, cast::AsArray,
};
use arrow_buffer::{Buffer, NullBuffer, OffsetBuffer};
use arrow_cast::cast;
use arrow_ipc::{reader::StreamReader, writer::StreamWriter};
use arrow_schema::DataType;
use std::sync::Arc;

#[derive(Debug, Clone, Copy, PartialEq)]
enum Source {
    Fixed,
    TextSlice,
    TextBlock,
}

fn check_values(out: &dyn Array, expected: &[Option<Vec<u8>>], shared: bool) {
    out.to_data().validate_full().unwrap();
    let rows = expected.iter().map(Option::as_deref);
    let bytes: Vec<_> = expected.iter().flatten().flatten().copied().collect();
    match out.data_type() {
        DataType::Binary => {
            let a = out.as_binary::<i32>();
            assert!(a.iter().eq(rows));
            assert_eq!(a.value_data(), bytes);
        }
        DataType::LargeBinary => {
            let a = out.as_binary::<i64>();
            assert!(a.iter().eq(rows));
            assert_eq!(a.value_data(), bytes);
        }
        DataType::BinaryView => {
            let a = out.as_binary_view();
            assert!(a.iter().eq(rows));
            // A shared values block retains even the inline rows. The builder
            // only writes out-of-line rows to its data buffers.
            let expected_payload: Vec<_> = expected
                .iter()
                .flatten()
                .filter(|value| shared || value.len() > 12)
                .flatten()
                .copied()
                .collect();
            if expected_payload.is_empty() {
                assert!(a.data_buffers().is_empty());
            } else {
                let payload: Vec<_> = a
                    .data_buffers()
                    .iter()
                    .flat_map(|b| b.as_slice())
                    .copied()
                    .collect();
                assert_eq!(payload, expected_payload);
            }
        }
        _ => unreachable!(),
    }
}

fn roundtrip(out: ArrayRef, expected: &[Option<Vec<u8>>], shared: bool) -> Vec<u8> {
    let batch = RecordBatch::try_from_iter([("result", out)]).unwrap();
    let mut wire = Vec::new();
    {
        let mut writer = StreamWriter::try_new(&mut wire, &batch.schema()).unwrap();
        writer.write(&batch).unwrap();
        writer.finish().unwrap();
    }
    for marker in [b'P', b'Q', b'N', b'U', b'V', b'S'] {
        assert!(
            !wire.windows(8).any(|x| x == [marker; 8]),
            "hidden byte {marker} in IPC"
        );
    }
    let mut reader = StreamReader::try_new(wire.as_slice(), None).unwrap();
    let decoded = reader.next().unwrap().unwrap();
    assert!(reader.next().is_none());
    assert_eq!(decoded.schema(), batch.schema());
    check_values(decoded.column(0).as_ref(), expected, shared);
    wire
}

fn case(
    src: Source,
    to: DataType,
    width: usize,
    spare: isize,
    valid: &[bool],
    marker_shift: u8,
) -> (bool, Vec<u8>) {
    let len = valid.len();
    let visible = len * width;
    let capacity = if visible == 0 {
        128
    } else {
        (visible * 2).checked_add_signed(spare).unwrap()
    };
    let mut raw = Vec::with_capacity(capacity);
    raw.extend(std::iter::repeat_n(b'P' + marker_shift, width));
    let mut expected = Vec::new();
    for (i, &ok) in valid.iter().enumerate() {
        let value = vec![
            if ok {
                b'a' + i as u8
            } else {
                b'N' + marker_shift
            };
            width
        ];
        raw.extend_from_slice(&value);
        expected.push(ok.then_some(value));
    }
    raw.extend(std::iter::repeat_n(b'Q' + marker_shift, width));
    let storage = Buffer::from_vec(raw);
    assert_eq!(storage.capacity(), capacity);
    let mut flags = vec![true];
    flags.extend_from_slice(valid);
    flags.push(true);
    let nulls = Some(NullBuffer::from(flags));
    let input: ArrayRef = match src {
        Source::Fixed => Arc::new(
            FixedSizeBinaryArray::try_new_with_len(width as i32, storage.clone(), nulls, len + 2)
                .unwrap()
                .slice(1, len),
        ),
        Source::TextSlice => Arc::new(
            LargeStringArray::new(
                OffsetBuffer::from_repeated_length(width, len + 2),
                storage.clone(),
                nulls,
            )
            .slice(1, len),
        ),
        Source::TextBlock => Arc::new(LargeStringArray::new(
            OffsetBuffer::from_repeated_length(width, len),
            storage.slice_with_length(width, visible),
            Some(NullBuffer::from(valid.to_vec())),
        )),
    };
    let share = visible > 0
        && spare <= 0
        && !valid.contains(&false)
        && src != Source::TextSlice
        && (to != DataType::BinaryView || width > 12);
    let refs = storage.strong_count();
    let out = cast(input.as_ref(), &to).unwrap();
    assert_eq!(out.data_type(), &to);
    assert_eq!(
        storage.strong_count(),
        refs + usize::from(share),
        "{src:?} {to:?} width={width} spare={spare} valid={valid:?}"
    );
    let same = out
        .to_data()
        .buffers()
        .iter()
        .any(|b| !b.is_empty() && b.data_ptr() == storage.data_ptr());
    assert_eq!(same, share);
    drop((input, storage));
    check_values(out.as_ref(), &expected, share);
    (share, roundtrip(out, &expected, share))
}

fn mixed_width(first: &str, last: &str, share: bool) {
    // The second value has six characters but occupies 12 bytes.
    let rows = [first, "éééééé", last];
    let expected: Vec<_> = rows.iter().map(|s| Some(s.as_bytes().to_vec())).collect();
    let storage = Buffer::from_vec(rows.concat().into_bytes().into_boxed_slice().into_vec());
    assert!(storage.capacity() <= 2 * storage.len());
    let offsets = OffsetBuffer::from_lengths(rows.map(str::len));
    let input = LargeStringArray::new(offsets, storage.clone(), None);
    let refs = storage.strong_count();
    let out = cast(&input, &DataType::BinaryView).unwrap();
    assert_eq!(out.data_type(), &DataType::BinaryView);
    assert_eq!(storage.strong_count(), refs + usize::from(share));
    let blocks = out.as_binary_view().data_buffers();
    assert_eq!(blocks.len(), 1);
    assert_eq!(blocks[0].data_ptr() == storage.data_ptr(), share);
    drop((input, storage));
    check_values(out.as_ref(), &expected, share);
    drop(roundtrip(out, &expected, share));
}

fn main() {
    let (mut casts, mut shares, mut pairs) = (0, 0, 0);
    for (src, to) in [
        (Source::Fixed, DataType::Binary),
        (Source::Fixed, DataType::LargeBinary),
        (Source::Fixed, DataType::BinaryView),
        (Source::TextSlice, DataType::BinaryView),
        (Source::TextBlock, DataType::BinaryView),
    ] {
        for width in [0, 12, 13, 32] {
            for (spare, flags) in [
                (-1, &[true; 3][..]),
                (0, &[true; 3]),
                (1, &[true; 3]),
                (0, &[true, false, true]),
                (0, &[false; 3]),
                (0, &[]),
            ] {
                if width == 0 && spare != 0 {
                    continue;
                }
                let (shared, wire) = case(src, to.clone(), width, spare, flags, 0);
                shares += usize::from(shared);
                casts += 1;
                if width > 0 {
                    // Change every excluded byte and require byte-for-byte identical IPC output.
                    let (shared, changed) = case(src, to.clone(), width, spare, flags, 5);
                    assert_eq!(wire, changed);
                    shares += usize::from(shared);
                    casts += 1;
                    pairs += 1;
                }
            }
        }
    }
    println!("{pairs} byte-identical IPC pairs after changing out-of-slice and null payloads");
    println!(
        "{casts} casts and IPC stream round trips, {shares} shared, {} unshared",
        casts - shares
    );

    // Equal to and one byte above 12 bytes per row on average.
    mixed_width("xxxxxxxxxxx", "abcdefghijklm", false);
    mixed_width("xxxxxxxxxxxx", "abcdefghijklm", false);
    // Inline payload stays in the views, including at the old 2:1 sharing boundary.
    mixed_width("xxxxxxxxxxxx", "abcdefghijklmnopqrstuvw", false);
    mixed_width("xxxxxxxxxxxx", "abcdefghijklmnopqrstuvwx", false);
    println!("4 additional mixed-width LargeUtf8 IPC round trips, 0 shared, 4 unshared");
}
