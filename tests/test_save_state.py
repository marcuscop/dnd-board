"""Resolve damage and follow-up saves in order, without drawing dice for a refusal."""
from dataclasses import replace
import random

import pytest

from dnd_board import server
from dnd_board.application.character_state_service import apply_roll_result_flow, _concentration_dc
from dnd_board.application.room_state import ActiveConcentration, ConditionRemovalSave
from dnd_board.character_sheet import (
    AbilityType, ConditionType, DamageType, DiceType, HitPoints, RollPayload,
    RollResolutionMode, RollSource, SheetSectionType, SpellId, SpellSaveOutcome,
)


@pytest.fixture
def damage(monkeypatch):
    room = server.get_or_create_room("test-campaign")
    source, target = server.all_room_sheets(room)[:2]
    target = replace(target, askBeforeSave=True, hp=HitPoints(current=20, max=20, temporary=0), conditions=[])
    room.hit_points[target.id] = 20
    roll = RollPayload(
        id="test-damage", sheetId=source.id, tokenId=source.tokenId, roller=source.owner,
        source=RollSource(SheetSectionType.SPELLS, "test", "damage"), sourceLabel="Spell",
        resolution=RollResolutionMode.APPLY_DAMAGE, label="Spell damage", iconUrl=None,
        dice=[4], diceType=DiceType.D6, die="d6", modifier=0, modifierBreakdown=[],
        total=4, createdAt=1, damageType=DamageType.FIRE,
    )
    monkeypatch.setattr(random, "randint", lambda *_: pytest.fail("Unexpected dice draw"))

    def resolve(roll=roll, target=target):
        return apply_roll_result_flow(room, roll, target, source, None, [source, target],
                                      server.character_state_persistence())
    return room, target, roll, resolve


@pytest.mark.parametrize("prompt_only", [True, False])
def test_damage_save_refusal_never_draws_dice(damage, prompt_only):
    room, target, roll, resolve = damage
    roll = replace(roll, damageSavingThrow=AbilityType.DEXTERITY, damageSaveDc=12,
                   damageSaveOutcome=SpellSaveOutcome.HALF_DAMAGE,
                   resolution=RollResolutionMode.NONE if prompt_only else roll.resolution)
    flow = resolve(roll)
    next(flow)
    assert room.hit_points[target.id] == 20
    with pytest.raises(StopIteration) as done:
        flow.send(True)
    result = done.value.value
    save = result.roll if prompt_only else result.responseRolls[0]
    assert save.voluntarySaveFailure and save.testSucceeded is False and save.dice == []
    assert room.hit_points[target.id] == (20 if prompt_only else 16)


def test_choose_condition_and_concentration_failure_before_damage_commits(damage):
    room, target, roll, resolve = damage
    target = replace(target, conditions=[ConditionType.FRIGHTENED])
    room.condition_removals[target.id] = {
        ConditionType.FRIGHTENED: ConditionRemovalSave(AbilityType.WISDOM, 12),
    }
    room.active_concentrations[target.id] = ActiveConcentration(target.id, SpellId.BLESS, "Bless", [])
    flow = resolve(roll, target)
    next(flow)
    flow.send(True)
    assert room.hit_points[target.id] == 20 and target.id in room.active_concentrations
    assert not room.pending_rolls
    with pytest.raises(StopIteration) as done:
        flow.send(True)
    result = done.value.value
    assert room.hit_points[target.id] == 16
    assert target.id not in room.active_concentrations
    assert ConditionType.FRIGHTENED in result.targetConditions
    assert len(result.responseRolls) == 2
    assert all(save.voluntarySaveFailure and save.dice == [] for save in result.responseRolls)


def test_choose_to_roll_for_concentration(damage, monkeypatch):
    room, target, _, resolve = damage
    room.active_concentrations[target.id] = ActiveConcentration(target.id, SpellId.BLESS, "Bless", [])
    flow = resolve()
    next(flow)
    monkeypatch.setattr(random, "randint", lambda *_: 19)
    with pytest.raises(StopIteration) as done:
        flow.send(False)
    assert done.value.value.responseRolls[0].dice == [19]
    assert target.id in room.active_concentrations


def test_no_concentration_choice_when_dropped_to_zero(damage):
    room, target, roll, resolve = damage
    room.active_concentrations[target.id] = ActiveConcentration(target.id, SpellId.BLESS, "Bless", [])
    with pytest.raises(StopIteration):
        next(resolve(replace(roll, total=20)))
    assert target.id not in room.active_concentrations


def test_concentration_dc_limits_and_rounding():
    assert [_concentration_dc(damage) for damage in (1, 20, 23, 60, 90)] == [10, 10, 11, 30, 30]


@pytest.mark.parametrize("amount", [0, 4])
def test_incapacitation_ends_concentration_without_save(damage, amount):
    room, target, roll, resolve = damage
    room.active_concentrations[target.id] = ActiveConcentration(target.id, SpellId.BLESS, "Bless", [])
    with pytest.raises(StopIteration):
        next(resolve(replace(roll, total=amount), replace(target, conditions=[ConditionType.INCAPACITATED])))
    assert target.id not in room.active_concentrations
