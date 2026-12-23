# 031 · Dash grants and Disengage timing

Phase 2 · 2026-12-22 · Provisional timing of Speed changes

How should a Dash behave if Speed changes later in the turn? The English SRD 5.2.1 pp. 180 and 188 specify a speed choice for each Dash and a grant equal to that modified speed. They give no explicit instruction to revise earlier grants. Record the mode and amount when paid, so a later change affects subsequent choices and leaves the earlier history intact. Revisit recalculation if an official clarification covers this sequence. Zero Speed still blocks movement using that speed.

Campaigns can author special speeds on a party member’s sheet as a list of MovementRate entries under specialSpeeds. Use one positive base value per available Burrow, Climb, Fly or Swim mode. Apply modeled temporary Speed adjustments to each. Dash adds movement without changing Speed. Each grant and Disengage expire at turn end, removal or encounter end. Existing campaigns default to no special speeds or grants. Outside initiative the table tracks these actions.

Follow [decision 001](001-geography.md). The table deducts prior movement, costs and terrain, including when switching modes. Keep individual grants visible for mixed movement. The displayed sum records movement gained, without calculating remaining distance or assigning it across modes.

The DM can check each ordinary departure immediately before it happens. The check uses current Disengage and the DM’s facts about reach, movement cost and sight. A correction replaces the displayed result. Checks have no durable effects. Handle specific exceptions, attacker eligibility, Reaction payment and the interrupting attack at the table until the Reaction workflow covers them. See tests/test_movement_actions.py and tests/e2e/movement.spec.ts.
