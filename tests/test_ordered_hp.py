"""Ordered damage and recovery through the campaign API. SRD 5.2.1 pp. 17–18."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, ConditionType, DamageType, DiceType, PartyManifest, PartyMemberConfig,
    RollPayload, RollResolutionMode, RollSource, SheetSectionType,
)
from dnd_board.rules.dying import DeathSaves
from dnd_board.rules.shared.effects import (
    ApplyEffect, DamageEffect, FixedAmount, HealingEffect, SequenceEffect, TemporaryHitPointsEffect,
)


BASE = "/api/rooms/ordered-hp"
TARGET = BASE + "/sheet/player-2"
client = TestClient(server.app)


def start(hp, saves=None, independent=False):
    room = server.get_or_create_room("ordered-hp")
    room.party = PartyManifest(members=[
        PartyMemberConfig(id=f"player-{n}", name=f"Hero {n}", maxHp=20,
                          abilityScores=AbilityScores(10, 10, 10, 10, 10, 10)) for n in (1, 2)
    ])
    room.hit_points["player-2"] = hp
    if independent or hp == 0:
        room.condition_overrides["player-2"] = [ConditionType.UNCONSCIOUS]
    if saves:
        room.death_saves["player-2"] = saves
    server.save_room_to_disk(room)
    server.rooms.clear()


def damage(n):
    return DamageEffect(FixedAmount(n), DamageType.FIRE)


def heal(n):
    return HealingEffect(FixedAmount(n))


def temporary(n):
    return TemporaryHitPointsEffect(FixedAmount(n))


def resolve(*effects):
    room = server.get_or_create_room("ordered-hp")
    roll = RollPayload(
        id="sequence", sheetId="player-1", tokenId="player-1", roller="player-1",
        source=RollSource(SheetSectionType.ABILITIES, "sequence", "effect"), sourceLabel="Sequence",
        resolution=RollResolutionMode.NONE, label="Sequence", iconUrl=None, dice=[], diceType=DiceType.D20,
        die="", modifier=0, modifierBreakdown=[], total=0, createdAt=1,
        pendingEffect=SequenceEffect([ApplyEffect(e) for e in effects]),
    )
    room.pending_rolls[server.roll_queue_key(roll)] = roll
    url = BASE + "/rolls/sequence/resolve?targetSheetId=player-2&playerKey="
    assert client.post(url + "player-1").status_code == 403
    result = client.post(url + "dm").json()["resolution"]
    server.rooms.clear()
    sheet = client.get(TARGET + "?playerKey=dm").json()["sheet"]
    assert result["targetHp"] == sheet["hp"]
    assert result["targetConditions"] == sheet["conditions"]
    return sheet


def test_separate_damage_at_zero_breaks_stability():
    start(0, DeathSaves(stable=True))
    target = resolve(damage(1), damage(0), damage(1))
    assert target["deathSaves"]["failures"] == 2 and not target["deathSaves"]["stable"]


def test_recovery_resets_saves_before_next_hit():
    start(0, DeathSaves(successes=2, failures=2))
    target = resolve(heal(4), damage(4), damage(1))
    assert target["hp"]["current"] == 0
    assert target["deathSaves"]["successes"] == 0 and target["deathSaves"]["failures"] == 1


@pytest.mark.parametrize("independent", [True, False])
def test_heal_only_wakes_dying_condition(independent):
    start(4, independent=independent)
    target = resolve(damage(4), damage(2), heal(99))
    assert target["hp"]["current"] == 20
    assert ("unconscious" in target["conditions"]) == independent
    assert not target.get("deathSaves")


@pytest.mark.parametrize("events", [
    [damage(5), damage(1), damage(1), damage(1), heal(20)],
    [damage(25), heal(20)],
    [damage(5), damage(20), heal(20)],
])
def test_healing_cannot_reverse_death(events):
    start(5)
    target = resolve(*events)
    assert target["hp"]["current"] == 0 and "dead" in target["conditions"]
    assert not target.get("deathSaves")


def test_temporary_hp_preserves_dying_and_absorbs_damage():
    start(0, DeathSaves(failures=1))
    target = resolve(temporary(7), temporary(3), damage(2))
    assert target["hp"]["temporary"] == 5 and target["hp"]["current"] == 0
    assert "unconscious" in target["conditions"] and target["deathSaves"]["failures"] == 2


def test_distinct_damage_does_not_pool_for_massive_damage():
    start(5)
    target = resolve(temporary(3), damage(26), damage(2))
    assert "dead" not in target["conditions"] and target["deathSaves"]["failures"] == 1


def test_plain_healing_card_cannot_revive_dead():
    start(0)
    room = server.get_or_create_room("ordered-hp")
    room.condition_overrides["player-2"] = [ConditionType.DEAD]
    roll = RollPayload(
        id="heal", sheetId="player-2", tokenId="player-2", roller="player-2",
        source=RollSource(SheetSectionType.ABILITIES, "healing", "heal"), sourceLabel="Healing",
        resolution=RollResolutionMode.HEAL_SELF, label="Healing", iconUrl=None, dice=[4],
        diceType=DiceType.D4, die="d4", modifier=0, modifierBreakdown=[], total=4, createdAt=1,
    )
    room.pending_rolls[server.roll_queue_key(roll)] = roll
    result = client.post(BASE + "/rolls/heal/resolve?targetSheetId=player-2&playerKey=dm").json()["resolution"]
    assert result["targetHp"]["current"] == 0 and result["outcome"] == "heals 0 hit points"
    server.rooms.clear()
    target = client.get(TARGET + "?playerKey=dm").json()["sheet"]
    assert target["hp"]["current"] == 0 and "dead" in target["conditions"]


@pytest.mark.parametrize("add", [True, False])
def test_independent_unconscious_changes_while_dying(add):
    from dnd_board.rules.shared.effects import ConditionChangeEffect, ConditionOperation

    start(5, independent=not add)
    change = ConditionChangeEffect(ConditionType.UNCONSCIOUS,
                                   ConditionOperation.ADD if add else ConditionOperation.REMOVE)
    dying = resolve(damage(5), change)
    assert "unconscious" in dying["conditions"] and dying["deathSaves"]["failures"] == 0
    healed = resolve(heal(4))
    assert healed["hp"]["current"] == 4 and not healed.get("deathSaves")
    assert ("unconscious" in healed["conditions"]) == add


def test_preexisting_dead_condition_does_not_freeze_hp_pools():
    start(5)
    server.get_or_create_room("ordered-hp").condition_overrides["player-2"] = [ConditionType.DEAD]
    target = resolve(temporary(4), damage(6), heal(20))
    assert target["hp"]["current"] == 3 and target["hp"]["temporary"] == 0
    assert "dead" in target["conditions"] and not target.get("deathSaves")
