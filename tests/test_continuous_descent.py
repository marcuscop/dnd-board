"""SRD pp. 102–103, 130, 182, 204, 238. Wear at the trigger, one route at a time."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, EquipmentSlot as S, EquipmentType
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS, EquipmentId, WornDescent, equipment_item
from dnd_board.rules.shared.resources import ResourceId as R
from test_cast_payment import checkpoint
from test_delayed_impact import land
from test_descent_sources import dismiss, options
from test_dodge import advance, condition, start
from test_extra_attack import build
from test_fall_reaction import A, B, cast, policy, setup
from test_falling import fall, jumper
from test_held_gear import equip
from test_ready_attack import left
from test_timed_fall import minute, protect
from test_unarmed_actions import BASE, client, party, room, sheet

RING = EquipmentId.RING_OF_FEATHER_FALLING


def ring(**kwargs):
    return replace(equipment_item(RING), **(dict(id="band", name="Cloud", slot=S.FINGER, attunedTo=A) | kwargs))


def wear(*items):
    room().party.members[0].sheet.equipment = list(items or [ring()])
    server.save_room_to_disk(room())
    server.rooms.clear()


@pytest.mark.parametrize("bad", [
    dict(slot=S.CARRIED), dict(slot=S.OFF_HAND), dict(attunedTo=None), dict(attunedTo=B),
    dict(quantity=2), dict(itemType=EquipmentType.WEAPON), dict(definitionId=None, name=RING.value)])
def test_eligibility(bad):
    wear(ring(**bad))
    assert not jumper().descent and fall(90, "protected").status_code == 409


def test_attunement():
    wear(ring(), ring(id="copy"))
    assert not jumper().descent
    copies = [ring(id=str(i), definitionId=None) for i in range(3)]
    wear(ring(), *copies)
    assert not jumper().descent
    wear(ring(), *copies[:2])
    assert jumper().descentRates == (60,)


def test_wear(monkeypatch):
    wear(ring(slot=S.CARRIED))
    assert equip("band", "finger", B).status_code == 403
    assert equip("band", "mainHand").status_code == 400
    checkpoint(monkeypatch, room(), lambda: equip("band", "finger"))
    assert jumper().descent.worn == ("band",) and not jumper().descent.condition
    assert not room().descents and not options()
    assert fall().status_code == 409 and fall(10, "protected", hover=True).status_code == 409


def test_repeat(monkeypatch):
    wear()
    start()
    assert condition("prone").is_success and condition("stunned").is_success
    checkpoint(monkeypatch, room(), lambda: fall(60, "protectedLiquid"))
    assert not room().descents and jumper().hp.current == 30 and C.PRONE in jumper().conditions
    assert left(R.REACTION) and not jumper().underwater
    assert fall(61, "protected").is_success and jumper().descent.remaining == 1
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not room().descents and jumper().descent.worn and jumper().hp.current == 30


def test_long(monkeypatch):
    wear()
    assert fall(1261, "protected").is_success
    checkpoint(monkeypatch, room(), minute)
    assert jumper().descent.remaining == 601 and not jumper().delayedImpact
    assert minute().is_success and jumper().descent.remaining == 1
    assert minute().is_success and not room().descents


def test_remove(monkeypatch):
    build(MONK=4)
    wear()
    start()
    assert fall(120, "protectedSlowLiquid").is_success
    checkpoint(monkeypatch, room(), lambda: equip("band", "carried"))
    assert jumper().delayedImpact.remaining == 60 and jumper().delayedImpact.liquid
    assert jumper().equipment[0].attunedTo == A and not left(R.REACTION)
    assert equip("band", "finger").is_success and not jumper().descent
    monkeypatch.setattr("random.randint", lambda *_: 5)
    checkpoint(monkeypatch, room(), lambda: land("liquid"))
    assert jumper().hp.current == 20 and jumper().descent.worn and not jumper().delayedImpact


@pytest.mark.parametrize("loss", ["remove", "dismiss", "land"])
def test_overlap(monkeypatch, loss):
    setup(encounter=False)
    wear()
    assert cast().is_success
    assert fall(700 if loss != "land" else 65, "protected").is_success
    if loss == "remove":
        checkpoint(monkeypatch, room(), lambda: equip("band", "carried"))
        assert jumper().descent.rounds == 10 and jumper().descent.remaining == 640
        assert minute().is_success and jumper().delayedImpact.remaining == 100
    elif loss == "dismiss":
        key = options()[0]["castId"]
        checkpoint(monkeypatch, room(), lambda: dismiss(key))
        assert not jumper().delayedImpact and not jumper().descent.condition
        assert jumper().descent.remaining == 640 and not options()
        assert minute().is_success and jumper().descent.remaining == 40
    else:
        start()
        assert advance().is_success
        checkpoint(monkeypatch, room(), advance)
        assert options()[0]["recipients"] == ["Hero3"]
        assert jumper().descent.worn and not jumper().descent.condition


def test_expiry(monkeypatch):
    wear()
    protect()
    assert fall(780, "protected").is_success
    checkpoint(monkeypatch, room(), minute)
    assert C.FEATHER_FALL not in jumper().conditions and jumper().descent.remaining == 120
    assert not jumper().delayedImpact
    assert minute().is_success and not room().descents and not jumper().delayedImpact


def test_late():
    wear(ring(slot=S.CARRIED))
    protect()
    assert fall(660, "protected").is_success
    assert equip("band", "finger").is_success
    assert minute().is_success and jumper().delayedImpact.remaining == 60


def test_lost_attunement():
    wear()
    assert fall(100, "protected").is_success
    wear(ring(attunedTo=None))
    assert not jumper().descent and jumper().delayedImpact.remaining == 40


def test_review():
    wear()
    policy("approval")
    proposal = fall(90, "protected").json()["proposal"]
    assert "Cloud" in proposal["label"] and "while worn" in proposal["label"]
    assert equip("band", "carried").is_success
    assert client.post(f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm", json={}).status_code == 409
    assert not room().descents and not room().impacts


def test_conflict(monkeypatch):
    monkeypatch.setitem(EQUIPMENT_DEFINITIONS, RING, replace(EQUIPMENT_DEFINITIONS[RING], wornDescent=WornDescent(30)))
    wear()
    protect()
    assert jumper().descentRates == (30, 60) and fall(100, "protected").status_code == 409
    assert condition("featherFall", False).is_success
    assert fall(100, "protected").is_success and jumper().descent.remaining == 70
    protect()
    assert minute().is_success and jumper().descent.remaining == 40


def test_ruling(monkeypatch):
    monkeypatch.setitem(EQUIPMENT_DEFINITIONS, RING, replace(EQUIPMENT_DEFINITIONS[RING], wornDescent=WornDescent(30)))
    wear()
    protect()
    url = f"{BASE}/sheet/{A}/descent-rate"

    def choose(rate, **kw):
        return client.post(url, params=dict(routeId="", playerKey="dm", rate=rate) | kw)

    assert choose(30, playerKey=A).status_code == 403 and choose(45).status_code == 409
    checkpoint(monkeypatch, room(), lambda: choose(30))
    assert jumper().descent.chosenRate == 30
    assert fall(660, "protected").is_success and jumper().descent.remaining == 630
    assert choose(60).status_code == 409
    checkpoint(monkeypatch, room(), lambda: choose(60, routeId=jumper().descent.routeId))
    assert jumper().descent.remaining == 630
    checkpoint(monkeypatch, room(), minute)
    assert jumper().descent.remaining == 60 and not jumper().descent.chosenRate


@pytest.mark.parametrize("timed", [True, False])
def test_death(monkeypatch, timed):
    wear()
    if timed:
        protect()
    assert fall(170, "protected").is_success
    checkpoint(monkeypatch, room(), lambda: condition("unconscious"))
    assert jumper().descent.worn and jumper().equipment[0].attunedTo == A
    checkpoint(monkeypatch, room(), lambda: condition("dead"))
    assert jumper().equipment[0].slot == S.FINGER and jumper().equipment[0].attunedTo is None
    assert condition("dead", False).is_success
    if timed:
        assert not jumper().descent.worn and jumper().descent.remaining == 110
        assert not jumper().delayedImpact
    else:
        assert not jumper().descent and jumper().delayedImpact.remaining == 110
