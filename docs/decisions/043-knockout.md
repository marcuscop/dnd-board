# 043 · Melee knockout

Provisional · 2026-12-24 · [SRD 5.2.1 pp. 17–18, 184–185, 187–188](../../coverage/reviews/knockout-source.md)

Declare an ordinary weapon or damaging Unarmed Strike and choose a target in Quick action under [035](035-action-declarations.md). The expanded sheet and DM card drops use the same resolution. Once a melee hit would take the target from positive HP to zero, the attacker or controlling DM can knock the target out or accept ordinary damage. No additional action, roll or advance declaration. Resolve the decision before applying HP, death, concentration or mark changes. Support direct attacks against public player characters first. See [044](044-spell-knockout.md) for melee spell attacks and ordered damage. Keep assets and competing replacements open.

On knockout leave 1 HP, mark the new source of Unconscious, apply Prone and begin a Short Rest. Keep unrelated conditions on recovery. The table handles dropped items. Interrupt the rest on further damage, including damage absorbed by Temporary HP, or rolling Initiative. Fixed scores do not roll. Confirm an hour of downtime at the table with the existing party rest control. An interrupted rest grants nothing. An explicit later rest represents fresh downtime. Provisionally a later Short Rest alone does not clear an interrupted knockout. Leave table rolls, private rests and exceptional casting during incapacitation open.

Actual healing and successful [first aid](042-first-aid.md) at positive HP end the knockout early. Stop tracking the knockout’s rest on early recovery. The table can still finish the rest. HP corrections remain DM edits. At zero use [003](003-dying.md) for stabilization and death saves. Do not infer knockout from HP or conditions in an old save. A DM can clear Unconscious as a manual correction.

Revisit when individual rest timing or NPC classification is available. See [the API cases](../../tests/test_knockout.py) and [browser flow](../../tests/e2e/knockout.spec.ts). Requiring advance intent would lose the attacker’s choice after defenses change the outcome. The existing pending decision channel retains that choice without rerolling.
