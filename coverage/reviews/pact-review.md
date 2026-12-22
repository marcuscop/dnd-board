# Pact Magic and on-hit expenditure · 2026-12-22

The independent **source** pass in [102aecb](pact-source.md) extends the [noncasting inventory](noncasting-source.md). Codex compared both with the actions and timing, rest, and casting rows in core.json. No duplicate invocation or Pact pool was registered. A spell list, a feat prerequisite label and a Warlock class enum do not grant invocations or slots.

- PACT-04–06 reconcile with shared turn limits, Font, Short and Long Rest recovery and Spell Recall. The old ledger omitted separate capacity thresholds, reciprocal casting, and the prohibition on creating Pact capacity with points. Test equal-level pools so a level-only lookup cannot pass. Preparation limits, Magical Cunning, Eldritch Master and Arcanum require separate class evidence.
- PACT-01–03 expand the prerequisite row. Selection, replacement, bond creation, ownership, expiry and per-attack choices are distinct from verifying one already bonded weapon. Conjured and touched magic weapons have different restrictions.
- PACT-07–11 correspond to the existing hit, payment, damage, Prone and combined Smite rows. Add the distinction between a weapon hit and a focus, hit reversal, optional Prone independent of damage, and simultaneous ordering. Extra attacks and Lifedrinker are independent grants. Retain the separate movement, attack disadvantage and table-distance requirements for Prone.
- The earlier ledger also requires interruption and Quickening checks under decisions 017–019. These apply to a simultaneous spell. They cannot turn an invocation expenditure into a spell declaration.

## Independent review · 2026-12-22

**pactreview** reread the source, compared both inventories and tested the live paths. The initial review found that a standalone Pact-paid Divine Smite bypassed rollback, a successful save after Counterspell left a stale execution on retry, and Sorcerer 1 lacked its ordinary slots. The revised handlers include standalone hit spells and interruptions, reacquire the execution, and determine ordinary slots independently of Metamagic. The reviewer also identified the importance of order when a spell can preserve the final Pact slot. The sheet now offers the spell first and refreshes the payer before offering a second benefit. The reviewer passed 58 focused cases and verified the reverse last-slot order and cross-payment separately.

**review** reproduced a failed damage Inspiration checkpoint that left a spent generator. Retain the unpublished result for an identical decision retry. Include the current board and token counter when saving that result. The reviewer reran both damage Inspiration cases, verified the token counter across retry and reload and cleared the five Phase 1 records after 31 signed cases passed.

Codex also checked Quickening in both orders and Spell Recall isolation with a ranged bond. The browser cases cover conversion, explicit casting source and the two hit prompts. The first full run exposed a test race when the first prompt mentioned Divine Smite. Wait for the second prompt's payment control before observing its response. All 43 flows passed on rerun.

The reviewed scope uses authored invocations and a current bond. Keep general slot selectors, weapon acquisition, expiry, ability and damage choices, unknown-size adjudication and the remaining class requirements open. No phase sign-off.
