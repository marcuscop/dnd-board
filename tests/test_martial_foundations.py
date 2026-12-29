"""SRD 5.2.1 pp. 25, 28–30, 49–52. Campaign-authored sheets."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, ArmorCategory, CharacterClassLevel, ClassType, ConditionType,
    EquipmentItem, EquipmentSlot, EquipmentType, WeaponProperty,
)
from dnd_board.rules.equipment import WeaponTrainingCategory
from dnd_board.rules.feats import effective_armor_training, effective_weapon_training
from test_cast_payment import checkpoint
from test_circumstance import fixed
from test_initiative_features import A, ROLL
from test_unarmed_actions import BASE, client, party, room, sheet

REST = BASE + "/sheet/rest?playerKey=dm&rest="
ACTOR = BASE + "/sheet/player-1"
BARB = ClassType.BARBARIAN
MONK = ClassType.MONK


def configure(*classes, items=None):
    member = room().party.members[0]
    member.sheet.classes = [CharacterClassLevel(name, level) for name, level in classes]
    member.abilityScores = AbilityScores(14, 14, 16, 10, 18, 10)
    member.sheet.equipment = items or []
    server.save_room_to_disk(room())
    server.rooms.clear()


def pools():
    return {r.id: (r.currentUses, r.maxUses) for r in sheet(1).resources}


@pytest.mark.parametrize("level,count", [(1, 2), (2, 2), (3, 3), (5, 3), (6, 4), (11, 4),
                                         (12, 5), (16, 5), (17, 6), (20, 6)])
def test_capacity(level, count):
    configure((BARB, level))
    assert pools()["rage"] == (count, count)
    assert pools()["hitDieD12"] == (level, level)
    configure((MONK, level))
    assert "rage" not in pools()
    assert pools().get("focusPoints") == (None if level == 1 else (level, level))
    assert pools()["hitDieD8"] == (level, level)


def test_rest(monkeypatch):
    configure((BARB, 7), (MONK, 3), (ClassType.ROGUE, 1))
    assert pools()["hitDieD8"] == (4, 4) and pools()["hitDieD12"] == (7, 7)
    for key in ("rage", "focusPoints"):
        url = ACTOR + f"/resources/{key}?currentUses=0&playerKey="
        assert client.post(url + "player-2").status_code == 403
        assert client.post(url + A).is_success
    server.rooms.clear()
    assert pools()["rage"] == (0, 4) and pools()["focusPoints"] == (0, 3)
    assert client.post(REST + "short", json=[dict(sheetId=A, resourceId="hitDieD12", count=8)]).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(REST + "short"))
    assert pools()["rage"] == (1, 4) and pools()["focusPoints"] == (3, 3)
    assert client.post(ACTOR + "/resources/focusPoints?currentUses=1&playerKey=dm").is_success
    checkpoint(monkeypatch, room(), lambda: client.post(REST + "long"))
    assert pools()["rage"] == (4, 4) and pools()["focusPoints"] == (3, 3)


@pytest.mark.parametrize("level,surprise,dice,bonus", [(6, False, [6], 0), (7, False, [2, 17], 5),
                                                       (7, True, [6], 0)])
def test_instinct(monkeypatch, level, surprise, dice, bonus):
    configure((BARB, level), (MONK, 2))
    fixed(monkeypatch, *dice)
    url = ROLL + ("&surprised=" + A if surprise else "")
    assert client.post(url + "&fixed=true", json=[A]).json()["initiatives"][0]["total"] == 12 + bonus
    result = client.post(url, json=[A]).json()["initiatives"][0]
    assert result["total"] == max(dice) + 2
    assert result.get("advantageFeatures", []) == (["Feral Instinct"] if level >= 7 else [])


def test_training():
    def saves():
        return {s.ability for s in sheet(1).savingThrows if s.proficient}

    configure((MONK, 13))
    assert saves() == {AbilityType.STRENGTH, AbilityType.DEXTERITY}
    assert effective_armor_training(sheet(1).classes, [], []) == (set(), False)
    training = effective_weapon_training(sheet(1).classes, [])
    assert training.categories == (WeaponTrainingCategory.SIMPLE,)
    assert training.martialPropertiesAny == (WeaponProperty.LIGHT,)
    configure((BARB, 1), (MONK, 13))
    assert saves() == {AbilityType.STRENGTH, AbilityType.CONSTITUTION}
    assert effective_armor_training(sheet(1).classes, [], []) == ({ArmorCategory.LIGHT, ArmorCategory.MEDIUM}, True)
    assert not effective_weapon_training(sheet(1).classes, []).martialPropertiesAny
    configure((ClassType.WIZARD, 1), (BARB, 2), (MONK, 14))
    assert saves() == set(AbilityType)
    assert effective_armor_training(sheet(1).classes, [], []) == (set(), True)
    assert effective_weapon_training(sheet(1).classes, []).categories == (
        WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)


def test_defenses():
    configure((BARB, 1), (MONK, 2))
    room().condition_overrides[A] = [ConditionType.MAGE_ARMOR, ConditionType.SHIELD_OF_FAITH]
    server.save_room_to_disk(room())
    assert {o.key: o.total for o in sheet(1).armorOptions} == {
        "standard": 14, "barbarianDefense": 17, "monkDefense": 18, "mageArmor": 17}
    assert sheet(1).armorClass == 18
    choice = ACTOR + "/armor-preference?playerKey=player-1&formula="
    assert client.post(choice + "barbarianDefense").is_success
    server.rooms.clear()
    assert sheet(1).armorClass == 17
    shield = EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD,
                           slot=EquipmentSlot.OFF_HAND, armorClassBonus=2)
    configure((BARB, 1), (MONK, 2), items=[shield])
    assert sheet(1).armorClass == 19
    assert client.post(choice + "monkDefense").status_code == 400
    configure((MONK, 2), items=[shield])
    assert client.post(choice + "monkDefense").status_code == 400
    armor = EquipmentItem(id="armor", name="Armor", itemType=EquipmentType.ARMOR,
                          slot=EquipmentSlot.ARMOR, armorCategory=ArmorCategory.LIGHT, armorClass=11)
    configure((BARB, 1), (MONK, 2), items=[armor])
    assert [o.key for o in sheet(1).armorOptions] == ["standard"]


def test_spend_both_dice(monkeypatch):
    configure((MONK, 3), (BARB, 2))
    room().hit_points[A] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda low, high: high)
    spend = [dict(sheetId=A, resourceId=key, count=1) for key in ("hitDieD8", "hitDieD12")]
    assert client.post(REST + "short", json=spend).is_success
    server.rooms.clear()
    assert room().hit_points[A] == 1 + 8 + 3 + 12 + 3
    assert pools()["hitDieD8"] == (2, 3) and pools()["hitDieD12"] == (1, 2)
    assert client.post(REST + "long").is_success
    server.rooms.clear()
    assert pools()["hitDieD8"] == (3, 3) and pools()["hitDieD12"] == (2, 2)
