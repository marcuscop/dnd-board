"""Shared class grants, SRD 5.2.1 pp. 25, 29, 48, 51, 55, 59, 177."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType
from dnd_board.rules.shared.resources import ResourceId as R
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, start, turn
from test_flurry import strike as flurry
from test_ready_attack import left, normal_attack, prepare, retry, strike, weapons
from test_unarmed_actions import BASE, act, answer, client, party, room, sheet


def build(**levels):
    room().party.members[0].sheet.classes = [
        CharacterClassLevel(ClassType[name], level) for name, level in levels.items()
    ]
    server.save_room_to_disk(room())


@pytest.mark.parametrize("levels,count", [
    (dict(MONK=3, FIGHTER=2), 1), (dict(MONK=4, RANGER=4), 1),
    (dict(MONK=5), 2), (dict(BARBARIAN=5), 2), (dict(PALADIN=5), 2), (dict(RANGER=5), 2),
    (dict(MONK=20), 2), (dict(MONK=5, BARBARIAN=5, PALADIN=5, RANGER=5), 2),
    (dict(MONK=5, FIGHTER=5), 2), (dict(FIGHTER=11, MONK=5), 3), (dict(FIGHTER=20), 4),
])
def test_grants(levels, count):
    build(**levels)
    start()
    assert {attack.activationInstances for attack in sheet(1).attacks} == {count}
    for _ in range(count):
        assert normal_attack().is_success
        assert left(R.ACTION) == 0 and left(R.BONUS_ACTION) == 1
        server.rooms.clear()
    assert normal_attack().status_code == 409


@pytest.mark.parametrize("own_turn", [True, False])
def test_ready(monkeypatch, own_turn):
    build(MONK=5)
    plan = prepare(own_turn=own_turn)
    retry(monkeypatch, lambda: strike(plan))
    assert left(R.REACTION) == 0
    assert normal_attack().status_code == (200 if own_turn else 409)
    assert normal_attack().status_code == 409


def test_replacement(monkeypatch):
    build(MONK=5)
    start()
    assert act(turn=f"&turnId={turn()}").is_success
    checkpoint(monkeypatch, room(), answer)
    assert sheet().grapples
    assert left(R.ACTION) == 0
    retry(monkeypatch, normal_attack)
    assert normal_attack().status_code == 409


def test_flurry_between_attacks(monkeypatch):
    build(MONK=5)
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    retry(monkeypatch, normal_attack)
    assert flurry(option=None).is_success
    assert flurry(option=None, target=3).is_success
    assert sheet(1).flurry.focus == 4
    assert normal_attack().is_success
    assert normal_attack().status_code == 409


def test_approval_and_expiry(monkeypatch):
    build(MONK=5)
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = normal_attack().json()["proposal"]
    assert left(R.ACTION) == 1
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert left(R.ACTION) == 0
    assert advance().is_success
    proposal = normal_attack().json()["proposal"]
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409


def test_surge():
    build(MONK=5, FIGHTER=2)
    start()
    assert normal_attack().is_success
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    for _ in range(3):
        assert normal_attack().is_success
    assert normal_attack().status_code == 409
