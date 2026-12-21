import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, PartyManifest, PartyMemberConfig,
    PartyMemberSheet, ToolType, enum_key,
)
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.shared.resources import ResourceId


BASE = "/api/rooms/inspired-rest"
REST = f"{BASE}/sheet/rest?playerKey=dm&rest=short"
INSPIRATION = enum_key(ResourceId.HEROIC_INSPIRATION)


@pytest.fixture
def party(monkeypatch):
    room = server.get_or_create_room("inspired-rest")
    room.party = PartyManifest(members=[
        PartyMemberConfig(
            id=player, name=player, maxHp=30, abilityScores=AbilityScores(10, 10, 8, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[
                CharacterClassLevel(ClassType.FIGHTER, 2),
                CharacterClassLevel(ClassType.ROGUE, 2),
            ]),
        ) for player in ("player-1", "player-2")
    ])
    for player in ("player-1", "player-2"):
        room.hit_points[player] = 5
        room.resource_uses[player] = {INSPIRATION: 1, "secondWind": 0}
    server.save_room_to_disk(room)
    draws = iter([1, 7, 2, 8, 4])
    monkeypatch.setattr(random, "randint", lambda low, high: next(draws))
    return TestClient(server.app), room


def test_rest_waits_for_each_owner_and_keeps_paid_uses_across_recovery(party):
    client, room = party
    response = client.post(REST, json=[
        {"sheetId": "player-1", "resourceId": "hitDieD10", "count": 2},
        {"sheetId": "player-2", "resourceId": "hitDieD8", "count": 1},
    ])
    prompt, = response.json()["pendingInspiration"]
    assert prompt["sheetId"] == "player-1"
    assert [die["value"] for die in prompt["dice"]] == [1, 7]
    url = f"{BASE}/inspiration/{prompt['id']}"
    assert client.post(f"{url}?playerKey=player-2&dieIndex=1").status_code == 403
    assert client.post(f"{url}?playerKey=player-1&dieIndex=2").status_code == 400
    chosen = client.post(f"{url}?playerKey=player-1&dieIndex=1")
    assert chosen.status_code == 200 and "sheets" not in chosen.json()
    assert room.hit_points["player-1"] == 5
    assert room.resource_uses["player-1"]["secondWind"] == 0
    assert client.post(f"{url}?playerKey=player-1").status_code == 404
    assert not client.get(f"{BASE}/sheet?playerKey=player-1").json()["pendingInspiration"]
    second, = client.get(f"{BASE}/sheet?playerKey=player-2").json()["pendingInspiration"]
    assert second["dice"][0]["value"] == 8
    assert client.post(f"{BASE}/inspiration/{second['id']}?playerKey=player-2").status_code == 200
    assert room.pending_inspiration is None
    assert any(entry.roll.dice == [1, 2] and "7 → 2" in entry.roll.label for entry in room.roll_history)
    server.rooms.clear()
    restored = server.get_or_create_room("inspired-rest")
    assert restored.hit_points["player-1"] == 7
    assert restored.hit_points["player-2"] == 12
    assert restored.resource_uses["player-1"]["hitDieD10"] == 0
    assert restored.resource_uses["player-2"]["hitDieD8"] == 1
    assert restored.resource_uses["player-1"][INSPIRATION] == 0
    assert restored.resource_uses["player-2"][INSPIRATION] == 1
    assert restored.resource_uses["player-1"]["secondWind"] == 1


def test_multiclass_keep_first_group_reroll_second_after_grant_choice(party):
    client, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    room.resource_uses["player-2"][INSPIRATION] = 0
    response = client.post(REST, json=[
        {"sheetId": "player-1", "resourceId": "hitDieD10", "count": 1},
        {"sheetId": "player-1", "resourceId": "hitDieD8", "count": 2},
    ])
    grant, = response.json()["pendingRestPrompts"]
    response = client.post(f"{BASE}/sheet/rest/prompts/{grant['id']}/respond?playerKey=player-1",
                           json={"targetSheetIds": ["player-2"]})
    first, = response.json()["pendingInspiration"]
    assert first["dice"][0]["sides"] == 10
    assert client.post(f"{BASE}/inspiration/{first['id']}?playerKey=player-1").status_code == 200
    second = room.pending_inspiration.public()
    assert [(die["sides"], die["value"]) for die in second["dice"]] == [(8, 7), (8, 2)]
    assert room.resource_uses["player-2"][INSPIRATION] == 0
    assert client.post(f"{BASE}/inspiration/{second['id']}?playerKey=dm&dieIndex=1").status_code == 200
    assert room.pending_rest is room.pending_inspiration is None
    assert room.hit_points["player-1"] == 19
    assert room.resource_uses["player-1"][INSPIRATION] == 0
    assert room.resource_uses["player-2"][INSPIRATION] == 1


def test_spend_on_first_group_prevents_second_offer_and_caps_healing(party):
    client, room = party
    room.hit_points["player-1"] = 28
    response = client.post(REST, json=[
        {"sheetId": "player-1", "resourceId": "hitDieD10", "count": 1},
        {"sheetId": "player-1", "resourceId": "hitDieD8", "count": 1},
    ])
    prompt, = response.json()["pendingInspiration"]
    answer = client.post(f"{BASE}/inspiration/{prompt['id']}?playerKey=player-1&dieIndex=0")
    assert answer.status_code == 200
    assert room.pending_inspiration is None
    assert room.hit_points["player-1"] == 30
    assert room.resource_uses["player-1"][INSPIRATION] == 0
    assert any(entry.roll.dice == [7] and "2 HP restored" in entry.roll.label for entry in room.roll_history)
    assert any(entry.roll.dice == [2] and "0 HP restored" in entry.roll.label for entry in room.roll_history)
