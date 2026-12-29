"""The caster commands the object. Its hold does not consume a creature's free hand."""
from dataclasses import replace
from enum import StrEnum

from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, assisted_check, consume_circumstance, log_dice,
)
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.inspiration import offer_inspiration
from dnd_board.application.save_choice import SaveRequest, offer_save, voluntary_save
from dnd_board.character_sheet import (
    AbilityType, ConditionType, CreatureSize, DamageType, DiceType, HandHold, SkillType,
    TimeEconomy, build_saving_throw_roll_payload, build_spell_damage_roll_payload,
    condition_immunity_blocks, condition_saving_throw_forced_failure_conditions, spell_save_dc,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.spells import spell_damage_effect


class Mode(StrEnum):
    FIST = "fist"
    PUSH = "push"
    GRASP = "grasp"
    INTERPOSE = "interpose"
    CRUSH = "crush"


LABEL = {
    Mode.FIST: "Clenched Fist · melee spell attack within 5 feet",
    Mode.PUSH: "Forceful Hand · Huge or smaller within 5 feet · Strength save",
    Mode.GRASP: "Grasping Hand · Huge or smaller within 5 feet · Dexterity save",
    Mode.INTERPOSE: "Interposing Hand · conditional Half Cover and Difficult Terrain",
    Mode.CRUSH: "Crush held creature · no movement",
}


def check_target(actor, mode, target, casting):
    active = actor.activeConcentration
    state = active.repeatedAttack if active else None
    hand = state.hand if state and not casting else None
    if mode in (Mode.PUSH, Mode.GRASP) and target and target.creatureSize == CreatureSize.GARGANTUAN:
        raise ActionServiceError(409, "Choose a Huge or smaller creature")
    check_hold(hand, mode, target.id if target else None)


def check_hold(hand, mode, target):
    if mode == Mode.CRUSH and (not hand or not target or target != hand.victim):
        raise ActionServiceError(409, "Only the held creature can be crushed")
    if hand and hand.victim and (mode == Mode.GRASP or (target and target != hand.victim)):
        raise ActionServiceError(409, "Release the existing hold first")


def validate(room, sheet, mode, hand=None):
    if not public_subject(room, sheet.id):
        raise ActionServiceError(409, "Use a public caster")
    if mode == Mode.INTERPOSE:
        if room.selection:
            raise ActionServiceError(409, "Interpose without a target")
        return None
    if not room.selection or len(room.selection.remaining) != 1:
        raise ActionServiceError(409, "Choose one creature")
    target = room.selection.remaining[0]
    if not public_subject(room, target):
        raise ActionServiceError(409, "Choose a public creature")
    check_hold(hand, mode, target)
    return target


def end_invalid_holds(room, released=None):
    for caster, active in room.active_concentrations.items():
        state = active.repeatedAttack
        if state and state.hand and (victim := state.hand.victim):
            if victim == released or not public_subject(room, caster) or not public_subject(room, victim):
                change(active, victim=None, escapeDC=0)


def project(room, sheet):
    for caster, active in room.active_concentrations.items():
        state = active.repeatedAttack
        if (state and state.hand and state.hand.victim == sheet.id and public_subject(room, caster)
                and public_subject(room, sheet.id)):
            sheet.handHolds.append(HandHold(caster, room.tokens[caster].name, state.startedAt,
                                            state.revision, state.hand.escapeDC))
    if sheet.handHolds:
        sheet.speed = 0
        sheet.specialSpeeds = [replace(rate, feet=0) for rate in sheet.specialSpeeds]


def change(active, **updates):
    state = active.repeatedAttack
    active.repeatedAttack = replace(state, revision=state.revision + 1, hand=replace(state.hand, **updates))


def crush(sheet, player, spell, level):
    # Only the ongoing hold authorizes this effect. Keep it out of generic casting controls.
    damage = spell_damage_effect(4 + 2 * (level - 5), DiceType.D6, DamageType.BLUDGEONING,
                                 bonus_spellcasting_ability=True, action_label="Grasping Hand crush")
    mechanics = replace(spell.mechanics, activatedEffects=[damage])
    return build_spell_damage_roll_payload(sheet, player.player_key, replace(spell, mechanics=mechanics),
                                           spell_slot_level=level)


async def result(room, player, sheet, message, operations, roll=None):
    record_event(room, player, sheet.id, "spell", f"{sheet.name} · Arcane Hand · {message}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    if roll:
        return await log_dice(room, roll, operations)
    return {"roomId": room.id, "outcome": message}


async def command(room, player, sheet, spell, mode, target_id, operations):
    if mode == Mode.INTERPOSE:
        return await result(room, player, sheet, LABEL[mode], operations)
    target = next((s for s in operations.all_sheets(room) if s.id == target_id), None)
    if not target or target.creatureSize == CreatureSize.GARGANTUAN:
        raise ActionServiceError(409, "Choose a Huge or smaller creature")
    room.selection = None
    dc = spell_save_dc(sheet, spell)
    ability = AbilityType.STRENGTH if mode == Mode.PUSH else AbilityType.DEXTERITY
    label = LABEL[mode].split(" · ")[0]

    async def apply(roll):
        if roll.testSucceeded:
            outcome = "resisted"
        elif mode == Mode.PUSH:
            modifier = dc - sheet.proficiencyBonus - 8
            outcome = f"push up to {max(0, 5 + 5 * modifier)} feet, hand follows within 5 feet"
        elif condition_immunity_blocks(target, ConditionType.GRAPPLED):
            outcome = "immune to Grappled"
        else:
            change(room.active_concentrations[sheet.id], victim=target.id, escapeDC=dc)
            outcome = f"Grappled · escape DC {dc}"
        return await result(room, player, sheet, f"{label} → {target.name} · {outcome}", operations, roll)

    async def defend(fail):
        roll = voluntary_save(target, ability, dc, label) if fail else build_saving_throw_roll_payload(
            target, target.owner, ability)
        roll.testDifficultyClass = dc
        consume_circumstance(room, target, roll)
        if not roll.automaticSaveFailure and not fail:
            pending = await offer_inspiration(room, target, roll, apply)
            if pending:
                return pending
        return await apply(roll)

    if target.askBeforeSave and not condition_saving_throw_forced_failure_conditions(target, ability):
        return offer_save(room, SaveRequest(target, ability, dc, label), defend)
    return await defend(False)


async def escape(room, player, sheet, action, started, revision, turn, operations):
    hold = next((h for h in sheet.handHolds if (h.startedAt, h.revision) == (started, revision)), None)
    if not hold:
        raise ActionServiceError(409, "Check the current hold")
    auth = await assert_activation_allowed(room, sheet, player, TimeEconomy.ACTION, "Escape", action,
                                           operations, ActionCategory.OTHER, turn)
    ability, skill = ((AbilityType.STRENGTH, SkillType.ATHLETICS) if action == "athletics"
                      else (AbilityType.DEXTERITY, SkillType.ACROBATICS))
    roll = assisted_check(room, sheet, sheet.owner, ability, skill)
    roll.testDifficultyClass = hold.dc
    commit_action_authorization(room, sheet.id, auth)
    consume_circumstance(room, sheet, roll)

    async def apply(final):
        if final.testSucceeded:
            change(room.active_concentrations[hold.caster], victim=None, escapeDC=0)
        outcome = "escaped" if final.testSucceeded else "still grappled"
        return await result(room, player, sheet, f"{hold.name} · {outcome}", operations, final)

    return await offer_inspiration(room, sheet, roll, apply) or await apply(roll)
