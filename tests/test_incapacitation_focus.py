"""SRD 5.2.1 pp. 59, 179, 184, 186, 189, 191. Effective incapacitation breaks focus."""
import pytest

import test_marks as marks
from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration, ActiveConditionSource
from dnd_board.character_sheet import ConditionType as C, SpellId
from dnd_board.rules.shared.effects import ConditionChangeEffect as Change, ConditionOperation as Op, EffectTarget
from test_cast_payment import checkpoint
from test_dodge import condition
from test_first_aid import A, B
from test_knockout import card
from test_ordered_hp import damage
from test_save_state import damage as damage_case
from test_unarmed_actions import BASE, client, party, room, sheet


TRIGGERS = (C.INCAPACITATED, C.PARALYZED, C.PETRIFIED, C.STUNNED, C.UNCONSCIOUS)


def bless(caster=B):
    targets = [A, B]
    sources = [ActiveConditionSource(key, C.BLESSED, SpellId.BLESS, caster) for key in targets]
    room().active_concentrations[caster] = ActiveConcentration(caster, SpellId.BLESS, "Bless", sources)
    for key in targets:
        room().condition_overrides[key] = [C.BLESSED]
    server.save_room_to_disk(room())


def ended():
    assert not room().active_concentrations
    for i in (1, 2):
        assert C.BLESSED not in sheet(i).conditions


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_manual(monkeypatch, trigger):
    bless()
    name = trigger.name.lower()
    assert client.post(BASE + "/sheet/" + B + "/conditions/" + name + "?playerKey=" + A + "&active=true").status_code == 403
    checkpoint(monkeypatch, room(), lambda: condition(name, actor=2))
    ended()
    assert trigger in sheet().conditions
    assert condition(name, False, actor=2).is_success
    server.rooms.clear()
    ended()


@pytest.mark.parametrize("trigger", TRIGGERS)
@pytest.mark.parametrize("caster", [A, B])
def test_transient(monkeypatch, trigger, caster):
    bless(caster)
    target = EffectTarget.SOURCE if caster == A else EffectTarget.TARGET
    effects = [Change(trigger, Op.ADD, target), Change(trigger, Op.REMOVE, target)]
    if caster == B:
        effects.append(damage(1))
    checkpoint(monkeypatch, room(), card(*effects))
    assert trigger not in sheet(1 if caster == A else 2).conditions
    ended()


def test_source_only(monkeypatch):
    bless(A)
    from dnd_board.character_sheet import ConditionDuration
    from dnd_board.rules.shared.effects import EffectDuration, EffectDurationType

    assert condition("stunned", actor=2).is_success
    duration = EffectDuration(EffectDurationType.UNTIL_SHORT_REST)
    resolve = card(Change(C.STUNNED, Op.ADD, EffectTarget.SOURCE, duration))

    def attempt():
        response = resolve()
        if response.is_success:
            result = response.json()["resolution"]
            assert "Bless ends" in result["outcome"] and "blessed" not in result["targetConditions"]
        return response

    checkpoint(monkeypatch, room(), attempt)
    assert C.STUNNED in sheet(1).conditions
    assert room().condition_durations[A][C.STUNNED] == ConditionDuration.UNTIL_SHORT_REST
    assert room().condition_durations[B][C.STUNNED] == ConditionDuration.MANUAL
    from test_knockout import rest
    assert rest().is_success
    assert C.STUNNED not in sheet(1).conditions and C.STUNNED in sheet().conditions
    ended()


@pytest.mark.parametrize("trigger", TRIGGERS)
@pytest.mark.parametrize("immune", [False, True])
def test_blocked(monkeypatch, trigger, immune):
    if immune:
        room().party.members[1].sheet.conditionImmunities = [trigger]
    else:
        room().suppressed_conditions[B] = [trigger]
    bless()
    checkpoint(monkeypatch, room(), lambda: condition(trigger.name.lower(), actor=2))
    assert B in room().active_concentrations
    checkpoint(monkeypatch, room(), card(Change(C.PRONE, Op.ADD)))
    assert B in room().active_concentrations and C.BLESSED in sheet(1).conditions


@pytest.mark.parametrize("other", ["prone", "restrained", "charmed", "frightened", "banished"])
def test_distinct(other):
    bless()
    assert condition(other, actor=2).is_success
    server.rooms.clear()
    assert B in room().active_concentrations


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_legacy(trigger):
    bless()
    room().condition_overrides[B].append(trigger)
    server.write_room_save(room(), server.save_path(room().id))
    server.rooms.clear()
    ended()
    assert trigger in sheet().conditions


def test_relentless(monkeypatch):
    api = marks.setup(monkeypatch, 13, encounter=False)
    assert marks.mark(api).is_success
    checkpoint(monkeypatch, marks.live(), lambda: api.post(marks.PATH + "/conditions/stunned?playerKey=dm&active=true"))
    assert not marks.live().active_concentrations and marks.left() == 4


def test_ritual(monkeypatch):
    import test_table_spells as spells

    api = spells.setup()
    before = spells.slots()
    assert spells.cast(api, spells.RITUAL).is_success
    checkpoint(monkeypatch, spells.live()[0], lambda: api.post(
        spells.PATH + "/conditions/paralyzed?playerKey=dm&active=true"))
    assert not spells.live()[1].activeConcentration and spells.slots() == before
    assert spells.cast(api, "continue").status_code == 409


def test_delayed(monkeypatch):
    from test_spell_knockout import cast, drop, prepare_spell

    monkeypatch.setattr("random.randint", lambda a, b: min(15, b))
    prepare_spell(SpellId.VAMPIRIC_TOUCH)
    roll = cast(SpellId.VAMPIRIC_TOUCH, None).json()["roll"]
    assert condition("paralyzed").is_success
    checkpoint(monkeypatch, room(), lambda: drop(roll["id"]))
    assert A not in room().active_concentrations


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_damage_save(damage_case, trigger):
    from dataclasses import replace

    state, target, roll, resolve = damage_case
    state.active_concentrations[target.id] = ActiveConcentration(target.id, SpellId.BLESS, "Bless", [])
    protected = replace(target, conditions=[trigger], suppressedConditions=[trigger])
    assert next(resolve(roll, protected))
    with pytest.raises(StopIteration):
        next(resolve(roll, replace(target, conditions=[trigger])))
    assert not state.active_concentrations


@pytest.mark.parametrize("other", [C.PRONE, C.STUNNED])
def test_mixed(monkeypatch, other):
    bless(B)
    resolve = card(Change(C.PARALYZED, Op.ADD), Change(other, Op.ADD, EffectTarget.SOURCE))

    def attempt():
        response = resolve()
        if response.is_success:
            result = response.json()["resolution"]
            assert "blessed" not in result["targetConditions"]
            assert all("blessed" not in (u.get("conditions") or []) for u in result["sheetUpdates"])
        return response

    checkpoint(monkeypatch, room(), attempt)
    assert other in sheet(1).conditions and C.PARALYZED in sheet().conditions
    ended()
