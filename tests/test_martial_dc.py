"""SRD 5.2.1 pp. 50, 91, 182, 190. Dexterous Attacks."""
from types import SimpleNamespace

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, CharacterClassLevel, ClassType, ConditionType, EquipmentItem,
    EquipmentSlot as Slot, EquipmentType,
)
from dnd_board.rules.equipment import EquipmentId as Id, equipment_item
from dnd_board.rules.martial_arts import MARTIAL_ARTS, StrikeTraining, strike_dcs
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_opportunity import react, remaining
from test_ready_attack import prepare, strike
from test_unarmed_actions import BASE, act, answer, client, party, room, sheet


def monk(i=1):
    member = room().party.members[i-1]
    member.sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 4), CharacterClassLevel(ClassType.MONK, 1)]
    member.abilityScores = AbilityScores(12, 18, 10, 10, 14, 10)
    server.save_room_to_disk(room())


def attempt(action="grapple", ability="dexterity", **kw):
    return client.post(FIRST + "/unarmed?playerKey=player-1", json=dict(
        target="player-2", action=action, dcAbility=ability, **kw))


def options():
    return client.get(FIRST+"?playerKey=player-1").json()["sheet"]["strikeDCs"]


def test_access():
    assert options() == {"strength":14}
    assert attempt().status_code == 409
    assert attempt(ability="wisdom").status_code == 422
    assert not room().pending_save
    assert StrikeTraining(ClassType.FIGHTER, AbilityType.WISDOM, MARTIAL_ARTS.weapons).available(sheet(1))
    monk()
    assert options() == {"strength":12, "dexterity":15}
    assert act().is_success and room().pending_save.public()["dc"] == 12
    assert answer().is_success and sheet().grapples[0].dc == 12


@pytest.mark.parametrize("weapon,allowed", [
    (Id.DAGGER,True), (Id.QUARTERSTAFF,True), (Id.SCIMITAR,True), (Id.SHORTSWORD,True),
    (Id.RAPIER,False), (Id.HAND_CROSSBOW,False), (Id.SHORTBOW,False), (Id.SENTINEL_SHIELD,False),
])
def test_equipment(weapon, allowed):
    monk()
    actor = sheet(1)
    item = equipment_item(weapon)
    actor.equipment.append(item)
    assert "dexterity" in strike_dcs(actor)
    item.slot = Slot.TWO_HANDS if weapon == Id.SHORTBOW else Slot.OFF_HAND
    assert ("dexterity" in strike_dcs(actor)) == allowed


def test_restrictions():
    monk()
    actor = sheet(1)
    actor.equipment = []
    assert MARTIAL_ARTS.available(actor)
    actor.equipment = [EquipmentItem("custom", "Dagger", itemType=EquipmentType.WEAPON, slot=Slot.MAIN_HAND)]
    assert not MARTIAL_ARTS.available(actor)
    actor.equipment = [EquipmentItem("armor", "Leather", itemType=EquipmentType.ARMOR, slot=Slot.ARMOR)]
    assert not MARTIAL_ARTS.available(actor)
    actor.equipment[0].slot = Slot.CARRIED
    actor.activeConcentration = SimpleNamespace(conjuredWeapon=SimpleNamespace(present=True))
    assert not MARTIAL_ARTS.available(actor)
    actor.activeConcentration.conjuredWeapon.present = False
    assert MARTIAL_ARTS.available(actor)


@pytest.mark.parametrize("action", ["grapple", "push", "prone"])
def test_choice(monkeypatch, action):
    monk()
    assert attempt(action).is_success
    choice = room().pending_save.public()
    assert choice["abilities"] == ["strength", "dexterity"] and choice["dc"] == 15
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: answer("fail=false&ability=strength"))
    assert any("5 ft away" in e.summary for e in room().events) == (action == "push")
    assert (ConditionType.PRONE in sheet().conditions) == (action == "prone")
    if action == "grapple":
        assert attempt("release").status_code == 400
        room().party.members[0].abilityScores = AbilityScores(16, 14, 10, 10, 14, 10)
        server.save_room_to_disk(room())
        server.rooms.clear()
        assert sheet().grapples[0].dc == 15
        roll = act("escapeAcrobatics", 2, 1).json()["roll"]
        assert roll["testDifficultyClass"] == 15 and not roll["testSucceeded"]


def test_review(monkeypatch):
    monk()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = attempt("push").json()["proposal"]
    assert "Dexterity DC 15" in proposal["label"]
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    item = equipment_item(Id.RAPIER)
    item.slot = Slot.OFF_HAND
    room().party.members[0].sheet.equipment.append(item)
    server.save_room_to_disk(room())
    assert options() == {"strength":12}
    assert client.post(approve, json={}).status_code == 409 and not room().pending_save
    room().party.members[0].sheet.equipment[-1].slot = Slot.CARRIED
    server.save_room_to_disk(room())
    assert client.post(approve, json={}).is_success
    checkpoint(monkeypatch, room(), answer)


def test_opportunity(monkeypatch):
    monk(2)
    start()
    assert react(dcAbility="dexterity").status_code == 400 and remaining()
    assert react(control="grapple", sizeAllowed=True, dcAbility="dexterity").is_success
    assert room().pending_save.public()["dc"] == 15
    checkpoint(monkeypatch, room(), lambda: answer(key=1))
    assert not remaining() and sheet(1).grapples[0].dc == 15


def test_readied(monkeypatch):
    monk()
    plan = prepare()
    room().party.members[0].sheet.equipment[0] = equipment_item(Id.RAPIER)
    room().party.members[0].sheet.equipment[0].slot = Slot.MAIN_HAND
    server.save_room_to_disk(room())
    send = lambda: strike(plan, control="prone", sizeAllowed=True, dcAbility="dexterity")
    assert send().status_code == 409 and sheet(1).readied
    room().party.members[0].sheet.equipment[0].slot = Slot.CARRIED
    server.save_room_to_disk(room())
    assert send().is_success and room().pending_save.public()["dc"] == 15
    checkpoint(monkeypatch, room(), answer)
    assert not sheet(1).readied and ConditionType.PRONE in sheet().conditions
