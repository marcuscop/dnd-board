"""Cover is evaluated separately for each origin and recipient. SRD pp. 14–15, 106, 177, 179."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityType, ConditionType as C, Cover, SpellId, active_cover_conditions, build_saving_throw_roll_payload,
    cover_from_origin, with_cover,
)
from test_attack_visibility import drop, strike
from test_cast_payment import checkpoint
from test_declarations import ACTOR, BASE, FIRST, SECOND, PATH, client, decide, fire, hp, payment, policy, room, state


def recorded(client, *degrees):
    state(client)
    room().condition_overrides[FIRST] = list(degrees)
    server.save_room_to_disk(room())


@pytest.mark.parametrize("degrees,degree,bonus", [
    ([C.HALF_COVER], Cover.HALF, 2),
    ([C.THREE_QUARTERS_COVER, C.HALF_COVER], Cover.THREE_QUARTERS, 5),
    ([C.HALF_COVER, C.FULL_COVER, C.THREE_QUARTERS_COVER], Cover.TOTAL, 0),
])
def test_strongest(client, degrees, degree, bonus):
    recorded(client, *degrees)
    target = server.token_to_sheet(room().tokens[FIRST], room().id)
    assert cover_from_origin(target) == degree and target.armorClass == 10 + bonus
    assert len(active_cover_conditions(target)) == 1
    for ability, expected in [(AbilityType.DEXTERITY, bonus), (AbilityType.WISDOM, 0)]:
        assert build_saving_throw_roll_payload(target, FIRST, ability).total == 6 + expected
    assert with_cover(target, Cover.CLEAR).armorClass == 10
    assert target.conditions == degrees


@pytest.mark.parametrize("degree,bonus", [("half", 2), ("threeQuarters", 5), ("clear", 0)])
def test_direction(client, degree, bonus):
    recorded(client, C.THREE_QUARTERS_COVER)
    url = drop(client)
    assert client.post(url + "&cover=total&targetSight=seen").status_code == 409
    assert client.post(url + "&cover=invalid").status_code == 422
    result = client.post(url + f"&cover={degree}&preserveRoll=true").json()["resolution"]
    assert result["targetArmorClass"] == 10 + bonus
    assert result["roll"]["attackHit"] == (result["roll"]["total"] >= 10 + bonus)
    assert result["roll"]["die"] == "d20"
    assert client.post(url).json()["resolution"]["targetArmorClass"] == 15
    server.rooms.clear()
    assert state(client)["sheets"][1]["armorClass"] == 15


def test_direct(client, monkeypatch):
    recorded(client, C.FULL_COVER)
    targets = json.dumps([FIRST])
    assert strike(client, targets=targets, cover="clear").status_code == 409
    assert not room().roll_history
    key = strike(client, targets=targets, reviewSight=True).json()["proposal"]["id"]
    def rule(owner="dm", **cover):
        return decide(client, key, owner=owner, targets=[FIRST], targetSight="seen", defenderSeesAttacker=True, cover=cover)
    assert rule(ACTOR, **{FIRST:"clear"}).status_code == 403
    assert rule(**{SECOND:"half"}).status_code == 400
    assert rule().status_code == rule(**{FIRST:"total"}).status_code == 409
    assert key in room().proposals and not room().roll_history
    checkpoint(monkeypatch, room(), lambda: rule(**{FIRST:"clear"}))
    assert hp(client)[1] < 100 and room().condition_overrides[FIRST] == [C.FULL_COVER]


def test_clear_path(client):
    from dnd_board.rules.spells import cleric_spell_entry
    recorded(client, C.FULL_COVER)
    room().party.members[0].sheet.spells.append(cleric_spell_entry(SpellId.CURE_WOUNDS))
    path = PATH + "/spells/cureWounds/rolls/healing?playerKey=player-1&spellSlotLevel=1"
    assert client.post(path + "&targets=" + json.dumps([FIRST])).status_code == 409
    assert not room().roll_history


@pytest.mark.parametrize("degree,expected", [("half", 2), ("threeQuarters", 5)])
def test_area(client, monkeypatch, degree, expected):
    recorded(client, C.FULL_COVER)
    assert policy(client).is_success
    key = fire(client).json()["proposal"]["id"]
    assert decide(client, key, targets=[FIRST, SECOND]).status_code == 409
    assert payment() == 2
    monkeypatch.setattr("random.randint", lambda a,b: 15 - expected if b == 20 else 2)
    def resolve():
        return decide(client, key, targets=[FIRST, SECOND], cover={FIRST:degree, SECOND:"clear"})
    checkpoint(monkeypatch, room(), resolve)
    assert hp(client) == [40, 92, 84]
    assert payment() == 1 and room().condition_overrides[FIRST] == [C.FULL_COVER]


def test_save_pause(client, monkeypatch):
    assert policy(client).is_success
    assert client.post(f"{BASE}/sheet/{FIRST}/save-preference?playerKey=dm&enabled=true").is_success
    key = fire(client).json()["proposal"]["id"]
    monkeypatch.setattr("random.randint", lambda a,b: 10 if b == 20 else 2)
    assert decide(client, key, targets=[FIRST, SECOND], cover={SECOND:"threeQuarters", FIRST:"half"}).is_success
    url = f"{BASE}/save-choices/{room().pending_save.id}?playerKey={FIRST}&fail=false"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert hp(client) == [40, 84, 92]


def test_sacred_flame(client, monkeypatch):
    from dnd_board.rules.spells import cleric_spell_entry
    recorded(client, C.THREE_QUARTERS_COVER)
    room().party.members[0].sheet.spells.append(cleric_spell_entry(SpellId.SACRED_FLAME))
    monkeypatch.setattr("random.randint", lambda a,b: 10 if b == 20 else 2)
    result = client.post(PATH + "/spells/sacredFlame/rolls/damage", params=dict(playerKey=ACTOR, targets=json.dumps([FIRST])))
    assert result.is_success, result.text
    assert hp(client)[1] < 100
    recorded(client, C.FULL_COVER)
    assert client.post(PATH + "/spells/sacredFlame/rolls/damage",
                       params=dict(playerKey=ACTOR, targets=json.dumps([FIRST]))).status_code == 409


def test_shield(monkeypatch):
    import test_shield as shield
    c = shield.setup(monkeypatch, face=8)
    roll = shield.cast_turn(c, "fireBolt", kind="attack").json()["roll"]
    url = f"{shield.BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={shield.GUARD}&cover=half"
    assert c.post(url).is_success
    answer = shield.prompt_url() + "shield-1"
    def finish():
        response = c.post(answer)
        if response.is_success:
            result = response.json()["resolution"]
            assert result["targetArmorClass"] == 17 and not result["roll"]["attackHit"]
        return response
    shield.retry(monkeypatch, finish)
    assert shield.guard().armorClass == 15


def test_held(monkeypatch):
    import test_projectiles as held
    c = held.setup(monkeypatch, face=5)
    assert held.hold(c, "fireBolt", slot=None).is_success
    assert held.advance(c).is_success
    body = dict(id=held.plan().id, targets=[held.GUARD], confirmed=True, cover="threeQuarters")
    assert held.post(c, "release", body).status_code == 409
    assert held.post(c, "release", body | dict(cover="total"), playerKey="dm").status_code == 409
    checkpoint(monkeypatch, held.live()[0], lambda: held.post(c, "release", body, playerKey="dm"))
    assert held.hp() == 20


def test_volley(monkeypatch):
    import test_volley as darts
    c = darts.setup(monkeypatch)
    darts.campaign().condition_overrides[darts.GUARD] = [C.FULL_COVER]
    assert darts.volley(c).status_code == 409
    assert not darts.campaign().selection


@pytest.mark.parametrize("explicit", [True, False])
def test_caster_in_area(client, explicit):
    assert policy(client).is_success
    if not explicit:
        room().condition_overrides[ACTOR] = [C.FULL_COVER]
        server.save_room_to_disk(room())
    targets = [ACTOR, FIRST]
    key = fire(client, targets).json()["proposal"]["id"]
    ruling = {ACTOR:"total"} if explicit else {}
    assert decide(client, key, targets=targets, cover=ruling).status_code == 409
    assert key in room().proposals and payment() == 2 and hp(client) == [40, 100, 100]
    assert decide(client, key, targets=targets, cover={ACTOR:"clear"}).is_success
    assert payment() == 1 and hp(client) == [24, 84, 100]


@pytest.mark.parametrize("explicit", [True, False])
def test_caster_drop(client, explicit):
    state(client)
    if not explicit:
        room().condition_overrides[ACTOR] = [C.FULL_COVER]
    result = fire(client, [])
    assert result.is_success, result.text
    url = f"{BASE}/rolls/{result.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId={ACTOR}"
    assert client.post(url + ("&cover=total" if explicit else "")).status_code == 409
    assert hp(client)[0] == 40 and payment() == 1 and room().pending_rolls
    assert client.post(url + "&cover=clear").is_success
    assert hp(client)[0] == 24 and payment() == 1
    assert client.post(url + "&cover=clear").status_code == 404
