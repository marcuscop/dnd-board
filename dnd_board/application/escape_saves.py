"""Sight-dependent saves for a single applicable compulsory movement source."""
from dnd_board.application.action_service import log_dice, resolve_saving_throw
from dnd_board.application.character_state_service import clear_active_concentration, update_condition_state
from dnd_board.application.encounter_service import EncounterServiceError
from dnd_board.rules.spells import spell_entry


def applicable(room, actor):
    # Equal compulsory movement effects use the higher DC, then the more recent casting.
    candidates = []
    for active in room.active_concentrations.values():
        grant = active.movementSpell
        if not grant or not grant.compelledCondition or not grant.castId or grant.saveDc is None:
            continue
        if not any(s.targetSheetId == actor and s.condition == grant.compelledCondition
                   for s in active.conditionSources):
            continue
        spell = spell_entry(active.spellId)
        if spell and spell.mechanics and spell.mechanics.repeatSaveWithoutSight:
            candidates.append(active)
    return max(candidates, key=lambda a: (a.movementSpell.saveDc, a.movementSpell.startedAt), default=None)


def release(room, sheet, active, persistence):
    condition = active.movementSpell.compelledCondition
    source = next(s for s in active.conditionSources
                  if s.targetSheetId == sheet.id and s.condition == condition)
    active.conditionSources.remove(source)
    other = any(s.targetSheetId == sheet.id and s.condition == condition
                for casting in room.active_concentrations.values() for s in casting.conditionSources)
    if not other and not source.wasAlreadyActive:
        update_condition_state(room, sheet, condition, False, persistence)
    if not active.conditionSources:
        clear_active_concentration(room, active.casterSheetId, persistence)


async def resolve(room, player, sheet, cast_id, operations):
    active = applicable(room, sheet.id)
    if not active or active.movementSpell.castId != cast_id:
        raise EncounterServiceError(409, "The applicable casting changed")
    grant = active.movementSpell
    ability = spell_entry(active.spellId).mechanics.repeatSaveWithoutSight

    async def commit(roll):
        # Look up the live source again after a paused decision or restored checkpoint.
        current = applicable(room, sheet.id)
        if not current or current.movementSpell.castId != cast_id:
            raise EncounterServiceError(409, "The applicable casting changed")
        if roll.testSucceeded:
            release(room, sheet, current, operations.state_persistence)
            roll.label += " · This casting ends on you"
        return await log_dice(room, roll, operations)

    return await resolve_saving_throw(
        room, player, sheet, operations, grant.saveDc, f"{active.spellName} · End turn", commit,
        ability=ability, pending_conditions=[grant.compelledCondition],
    )
