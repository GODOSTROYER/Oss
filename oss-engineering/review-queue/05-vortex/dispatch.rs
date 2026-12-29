// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: Copyright the Vortex contributors

//! Copy to tests/v05_dispatch.rs in the standalone #12071 probe crate.
//! Set V05_SIDE to base or after when running the tests.

use vortex_alp::ALP;
use vortex_alp::ALPRD;
use vortex_alp::Exponents;
use vortex_array::ArrayRef;
use vortex_array::ExecutionCtx;
use vortex_array::IntoArray;
use vortex_array::VortexSessionExecute;
use vortex_array::arrays::BoolArray;
use vortex_array::arrays::Dict;
use vortex_array::arrays::PrimitiveArray;
use vortex_array::dtype::NativePType;
use vortex_array::dtype::PType;
use vortex_array::scalar::Scalar;
use vortex_array::validity::Validity;
use vortex_buffer::buffer;
use vortex_error::VortexResult;
use vortex_fastlanes::BitPacked;
use vortex_fastlanes::FoR;
use vortex_session::VortexSession;
use vortex_zigzag::ZigZag;

fn context() -> ExecutionCtx {
    let session = VortexSession::empty();
    vortex_fastlanes::initialize(&session);
    vortex_alp::initialize(&session);
    vortex_zigzag::initialize(&session);
    session.create_execution_ctx()
}

/// Check the parent kernel before execution, then independently execute the original Dict.
fn check<T: NativePType>(
    values: ArrayRef,
    expect_pushdown: bool,
    expected: [T; 3],
    ctx: &mut ExecutionCtx,
) -> VortexResult<()> {
    assert_eq!(values.len(), 3);
    let keys = PrimitiveArray::from_option_iter([Some(2u16), None, Some(0), Some(2)]);
    let packed = BitPacked::encode(&keys.into_array(), 2, ctx)?;
    let take = values.take(packed.into_array())?;
    let rewrite = ctx.try_execute_parent(&take)?;
    assert_eq!(
        rewrite.as_ref().map(|a| a.encoding_id()),
        expect_pushdown.then(|| values.encoding_id()),
    );

    let result = take.execute::<PrimitiveArray>(ctx)?;
    assert_eq!(result.len(), 4);
    assert_eq!(result.dtype(), &values.dtype().as_nullable());
    let mask = result.validity()?.execute_mask(result.len(), ctx)?;
    assert_eq!(mask.iter().collect::<Vec<_>>(), [true, false, true, true]);
    let actual = result.as_slice::<T>();
    assert_eq!([actual[0], actual[2], actual[3]], expected);
    Ok(())
}

fn before_change() -> bool {
    match std::env::var("V05_SIDE").as_deref() {
        Ok("base") => true,
        Ok("after" | "cand") => false,
        _ => panic!("set V05_SIDE=base or V05_SIDE=after"),
    }
}

#[test]
fn eligible_zigzag_with_all_null_outer_codes() -> VortexResult<()> {
    let mut ctx = context();
    let values = ZigZag::try_new(buffer![2u8, 4].into_array())?.into_array();
    let codes = PrimitiveArray::new(buffer![9u8, 9, 9], Validity::AllInvalid);
    let take = values.take(codes.into_array())?;
    let rewrite = ctx.try_execute_parent(&take)?;
    assert_eq!(
        rewrite.as_ref().map(|a| a.encoding_id()),
        before_change().then(|| values.encoding_id()),
    );

    // No code selects a value. The bytes behind the nulls need not be in bounds.
    let result = take.execute::<PrimitiveArray>(&mut ctx)?;
    assert_eq!(result.len(), 3);
    assert_eq!(result.dtype(), &values.dtype().as_nullable());
    let mask = result.validity()?.execute_mask(result.len(), &mut ctx)?;
    assert!(mask.all_false());
    Ok(())
}

#[test]
fn packed_for_changes_dispatch() -> VortexResult<()> {
    let mut ctx = context();
    let child = BitPacked::encode(&buffer![0u32, 2, 4].into_array(), 3, &mut ctx)?;
    let frame = FoR::try_new(child.into_array(), Scalar::from(10u32))?;
    check(
        frame.into_array(),
        before_change(),
        [14u32, 10, 14],
        &mut ctx,
    )
}

#[test]
fn packed_for_with_deferred_validity_keeps_pushdown() -> VortexResult<()> {
    let mut ctx = context();
    let bitmap = BoolArray::from_iter([true, false]).take(buffer![0u8, 1, 0].into_array())?;
    let deltas = PrimitiveArray::new(buffer![0u32, 2, 4], Validity::Array(bitmap));
    let child = BitPacked::encode(&deltas.into_array(), 3, &mut ctx)?.into_array();
    assert!(child.depth_first_traversal().any(|a| a.is::<Dict>()));
    let frame = FoR::try_new(child, Scalar::from(10u32))?;
    check(frame.into_array(), true, [14u32, 10, 14], &mut ctx)
}

#[test]
fn packed_zigzag_and_packed_alp_keep_pushdown() -> VortexResult<()> {
    let mut ctx = context();
    let unsigned = BitPacked::encode(&buffer![0u32, 2, 4].into_array(), 3, &mut ctx)?;
    let zigzag = ZigZag::try_new(unsigned.into_array())?;
    check(zigzag.into_array(), true, [2i32, 0, 2], &mut ctx)?;

    let signed = BitPacked::encode(&buffer![0i32, 2, 4].into_array(), 3, &mut ctx)?;
    let alp = ALP::try_new(signed.into_array(), Exponents { e: 0, f: 0 }, None)?;
    check(alp.into_array(), true, [4f32, 0.0, 4.0], &mut ctx)
}

#[test]
fn valid_alprd_with_primitive_children_keeps_pushdown() -> VortexResult<()> {
    let rd = ALPRD::try_new(
        PType::F32.into(),
        buffer![0u16, 1, 1].into_array(),
        buffer![0x3f80u16, 0x4000],
        buffer![0u32, 0, 0].into_array(),
        16,
        None,
    )?;
    check(rd.into_array(), true, [2f32, 1.0, 2.0], &mut context())
}
