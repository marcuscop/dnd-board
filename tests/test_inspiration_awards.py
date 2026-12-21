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


def test_champion_can_decline_then_accept_on_own_turn_only():
    from dnd_board.character_sheet import CharacterClassLevel, ClassType
    from dnd_board.rules.classes.fighter.base import FighterSubclassType

    client = TestClient(server.app)
    room = server.get_or_create_room("test-campaign")
    for member in room.party.members[:2]:
        member.sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 10 if member.id == "player-1" else 9,
                                                    subclass=FighterSubclassType.CHAMPION)]
    started = client.post(BASE + "/encounter?playerKey=dm", json=[
        dict(participantId="player-1", initiative=14), dict(participantId="player-2", initiative=9)])
    assert started.is_success

    def choices():
        return client.get(BASE + "/sheet?playerKey=dm").json()["inspirationAwards"]

    def advance():
        return client.post(BASE + "/encounter/advance?playerKey=dm&turnId=" + room.encounter.turnId)

    prompt, = choices()
    assert prompt["turnFeature"] == "Heroic Warrior"
    assert prompt["targets"] == []
    assert advance().status_code == 409
    assert answer(client, prompt, "player-2").status_code == 409
    assert answer(client, prompt, "player-1", by="player-2").status_code == 403
    assert answer(client, prompt, None).is_success
    assert not choices()
    assert advance().is_success and not choices()
    assert advance().is_success
    second, = choices()
    assert answer(client, second, "player-1").is_success
    assert answer(client, second, "player-1").status_code == 404
    assert room.resource_uses["player-1"]["heroicInspiration"] == 1
    assert advance().is_success and advance().is_success and not choices()
    server.rooms.clear()
    restored = server.get_or_create_room("test-campaign")
    assert restored.resource_uses["player-1"]["heroicInspiration"] == 1
    assert sum("gained Heroic Inspiration from" in event.summary for event in restored.events) == 1
