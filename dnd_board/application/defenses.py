"""Short-lived self defenses shared by manual casts and triggered reactions."""
from dataclasses import replace
from time import time_ns

from dnd_board.application.history import record_event
from dnd_board.application.hit_spells import hit_spell_choices
from dnd_board.character_sheet import (
    CharacterSheet, EffectChoicePromptOption, ResolutionInterceptorPrompt, ResolutionInterceptorTrigger,
    ResolutionInterceptorType, RollPayload, active_cover_conditions, enum_label,
)
from dnd_board.rules.encounter import EncounterState, participant_state, replace_participant_state


def actors(encounter: EncounterState | None) -> set[str]:
    return {p.participantId for p in encounter.participantStates if p.hitDefense} if encounter else set()


def set_defense(room, player, owner, defense):
    state = participant_state(room.encounter, owner.id)
    room.encounter = replace_participant_state(room.encounter, replace(state, hitDefense=defense))
    result = f"{enum_label(defense)} until next turn" if defense else f"Dismissed {enum_label(state.hitDefense)}"
    record_event(room, player, owner.id, "spell", f"{owner.name} · {result}")


def blocked(target: CharacterSheet, roll: RollPayload) -> bool:
    return bool(roll.blockedByDefense and roll.blockedByDefense in active_cover_conditions(target))


def offer(owner: CharacterSheet, roll: RollPayload, source: RollPayload, encounter: EncounterState | None):
    if not encounter or owner.hitDefense or not any(p.participantId == owner.id for p in encounter.participantStates):
        return None
    choices = [(option, spell) for option, spell, _ in hit_spell_choices(owner, encounter, defense=True)
               if not roll.blockedByDefense or roll.blockedByDefense == spell.mechanics.hitDefense]
    if not choices:
        return None
    label = enum_label(choices[0][1].name)
    now = time_ns()
    trigger = ResolutionInterceptorTrigger.TARGETED if roll.blockedByDefense else ResolutionInterceptorTrigger.AFTER_HIT
    reason = "You have been targeted by a spell" if roll.blockedByDefense else "An attack has hit you"
    return ResolutionInterceptorPrompt(
        id=f"defense-{now}", interceptorType=ResolutionInterceptorType.HIT_DEFENSE, trigger=trigger,
        sourceRoll=source, pendingRoll=roll, targetSheetId=owner.id, targetTokenId=owner.tokenId,
        targetName=owner.name, ownerSheetId=owner.id, ownerTokenId=owner.tokenId, ownerName=owner.name,
        ownerPlayerKey=owner.owner, label=label, useLabel=label, declineLabel="Skip", createdAt=now,
        description=f"{reason}. {choices[0][1].description} Spend your Reaction. Confirm you can speak and have a hand for gestures.",
        interaction=None, choiceOptions=[*(option for option, _ in choices), EffectChoicePromptOption("skip", "Skip")],
    )
