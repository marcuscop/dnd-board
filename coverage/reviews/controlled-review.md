# Controlled mounts · 2026-12-26

Compare [the independent inventory](mount-source.md) frozen in 1e43f80 with [decision 056](../../docs/decisions/056-controlled-mounts.md), [independent riding](ride-review.md), [the ledger](../core.json), [API cases](../../tests/test_controlled_mounts.py) and [Chromium](../../tests/e2e/controlled-mounts.spec.ts).

- Confirm eligibility and training, pay rider movement, keep independent initiative for restoration and combine the queue entry. Exercise control after a prior turn, repeated mounting, competing controllers, roster edits, forced movement, knockdown and release.
- Check rider and mount costs separately. Verify that only Dash, Disengage and Dodge can use the directed Action. Check departure and Dodge on the creature taking the action. Recheck the active link on approval. Chromium exercises card targeting, travel, Dash, reload and Dodge on the next shared turn.
- Keep equipment, mounted Lance use, special steeds, private assets and simultaneous ordering exceptions separate. The table confirms training, placement and the triggers in 055. No phase sign-off.

Checkpoint review found that a directed travel response exposed pending roll details to the rider. Return only pending status and leave the decision to the owner or DM. After release, preserve the end of each mount’s turn, including missed rituals and effect expiry. Inspect transient boundary events before reloading the durable state.

Gameplay review found that a mount could lose its death saves and turn-start protections on shared turns. Allow one death save per turn under the mount’s own authority and checkpoint the roll. Key start processing by turn and participant, including Heroism grants and concentration duration.

On 2026-12-26 flame_checkpoint cleared the five affected Phase 1 records after 31 signed cases, 25 controlled mount tests, 32 Heroism tests, 12 encounter ordering tests and nine independent probes. The probes covered private responses, released turn ends, multiple effect expiries, interrupted choices, restart and missed rituals. Dual Heroism decisions preserved authority and the prior save through the pending choices. A failed write followed by retry reduced the duration once.

On 2026-12-26 flame_review cleared decisions 055–056 and the linked ledger entries after 50 riding cases across runs. Independent probes verified a shared death save, denial of Action Surge and separate temporary HP replacement decisions. The implementer ran the Chromium flows.
