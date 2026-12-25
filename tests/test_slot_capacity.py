"""SRD 5.2.1 pp. 25–26 and the frozen slot-capacity-source inventory."""
from copy import deepcopy
from itertools import permutations

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, PartyMember, PartyMemberSheet, ResourceTracker,
    SpellId, SpellSource, TimeEconomy, TokenKind, build_character_sheet, enum_key,
)
from dnd_board.rules.classes.fighter.base import FighterSubclassType
from dnd_board.rules.classes.rogue.base import RogueSubclassType
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.slot_capacity import ordinary_slots
from test_spell_sources import BASE, PATH, grant, live, setup_caster

# The nth row gives the nonzero columns of the Multiclass Spellcaster table.
ROWS = (
    (), (2,), (3,), (4, 2), (4, 3), (4, 3, 2), (4, 3, 3), (4, 3, 3, 1), (4, 3, 3, 2),
    (4, 3, 3, 3, 1), (4, 3, 3, 3, 2), (4, 3, 3, 3, 2, 1), (4, 3, 3, 3, 2, 1),
    (4, 3, 3, 3, 2, 1, 1), (4, 3, 3, 3, 2, 1, 1), (4, 3, 3, 3, 2, 1, 1, 1),
    (4, 3, 3, 3, 2, 1, 1, 1), (4, 3, 3, 3, 2, 1, 1, 1, 1), (4, 3, 3, 3, 3, 1, 1, 1, 1),
    (4, 3, 3, 3, 3, 2, 1, 1, 1), (4, 3, 3, 3, 3, 2, 2, 1, 1),
)
FULL = (ClassType.BARD, ClassType.CLERIC, ClassType.DRUID, ClassType.SORCERER, ClassType.WIZARD)
HALF = (ClassType.PALADIN, ClassType.RANGER)
KNIGHT = FighterSubclassType.ELDRITCH_KNIGHT
TRICKSTER = RogueSubclassType.ARCANE_TRICKSTER
WIZARD = CharacterClassLevel(ClassType.WIZARD, 3)
SORCERER = CharacterClassLevel(ClassType.SORCERER, 2)
WARLOCK = CharacterClassLevel(ClassType.WARLOCK, 5)
PACT = ResourceId.PACT_MAGIC_SLOTS
THIRD = ResourceId.THIRD_LEVEL_SPELL_SLOTS


def sheet(classes, resources=None, overrides=None):
    member = PartyMember("hero", "Hero", "player-1", None, AbilityScores(14, 14, 14, 14, 14, 14), 30,
                         PartyMemberSheet(classes=list(classes), resources=resources))
    return build_character_sheet(token_id=member.id, kind=TokenKind.CHARACTER, name=member.name,
                                 owner=member.owner, avatar_url=None, party_member=member,
                                 current_hp=None, resource_overrides=overrides or {})


def ordinary(resources):
    pools = [r for r in resources if r.spellSlotLevel and r.resource != PACT]
    assert len({r.resource for r in pools}) == len(pools)
    assert [r.spellSlotLevel for r in pools] == list(range(1, len(pools) + 1))
    return tuple(r.maxUses for r in pools)


@pytest.mark.parametrize("level", range(1, 21))
def test_capacity_rows(level):
    for kind in FULL:
        assert ordinary(ordinary_slots([CharacterClassLevel(kind, level)], {})) == ROWS[level]
    for kind in HALF:
        assert ordinary(ordinary_slots([CharacterClassLevel(kind, level)], {})) == ROWS[(level + 1) // 2]
    if level > 1:
        mixed = [CharacterClassLevel(ClassType.BARD, level - 1), CharacterClassLevel(ClassType.CLERIC, 1)]
        assert ordinary(ordinary_slots(mixed, {})) == ROWS[level]


@pytest.mark.parametrize("classes,level", [
    ([WIZARD, SORCERER, WARLOCK], 5),
    ([CharacterClassLevel(ClassType.RANGER, 4), CharacterClassLevel(ClassType.SORCERER, 3)], 5),
    ([CharacterClassLevel(ClassType.RANGER, 1), CharacterClassLevel(ClassType.PALADIN, 1)], 2),
    ([CharacterClassLevel(ClassType.PALADIN, 5), CharacterClassLevel(ClassType.DRUID, 5)], 8),
    ([CharacterClassLevel(ClassType.FIGHTER, 2), CharacterClassLevel(ClassType.RANGER, 3)], 2),
    ([CharacterClassLevel(ClassType.ROGUE, 7), CharacterClassLevel(ClassType.SORCERER, 4)], 4),
    ([WARLOCK, CharacterClassLevel(ClassType.FIGHTER, 8)], 0),
    ([CharacterClassLevel(ClassType.CLERIC, 1), CharacterClassLevel(ClassType.BARD, 5)], 6),
    ([CharacterClassLevel(ClassType.FIGHTER, 5, KNIGHT), CharacterClassLevel(ClassType.ROGUE, 5, TRICKSTER)], 2),
    ([CharacterClassLevel(ClassType.FIGHTER, 7, KNIGHT), WIZARD], 5),
    ([CharacterClassLevel(ClassType.ROGUE, 4, TRICKSTER), WIZARD], 4),
    ([CharacterClassLevel(ClassType.FIGHTER, 2, KNIGHT), WIZARD], 3),
])
def test_class_order(classes, level):
    for order in permutations(classes):
        result = sheet(order)
        assert ordinary(result.resources) == ROWS[level]
        assert [(r.maxUses, r.spellSlotLevel) for r in result.resources if r.resource == PACT] == (
            [(2, 3)] if WARLOCK in order else []
        )


@pytest.mark.parametrize("kind,subclass", [(ClassType.FIGHTER, KNIGHT), (ClassType.ROGUE, TRICKSTER)])
def test_only_one_spellcasting_subclass(kind, subclass):
    for level in range(1, 21):
        classes = [CharacterClassLevel(kind, level, subclass)]
        expected = ROWS[(level + 2) // 3] if level >= 3 else ()
        assert ordinary(ordinary_slots(classes, {})) == expected
    assert ordinary(sheet([CharacterClassLevel(kind, 4, subclass), WARLOCK]).resources) == (3,)


def test_authored_pool():
    authored = ResourceTracker("limited", "Limited", 1, 2, TimeEconomy.SPECIAL, "Custom pool",
                               ResourceId.FIRST_LEVEL_SPELL_SLOTS, spellSlotLevel=1)
    result = sheet([SORCERER, WIZARD, WARLOCK], [authored], {"limited": 0})
    assert ordinary(result.resources) == (2,)
    pool, = [r for r in result.resources if r.id == "limited"]
    assert pool.currentUses == 0 and authored.currentUses == 1
    assert next(r.maxUses for r in result.resources if r.resource == PACT) == 2


def setup(classes):
    client = setup_caster([grant(SpellId.BURNING_HANDS, SpellSource.WIZARD)])
    room, _ = live()
    room.party.members[0].sheet.classes = classes
    server.save_room_to_disk(room)
    server.rooms.clear()
    return client


def pool(resource):
    result, = [r for r in live()[1].resources if r.resource == resource]
    return result


def cast(client, level):
    return client.post(PATH + "/spells/burningHands/rolls/damage",
                       params=dict(playerKey="player-1", spellSlotLevel=level))


def test_saved_balances_and_preparation():
    client = setup([SORCERER, WIZARD, WARLOCK])
    room, _ = live()
    room.resource_uses["player-1"] = {"secondLevelSpellSlots": 1, "pactMagicSlots": 0}
    server.save_room_to_disk(room)
    server.rooms.clear()
    assert pool(ResourceId.SECOND_LEVEL_SPELL_SLOTS).currentUses == 1
    assert pool(PACT).currentUses == 0
    assert pool(THIRD).currentUses == 2
    assert cast(client, 4).status_code == 400
    assert client.post(PATH + "/spells/fireball/rolls/damage?playerKey=player-1&spellSlotLevel=3").status_code == 404
    roll = cast(client, 3).json()["roll"]
    assert roll["die"] == "5d6" and roll["damageSaveDc"] == 16
    server.rooms.clear()
    assert pool(THIRD).currentUses == 1 and pool(PACT).currentUses == 0
    for rest, balance in [("short", 1), ("long", 2)]:
        assert client.post(BASE + f"/sheet/rest?playerKey=dm&rest={rest}").is_success
        server.rooms.clear()
        assert pool(THIRD).currentUses == balance and pool(PACT).currentUses == 2


def test_legacy_trickster_balance():
    client = setup([CharacterClassLevel(ClassType.ROGUE, 4, TRICKSTER), WIZARD])
    room, _ = live()
    room.resource_uses["player-1"] = {"arcaneTricksterFirstLevelSpellSlots": 1}
    server.save_room_to_disk(room)
    server.rooms.clear()
    first = ResourceId.FIRST_LEVEL_SPELL_SLOTS
    assert pool(first).currentUses == 1
    assert cast(client, 1).is_success
    server.rooms.clear()
    assert pool(first).currentUses == 0
    assert cast(client, 1).status_code == 409
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=long").is_success
    server.rooms.clear()
    assert pool(first).currentUses == 4


@pytest.mark.parametrize("action", ["create", "convert", "cast"])
def test_shared_pool_retry_and_expiry(monkeypatch, action):
    client = setup([SORCERER, WIZARD, WARLOCK])
    room, _ = live()
    points = ResourceId.SORCERY_POINTS
    first = ResourceId.FIRST_LEVEL_SPELL_SLOTS
    if action == "convert":
        assert client.post(PATH + "/resources/sorceryPoints?playerKey=dm&currentUses=0").is_success
    if action == "create":
        assert client.post(PATH + "/exchange/fontOfMagic-sorceryPoints-thirdLevelSpellSlots?playerKey=player-1").status_code == 409
    def attempt():
        if action == "cast":
            return cast(client, 3)
        source, target = (points, first) if action == "create" else (THIRD, points)
        key = f"fontOfMagic-{enum_key(source)}-{enum_key(target)}"
        return client.post(PATH + f"/exchange/{key}?playerKey=player-1")

    def saved(r):
        return deepcopy((r.resource_uses, r.long_rest_capacity, r.events, r.party,
                         r.encounter, r.active_casts, r.ongoing_effects))

    def state():
        return (saved(room), deepcopy(room.pending_rolls), deepcopy(room.roll_history),
                deepcopy(room.pending_inspiration), deepcopy(room.pending_resolution_prompts),
                server.save_path(room.id).read_bytes())

    def fail(*args):
        raise OSError("disk full")

    sent = []
    async def notify(*args):
        sent.append(args)

    for name in ("broadcast", "broadcast_room_state", "broadcast_sheet_state"):
        monkeypatch.setattr(server, name, notify)
    before = state()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert attempt().status_code == 503
    assert not sent and before == state()
    assert live()[0] is room
    assert attempt().is_success and sent
    after = saved(room)
    server.rooms.clear()
    assert after == saved(live()[0])
    assert pool(points).currentUses == (0 if action == "create" else 2)
    assert pool(first).currentUses == pool(first).maxUses == (5 if action == "create" else 4)
    assert pool(THIRD).currentUses == (2 if action == "create" else 1)
    assert pool(PACT).currentUses == 2
    for rest in ("short", "long"):
        assert client.post(BASE + f"/sheet/rest?playerKey=dm&rest={rest}").is_success
        server.rooms.clear()
        assert pool(first).maxUses == (5 if action == "create" and rest == "short" else 4)
        assert pool(THIRD).currentUses == (2 if rest == "long" or action == "create" else 1)


@pytest.mark.parametrize("key", ["firstLevelSpellSlots", "FIRST_levelSpellSlots", "arcaneTricksterFirstLevelSpellSlots"])
def test_authored_tracker_keeps_own_balance(key):
    from dnd_board.character_sheet import sanitize_identifier
    client = setup([CharacterClassLevel(ClassType.ROGUE, 4, TRICKSTER), WIZARD, SORCERER])
    room, _ = live()
    room.party.members[0].sheet.resources = [
        ResourceTracker(key, "Points", 2, 2, TimeEconomy.SPECIAL, "Custom", ResourceId.SORCERY_POINTS)
    ]
    room.resource_uses["player-1"] = {key: 1}
    server.save_room_to_disk(room)
    server.rooms.clear()
    first = ResourceId.FIRST_LEVEL_SPELL_SLOTS
    assert sanitize_identifier(pool(first).id) != sanitize_identifier(key)
    assert pool(first).currentUses == 4
    assert cast(client, 1).is_success
    server.rooms.clear()
    assert pool(first).currentUses == 3 and pool(ResourceId.SORCERY_POINTS).currentUses == 1
