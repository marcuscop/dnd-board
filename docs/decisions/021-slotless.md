# 021 · Rituals and casting from worn items

Accepted for Phase 2 on 2026-12-21. [SRD 5.2.1 pp. 78, 104–105, 117, 120, 187, 206 and 226](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=105). See [the source inventory](../../coverage/reviews/slotless-source.md).

Comprehend Languages can come from an ordinary preparation, a ritual or a worn helm. Validate the source on each request. Only the ordinary slot payment uses the turn allowance. All three declare level 1+ spells, subject to decisions 009, 017 and 018. Removing the helm withdraws its control. The helm needs no components and offers no component-based Counterspell trigger.

For an Action ritual we count the initial Magic action plus 100 more at six seconds per round. Count a declaration once at the start, offer Counterspell then and end earlier concentration. Subsequent actions maintain that same casting. Skipping one, losing concentration or resting discards progress. Ending initiative preserves progress. Outside initiative the table confirms that the remaining time passed without interruption. This avoids requiring a hundred clicks outside combat. The table checks components and book access, interprets language and tracks the hour after completion.

Tests in tests/test_table_spells.py and tests/e2e/ritual.spec.ts cover payment, interruption and reload. Revisit when implementing other casting durations, inventory charges, spell effects with automated outcomes, component changes or a campaign clock.
