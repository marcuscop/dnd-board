# Rest timing review · 2026-12-29

Reconciled [rest_timing_source](rest-timing-source.md) against [098](../../docs/decisions/098-rest-timing.md) and the [core ledger](../core.json). The prior panel described interruptions but required the table to calculate recovery, extra hours and elapsed fuel. Resolve DM-confirmed stretches through the same recovery, grant and Hit Die decisions as completed rests.

- The implementer ran 47 focused cases, then 31 timing and Inspiration cases after fixes. All 13 targeted Chromium flows passed. The [browser case](../../tests/e2e/rest-timing.spec.ts) exercises participant selection, the one-hour threshold, immediate resumption, reload, subsequent interruption, both views and completion. Disable controls until the first timing snapshot arrives to prevent opening a stale panel.
- flame_review found that a reported interruption left automatic knockout rests active. Interrupt affected rests under 043. Reject participant selections on abandonment. The reviewer cleared 29 cases and then four label cases and a separate duplicate-name probe. Use identifiers to distinguish same-named participants and grant recipients in prompts and history.
- flame_checkpoint cleared all five campaign records with 51 signed and focused cases plus seven independent probes of migration, visibility, pending recovery, failed writes, retries and restart. See [timing tests](../../tests/test_rest_timing.py).

Keep automated trigger detection, overlapping timelines, the actual start and confirmation clock, watch and sleep accounting, exceptional rest rules and sequential Hit Die decisions open. No phase sign-off.
