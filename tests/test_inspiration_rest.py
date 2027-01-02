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
    assert response.json()["shortRests"]["taken"] == 0
    assert client.post(BASE + "/short-rest-target?playerKey=dm&target=2").status_code == 409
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
    assert restored.short_rests_taken == 1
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


def test_resourceful_awards_only_on_completed_long_rest_and_persists(party):
    client, room = party
    room.party.members[0].sheet.race = "Human"
    room.party.members[1].sheet.race = "Elf"
    for uses in room.resource_uses.values():
        uses[INSPIRATION] = 0
    assert client.post(REST).status_code == 200
    assert room.resource_uses["player-1"][INSPIRATION] == 0
    assert client.post(f"{BASE}/sheet/rest?playerKey=dm&rest=long").status_code == 200
    assert room.resource_uses["player-1"][INSPIRATION] == 1
    assert room.resource_uses["player-2"][INSPIRATION] == 0
    assert sum("Resourceful" in entry.roll.sourceLabel for entry in room.roll_history) == 1
    server.rooms.clear()
    restored = server.get_or_create_room("inspired-rest")
    assert restored.resource_uses["player-1"][INSPIRATION] == 1
    restored.resource_uses["player-1"][INSPIRATION] = 0
    server.save_room_to_disk(restored)
    server.rooms.clear()
    assert server.get_or_create_room("inspired-rest").resource_uses["player-1"][INSPIRATION] == 0


def test_resourceful_skips_characters_unable_to_start_long_rest(party):
    client, room = party
    room.party.members[0].sheet.race = "Human"
    room.hit_points["player-1"] = 0
    room.resource_uses["player-1"][INSPIRATION] = 0
    assert client.post(f"{BASE}/sheet/rest?playerKey=dm&rest=long").status_code == 200
    assert room.resource_uses["player-1"][INSPIRATION] == 0


def test_musician_award_refills_inspiration_spent_during_hit_die_roll(party):
    client, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    response = client.post(REST, json=[{"sheetId": "player-2", "resourceId": "hitDieD10", "count": 1}])
    grant, = response.json()["pendingRestPrompts"]
    assert "hear" in grant["instructions"]
    response = client.post(f"{BASE}/sheet/rest/prompts/{grant['id']}/respond?playerKey=dm",
                           json={"targetSheetIds": ["player-2"]})
    choice, = response.json()["pendingInspiration"]
    assert client.post(f"{BASE}/inspiration/{choice['id']}?playerKey=dm&dieIndex=0").status_code == 200
    assert room.resource_uses["player-2"][INSPIRATION] == 1
    assert any("grants Heroic Inspiration" in entry.roll.label for entry in room.roll_history)


def test_musician_excludes_deafened_allies(party):
    from dnd_board.character_sheet import ConditionType

    client, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    room.condition_overrides["player-2"] = [ConditionType.DEAFENED]
    response = client.post(REST)
    prompt, = response.json()["pendingRestPrompts"]
    assert "player-2" not in {ally["sheetId"] for ally in prompt["targets"]}
    path = f"{BASE}/sheet/rest/prompts/{prompt['id']}/respond?playerKey=dm"
    assert client.post(path, json={"targetSheetIds": ["player-2"]}).status_code == 409
    assert client.post(path, json={"targetSheetIds": []}).status_code == 200


@pytest.mark.parametrize("initial", [0, 1])
def test_resourceful_and_musician_duplicate_awards_belong_to_recipient(party, initial):
    from dnd_board.application.rest_service import apply_rest_grants, choose_rest_grant, prepare_rest
    from dnd_board.character_sheet import RestType

    _, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    room.party.members[1].sheet.race = "Human"
    room.resource_uses["player-2"][INSPIRATION] = initial
    sheets = server.visible_sheets(room, server.Player("test-dm", "DM", "dm", None, room.id))[:2]
    pending = prepare_rest(sheets, RestType.LONG_REST, "dm", {})
    prompt_id, = pending.prompts
    choose_rest_grant(pending, prompt_id, ["player-2"])
    awards = apply_rest_grants(room, pending, sheets)
    assert len(awards) == 2
    assert room.resource_uses["player-2"][INSPIRATION] == 1
    overflow = [prompt for prompt, summary in awards if summary is None]
    assert len(overflow) == 1 + initial
    assert all(p.sourceSheetId == p.ownerPlayerKey == "player-2" for p in overflow)


def test_rest_overflow_defers_checkpoint_until_owner_responds(party):
    client, room = party
    room.party.members[0].sheet.race = "Human"
    room.party.members[1].sheet.race = "Elf"
    room.resource_uses["player-2"][INSPIRATION] = 0
    server.save_room_to_disk(room)
    path = server.save_path(room.id)
    original = path.read_bytes()
    response = client.post(f"{BASE}/sheet/rest?playerKey=dm&rest=long")
    prompt, = response.json()["inspirationAwards"]
    assert prompt["sheetId"] == "player-1"
    assert path.read_bytes() == original
    assert client.get(f"{BASE}/sheet?playerKey=player-2").json()["inspirationAwards"] == []
    result = client.post(f"{BASE}/inspiration-awards/{prompt['id']}?playerKey=player-1",
                         json={"targetSheetId": "player-2"})
    assert result.status_code == 200
    server.rooms.clear()
    restored = server.get_or_create_room("inspired-rest")
    assert restored.hit_points["player-1"] > 5
    assert restored.resource_uses["player-2"][INSPIRATION] == 1
    assert sum("received excess" in event.summary for event in restored.events) == 1


def test_musician_targets_cannot_change_during_offer(party):
    client, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    prompt, = client.post(REST).json()["pendingRestPrompts"]
    change = f"{BASE}/sheet/player-2/conditions/deafened?playerKey=player-2&active=true"
    assert client.post(change).status_code == 409
    path = f"{BASE}/sheet/rest/prompts/{prompt['id']}/respond?playerKey=dm"
    assert client.post(path, json={"targetSheetIds": []}).status_code == 200
    assert client.post(change).status_code == 200


@pytest.mark.parametrize("rest", ["short", "long"])
def test_dead_with_positive_hp_cannot_rest_but_living_allies_can(party, rest):
    from dnd_board.character_sheet import ConditionType

    client, room = party
    room.condition_overrides["player-1"] = [ConditionType.DEAD]
    room.party.members[0].sheet.race = "Human"
    room.resource_uses["player-1"][INSPIRATION] = 0
    room.temporary_hit_points["player-1"] = 4
    invalid = client.post(REST, json=[{"sheetId": "player-1", "resourceId": "hitDieD10", "count": 1}])
    assert invalid.status_code == 400 and room.pending_rest is None
    assert client.post(f"{BASE}/sheet/rest?playerKey=dm&rest={rest}").is_success
    server.rooms.clear()
    restored = server.get_or_create_room("inspired-rest")
    assert restored.hit_points["player-1"] == 5
    assert restored.temporary_hit_points["player-1"] == 4
    assert restored.resource_uses["player-1"]["secondWind"] == 0
    assert restored.resource_uses["player-1"][INSPIRATION] == 0
    assert restored.resource_uses["player-2"].get("secondWind", 1) > 0


@pytest.mark.parametrize("state", ["suppressed", "immune", "unconscious"])
def test_musician_hearing(party, state):
    from dnd_board.character_sheet import ConditionType as C

    client, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    key = "player-2"
    room.condition_overrides[key] = [C.DEAFENED]
    if state == "suppressed":
        room.suppressed_conditions[key] = [C.DEAFENED]
    elif state == "immune":
        room.party.members[1].sheet.conditionImmunities = [C.DEAFENED]
    else:
        room.condition_overrides[key] = [C.UNCONSCIOUS]
    server.save_room_to_disk(room)
    prompt, = client.post(REST).json()["pendingRestPrompts"]
    assert (key in {ally["sheetId"] for ally in prompt["targets"]}) == (state != "unconscious")
