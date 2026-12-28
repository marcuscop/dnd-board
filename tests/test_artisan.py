"""SRD 5.2.1 pp. 93–94. Named artisan work, final checks and public outcomes."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, enum_value
from dnd_board.rules.equipment import EquipmentCategory, equipment_definition, tool_equipment_item
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.shared.tool_types import ToolType
from dnd_board.rules.tools import tool_definition
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check

WORK = [
    ("leatherworkersTools", 0, "dexterity", "Satchel", "Hawk", False),
    ("masonsTools", 0, "strength", "West arch", "Symbol", False),
    ("masonsTools", 0, "strength", "Lintel", "Hole", False),
    ("paintersSupplies", 0, "wisdom", "Old bridge", None, True),
    ("weaversTools", 0, "dexterity", "Torn cape", None, False),
    ("weaversTools", 1, "dexterity", "Cuff", "Star", True),
    ("woodcarversTools", 0, "dexterity", "Oak staff", "Spiral", False),
]


def work(key, spec, **updates):
    tool, task, ability, subject, detail, qualified = spec
    args = dict(tool=tool, task=task, ability=ability, subject=subject, qualified=qualified)
    if detail:
        args["detail"] = detail
    return check(key, **(args | updates))


@pytest.mark.parametrize("spec", WORK)
@pytest.mark.parametrize("total", [9, 10])
def test_result(party, monkeypatch, spec, total):
    tool, index, ability, subject, detail, qualified = spec
    key = grant(tool)
    start()
    monkeypatch.setattr("random.randint", lambda *_: total - (3 if ability == "strength" else 0))
    roll = work(key, spec).json()["roll"]
    assert roll["testDifficultyClass"] == 10 and roll["testSucceeded"] == (total == 10)
    assert not left(ResourceId.ACTION) and item(key).quantity == 1
    assert work(key, spec).status_code == 409
    server.rooms.clear()
    event, = [e for e in room().events if subject in e.summary]
    assert not event.dmOnly and event.subjectId == A
    assert ("Success" if total == 10 else "Failure") in event.summary
    if detail:
        assert detail in event.summary
    if qualified:
        assert ("seen this subject" if index == 0 else "design is Tiny") in event.summary
    assert not room().ground_oil and not room().footwear


@pytest.mark.parametrize("spec", WORK)
def test_denials(party, spec):
    key = grant(spec[0])
    other = grant("alchemistsSupplies")
    start()
    assert work(other, spec).status_code == 409
    for bad in [dict(subject=" "), dict(subject="x" * 81), dict(confirmed=False), dict(qualified=not spec[-1]),
                dict(detail=" "), dict(detail="x" * 81), dict(patch="Oil"), dict(wearer=B),
                dict(difficultyClass=11), dict(ability="charisma")]:
        assert work(key, spec, **bad).status_code in (400, 409)
    if spec[0] == "masonsTools":
        assert work(key, spec, detail="Door").status_code == 400
    assert left(ResourceId.ACTION)


@pytest.mark.parametrize("spec", [WORK[i] for i in (0, 1, 3, 4, 6)])
def test_background(party, spec):
    key = spec[0]
    tool = enum_value(ToolType, key)
    new = tool_equipment_item(tool)
    stock = equipment_definition(new.definitionId)
    definition = tool_definition(tool)
    assert new.id == key and stock.category == EquipmentCategory.TOOL
    assert stock.cost == definition.cost and new.weight == definition.weightLb
    room().party.members[0].sheet.equipment.append(EquipmentItem(key, tool.value))
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert work(key, spec).is_success


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key = grant("weaversTools")
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = work(key, WORK[5], bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Cuff", "Star", "design is Tiny", "Fast Hands", "DC 10"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success


def test_stale(party):
    key = grant("paintersSupplies")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = work(key, WORK[3]).json()["proposal"]
    assert "seen this subject" in proposal["label"]
    assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not any("Old bridge" in e.summary for e in room().events)


def test_inspiration(party, monkeypatch):
    key = grant("masonsTools")
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 6)
    prompt = work(key, WORK[2]).json()["inspiration"]
    assert not any("Lintel" in e.summary for e in room().events)
    url = BASE + "/inspiration/" + prompt["id"] + "?dieIndex=0&playerKey="
    assert client.post(url + B).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 7)
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    event, = [e for e in room().events if "Lintel" in e.summary]
    assert "Hole" in event.summary and "Success" in event.summary and not left(ResourceId.ACTION)


@pytest.mark.parametrize("policy", ["automatic", "approval", "adjudication"])
def test_missing_task(party, policy):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    args = dict(playerKey=A, ability="dexterity", tool="weaversTools")
    for extra in [dict(detail="Hawk"), dict(qualified=True), dict(confirmed=True), dict(bonus=True),
                  dict(subject="Cuff"), dict(item="kit"), dict(wearer=B), dict(patch="x"), dict(revision="1")]:
        result = client.post(FIRST + "/rolls/ability-check", params=args | extra)
        assert result.status_code == 400 and not room().proposals
    assert client.post(FIRST + "/rolls/ability-check", params=args).is_success
