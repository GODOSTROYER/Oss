// Audit only. Append to utils/word_cache.rs in a disposable tree.
#[test]
fn spill_churn_trace() {
    let mut bytes = Vec::new();
    for slots in [1, 7, 16, 33, 64, 127, 256] {
        let mut cache = WordCache::new(slots);
        let budget = cache.spilled_budget;
        let mut hits = 0;
        let mut excess = 0;
        let mut max_waste = 0;
        let mut ceiling = budget;
        let mut wraps = 0;
        cache.spilled_generation = u32::MAX - 32;
        let mut state = 2927_u32;
        for step in 0..4096 {
            // Repeat one input every fourth step. Other probes mix hot keys and window churn.
            if step % 4 != 3 {
                state = state.wrapping_mul(1664525).wrapping_add(1013904223);
            }
            let key = (state >> 24) as usize;
            let word = format!("word-{key}");
            let count = match key % 16 {
                i @ 0..=4 => i,
                5 => budget / 4,
                6 => 3 * budget / 4,
                7 => budget,
                8 => budget + 1,
                9 => budget * 2,
                10 => budget - 1,
                _ => key + 4,
            };
            let ids = (0..count).map(|j| (key as u32) << 16 | j as u32);
            let previous = cache.spilled_generation;
            match cache.lookup(word.as_bytes()) {
                Lookup::Hit(found) => {
                    assert!(found.iter().copied().eq(ids.clone()));
                    hits += 1;
                    bytes.push(1);
                }
                Lookup::Miss(at) => {
                    cache.insert(at, ids.clone());
                    bytes.push(0);
                }
            }
            match cache.lookup(word.as_bytes()) {
                Lookup::Hit(found) => assert!(found.iter().copied().eq(ids)),
                Lookup::Miss(_) => panic!("lost {word} at {step}"),
            }
            if cache.spilled_generation < previous {
                wraps += 1;
            }
            let live = cache.spilled_buffer.len();
            bytes.extend(cache.spilled_generation.to_le_bytes());
            bytes.extend((live as u32).to_le_bytes());
            // A run of oversized words may keep its largest allocation. The next
            // ordinary spill must bring capacity back within the budget.
            ceiling = if live <= budget {
                budget
            } else {
                ceiling.max(live)
            };
            let waste = cache.spilled_buffer.capacity().saturating_sub(ceiling);
            excess += usize::from(waste > 0);
            max_waste = max_waste.max(waste);
        }
        assert_eq!(wraps, 1);
        println!(
            "slots={slots} budget={budget} hits={hits} excess={excess} max_excess_ids={max_waste}"
        );
        if std::env::var_os("REQUIRE_BOUND").is_some() {
            assert_eq!(excess, 0);
        }
    }
    std::fs::write(std::env::var_os("SPILL_TRACE").unwrap(), bytes).unwrap();
}
