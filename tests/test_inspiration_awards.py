from fastapi.testclient import TestClient

from dnd_board import server


BASE = "/api/rooms/test-campaign"


def award(client, who="player-1", by="dm"):
    return client.post(f"{BASE}/sheet/{who}/inspiration-award?playerKey={by}")


def answer(client, prompt, target, by="player-1"):
    return client.post(f"{BASE}/inspiration-awards/{prompt['id']}?playerKey={by}",
                       json={"targetSheetId": target})


def test_excess_goes_only_to_eligible_party_member_once():
    client = TestClient(server.app)
    assert award(client, by="player-1").status_code == 403
    assert award(client, "no-such-pc").status_code == 404
    assert award(client).json()["inspirationAwards"] == []
    prompt, = award(client).json()["inspirationAwards"]
    assert prompt["sheetId"] == "player-1"
    assert "player-2" in {target["sheetId"] for target in prompt["targets"]}
    for key in ("player-1", "player-2", "dm"):
        state = client.get(f"{BASE}/sheet?playerKey={key}").json()
        assert state["inspirationAwards"] == ([] if key == "player-2" else [prompt])
    assert award(client).status_code == 409
    assert answer(client, prompt, "player-2", by="player-2").status_code == 403
    for target in ("player-1", "no-such-pc", "asset-1"):
        assert answer(client, prompt, target).status_code == 409
    assert answer(client, prompt, "player-2").json()["inspirationAwards"] == []
    assert answer(client, prompt, "player-2", by="dm").status_code == 404
    server.rooms.clear()
    room = server.get_or_create_room("test-campaign")
    assert [room.resource_uses[who]["heroicInspiration"] for who in ("player-1", "player-2")] == [1, 1]
    assert "passed excess" in room.events[-1].summary


def test_decline_and_no_eligible_recipient_keep_original_use():
    client = TestClient(server.app)
    award(client)
    prompt, = award(client).json()["inspirationAwards"]
    assert answer(client, prompt, None, by="dm").json()["inspirationAwards"] == []
    for target in prompt["targets"]:
        assert award(client, target["sheetId"]).json()["inspirationAwards"] == []
    assert award(client).json()["inspirationAwards"] == []
    server.rooms.clear()
    room = server.get_or_create_room("test-campaign")
    assert room.resource_uses["player-1"]["heroicInspiration"] == 1
    assert "No eligible" in room.events[-1].summary
