# 035 · Player declarations and DM review

Phase 2 · 2026-12-22 · DM choice accepted. Defaults and queue lifetime provisional.

How should a player express intent and select several creatures without coordinates? Keep sheet controls and draggable rolls for improvisation. Offer search and clickable targets in the same workflow. Typed names are optional shortcuts. Both clients use the same server actions. This keeps action costs and responses consistent as the catalog grows.

## Authority

The DM chooses automatic play, review of targeted actions or review of all supported actions. Existing and new campaigns start in automatic mode. The choice applies to future requests. Pending requests keep their review requirement. A required distance or sight ruling on a selected attack still pauses automatic play. Follow [001](001-geography.md) for range, clear paths, origin, area membership, sight and cover.

The owner and DM see the proposal. The DM can decline, or change recipients of a direct weapon or spell roll within the actor's visible set. A player may withdraw. Approval rechecks ownership, turn and the submitted operation through the original handler. It starts ordinary play, including any legal interruption. Only that handler may spend resources. A declined proposal creates no game event.

## Scope and recovery

- Review applies to registered actions in server.ACTION_KINDS. Targeted review includes direct attacks, damage and targeted spell rolls even when left for dragging. It also includes specialized mark, protection, area and unarmed operations. Those keep their own target controls. Decline and resubmit to change those choices.
- Full review additionally includes ability checks, standalone saves, feature rolls, exchanges, table spells, movement actions, Dodge, bonds and Ready. Responses, ending effects, death saves, free dice, equipment and administration stay direct. Review is a table workflow under the existing player-key trust model.
- Keep one pending proposal per actor. Expire it on turn change or room restore. Persist only policy and committed gameplay. Revisit queue persistence before asynchronous campaigns. Revisit the automatic default after playtesting. Favorites and recent actions stay in the browser.
- One accepted area roll serves all selected creatures in order. Pause for each individual save or reaction. If no targets were selected, retain the existing roll workflow. A fixed manual save result cannot stand in for individual saves on this path.

See [source inventory](../../coverage/reviews/declaration-source.md), [regressions](../../tests/test_declarations.py) and [two-browser scenario](../../tests/e2e/action-review.spec.ts). Add new actions to the registry and test their policy, targeting and interrupt behavior when introducing them.

## Sheet overview · 2026-12-25

Type on a character card to filter actions. Keep the action beside the cards on wide screens and below them on narrow screens. The card highlight and the action’s target controls reflect the same choice. Clicking a target never submits a declaration. Confirm separately in the action panel. Allocate repeated projectiles in order and retain the per-projectile selectors for corrections. The expanded sheet stays in a dialog with its own quick action picker.

Put policy, creation and level adjustments in Settings. Keep live proposals and rulings visible outside Settings. Players see trade controls only while the NPC has trading open. The DM retains access to reopen trading. These controls use the existing authorization, visibility and resolution rules.

Keep matching actions in a dropdown without resizing the card. Dim the background when choosing action targets or encounter participants. A new encounter starts with the current scene selection. Editing starts with the current queue. The DM can clear the list, toggle participants and reorder them before committing one encounter. Keep Logs and History together at the bottom of the overview. Manage HP remains a DM control on the individual sheet.

Use an hourglass for encounter setup and editing. Place Refresh beside the History tab and give Logs and History the same height and text size. Use a shield for saves, crossed swords for attacks and a burst for damage. Show green Success or red Failure only for known test outcomes.

Show up to two recent resolved rolls on the acting character’s card. Keep them read-only. List target names beside shared damage dice. Show each save outcome on the saving creature’s own card and keep the full resolution in Logs. Clearing these cards dismisses them for the current room and viewer in that browser tab. Logs and History remain available.

Use one centered modal for pending saving throws, knockout choices, Heroic Inspiration decisions and interruptions on the board and sheets. Only show choices already visible to the viewer. Block background play until the server clears the last choice. Escape and backdrop clicks leave it pending. Reconcile failed replies with the room, since another responder may have answered. Leave routine action approvals and rest grants in their existing panels.

Keep an attack and its damage together as one action. Show the final attack roll and Hit, Critical hit or Miss first, then a separate die and calculation for each resolved damage component. Derive these rows from the server’s final attack outcome and executed effects. A missed attack can still trigger another effect. Display the target’s net HP loss, including temporary HP, separately from rolled damage. Keep saving throw results on the creature that made the save. The presentation does not spend another action, reroll damage or allow applying it twice.
