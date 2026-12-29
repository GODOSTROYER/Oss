// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: Copyright the Vortex contributors

//! An expanding take must still reach the Sparse and Sequence values kernels.
use vortex_array::arrays::{Primitive, PrimitiveArray};
use vortex_array::dtype::Nullability;
use vortex_array::scalar::Scalar;
use vortex_array::validity::Validity;
use vortex_array::{ArrayRef, ExecutionCtx, IntoArray, VortexSessionExecute};
use vortex_buffer::{Buffer, buffer};
use vortex_error::VortexResult;
use vortex_sequence::Sequence;
use vortex_session::VortexSession;
use vortex_sparse::Sparse;

fn check(values: ArrayRef, table: [i32; 3], ctx: &mut ExecutionCtx) -> VortexResult<()> {
    assert_eq!(values.len(), table.len());
    for n in [3, 4, 7] {
        let keys = &[1u8, 0, 2, 1, 0, 2, 1][..n];
        for nullable in [false, true] {
            let validity = if nullable {
                Validity::from_iter((0..n).map(|i| i != 1))
            } else {
                Validity::NonNullable
            };
            let codes = PrimitiveArray::new(Buffer::from_iter(keys.iter().copied()), validity);
            let dict = values.take(codes.into_array())?;
            let first = ctx.try_execute_parent(&dict)?.expect("expected pushdown");
            if values.is::<Sparse>() {
                assert!(first.is::<Sparse>());
            } else {
                assert!(values.is::<Sequence>() && first.is::<Primitive>());
            }

            // Check both the explicit first rewrite and ordinary execution of the original Dict.
            for input in [first, dict] {
                let out = input.execute::<PrimitiveArray>(ctx)?;
                assert_eq!(out.len(), n);
                assert_eq!(out.dtype().is_nullable(), nullable);
                let mask = out.validity()?.execute_mask(n, ctx)?;
                for (i, &key) in keys.iter().enumerate() {
                    let valid = !nullable || i != 1;
                    assert_eq!(mask.value(i), valid);
                    if valid {
                        assert_eq!(out.as_slice::<i32>()[i], table[usize::from(key)]);
                    }
                }
            }
        }
    }
    Ok(())
}

#[test]
fn sparse_values_keep_pushdown() -> VortexResult<()> {
    let session = VortexSession::empty();
    vortex_sparse::initialize(&session);
    let mut ctx = session.create_execution_ctx();
    let values = Sparse::try_new(
        buffer![1u32].into_array(),
        buffer![5i32].into_array(),
        3,
        Scalar::from(0i32),
        &mut ctx,
    )?;
    check(values.into_array(), [0, 5, 0], &mut ctx)
}

#[test]
fn sequence_values_keep_pushdown() -> VortexResult<()> {
    let session = VortexSession::empty();
    vortex_sequence::initialize(&session);
    let values = Sequence::try_new_typed(7i32, -2i32, Nullability::NonNullable, 3)?;
    check(
        values.into_array(),
        [7, 5, 3],
        &mut session.create_execution_ctx(),
    )
}
