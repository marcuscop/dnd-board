"""Secondary checks follow the same roller decisions as standalone checks."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, BattleMasterManeuverType, CharacterClassLevel, ClassOptionKind, ClassOptionSelection, ClassType,
)
from dnd_board.rules.classes.fighter.base import FighterSubclassType
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition
from test_lighting import A, B
from test_unarmed_actions import BASE, client, party, room


def contest(monkeypatch, owners=(B,), dice=(1, 9, 4, 19)):
    source, target, _ = room().party.members
    source.sheet.classes = [CharacterClassLevel(
        ClassType.FIGHTER, 3, subclass=FighterSubclassType.BATTLE_MASTER,
        classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.GRAPPLING_STRIKE)],
    )]
    target.abilityScores = AbilityScores(10, 16, 10, 10, 10, 10)
    for member in (source, target):
        if member.id in owners:
            member.sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    faces = iter(dice)
    monkeypatch.setattr("random.randint", lambda *_: next(faces))
    roll = client.post(FIRST + "/resources/superiorityDice/rolls/grapplingStrike?playerKey=" + A).json()["roll"]
    return client.post(BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=" + B)


def answer(prompt, actor=B, use=True):
    return client.post(BASE + "/resolution-prompts/" + prompt["id"] + "/respond",
                       params=dict(playerKey=actor, use=use))


@pytest.mark.parametrize("use", [True, False])
def test_defender(party, monkeypatch, use):
    result = contest(monkeypatch).json()
    assert "prompt" in result
    prompt = result["prompt"]
    assert prompt["ownerSheetId"] == B and prompt["pendingRoll"]["checkSkill"] == "acrobatics"
    assert answer(prompt, A).status_code == 403
    assert condition("poisoned").status_code == 409
    resolved = answer(prompt, use=use).json()["resolution"]
    assert [r["dice"] for r in resolved["responseRolls"]] == [[9], [4, 19] if use else [4]]
    assert ("grappled" in resolved["targetConditions"]) != use
    assert not answer(prompt).is_success


@pytest.mark.parametrize("use", [True, False])
def test_checkpoint(party, monkeypatch, use):
    prompt = contest(monkeypatch).json()["prompt"]
    results = []

    def finish():
        result = answer(prompt, use=use)
        if result.status_code == 503:
            assert list(room().nested_checks) == [prompt["id"]]
            assert answer(prompt, use=not use).status_code == 409
        if result.is_success:
            results.append(result.json()["resolution"])
        return result

    checkpoint(monkeypatch, room(), finish)
    assert len(results) == 1 and not room().nested_checks
    assert room().resource_uses.get(B, {}).get("luckPoints", 3) == (2 if use else 3)


def test_both(party, monkeypatch):
    first = contest(monkeypatch, (A, B), dice=(1, 3, 15, 5, 18)).json()["prompt"]
    assert first["ownerSheetId"] == A and first["pendingRoll"]["checkSkill"] == "athletics"
    result = answer(first, A).json()
    assert "prompt" not in result and "resolution" not in result
    second, = room().pending_resolution_prompts.values()
    assert second.ownerSheetId == B and list(room().nested_checks) == [second.id]
    assert not answer(first, A).is_success
    resolved = answer(dict(id=second.id), "dm").json()["resolution"]
    assert [r["dice"] for r in resolved["responseRolls"]] == [[3, 15], [5, 18]]
    assert not room().nested_checks
    assert [room().resource_uses[key]["luckPoints"] for key in (A, B)] == [1, 2]


@pytest.mark.parametrize("reroll_first", [True, False])
def test_inspiration(party, monkeypatch, reroll_first):
    room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    choice = contest(monkeypatch, dice=(1, 9, 4, 6, 20)).json()["inspiration"]
    url = BASE + "/inspiration/" + choice["id"] + "?playerKey=dm"
    result = client.post(url + ("&dieIndex=0" if reroll_first else "")).json()
    prompt = result["prompt"]
    assert prompt["pendingRoll"]["dice"] == ([6] if reroll_first else [4])
    result = answer(prompt, "dm").json()
    if not reroll_first:
        choice = result["inspiration"]
        assert not room().nested_checks
        url = BASE + "/inspiration/" + choice["id"] + "?playerKey=" + B + "&dieIndex=1"

        def finish():
            response = client.post(url)
            if response.is_success:
                assert response.json()["resolution"]["responseRolls"][1]["dice"] == [4, 20]
            return response
        checkpoint(monkeypatch, room(), finish)
    else:
        assert result["resolution"]["responseRolls"][1]["dice"] == [6, 20]
    assert room().resource_uses[B]["heroicInspiration"] == 0
    assert room().resource_uses[B]["luckPoints"] == 2


def test_footwear(party, monkeypatch):
    from test_footwear import KIT, grant, modify
    monkeypatch.setattr("random.randint", lambda *_: 15)
    assert modify(grant(KIT)).is_success
    prompt = contest(monkeypatch, dice=(1, 9, 4, 14)).json()["prompt"]
    assert not room().footwear and prompt["pendingRoll"]["dice"] == [4, 14]
    result = answer(prompt).json()["resolution"]
    assert result["responseRolls"][1]["dice"] == [4, 14]
    assert not room().footwear and not result["targetConditions"]


def test_cancellation(party, monkeypatch):
    assert condition("poisoned", actor=2).is_success
    prompt = contest(monkeypatch, dice=(1, 9, 19, 2)).json()["prompt"]
    assert prompt["pendingRoll"]["dice"] == [19, 2]
    result = answer(prompt).json()["resolution"]
    assert result["responseRolls"][1]["dice"] == [19]
    assert result["targetConditions"] == ["poisoned"]
