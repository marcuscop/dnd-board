"""SRD 5.2.1 glossary. Test independent benefits and limits through roll builders."""
from dataclasses import replace

import pytest

from dnd_board.application.encounter_service import roll_initiatives
from dnd_board.character_sheet import (
    AbilityType, ConditionType as C, DamageType, TimeEconomy, TokenKind,
    attack_roll_with_target_condition_modifiers, build_ability_check_roll_payload,
    build_attack_roll_payload, build_character_sheet, build_saving_throw_roll_payload,
    condition_adjusted_speed, condition_immunity_blocks, damage_after_defenses,
)
from dnd_board.rules.shared.condition_effects import (
    activation_blocking_condition, critical_on_close_hit, normalize_conditions,
)


@pytest.fixture
def creature(monkeypatch):
    monkeypatch.setattr("random.randint", lambda low, high: 9)
    return build_character_sheet(
        token_id="scout", kind=TokenKind.CHARACTER, name="Scout", owner="player-1",
        avatar_url=None, party_member=None, current_hp=10, resource_overrides={},
    )


@pytest.mark.parametrize("condition", [C.INCAPACITATED, C.PARALYZED, C.PETRIFIED, C.STUNNED, C.UNCONSCIOUS])
def test_incapacitation_and_initiative(creature, condition):
    creature.conditions = [condition]
    for cost in (TimeEconomy.ACTION, TimeEconomy.BONUS_ACTION, TimeEconomy.REACTION):
        assert activation_blocking_condition(creature.conditions, cost) == condition
    rolls = {}
    roll_initiatives(iter([creature.id]), [creature], rolls=rolls)
    assert rolls[creature.id].die == "2d20kl1"


@pytest.mark.parametrize("condition,locked,critical", [
    (C.PARALYZED, True, True), (C.PETRIFIED, True, False),
    (C.UNCONSCIOUS, True, True), (C.STUNNED, False, False),
])
def test_incapacitating_conditions_are_distinct(creature, condition, locked, critical):
    target = replace(creature, id="other", tokenId="other", conditions=[condition])
    assert condition_adjusted_speed(30, [condition, C.LONGSTRIDER]) == (0 if locked else 40)
    assert critical_on_close_hit(target.conditions, []) is critical
    attack = build_attack_roll_payload(creature, creature.owner, creature.attacks[0])
    close = attack_roll_with_target_condition_modifiers(replace(attack, withinFiveFeet=True), target, creature)
    far = attack_roll_with_target_condition_modifiers(replace(attack, withinFiveFeet=False), target, creature)
    assert close.die == "2d20kh1" and close.criticalOnHit is critical
    assert far.die == ("d20" if condition == C.UNCONSCIOUS else "2d20kh1") and not far.criticalOnHit
    for ability in AbilityType:
        save = build_saving_throw_roll_payload(target, target.owner, ability)
        assert save.automaticSaveFailure == (ability in (AbilityType.STRENGTH, AbilityType.DEXTERITY))


@pytest.mark.parametrize("condition", [C.BLINDED, C.POISONED, C.PRONE, C.RESTRAINED])
def test_outgoing_attack_disadvantage(creature, condition):
    creature.conditions = normalize_conditions([condition, condition])
    assert creature.conditions == [condition]
    assert build_attack_roll_payload(creature, creature.owner, creature.attacks[0]).die == "2d20kl1"


@pytest.mark.parametrize("condition", [C.BLINDED, C.RESTRAINED])
def test_incoming_attack_advantage(creature, condition):
    target = replace(creature, id="other", tokenId="other", conditions=[condition])
    attack = build_attack_roll_payload(creature, creature.owner, creature.attacks[0])
    assert attack_roll_with_target_condition_modifiers(attack, target, creature).die == "2d20kh1"


def test_restrained_speed_and_saves(creature):
    creature.conditions = [C.RESTRAINED, C.LONGSTRIDER]
    assert condition_adjusted_speed(30, creature.conditions) == 0
    for ability in AbilityType:
        save = build_saving_throw_roll_payload(creature, creature.owner, ability)
        assert save.die == ("2d20kl1" if ability == AbilityType.DEXTERITY else "d20")
        assert not save.automaticSaveFailure


def test_petrified_resists_all_damage_and_prevents_poisoned(creature):
    creature.conditions = [C.PETRIFIED]
    assert condition_immunity_blocks(creature, C.POISONED)
    for damage in DamageType:
        assert damage_after_defenses(9, damage, creature) == 4
    creature.suppressedConditions = [C.PETRIFIED]
    assert not condition_immunity_blocks(creature, C.POISONED)


def test_existing_poison_returns_after_petrification(creature):
    creature.conditions = [C.POISONED, C.PETRIFIED]
    for expected in ("d20", "2d20kl1"):
        for ability in AbilityType:
            assert build_ability_check_roll_payload(creature, creature.owner, ability).die == expected
            assert build_saving_throw_roll_payload(creature, creature.owner, ability).die == "d20"
        assert build_attack_roll_payload(creature, creature.owner, creature.attacks[0]).die == expected
        creature.conditions = [C.POISONED]


@pytest.mark.parametrize("explicit", [False, True])
def test_petrification_suppression_tracks_source_across_reload(explicit):
    from fastapi.testclient import TestClient
    from dnd_board import server
    from dnd_board.character_sheet import build_damage_roll_payload, RollResolutionMode
    from dnd_board.rules.shared.effects import ApplyEffect, ConditionChangeEffect, ConditionOperation

    client = TestClient(server.app)
    base = "/api/rooms/stone"
    room = server.get_or_create_room("stone")
    room.condition_overrides["player-1"] = [C.POISONED]
    if explicit:
        room.suppressed_conditions["player-1"] = [C.POISONED]
    source = server.token_to_sheet(room.tokens["player-1"], room.id)
    roll = replace(build_damage_roll_payload(source, "dm", source.attacks[0]),
                   resolution=RollResolutionMode.NONE,
                   pendingEffect=ApplyEffect(ConditionChangeEffect(C.PETRIFIED, ConditionOperation.ADD)))
    room.pending_rolls[server.roll_queue_key(roll)] = roll
    response = client.post(f"{base}/rolls/{roll.id}/resolve?targetSheetId=player-1&playerKey=dm")
    assert response.is_success, response.text
    server.rooms.clear()
    target = base + "/sheet/player-1"
    sheet = client.get(target + "?playerKey=dm").json()["sheet"]
    assert "poisoned" in sheet["suppressedConditions"]
    assert client.post(target + "/conditions/petrified?playerKey=dm&active=false").is_success
    server.rooms.clear()
    sheet = client.get(target + "?playerKey=dm").json()["sheet"]
    assert "poisoned" in sheet["conditions"]
    assert ("poisoned" in sheet.get("suppressedConditions", [])) == explicit


def test_suppressed_petrification_does_not_suppress_poison():
    from dnd_board.rules.shared.condition_effects import condition_ongoing_effects

    effects = condition_ongoing_effects([C.POISONED, C.PETRIFIED], [C.PETRIFIED])
    assert [condition for condition, _ in effects] == [C.POISONED]
