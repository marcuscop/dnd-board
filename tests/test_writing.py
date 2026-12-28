"""SRD 5.2.1 pp. 93–94. Protective writing, handwriting and wax seals."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, enum_value
from dnd_board.rules.backgrounds import (
    BackgroundEquipmentChoice, BackgroundType, background_default_tool, background_equipment,
)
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

CALLIGRAPHY = "calligraphersSupplies"
FORGERY = "forgeryKit"
TASKS = [(CALLIGRAPHY, 0, 15), (FORGERY, 0, 15), (FORGERY, 1, 20)]


def write(key, spec=TASKS[1], **changes):
    tool, task, _ = spec
    args = dict(tool=tool, task=task, ability="dexterity", subject="Exhibit A")
    if spec == TASKS[1]:
        args.update(detail="10", qualified=True)
    return check(key, **(args | changes))


@pytest.mark.parametrize("spec", TASKS)
@pytest.mark.parametrize("delta", [-1, 0])
def test_result(party, monkeypatch, spec, delta):
    tool, task, dc = spec
    key = grant(tool)
    start()
    monkeypatch.setattr("random.randint", lambda *_: dc + delta)
    roll = write(key, spec).json()["roll"]
    assert roll["testDifficultyClass"] == dc and roll["testSucceeded"] == (delta == 0)
    assert not roll.get("checkSkill") and roll["modifier"] == 0
    assert not left(ResourceId.ACTION) and item(key).quantity == 1
    assert write(key, spec).status_code == 409
    server.rooms.clear()
    event, = [e for e in room().events if "Exhibit A" in e.summary]
    assert not event.dmOnly and event.subjectId == A
    assert ("Success" if delta == 0 else "Failure") in event.summary
    assert tool_definition(enum_value(ToolType, tool)).utilizeActions[task].description in event.summary
    assert ("Word count · 10" in event.summary) == (spec == TASKS[1])


@pytest.mark.parametrize("spec", TASKS)
def test_denials(party, spec):
    key = grant(spec[0])
    other = grant(FORGERY if spec[0] == CALLIGRAPHY else CALLIGRAPHY)
    start()
    assert write(other, spec).status_code == 409
    for bad in [dict(subject=" "), dict(confirmed=False), dict(qualified=spec != TASKS[1]),
                dict(detail="private text"), dict(wearer=B), dict(difficultyClass=10), dict(ability="intelligence")]:
        assert write(key, spec, **bad).status_code in (400, 409)
    if spec != TASKS[1]:
        assert write(key, spec, detail="1").status_code == 400
    assert left(ResourceId.ACTION)


def test_count(party):
    key = grant(FORGERY)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    for invalid in (None, "", "0", "-1", "1.5", "11", "10 words"):
        assert write(key, detail=invalid).status_code == 400
    assert not room().proposals
    proposal = write(key, detail="1").json()["proposal"]
    assert "Word count · 1" in proposal["label"]


@pytest.mark.parametrize("key", [CALLIGRAPHY, FORGERY])
def test_background(party, key):
    tool = enum_value(ToolType, key)
    new = tool_equipment_item(tool)
    stock = equipment_definition(new.definitionId)
    assert new.id == key and stock.category == EquipmentCategory.TOOL
    assert stock.cost == tool_definition(tool).cost and new.weight == 5
    room().party.members[0].sheet.equipment.append(EquipmentItem(key, tool.value))
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert write(key, TASKS[1] if key == FORGERY else TASKS[0]).is_success


@pytest.mark.parametrize("background", [BackgroundType.ACOLYTE, BackgroundType.SAGE])
def test_package(background):
    assert background_default_tool(background) == ToolType.CALLIGRAPHERS_SUPPLIES
    package = background_equipment(background, BackgroundEquipmentChoice.PACKAGE)
    supplies, = [i for i in package if i.id == CALLIGRAPHY]
    assert supplies.definitionId == tool_equipment_item(ToolType.CALLIGRAPHERS_SUPPLIES).definitionId
    assert not background_equipment(background, BackgroundEquipmentChoice.GOLD)


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key = grant(FORGERY)
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = write(key, bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Exhibit A", "Word count · 10", "Fast Hands", "Dexterity DC 15"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success
    assert sum("Word count · 10" in e.summary for e in room().events) == 1


def test_transfer(party):
    key = grant(FORGERY)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = write(key, TASKS[2]).json()["proposal"]
    assert "wax seal" in proposal["label"]
    assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not any("Exhibit A" in e.summary for e in room().events)
