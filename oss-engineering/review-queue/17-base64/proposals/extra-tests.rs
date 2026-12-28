    #[test]
    fn test_b64_decode_after_hidden_payload() {
        let data = BinaryArray::new(
            OffsetBuffer::from_lengths([1, 4, 4, 4, 1]),
            Buffer::from(&b"?Zm9v!!!!eA==?"[..]),
            Some(vec![true, true, false, true, true].into()),
        );
        let sliced = data.slice(1, 3);
        let decoded = b64_decode(&BASE64_STANDARD, &sliced).unwrap();
        assert_eq!(decoded.value_offsets(), &[0, 3, 3, 4]);
        assert_eq!(decoded.value_data(), b"foox");
        assert_eq!(decoded.nulls(), sliced.nulls());
        assert!(decoded.values().capacity() <= 8);

        // Only the final visible row violates the no-padding policy.
        let engine = &BASE64_STANDARD_NO_PAD;
        let expected = engine.decode_slice(b"eA==", &mut [0; 4]).unwrap_err();
        let err = b64_decode(engine, &sliced).unwrap_err();
        let ArrowError::InvalidArgumentError(message) = err else {
            panic!("unexpected error: {err}");
        };
        assert_eq!(message, format!("Failed to decode base64: {expected}"));
    }

    #[test]
    fn test_b64_decode_dense_slice_capacity() {
        for nulls in [None, Some(vec![false, true, false].into())] {
            let data = BinaryArray::new(
                OffsetBuffer::from_lengths([4, 2, 4]),
                Buffer::from(&b"!!!!eA????"[..]),
                nulls,
            );
            let sliced = data.slice(1, 1);
            let decoded = b64_decode(&BASE64_STANDARD_NO_PAD, &sliced).unwrap();
            assert_eq!(decoded.value_data(), b"x");
            assert!(decoded.values().capacity() <= 2);
            assert_eq!(decoded.nulls(), sliced.nulls());
        }
    }
