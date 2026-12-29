"""SRD 5.2.1 pp. 17, 98. Oil coating, separate from ground Oil and fuel."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import (
    DamageCoating, DamageType as D, DiceType, RollDamageComponent, SpellId, SpellSaveOutcome,
    build_damage_roll_payload, resolved_damage_total_and_outcome,
)
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_alchemists_fire import A, B, flasks, stock, throw
from test_burning import fire, sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_ready import declare
from test_ready_attack import left, normal_attack, weapons
from test_unarmed_actions import BASE, answer, client, party, room


def oils():
    return [i for i in sheet(1).equipment if i.definitionId == EquipmentId.OIL]


@pytest.fixture(autouse=True)
def oil(stock):
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="grant", item="oil")).is_success
    item, = oils()
    assert item.weight == 1
    return item.id


def toss(key=A, **updates):
    params = dict(playerKey=key)
    if room().encounter:
        params["turnId"] = turn()
    body = dict(item=oils()[0].id if oils() else "missing", quantity=1, target=B, feet=20, confirmed=True)
    return client.post(FIRST + "/oil", params=params, json=body | updates)


def dry(key="dm", revision=None):
    return client.post(BASE + "/sheet/player-2/dry-coating",
                       params=dict(playerKey=key, revision=revision or sheet(2).coating.revision))


@pytest.mark.parametrize("face,coated", [(10, True), (11, False)])
def test_attack(monkeypatch, face, coated):
    start()
    assert condition("blinded").is_success
    monkeypatch.setattr("random.randint", lambda _, high: face if high == 20 else pytest.fail("damage on Oil"))
    checkpoint(monkeypatch, room(), toss)
    assert bool(sheet(2).coating) == coated and not sheet(2).burning and sheet(2).hp.current == 30
    assert not oils() and flasks() and not left(ResourceId.ACTION)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert normal_attack().is_success and normal_attack().status_code == 409


def test_denial(oil, stock):
    start()
    assert toss(key=B).status_code == 403
    assert toss(item=stock).status_code == throw(item=oil).status_code == 409
    for update in [dict(feet=21), dict(target="missing"), dict(confirmed=False), dict(quantity=2)]:
        assert not toss(**update).is_success
    assert condition("fullCover", actor=2).is_success and toss().status_code == 409
    assert left(ResourceId.ACTION) and oils() and not sheet(2).coating


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = toss().json()["proposal"]
    assert "Oil → Hero2" in proposal["label"] and oils() and left(ResourceId.ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [A]}).status_code == 400
    assert condition("fullCover", actor=2).is_success and client.post(url, json={}).status_code == 409
    assert condition("fullCover", False, actor=2).is_success and condition("halfCover", actor=2).is_success
    monkeypatch.setattr("random.randint", lambda *_: 9)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not sheet(2).coating and not oils() and not left(ResourceId.ACTION)


def test_refresh_and_dry(monkeypatch):
    room().party.members[0].sheet.equipment[-1] = equipment_item(EquipmentId.OIL, quantity=2)
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss(quantity=2).is_success and oils()[0].weight == 1
    first = sheet(2).coating
    start()
    assert sheet(2).coating.turns == 9
    checkpoint(monkeypatch, room(), toss)
    second = sheet(2).coating
    assert first.revision != second.revision and second.turns == 10
    assert dry(key=B).status_code == 403 and dry(revision=first.revision).status_code == 409
    assert sheet(2).coating == second
    checkpoint(monkeypatch, room(), dry)
    assert not sheet(2).coating and dry(revision=second.revision).status_code == 409


def test_repeated_fire(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda *_: 2)
    assert toss().is_success and throw().is_success
    assert not oils() and not flasks() and sheet(2).hp.current == 23 and sheet(2).burning
    assert any("Oil +5 Fire" in e.summary for e in room().events)
    checkpoint(monkeypatch, room(), advance)
    assert sheet(2).hp.current == 16 and sheet(2).coating.turns == 10
    assert advance().is_success and sheet(2).coating.turns == 9
    assert advance().is_success and sheet(2).hp.current == 9


def test_expiry(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss(target=A, feet=0).is_success
    for _ in range(19):
        assert advance().is_success
    assert sheet(1).coating.turns == 1 and fire().is_success
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).hp.current == 29 and not sheet(1).coating and sheet(1).burning


@pytest.mark.parametrize("kind", ["shortRest", "longRest"])
def test_rest(monkeypatch, kind):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().is_success and sheet(2).coating
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + kind))
    assert not sheet(2).coating


def test_ready(monkeypatch):
    start()
    assert declare("attack").is_success and advance().is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    plan = sheet(1).readied[0].id
    assert toss(readied=plan).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: toss(readied=plan, finished=True))
    assert not left(ResourceId.REACTION) and not sheet(1).readied and not oils()
    assert sheet(2).coating.anchor == B and advance().is_success and sheet(2).coating.turns == 10
    assert advance().is_success and sheet(2).coating.turns == 9


def test_choice(monkeypatch, oil):
    room().party.members[1].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    start()
    assert toss().json() == {"roomId": room().id}
    assert advance().status_code == 409 and answer(key=1).status_code == 403
    server.rooms.clear()
    assert not sheet(2).coating and oils()[0].id == oil and left(ResourceId.ACTION)
    assert toss().is_success and answer(key=1).status_code == 403
    checkpoint(monkeypatch, room(), answer)
    assert sheet(2).coating and not oils() and not left(ResourceId.ACTION)


@pytest.mark.parametrize("path,amount,expected", [
    ("base", 3, 8), ("immune", 3, 0), ("resist", 1, 0), ("resist", 3, 4),
    ("vulnerable", 3, 16), ("both", 3, 8), ("half", 7, 8), ("half", 1, 0), ("cold", 4, 4),
])
def test_damage(monkeypatch, path, amount, expected):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().is_success
    target = sheet(2)
    if path == "immune":
        target.damageImmunities = [D.FIRE]
    if path in ("resist", "both"):
        target.damageResistances = [D.FIRE]
    if path in ("vulnerable", "both"):
        target.damageVulnerabilities = [D.FIRE]
    roll = replace(build_damage_roll_payload(sheet(1), A, sheet(1).attacks[0]),
                   damageType=D.COLD if path == "cold" else D.FIRE, total=amount,
                   damageSaveSucceeded=path == "half", damageSaveOutcome=SpellSaveOutcome.HALF_DAMAGE)
    total, outcome = resolved_damage_total_and_outcome(roll, target)
    assert total == expected and ("Oil +5 Fire" in outcome) == bool(expected and path != "cold")


def test_components():
    target = sheet(2)
    target.coating = DamageCoating("r", A, 2, "Test", D.COLD, 3)
    cold = RollDamageComponent(D.COLD, [4], DiceType.D6, "d6", 0, [], 4)
    roll = replace(build_damage_roll_payload(sheet(1), A, sheet(1).attacks[0]),
                   damageComponents=[replace(cold, total=0), cold, cold])
    total, outcome = resolved_damage_total_and_outcome(roll, target)
    assert total == 11 and outcome.count("Test +3 Cold") == 1


@pytest.mark.parametrize("face,loss", [(5, 11), (20, 8)])
def test_spell(monkeypatch, face, loss):
    from test_shield import setup, campaign, GUARD, guard, incoming

    caster = setup(monkeypatch, face=face)
    campaign().coatings[GUARD] = DamageCoating("r", A, 10, "Oil", D.FIRE, 5)
    incoming(caster, "burningHands")
    assert guard().hp.current == 20 - loss


def test_concentration_retry(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 2)
    assert toss().is_success and fire(actor=B).is_success
    live = room()
    live.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    live.temporary_hit_points[B] = 5
    live.party.members[1].sheet.askBeforeSave = True
    server.save_room_to_disk(live)
    start()
    assert advance().is_success and live.pending_save
    assert dry().status_code == 409 and sheet(2).hp.current == 30
    assert answer(key=1).status_code == 403
    checkpoint(monkeypatch, live, answer)
    assert sheet(2).hp.current == 28 and not sheet(2).hp.temporary
    assert B not in room().active_concentrations and sheet(2).coating.turns == 9


def test_failed_save_reroll(monkeypatch):
    live = room()
    live.resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(live)
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().json() == {"roomId": room().id} and not sheet(2).coating
    path = BASE + "/inspiration/" + live.pending_inspiration.id + "?playerKey=player-2&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, live, lambda: client.post(path))
    assert not sheet(2).coating and not oils() and not left(ResourceId.ACTION)


def test_shared_turn(monkeypatch):
    from test_controlled_mounts import control

    start()
    assert control().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().is_success and fire(actor=B).is_success
    checkpoint(monkeypatch, room(), advance)
    assert sheet(2).coating.turns == 9 and sheet(2).hp.current == 24


def test_reduction_once(monkeypatch):
    import dnd_board.character_sheet as rules

    target = sheet(2)
    target.coating = DamageCoating("r", A, 10, "Oil", D.FIRE, 5)
    roll = replace(build_damage_roll_payload(sheet(1), A, sheet(1).attacks[0]), damageType=D.FIRE, total=4)
    reductions = iter([3, 4])
    monkeypatch.setattr(rules, "active_damage_reduction_roll", lambda *_: next(reductions))
    assert resolved_damage_total_and_outcome(roll, target)[0] == 6
    assert resolved_damage_total_and_outcome(roll, target)[0] == 0
