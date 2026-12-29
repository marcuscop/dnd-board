"""SRD pp. 185, 191. Natural sleep is independent of dying, spells and knockout."""
from dataclasses import replace

from dnd_board.application.character_state_service import clear_active_concentration
from dnd_board.application.protections import applicable
from dnd_board.character_sheet import ConditionType as C, condition_immunity_blocks
from dnd_board.rules.shared.condition_effects import unconscious_posture


def reconcile(room, normalize):
    """Upgrade older saves and apply posture before publishing a checkpoint."""
    configs = {normalize(m.id, f"player-{i}"): m.sheet
               for i, m in enumerate(room.party.members if room.party else [], 1)}
    for key in configs.keys() | room.condition_overrides.keys() | room.natural_sleep.keys():
        config = configs.get(key)
        original = room.condition_overrides.get(key, (config.conditions or []) if config else [])
        conditions = original
        if room.natural_sleep.get(key):
            if C.DEAD in conditions:
                room.natural_sleep = {k: v for k, v in room.natural_sleep.items() if k != key}
            elif C.UNCONSCIOUS not in conditions:
                conditions = [*conditions, C.UNCONSCIOUS]
        if C.UNCONSCIOUS not in conditions:
            continue
        immune = list(config.conditionImmunities or []) if config else []
        immune.extend(g.immunity for g in applicable(room, key).values())
        conditions = unconscious_posture(conditions, room.suppressed_conditions.get(key, []), immune)
        if conditions is not original:
            room.condition_overrides = {**room.condition_overrides, key: conditions}


def change(room, sheet, active, persistence):
    key = sheet.id
    if active == sheet.naturalSleep:
        raise ValueError("Sleep already changed. Refresh the sheet")
    conditions = list(sheet.conditions)
    if active:
        if (sheet.hp.current <= 0 or C.DEAD in conditions or C.UNCONSCIOUS in conditions
                or C.UNCONSCIOUS in sheet.suppressedConditions or condition_immunity_blocks(sheet, C.UNCONSCIOUS)):
            raise ValueError("Choose a conscious creature able to sleep")
        room.natural_sleep[key] = True
        conditions.append(C.UNCONSCIOUS)
        room.condition_overrides[key] = conditions
        clear_active_concentration(room, key, persistence)
        conditions = room.condition_overrides[key]
        label = "Natural sleep began"
    else:
        del room.natural_sleep[key]
        # Only the independent manual or magical source owns a duration.
        sources = [s for a in room.active_concentrations.values() for s in a.conditionSources
                   if s.targetSheetId == key and s.condition == C.UNCONSCIOUS]
        independent = C.UNCONSCIOUS in room.condition_durations.get(key, {})
        if sources:
            for source in sources:
                source.wasAlreadyActive = False
        elif not independent:
            if key in room.death_saves:
                room.death_saves[key] = replace(room.death_saves[key], addedUnconscious=True)
            elif key in room.knockouts:
                room.knockouts[key] = replace(room.knockouts[key], addedUnconscious=True)
            else:
                conditions = [c for c in conditions if c != C.UNCONSCIOUS]
        label = "Natural sleep ended"
        if C.UNCONSCIOUS in conditions:
            label += " · Still Unconscious"
    room.condition_overrides[key] = conditions
    persistence.persist_conditions(room.id, key, conditions)
    return label
