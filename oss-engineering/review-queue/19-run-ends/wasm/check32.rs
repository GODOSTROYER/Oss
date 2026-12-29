// SPDX-License-Identifier: Apache-2.0
// Driver for wasm32.py. The generated snippets come from the checked source files.
include!("parts.rs");

#[derive(Debug, PartialEq)]
enum ArrowError {
    RunEndIndexOverflowError,
    MemoryError(String),
}

// Compare real native-endian bytes and the selected physical child range with
// exact i64 interval intersections. The caller handles zero-length requests.
fn check_run(ends: &[i64], start: usize, len: usize, previous: usize) -> bool {
    let (bytes, range) = build_extend_arrays(ends, start, len, previous as i64).unwrap();
    let mut left = 0;
    let mut sum = previous as i64;
    let mut indices = Vec::new();
    let mut expected = Vec::new();
    for (i, &right) in ends.iter().enumerate() {
        let width = right.min(start as i64 + len as i64) - left.max(start as i64);
        if width > 0 {
            indices.push(i);
            sum += width;
            expected.extend_from_slice(&sum.to_ne_bytes());
        }
        left = right;
    }
    let (a, b) = range.unwrap();
    assert_eq!(indices, (a..b).collect::<Vec<_>>());
    assert_eq!(bytes, expected);
    assert_eq!(sum, previous as i64 + len as i64);
    ends[b - 1] > usize::MAX as i64
}

fn runs() {
    let m = 1_i64 << 32;
    let mut layouts = 0;
    let mut calls = 0;
    let mut clipped = 0;
    for offset in [0, (1 << 31) - 3, usize::MAX - 6] {
        let stop = offset as i64 + 6;
        for prefix in 0..=usize::from(offset != 0) {
            for mask in 0..32 {
                for tail in [
                    vec![stop],
                    vec![stop, m + 1, m + stop],
                    vec![m + 1, m + stop],
                    vec![m, i64::MAX],
                    vec![2 * m + 1, i64::MAX],
                ] {
                    let mut ends = vec![offset as i64; prefix];
                    ends.extend(
                        (0..5)
                            .filter(|k| mask & (1 << k) != 0)
                            .map(|k| offset as i64 + k + 1),
                    );
                    ends.extend(tail);
                    layouts += 1;
                    for a in 0..6 {
                        for len in 1..=6 - a {
                            for previous in [0, usize::MAX - len] {
                                clipped += usize::from(check_run(&ends, offset + a, len, previous));
                                calls += 1;
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!((layouts, calls, clipped), (800, 33_600, 9_630));
    let ends = [8, m + 1, m + 10];
    let (_, range) = build_extend_arrays(&ends, 2, 1, 0).unwrap();
    assert_eq!(range, Some((0, 1)));
    assert_eq!(narrow_first(&ends, 2, 1, 0).unwrap().1, Some((2, 3)));
    assert_eq!(
        build_extend_arrays(&[1_i16, 2], 0, 2, i16::MAX - 1),
        Err(ArrowError::RunEndIndexOverflowError)
    );
    assert_eq!(
        build_extend_arrays(&[1_i32, 2], 0, 2, i32::MAX - 1),
        Err(ArrowError::RunEndIndexOverflowError)
    );
    assert_eq!(
        build_extend_arrays(&[1_i64, 2], 0, 2, i64::MAX - 1),
        Err(ArrowError::RunEndIndexOverflowError)
    );
    println!(
        "rank=19 layouts={layouts} nonempty_calls={calls} visible_wide_ends={clipped} bytes_and_ranges=matched"
    );
    println!("rank=19 checked_overflow=Int16,Int32,Int64 child=0 narrowed_search_control=2");
}

// A child has a logical length only. Offsets and sizes are real signed integers.
// The fixture supplies just the accessors used by the extracted loop.
#[derive(Clone, Debug, PartialEq)]
struct Child {
    start: usize,
    len: usize,
}
impl Child {
    fn len(&self) -> usize {
        self.len
    }
    fn slice(&self, start: usize, len: usize) -> Self {
        assert!(start <= self.len && len <= self.len - start);
        Self { start, len }
    }
}
struct View<T> {
    child: Child,
    offsets: Vec<T>,
    sizes: Vec<T>,
}
impl<T: ArrowNativeType> View<T> {
    fn new(len: usize, rows: &[(usize, usize)]) -> Self {
        assert!(rows.iter().all(|&(o, n)| o <= len && n <= len - o));
        Self {
            child: Child { start: 0, len },
            offsets: rows.iter().map(|x| T::from_usize(x.0).unwrap()).collect(),
            sizes: rows.iter().map(|x| T::from_usize(x.1).unwrap()).collect(),
        }
    }
    fn offsets(&self) -> &[T] {
        &self.offsets
    }
    fn value_offsets(&self) -> &[T] {
        &self.offsets
    }
    fn value_sizes(&self) -> &[T] {
        &self.sizes
    }
    fn values(&self) -> &Child {
        &self.child
    }
}

trait Offset: ArrowNativeType + Add<Output = Self> {
    fn zero() -> Self {
        Self::default()
    }
}
impl Offset for i32 {}
impl Offset for i64 {}

fn rebase<OffsetSize: Offset>(
    lists: Vec<View<OffsetSize>>,
) -> Result<(usize, Vec<Child>, Vec<OffsetSize>), ArrowError> {
    let mut offsets = Vec::new();
    let (length, children) = include!("views.rs");
    Ok((length, children, offsets))
}

fn bounds<T: Offset>(base: usize, child: usize, rows: &[(usize, usize)], counts: &mut [usize; 3]) {
    let max = if T::from_usize(usize::MAX).is_some() {
        usize::MAX
    } else {
        i32::MAX as usize
    };
    let mut lists = Vec::new();
    let mut left = base;
    while left > 0 {
        let n = max.min(left);
        lists.push(View::<T>::new(n, &[(0, n)]));
        left -= n;
    }
    let prefix = lists.len();
    lists.push(View::new(child, rows));
    let result = rebase(lists);
    let first = rows
        .iter()
        .filter(|x| x.1 > 0)
        .map(|x| x.0)
        .min()
        .unwrap_or(0);
    let end = rows
        .iter()
        .filter(|x| x.1 > 0)
        .map(|x| x.0 as u64 + x.1 as u64)
        .max()
        .unwrap_or(0);
    let total = base as u64 + end - first as u64;
    let outside = rows
        .iter()
        .any(|&(o, n)| n != 0 && base as u64 + o as u64 - first as u64 > max as u64);
    if total > usize::MAX as u64 {
        assert_eq!(
            result.unwrap_err(),
            ArrowError::MemoryError("concatenated ListView child length overflow".into())
        );
        counts[1] += 1;
    } else if outside {
        assert_eq!(
            result.unwrap_err(),
            ArrowError::MemoryError("concatenated ListView offset overflow".into())
        );
        counts[2] += 1;
    } else {
        let (size, children, positions) = result.unwrap();
        assert_eq!(size as u64, total);
        assert_eq!(
            children[prefix],
            Child {
                start: first,
                len: end as usize - first
            }
        );
        assert_eq!(positions.len(), prefix + rows.len());
        assert_eq!(children.len(), prefix + 1);
        let mut running = 0_u64;
        for i in 0..prefix {
            assert_eq!(positions[i].to_usize().unwrap() as u64, running);
            assert_eq!(children[i].start, 0);
            running += children[i].len as u64;
        }
        assert_eq!(running, base as u64);
        for (p, &(o, n)) in positions[prefix..].iter().zip(rows) {
            let pos = p.to_usize().unwrap();
            assert!(pos as u64 + n as u64 <= total);
            if n > 0 {
                assert_eq!(pos as u64 + first as u64, base as u64 + o as u64);
            } else if total > max as u64 || end - first as u64 != child as u64 {
                assert_eq!(pos, 0);
            } else {
                assert_eq!(pos as u64, base as u64 + o as u64);
            }
        }
        counts[0] += 1;
    }
}

fn views<T: Offset>() {
    let m = i32::MAX as usize;
    let mut counts = [0; 3];
    for child in 0..=5 {
        let choices: Vec<_> = (0..=child)
            .flat_map(|o| (0..=child - o).map(move |n| (o, n)))
            .collect();
        for &a in &choices {
            for &b in &choices {
                for base in [0, 1, m - 1, m, m + 1, usize::MAX - 1] {
                    bounds::<T>(base, child, &[a, b], &mut counts);
                }
            }
        }
    }
    assert_eq!(counts.iter().sum::<usize>(), 4_872);
    assert!(counts[0] > 0 && counts[1] > 0);
    assert_eq!(counts[2] > 0, std::mem::size_of::<T>() == 4);
    println!(
        "rank=18 offsets={} cases=4872 valid={} length_overflow={} offset_overflow={}",
        std::any::type_name::<T>(),
        counts[0],
        counts[1],
        counts[2]
    );
}

fn main() {
    assert_eq!(usize::BITS, 32);
    println!(
        "target=wasm32-wasip1 usize_bits={} scope=extracted_snippets",
        usize::BITS
    );
    runs();
    views::<i32>();
    views::<i64>();
    let mut extra = [0; 3];
    let m = usize::MAX;
    bounds::<i64>(0, m, &[(m - 1, 1), (m, 0), (m - 4, 1)], &mut extra);
    bounds::<i64>(m, 1, &[(0, 1)], &mut extra);
    assert_eq!(extra, [1, 1, 0]);
    println!(
        "rank=18 offsets=i64 additional_cases=2 high_source_index=passed usize_max_base=overflow_rejected"
    );
}
