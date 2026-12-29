"""SRD 5.2.1 pp. 17, 184–185. Replace the zero-HP result before committing damage."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition
from test_first_aid import A, B, aid, hp
from test_unarmed_actions import BASE, client, party, room, sheet


@pytest.fixture(autouse=True)
def setup(monkeypatch, party):
    for item in room().party.members[0].sheet.equipment:
        item.inventoryManaged = True
    monkeypatch.setattr("random.randint", lambda a, b: min(14, b))
    assert hp(1).is_success


def hit(attack="club", **kwargs):
    params = dict(playerKey=A, attackId=attack, targets=json.dumps([B]))
    return client.post(FIRST + "/rolls/attack", params=params | kwargs)


def choose(value=True, actor=A):
    return client.post(BASE + "/save-choices/" + room().pending_save.id, params=dict(playerKey=actor, knockout=value))


def rest(kind="short"):
    return client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + kind)


def knock():
    response = hit()
    assert response.is_success, response.text
    assert room().pending_save
    response = choose()
    assert response.is_success, response.text
    assert sheet().knockoutResting


@pytest.mark.parametrize("attack,current", [("club", 7), ("unarmedStrike", 1)])
def test_choice(monkeypatch, attack, current):
    assert hp(current).is_success
    assert hit(attack).is_success
    choice = room().pending_save.public()
    assert choice["knockout"] and choice["sheetId"] == A and "Hero2" in choice["label"]
    assert room().hit_points[B] == current and B not in room().death_saves
    assert choose(actor=B).status_code == 403
    path = BASE + "/save-choices/" + choice["id"] + "?playerKey=" + A
    assert client.post(path + "&fail=true").status_code == 400
    assert aid().status_code == 409
    checkpoint(monkeypatch, room(), choose)
    assert client.post(path + "&knockout=true").status_code == 404
    assert room().hit_points[B] == 1 and not sheet().deathSaves and sheet().knockoutResting
    assert set(sheet().conditions) == {C.UNCONSCIOUS, C.PRONE}


def test_decline(monkeypatch):
    assert hit().is_success
    checkpoint(monkeypatch, room(), lambda: choose(False, "dm"))
    assert room().hit_points[B] == 0 and sheet().deathSaves and not room().knockouts


@pytest.mark.parametrize("path", ["short", "long", "aid", "condition", "initiative", "table"])
def test_exits(monkeypatch, path):
    knock()
    server.rooms.clear()
    if path == "aid":
        monkeypatch.setattr("random.randint", lambda a, b: 9)
        assert not aid().json()["roll"]["testSucceeded"] and sheet().knockoutResting
        monkeypatch.setattr("random.randint", lambda a, b: 10)
        checkpoint(monkeypatch, room(), aid)
    elif path == "condition":
        checkpoint(monkeypatch, room(), lambda: condition("unconscious", False, actor=2))
    elif path in ("initiative", "table"):
        url = BASE + "/encounter/initiative?playerKey=dm"
        assert client.post(url + "&fixed=true", json=[B]).is_success and sheet().knockoutResting
        body = [B]
        if path == "table":
            totals = {A: 9, B: 4}
            assert client.post(url, json=dict(tableTotals=totals, rolled=[A])).is_success
            assert sheet().knockoutResting
            body = dict(tableTotals=totals, rolled=[B])
        checkpoint(monkeypatch, room(), lambda: client.post(url, json=body))
        assert sheet().knockoutResting is False and C.UNCONSCIOUS in sheet().conditions
        return
    else:
        checkpoint(monkeypatch, room(), lambda: rest(path))
    assert not room().knockouts and not sheet().deathSaves
    assert room().hit_points[B] == (30 if path == "long" else 1)
    assert sheet().conditions == [C.PRONE]


def card(*effects):
    from dnd_board.character_sheet import DiceType, RollPayload, RollResolutionMode, RollSource, SheetSectionType
    from dnd_board.rules.shared.effects import ApplyEffect, SequenceEffect
    roll = RollPayload(
        id="sequence", sheetId=A, tokenId=A, roller=A,
        source=RollSource(SheetSectionType.ABILITIES, "sequence", "effect"), sourceLabel="Sequence",
        resolution=RollResolutionMode.NONE, label="Sequence", iconUrl=None, dice=[], diceType=DiceType.D20,
        die="", modifier=0, modifierBreakdown=[], total=0, createdAt=1,
        pendingEffect=SequenceEffect([ApplyEffect(e) for e in effects]),
    )
    room().pending_rolls[server.roll_queue_key(roll)] = roll
    return lambda: client.post(BASE + "/rolls/sequence/resolve?targetSheetId=player-2&playerKey=dm")


@pytest.mark.parametrize("path", ["heal", "damage", "dying", "twenty", "independent", "aid"])
def test_recovery(monkeypatch, path):
    from test_ordered_hp import damage, heal, temporary
    if path in ("independent", "aid"):
        assert condition("unconscious", actor=2).is_success
        response = hit()
        assert response.is_success
        proposal = response.json()["proposal"]
        assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm",
                           json={"withinFiveFeet": True}).is_success
        assert choose().is_success
    else:
        knock()
    assert card(temporary(4), heal(0))().is_success
    assert sheet().knockoutResting and room().hit_points[B] == 1
    if path == "damage":
        checkpoint(monkeypatch, room(), card(damage(1)))
        assert sheet().knockoutResting is False and room().temporary_hit_points[B] == 3
        assert rest().is_success and C.UNCONSCIOUS in sheet().conditions
        assert aid().is_success and not room().knockouts
        return
    if path in ("dying", "twenty"):
        assert card(damage(5))().is_success and sheet().deathSaves and sheet().knockoutResting is False
        if path == "twenty":
            monkeypatch.setattr("random.randint", lambda a, b: 20)
            checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/player-2/rolls/death-saving-throw?playerKey=player-2"))
        else:
            checkpoint(monkeypatch, room(), card(heal(1)))
    elif path == "aid":
        checkpoint(monkeypatch, room(), aid)
    else:
        checkpoint(monkeypatch, room(), card(heal(4)))
    assert not room().knockouts and not sheet().deathSaves and C.PRONE in sheet().conditions
    assert (C.UNCONSCIOUS in sheet().conditions) == (path in ("independent", "aid"))


@pytest.mark.parametrize("path", ["miss", "absorb", "resist", "immune", "zero", "damage", "ranged"])
def test_denials(monkeypatch, path):
    from dnd_board.character_sheet import AttackRangeType, DamageType
    if path == "miss":
        monkeypatch.setattr("random.randint", lambda a, b: 1)
    elif path == "absorb":
        room().temporary_hit_points[B] = 7
    elif path == "immune":
        room().damage_immunities[B] = [DamageType.BLUDGEONING]
    elif path == "resist":
        room().damage_resistances[B] = [DamageType.BLUDGEONING]
        assert hp(4).is_success
    elif path == "zero":
        assert hp(0).is_success
    if path in ("damage", "ranged", "zero"):
        url = FIRST + "/rolls/" + ("damage" if path == "damage" else "attack")
        roll = client.post(url + "?playerKey=player-1&attackId=club").json()["roll"]
        if path == "ranged":
            next(iter(room().pending_rolls.values())).attackRange = AttackRangeType.RANGED
        url = BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=" + B
        assert client.post(url + ("&withinFiveFeet=true" if path == "zero" else "")).is_success
        assert room().hit_points[B] == 0
    else:
        assert hit().is_success
        assert room().hit_points[B] == 1
    assert not room().pending_save and not room().knockouts


@pytest.mark.parametrize("path", ["dice", "long", "sequence", "newCause"])
def test_interrupted(monkeypatch, path):
    from test_ordered_hp import damage, heal
    knock()
    if path == "newCause":
        checkpoint(monkeypatch, room(), lambda: condition("unconscious", actor=2))
        assert aid().is_success
        assert C.UNCONSCIOUS in sheet().conditions and not room().knockouts
        return
    if path == "sequence":
        checkpoint(monkeypatch, room(), card(heal(2), damage(4)))
        assert not room().knockouts and sheet().deathSaves and C.UNCONSCIOUS in sheet().conditions
        assert card(heal(1))().is_success
    else:
        assert client.post(BASE + "/encounter/initiative?playerKey=dm", json=[B]).is_success
        assert sheet().knockoutResting is False
        if path == "dice":
            spend = [{"sheetId": B, "resourceId": "hitDieD10", "count": 1}]
            checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=short", json=spend))
        else:
            checkpoint(monkeypatch, room(), lambda: rest("long"))
        assert room().hit_points[B] > 1
    assert not room().knockouts and sheet().conditions == [C.PRONE]


@pytest.mark.parametrize("choose_ko", [True, False])
def test_massive(monkeypatch, choose_ko):
    from dnd_board.application.room_state import ActiveConcentration
    from dnd_board.character_sheet import SpellId
    room().party.members[1].maxHp = 4
    room().active_concentrations[B] = ActiveConcentration(B, SpellId.HUNTER_S_MARK, "Hunter’s Mark", [], markedTargetId=A, markHours=1)
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.HUNTER_S_MARK, "Hunter’s Mark", [], markedTargetId=B, markHours=1)
    server.save_room_to_disk(room())
    roll = client.post(FIRST + "/rolls/attack?playerKey=player-1&attackId=club").json()["roll"]
    assert client.post(BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=" + B).is_success
    assert room().pending_save and B in room().active_concentrations
    checkpoint(monkeypatch, room(), lambda: choose(choose_ko))
    assert (C.DEAD in sheet().conditions) != choose_ko
    assert bool(room().knockouts) == choose_ko
    assert B not in room().active_concentrations
    assert room().active_concentrations[A].canMoveMark != choose_ko


def test_exhaustion(monkeypatch):
    knock()
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/player-2/exhaustion?playerKey=dm&level=6"))
    assert C.DEAD in sheet().conditions and not room().knockouts


@pytest.mark.parametrize("accept", [True, False])
def test_repeat_hit(monkeypatch, accept):
    knock()
    saved = server.save_path(room().id).read_bytes()
    proposal = hit().json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"withinFiveFeet": True}).is_success
    assert room().pending_save and server.save_path(room().id).read_bytes() == saved
    assert sheet().knockoutResting and room().hit_points[B] == 1
    checkpoint(monkeypatch, room(), lambda: choose(accept))
    assert sheet().knockoutResting is accept
    assert bool(sheet().deathSaves) != accept


@pytest.mark.parametrize("suppressed", [C.UNCONSCIOUS, C.PRONE])
def test_suppressed_posture(suppressed):
    room().suppressed_conditions[B] = [suppressed]
    server.save_room_to_disk(room())
    knock()
    assert C.PRONE not in sheet().conditions
