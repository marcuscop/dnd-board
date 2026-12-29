"""Triggered reactions use the owner's budget, including during another turn."""
import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, CharacterClassLevel, ClassType, ConditionType,
    DamageType, DiceType, EquipmentItem, EquipmentSlot, EquipmentType, FightingStyleType,
    PartyManifest, PartyMemberConfig, PartyMemberSheet,
)
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId

BASE = "/api/rooms/reaction-cost"
ATTACKER, GUARD, ALLY = "player-1", "player-2", "player-3"


@pytest.fixture
def table(monkeypatch):
    room = server.get_or_create_room("reaction-cost")
    sword = AttackAction(id="sword", name="Sword", ability=AbilityType.STRENGTH,
                         damageDiceCount=1, damageDiceType=DiceType.D8, damageType=DamageType.SLASHING)
    room.party = PartyManifest(members=[
        PartyMemberConfig(
            id=actor, name=actor, maxHp=40, abilityScores=AbilityScores(14, 10, 12, 10, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.FIGHTER, 5,
                    fightingStyle=FightingStyleType.PROTECTION if actor == GUARD else None)],
                attacks=[sword],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD,
                                         slot=EquipmentSlot.OFF_HAND)] if actor == GUARD else [],
            ),
        ) for actor in (ATTACKER, GUARD, ALLY)
    ])
    server.save_room_to_disk(room)
    monkeypatch.setattr(random, "randint", lambda low, high: min(12, high))
    return TestClient(server.app), room


def start(client, actors=(ATTACKER, GUARD, ALLY)):
    order = [dict(participantId=actor, initiative=18-i) for i, actor in enumerate(actors)]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success


def attack(client, room, actor=ATTACKER):
    turn = f"&turnId={room.encounter.turnId}" if room.encounter else ""
    roll = client.post(f"{BASE}/sheet/{actor}/rolls/attack?playerKey={actor}&attackId=sword{turn}")
    assert roll.is_success, roll.text
    key = roll.json()["roll"]["id"]
    target = ALLY if actor == ATTACKER else ATTACKER
    response = client.post(f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId={target}")
    assert response.is_success, response.text
    return response.json()


def reply(client, prompt, use):
    return client.post(f"{BASE}/resolution-prompts/{prompt['id']}/respond?playerKey={GUARD}&use={str(use).lower()}")


def remaining(room):
    return next(r.current for r in participant_state(room.encounter, GUARD).resources
                if r.resource == ResourceId.REACTION)


@pytest.mark.parametrize("condition", [ConditionType.INCAPACITATED, ConditionType.STUNNED,
                                        ConditionType.UNCONSCIOUS, ConditionType.SLOWED])
@pytest.mark.parametrize("in_encounter", [True, False])
def test_blocked_reactor_does_not_interrupt(table, condition, in_encounter):
    client, room = table
    if in_encounter:
        start(client)
    room.condition_overrides[GUARD] = [condition]
    assert "resolution" in attack(client, room)
    assert not room.pending_resolution_prompts
    if in_encounter:
        assert remaining(room) == 1


def test_nonparticipant_cannot_interrupt(table):
    client, room = table
    start(client, (ATTACKER, ALLY))
    assert "resolution" in attack(client, room)


def test_spent_reaction_returns_at_own_turn_not_round_boundary(table):
    client, room = table
    start(client)
    def advance():
        result = client.post(f"{BASE}/encounter/advance?playerKey=dm&turnId={room.encounter.turnId}")
        assert result.is_success, result.text
    advance()
    advance()
    prompt = attack(client, room, ALLY)["prompt"]
    assert prompt["ownerSheetId"] == GUARD
    assert reply(client, prompt, True).is_success
    assert remaining(room) == 0
    server.rooms.clear()
    room = server.get_or_create_room("reaction-cost")
    assert remaining(room) == 0
    assert "resolution" in attack(client, room, ALLY)
    advance()
    assert room.encounter.round == 2 and remaining(room) == 0
    assert "resolution" in attack(client, room)
    advance()
    assert remaining(room) == 1
    advance()
    assert reply(client, attack(client, room, ALLY)["prompt"], False).is_success
    assert remaining(room) == 1


def test_revalidate_condition_before_payment_and_allow_decline(table):
    client, room = table
    start(client)
    prompt = attack(client, room)["prompt"]
    room.condition_overrides[GUARD] = [ConditionType.INCAPACITATED]
    assert reply(client, prompt, True).status_code == 409
    assert remaining(room) == 1
    assert reply(client, prompt, False).is_success
    assert not room.pending_resolution_prompts


def test_suppressed_condition_allows_reaction(table):
    client, room = table
    start(client)
    room.condition_overrides[GUARD] = [ConditionType.INCAPACITATED]
    room.suppressed_conditions[GUARD] = [ConditionType.INCAPACITATED]
    assert reply(client, attack(client, room)["prompt"], True).is_success
    assert remaining(room) == 0


def test_recheck_reaction_balance_before_payment(table):
    client, room = table
    start(client)
    prompt = attack(client, room)["prompt"]
    path = f"{BASE}/encounter/participants/{GUARD}/resources/reaction?playerKey=dm&current=0"
    assert client.post(path).is_success
    assert reply(client, prompt, True).status_code == 409
    assert remaining(room) == 0
    assert reply(client, prompt, False).is_success


def second_wind(client, room, actor=ATTACKER):
    return client.post(f"{BASE}/sheet/{actor}/resources/secondWind/rolls/secondWindHeal"
                       f"?playerKey={actor}&turnId={room.encounter.turnId}")


@pytest.mark.parametrize("bonus_first", [True, False])
def test_bonus_once_before_or_after_action(table, bonus_first):
    client, room = table
    start(client)
    room.hit_points[ATTACKER] = 2
    room.hit_points[GUARD] = 2
    assert second_wind(client, room, GUARD).status_code == 409
    if bonus_first:
        assert second_wind(client, room).is_success
    assert reply(client, attack(client, room)["prompt"], False).is_success
    if not bonus_first:
        assert second_wind(client, room).is_success
    assert second_wind(client, room).status_code == 409


def test_incapacitation_blocks_bonus_without_spending_it(table):
    client, room = table
    start(client)
    room.hit_points[ATTACKER] = 2
    room.condition_overrides[ATTACKER] = [ConditionType.INCAPACITATED]
    assert second_wind(client, room).status_code == 400
    room.condition_overrides[ATTACKER] = []
    assert second_wind(client, room).is_success


def test_only_pending_reaction_budget_can_be_corrected(table, monkeypatch):
    from test_cast_payment import checkpoint

    client, room = table
    start(client)
    prompt = attack(client, room)["prompt"]
    saved = server.save_path(room.id).read_bytes()

    def correct(actor, resource):
        path = f"{BASE}/encounter/participants/{actor}/resources/{resource}?playerKey=dm&current=0"
        return client.post(path + "&turnId=" + room.encounter.turnId)

    assert correct(ATTACKER, "reaction").status_code == 409
    assert correct(GUARD, "action").status_code == 409
    assert correct(GUARD, "reaction").is_success and remaining(room) == 0
    assert server.save_path(room.id).read_bytes() == saved
    assert reply(client, prompt, True).status_code == 409
    checkpoint(monkeypatch, room, lambda: reply(client, prompt, False))
    assert remaining(server.get_or_create_room(room.id)) == 0
