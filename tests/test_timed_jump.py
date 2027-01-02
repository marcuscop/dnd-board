"""SRD pp. 104–106, 143. A timed casting can affect several willing creatures."""
import json

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_descent_sources import cycle, dismiss, options
from test_dodge import FIRST, advance, condition, start, turn
from test_fall_reaction import A, B, C as THIRD, decide, policy, setup, slots
from test_fixed_jump import jump
from test_ready_attack import left
from test_timed_fall import minute
from test_unarmed_actions import BASE, client, party, room, sheet


def prepare(encounter=True):
    setup(encounter=False)
    room().party.members[0].sheet.spells.append(wizard_spell_entry(SpellId.JUMP))
    server.save_room_to_disk(room())
    if encounter:
        start()


def cast(ids=(A, B), level=2, **kwargs):
    params = dict(playerKey=A, confirmed=True, targets=json.dumps(ids), spellSlotLevel=level)
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST + "/spells/jump/rolls/effect", params=params | kwargs)


def test_review(monkeypatch):
    from test_ready_attack import retry
    prepare()
    policy()
    proposal = cast().json()["proposal"]
    assert proposal["maximum"] == 2 and not options() and slots(level=2) == 3
    key = proposal["id"]
    assert decide(key, targets=[A, B, THIRD]).status_code == 400
    assert decide(key, targets=[]).status_code == 400
    retry(monkeypatch, lambda: decide(key, targets=[THIRD]))
    assert set(room().timed_conditions) == {THIRD} and slots(level=2) == 2


def test_targets(monkeypatch):
    prepare()
    assert condition("blinded").is_success
    for ids in ([], [A, B, THIRD], [B, B], ["unknown"]):
        assert cast(ids).status_code >= 400
    assert cast(level=1).status_code == 400
    assert cast(level=9).status_code == 400
    assert cast(confirmed=False).status_code == 400
    assert cast(triggerId=B).status_code == 400
    assert cast(turnId="stale").status_code == 409
    assert slots(level=2) == 3 and left(R.BONUS_ACTION) and not options()
    checkpoint(monkeypatch, room(), cast)
    assert slots(level=2) == 2 and not left(R.BONUS_ACTION) and left(R.REACTION)
    assert set(room().timed_conditions) == {A, B} and not room().pending_rolls
    assert jump().is_success and advance().is_success and sheet(2).fixedJumps
    assert options()[0]["rounds"] == 10


def test_overlap(monkeypatch):
    prepare()
    assert cast().is_success
    cycle()
    assert cast([A], 1).is_success
    server.rooms.clear()
    first, second = options()
    assert [first["rounds"], second["rounds"]] == [9, 10]
    assert jump().is_success
    assert dismiss(second["castId"], B).status_code == 409
    assert client.post(FIRST + "/conditions/jump?playerKey=player-1&active=false").status_code == 409
    assert condition("incapacitated").is_success
    assert dismiss(second["castId"]).status_code == 409
    assert condition("incapacitated", False).is_success
    policy("approval")
    checkpoint(monkeypatch, room(), lambda: dismiss(second["castId"]))
    assert options() == [first] and C.JUMP in sheet(1).conditions
    assert jump().status_code == 409 and not room().proposals
    assert advance().is_success
    assert dismiss(first["castId"]).is_success
    assert not room().timed_conditions and all(C.JUMP not in sheet(i).conditions for i in (1, 2))


def test_expiry(monkeypatch):
    prepare()
    assert cast().is_success
    cycle()
    assert cast([B], 1).is_success
    for _ in range(8):
        cycle()
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert C.JUMP not in sheet(1).conditions and C.JUMP in sheet(2).conditions
    assert options()[0]["rounds"] == 1
    cycle()
    assert not options() and not room().timed_conditions and C.JUMP not in sheet(2).conditions


def test_manual(monkeypatch):
    prepare()
    response = client.post(FIRST + "/spells/jump/rolls/effect", params=dict(
        playerKey=A, turnId=turn(), spellSlotLevel=2))
    key = response.json()["roll"]["id"]
    assert advance().status_code == 409
    path = f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId="
    checkpoint(monkeypatch, room(), lambda: client.post(path + B))
    assert client.post(path + A).status_code >= 400
    assert options()[0]["rounds"] == 10 and set(room().timed_conditions) == {B}


def test_clock(monkeypatch):
    prepare(False)
    assert condition("jump", actor=2).is_success
    assert cast().is_success
    assert dismiss(options()[0]["castId"]).is_success
    assert C.JUMP in sheet(2).conditions and C.JUMP not in sheet(1).conditions
    server.rooms.clear()
    checkpoint(monkeypatch, room(), minute)
    assert C.JUMP not in sheet(2).conditions and not room().timed_conditions


def test_different_casters(monkeypatch):
    prepare()
    actor, other = room().party.members[:2]
    other.sheet.classes = actor.sheet.classes
    other.sheet.spells = [wizard_spell_entry(SpellId.JUMP)]
    server.save_room_to_disk(room())
    assert cast().is_success and advance().is_success
    assert client.post(f"{BASE}/sheet/{B}/spells/jump/rolls/effect", params=dict(
        playerKey=B, turnId=turn(), confirmed=True, targets=json.dumps([A, THIRD]), spellSlotLevel=2)).is_success
    assert len(room().timed_conditions[A][C.JUMP]) == 2
    checkpoint(monkeypatch, room(), lambda: dismiss(options()[0]["castId"]))
    assert set(room().timed_conditions) == {A, THIRD}
    assert condition("jump", False).is_success
    assert options(B)[0]["recipients"] == ["Hero3"] and C.JUMP not in sheet(1).conditions


def test_interrupted(monkeypatch):
    setup(counter=True, encounter=False)
    room().party.members[0].sheet.spells.append(wizard_spell_entry(SpellId.JUMP))
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert cast().json()["awaitingReaction"]
    prompt, = room().pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not room().timed_conditions and not options() and not room().pending_rolls
    assert slots(level=2) == 3 and not left(R.BONUS_ACTION)
