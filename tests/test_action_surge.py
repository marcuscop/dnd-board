"""Exercise the real Fighter grant, payment and follow-up actions through the API."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, ConditionType, PartyManifest, PartyMemberConfig,
    PartyMemberSheet, SpellId,
)
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.spells import wizard_spell_entry

BASE = "/api/rooms/surge"
SURGE = "resources/actionSurge/rolls/actionSurge"
ATTACK = "rolls/attack"
MAGIC = "spells/fireBolt/rolls/attack"


def party(level=17, *, start=True, caster=False):
    room = server.get_or_create_room("surge")
    classes = [CharacterClassLevel(ClassType.FIGHTER, level)]
    if caster:
        classes.append(CharacterClassLevel(ClassType.WIZARD, 1))
    room.party = PartyManifest(members=[
        PartyMemberConfig(
            id="player-1", name="Scout", maxHp=60, abilityScores=AbilityScores(16, 12, 14, 16, 10, 10),
            sheet=PartyMemberSheet(classes=classes, spells=[wizard_spell_entry(SpellId.FIRE_BOLT)] if caster else []),
        ),
        PartyMemberConfig(id="player-2", name="Guard", maxHp=25, sheet=PartyMemberSheet()),
    ])
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    if start:
        order = [dict(participantId=f"player-{i}", initiative=20-i) for i in (1, 2)]
        assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    return client, room


def use(client, room, action=SURGE):
    params = {"playerKey": "player-1"}
    if room.encounter:
        params["turnId"] = room.encounter.turnId
    if action == ATTACK:
        params["attackId"] = "unarmedStrike"
    return client.post(f"{BASE}/sheet/player-1/{action}", params=params)


def advance(client, room):
    assert client.post(f"{BASE}/encounter/advance?playerKey=dm&turnId={room.encounter.turnId}").is_success


def test_no_spending_without_a_turn():
    client, room = party(start=False)
    assert use(client, room).status_code == 409
    assert "actionSurge" not in room.resource_uses.get("player-1", {})


@pytest.mark.parametrize("rest", ["short", "long"])
def test_once_per_own_turn_even_after_reload_and_full_rest_recovery(rest):
    client, room = party()
    assert use(client, room).is_success
    server.rooms.clear()
    room = server.get_or_create_room("surge")
    assert len(participant_state(room.encounter, "player-1").allowances) == 1
    assert use(client, room).status_code == 409
    assert room.resource_uses["player-1"]["actionSurge"] == 1
    advance(client, room)
    assert not participant_state(room.encounter, "player-1").allowances
    assert use(client, room).status_code == 409
    advance(client, room)
    assert use(client, room).is_success
    advance(client, room)
    advance(client, room)
    assert use(client, room).status_code == 409
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    result = client.post(BASE + f"/sheet/rest?playerKey=dm&rest={rest}")
    assert result.is_success, result.text
    sheet = next(s for s in result.json()["sheets"] if s["id"] == "player-1")
    surge = next(r for r in sheet["resources"] if r["id"] == "actionSurge")
    assert surge["currentUses"] == surge["maxUses"] == 2


@pytest.mark.parametrize("first,second", [(ATTACK, MAGIC), (MAGIC, ATTACK)])
def test_only_the_ordinary_action_can_pay_for_magic(first, second):
    client, room = party(2, caster=True)
    assert use(client, room).is_success
    assert use(client, room, first).is_success
    if first == MAGIC:
        assert use(client, room, MAGIC).status_code == 409
    assert use(client, room, second).is_success
    assert use(client, room, ATTACK).status_code == 409


@pytest.mark.parametrize("level,count", [(2, 1), (5, 2), (11, 3), (20, 4)])
def test_each_attack_action_grants_its_full_sequence(level, count):
    client, room = party(level)
    for _ in range(count):
        assert use(client, room, ATTACK).is_success
    assert use(client, room).is_success
    for _ in range(count):
        assert use(client, room, ATTACK).is_success
    assert use(client, room, ATTACK).status_code == 409


def test_cannot_spend_surge_while_unable_to_act():
    client, room = party()
    room.condition_overrides["player-1"] = [ConditionType.INCAPACITATED]
    denied = use(client, room)
    assert denied.status_code == 400 and "Incapacitated" in denied.text
    assert not participant_state(room.encounter, "player-1").allowances
    room.condition_overrides["player-1"] = []
    assert use(client, room).is_success
    assert room.resource_uses["player-1"]["actionSurge"] == 1


def test_spending_extra_action_does_not_reset_turn_limit_or_other_budgets():
    client, room = party()
    before = participant_state(room.encounter, "player-1").resources
    turn = room.encounter.turnId
    assert use(client, room).is_success
    assert use(client, room, ATTACK).is_success
    after = participant_state(room.encounter, "player-1")
    assert after.resources == before and room.encounter.turnId == turn
    assert not after.allowances
    assert use(client, room).status_code == 409
    assert room.resource_uses["player-1"]["actionSurge"] == 1
