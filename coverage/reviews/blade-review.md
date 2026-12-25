# Pact of the Blade review · 2026-12-22

**blade_source** froze [BL-01–16](blade-source.md) at dd3efb4. Codex compared it with [PACT-01–03 and PACT-07–11](pact-source.md), the action checks in core.json, the equipment definitions and decision 023.

- BL-01–05 and BL-12–13 split the old activation row into selection, action cost, conjuration, touch and eligibility. The catalog lacked 16 melee forms. Compare the 28 projected names against the independent list and exercise each across reload. Do not infer eligibility from a magic item name. Touch accepts authored individual weapons across party members. The general magic catalog, nonparty objects, full ranged definitions and invocation progression remain open.
- BL-06–08 expand the proficiency and focus row. Separate the equipped instance, component reminder, per-attack substitutions and ordinary weapon properties. Keep component checks, transformed and extra attacks, independent custom riders, mounted Lance and Loading open.
- BL-09–11 split the earlier lifecycle check. Distinguish ending a bond from removing an item or losing attunement. Only separation requires a DM ruling. Keep the general attunement lifecycle open. Decision 024 records the interpretation of hands, identity and replacement.
- BL-14 maps back to the existing Smite checks. The prior checklist also requires slot identity, independent casting limits and ordering, which remain under decision 023. A thrown conjuration can trigger the benefit and the extra Force damage stays separate. BL-15–16 need independent grants and attack limits. They are separate missing checks.
- Decision 002 adds failed writes and resumed choices beyond the printed rules. See tests/test_weapon_bonds.py for live state, disk, notifications, retry and reload. The browser exercises conjuring, changing attack mode, touching a bow and DM separation.

## Independent review

**blade_review** reread the source and compared the inventories with the live handlers. The first implementation allowed attacking with a two-handed weapon held in one hand, left item effects after removal, hid spell options and missed failed attack writes. Validate grip, share the unequip cleanup, retain the original spell controls and checkpoint attacks and resolutions. A second pass found missing damage choices for an Intelligence attack. Keep the native ability and offer all damage types. Tests also caught a stale fixture reference after rollback and a missing exhaustion notification. Refresh sheet state after successful condition and exhaustion changes.

**review** reproduced an exhaustion write failure through an uppercase sheet ID that bypassed protection. Normalize sheet, target, roll and prompt IDs consistently before selecting the checkpoint. Independent probes covered mixed-case sheet and roll IDs and attacker-only resolution. The signed Phase 1 records cover shared campaign state. The Phase 2 action inventory stays open.

On recheck, **blade_review** passed all 29 bond tests, verified the Heavy ranged threshold and reviewed the corrected replacement row and source references. **review** confirmed both death and exhaustion retries save and notify once and return the updated sheet. All 31 signed cases passed before renewing the five digests. Codex reran the signed audit, dashboard validation and 44 browser flows. No Phase 2 record was signed.

## Catalog regression · 2026-12-22

[CI on ee90ba8](https://github.com/marcuscop/dnd-board/actions/runs/51138131417) caught a second independent inventory in tests/test_catalog_attacks.py that still expected 16 weapons. Codex reproduced the failure and expanded the explicit expected sets to 28 melee and four ranged entries. Keep the exact catalog comparison and exercise generated and authored modes for each. **blade_review** checked training, Finesse, Thrown and grip against the source and passed all 68 cases. The Lance assumes an unmounted wielder. Include this file when changing the catalog.
