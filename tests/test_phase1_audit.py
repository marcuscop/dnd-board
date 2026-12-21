"""Campaign guarantees from decision 002, using the isolated saves in conftest."""
import asyncio
import subprocess
import sys
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.application.history import log_outcome
from dnd_board.application.room_state import RestGrantPrompt
from dnd_board.character_sheet import (
    ResolutionInterceptorPrompt, ResolutionInterceptorTrigger, ResolutionInterceptorType, TokenKind,
)
from dnd_board.rules.encounter import EncounterParticipant, EncounterState, EncounterStatus

BASE = "/api/rooms/test-campaign"


def test_legacy_fallback_and_fresh_process_restart():
    legacy = server.LEGACY_SAVE_DIR / "test-campaign.json"
    legacy.parent.mkdir()
    original = b'{"tokens":[],"resources":{"player-1":{"secondWind":0}}}'
    legacy.write_bytes(original)
    client = TestClient(server.app)
    hp = BASE + "/sheet/player-1/hp?playerKey=dm"
    assert client.post(hp, json={"current": 1}).status_code == 200
    room = server.rooms["test-campaign"]
    assert room.resource_uses["player-1"]["secondWind"] == 0
    room.tokens["secret"] = replace(room.tokens["player-1"], id="secret", owner="dm",
                                    name="Secret", kind=TokenKind.ASSET)
    assert client.post(BASE + "/sheet/secret/hp?playerKey=dm", json={"current": 0}).is_success
    assert client.post(BASE + "/dice?playerKey=player-1&dice=d6").is_success
    assert room.roll_history
    assert legacy.read_bytes() == original
    assert server.save_path(room.id).exists()
    # Import the app from scratch with no room or template caches.
    subprocess.run([sys.executable, "-c", """
from pathlib import Path
import sys
from fastapi.testclient import TestClient
from dnd_board import server

server.CAMPAIGN_DIR = Path(sys.argv[1])
server.LEGACY_SAVE_DIR = server.SAVE_DIR = server.CAMPAIGN_DIR / "legacy"
client = TestClient(server.app)
base = "/api/rooms/test-campaign"
events = client.get(base + "/events?playerKey=dm").json()
assert [e["id"] for e in events] == sys.argv[2:]
assert [e["dmOnly"] for e in events] == [False, True, False]
for key in ("player-1", "player-2"):
    assert client.get(base + "/events?playerKey=" + key).json() == [events[0], events[2]]
    sheet = client.get(base + "/sheet/player-1?playerKey=" + key).json()["sheet"]
    assert sheet["hp"]["current"] == 1
    assert next(r for r in sheet["resources"] if r["id"] == "secondWind")["currentUses"] == 0
room = server.rooms["test-campaign"]
assert room.resource_uses["player-1"]["secondWind"] == 0
assert not room.roll_history and not room.pending_rolls
""", str(server.CAMPAIGN_DIR), *(e.id for e in room.events)], check=True, timeout=30)


@pytest.mark.parametrize("disconnect", [False, True])
def test_board_checkpoints_are_silent(disconnect):
    room = server.get_or_create_room("test-campaign")
    dm = server.Player("connection", "DM", "dm", None, room.id)
    asyncio.run(server.set_fog_mode(room, dm, {"hideMode": True}))
    asyncio.run(server.reveal_fog(room, dm, {"x": 132, "y": 145, "radius": 50}))
    before = server.save_path(room.id).read_bytes()
    asyncio.run(server.lock_token(room, dm, "player-1"))
    asyncio.run(server.move_token(room, dm, "player-1", {"x": 475, "y": 525}))
    assert server.save_path(room.id).read_bytes() == before
    if disconnect:
        asyncio.run(server.leave_room(dm))
    else:
        asyncio.run(server.release_token(room, dm, "player-1"))
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    token = restored.tokens["player-1"]
    assert (token.x, token.y, token.lockedBy) == (475, 525, None)
    assert restored.fog == room.fog and restored.fog.revealedAreas
    assert not restored.events


def test_dm_correction_bounds_noop_and_pending_rest():
    room = server.get_or_create_room("test-campaign")
    client = TestClient(server.app)
    hp = BASE + "/sheet/player-1/hp?playerKey=dm"
    sheet = client.get(BASE + "/sheet/player-1?playerKey=dm").json()["sheet"]
    assert client.post(hp, json={"current": sheet["hp"]["max"] + 1}).status_code == 400
    assert client.post(hp, json={"current": True}).status_code == 422
    assert client.post(hp, json={"current": sheet["hp"]["current"]}).is_success
    prompt = RestGrantPrompt("gift", "player-1", "Bard", "player-1", "Gift",
                             server.ResourceId.HEROIC_INSPIRATION, 1, ())
    room.pending_rest = server.PendingRest("rest", server.RestType.SHORT_REST, "dm", {}, {"gift": prompt}, {"gift": None})
    for key in ("dm", "player-1", "player-2"):
        player = server.Player(key, key, key, None, room.id)
        visible = server.sheet_state_message(room, player)["pendingRestPrompts"]
        assert [p["id"] for p in visible] == ([] if key == "player-2" else ["gift"])
    assert client.post(hp, json={"current": 1}).status_code == 409
    assert not room.events and not room.hit_points


def test_private_roll_stays_private_after_asset_removed():
    room = server.get_or_create_room("test-campaign")
    client = TestClient(server.app)
    assert client.post(BASE + "/dice?playerKey=player-1").is_success
    room.tokens["hidden"] = replace(room.tokens["player-1"], id="hidden", kind=TokenKind.ASSET, owner="dm")
    entry = room.roll_history[-1]
    hidden = replace(entry, id="secret", roll=replace(entry.roll, tokenId="hidden", sourceLabel="Secret"))
    room.roll_history.append(hidden)
    log_outcome(room, hidden)
    for key in ("dm", "player-1", "player-2"):
        player = server.Player(key, key, key, None, room.id)
        assert (hidden in server.visible_roll_history(room, player)) == (key == "dm")
    del room.tokens["hidden"]
    server.save_room_to_disk(room)
    server.rooms.clear()
    assert "Secret" in client.get(BASE + "/events?playerKey=dm").text
    for key in ("player-1", "player-2"):
        assert "Secret" not in client.get(BASE + "/events?playerKey=" + key).text


def test_failed_correction_leaves_no_condition_override(monkeypatch):
    room = server.get_or_create_room("test-campaign")
    assert not room.condition_overrides

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(server, "write_room_save", fail)
    response = TestClient(server.app).post(BASE + "/sheet/player-1/hp?playerKey=dm", json={"current": 0})
    assert response.status_code == 503
    assert not room.condition_overrides and not room.death_saves and not room.events


def test_interrupted_transition_or_reaction_resumes_prior_state():
    room = server.get_or_create_room("test-campaign")
    server.save_room_to_disk(room)
    checkpoint = server.save_path(room.id).read_bytes()
    room.hit_points["player-1"] = 2
    room.encounter = EncounterState("fight", (EncounterParticipant("player-1", 9),), 0, 1, "turn",
                                    EncounterStatus.TRANSITIONING)
    server.save_room_to_disk(room)
    assert server.save_path(room.id).read_bytes() == checkpoint
    room.encounter = None
    room.prepared_proactive_resources["player-1"] = server.ResourceId.HEROIC_INSPIRATION
    room.pending_effect_executions[1] = object()  # Only presence affects checkpoint eligibility.
    server.save_room_to_disk(room)
    assert server.save_path(room.id).read_bytes() == checkpoint
    room.pending_effect_executions.clear()
    server.save_room_to_disk(room)
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    assert restored.hit_points == {"player-1": 2}
    assert not restored.prepared_proactive_resources and not restored.pending_effect_executions


def test_live_party_changes_keep_member_id_and_history():
    room = server.get_or_create_room("test-campaign")
    member = room.party.members[0]
    room.party.members[0] = replace(member, name="Live name")
    client = TestClient(server.app)
    for endpoint in ("conditions/blinded", "defenses/resistance/fire"):
        response = client.post(BASE + "/sheet/player-1/" + endpoint + "?playerKey=dm&active=true")
        assert response.is_success, response.text
    server.rooms.clear()
    sheet = client.get(BASE + "/sheet/player-1?playerKey=player-2").json()["sheet"]
    assert sheet["id"] == member.id and sheet["name"] == "Live name"
    assert "blinded" in sheet["conditions"] and "fire" in sheet["damageResistances"]
    events = client.get(BASE + "/events?playerKey=player-2").json()
    assert [event["kind"] for event in events] == ["condition", "defense"]


def test_deleted_npc_id_and_audience_are_preserved():
    client = TestClient(server.app)
    endpoint = BASE + "/npcs?playerKey=dm"
    npc = client.post(endpoint, json={"name": "Scout"}).json()["id"]
    trade = BASE + "/interactions/trade?playerKey=dm"
    for opened in (True, False):
        assert client.post(trade, json={"npc": npc, "opened": opened}).is_success
    hp = BASE + f"/sheet/{npc}/hp?playerKey=dm"
    assert client.post(hp, json={"current": 0}).is_success
    room = server.rooms["test-campaign"]
    asyncio.run(server.delete_token(room, server.Player("dm", "DM", "dm", None, room.id), npc))
    server.rooms.clear()
    assert client.post(endpoint, json={"name": "Guard"}).json()["id"] != npc
    assert npc not in server.rooms[room.id].tokens
    events = client.get(BASE + "/events?playerKey=player-2").json()
    assert any(e["subjectId"] == npc and e["kind"] == "hpCorrection" for e in events)


def test_rest_history_and_hp_increase():
    client = TestClient(server.app)
    hp = BASE + "/sheet/player-1/hp?playerKey=dm"
    assert client.post(hp, json={"current": 1}).is_success
    room = server.rooms["test-campaign"]
    room.resource_uses["player-1"] = {"secondWind": 1}
    assert client.post(hp, json={"current": 2}).is_success
    assert room.resource_uses["player-1"] == {"secondWind": 1}
    assert not room.roll_history and not room.pending_resolution_prompts
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=long").is_success
    server.rooms.clear()
    events = client.get(BASE + "/events?playerKey=player-2").json()
    assert [e["kind"] for e in events[:2]] == ["hpCorrection", "hpCorrection"]
    assert events[-1]["kind"] == "rest"


def test_reaction_projection_and_restart():
    client = TestClient(server.app)
    assert client.post(BASE + "/dice?playerKey=player-1").is_success
    room = server.rooms["test-campaign"]
    roll = room.roll_history[-1].roll
    room.pending_resolution_prompts["reaction"] = ResolutionInterceptorPrompt(
        "reaction", ResolutionInterceptorType.MODIFY_ROLL, ResolutionInterceptorTrigger.BEFORE_D20_TEST_FINALIZES,
        roll, roll, "player-1", "player-1", "Target", "player-1", "player-1", "Owner", "player-1",
        "Modify", "Adjust die", "Yes", "No", 1, None,
    )
    for key in ("dm", "player-1", "player-2"):
        player = server.Player(key, key, key, None, room.id)
        prompts = server.sheet_state_message(room, player)["pendingResolutionPrompts"]
        assert [p["id"] for p in prompts] == ([] if key == "player-2" else ["reaction"])
    room.hit_points["player-1"] = 1
    server.save_room_to_disk(room)
    server.rooms.clear()
    restored = server.get_or_create_room(room.id)
    assert not restored.hit_points and not restored.pending_resolution_prompts


def test_creation_and_resource_history():
    client = TestClient(server.app)
    result = client.post(BASE + "/characters?playerKey=dm", json={
        "memberId": "player-8", "name": "Scout", "className": "rogue", "race": "dwarf", "background": "criminal",
        "baseAbilityScores": {"strength": 8, "dexterity": 15, "constitution": 14,
                              "intelligence": 13, "wisdom": 10, "charisma": 12},
        "backgroundAbilityIncreases": {"dexterity": 2, "constitution": 1},
    })
    assert result.is_success, result.text
    assert client.post(BASE + "/sheet/player-1/resources/secondWind?playerKey=player-1&currentUses=0").is_success
    server.rooms.clear()
    events = client.get(BASE + "/events?playerKey=player-2").json()
    assert [(e["kind"], e["actor"]) for e in events[:2]] == [("creation", "dm"), ("resource", "player-1")]
    assert "Scout" in events[0]["summary"] and "Second Wind" in events[1]["summary"]


def test_encounter_and_outcome_history(monkeypatch):
    client = TestClient(server.app)
    monkeypatch.setattr("random.randint", lambda low, high: low)
    attack = client.get(BASE + "/sheet/player-1?playerKey=player-1").json()["sheet"]["attacks"][0]["id"]
    roll = client.post(BASE + "/sheet/player-1/rolls/damage?playerKey=player-1&attackId=" + attack).json()["roll"]
    outcome = client.post(BASE + f"/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2").json()["resolution"]
    order = [{"participantId": "player-1", "initiative": 16}, {"participantId": "player-2", "initiative": 9}]
    encounter = BASE + "/encounter?playerKey=dm"
    assert client.post(encounter, json=order).is_success
    turn = client.put(encounter, json=order).json()["encounter"]["turnId"]
    assert client.post(BASE + "/encounter/advance?playerKey=dm&turnId=" + turn).is_success
    assert client.delete(encounter).is_success
    server.rooms.clear()
    events = client.get(BASE + "/events?playerKey=player-2").json()
    assert [e["summary"] for e in events if e["kind"] == "encounter"] == [
        "Encounter started", "Initiative order updated", "Turn advanced", "Encounter ended",
    ]
    assert any(e["kind"] == "rollResolved" and outcome["outcome"] in e["summary"] for e in events)


def test_live_broadcast_filters_private_rolls_and_reactions(monkeypatch):
    room = server.get_or_create_room("test-campaign")
    client = TestClient(server.app)
    assert client.post(BASE + "/dice?playerKey=player-1").is_success
    entry = room.roll_history[-1]
    room.tokens["hidden"] = replace(room.tokens["player-1"], id="hidden", kind=TokenKind.ASSET, owner="dm")
    hidden = replace(entry, id="secret", roll=replace(entry.roll, tokenId="hidden"))
    room.roll_history.append(hidden)
    recipients = []

    async def capture(player, message):
        recipients.append(player.player_key)

    monkeypatch.setattr(server, "send", capture)
    for key in ("dm", "player-1", "player-2"):
        room.players[key] = server.Player(key, key, key, None, room.id)
    for message, expected in [
        ({"type": "roll_created", "logEntry": {"id": entry.id}}, ["dm", "player-1", "player-2"]),
        ({"type": "roll_created", "logEntry": {"id": hidden.id}}, ["dm"]),
        ({"type": "resolution_prompt_created", "prompt": {"ownerPlayerKey": "player-1"}}, ["dm", "player-1"]),
    ]:
        recipients.clear()
        asyncio.run(server.broadcast(room, message))
        assert recipients == expected
