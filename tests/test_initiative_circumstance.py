import random

import pytest

from dnd_board.application.encounter_service import EncounterServiceError, roll_initiatives
from dnd_board.character_sheet import (
    ArmorCategory, CircumstanceMode, ConditionType, D20Circumstance, D20DisadvantageSource,
    D20TestType, EquipmentItem, EquipmentSlot, EquipmentType, TokenKind, build_character_sheet,
)
from dnd_board.rules.shared.inspiration import reroll


@pytest.fixture
def sheet():
    return build_character_sheet(
        token_id="scout", kind=TokenKind.CHARACTER, name="Scout", owner="player-1",
        avatar_url=None, party_member=None, current_hp=10, resource_overrides={},
    )


@pytest.mark.parametrize("conditions,mode,faces,kept,sources", [
    ([ConditionType.INVISIBLE], None, [3, 16], 16, (True, False)),
    ([ConditionType.INCAPACITATED], None, [16, 3], 3, (False, True)),
    ([ConditionType.STUNNED], None, [16, 3], 3, (False, True)),
    ([ConditionType.POISONED], CircumstanceMode.DISADVANTAGE, [16, 3], 3, (False, True)),
    ([], CircumstanceMode.DISADVANTAGE, [16, 3], 3, (False, True)),
    ([ConditionType.INVISIBLE, ConditionType.ENHANCE_ABILITY_DEXTERITY],
     CircumstanceMode.DISADVANTAGE, [9], 9, (True, True)),
    ([ConditionType.RESTRAINED], None, [9], 9, (False, False)),
])
def test_initiative_combines_dexterity_and_initiative_sources(
    sheet, monkeypatch, conditions, mode, faces, kept, sources,
):
    sheet.conditions = conditions
    sheet.exhaustionLevel = 1
    if mode:
        sheet.circumstance = D20Circumstance(D20TestType.INITIATIVE, mode)
    draws = iter(faces)
    monkeypatch.setattr(random, "randint", lambda a, b: next(draws))
    rolls = {}
    modifier = sheet.initiativeBonus - 2
    assert roll_initiatives(iter([sheet.id]), [sheet], rolls=rolls) == [
        dict(participantId=sheet.id, die=kept, modifier=modifier, total=modifier + kept),
    ]
    roll = rolls[sheet.id]
    assert roll.d20TestType == D20TestType.INITIATIVE
    assert (roll.d20Advantage, roll.d20Disadvantage) == sources
    assert roll.circumstance == sheet.circumstance
    assert roll.dice == faces


def test_initiative_keeps_both_dice_for_inspiration(sheet, monkeypatch):
    sheet.conditions = [ConditionType.INVISIBLE]
    sheet.suppressedConditions = [ConditionType.INVISIBLE]
    sheet.circumstance = D20Circumstance(D20TestType.ABILITY_CHECK, CircumstanceMode.ADVANTAGE)
    sheet.equipment = [EquipmentItem(
        id="plate", name="Plate", itemType=EquipmentType.ARMOR,
        slot=EquipmentSlot.ARMOR, armorCategory=ArmorCategory.HEAVY, armorClass=18,
    )]
    draws = iter([11, 3, 20])
    monkeypatch.setattr(random, "randint", lambda a, b: next(draws))
    rolls = {}
    assert roll_initiatives([sheet.id], [sheet], rolls=rolls)[0]["die"] == 3
    roll = rolls[sheet.id]
    assert roll.circumstance is None
    assert roll.disadvantageSources == [D20DisadvantageSource.UNTRAINED_ARMOR]
    replaced = reroll(roll, 1)
    assert replaced.dice == [11, 20]
    assert replaced.total == 11 + sheet.initiativeBonus


@pytest.mark.parametrize("duplicate,status", [(False, 404), (True, 400)])
def test_invalid_batch_draws_no_dice(sheet, monkeypatch, duplicate, status):
    monkeypatch.setattr(random, "randint", lambda a, b: pytest.fail("Unexpected draw"))
    with pytest.raises(EncounterServiceError) as error:
        roll_initiatives([sheet.id, sheet.id if duplicate else "unknown"], [sheet])
    assert error.value.status_code == status


def test_initiative_modifier_reroll_preserves_advantage_pair(sheet, monkeypatch):
    sheet.conditions = [ConditionType.SYNAPTIC_STATIC]
    sheet.circumstance = D20Circumstance(D20TestType.INITIATIVE, CircumstanceMode.ADVANTAGE)
    draws = iter([5, 17, 10, 1])
    monkeypatch.setattr(random, "randint", lambda a, b: next(draws))
    rolls = {}
    initial = roll_initiatives([sheet.id], [sheet], rolls=rolls)[0]
    assert initial["total"] == 17 + sheet.initiativeBonus - 5
    replaced = reroll(rolls[sheet.id], 2)
    assert replaced.dice == [17, 10]
    assert replaced.modifier == sheet.initiativeBonus - 1
    assert replaced.total == 17 + replaced.modifier


def test_skill_only_bonuses_do_not_modify_initiative(sheet, monkeypatch):
    sheet.conditions = [ConditionType.GUIDANCE]
    draws = iter([12])
    monkeypatch.setattr(random, "randint", lambda low, high: next(draws))
    result, = roll_initiatives([sheet.id], [sheet])
    assert result["total"] == 12 + sheet.initiativeBonus
