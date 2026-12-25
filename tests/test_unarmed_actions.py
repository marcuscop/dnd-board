"""SRD 5.2.1 pp. 182, 190. Resolve through the public endpoints and the save codec."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, ConditionType, EquipmentSlot,
    Grapple, PartyManifest, PartyMemberConfig, PartyMemberSheet,
)
from dnd_board.rules.equipment import EquipmentId, equipment_item


BASE = "/api/rooms/wrestling"
client = TestClient(server.app)


def room():
    return server.get_or_create_room("wrestling")


@pytest.fixture(autouse=True)
def party():
    club = equipment_item(EquipmentId.CLUB)
    club.slot = EquipmentSlot.MAIN_HAND
    room().party = PartyManifest(members=[
        PartyMemberConfig(id=f"player-{i}", name=f"Hero{i}", maxHp=30,
                          abilityScores=AbilityScores(16, 10, 10, 10, 10, 10),
                          sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 5)],
                                                 equipment=[club, equipment_item(EquipmentId.DAGGER)]))
        for i in range(1, 4)
    ])
    server.save_room_to_disk(room())
    server.rooms.clear()


def act(action="grapple", source=1, target=2, key=None, turn=""):
    return client.post(f"{BASE}/sheet/player-{source}/unarmed?playerKey=player-{key or source}{turn}",
                       json={"action": action, "target": f"player-{target}"})


def answer(query="fail=true", key=2):
    return client.post(f"{BASE}/save-choices/{room().pending_save.id}?playerKey=player-{key}&{query}")


def sheet(index=2):
    return server.token_to_sheet(room().tokens[f"player-{index}"], room().id)


def test_save_authority_and_persistent_hold():
    assert act(key=3).status_code == 403
    assert act(target=1).status_code == 400
    assert act().is_success
    choice = room().pending_save.public()
    assert choice["dc"] == 14 and choice["abilities"] == ["strength", "dexterity"]
    assert answer(key=1).status_code == 403
    for query in ("fail=false", "fail=false&ability=wisdom"):
        assert answer(query).status_code == 400
    assert answer().json()["roll"]["dice"] == []
    server.rooms.clear()
    assert sheet().grapples == sheet(1).grapples == [Grapple("player-1", "player-2", 14)]
    assert sheet().speed == 0 and not sheet(3).grapples
    assert act(target=3).status_code == 409
    assert act("release", 2, 1).status_code == 409
    assert act("release").is_success
    server.rooms.clear()
    assert not sheet().grapples and sheet().speed > 0


@pytest.mark.parametrize("move", ["escapeAthletics", "escapeAcrobatics"])
def test_escape_check(monkeypatch, move):
    assert act().is_success and answer().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert act(move, 2, 1).json()["roll"]["testSucceeded"] is False
    assert sheet().speed == 0
    monkeypatch.setattr("random.randint", lambda a, b: 14)
    result = act(move, 2, 1).json()["roll"]
    assert result["testSucceeded"] and result["testDifficultyClass"] == 14
    assert move[6:] in result["label"]
    server.rooms.clear()
    assert not sheet().grapples and sheet().speed > 0


def test_multiple_holds_and_incapacitation():
    for source in (1, 3):
        assert act(source=source).is_success and answer().is_success
    assert act("release").is_success
    assert len(sheet().grapples) == 1 and sheet().speed == 0
    assert client.post(BASE + "/sheet/player-3/conditions/stunned?playerKey=dm&active=true").is_success
    server.rooms.clear()
    assert not sheet().grapples and sheet().speed > 0


def test_shove_outcomes(monkeypatch):
    monkeypatch.setattr("random.randint", lambda a, b: 14)
    assert act("prone").is_success and answer("fail=false&ability=dexterity").is_success
    assert ConditionType.PRONE not in sheet().conditions
    assert act("push").is_success and answer().is_success
    assert any("5 ft away" in e.summary for e in room().events)
    assert ConditionType.PRONE not in sheet().conditions
    room().condition_overrides["player-2"] = [ConditionType.UNCONSCIOUS]
    assert act("prone").json()["roll"]["automaticSaveFailure"]
    assert room().pending_save is None
    server.rooms.clear()
    assert ConditionType.PRONE in sheet().conditions


def test_attack_budget_and_escape_action(monkeypatch):
    start = client.post(BASE + "/encounter?playerKey=dm", json=[
        {"participantId": f"player-{i}", "initiative": 20-i} for i in (1, 2)])
    turn = "&turnId=" + start.json()["encounter"]["turnId"]
    assert act(source=2, target=1, turn=turn).status_code == 409
    assert act(turn=turn).is_success
    spend, = answer().json()["roll"]["resourcesSpent"]
    assert spend["resource"] == "action" and spend["ownerSheetId"] == "player-1"
    monkeypatch.setattr("random.randint", lambda a, b: b)
    assert act("push", turn=turn).is_success and answer("fail=false&ability=strength").is_success
    assert act("push", turn=turn).status_code == 409
    advance = client.post(BASE + "/encounter/advance?playerKey=player-1" + turn)
    turn = "&turnId=" + advance.json()["encounter"]["turnId"]
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert act("escapeAthletics", 2, 1, turn=turn).is_success
    assert act("escapeAcrobatics", 2, 1, turn=turn).status_code == 409
    assert act("release").is_success


def test_equipment_and_manual_grapple():
    dagger = next(i for i in sheet(1).equipment if i.name == "Dagger")
    url = f"{BASE}/sheet/player-1/equipment/{dagger.id}/slot?playerKey=player-1&slot=offHand"
    room().condition_overrides["player-2"] = [ConditionType.GRAPPLED]
    assert act().status_code == 409
    assert act(target=3).is_success and answer(key=3).is_success
    server.rooms.clear()
    assert sheet(3).grapples == [Grapple("player-1", "player-3", 14)]
    assert client.post(url).status_code == 409
    assert act("release", target=3).is_success
    assert client.post(url).is_success
    assert act(target=3).status_code == 409
    assert act("prone", target=3).is_success and answer(key=3).is_success
    assert ConditionType.GRAPPLED in sheet().conditions


def test_save_reroll_precedes_grapple_and_preserves_history(monkeypatch):
    defender = BASE + "/sheet/player-2"
    assert client.post(defender + "/inspiration-award?playerKey=dm").is_success
    assert client.post(defender + "/circumstance?playerKey=dm&test=savingThrow&mode=advantage").is_success
    assert act().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert answer("fail=false&ability=strength").is_success
    assert not sheet().grapples
    prompt = room().pending_inspiration
    monkeypatch.setattr("random.randint", lambda a, b: b)
    assert client.post(f"{BASE}/inspiration/{prompt.id}?playerKey=player-2&dieIndex=0").is_success
    server.rooms.clear()
    assert not sheet().grapples
    assert any("DM grants Advantage" in e.summary and "1 → 20" in e.summary for e in room().events)
