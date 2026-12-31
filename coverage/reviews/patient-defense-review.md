# Patient Defense · 2026-12-31

Reconciled the [source inventory](patient-defense-source.md) with [124](../../docs/decisions/124-patient-defense.md), the [core ledger](../core.json), [backend evidence](../../tests/test_patient_defense.py) and [player and DM flow](../../tests/e2e/patient-defense.spec.ts).

- patient124_source read SRD 5.2.1 independently. Both movement and Dodge had open rows for Patient Defense. Replaced the overlap with separate eligibility, turn, payment, duration, temporary HP, recovery and approval checks. Retained the existing shared Focus recovery, Dodge sight, Dexterity saves, damage absorption and movement evidence.
- The implementer ran 127 focused cases including the dashboard after the signed review. Checked both Quick Search options, the combined action’s review label, Focus balance and disabled sheet action in Chromium. A multiclass Monk with a rapier still uses the Monk die. Restrained ends Dodge independently. Rest checks retain the rolled HP through Short Rest and remove it at Long Rest.
- patient124_checkpoint cleared five affected Phase 1 records with 33 signed cases, 18 linked tests and 23 probes. Confirmed privacy, restart, same-room retry, delayed Inspiration and temporary HP decisions. Direct Inspiration sends one sheet update. Approval followed by Inspiration sends the same sheet twice through the shared review and decision handlers. Only one roll and payment occur.
- patient124_review checked 142 related cases and 16 probes including Cunning Action contention, movement, prior Dodge, sight and saves, equal temporary HP, approval and changed Focus. All 43 cases passed in the final rerun of Patient Defense and optional recovery.

Keep the provisional Dodge loss rule in 030 and the manual clock outside initiative. Step of the Wind, its passenger benefit, Fleet Step and Slow remain separate. Phase 2 remains open.
