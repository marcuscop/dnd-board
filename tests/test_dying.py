from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.rules.dying import DeathSaves, damage_at_zero, death_save


def test_death_save_uses_natural_roll_and_modified_total():
    assert death_save(DeathSaves(), 9, 10, None).progress.successes == 1
    assert death_save(DeathSaves(), 1, 11, None).progress.failures == 2
    assert death_save(DeathSaves(), 20, 8, None).recovered


def test_damage_threshold_accounts_for_remaining_hp_and_temporary_hp():
    assert not damage_at_zero(DeathSaves(), 26, 5, 2, 20, False).dead
    assert damage_at_zero(DeathSaves(), 27, 5, 2, 20, False).dead
    assert damage_at_zero(DeathSaves(), 20, 0, 0, 20, False).dead
    state = damage_at_zero(DeathSaves(stable=True), 1, 0, 0, 20, True).progress
    assert state.failures == 2 and not state.stable
    assert damage_at_zero(state, 1, 0, 0, 20, False).dead


def test_stabilize_and_recover_across_reload(monkeypatch):
    client = TestClient(server.app)
    base = "/api/rooms/test-campaign/sheet/player-1"
    save = base + "/rolls/death-saving-throw?playerKey=player-1"
    assert client.post(base + "/hp?playerKey=dm", json={"current": 0}).is_success
    dice = iter([10, 8, 12, 11])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice))
    for _ in range(4):
        assert client.post(save).is_success
        server.rooms.clear()
    sheet = client.get(base + "?playerKey=player-2").json()["sheet"]
    assert sheet["deathSaves"]["stable"]
    assert sheet["deathSaves"]["successes"] == sheet["deathSaves"]["failures"] == 0
    assert "unconscious" in sheet["conditions"]
    assert client.post(save).status_code == 409
    assert client.post(base + "/hp?playerKey=dm", json={"current": 3}).is_success
    server.rooms.clear()
    sheet = client.get(base + "?playerKey=player-1").json()["sheet"]
    assert not sheet.get("deathSaves") and "unconscious" not in sheet["conditions"]


def test_third_failure_and_natural_twenty(monkeypatch):
    client = TestClient(server.app)
    dice = iter([1, 7, 20])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice))
    for name in ("fatal", "recovery"):
        base = f"/api/rooms/{name}/sheet/player-1"
        save = base + "/rolls/death-saving-throw?playerKey=player-1"
        assert client.post(base + "/hp?playerKey=dm", json={"current": 0}).is_success
        assert client.post(save).is_success
        if name == "fatal":
            assert client.post(save).is_success
        assert client.post(save).status_code == 409
        server.rooms.clear()
        sheet = client.get(base + "?playerKey=player-1").json()["sheet"]
        assert ("dead" in sheet["conditions"]) == (name == "fatal")
        assert sheet["hp"]["current"] == (0 if name == "fatal" else 1)


def test_one_death_save_per_turn(monkeypatch):
    client = TestClient(server.app)
    base = "/api/rooms/test-campaign"
    first = base + "/sheet/player-1"
    assert client.post(first + "/hp?playerKey=dm", json={"current": 0}).is_success
    assert client.post(base + "/encounter?playerKey=dm", json=[
        {"participantId": "player-1", "initiative": 15}, {"participantId": "player-2", "initiative": 8},
    ]).is_success
    save = first + "/rolls/death-saving-throw?playerKey=player-1"
    monkeypatch.setattr("random.randint", lambda a, b: 12)
    assert client.post(save).is_success
    server.rooms.clear()
    assert client.post(save).status_code == 409
    turn_id = server.rooms["test-campaign"].encounter.turnId
    assert client.post(base + "/encounter/advance?playerKey=dm&turnId=" + turn_id).is_success
    assert client.post(save).status_code == 409


def test_dm_stabilization_requires_zero_and_survives_restart():
    client = TestClient(server.app)
    base = "/api/rooms/test-campaign/sheet/player-1"
    dm = base + "/stabilize?playerKey=dm"
    assert client.post(dm).status_code == 409
    assert client.post(base + "/hp?playerKey=dm", json={"current": 0}).is_success
    assert client.post(base + "/stabilize?playerKey=player-1").status_code == 403
    assert client.post(dm).is_success
    server.rooms.clear()
    sheet = client.get(base + "?playerKey=player-2").json()["sheet"]
    assert sheet["deathSaves"]["stable"] and "unconscious" in sheet["conditions"]
    assert client.post(base + "/rolls/death-saving-throw?playerKey=player-1").status_code == 409
