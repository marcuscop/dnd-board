"""SRD 5.2.1 pp. 64, 94. A Tiny item made from scrap lasts one minute."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, start
from test_jumping import configure
from test_lighting import A, B, command, fill, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room, sheet
from test_utilize import check

KIT = "tinkersTools"


@pytest.fixture
def kit(party, monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 20)
    return grant(KIT)


def make(key, **changes):
    return check(key, **(dict(tool=KIT, ability="dexterity", subject="Wire hook") | changes))


def scraps(who=1):
    return [i for i in sheet(who).equipment if i.scrap]


def inventory(key, action, who=A, player="dm", **changes):
    return client.post(f"{BASE}/sheet/{who}/inventory?playerKey={player}",
                       json=dict(action=action, item=key, **changes))


def elapse(obj, seconds, **updates):
    return inventory(obj.id, "elapse", quantity=seconds, revision=obj.scrap.revision, **updates)


@pytest.mark.parametrize("face", [19, 20])
def test_assemble(kit, monkeypatch, face):
    start()
    monkeypatch.setattr("random.randint", lambda *_: face)
    checkpoint(monkeypatch, room(), lambda: make(kit))
    assert not left(ResourceId.ACTION) and item(kit).weight == 10 and item(kit).quantity == 1
    assert bool(scraps()) == (face == 20)
    if face == 20:
        obj, = scraps()
        assert obj.scrap.seconds == 60 and obj.definitionId is None and "Wire hook" in obj.name
    assert sum("Wire hook" in e.summary for e in room().events) == 1


def test_legacy(party, monkeypatch):
    room().party.members[0].sheet.equipment.append(EquipmentItem(KIT, "Tinker's Tools"))
    server.save_room_to_disk(room())
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda *_: 20)
    assert make(KIT).is_success and scraps()


def test_denials(kit):
    start()
    for bad in [dict(subject=" "), dict(subject="A"*81), dict(confirmed=False), dict(wearer=B),
                dict(difficultyClass=19), dict(ability="intelligence"), dict(task=1), dict(patch="square")]:
        assert make(kit, **bad).status_code in (400, 409)
    assert make("club").status_code == 409 and not scraps() and left(ResourceId.ACTION)


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(kit, monkeypatch, policy):
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = make(kit, bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Wire hook", "DC 20", "Fast Hands", "1 minute"))
    assert left(ResourceId.BONUS_ACTION) and not scraps()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert len(scraps()) == 1 and left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success


def test_stale_kit(kit):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = make(kit).json()["proposal"]
    assert inventory(kit, "give", player=A, target=B).is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not scraps()


def test_transfer(kit, monkeypatch):
    assert make(kit, subject="Oil").is_success
    obj, = scraps()
    assert inventory(obj.id, "use", player=A).status_code == 409
    assert inventory(obj.id, "give", player=A, target=B, quantity=2).status_code == 409
    assert elapse(obj, 60, player=A).status_code == 403
    for bad in [0, -1, 61, True, 1.1]:
        assert elapse(obj, bad).status_code in (409, 422)
    checkpoint(monkeypatch, room(), lambda: elapse(obj, 59))
    assert elapse(obj, 1).status_code == 409
    current, = scraps()
    checkpoint(monkeypatch, room(), lambda: inventory(obj.id, "give", player=A, target=B))
    moved, = scraps(2)
    assert moved.id == obj.id and moved.scrap.seconds == 1 and not scraps()
    assert elapse(current, 1, who=B).status_code == 409
    checkpoint(monkeypatch, room(), lambda: elapse(moved, 1, who=B))
    assert not scraps(2) and elapse(moved, 1, who=B).status_code == 409


def test_round(kit, monkeypatch):
    lamp = grant("lamp")
    assert fill(lamp, grant("oil")).is_success and command(lamp, "externalLight", player="dm").is_success
    assert make(kit).is_success
    first, = scraps()
    assert elapse(first, 54).is_success and make(kit).is_success
    early, later = scraps()
    start()
    assert elapse(early, 6).status_code == 409
    assert inventory(early.id, "give", player=A, target=B).status_code == 409
    assert advance().is_success and len(scraps()) == 2
    checkpoint(monkeypatch, room(), advance)
    remaining, = scraps()
    assert remaining.id == later.id and remaining.scrap.seconds == 54 and item(lamp).lamp.seconds == 21594
    assert sum("Fell apart" in event.summary for event in room().events) == 1
    for _ in range(17):
        assert advance().is_success
    assert scraps()[0].scrap.seconds == 6
    checkpoint(monkeypatch, room(), advance)
    assert not scraps() and item(lamp).lamp.seconds == 21540


@pytest.mark.parametrize("rest", ["shortRest", "longRest"])
def test_rest(kit, monkeypatch, rest):
    assert make(kit).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + rest))
    assert not scraps() and item(kit)


@pytest.mark.parametrize("face", [19, 20])
def test_inspiration(kit, monkeypatch, face):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    prompt = make(kit).json()["inspiration"]
    assert not scraps() and inventory(kit, "give", player=A, target=B).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: face)
    url = BASE + "/inspiration/" + prompt["id"] + "?dieIndex=0&playerKey="
    assert client.post(url + B).status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    assert len(scraps()) == int(face == 20)


def test_legacy_history(kit):
    room().party.members[0].id = "player-01"
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert make(kit).is_success
    obj, = scraps()
    assert client.post(FIRST + "/equipment/" + obj.id + "/slot?playerKey=" + A + "&slot=carried").status_code == 400
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=shortRest").is_success
    server.rooms.clear()
    event, = [e for e in room().events if "Fell apart" in e.summary]
    assert event.subjectId == A and not event.dmOnly
    assert not scraps() and obj.id not in room().equipment_slots.get(A, {})


def test_interrupted_rest(kit, monkeypatch):
    assert make(kit).is_success
    room().hit_points[B] = 10
    room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 2)
    def pause():
        response = client.post(BASE + "/sheet/rest?playerKey=dm&rest=shortRest",
                               json=[dict(sheetId=B, resourceId="hitDieD10", count=1)])
        assert response.is_success and scraps()[0].scrap.seconds == 60
        assert elapse(scraps()[0], 60).status_code == 409
        return BASE + "/inspiration/" + room().pending_inspiration.id + "?dieIndex=0&playerKey=" + B
    old = pause()
    server.rooms.clear()
    assert scraps() and client.post(old).status_code == 404
    url = pause()
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not scraps() and sum("Fell apart" in e.summary for e in room().events) == 1
