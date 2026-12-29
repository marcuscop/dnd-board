"""SRD 5.2.1 pp. 93–94, 97. Disguise Kit makeup and public wearers."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, ProficiencyLevel, TokenKind
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check

KIT = "disguiseKit"


def makeup(key, **changes):
    args = dict(tool=KIT, ability="charisma", wearer=B, subject="Stage paint")
    return check(key, **(args | changes))


@pytest.mark.parametrize("wearer", [A, B])
@pytest.mark.parametrize("face", [9, 10])
def test_result(party, monkeypatch, wearer, face):
    key = grant(KIT)
    start()
    monkeypatch.setattr("random.randint", lambda *_: face)
    roll = makeup(key, wearer=wearer).json()["roll"]
    assert roll["testDifficultyClass"] == 10 and roll["testSucceeded"] == (face == 10)
    assert not roll.get("checkSkill") and roll["modifier"] == 0
    assert item(key).weight == 3 and item(key).quantity == 1 and not left(ResourceId.ACTION)
    assert makeup(key).status_code == 409
    server.rooms.clear()
    event, = [e for e in room().events if "Stage paint" in e.summary]
    assert not event.dmOnly and event.subjectId == A
    assert f"Wearer · {room().tokens[wearer].name}" in event.summary
    assert ("Success" if face == 10 else "Failure") in event.summary
    assert not room().footwear
    params = dict(playerKey=wearer, ability="charisma", skill="deception")
    result = client.post(f"{BASE}/sheet/{wearer}/rolls/ability-check", params=params)
    assert len(result.json()["roll"]["dice"]) == 1


def test_denials(party):
    key = grant(KIT)
    start()
    room().tokens["hidden"] = replace(room().tokens[B], id="hidden", kind=TokenKind.ASSET, name="Secret")
    for bad in [dict(wearer=None), dict(wearer="missing"), dict(wearer="hidden"), dict(subject=" "),
                dict(confirmed=False), dict(ability="dexterity"), dict(difficultyClass=15), dict(task=1),
                dict(detail="Costume"), dict(qualified=True), dict(item="club")]:
        result = makeup(key, **bad)
        assert result.status_code in (400, 409) and "Secret" not in result.text
    assert left(ResourceId.ACTION) and not room().proposals


def test_legacy_and_training(party, monkeypatch):
    config = room().party.members[0].sheet
    config.equipment.append(EquipmentItem(KIT, "Disguise Kit"))
    config.proficiencies = ["Disguise Kit"]
    config.baseSkills = {"performance": ProficiencyLevel.PROFICIENT}
    server.save_room_to_disk(room())
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda *_: 7)
    roll = makeup(KIT, skill="performance").json()["roll"]
    assert len(roll["dice"]) == 2 and roll["modifier"] == 3 and roll["testSucceeded"]


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key = grant(KIT)
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = makeup(key, bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Hero2", "Stage paint", "Fast Hands", "Charisma DC 10"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[A]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success
    assert sum("Stage paint" in e.summary for e in room().events) == 1


@pytest.mark.parametrize("change", ["kit", "wearer"])
def test_stale(party, change):
    key = grant(KIT)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = makeup(key).json()["proposal"]
    if change == "kit":
        assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    else:
        room().tokens.pop(B)
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not any("Stage paint" in e.summary for e in room().events)


def test_inspiration(party, monkeypatch):
    key = grant(KIT)
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    room().footwear[B] = {"name": "Red boots", "revision": "original"}
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 9)
    prompt = makeup(key).json()["inspiration"]
    assert not any("Stage paint" in e.summary for e in room().events)
    url = BASE + "/inspiration/" + prompt["id"] + "?dieIndex=0&playerKey="
    assert client.post(url + B).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 10)
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    event, = [e for e in room().events if "Stage paint" in e.summary]
    assert "Hero2" in event.summary and "Success" in event.summary and not left(ResourceId.ACTION)
    assert room().footwear[B]["name"] == "Red boots"


@pytest.mark.parametrize("duplicate", [False, True])
def test_wearer_identity(party, duplicate):
    key = grant(KIT)
    if duplicate:
        room().party.members[0].name = "Hero2"
        server.save_room_to_disk(room())
        server.rooms.clear()
    room().tokens["private"] = replace(room().tokens[B], id="private", kind=TokenKind.ASSET)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = makeup(key).json()["proposal"]
    label = "Wearer · Hero2" + (f" ({B})" if duplicate else "")
    assert label + " · Utilize" in proposal["label"]
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).is_success
    event, = [e for e in room().events if "Stage paint" in e.summary]
    assert label + " · Utilize" in event.summary
