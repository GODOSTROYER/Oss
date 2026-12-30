// Append to parquet/src/arrow/decoder/dictionary_index.rs in a disposable tree.
#[cfg(test)]
mod scratch_probe {
    use super::*;
    use crate::encodings::rle::RleEncoder;

    fn fixture(len: usize, width: u8, style: u32) -> (Bytes, Vec<i32>) {
        if width == 0 {
            // One repeated run of key zero, with no bytes needed for its value.
            let mut header = len << 1;
            let mut bytes = vec![0];
            while header >= 128 {
                bytes.push((header & 127) as u8 | 128);
                header >>= 7;
            }
            bytes.push(header as u8);
            return (bytes.into(), vec![0; len]);
        }
        let mask = i32::MAX as u32 >> (31 - width.min(31));
        let mut seed = 257u32;
        let mut keys = Vec::new();
        let mut encoder = RleEncoder::new(width, RleEncoder::max_buffer_size(width, len) + 64);
        for i in 0..len {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            let key = match style {
                0 => 3,
                1 => seed >> (32 - width),
                _ if i % 71 < 24 => (i / 71) as u32,
                _ => seed >> (32 - width),
            } & mask;
            keys.push(key as i32);
            encoder.put(key as u64);
        }
        let mut bytes = vec![width];
        bytes.extend(encoder.consume());
        (bytes.into(), keys)
    }

    fn run(data: Bytes, keys: &[i32], known: bool, mode: &str) -> Result<(usize, usize, usize)> {
        let n = keys.len();
        let mut d =
            DictIndexDecoder::new(data, n + if known { 16 } else { 0 }, known.then_some(n))?;
        let at_start = d.index_buf.len();
        assert_eq!(d.read(0, |_| unreachable!())?, 0);
        let skip = match mode {
            "skip" => n,
            "tail" => n.saturating_sub(3),
            "mixed" => n / 3,
            _ => 0,
        };
        assert_eq!(d.skip(skip)?, skip);
        let mut pos = skip;
        let mut returned = 0;
        let mut step = 0;
        while pos < n {
            let want = match mode {
                "single" => 1,
                "mixed" => [1, 9, 33, 3, 1031][step % 5],
                _ => n + 1,
            };
            let take = want.min(n - pos);
            let mut checked = 0;
            let got = d.read(want, |out| {
                assert_eq!(out, &keys[pos..pos + out.len()]);
                pos += out.len();
                checked += out.len();
                Ok(())
            })?;
            assert_eq!(got, take);
            assert_eq!(checked, take);
            returned += got;
            if mode == "mixed" {
                let gap = [7, 2, 11, 0, 121][step % 5].min(n - pos);
                assert_eq!(d.skip(gap)?, gap);
                pos += gap;
            }
            step += 1;
        }
        assert_eq!(pos, n);
        assert_eq!(d.skip(4)?, 0);
        assert_eq!(d.read(1, |_| unreachable!())?, 0);
        Ok((at_start, d.index_buf.len(), returned))
    }

    #[test]
    fn index_scratch_matrix() -> Result<()> {
        println!("STRUCT {}", size_of::<DictIndexDecoder>());
        for n in [
            1, 2, 3, 7, 8, 9, 31, 64, 127, 255, 256, 511, 512, 1023, 1024, 1025, 2047, 2051, 8192,
        ] {
            for mode in ["skip", "tail", "single", "batch", "mixed"] {
                let mut sizes = None;
                let mut tests = 0;
                let mut returned = 0;
                for width in 0..=32 {
                    let styles = if width == 0 { 1 } else { 3 };
                    for style in 0..styles {
                        let (bytes, keys) = fixture(n, width, style);
                        for known in [false, true] {
                            let (initial, end, rows) = run(bytes.clone(), &keys, known, mode)?;
                            assert_eq!(*sizes.get_or_insert((initial, end)), (initial, end));
                            tests += 1;
                            returned += rows;
                        }
                    }
                }
                let (first, last) = sizes.unwrap();
                println!("MATRIX {n},{mode},{tests},{returned},{first},{last}");
            }
        }
        Ok(())
    }
}

#[test]
fn dictionary_declared_counts_and_padding() -> Result<()> {
    // One packed group of 8 two-bit indices. The final three are zero padding.
    for (levels, known) in [(5, None), (9, Some(5))] {
        let data = Bytes::from_static(&[2, 3, 0b1110_0100, 1]);
        let mut d = DictIndexDecoder::new(data, levels, known)?;
        assert_eq!(d.skip(1)?, 1);
        let mut keys = Vec::new();
        let n = d.read(9, |chunk| {
            keys.extend_from_slice(chunk);
            Ok(())
        })?;
        assert_eq!(n, 4);
        assert_eq!(keys, [1, 2, 3, 1]);
        assert_eq!(d.read(1, |_| unreachable!())?, 0);
        assert_eq!(d.skip(1)?, 0);
    }

    // A v1 page with nine levels but just five non-null values.
    let mut d = DictIndexDecoder::new(Bytes::from_static(&[2, 10, 3]), 9, None)?;
    assert_eq!(
        d.read(9, |chunk| {
            assert_eq!(chunk, &[3; 5]);
            Ok(())
        })?,
        5
    );
    assert_eq!(d.read(1, |_| unreachable!())?, 0);

    // Both RLE runs are required. The second is missing its value byte.
    let mut d = DictIndexDecoder::new(Bytes::from_static(&[2, 2, 3, 2]), 2, Some(2))?;
    let error = d.read(2, |_| Ok(())).unwrap_err();
    assert!(
        error
            .to_string()
            .contains("not enough data for RLE decoding")
    );
    Ok(())
}

#[test]
fn dictionary_refill_validation_boundaries() -> Result<()> {
    // The previous implementation fetches 1024 keys. Incomplete or invalid
    // surplus runs within that refill must still fail before its callback.
    let mut checked = 0;
    for n in [
        1usize, 2, 5, 8, 63, 64, 127, 255, 256, 511, 512, 1022, 1023, 1024, 1025, 2048, 2051,
    ] {
        let mut encoded = vec![2];
        let mut header = n << 1;
        while header >= 128 {
            encoded.push((header & 127) as u8 | 128);
            header >>= 7;
        }
        encoded.extend([header as u8, 3]);
        let mut offsets = vec![0, n / 2, n - 1, n];
        offsets.dedup();
        for skip in offsets {
            for (trailer, failure) in [
                (&[][..], None),
                (&[0], None), // padding used by some writers
                (&[2, 1], None),
                (&[2], Some("not enough data for RLE decoding")),
                (&[2, 4], Some("exceeds bit width")),
            ] {
                let mut data = encoded.clone();
                data.extend(trailer);
                let mut d = DictIndexDecoder::new(data.into(), n, Some(n))?;
                assert_eq!(d.skip(skip)?, skip);
                let remaining = n - skip;
                let mut seen = 0;
                let result = d.read(n, |keys| {
                    assert!(keys.iter().all(|&key| key == 3));
                    seen += keys.len();
                    Ok(())
                });
                if let Some(message) = failure.filter(|_| remaining % 1024 != 0) {
                    assert!(result.unwrap_err().to_string().contains(message));
                    assert_eq!(seen, remaining / 1024 * 1024);
                } else {
                    assert_eq!(result?, remaining);
                    assert_eq!(seen, remaining);
                }
                checked += 1;
            }
        }
    }
    assert_eq!(checked, 325);
    Ok(())
}
