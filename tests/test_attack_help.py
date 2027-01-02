"""Help by distracting an enemy, SRD 5.2.1 pp. 182–183."""
import json
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, SpellId
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, turn
from test_unarmed_actions import BASE, client, party, room, sheet

A, B, C = ("player-1", "player-2", "player-3")
ACTOR = BASE + "/sheet/" + B
ENEMY = BASE + "/sheet/" + C
ROSTER = [*ORDER, dict(participantId=C, initiative=17)]


@pytest.fixture(autouse=True)
def setup(party):
    for member in room().party.members:
        for item in member.sheet.equipment:
            item.inventoryManaged = True
    server.save_room_to_disk(room())
    assert client.post(ENCOUNTER + "?playerKey=dm", json=ROSTER).is_success


def grants(helper=A):
    return participant_state(room().encounter, helper).attackHelp


def distract(key=A, stamp=None, **changes):
    return client.post(FIRST + "/help", params=dict(playerKey=key, turnId=stamp or turn()),
                       json=dict(enemy=C, allies=[B], withinFiveFeet=True) | changes)


def correct(key="dm", allies=(B,)):
    return client.post(FIRST + "/help/" + grants()[0].id + "/allies",
                       params=dict(playerKey=key, turnId=turn()), json=dict(allies=allies))


def attack(target=None, actor=B, path="rolls/attack"):
    params = dict(playerKey=actor, turnId=turn())
    if path == "rolls/attack":
        params["attackId"] = "club"
    if target:
        params["targets"] = json.dumps([target])
    return client.post(BASE + "/sheet/" + actor + "/" + path, params=params)


def drop(card, target=C, **params):
    return client.post(BASE + "/rolls/" + card + "/resolve", params=dict(playerKey="dm", targetSheetId=target, **params))


def assert_help(roll, count=2):
    assert len(roll["dice"]) == count and roll["d20Advantage"]
    assert sum(m["source"] == "Help" for m in roll["modifierBreakdown"]) == 1
    assert not grants()


def test_payment_and_membership():
    assert distract(key=B).status_code == 403
    assert distract(stamp="old").status_code == 409
    for change in (dict(enemy=A), dict(enemy="hidden"), dict(withinFiveFeet=False), dict(allies=[A]),
                   dict(allies=[C]), dict(allies=[B, B]), dict(allies=["hidden"]), dict(skill="athletics")):
        assert distract(**change).status_code in (400, 409, 422)
    assert condition("incapacitated").is_success and distract().status_code == 400
    assert condition("incapacitated", False).is_success and not grants()
    history = list(room().roll_history)
    assert distract().is_success and room().roll_history == history
    assert distract().status_code == 409
    assert correct(key=A).status_code == 403
    assert correct(allies=[C]).status_code == 409
    assert len(grants()) == 1
    assert advance().is_success and distract().status_code == 409


@pytest.mark.parametrize("policy", ["adjudication", "approval"])
def test_review(monkeypatch, policy):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = distract().json()["proposal"]
    assert all(t in proposal["label"] for t in ("Hero3", "5 feet", "Hero2")) and not grants()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).status_code == 400
    assert condition("stunned").is_success
    assert client.post(url, json={}).status_code == 400 and not grants()
    assert condition("stunned", False).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert len(grants()) == 1


def test_drag_and_miss(monkeypatch):
    assert distract().is_success and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    card = attack().json()["roll"]["id"]
    assert drop(card, A, preserveRoll=True).is_success and grants()
    result = drop(card).json()["resolution"]
    assert result["targetHp"]["current"] == 30
    assert_help(result["roll"])
    server.rooms.clear()
    assert not grants()
    next_roll = drop(attack().json()["roll"]["id"]).json()["resolution"]["roll"]
    assert len(next_roll["dice"]) == 1


def test_older_card():
    from dnd_board.character_sheet import build_attack_roll_payload
    actor = sheet(2)
    old = build_attack_roll_payload(actor, B, actor.attacks[0])
    room().pending_rolls[server.roll_queue_key(old)] = old
    assert distract().is_success
    assert drop(old.id).is_success and grants()


def test_nonallies():
    assert distract(allies=[]).is_success
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert drop(attack(actor=A).json()["roll"]["id"]).is_success and grants()
    assert advance().is_success
    assert drop(attack().json()["roll"]["id"]).is_success and grants()
    assert correct().is_success
    assert_help(drop(attack().json()["roll"]["id"]).json()["resolution"]["roll"])


@pytest.mark.parametrize("effect,count", [("poisoned", 1), ("invisible", 2)])
def test_stack(effect, count):
    assert distract().is_success
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert distract().is_success and len(grants()) == 2
    assert advance().is_success and condition(effect, actor=2).is_success
    assert_help(drop(attack().json()["roll"]["id"]).json()["resolution"]["roll"], count)


@pytest.mark.parametrize("mode", ["attack", "damage"])
def test_spell(mode):
    actor = room().party.members[1].sheet
    actor.classes = [CharacterClassLevel(ClassType.WIZARD, 3)]
    actor.spells = [wizard_spell_entry(SpellId.FIRE_BOLT)]
    assert distract().is_success and advance().is_success
    card = attack(path="spells/fireBolt/rolls/" + mode).json()["roll"]["id"]
    result = drop(card).json()["resolution"]
    assert_help(result["roll"])


def reaction(**changes):
    data = dict(attacker=B, departure="own", visible=True, leaves=True, confirmed=True, withinFiveFeet=True)
    if "control" not in changes:
        data["attackId"] = "unarmedStrike"
    return client.post(ENEMY + "/opportunity", params=dict(playerKey="dm", turnId=turn()), json=data | changes)


def test_save_only():
    assert distract().is_success and advance().is_success and advance().is_success
    assert reaction(control="prone", sizeAllowed=True).is_success
    assert client.post(BASE + "/save-choices/" + room().pending_save.id + "?playerKey=dm&fail=true").is_success
    assert grants()


@pytest.mark.parametrize("path", ["grant", "correct", "remove", "expire", "direct", "drop", "opportunity", "ready"])
def test_checkpoint(monkeypatch, path):
    if path != "grant":
        assert distract().is_success
    if path in ("direct", "drop", "opportunity", "ready", "expire"):
        assert advance().is_success
    if path == "drop":
        card = attack().json()["roll"]["id"]
    if path == "ready":
        assert client.post(ACTOR + "/ready", params=dict(playerKey=B, turnId=turn()),
                           json=dict(response="attack", trigger="The gate opens", perceivable=True)).is_success
        plan = sheet(2).readied[0].id
    if path in ("opportunity", "ready", "expire"):
        assert advance().is_success and grants()
    attempt = {
        "grant": distract, "correct": lambda: correct(allies=[]), "expire": advance,
        "remove": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER),
        "direct": lambda: attack(C), "drop": lambda: drop(card), "opportunity": reaction,
        "ready": lambda: client.post(ACTOR + "/ready", params=dict(playerKey=B, turnId=turn()),
                                     json=dict(id=plan, finished=True, attack=dict(target=C, confirmed=True,
                                               withinFiveFeet=True, attackId="club"))),
    }[path]
    checkpoint(monkeypatch, room(), attempt)
    if path in ("grant", "correct"):
        assert grants()[0].allies == ((B,) if path == "grant" else ())
    else:
        assert not grants()


def test_nested_attacks(monkeypatch):
    from dnd_board.character_sheet import AbilityType, DamageType, DiceType, RollResolutionMode, build_attack_roll_payload
    from dnd_board.rules.shared.effects import (
        ApplyEffect, AttackRoll, AttackRollEffect, AttackRollType, DamageEffect, DiceAmount, SequenceEffect,
    )

    assert distract().is_success and advance().is_success
    actor = sheet(2)

    def effect():
        return AttackRollEffect(AttackRoll(AttackRollType.SPELL, AbilityType.INTELLIGENCE),
                                onHit=ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D4), DamageType.FIRE)))

    trigger = replace(build_attack_roll_payload(actor, B, actor.attacks[0]),
                      resolution=RollResolutionMode.NONE, dice=[], die="", total=0,
                      pendingEffect=SequenceEffect([effect(), effect()]))
    room().pending_rolls[server.roll_queue_key(trigger)] = trigger
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    first, second = drop(trigger.id).json()["resolution"]["responseRolls"]
    assert_help(first)
    assert len(second["dice"]) == 1


def test_inspiration(monkeypatch):
    assert distract().is_success and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    card = attack().json()["roll"]["id"]
    room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    assert drop(card).is_success and not grants()
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-2&dieIndex=1"
    monkeypatch.setattr("random.randint", lambda a, b: 18 if b == 20 else 2)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not grants() and room().resource_uses[B]["heroicInspiration"] == 0
    assert room().hit_points[C] < 30


@pytest.mark.parametrize("path", ["direct", "card", "opportunity"])
@pytest.mark.parametrize("poisoned", [False, True])
def test_inspiration_at_target(monkeypatch, path, poisoned):
    assert distract().is_success and advance().is_success
    if poisoned:
        assert condition("poisoned", actor=2).is_success
    if path == "opportunity":
        assert advance().is_success
    room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a, b: 2 if b == 20 else 1)
    if path == "card":
        card = attack().json()["roll"]["id"]
        assert not room().pending_inspiration and grants()
        assert drop(card).is_success
    elif path == "direct":
        assert attack(C).is_success
    else:
        assert reaction().is_success
    pending = room().pending_inspiration
    assert pending.roll.dice == ([2] if poisoned else [2, 2])
    assert pending.roll.attackHelp and not grants()
    url = BASE + "/inspiration/" + pending.id + "?playerKey=player-2&dieIndex=" + ("0" if poisoned else "1")
    monkeypatch.setattr("random.randint", lambda a, b: 19 if b == 20 else 1)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert room().hit_points[C] < 30 and room().resource_uses[B]["heroicInspiration"] == 0
    assert not room().pending_inspiration and not grants()


def test_multiple_allies(monkeypatch):
    from copy import deepcopy
    other = deepcopy(room().party.members[1])
    other.id, other.name = "player-4", "Hero4"
    room().party.members.append(other)
    server.save_room_to_disk(room())
    server.rooms.clear()
    roster = [*ORDER, dict(participantId=other.id, initiative=17), dict(participantId=C, initiative=16)]
    assert client.put(ENCOUNTER + "?playerKey=dm", json=roster).is_success
    assert distract(allies=[other.id, B]).is_success and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert_help(drop(attack().json()["roll"]["id"]).json()["resolution"]["roll"])
    assert advance().is_success
    roll = drop(attack(actor=other.id).json()["roll"]["id"]).json()["resolution"]["roll"]
    assert len(roll["dice"]) == 1


def test_correction_before_drop():
    assert distract(allies=[]).is_success and advance().is_success
    room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    card = attack().json()["roll"]["id"]
    assert correct().is_success and drop(card).is_success
    assert room().pending_inspiration.roll.attackHelp
    assert len(room().pending_inspiration.roll.dice) == 2


def test_nearby_enemy_cancels_help(monkeypatch):
    assert distract().is_success and advance().is_success
    room().party.members[1].sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 3)]
    room().party.members[1].sheet.spells = [wizard_spell_entry(SpellId.FIRE_BOLT)]
    server.save_room_to_disk(room())
    card = attack(path="spells/fireBolt/rolls/damage").json()["roll"]["id"]
    active = room()
    checkpoint(monkeypatch, active, lambda: drop(card, nearbyEnemy=C))
    result = active.roll_history[-1].resolution.roll
    assert result.d20Advantage and result.d20Disadvantage and result.die == "d20"
    assert not grants()
