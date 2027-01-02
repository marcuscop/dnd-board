"""SRD 5.2.1 pp. 14, 62, 183–184. Hide has its own source and discovery DC."""
import pytest

from dnd_board import server
from dnd_board.application.encounter_service import _initiative_roll
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType as C, SpellId
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_fall_reaction import decide, policy
from test_first_aid import A, B
from test_ready_attack import left
from test_spell_knockout import prepare_spell
from test_unarmed_actions import BASE, act, answer, client, party, room, sheet


def attempt(actor=A, user=None, stamp=None, **data):
    params = dict(playerKey=user or actor)
    if room().encounter:
        params["turnId"] = stamp or turn()
    return client.post(f"{BASE}/sheet/{actor}/hide", params=params, json=data)


def hide(cover="Heavily Obscured", unseen=True, **options):
    return attempt(cover=cover, unseen=unseen, **options)


def search(revision, **options):
    return attempt(B, **(dict(target=A, revision=revision, enemy=True, cue="other") | options))


def end(revision, reason="Noise louder than a whisper", user=A):
    return client.post(FIRST + "/hide/end", params=dict(playerKey=user, reason=reason, revision=revision))


def face(monkeypatch, value=18):
    monkeypatch.setattr("random.randint", lambda a, b: min(value, b))


@pytest.mark.parametrize("cover,total", [("Three-Quarters Cover", 14), ("Three-Quarters Cover", 15),
                                         ("Total Cover", 19), ("Heavily Obscured", 20)])
def test_attempt(monkeypatch, cover, total):
    start()
    face(monkeypatch, total)
    checkpoint(monkeypatch, room(), lambda: hide(cover))
    assert not left(ResourceId.ACTION) and not room().pending_rolls
    assert bool(sheet(1).hidden) == (total >= 15)
    if total >= 15:
        assert sheet(1).hidden.dc == total and C.INVISIBLE not in sheet(1).conditions
    assert advance().is_success and bool(sheet(1).hidden) == (total >= 15)


def test_limits(monkeypatch):
    start()
    for params in [dict(unseen=False), dict(cover="Half Cover"), dict(cover="Larger creature"),
                   dict(bonus=True), dict(stamp="old"), dict(user=B), dict(actor=B)]:
        assert not hide(**params).is_success
    assert condition("incapacitated").is_success and not hide().is_success
    assert not room().hiding and left(ResourceId.ACTION) == 1


def test_cunning(monkeypatch):
    room().party.members[0].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 2)]
    room().party.members[0].sheet.race = "Halfling"
    server.save_room_to_disk(room())
    start()
    face(monkeypatch, 1)
    result = hide("Larger creature", bonus=True)
    assert result.is_success, (result.text, sheet(1).race, sheet(1).bonusHide)
    assert not hide(bonus=True).is_success and not left(ResourceId.BONUS_ACTION)
    assert left(ResourceId.ACTION) and hide().is_success


@pytest.mark.parametrize("kind", ["inspiration", "lucky"])
def test_kept(monkeypatch, kind):
    if kind == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    else:
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    start()
    face(monkeypatch, 2)
    result = hide().json()
    assert not room().hiding and hide().status_code == 409
    if kind == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    face(monkeypatch)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).hidden.dc == 18 and not left(ResourceId.ACTION)


def test_review(monkeypatch):
    policy()
    face(monkeypatch)
    proposal = hide().json()["proposal"]
    assert "Heavily Obscured" in proposal["label"] and not room().hiding
    assert decide(proposal["id"], owner=A).status_code == 403
    checkpoint(monkeypatch, room(), lambda: decide(proposal["id"]))
    revision = sheet(1).hidden.revision
    key = search(revision).json()["proposal"]["id"]
    assert end(revision).is_success
    assert decide(key).status_code == 409 and not room().hiding


def test_discovery(monkeypatch):
    face(monkeypatch)
    revision = hide().json()["roll"]["id"]
    assert not hide().is_success
    assert not search("old").is_success and not search(revision, enemy=False).is_success
    assert condition("deafened", actor=2).is_success
    assert search(revision, cue="hearing").json()["roll"]["automaticCheckFailure"]
    face(monkeypatch, 17)
    assert not search(revision).json()["roll"]["testSucceeded"] and sheet(1).hidden
    start()
    assert advance().is_success
    face(monkeypatch)
    checkpoint(monkeypatch, room(), lambda: search(revision))
    assert not sheet(1).hidden and not left(ResourceId.ACTION, B)


@pytest.mark.parametrize("reason", ["Noise louder than a whisper", "Enemy found", "DM correction"])
def test_sources(monkeypatch, reason):
    face(monkeypatch)
    assert condition("invisible").is_success
    revision = hide().json()["roll"]["id"]
    assert end(revision, "Whisper").status_code == 422
    if reason != "Noise louder than a whisper":
        assert end(revision, reason).status_code == 403
    assert end("old", reason, "dm").status_code == 409
    checkpoint(monkeypatch, room(), lambda: end(revision, reason, "dm"))
    assert not sheet(1).hidden and C.INVISIBLE in sheet(1).conditions
    assert hide().is_success and condition("invisible", False).is_success
    assert sheet(1).hidden and _initiative_roll(sheet(1), False).d20Advantage


def test_attack(monkeypatch):
    face(monkeypatch)
    assert hide().is_success
    assert _initiative_roll(sheet(1), False).d20Advantage
    assert len(_initiative_roll(sheet(1), True).dice) == 1
    assert act().is_success and answer().is_success and sheet(1).hidden
    face(monkeypatch, 1)

    def attack():
        result = client.post(FIRST + "/rolls/attack?attackId=unarmedStrike&playerKey=player-1")
        if result.is_success:
            assert result.json()["roll"]["advantageConditions"] == ["invisible"]
        return result

    checkpoint(monkeypatch, room(), attack)
    assert not sheet(1).hidden and any("Reveal location" in event.summary for event in room().events)


@pytest.mark.parametrize("spell,hidden", [(SpellId.FIRE_BOLT, False), (SpellId.MIND_SPIKE, True)])
def test_spell(monkeypatch, spell, hidden):
    prepare_spell(spell)
    face(monkeypatch)
    assert hide().is_success
    path = "fireBolt" if spell == SpellId.FIRE_BOLT else "mindSpike"
    def cast():
        result = client.post(FIRST + f"/spells/{path}/rolls/damage?playerKey=player-1" + ("&spellSlotLevel=2" if hidden else ""))
        if result.is_success:
            assert not result.json()["roll"].get("advantageConditions")
        return result
    checkpoint(monkeypatch, room(), cast)
    assert bool(sheet(1).hidden) == hidden


def test_other_grant(monkeypatch):
    from dnd_board.character_sheet import SheetFeature, TimeEconomy
    from dnd_board.rules.shared.effects import FeatureMechanics
    room().party.members[0].sheet.features = [
        SheetFeature("escape", "Escape", "Test", TimeEconomy.BONUS_ACTION, "", mechanics=FeatureMechanics(bonusHide=True))
    ]
    server.save_room_to_disk(room())
    start()
    face(monkeypatch)
    result = hide(bonus=True)
    assert "Escape · Hide" in result.json()["roll"]["label"]
    assert sheet(1).hidden and left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)


@pytest.mark.parametrize("source", ["hidden", "immune", "suppressed"])
def test_incoming(monkeypatch, source):
    if source == "immune":
        room().party.members[0].sheet.conditionImmunities = [C.INVISIBLE]
    if source == "suppressed":
        room().suppressed_conditions[A] = [C.INVISIBLE]
    server.save_room_to_disk(room())
    face(monkeypatch)
    assert hide().is_success
    assert bool(_initiative_roll(sheet(1), False).d20Advantage) == (source == "hidden")
    card = client.post(BASE + "/sheet/player-2/rolls/attack?attackId=unarmedStrike&playerKey=player-2").json()["roll"]
    path = BASE + "/rolls/" + card["id"] + "/resolve?targetSheetId=player-1&playerKey=dm"
    seen = client.post(path + "&targetSight=seen&preserveRoll=true").json()["resolution"]["roll"]
    assert not seen.get("d20Disadvantage")
    normal = client.post(path).json()["resolution"]["roll"]
    assert bool(normal.get("d20Disadvantage")) == (source == "hidden")
    assert sheet(1).hidden
    if source == "suppressed":
        assert end(sheet(1).hidden.revision).is_success
        assert C.INVISIBLE not in sheet(1).suppressedConditions


def test_reaction(monkeypatch):
    from test_opportunity import react, remaining
    face(monkeypatch)
    assert hide(actor=B).is_success
    start()
    face(monkeypatch, 1)

    def attempt_reaction():
        result = react()
        if result.is_success:
            roll = result.json()["resolution"]["roll"]
            assert not roll["attackHit"] and roll["d20Advantage"]
        return result

    checkpoint(monkeypatch, room(), attempt_reaction)
    assert not sheet().hidden and not remaining()
    assert sum("Reveal location" in e.summary for e in room().events) == 1


def test_declined_cast(monkeypatch):
    prepare_spell(SpellId.FIRE_BOLT)
    face(monkeypatch)
    assert hide().is_success
    policy("approval")
    path = FIRST + "/spells/fireBolt/rolls/damage?playerKey=player-1"
    proposal = client.post(path).json()["proposal"]
    assert decide(proposal["id"], "decline").is_success and sheet(1).hidden
    assert client.post(FIRST + "/voice-blocked?playerKey=dm&active=true").is_success
    assert client.post(path).status_code == 409 and sheet(1).hidden
