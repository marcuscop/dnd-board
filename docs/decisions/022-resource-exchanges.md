# 022 · Resource exchanges

Accepted for Font of Magic on 2026-12-22. [SRD 5.2.1 pp. 65–67, 104–105](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=66). See [source inventory](../../coverage/reviews/noncasting-source.md) and [018](018-quickened-spell.md).

A typed exchange specifies the payment, reward, activation and any capacity lasting until a Long Rest. Only the server chooses the quantities. Recheck availability at submission and save both balances, activation and history together. Route payment through the noncasting resource path. Declaring a spell here would incorrectly offer Counterspell, trigger Spell Recall and restrict Quickened Spell.

Grant Font at Sorcerer level 2 even when Metamagic choices are pending. Existing authored pools take precedence. A conversion needs no action and can repeat while points are missing. Show the actual gain when the cap truncates it. At full capacity omit the zero-benefit option. Without a specified trigger the table determines the timing of a no-action exchange, including on another turn. Do not interrupt a pending resolution.

Creation costs a Bonus Action and can increase a full pool. Keep the temporary increase separately from the balance so spending and reloading cannot recreate the slot. Short Rests preserve it. At Long Rest completion remove temporary capacity before recovering ordinary slots. Follow the existing reset of resource balances when rebuilding a character or changing progression.

Tests live in tests/test_font.py and tests/e2e/font.spec.ts. Revisit for alternate slot pools, missing authored slot levels, separate Pact Magic, recovery of individual slots or a different progression reset policy. Sorcerous Restoration is a separate feature.
