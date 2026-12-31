"""Conditional class Speed increases. SRD 5.2.1 pp. 29, 50–51, 180, 188."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    ArmorCategory, EquipmentItem, EquipmentSlot, EquipmentType, MovementRate, SpeedMode, enum_key,
)
from dnd_board.rules.feats import GeneralFeatType, general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start
from test_extra_attack import build
from test_loads import load
from test_martial_rolls import equip, Id
from test_movement_actions import move
from test_prone_movement import travel
from test_step_wind import step
from test_unarmed_actions import BASE, client, party, room, sheet


def gear(category=ArmorCategory.LIGHT):
    room().party.members[0].sheet.equipment = [
        EquipmentItem("armor", "Armor", itemType=EquipmentType.ARMOR, slot=EquipmentSlot.CARRIED,
                      armorCategory=category, armorClass=12),
        EquipmentItem("shield", "Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.CARRIED),
    ]
    server.save_room_to_disk(room())


def slot(item, position, key="player-1"):
    return client.post(f"{FIRST}/equipment/{item}/slot", params=dict(playerKey=key, slot=position))


@pytest.mark.parametrize("level,increase", list(enumerate(
    [0,10,10,10,10,15,15,15,15,20,20,20,20,25,25,25,25,30,30,30], 1)))
def test_progression(level, increase):
    build(MONK=level)
    room().party.members[0].sheet.speed = 25
    equip(Id.RAPIER)
    assert sheet(1).speed == 25 + increase and not sheet(1).specialSpeeds
    assert len(sheet(1).speedBonuses) == int(level >= 2)


@pytest.mark.parametrize("category,remaining", [
    (ArmorCategory.LIGHT, 40), (ArmorCategory.MEDIUM, 40), (ArmorCategory.HEAVY, 30),
])
def test_stack(category, remaining):
    build(BARBARIAN=5, MONK=6)
    gear(category)
    assert sheet(1).speed == 55
    assert slot("armor", "armor").is_success and sheet(1).speed == remaining
    assert slot("armor", "carried").is_success and sheet(1).speed == 55
    assert slot("shield", "offHand").is_success and sheet(1).speed == 40


@pytest.mark.parametrize("hand", ["mainHand","offHand"])
def test_shield(monkeypatch, hand):
    build(MONK=6, BARBARIAN=4)
    gear()
    assert sheet(1).speed == 45
    assert slot("shield", hand, "player-2").status_code == 403
    checkpoint(monkeypatch, room(), lambda: slot("shield", hand))
    assert sheet(1).speed == 30 and not sheet(1).speedBonuses[0].active
    checkpoint(monkeypatch, room(), lambda: slot("shield", "carried"))
    assert sheet(1).speed == 45


def test_special():
    build(MONK=6, RANGER=6)
    actor = room().party.members[0].sheet
    actor.specialSpeeds = [MovementRate(SpeedMode.FLY, 50), MovementRate(SpeedMode.BURROW, 10),
                           MovementRate(SpeedMode.CLIMB, 20)]
    actor.feats = [general_feat_feature(enum_key(GeneralFeatType.SPEEDY))]
    gear()
    assert sheet(1).speed == 65
    assert {r.mode: r.feet for r in sheet(1).specialSpeeds} == {
        SpeedMode.FLY:65, SpeedMode.BURROW:25, SpeedMode.CLIMB:65, SpeedMode.SWIM:65,
    }
    assert slot("shield", "mainHand").is_success
    assert sheet(1).speed == 50 and [r.feet for r in sheet(1).specialSpeeds] == [50,10,50,50]


def test_conditions():
    build(MONK=2)
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 40)]
    start()
    assert condition("longstrider").is_success and condition("hasted").is_success
    assert sheet(1).speed == 90 and sheet(1).specialSpeeds[0].feet == 110
    assert client.post(FIRST + "/exhaustion?playerKey=dm&level=2").is_success
    assert sheet(1).speed == 80 and sheet(1).specialSpeeds[0].feet == 100
    assert condition("grappled").is_success
    assert sheet(1).speed == sheet(1).specialSpeeds[0].feet == 0
    assert condition("grappled", False).is_success and load().is_success
    assert sheet(1).speed == sheet(1).specialSpeeds[0].feet == 5


def test_switch():
    build(MONK=2)
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 40)]
    start()
    assert travel("move", 25, mode="fly").is_success
    assert travel("move", 16).status_code == 409 and travel("move", 15).is_success
    assert travel("move", 10, mode="fly").is_success and travel("move", 1, mode="fly").status_code == 409


def test_dash(monkeypatch):
    build(MONK=6)
    gear()
    start()
    assert move().is_success and travel("move", 20).is_success
    checkpoint(monkeypatch, room(), lambda: slot("armor", "armor"))
    assert sheet(1).speed == 30 and sheet(1).movementSpent == 20
    checkpoint(monkeypatch, room(), lambda: step(False))
    assert [r.feet for r in sheet(1).dashes] == [45,30]
    assert travel("move", 86).status_code == 409 and travel("move", 85).is_success
    assert advance().is_success and not sheet(1).dashes


def test_review():
    build(MONK=6)
    gear()
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = step().json()["proposal"]
    assert "Dash +45 ft" in proposal["label"]
    assert slot("shield", "mainHand").is_success
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
    assert sheet(1).flurry.focus == 6 and not sheet(1).dashes
