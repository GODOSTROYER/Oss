// replay.py appends each checkout's DataFrameSerdeWrap and its matched cursor.
use std::io::{Cursor, Read, Seek, SeekFrom};
use std::process::Command;
use std::sync::Arc;

use bytes::Bytes;
use polars_core::prelude::*;
use polars_core::series::IsSorted;
use polars_utils::pl_serialize::{deserialize_dsl, serialize_to_bytes};

const LIMIT: &str = "POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN";

// Keep the private field private, even in this standalone test.
macro_rules! access_wrapper {
    () => {
        pub(super) fn wrap(df: &DataFrame) -> DataFrameSerdeWrap {
            DataFrameSerdeWrap(Arc::new(df.clone()))
        }

        pub(super) fn read(mut input: &[u8]) -> Arc<DataFrame> {
            let decoded: DataFrameSerdeWrap = deserialize_dsl(&mut input).unwrap();
            assert!(input.is_empty());
            decoded.0
        }
    };
}

fn header(n: usize, array: bool) -> Vec<u8> {
    match (array, n) {
        (true, 0..=15) => vec![0x90 | n as u8],
        (false, 0..=255) => vec![0xc4, n as u8],
        (_, 0..=65535) => {
            let [a, b] = (n as u16).to_be_bytes();
            vec![if array { 0xdc } else { 0xc5 }, a, b]
        }
        _ => {
            let [a, b, c, d] = u32::try_from(n).unwrap().to_be_bytes();
            vec![if array { 0xdd } else { 0xc6 }, a, b, c, d]
        }
    }
}

fn check(mut df: DataFrame, limit: usize, same_grouping: bool) -> (usize, usize, usize) {
    let mut ipc = vec![];
    df.serialize_into_writer(&mut ipc).unwrap();
    let old = before::wrap(&df);
    let new = after::wrap(&df);
    let original = serialize_to_bytes::<_, true>(&old).unwrap();
    let actual = serialize_to_bytes::<_, true>(&new).unwrap();
    let old_limit = if same_grouping {
        limit
    } else {
        u32::MAX as usize
    };
    let mut legacy = header(ipc.len().div_ceil(old_limit), true);
    for chunk in ipc.chunks(old_limit) {
        legacy.extend(header(chunk.len(), true));
        for &b in chunk {
            if b >= 128 {
                legacy.push(0xcc);
            }
            legacy.push(b);
        }
    }
    assert!(original == legacy, "unexpected legacy integer sequence");
    drop(legacy);

    let count = ipc.len().div_ceil(limit);
    let mut remaining = actual.strip_prefix(&header(count, true)[..]).unwrap();
    for chunk in ipc.chunks(limit) {
        remaining = remaining
            .strip_prefix(&header(chunk.len(), false)[..])
            .unwrap();
        remaining = remaining.strip_prefix(chunk).unwrap();
    }
    assert!(remaining.is_empty());

    for got in [
        before::read(&actual),
        after::read(&actual),
        after::read(&original),
    ] {
        assert_eq!(got.schema(), df.schema());
        assert!(got.equals_missing(&df));
        for (a, b) in got.columns().iter().zip(df.columns()) {
            assert_eq!(a.get_flags(), b.get_flags());
        }
    }
    if same_grouping {
        assert_eq!(
            serde_json::to_vec(&old).unwrap(),
            serde_json::to_vec(&new).unwrap()
        );
    }
    (count, original.len(), actual.len())
}

fn check_override() {
    let choice = std::env::var(LIMIT).ok();
    let Ok(size) = choice
        .as_deref()
        .unwrap_or("16777216")
        .parse::<std::num::NonZeroU32>()
    else {
        let empty = after::wrap(&DataFrame::empty());
        let err = serialize_to_bytes::<_, true>(&empty).unwrap_err();
        println!("invalid override {:?} rejected with {err}", choice.unwrap());
        return;
    };
    let size = size.get() as usize;
    check(DataFrame::empty(), size, true);
    check(df!("a" => Vec::<i64>::new()).unwrap(), size, true);
    check(
        df!("a" => [Some(-1i64), None, Some(128)], "b" => [None, Some("hello"), Some("世界")])
            .unwrap(),
        size,
        true,
    );
    let mut ordered = Column::new("a".into(), (0..9000i64).collect::<Vec<_>>());
    ordered.set_sorted_flag(IsSorted::Ascending);
    let (count, _, bytes) = check(
        DataFrame::new_infer_height(vec![ordered]).unwrap(),
        size,
        true,
    );
    println!("limit={size} four frames OK, sorted chunks={count} bytes={bytes}");
    if choice.is_none() {
        let (count, old, new) = check(df!("v" => vec![-1i64; 2_097_152]).unwrap(), size, false);
        assert_eq!(count, 2);
        assert!(old > new + (15 << 20));
        println!("16 MiB of 0xff plus IPC overhead, chunks={count} before={old} after={new}");
    }
}

fn check_invalid() {
    for text in ["[]", "[[]]", "[[],[1]]", "[[1,2],[3],[4]]", "[[1],[2,3]]"] {
        let err = serde_json::from_str::<after::DataFrameSerdeWrap>(text).unwrap_err();
        let chunks: Vec<Vec<u8>> = serde_json::from_str(text).unwrap();
        let legacy = serialize_to_bytes::<_, true>(&chunks).unwrap();
        let chunks: Vec<Bytes> = chunks.into_iter().map(Bytes::from).collect();
        let binary = serialize_to_bytes::<_, true>(&chunks).unwrap();
        for input in [legacy, binary] {
            let wire_err =
                deserialize_dsl::<after::DataFrameSerdeWrap>(&mut input.as_slice()).unwrap_err();
            if text != "[[]]" {
                assert!(wire_err.to_string().contains("invalid DataFrame chunks"));
            }
        }
        println!("{text} rejected as JSON and both MessagePack forms ({err})");
    }
    for text in ["[[256]]", "[[-1]]"] {
        assert!(serde_json::from_str::<after::DataFrameSerdeWrap>(text).is_err());
    }
    println!("two out-of-range JSON byte values rejected");
}

fn check_cursor() {
    use after::cursor::{
        FixedSizeChunkedBytesCursor as Chunks, FixedSizeChunkedBytesCursorInitErr as Error,
    };
    let data: Vec<u8> = (0..=255).cycle().take(5000).collect();
    let mut reads = 0;
    for length in [1, 2, 3, 7, 9, 32, 256, 257, 5000] {
        for size in [
            1, 2, 3, 5, 7, 8, 9, 15, 16, 30, 33, 100, 255, 256, 257, 1000, 5000,
        ] {
            let chunks = data[..length].chunks(size).collect::<Vec<_>>();
            let mut got = Chunks::try_new(&chunks).unwrap();
            let mut want = Cursor::new(&data[..length]);
            for offset in (0..=length).step_by((length / 128).max(1)) {
                for width in [0, 1, 2, 8, 17, 99, 257, 5000] {
                    let mut buf = [0; 5000];
                    let mut refbuf = [0; 5000];
                    let start = SeekFrom::Start(offset as _);
                    assert_eq!(got.seek(start).unwrap(), want.seek(start).unwrap());
                    assert_eq!(
                        got.read(&mut buf[..width]).unwrap(),
                        want.read(&mut refbuf[..width]).unwrap()
                    );
                    assert_eq!(buf, refbuf);
                    assert_eq!(
                        got.stream_position().unwrap(),
                        want.stream_position().unwrap()
                    );
                    reads += 1;
                }
            }
        }
    }
    println!("{reads} cursor comparisons passed");
    assert!(matches!(
        Chunks::<&[u8]>::try_new(&[]),
        Err(Error::NoChunks)
    ));
    assert!(matches!(
        Chunks::<&[u8]>::try_new(&[&[], &[1]]),
        Err(Error::EmptyFirstChunk)
    ));
    for chunks in [
        vec![&data[..1], &data[..2]],
        vec![&data[..2], &data[..1], &data[..2]],
        vec![&data[..1], &data[..2], &data[..1]],
    ] {
        assert!(matches!(
            Chunks::try_new(&chunks),
            Err(Error::ChunkLengthMismatch { index: 1 })
        ));
    }
    println!("5 invalid cursor layouts rejected");
    if usize::BITS >= 64 {
        let chunk: Vec<u8> = (0..=255).cycle().take(16 << 20).collect();
        let trailer = [0x66, 0x77];
        let mut chunks = vec![&chunk[..]; 256];
        chunks.push(&trailer);
        let mut cursor = Chunks::try_new(&chunks).unwrap();
        assert_eq!(cursor.seek(SeekFrom::End(0)).unwrap(), 4_294_967_298);
        assert_eq!(cursor.seek(SeekFrom::End(-5)).unwrap(), 4_294_967_293);
        let mut last = [0; 7];
        assert_eq!(cursor.read(&mut last).unwrap(), 5);
        assert_eq!(last, [253, 254, 255, 0x66, 0x77, 0, 0]);
        assert_eq!(cursor.read(&mut last).unwrap(), 0);
        println!("read across 4 GiB in a logical cursor with a repeated 16 MiB slice");
    }
}

fn main() {
    if std::env::args().nth(1).as_deref() == Some("--child") {
        check_override();
        return;
    }
    check_cursor();
    check_invalid();
    for value in [
        None,
        Some("1"),
        Some("2"),
        Some("3"),
        Some("7"),
        Some("100"),
        Some("255"),
        Some("256"),
        Some("65535"),
        Some("65536"),
        Some("4294967295"),
        Some("0"),
        Some("-1"),
        Some("4294967296"),
        Some("x"),
        Some(""),
    ] {
        let mut child = Command::new(std::env::current_exe().unwrap());
        child.arg("--child").env_remove(LIMIT);
        if let Some(value) = value {
            child.env(LIMIT, value);
        }
        assert!(child.status().unwrap().success(), "override {value:?}");
    }
    println!("all compatibility checks passed");
}
