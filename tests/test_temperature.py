"""Extreme heat and cold, SRD pp. 96–97, 195."""
from dataclasses import replace
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    ArmorCategory, ConditionType as C, CreatureSize, DamageType as D, EquipmentItem, EquipmentSlot,
    EquipmentType, TokenKind,
)
from dnd_board.rules.feats import general_feat_feature
from test_breathing import A, B, level
from test_cast_payment import checkpoint
from test_dodge import FIRST
from test_elapsed import seconds
from test_exposure import cold
from test_navigation import survival
from test_rest_timing import report
from test_supplies import day
from test_unarmed_actions import BASE, client, party, room, sheet
from test_underwater import water


def state():
    return room().temperatures.get(A)


def record(minutes=60, who="dm", **changes):
    body = dict(minutes=minutes, revision=state().revision if state() else "initial")
    return client.post(FIRST + "/temperature?playerKey=" + who, json=body | changes)


def heat(minutes=60, **changes):
    return record(minutes, **(dict(fahrenheit=100, water=False) | changes))


def freeze(minutes=60, **changes):
    return record(minutes, **(dict(fahrenheit=0) | changes))


def test_bounds(monkeypatch):
    assert freeze(who=A).status_code == 403
    for value in (-1, 61, 1.5, True, "5"):
        assert not heat(value).is_success
    for bad in [dict(fahrenheit=.1), dict(fahrenheit=True), dict(fahrenheit="0"), dict(fahrenheit=100),
                dict(fahrenheit=0, water=True), dict(fahrenheit=0, protection="boots"), dict(fahrenheit=0, adapted=True)]:
        assert not record(**bad).is_success
    assert not record(0).is_success and not heat(fahrenheit=99.9).is_success
    assert not heat(protection="blanket").is_success and not state()
    checkpoint(monkeypatch, room(), lambda: freeze(59, fahrenheit=-2))
    assert state().minutes == 59 and not seconds() and not sheet(2).temperature
    assert not freeze(2).is_success and not heat(1).is_success
    assert not freeze(1, revision="initial").is_success
    monkeypatch.setattr("random.randint", lambda *_: 7)
    result = freeze(1).json()["roll"]
    assert result["total"] == result["testDifficultyClass"] == 10 and result["testSucceeded"]
    assert freeze().json()["roll"]["testDifficultyClass"] == 10
    assert cold().is_success and sheet(1).exposure.frigid == 1
    checkpoint(monkeypatch, room(), lambda: record(0))
    assert not state().minutes and sheet(1).exposure.frigid == 1 and seconds() == 0


def test_heat(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 2)
    assert day().is_success
    assert heat(30).is_success and not room().roll_history
    first = heat(30, fahrenheit=104).json()["roll"]
    assert first["testSucceeded"] and first["testDifficultyClass"] == 5
    checkpoint(monkeypatch, room(), heat)
    assert sheet(1).exhaustionLevel == 1 and state().minutes == 120
    third = heat().json()["roll"]
    assert third["total"] == 3 and third["testDifficultyClass"] == 7
    assert sheet(1).exhaustionLevel == 2 and not sheet(1).intake.dehydration
    assert report().is_success and state().minutes == 180
    assert heat(59).is_success
    checkpoint(monkeypatch, room(), lambda: heat(water=True))
    assert not state().minutes and sheet(1).exhaustionLevel == 1
    assert heat().json()["roll"]["testDifficultyClass"] == 5


def armor(category, worn=True):
    room().party.members[0].sheet.equipment.append(EquipmentItem(
        id="armor", name="Test armor", itemType=EquipmentType.ARMOR, armorCategory=category,
        slot=EquipmentSlot.ARMOR if worn else EquipmentSlot.CARRIED))
    server.save_room_to_disk(room())


@pytest.mark.parametrize("category,worn,penalty", [
    (ArmorCategory.LIGHT, True, False), (ArmorCategory.MEDIUM, True, True),
    (ArmorCategory.HEAVY, True, True), (ArmorCategory.HEAVY, False, False),
])
def test_armor(category, worn, penalty):
    armor(category, worn)
    assert not heat(armor=not penalty).is_success
    roll = heat().json()["roll"]
    assert bool(roll["d20Disadvantage"]) == penalty and len(roll["dice"]) == 1 + int(penalty)
    if penalty:
        assert "heatArmor" in roll["disadvantageSources"]
    assert record(0).is_success
    assert not freeze().json()["roll"]["d20Disadvantage"]


def test_cancel():
    armor(None)
    assert not heat().is_success
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=savingThrow&mode=advantage").is_success
    roll = heat(armor=True).json()["roll"]
    assert roll["d20Advantage"] and roll["d20Disadvantage"] and len(roll["dice"]) == 1
    assert not heat(armor=False).json()["roll"]["d20Disadvantage"]
    assert record(0).is_success
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=savingThrow&mode=disadvantage").is_success
    roll = freeze(protection="blanket").json()["roll"]
    assert roll["d20Advantage"] and roll["d20Disadvantage"] and len(roll["dice"]) == 1
    assert len(freeze(protection="blanket").json()["roll"]["dice"]) == 2


@pytest.mark.parametrize("size", [None, CreatureSize.SMALL, CreatureSize.MEDIUM, CreatureSize.LARGE])
def test_bedroll(size, monkeypatch):
    config = room().party.members[0].sheet
    config.creatureSize = size
    config.askBeforeSave = True
    server.save_room_to_disk(room())
    if size == CreatureSize.LARGE:
        assert not freeze(protection="bedroll").is_success and not state()
    else:
        checkpoint(monkeypatch, room(), lambda: freeze(protection="bedroll"))
        assert not room().roll_history and state().minutes == 60
    assert freeze().json()["saveChoice"]["dc"] == 10


@pytest.mark.parametrize("hazard,damage", [(heat,D.FIRE),(freeze,D.COLD)])
@pytest.mark.parametrize("defense", ["damageResistances", "damageImmunities", "petrified"])
def test_defense(hazard, damage, defense):
    config = room().party.members[0].sheet
    config.askBeforeSave = True
    if defense == "petrified":
        room().condition_overrides[A] = [C.PETRIFIED]
    else:
        setattr(config, defense, [damage])
    server.save_room_to_disk(room())
    assert "automatic success" in hazard().json()["outcome"]
    assert not room().roll_history and not room().pending_save and state().minutes == 60


def test_submersion():
    assert water(target=FIRST).is_success
    assert "automatic success" in heat().json()["outcome"]
    assert water(False, target=FIRST).is_success
    assert heat().json()["roll"]["testDifficultyClass"] == 6


@pytest.mark.parametrize("immune", [True, False])
def test_lethal(monkeypatch, immune):
    if immune:
        room().party.members[0].sheet.conditionImmunities = [C.EXHAUSTION]
        server.save_room_to_disk(room())
    assert level(5).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), freeze)
    assert sheet(1).exhaustionLevel == (5 if immune else 6)
    assert (C.DEAD in sheet(1).conditions) != immune
    if not immune:
        assert not freeze().is_success and record(0).is_success


@pytest.mark.parametrize("path", ["voluntary", "lucky", "inspiration"])
def test_interrupt(monkeypatch, path):
    config = room().party.members[0].sheet
    config.askBeforeSave = path == "voluntary"
    if path == "lucky":
        config.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert heat(59).is_success
    result = heat(1).json()
    assert state().minutes == 59 and not sheet(1).exhaustionLevel and not heat(1).is_success
    if path == "voluntary":
        server.rooms.clear()
        assert state().minutes == 59
        result = heat(1).json()
        url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
    elif path == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    monkeypatch.setattr("random.randint", lambda *_: 18)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert state().minutes == 60 and sheet(1).exhaustionLevel == int(path == "voluntary")
    assert not client.post(url).is_success


def test_manual_revival(monkeypatch):
    assert level(6).is_success and C.DEAD in sheet(1).conditions
    assert client.post(FIRST + "/conditions/dead?playerKey=dm&active=false").is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    roll = heat().json()["roll"]
    assert not roll["testSucceeded"] and "Exhaustion unchanged · 6 total" in roll["label"]
    server.rooms.clear()
    assert sheet(1).exhaustionLevel == 6 and C.DEAD not in sheet(1).conditions
    assert any("Exhaustion unchanged · 6 total" in event.summary for event in room().events)


def test_legacy_and_privacy():
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["temperatures"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not state()
    room().tokens["hidden"] = replace(room().tokens[A], id="hidden", kind=TokenKind.ASSET, owner="dm")
    url = BASE + "/sheet/hidden/temperature?playerKey="
    body = dict(minutes=60, revision="initial", fahrenheit=0)
    assert client.post(url + "dm", json=body).status_code == 400
    assert client.post(url + B, json=body).status_code == 404
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert survival().json()["proposal"] and heat().status_code == 409
