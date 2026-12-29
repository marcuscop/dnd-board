"""SRD 5.2.1 pp. 83, 93–94. Separate Gaming Set proficiencies and game outcomes."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, ProficiencyLevel, TokenKind, enum_value
from dnd_board.rules.backgrounds import (
    BackgroundEquipmentChoice, BackgroundType, background_equipment, background_tool_options,
)
from dnd_board.rules.equipment import equipment_definition, tool_equipment_item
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

SETS = ["diceSet", "dragonchessSet", "playingCardSet", "threeDragonAnteSet"]


def play(key, game=SETS[0], task=0, **changes):
    args = dict(tool=game, task=task, ability="wisdom", subject="Tavern match")
    if task == 0:
        args["detail"] = B
    return check(key, **(args | changes))


@pytest.mark.parametrize("game", SETS)
@pytest.mark.parametrize("task,dc", [(0, 10), (1, 20)])
@pytest.mark.parametrize("delta", [-1, 0])
def test_result(party, monkeypatch, game, task, dc, delta):
    key = grant(game)
    start()
    monkeypatch.setattr("random.randint", lambda *_: dc + delta)
    roll = play(key, game, task).json()["roll"]
    assert roll["testDifficultyClass"] == dc and roll["testSucceeded"] == (delta == 0)
    assert not roll.get("checkSkill") and roll["modifier"] == 0
    assert item(key).quantity == 1 and not left(ResourceId.ACTION)
    assert play(key, game, 1 - task).status_code == 409
    server.rooms.clear()
    event, = [e for e in room().events if "Tavern match" in e.summary]
    assert not event.dmOnly and event.subjectId == A
    assert ("Success" if delta == 0 else "Failure") in event.summary
    assert ("Participant · Hero2" in event.summary) == (task == 0)
    assert ("Win the game" in event.summary) == (task == 1)
    assert enum_value(ToolType, game).value in event.summary


@pytest.mark.parametrize("game", SETS)
def test_variant(party, game):
    tool = enum_value(ToolType, game)
    assert tool in background_tool_options(BackgroundType.SOLDIER)
    package = background_equipment(BackgroundType.SOLDIER, BackgroundEquipmentChoice.PACKAGE, tool)
    kit, = [i for i in package if i.id == game]
    assert kit.definitionId == tool_equipment_item(tool).definitionId
    assert equipment_definition(kit.definitionId).cost == tool_definition(tool).cost
    assert not background_equipment(BackgroundType.SOLDIER, BackgroundEquipmentChoice.GOLD, tool)
    config = room().party.members[0].sheet
    config.proficiencies = [tool.value]
    config.equipment.append(EquipmentItem(game, tool.value))
    server.save_room_to_disk(room())
    server.rooms.clear()
    for other in SETS:
        key = game if game == other else "@shared"
        roll = play(key, other, task=1).json()["roll"]
        assert roll["modifier"] == (3 if other == game else 0)
        assert ("Shared set" in roll["label"]) == (other != game)


def test_denials(party):
    key = grant(SETS[0])
    start()
    room().tokens["hidden"] = replace(room().tokens[B], id="hidden", kind=TokenKind.ASSET, name="Secret")
    for bad in [dict(detail=None), dict(detail="unknown"), dict(detail=A), dict(detail="hidden"),
                dict(subject=" "), dict(confirmed=False), dict(wearer=B), dict(task=1, detail=B),
                dict(difficultyClass=15), dict(ability="charisma"), dict(tool="gamingSet"),
                dict(tool=SETS[1]), dict(item="missing")]:
        result = play(key, **bad)
        assert result.status_code in (400, 409) and "Secret" not in result.text
    assert check("@shared", tool="disguiseKit", wearer=B, ability="charisma").status_code == 409
    assert left(ResourceId.ACTION)


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = play("@shared", SETS[2], detail="@table", bonus=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Playing Card Set", "Shared set", "Tavern match",
                                                "Identified privately", "Fast Hands", "Wisdom DC 10"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success
    event, = [e for e in room().events if "Tavern match" in e.summary]
    assert "Identified privately" in event.summary and "Hero2" not in event.summary


@pytest.mark.parametrize("change", ["kit", "participant"])
def test_stale(party, change):
    key = grant(SETS[1])
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = play(key, SETS[1]).json()["proposal"]
    assert "Hero2" in proposal["label"]
    if change == "kit":
        assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    else:
        room().tokens.pop(B)
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not any("Tavern match" in e.summary for e in room().events)


def test_combined(party, monkeypatch):
    config = room().party.members[0].sheet
    config.proficiencies = ["Dice Set"]
    config.baseSkills = {"insight": ProficiencyLevel.EXPERTISE}
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 4)
    for count in (2, 1):
        if count == 1:
            assert condition("poisoned").is_success
        roll = play("@shared", skill="insight").json()["roll"]
        assert len(roll["dice"]) == count and roll["modifier"] == 6 and roll["testSucceeded"]
