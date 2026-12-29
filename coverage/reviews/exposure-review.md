# Deep and frigid water · 2026-12-27

Compare the [independent inventory](underwater-source.md) frozen in 7130e03 with SRD 5.2.1 p. 195, [060](../../docs/decisions/060-water-exposure.md), [Rests and time](../core.json), [API cases](../../tests/test_exposure.py) and [Chromium](../../tests/e2e/exposure.spec.ts).

- The time ledger lacked both hazards. Add distinct requirements for swimming, immersion and automatic success. Verify 100 and 101 feet, partial hours, repeated hours, Constitution score and every following minute. Check for a Swim Speed only on the deep water path. Check Cold resistance, immunity and natural adaptation only on the frigid path.
- Exercise the shared saving throw at exactly DC 10, with Exhaustion, voluntary failure, Inspiration and Lucky. Keep previously recorded minutes through a restart before settlement. Exercise both clocks, temporary suffocation levels, death, immunity and independent resets. The browser follows both the DM and player.
- All three requirements remain Partial. The table declares time and orders simultaneous hazards. Exclude assets until creature eligibility can be established.

On 2026-12-27 flame_review found that two levels of Exhaustion collapsed to one on a class-level change. Preserve the runtime count through progression. Cover both continuing exposure and exposure that ended before the change.

The gameplay reviewer cleared the fix after 37 exposure and breathing cases. Independent probes verified class changes, an unauthorized answer, a chained save with Inspiration and Lucky ending exactly at DC 10 and the following turn’s separate suffocation penalty.

On 2026-12-27 flame_checkpoint cleared all five affected Phase 1 records after 31 signed cases, 17 exposure cases and five independent probes. Verified private prompts, restart, rollback, retry, stale and replayed requests, lethal exposure and concentration, legacy saves, class changes and rest.
