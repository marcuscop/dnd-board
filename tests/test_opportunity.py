"""SRD pp. 15, 185–186, 190. Confirm the exit and bind the Reaction to that mover."""
import pytest

from dnd_board import server
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, take, turn
from test_unarmed_actions import BASE, answer, client, party, room, sheet
from test_reaction_economy import table


@pytest.fixture(autouse=True)
def weapons(party):
    for item in room().party.members[1].sheet.equipment:
        item.inventoryManaged = True
    server.save_room_to_disk(room())


def react(key="dm", stamp=None, **options):
    data = dict(attacker="player-2", departure="own", visible=True, leaves=True, confirmed=True, withinFiveFeet=True)
    if "control" not in options:
        data["attackId"] = "unarmedStrike"
    return client.post(FIRST + "/opportunity", params=dict(playerKey=key, turnId=stamp or turn()),
                       json={**data, **options})


def remaining():
    return next(r.current for r in participant_state(room().encounter, "player-2").resources
                if r.resource == ResourceId.REACTION)


@pytest.mark.parametrize("attack,face,damage", [
    ("unarmedStrike", 1, 0), ("unarmedStrike", 20, 4), ("club", 12, 5), ("club", 20, 7),
])
def test_strike(monkeypatch, attack, face, damage):
    start()
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 2)
    before = participant_state(room().encounter, "player-1")
    response = react(attackId=attack)
    assert response.is_success, response.text
    result = response.json()["resolution"]
    assert result["targetSheetId"] == "player-1"
    assert result["roll"]["attackKind"] == "opportunity"
    assert result["targetHp"]["current"] == 30 - damage
    assert not room().pending_rolls and not remaining()
    assert participant_state(room().encounter, "player-1") == before
    assert not participant_state(room().encounter, "player-2").activeActions
    server.rooms.clear()
    assert not remaining() and react().status_code == 409
    assert advance().is_success and remaining() == 1
    assert react().is_success and not remaining()
    assert advance().is_success and not remaining()


def test_denials():
    start()
    assert react(key="player-2").status_code == 403
    assert react(stamp="expired").status_code == 409
    for invalid in (dict(confirmed=False), dict(leaves=False), dict(visible=False), dict(departure="teleport"),
                    dict(departure="displaced"), dict(attacker="player-1"), dict(attacker="player-3"),
                    dict(attackId="dagger"), dict(attackId="missing"), dict(withinFiveFeet=False),
                    dict(control="prone"), dict(control="release", sizeAllowed=True),
                    dict(control="push", sizeAllowed=True, attackId="club")):
        assert react(**invalid).status_code in (400, 409), invalid
    for effect in ("slowed", "incapacitated"):
        assert condition(effect, actor=2).is_success
        assert react().status_code == 400
        assert condition(effect, False, actor=2).is_success
    assert client.post(FIRST + "/movement?action=disengage&playerKey=dm&turnId=" + turn()).is_success
    assert react().status_code == 409 and remaining() == 1


@pytest.mark.parametrize("control", ["grapple", "prone", "push"])
@pytest.mark.parametrize("resist", [True, False])
def test_control(monkeypatch, control, resist):
    start()
    monkeypatch.setattr("random.randint", lambda a, b: 20)
    assert react(control=control, sizeAllowed=True).is_success
    choice = room().pending_save.public()
    assert choice["dc"] == 14 and choice["abilities"] == ["strength", "dexterity"]
    assert advance().status_code == 409 and answer(key=2).status_code == 403
    roll = answer("fail=false&ability=dexterity" if resist else "fail=true", key=1).json()["roll"]
    assert roll["dice"] == ([20] if resist else [])
    assert not remaining() and not participant_state(room().encounter, "player-2").activeActions
    server.rooms.clear()
    assert not remaining()
    assert (sheet(1).speed == 0) == (control == "grapple" and not resist)
    from dnd_board.character_sheet import ConditionType
    assert (ConditionType.PRONE in sheet(1).conditions) == (control == "prone" and not resist)
    if control == "push" and not resist:
        assert any("5 ft away" in event.summary for event in room().events)


def test_dodge_and_sight():
    start()
    assert take().is_success and condition("invisible").is_success
    assert react().status_code == 409
    result = react(defenderSeesAttacker=False).json()["resolution"]["roll"]
    assert result["d20Advantage"] and not result["d20Disadvantage"] and len(result["dice"]) == 2
    assert advance().is_success
    assert react(defenderSeesAttacker=True).json()["resolution"]["roll"]["d20Disadvantage"]


def test_existing_card():
    start()
    assert advance().is_success
    card = client.post(BASE + "/sheet/player-2/rolls/attack?playerKey=dm&attackId=unarmedStrike&turnId=" + turn()).json()["roll"]
    state = participant_state(room().encounter, "player-2")
    assert react().is_success
    assert [r.id for r in room().pending_rolls.values()] == [card["id"]]
    assert participant_state(room().encounter, "player-2").activeActions == state.activeActions


@pytest.mark.parametrize("path", ["hit", "miss", "save", "forced", "inspiration"])
def test_checkpoint(monkeypatch, path):
    start()
    monkeypatch.setattr("random.randint", lambda a, b: 1 if path == "miss" else min(b, 15))
    attempt = react
    if path == "forced":
        assert condition("paralyzed").is_success
        attempt = lambda: react(control="prone", sizeAllowed=True)
    if path == "save":
        assert react(control="grapple", sizeAllowed=True).is_success
        attempt = lambda: answer(key=1)
    if path == "inspiration":
        room().resource_uses.setdefault("player-2", {})["heroicInspiration"] = 1
        server.save_room_to_disk(room())
        assert react().is_success
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-2&dieIndex=0"
        attempt = lambda: client.post(url)
    checkpoint(monkeypatch, room(), attempt)
    assert not remaining()
    assert room().hit_points.get("player-1", 30) == (26 if path in ("hit", "inspiration") else 30)
    if path == "save":
        assert sheet(1).speed == 0


def test_protection_checkpoint(table, monkeypatch):
    import test_reaction_economy as reactions

    api, game = table
    reactions.start(api)
    url = reactions.BASE + "/sheet/player-3/opportunity?playerKey=dm&turnId=" + game.encounter.turnId
    response = api.post(url, json=dict(attacker="player-1", attackId="sword", departure="own",
                                       visible=True, leaves=True, confirmed=True, withinFiveFeet=True))
    prompt = response.json()["prompt"]
    assert prompt["ownerSheetId"] == "player-2"
    assert api.post(url, json={}).status_code == 409
    checkpoint(monkeypatch, game, lambda: reactions.reply(api, prompt, True))
    loaded = server.get_or_create_room("reaction-cost")
    assert reactions.remaining(loaded) == 0
    for actor in ("player-1", "player-2"):
        assert not next(r.current for r in participant_state(loaded.encounter, actor).resources
                        if r.resource == ResourceId.REACTION)


def test_size_and_hands():
    from dnd_board.character_sheet import CreatureSize, EquipmentSlot

    member = room().party.members[1]
    member.sheet.creatureSize = CreatureSize.SMALL
    member.sheet.equipment[1].slot = EquipmentSlot.OFF_HAND
    room().party.members[0].sheet.creatureSize = CreatureSize.LARGE
    server.save_room_to_disk(room())
    start()
    assert react(control="push", sizeAllowed=True).status_code == 409
    room().party.members[0].sheet.creatureSize = CreatureSize.MEDIUM
    assert react(control="grapple", sizeAllowed=True).status_code == 409
    assert remaining() and react().is_success


def test_reach():
    from dnd_board.rules.equipment import EquipmentId, equipment_item, EquipmentSlot

    item = equipment_item(EquipmentId.GLAIVE)
    item.slot = EquipmentSlot.TWO_HANDS
    item.inventoryManaged = True
    room().party.members[1].sheet.equipment = [item]
    server.save_room_to_disk(room())
    start()
    assert react(control="push", sizeAllowed=True, withinFiveFeet=False).status_code == 400
    assert condition("prone").is_success
    result = react(attackId="glaive", withinFiveFeet=False)
    assert result.is_success and result.json()["resolution"]["roll"]["d20Disadvantage"]


def test_finesse():
    from dnd_board.character_sheet import EquipmentSlot

    equipment = room().party.members[1].sheet.equipment
    equipment[0].slot = EquipmentSlot.CARRIED
    equipment[1].slot = EquipmentSlot.MAIN_HAND
    server.save_room_to_disk(room())
    start()
    assert react(attackId="main-hand").status_code == 409
    assert react(attackId="club").status_code == 409
    assert react(attackId="dagger", weaponOption="throwStrength").status_code == 400
    result = react(attackId="dagger", weaponOption="dexterity").json()["resolution"]["roll"]
    assert result["attackAbility"] == "dexterity" and result["attackRange"] == "melee"


def test_opportunity_modifier():
    from dnd_board.character_sheet import enum_key
    from dnd_board.rules.feats import GeneralFeatType, general_feat_feature

    room().party.members[0].sheet.feats = [general_feat_feature(enum_key(GeneralFeatType.SPEEDY))]
    server.save_room_to_disk(room())
    start()
    assert react().json()["resolution"]["roll"]["die"] == "2d20kl1"


def test_known_charmer():
    from dnd_board.application.room_state import ActiveConcentration, ActiveConditionSource
    from dnd_board.character_sheet import ConditionType, SpellId

    start()
    assert condition("charmed", actor=2).is_success
    spell = SpellId.DOMINATE_PERSON
    room().active_concentrations["player-1"] = ActiveConcentration(
        "player-1", spell, "Dominate Person",
        [ActiveConditionSource("player-2", ConditionType.CHARMED, spell, "player-1")],
    )
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert react().status_code == 409
    assert react(control="grapple", sizeAllowed=True).status_code == 409
    assert remaining() == 1


def test_chained_prompt_privacy(table):
    from copy import deepcopy
    import test_reaction_economy as reactions

    api, game = table
    guard = deepcopy(game.party.members[1])
    guard.id = "player-4"
    guard.name = "Fourth"
    game.party.members.append(guard)
    server.save_room_to_disk(game)
    server.rooms.clear()
    reactions.start(api, ("player-1", "player-2", "player-3", "player-4"))
    game = server.get_or_create_room("reaction-cost")
    url = reactions.BASE + "/sheet/player-3/opportunity?playerKey=dm&turnId=" + game.encounter.turnId
    prompt = api.post(url, json=dict(attacker="player-1", attackId="sword", departure="own",
                                     visible=True, leaves=True, confirmed=True, withinFiveFeet=True)).json()["prompt"]
    response = reactions.reply(api, prompt, False).json()
    assert response["type"] == "sheet_state" and not response["pendingResolutionPrompts"]
    assert "prompt" not in response
    other, = game.pending_resolution_prompts.values()
    assert other.ownerPlayerKey == "player-4"
    assert other.id not in str(response)
    assert api.post(reactions.BASE + "/resolution-prompts/" + other.id + "/respond?playerKey=player-4&use=false").is_success


def test_recheck_exit():
    from test_dodge import ENCOUNTER, ORDER

    order = [*ORDER, dict(participantId="player-3", initiative=12)]
    assert client.post(ENCOUNTER + "?playerKey=dm", json=order).is_success
    assert react(control="grapple", sizeAllowed=True).is_success
    assert react(attacker="player-3").status_code == 409
    assert answer(key=1).is_success and sheet(1).speed == 0
    # The DM rechecks after the hold. The mover no longer crosses the second boundary.
    assert react(attacker="player-3", leaves=False).status_code == 409
    assert not remaining()
    assert next(r.current for r in participant_state(room().encounter, "player-3").resources
                if r.resource == ResourceId.REACTION) == 1


def test_visibility():
    start()
    assert react(targetSight="unseen").status_code == 409 and remaining()
    roll = react(defenderSeesAttacker=False).json()["resolution"]["roll"]
    assert roll["d20Advantage"] and not remaining()


def test_directional_cover(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda a, b: 6 if b == 20 else 2)
    assert react(cover="total").status_code == 409 and remaining()
    checkpoint(monkeypatch, room(), lambda: react(cover="threeQuarters"))
    assert not remaining() and sheet(1).hp.current == 30 and sheet(1).armorClass == 10
