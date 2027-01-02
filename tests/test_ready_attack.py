"""Readied Attack timing, authorization and shared resolution. SRD 5.2.1 pp. 177, 186–187."""
from copy import deepcopy
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType, EquipmentSlot
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_ready import declare, post
from test_shield import SHIELD, WIZARD
from test_unarmed_actions import BASE, answer, client, party, room, sheet

ACTOR, TARGET = "player-1", "player-2"
SECOND = BASE + "/sheet/" + TARGET


@pytest.fixture(autouse=True)
def weapons(party):
    for item in room().party.members[0].sheet.equipment:
        item.inventoryManaged = True
    server.save_room_to_disk(room())


def prepare(*, own_turn=False):
    start()
    assert declare("attack").is_success
    if not own_turn:
        assert advance().is_success
    return sheet(1).readied[0].id


def strike(plan, *, key=ACTOR, finished=True, stamp=None, **options):
    attack = dict(target=TARGET, confirmed=True, withinFiveFeet=True)
    if "control" not in options:
        attack["attackId"] = "club"
    return post(dict(id=plan, finished=finished, attack={**attack, **options}), key=key, stamp=stamp)


def left(resource, actor=ACTOR):
    return next(r.current for r in participant_state(room().encounter, actor).resources if r.resource == resource)


def normal_attack():
    return client.post(FIRST + "/rolls/attack", params=dict(playerKey=ACTOR, turnId=turn(), attackId="club"))


def retry(monkeypatch, attempt):
    game = room()

    def pending():
        return deepcopy((game.proposals, game.last_review,
                         {key: entry.active.execution for key, entry in game.pending_effect_executions.items()}))

    before = pending()

    def checked():
        result = attempt()
        if result.status_code == 503:
            assert pending() == before
        return result

    checkpoint(monkeypatch, game, checked)
    assert not room().pending_effect_executions


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    trigger = "The hidden door clicks"
    response = declare("attack", trigger=trigger)
    assert response.is_success, response.text
    if policy == "approval":
        proposal = response.json()["proposal"]
        assert trigger in str(proposal) and "attack" in str(proposal).lower()
        assert not sheet(1).readied and left(ResourceId.ACTION) == 1
        assert trigger not in client.get(BASE + "/sheet?playerKey=" + TARGET).text
        url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
        retry(monkeypatch, lambda: client.post(url, json={}))
    plan, = sheet(1).readied
    assert left(ResourceId.ACTION) == 0 and left(ResourceId.REACTION) == 1
    assert not room().pending_rolls and not room().active_concentrations
    assert advance().is_success
    server.rooms.clear()
    assert sheet(1).readied == (plan,)
    for path in (BASE + "/sheet", FIRST):
        state = client.get(path, params={"playerKey": TARGET}).text
        assert plan.id not in state and trigger not in state
    assert strike(plan.id).is_success
    assert not room().proposals and not sheet(1).readied
    assert left(ResourceId.REACTION) == 0
    assert trigger not in client.get(BASE + "/events?playerKey=dm").text


def test_trigger_and_expiry():
    start()
    stamp = turn()
    assert declare("attack").is_success
    plan = sheet(1).readied[0].id
    assert normal_attack().status_code == 409
    assert advance().is_success
    assert strike(plan, stamp=stamp).status_code == 409
    assert strike(plan, key=TARGET).status_code == 403
    assert strike(plan, finished=False).status_code == 409
    assert left(ResourceId.REACTION) == 1 and sheet(1).readied
    assert advance().is_success
    assert not sheet(1).readied and strike(plan).status_code == 409
    assert left(ResourceId.ACTION) == left(ResourceId.REACTION) == 1


@pytest.mark.parametrize("attack,face,damage", [
    ("club", 1, 0), ("club", 12, 5), ("club", 20, 7), ("unarmedStrike", 12, 4),
])
def test_off_turn(monkeypatch, attack, face, damage):
    plan = prepare()
    assert client.post(SECOND + "/movement?action=disengage&playerKey=dm&turnId=" + turn()).is_success
    before = participant_state(room().encounter, TARGET)
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 2)
    retry(monkeypatch, lambda: strike(plan, attackId=attack))
    assert room().hit_points.get(TARGET, 30) == 30 - damage
    assert not room().pending_rolls and not participant_state(room().encounter, ACTOR).activeActions
    assert participant_state(room().encounter, TARGET) == before
    assert not sheet(1).readied and left(ResourceId.REACTION) == 0
    assert strike(plan).status_code == 409 and normal_attack().status_code == 409
    assert advance().is_success and left(ResourceId.REACTION) == 1


@pytest.mark.parametrize("level,count", [(1, 1), (5, 2), (11, 3), (20, 4)])
def test_own_turn(monkeypatch, level, count):
    classes = room().party.members[0].sheet.classes
    classes[0] = replace(classes[0], level=level)
    server.save_room_to_disk(room())
    plan = prepare(own_turn=True)
    retry(monkeypatch, lambda: strike(plan))
    assert left(ResourceId.REACTION) == left(ResourceId.ACTION) == 0
    for _ in range(count - 1):
        assert normal_attack().is_success
    assert normal_attack().status_code == 409
    assert not participant_state(room().encounter, ACTOR).activeActions


def test_surge():
    start()
    assert normal_attack().is_success
    cards = deepcopy(room().pending_rolls)
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert declare("attack").is_success
    assert strike(sheet(1).readied[0].id).is_success
    assert room().pending_rolls == cards
    # Both the initial Attack and the readied Attack have one strike left.
    assert normal_attack().is_success and normal_attack().is_success
    assert normal_attack().status_code == 409


def test_denials():
    plan = prepare()
    assert not post(dict(id=plan, finished=True)).is_success
    for invalid in (dict(target=ACTOR), dict(target="player-3"), dict(target="missing"),
                    dict(confirmed=False), dict(attackId="dagger"), dict(attackId="main-hand"),
                    dict(weaponOption="unknown"), dict(withinFiveFeet=False),
                    dict(control="push", sizeAllowed=True, withinFiveFeet=False),
                    dict(control="grapple", attackId="club", sizeAllowed=True),
                    dict(control="prone"), dict(control="release", sizeAllowed=True)):
        assert 400 <= strike(plan, **invalid).status_code < 500, invalid
    for effect in ("slowed", "incapacitated"):
        assert condition(effect).is_success and not strike(plan).is_success
        assert condition(effect, False).is_success
    assert left(ResourceId.REACTION) == 1 and sheet(1).readied
    assert strike(plan).is_success


def test_weapon_chosen_on_trigger(monkeypatch):
    plan = prepare()
    club, dagger = room().party.members[0].sheet.equipment
    club.slot = EquipmentSlot.CARRIED
    dagger.slot = EquipmentSlot.MAIN_HAND
    server.save_room_to_disk(room())
    server.rooms.clear()
    attacks = {a["id"]: a for a in client.get(FIRST + "?playerKey=" + ACTOR).json()["sheet"]["attacks"]}
    assert attacks["dagger"]["readyEligible"]
    assert "throwStrength" in {o["id"] for o in attacks["dagger"]["readyOptions"]}
    assert not strike(plan, attackId="club").is_success
    assert not strike(plan, attackId="dagger", weaponOption="dexterity", withinFiveFeet=False).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 14 if b == 20 else 2)
    result = strike(plan, attackId="dagger", weaponOption="throwStrength", withinFiveFeet=False, distanceFeet=10, key="dm")
    assert result.is_success, result.text
    roll = result.json()["resolution"]["roll"]
    assert roll["attackRange"] == "ranged" and roll["attackAbility"] == "strength"
    assert roll["attackKind"] == "readied"


@pytest.mark.parametrize("ruling", ["dodge", "paralyzed", "prone"])
def test_dm_ruling(monkeypatch, ruling):
    plan = prepare()
    if ruling == "dodge":
        assert client.post(SECOND + "/dodge?playerKey=dm&turnId=" + turn()).is_success
        assert not strike(plan, key="dm").is_success
    else:
        assert condition(ruling, actor=2).is_success
    assert not strike(plan, defenderSeesAttacker=True).is_success and left(ResourceId.REACTION) == 1
    monkeypatch.setattr("random.randint", lambda a, b: 14 if b == 20 else 2)
    response = strike(plan, key="dm", defenderSeesAttacker=True)
    assert response.is_success, response.text
    resolution = response.json()["resolution"]
    if ruling == "dodge":
        assert resolution["roll"]["d20Disadvantage"]
    elif ruling == "prone":
        assert resolution["roll"]["d20Advantage"] and not resolution["roll"]["criticalHit"]
    else:
        assert resolution["targetHp"]["current"] == 23


@pytest.mark.parametrize("action,resist", [("grapple", False), ("prone", False), ("push", True)])
def test_unarmed_save(monkeypatch, action, resist):
    plan = prepare()
    monkeypatch.setattr("random.randint", lambda a, b: 20)
    response = strike(plan, control=action, sizeAllowed=True)
    assert response.is_success, response.text
    pending = room().pending_save.public()
    assert pending["dc"] == 14 and pending["abilities"] == ["strength", "dexterity"]
    assert advance().status_code == 409 and answer(key=1).status_code == 403
    retry(monkeypatch, lambda: answer("fail=false&ability=dexterity" if resist else "fail=true"))
    assert left(ResourceId.REACTION) == 0 and not sheet(1).readied
    assert not participant_state(room().encounter, ACTOR).activeActions
    assert (sheet().speed == 0) == (action == "grapple")
    assert (ConditionType.PRONE in sheet().conditions) == (action == "prone")
    if resist:
        assert any("resisted" in e.summary for e in room().events)


def test_inspiration(monkeypatch):
    plan = prepare()
    room().resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a, b: 12 if b == 20 else 2)
    assert strike(plan).is_success and room().pending_inspiration
    url = f"{BASE}/inspiration/{room().pending_inspiration.id}?playerKey={ACTOR}&dieIndex=0"
    retry(monkeypatch, lambda: client.post(url))
    assert room().hit_points[TARGET] == 25 and left(ResourceId.REACTION) == 0


def test_shield(monkeypatch):
    defender = room().party.members[1].sheet
    defender.classes = [WIZARD]
    defender.spells = [SHIELD]
    defender.armorClass = 12
    server.save_room_to_disk(room())
    plan = prepare()
    monkeypatch.setattr("random.randint", lambda a, b: 7 if b == 20 else 2)
    response = strike(plan)
    assert response.is_success, response.text
    prompt, = room().pending_resolution_prompts.values()
    assert prompt.label == "Shield" and prompt.ownerSheetId == TARGET
    assert prompt.id not in response.text and "choiceOptions" not in response.text
    assert advance().status_code == 409 and room().hit_points.get(TARGET, 30) == 30
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={TARGET}&choice=shield-1"
    retry(monkeypatch, lambda: client.post(url))
    assert left(ResourceId.REACTION) == left(ResourceId.REACTION, TARGET) == 0
    assert not sheet(1).readied and room().hit_points.get(TARGET, 30) == 30
    assert sheet().armorClass == 17


def test_competing_reaction():
    plan = prepare()
    response = client.post(SECOND + "/opportunity", params=dict(playerKey="dm", turnId=turn()),
                           json=dict(attacker=ACTOR, attackId="club", departure="own",
                                     visible=True, leaves=True, confirmed=True, withinFiveFeet=True))
    assert response.is_success, response.text
    assert strike(plan).status_code == 409 and left(ResourceId.REACTION) == 0
    assert sheet(1).readied and advance().is_success
    assert not sheet(1).readied and left(ResourceId.REACTION) == 1


def test_own_turn_control(monkeypatch):
    plan = prepare(own_turn=True)
    assert strike(plan, control="grapple", sizeAllowed=True).is_success
    retry(monkeypatch, answer)
    assert sheet().speed == 0 and left(ResourceId.REACTION) == 0
    assert normal_attack().is_success and normal_attack().status_code == 409


def test_forced_save(monkeypatch):
    plan = prepare()
    assert condition("paralyzed", actor=2).is_success
    retry(monkeypatch, lambda: strike(plan, control="prone", sizeAllowed=True))
    assert ConditionType.PRONE in sheet().conditions and not sheet(1).readied
    assert left(ResourceId.REACTION) == 0


@pytest.mark.parametrize("weapon", [EquipmentId.GLAIVE, EquipmentId.SHORTBOW])
def test_reach_and_ranged(monkeypatch, weapon):
    plan = prepare()
    item = equipment_item(weapon)
    item.slot = EquipmentSlot.TWO_HANDS
    item.inventoryManaged = True
    room().party.members[0].sheet.equipment = [item, equipment_item(EquipmentId.ARROWS)]
    server.save_room_to_disk(room())
    server.rooms.clear()
    attacks = client.get(FIRST + "?playerKey=" + ACTOR).json()["sheet"]["attacks"]
    option = next(a for a in attacks if a["id"] == item.id)
    assert option["readyEligible"]
    assert option["opportunityEligible"] == (weapon == EquipmentId.GLAIVE)
    monkeypatch.setattr("random.randint", lambda a, b: 12 if b == 20 else 2)
    response = strike(plan, attackId=item.id, withinFiveFeet=False, key="dm",
                      distanceFeet=80 if weapon == EquipmentId.SHORTBOW else None)
    assert response.is_success, response.text
    expected = "ranged" if weapon == EquipmentId.SHORTBOW else "melee"
    assert response.json()["resolution"]["roll"]["attackRange"] == expected


def test_known_charmer():
    from dnd_board.application.room_state import ActiveConcentration, ActiveConditionSource
    from dnd_board.character_sheet import SpellId

    plan = prepare()
    assert condition("charmed").is_success
    spell = SpellId.DOMINATE_PERSON
    room().active_concentrations[TARGET] = ActiveConcentration(
        TARGET, spell, "Dominate Person", [ActiveConditionSource(ACTOR, ConditionType.CHARMED, spell, TARGET)],
    )
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert strike(plan).status_code == strike(plan, control="push", sizeAllowed=True).status_code == 409
    assert left(ResourceId.REACTION) == 1 and sheet(1).readied


def test_private_concentration(monkeypatch):
    from dnd_board.application.room_state import ActiveConcentration
    from dnd_board.character_sheet import SpellId

    room().party.members[1].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    plan = prepare()
    room().active_concentrations[TARGET] = ActiveConcentration(TARGET, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a, b: 12 if b == 20 else 2)
    result = strike(plan)
    assert result.is_success and room().pending_save
    decision = room().pending_save.id
    assert "saveChoice" not in result.text and decision not in result.text
    for owner in (ACTOR, TARGET, "dm"):
        state = client.get(BASE + "/sheet?playerKey=" + owner).json()
        assert bool(state["pendingSaveChoices"]) == (owner != ACTOR)
    assert answer(key=1).status_code == 403
    retry(monkeypatch, answer)
    assert TARGET not in room().active_concentrations and room().hit_points[TARGET] == 25
    assert not sheet(1).readied and left(ResourceId.REACTION) == 0


@pytest.mark.parametrize("path", ["weapon", "control", "expire", "resolve"])
def test_followup_checkpoint(monkeypatch, path):
    from test_unarmed_actions import act

    plan = prepare(own_turn=True)
    assert strike(plan).is_success
    assert not sheet(1).readied and participant_state(room().encounter, ACTOR).activeActions
    if path == "resolve":
        monkeypatch.setattr("random.randint", lambda a, b: 12 if b == 20 else 2)
        before = room().hit_points.get(TARGET, 30)
        card = normal_attack().json()["roll"]["id"]
        retry(monkeypatch, lambda: client.post(f"{BASE}/rolls/{card}/resolve?playerKey=dm&targetSheetId={TARGET}"))
        assert room().hit_points[TARGET] == before - 5
    elif path == "control":
        assert act("prone", turn="&turnId=" + turn()).is_success
        retry(monkeypatch, answer)
        assert ConditionType.PRONE in sheet().conditions
    else:
        retry(monkeypatch, normal_attack if path == "weapon" else advance)
    assert not participant_state(room().encounter, ACTOR).activeActions
    assert normal_attack().status_code == 409


def test_visibility(monkeypatch):
    plan = prepare()
    assert strike(plan, targetSight="seen").status_code == 409
    monkeypatch.setattr("random.randint", lambda a, b: b)
    retry(monkeypatch, lambda: strike(plan, key="dm", targetSight="absent", defenderSeesAttacker=False))
    assert room().hit_points.get(TARGET, 30) == 30 and not left(ResourceId.REACTION)
