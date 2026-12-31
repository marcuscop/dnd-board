"""SRD 5.2.1 pp. 51, 182. Choose a Reaction before rolling fall damage."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import ConditionType as C, DamageType, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from test_acrobatic_movement import drop, setup
from test_cast_payment import checkpoint
from test_dodge import advance, condition, start
from test_extra_attack import build
from test_falling import A, fall, jumper
from test_ready_attack import left, retry
from test_unarmed_actions import BASE, client, party, room, sheet
from test_unarmored_movement import gear, slot


@pytest.mark.parametrize("level", [3, 4, 9, 20])
def test_level(monkeypatch, level):
    build(MONK=level, **({"FIGHTER": 3} if level < 20 else {}))
    gear()
    assert slot("armor", "armor").is_success and slot("shield", "offHand").is_success
    start()
    monkeypatch.setattr("random.randint", lambda *_: 6)
    response = fall(250, "slowDry")
    if level < 4:
        assert response.status_code == 409 and left(R.REACTION)
        return
    roll = response.json()["roll"]
    assert len(roll["dice"]) == 20 and roll["total"] == 120 - level * 5
    assert roll["modifierBreakdown"][0]["source"] == "Slow Fall"
    assert not left(R.REACTION)


@pytest.mark.parametrize("feet,loss", [(5, 0), (10, 0), (40, 0), (50, 2)])
def test_damage(monkeypatch, feet, loss):
    build(MONK=4)
    room().damage_resistances[A] = [DamageType.BLUDGEONING]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 5)
    result = fall(feet, "slowDry").json()
    assert result["roll"]["modifier"] == -min(20, feet // 10 * 5)
    assert result["resolution"]["damageTaken"] == loss
    assert jumper().hp.current == 30 - loss and (C.PRONE in jumper().conditions) == bool(loss)


@pytest.mark.parametrize("first,second", [("slowLiquid","athletics"), ("acrobatics","slowDry"), ("slowDry","slowLiquid")])
def test_reaction(monkeypatch, first, second):
    setup()
    assert advance().is_success
    monkeypatch.setattr("random.randint", lambda *_: 4)
    checkpoint(monkeypatch, room(), lambda: fall(10, first))
    assert not left(R.REACTION) and fall(10, second).status_code == 409
    assert advance().is_success and fall(10, second).is_success


@pytest.mark.parametrize("status", ["stunned", "slowed"])
def test_denials(status):
    setup()
    assert fall(entry="slowDry", playerKey="player-2").status_code == 403
    assert fall(entry="slowDry", turnId="old").status_code == 409
    assert condition(status).is_success
    assert fall(entry="slowLiquid").status_code == 409
    assert jumper().hp.current == 30 and left(R.REACTION)


@pytest.mark.parametrize("entry", ["slowDry", "slowLiquid"])
def test_segment(monkeypatch, entry):
    setup()
    monkeypatch.setattr("random.randint", lambda *_: 6)
    checkpoint(monkeypatch, room(), lambda: drop(entry, 80))
    assert sheet(1).movementSpent == 10 and not left(R.REACTION)
    assert jumper().hp.current == 27 and C.PRONE in jumper().conditions


def test_review(monkeypatch):
    setup()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = fall(20, "slowLiquid").json()["proposal"]
    assert "Slow Fall" in proposal["label"] and "45" in proposal["label"] and "liquid" in proposal["label"]
    assert left(R.REACTION) and jumper().hp.current == 30
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    assert condition("incapacitated").is_success
    assert client.post(url, json={}).status_code == 409 and left(R.REACTION)
    assert condition("incapacitated", False).is_success
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert not left(R.REACTION) and jumper().hp.current == 30 and C.PRONE not in jumper().conditions


def test_concentration(monkeypatch):
    setup()
    room().party.members[0].sheet.askBeforeSave = True
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 6)
    result = drop("slowDry", 80).json()
    assert advance().status_code == 409
    url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not room().active_concentrations and not left(R.REACTION)
    assert jumper().hp.current == 27 and C.PRONE in jumper().conditions and sheet(1).movementSpent == 10


def test_defenses(monkeypatch):
    build(MONK=4)
    room().damage_resistances[A] = [DamageType.BLUDGEONING]
    room().damage_vulnerabilities[A] = [DamageType.BLUDGEONING]
    room().temporary_hit_points[A] = 15
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 3)
    result = fall(110, "slowLiquid").json()
    assert result["resolution"]["damageTaken"] == 12 and "entryCheck" not in result
    assert jumper().hp.temporary == 3 and jumper().hp.current == 30 and C.PRONE in jumper().conditions


def test_zero(monkeypatch):
    setup()
    assert condition("prone").is_success
    room().party.members[0].sheet.askBeforeSave = True
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 6)
    checkpoint(monkeypatch, room(), lambda: fall(5, "slowDry", flying=True))
    assert not left(R.REACTION) and A in room().active_concentrations and C.PRONE in jumper().conditions
