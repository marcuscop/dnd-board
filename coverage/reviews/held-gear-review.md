# Held magic items · 2026-12-29

Reconciled the [Initiative inventory](initiative-gear-source.md) from b1d0a3c and [held-item addendum](held-gear-source.md) against [095](../../docs/decisions/095-held-gear.md) and [core ledger](../core.json). The existing Initiative feature list had no held sources. Bind the two new catalog entries to hand slots and apply their benefits to both rolled and passive Perception.

- [Backend](../../tests/test_held_gear.py) covers training, DM grants, wrong holder, wrong skill or ability, conflicting grips, quantity, active and passive cancellation, slot changes, condition changes, authorization, failed writes, retry and restart. [Chromium](../../tests/e2e/held-gear.spec.ts) checks a DM grant, two open sheets, two source labels, hand changes and reload. The implementer ran three browser flows and 91 focused tests, then all 16 held-item cases after the final guard.
- flame_review cleared 14 cases and independent probes after fixing an attunement that survived the attuned character’s death while another character held the rod. Return the updated grip in the condition response as well as the socket message and saved record.
- flame_checkpoint reproduced pending changes to Dead, Unconscious and lethal Exhaustion and a loss of grip missed on initial load. Guard the pending decisions and reconcile on room creation and load. All five signed records cleared after 61 final checks including twelve independent probes of initial load, cross-owner changes, private views and retry.

The checklist covers passive benefits. Leave donning and doffing costs, broader equipment drops, attunement actions, rod spells and aura open. The stone and Weapon of Warning require separate reviews. No item family or phase sign-off.
