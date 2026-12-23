"""Real player and DM requests against disposable campaigns."""
import json

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import SpellId, ConditionType
from scripts.e2e_server import seed_hit_party

BASE = "/api/rooms/declare"
ACTOR, FIRST, SECOND = "player-1", "player-2", "player-3"
PATH = BASE + "/sheet/" + ACTOR
FIRE = PATH + "/spells/fireball/rolls/damage"


def room():
    return server.get_or_create_room("declare")


@pytest.fixture
def client(monkeypatch, tmp_path):
    seed_hit_party(tmp_path, "declare")
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path / "campaigns")
    monkeypatch.setattr("random.randint", lambda low, high: 6 if high == 20 else 2)
    return TestClient(server.app)


def policy(c, value="approval", owner="dm"):
    return c.post(BASE + "/action-policy", params={"playerKey": owner, "policy": value})


def state(c, owner="dm"):
    return c.get(BASE + "/sheet", params={"playerKey": owner}).json()


def payment():
    actor = server.token_to_sheet(room().tokens[ACTOR], room().id)
    return next(r.currentUses for r in actor.resources if r.spellSlotLevel == 3)


def fire(c, targets=(FIRST, SECOND), **kwargs):
    return c.post(FIRE, params={"playerKey": ACTOR, "targets": json.dumps(targets), "spellSlotLevel": 3, **kwargs})


def decide(c, key, decision="approve", owner="dm", **body):
    return c.post(f"{BASE}/proposals/{key}/{decision}", params={"playerKey": owner}, json=body)


def hp(c):
    return [s["hp"]["current"] for s in state(c)["sheets"]]


def test_shared_damage(client):
    response = fire(client)
    assert response.is_success, response.text
    assert hp(client) == [40, 84, 84]
    assert payment() == 1
    assert not room().selection
    server.rooms.clear()
    assert hp(client) == [40, 84, 84]


def test_approval(client):
    assert policy(client, owner=ACTOR).status_code == 403
    assert policy(client).is_success
    server.rooms.clear()
    assert state(client)["actionPolicy"] == "approval"
    proposal = fire(client, [FIRST], intent="behind the cart").json()["proposal"]
    key = proposal["id"]
    assert state(client)["proposals"] == [proposal]
    assert not state(client, FIRST)["proposals"]
    assert state(client, ACTOR)["proposals"] == [proposal]
    assert not room().roll_history and payment() == 2
    assert decide(client, key, owner=ACTOR).status_code == 403
    assert decide(client, key, targets=[SECOND, SECOND]).status_code == 400
    assert decide(client, key, targets=[SECOND]).is_success
    assert hp(client) == [40, 100, 84] and payment() == 1
    assert not room().proposals
    assert state(client, ACTOR)["lastReview"].startswith("Approved")
    assert state(client, FIRST)["lastReview"] is None
    assert decide(client, key).status_code == 404


def test_save_prompts(client):
    for target in (FIRST, SECOND):
        assert client.post(f"{BASE}/sheet/{target}/save-preference?playerKey=dm&enabled=true").is_success
    assert fire(client).is_success
    for target in (FIRST, SECOND):
        assert room().pending_save
        response = client.post(f"{BASE}/save-choices/{room().pending_save.id}?playerKey={target}&fail=true")
        assert response.is_success, response.text
    assert hp(client) == [40, 84, 84]
    assert payment() == 1 and not room().selection


def test_policy_scope_and_cancellation(client):
    assert policy(client, "adjudication").is_success
    check = PATH + "/rolls/ability-check?playerKey=player-1&ability=strength"
    assert client.post(check).is_success
    assert not room().proposals
    for bad in ([FIRST, FIRST], ["bogus"]):
        assert fire(client, bad).status_code == 400
    for decision, owner in (("withdraw", ACTOR), ("decline", "dm")):
        key = fire(client).json()["proposal"]["id"]
        assert fire(client).status_code == 409
        assert decide(client, key, "withdraw", FIRST).status_code == 403
        assert decide(client, key, decision, owner).is_success
        assert payment() == 2 and not room().proposals
    assert state(client, ACTOR)["lastReview"].startswith("Declined")
    assert policy(client).is_success
    key = client.post(check).json()["proposal"]["id"]
    assert decide(client, key, targets=[FIRST]).status_code == 400
    assert decide(client, key).is_success
    assert fire(client, playerKey="dm").is_success and not room().proposals


def test_attack_single_target(client):
    path = PATH + "/rolls/attack?attackId=blade&playerKey=player-1"
    assert client.post(path + "&targets=" + json.dumps([FIRST, SECOND])).status_code == 400
    assert policy(client).is_success
    key = client.post(path).json()["proposal"]["id"]
    assert decide(client, key, targets=[FIRST]).is_success
    assert hp(client)[1] < 100 and hp(client)[2] == 100


def test_healing(client):
    from dnd_board.rules.spells import cleric_spell_entry
    state(client)
    room().party.members[0].sheet.spells.append(cleric_spell_entry(SpellId.CURE_WOUNDS))
    assert fire(client).is_success
    path = PATH + "/spells/cureWounds/rolls/healing?playerKey=player-1&spellSlotLevel=1"
    assert client.post(path + "&targets=" + json.dumps([FIRST, SECOND])).status_code == 400
    response = client.post(path + "&targets=" + json.dumps([FIRST]))
    assert response.is_success, response.text
    assert hp(client)[1] > 84 and hp(client)[2] == 84


def fail(*args, **kwargs):
    raise OSError("full")


def fail_writes(patch, sent):
    async def record(*args):
        sent.append(args)

    patch.setattr(server, "write_room_save", fail)
    for name in ("broadcast_sheet_state", "broadcast", "broadcast_room_state"):
        patch.setattr(server, name, record)


def test_failed_policy(client, monkeypatch, tmp_path):
    assert policy(client, "adjudication").is_success
    file = next(tmp_path.glob("campaigns/declare/saves/*.json"))
    before = file.read_bytes()
    sent = []
    with monkeypatch.context() as patch:
        fail_writes(patch, sent)
        assert policy(client).status_code == 503
    assert state(client)["actionPolicy"] == "adjudication"
    assert not sent and file.read_bytes() == before
    assert policy(client).is_success
    fire(client)
    server.rooms.clear()
    assert state(client)["actionPolicy"] == "approval" and not room().proposals


@pytest.mark.parametrize("resume", [False, True])
def test_failed_checkpoint(client, monkeypatch, tmp_path, resume):
    if resume:
        assert client.post(f"{BASE}/sheet/{SECOND}/save-preference?playerKey=dm&enabled=true").is_success
    assert policy(client).is_success
    key = fire(client).json()["proposal"]["id"]
    if resume:
        assert decide(client, key).is_success
        save = room().pending_save.id

    def finish():
        if resume:
            return client.post(f"{BASE}/save-choices/{save}?playerKey={SECOND}&fail=true")
        return decide(client, key)

    file = next(tmp_path.glob("campaigns/declare/saves/*.json"))
    def snapshot():
        return (file.read_bytes(), hp(client), payment(), repr(room().roll_history), list(room().proposals),
                room().pending_save.id if room().pending_save else None, repr(room().pending_rolls),
                repr(room().selection), repr(room().encounter), repr(room().events))
    before = snapshot()
    sent = []
    with monkeypatch.context() as patch:
        fail_writes(patch, sent)
        assert finish().status_code == 503
    assert snapshot() == before
    assert not sent
    assert finish().is_success
    assert hp(client) == [40, 84, 84] and payment() == 1
    server.rooms.clear()
    assert hp(client) == [40, 84, 84] and payment() == 1


def test_manual_save_cannot_override_selected_targets(client):
    assert fire(client, damageSaveSucceeded=True).status_code == 400
    assert policy(client).is_success
    key = fire(client, [], damageSaveSucceeded=False).json()["proposal"]["id"]
    assert decide(client, key, targets=[FIRST]).status_code == 400
    assert payment() == 2 and not room().roll_history


def test_distance_ruling_even_when_automatic(client):
    state(client)
    room().condition_overrides[FIRST] = [ConditionType.PARALYZED]
    response = client.post(PATH + "/rolls/attack", params={
        "playerKey": ACTOR, "attackId": "blade", "targets": json.dumps([FIRST])})
    key = response.json()["proposal"]["id"]
    assert decide(client, key).status_code == 409
    assert not room().roll_history
    assert decide(client, key, withinFiveFeet=True).is_success
    assert hp(client)[1] < 100


def test_expire_proposal_on_turn_change(client):
    assert policy(client).is_success
    order = [dict(participantId=actor, initiative=20-i) for i, actor in enumerate((ACTOR, FIRST))]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    turn = room().encounter.turnId
    key = fire(client, turnId=turn).json()["proposal"]["id"]
    assert client.post(BASE + "/encounter/advance", params={"playerKey": "dm", "turnId": turn}).is_success
    assert decide(client, key).status_code == 404
    assert payment() == 2
