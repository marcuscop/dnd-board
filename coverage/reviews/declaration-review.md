# Action declarations · 2026-12-22

[Independent inventory](declaration-source.md) frozen at 1357e2f. See [decision 035](../../docs/decisions/035-action-declarations.md) for product choices and [tests](../../tests/test_declarations.py).

- The independent reviewer checked SRD 5.2.1 and the implementation. Ability checks use the existing ability, proficiency and DC controls. The player can explain intent for review. The DM can decline and request a different check. An inline DC editor remains outside this slice.
- Direct weapon and spell attacks use a single selected creature. Cure Wounds exercises single-recipient healing. The table determines range, sight, cover, clear path and area membership. Healing Word, alternate choices, object targeting and multipart releases need their own family audits.
- Fireball exercises shared damage, individual saves, voluntary failure, interruption and restart. The reviewer reproduced an unsafe manual save override. Selected recipients now reject a fixed result, including targets added by the DM. See test_manual_save_cannot_override_selected_targets and test_spell_interrupt.py::test_review_before_counterspell.
- Review also identified omitted intent on checks and features, incomplete labels, inaccessible DM targets, grapple release routing and missing spatial reminders. Corrected these and added owner-only decision feedback. Browser coverage includes search, favorites, sheet routing, automatic resolution and two sessions with DM correction.
- Independent verification passed all 31 linked Phase 1 cases and 14 declaration and interruption cases. The reviewer repeated the strengthened write failure tests, inspected the shared state changes and checked feedback privacy and rollback. Only policy joins the saved runtime. Proposals, feedback and active selections stay local to the live room.

The Actions and timing batch remains open. The existing action inventory and held-source item 14 still apply.
