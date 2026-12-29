"""SRD pp. 64, 67, 97, 206, 215. Charged activations and item spell timing."""
import pytest

from dnd_board import server
from dnd_board.rules.encounter import ActionAllowance, ActionCategory, AllowanceSource, grant_action_allowance
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, take, turn
from test_jumping import configure
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room

A, B = "player-1", "player-2"
CHIME, KIT = "chimeOfOpening", "healersKit"


def item():
    return room().party.members[0].sheet.equipment[-1]


def setup_item(key, level=3):
    configure(level=level)
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="grant", item=key)).is_success
    if key == KIT:
        assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json=dict(current=0)).is_success


def use(owner=A, **changes):
    body = dict(action="use", item=item().id, target=B, objectName="Iron gate", bonus=True, turnId=turn())
    return client.post(FIRST + "/inventory?playerKey=" + owner, json=body | changes)


@pytest.mark.parametrize("key", [CHIME, KIT])
def test_fast_hands(monkeypatch, key):
    setup_item(key)
    checkpoint(monkeypatch, room(), use)
    assert item().charges == 9 and left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert "Fast Hands" in room().events[-1].summary
    if key == KIT:
        assert room().death_saves[B].stable
    else:
        assert use().status_code == 409 and item().charges == 9
        assert use(bonus=False).is_success and item().charges == 8 and not left(ResourceId.ACTION)


@pytest.mark.parametrize("key", [CHIME, KIT])
def test_denied(key):
    setup_item(key, 2)
    assert use().status_code == 409
    assert use(B, bonus=False).status_code == 403
    assert use(bonus="false").status_code == 422
    assert use(bonus=False, turnId="old").status_code == 409
    assert condition("incapacitated").is_success
    assert use(bonus=False).status_code == 409
    assert item().charges == 10 and left(ResourceId.ACTION) and left(ResourceId.BONUS_ACTION)
    assert condition("incapacitated", False).is_success
    data = dict(action="use", item=item().id, target=B, objectName="Gate", turnId=turn())
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert client.post(FIRST + "/inventory?playerKey=" + A, json=data).status_code == 409
    assert item().charges == 10


@pytest.mark.parametrize("key", [CHIME, KIT])
@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_item_review(monkeypatch, key, policy):
    setup_item(key)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = use().json()["proposal"]
    assert ("Iron gate" if key == CHIME else "Hero2") in proposal["label"]
    assert "Fast Hands" in proposal["label"] and item().charges == 10 and left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).status_code == 400
    assert condition("incapacitated").is_success
    assert client.post(url, json={}).status_code == 409
    assert condition("incapacitated", False).is_success

    def approve():
        assert proposal["id"] in room().proposals and A not in room().last_review
        return client.post(url, json={})

    checkpoint(monkeypatch, room(), approve)
    assert item().charges == 9 and not left(ResourceId.BONUS_ACTION)
    assert client.post(url, json={}).status_code == 404


def test_named_patient():
    setup_item(KIT)
    room().tokens["player-3"].name = "Hero2"
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = use().json()["proposal"]
    assert "Hero2 (player-2)" in proposal["label"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).is_success
    assert room().death_saves[B].stable and "Hero2 (player-2)" in room().events[-1].summary


@pytest.mark.parametrize("key", [CHIME, KIT])
def test_utilize_allowance(key):
    setup_item(key)
    assert take().is_success
    allowance = ActionAllowance(ResourceId.ACTION, 1, AllowanceSource(ResourceId.ACTION), (ActionCategory.ITEM,))
    room().encounter = grant_action_allowance(room().encounter, A, allowance)
    assert use(bonus=False).status_code == (200 if key == KIT else 409)
    assert item().charges == (9 if key == KIT else 10) and left(ResourceId.BONUS_ACTION)


@pytest.mark.parametrize("quick_first", [True, False])
def test_item_cast(quick_first):
    import test_quickened_spell as quick
    owner = quick.setup()
    path = quick.BASE + "/sheet/player-1/inventory?playerKey="
    assert owner.post(path + "dm", json=dict(action="grant", item=CHIME)).is_success

    def ring():
        data = dict(action="use", item=quick.live().party.members[0].sheet.equipment[-1].id,
                    turnId=quick.live().encounter.turnId, objectName="Gate")
        return owner.post(path + A, json=data)

    def cantrip():
        return quick.cast(owner, "quickened-fireBolt")

    first, second = (cantrip, ring) if quick_first else (ring, cantrip)
    assert first().is_success
    server.rooms.clear()
    denied = second()
    assert denied.status_code == 409 and "level 1+" in denied.text
    assert quick.live().party.members[0].sheet.equipment[-1].charges == (10 if quick_first else 9)
    assert quick.left(ResourceId.SECOND_LEVEL_SPELL_SLOTS) == 3
    assert quick.left(ResourceId.SORCERY_POINTS) == (3 if quick_first else 5)
    quick.advance(owner)
    quick.advance(owner)
    assert second().is_success
