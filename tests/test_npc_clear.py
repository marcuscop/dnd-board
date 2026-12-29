"""Clearing an NPC card changes its presentation for every viewer, preserving both logs."""
import json

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from test_server import FakeSocket

BASE = "/api/rooms/clear-npc"
client = TestClient(server.app)


@pytest.mark.parametrize("public", [True, False])
def test_clear_npc_card(public, monkeypatch):
    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Scout"}).json()["id"]
    if public:
        assert client.post(BASE + "/interactions/trade?playerKey=dm", json={"npc": npc, "opened": False}).is_success
    room = server.rooms["clear-npc"]
    path = BASE + f"/sheet/{npc}/rolls/"
    monkeypatch.setattr("random.randint", lambda *_: 1)
    attack = client.post(path + "attack", params={"playerKey":"dm", "targets":json.dumps(["player-1"])})
    assert attack.is_success, attack.text
    resolved = next(e for e in room.roll_history if e.roll.tokenId == npc and e.resolution)
    assert client.post(path + "ability-check?playerKey=dm&ability=strength").is_success
    assert client.post(BASE + "/sheet/player-1/rolls/ability-check?playerKey=dm&ability=wisdom").is_success
    events = list(room.events)
    ids = [e.id for e in room.roll_history]
    socket = FakeSocket()
    room.players["viewer"] = server.Player("viewer", "Player", "player-1", socket, room.id)
    assert client.post(path + "clear?playerKey=player-1").status_code == (403 if public else 404)
    assert not socket.messages and not resolved.cardCleared
    assert any(r.tokenId == npc for r in room.pending_rolls.values())
    assert client.post(path + "clear?playerKey=dm").is_success
    assert resolved.cardCleared and events == room.events and ids == [e.id for e in room.roll_history]
    update, = socket.messages
    assert update["type"] == "sheet_state"
    assert {r["tokenId"] for r in update["pendingRolls"]} == {"player-1"}
    assert [e["id"] for e in update["rollHistory"] if e.get("cardCleared")] == ([resolved.id] if public else [])
    assert public or npc not in json.dumps(update)
    assert client.get(BASE + "/sheet?playerKey=player-1").json()["rollHistory"] == update["rollHistory"]
    assert client.post(path + "attack", params={"playerKey":"dm", "targets":json.dumps(["player-1"])}).is_success
    assert any(e.roll.tokenId == npc and e.resolution and not e.cardCleared for e in room.roll_history)
