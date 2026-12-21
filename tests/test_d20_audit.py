"""SRD 5.2.1 pp. 5–9. Expected values here are independent of sheet projection."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, CharacterClassLevel, ClassType, ConditionType,
    PartyManifest, PartyMemberConfig, PartyMemberSheet, ProficiencyLevel,
    SKILL_ABILITIES, base_armor_class, build_saving_throw_roll_payload, enum_key,
)


@pytest.fixture
def roll(monkeypatch):
    room = server.get_or_create_room("audit-d20")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Adventurer", maxHp=31,
        abilityScores=AbilityScores(16, 14, 15, 10, 12, 8),
        sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.FIGHTER, 5)],
            baseSkills={"intimidation": ProficiencyLevel.EXPERTISE, "athletics": ProficiencyLevel.PROFICIENT},
        ),
    )])
    server.save_room_to_disk(room)
    server.rooms.clear()
    client = TestClient(server.app)

    def request(ability="strength", *, die=10, save=False, status=200, **params):
        monkeypatch.setattr("random.randint", lambda a, b: die)
        action = "saving-throw" if save else "ability-check"
        result = client.post(f"/api/rooms/audit-d20/sheet/player-1/rolls/{action}",
                             params={"playerKey": "player-1", "ability": ability, **params})
        assert result.status_code == status, result.text
        return result.json().get("roll")

    return request


def test_skill_defaults():
    expected = {
        "strength": ["athletics"],
        "dexterity": ["acrobatics", "sleightOfHand", "stealth"],
        "intelligence": ["arcana", "history", "investigation", "nature", "religion"],
        "wisdom": ["animalHandling", "insight", "medicine", "perception", "survival"],
        "charisma": ["deception", "intimidation", "performance", "persuasion"],
    }
    assert {k: enum_key(v) for k, v in SKILL_ABILITIES.items()} == {
        skill: ability for ability, skills in expected.items() for skill in skills
    }


def test_skill_training_and_reload(roll):
    assert roll()["total"] == 13
    assert roll(skill="acrobatics")["total"] == 13
    assert roll(skill="athletics")["total"] == 16
    assert roll("charisma", skill="intimidation")["total"] == 15
    check = roll(skill="intimidation", difficultyClass=19)
    assert check["total"] == 19
    assert check["label"] == "Strength (Intimidation) Check"
    assert check["checkSkill"] == "intimidation"
    assert check["testSucceeded"] is True
    assert [item["value"] for item in check["modifierBreakdown"]] == [3, 6]
    server.rooms.clear()
    room = server.get_or_create_room("audit-d20")
    assert room.events[-1].summary == "Strength (Intimidation) Check · 19 vs DC 19 · Success"
    assert roll(skill="intimidation")["total"] == 19


def test_invalid_inputs_do_not_roll(roll):
    roll(skill="athletics,acrobatics", status=400)
    roll(skill="bogus", status=400)
    roll(skill=["athletics", "acrobatics"], status=400)
    roll(save=True, skill="athletics", status=400)
    for dc in (0, 100):
        roll(difficultyClass=dc, status=400)
    assert not server.get_or_create_room("audit-d20").roll_history


@pytest.mark.parametrize("save", [False, True])
def test_dc_and_natural_faces(roll, save):
    modifier = 6 if save else 3
    assert roll(save=save).get("testSucceeded") is None
    assert roll(save=save, die=1, difficultyClass=1 + modifier)["testSucceeded"] is True
    assert roll(save=save, die=20, difficultyClass=21 + modifier)["testSucceeded"] is False
    assert roll("dexterity", save=save, difficultyClass=13)["testSucceeded"] is False


def test_unarmored_ac():
    for dexterity in range(-5, 11):
        assert base_armor_class(None, [], dexterity) == 10 + dexterity
    assert base_armor_class(PartyMemberSheet(armorClass=13), [], 5) == 13


def test_automatic_failure_overrides_high_total(roll):
    roll()
    _, _, sheet = server.roll_context("audit-d20", "player-1", "player-1")
    sheet.conditions = [ConditionType.PARALYZED]
    save = build_saving_throw_roll_payload(sheet, "player-1", AbilityType.STRENGTH)
    save.testDifficultyClass = 10
    assert save.total == 16 and save.testSucceeded is False
    sheet.conditions = []
    retry = build_saving_throw_roll_payload(sheet, "player-1", AbilityType.STRENGTH)
    retry.testDifficultyClass = 10
    assert retry.testSucceeded is True and save.testSucceeded is False


def test_score_table():
    from dnd_board.character_sheet import ability_modifier, clamped_ability_score

    expected = [-5, *[modifier for modifier in range(-4, 10) for _ in range(2)], 10]
    assert [ability_modifier(clamped_ability_score(i)) for i in range(1, 31)] == expected
    for invalid in (0, 31):
        with pytest.raises(ValueError):
            clamped_ability_score(invalid)


def test_all_abilities(roll):
    for ability, modifier, trained in [
        ("strength", 3, True), ("dexterity", 2, False), ("constitution", 2, True),
        ("intelligence", 0, False), ("wisdom", 1, False), ("charisma", -1, False),
    ]:
        assert roll(ability)["modifier"] == modifier
        assert roll(ability, save=True)["modifier"] == modifier + (3 if trained else 0)

def test_passive_perception(roll):
    roll()
    room = server.get_or_create_room("audit-d20")
    room.party.members[0].sheet.baseSkills["perception"] = ProficiencyLevel.PROFICIENT
    good, bad = ConditionType.ENHANCE_ABILITY_WISDOM, ConditionType.POISONED
    for conditions, expected in [([], 14), ([good], 19), ([bad], 9), ([good, bad], 14), ([], 14)]:
        room.condition_overrides["player-1"] = conditions
        _, _, sheet = server.roll_context("audit-d20", "player-1", "player-1")
        assert sheet.passiveChecks["perception"] == expected
        assert next(skill.passive for skill in sheet.skills if skill.name == "perception") == expected

@pytest.mark.parametrize(("attacker_condition", "target_condition", "kept"), [
    (ConditionType.INVISIBLE, ConditionType.BLINDED, 20),
    (ConditionType.BLINDED, ConditionType.INVISIBLE, 2),
])
def test_attack_dice_survive_same_direction_target_effect(roll, monkeypatch, attacker_condition, target_condition, kept):
    from dataclasses import replace
    from dnd_board.character_sheet import (
        AttackAction, DiceType, attack_roll_with_target_condition_modifiers, build_attack_roll_payload,
    )

    roll()
    _, _, sheet = server.roll_context("audit-d20", "player-1", "player-1")
    sheet.conditions = [attacker_condition]
    target = replace(sheet, id="other", conditions=[target_condition])
    dice = iter([2, 20])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice))
    action = AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4)
    attack = build_attack_roll_payload(sheet, "player-1", action)
    result = attack_roll_with_target_condition_modifiers(attack, target, sheet)
    assert attack.dice == result.dice == [2, 20]
    assert result.total == kept + attack.modifier
