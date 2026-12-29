// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: Copyright the Vortex contributors

//! Local Dict execution probe for #12071. Each stdout row is a case and microseconds per take.
//! The unsuffixed case uses the checkout's normal dispatch. Its _staged companion decodes
//! the values to Primitive on every iteration before constructing the same Dict. Both include
//! fresh context creation, Dict construction, full Primitive execution and output destruction.
//! Input generation, encoding and comparison against the uncompressed inputs are untimed.
//!
//! The default codes are packed u16, uniform with replacement, with every 200th row null.
//! small_ cases have a 64-value dictionary. Cases ending in _valid have a nullable dtype
//! with no nulls. Cases ending in _dense use uncompressed non-nullable codes.
//! Cases ending in _both_nulls also have a null in the values table. FoR uses a
//! global i64 reference and packed deltas. Patched ALP has one outlier per 50 values.
//! The _nn cases use non-nullable packed codes, making block lookup eligible on Primitive values.

use std::hint::black_box;
use std::time::Instant;

use vortex_alp::ALPArrayExt;
use vortex_alp::alp_encode;
use vortex_alp::alp_rd_encode;
use vortex_array::ArrayRef;
use vortex_array::ExecutionCtx;
use vortex_array::IntoArray;
use vortex_array::VortexSessionExecute;
use vortex_array::aggregate_fn::session::AggregateFnSession;
use vortex_array::arrays::DictArray;
use vortex_array::arrays::PrimitiveArray;
use vortex_array::dtype::NativePType;
use vortex_array::memory::MemorySession;
use vortex_array::optimizer::kernels::KernelSession;
use vortex_array::scalar::Scalar;
use vortex_array::session::ArraySession;
use vortex_array::validity::Validity;
use vortex_buffer::Buffer;
use vortex_error::VortexResult;
use vortex_fastlanes::BitPacked;
use vortex_fastlanes::FoR;
use vortex_session::VortexSession;
use vortex_zigzag::zigzag_encode;

#[global_allocator]
static ALLOCATOR: mimalloc::MiMalloc = mimalloc::MiMalloc;

fn random_words(mut state: u64) -> impl Iterator<Item = u64> {
    std::iter::repeat_with(move || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        state
    })
}

struct Codes {
    original: PrimitiveArray,
    input: ArrayRef,
}

fn codes(
    keys: &Buffer<u16>,
    validity: Validity,
    width: u8,
    ctx: &mut ExecutionCtx,
) -> VortexResult<Codes> {
    let original = PrimitiveArray::new(keys.clone(), validity);
    let plain = original.clone().into_array();
    let input = if width == 0 {
        plain
    } else {
        BitPacked::encode(&plain, width, ctx)?.into_array()
    };
    Ok(Codes { original, input })
}

/// Check all rows using plain indexing, independently of dictionary execution and codecs.
fn check<T: NativePType>(
    name: &str,
    result: PrimitiveArray,
    keys: &PrimitiveArray,
    source: &PrimitiveArray,
    ctx: &mut ExecutionCtx,
) -> VortexResult<()> {
    let expected_type = source.dtype().union_nullability(keys.dtype().nullability());
    assert_eq!(result.dtype(), &expected_type, "{name}");
    assert_eq!(result.len(), keys.len(), "{name}");
    let key_mask = keys.validity()?.execute_mask(keys.len(), ctx)?;
    let value_mask = source.validity()?.execute_mask(source.len(), ctx)?;
    let mask = result.validity()?.execute_mask(result.len(), ctx)?;
    let original = source.as_slice::<T>();
    let output = result.as_slice::<T>();
    let validity = key_mask.iter().zip(mask.iter());
    for (row, (&code, (selected, actual))) in
        keys.as_slice::<u16>().iter().zip(validity).enumerate()
    {
        let index = usize::from(code);
        let valid = selected && value_mask.value(index);
        assert_eq!(actual, valid, "{name} validity at {row}");
        if valid {
            assert!(output[row].is_eq(original[index]), "{name} value at {row}");
        }
    }
    Ok(())
}

fn measure<T: NativePType>(
    session: &VortexSession,
    name: &str,
    keys: &Codes,
    source: &PrimitiveArray,
    encoded: &ArrayRef,
) -> VortexResult<()> {
    let run = |staged: bool| {
        let mut ctx = session.create_execution_ctx();
        let mut values = encoded.clone();
        if staged {
            values = values.execute::<PrimitiveArray>(&mut ctx)?.into_array();
        }
        DictArray::try_new(keys.input.clone(), values)?
            .into_array()
            .execute::<PrimitiveArray>(&mut ctx)
    };
    for staged in [false, true] {
        check::<T>(
            name,
            run(staged)?,
            &keys.original,
            source,
            &mut session.create_execution_ctx(),
        )?;
        for _ in 0..5 {
            drop(black_box(run(staged)?));
        }
    }

    const BATCHES: usize = 10;
    let (prefix, repeats) = if source.len() == 64 {
        ("small_", 240)
    } else {
        ("", 12)
    };
    let mut samples = [[0.0; BATCHES]; 2];
    for batch in 0..BATCHES {
        for staged in [batch % 2 == 1, batch % 2 == 0] {
            let start = Instant::now();
            for _ in 0..repeats {
                drop(black_box(run(staged)?));
            }
            let micros = start.elapsed().as_secs_f64() * 1e6 / repeats as f64;
            samples[usize::from(staged)][batch] = micros;
        }
    }
    for (suffix, mut times) in ["", "_staged"].into_iter().zip(samples) {
        times.sort_unstable_by(f64::total_cmp);
        let median = (times[BATCHES / 2 - 1] + times[BATCHES / 2]) / 2.0;
        println!("{prefix}{name}{suffix} {median:.6}");
    }
    Ok(())
}

fn main() -> VortexResult<()> {
    let session = VortexSession::empty()
        .with::<ArraySession>()
        .with::<KernelSession>()
        .with::<AggregateFnSession>()
        .with::<MemorySession>();
    vortex_fastlanes::initialize(&session);
    vortex_alp::initialize(&session);
    vortex_zigzag::initialize(&session);
    let mut ctx = session.create_execution_ctx();

    for (shape, rows, size) in [
        ("16x", 65_536, 4_096_usize),
        ("2x", 65_536, 32_768),
        ("plus1", 32_769, 32_768),
        ("equal", 32_768, 32_768),
        ("half", 16_384, 32_768),
        ("16x", 1_024, 64),
        ("plus1", 65, 64),
        ("equal", 64, 64),
    ] {
        let width = size.ilog2() as u8;
        let keys: Buffer<u16> = random_words(0x9e37_79b9_7f4a_7c15)
            .take(rows)
            .map(|x| (x % size as u64) as u16)
            .collect();
        let nullable = Validity::from_iter((0..rows).map(|i| i % 200 != 13));
        let packed = codes(&keys, nullable, width, &mut ctx)?;
        let permute = |i: usize| ((i * 7919) % size) as i64;
        let offsets = PrimitiveArray::from_iter((0..size).map(permute));
        let deltas =
            BitPacked::encode(&offsets.clone().into_array(), width, &mut ctx)?.into_array();
        let base = 1_000_000_i64;
        let values = PrimitiveArray::from_iter((0..size).map(|i| base + permute(i)));
        let frame = FoR::try_new(deltas.clone(), Scalar::from(base))?.into_array();
        measure::<i64>(&session, &format!("for_{shape}"), &packed, &values, &frame)?;

        let nn = codes(&keys, Validity::NonNullable, width, &mut ctx)?;
        measure::<i64>(&session, &format!("for_{shape}_nn"), &nn, &values, &frame)?;

        if shape == "16x" {
            measure::<i64>(
                &session,
                "primitive_control_nn",
                &nn,
                &values,
                &values.clone().into_array(),
            )?;
            let valid = codes(&keys, Validity::AllValid, width, &mut ctx)?;
            let dense = codes(&keys, Validity::NonNullable, 0, &mut ctx)?;
            measure::<i64>(&session, "for_16x_valid", &valid, &values, &frame)?;
            measure::<i64>(&session, "for_16x_dense", &dense, &values, &frame)?;
            measure::<i64>(&session, "bitpacked_control", &packed, &offsets, &deltas)?;
            measure::<i64>(
                &session,
                "primitive_control_dense",
                &dense,
                &values,
                &values.clone().into_array(),
            )?;
            let nullable = PrimitiveArray::from_option_iter(
                (0..size).map(|i| (i != 7).then_some(base + permute(i))),
            );
            let differences =
                PrimitiveArray::from_option_iter((0..size).map(|i| (i != 7).then_some(permute(i))));
            let child = BitPacked::encode(&differences.into_array(), width, &mut ctx)?;
            let encoded = FoR::try_new(child.into_array(), Scalar::from(base))?.into_array();
            measure::<i64>(&session, "for_16x_both_nulls", &packed, &nullable, &encoded)?;
        }

        if !matches!(shape, "16x" | "plus1") {
            continue;
        }
        let signed = PrimitiveArray::from_iter((0..size).map(|i| permute(i) - size as i64 / 2));
        let zigzag = zigzag_encode(signed.as_view())?.into_array();
        measure::<i64>(
            &session,
            &format!("zigzag_{shape}"),
            &packed,
            &signed,
            &zigzag,
        )?;

        measure::<i64>(
            &session,
            &format!("zigzag_{shape}_nn"),
            &nn,
            &signed,
            &zigzag,
        )?;

        let price = |i| permute(i) as f64 / 100.0;
        let prices = PrimitiveArray::from_iter((0..size).map(price));
        let alp = alp_encode(prices.as_view(), None, &mut ctx)?;
        assert!(alp.patches().is_none());
        let alp = alp.into_array();
        measure::<f64>(&session, &format!("alp_{shape}_nn"), &nn, &prices, &alp)?;
        measure::<f64>(&session, &format!("alp_{shape}"), &packed, &prices, &alp)?;

        let outliers = PrimitiveArray::from_iter((0..size).map(|i| {
            if i % 50 == 7 {
                (i + 1) as f64 * 1e100
            } else {
                price(i)
            }
        }));
        let patched = alp_encode(outliers.as_view(), None, &mut ctx)?;
        assert_eq!(
            patched.patches().map(|p| p.num_patches()),
            Some((7..size).step_by(50).count())
        );
        measure::<f64>(
            &session,
            &format!("alp_patched_{shape}"),
            &packed,
            &outliers,
            &patched.into_array(),
        )?;

        let floats = PrimitiveArray::from_iter(
            random_words(42)
                .take(size)
                .map(|x| (x >> 11) as f64 * 2f64.powi(-52) - 1.0),
        );
        let rd = alp_rd_encode(floats.as_view(), &mut ctx)?.into_array();
        measure::<f64>(&session, &format!("alprd_{shape}"), &packed, &floats, &rd)?;
    }
    Ok(())
}
