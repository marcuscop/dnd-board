"""SRD 5.2.1 pp. 93–95, 98. Public navigation checks and accurate Map consultation."""
from copy import deepcopy

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, ProficiencyLevel, enum_value
from dnd_board.rules.equipment import EquipmentCategory, equipment_definition, tool_equipment_item
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.shared.tool_types import ToolType
from dnd_board.rules.tools import tool_definition
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, start
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check

CART = "cartographersTools"
NAV = "navigatorsTools"
TASKS = [(CART, 0, "Harbor", 15, True), (NAV, 0, "Passage", 10, False), (NAV, 1, "Night watch", 15, True)]


def task(key, spec, **changes):
    tool, index, name, dc, qualified = spec
    return check(key, **(dict(tool=tool, task=index, ability="wisdom", subject=name, difficultyClass=dc,
                              qualified=qualified) | changes))


def survival(**changes):
    params = dict(playerKey=A, ability="wisdom", skill="survival", difficultyClass=15)
    return client.post(FIRST + "/rolls/ability-check", params=params | changes)


@pytest.mark.parametrize("spec", TASKS)
@pytest.mark.parametrize("delta", [-1, 0])
def test_task(party, monkeypatch, spec, delta):
    tool, index, name, dc, qualified = spec
    key = grant(tool)
    start()
    board = deepcopy((room().board_id, room().fog, room().tokens))
    monkeypatch.setattr("random.randint", lambda *_: dc + delta)
    roll = task(key, spec).json()["roll"]
    assert roll["testDifficultyClass"] == dc and roll["testSucceeded"] == (delta == 0)
    assert roll["modifier"] == 0 and not roll.get("checkSkill")
    assert not left(ResourceId.ACTION) and item(key).quantity == 1
    assert board == (room().board_id, room().fog, room().tokens)
    assert not any(i.definitionId and i.definitionId.name == "MAP" for i in room().party.members[0].sheet.equipment)
    server.rooms.clear()
    event, = [e for e in room().events if name in e.summary]
    assert not event.dmOnly and ("Success" if delta == 0 else "Failure") in event.summary


@pytest.mark.parametrize("spec", TASKS)
def test_denials(party, spec):
    key = grant(spec[0])
    wrong = grant("map")
    start()
    assert task(wrong, spec).status_code == 409
    for bad in [dict(qualified=not spec[4]), dict(subject=" "), dict(confirmed=False), dict(detail="hidden"),
                dict(wearer=B), dict(ability="intelligence"), dict(difficultyClass=12), dict(task=2),
                dict(mapItem=wrong, wayfinding=True)]:
        assert task(key, spec, **bad).status_code in (400, 409)
    assert left(ResourceId.ACTION)


@pytest.mark.parametrize("spec", TASKS)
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
    assert task(key, spec).is_success


@pytest.mark.parametrize("source", ["shared", "carried"])
def test_bonus(party, monkeypatch, source):
    key = grant("map") if source == "carried" else source
    monkeypatch.setattr("random.randint", lambda *_: 10)
    assert not survival().json()["roll"]["testSucceeded"]
    def attempt():
        result = survival(mapItem=key, wayfinding=True)
        if result.is_success:
            roll = result.json()["roll"]
            assert roll["testSucceeded"] and roll["modifier"] == 5 and roll["total"] == 15
            assert len(roll["dice"]) == 1 and "Map +5" in roll["label"]
            assert sum(m["value"] == 5 for m in roll["modifierBreakdown"]) == 1
        return result
    checkpoint(monkeypatch, room(), attempt)
    assert sum("Map +5" in e.summary for e in room().events) == 1
    assert not survival().json()["roll"]["testSucceeded"]
    if source == "carried":
        assert item(key).quantity == 1


@pytest.mark.parametrize("policy", ["approval", "automatic", "adjudication"])
def test_invalid_map(party, policy):
    key = grant("map")
    wrong = grant(NAV)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    for bad in [dict(mapItem=key), dict(wayfinding=True), dict(mapItem=wrong, wayfinding=True),
                dict(mapItem=key, wayfinding=True, skill="nature"), dict(mapItem=key, wayfinding=True, ability="dexterity"),
                dict(mapItem=key, wayfinding=True, tool=[NAV, CART]), dict(mapItem=key, wayfinding=True, tool="bogus"),
                dict(mapItem=key, wayfinding=True, difficultyClass=100), dict(mapItem=key, wayfinding=True, skill=["survival", "nature"])]:
        assert survival(**bad).status_code == 400 and not room().proposals


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key = grant(NAV)
    chart = grant("map")
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = task(key, TASKS[2], skill="survival", bonus=True, mapItem=chart, wayfinding=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Night watch", "stars are visible", "Fast Hands", "Survival", "DC 15", "Map +5"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success


@pytest.mark.parametrize("part", ["map", "kit", "ordinary"])
def test_transfer(party, part):
    key = grant(NAV)
    chart = grant("map")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    args = dict(mapItem=chart, wayfinding=True)
    result = survival(**args) if part == "ordinary" else task(key, TASKS[1], skill="survival", **args)
    proposal = result.json()["proposal"]
    assert "Map +5" in proposal["label"]
    assert client.post(FIRST + "/inventory?playerKey=" + A,
                       json=dict(action="give", item=key if part == "kit" else chart, target=B)).is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code in (400, 409)
    assert not any("Map +5" in e.summary for e in room().events)


def test_combined(party, monkeypatch):
    key = grant(NAV)
    config = room().party.members[0].sheet
    config.proficiencies = ["Navigator’s Tools"]
    config.baseSkills = {"survival": ProficiencyLevel.EXPERTISE}
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 4)
    for count in (2, 1):
        if count == 1:
            assert condition("poisoned").is_success
        roll = task(key, TASKS[2], skill="survival", mapItem="shared", wayfinding=True).json()["roll"]
        assert len(roll["dice"]) == count and roll["modifier"] == 11 and roll["testSucceeded"]


@pytest.mark.parametrize("kind", ["inspiration", "lucky"])
def test_interrupted(party, monkeypatch, kind):
    if kind == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    else:
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 9)
    result = survival(mapItem="shared", wayfinding=True).json()
    if kind == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?dieIndex=0&playerKey="
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?use=true&playerKey="
    assert condition("poisoned").status_code == 409
    assert client.post(url + B).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 10)
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    event, = [e for e in room().events if "Map +5" in e.summary]
    assert "Success" in event.summary


def test_distinct_maps(party):
    first, second = grant("map"), grant("map")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = survival(mapItem=second, wayfinding=True).json()["proposal"]
    label = f"Map #{second[-6:]} +5"
    assert label in proposal["label"] and first != second
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).is_success
    assert any(label in e.summary for e in room().events)
