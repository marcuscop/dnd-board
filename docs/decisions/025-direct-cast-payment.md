# 025 · Payment for direct spells

Phase 2 · 2026-12-22 · [SRD 5.2.1 pp. 25–26, 71–72, 87–88, 104–105](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=26) · [Source inventory](../../coverage/reviews/cast-payment-source.md)

How can two slots of the same level fund independent castings? Extend [023](023-pact-spending.md) to direct spell controls and Hunter’s Mark. The caster chooses the payment separately from the preparation. Retain the source, casting ability and key on the roll. The server validates a Pact request against the preparation’s slot permission and the actual Pact rank. An empty pool cannot spend another resource. A feature use stays available when the caster chooses a slot.

Keep existing requests that specify only a level on ordinary slots. Offer ordinary levels first, then Pact Magic with its rank. A free grant still defaults to the free use. Require a new selection if an explicitly selected slot becomes unavailable. A player can select a remaining paid part even after the last slot is spent.

A level alone cannot distinguish simultaneous payments. Extend the activation key in [009](009-spell-sources.md) with a Pact flag that defaults to false for older saves. Each indexed part matches its preparation, effect, level, payment and choice. Quickening changes only the declaration. A later part uses the existing activation without another cost, preservation roll or interrupt window. Apply [017](017-spell-interruptions.md) and [018](018-quickened-spell.md) to the declaration. [020](020-hunters-mark.md) still governs moving or ending a mark.

Under [002](002-campaign-state.md), commit balances, concentration, remaining parts, turn usage and history before publishing the outcome. Preserve deferred decisions and the existing identical-answer retry for resumed saves and Inspiration.

See tests/test_cast_payment.py and tests/e2e/cast-payment.spec.ts. Revisit the payment key for additional independent pools. Separate controls of a multi-effect spell still need a shared casting model. Multiclass slot derivation and eligibility to prepare spells remain separate from choosing an existing payment.
