"""SRD 5.2.1 p. 94. One vial, one attack and one 2d6 damage event."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import DamageType, SpellId
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_alchemists_fire import A, B, flasks, stock, throw
from test_burning import fire, sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_ready import declare
from test_ready_attack import left, normal_attack, weapons
from test_unarmed_actions import BASE, answer, client, party, room
from test_underwater import water


def vials():
    return [i for i in sheet(1).equipment if i.definitionId == EquipmentId.ACID]


@pytest.fixture(autouse=True)
def vial(stock):
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="grant", item="acid")).is_success
    item, = vials()
    assert item.weight == 1
    return item.id


def acid(key=A, **updates):
    params = dict(playerKey=key)
    if room().encounter:
        params["turnId"] = turn()
    body = dict(item=vials()[0].id if vials() else "missing", quantity=1, target=B, feet=20, confirmed=True)
    return client.post(FIRST + "/acid", params=params, json=body | updates)


@pytest.mark.parametrize("face,loss", [(10, 7), (11, 0)])
def test_replace(monkeypatch, face, loss):
    start()
    live = room()
    dice = [6, 1] * 2 if loss else []
    monkeypatch.setattr("random.randint", lambda _, high: face if high == 20 else dice.pop())
    checkpoint(monkeypatch, live, acid)
    assert not dice and not vials() and flasks() and not left(ResourceId.ACTION)
    assert sheet(2).hp.current == 30 - loss and not sheet(2).burning
    save = next(e.roll for e in live.roll_history if e.roll.sheetId == B)
    assert save.testDifficultyClass == 11 and save.dice == [face]
    assert save in live.pending_rolls.values() and save.flaskThrower is None and save.flaskItem is None
    rolls = [e.roll for e in live.roll_history if e.roll.sheetId == A and e.roll.damageType]
    if loss:
        assert rolls and all(r.damageType == DamageType.ACID and r.dice == [1, 6] and r.total == 7 for r in rolls)
    else:
        assert not rolls
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert normal_attack().is_success and normal_attack().status_code == 409


@pytest.mark.parametrize("path,loss", [
    ("immune", 0), ("resistant", 3), ("vulnerable", 14), ("underwater", 7), ("prior", 7),
])
def test_damage(monkeypatch, path, loss):
    if path == "underwater":
        assert water().is_success
    elif path == "prior":
        assert fire(actor=B).is_success
    else:
        {"immune": room().damage_immunities, "resistant": room().damage_resistances,
         "vulnerable": room().damage_vulnerabilities}[path][B] = [DamageType.ACID]
    assert condition("stunned", actor=2).is_success
    before = sheet(2).burning
    dice = iter([2, 5] * 2)
    monkeypatch.setattr("random.randint", lambda *_: next(dice))
    live = room()
    checkpoint(monkeypatch, live, acid)
    save = next(e.roll for e in live.roll_history if e.roll.sheetId == B)
    assert save.automaticSaveFailure and not save.dice and save.testSucceeded is False
    assert sheet(2).hp.current == 30 - loss and sheet(2).burning == before
    assert not vials() and flasks()


def test_denial(stock, vial):
    start()
    assert acid(key=B).status_code == 403
    assert throw(item=vial).status_code == acid(item=stock).status_code == 409
    for data in [dict(gear="acid"), dict(feet=21), dict(quantity=2), dict(target="missing"), dict(confirmed=False)]:
        assert not acid(**data).is_success
    assert condition("fullCover", actor=2).is_success and acid().status_code == 409
    assert condition("fullCover", False, actor=2).is_success
    assert flasks() and vials() and left(ResourceId.ACTION)
    assert advance().is_success and acid().status_code == 409


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy, vial):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = acid().json()["proposal"]
    assert "Acid → Hero2" in proposal["label"] and vials() and left(ResourceId.ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [A]}).status_code == 400
    assert condition("fullCover", actor=2).is_success and client.post(url, json={}).status_code == 409
    assert condition("fullCover", False, actor=2).is_success
    assert condition("halfCover", actor=2).is_success
    monkeypatch.setattr("random.randint", lambda *_: 9)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not vials() and flasks() and sheet(2).hp.current == 30 and not left(ResourceId.ACTION)


@pytest.mark.parametrize("own", [True, False])
def test_ready(monkeypatch, own):
    start()
    assert declare("attack").is_success
    if not own:
        assert advance().is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    plan = sheet(1).readied[0].id
    assert acid(readied=plan).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: acid(readied=plan, finished=True))
    assert not left(ResourceId.REACTION) and not sheet(1).readied and not vials()
    assert sheet(2).hp.current == 28 and not sheet(2).burning
    assert all("The door opens" not in e.summary and plan not in e.summary for e in room().events)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=automatic").is_success
    assert throw().is_success == own and bool(sheet(2).burning) == own


def test_repeat(monkeypatch):
    room().party.members[0].sheet.equipment[-1] = equipment_item(EquipmentId.ACID, quantity=2)
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: acid(quantity=2))
    assert vials()[0].weight == 1 and acid(quantity=2).status_code == 409
    assert acid().is_success and not vials() and throw().status_code == 409
    assert sheet(2).hp.current == 26 and not sheet(2).burning


@pytest.mark.parametrize("index,loss", [(0, 9), (1, 7)])
def test_inspiration(monkeypatch, index, loss):
    live = room()
    live.party.members[1].sheet.askBeforeSave = True
    live.resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    live.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(live)
    start()
    dice = iter([1, 3, 6, 19])
    monkeypatch.setattr("random.randint", lambda *_: next(dice))
    assert acid().json() == {"roomId": live.id}
    assert answer(key=1).status_code == 403 and answer().is_success
    choice = live.pending_inspiration
    assert choice.sheet.id == A and choice.roll.dice == [1, 3] and choice.roll.damageType == DamageType.ACID
    url = BASE + "/inspiration/" + choice.id + "?playerKey="
    assert client.post(url + B).status_code == 403
    assert client.post(url + A + "&dieIndex=" + str(index)).is_success
    assert live.pending_save and sheet(2).hp.current == 30
    checkpoint(monkeypatch, live, lambda: answer("fail=false"))
    assert B in room().active_concentrations and sheet(2).hp.current == 30 - loss
    assert not sheet(2).burning and flasks() and not vials()
    assert not room().resource_uses[A]["heroicInspiration"]


def test_restart(monkeypatch, vial):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert acid().is_success
    expired = room().pending_inspiration.id
    assert advance().status_code == 409
    server.rooms.clear()
    assert client.post(BASE + "/inspiration/" + expired + "?playerKey=dm").status_code == 404
    assert left(ResourceId.ACTION) and vials()[0].id == vial and sheet(2).hp.current == 30
    assert acid().is_success
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not vials() and flasks() and sheet(2).hp.current == 28 and not sheet(2).burning


@pytest.mark.parametrize("lucky", [True, False])
def test_defender_choice(monkeypatch, lucky):
    from dnd_board.rules.feats import general_feat_feature

    if lucky:
        room().party.members[1].sheet.feats = [general_feat_feature("lucky")]
    else:
        room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert acid().json() == {"roomId": room().id}
    assert advance().status_code == 409
    if lucky:
        prompt, = room().pending_resolution_prompts
        url = BASE + "/resolution-prompts/" + prompt + "/respond?playerKey=player-2&use=true"
    else:
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-2&dieIndex=0"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not vials() and flasks() and sheet(2).hp.current == 28 and not sheet(2).burning


def test_stale_approval(vial):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = acid().json()["proposal"]
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="give", item=vial, target=B)).is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
    assert flasks() and sheet(2).hp.current == 30
