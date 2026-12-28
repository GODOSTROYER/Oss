//! Exercise the six-row example in the sliced-list briefing on either build.
//! All rows are distinct, so the expected prefix is unambiguous at each limit.
use arrow_array::{Array, LargeListArray, ListArray, types::Int32Type};
use arrow_ord::sort::sort_to_indices;
use arrow_schema::SortOptions;

fn check(array: &dyn Array, options: SortOptions, expected: &[u32]) {
    assert_eq!(array.len(), expected.len());
    let all = sort_to_indices(array, Some(options), None).unwrap();
    assert_eq!(all.values().as_ref(), expected);
    for n in 0..=array.len() + 1 {
        let result = sort_to_indices(array, Some(options), Some(n)).unwrap();
        assert_eq!(result.values().as_ref(), &expected[..n.min(array.len())]);
    }
}

fn main() {
    let parent = [
        Some(vec![Some(0), Some(0)]),
        Some(vec![Some(5)]),
        None,
        Some(vec![]),
        Some(vec![Some(3), None]),
        Some(vec![Some(3)]),
        Some(vec![None]),
    ];
    let list = ListArray::from_iter_primitive::<Int32Type, _, _>(parent.clone()).slice(1, 6);
    let large = LargeListArray::from_iter_primitive::<Int32Type, _, _>(parent).slice(1, 6);
    assert_eq!(list.value_offsets(), &[2, 3, 3, 3, 5, 6, 7]);
    assert_eq!(large.value_offsets(), &[2, 3, 3, 3, 5, 6, 7]);
    assert_eq!(list.values().len(), 7);
    assert_eq!(large.values().len(), 7);
    assert_eq!(list.slice(1, 4).value_offsets(), &[3, 3, 3, 5, 6]);
    assert_eq!(list.slice(1, 2).value_offsets(), &[3, 3, 3]);
    println!(
        "Offsets {:?}, child length {}",
        list.value_offsets(),
        list.values().len()
    );

    for (kind, array) in [
        ("List", &list as &dyn Array),
        ("LargeList", &large as &dyn Array),
    ] {
        for (descending, nulls_first, all, middle) in [
            (false, true, [1, 2, 5, 4, 3, 0], [0, 1, 3, 2]),
            (false, false, [2, 4, 3, 0, 5, 1], [1, 3, 2, 0]),
            (true, true, [1, 5, 0, 3, 4, 2], [0, 2, 3, 1]),
            (true, false, [0, 3, 4, 5, 2, 1], [2, 3, 1, 0]),
        ] {
            let options = SortOptions {
                descending,
                nulls_first,
            };
            check(array, options, &all);
            check(array.slice(1, 4).as_ref(), options, &middle);
            let empty = if nulls_first { [0, 1] } else { [1, 0] };
            check(array.slice(1, 2).as_ref(), options, &empty);
            check(array.slice(1, 0).as_ref(), options, &[]);
            println!("{kind} descending={descending} nulls_first={nulls_first} {all:?}");
        }
    }
}
