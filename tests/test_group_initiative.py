"""One Initiative roll per DM-confirmed group, separate turns thereafter."""
import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import PartyManifest, PartyMemberConfig, PartyMemberSheet

BASE = "/api/rooms/group-order"
ROLL = BASE + "/encounter/initiative?playerKey=dm"


@pytest.fixture
def table():
    room = server.get_or_create_room("group-order")
    room.party = PartyManifest(members=[
        PartyMemberConfig(id="player-1", name="Hero", maxHp=10, sheet=PartyMemberSheet())
    ])
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    ids = []
    for i in range(4):
        body = {"name": f"Guard {i}", "copyStatsFrom": ids[0] if ids else None}
        ids.append(client.post(BASE + "/npcs?playerKey=dm", json=body).json()["id"])
    return client, ids


def test_two_groups_share_one_roll_each_but_keep_individual_turns(table, monkeypatch):
    client, (a, b, c, d) = table
    draws = iter([18, 7, 5, 10])
    monkeypatch.setattr(random, "randint", lambda low, high: next(draws))
    request = {"participants": [a, "player-1", b, c, d], "groups": {a: 1, c: 1, b: 2, d: 2}}
    response = client.post(ROLL, json=request)
    assert response.is_success, response.text
    results = response.json()["initiatives"]
    assert [r["die"] for r in results] == [18, 7, 5, 18, 5]
    assert next(draws) == 10
    assert results[0]["total"] == results[3]["total"]
    assert results[2]["total"] == results[4]["total"]
    order = [{"participantId": r["participantId"], "initiative": r["total"]}
             for r in sorted(results, key=lambda r: -r["total"])]
    current = client.post(BASE + "/encounter?playerKey=dm", json=order).json()["encounter"]
    assert current["participants"] == order
    server.rooms.clear()
    for entry in order:
        assert current["currentParticipantId"] == entry["participantId"]
        assert current["round"] == 1
        current = client.post(BASE + "/encounter/advance?playerKey=dm&turnId=" + current["turnId"]).json()["encounter"]
    assert current["round"] == 2
    assert current["participants"] == order


def test_validate_whole_group_before_any_dice_or_queued_rulings(table, monkeypatch):
    client, (a, b, c, d) = table
    request = {"participants": ["player-1", a, b], "groups": {a: 1, b: 1}}
    monkeypatch.setattr(random, "randint", lambda *args: pytest.fail("unexpected roll"))
    assert client.post(ROLL.replace("dm", "player-1"), json=request).status_code == 403
    for invalid in ({a: 1, c: 1}, {a: 0}, {"player-1": 1, a: 1}):
        assert client.post(ROLL, json=dict(request, groups=invalid)).status_code == 400
    for suffix in ("", "&fixed=true"):
        assert client.post(ROLL + suffix + "&surprised=" + b, json=request).status_code == 400
    assert client.post(BASE + f"/sheet/{a}/circumstance?playerKey=dm&test=initiative&mode=advantage").is_success
    assert client.post(ROLL, json=request).status_code == 400
    assert a in server.get_or_create_room("group-order").circumstances


def test_matching_rulings_spent_once_per_member_only_on_actual_group_roll(table, monkeypatch):
    client, (a, b, *_) = table
    for key in (a, b):
        assert client.post(BASE + f"/sheet/{key}/circumstance?playerKey=dm&test=initiative&mode=advantage").is_success
    request = {"participants": [a, b], "groups": {a: 1, b: 1}}
    url = ROLL + f"&surprised={a}&surprised={b}"
    draws = iter([14])
    monkeypatch.setattr(random, "randint", lambda *args: next(draws))
    scores = client.post(url + "&fixed=true", json=request).json()["initiatives"]
    assert scores[0]["total"] == scores[1]["total"]
    room = server.get_or_create_room("group-order")
    assert set(room.circumstances) == {a, b}
    entries = client.post(url, json=request).json()["initiatives"]
    assert [entry["die"] for entry in entries] == [14, 14]
    assert not room.circumstances


def test_copy_base_stats_survives_deletion_without_copying_runtime_state(table):
    import asyncio
    client, _ = table
    create = BASE + "/npcs?playerKey=dm"
    source = client.post(create, json={"name": "Captain", "challengeRating": "5"}).json()["id"]
    assert client.post(BASE + f"/sheet/{source}/hp?playerKey=dm", json={"current": 1}).is_success
    assert client.post(BASE + f"/sheet/{source}/conditions/poisoned?playerKey=dm&active=true").is_success
    def sheet(key):
        return client.get(BASE + f"/sheet/{key}?playerKey=dm").json()["sheet"]
    initial = sheet(source)
    assert initial["hp"]["current"] == 1 and "poisoned" in initial["conditions"]
    second = client.post(create, json={"name": "Second", "copyStatsFrom": source}).json()["id"]
    third = client.post(create, json={"name": "Third", "copyStatsFrom": second}).json()["id"]
    room = server.rooms["group-order"]
    asyncio.run(server.delete_token(room, server.Player("dm", "DM", "dm", None, room.id), source))
    server.rooms.clear()
    for key in (second, third):
        copy = sheet(key)
        assert copy["abilityScores"] == initial["abilityScores"]
        assert copy["hp"]["current"] == initial["hp"]["max"]
        assert copy["challengeRating"] == "5"
        assert not copy["conditions"]
    assert "npcStatSeed" not in client.get(BASE + "/state").text


def test_deny_invalid_or_unauthorized_stat_copies_without_creating_tokens(table):
    client, (a, *_) = table
    room = server.rooms["group-order"]
    before = list(room.tokens), room.next_token_number, list(room.events)
    url = BASE + "/npcs?playerKey="
    body = {"name": "Guard", "copyStatsFrom": a}
    assert client.post(url + "player-1", json=body).status_code == 403
    assert client.post(url + "dm", json=dict(body, challengeRating="5")).status_code == 400
    for key in ("absent", "player-1"):
        assert client.post(url + "dm", json=dict(body, copyStatsFrom=key)).status_code == 400
    assert (list(room.tokens), room.next_token_number, list(room.events)) == before


def test_matching_dexterity_alone_does_not_identify_a_group(table, monkeypatch):
    from dnd_board.application.encounter_service import EncounterServiceError, roll_initiatives

    _, (a, b, *_) = table
    room = server.rooms["group-order"]
    sheets = [server.token_to_sheet(room.tokens[key], room.id) for key in (a, b)]
    sheets[1].abilityScores.wisdom += 1
    monkeypatch.setattr(random, "randint", lambda *args: pytest.fail("invalid group rolled"))
    with pytest.raises(EncounterServiceError, match="different stats"):
        roll_initiatives([a, b], sheets, groups={a: 1, b: 1})
