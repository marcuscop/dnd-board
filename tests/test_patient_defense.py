"""SRD 5.2.1 pp. 18, 50–52, 181. One Bonus Action, independent durations."""
import pytest

from dnd_board import server
from dnd_board.rules.shared.resources import ResourceId as R
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_extra_attack import build
from test_flurry import strike
from test_martial_rolls import equip, Id
from test_movement_actions import check
from test_ready_attack import left, retry
from test_unarmed_actions import BASE, client, party, room, sheet


def defend(focused=True, **options):
    params = dict(playerKey="player-1", turnId=turn() if room().encounter else "outside", focused=focused)
    return client.post(FIRST + "/patient-defense", params=params | options)


def choose(replace=True, key="player-1"):
    return client.post(FIRST + "/protection/choose", params=dict(playerKey=key, turnId=turn(), replace=replace))


def setup(level=2, temporary=0, inspiration=0):
    build(MONK=level)
    room().temporary_hit_points["player-1"] = temporary
    room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = inspiration
    server.save_room_to_disk(room())
    start()


@pytest.mark.parametrize("focused", [True, False])
def test_payment(monkeypatch, focused):
    setup()
    assert check().json()["provokes"]
    checkpoint(monkeypatch, room(), lambda: defend(focused))
    assert not check().json()["provokes"] and sheet(1).dodging == focused
    assert left(R.ACTION) == left(R.REACTION) == 1 and left(R.BONUS_ACTION) == 0
    assert defend(False).status_code == strike().status_code == 409
    assert sheet(1).flurry.focus == 2 - focused
    assert advance().is_success
    assert not sheet(1).disengaged and sheet(1).dodging == focused
    assert advance().is_success and not sheet(1).dodging


def test_gates():
    build(MONK=1, FIGHTER=9)
    assert defend().status_code == 409
    start()
    assert defend(False).status_code == defend().status_code == 409
    assert left(R.BONUS_ACTION) == 1


def test_empty():
    setup(10)
    room().resource_uses["player-1"]["focusPoints"] = 0
    assert defend().status_code == 409
    assert defend(False).is_success and sheet(1).disengaged
    assert not sheet(1).dodging and not sheet(1).hp.temporary


def test_denials():
    setup()
    assert defend(playerKey="player-2").status_code == 403
    assert defend(turnId="stale").status_code == 409
    assert condition("incapacitated").is_success
    assert not defend().is_success
    assert left(R.BONUS_ACTION) == 1 and sheet(1).flurry.focus == 2
    assert condition("incapacitated", False).is_success
    assert advance().is_success and defend().status_code == 409


def test_zero_speed():
    setup(10)
    assert condition("grappled").is_success
    assert defend().is_success
    assert sheet(1).disengaged and not sheet(1).dodging
    assert sheet(1).hp.temporary and sheet(1).flurry.focus == 9


@pytest.mark.parametrize("level,sides", [(9,0), (10,8), (11,10), (16,10), (17,12), (20,12)])
def test_dice(monkeypatch, level, sides):
    setup(level)
    monkeypatch.setattr("random.randint", lambda a,b: b)
    checkpoint(monkeypatch, room(), defend)
    assert sheet(1).hp.temporary == sides * 2
    if sides:
        assert advance().is_success and advance().is_success
        assert sheet(1).hp.temporary == sides * 2 and not sheet(1).dodging


@pytest.mark.parametrize("replace", [False, True])
def test_replace(monkeypatch, replace):
    setup(10, temporary=12, inspiration=1)
    before = server.save_path(room().id).read_bytes()
    monkeypatch.setattr("random.randint", lambda *_: 3)
    assert defend().is_success
    prompt = room().pending_inspiration
    assert len(prompt.public()["dice"]) == 2
    url = BASE + "/inspiration/" + prompt.id + "?playerKey=player-1&dieIndex=1"
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert client.post(url).is_success
    assert room().protection_choice == ("player-1", 4)
    assert server.save_path(room().id).read_bytes() == before
    assert choose(key="player-2").status_code == 403
    assert advance().status_code == 409
    checkpoint(monkeypatch, room(), lambda: choose(replace))
    assert sheet(1).hp.temporary == (4 if replace else 12)
    assert sheet(1).flurry.focus == 9 and left(R.BONUS_ACTION) == 0
    assert choose().status_code == 409


def test_inspiration(monkeypatch):
    setup(10, inspiration=1)
    monkeypatch.setattr("random.randint", lambda *_: 4)
    assert defend().is_success
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=dm&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).hp.temporary == 5 and sheet(1).flurry.focus == 9


def test_review(monkeypatch):
    setup(10)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = defend().json()["proposal"]
    assert "Disengage + Dodge · 1 Focus · 2d8" in proposal["label"]
    assert not sheet(1).disengaged and sheet(1).flurry.focus == 10
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert sheet(1).dodging and sheet(1).flurry.focus == 9


def test_equipment_and_multiclass(monkeypatch):
    build(MONK=10, FIGHTER=7)
    equip(Id.RAPIER)
    start()
    monkeypatch.setattr("random.randint", lambda a,b: b)
    assert defend().is_success
    assert sheet(1).hp.temporary == 16 and sheet(1).dodging
    assert condition("restrained").is_success and condition("restrained", False).is_success
    assert not sheet(1).dodging and sheet(1).disengaged and sheet(1).hp.temporary == 16


def test_rests(monkeypatch):
    setup(10)
    monkeypatch.setattr("random.randint", lambda *_: 3)
    assert defend().is_success
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    for rest, expected in (("short", 6), ("long", 0)):
        assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + rest).is_success
        server.rooms.clear()
        assert sheet(1).hp.temporary == expected and sheet(1).flurry.focus == 10
