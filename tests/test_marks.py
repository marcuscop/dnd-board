"""Favored Enemy payments and Hunter's Mark across turns, attacks and reloads."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, CharacterClassLevel, ClassType, DiceType,
    PartyManifest, PartyMemberConfig, PartyMemberSheet, SpellId,
)
from dnd_board.rules.spells import wizard_spell_entry
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.encounter import interaction_usage_allowed, record_interaction_usage, UsageScope

BASE = "/api/rooms/mark"
ACTOR = "player-1"
TARGET = "player-2"
PATH = BASE + "/sheet/" + ACTOR


def live():
    return server.get_or_create_room("mark")


def setup(monkeypatch, level=5, *, face=14, counter=False, encounter=True, hp=100):
    room = live()
    room.party = PartyManifest(members=[
        PartyMemberConfig(id=ACTOR, name="Scout", maxHp=40, abilityScores=AbilityScores(10, 10, 10, 10, 16, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.RANGER, level)],
                spells=[wizard_spell_entry(SpellId.FIRE_BOLT), wizard_spell_entry(SpellId.INVISIBILITY)],
                attacks=[AttackAction("blade", "Blade", AbilityType.STRENGTH, 1, DiceType.D6)])),
        PartyMemberConfig(id=TARGET, name="Guard", maxHp=hp, abilityScores=AbilityScores(10, 10, 10, 18, 10, 10),
            sheet=PartyMemberSheet(armorClass=10, classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                spells=[wizard_spell_entry(SpellId.COUNTERSPELL)] if counter else [])),
    ])
    server.save_room_to_disk(room)
    client = TestClient(server.app)
    if encounter:
        order = [dict(participantId=f"player-{i}", initiative=20-i) for i in (1, 2)]
        assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    monkeypatch.setattr("random.randint", lambda low, high: face if high == 20 else 1)
    return client


def sheet():
    return server.token_to_sheet(live().tokens[ACTOR], live().id)


def left(resource=ResourceId.FAVORED_ENEMY):
    return next(r.currentUses for r in sheet().resources if r.resource == resource)


def mark(client, action="cast", target=TARGET, slot=None, player=ACTOR):
    params = dict(playerKey=player, targetSheetId=target, castKey="hunterSMark")
    if live().encounter:
        params["turnId"] = live().encounter.turnId
    if slot is not None:
        params["spellSlotLevel"] = slot
    return client.post(PATH + "/mark/" + action, params=params)


def attack(client, target=TARGET, actor=ACTOR, spell=False, *, knockout=None):
    params = dict(playerKey=actor)
    if live().encounter:
        params["turnId"] = live().encounter.turnId
    if spell:
        path = "/spells/fireBolt/rolls/damage"
    else:
        path = "/rolls/attack"
        params["attackId"] = "blade" if actor == ACTOR else "unarmedStrike"
    response = client.post(BASE + "/sheet/" + actor + path, params=params)
    assert response.is_success, response.text
    key = response.json()["roll"]["id"]
    result = client.post(f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId={target}")
    assert result.is_success, result.text
    if knockout is not None:
        choice = result.json()["saveChoice"]
        assert choice["knockout"] and choice["sheetId"] == actor
        assert not sheet().activeConcentration.canMoveMark
        result = client.post(BASE + "/save-choices/" + choice["id"], params=dict(playerKey=actor, knockout=knockout))
        assert result.is_success, result.text
    return result.json()["resolution"]


def slot_allowed():
    return interaction_usage_allowed(live().encounter, ACTOR, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN)


def test_free_mark_and_critical_hit(monkeypatch):
    client = setup(monkeypatch, face=20)
    result = mark(client)
    assert result.is_success, result.text
    assert slot_allowed() and left() == 2
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 4
    assert mark(client).status_code == 409
    server.rooms.clear()
    assert sheet().activeConcentration.markedTargetId == TARGET
    assert left() == 2
    resolution = attack(client)
    assert resolution["targetHp"]["current"] == 96
    assert "Hunter’s Mark" in resolution["outcome"]


@pytest.mark.parametrize("slot,hours", [(1, 1), (2, 1), (3, 8), (4, 8), (5, 24)])
def test_paid_cast(monkeypatch, slot, hours):
    client = setup(monkeypatch, 17)
    before = next(r.currentUses for r in sheet().resources if r.spellSlotLevel == slot)
    result = mark(client, slot=slot)
    assert result.is_success, result.text
    assert not slot_allowed() and left() == 6
    assert next(r.currentUses for r in sheet().resources if r.spellSlotLevel == slot) == before - 1
    assert sheet().activeConcentration.markHours == hours


def test_prior_slot_and_recovery(monkeypatch):
    client = setup(monkeypatch, 1)
    live().encounter = record_interaction_usage(live().encounter, ACTOR, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN)
    assert mark(client, slot=1).status_code == 409
    assert mark(client).is_success and left() == 1 and not slot_allowed()
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert mark(client).is_success and left() == 0
    assert mark(client).status_code == 409
    assert sheet().activeConcentration.markedTargetId == TARGET
    for rest, expected in (("short", 0), ("long", 2)):
        assert client.post(BASE + f"/sheet/rest?playerKey=dm&rest={rest}").is_success
        assert left() == expected
        assert sheet().activeConcentration is None


@pytest.mark.parametrize("hp", [1, 2])
def test_knockout_does_not_unlock_transfer(monkeypatch, hp):
    # Lethal on either the weapon component or the extra mark damage.
    client = setup(monkeypatch, hp=hp)
    assert mark(client).is_success
    assert attack(client, knockout=True)["targetHp"]["current"] == 1
    server.rooms.clear()
    assert not sheet().activeConcentration.canMoveMark
    assert live().knockouts[TARGET].resting


def test_transfer_after_zero(monkeypatch):
    client = setup(monkeypatch, 9, hp=2)
    assert mark(client, slot=3).is_success
    assert attack(client, knockout=False)["targetHp"]["current"] == 0
    assert mark(client, "move", ACTOR).status_code == 409
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    server.rooms.clear()
    assert sheet().activeConcentration.canMoveMark
    assert mark(client, "move", ACTOR).is_success
    assert sheet().activeConcentration.markedTargetId == ACTOR
    assert sheet().activeConcentration.markHours == 8
    assert left() == 4 and left(ResourceId.THIRD_LEVEL_SPELL_SLOTS) == 1
    assert mark(client, "move", TARGET).status_code == 409
    assert mark(client, "end").is_success
    assert sheet().activeConcentration is None


def test_interrupt(monkeypatch):
    client = setup(monkeypatch, counter=True)
    assert mark(client).json()["awaitingReaction"]
    prompt, = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"]
    result = client.post(f"{BASE}/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true&choice=3-15")
    assert result.is_success, result.text
    assert left() == 2 and slot_allowed()
    assert not sheet().activeConcentration


def test_target_ownership_and_standalone_roll(monkeypatch):
    client = setup(monkeypatch, encounter=False)
    assert mark(client, player=TARGET).status_code == 403
    assert mark(client, target="missing").status_code == 404
    assert mark(client, slot=3).status_code == 400
    assert client.post(PATH + "/spells/hunterSMark/rolls/damage?playerKey=player-1").status_code == 409
    assert left() == 3
    assert mark(client).is_success
    assert mark(client, "move", ACTOR).status_code == 409
    assert "Hunter’s Mark" not in attack(client, ACTOR, TARGET)["outcome"]
    assert "Hunter’s Mark" not in attack(client, ACTOR)["outcome"]


def test_repeat_and_spell_attacks(monkeypatch):
    client = setup(monkeypatch, encounter=False)
    assert mark(client).is_success
    assert attack(client)["targetHp"]["current"] == 98
    assert attack(client, spell=True)["targetHp"]["current"] == 95
    assert left() == 2
    assert mark(client, "end").is_success
    assert attack(client)["targetHp"]["current"] == 94


def test_miss(monkeypatch):
    client = setup(monkeypatch, face=1)
    assert mark(client).is_success
    assert "Hunter’s Mark" not in attack(client)["outcome"]


@pytest.mark.parametrize("level,stays", [(12, False), (13, True)])
def test_relentless_hunter(monkeypatch, level, stays):
    client = setup(monkeypatch, level, encounter=False)
    assert left() == (5 if stays else 4)
    assert mark(client).is_success
    # Hit AC 10 with proficiency, then fail DC 10 without proficiency.
    monkeypatch.setattr("random.randint", lambda low, high: 9 if high == 20 else 1)
    assert attack(client, ACTOR, TARGET)["targetHp"]["current"] == 39
    assert bool(sheet().activeConcentration) is stays


def test_foe_slayer_and_rest_clock(monkeypatch):
    client = setup(monkeypatch, 20, encounter=False)
    assert mark(client, slot=3).is_success
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=short").is_success
    server.rooms.clear()
    assert sheet().activeConcentration.markHours == 7
    monkeypatch.setattr("random.randint", lambda low, high: 14 if high == 20 else high)
    assert attack(client)["targetHp"]["current"] == 84


def test_new_concentration_ends_mark_at_declaration(monkeypatch):
    client = setup(monkeypatch, encounter=False)
    assert mark(client).is_success
    response = client.post(PATH + "/spells/invisibility/rolls/effect?playerKey=player-1&spellSlotLevel=2")
    assert response.is_success
    assert not sheet().activeConcentration


def test_hp_correction_rollback_and_incapacitation(monkeypatch):
    client = setup(monkeypatch, 13, encounter=False)
    assert mark(client).is_success
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError("disk unavailable")
        patch.setattr(server, "write_room_save", fail)
        for who in (ACTOR, TARGET):
            result = client.post(BASE + f"/sheet/{who}/hp?playerKey=dm", json={"current": 0})
            assert result.status_code == 503
            assert not sheet().activeConcentration.canMoveMark
    assert client.post(PATH + "/hp?playerKey=dm", json={"current": 0}).is_success
    server.rooms.clear()
    assert not sheet().activeConcentration


def test_move_on_later_turn_consumes_only_bonus_action(monkeypatch):
    client = setup(monkeypatch, hp=2)
    assert mark(client).is_success
    assert attack(client, knockout=False)["targetHp"]["current"] == 0
    for _ in range(2):
        assert client.post(BASE + "/encounter/advance",
                           params={"playerKey": "dm", "turnId": live().encounter.turnId}).is_success
    assert mark(client, "move", ACTOR).is_success
    assert slot_allowed() and left() == 2
    assert mark(client, slot=1).status_code == 409
    assert sheet().activeConcentration.markedTargetId == ACTOR


def test_ranger_grant_table_and_duplicate_preparation():
    from dnd_board.rules.half_casters import half_caster_grants
    from dnd_board.rules.spells import ranger_spell_entry

    for level, uses in enumerate([2] * 4 + [3] * 4 + [4] * 4 + [5] * 4 + [6] * 4, 1):
        spells, resources = half_caster_grants(
            [CharacterClassLevel(ClassType.RANGER, level)], [ranger_spell_entry(SpellId.HUNTER_S_MARK)],
        )
        spell, = spells
        assert spell.id == SpellId.HUNTER_S_MARK and spell.resourceId == ResourceId.FAVORED_ENEMY
        assert next(r.maxUses for r in resources if r.resource == ResourceId.FAVORED_ENEMY) == uses
