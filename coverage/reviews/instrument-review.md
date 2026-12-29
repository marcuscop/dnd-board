# Musical Instruments · 2026-12-28

Compare the independent [instrument inventory](instrument-source.md) from instrument_source, frozen in ffc1435 on 2026-12-28, and the [tool inventory](utilize-source.md) from 2dcfaa2 with [081](../../docs/decisions/081-instruments.md), [Actions and timing](../core.json), [instrument tests](../../tests/test_instruments.py), [all tool checks](../../tests/test_d20_audit.py), [stock](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/instruments.spec.ts).

The catalog listed both checks without checking possession or familiarity. Added ten stock items and derived the tool weights and prices from them. Reused the carried tool and work requirements for both entry points. Covered separate proficiency, legacy gear, both sides of each DC, Performance Expertise, cancellation, Fast Hands, approval, transfer, failed checkpoints and reload. The existing Entertainer package is a compatibility case. Keep class grants, spell materials and rest features separate.

The 55 focused instrument cases and 83 related backend cases passed. Chromium covered a known tune by quick action, a missing instrument on the sheet, clearing the label and confirmations when switching tasks, improvisation and approval of both checks. The Gaming Set browser regression also passed.

On 2026-12-28 flame_checkpoint cleared 135 regressions and twelve independent probes including legacy instruments, direct play, both approval modes, Lucky, Heroic Inspiration, unauthorized responses, failed saves, retries and reload. All five Phase 1 fingerprints remained current.

On 2026-12-28 flame_review independently compared the pinned SRD, both inventories, ledger, decision, UI and browser spec. All 109 backend cases passed. Additional probes distinguished Pan Flute from Flute and covered Incapacitated denial, failed Fast Hands plus ordinary success in one turn and Inspiration recovery with a single final outcome.
