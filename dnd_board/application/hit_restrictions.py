"""Bind resolved hits to the participant whose turn expires the restriction."""
from dataclasses import replace

from dnd_board.application.history import public_subject
from dnd_board.character_sheet import ConditionType, SpellId, condition_immunity_blocks
from dnd_board.rules.encounter import EncounterState, participant_state, replace_participant_state
from dnd_board.rules.shared.effects import HitRestriction


def active(encounter: EncounterState | None):
    return tuple(
        (p.participantId, p.opportunityBlocked, p.healingBlockedThisTurn, p.healingBlockedNextTurn)
        for p in encounter.participantStates
        if p.opportunityBlocked or p.healingBlockedThisTurn or p.healingBlockedNextTurn
    ) if encounter else ()


def project(encounter: EncounterState, sheet):
    for p in encounter.participantStates:
        if p.participantId == sheet.id:
            sheet.opportunityBlocked = p.opportunityBlocked
        if sheet.id in p.healingBlockedNextTurn or sheet.id in p.healingBlockedThisTurn:
            sheet.healingBlocked = True


def project_fear(room, sheet):
    if condition_immunity_blocks(sheet, ConditionType.FRIGHTENED):
        return
    for caster, spell in room.active_concentrations.items():
        state = spell.repeatedAttack
        if state and sheet.id in state.feyFear:
            label = caster if public_subject(room, caster) else "unknown"
            sheet.feyFearSources[label] = state.feyFear[sheet.id] or sheet.feyFearSources.get(label, False)


def apply(room, source, target, effect, resolution):
    if not effect or not source:
        return
    for participant in effect.participants:
        if participant.sheet.id != target.id:
            continue
        for restriction in participant.state.hitRestrictions:
            if restriction == HitRestriction.FEAR_OF_CASTER_AND_FEY:
                active_spell = room.active_concentrations.get(source.id)
                if condition_immunity_blocks(target, ConditionType.FRIGHTENED):
                    resolution.outcome += " · Frightened prevented"
                elif active_spell and active_spell.spellId == SpellId.CONJURE_FEY and active_spell.repeatedAttack:
                    # Pending knockout choices retain the original sheet for a failed-write retry.
                    state = active_spell.repeatedAttack
                    active_spell.repeatedAttack = replace(state, feyFear={**state.feyFear, target.id: True})
                    resolution.outcome += " · Frightened of caster and Fey until the caster’s next turn starts"
                continue
            healing = restriction == HitRestriction.NO_HEALING_UNTIL_SOURCE_TURN_END
            resolution.outcome += (
                " · No healing until the end of the caster’s next turn" if healing
                else " · No Opportunity Attacks until the start of the target’s next turn"
            )
            encounter = room.encounter
            if not encounter or not {source.id, target.id} <= {p.participantId for p in encounter.participantStates}:
                resolution.outcome += " (track at the table)"
                continue
            if healing:
                state = participant_state(encounter, source.id)
                targets = tuple(dict.fromkeys((*state.healingBlockedNextTurn, target.id)))
                state = replace(state, healingBlockedNextTurn=targets)
            else:
                state = replace(participant_state(encounter, target.id), opportunityBlocked=True)
            room.encounter = replace_participant_state(encounter, state)
