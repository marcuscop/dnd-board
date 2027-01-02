"""SRD 5.2.1 p. 15. A single qualifying enemy anywhere around the attacker suffices."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import AttackRangeType, ConditionType as C, SpellId
from dnd_board.rules.spells import wizard_spell_entry
from test_attack_visibility import drop, strike
from test_cast_payment import checkpoint
from test_declarations import ACTOR, BASE, FIRST, SECOND, PATH, client, decide, fire, policy, room, state


def ranged(client):
    state(client)
    room().party.members[0].sheet.attacks[0].attackRange = AttackRangeType.RANGED
    server.save_room_to_disk(room())


def assert_penalty(roll, die="2d20kl1"):
    assert roll["die"] == die and roll["d20Disadvantage"]
    assert sum(part["source"] == "Nearby enemy" for part in roll["modifierBreakdown"]) == 1


@pytest.mark.parametrize("enemy,options,die", [
    (FIRST, "", "2d20kl1"),
    (SECOND, "&withinFiveFeet=false", "2d20kl1"),
    (SECOND, "&defenderSeesAttacker=false", "d20"),
    (SECOND, "&targetSight=unseen", "2d20kl1"),
    ("@table", "&defenderSeesAttacker=false", "d20"),
])
def test_drop(client, enemy, options, die):
    ranged(client)
    url = drop(client)
    result = client.post(url + f"&preserveRoll=true&nearbyEnemy={enemy}" + options)
    assert result.is_success, result.text
    assert_penalty(result.json()["resolution"]["roll"], die)
    fresh = client.post(url).json()["resolution"]["roll"]
    assert fresh["die"] == "d20" and not fresh.get("d20Disadvantage")


@pytest.mark.parametrize("condition", [C.INCAPACITATED, C.UNCONSCIOUS, C.STUNNED, C.PARALYZED, C.PETRIFIED, C.DEAD])
def test_incapable(client, condition):
    ranged(client)
    room().condition_overrides[SECOND] = [condition]
    url = drop(client) + "&nearbyEnemy=" + SECOND
    assert client.post(url).status_code == 409 and room().pending_rolls
    if condition != C.DEAD:
        room().suppressed_conditions[SECOND] = [condition]
        assert_penalty(client.post(url).json()["resolution"]["roll"])


def test_sight_and_distance(client):
    ranged(client)
    url = drop(client)
    for enemy, detail in [(ACTOR, ""), ("missing", ""), (FIRST, "&targetSight=absent"),
                          (FIRST, "&withinFiveFeet=false"), (FIRST, "&defenderSeesAttacker=false")]:
        assert client.post(url + "&nearbyEnemy=" + enemy + detail).status_code == 409
    room().condition_overrides[SECOND] = [C.RESTRAINED]
    assert_penalty(client.post(url + "&nearbyEnemy=" + SECOND).json()["resolution"]["roll"])


def test_review(client, monkeypatch):
    ranged(client)
    key = strike(client, reviewSight=True, targets=json.dumps([FIRST])).json()["proposal"]["id"]
    def approve(owner="dm", **changes):
        return decide(client, key, owner=owner, **(dict(targets=[FIRST], targetSight="seen",
                      defenderSeesAttacker=True, nearbyEnemy=SECOND) | changes))
    assert approve(ACTOR).status_code == 403
    assert approve(targets=[SECOND], withinFiveFeet=False).status_code == 409
    room().condition_overrides[SECOND] = [C.STUNNED]
    assert approve().status_code == 409 and key in room().proposals and not room().roll_history
    room().condition_overrides.clear()
    active = room()
    checkpoint(monkeypatch, active, approve)
    assert_penalty(server.roll_payload_to_dict(active.roll_history[-1].resolution.roll))
    assert not room().proposals


@pytest.mark.parametrize("name,mode,ranged_roll", [
    ("fireBolt", "attack", True), ("fireBolt", "damage", True),
    ("shockingGrasp", "attack", False), ("shockingGrasp", "damage", False),
    ("scorchingRay", "damage", True), ("poisonSpray", "damage", True),
    ("chromaticOrb", "damage", True), ("iceKnife", "damage", True),
    ("rayOfSickness", "damage", True),
])
def test_spell(client, name, mode, ranged_roll):
    state(client)
    room().party.members[0].sheet.spells.extend(wizard_spell_entry(s) for s in [
        SpellId.SHOCKING_GRASP, SpellId.SCORCHING_RAY, SpellId.POISON_SPRAY,
        SpellId.CHROMATIC_ORB, SpellId.ICE_KNIFE, SpellId.RAY_OF_SICKNESS,
    ])
    args = dict(playerKey=ACTOR)
    if name in ("chromaticOrb", "iceKnife", "rayOfSickness"):
        args.update(spellSlotLevel=1)
    if name == "chromaticOrb":
        args.update(choiceIndex=0)
    if name == "scorchingRay":
        args.update(spellSlotLevel=2, instanceIndex=1)
    cast = client.post(f"{PATH}/spells/{name}/rolls/{mode}", params=args)
    assert cast.is_success, cast.text
    result = client.post(f"{BASE}/rolls/{cast.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId={FIRST}&nearbyEnemy={SECOND}")
    assert result.is_success, result.text
    roll = result.json()["resolution"]["roll"]
    if ranged_roll:
        assert_penalty(roll)
    else:
        assert roll["die"] == "d20" and not roll.get("d20Disadvantage")


def test_melee_and_save(client):
    url = drop(client)
    roll = client.post(url + "&nearbyEnemy=" + SECOND).json()["resolution"]["roll"]
    assert roll["die"] == "d20" and not roll.get("d20Disadvantage")
    assert policy(client).is_success
    key = fire(client, [FIRST]).json()["proposal"]["id"]
    assert decide(client, key, targets=[FIRST], nearbyEnemy=SECOND).status_code == 400


def test_held(monkeypatch):
    import test_projectiles as held
    c = held.setup(monkeypatch)
    assert held.hold(c, "fireBolt", slot=None).is_success and held.advance(c).is_success
    active = held.live()[0]
    active.condition_overrides[held.CASTER] = [C.INVISIBLE]
    server.save_room_to_disk(active)
    body = dict(id=held.plan().id, targets=[held.GUARD], confirmed=True, nearbyEnemy=held.GUARD)
    assert held.post(c, "release", body).status_code == 409
    assert held.post(c, "release", body | dict(defenderSeesAttacker=False), playerKey="dm").status_code == 409
    checkpoint(monkeypatch, active, lambda: held.post(c, "release", body, playerKey="dm"))
    assert_penalty(server.roll_payload_to_dict(active.roll_history[-1].resolution.roll))


def test_inspiration(client, monkeypatch):
    ranged(client)
    room().resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    key = strike(client, reviewSight=True, targets=json.dumps([FIRST])).json()["proposal"]["id"]
    result = decide(client, key, targets=[FIRST], nearbyEnemy=SECOND, targetSight="seen", defenderSeesAttacker=True)
    assert result.is_success, result.text
    active = room()
    pending = active.pending_inspiration
    assert pending and pending.roll.die == "2d20kl1"
    url = f"{BASE}/inspiration/{pending.id}?playerKey={ACTOR}&dieIndex=0"
    checkpoint(monkeypatch, active, lambda: client.post(url))
    assert_penalty(server.roll_payload_to_dict(active.roll_history[-1].resolution.roll))
