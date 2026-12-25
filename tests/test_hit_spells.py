"""Paladin's Smite in the attack resolution that triggered it."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.application.hit_spells import hit_spell_choices
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, AttackRangeType, CharacterClassLevel, ClassType, CreatureType, DiceType,
    PartyManifest, PartyMemberConfig, PartyMemberSheet, SpellId, WeaponCategory,
)
from dnd_board.rules.spells import paladin_spell_entry, wizard_spell_entry
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.encounter import interaction_usage_allowed, record_interaction_usage, UsageScope

BASE = "/api/rooms/smite"
ACTOR = "player-1"


def setup(monkeypatch, *, face=14, level=5, types=None, ranged=False, counter=False, prepared=False):
    room = server.get_or_create_room("smite")
    room.party = PartyManifest(members=[
        PartyMemberConfig(id=ACTOR, name="Rose", maxHp=40, abilityScores=AbilityScores(10, 10, 10, 10, 10, 16),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.PALADIN, level)],
                spells=[replace(paladin_spell_entry(SpellId.DIVINE_SMITE), resourceCosts=())] if prepared else [],
                attacks=[AttackAction("blade", "Blade", AbilityType.STRENGTH, 1, DiceType.D6,
                    weaponCategory=WeaponCategory.RANGED if ranged else WeaponCategory.MELEE)])),
        PartyMemberConfig(id="player-2", name="Guard", maxHp=100, abilityScores=AbilityScores(10, 10, 10, 18, 10, 10),
            sheet=PartyMemberSheet(armorClass=10, creatureTypes=types,
                classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                spells=[wizard_spell_entry(SpellId.COUNTERSPELL)] if counter else [])),
    ])
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    order = [dict(participantId=f"player-{i}", initiative=20-i) for i in (1, 2)]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    monkeypatch.setattr("random.randint", lambda low, high: face if high == 20 else 1)
    return client


def live():
    return server.get_or_create_room("smite")


def sheet():
    return server.token_to_sheet(live().tokens[ACTOR], live().id)


def left(resource):
    return next(r.currentUses for r in sheet().resources if r.resource == resource)


def attack(client, attack_id="blade"):
    response = client.post(BASE + "/sheet/player-1/rolls/attack",
        params=dict(attackId=attack_id, playerKey=ACTOR, turnId=live().encounter.turnId))
    assert response.is_success, response.text
    key = response.json()["roll"]["id"]
    result = client.post(f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId=player-2")
    assert result.is_success, result.text
    return result.json()


def answer(client, prompt, choice, player=ACTOR):
    return client.post(f"{BASE}/resolution-prompts/{prompt['id']}/respond",
                       params=dict(playerKey=player, use=True, choice=choice))


def test_free_hit(monkeypatch):
    client = setup(monkeypatch)
    result = attack(client)
    assert "prompt" in result, result
    prompt = result["prompt"]
    assert prompt["label"] == "Divine Smite"
    response = answer(client, prompt, "divineSmite-free")
    assert response.is_success, response.text
    assert response.json()["resolution"]["targetHp"]["current"] == 97, response.text
    assert left(ResourceId.PALADINS_SMITE) == 0
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 4
    assert slot_allowed()
    server.rooms.clear()
    assert left(ResourceId.PALADINS_SMITE) == 0
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    for rest, expected in (("short", 0), ("long", 1)):
        assert client.post(BASE + f"/sheet/rest?playerKey=dm&rest={rest}").is_success
        assert left(ResourceId.PALADINS_SMITE) == expected


def slot_allowed():
    return interaction_usage_allowed(live().encounter, ACTOR, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN)


@pytest.mark.parametrize("types,extra", [
    ([CreatureType.FIEND], 1), ([CreatureType.UNDEAD], 1),
    ([CreatureType.FIEND, CreatureType.UNDEAD], 1), ([CreatureType.HUMANOID], 0),
])
def test_paid_critical(monkeypatch, types, extra):
    client = setup(monkeypatch, face=20, types=types)
    prompt = attack(client)["prompt"]
    response = answer(client, prompt, "divineSmite-2")
    assert response.is_success, response.text
    assert response.json()["resolution"]["targetHp"]["current"] == 100 - 2 * (1 + 3 + extra)
    assert left(ResourceId.PALADINS_SMITE) == 1
    assert left(ResourceId.SECOND_LEVEL_SPELL_SLOTS) == 1
    assert not slot_allowed()


def test_prior_slot_allows_free_unarmed(monkeypatch):
    client = setup(monkeypatch, level=2, prepared=True)
    live().encounter = record_interaction_usage(live().encounter, ACTOR, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN)
    prompt = attack(client, "unarmedStrike")["prompt"]
    assert [o["id"] for o in prompt["choiceOptions"]] == ["divineSmite-free", "skip"]
    assert answer(client, prompt, "divineSmite-1").status_code == 409
    result = answer(client, prompt, "divineSmite-free").json()["resolution"]
    assert result["targetHp"]["current"] == 97
    assert not slot_allowed()


@pytest.mark.parametrize("kwargs", [dict(face=1), dict(ranged=True), dict(level=1)])
def test_no_trigger(monkeypatch, kwargs):
    assert "prompt" not in attack(setup(monkeypatch, **kwargs))


def test_manual_preparation_and_skip(monkeypatch):
    client = setup(monkeypatch, level=1, prepared=True)
    prompt = attack(client)["prompt"]
    assert [o["id"] for o in prompt["choiceOptions"]] == ["divineSmite-1", "skip"]
    assert answer(client, prompt, "skip", "player-2").status_code == 403
    assert answer(client, prompt, "divineSmite-free").status_code == 409
    assert client.delete(BASE + "/encounter?playerKey=dm").status_code == 409
    assert answer(client, prompt, "skip").json()["resolution"]["targetHp"]["current"] == 99
    assert not answer(client, prompt, "divineSmite-1").is_success
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 2
    assert slot_allowed()


@pytest.mark.parametrize("payment", ["free", "1"])
def test_counterspell_preserves_original_hit(monkeypatch, payment):
    client = setup(monkeypatch, counter=True)
    prompt = attack(client)["prompt"]
    assert answer(client, prompt, "divineSmite-" + payment).is_success
    interrupt, = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"]
    result = answer(client, interrupt, "3-15", "player-2")
    assert result.is_success, result.text
    assert result.json()["resolution"]["targetHp"]["current"] == 99
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 4
    assert left(ResourceId.PALADINS_SMITE) == int(payment != "free")
    assert slot_allowed()
    assert not live().pending_resolution_prompts


def test_legacy_preparation_still_pays_for_slot(monkeypatch):
    client = setup(monkeypatch, level=1, prepared=True)
    url = BASE + "/sheet/player-1/spells/divineSmite/rolls/damage?playerKey=player-1"
    assert client.post(url).status_code == 409
    prompt = attack(client)["prompt"]
    assert answer(client, prompt, "divineSmite-1").is_success
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 1
    assert not slot_allowed()


def test_stale_hit_cannot_lock_room(monkeypatch):
    client = setup(monkeypatch)
    prompt = attack(client)["prompt"]
    assert answer(client, {"id": "other"}, "skip").status_code == 409
    live().hit_points["player-2"] = 89
    assert answer(client, prompt, "divineSmite-free").status_code == 409
    assert not live().pending_resolution_prompts and not live().pending_effect_executions
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert left(ResourceId.PALADINS_SMITE) == 1


def test_bonus_action_window(monkeypatch):
    client = setup(monkeypatch)
    assert not list(hit_spell_choices(sheet(), replace(live().encounter, currentIndex=1)))
    prompt = attack(client)["prompt"]
    assert answer(client, prompt, "divineSmite-free").is_success
    assert not list(hit_spell_choices(sheet(), live().encounter))


@pytest.mark.parametrize("ranged", [True, False])
def test_thrown_weapon_category(monkeypatch, ranged):
    client = setup(monkeypatch, ranged=ranged)
    attacks = live().party.members[0].sheet.attacks
    attacks[0] = replace(attacks[0], attackType=AttackActionType.THROWN_WEAPON, attackRange=AttackRangeType.RANGED)
    assert ("prompt" in attack(client)) == (not ranged)
