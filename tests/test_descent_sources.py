"""SRD 5.2.1 pp. 106, 130. Equal timed grants run concurrently, one route per recipient."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType as C, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, turn
from test_fall_reaction import A, B, C as THIRD, cast, policy, setup, slots
from test_falling import fall
from test_timed_fall import minute
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room, sheet


def options(actor=A, viewer=None):
    return client.get(f"{BASE}/sheet/{actor}", params=dict(playerKey=viewer or actor)).json()["sheet"]["timedCasts"]


def dismiss(key, actor=A, **params):
    if room().encounter:
        params.setdefault("turnId", turn())
    return client.post(f"{BASE}/sheet/{actor}/dismiss-timed-cast",
                       params=dict(playerKey=actor, castId=key) | params)


def cycle():
    assert advance().is_success and advance().is_success


def overlap():
    setup()
    other = room().party.members[1].sheet
    other.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
    other.spells = [wizard_spell_entry(SpellId.FEATHER_FALL)]
    server.save_room_to_disk(room())
    assert cast((A, B)).is_success
    first, = options()
    cycle()
    result = client.post(f"{BASE}/sheet/{B}/spells/featherFall/rolls/effect",
                         params=dict(playerKey=B, turnId=turn(), triggerId=THIRD, confirmed=True,
                                     targets=json.dumps([A, THIRD]), spellSlotLevel=2))
    assert result.is_success, result.text
    second, = options(B)
    return first["castId"], second["castId"]


@pytest.mark.parametrize("newer", [True, False])
def test_sources(monkeypatch, newer):
    first, second = overlap()
    assert [s.rounds for s in room().descents[A].sources] == [9, 10]
    assert fall(200, "protected").is_success
    cycle()
    assert sheet(1).descent.remaining == 80 and sheet(1).descent.rounds == 9
    server.rooms.clear()
    policy("approval")
    checkpoint(monkeypatch, room(), lambda: dismiss(second, B) if newer else dismiss(first))
    assert set(room().descents) == ({A, B} if newer else {A, THIRD})
    assert sheet(1).descent.rounds == (8 if newer else 9)
    assert sheet(1).descent.remaining == 80 and not room().proposals
    assert left(R.ACTION) and left(R.BONUS_ACTION) and left(R.REACTION)
    assert slots() == 3 and slots(2, 2) == 2
    cycle()
    assert sheet(1).descent.remaining == 20


def test_land(monkeypatch):
    first, second = overlap()
    checkpoint(monkeypatch, room(), lambda: fall(50, "protectedLiquid"))
    assert A not in room().descents and C.FEATHER_FALL not in sheet(1).conditions
    assert options()[0]["recipients"] == ["Hero2"]
    assert options(B)[0]["recipients"] == ["Hero3"]
    assert dismiss(first).is_success and dismiss(second, B).is_success
    assert not room().descents and not options() and not options(B)
    assert fall(10, "protected").status_code == 409


def test_expiry(monkeypatch):
    first, second = overlap()
    for _ in range(8):
        cycle()
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not options() and not sheet(2).descent and sheet(1).descent.rounds == 1
    assert dismiss(first).status_code == 409 and options(B)[0]["castId"] == second
    cycle()
    assert not room().descents and not options(B)


def test_denials():
    first, second = overlap()
    assert dismiss(first, playerKey=B).status_code == 403
    assert dismiss(second).status_code == dismiss(first, turnId="old").status_code == 409
    assert client.post(FIRST + "/conditions/featherFall?playerKey=player-1&active=false").status_code == 409
    assert condition("stunned").is_success and options()[0]["blocked"]
    assert dismiss(first).status_code == 409
    assert len(room().descents[A].sources) == 2
    assert condition("stunned", False).is_success
    assert dismiss(first, playerKey="dm").is_success and dismiss(first).status_code == 409


def test_same_caster(monkeypatch):
    setup()
    assert cast().is_success
    first, = options()
    cycle()
    assert cast().is_success
    assert not left(R.REACTION)
    older, newer = options()
    assert first["castId"] == older["castId"]
    checkpoint(monkeypatch, room(), lambda: dismiss(newer["castId"]))
    assert not left(R.REACTION) and options() == [older]
    assert fall(180, "protected").is_success
    checkpoint(monkeypatch, room(), lambda: dismiss(older["castId"]))
    assert not room().descents and sheet(1).hp.current == 30
    assert any("120 ft remaining" in e.summary for e in room().events)


def test_legacy():
    setup()
    assert condition("featherFall").is_success
    cycle()
    assert not options() and sheet(1).descent.rounds == 9
    assert cast().is_success
    assert dismiss(options()[0]["castId"]).is_success
    server.rooms.clear()
    assert sheet(1).descent.rounds == 9 and not options()


@pytest.mark.parametrize("path", ["expire", "assign", "dismiss"])
def test_manual(monkeypatch, path):
    setup(encounter=path != "expire")
    params = dict(playerKey=A, spellSlotLevel=1)
    if room().encounter:
        params["turnId"] = turn()
    result = client.post(FIRST + "/spells/featherFall/rolls/effect", params=params)
    key = result.json()["roll"]["id"]
    url = f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId={B}"
    assert options()[0]["rounds"] == 10
    if room().encounter:
        assert advance().status_code == 409
    if path == "assign":
        checkpoint(monkeypatch, room(), lambda: client.post(url))
        assert sheet(2).descent.rounds == 10 and options()[0]["recipients"] == ["Hero2"]
    elif path == "expire":
        checkpoint(monkeypatch, room(), minute)
    else:
        checkpoint(monkeypatch, room(), lambda: dismiss(key))
    assert client.post(url).status_code == 404
    if path != "assign":
        assert not options() and not room().descents


def test_private():
    setup()
    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Hidden"}).json()["id"]
    assert cast([B, npc], playerKey="dm").is_success
    assert options()[0]["recipients"] == ["Hero2"]
    assert "Hidden" in options(viewer="dm")[0]["recipients"]
    assert not options(A, B)
    target = client.get(f"{BASE}/sheet/{B}?playerKey={B}").json()["sheet"]
    assert not target["descent"]["sources"]
    assert dismiss(options()[0]["castId"]).is_success and not room().descents


def test_correction():
    first, second = overlap()
    assert condition("featherFall", False).is_success
    assert not sheet(1).descent and options()[0]["castId"] == first and options(B)[0]["castId"] == second
    assert condition("featherFall").is_success
    assert dismiss(first).is_success and dismiss(second, B).is_success
    assert sheet(1).descent.rounds == 10 and not room().descents[A].sources


@pytest.mark.parametrize("group", [True, False])
def test_unassigned_survives_recast(group):
    setup(encounter=False)

    def manual():
        return client.post(FIRST + "/spells/featherFall/rolls/effect",
                           params=dict(playerKey=A, spellSlotLevel=1))

    first = manual().json()["roll"]["id"]
    assert (cast() if group else manual()).is_success
    older, newer = options()
    assert slots() == 2 and older["castId"] == first
    url = f"{BASE}/rolls/{first}/resolve?playerKey=dm&targetSheetId={A}"
    assert client.post(url).is_success
    assert client.post(url).status_code == 404
    assert options()[1] == newer
    assert dismiss(newer["castId"]).is_success
    assert options()[0]["castId"] == first and set(room().descents) == {A}


def test_clear_preserves_unassigned():
    setup()
    result = client.post(FIRST + "/spells/featherFall/rolls/effect",
                         params=dict(playerKey=A, spellSlotLevel=1, turnId=turn()))
    key = result.json()["roll"]["id"]
    assert condition("stunned").is_success
    assert client.post(FIRST + "/rolls/clear?playerKey=" + A).is_success
    assert options()[0]["castId"] == key and options()[0]["blocked"]
    assert advance().status_code == 409
