"""SRD pp. 7, 15, 186, 191. Judge the attacker’s distance separately on each roll."""
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    ConditionType as C, SpellId, attack_needs_distance, attack_roll_with_target_condition_modifiers,
    build_attack_roll_payload, build_spell_attack_roll_payload,
)
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_critical_range import BASE, fighters
from test_declarations import ACTOR, FIRST, SECOND, PATH, client, decide, policy, room, state


@pytest.mark.parametrize("ranged", [False, True])
def test_drop(monkeypatch, ranged):
    fighters(1, False, 40, ranged=ranged, reach=not ranged)
    c = TestClient(server.app)
    target = BASE + "/sheet/player-2"
    assert c.post(target + "/conditions/prone?playerKey=dm&active=true").is_success
    projected = c.get(target + "?playerKey=dm").json()["sheet"]
    assert projected["attackNeedsDistance"] and not projected["criticalOnCloseHit"]
    monkeypatch.setattr("random.randint", lambda a, b: 10 if b == 20 else 2)
    card = c.post(BASE + "/sheet/player-1/rolls/attack?attackId=axe&playerKey=player-1").json()["roll"]
    url = BASE + "/rolls/" + card["id"] + "/resolve?targetSheetId=player-2&playerKey=dm"
    assert c.post(url).status_code == 409
    for close in (True, False):
        assert c.post(url).status_code == 409
        result = c.post(url + f"&preserveRoll=true&withinFiveFeet={close}").json()["resolution"]["roll"]
        assert result["die"] == ("2d20kh1" if close else "2d20kl1")
        assert result["dice"] == [10, 10] and not result["criticalHit"]
        assert result["advantageConditions" if close else "disadvantageConditions"] == ["prone"]
    assert c.post(target + "/conditions/prone?playerKey=dm&active=false").is_success
    assert c.post(url).json()["resolution"]["roll"]["dice"] == [10]


@pytest.mark.parametrize("effect,near,far", [
    ("normal", "2d20kh1", "2d20kl1"), ("attacker", "d20", "2d20kl1"),
    ("dodge", "d20", "2d20kl1"), ("unseen", "2d20kh1", "d20"),
    ("restrained", "2d20kh1", "d20"), ("paralyzed", "2d20kh1", "d20"),
    ("unconscious", "2d20kh1", "d20"), ("immune", "d20", "d20"),
    ("suppressed", "d20", "d20"), ("immune unconscious", "2d20kh1", "2d20kh1"),
])
def test_spell_interactions(monkeypatch, effect, near, far):
    caster = fighters(1, False)
    target = server.token_to_sheet(server.rooms["critical-range"].tokens["player-2"], "critical-range")
    target.conditions = [C.PRONE]
    if effect == "attacker":
        caster.conditions = [C.PRONE]
    if effect in ("restrained", "paralyzed"):
        target.conditions.append(C[effect.upper()])
    if "unconscious" in effect:
        target.conditions = [C.UNCONSCIOUS]
    if "immune" in effect:
        target.conditionImmunities = [C.PRONE]
    if effect == "suppressed":
        target.suppressedConditions = [C.PRONE]
    target.dodging = effect in ("dodge", "unseen")
    assert attack_needs_distance(target) == (effect not in ("immune", "suppressed"))
    monkeypatch.setattr("random.randint", lambda *_: 11)
    roll = build_spell_attack_roll_payload(caster, caster.owner, wizard_spell_entry(SpellId.FIRE_BOLT))
    for close, expected in ((True, near), (False, far)):
        result = attack_roll_with_target_condition_modifiers(
            replace(roll, withinFiveFeet=close, defenderSeesAttacker=(effect == "dodge") if target.dodging else None), target, caster)
        assert result.die == expected
        assert result.criticalOnHit == (close and (effect == "paralyzed" or "unconscious" in effect))


@pytest.mark.parametrize("retarget", [False, True])
def test_review(client, monkeypatch, retarget):
    state(client)
    room().condition_overrides[FIRST] = [C.PRONE]
    server.save_room_to_disk(room())
    if retarget:
        assert policy(client).is_success
    response = client.post(PATH + "/rolls/attack", params={
        "playerKey": ACTOR, "attackId": "blade", "targets": json.dumps([SECOND if retarget else FIRST])})
    key = response.json()["proposal"]["id"]
    assert decide(client, key, targets=[FIRST]).status_code == 409
    assert not room().roll_history
    checkpoint(monkeypatch, room(), lambda: decide(client, key, targets=[FIRST], withinFiveFeet=True))
    assert room().hit_points[FIRST] < 100 and room().hit_points.get(SECOND, 100) == 100


def test_held_spell(monkeypatch):
    from test_projectiles import setup, hold, release, post, GUARD, plan, live, advance, hp
    c = setup(monkeypatch)
    assert hold(c, "fireBolt", slot=None).is_success and advance(c).is_success
    live()[0].condition_overrides[GUARD] = [C.PRONE]
    server.save_room_to_disk(live()[0])
    assert release(c, targets=[GUARD], withinFiveFeet=True).status_code == 409
    data = dict(id=plan().id, targets=[GUARD], confirmed=True)
    assert post(c, "release", data, playerKey="dm").status_code == 409
    monkeypatch.setattr("random.randint", lambda a, b: next(faces) if b == 20 else 2)
    faces = iter([15, 1])
    assert post(c, "release", dict(data, withinFiveFeet=False), playerKey="dm").is_success
    assert hp() == 20 and not live()[0].active_concentrations
