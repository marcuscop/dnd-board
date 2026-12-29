"""SRD 5.2.1 pp. 97, 179. Creature type gates damage after the save."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import CreatureType as Type, DamageType, SpellId
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_alchemists_fire import A, B, flasks, stock, throw
from test_burning import sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_ready import declare
from test_ready_attack import left, normal_attack, weapons
from test_unarmed_actions import BASE, answer, client, party, room


def holy_water():
    return [i for i in sheet(1).equipment if i.definitionId == EquipmentId.HOLY_WATER]


@pytest.fixture(autouse=True)
def flask(stock):
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="grant", item="holyWater")).is_success
    item, = holy_water()
    assert item.weight == 1
    return item.id


def toss(key=A, **updates):
    params = dict(playerKey=key)
    if room().encounter:
        params["turnId"] = turn()
    body = dict(item=holy_water()[0].id if holy_water() else "missing", quantity=1, target=B, feet=20, confirmed=True)
    return client.post(FIRST + "/holy-water", params=params, json=body | updates)


def configure(*types, ask=False):
    config = room().party.members[1].sheet
    config.creatureTypes = list(types)
    config.askBeforeSave = ask
    server.save_room_to_disk(room())


@pytest.mark.parametrize("kind", list(Type))
def test_types(monkeypatch, kind):
    configure(kind)
    damage = kind in (Type.FIEND, Type.UNDEAD)
    sides = []
    def roll(_, high):
        sides.append(high)
        return 10 if high == 20 else 8
    monkeypatch.setattr("random.randint", roll)
    assert toss().is_success
    assert sides == ([20, 8, 8] if damage else [20])
    save, = room().pending_rolls.values()
    assert save.sheetId == B and save.testDifficultyClass == 11 and save.testSucceeded is False
    assert ("No damage" in save.label) == (not damage)
    assert not holy_water() and flasks() and not sheet(2).burning
    assert sheet(2).hp.current == (14 if damage else 30)


@pytest.mark.parametrize("kind,face,loss", [(Type.UNDEAD, 11, 0), (Type.FIEND, 10, 9), (Type.HUMANOID, 1, 0)])
def test_attack(monkeypatch, kind, face, loss):
    configure(kind)
    start()
    live = room()
    dice = [8, 1] * 2 if loss else []
    monkeypatch.setattr("random.randint", lambda _, high: face if high == 20 else dice.pop())
    checkpoint(monkeypatch, live, toss)
    assert not dice and not holy_water() and flasks() and not left(ResourceId.ACTION)
    assert sheet(2).hp.current == 30 - loss
    damage = [e.roll for e in live.roll_history if e.roll.damageType]
    if loss:
        roll, = damage
        assert roll.sheetId == A and roll.dice == [1, 8] and roll.damageType == DamageType.RADIANT
    else:
        assert not damage
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert normal_attack().is_success and normal_attack().status_code == 409


@pytest.mark.parametrize("path,loss", [("immune", 0), ("resistant", 4), ("vulnerable", 18)])
def test_defenses(monkeypatch, path, loss):
    configure(Type.UNDEAD, Type.FIEND, ask=True)
    {"immune": room().damage_immunities, "resistant": room().damage_resistances,
     "vulnerable": room().damage_vulnerabilities}[path][B] = [DamageType.RADIANT]
    assert condition("stunned", actor=2).is_success
    dice = iter([3, 6] * 2)
    monkeypatch.setattr("random.randint", lambda *_: next(dice))
    live = room()
    checkpoint(monkeypatch, live, toss)
    save, = live.pending_rolls.values()
    assert save.automaticSaveFailure and not save.dice
    assert not holy_water() and flasks() and sheet(2).hp.current == 30 - loss


def test_denial(stock, flask):
    start()
    assert toss(key=B).status_code == 403
    assert toss(item=stock).status_code == throw(item=flask).status_code == 409
    for data in [dict(feet=21), dict(target="missing"), dict(confirmed=False), dict(creatureTypes=["undead"])]:
        assert not toss(**data).is_success
    assert condition("fullCover", actor=2).is_success and toss().status_code == 409
    assert condition("fullCover", False, actor=2).is_success and condition("blinded").is_success
    assert toss().status_code == 409 and left(ResourceId.ACTION) and holy_water()


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy):
    configure(Type.FIEND)
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = toss().json()["proposal"]
    assert "Holy Water → Hero2" in proposal["label"] and holy_water() and left(ResourceId.ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [A]}).status_code == 400
    assert condition("fullCover", actor=2).is_success and client.post(url, json={}).status_code == 409
    assert condition("fullCover", False, actor=2).is_success and condition("halfCover", actor=2).is_success
    monkeypatch.setattr("random.randint", lambda *_: 9)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not holy_water() and flasks() and sheet(2).hp.current == 30 and not left(ResourceId.ACTION)


def test_ready(monkeypatch):
    configure(Type.UNDEAD)
    start()
    assert declare("attack").is_success and advance().is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    plan = sheet(1).readied[0].id
    assert toss(readied=plan).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: toss(readied=plan, finished=True))
    assert not left(ResourceId.REACTION) and not sheet(1).readied and not holy_water()
    assert sheet(2).hp.current == 28 and not sheet(2).burning
    assert all("The door opens" not in e.summary and plan not in e.summary for e in room().events)


def test_unaffected(monkeypatch):
    live = room()
    live.resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    live.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    configure(ask=True)
    start()
    assert toss().json() == {"roomId": live.id} and holy_water()
    assert answer(key=1).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("unexpected die"))
    checkpoint(monkeypatch, live, answer)
    assert B in room().active_concentrations and sheet(2).hp.current == 30
    assert room().resource_uses[A]["heroicInspiration"] and not holy_water()
    assert not left(ResourceId.ACTION)


def test_inspiration(monkeypatch, flask):
    live = room()
    live.resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    configure(Type.HUMANOID, Type.UNDEAD)
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().is_success
    expired = live.pending_inspiration.id
    assert advance().status_code == 409
    server.rooms.clear()
    assert client.post(BASE + "/inspiration/" + expired + "?playerKey=dm").status_code == 404
    assert left(ResourceId.ACTION) and holy_water()[0].id == flask and sheet(2).hp.current == 30
    assert toss().is_success
    choice = room().pending_inspiration
    assert choice.sheet.id == A and choice.roll.dice == [1, 1]
    url = BASE + "/inspiration/" + choice.id + "?playerKey="
    assert client.post(url + B).status_code == 403
    monkeypatch.setattr("random.randint", lambda _, high: high)
    checkpoint(monkeypatch, room(), lambda: client.post(url + A + "&dieIndex=1"))
    assert not holy_water() and flasks() and sheet(2).hp.current == 21
    assert not room().resource_uses[A]["heroicInspiration"]


def test_authored_stack(monkeypatch):
    room().party.members[0].sheet.equipment[-1] = equipment_item(EquipmentId.HOLY_WATER, quantity=2)
    configure(Type.UNDEAD)
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: toss(quantity=2))
    assert holy_water()[0].weight == 1 and toss(quantity=2).status_code == 409
    assert toss().is_success and not holy_water() and throw().status_code == 409
    assert sheet(2).hp.current == 26 and not sheet(2).burning


def test_stale_approval(flask):
    configure(Type.UNDEAD)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = toss().json()["proposal"]
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="give", item=flask, target=B)).is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
    assert flasks() and sheet(2).hp.current == 30


@pytest.mark.parametrize("kind", [Type.FIEND, Type.HUMANOID])
def test_defender_choice(monkeypatch, kind):
    live = room()
    live.resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    configure(kind)
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().json() == {"roomId": live.id}
    assert advance().status_code == 409
    choice = live.pending_inspiration
    assert choice.sheet.id == B
    path = BASE + "/inspiration/" + choice.id + "?playerKey="
    assert client.post(path + A).status_code == 403
    monkeypatch.setattr("random.randint", lambda _, high: high)
    checkpoint(monkeypatch, live, lambda: client.post(path + B + "&dieIndex=0"))
    save, = live.pending_rolls.values()
    assert save.testSucceeded and save.dice == [20] and not holy_water()
    assert sheet(2).hp.current == 30 and not room().resource_uses[B]["heroicInspiration"]
