"""SRD 5.2.1 pp. 14–15, 177, 181, 184. Sight is specific to one attack pair."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from test_cast_payment import checkpoint
from test_declarations import ACTOR, BASE, FIRST, SECOND, PATH, client, decide, hp, room, state


def strike(client, **params):
    return client.post(PATH + "/rolls/attack", params=dict(playerKey=ACTOR, attackId="blade") | params)


def drop(client):
    roll = strike(client).json()["roll"]
    return BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=" + FIRST


@pytest.mark.parametrize("target,defender,die", [
    ("seen", True, "d20"), ("seen", False, "2d20kh1"),
    ("unseen", True, "2d20kl1"), ("unseen", False, "d20"),
])
def test_directions(client, target, defender, die):
    url = drop(client)
    result = client.post(
        url + f"&targetSight={target}&defenderSeesAttacker={defender}&preserveRoll=true")
    roll = result.json()["resolution"]["roll"]
    assert roll["die"] == die
    assert bool(roll.get("d20Advantage")) == (not defender)
    assert bool(roll.get("d20Disadvantage")) == (target == "unseen")
    fresh = client.post(url).json()["resolution"]["roll"]
    assert fresh["die"] == "d20" and not fresh.get("targetSight") and fresh.get("defenderSeesAttacker") is None


@pytest.mark.parametrize("condition", [C.INVISIBLE, C.HEAVILY_OBSCURED, C.BLINDED])
def test_special_senses(client, condition):
    state(client)
    room().condition_overrides.update({ACTOR:[condition], FIRST:[condition]})
    server.save_room_to_disk(room())
    url = drop(client)
    seen = client.post(url + "&targetSight=seen&defenderSeesAttacker=true&preserveRoll=true").json()["resolution"]["roll"]
    assert bool(seen.get("d20Advantage")) == bool(seen.get("d20Disadvantage")) == (condition == C.BLINDED)
    result = client.post(url + "&targetSight=unseen&defenderSeesAttacker=false").json()["resolution"]["roll"]
    assert result["d20Advantage"] and result["d20Disadvantage"] and result["die"] == "d20"


def test_absent(client, monkeypatch):
    monkeypatch.setattr("random.randint", lambda a, b: b)
    url = drop(client)
    assert client.post(url + "&targetSight=guess").status_code == 422

    def attempt():
        response = client.post(url + "&targetSight=absent&defenderSeesAttacker=true")
        if response.is_success:
            result = response.json()["resolution"]
            roll = result["roll"]
            assert roll["dice"] == [20, 20] and not roll["attackHit"] and not roll.get("criticalHit")
            assert result["targetHp"]["current"] == 100 and not room().pending_rolls
        return response

    checkpoint(monkeypatch, room(), attempt)
    assert hp(client) == [40, 100, 100]


def test_review(client, monkeypatch):
    state(client)
    server.save_room_to_disk(room())
    assert strike(client, reviewSight=True).status_code == 400
    proposal = strike(client, reviewSight=True, targets=json.dumps([FIRST])).json()["proposal"]
    assert proposal["reviewSight"]
    key = proposal["id"]
    assert decide(client, key, owner=ACTOR, targetSight="seen", defenderSeesAttacker=False).status_code == 403
    assert decide(client, key, targetSight="seen").status_code == 409
    assert decide(client, key, defenderSeesAttacker=True).status_code == 409
    assert not room().roll_history
    monkeypatch.setattr("random.randint", lambda a, b: b)
    def approve():
        response = decide(client, key, targets=[SECOND], targetSight="absent", defenderSeesAttacker=False)
        assert (key in room().proposals) == (not response.is_success)
        return response
    checkpoint(monkeypatch, room(), approve)
    assert hp(client) == [40, 100, 100]


def test_held(monkeypatch):
    from test_projectiles import setup, hold, release, post, GUARD, plan, live, advance, hp
    c = setup(monkeypatch, face=20)
    assert hold(c, "fireBolt", slot=None).is_success and advance(c).is_success
    assert release(c, targets=[GUARD], targetSight="seen").status_code == 409
    data = dict(id=plan().id, targets=[GUARD], confirmed=True, targetSight="absent")
    assert post(c, "release", data, playerKey="dm").is_success
    assert hp() == 20 and not live()[0].active_concentrations


@pytest.mark.parametrize("visible", [False, True])
def test_uncanny(client, monkeypatch, visible):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType

    state(client)
    room().party.members[1].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 5)]
    server.save_room_to_disk(room())
    url = drop(client) + f"&targetSight=seen&defenderSeesAttacker={visible}"
    if visible:
        prompt = client.post(url).json()["prompt"]
        assert prompt["label"] == "Uncanny Dodge"
        url = BASE + "/resolution-prompts/" + prompt["id"] + "/respond?playerKey=" + FIRST + "&use=true"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert hp(client)[1] == (98 if visible else 96)
