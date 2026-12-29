"""SRD 5.2.1 pp. 8, 64, 93. Cobbler's Tools and the next Dexterity (Acrobatics) check."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType, Grapple, ProficiencyLevel
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_check_help import ALLY, check, grants, help_check
from test_dodge import FIRST, advance, condition, start, turn
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_prone_movement import travel
from test_ready_attack import left
from test_unarmed_actions import BASE, act, client, party, room, sheet
from test_utilize import check as utilize

KIT = "cobblersTools"


@pytest.fixture
def kit(party, monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 10)
    return grant(KIT)


def modify(key, **changes):
    return utilize(key, **(dict(tool=KIT, ability="dexterity", wearer=B, subject="Red boots") | changes))


def adjust(revision, wearer=None, actor=ALLY, player="dm"):
    params = dict(playerKey=player, revision=revision)
    if wearer is not None:
        params["wearer"] = wearer
    return client.post(actor + "/footwear", params=params)


def acrobatics(actor=ALLY):
    return check(actor, ability="dexterity", skill="acrobatics")


@pytest.mark.parametrize("face", [9, 10])
def test_modify(kit, monkeypatch, face):
    start()
    monkeypatch.setattr("random.randint", lambda *_: face)
    checkpoint(monkeypatch, room(), lambda: modify(kit))
    assert bool(sheet(2).footwear) == (face == 10)
    assert not sheet(1).footwear and not left(ResourceId.ACTION)
    assert item(kit).weight == 5 and item(kit).quantity == 1
    assert sum("Red boots" in event.summary for event in room().events) == 1


def test_denials(kit):
    start()
    for bad in [dict(wearer=""), dict(wearer="unknown"), dict(subject=" "), dict(confirmed=False),
                dict(difficultyClass=9), dict(ability="intelligence"), dict(tool="diceSet"), dict(task=1)]:
        assert modify(kit, **bad).status_code in (400, 409)
    assert modify("club").status_code == 409
    assert left(ResourceId.ACTION) and not room().footwear


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(kit, monkeypatch, policy):
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = modify(kit, bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Hero2", "Red boots", "Fast Hands", "DC 10"))
    assert left(ResourceId.BONUS_ACTION) and not room().footwear
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[A]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet(2).footwear and left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success


def test_transfer(kit, monkeypatch):
    assert modify(kit).is_success
    assert modify(kit, subject="Other").status_code == modify(kit, wearer=A).status_code == 409
    old = sheet(2).footwear["revision"]
    assert adjust(old, A, player=B).status_code == 403
    assert adjust(old, B).status_code == adjust(old, "unknown").status_code == 409
    checkpoint(monkeypatch, room(), lambda: adjust(old, A))
    assert len(acrobatics().json()["roll"]["dice"]) == 1
    assert not sheet(2).footwear and sheet(1).footwear["name"] == "Red boots"
    assert adjust(old, actor=FIRST).status_code == 409
    new = sheet(1).footwear["revision"]
    checkpoint(monkeypatch, room(), lambda: adjust(new, actor=FIRST))
    assert not room().footwear


def test_consume(kit, monkeypatch):
    assert modify(kit).is_success
    assert check(skill="acrobatics").is_success and check(skill="stealth", ability="dexterity").is_success
    assert len(acrobatics(FIRST).json()["roll"]["dice"]) == 1
    assert sheet(2).footwear
    def attempt():
        result = acrobatics()
        if result.is_success:
            roll = result.json()["roll"]
            assert len(roll["dice"]) == 2 and "Modified footwear" in roll["label"]
        return result
    checkpoint(monkeypatch, room(), attempt)
    assert not sheet(2).footwear and len(acrobatics().json()["roll"]["dice"]) == 1


@pytest.mark.parametrize("poisoned", [False, True])
def test_help(kit, poisoned):
    assert modify(kit).is_success
    room().party.members[0].sheet.baseSkills = {"acrobatics": ProficiencyLevel.PROFICIENT}
    server.save_room_to_disk(room())
    start()
    if poisoned:
        assert condition("poisoned", actor=2).is_success
    assert help_check(skill="acrobatics").is_success
    roll = acrobatics().json()["roll"]
    assert len(roll["dice"]) == (1 if poisoned else 2)
    assert "Help" in roll["label"] and "Modified footwear" in roll["label"]
    assert not grants() and not room().footwear


@pytest.mark.parametrize("path", ["landing", "escape"])
def test_movement(kit, monkeypatch, path):
    assert modify(kit, wearer=A).is_success
    if path == "escape":
        room().grapples.append(Grapple(B, A, 14))
        room().condition_overrides[A] = [ConditionType.GRAPPLED]
        server.save_room_to_disk(room())
    start()
    def attempt():
        result = travel("long", 6, landing=True) if path == "landing" else act("escapeAcrobatics", turn="&turnId=" + turn())
        if result.is_success:
            assert len(result.json()["roll"]["dice"]) == 2
        return result
    checkpoint(monkeypatch, room(), attempt)
    assert not room().footwear


@pytest.mark.parametrize("face", [9, 10])
def test_inspiration(kit, monkeypatch, face):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    prompt = modify(kit).json()["inspiration"]
    assert not room().footwear and advance().status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: face)
    url = BASE + "/inspiration/" + prompt["id"] + "?dieIndex=0&playerKey="
    assert client.post(url + B).status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    assert bool(sheet(2).footwear) == (face == 10)


def test_lucky(kit, monkeypatch):
    from dnd_board.rules.feats import general_feat_feature
    room().party.members[1].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    assert modify(kit).is_success
    prompt = acrobatics().json()["prompt"]
    assert not room().footwear and condition("poisoned", actor=2).status_code == 409
    url = BASE + "/resolution-prompts/" + prompt["id"] + "/respond?use=false&playerKey="
    assert client.post(url + A).status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(url + B))
    assert not room().footwear


def test_unworn(kit, monkeypatch):
    checkpoint(monkeypatch, room(), lambda: modify(kit, wearer="@unworn"))
    pair, = sheet(1).stowedFootwear
    assert not room().footwear and pair["name"] == "Red boots"
    assert modify(kit, subject="red BOOTS").status_code == 409
    assert len(acrobatics(FIRST).json()["roll"]["dice"]) == 1
    assert adjust(pair["revision"], A, actor=FIRST, player=A).status_code == 403
    assert adjust(pair["revision"], "@unworn", actor=FIRST).status_code == 409
    assert adjust(pair["revision"], B).status_code == 409
    checkpoint(monkeypatch, room(), lambda: adjust(pair["revision"], A, actor=FIRST))
    assert not room().stowed_footwear and sheet(1).footwear["revision"] != pair["revision"]
    assert adjust(pair["revision"], B, actor=FIRST).status_code == 409
    assert len(acrobatics(FIRST).json()["roll"]["dice"]) == 2
    assert not room().footwear


def test_take_off(kit, monkeypatch):
    assert modify(kit).is_success
    old = sheet(2).footwear["revision"]
    checkpoint(monkeypatch, room(), lambda: adjust(old, "@unworn"))
    assert len(acrobatics().json()["roll"]["dice"]) == 1
    assert adjust(old, A).status_code == 409
    pair, = sheet(2).stowedFootwear
    assert modify(kit, subject="Blue boots").is_success
    assert adjust(pair["revision"], B).status_code == 409
    checkpoint(monkeypatch, room(), lambda: adjust(pair["revision"]))
    assert not sheet(2).stowedFootwear and sheet(2).footwear["name"] == "Blue boots"
    assert len(acrobatics().json()["roll"]["dice"]) == 2


@pytest.mark.parametrize("face", [9, 10])
def test_unworn_review(kit, monkeypatch, face):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = modify(kit, wearer="@unworn").json()["proposal"]
    assert "Unworn" in proposal["label"] and not room().stowed_footwear
    monkeypatch.setattr("random.randint", lambda *_: face)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert bool(sheet(1).stowedFootwear) == (face == 10)
    assert not left(ResourceId.ACTION) and not sheet(1).footwear


@pytest.mark.parametrize("public", [True, False])
def test_npc(kit, monkeypatch, public):
    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name":"Cinder"}).json()["id"]
    path = BASE + "/sheet/" + npc
    if public:
        assert client.post(BASE + "/interactions/trade?playerKey=dm", json={"npc":npc, "opened":True}).is_success
        checkpoint(monkeypatch, room(), lambda: modify(kit, wearer=npc))
        assert "Cinder" in client.get(BASE + "/events?playerKey=" + A).text
    else:
        denied = modify(kit, wearer=npc)
        assert denied.status_code == 409 and "Cinder" not in denied.text
        assert modify(kit).is_success
        old = sheet(2).footwear["revision"]
        checkpoint(monkeypatch, room(), lambda: adjust(old, npc))
        assert not sheet(2).footwear and room().events[-1].dmOnly
        assert "Cinder" not in client.get(BASE + "/events?playerKey=" + A).text
        assert "Cinder" not in client.get(BASE + "/sheet?playerKey=" + A).text
    assert room().footwear[npc]["name"] == "Red boots"
    assert "Modified footwear" in acrobatics(path).json()["roll"]["label"]
    assert not room().footwear
    assert "Modified footwear" not in acrobatics(path).json()["roll"]["label"]


def test_pending_npc(kit, monkeypatch):
    import asyncio
    from dnd_board.rules.feats import general_feat_feature

    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Scout"}).json()["id"]
    assert client.post(BASE + "/interactions/trade?playerKey=dm", json={"npc": npc, "opened": True}).is_success
    room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    prompt = modify(kit, wearer=npc).json()["prompt"]
    errors = []

    async def report(player, message):
        errors.append(message)

    monkeypatch.setattr(server, "send", report)
    dm = server.Player("dm", "DM", "dm", None, room().id)

    def delete():
        asyncio.run(server.handle_message(dm, {"type": "delete_token", "tokenId": npc}))

    delete()
    assert npc in room().tokens and prompt["id"] in room().pending_resolution_prompts
    assert errors.pop()["type"] == "token_delete_failed"
    url = BASE + "/resolution-prompts/" + prompt["id"] + "/respond?use=false&playerKey=" + A
    with monkeypatch.context() as patch:
        checkpoint(patch, room(), lambda: client.post(url))
    assert room().footwear[npc]["name"] == "Red boots"
    sent = []

    async def notify(*args):
        sent.append(args)

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(server, "broadcast", notify)
    path = server.save_path(room().id)
    before = path.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        delete()
    assert not sent and path.read_bytes() == before
    assert "save" in errors.pop()["reason"]
    assert npc in room().tokens and room().footwear[npc]["name"] == "Red boots"
    delete()
    assert len(sent) == 1 and npc not in room().tokens and not room().footwear
    server.rooms.clear()
    assert npc not in room().tokens and not room().footwear
