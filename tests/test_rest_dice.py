"""The next die is chosen only after the current die is settled."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ToolType, hit_die_resources
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_inspiration_rest import BASE, INSPIRATION, REST, party

A, B = "player-1", "player-2"
D10, D8 = "hitDieD10", "hitDieD8"


def start(client, room, url=REST, **changes):
    data = dict(revision=room.rest_progress.revision, participants=[A, B], sequential=True)
    return client.post(url, json=data | changes)


def choice(client, player=A):
    return client.get(f"{BASE}/sheet?playerKey={player}").json()["restTiming"]["choice"]


def respond(client, prompt, resource=None, player=A):
    return client.post(f"{BASE}/sheet/rest/dice/{prompt['id']}?playerKey={player}", json={"resource": resource})


def test_spend_after_each_result(party, monkeypatch):
    client, room = party
    room.temporary_hit_points[A] = 9
    room.hit_points[A] = 27
    server.save_room_to_disk(room)
    path = server.save_path(room.id)
    before = path.read_bytes()
    first = start(client, room).json()["restTiming"]["choice"]
    assert first == choice(client) and not choice(client, B)
    assert respond(client, first, D8, B).status_code == 403
    for invalid in ("other", "secondWind", "hitDieD6"):
        assert respond(client, first, invalid).status_code == 400
    assert respond(client, first, D10).is_success
    assert not choice(client) and respond(client, first).status_code == 409
    url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey="
    assert client.post(url + B).status_code == 403
    assert client.post(url + A).is_success
    second = choice(client)
    assert second["hp"] == 28 and second["history"] == [dict(size=10, value=1, restored=1)]
    assert respond(client, first, D10).status_code == 404
    assert respond(client, second, D8, "dm").is_success
    url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey={A}&dieIndex=0"
    assert client.post(url).is_success
    third = choice(client)
    assert third["hp"] == 29 and third["history"][-1] == dict(size=8, value=2, restored=1)
    assert respond(client, third, D10).is_success
    fourth = choice(client)
    assert fourth["hp"] == 30 and fourth["history"][-1]["restored"] == 1
    assert respond(client, fourth, D10).status_code == 400
    assert respond(client, fourth, D8).is_success
    last = choice(client)
    assert last["history"][-1]["restored"] == 0 and all(p["left"] == 0 for p in last["pools"])
    assert respond(client, last).json() == {"roomId": room.id}
    assert not choice(client) and room.hit_points[A] == 27 and path.read_bytes() == before
    other = choice(client, B)
    assert other["sheetId"] == B and not other["history"]
    checkpoint(monkeypatch, room, lambda: respond(client, other, player=B))
    assert room.short_rests_taken == 1 and room.hit_points == {A: 30, B: 5}
    assert room.temporary_hit_points[A] == 9
    assert all(room.resource_uses[A][key] == 0 for key in (D8, D10, INSPIRATION))
    assert room.resource_uses[B]["secondWind"] == 1
    assert sum("7 → 2" in entry.roll.label for entry in room.roll_history) == 1
    assert respond(client, other, player=B).status_code == 404


def test_grants_then_interrupted_long_rest(party):
    client, room = party
    musician = room.party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    room.resource_uses[B][INSPIRATION] = 0
    result = start(client, room, REST.replace("short", "long"), participants=[A],
                   minutes=60, cause="spell", resume=True).json()
    assert not result["restTiming"]["choice"]
    grant, = result["pendingRestPrompts"]
    path = f"{BASE}/sheet/rest/prompts/{grant['id']}/respond?playerKey={A}"
    assert client.post(path, json={"targetSheetIds": [B]}).is_success
    assert room.resource_uses[B][INSPIRATION] == 0
    assert respond(client, choice(client), player="dm").is_success
    assert room.resource_uses[B][INSPIRATION] == 1
    assert room.rest_progress.remaining == 480 and room.short_rests_taken == 1
    assert room.pending_rest is None


def test_invalid_modes_and_restart(party):
    client, room = party
    assert start(client, room, hitDice=[dict(sheetId=A, resourceId=D10, count=1)]).status_code == 400
    assert start(client, room, cause="damage", minutes=45).status_code == 400
    assert start(client, room, REST.replace("short", "long")).status_code == 400
    room.resource_uses[A].update({D8: 0, D10: 0})
    server.save_room_to_disk(room)
    assert start(client, room).is_success
    assert not choice(client) and respond(client, choice(client, B), D8, B).is_success
    assert client.post(f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey={B}&dieIndex=0").is_success
    assert choice(client, B)["hp"] == 11
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    assert restored.pending_rest is None and restored.short_rests_taken == 0
    assert restored.resource_uses[B][INSPIRATION] == 1 and restored.hit_points[B] == 5


@pytest.mark.parametrize("authored", [False, True])
def test_shared_pools(party, authored):
    client, room = party
    room.party.members[0].sheet.classes.append(CharacterClassLevel(ClassType.PALADIN, 3))
    if authored:
        config = room.party.members[0].sheet
        config.resources = [
            replace(hit_die_resources([level])[0], id=label, currentUses=level.level - 1)
            for level, label in zip(config.classes[::2], ["fighterDice", "paladinDice"], strict=True)
        ]
    left = 3 if authored else 5
    room.party.members[1].name = A
    room.tokens[A].name = room.tokens[B].name = A
    room.resource_uses[A][INSPIRATION] = 0
    server.save_room_to_disk(room)
    server.rooms.clear()
    room = server.get_or_create_room(room.id)
    assert start(client, room, participants=[A]).is_success
    prompt = choice(client)
    assert prompt["name"] == f"{A} ({A})"
    assert sorted((p["size"], p["left"]) for p in prompt["pools"]) == [(8, 2), (10, left)]
    assert respond(client, prompt, D10).is_success
    assert respond(client, choice(client)).is_success
    assert room.resource_uses[A][D10] == left - 1
    assert client.post(REST.replace("short", "long")).is_success
    assert room.resource_uses[A][D10] == 5
