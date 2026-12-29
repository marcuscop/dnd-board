"""SRD 5.2.1 pp. 110, 118, 182. Opening choices, remote attacks and fear."""
import json
import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityType, CharacterClassLevel, ClassType, ConditionType, SpellId, enum_key,
    condition_outgoing_attack_disadvantage_conditions, condition_ability_check_disadvantage_conditions,
    condition_saving_throw_disadvantage_conditions,
)
from dnd_board.rules.spells import wizard_spell_entry, druid_spell_entry
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_first_aid import A, B, hp
from test_repeated_attacks import THIRD, slots, state, use, cast
from test_unarmed_actions import BASE, client, party, room, sheet

SWORD, FEY = SpellId.MORDENKAINEN_S_SWORD, SpellId.CONJURE_FEY
FEAR = ConditionType.FRIGHTENED


def prepare(spell):
    from dataclasses import replace
    hero = room().party.members[0]
    hero.abilityScores = replace(hero.abilityScores, intelligence=16, wisdom=14)
    member = hero.sheet
    member.classes = [CharacterClassLevel(ClassType.DRUID if spell == FEY else ClassType.WIZARD, 17)]
    member.spells = [(druid_spell_entry if spell == FEY else wizard_spell_entry)(spell)]
    server.save_room_to_disk(room())


def opening(spell, level=7, target=B, **kwargs):
    return use("open", castKey=enum_key(spell), spellSlotLevel=level,
               targets=json.dumps([target] if target else []), **kwargs)


@pytest.mark.parametrize("spell,level,dice,rounds", [(SWORD, 7, 4, 10), (SWORD, 9, 4, 10),
                                                       (FEY, 6, 3, 100), (FEY, 8, 5, 100)])
def test_remote(monkeypatch, party, spell, level, dice, rounds):
    prepare(spell)
    start()
    before = slots(level)
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    checkpoint(monkeypatch, room(), lambda: opening(spell, level))
    assert state().remaining == rounds and state().level == level
    assert room().hit_points[B] == 30 - dice * 2 - (2 if spell == FEY else 3)
    assert slots(level) == before - 1
    assert use().status_code == 409
    assert advance().is_success and advance().is_success
    assert state().remaining == rounds - 1
    assert use("move").status_code == 409
    assert use(confirmed=False).status_code == 409
    monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 2)
    checkpoint(monkeypatch, room(), lambda: use(target=THIRD))
    assert room().hit_points[THIRD] == 30 - dice * 4 - (2 if spell == FEY else 3)
    assert slots(level) == before - 1 and use().status_code == 409
    assert bool(sheet(3).feyFearSources) == (spell == FEY)


def sight(visible, player="dm", **kwargs):
    params = dict(playerKey=player, targetSheetId=B, visible=visible,
                  startedAt=state().startedAt, revision=state().revision)
    return client.post(FIRST + "/fey-sight", params=params | kwargs)


def test_fear(monkeypatch, party):
    prepare(FEY)
    start()
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    assert opening(FEY).is_success
    from dnd_board.application.encounter_service import _initiative_sources
    assert sheet(2).feyFearSources == {A: True}
    assert FEAR in _initiative_sources(sheet(), False)[1]
    passive = sheet().passiveChecks["perception"]
    assert FEAR in condition_outgoing_attack_disadvantage_conditions(sheet(2))
    assert FEAR in condition_ability_check_disadvantage_conditions(sheet(2), AbilityType.STRENGTH)
    assert FEAR not in condition_saving_throw_disadvantage_conditions(sheet(2), AbilityType.STRENGTH)
    assert sight(False, A).status_code == 403
    assert sight(True, expire=True).status_code == 409
    checkpoint(monkeypatch, room(), lambda: sight(False))
    assert len([e for e in room().events if "both sources out of sight" in e.summary and e.actor == "dm"]) == 1
    assert sight(True, revision=0).status_code == 409
    assert sheet(2).feyFearSources == {A: False}
    assert FEAR not in _initiative_sources(sheet(), False)[1]
    assert sheet().passiveChecks["perception"] == passive + 5
    assert FEAR not in condition_outgoing_attack_disadvantage_conditions(sheet(2))
    assert FEAR not in condition_ability_check_disadvantage_conditions(sheet(2), AbilityType.STRENGTH)
    assert sight(True).is_success
    assert advance().is_success and sheet(2).feyFearSources
    checkpoint(monkeypatch, room(), advance)
    assert not sheet(2).feyFearSources and state()


@pytest.mark.parametrize("spell", [FEY, SWORD])
def test_opening_choices(monkeypatch, party, spell):
    prepare(spell)
    before = slots(7)
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("unexpected roll"))
    assert opening(spell, target=None).status_code == 409
    assert opening(spell, confirmed=False).status_code == 409
    assert opening(spell, level=5).status_code == 400
    assert cast(spell, level=7).status_code == 409
    assert slots(7) == before and not state()
    def place():
        return use("place", castKey=enum_key(spell), spellSlotLevel=7)
    if spell == SWORD:
        assert place().status_code == 409 and slots(7) == before
    else:
        checkpoint(monkeypatch, room(), place)
        assert slots(7) == before - 1 and state().level == 7 and not sheet().feyFearSources


@pytest.mark.parametrize("spell", [FEY, SWORD])
def test_knockout_review(monkeypatch, party, spell):
    from test_knockout import choose
    prepare(spell)
    assert hp(1).is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    before = slots(7)
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("premature roll"))
        proposal = opening(spell, target=THIRD).json()["proposal"]
    assert ("250 GP" if spell == SWORD else "unoccupied") in proposal["label"]
    assert slots(7) == before and not state()
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 3)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).is_success
    assert room().pending_save.public()["knockout"]
    checkpoint(monkeypatch, room(), choose)
    assert B in room().knockouts and slots(7) == before - 1
    assert bool(sheet().feyFearSources) == (spell == FEY)
    assert not sheet(3).feyFearSources
    assert use("end").is_success and not sheet().feyFearSources


@pytest.mark.parametrize("case", ["miss", "immune", "separate", "replacement", "incapacitated"])
def test_fear_exceptions(monkeypatch, party, case):
    prepare(FEY)
    if case in ("immune", "separate"):
        assert condition("heroism" if case == "immune" else "frightened", actor=2).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1 if case == "miss" else 15 if b == 20 else 2)
    assert opening(FEY).is_success
    assert bool(sheet().feyFearSources) == (case not in ("miss", "immune"))
    if case == "replacement":
        assert use("place", castKey="conjureFey", spellSlotLevel=6).is_success
    elif case == "incapacitated":
        assert condition("incapacitated").is_success
    else:
        assert use("end").is_success
    assert not sheet().feyFearSources
    assert (FEAR in sheet().conditions) == (case == "separate")


@pytest.mark.parametrize("spell", [FEY, SWORD])
def test_damage_immunity_and_repeat_knockout(monkeypatch, party, spell):
    from dnd_board.character_sheet import DamageType
    from test_knockout import choose
    prepare(spell)
    room().damage_immunities[B] = [DamageType.PSYCHIC if spell == FEY else DamageType.FORCE]
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    assert opening(spell).is_success and sheet().hp.current == 30
    assert bool(sheet().feyFearSources) == (spell == FEY)
    assert hp(1, THIRD).is_success and use(target=THIRD).is_success
    assert room().pending_save.public()["knockout"]
    checkpoint(monkeypatch, room(), choose)
    assert sheet(3).knockoutResting and bool(sheet(3).feyFearSources) == (spell == FEY)


@pytest.mark.parametrize("spell", [FEY, SWORD])
def test_counterspell(monkeypatch, party, spell):
    prepare(spell)
    other = room().party.members[1].sheet
    other.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
    other.spells = [wizard_spell_entry(SpellId.COUNTERSPELL)]
    server.save_room_to_disk(room())
    start()
    before = slots(7)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert opening(spell).json()["awaitingReaction"] and not state()
    prompt, = room().pending_resolution_prompts.values()
    path = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert slots(7) == before and not state() and not sheet().feyFearSources


@pytest.mark.parametrize("immunity", ["heroism", "calmEmotionsImmunity", "casting"])
def test_suppression_and_manual_expiry(monkeypatch, party, immunity):
    from test_heroism import HERO, BARD
    prepare(FEY)
    other = room().party.members[2].sheet
    other.classes, other.spells = [BARD], [HERO]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    assert opening(FEY).is_success and sheet().feyFearSources
    path = BASE + "/sheet/" + THIRD + "/protection/"
    if immunity == "casting":
        assert client.post(path + "cast", params=dict(playerKey=THIRD, castKey="heroism",
                                                     confirmed=True, spellSlotLevel=1), json=[B]).is_success
    else:
        assert condition(immunity, actor=2).is_success
    assert state().feyFear and not sheet().feyFearSources
    assert FEAR not in condition_outgoing_attack_disadvantage_conditions(sheet())
    if immunity == "casting":
        stamp = room().active_concentrations[THIRD].protection.startedAt
        assert client.post(path + "end", params=dict(playerKey=THIRD, startedAt=stamp)).is_success
    else:
        assert condition(immunity, False, actor=2).is_success
    assert FEAR in condition_outgoing_attack_disadvantage_conditions(sheet())
    checkpoint(monkeypatch, room(), lambda: sight(True, expire=True))
    assert state() and not sheet().feyFearSources


def test_ambiguous_legacy(monkeypatch, party):
    from dataclasses import replace
    from dnd_board.character_sheet import SpellStatus
    prepare(FEY)
    config = room().party.members[0].sheet
    config.classes.append(CharacterClassLevel(ClassType.WIZARD, 1))
    config.spells = [replace(config.spells[0], status=SpellStatus())]
    server.save_room_to_disk(room())
    server.rooms.clear()
    before = slots(7)
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("ambiguous roll"))
    assert opening(FEY).status_code == 409
    assert slots(7) == before and not state()


@pytest.mark.parametrize("close", [False, True])
@pytest.mark.parametrize("spell", [SWORD, FEY])
def test_caster_distance(monkeypatch, party, close, spell):
    prepare(spell)
    assert condition("prone", actor=2).is_success
    proposal = opening(spell).json()["proposal"]
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(approve, json={}).status_code == 409 and not state()
    faces = iter([1, 15] if close else [15, 1])
    monkeypatch.setattr("random.randint", lambda a, b: next(faces) if b == 20 else 1)
    assert client.post(approve, json={"withinFiveFeet": close}).is_success
    assert (room().hit_points.get(B, 30) < 30) == close
