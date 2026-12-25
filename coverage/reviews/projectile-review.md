# Ready Fire Bolt and Magic Missile · 2026-12-23

[Source inventory](projectile-source.md) frozen at 5c1d935. [Decision 036](../../docs/decisions/036-readied-projectiles.md) extends the existing Ready timing and selected targets. Evidence lives in tests/test_projectiles.py and tests/e2e/projectiles.spec.ts.

## Reconciliation

The existing held-source item 14 grouped these spells under instantaneous examples. The action ledger covered casting costs and paid multipart actions but left readied allocation and specialized targeting open. Keep existing direct casting tests separate. The new rows cover the following paths.

- Items 1–5 use the shared declaration, action, Concentration and response checks from 034. Check test_review, test_interrupt and test_checkpoint. Fire Bolt rejects slot requests. Magic Missile spends the selected payment at declaration. Counterspell can prevent the hold. Existing held spell tests cover other concentration loss and preparation changes.
- Items 6–9 use one selected public creature for Fire Bolt. See test_bolt, test_scaling and test_sight. The DM resolves a close critical or Dodge sight ruling on release. Range, geometry and perception stay at the table. Object targeting, ignition and situational adjustments remain open.
- Items 10–11 require a complete allocation before rolling. Repeated recipients are legal. The shared selection loop retains independent rolls and recipients across decisions. Check test_darts, test_checkpoint, test_concentration and test_zero_hp. Per-dart damage, Concentration and death save failures are provisional under 036.
- Items 12–14 are partial. See test_resistance and the Shield case in test_checkpoint. An existing Shield cancels only darts assigned to that defender. New Shield offers, automatic duration, Brooch, Globe and reflection remain open.

## Discoverability and review

The sheet and quick bar share Ready and Release controls. Both retain the original casting source. The player chooses recipients in the release control. Full review pauses the declaration before any payment. Releases use 035’s direct Reaction rule. The browser scenario selects an upcast, advances the turn, reloads, splits the last dart and requires fresh confirmation before applying damage.

On 2026-12-23 proj_review independently compared the SRD, both inventories, the ledger and gameplay, and passed all 20 focused cases. proj_checkpoint passed the same 20 and all 31 signed cases. Additional probes checked trigger privacy, Shield summaries and failed writes during invisibility removal. The implementer ran the browser suite. Each reviewer recommended a stronger assertion. The sight case now distinguishes the two d20 results, and the last Concentration decision verifies the live selection after a failed write. Phase 2 remains open.

CI on 3e4ff21 timed out waiting for the casting cost picker after an early Enter. Sheet data and encounter state arrive separately. The revised browser test opens search before starting initiative, verifies Ready appears with the turn and waits for the intended option to be selected before pressing Enter. proj_review checked the revised evidence. All 57 browser cases passed locally with two workers.
