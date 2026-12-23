"""Spell declarations, reaction payments and the original caster's save."""
import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, CircumstanceMode, ClassType, D20Circumstance, D20TestType,
    PartyManifest, PartyMemberConfig,
    PartyMemberSheet, SpellId,
)
from dnd_board.rules.encounter import UsageScope, participant_state, record_interaction_usage
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.spells import sorcerer_spell_entry, wizard_spell_entry

BASE = "/api/rooms/interrupt"
CASTER, WARD = "player-1", "player-2"


def party(monkeypatch, face=1, *, ask=False, defenders=0, defend_self=False):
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
    if defend_self:
        room.party.members[0].sheet.spells.append(wizard_spell_entry(SpellId.COUNTERSPELL))
    for number in range(3, 3 + defenders):
        room.party.members.append(PartyMemberConfig(
            id=f"player-{number}", name=f"Mage {number}", maxHp=40,
            abilityScores=AbilityScores(10, 10, 14, 18, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                                   spells=[wizard_spell_entry(SpellId.COUNTERSPELL)]),
        ))
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    order = [dict(participantId=actor, initiative=18-i) for i, actor in enumerate(m.id for m in room.party.members)]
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


def answer(client, actor, *, use=True, choice="3-15"):
    prompt, = client.get(BASE + "/sheet", params={"playerKey": actor}).json()["pendingResolutionPrompts"]
    response = client.post(f"{BASE}/resolution-prompts/{prompt['id']}/respond",
                           params=dict(playerKey=actor, use=use, choice=choice))
    assert response.is_success, response.text
    return response.json()


@pytest.mark.parametrize("face", [1, 20])
def test_nested_counterspell_saves_and_payments(monkeypatch, face):
    client, room = party(monkeypatch, face, defenders=1, defend_self=True)
    assert cast(client, room).json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    assert left(room, WARD, ResourceId.REACTION) == 0
    assert slots(room, WARD, 3) == 3
    assert not server.checkpoint_ready(room)
    # The original caster has a pending slot payment, so only the third wizard may defend.
    assert "roll" in answer(client, "player-3")
    saves = [entry.roll.roller for entry in room.roll_history if "Counterspell ·" in entry.roll.label]
    assert saves == ([WARD] if face == 1 else [WARD, CASTER])
    assert len(room.pending_rolls) == 1 and server.checkpoint_ready(room)
    server.rooms.clear()
    room = server.get_or_create_room("interrupt")
    assert slots(room, CASTER, 3) == slots(room, "player-3", 3) == 1
    assert slots(room, WARD, 3) == (3 if face == 1 else 2)
    assert left(room, WARD, ResourceId.REACTION) == left(room, "player-3", ResourceId.REACTION) == 0
    assert left(room, CASTER, ResourceId.REACTION) == 1
    assert left(room, CASTER, ResourceId.ACTION) == 0
    assert not room.pending_cast


def test_defend_own_cantrip_with_paid_reaction(monkeypatch):
    client, room = party(monkeypatch, defend_self=True)
    assert cast(client, room, "fireBolt/rolls/attack").json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    assert "roll" in answer(client, CASTER)
    assert slots(room, CASTER, 3) == 1 and slots(room, WARD, 3) == 3
    assert left(room, CASTER, ResourceId.REACTION) == left(room, CASTER, ResourceId.ACTION) == 0
    assert not room.pending_cast


def test_three_reactions_resolve_in_reverse_order(monkeypatch):
    client, room = party(monkeypatch, defenders=2)
    assert cast(client, room).json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    assert answer(client, "player-3")["awaitingReaction"]
    response = answer(client, "player-4")
    assert "counters Fireball" in response["resolution"]["outcome"]
    assert not room.pending_rolls and not room.pending_cast
    assert slots(room, CASTER, 3) == slots(room, WARD, 3) == slots(room, "player-3", 3) == 2
    assert slots(room, "player-4", 3) == 1
    assert [entry.roll.roller for entry in room.roll_history if "Counterspell ·" in entry.roll.label] == [
        "player-3", CASTER,
    ]


def test_decline_is_local_to_the_trigger(monkeypatch):
    client, room = party(monkeypatch, 20, defenders=1)
    assert cast(client, room).json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    # Decline against Ward. After the original caster saves, the third
    # wizard still has a Reaction and can respond to Fireball itself.
    assert answer(client, "player-3", use=False)["awaitingReaction"]
    prompt, = room.pending_resolution_prompts.values()
    assert prompt.targetSheetId == CASTER and prompt.ownerSheetId == "player-3"
    assert "roll" in answer(client, "player-3")
    assert slots(room, WARD, 3) == 2 and slots(room, "player-3", 3) == 1
    assert slots(room, CASTER, 3) == 1 and not room.pending_cast


def test_restart_during_response_chain_restores_last_checkpoint(monkeypatch):
    client, room = party(monkeypatch, defenders=1)
    assert cast(client, room).json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    assert left(room, WARD, ResourceId.REACTION) == 0
    server.save_room_to_disk(room)
    server.rooms.clear()
    room = server.get_or_create_room("interrupt")
    assert not room.pending_cast and not room.pending_resolution_prompts
    assert left(room, WARD, ResourceId.REACTION) == left(room, CASTER, ResourceId.ACTION) == 1
    assert slots(room, WARD, 3) == 3 and slots(room, CASTER, 3) == 2


def test_defending_caster_uses_one_save_ruling_once(monkeypatch):
    client, room = party(monkeypatch, defenders=1, defend_self=True)
    room.circumstances[CASTER] = D20Circumstance(D20TestType.SAVING_THROW, CircumstanceMode.ADVANTAGE)
    assert cast(client, room, "fireBolt/rolls/attack").json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    assert answer(client, CASTER)["awaitingReaction"]
    assert "resolution" in answer(client, "player-3")
    saves = [e.roll for e in room.roll_history if "Counterspell ·" in e.roll.label]
    assert [(s.roller, len(s.dice)) for s in saves] == [(CASTER, 2), (CASTER, 1)]
    assert CASTER not in room.circumstances


def test_recall_preserves_counterspell_slot_but_costs_reaction(monkeypatch):
    from dnd_board.rules.feats import general_feat_feature

    client, room = party(monkeypatch, 3)
    ward = room.party.members[1].sheet
    ward.classes = [CharacterClassLevel(ClassType.WIZARD, 19)]
    ward.feats = [general_feat_feature("boonOfSpellRecall")]
    assert cast(client, room).json()["awaitingReaction"]
    assert "resolution" in answer(client, WARD, choice="3-18")
    assert slots(room, WARD, 3) == 3
    assert left(room, WARD, ResourceId.REACTION) == 0
    assert not any(u.resource == ResourceId.SPELL_SLOT for u in participant_state(room.encounter, WARD).interactionUsages)
    assert slots(room, CASTER, 3) == 2


def test_recall_match_allows_defending_the_original_paid_spell(monkeypatch):
    from dnd_board.rules.feats import general_feat_feature

    client, room = party(monkeypatch, 3, defend_self=True)
    caster = room.party.members[0].sheet
    caster.classes = [CharacterClassLevel(ClassType.WIZARD, 19)]
    caster.feats = [general_feat_feature("boonOfSpellRecall")]
    assert cast(client, room).json()["awaitingReaction"]
    assert answer(client, WARD)["awaitingReaction"]
    assert "roll" in answer(client, CASTER, choice="3-18")
    assert slots(room, CASTER, 3) == slots(room, WARD, 3) == 3
    assert left(room, CASTER, ResourceId.REACTION) == left(room, CASTER, ResourceId.ACTION) == 0
    assert len([e for e in room.events if "Boon of Spell Recall" in e.summary]) == 2


@pytest.mark.parametrize("interrupt", [False, True])
def test_review_before_counterspell(monkeypatch, interrupt):
    client, room = party(monkeypatch)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = cast(client, room, targets='["player-2","player-1"]').json()["proposal"]
    assert not room.pending_cast and not room.pending_resolution_prompts
    assert client.post(f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm").is_success
    url = prompt_url(client)
    response = client.post(url, params={"playerKey": WARD, "use": interrupt, "choice": "4-15"})
    assert response.is_success, response.text
    assert not room.selection and all("Fireball" not in r.label for r in room.pending_rolls.values())
    assert slots(room, CASTER, 3) == (2 if interrupt else 1)
    assert [s["hp"]["current"] for s in client.get(BASE + "/sheet?playerKey=dm").json()["sheets"][:2]] == (
        [40, 40] if interrupt else [32, 32])
