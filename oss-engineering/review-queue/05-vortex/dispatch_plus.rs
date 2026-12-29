// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: Copyright the Vortex contributors

//! Copy to tests/v05_dispatch_plus.rs in the standalone #12071 probe crate.
//! Set V05_SIDE=base, v1 or after. Check the first rewrite, then execute the original Dict.

use vortex_alp::{ALP, Exponents};
use vortex_array::arrays::dict::DictArraySlotsExt;
use vortex_array::arrays::{Dict, Primitive, PrimitiveArray};
use vortex_array::dtype::NativePType;
use vortex_array::scalar::Scalar;
use vortex_array::validity::Validity;
use vortex_array::{ArrayRef, ExecutionCtx, IntoArray, VortexSessionExecute};
use vortex_buffer::Buffer;
use vortex_error::VortexResult;
use vortex_fastlanes::{BitPacked, FoR};
use vortex_session::VortexSession;
use vortex_zigzag::ZigZag;

const WIDTH: u8 = 11;
const SIZE: usize = 1 << WIDTH;

fn context() -> ExecutionCtx {
    let session = VortexSession::empty();
    vortex_fastlanes::initialize(&session);
    vortex_alp::initialize(&session);
    vortex_zigzag::initialize(&session);
    session.create_execution_ctx()
}

fn check<T: NativePType>(
    values: ArrayRef,
    expected: impl Fn(u16) -> T,
    ctx: &mut ExecutionCtx,
) -> VortexResult<()> {
    let side = std::env::var("V05_SIDE").expect("set V05_SIDE=base, v1 or after");
    assert_eq!(values.len(), SIZE);
    // All three wrappers store their encoded values in slot 0.
    let child = values.slots()[0].as_ref().unwrap();
    let mut deferred = 0;
    for n in [SIZE, SIZE + 1, 2 * SIZE + 1] {
        let keys: Buffer<u16> = (0..n).map(|i| ((i * 17 + 3) % SIZE) as u16).collect();
        for packed in [false, true] {
            for (kind, validity) in [
                ("nn", Validity::NonNullable),
                ("all-valid", Validity::AllValid),
                ("mixed", Validity::from_iter((0..n).map(|i| i % 13 != 5))),
            ] {
                let name = format!("{side} n={n} packed={packed} {kind}");
                let codes = PrimitiveArray::new(keys.clone(), validity).into_array();
                let codes = if packed {
                    BitPacked::encode(&codes, WIDTH, ctx)?.into_array()
                } else {
                    codes
                };
                assert_eq!(codes.is::<BitPacked>(), packed, "{name}");
                assert_eq!(codes.is::<Primitive>(), !packed, "{name}");
                assert_eq!(codes.dtype().is_nullable(), kind != "nn", "{name}");

                let take = values.take(codes.clone())?;
                let first = ctx.try_execute_parent(&take)?;
                let defer = match side.as_str() {
                    "base" => false,
                    "v1" => n > SIZE,
                    "after" => n > SIZE && !(packed && kind == "nn"),
                    _ => panic!("set V05_SIDE=base, v1 or after"),
                };
                assert_eq!(first.is_none(), defer, "{name}");
                if let Some(wrapper) = first {
                    assert_eq!(wrapper.encoding_id(), values.encoding_id(), "{name}");
                    let inner = wrapper.slots()[0].as_ref().unwrap().as_::<Dict>();
                    assert!(ArrayRef::ptr_eq(inner.codes(), &codes), "{name}");
                    assert!(ArrayRef::ptr_eq(inner.values(), child), "{name}");
                } else {
                    deferred += 1;
                }

                let result = take.execute::<PrimitiveArray>(ctx)?;
                assert_eq!(result.len(), n, "{name}");
                let dtype = values
                    .dtype()
                    .union_nullability(codes.dtype().nullability());
                assert_eq!(result.dtype(), &dtype, "{name}");
                let mask = result.validity()?.execute_mask(n, ctx)?;
                let output = result.as_slice::<T>();
                for (i, &k) in keys.iter().enumerate() {
                    let valid = kind != "mixed" || i % 13 != 5;
                    assert_eq!(mask.value(i), valid, "{name} validity at {i}");
                    if valid {
                        assert!(output[i].is_eq(expected(k)), "{name} value at {i}");
                    }
                }
            }
        }
    }
    eprintln!(
        "{side} {} cases=18 deferred={deferred}",
        values.encoding_id()
    );
    Ok(())
}

#[test]
fn zigzag_primitive_child() -> VortexResult<()> {
    let child = PrimitiveArray::from_iter(0..SIZE as u32);
    let values = ZigZag::try_new(child.into_array())?;
    check(
        values.into_array(),
        |k| {
            if k % 2 == 0 {
                i32::from(k / 2)
            } else {
                -1 - i32::from(k / 2)
            }
        },
        &mut context(),
    )
}

#[test]
fn alp_primitive_child() -> VortexResult<()> {
    let child = PrimitiveArray::from_iter(0..SIZE as i32);
    let values = ALP::try_new(child.into_array(), Exponents { e: 0, f: 0 }, None)?;
    check(values.into_array(), f32::from, &mut context())
}

#[test]
fn for_packed_deltas() -> VortexResult<()> {
    let mut ctx = context();
    let deltas = PrimitiveArray::from_iter(0..SIZE as u32).into_array();
    let packed = BitPacked::encode(&deltas, WIDTH, &mut ctx)?;
    let values = FoR::try_new(packed.into_array(), Scalar::from(100u32))?;
    check(values.into_array(), |k| 100 + u32::from(k), &mut ctx)
}
