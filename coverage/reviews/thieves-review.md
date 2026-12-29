# Thieves’ Tools · 2026-12-28

Compare the independent [thieves_source inventory](thieves-source.md) frozen in 51c3051 and [tool inventory](utilize-source.md) from 2dcfaa2 with [082](../../docs/decisions/082-thieves-tools.md), [Actions and timing](../core.json), [checks](../../tests/test_thieves.py), [stock](../../tests/test_inventory.py), [Help](../../tests/test_check_help.py) and [Chromium](../../tests/e2e/thieves.spec.ts).

The tool catalog offered both Dexterity DC 15 checks without validating a carried kit. Added the kit, free hand and public labels. The specific Lock and Manacles rules select Sleight of Hand. The general tool entry allows optional skills. Review distinguishes the two Fast Hands options. The DM confirms mundane access and whether general trap rules apply. Keep individual trap procedures, key use, magical effects, binding and escape checks, class grants and features separate.

The first 118 regressions passed. One new transfer setup attempted Give in initiative. Repeated it outside initiative under decision 004, retaining separate active turn and occupied hand probes. All 79 focused backend cases passed, including all 19 Thieves’ Tools cases. Chromium passed Manacles search from the card, a separate trap on the sheet, approval of both routes and the Help and prying regressions.

## Listed tool tasks

Reconciled the [catalog test](../../tests/test_d20_audit.py) against the tool inventory and decisions 071–082. Each of 58 tasks across 37 tools now rejects a missing item or omitted confirmation and records the final outcome. Shared Gaming Sets require explicit selection. See [Oil ignition](../../tests/test_utilize.py), [footwear](../../tests/test_footwear.py) and [temporary items](../../tests/test_tinkering.py) for separate persistent effects, consumption and expiry. Keep physical feasibility, private answers and off-board effects with the DM. The availability row covers the listed tasks. The broader outcomes row remains Partial pending individual review under 071–074, including unequipped footwear and other wearers under 073.

On 2026-12-28 flame_checkpoint cleared 91 regressions and fourteen independent probes covering skill routing, older equipment, unauthorized responses, Lucky, Inspiration, failed writes, retries and reload. All five Phase 1 fingerprints remained current. The general skill formatter capitalizes “Of” while the named Fast Hands option uses “of”. Both identify the same skill.

On 2026-12-28 flame_review compared the pinned SRD, both inventories, decision, ledger, UI and browser spec. The reviewer flagged the broader outcome claim and cleared the revised Partial entry. All 120 cases passed across Thieves’ Tools, the D20 audit, Utilize, inventory, Help, footwear and tinkering. Two additional probes verified the automatic skill on Manacles, Inspiration retry, Incapacitated denial, multiple skill rejection and separate Fast Hands and ordinary trap checks in one turn.
