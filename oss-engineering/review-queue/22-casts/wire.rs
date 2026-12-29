// SPDX-License-Identifier: Apache-2.0
//! Copy into arrow/examples/check_cast_wire.rs in both worktrees.
//! From each workspace root, capture stdout of
//! `cargo run --locked -p arrow --features ipc --example check_cast_wire`.
//! Compare the two CSV files with compare-wire.py.

use arrow_array::{Array, LargeStringArray, RecordBatch, cast::AsArray};
use arrow_buffer::{Buffer, OffsetBuffer};
use arrow_cast::cast;
use arrow_ipc::{reader::StreamReader, writer::StreamWriter};
use arrow_schema::DataType;

fn marker(row: usize) -> u8 {
    b'a' + (row % 23) as u8
}

fn check(array: &dyn Array, widths: &[usize]) {
    array.to_data().validate_full().unwrap();
    assert_eq!(array.data_type(), &DataType::BinaryView);
    assert_eq!(array.len(), widths.len());
    assert_eq!(array.null_count(), 0);
    for (i, value) in array.as_binary_view().iter().enumerate() {
        let bytes = value.unwrap();
        assert_eq!(bytes.len(), widths[i], "row {i}");
        assert!(bytes.iter().all(|&byte| byte == marker(i)), "row {i}");
    }
}

fn case(name: &str, widths: &[usize], spare: usize) {
    let span: usize = widths.iter().sum();
    let external: usize = widths.iter().copied().filter(|&n| n > 12).sum();
    let capacity = span + spare;
    let mut bytes = Vec::with_capacity(capacity);
    for (i, &width) in widths.iter().enumerate() {
        bytes.extend(std::iter::repeat_n(marker(i), width));
    }
    let input = LargeStringArray::new(
        OffsetBuffer::from_lengths(widths.iter().copied()),
        Buffer::from_vec(bytes),
        None,
    );
    assert_eq!(input.values().capacity(), capacity, "{name}");
    let out = cast(&input, &DataType::BinaryView).unwrap();
    let buffers = out.as_binary_view().data_buffers();
    let shared = buffers
        .iter()
        .any(|b| b.data_ptr() == input.values().data_ptr());
    let blocks = buffers.len();
    let allocated: usize = buffers.iter().map(Buffer::capacity).sum();
    let payload: usize = buffers.iter().map(Buffer::len).sum();
    drop(input);
    check(out.as_ref(), widths);

    let batch = RecordBatch::try_from_iter([("items", out)]).unwrap();
    let mut wire = Vec::new();
    {
        let mut writer = StreamWriter::try_new(&mut wire, &batch.schema()).unwrap();
        writer.write(&batch).unwrap();
        writer.finish().unwrap();
    }
    let mut reader = StreamReader::try_new(wire.as_slice(), None).unwrap();
    let decoded = reader.next().unwrap().unwrap();
    assert_eq!(decoded.schema(), batch.schema());
    assert!(reader.next().is_none());
    check(decoded.column(0).as_ref(), widths);

    println!(
        "{name},{},{span},{capacity},{external},{},{blocks},{allocated},{payload},{}",
        widths.len(),
        u8::from(shared),
        wire.len()
    );
}

fn main() {
    const N: usize = 32_768;
    println!(
        "case,rows,input_bytes,input_capacity,external_bytes,shared,blocks,block_capacity,payload_bytes,ipc_bytes"
    );
    // At 48 bytes the earlier policy shared the 24 out-of-line bytes.
    case("tiny", &[12, 12, 24], 0);
    case("tiny-spare", &[12, 12, 24], 1);
    case("empty-and-wide", &[0, 13, 0], 0);
    case("empty-at-cap", &[0, 13, 0], 13);
    case("empty-over-cap", &[0, 13, 0], 14);
    case("all-wide", &vec![128; N], 0);
    case("all-thirteen", &vec![13; N], 0);
    for (index, name) in [
        (0, "short-first"),
        (N / 2, "short-middle"),
        (N - 1, "short-last"),
    ] {
        let mut widths = vec![128; N];
        widths[index] = 1;
        case(name, &widths, 0);
    }
    let mut half = vec![12; N];
    half[N - 1] = 12 * (N - 1);
    case("half-inline", &half, 0);
    let mut alternating = vec![12; N];
    for width in alternating.iter_mut().step_by(2) {
        *width = 128;
    }
    case("alternating", &alternating, 0);
    let mut mostly = vec![12; N];
    mostly[0] = 13;
    case("mostly-inline", &mostly, 0);
}
