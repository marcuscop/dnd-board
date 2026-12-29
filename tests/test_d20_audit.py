"""SRD 5.2.1 pp. 5–9. Expected values here are independent of sheet projection."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.rules.equipment import SAMPLE_TOOLS, tool_equipment_item
from dnd_board.rules.shared.tool_types import ToolType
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
            proficiencies=["Dice set", "Thieves’ Tools", "Smith's Tools"],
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


def test_tool_training_and_variants(roll):
    result = roll("dexterity", tool="thievesTools")
    assert result["checkTool"] == "thievesTools"
    assert result["modifier"] == 5 and result["dice"] == [10]
    assert roll(tool="diceSet")["modifier"] == 6
    assert roll(tool="dragonchessSet")["modifier"] == 3
    assert roll(tool="smithsTools")["modifier"] == 6
    assert roll(tool="masonsTools")["modifier"] == 3
    assert roll(skill="acrobatics", tool="diceSet")["dice"] == [10]
    assert roll(skill="athletics", tool="flute")["modifier"] == 6
    server.rooms.clear()
    room = server.get_or_create_room("audit-d20")
    assert "Athletics + Flute" in room.events[-1].summary
    assert roll(tool="diceSet")["modifier"] == 6


def test_tool_advantage_uses_one_bonus_and_cancels(roll, monkeypatch):
    room = server.get_or_create_room("audit-d20")
    for skill, modifier in [("athletics", 6), ("intimidation", 9)]:
        check = roll(tool="diceSet", skill=skill)
        assert check["toolAdvantage"] and check["dice"] == [10, 10]
        assert check["modifier"] == modifier and check["die"] == "2d20kh1"
    good = ConditionType.ENHANCE_ABILITY_STRENGTH
    bad = ConditionType.POISONED
    for conditions, count in [([good], 2), ([bad], 1), ([good, bad], 1)]:
        room.condition_overrides["player-1"] = conditions
        assert len(roll(tool="diceSet", skill="athletics")["dice"]) == count
    room.condition_overrides.clear()
    dice = iter([3, 17])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice))
    client = TestClient(server.app)
    response = client.post("/api/rooms/audit-d20/sheet/player-1/rolls/ability-check",
                           params=dict(playerKey="player-1", ability="strength", tool="diceSet", skill="athletics"))
    assert response.json()["roll"]["total"] == 23


def test_reject_bad_tool_inputs_before_rolling(roll):
    for tool in ("bogus", "gamingSet", "artisansTools", "musicalInstrument", ["diceSet", "flute"]):
        roll(tool=tool, status=400)
    roll(save=True, tool="diceSet", status=400)
    room = server.get_or_create_room("audit-d20")
    assert not room.roll_history and not room.events


def test_utilize_inherits_variant_tasks_and_enforces_catalog(roll):
    for params in [
        dict(task=0), dict(tool="diceSet", task=-1), dict(tool="diceSet", task=2),
        dict(tool="diceSet", task=[0, 1]), dict(tool="diceSet", task=0, difficultyClass=1),
    ]:
        roll("wisdom", status=400, **params)
    roll("strength", tool="diceSet", task=0, status=400)
    roll("wisdom", save=True, task=1, status=400)
    assert not server.get_or_create_room("audit-d20").roll_history
    result = roll("wisdom", tool="diceSet", task=1, item="@shared", confirmed=True, subject="Tavern")
    assert result["testDifficultyClass"] == 20 and not result["testSucceeded"]
    assert result["label"].startswith("Win the game")
    server.get_or_create_room("audit-d20").party.members[0].sheet.equipment = [tool_equipment_item(ToolType.THIEVES_TOOLS)]
    assert roll("dexterity", tool="thievesTools", task=0, item="thievesTools", confirmed=True,
                subject="Gate", detail="Standard Lock", qualified=True)["testDifficultyClass"] == 15
    server.rooms.clear()
    assert "Pick a lock" in server.get_or_create_room("audit-d20").events[-1].summary


def test_utilize_spends_one_action_and_rejects_stale_or_spent_turn(roll):
    client = TestClient(server.app)
    encounter = client.post("/api/rooms/audit-d20/encounter?playerKey=dm",
                            json=[{"participantId": "player-1", "initiative": 16}])
    turn = encounter.json()["encounter"]["turnId"]
    params = dict(tool="diceSet", task=0, item="@shared", confirmed=True, subject="Tavern", detail="@table")
    roll("wisdom", status=409, turnId="stale", **params)
    roll("wisdom", status=409, **params)
    result = roll("wisdom", turnId=turn, **params)
    assert result["resourcesSpent"][0]["current"] == 0
    server.rooms.clear()
    roll("wisdom", status=409, tool="diceSet", task=1, turnId=turn, item="@shared", confirmed=True, subject="Tavern")


def test_all_reviewed_tool_tasks(roll):
    # SRD 5.2.1 pp. 93–94. Freeze the reviewed targets independently of
    # the catalog so editing the catalog cannot change expected results.
    groups = [
        ("intelligence", [15, 15], "alchemistsSupplies"),
        ("intelligence", [15, 10], "brewersSupplies"),
        ("intelligence", [15], "glassblowersTools jewelersTools pottersTools"),
        ("intelligence", [10], "herbalismKit poisonersKit"),
        ("dexterity", [15], "calligraphersSupplies"),
        ("dexterity", [10], "cobblersTools leatherworkersTools woodcarversTools"),
        ("dexterity", [20], "tinkersTools"),
        ("dexterity", [10, 10], "weaversTools"),
        ("dexterity", [15, 20], "forgeryKit"),
        ("dexterity", [15, 15], "thievesTools"),
        ("strength", [20], "carpentersTools smithsTools"),
        ("strength", [10], "masonsTools"),
        ("wisdom", [15], "cartographersTools"),
        ("wisdom", [10], "paintersSupplies"),
        ("wisdom", [10, 15], "cooksUtensils navigatorsTools"),
        ("wisdom", [10, 20], "diceSet dragonchessSet playingCardSet threeDragonAnteSet"),
        ("charisma", [10], "disguiseKit"),
        ("charisma", [10, 15], "bagpipes drum dulcimer flute lute lyre horn panFlute shawm viol"),
    ]
    kits = [tool_equipment_item(tool) for tool in SAMPLE_TOOLS]
    server.get_or_create_room("audit-d20").party.members[0].sheet.equipment = kits
    response = TestClient(server.app).get("/api/rooms/audit-d20/sheet/player-1?playerKey=player-1")
    options = response.json()["sheet"]["checkTools"]
    expected = {key: (ability, dcs) for ability, dcs, keys in groups for key in keys.split()}
    assert len(options) == len(expected) == 37
    assert sum(len(t["tasks"]) for t in options) == 58
    for tool in options:
        ability, dcs = expected[tool["id"]]
        assert tool["requiresSample"] and tool["ability"] == ability
        assert [task["dc"] for task in tool["tasks"]] == dcs
        for index, dc in enumerate(dcs):
            target = dict(item=tool["id"], subject="Sample", confirmed=True)
            if work := tool["tasks"][index].get("work"):
                if work.get("participant"):
                    target["detail"] = "@table"
                if work.get("detail"):
                    target["detail"] = work["choices"][0] if work["choices"] else "Star"
                if work.get("requirement"):
                    target["qualified"] = True
            if tool["id"] in ("cobblersTools", "disguiseKit"):
                target["wearer"] = "player-1"
            for invalid in (dict(item="missing"), dict(confirmed=False)):
                roll(ability, tool=tool["id"], task=index, status=409, **(target | invalid))
            result = roll(ability, tool=tool["id"], task=index, **target)
            event = server.get_or_create_room("audit-d20").events[-1]
            assert tool["tasks"][index]["description"] in event.summary
            assert ("Success" if result["testSucceeded"] else "Failure") in event.summary
            assert result["testDifficultyClass"] == dc
            assert result["label"].startswith(tool["tasks"][index]["description"])
