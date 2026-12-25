"""SRD 5.2.1 p. 182. One impact per declared fall."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import ConditionType as C, DamageType, MovementRate, SpeedMode, SpellId
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, take, turn
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room

A = "player-1"


def jumper():
    return next(hero for hero in server.all_room_sheets(room()) if hero.id == A)


def fall(feet=10, entry="dry", **kwargs):
    params = dict(playerKey=A, feet=feet, entry=entry)
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST + "/fall", params=params | kwargs)


@pytest.mark.parametrize("feet,count", [(9, 0), (10, 1), (19, 1), (199, 19), (200, 20), (501, 20)])
def test_damage(monkeypatch, feet, count):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = fall(feet).json()
    assert len(result["roll"]["dice"]) == count
    assert result["resolution"]["damageTaken"] == count
    assert not room().pending_rolls
    server.rooms.clear()
    assert jumper().hp.current == 30 - count
    assert (C.PRONE in jumper().conditions) == bool(count)


@pytest.mark.parametrize("path", ["immune", "temp", "condition", "zero", "massive", "existing"])
def test_prone(monkeypatch, path):
    if path == "immune":
        room().damage_immunities[A] = [DamageType.BLUDGEONING]
    if path == "temp":
        room().temporary_hit_points[A] = 10
    if path == "condition":
        room().party.members[0].sheet.conditionImmunities = [C.PRONE]
    if path == "existing":
        assert condition("prone").is_success
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 6)
    distance = {"zero": 50, "massive": 100, "existing": 5}.get(path, 10)
    checkpoint(monkeypatch, room(), lambda: fall(distance))
    hero = jumper()
    assert (C.PRONE in hero.conditions) == (path not in ("immune", "condition"))
    if path == "zero":
        assert hero.hp.current == 0 and C.UNCONSCIOUS in hero.conditions
    if path == "massive":
        assert C.DEAD in hero.conditions
    if path == "temp":
        assert hero.hp.current == 30 and hero.hp.temporary == 4
    if path == "immune":
        assert hero.hp.current == 30


@pytest.mark.parametrize("entry,face,damage", [("liquid", 20, 5), ("athletics", 11, 5), ("athletics", 12, 2),
                                               ("acrobatics", 14, 5), ("acrobatics", 15, 2)])
def test_liquid(monkeypatch, entry, face, damage):
    start()
    assert advance().is_success
    monkeypatch.setattr("random.randint", lambda _, sides: face if sides == 20 else 5)
    checkpoint(monkeypatch, room(), lambda: fall(10, entry))
    assert jumper().hp.current == 30 - damage
    assert fall(10, "acrobatics").status_code == (200 if entry == "liquid" else 409)
    assert advance().is_success and fall(10, "athletics").is_success


def test_mitigation(monkeypatch):
    room().damage_resistances[A] = [DamageType.BLUDGEONING]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda _, sides: 19 if sides == 20 else 3)
    assert fall(10, "athletics").json()["resolution"]["damageTaken"] == 0
    assert jumper().hp.current == 30 and C.PRONE not in jumper().conditions


@pytest.mark.parametrize("status", ["prone", "stunned", "grappled"])
def test_flight(status):
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 30)]
    server.save_room_to_disk(room())
    start()
    assert travel("move", 30, mode="fly").is_success
    assert fall(flying=True).status_code == 409
    assert condition(status).is_success
    assert fall(flying=True, hover=True).status_code == 409
    assert fall(flying=True).is_success
    assert jumper().movementSpent == 30 and C.PRONE in jumper().conditions


def test_denials():
    assert fall(0).status_code == 400
    assert fall(playerKey="player-2").status_code == 403
    start()
    assert fall(turnId="stale").status_code == 409
    assert condition("incapacitated").is_success
    assert fall(entry="athletics").status_code in (400, 409)
    assert jumper().hp.current == 30
    assert fall(entry="liquid").is_success


@pytest.mark.parametrize("path", ["inspiration", "lucky", "concentration", "review"])
def test_resume(monkeypatch, path):
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    if path == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    if path == "concentration":
        room().party.members[0].sheet.askBeforeSave = True
        room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(room())
    start()
    if path == "review":
        assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    monkeypatch.setattr("random.randint", lambda _, sides: 2 if sides == 20 else 5)
    result = fall(10, "acrobatics").json()
    assert jumper().hp.current == 30
    if path == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    elif path == "lucky":
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    elif path == "concentration":
        url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
    else:
        assert "DC 15" in result["proposal"]["label"]
        url = BASE + "/proposals/" + result["proposal"]["id"] + "/approve?playerKey=dm"
    if path != "review":
        assert advance().status_code == 409
    monkeypatch.setattr("random.randint", lambda _, sides: 19 if sides == 20 else 5)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert jumper().hp.current == (25 if path == "concentration" else 28)
    assert C.PRONE in jumper().conditions and not room().active_concentrations
    assert take().is_success


def test_review_eligibility():
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert condition("stunned").is_success and not jumper().entryConditionAllowsReaction
    assert fall(entry="athletics", flying=True).status_code == 409
    assert not room().proposals
    proposal = fall(entry="liquid", flying=True).json()["proposal"]
    assert condition("stunned", False).is_success and jumper().entryConditionAllowsReaction
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
    assert jumper().hp.current == 30
