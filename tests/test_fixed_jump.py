"""SRD pp. 51, 143, 183–185, 214. One movement payment for each chosen grant."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, EquipmentSlot as S, SpellId
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_extra_attack import build
from test_fall_reaction import A, B, policy
from test_jumping import configure
from test_movement_actions import move
from test_prone_movement import travel
from test_ready_attack import left, retry
from test_step_wind import step
from test_unarmed_actions import BASE, client, party, room, sheet
from test_unarmored_movement import slot

SPELL, BOOTS = "jumpSpell", "springingBoots"


def gear(speed=30, owner=A):
    config = room().party.members[0].sheet
    config.speed = speed
    config.equipment = [replace(equipment_item(EquipmentId.BOOTS_OF_STRIDING_AND_SPRINGING),
                                id="boots", attunedTo=owner, slot=S.FEET)]
    server.save_room_to_disk(room())


def jump(n=30, source=SPELL, kind="long", **params):
    return travel(kind, n, jumpSource=source, **params)


def available():
    return {g.source for g in sheet(1).fixedJumps if g.available}


@pytest.mark.parametrize("first,second", [(SPELL, BOOTS), (BOOTS, SPELL)])
def test_independent(monkeypatch, first, second):
    gear()
    configure(8, 3)
    assert condition("jump").is_success
    assert jump(31, first).status_code == 409
    assert jump(1, first, dexterity=True).status_code == 400
    assert jump(1, first, approach="fresh").status_code == 400
    checkpoint(monkeypatch, room(), lambda: jump(2, first))
    assert sheet(1).movementSpent == 10 and jump(5, first, "high").status_code == 409
    result = jump(30, second, "high", heightInches=72).json()
    assert "reach 39 ft" in result["outcome"] and sheet(1).movementSpent == 20
    assert not available() and left(R.ACTION) and left(R.BONUS_ACTION) and left(R.REACTION)
    assert travel("long", 9, dexterity=True).is_success and sheet(1).movementSpent == 29
    assert advance().is_success and not sheet(1).fixedJumps
    assert advance().is_success and available() == {R.JUMP_SPELL, R.SPRINGING_BOOTS}


def test_reapply():
    gear()
    start()
    assert condition("jump").is_success
    assert jump().is_success and jump(30, BOOTS).is_success
    assert condition("jump", False).is_success and condition("jump").is_success
    assert slot("boots", "carried").is_success and slot("boots", "feet").is_success
    assert travel("correct", 0, playerKey="dm").is_success
    assert move().is_success and not available()
    assert jump().status_code == jump(30, BOOTS).status_code == 409


@pytest.mark.parametrize("focused", [False, True])
def test_step(monkeypatch, focused):
    build(MONK=2)
    gear()
    start()
    assert condition("jump").is_success and step(focused).is_success
    maximum = 60 if focused else 30
    for source, kind in [(SPELL, "long"), (BOOTS, "high")]:
        assert jump(maximum + 1, source, kind).status_code == 409
        checkpoint(monkeypatch, room(), lambda: jump(maximum, source, kind))
    assert sheet(1).movementSpent == 20


def test_cost():
    gear()
    start()
    assert travel("move", 10).is_success
    assert jump(11, BOOTS, difficult=True).status_code == 409
    assert jump(6, BOOTS, drag=True, difficult=True).status_code == 409
    assert jump(5, BOOTS, drag=True, difficult=True).json()["movementSpent"] == 30


def test_denials():
    gear(owner=B)
    start()
    assert not available() and jump(1, BOOTS).status_code == 409
    assert jump(1, "bad").status_code == 400
    assert jump(1, "action").status_code == 409
    assert condition("jump").is_success
    assert jump(1, kind="move").status_code == 400
    assert jump(playerKey=B).status_code == 403 and jump(turnId="stale").status_code == 409
    assert condition("grappled").is_success and jump().status_code == 409
    assert condition("grappled", False).is_success and travel("drop").is_success
    assert jump().status_code == 409 and available() == {R.JUMP_SPELL}
    assert advance().is_success and jump().status_code == 409


def test_suppression():
    start()
    assert condition("jump").is_success
    room().suppressed_conditions[A] = [C.JUMP]
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert not available() and jump().status_code == 409


def test_obstacle(monkeypatch):
    start()
    assert condition("jump").is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = jump(checkOnly=True, vault=True).json()["roll"]
    assert "7.5 ft" in result["label"] and not result["testSucceeded"]
    assert available() and not sheet(1).movementSpent


@pytest.mark.parametrize("path", ["inspiration", "lucky", "fail"])
def test_landing(monkeypatch, path):
    gear()
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    if path == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    attempt = lambda: jump(30, BOOTS, landing=True)
    if path != "fail":
        result = attempt().json()
        assert available() and not sheet(1).movementSpent and advance().status_code == 409
        if path == "inspiration":
            url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
        else:
            url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
        monkeypatch.setattr("random.randint", lambda *_: 19)
        attempt = lambda: client.post(url)
    checkpoint(monkeypatch, room(), attempt)
    assert not available() and sheet(1).movementSpent == 10
    assert (C.PRONE in sheet(1).conditions) == (path == "fail")


def test_review(monkeypatch):
    gear()
    start()
    policy("approval")
    proposal = jump(29, BOOTS).json()["proposal"]
    assert "Boots of Striding" in proposal["label"] and "spend 10 ft" in proposal["label"]
    approve = lambda: client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={})
    assert slot("boots", "carried").is_success and approve().status_code == 409
    assert slot("boots", "feet").is_success and available()
    retry(monkeypatch, approve)
    assert not available() and sheet(1).movementSpent == 10


@pytest.mark.parametrize("speed", [20, 40])
def test_boots(monkeypatch, speed):
    gear(speed)
    start()
    assert sheet(1).speed == max(30, speed)
    assert jump(30, BOOTS).is_success and sheet(1).speed == max(30, speed)
    checkpoint(monkeypatch, room(), lambda: condition("dead"))
    assert sheet(1).equipment[0].attunedTo is None and not sheet(1).fixedJumps
    assert condition("dead", False).is_success and sheet(1).speed == speed


def test_cast(monkeypatch):
    build(WIZARD=3, MONK=2)
    room().party.members[0].sheet.spells = [wizard_spell_entry(SpellId.JUMP)]
    server.save_room_to_disk(room())
    start()
    response = client.post(FIRST + "/spells/jump/rolls/effect", params=dict(
        playerKey=A, turnId=turn(), spellSlotLevel=2))
    assert response.is_success, response.text
    key = response.json()["roll"]["id"]
    url = f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId={A}"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not left(R.BONUS_ACTION) and step().status_code == 409
    assert jump(31).status_code == 409 and jump().is_success and not available()


def test_extra_turn(monkeypatch):
    from test_opening_turns import begin, configure as thief, roster
    thief()
    assert condition("jump").is_success
    assert begin(roster(1), A, A).is_success
    assert jump().is_success and not available()
    checkpoint(monkeypatch, room(), advance)
    assert room().encounter.extraTurn and jump().is_success


def test_transport(monkeypatch):
    from test_held_movement import hold, carry
    hold()
    assert condition("jump").is_success
    assert carry(step="long", feet=21, jumpSource=SPELL).status_code == 409
    checkpoint(monkeypatch, room(), lambda: carry(step="long", feet=20, jumpSource=SPELL))
    assert sheet(1).movementSpent == 30 and not available() and not sheet(2).movementSpent
