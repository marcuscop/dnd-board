"""SRD 5.2.1 pp. 8–9, 64, 93–94. Instrument checks and stock."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, ProficiencyLevel, enum_value
from dnd_board.rules.backgrounds import BackgroundEquipmentChoice, BackgroundType, background_equipment
from dnd_board.rules.equipment import equipment_definition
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

WEIGHTS = dict(bagpipes=6, drum=3, dulcimer=10, flute=1, horn=2, lute=2, lyre=2, panFlute=2, shawm=1, viol=1)


def perform(key, instrument="flute", task=0, **changes):
    args = dict(tool=instrument, ability="charisma", subject="Recital", qualified=task == 0)
    return check(key, task, **(args | changes))


@pytest.mark.parametrize("instrument", WEIGHTS)
@pytest.mark.parametrize("task,dc", [(0, 10), (1, 15)])
@pytest.mark.parametrize("delta", [-1, 0])
def test_result(party, monkeypatch, instrument, task, dc, delta):
    key = grant(instrument)
    start()
    monkeypatch.setattr("random.randint", lambda *_: dc + delta)
    roll = perform(key, instrument, task).json()["roll"]
    assert roll["testDifficultyClass"] == dc and roll["testSucceeded"] == (delta == 0)
    assert not roll.get("checkSkill") and roll["modifier"] == 0
    assert item(key).weight == WEIGHTS[instrument] and item(key).quantity == 1
    assert not left(ResourceId.ACTION) and perform(key, instrument, 1 - task).status_code == 409
    server.rooms.clear()
    event, = [e for e in room().events if "Recital" in e.summary]
    assert not event.dmOnly and event.subjectId == A
    assert ("Success" if delta == 0 else "Failure") in event.summary
    assert ("Improvise a song" if task else "Play a known tune") in event.summary
    assert enum_value(ToolType, instrument).value in event.summary


@pytest.mark.parametrize("instrument", WEIGHTS)
def test_variant(party, instrument):
    tool = enum_value(ToolType, instrument)
    package = background_equipment(BackgroundType.ENTERTAINER, BackgroundEquipmentChoice.PACKAGE, tool)
    gear, = [i for i in package if i.id == instrument]
    definition = equipment_definition(gear.definitionId)
    assert definition.weightLb == tool_definition(tool).weightLb == WEIGHTS[instrument]
    assert definition.cost == tool_definition(tool).cost
    other = "flute" if instrument != "flute" else "horn"
    config = room().party.members[0].sheet
    config.proficiencies = [tool.value]
    config.equipment.append(EquipmentItem(instrument, tool.value))
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert perform(instrument, instrument).json()["roll"]["modifier"] == 3
    assert perform(grant(other), other).json()["roll"]["modifier"] == 0


def test_denials(party):
    key = grant("flute")
    start()
    for bad in [dict(qualified=False), dict(task=1, qualified=True), dict(subject=" "), dict(confirmed=False),
                dict(wearer=B), dict(detail=B), dict(difficultyClass=15), dict(ability="wisdom"),
                dict(tool="musicalInstrument"), dict(tool="lyre"), dict(item="@shared"), dict(bonus=True)]:
        assert perform(key, **bad).status_code in (400, 409)
    assert left(ResourceId.ACTION) and not any("Recital" in e.summary for e in room().events)


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key = grant("flute")
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = perform(key, bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Flute", "I know this tune.", "Recital", "Fast Hands", "Charisma DC 10"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success
    assert sum("Recital" in e.summary for e in room().events) == 1


def test_stale(party):
    key = grant("flute")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = perform(key, task=1).json()["proposal"]
    assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not any("Recital" in e.summary for e in room().events)


def test_combined(party, monkeypatch):
    config = room().party.members[0].sheet
    config.proficiencies = ["Flute"]
    config.baseSkills = {"performance": ProficiencyLevel.EXPERTISE}
    server.save_room_to_disk(room())
    key = grant("flute")
    monkeypatch.setattr("random.randint", lambda *_: 4)
    for count in (2, 1):
        if count == 1:
            assert condition("poisoned").is_success
        roll = perform(key, skill="performance").json()["roll"]
        assert len(roll["dice"]) == count and roll["modifier"] == 6 and roll["testSucceeded"]
