"""Save preferences follow the campaign character across projections and restarts."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import AbilityType, build_saving_throw_roll_payload, serialize_dataclass


BASE = "/api/rooms/test-campaign/sheet"


def test_only_owner_or_dm_can_change_character_save_preference():
    client = TestClient(server.app)

    def preference(who):
        return client.get(f"{BASE}/{who}?playerKey=dm").json()["sheet"]["askBeforeSave"]

    url = BASE + "/player-1/save-preference"
    assert preference("player-1") is False  # legacy party template with no preference
    assert client.post(url + "?playerKey=player-2&enabled=true").status_code == 403
    assert preference("player-1") is False
    assert client.post(url + "?playerKey=player-1&enabled=true").is_success
    assert preference("player-1") is True
    assert preference("player-2") is False
    server.rooms.clear()
    assert preference("player-1") is True
    assert client.post(url + "?playerKey=dm&enabled=false").is_success
    server.rooms.clear()
    assert preference("player-1") is False


def test_voluntary_failure_is_explicit_even_without_dc():
    room = server.get_or_create_room("test-campaign")
    sheet = next(s for s in server.all_room_sheets(room) if s.id == "player-1")
    ordinary = build_saving_throw_roll_payload(sheet, sheet.owner, AbilityType.WISDOM)
    assert ordinary.testSucceeded is None
    failed = replace(ordinary, voluntarySaveFailure=True, automaticSaveFailure=None, dice=[], total=0)
    projected = serialize_dataclass(failed)
    assert projected["voluntarySaveFailure"] is True
    assert projected["testSucceeded"] is False


def test_death_save_still_rolls_and_standalone_failure_spends_nothing(monkeypatch):
    import random
    client = TestClient(server.app)
    assert client.post(BASE + "/player-1/save-preference?playerKey=dm&enabled=true").is_success
    room = server.get_or_create_room("test-campaign")
    draws = iter([13])
    monkeypatch.setattr(random, "randint", lambda a, b: next(draws))
    offered = client.post(BASE + "/player-1/rolls/saving-throw?ability=wisdom&playerKey=player-1").json()
    choice = offered["saveChoice"]
    url = f"/api/rooms/test-campaign/save-choices/{choice['id']}?playerKey=dm&fail=true"
    roll = client.post(url).json()["roll"]
    assert roll["testSucceeded"] is False and not roll["dice"]
    assert "Voluntary failure" in room.events[-1].summary
    room.hit_points["player-1"] = 0
    death = client.post(BASE + "/player-1/rolls/death-saving-throw?playerKey=player-1").json()
    assert death["roll"]["dice"] == [13]


@pytest.mark.parametrize("fail", [True, False])
def test_private_effect_keeps_source_hidden_after_player_decision(fail):
    from dnd_board.character_sheet import (
        DamageType, DiceType, RollPayload, RollResolutionMode, RollSource, SheetSectionType,
        SpellSaveOutcome, TokenKind,
    )
    client = TestClient(server.app)
    assert client.post(BASE + "/player-1/save-preference?playerKey=dm&enabled=true").is_success
    room = server.get_or_create_room("test-campaign")
    room.tokens["hidden"] = replace(room.tokens["player-2"], id="hidden", owner="dm", kind=TokenKind.ASSET)
    roll = RollPayload(
        id="hazard", sheetId="hidden", tokenId="hidden", roller="dm",
        source=RollSource(SheetSectionType.SPELLS, "hidden", "damage"), sourceLabel="Secret trap",
        resolution=RollResolutionMode.APPLY_DAMAGE, label="Secret roll", iconUrl=None,
        dice=[2], diceType=DiceType.D6, die="d6", modifier=0, modifierBreakdown=[], total=2,
        createdAt=1, damageType=DamageType.FIRE, damageSavingThrow=AbilityType.DEXTERITY,
        damageSaveDc=12, damageSaveOutcome=SpellSaveOutcome.HALF_DAMAGE,
    )
    room.pending_rolls[server.roll_queue_key(roll)] = roll
    root = "/api/rooms/test-campaign"
    result = client.post(root + "/rolls/hazard/resolve?playerKey=dm&targetSheetId=player-1")
    decision = result.json()["saveChoice"]["id"]
    assert "Secret" not in client.get(BASE + "?playerKey=player-1").text
    answered = client.post(f"{root}/save-choices/{decision}?playerKey=player-1&fail={fail}")
    assert answered.is_success and "Secret" not in answered.text
    assert "resolution" not in answered.json()
    assert "Secret trap" in client.get(BASE + "?playerKey=dm").text
