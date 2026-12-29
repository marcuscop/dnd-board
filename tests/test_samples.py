"""SRD 5.2.1 pp. 93–94. Public samples, DM knowledge and tool access."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, enum_value
from dnd_board.rules.equipment import EquipmentCategory, equipment_definition, tool_equipment_item
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.shared.tool_types import ToolType
from dnd_board.rules.tools import tool_definition
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check

TASKS = [
    ("brewersSupplies", 0, "Detect poisoned drink", 15),
    ("brewersSupplies", 1, "Identify alcohol", 10),
    ("cooksUtensils", 0, "Improve food's flavor", 10),
    ("cooksUtensils", 1, "Detect spoiled or poisoned food", 15),
    ("glassblowersTools", 0, "Discern what a glass object held in the past 24 hours", 15),
    ("pottersTools", 0, "Discern what a ceramic object held in the past 24 hours", 15),
    ("jewelersTools", 0, "Discern a gem's value", 15),
    ("herbalismKit", 0, "Identify a plant", 10),
    ("poisonersKit", 0, "Detect a poisoned object", 10),
]


@pytest.mark.parametrize("tool,index,description,dc", TASKS)
@pytest.mark.parametrize("delta", [-1, 0])
def test_samples(party, monkeypatch, tool, index, description, dc, delta):
    key = grant(tool)
    start()
    monkeypatch.setattr("random.randint", lambda *_: dc + delta)
    ability = "wisdom" if tool == "cooksUtensils" else "intelligence"
    result = check(key, index, tool=tool, ability=ability, subject="Sample A")
    roll = result.json()["roll"]
    assert roll["testDifficultyClass"] == dc and roll["testSucceeded"] == (delta == 0)
    assert roll["label"].startswith(description + " · Sample A")
    if tool == "cooksUtensils" and index == 0:
        assert "privately" not in roll["label"] and "Inconclusive" not in roll["label"]
    else:
        result_text = "DM reveals the answer privately" if delta == 0 else "Inconclusive"
        assert roll["label"].endswith(result_text) and result_text in room().events[-1].summary
    assert not left(ResourceId.ACTION) and item(key).quantity == 1
    assert not any(room().condition_overrides.values()) and not room().ground_oil
    assert sum("Sample A" in e.summary for e in room().events) == 1


@pytest.mark.parametrize("tool", sorted({t[0] for t in TASKS}))
def test_background(party, tool):
    kind = enum_value(ToolType, tool)
    new = tool_equipment_item(kind)
    stock = equipment_definition(new.definitionId)
    definition = tool_definition(kind)
    assert new.id == tool and stock.category == EquipmentCategory.TOOL
    assert stock.cost == definition.cost and new.weight == definition.weightLb
    room().party.members[0].sheet.equipment.append(EquipmentItem(tool, kind.value))
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert check(tool, tool=tool, ability="wisdom" if tool == "cooksUtensils" else "intelligence").is_success


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key = grant("brewersSupplies")
    other = grant("poisonersKit")
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    for bad in [dict(item=other), dict(confirmed=False), dict(subject=" "), dict(patch="square"),
                dict(ability="wisdom"), dict(difficultyClass=15), dict(revision="1")]:
        assert check(key, 1, tool="brewersSupplies", **bad).status_code in (400, 409)
    proposal = check(key, 1, tool="brewersSupplies", subject="Cider").json()["proposal"]
    assert "Identify alcohol · Cider" in proposal["label"] and "DC 10" in proposal["label"]
    assert left(ResourceId.ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not left(ResourceId.ACTION) and not client.post(url, json={}).is_success


def test_transfer(party):
    key = grant("herbalismKit")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = check(key, tool="herbalismKit").json()["proposal"]
    assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
