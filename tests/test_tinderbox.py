"""SRD 5.2.1 pp. 98, 100. Location-based ignition and one-minute fires."""
import pytest

from dnd_board import server
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId
from test_burning import sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, ENCOUNTER, ORDER, advance, condition, start, turn
from test_ground_oil import change, patch, pour
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room


@pytest.fixture
def box(party):
    return grant("tinderbox")


def use(box, fire="oil", player=A, **options):
    params = dict(playerKey=player)
    if room().encounter:
        params["turnId"] = turn()
    body = dict(item=box, fire=fire, confirmed=True)
    if fire == "oil":
        body.update(patch=patch().id, revision=patch().revision)
    if fire in ("exposed", "other"):
        body.update(location="West hearth")
    return client.post(FIRST + "/tinderbox", params=params, json=body | options)


def ground():
    grant("oil")
    assert pour().is_success


def pending():
    return participant_state(room().encounter, A).kindling


def test_light(box, monkeypatch):
    start()
    ground()
    assert change("enter").is_success
    checkpoint(monkeypatch, room(), lambda: use(box))
    assert patch().lit and patch().anchor == A and sheet(2).hp.current == 30
    assert not left(ResourceId.BONUS_ACTION) and item(box).quantity == 1
    assert use(box).status_code == use(box, "exposed").status_code == 409
    assert advance().is_success and sheet(2).hp.current == 30
    assert advance().is_success and sheet(2).hp.current == 25
    for _ in range(3):
        assert advance().is_success
    assert not room().ground_oil


def test_denials(box):
    ground()
    start()
    before = patch()
    assert use(box, player=B).status_code == 403
    for invalid in [dict(confirmed=False), dict(item="club"), dict(patch="gone"), dict(seconds=60),
                    dict(location="West"), dict(revision="old")]:
        assert use(box, **invalid).status_code == 409
    assert change("enter").is_success
    assert use(box, revision=before.revision).status_code == 409
    assert use(box, "exposed", location=" EAST GATE ").status_code == 409
    assert condition("incapacitated").is_success and use(box).status_code == 409
    assert condition("incapacitated", False).is_success and left(ResourceId.BONUS_ACTION)
    assert advance().is_success and use(box).status_code == 409 and not patch().lit


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(box, policy, monkeypatch):
    ground()
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = use(box).json()["proposal"]
    assert "East gate" in proposal["label"] and left(ResourceId.BONUS_ACTION) and not patch().lit
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).status_code == 400
    assert condition("incapacitated").is_success and client.post(url, json={}).status_code == 409
    assert condition("incapacitated", False).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert patch().lit and not left(ResourceId.BONUS_ACTION)


def test_exposed(box, monkeypatch):
    start()
    checkpoint(monkeypatch, room(), lambda: use(box, "exposed"))
    assert not left(ResourceId.BONUS_ACTION) and left(ResourceId.ACTION)
    assert not room().ground_oil and not room().burning and item(box).quantity == 1
    assert "West hearth" in room().events[-1].summary and use(box, "exposed").status_code == 409


def test_outside(box, monkeypatch):
    assert use(box, "other").status_code == 409
    for invalid in [True, 59, 60.5]:
        assert use(box, "other", seconds=invalid).status_code == 422
    checkpoint(monkeypatch, room(), lambda: use(box, "other", seconds=60))
    assert "1 minute" in room().events[-1].summary and item(box).quantity == 1


def test_minute(box, monkeypatch):
    original = box
    box = grant("tinderbox")
    start()
    assert use(box, "other", seconds=60).status_code == 409
    checkpoint(monkeypatch, room(), lambda: use(box, "other"))
    key = pending().id
    finish = lambda: use(None, "finish", attempt=key)
    assert pending().turns == 10 and use(box, "other").status_code == 409
    assert left(ResourceId.ACTION) and left(ResourceId.BONUS_ACTION)
    for n in range(10, 0, -1):
        assert finish().status_code == 409
        assert advance().is_success and pending().turns == n
        if n == 1:
            checkpoint(monkeypatch, room(), advance)
        else:
            assert advance().is_success
        assert pending().turns == n - 1
    assert use(original, "finish", attempt=key).status_code == 409
    assert use(box, "finish", attempt="old").status_code == 409
    checkpoint(monkeypatch, room(), finish)
    assert not pending() and finish().status_code == 409 and item(box).quantity == 1


def test_stop(box, monkeypatch):
    start()
    assert use(box, "other").is_success
    key = pending().id
    assert advance().is_success
    stop = lambda: use(None, "stop", attempt=key)
    checkpoint(monkeypatch, room(), stop)
    assert not pending() and stop().status_code == 409
    assert advance().is_success and use(box, "other").is_success
    assert stop().status_code == 409
    checkpoint(monkeypatch, room(), lambda: client.delete(ENCOUNTER + "?playerKey=dm"))
    assert not room().encounter


@pytest.mark.parametrize("action", ["light", "remove", "enter", "give"])
def test_stale_review(box, action):
    ground()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = use(box).json()["proposal"]
    if action == "give":
        assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=box, target=B)).is_success
    else:
        assert change(action).is_success
    path = server.save_path(room().id)
    before = path.read_bytes()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409 and path.read_bytes() == before


def test_hand(box):
    key = grant("dagger")
    assert client.post(FIRST + "/equipment/" + key + "/slot?playerKey=" + A + "&slot=offHand").is_success
    assert use(box, "exposed").status_code == use(box, "other", seconds=60).status_code == 409


def test_roster(box, monkeypatch):
    start()
    assert use(box, "other").is_success and advance().is_success
    url = ENCOUNTER + "?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.put(url, json=ORDER[:1]))
    assert pending().turns == 9
    checkpoint(monkeypatch, room(), lambda: client.put(url, json=ORDER[1:]))
    assert client.put(url, json=ORDER).is_success and not pending()
