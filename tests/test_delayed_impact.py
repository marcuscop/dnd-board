"""SRD 5.2.1 pp. 10, 17, 51, 130, 182. One fall through multiple turns."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType as C, DamageType, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_acrobatic_movement import drop, setup
from test_cast_payment import checkpoint
from test_descent_sources import dismiss, options
from test_dodge import advance, condition, start, turn
from test_extra_attack import build
from test_fall_reaction import A, B, policy
from test_falling import fall, jumper
from test_ready_attack import left, retry
from test_timed_fall import minute, protect
from test_unarmed_actions import BASE, client, party, room, sheet


def begin(entry="protectedSlowLiquid", actor=B):
    caster = room().party.members[int(actor[-1]) - 1].sheet
    caster.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
    caster.spells = [wizard_spell_entry(SpellId.FEATHER_FALL)]
    if actor == A:
        caster.classes.append(CharacterClassLevel(ClassType.MONK, 4))
        server.save_room_to_disk(room())
    else:
        build(MONK=4)
    start()
    result = client.post(f"{BASE}/sheet/{actor}/spells/featherFall/rolls/effect",
                         params=dict(playerKey=actor, turnId=turn(), triggerId=A, confirmed=True,
                                     targets=json.dumps([A, B]), spellSlotLevel=1))
    assert result.is_success, result.text
    if actor == A:
        assert fall(180, entry).status_code == 409
    else:
        assert fall(180, entry).is_success
    return options(actor)[0]["castId"]


def land(entry="dry", feet=60, **kwargs):
    return fall(feet, entry, impactId=jumper().delayedImpact.id, **kwargs)


def test_trigger(monkeypatch):
    begin(actor=A)
    assert not left(R.REACTION) and not jumper().descent.remaining
    assert fall(180, "protected").is_success
    assert advance().is_success and advance().is_success
    assert left(R.REACTION)
    assert dismiss(options()[0]["castId"]).is_success
    assert land("slowLiquid").status_code == 409 and left(R.REACTION)
    assert drop("slowDry").status_code == 409


def test_dismiss(monkeypatch):
    key = begin()
    assert not left(R.REACTION) and not left(R.REACTION, B)
    checkpoint(monkeypatch, room(), lambda: dismiss(key, B))
    pending = jumper().delayedImpact
    assert pending.reduction == 20 and pending.distance == 180 and pending.remaining == 120 and pending.liquid
    assert not sheet(2).delayedImpact and not room().descents
    assert land("athletics").status_code == fall().status_code == 409
    assert land(playerKey=B).status_code == 403
    assert condition("stunned").is_success
    monkeypatch.setattr("random.randint", lambda *_: 5)
    checkpoint(monkeypatch, room(), lambda: land("liquid"))
    assert jumper().hp.current == 20 and C.PRONE in jumper().conditions and not jumper().delayedImpact
    assert fall(60, "liquid", impactId=pending.id).status_code == 409


@pytest.mark.parametrize("entry,face,total", [
    ("athletics", 20, 5), ("acrobaticsFirst", 20, 0), ("athleticsFirst", 1, 10), ("acrobatics", 1, 10)])
def test_order(monkeypatch, entry, face, total):
    key = begin()
    assert advance().is_success and not left(R.REACTION)
    assert dismiss(key, B).is_success
    assert land(entry).status_code == 409
    assert advance().is_success and left(R.REACTION)
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda _, sides: face if sides == 20 else 5)
    result = land(entry).json()
    assert result["entryCheck"] == (face == 20)
    roll = result["roll"]
    assert roll["total"] == total and sum(m["value"] for m in roll["modifierBreakdown"]) == total - 30
    assert not left(R.REACTION) and (C.PRONE in jumper().conditions) == bool(total)
    assert not jumper().delayedImpact and jumper().hp.current == 30 - total


def test_expiry(monkeypatch):
    build(MONK=4)
    protect()
    checkpoint(monkeypatch, room(), lambda: fall(680, "protectedSlow"))
    assert jumper().descent.reduction == 20
    checkpoint(monkeypatch, room(), minute)
    assert jumper().delayedImpact.remaining == 80
    room().damage_resistances[A] = [DamageType.BLUDGEONING]
    room().damage_vulnerabilities[A] = [DamageType.BLUDGEONING]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda _, sides: 20 if sides == 20 else 5)
    checkpoint(monkeypatch, room(), lambda: land("acrobatics", 90))
    assert jumper().hp.current == 18 and not jumper().delayedImpact


def test_resume(monkeypatch):
    key = begin()
    assert dismiss(key, B).is_success
    checkpoint(monkeypatch, room(), lambda: condition("featherFall"))
    assert not jumper().delayedImpact and jumper().descent.remaining == 120 and jumper().descent.reduction == 20
    assert advance().is_success and advance().is_success
    assert jumper().descent.remaining == 60
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not jumper().delayedImpact and not jumper().descent
    monkeypatch.setattr("random.randint", lambda *_: 5)
    assert fall().json()["roll"]["total"] == 5


def test_surface(monkeypatch):
    setup()
    protect()
    checkpoint(monkeypatch, room(), lambda: drop("protectedSlow", 50))
    assert not left(R.REACTION) and jumper().movementSpent == 10
    assert not jumper().delayedImpact and not jumper().descent and jumper().hp.current == 30


def test_review(monkeypatch):
    setup()
    protect()
    policy("approval")
    proposal = fall(150, "protectedSlow").json()["proposal"]
    assert "Slow Fall" in proposal["label"] and left(R.REACTION)
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    assert condition("stunned").is_success
    assert client.post(url, json={}).status_code == 409
    assert condition("stunned", False).is_success
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert not left(R.REACTION) and jumper().descent.reduction == 45


def test_correction(monkeypatch):
    key = begin()
    assert dismiss(key, B).is_success
    assert land("cancel").status_code == 403
    policy("approval")
    proposal = land().json()["proposal"]
    assert "prior Slow Fall" in proposal["label"]
    assert land("cancel", playerKey="dm").is_success
    assert client.post(f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm", json={}).status_code == 409
    assert not jumper().delayedImpact and not left(R.REACTION) and jumper().hp.current == 30


def test_cancel_checkpoint(monkeypatch):
    key = begin()
    assert dismiss(key, B).is_success
    checkpoint(monkeypatch, room(), lambda: land("cancel", playerKey="dm"))
    assert not room().impacts and not left(R.REACTION)


def test_inspiration(monkeypatch):
    key = begin()
    assert dismiss(key, B).is_success
    assert advance().is_success and advance().is_success
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda _, sides: 2 if sides == 20 else 5)
    result = land("acrobaticsFirst").json()
    assert jumper().delayedImpact and advance().status_code == 409
    url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda _, sides: 19 if sides == 20 else 5)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert jumper().hp.current == 30 and not jumper().delayedImpact and not left(R.REACTION)


def test_suppressed(monkeypatch):
    begin()
    room().suppressed_conditions[A] = [C.FEATHER_FALL]
    server.save_room_to_disk(room())
    assert jumper().delayedImpact.reduction == 20
    monkeypatch.setattr("random.randint", lambda *_: 5)
    checkpoint(monkeypatch, room(), lambda: land())
    assert jumper().hp.current == 20 and not jumper().delayedImpact and not jumper().descent


def test_toggle():
    key = begin()
    assert dismiss(key, B).is_success
    url = f"{BASE}/sheet/{A}/conditions/featherFall?playerKey={A}&active="
    assert client.post(url + "true").status_code == 409
    assert jumper().delayedImpact.reduction == 20
    protect()
    assert client.post(url + "false").status_code == 409
    assert jumper().descent.remaining == 120
