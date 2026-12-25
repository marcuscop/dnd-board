"""Stat block Initiative. SRD 5.2.1 pp. 13, 184, 254 and 318."""
import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import PartyManifest, PartyMemberConfig, PartyMemberSheet

BASE = "/api/rooms/printed"
NPC = BASE + "/npcs?playerKey=dm"
EDIT = BASE + "/npcs/initiative?playerKey="
ROLL = BASE + "/encounter/initiative?playerKey=dm"


@pytest.fixture
def table():
    room = server.get_or_create_room("printed")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Hero", maxHp=10, sheet=PartyMemberSheet(),
    )])
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    npc = client.post(NPC, json={"name": "Dragon", "challengeRating": "17"}).json()["id"]
    return client, npc


def read(client, key):
    return client.get(BASE + f"/sheet/{key}?playerKey=dm").json()["sheet"]


def edit(client, key, pair):
    return client.post(EDIT + "dm", json={"npc": key, "initiative": pair})


@pytest.mark.parametrize("modifier,score", [(4, 14), (12, 22), (0, 10), (-2, 8), (3, 16)])
def test_stat_block_uses_exact_modifier_and_score_after_reload(table, monkeypatch, modifier, score):
    client, key = table
    before = read(client, key)
    pair = dict(modifier=modifier, score=score)
    assert edit(client, key, pair).is_success
    server.rooms.clear()
    sheet = read(client, key)
    assert sheet["initiativeBonus"] == modifier and sheet["printedInitiative"] == pair
    assert sheet["abilityScores"] == before["abilityScores"]
    assert sheet["proficiencyBonus"] == before["proficiencyBonus"]
    assert "printedInitiative" not in client.get(BASE + "/state").text
    draws = iter([11])
    monkeypatch.setattr(random, "randint", lambda *args: next(draws))
    assert client.post(ROLL + "&fixed=true", json=[key]).json()["initiatives"][0]["total"] == score
    assert client.post(ROLL, json=[key]).json()["initiatives"] == [
        dict(participantId=key, die=11, modifier=modifier, total=modifier + 11)
    ]
    assert edit(client, key, None).is_success
    server.rooms.clear()
    reset = read(client, key)
    assert reset["initiativeBonus"] == before["initiativeBonus"]
    assert reset.get("printedInitiative") is None


def test_stat_block_copy_group_adjustments_and_order_are_independent(table, monkeypatch):
    client, key = table
    assert edit(client, key, dict(modifier=12, score=22)).is_success
    copy = client.post(NPC, json={"name": "Twin", "copyStatsFrom": key}).json()["id"]
    server.rooms.clear()
    request = {"participants": [key, copy], "groups": {key: 1, copy: 1}}
    url = ROLL + f"&surprised={key}&surprised={copy}"
    draws = iter([15, 6])
    monkeypatch.setattr(random, "randint", lambda *args: next(draws))
    fixed = client.post(url + "&fixed=true", json=request).json()["initiatives"]
    assert [r["total"] for r in fixed] == [17, 17]
    rolled = client.post(url, json=request).json()["initiatives"]
    assert [r["total"] for r in rolled] == [18, 18]
    order = [dict(participantId=p, initiative=18) for p in (key, copy)]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    room = server.rooms["printed"]
    before = room.encounter
    assert edit(client, key, dict(modifier=12, score=19)).is_success
    assert room.encounter == before
    for suffix in ("", "&fixed=true"):
        assert client.post(url + suffix, json=request).status_code == 400
    assert read(client, copy)["printedInitiative"]["score"] == 22


def test_stat_block_rejects_unauthorized_and_malformed_edits(table, monkeypatch):
    client, key = table
    room = server.rooms["printed"]
    before = list(room.events)
    pair = dict(modifier=4, score=14)
    assert client.post(EDIT + "player-1", json={"npc": key, "initiative": pair}).status_code == 403
    for actor in ("player-1", "unknown"):
        assert edit(client, actor, pair).status_code == 404
    for bad in ({"score": 14}, {"modifier": 4}, dict(pair, modifier=False), dict(pair, score=1.5)):
        assert edit(client, key, bad).status_code == 422
    assert client.post(EDIT + "dm", json={"npc": key}).status_code == 422
    def reject_save(*args):
        raise OSError("disk full")
    monkeypatch.setattr(server, "save_room_to_disk", reject_save)
    assert edit(client, key, pair).status_code == 503
    assert room.tokens[key].printedInitiative is None
    assert room.events == before


def test_printed_values_apply_live_dexterity_and_advantage_once(table, monkeypatch):
    from dnd_board.character_sheet import AbilityType, ConditionType
    from dnd_board.rules.shared.effects import (
        AbilityScoreAdjustment, ActiveOngoingEffect, EffectDuration, EffectDurationType,
        EffectNodeId, OngoingEffect, OngoingEffectId,
    )

    client, key = table
    assert edit(client, key, dict(modifier=4, score=14)).is_success
    room = server.rooms["printed"]
    room.ongoing_effects[key] = [ActiveOngoingEffect(
        id=OngoingEffectId(1, EffectNodeId(())), sourceSheetId=key, targetSheetId=key,
        sourceLabel="Agility", effect=OngoingEffect(
            EffectDuration(EffectDurationType.MANUAL),
            abilityScoreAdjustments=(AbilityScoreAdjustment(AbilityType.DEXTERITY, 4, maximum=20),),
        ),
    )]
    room.condition_overrides[key] = [ConditionType.INVISIBLE]
    draws = iter([7, 16])
    monkeypatch.setattr(random, "randint", lambda *args: next(draws))
    assert read(client, key)["initiativeBonus"] == 6
    fixed = ROLL + "&fixed=true"
    assert client.post(fixed, json=[key]).json()["initiatives"][0]["total"] == 21
    assert client.post(fixed + "&surprised=" + key, json=[key]).json()["initiatives"][0]["total"] == 16
    assert client.post(ROLL, json=[key]).json()["initiatives"][0]["total"] == 22
    room.ongoing_effects.clear()
    room.condition_overrides.clear()
    assert read(client, key)["initiativeBonus"] == 4
    assert client.post(fixed, json=[key]).json()["initiatives"][0]["total"] == 14


def test_hidden_stat_block_edits_stay_private_after_reveal(table):
    client, key = table
    assert edit(client, key, dict(modifier=12, score=22)).is_success
    assert client.post(BASE + "/interactions/trade?playerKey=dm", json={"npc": key, "opened": False}).is_success
    server.rooms.clear()
    def events(player):
        return [e for e in client.get(BASE + "/events?playerKey=" + player).json()
                if e["subjectId"] == key and e["kind"] == "initiative"]
    assert "+12 (22)" in events("dm")[0]["summary"]
    assert events("player-1") == []
