"""SRD 5.2.1 pp. 64, 98, 191. Placement, entry and expiry of ground Oil."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import DamageType, SpellId
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_alchemists_fire import A, B, flasks, stock
from test_burning import sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_oil import oil, oils, toss
from test_ready_attack import left, weapons
from test_unarmed_actions import BASE, answer, client, party, room


def params(key):
    return dict(playerKey=key, **({"turnId": turn()} if room().encounter else {}))


def pour(key=A, **updates):
    body = dict(item=oils()[0].id if oils() else "missing", quantity=1, location="East gate", feet=5, confirmed=True)
    return client.post(FIRST + "/pour-oil", params=params(key), json=body | updates)


def patch(index=0):
    return sheet(2).groundOil[index]


def change(action, actor=B, key="dm", index=0, **updates):
    area = patch(index)
    body = dict(patch=area.id, revision=area.revision, action=action)
    return client.post(BASE + "/sheet/" + actor + "/ground-oil", params=params(key), json=body | updates)


def test_pour(monkeypatch, oil):
    start()
    checkpoint(monkeypatch, room(), pour)
    assert patch().location == "East gate" and not patch().lit
    assert not oils() and flasks() and not left(ResourceId.ACTION)
    assert change("enter").is_success and sheet(2).hp.current == 30
    assert change("light").is_success and sheet(2).hp.current == 30
    assert advance().is_success and sheet(2).hp.current == 30
    checkpoint(monkeypatch, room(), advance)
    assert sheet(2).hp.current == 25 and not sheet(2).burning and not sheet(2).coating


def test_denials(stock):
    start()
    assert pour(key=B).status_code == 403
    for data in [dict(location=" "), dict(feet=6), dict(feet=-1), dict(feet=1.5), dict(confirmed=False),
                 dict(quantity=2), dict(item=stock), dict(bonus=True)]:
        assert not pour(**data).is_success
    assert condition("incapacitated").is_success and pour().status_code == 409
    assert not room().ground_oil and oils() and left(ResourceId.ACTION)


@pytest.mark.parametrize("level", [2, 3])
def test_fast_hands(monkeypatch, level):
    from test_jumping import configure
    configure(level=level)
    if level == 2:
        assert pour(bonus=True).status_code == 409 and oils()
    else:
        checkpoint(monkeypatch, room(), lambda: pour(bonus=True))
        assert not left(ResourceId.BONUS_ACTION) and left(ResourceId.ACTION) and not oils()


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = pour().json()["proposal"]
    assert "East gate" in proposal["label"] and oils() and left(ResourceId.ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).status_code == 400
    assert condition("incapacitated").is_success and client.post(url, json={}).status_code == 409
    assert condition("incapacitated", False).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not oils() and not left(ResourceId.ACTION) and not patch().lit


def test_controls(monkeypatch):
    assert pour().is_success
    before = patch()
    assert change("light", key=B).status_code == 403
    checkpoint(monkeypatch, room(), lambda: change("light"))
    assert patch().lit and change("enter", revision=before.revision).status_code == 409
    assert change("light").status_code == 409
    checkpoint(monkeypatch, room(), lambda: change("enter"))
    assert sheet(2).hp.current == 25 and patch().inside and patch().hit
    assert change("enter").status_code == 409
    checkpoint(monkeypatch, room(), lambda: change("leave"))
    assert change("enter").is_success and sheet(2).hp.current == 25
    checkpoint(monkeypatch, room(), lambda: change("nextTurn"))
    checkpoint(monkeypatch, room(), lambda: change("endTurn"))
    assert sheet(2).hp.current == 20
    checkpoint(monkeypatch, room(), lambda: change("remove"))
    assert not room().ground_oil


def test_entry_and_end(monkeypatch):
    start()
    assert pour().is_success and change("light").is_success
    assert change("enter").is_success and change("enter", A).is_success
    assert sheet(1).hp.current == sheet(2).hp.current == 25
    assert change("nextTurn").status_code == change("endTurn").status_code == 409
    assert advance().is_success and sheet(1).hp.current == 25 and sheet(2).hp.current == 25
    assert change("leave").is_success and change("enter").is_success
    assert sheet(2).hp.current == 20
    assert advance().is_success and sheet(2).hp.current == 20
    assert advance().is_success and sheet(1).hp.current == 20 and patch().remaining == 1
    assert advance().is_success and sheet(2).hp.current == 15
    checkpoint(monkeypatch, room(), advance)
    assert not room().ground_oil and sheet(1).hp.current == 15
    assert advance().is_success and sheet(2).hp.current == 15


@pytest.mark.parametrize("defense,loss", [("normal", 10), ("resistant", 5), ("immune", 0), ("vulnerable", 20)])
def test_coated(monkeypatch, defense, loss):
    room().party.members[0].sheet.equipment[-1] = equipment_item(EquipmentId.OIL, quantity=2)
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss(quantity=2).is_success and pour().is_success
    assert change("light").is_success
    if defense != "normal":
        {"immune": room().damage_immunities, "resistant": room().damage_resistances,
         "vulnerable": room().damage_vulnerabilities}[defense][B] = [DamageType.FIRE]
        server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: change("enter"))
    assert sheet(2).hp.current == 30 - loss and sheet(2).coating and not sheet(2).burning


@pytest.mark.parametrize("end", [True, False])
def test_concentration(monkeypatch, end):
    live = room()
    live.party.members[1].sheet.askBeforeSave = True
    live.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(live)
    start()
    assert pour().is_success
    if end:
        assert change("enter").is_success and change("light").is_success and advance().is_success
        attempt = advance
    else:
        assert change("light").is_success
        attempt = lambda: change("enter")
    assert attempt().is_success and live.pending_save and sheet(2).hp.current == 30
    assert change("remove").status_code == 409 and answer(key=1).status_code == 403
    checkpoint(monkeypatch, live, answer)
    assert sheet(2).hp.current == 25 and B not in room().active_concentrations
    assert room().encounter.currentParticipantId == A and patch().inside
    assert patch().hit != end


def test_overlap_and_rest(monkeypatch):
    room().party.members[0].sheet.equipment[-1] = equipment_item(EquipmentId.OIL, quantity=3)
    server.save_room_to_disk(room())
    assert pour(quantity=3).is_success
    assert pour(quantity=2, location=" EAST gate ").status_code == 409
    assert pour(quantity=2, location="West gate").is_success
    assert pour(location="Unlit").is_success
    assert change("enter").is_success and change("light").is_success
    assert change("light", index=1).is_success
    before = patch().revision
    result = change("enter", index=1)
    assert result.is_success and "West gate" in result.text and sheet(2).hp.current == 25
    assert change("nextTurn", revision=before).status_code == 409
    assert change("endTurn").is_success and sheet(2).hp.current == 25
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=shortRest"))
    assert [p.location for p in sheet(2).groundOil] == ["Unlit"] and not patch().canAdvance


def test_shared_turn(monkeypatch):
    from test_controlled_mounts import control, setup
    setup()
    assert control().is_success and pour().is_success
    assert change("enter").is_success and change("light").is_success
    assert change("enter", A).is_success
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).hp.current == sheet(2).hp.current == 25
    assert room().encounter.currentParticipantId == "player-3" and patch().remaining == 2
    assert change("leave").is_success and change("enter").is_success
    checkpoint(monkeypatch, room(), lambda: client.delete(BASE + "/encounter?playerKey=dm"))
    assert not patch().hit and not patch().canAdvance and patch().lit and patch().anchor is None


@pytest.mark.parametrize("boundary", ["advance", "end", "start", "rest"])
def test_removed_patch_checkpoint(monkeypatch, boundary):
    if boundary in ("advance", "end"):
        start()
    assert pour().is_success and change("light").is_success and change("enter").is_success
    assert change("remove").is_success and room().ground_hits and not room().ground_oil
    from test_dodge import ENCOUNTER, ORDER
    url = ENCOUNTER + "?playerKey=dm"
    checkpoint(monkeypatch, room(), {
        "advance": advance,
        "start": lambda: client.post(url, json=ORDER),
        "end": lambda: client.delete(url),
        "rest": lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=shortRest"),
    }[boundary])
    assert not room().ground_hits


def test_shared_space_before_end_hazard(monkeypatch):
    from dnd_board.character_sheet import ConditionType
    from test_occupied import end

    live = room()
    live.party.members[1].sheet.askBeforeSave = True
    live.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(live)
    start()
    assert pour().is_success and change("enter").is_success and change("light").is_success
    assert advance().is_success
    saved = server.save_path(live.id).read_bytes()
    assert end().is_success and live.pending_save
    assert ConditionType.PRONE in sheet(2).conditions
    assert end().status_code == 409 and server.save_path(live.id).read_bytes() == saved
    checkpoint(monkeypatch, live, answer)
    server.rooms.clear()
    assert sheet(2).hp.current == 25 and ConditionType.PRONE in sheet(2).conditions
    assert room().encounter.currentParticipantId == A
    assert sum("ended turn sharing" in e.summary for e in room().events) == 1
