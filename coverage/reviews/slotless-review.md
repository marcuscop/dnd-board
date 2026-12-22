# Phase 2 casting review · 2026-12-21

Source auditor **source** preserved the [first pass](slotless-source.md) at ecbc2a6 before reconciliation. Implementer **Codex** compared it with [Actions and combat](actions-combat-source.md), especially the spell slot exceptions and Magic entries.

Both inventories exclude ritual and item casts by default. The earlier combined row did not identify how the casting was authorized. Split it in core.json by payment, eligibility, interruptions and item overrides. Retain the existing longer-casting rows for maintaining and losing concentration. The earlier inventory also covers cantrips, free grants, higher slots, Quickened Spell and noncasting expenditure. Their separate entries remain in place.

The first pass adds Ritual Adept, item defaults, the ring, scrolls and Thief. Page 206 adds the ability choice and fallback. The helm on p. 226 and spell on p. 117 exercise the default case without charges. See [decision 021](../../docs/decisions/021-slotless.md). The ledger leaves other durations, item variants and table constraints open.

Independent reviewer **review** on 2026-12-21 checked the source, both inventories, declaration and payment paths, persistence and client. All 10 initial casting cases passed. The reviewer requested clearer material and hearing requirements. Added the specific component and hearing constraints to the spell definition and browser test. Ritual Adept now supplies a typed feature grant. Added final-turn and failed HP correction checks.

Independent reviewer **checkpoints** on 2026-12-21 reviewed the server and persistence changes against decisions 002 and 004. All 48 requirements in the five signed Phase 1 records remained valid. All 31 cases from 29 distinct linked nodes passed before renewing the digests. The reviewer also verified the initial ten casting cases.

On 2026-12-22 **review** checked the revised controls and grant, reran all 12 casting cases and found no remaining blocker for the representative allowance rows. The implementer separately ran all 40 browser cases. A final ledger check restored the unrelated Bonus Action and Reaction entry to Unverified and linked the missed-action and restart evidence to the longer-casting entries.
