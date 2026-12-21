from types import SimpleNamespace

from dnd_board.character_sheet import (
    ConditionType, ProficiencyLevel, condition_d20_roll, proficiency_bonus_for_level, proficiency_multiplier,
)
from dnd_board.rules.shared.character_effects import attack_hits


def test_attack_kept_die_precedes_armor_class():
    assert not attack_hits(SimpleNamespace(die="2d20kl1", dice=[20, 1], total=25), 10)
    assert attack_hits(SimpleNamespace(die="2d20kh1", dice=[1, 20], total=17), 22)
    assert attack_hits(SimpleNamespace(die="d20", dice=[10], total=15), 15)
    assert not attack_hits(SimpleNamespace(die="d20", dice=[10], total=15), 16)


def test_advantage_and_disadvantage_cancel_without_stacking(monkeypatch):
    dice = iter([2, 17, 6, 11, 19])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice))
    positive = [ConditionType.INVISIBLE, ConditionType.HASTED]
    negative = [ConditionType.POISONED]
    assert condition_d20_roll(positive)[1] == 17
    assert condition_d20_roll(None, negative)[1] == 6
    assert condition_d20_roll(positive, negative)[:2] == ([19], 19)


def test_proficiency_tiers_and_expertise():
    assert [proficiency_bonus_for_level(i) for i in range(1, 21)] == [b for b in range(2, 7) for _ in range(4)]
    assert proficiency_multiplier(ProficiencyLevel.NONE) == 0
    assert proficiency_multiplier(ProficiencyLevel.PROFICIENT) == 1
    assert proficiency_multiplier(ProficiencyLevel.EXPERTISE) == 2


def test_campaign_check_damage_turn_recovery_and_rest(monkeypatch):
    from fastapi.testclient import TestClient
    from dnd_board import server

    client = TestClient(server.app)
    from dnd_board.character_sheet import (
        AbilityScores, AbilityType, AttackAction, CharacterClassLevel, ClassType,
        DamageType, DiceType, PartyManifest, PartyMemberConfig, PartyMemberSheet,
    )
    campaign = server.get_or_create_room("core-session")
    campaign.party = PartyManifest(members=[
        PartyMemberConfig(id=f"player-{i}", name=f"Fighter {i}", maxHp=20,
            abilityScores=AbilityScores(14, 12, 14, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 1)],
                attacks=[AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4,
                                      damageType=DamageType.BLUDGEONING)]))
        for i in (1, 2)
    ])
    server.save_room_to_disk(campaign)
    server.rooms.clear()
    room = "/api/rooms/core-session"
    first = room + "/sheet/player-1"
    second = room + "/sheet/player-2"
    monkeypatch.setattr("random.randint", lambda low, high: min(4, high))
    check = client.post(first + "/rolls/ability-check?playerKey=player-1&ability=strength")
    assert check.json()["roll"]["dice"] == [4]
    assert client.post(second + "/hp?playerKey=dm", json={"current": 1}).is_success
    damage = client.post(first + "/rolls/damage?playerKey=player-1&attackId=club").json()["roll"]
    outcome = client.post(f"{room}/rolls/{damage['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    assert "unconscious" in outcome.json()["resolution"]["targetConditions"]
    order = [{"participantId": "player-1", "initiative": 16}, {"participantId": "player-2", "initiative": 9}]
    start = client.post(room + "/encounter?playerKey=dm", json=order).json()["encounter"]
    assert client.post(room + "/encounter/advance?playerKey=dm&turnId=" + start["turnId"]).is_success
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda low, high: high)
    assert client.post(second + "/rolls/death-saving-throw?playerKey=player-2").is_success
    recovered = client.get(second + "?playerKey=player-1").json()["sheet"]
    assert recovered["hp"]["current"] == 1 and "unconscious" not in recovered["conditions"]
    assert client.delete(room + "/encounter?playerKey=dm").is_success
    assert client.post(room + "/sheet/rest?playerKey=dm&rest=long").is_success
    server.rooms.clear()
    rested = client.get(second + "?playerKey=player-2").json()["sheet"]
    assert rested["hp"]["current"] == rested["hp"]["max"]
    assert not rested.get("deathSaves")
