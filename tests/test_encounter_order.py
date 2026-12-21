"""An accepted initiative order survives retries, ties and round boundaries."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import PartyManifest, PartyMemberConfig, PartyMemberSheet

BASE = "/api/rooms/turn-order/encounter"
DM = BASE + "?playerKey=dm"
ORDER = [{"participantId": actor, "initiative": 13} for actor in ("player-2", "player-1")]


@pytest.fixture
def client():
    room = server.get_or_create_room("turn-order")
    room.party = PartyManifest(members=[
        PartyMemberConfig(id=actor, name=actor, maxHp=10, sheet=PartyMemberSheet())
        for actor in ("player-1", "player-2")
    ])
    server.save_room_to_disk(room)
    return TestClient(server.app)


def test_retry_cannot_restart_active_encounter_or_recover_turn_resources(client):
    assert client.post(DM, json=ORDER).is_success
    room = server.get_or_create_room("turn-order")
    assert client.post(BASE + "/participants/player-2/resources/action?playerKey=dm&current=0").is_success
    before = room.encounter
    history = list(room.events)
    assert client.post(DM, json=ORDER).status_code == 409
    assert room.encounter == before
    assert room.events == history
    server.rooms.clear()
    assert server.get_or_create_room("turn-order").encounter == before
    assert client.delete(DM).is_success
    assert client.post(DM, json=ORDER).is_success


def test_accepted_tie_order_repeats_once_per_round_across_restarts(client):
    assert client.post(BASE + "?playerKey=player-1", json=ORDER).status_code == 403
    result = client.post(DM, json=ORDER).json()["encounter"]
    turns = set()
    for i in range(5):
        server.rooms.clear()
        restored = server.get_or_create_room("turn-order").encounter
        assert restored.turnId == result["turnId"]
        assert restored.turnId not in turns
        turns.add(restored.turnId)
        assert restored.currentParticipantId == ORDER[i % 2]["participantId"]
        assert restored.round == 1 + i // 2
        path = BASE + "/advance?playerKey=dm&turnId=" + restored.turnId
        result = client.post(path).json()["encounter"]
        assert client.post(path).status_code == 409


@pytest.mark.parametrize("key", ["action", "bonusAction", "reaction", "Bonus Action"])
def test_dm_can_adjust_published_encounter_resources(client, key):
    assert client.post(DM, json=ORDER).is_success
    path = BASE + "/participants/player-2/resources/"
    assert client.post(path + key + "?current=0&playerKey=player-2").status_code == 403
    assert client.post(path + "unknown?current=0&playerKey=dm").status_code == 422
    assert client.post(path + "secondWind?current=0&playerKey=dm").status_code == 400
    result = client.post(path + key + "?current=0&playerKey=dm")
    assert result.is_success, result.text
    state = result.json()["encounter"]["participantStates"][0]
    published = "bonusAction" if key == "Bonus Action" else key
    assert next(r["current"] for r in state["resources"] if r["resource"] == published) == 0
    server.rooms.clear()
    restored = server.get_or_create_room("turn-order").encounter
    assert server.encounter_to_dict(restored)["participantStates"][0] == state


@pytest.mark.parametrize("remove_last", [False, True])
def test_removing_active_creature_changes_round_only_on_wrap(client, remove_last):
    encounter = client.post(DM, json=ORDER).json()["encounter"]
    if remove_last:
        encounter = client.post(BASE + "/advance?playerKey=dm&turnId=" + encounter["turnId"]).json()["encounter"]
    remaining = [p for p in ORDER if p["participantId"] != encounter["currentParticipantId"]]
    updated = client.put(DM, json=remaining).json()["encounter"]
    assert updated["turnId"] != encounter["turnId"]
    assert updated["currentParticipantId"] == remaining[0]["participantId"]
    assert updated["round"] == (2 if remove_last else 1)
    server.rooms.clear()
    assert server.get_or_create_room("turn-order").encounter.round == updated["round"]


def test_replacing_roster_uses_first_new_actor_and_preserves_round(client):
    first, second = ORDER
    initial = client.post(DM, json=[first]).json()["encounter"]
    following = client.post(BASE + "/advance?playerKey=dm&turnId=" + initial["turnId"]).json()["encounter"]
    updated = client.put(DM, json=[second]).json()["encounter"]
    assert updated["currentParticipantId"] == second["participantId"]
    assert updated["turnId"] != following["turnId"]
    assert updated["round"] == following["round"] == 2


def test_reordering_does_not_refresh_or_replace_current_turn(client):
    current = client.post(DM, json=ORDER).json()["encounter"]
    assert client.post(BASE + "/participants/player-2/resources/action?playerKey=dm&current=0").is_success
    updated = client.put(DM, json=ORDER[::-1]).json()["encounter"]
    assert updated["currentParticipantId"] == current["currentParticipantId"]
    assert updated["turnId"] == current["turnId"]
    resources = updated["participantStates"][1]["resources"]
    assert next(r["current"] for r in resources if r["resource"] == "action") == 0


def test_removal_finishes_actors_end_effects_before_switching(client):
    from dnd_board.rules.encounter import TurnBoundary, TurnParticipantReference, TurnTiming
    from dnd_board.rules.shared.effects import (
        ActiveOngoingEffect, EffectDuration, EffectDurationType, EffectNodeId,
        OngoingEffect, OngoingEffectId,
    )

    assert client.post(DM, json=ORDER).is_success
    room = server.get_or_create_room("turn-order")
    actor = ORDER[0]["participantId"]
    room.ongoing_effects[actor] = [ActiveOngoingEffect(
        id=OngoingEffectId(1, EffectNodeId(())),
        sourceSheetId=actor, targetSheetId=actor, ownerSheetId=actor, sourceLabel="Ward",
        effect=OngoingEffect(EffectDuration(
            EffectDurationType.UNTIL_END_OF_TURN,
            timing=TurnTiming(TurnParticipantReference.OWNER, TurnBoundary.END),
        )),
    )]
    assert client.put(DM, json=ORDER[1:]).is_success
    assert not room.ongoing_effects.get(actor)
    assert room.encounter.pendingOrder is None


def test_removal_waits_for_end_prompt_and_resumes_once(client, monkeypatch):
    import asyncio
    from dataclasses import replace
    from dnd_board.application.encounter_service import resume_turn_transition
    from dnd_board.rules.shared.effects import ResolutionEventType

    assert client.post(DM, json=ORDER).is_success
    room = server.get_or_create_room("turn-order")
    events = []

    async def interrupt(room, participant, event):
        events.append((participant.id, event))
        return {"prompt": True} if event == ResolutionEventType.TURN_ENDED else {}

    ops = replace(server.encounter_operations(), resolve_turn_boundary=interrupt)
    monkeypatch.setattr(server, "encounter_operations", lambda: ops)
    assert client.put(DM, json=ORDER[1:]).is_success
    assert room.encounter.currentParticipantId == "player-2"
    assert room.encounter.pendingOrder is not None
    sheets = [server.token_to_sheet(room.tokens[p["participantId"]], room.id) for p in ORDER]
    asyncio.run(resume_turn_transition(room, sheets, ops))
    assert room.encounter.pendingOrder is None
    assert room.encounter.currentParticipantId == "player-1"
    assert events == [("player-2", ResolutionEventType.TURN_ENDED), ("player-1", ResolutionEventType.TURN_STARTED)]
