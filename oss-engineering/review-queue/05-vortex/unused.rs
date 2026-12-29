// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: Copyright the Vortex contributors

//! Integration tests for an expanding take over values with deferred row checks.
//! Use as tests/v05_unused.rs in the standalone probe crate.

use vortex_alp::ALP;
use vortex_alp::ALPRD;
use vortex_alp::Exponents;
use vortex_array::ArrayRef;
use vortex_array::ExecutionCtx;
use vortex_array::IntoArray;
use vortex_array::VortexSessionExecute;
use vortex_array::arrays::PrimitiveArray;
use vortex_array::dtype::NativePType;
use vortex_array::dtype::PType;
use vortex_array::scalar::Scalar;
use vortex_array::validity::Validity;
use vortex_buffer::buffer;
use vortex_error::VortexResult;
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

fn check_selection<T: NativePType>(
    values: ArrayRef,
    expected: T,
    message: &str,
) -> VortexResult<()> {
    let mut ctx = context();
    // Selecting the invalid second row must still fail.
    let error = values
        .take(buffer![0u8, 1, 0].into_array())?
        .execute::<PrimitiveArray>(&mut ctx)
        .expect_err("selected an invalid code");
    assert!(error.to_string().contains(message), "{error}");

    // The same number of output rows now refers only to the first valid row.
    let selected = values
        .take(buffer![0u8, 0, 0].into_array())?
        .execute::<PrimitiveArray>(&mut ctx)?;
    assert_eq!(selected.dtype(), values.dtype());
    let mask = selected
        .validity()?
        .execute_mask(selected.len(), &mut ctx)?;
    assert!(mask.all_true());
    assert_eq!(selected.as_slice::<T>(), &[expected; 3]);
    Ok(())
}

fn nested(values: ArrayRef) -> VortexResult<ArrayRef> {
    values.take(buffer![0u8, 9].into_array())
}

#[test]
fn zigzag_skips_unused_nested_code() -> VortexResult<()> {
    let values = ZigZag::try_new(nested(buffer![2u8].into_array())?)?;
    check_selection(values.into_array(), 1i8, "out of bounds")
}

#[test]
fn for_skips_unused_nested_code() -> VortexResult<()> {
    let values = FoR::try_new(nested(buffer![2u32].into_array())?, Scalar::from(10u32))?;
    check_selection(values.into_array(), 12u32, "out of bounds")
}

#[test]
fn alp_skips_unused_nested_code() -> VortexResult<()> {
    let values = ALP::try_new(
        nested(buffer![2i32].into_array())?,
        Exponents { e: 0, f: 0 },
        None,
    )?;
    check_selection(values.into_array(), 2f32, "out of bounds")
}

#[test]
fn alprd_skips_unused_left_parts_code() -> VortexResult<()> {
    let values = ALPRD::try_new(
        PType::F32.into(),
        buffer![0u16, 7].into_array(),
        buffer![0x3f80u16],
        buffer![0u32, 0].into_array(),
        16,
        None,
    )?;
    check_selection(values.into_array(), 1f32, "left-parts code 7")
}

#[test]
fn null_nested_code_may_hold_an_arbitrary_payload() -> VortexResult<()> {
    let mut ctx = context();
    let codes = PrimitiveArray::new(buffer![0u8, 9], Validity::from_iter([true, false]));
    let nested = buffer![2u8].into_array().take(codes.into_array())?;
    let values = ZigZag::try_new(nested)?;
    let result = values
        .take(buffer![0u8, 1, 0].into_array())?
        .execute::<PrimitiveArray>(&mut ctx)?;
    let valid = result.validity()?.execute_mask(result.len(), &mut ctx)?;
    assert_eq!(valid.iter().collect::<Vec<_>>(), [true, false, true]);
    assert_eq!(result.as_slice::<i8>()[0], 1);
    assert_eq!(result.as_slice::<i8>()[2], 1);
    Ok(())
}

#[test]
fn expanding_take_checks_only_valid_outer_codes() -> VortexResult<()> {
    let mut ctx = context();
    let values = ZigZag::try_new(buffer![2u8, 4].into_array())?.into_array();
    let payload = buffer![0u8, 9, 1];
    let masked = PrimitiveArray::new(payload.clone(), Validity::from_iter([true, false, true]));
    let result = values
        .take(masked.into_array())?
        .execute::<PrimitiveArray>(&mut ctx)?;
    assert_eq!(result.dtype(), &values.dtype().as_nullable());
    let mask = result.validity()?.execute_mask(result.len(), &mut ctx)?;
    assert_eq!(mask.iter().collect::<Vec<_>>(), [true, false, true]);
    let actual = result.as_slice::<i8>();
    assert_eq!([actual[0], actual[2]], [1, 2]);

    // Keep the same nullable dtype and payload. Only the validity of code 9 changes.
    let unmasked = PrimitiveArray::new(payload, Validity::AllValid);
    let error = values
        .take(unmasked.into_array())?
        .execute::<PrimitiveArray>(&mut ctx)
        .expect_err("the live outer code is out of range");
    assert!(error.to_string().contains("out of bounds"), "{error}");
    Ok(())
}
