"""Spell declarations, reaction payments and the original caster's save."""
import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, PartyManifest, PartyMemberConfig,
    PartyMemberSheet, SpellId,
)
from dnd_board.rules.encounter import UsageScope, participant_state, record_interaction_usage
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.spells import sorcerer_spell_entry, wizard_spell_entry

BASE = "/api/rooms/interrupt"
CASTER, WARD = "player-1", "player-2"


def party(monkeypatch, face=1, *, ask=False):
    room = server.get_or_create_room("interrupt")
    room.party = PartyManifest(members=[
        PartyMemberConfig(
            id=actor, name=name, maxHp=40, abilityScores=AbilityScores(10, 10, 14, 18, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.WIZARD, level)],
                spells=[wizard_spell_entry(spell) for spell in spells],
                askBeforeSave=ask and actor == CASTER,
            ),
        )
        for actor, name, level, spells in (
            (CASTER, "Caster", 5, [SpellId.FIREBALL, SpellId.MAGIC_MISSILE, SpellId.FIRE_BOLT]),
            (WARD, "Ward", 7, [SpellId.COUNTERSPELL]),
        )
    ])
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    order = [dict(participantId=actor, initiative=18-i) for i, actor in enumerate((CASTER, WARD))]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    monkeypatch.setattr(random, "randint", lambda low, high: min(high, face))
    return client, room


def cast(client, room, path="fireball/rolls/damage", **params):
    return client.post(f"{BASE}/sheet/{CASTER}/spells/{path}",
                       params=dict(playerKey=CASTER, turnId=room.encounter.turnId, **params))


def prompt_url(client):
    prompt, = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"]
    assert prompt["interruptSlots"] == [
        {"id": "3-15", "level": 3, "dc": 15}, {"id": "4-15", "level": 4, "dc": 15},
    ]
    assert set(prompt["sourceRoll"]) == set(prompt["pendingRoll"]) == {"id"}
    return f"{BASE}/resolution-prompts/{prompt['id']}/respond"


def slots(room, actor, level):
    sheet = server.token_to_sheet(room.tokens[actor], room.id)
    return next(r.currentUses for r in sheet.resources if r.spellSlotLevel == level)


def left(room, actor, resource):
    return next(r.current for r in participant_state(room.encounter, actor).resources if r.resource == resource)


@pytest.mark.parametrize("face,success", [(12, False), (13, True)])
def test_save_boundary_costs_and_reload(monkeypatch, face, success):
    client, room = party(monkeypatch, face)
    assert cast(client, room).json()["awaitingReaction"]
    url = prompt_url(client)
    assert cast(client, room).status_code == 409
    assert client.post(url + "?playerKey=player-1&use=true&choice=4-15").status_code == 403
    assert client.post(url + "?playerKey=player-2&use=true&choice=2-15").status_code == 400
    assert slots(room, WARD, 4) == 1
    reply = url + "?playerKey=player-2&use=true&choice=4-15"
    response = client.post(reply)
    assert response.is_success, response.text
    assert ("resolution" in response.json()) == (not success)
    assert client.post(reply).status_code == 404
    assert len(room.pending_rolls) == int(success)
    save, = [entry.roll for entry in room.roll_history if "Counterspell ·" in entry.roll.label]
    assert save.roller == CASTER and save.total == face + 2
    server.rooms.clear()
    room = server.get_or_create_room("interrupt")
    assert any(e.actor == CASTER and "Counterspell ·" in e.summary for e in room.events)
    for actor in (WARD, CASTER):
        spent = any(u.resource == ResourceId.SPELL_SLOT for u in participant_state(room.encounter, actor).interactionUsages)
        assert spent == (actor == WARD or success)
    assert slots(room, WARD, 4) == 0
    assert slots(room, WARD, 3) == 3
    assert slots(room, CASTER, 3) == 2 - success
    assert left(room, WARD, ResourceId.REACTION) == left(room, CASTER, ResourceId.ACTION) == 0
    assert not room.pending_resolution_prompts and room.pending_cast is None


def test_decline_covers_every_dart(monkeypatch):
    client, room = party(monkeypatch)
    path = "magicMissile/rolls/damage"
    assert cast(client, room, path, instanceIndex=0).json()["awaitingReaction"]
    assert client.post(prompt_url(client) + "?playerKey=player-2&use=false").is_success
    assert cast(client, room, path, instanceIndex=1).is_success
    assert not room.pending_resolution_prompts
    assert left(room, WARD, ResourceId.REACTION) == 1
    assert slots(room, CASTER, 1) == 3 and slots(room, WARD, 3) == 3


def test_voluntary_failure_loses_all_darts(monkeypatch):
    client, room = party(monkeypatch, 20, ask=True)
    assert cast(client, room, "magicMissile/rolls/damage", instanceIndex=0).json()["awaitingReaction"]
    assert client.post(prompt_url(client) + "?playerKey=player-2&use=true&choice=3-15").is_success
    assert room.pending_save and not server.checkpoint_ready(room)
    reply = client.post(f"{BASE}/save-choices/{room.pending_save.id}?playerKey=player-1&fail=true")
    assert reply.is_success, reply.text
    assert "voluntary failure" in reply.json()["resolution"]["outcome"]
    assert slots(room, CASTER, 1) == 4 and slots(room, WARD, 3) == 2
    assert not server.token_to_sheet(room.tokens[CASTER], room.id).spellParts
    assert not room.pending_rolls and server.checkpoint_ready(room)


def test_cantrip_and_no_available_reaction_slot(monkeypatch):
    client, room = party(monkeypatch)
    ward = server.token_to_sheet(room.tokens[WARD], room.id)
    room.resource_uses[WARD] = {r.id: 0 for r in ward.resources if (r.spellSlotLevel or 0) >= 3}
    assert cast(client, room, "fireBolt/rolls/attack").is_success
    assert not room.pending_cast
    assert left(room, WARD, ResourceId.REACTION) == 1


def test_responder_selects_between_prepared_save_dcs(monkeypatch):
    client, room = party(monkeypatch, 10)
    ward = room.party.members[1].sheet
    ward.classes = [CharacterClassLevel(ClassType.WIZARD, 5), CharacterClassLevel(ClassType.SORCERER, 5)]
    ward.spells.append(sorcerer_spell_entry(SpellId.COUNTERSPELL))
    assert cast(client, room, "fireBolt/rolls/attack").json()["awaitingReaction"]
    prompt, = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"]
    assert {slot["dc"] for slot in prompt["interruptSlots"]} == {12, 16}
    url = f"{BASE}/resolution-prompts/{prompt['id']}/respond"
    assert client.post(url + "?playerKey=player-2&use=true&choice=3-17").status_code == 400
    assert client.post(url + "?playerKey=player-2&use=true&choice=3-12").is_success
    assert len(room.pending_rolls) == 1


@pytest.mark.parametrize("blocked", ["book", "slot"])
def test_ineligible_responder_gets_no_prompt(monkeypatch, blocked):
    client, room = party(monkeypatch)
    if blocked == "book":
        ward = room.party.members[1].sheet
        ward.spellbook, ward.spells = ward.spells, []
    else:
        room.encounter = record_interaction_usage(
            room.encounter, WARD, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN,
        )
    assert cast(client, room).is_success
    assert not room.pending_cast and not room.pending_resolution_prompts
    assert left(room, WARD, ResourceId.REACTION) == 1
