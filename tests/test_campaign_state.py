import asyncio
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.application.persistence import load_room
from dnd_board.application.room_state import ConditionRemovalSave
from dnd_board.character_sheet import AbilityType, ConditionDuration, ConditionType, DamageType, EquipmentSlot, TokenKind


def test_legacy_campaign_correction_restart_and_visibility():
    client = TestClient(server.app)
    path = server.save_path("test-campaign")
    path.parent.mkdir(parents=True)
    legacy = b'{"tokens":[],"resources":{"player-1":{"secondWind":0}}}'
    path.write_bytes(legacy)
    authored = server.CAMPAIGN_DIR / "test-campaign/party/party.json"
    template = authored.read_bytes()
    base = "/api/rooms/test-campaign"
    hp = base + "/sheet/player-1/hp"
    assert client.post(hp + "?playerKey=player-1", json={"current": 1}).status_code == 403
    assert client.post(hp + "?playerKey=dm", json={"current": -1}).status_code == 400
    assert path.read_bytes() == legacy
    assert client.post(hp + "?playerKey=dm", json={"current": 1}).status_code == 200
    assert path.with_suffix(".legacy.json").read_bytes() == legacy
    room = server.rooms["test-campaign"]
    room.tokens["hidden"] = replace(room.tokens["player-1"], id="hidden", kind=TokenKind.ASSET,
                                    name="Hidden enemy", owner="dm")
    assert client.post(base + "/sheet/hidden/hp?playerKey=dm", json={"current": 0}).status_code == 200
    server.rooms.clear()
    for player in ("player-1", "player-2"):
        history = client.get(base + "/events?playerKey=" + player).json()
        assert [event["kind"] for event in history] == ["hpCorrection"]
        assert history[0]["actor"] == "dm"
        assert client.get(base + "/sheet/player-1?playerKey=" + player).json()["sheet"]["hp"]["current"] == 1
    assert client.get(base + "/events?playerKey=dm").json()[-1]["dmOnly"]
    assert authored.read_bytes() == template
    assert path.with_suffix(".legacy.json").read_bytes() == legacy


def test_campaign_runtime_round_trip_and_manual_reload():
    room = server.get_or_create_room("runtime-test")
    room.tokens["player-1"].lockedBy = "dm"
    room.temporary_hit_points["player-1"] = 7
    room.resource_uses["player-1"] = {"secondWind": 0}
    room.equipment_slots["player-1"] = {"item": EquipmentSlot.CARRIED}
    room.condition_overrides["player-1"] = [ConditionType.BLINDED]
    room.condition_durations["player-1"] = {ConditionType.BLINDED: ConditionDuration.UNTIL_SHORT_REST}
    room.condition_removals["player-1"] = {ConditionType.BLINDED: ConditionRemovalSave(AbilityType.WISDOM, 13)}
    room.damage_immunities["player-1"] = [DamageType.FIRE]
    room.next_token_number = 57
    server.save_room_to_disk(room)
    room.temporary_hit_points.clear()
    assert asyncio.run(server.load_room_from_disk(room, server.Player("dm", "DM", "dm", None)))
    assert room.temporary_hit_points["player-1"] == 7
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    assert restored.tokens["player-1"].lockedBy is None
    assert restored.next_token_number == 57
    assert restored.resource_uses["player-1"] == {"secondWind": 0}
    assert restored.condition_durations == room.condition_durations
    assert restored.condition_removals["player-1"][ConditionType.BLINDED].saveDc == 13
    assert restored.equipment_slots["player-1"]["item"] == EquipmentSlot.CARRIED
    assert restored.damage_immunities == {"player-1": [DamageType.FIRE]}


def test_live_turn_and_roll_history_survive_restart(monkeypatch):
    client = TestClient(server.app)
    base = "/api/rooms/test-campaign"
    participants = [{"participantId": "player-1", "initiative": 15}, {"participantId": "player-2", "initiative": 8}]
    response = client.post(base + "/encounter?playerKey=dm", json=participants)
    assert response.status_code == 200, response.text
    monkeypatch.setattr("random.randint", lambda low, high: high)
    assert client.post(base + "/dice?playerKey=player-1&dice=d8&count=3").status_code == 200
    room = server.rooms["test-campaign"]
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    assert restored.encounter == room.encounter
    assert restored.events[-1].summary.endswith("24")
    assert restored.events == room.events


def test_rejected_save_and_atomic_failure_preserve_last_checkpoint(monkeypatch):
    room = server.get_or_create_room("atomic")
    path = server.save_path(room.id)
    server.save_room_to_disk(room)
    previous = path.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr("os.fsync", lambda fd: (_ for _ in ()).throw(OSError("disk full")))
        with pytest.raises(OSError):
            server.save_room_to_disk(room)
    assert path.read_bytes() == previous
    assert list(path.parent.iterdir()) == [path]
    path.write_text(json.dumps({"schemaVersion": 999, "tokens": []}))
    with pytest.raises(ValueError):
        load_room(path)
    with pytest.raises(ValueError):
        server.save_room_to_disk(room)


def test_pending_decision_protects_previous_checkpoint():
    client = TestClient(server.app)
    room = server.get_or_create_room("checkpoint")
    server.save_room_to_disk(room)
    room.hit_points["player-1"] = 1
    room.pending_rest = server.PendingRest("rest", server.RestType.SHORT_REST, "dm", {}, {}, {})
    server.save_room_to_disk(room)
    assert client.post("/api/rooms/checkpoint/save?playerKey=dm").status_code == 409
    server.rooms.clear()
    restored = server.get_or_create_room("checkpoint")
    assert restored.hit_points == {}
    assert restored.pending_rest is None


def test_hp_correction_rolls_back_if_storage_fails(monkeypatch):
    def unavailable(*args):
        raise OSError("storage unavailable")

    client = TestClient(server.app)
    room = server.get_or_create_room("unavailable")
    monkeypatch.setattr(server, "write_room_save", unavailable)
    response = client.post("/api/rooms/unavailable/sheet/player-1/hp?playerKey=dm", json={"current": 0})
    assert response.status_code == 503
    assert not room.events and not room.hit_points


def test_restart_preserves_combat_overlays_and_condition_sources():
    from dnd_board.application.room_state import (
        ActiveConcentration, ActiveConditionSource, ActiveMaxHitPointIncrease, ActiveMaxHitPointReduction,
    )
    from dnd_board.character_sheet import RestType, RollSource, SheetSectionType, SpellId
    from dnd_board.rules.dying import DeathSaves

    room = server.get_or_create_room("test-campaign")
    caster, target = "player-1", "player-2"
    source = RollSource(SheetSectionType.SPELLS, "aid", "effect")
    room.max_hit_point_increases[caster] = [ActiveMaxHitPointIncrease(5, source, "Aid")]
    reduction = replace(source, sourceId="harm")
    room.max_hit_point_reductions[target] = [ActiveMaxHitPointReduction(2, reduction, "Harm", RestType.LONG_REST)]
    condition = ActiveConditionSource(target, ConditionType.PARALYZED, SpellId.HOLD_PERSON, caster, True)
    room.active_concentrations[caster] = ActiveConcentration(caster, SpellId.HOLD_PERSON, "Hold Person", [condition])
    room.exhaustion_levels[target] = 3
    room.damage_vulnerabilities[target] = [DamageType.COLD]
    room.hit_points[target] = 0
    room.death_saves[target] = DeathSaves(1, 2, lastTurn="turn-3")
    server.save_room_to_disk(room)
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    for name in ("max_hit_point_increases", "max_hit_point_reductions", "active_concentrations",
                 "exhaustion_levels", "damage_vulnerabilities", "death_saves"):
        assert getattr(restored, name) == getattr(room, name), name


@pytest.mark.parametrize("values, expected", [({"secondwind": 0}, 0), ({"secondWind": 1, "secondwind": 0}, 1)])
def test_recover_previous_migration_without_overwriting_newer_uses(values, expected):
    room = server.get_or_create_room("test-campaign")
    room.resource_uses["player-1"] = {**values, "customTracker": 4}
    server.save_room_to_disk(room)
    server.rooms.clear()
    room = server.get_or_create_room("test-campaign")
    assert room.resource_uses["player-1"] == {"secondWind": expected, "customTracker": 4}
    sheet = TestClient(server.app).get("/api/rooms/test-campaign/sheet/player-1?playerKey=player-1").json()["sheet"]
    assert next(r for r in sheet["resources"] if r["id"] == "secondWind")["currentUses"] == expected
