"""SRD 5.2.1 pp. 16, 105, 114. Shared damage, fresh Magic actions."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, MetamagicOption, PartyMemberSheet, SpellId, SpellSource
from test_cast_payment import checkpoint
from test_spell_sources import BASE, PATH, grant, live, setup_caster, start_turns

DRUID = CharacterClassLevel(ClassType.DRUID, 9)
LIGHTNING = grant(SpellId.CALL_LIGHTNING, SpellSource.DRUID)
ACTOR = "player-1"
OTHER = "player-2"


def setup(*, encounter=True, counter=False):
    client = setup_caster([LIGHTNING, grant(SpellId.HEROISM, SpellSource.BARD)])
    room, _ = live()
    room.party.members[0].sheet.classes = [DRUID]
    server.save_room_to_disk(room)
    if encounter:
        start_turns(client, PartyMemberSheet(classes=[replace(DRUID, name=ClassType.WIZARD)],
            spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)] if counter else []))
    return client


def area():
    active = live()[1].activeConcentration
    return active.area if active else None


def use(client, action="cast", **options):
    room, _ = live()
    query = dict(playerKey=ACTOR, confirmed=True)
    if action == "cast":
        query.update(castKey="callLightning", spellSlotLevel=3, storm=False)
    elif area():
        query.update(startedAt=area().startedAt, strikes=area().strikes)
    if room.encounter:
        query.update(turnId=room.encounter.turnId)
    return client.post(PATH + "/area/" + action, params={k: v for k, v in {**query, **options}.items() if v is not None})


def resolve(client, roll, target=OTHER, preserve=False):
    return client.post(f"{BASE}/rolls/{roll['id']}/resolve", params=dict(
        playerKey="dm", targetSheetId=target, preserveRoll=preserve))


def advance(client):
    return client.post(BASE + "/encounter/advance", params=dict(playerKey="dm", turnId=live()[0].encounter.turnId))


def clear(client):
    assert client.post(PATH + "/rolls/clear?playerKey=dm").is_success


def slots(level=3):
    return next(r.currentUses for r in live()[1].resources if r.spellSlotLevel == level)


@pytest.mark.parametrize("storm,level", [(False, 3), (True, 3), (True, 5), (False, 5)])
def test_sustained(monkeypatch, storm, level):
    client = setup()
    before = slots(level)
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    response = use(client, storm=storm, spellSlotLevel=level)
    assert response.is_success, response.text
    first = response.json()["roll"]
    assert first["die"] == f"{level + storm}d10" and first["total"] == 2 * (level + storm)
    assert first["damageSaveDc"] == 15 and first["damageSavingThrow"] == "dexterity"
    assert area().level == level and area().remaining == 100
    assert use(client, "strike").status_code == 409
    clear(client)
    assert use(client, "strike").status_code == 409
    assert advance(client).is_success and use(client, "strike").status_code == 409
    assert advance(client).is_success
    server.rooms.clear()
    assert area().remaining == 99 and area().storm == storm and not live()[0].pending_rolls
    monkeypatch.setattr("random.randint", lambda a, b: 3)
    second = use(client, "strike").json()["roll"]
    assert second["total"] == 3 * (level + storm) and second["id"] != first["id"]
    assert slots(level) == before - 1 and area().strikes == 2
    assert use(client, "end").is_success and not area()
    clear(client)
    assert use(client, "strike").status_code == 409


def test_denials():
    client = setup(encounter=False)
    assert client.post(PATH + "/spells/callLightning/rolls/damage?playerKey=dm&spellSlotLevel=3").status_code == 409
    for bad in (dict(confirmed=False), dict(storm=None), dict(spellSlotLevel=None), dict(spellSlotLevel=2),
                dict(spellSlotLevel=6), dict(castKey="heroism"), dict(turnId="wrong", playerKey=OTHER)):
        assert use(client, **bad).status_code in (400, 403, 409)
    assert not area() and slots() == 3
    assert use(client).is_success
    clear(client)
    for bad in (dict(storm=True), dict(castKey="callLightning"), dict(confirmed=False), dict(startedAt=0),
                dict(strikes=2), dict(spellSlotLevel=5)):
        assert use(client, "strike", **bad).status_code == 409
    assert area().strikes == 1 and slots() == 2


def test_shared_roll(monkeypatch):
    client = setup()
    monkeypatch.setattr("random.randint", lambda a, b: 3)
    roll = use(client).json()["roll"]
    assert resolve(client, roll, ACTOR, True).json()["resolution"]["targetHp"]["current"] == 21
    assert not area()
    assert resolve(client, roll, ACTOR, True).status_code == 409
    monkeypatch.setattr("random.randint", lambda a, b: b)
    assert resolve(client, roll).json()["resolution"]["targetHp"]["current"] == 16
    server.rooms.clear()
    assert not area() and live()[0].hit_points[OTHER] == 16


@pytest.mark.parametrize("path", ["cast", "strike", "end", "resolve", "expiry", "rest", "replacement", "incapacitated"])
def test_checkpoint(monkeypatch, path):
    client = setup(encounter=path in ("expiry", "resolve"))
    room, _ = live()
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    if path != "cast":
        roll = use(client).json()["roll"]
        if path != "resolve":
            clear(client)
    if path == "expiry":
        assert advance(client).is_success
        room.active_concentrations[ACTOR].area.remaining = 1
        server.save_room_to_disk(room)
    cases = {
        "cast": lambda: use(client),
        "strike": lambda: use(client, "strike"),
        "end": lambda: use(client, "end"),
        "resolve": lambda: resolve(client, roll, ACTOR, True),
        "expiry": lambda: advance(client),
        "rest": lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=short"),
        "incapacitated": lambda: client.post(PATH + "/conditions/incapacitated?playerKey=dm&active=true"),
        "replacement": lambda: client.post(PATH + "/protection/cast?playerKey=dm&confirmed=true&spellSlotLevel=1&castKey=heroism", json=[ACTOR]),
    }
    checkpoint(monkeypatch, room, cases[path])
    assert bool(area()) == (path in ("cast", "strike"))
    if path == "strike":
        assert area().strikes == 2
    if path == "resolve":
        assert live()[0].hit_points[ACTOR] == 24


@pytest.mark.parametrize("face", [1, 20])
def test_counterspell(monkeypatch, face):
    client = setup(counter=True)
    room, _ = live()
    monkeypatch.setattr("random.randint", lambda a, b: min(face, b))
    assert use(client).json()["awaitingReaction"] and not area()
    prompt, = room.pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={OTHER}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert slots() == (3 if face == 1 else 2)
    assert bool(area()) == (face == 20)
    if face == 20:
        assert advance(client).is_success and advance(client).is_success
        assert "roll" in use(client, "strike").json()


def test_quickened_pact():
    from test_pact_magic import PACT, POINTS, SORCERER, WARLOCK, left
    client = setup(encounter=False)
    config = live()[0].party.members[0].sheet
    config.classes = [DRUID, SORCERER, WARLOCK]
    config.metamagic = [MetamagicOption.QUICKENED_SPELL]
    start_turns(client)
    assert use(client, castKey="pact-quickened-callLightning").is_success
    clear(client)
    assert use(client, "strike").is_success and area().strikes == 2
    assert left(PACT) == 1 and left(POINTS) == 3


def test_voluntary_save(monkeypatch):
    client = setup()
    room, _ = live()
    assert client.post(BASE + "/sheet/player-2/save-preference?playerKey=dm&enabled=true").is_success
    monkeypatch.setattr("random.randint", lambda a, b: 3)
    roll = use(client).json()["roll"]
    assert resolve(client, roll, preserve=True).is_success
    url = f"{BASE}/save-choices/{room.pending_save.id}?playerKey=player-2&fail=true"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert live()[0].hit_points[OTHER] == 11
    assert area().strikes == 1


@pytest.mark.parametrize("action", ["cast", "strike"])
def test_inspiration(monkeypatch, action):
    client = setup(encounter=False)
    room, _ = live()
    if action == "strike":
        assert use(client).is_success
        clear(client)
    room.resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room)
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    assert use(client, action).is_success
    url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda a, b: 7)
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert area().strikes == (1 if action == "cast" else 2)
    assert slots() == 2 and live()[0].resource_uses[ACTOR]["heroicInspiration"] == 0


@pytest.mark.parametrize("defense,damage", [("damageImmunities", 0), ("damageResistances", 4), ("damageVulnerabilities", 18)])
def test_defenses(monkeypatch, defense, damage):
    from dnd_board.character_sheet import DamageType
    client = setup()
    room, _ = live()
    setattr(room.party.members[1].sheet, defense, [DamageType.LIGHTNING])
    monkeypatch.setattr("random.randint", lambda a, b: 3)
    roll = use(client).json()["roll"]
    result = resolve(client, roll).json()["resolution"]
    assert result["targetHp"]["current"] == 20 - damage
    assert area().strikes == 1


def test_stale_repeat(monkeypatch):
    client = setup(encounter=False)
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert use(client).is_success
    clear(client)
    initial = area().strikes
    assert use(client, "strike").is_success
    clear(client)
    assert use(client, "strike", strikes=initial).status_code == 409
    assert use(client, "strike").is_success
    assert slots() == 2 and area().remaining == 100


@pytest.mark.parametrize("face,incapacitated,expected", [(20, False, 0), (1, False, 4), (1, True, 9), (20, True, 4)])
def test_evasion(monkeypatch, face, incapacitated, expected):
    from dnd_board.character_sheet import ConditionType
    client = setup()
    room, _ = live()
    config = room.party.members[1].sheet
    config.classes = [CharacterClassLevel(ClassType.ROGUE, 7)]
    if incapacitated:
        room.condition_overrides[OTHER] = [ConditionType.INCAPACITATED]
    monkeypatch.setattr("random.randint", lambda a, b: 3 if b == 10 else face)
    roll = use(client).json()["roll"]
    result = resolve(client, roll).json()["resolution"]
    assert result["targetHp"]["current"] == 20 - expected, result["outcome"]
    assert ("Evasion" in result["outcome"]) != incapacitated


@pytest.mark.parametrize("face,expected", [(9, 18), (10, 8)])
def test_cover_and_order(monkeypatch, face, expected):
    from dnd_board.character_sheet import ConditionType, DamageType
    client = setup()
    room, _ = live()
    room.condition_overrides[OTHER] = [ConditionType.HALF_COVER, ConditionType.THREE_QUARTERS_COVER]
    room.party.members[1].abilityScores = replace(room.party.members[0].abilityScores, dexterity=10)
    room.party.members[1].sheet.damageVulnerabilities = [DamageType.LIGHTNING]
    monkeypatch.setattr("random.randint", lambda a, b: 3 if b == 10 else face)
    roll = use(client).json()["roll"]
    result = resolve(client, roll).json()["resolution"]
    assert result["targetHp"]["current"] == 20 - expected, result["outcome"]


def test_action_surge():
    client = setup(encounter=False)
    room, _ = live()
    room.party.members[0].sheet.classes.append(CharacterClassLevel(ClassType.FIGHTER, 2))
    start_turns(client)
    assert use(client).is_success
    clear(client)
    room, _ = live()
    assert client.post(PATH + "/resources/actionSurge/rolls/actionSurge",
                       params=dict(playerKey=ACTOR, turnId=room.encounter.turnId)).is_success
    assert use(client, "strike").status_code == 409
    assert area().strikes == 1 and slots() == 2


def test_other_spell_and_cover(monkeypatch):
    from dnd_board.character_sheet import ConditionType
    client = setup(encounter=False)
    room, _ = live()
    room.party.members[0].sheet.spells.append(grant(SpellId.FIREBALL, SpellSource.WIZARD))
    start_turns(client, PartyMemberSheet(classes=[CharacterClassLevel(ClassType.ROGUE, 7)]))
    room, _ = live()
    def guard():
        return server.token_to_sheet(room.tokens[OTHER], room.id)
    baseline = guard().armorClass
    room.condition_overrides[OTHER] = [ConditionType.HALF_COVER, ConditionType.THREE_QUARTERS_COVER]
    assert guard().armorClass == baseline + 5
    room.suppressed_conditions[OTHER] = [ConditionType.THREE_QUARTERS_COVER]
    assert guard().armorClass == baseline + 2
    monkeypatch.setattr("random.randint", lambda a, b: b)
    response = client.post(PATH + "/spells/fireball/rolls/damage",
                           params=dict(playerKey=ACTOR, turnId=room.encounter.turnId, spellSlotLevel=3))
    result = resolve(client, response.json()["roll"]).json()["resolution"]
    assert "Evasion" in result["outcome"] and result["targetHp"]["current"] == 20


def test_finish_strike_after_replacement(monkeypatch):
    client = setup()
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    monkeypatch.setattr("random.randint", lambda a, b: 3 if b == 10 else 20)
    roll = use(client).json()["roll"]
    assert resolve(client, roll, ACTOR, True).is_success
    assert area()
    assert client.post(PATH + "/protection/cast?playerKey=dm&confirmed=true&spellSlotLevel=1&castKey=heroism",
                       json=[ACTOR]).is_success
    assert not area()
    assert resolve(client, roll).json()["resolution"]["targetHp"]["current"] == 16
    server.rooms.clear()
    assert live()[1].activeConcentration.protection and not area()


def test_invisible_repeat(monkeypatch):
    from dnd_board.character_sheet import ConditionType, DamageType
    client = setup()
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    room, _ = live()
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    room.condition_overrides[ACTOR] = [ConditionType.INVISIBLE]
    assert use(client).is_success
    assert ConditionType.INVISIBLE not in live()[1].conditions
    clear(client)
    room.condition_overrides[ACTOR] = [ConditionType.INVISIBLE]
    assert use(client, "strike").is_success
    clear(client)
    assert ConditionType.INVISIBLE in live()[1].conditions
    room.damage_immunities[OTHER] = [DamageType.LIGHTNING]
    immune = use(client, "strike").json()["roll"]
    assert resolve(client, immune).is_success
    assert ConditionType.INVISIBLE in live()[1].conditions
    room.damage_immunities.pop(OTHER, None)
    hit = use(client, "strike").json()["roll"]
    checkpoint(monkeypatch, room, lambda: resolve(client, hit))
    assert live()[0].hit_points[OTHER] == 14
    assert ConditionType.INVISIBLE not in live()[1].conditions


@pytest.mark.parametrize("multiple", [False, True])
def test_invisibility_source(monkeypatch, multiple):
    from dnd_board.character_sheet import ConditionType
    client = setup(encounter=False)
    start_turns(client, PartyMemberSheet(classes=[replace(DRUID, name=ClassType.WIZARD)],
        spells=[grant(SpellId.INVISIBILITY, SpellSource.WIZARD)]))
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    room, _ = live()
    assert use(client).is_success
    clear(client)
    response = client.post(BASE + "/sheet/player-2/spells/invisibility/rolls/effect",
                           params=dict(playerKey=OTHER, spellSlotLevel=3 if multiple else 2))
    invisible = response.json()["roll"]
    assert resolve(client, invisible, ACTOR, multiple).is_success
    if multiple:
        assert resolve(client, invisible, OTHER).is_success
    assert ConditionType.INVISIBLE in live()[1].conditions
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    roll = use(client, "strike").json()["roll"]
    assert ConditionType.INVISIBLE in live()[1].conditions
    checkpoint(monkeypatch, room, lambda: resolve(client, roll, ACTOR))
    assert ConditionType.INVISIBLE not in live()[1].conditions
    active = live()[0].active_concentrations.get(OTHER)
    assert bool(active) == multiple
    if multiple:
        assert [s.targetSheetId for s in active.conditionSources] == [OTHER]
