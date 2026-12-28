"""SRD 5.2.1 pp. 94, 177–178. One flask replaces one attack."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import ConditionType as C, DamageType, EquipmentSlot, SpellId
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.shared.resources import ResourceId
from test_burning import sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_ready import declare
from test_ready_attack import left, normal_attack, weapons
from test_unarmed_actions import BASE, answer, client, party, room
from test_underwater import water

A, B = "player-1", "player-2"


@pytest.fixture(autouse=True)
def stock(weapons):
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="grant", item="alchemistsFire")).is_success
    return flasks()[0].id


def flasks():
    return [i for i in sheet(1).equipment if i.definitionId == EquipmentId.ALCHEMISTS_FIRE]


def throw(key=A, stamp=None, **options):
    args = dict(playerKey=key)
    if room().encounter:
        args["turnId"] = stamp or turn()
    data = dict(target=B, item=flasks()[0].id if flasks() else "missing", confirmed=True, feet=20, quantity=1)
    return client.post(FIRST + "/alchemists-fire", params=args, json=data | options)


@pytest.mark.parametrize("face,damage", [(10, 4), (11, 0)])
def test_attack(monkeypatch, stock, face, damage):
    start()
    monkeypatch.setattr("random.randint", lambda low, high: face if high == 20 else 4)
    checkpoint(monkeypatch, room(), throw)
    assert sheet(2).hp.current == 30 - damage and bool(sheet(2).burning) == bool(damage)
    assert not flasks() and not left(ResourceId.ACTION)
    assert throw(item=stock).status_code == 409
    attack = normal_attack().json()["roll"]
    assert normal_attack().status_code == 409
    assert client.post(BASE + "/rolls/" + attack["id"] + "/resolve?playerKey=dm&targetSheetId=player-3").is_success
    assert advance().is_success and sheet(2).hp.current == 30 - 2 * damage


@pytest.mark.parametrize("path,damage,burn", [
    ("resistant", 1, True), ("immune", 0, True), ("vulnerable", 6, True), ("underwater", 1, False),
])
def test_defenses(monkeypatch, path, damage, burn):
    if path == "underwater":
        assert water().is_success
    else:
        {"resistant": room().damage_resistances, "immune": room().damage_immunities,
         "vulnerable": room().damage_vulnerabilities}[path][B] = [DamageType.FIRE]
    assert condition("stunned", actor=2).is_success
    room().party.members[1].sheet.askBeforeSave = True
    monkeypatch.setattr("random.randint", lambda *_: 3)
    checkpoint(monkeypatch, room(), throw)
    assert sheet(2).hp.current == 30 - damage and bool(sheet(2).burning) == burn


@pytest.mark.parametrize("name,faces", [
    ("halfCover", [9]), ("threeQuartersCover", [6]), ("hasted", [1, 12]), ("restrained", [19, 8]),
])
def test_save(monkeypatch, name, faces):
    assert condition(name, actor=2).is_success
    dice = iter(faces + [3])
    monkeypatch.setattr("random.randint", lambda *_: next(dice))
    assert throw().is_success
    assert bool(sheet(2).burning) == (name == "restrained")
    save = next(e.roll for e in room().roll_history if e.roll.sheetId == B)
    assert save.dice == faces and save.testDifficultyClass == 11


def test_rejection():
    start()
    assert throw(key=B).status_code == 403
    for options in [dict(feet=21), dict(feet=-1), dict(feet=1.5), dict(confirmed=False),
                    dict(item="club"), dict(target="missing"), dict(quantity=2), dict(stamp="old"),
                    dict(target=A, feet=1), dict(readied="old", finished=True)]:
        assert not throw(**options).is_success
    assert condition("fullCover", actor=2).is_success and throw().status_code == 409
    assert condition("fullCover", False, actor=2).is_success
    assert condition("blinded").is_success and throw().status_code == 409
    assert condition("blinded", False).is_success and condition("incapacitated").is_success
    assert throw().status_code == 409
    assert left(ResourceId.ACTION) == 1 and flasks()
    assert advance().is_success and throw().status_code == 409


def test_hands():
    room().party.members[0].sheet.equipment[1].slot = EquipmentSlot.OFF_HAND
    assert throw().status_code == 409 and flasks()


def test_stack_and_self(monkeypatch):
    member = room().party.members[0]
    member.abilityScores = replace(member.abilityScores, dexterity=16)
    member.sheet.equipment[-1] = equipment_item(EquipmentId.ALCHEMISTS_FIRE, quantity=2)
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: throw(target=A, feet=0, quantity=2))
    assert sheet(1).burning and sheet(1).hp.current == 29 and flasks()[0].weight == 1
    assert throw(quantity=2).status_code == 409
    assert throw().is_success and not flasks()
    assert any("DC 14" in e.summary for e in room().events)


@pytest.mark.parametrize("own", [True, False])
def test_ready(monkeypatch, own):
    start()
    assert declare("attack").is_success
    if not own:
        assert advance().is_success
        assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    plan = sheet(1).readied[0].id
    assert throw(readied=plan).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: throw(readied=plan, finished=True))
    assert not left(ResourceId.REACTION) and not sheet(1).readied and not flasks()
    assert sheet(2).hp.current == 29 and sheet(2).burning
    assert all("The door opens" not in e.summary and plan not in e.summary for e in room().events)
    if not own:
        assert client.post(BASE + "/action-policy?playerKey=dm&policy=automatic").is_success
    assert normal_attack().is_success == own


@pytest.mark.parametrize("policy", ["adjudication", "approval"])
def test_review(monkeypatch, policy):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = throw().json()["proposal"]
    assert "Hero2" in proposal["label"] and "20 ft" in proposal["label"] and flasks()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [A]}).status_code == 400
    assert condition("fullCover", actor=2).is_success and client.post(url, json={}).status_code == 409
    assert flasks() and left(ResourceId.ACTION)
    assert condition("fullCover", False, actor=2).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not flasks() and not left(ResourceId.ACTION) and sheet(2).burning


@pytest.mark.parametrize("path", ["failure", "inspiration", "lucky"])
def test_response(monkeypatch, path):
    config = room().party.members[1].sheet
    config.askBeforeSave = path == "failure"
    if path == "lucky":
        config.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert throw().json() == {"roomId": room().id}
    assert advance().status_code == 409 and not sheet(2).burning
    if path == "failure":
        attempt = answer
    elif path == "inspiration":
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-2&dieIndex=0"
        attempt = lambda: client.post(url)
    else:
        prompt, = room().pending_resolution_prompts
        url = BASE + "/resolution-prompts/" + prompt + "/respond?playerKey=player-2&use=true"
        attempt = lambda: client.post(url)
    monkeypatch.setattr("random.randint", lambda _, high: high)
    checkpoint(monkeypatch, room(), attempt)
    assert bool(sheet(2).burning) == (path == "failure") and not flasks()
    assert normal_attack().is_success and normal_attack().status_code == 409


def test_cross_owner(monkeypatch):
    active = room()
    active.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    for actor in (A, B):
        active.resource_uses.setdefault(actor, {})["heroicInspiration"] = 1
    server.save_room_to_disk(active)
    start()
    dice = iter([3, 1, 4, 1, 19])
    monkeypatch.setattr("random.randint", lambda *_: next(dice))
    assert throw().json() == {"roomId": active.id}
    assert not client.get(BASE + "/sheet?playerKey=" + A).json()["pendingInspiration"]

    def decide(owner, spend):
        choice = active.pending_inspiration
        assert choice.sheet.id == owner
        return client.post(BASE + "/inspiration/" + choice.id + "?playerKey=" + owner +
                           ("&dieIndex=0" if spend else ""))

    assert not decide(B, False).json()["pendingInspiration"]
    assert active.pending_inspiration.roll.dice == [1] and not sheet(2).burning
    assert not decide(A, True).json()["pendingInspiration"]
    assert active.pending_inspiration.roll.dice == [1] and sheet(2).hp.current == 30
    checkpoint(monkeypatch, active, lambda: decide(B, True))
    assert B in room().active_concentrations and sheet(2).hp.current == 26 and sheet(2).burning
    assert not flasks() and not left(ResourceId.ACTION)
    assert all(not room().resource_uses[a]["heroicInspiration"] for a in (A, B))


def test_restart_before_damage(monkeypatch, stock):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert throw().is_success
    expired = room().pending_inspiration.id
    server.rooms.clear()
    assert flasks()[0].id == stock and left(ResourceId.ACTION) == 1
    assert client.post(BASE + "/inspiration/" + expired + "?playerKey=dm").status_code == 404
    assert not sheet(2).burning and sheet(2).hp.current == 30
    assert throw().is_success
    path = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert not flasks() and sheet(2).hp.current == 29 and sheet(2).burning


def test_prior_fire(monkeypatch):
    from test_burning import fire

    assert fire(actor=B).is_success
    before = sheet(2).burning
    monkeypatch.setattr("random.randint", lambda *_: 20)
    assert throw().is_success and sheet(2).burning == before
    assert sheet(2).hp.current == 30 and not flasks()


def test_private():
    room().tokens["hidden"] = replace(room().tokens[B], id="hidden", kind=server.TokenKind.ASSET, owner="dm")
    assert throw(target="hidden").status_code == 404
    assert throw(key="dm", target="hidden").status_code == 409
    assert flasks() and not room().roll_history


def test_stale_approval(monkeypatch):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = throw().json()["proposal"]
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(
        action="give", item=flasks()[0].id, target=B,
    )).is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
    assert not sheet(2).burning and sheet(2).hp.current == 30


@pytest.mark.parametrize("mode", ["direct", "approved", "readied"])
def test_denied_save_then_owner(monkeypatch, mode):
    room().party.members[1].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    start()
    if mode == "readied":
        assert declare("attack").is_success and advance().is_success
        assert throw(readied=sheet(1).readied[0].id, finished=True).is_success
    elif mode == "approved":
        assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
        proposal = throw().json()["proposal"]
        assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).is_success
    else:
        assert throw().is_success
    assert answer(key=1).status_code == 403 and flasks()
    monkeypatch.setattr("random.randint", lambda *_: 2)
    checkpoint(monkeypatch, room(), answer)
    server.rooms.clear()
    assert not flasks() and sheet(2).hp.current == 28 and sheet(2).burning
    assert not left(ResourceId.REACTION if mode == "readied" else ResourceId.ACTION)


def test_known_charmer():
    from dnd_board.application.room_state import ActiveConditionSource

    assert condition("charmed").is_success
    spell = SpellId.DOMINATE_PERSON
    room().active_concentrations[B] = ActiveConcentration(
        B, spell, "Dominate Person", [ActiveConditionSource(A, C.CHARMED, spell, B)],
    )
    assert throw().status_code == 409 and flasks()


def test_denied_save_then_roll(monkeypatch):
    room().party.members[1].sheet.askBeforeSave = True
    url = BASE + "/sheet/player-2/circumstance?playerKey=dm&test=savingThrow&mode=advantage"
    assert client.post(url).is_success
    start()
    assert throw().is_success and answer(key=1).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 20)
    live = room()
    checkpoint(monkeypatch, live, lambda: answer("fail=false"))
    assert B not in live.circumstances and not flasks()
    assert next(e.roll for e in live.roll_history if e.roll.sheetId == B).dice == [20, 20]


def test_denied_damage_then_concentration(monkeypatch):
    live = room()
    live.party.members[1].sheet.askBeforeSave = True
    live.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    live.resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    url = BASE + "/sheet/player-2/circumstance?playerKey=dm&test=savingThrow&mode=advantage"
    assert client.post(url).is_success
    start()
    dice = iter([2, 5, 19])
    monkeypatch.setattr("random.randint", lambda *_: next(dice))
    assert throw().is_success and answer().is_success
    path = BASE + "/inspiration/" + live.pending_inspiration.id + "?playerKey="
    assert client.post(path + B).status_code == 403
    assert client.post(path + A).is_success
    assert answer("fail=false").is_success
    assert B not in live.circumstances and B in live.active_concentrations
    assert sheet(2).hp.current == 28 and not flasks()
