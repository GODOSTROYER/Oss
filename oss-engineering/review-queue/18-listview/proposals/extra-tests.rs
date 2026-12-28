    #[test]
    fn test_concat_list_view_offset_limit() {
        fn check<O: OffsetSizeTrait>() {
            // NullArray stores only the length, even at the offset limit.
            let make = |len| {
                GenericListViewArray::<O>::new(
                    Arc::new(Field::new_list_field(DataType::Null, true)),
                    vec![O::usize_as(0), O::usize_as(len)].into(),
                    vec![O::usize_as(len), O::usize_as(0)].into(),
                    Arc::new(NullArray::new(len)),
                    None,
                )
            };
            let big = make(O::MAX_OFFSET);
            let one = make(1);

            // A nonempty row can start at MAX, even if its end exceeds MAX.
            let result = concat(&[&big, &one]).unwrap();
            result.to_data().validate_full().unwrap();
            let out = result.as_list_view::<O>();
            assert_eq!(out.values().len(), O::MAX_OFFSET + 1);
            assert_eq!(out.value_offset(2).as_usize(), O::MAX_OFFSET);
            assert_eq!(out.value_size(2).as_usize(), 1);
            assert_eq!(out.value_size(3).as_usize(), 0);

            let err = concat(&[&big, &one, &one]).unwrap_err();
            assert!(matches!(err, ArrowError::MemoryError(_)));
        }
        check::<i32>();
        #[cfg(target_pointer_width = "64")]
        check::<i64>();
    }

    #[test]
    fn test_concat_list_view_trims_before_concatenating_run_ends() {
        // Two full children would exceed i16::MAX, but the slices need four values.
        let values = RunArray::<Int16Type>::try_new(
            &Int16Array::from(vec![10_000, 20_000]),
            &Int32Array::from(vec![7, 8]),
        )
        .unwrap();
        let view = ListViewArray::new(
            Arc::new(Field::new_list_field(values.data_type().clone(), true)),
            vec![19_998, 0, 0].into(),
            vec![2, 2, 20_000].into(),
            Arc::new(values),
            None,
        );
        let result = concat(&[&view.slice(0, 1), &view.slice(1, 1)]).unwrap();
        result.to_data().validate_full().unwrap();
        assert_eq!(result.as_ref(), &view.slice(0, 2) as &dyn Array);
        assert_eq!(result.as_list_view::<i32>().values().len(), 4);

        let full = view.slice(2, 1);
        let err = concat(&[&full, &full]).unwrap_err();
        assert!(matches!(err, ArrowError::RunEndIndexOverflowError));
    }
