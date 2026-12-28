"""Target-owned Inspiration pauses the spell after the save and before its consequences."""

import random

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, ConditionType, PartyManifest,
    PartyMemberConfig, PartyMemberSheet, ResourceTracker, SpellId, TimeEconomy, enum_key,
)
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.spells import wizard_spell_entry


@pytest.fixture
def spell_save(monkeypatch):
    room = server.get_or_create_room("inspired-save")
    inspiration = ResourceId.HEROIC_INSPIRATION
    room.party = PartyManifest(members=[
        PartyMemberConfig(
            id="player-1", name="Evoker", maxHp=30,
            abilityScores=AbilityScores(10, 10, 10, 18, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                spells=[wizard_spell_entry(SpellId.BURNING_HANDS)],
            ),
        ),
        PartyMemberConfig(
            id="player-2", name="Target", maxHp=30,
            abilityScores=AbilityScores(10, 10, 10, 10, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.FIGHTER, 5)],
                resources=[ResourceTracker(
                    enum_key(inspiration), inspiration.value, 1, 1, TimeEconomy.SPECIAL,
                    "Reroll one die", inspiration,
                )],
            ),
        ),
    ])
    server.save_room_to_disk(room)
    server.rooms.clear()
    client = TestClient(server.app)
    url = "/api/rooms/inspired-save"

    def cast(dice, condition=ConditionType.HASTED):
        room = server.get_or_create_room("inspired-save")
        room.condition_overrides["player-2"] = [condition]
        rolls = iter([4, 4, 4, *dice])
        monkeypatch.setattr(random, "randint", lambda low, high: next(rolls))
        damage = client.post(f"{url}/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1")
        attack_id = damage.json()["roll"]["id"]
        return client.post(f"{url}/rolls/{attack_id}/resolve?playerKey=dm&targetSheetId=player-2").json()

    return client, url, cast


@pytest.mark.parametrize("index, expected, hp", [
    (None, [2, 16], 24),  # Keep a successful save.
    (0, [1, 16], 24),     # Replacing the lower die leaves the higher one intact.
    (1, [2, 1], 18),      # A worse result stands, even on a previously successful save.
])
def test_target_chooses_after_success_before_spell_damage(spell_save, index, expected, hp):
    client, url, cast = spell_save
    prompt = cast([2, 16, 1])["inspiration"]
    assert prompt["sheetId"] == "player-2"
    assert [die["value"] for die in prompt["dice"]] == [2, 16]
    choice = f"{url}/inspiration/{prompt['id']}"
    assert client.post(f"{choice}?playerKey=player-1&dieIndex=0").status_code == 403
    target = f"{url}/sheet/player-2?playerKey=player-2"
    assert client.get(target).json()["sheet"]["hp"]["current"] == 30
    params = {"playerKey": "player-2"}
    if index is not None:
        params["dieIndex"] = index
    result = client.post(choice, params=params).json()["resolution"]
    assert result["responseRolls"][0]["dice"] == expected
    assert result["targetHp"]["current"] == hp
    assert client.post(choice, params=params).status_code == 404
    server.rooms.clear()
    sheet = client.get(target).json()["sheet"]
    assert sheet["hp"]["current"] == hp
    tracker = next(r for r in sheet["resources"] if r["resource"] == "heroicInspiration")
    assert tracker["currentUses"] == int(index is None)


def test_forced_failure_does_not_spend_inspiration(spell_save):
    client, url, cast = spell_save
    result = cast([20], ConditionType.PARALYZED)["resolution"]
    assert result["targetHp"]["current"] == 18
    sheet = client.get(f"{url}/sheet/player-2?playerKey=player-2").json()["sheet"]
    assert next(r for r in sheet["resources"] if r["resource"] == "heroicInspiration")["currentUses"] == 1


@pytest.mark.parametrize("attack_die, critical, hp", [
    (18, [], 21),
    (20, [(4, 1), (8, 5)], 16),
])
def test_triggered_attack_decline_then_replace_one_mixed_damage_die(spell_save, monkeypatch, attack_die, critical, hp):
    from dnd_board.character_sheet import (
        AbilityType, DamageType, DiceType, RollPayload, RollResolutionMode, RollSource, SheetSectionType,
    )
    from dnd_board.rules.shared.effects import (
        ApplyEffect, AttackRoll, AttackRollEffect, AttackRollType, CombinedAmount, DamageEffect, DiceAmount,
    )

    client, url, _ = spell_save
    room = server.get_or_create_room("inspired-save")
    trigger = RollPayload(
        id="trigger", sheetId="player-2", tokenId="player-2", roller="player-2",
        source=RollSource(SheetSectionType.ABILITIES, "trigger", "effect"), sourceLabel="Trigger",
        resolution=RollResolutionMode.NONE, label="Trigger", iconUrl=None, dice=[], diceType=DiceType.D20,
        die="", modifier=0, modifierBreakdown=[], total=0, createdAt=50,
        pendingEffect=AttackRollEffect(
            AttackRoll(AttackRollType.SPELL, AbilityType.WISDOM),
            onHit=ApplyEffect(DamageEffect(
                CombinedAmount([DiceAmount(1, DiceType.D4), DiceAmount(1, DiceType.D8)]), DamageType.FIRE,
            )),
        ),
    )
    room.pending_rolls[server.roll_queue_key(trigger)] = trigger
    dice = iter([(20, attack_die), (4, 2), (8, 4), *critical, (8, 7)])

    def fixed(low, high):
        sides, value = next(dice)
        assert sides == high
        return value

    monkeypatch.setattr(random, "randint", fixed)
    attack = client.post(f"{url}/rolls/trigger/resolve?playerKey=dm&targetSheetId=player-1").json()["inspiration"]
    assert [die["value"] for die in attack["dice"]] == [attack_die]
    damage = client.post(f"{url}/inspiration/{attack['id']}?playerKey=player-2").json()["pendingInspiration"][0]
    assert [die["value"] for die in damage["dice"]] == [2, 4, *(value for _, value in critical)]
    index = len(damage["dice"]) - 1
    result = client.post(f"{url}/inspiration/{damage['id']}?playerKey=player-2&dieIndex={index}").json()["resolution"]
    assert result["targetHp"]["current"] == hp
    assert result["responseRolls"][0]["dice"] == [attack_die]
    assert result["responseRolls"][0]["criticalHit"] is bool(critical)


def _targeted_club(spell_save, monkeypatch, condition, rolls):
    from dnd_board.character_sheet import (
        AbilityType, AttackAction, DamageType, DiceType,
        attack_action_with_default_mechanics, build_combined_attack_roll_payload,
    )

    client, url, _ = spell_save
    room = server.get_or_create_room("inspired-save")
    room.condition_overrides["player-1"] = [condition]
    _, _, sheet = server.roll_context(room.id, "player-2", "player-2")
    action = attack_action_with_default_mechanics(AttackAction(
        "club", "Club", AbilityType.STRENGTH, 1, DiceType.D4, damageType=DamageType.BLUDGEONING,
    ))
    dice = iter(rolls)

    def fixed(low, high):
        sides, value = next(dice)
        assert sides == high
        return value

    monkeypatch.setattr(random, "randint", fixed)
    roll = build_combined_attack_roll_payload(sheet, "player-2", action)
    room.pending_rolls[server.roll_queue_key(roll)] = roll
    response = client.post(f"{url}/rolls/{roll.id}/resolve?playerKey=dm&targetSheetId=player-1")
    return response.json()["inspiration"]


@pytest.mark.parametrize("condition, index, replacement, expected_dice, hp", [
    (ConditionType.BLINDED, 0, 1, [1, 2], 30),
    (ConditionType.INVISIBLE, 1, 17, [15, 17], 27),
])
def test_target_adds_second_die_and_only_attack_dice_are_offered(
    spell_save, monkeypatch, condition, index, replacement, expected_dice, hp,
):
    client, url, _ = spell_save
    prompt = _targeted_club(spell_save, monkeypatch, condition, [(20, 15), (4, 3), (20, 2), (20, replacement)])
    assert [die["value"] for die in prompt["dice"]] == [15, 2]
    result = client.post(f"{url}/inspiration/{prompt['id']}?playerKey=player-2&dieIndex={index}").json()["resolution"]
    assert result["roll"]["dice"] == expected_dice
    assert result["targetHp"]["current"] == hp


def test_only_new_critical_damage_is_offered(spell_save, monkeypatch):
    client, url, _ = spell_save
    prompt = _targeted_club(
        spell_save, monkeypatch, ConditionType.BLINDED, [(20, 15), (4, 3), (20, 20), (4, 1), (4, 4)],
    )
    response = client.post(f"{url}/inspiration/{prompt['id']}?playerKey=player-2")
    extra = response.json()["pendingInspiration"][0]
    assert [die["value"] for die in extra["dice"]] == [1]
    result = client.post(f"{url}/inspiration/{extra['id']}?playerKey=player-2&dieIndex=0").json()["resolution"]
    assert result["roll"]["dice"] == [15, 20]
    assert result["roll"]["criticalHit"]
    assert result["roll"]["damageComponents"][0]["dice"] == [3, 4]
    assert result["targetHp"]["current"] == 23


def test_target_modifier_alone_does_not_reoffer_attack_or_damage(spell_save, monkeypatch):
    client, url, _ = spell_save
    prompt = _targeted_club(
        spell_save, monkeypatch, ConditionType.BLADE_WARD, [(20, 9), (4, 3), (4, 4), (4, 1)],
    )
    assert [die["value"] for die in prompt["dice"]] == [4]
    result = client.post(f"{url}/inspiration/{prompt['id']}?playerKey=player-2&dieIndex=0").json()["resolution"]
    assert result["roll"]["dice"] == [9]
    assert result["roll"]["modifierBreakdown"][-1]["value"] == -1
    assert result["roll"]["total"] == 9 + result["roll"]["modifier"]
    assert result["targetHp"]["current"] == 27


@pytest.mark.parametrize("fail", [True, False])
def test_save_choice_before_spell_dice_and_inspiration(spell_save, fail):
    client, url, cast = spell_save
    path = f"{url}/sheet/player-2/save-preference?playerKey=player-2&enabled=true"
    assert client.post(path).is_success
    # The spell draws three damage dice. A voluntary failure must draw nothing else.
    choice = cast([] if fail else [2, 16])["saveChoice"]
    assert choice["sheetId"] == "player-2" and choice["dc"] == 15
    endpoint = f"{url}/save-choices/{choice['id']}"
    for viewer in ("dm", "player-1", "player-2"):
        state = client.get(f"{url}/sheet?playerKey={viewer}").json()
        assert state["pendingSaveChoices"] == ([] if viewer == "player-1" else [choice])
        assert state["pendingInspiration"] == []
    assert client.post(endpoint + "?playerKey=player-1&fail=true").status_code == 403
    assert client.post(path).status_code == 409
    assert client.post(f"{url}/save?playerKey=dm").status_code == 409
    result = client.post(endpoint, params=dict(playerKey="player-2", fail=fail)).json()
    if not fail:
        after, = result["pendingInspiration"]
        assert [d["value"] for d in after["dice"]] == [2, 16]
        result = client.post(f"{url}/inspiration/{after['id']}?playerKey=player-2").json()
    assert client.post(endpoint + "?playerKey=dm&fail=true").status_code == 404
    if fail:
        save = result["resolution"]["responseRolls"][0]
        assert save["voluntarySaveFailure"] and not save["testSucceeded"] and save["dice"] == []
    server.rooms.clear()
    state = client.get(f"{url}/sheet/player-2?playerKey=player-2").json()["sheet"]
    assert state["hp"]["current"] == (18 if fail else 24)
    assert next(r for r in state["resources"] if r["resource"] == "heroicInspiration")["currentUses"] == 1


def test_damage_save_ruling_cancels_haste_only_once(spell_save):
    client, url, cast = spell_save
    path = f"{url}/sheet/player-2"
    assert client.post(path + "/circumstance?playerKey=dm&test=savingThrow&mode=disadvantage").is_success
    choice = cast([11])["inspiration"]
    assert [die["value"] for die in choice["dice"]] == [11]
    assert not client.get(path + "?playerKey=player-2").json()["sheet"].get("circumstance")
    response = client.post(f"{url}/inspiration/{choice['id']}?playerKey=player-2")
    save = response.json()["resolution"]["responseRolls"][0]
    assert save["circumstance"]["mode"] == "disadvantage"
    assert save["d20Advantage"] and save["d20Disadvantage"] and save["die"] == "d20"
    assert not client.get(path + "?playerKey=player-2").json()["sheet"].get("circumstance")


def test_one_ruling_cannot_modify_both_spell_and_concentration(spell_save):
    from dnd_board.application.room_state import ActiveConcentration

    client, url, cast = spell_save
    path = f"{url}/sheet/player-2"
    assert client.post(path + "/circumstance?playerKey=dm&test=savingThrow&mode=advantage").is_success
    room = server.get_or_create_room("inspired-save")
    room.active_concentrations["player-2"] = ActiveConcentration("player-2", SpellId.BLESS, "Bless", [])
    choice = cast([5, 9, 2], ConditionType.FRIGHTENED)["inspiration"]
    result = client.post(f"{url}/inspiration/{choice['id']}?playerKey=player-2").json()
    assert result["pendingInspiration"][0]["label"] == "Concentration Save · 5 vs DC 10"
    second = result["pendingInspiration"][0]["id"]
    result = client.post(f"{url}/inspiration/{second}?playerKey=player-2").json()
    responses = result["resolution"]["responseRolls"]
    assert sorted(r["dice"] for r in responses) == [[2], [5, 9]]
    assert sum(bool(r.get("circumstance")) for r in responses) == 1
    assert "player-2" not in room.active_concentrations
    assert room.events[-1].summary.count("DM grants Advantage") == 1


def test_automatic_failure_preserves_ruling(spell_save):
    client, url, cast = spell_save
    path = f"{url}/sheet/player-2"
    assert client.post(path + "/circumstance?playerKey=dm&test=savingThrow&mode=advantage").is_success
    assert cast([12], ConditionType.PARALYZED)["resolution"]["targetHp"]["current"] == 18
    assert client.get(path + "?playerKey=dm").json()["sheet"]["circumstance"]["mode"] == "advantage"
