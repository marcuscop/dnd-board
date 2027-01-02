"""SRD 5.2.1 pp. 51, 130, 182. One descent per protected creature."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_acrobatic_movement import drop, setup
from test_cast_payment import checkpoint
from test_dodge import advance, condition, start, turn, FIRST
from test_extra_attack import build
from test_falling import A, fall, jumper
from test_ready_attack import left, retry
from test_unarmed_actions import BASE, client, party, room, sheet


def protect(actor=1):
    assert condition("featherFall", actor=actor).is_success
    assert sheet(actor).descent.rounds == 10


def minute():
    return client.post(BASE + "/time?playerKey=dm", json=dict(minutes=1, revision=room().rest_progress.revision))


def test_spell(monkeypatch):
    build(WIZARD=3)
    room().party.members[0].sheet.spells = [wizard_spell_entry(SpellId.FEATHER_FALL)]
    server.save_room_to_disk(room())
    start()
    response = client.post(FIRST + "/spells/featherFall/rolls/effect", params=dict(
        playerKey=A, turnId=turn(), spellSlotLevel=1))
    assert response.is_success, response.text
    roll = response.json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not left(R.REACTION) and left(R.REACTION, "player-2")
    assert sheet(2).descent.rounds == 10


@pytest.mark.parametrize("entry", ["protected", "protectedLiquid"])
def test_land(monkeypatch, entry):
    setup()
    protect()
    protect(2)
    assert condition("prone").is_success
    checkpoint(monkeypatch, room(), lambda: fall(60, entry))
    assert not jumper().descent and C.FEATHER_FALL not in jumper().conditions
    assert jumper().hp.current == 30 and C.PRONE in jumper().conditions and left(R.REACTION)
    assert sheet(2).descent.rounds == 10 and fall(60, entry).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 4)
    assert fall().is_success and jumper().hp.current == 26


def test_rounds(monkeypatch):
    setup()
    protect()
    assert drop("protectedLiquid", 121).is_success
    assert jumper().descent.remaining == 61 and sheet(1).movementSpent == 10
    assert drop("protected").status_code == fall(entry="protected").status_code == 409
    assert sheet(1).movementSpent == 10
    assert advance().is_success and jumper().descent.remaining == 61
    checkpoint(monkeypatch, room(), advance)
    assert jumper().descent.remaining == 1 and jumper().descent.rounds == 9
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not jumper().descent and jumper().hp.current == 30 and C.PRONE not in jumper().conditions
    assert "liquid" in " ".join(e.summary for e in room().events)


@pytest.mark.parametrize("feet", [0, 600, 601])
def test_expire(monkeypatch, feet):
    protect()
    if feet:
        assert fall(feet, "protected").is_success
    checkpoint(monkeypatch, room(), minute)
    assert not jumper().descent and C.FEATHER_FALL not in jumper().conditions
    assert jumper().hp.current == 30 and C.PRONE not in jumper().conditions
    history = " ".join(e.summary for e in room().events)
    assert ("expired" in history) == (feet != 600)
    if feet == 601:
        assert "1 ft remaining" in history
        assert fall(10, "dry", impactId=jumper().delayedImpact.id).is_success and C.PRONE in jumper().conditions


def test_review(monkeypatch):
    setup()
    protect()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = drop("protected", 100).json()["proposal"]
    assert "Feather Fall" in proposal["label"] and "60 ft" in proposal["label"]
    assert not jumper().descent.remaining and not jumper().movementSpent
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    assert condition("featherFall", False).is_success
    assert client.post(url, json={}).status_code == 409
    protect()
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert jumper().descent.remaining == 40 and jumper().movementSpent == 10


def test_denials():
    setup()
    protect()
    for entry in ("dry", "liquid", "athletics", "slowDry", "slowLiquid"):
        assert fall(10, entry).status_code == 409
    assert fall(10, "protected", hover=True).status_code == 409
    assert fall(10, "protected", playerKey="player-2").status_code == 403
    assert left(R.REACTION) and not jumper().descent.remaining


def test_suppressed(monkeypatch):
    protect()
    room().suppressed_conditions[A] = [C.FEATHER_FALL]
    server.save_room_to_disk(room())
    assert fall(20, "protected").status_code == 409
    checkpoint(monkeypatch, room(), lambda: fall(20))
    assert not jumper().descent and C.PRONE in jumper().conditions and jumper().hp.current < 30


def test_generic(monkeypatch):
    from dnd_board.rules.shared.condition_effects import CONDITION_DEFINITIONS, ConditionDefinition, SafeDescent, ongoing
    monkeypatch.setitem(CONDITION_DEFINITIONS, C.BLESSED,
                        ConditionDefinition(C.BLESSED, ongoing(), descent=SafeDescent(30, 2)))
    assert condition("blessed").is_success
    start()
    assert fall(60, "protected").is_success and jumper().descent.remaining == 30
    assert advance().is_success and advance().is_success
    assert not jumper().descent and C.BLESSED not in jumper().conditions


def test_legacy():
    room().party.members[0].sheet.conditions = [C.FEATHER_FALL]
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert jumper().descent.rounds == 10
    assert minute().is_success
    server.rooms.clear()
    assert not jumper().descent and C.FEATHER_FALL not in jumper().conditions


def test_recast():
    build(WIZARD=3)
    room().party.members[0].sheet.spells = [wizard_spell_entry(SpellId.FEATHER_FALL)]
    server.save_room_to_disk(room())
    start()
    protect()
    assert fall(180, "protected").is_success
    assert advance().is_success and advance().is_success
    assert jumper().descent.rounds == 9 and jumper().descent.remaining == 60
    response = client.post(FIRST + "/spells/featherFall/rolls/effect", params=dict(
        playerKey=A, turnId=turn(), spellSlotLevel=1))
    roll = response.json()["roll"]
    assert client.post(f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={A}").is_success
    assert jumper().descent.rounds == 10 and jumper().descent.remaining == 60
    assert advance().is_success and advance().is_success
    assert not jumper().descent


def test_interruption(monkeypatch):
    protect()
    assert fall(90, "protected").is_success
    checkpoint(monkeypatch, room(), lambda: condition("featherFall", False))
    assert not jumper().descent and jumper().hp.current == 30
    assert minute().is_success and "landed" not in " ".join(e.summary for e in room().events)


def test_grant(monkeypatch):
    checkpoint(monkeypatch, room(), lambda: condition("featherFall"))
    assert jumper().descent.rounds == 10
    checkpoint(monkeypatch, room(), lambda: fall(161, "protected"))
    assert jumper().descent.remaining == 101


@pytest.mark.parametrize("rest", [True, False])
def test_elapsed(monkeypatch, rest):
    from test_journey import begin, change
    from test_rest_timing import report

    protect()
    assert fall(161, "protected").is_success
    if rest:
        checkpoint(monkeypatch, room(), lambda: report("short"))
    else:
        assert begin().is_success
        checkpoint(monkeypatch, room(), lambda: change(unit="minute", count=1))
    assert not jumper().descent and C.FEATHER_FALL not in jumper().conditions


def test_delete(monkeypatch):
    import asyncio

    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Secret"}).json()["id"]
    assert client.post(f"{BASE}/sheet/{npc}/conditions/featherFall?playerKey=dm&active=true").is_success
    assert npc in room().descents
    dm = server.Player("dm", "DM", "dm", None, room().id)
    errors, sent = [], []

    def delete():
        asyncio.run(server.handle_message(dm, {"type": "delete_token", "tokenId": npc}))

    async def report(_, msg):
        errors.append(msg)

    async def broadcast(*args):
        sent.append(args)

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(server, "send", report)
    monkeypatch.setattr(server, "broadcast", broadcast)
    path = server.save_path(room().id)
    before = path.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        delete()
    assert path.read_bytes() == before and npc in room().tokens and npc in room().descents
    assert not sent and errors.pop()["type"] == "token_delete_failed"
    delete()
    assert len(sent) == 1 and npc not in room().tokens and npc not in room().descents
    server.rooms.clear()
    assert npc not in room().tokens and npc not in room().descents
