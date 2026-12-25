"""SRD 5.2.1 pp. 15–18, 115, 162, 165, 171. The attack determines eligibility."""
import json
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityType, AttackRangeType, CharacterClassLevel, ClassType, ConditionType as C,
    DamageType, DiceType, RollResolutionMode, SpellId, build_attack_roll_payload, enum_key,
)
from dnd_board.rules.shared.effects import (
    ApplyEffect, AttackRoll, AttackRollEffect, AttackRollType, DamageEffect, DiceAmount,
    FixedAmount, HealingEffect, SequenceEffect,
)
from dnd_board.rules.spells import wizard_spell_entry, cleric_spell_entry
from test_cast_payment import checkpoint
from test_dodge import FIRST, start, turn
from test_first_aid import A, B, hp
from test_knockout import choose
from test_unarmed_actions import BASE, client, party, room, sheet


@pytest.fixture(autouse=True)
def prepare(monkeypatch, party):
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else min(4, b))
    assert hp(1).is_success


def prepare_spell(spell):
    cleric = spell in (SpellId.SPIRITUAL_WEAPON, SpellId.INFLICT_WOUNDS)
    member = room().party.members[0].sheet
    member.classes = [CharacterClassLevel(ClassType.CLERIC if cleric else ClassType.WIZARD, 5)]
    member.spells = [(cleric_spell_entry if cleric else wizard_spell_entry)(spell)]
    server.save_room_to_disk(room())


def cast(spell, target=B):
    params = dict(playerKey=A)
    if target:
        params["targets"] = json.dumps([target])
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST + "/spells/" + enum_key(spell) + "/rolls/damage", params=params)


def drop(key, close=False):
    return client.post(BASE + "/rolls/" + key + "/resolve", params=dict(
        playerKey="dm", targetSheetId=B, withinFiveFeet=close))


@pytest.mark.parametrize("spell", [SpellId.SHOCKING_GRASP, SpellId.CHILL_TOUCH, SpellId.SPIRITUAL_WEAPON, SpellId.VAMPIRIC_TOUCH])
@pytest.mark.parametrize("accept", [False, True])
def test_direct(monkeypatch, spell, accept):
    prepare_spell(spell)
    assert hp(10, A).is_success
    start()
    saved = server.save_path(room().id).read_bytes()
    response = cast(spell)
    assert response.is_success, response.text
    assert response.json()["roll"]["attackRange"] == "melee"
    choice = room().pending_save.public()
    assert choice["knockout"] and choice["sheetId"] == A
    assert saved == server.save_path(room().id).read_bytes() and room().hit_points[B] == 1
    assert choose(actor=B).status_code == 403
    checkpoint(monkeypatch, room(), lambda: choose(accept))
    assert room().hit_points[B] == int(accept)
    assert (B in room().knockouts) == accept and bool(sheet().deathSaves) != accept
    assert C.UNCONSCIOUS in sheet().conditions and (C.PRONE in sheet().conditions) == accept
    if spell == SpellId.VAMPIRIC_TOUCH:
        assert room().hit_points[A] == 16


@pytest.mark.parametrize("spell", [SpellId.FIRE_BOLT, SpellId.INFLICT_WOUNDS])
def test_exclusions(monkeypatch, spell):
    prepare_spell(spell)
    if spell == SpellId.INFLICT_WOUNDS:
        monkeypatch.setattr("random.randint", lambda a, b: 1 if b == 20 else 4)
    roll = cast(spell, None).json()["roll"]
    if spell == SpellId.FIRE_BOLT:
        assert roll["attackRange"] == "ranged"
    checkpoint(monkeypatch, room(), lambda: drop(roll["id"], True))
    assert not room().knockouts and room().hit_points[B] == 0 and sheet().deathSaves


def nested(*effects):
    actor = sheet(1)
    trigger = replace(build_attack_roll_payload(actor, A, actor.attacks[0]),
                      resolution=RollResolutionMode.NONE, dice=[], die="", total=0,
                      pendingEffect=SequenceEffect(list(effects)))
    room().pending_rolls[server.roll_queue_key(trigger)] = trigger
    return trigger.id


def strike(kind=AttackRangeType.MELEE):
    return AttackRollEffect(AttackRoll(AttackRollType.SPELL, AbilityType.INTELLIGENCE, kind),
                            onHit=ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D4), DamageType.FORCE)))


@pytest.mark.parametrize("path", ["repeat", "ranged", "independent", "heal", "single"])
def test_ordered(monkeypatch, path):
    follow = {
        "repeat": [strike()], "ranged": [strike(AttackRangeType.RANGED)],
        "independent": [ApplyEffect(DamageEffect(FixedAmount(2), DamageType.FIRE))],
        "heal": [ApplyEffect(HealingEffect(FixedAmount(2)))], "single": [],
    }[path]
    saved = server.save_path(room().id).read_bytes()
    assert drop(nested(strike(), *follow)).is_success
    assert room().pending_save and not room().knockouts
    if path == "repeat":
        first = room().pending_save.id
        assert choose().is_success and room().pending_save.id != first
        assert saved == server.save_path(room().id).read_bytes()
    checkpoint(monkeypatch, room(), choose)
    if path == "heal":
        assert not room().knockouts and room().hit_points[B] == 3 and sheet().conditions == [C.PRONE]
    elif path in ("ranged", "independent"):
        assert sheet().knockoutResting is False and room().hit_points[B] == 0 and sheet().deathSaves
    else:
        assert sheet().knockoutResting and room().hit_points[B] == 1 and not sheet().deathSaves


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy):
    prepare_spell(SpellId.VAMPIRIC_TOUCH)
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    original = server.save_path(room().id).read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("rolled before approval"))
        proposal = cast(SpellId.VAMPIRIC_TOUCH, "player-3").json()["proposal"]
    assert not room().pending_save and not room().active_concentrations
    url = BASE + "/proposals/" + proposal["id"] + "/approve"
    assert client.post(url + "?playerKey=" + A, json={}).status_code == 403
    assert client.post(url + "?playerKey=dm", json={"targets": [B]}).is_success
    assert server.save_path(room().id).read_bytes() == original
    assert "Hero2" in room().pending_save.public()["label"]
    checkpoint(monkeypatch, room(), choose)
    assert sheet().knockoutResting and not sheet(3).knockoutResting
    assert room().active_concentrations[A].spellId == SpellId.VAMPIRIC_TOUCH


@pytest.mark.parametrize("current", [6, 7])
def test_defense(monkeypatch, current):
    prepare_spell(SpellId.VAMPIRIC_TOUCH)
    room().party.members[1].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 5)]
    assert hp(current).is_success and hp(10, A).is_success
    roll = cast(SpellId.VAMPIRIC_TOUCH, None).json()["roll"]
    prompt = drop(roll["id"]).json()["prompt"]
    assert prompt["label"] == "Uncanny Dodge" and not room().pending_save
    url = BASE + "/resolution-prompts/" + prompt["id"] + "/respond?playerKey=player-2&use=true"
    if current == 6:
        assert client.post(url).is_success and room().pending_save
        checkpoint(monkeypatch, room(), choose)
    else:
        checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert bool(room().knockouts) == (current == 6)
    assert room().hit_points[B] == 1 and room().hit_points[A] == 13


@pytest.mark.parametrize("kind", ["save", "ranged", "unknown", "miss", "absorbed", "zero"])
def test_nested_denials(monkeypatch, kind):
    from dnd_board.rules.shared.effects import DifficultyClass, DifficultyClassType, SavingThrow, SavingThrowEffect
    effect = strike()
    if kind == "save":
        save = SavingThrow(AbilityType.DEXTERITY, DifficultyClass(DifficultyClassType.FIXED, fixedValue=25))
        effect = replace(effect, onHit=SavingThrowEffect(save, onFailure=effect.onHit))
    elif kind == "ranged":
        effect = strike(AttackRangeType.RANGED)
    elif kind == "unknown":
        effect = strike(None)
    elif kind == "miss":
        monkeypatch.setattr("random.randint", lambda a, b: 1)
    elif kind == "absorbed":
        room().temporary_hit_points[B] = 4
    else:
        assert hp(0).is_success
    key = nested(effect)
    checkpoint(monkeypatch, room(), lambda: drop(key, True))
    assert not room().knockouts and not room().pending_save
    assert room().hit_points[B] == int(kind in ("miss", "absorbed"))


@pytest.mark.parametrize("face,close", [(15, False), (20, False), (15, True)])
def test_origin(monkeypatch, face, close):
    from test_dodge import condition
    prepare_spell(SpellId.SPIRITUAL_WEAPON)
    assert condition("unconscious", actor=2).is_success
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 4)
    roll = cast(SpellId.SPIRITUAL_WEAPON, None).json()["roll"]
    assert drop(roll["id"], close).is_success
    result = choose(True, "dm").json()["resolution"]
    assert bool(result["roll"].get("criticalHit")) == (close or face == 20)
    assert result["targetHp"]["current"] == 1
    server.rooms.clear()
    assert sheet().knockoutResting and not room().knockouts[B].addedUnconscious


def test_delayed_vampiric_touch_wakes_knocked_out_caster(monkeypatch):
    prepare_spell(SpellId.VAMPIRIC_TOUCH)
    assert hp(1, A).is_success
    roll = cast(SpellId.VAMPIRIC_TOUCH, None).json()["roll"]
    hit = client.post(BASE + "/sheet/" + B + "/rolls/attack", params=dict(
        playerKey=B, attackId="unarmedStrike", targets=json.dumps([A])))
    assert hit.is_success, hit.text
    assert choose(actor=B).is_success
    assert A in room().knockouts
    assert drop(roll["id"]).is_success
    checkpoint(monkeypatch, room(), choose)
    assert room().hit_points[A] > 1
    assert A not in room().knockouts
    assert A not in room().active_concentrations
    assert sheet(1).conditions == [C.PRONE]


def test_immediate_healing_does_not_restore_concentration(monkeypatch):
    from dnd_board.application.room_state import ActiveConcentration

    room().active_concentrations[B] = ActiveConcentration(
        B, SpellId.HUNTER_S_MARK, "Hunter’s Mark", [], markedTargetId=A, markHours=1)
    server.save_room_to_disk(room())
    assert drop(nested(strike(), ApplyEffect(HealingEffect(FixedAmount(3))))).is_success
    checkpoint(monkeypatch, room(), choose)
    assert sheet().conditions == [C.PRONE] and room().hit_points[B] == 4
    assert B not in room().active_concentrations


@pytest.mark.parametrize("accept", [False, True])
def test_self_knockout_cannot_restart_vampiric_touch(monkeypatch, accept):
    prepare_spell(SpellId.VAMPIRIC_TOUCH)
    assert hp(1, A).is_success
    assert cast(SpellId.VAMPIRIC_TOUCH, A).is_success
    checkpoint(monkeypatch, room(), lambda: choose(accept))
    assert room().hit_points[A] == (7 if accept else 6)
    assert C.UNCONSCIOUS not in sheet(1).conditions
    assert A not in room().active_concentrations


@pytest.mark.parametrize("accept", [False, True])
def test_self_hit_cannot_start_spiritual_weapon_while_unconscious(monkeypatch, accept):
    prepare_spell(SpellId.SPIRITUAL_WEAPON)
    assert hp(1, A).is_success
    assert cast(SpellId.SPIRITUAL_WEAPON, A).is_success
    checkpoint(monkeypatch, room(), lambda: choose(accept))
    assert room().hit_points[A] == (1 if accept else 0)
    assert C.UNCONSCIOUS in sheet(1).conditions
    assert A not in room().active_concentrations
