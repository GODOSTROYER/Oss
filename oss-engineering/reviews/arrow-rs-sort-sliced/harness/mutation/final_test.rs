    #[test]
    fn test_sort_sliced_list() {
        let field = Arc::new(Field::new_list_field(DataType::Int32, true));
        let values = Arc::new(Int32Array::from(vec![0, 0, 5, 3, 0, 3, 5]));

        // Rows 1..5 of each parent are [5], [], [3, 0], [3]
        let mut parents: Vec<ArrayRef> = vec![Arc::new(ListArray::new(
            field.clone(),
            OffsetBuffer::from_lengths([2, 1, 0, 2, 1, 1]),
            values.clone(),
            None,
        ))];
        // As list views, the rows are out of order, and the empty row points before or after
        // the elements of the other rows
        for empty_offset in [0, 7] {
            parents.push(Arc::new(ListViewArray::new(
                field.clone(),
                vec![0, 6, empty_offset, 3, 5, 0].into(),
                vec![2, 1, 0, 2, 1, 2].into(),
                values.clone(),
                None,
            )));
        }

        for parent in parents {
            let indices = sort_to_indices(&parent.slice(1, 4), None, None).unwrap();
            assert_eq!(indices.values(), &[1, 3, 2, 0]);

            // Only the empty row
            let indices = sort_to_indices(&parent.slice(2, 1), None, None).unwrap();
            assert_eq!(indices.values(), &[0]);
        }
    }

