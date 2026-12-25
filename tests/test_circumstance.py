"""A DM ruling attaches to one real roll, including a deferred save or reaction."""
import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, PartyManifest, PartyMemberConfig, PartyMemberSheet
from dnd_board.rules.feats import general_feat_feature

BASE = "/api/rooms/rulings"
SHEET = BASE + "/sheet/player-1"
CHECK = SHEET + "/rolls/ability-check?playerKey=player-1&ability=strength"
SAVE = SHEET + "/rolls/saving-throw?playerKey=player-1&ability=dexterity"


@pytest.fixture
def client():
    room = server.get_or_create_room("rulings")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Rogue", maxHp=10,
        sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.ROGUE, 1)]),
    )])
    server.save_room_to_disk(room)
    return TestClient(server.app)


def rule(client, test="abilityCheck", mode="advantage", player="dm"):
    return client.post(SHEET + "/circumstance", params=dict(test=test, mode=mode, playerKey=player))


def current(client):
    return client.get(SHEET + "?playerKey=player-1").json()["sheet"].get("circumstance")


def fixed(monkeypatch, *faces):
    draws = iter(faces)
    monkeypatch.setattr(random, "randint", lambda low, high: next(draws))


def test_one_dm_ruling_survives_invalid_and_unrelated_attempts(client, monkeypatch):
    fixed(monkeypatch, 12, 5, 18, 9)
    assert rule(client, player="player-1").status_code == 403
    assert rule(client, "not-a-test").status_code == 400
    assert rule(client, mode="triple").status_code == 400
    assert rule(client).is_success
    assert client.post(CHECK + "&difficultyClass=100").status_code == 400
    assert client.post(SAVE).json()["roll"]["dice"] == [12]
    assert current(client)["mode"] == "advantage"
    roll = client.post(CHECK).json()["roll"]
    assert roll["dice"] == [5, 18] and roll["total"] == 18 + roll["modifier"]
    assert roll["circumstance"]["test"] == "abilityCheck"
    assert not current(client)
    assert client.post(CHECK).json()["roll"]["dice"] == [9]
    server.rooms.clear()
    room = server.get_or_create_room("rulings")
    assert sum("DM grants Advantage" in e.summary for e in room.events) == 1
    assert not current(client)


def test_dm_can_replace_and_clear_before_a_roll(client):
    assert rule(client).is_success
    assert rule(client, "attackRoll", "disadvantage").is_success
    assert current(client)["test"] == "attackRoll"
    assert rule(client, mode="clear", player="player-1").status_code == 403
    assert rule(client, mode="clear").is_success
    assert not current(client)
    assert rule(client).is_success
    server.rooms.clear()
    assert not current(client)


def test_declining_save_keeps_ruling_until_actual_roll(client, monkeypatch):
    fixed(monkeypatch, 16, 2)
    assert client.post(SHEET + "/save-preference?playerKey=player-1&enabled=true").is_success
    assert rule(client, "savingThrow", "disadvantage").is_success
    for fail in (True, False):
        prompt = client.post(SAVE).json()["saveChoice"]
        assert rule(client, mode="clear").status_code == 409
        roll = client.post(f"{BASE}/save-choices/{prompt['id']}", params=dict(playerKey="player-1", fail=fail)).json()["roll"]
        assert roll["dice"] == ([] if fail else [16, 2])
        assert bool(current(client)) == fail
    assert roll["total"] == 2 + roll["modifier"]


def test_initiative_keep_and_replace_either_die(client, monkeypatch):
    fixed(monkeypatch, 7, 17, 20)
    assert rule(client, "initiative").is_success
    assert client.post(SHEET + "/inspiration-award?playerKey=dm").is_success
    url = BASE + "/encounter/initiative?playerKey=dm"
    assert client.post(url, json=["player-1", "invalid"]).status_code == 404
    assert current(client)
    choice = client.post(url, json=["player-1"]).json()["inspiration"]
    assert [d["value"] for d in choice["dice"]] == [7, 17]
    assert not current(client)
    resolved = client.post(f"{BASE}/inspiration/{choice['id']}?playerKey=dm&dieIndex=0")
    entry, = resolved.json()["initiatives"]
    assert entry["die"] == 20 and entry["total"] == 20 + entry["modifier"]


@pytest.mark.parametrize("mode,faces,expected", [
    ("advantage", [4, 18], [4, 18]),
    ("disadvantage", [4, 18], [4]),
])
def test_lucky_combines_with_ruling_without_an_extra_draw(client, monkeypatch, mode, faces, expected):
    fixed(monkeypatch, *faces)
    room = server.get_or_create_room("rulings")
    room.party.members[0].sheet.feats = [general_feat_feature("lucky")]
    assert rule(client, mode=mode).is_success
    result = client.post(CHECK).json()
    if "prompt" in result:
        result = client.post(f"{BASE}/resolution-prompts/{result['prompt']['id']}/respond?playerKey=player-1&use=true").json()
    roll = result["roll"]
    assert roll["dice"] == expected
    assert roll["total"] == max(expected) + roll["modifier"]


def test_initiative_waits_for_entire_party_to_save(monkeypatch):
    root = "/api/rooms/test-campaign"
    client = TestClient(server.app)
    fixed(monkeypatch, 7, 17, 13, 14)
    assert client.post(root + "/sheet/player-2/inspiration-award?playerKey=dm").is_success
    assert client.post(root + "/sheet/player-1/circumstance?playerKey=dm&test=initiative&mode=advantage").is_success
    path = server.save_path("test-campaign")
    checkpoint = path.read_bytes()
    choice = client.post(root + "/encounter/initiative?playerKey=dm", json=["player-1", "player-2"]).json()["inspiration"]
    assert choice["sheetId"] == "player-2"
    assert path.read_bytes() == checkpoint
    assert client.post(root + "/inspiration/" + choice["id"] + "?playerKey=dm").is_success
    server.rooms.clear()
    room = server.get_or_create_room("test-campaign")
    assert room.events[-1].kind == "initiative" and "DM grants Advantage" in room.events[-1].summary


def test_contest_cancels_dm_advantage_against_poison(client, monkeypatch):
    from dnd_board.application.action_service import response_ability_roll
    from dnd_board.character_sheet import AbilityType, ConditionType
    room = server.get_or_create_room("rulings")
    room.condition_overrides["player-1"] = [ConditionType.POISONED]
    fixed(monkeypatch, 16)
    assert rule(client).is_success
    sheet = next(s for s in server.all_room_sheets(room) if s.id == "player-1")
    roll = response_ability_roll(sheet=sheet, ability=AbilityType.STRENGTH, action_id="contest",
                                 label="Strength", source_label="Contest", modifier=0,
                                 saving_throw_conditions=False)
    assert roll.dice == [16] and roll.d20Advantage and roll.d20Disadvantage


@pytest.mark.parametrize("mode,index,expected,kept", [
    ("advantage", 0, [19, 3], 19),
    ("disadvantage", 1, [2, 19], 2),
    ("advantage", None, [], None),  # Paralysis prevents a successful Dexterity save.
])
def test_indomitable_replaces_only_the_chosen_die(client, monkeypatch, mode, index, expected, kept):
    from dnd_board.character_sheet import AbilityScores, SpellId
    from dnd_board.rules.spells import wizard_spell_entry

    room = server.get_or_create_room("rulings")
    fighter = room.party.members[0]
    fighter.sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 9)]
    fighter.maxHp = 50
    fighter.abilityScores = AbilityScores(14, 10, 14, 10, 10, 10)
    room.party.members.append(PartyMemberConfig(
        id="player-2", name="Wizard", maxHp=30, abilityScores=AbilityScores(10, 10, 10, 18, 10, 10),
        sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                               spells=[wizard_spell_entry(SpellId.BURNING_HANDS)]),
    ))
    if index is None:
        from dnd_board.character_sheet import ConditionType
        room.condition_overrides["player-1"] = [ConditionType.PARALYZED]
    fixed(monkeypatch, 4, 4, 4, 2, 3, 19)
    assert rule(client, "savingThrow", mode).is_success
    damage = client.post(BASE + "/sheet/player-2/spells/burningHands/rolls/damage?playerKey=player-2").json()["roll"]
    answer = client.post(f"{BASE}/rolls/{damage['id']}/resolve?playerKey=dm&targetSheetId=player-1")
    if index is None:
        resolution = answer.json()["resolution"]
        assert resolution["targetHp"]["current"] == 38
        assert resolution["responseRolls"][0]["automaticSaveFailure"]
        assert current(client)["mode"] == "advantage"
        return
    prompt = answer.json()["prompt"]
    assert prompt["interceptorType"] == "rerollSavingThrow"
    assert prompt["pendingRoll"]["dice"] == [2, 3]
    path = f"{BASE}/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=true"
    for invalid in ("", "&choice=2", "&choice=-1"):
        assert client.post(path + invalid).status_code == 400
    assert room.resource_uses.get("player-1", {}).get("indomitable", 1) == 1
    response = client.post(path + f"&choice={index}").json()["resolution"]
    reroll = response["responseRolls"][-1]
    assert reroll["dice"] == expected and reroll["total"] == kept + 9
    assert response["targetHp"]["current"] == (44 if kept == 19 else 38)
    assert room.resource_uses["player-1"]["indomitable"] == 0


@pytest.mark.parametrize("conditions,expected", [
    ([], 8), (["INVISIBLE"], 13), (["STUNNED", "PARALYZED"], 3),
    (["INVISIBLE", "STUNNED", "PARALYZED"], 8),
])
def test_fixed_initiative_uses_dexterity_and_net_advantage(client, monkeypatch, conditions, expected):
    from dnd_board.character_sheet import AbilityScores, ConditionType

    room = server.get_or_create_room("rulings")
    room.party.members[0].abilityScores = AbilityScores(10, 7, 10, 10, 10, 10)
    room.condition_overrides["player-1"] = [ConditionType[c] for c in conditions]
    assert rule(client, "initiative").is_success
    assert client.post(SHEET + "/inspiration-award?playerKey=dm").is_success
    fixed(monkeypatch)
    url = BASE + "/encounter/initiative?fixed=true&playerKey="
    assert client.post(url + "player-1", json=["player-1"]).status_code == 403
    assert client.post(url + "dm", json=["player-1", "player-1"]).status_code == 400
    assert client.post(url + "dm", json=["player-1", "absent"]).status_code == 404
    response = client.post(url + "dm", json=["player-1"])
    assert response.json() == {"initiatives": [{"participantId": "player-1", "total": expected}]}
    assert current(client)


def test_fixed_score_preview_requires_dm_acceptance_and_saves_edits(client):
    url = BASE + "/encounter?playerKey=dm"
    score, = client.post(BASE + "/encounter/initiative?playerKey=dm&fixed=true",
                         json=["player-1"]).json()["initiatives"]
    room = server.get_or_create_room("rulings")
    assert room.encounter is None
    edited = score["total"] - 5
    response = client.post(url, json=[{"participantId": score["participantId"], "initiative": edited}])
    assert response.is_success, response.text
    server.rooms.clear()
    restored = server.get_or_create_room("rulings")
    assert restored.encounter.participants[0].initiative == edited


def test_surprise_is_dm_only_validated_and_scoped_to_selected_roll(client, monkeypatch):
    path = BASE + "/encounter/initiative?surprised=player-1&playerKey="
    participants = ["player-1"]
    fixed(monkeypatch, 15, 2, 11)
    assert client.post(path + "player-1", json=participants).status_code == 403
    assert rule(client, "initiative", "disadvantage").is_success
    assert client.post(path + "dm&surprised=absent", json=participants).status_code == 400
    assert current(client)
    entry, = client.post(path + "dm", json=participants).json()["initiatives"]
    assert entry["die"] == 2
    assert not current(client)
    entry, = client.post(BASE + "/encounter/initiative?playerKey=dm", json=participants).json()["initiatives"]
    assert entry["die"] == 11


@pytest.mark.parametrize("advantage", [False, True])
def test_surprise_history_only_commits_real_rolls_and_records_cancellation(client, monkeypatch, advantage):
    url = BASE + "/encounter/initiative?playerKey=dm&surprised=player-1"
    if advantage:
        assert rule(client, "initiative").is_success
    room = server.get_or_create_room("rulings")
    before = list(room.events)
    fixed(monkeypatch, 17, 3)
    assert client.post(url + "&fixed=true", json=["player-1"]).is_success
    assert room.events == before
    entry, = client.post(url, json=["player-1"]).json()["initiatives"]
    assert entry["die"] == (17 if advantage else 3)
    server.rooms.clear()
    events = server.get_or_create_room("rulings").events
    assert len(events) == len(before) + 1
    assert "Surprise imposes Disadvantage" in events[-1].summary
    assert ("canceled by Advantage" in events[-1].summary) == advantage
