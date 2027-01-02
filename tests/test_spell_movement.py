"""SRD pp. 10, 118–119, 129, 179–181. Movement grants during Concentration."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import MovementAction as M, MovementRate, SpeedMode, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry, druid_spell_entry
from test_cast_payment import checkpoint
from test_descent_sources import cycle
from test_dodge import FIRST, advance, condition, start, turn
from test_extra_attack import build
from test_fall_reaction import A, B, decide, policy, setup, slots
from test_movement_actions import check, move
from test_prone_movement import travel
from test_ready_attack import left, retry
from test_unarmed_actions import BASE, client, party, room, sheet


def prepare(encounter=True, rogue=False):
    build(WIZARD=3, DRUID=7, ROGUE=2 if rogue else 1)
    actor = room().party.members[0].sheet
    actor.spells = [wizard_spell_entry(SpellId.EXPEDITIOUS_RETREAT), druid_spell_entry(SpellId.CONJURE_WOODLAND_BEINGS)]
    actor.specialSpeeds = [MovementRate(SpeedMode.FLY, 50)]
    server.save_room_to_disk(room())
    if encounter:
        start()


def cast(wood=False, **kwargs):
    spell = "conjureWoodlandBeings" if wood else "expeditiousRetreat"
    params = dict(playerKey=A, componentsConfirmed=True, spellSlotLevel=4 if wood else 1)
    if room().encounter:
        params["turnId"] = turn()
    return client.post(f"{FIRST}/spells/{spell}/rolls/effect", params=params | kwargs)


def grant():
    active = sheet(1).activeConcentration
    return active.movementSpell if active else None


def end(stamp, owner=A):
    return client.post(FIRST + "/movement-spell/end", params=dict(playerKey=owner, startedAt=stamp))


def test_dash(monkeypatch):
    prepare()
    assert travel("move", 10).is_success
    checkpoint(monkeypatch, room(), lambda: cast(dashMode="fly", spellSlotLevel=2))
    assert sheet(1).dashes == (MovementRate(SpeedMode.FLY, 50),)
    assert sheet(1).movementSpent == 10 and check().json()["provokes"]
    assert grant().remaining == 100 and grant().level == 2
    assert left(R.ACTION) and not left(R.BONUS_ACTION) and slots(level=2) == 2
    assert move(bonus=True).status_code == 409
    assert move().json()["extraMovement"] == 80
    assert advance().is_success and not sheet(1).dashes
    assert move(bonus=True).status_code == 409
    assert advance().is_success and grant().remaining == 99
    assert move("disengage", bonus=True).status_code == 409
    checkpoint(monkeypatch, room(), lambda: move(bonus=True))
    assert slots(level=2) == 2 and left(R.ACTION) and not left(R.BONUS_ACTION)
    assert sheet(1).dashes[0].feet == 30


def test_wood(monkeypatch):
    prepare()
    assert cast(True, dashMode="fly").status_code == 400
    checkpoint(monkeypatch, room(), lambda: cast(True))
    assert slots(level=4) == 2
    assert not sheet(1).dashes and check().json()["provokes"] and not left(R.ACTION)
    assert left(R.BONUS_ACTION) and move(bonus=True).status_code == 409
    checkpoint(monkeypatch, room(), lambda: move("disengage", bonus=True))
    assert not check().json()["provokes"] and not left(R.BONUS_ACTION)
    assert end(grant().startedAt).is_success and sheet(1).disengaged
    cycle()
    assert check().json()["provokes"] and move("disengage", bonus=True).status_code == 409


def test_denials():
    prepare()
    for args in [dict(componentsConfirmed=False), dict(turnId="old"), dict(dashMode="swim"),
                 dict(effectIndex=2), dict(targets='["player-2"]'), dict(playerKey=B)]:
        assert cast(**args).status_code >= 400
    assert not grant() and not sheet(1).dashes and slots() == 4 and left(R.BONUS_ACTION)


def test_end(monkeypatch):
    prepare()
    assert cast().is_success
    stamp = grant().startedAt
    assert end(stamp, B).status_code == 403 and end(stamp - 1).status_code == 409
    checkpoint(monkeypatch, room(), lambda: end(stamp))
    assert sheet(1).dashes[0].feet == 30 and left(R.ACTION) and not grant()
    cycle()
    assert move(bonus=True).status_code == 409


def test_replacement(monkeypatch):
    prepare()
    assert cast().is_success
    cycle()
    checkpoint(monkeypatch, room(), lambda: cast(True))
    assert sheet(1).bonusMovementActions == [M.DISENGAGE]
    assert condition("incapacitated").is_success and not grant()
    assert condition("incapacitated", False).is_success
    assert move("disengage", bonus=True).status_code == 409


def test_expiry(monkeypatch):
    prepare(False)
    assert cast().is_success and not sheet(1).dashes
    def elapse(minutes):
        return client.post(BASE + "/time?playerKey=dm", json=dict(minutes=minutes, revision=room().rest_progress.revision))
    assert elapse(9).is_success
    server.rooms.clear()
    assert grant().remaining == 10
    checkpoint(monkeypatch, room(), lambda: elapse(1))
    assert not grant() and not sheet(1).bonusMovementActions


def test_review(monkeypatch):
    prepare()
    policy("approval")
    proposal = cast(dashMode="fly").json()["proposal"]
    assert "fly" in proposal["label"] and left(R.BONUS_ACTION) and not grant()
    retry(monkeypatch, lambda: decide(proposal["id"]))
    assert sheet(1).dashes[0].feet == 50
    cycle()
    key = move(bonus=True).json()["proposal"]["id"]
    assert end(grant().startedAt).is_success
    assert decide(key).status_code == 409 and left(R.BONUS_ACTION)


def test_overlap():
    prepare(rogue=True)
    assert cast().is_success and sheet(1).bonusMovementActions.count(M.DASH) == 1
    assert end(grant().startedAt).is_success
    cycle()
    assert move(bonus=True).is_success


@pytest.mark.parametrize("face", [1, 20])
def test_counter(monkeypatch, face):
    setup(counter=True, encounter=False)
    room().party.members[0].sheet.spells.append(wizard_spell_entry(SpellId.EXPEDITIOUS_RETREAT))
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: face)
    assert cast().json()["awaitingReaction"]
    assert not sheet(1).dashes and not grant()
    prompt, = room().pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert bool(grant()) == bool(sheet(1).dashes) == (face == 20)
    assert not left(R.BONUS_ACTION) and slots() == (4 if face == 1 else 3)


@pytest.mark.parametrize("face", [1, 20])
def test_damage(monkeypatch, face):
    prepare(False)
    assert cast().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    response = client.post(f"{BASE}/sheet/{B}/rolls/damage", params=dict(playerKey="dm", attackId=sheet(2).attacks[0].id))
    assert response.is_success, response.text
    attack = response.json()["roll"]
    monkeypatch.setattr("random.randint", lambda *_: face)
    url = f"{BASE}/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId={A}"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert bool(grant()) == (face == 20)


def test_zero():
    prepare()
    assert condition("restrained").is_success
    assert cast(dashMode="fly").is_success
    assert sheet(1).dashes[0].feet == 0
    assert condition("restrained", False).is_success
    assert move().json()["extraMovement"] == 30


def test_wood_review():
    prepare()
    policy("approval")
    spells = client.get(FIRST, params=dict(playerKey=A)).json()["sheet"]["spells"]
    wood = next(s["movementSpell"] for s in spells if s["id"] == "conjureWoodlandBeings")
    assert not wood["openingDash"] and "Disengage" in wood["summary"]
    assert "Emanation, saves and damage at the table" in wood["summary"]
    proposal = cast(True).json()["proposal"]
    assert wood["summary"] in proposal["label"]
    result = decide(proposal["id"])
    assert result.is_success and wood["summary"] in room().events[-1].summary
