"""SRD 5.2.1 p. 132. Evocation and melee strikes have separate timing."""
import json
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ClassType, PartyMemberSheet, SpellId, SpellSource
from test_cast_payment import checkpoint
from test_lightning import ACTOR, OTHER, DRUID, advance, slots
from test_spell_sources import BASE, PATH, grant, live, setup_caster, start_turns


def setup(*, encounter=True, counter=False, sorcerer=False):
    source = SpellSource.SORCERER if sorcerer else SpellSource.DRUID
    client = setup_caster([grant(SpellId.FLAME_BLADE, source), grant(SpellId.HEROISM, SpellSource.BARD)])
    room, _ = live()
    room.party.members[0].sheet.classes = [replace(DRUID, name=ClassType.SORCERER) if sorcerer else DRUID]
    server.save_room_to_disk(room)
    if encounter:
        start_turns(client, PartyMemberSheet(classes=[replace(DRUID, name=ClassType.WIZARD)],
            spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)] if counter else []))
    return client


def blade():
    active = live()[1].activeConcentration
    return active.conjuredWeapon if active else None


def use(client, action="cast", **options):
    room, _ = live()
    query = dict(playerKey=ACTOR, confirmed=True)
    if action == "cast":
        query.update(castKey="flameBlade", spellSlotLevel=2)
    elif state := blade():
        query.update(startedAt=state.startedAt, revision=state.revision)
    if action == "strike":
        query.update(targets=json.dumps([OTHER]))
    if room.encounter:
        query.update(turnId=room.encounter.turnId)
    return client.post(PATH + "/conjured/" + action, params={k: v for k, v in (query | options).items() if v is not None})


@pytest.mark.parametrize("sorcerer,level,face", [(False, 2, 15), (True, 4, 15), (False, 3, 1), (True, 2, 20)])
def test_actions(monkeypatch, sorcerer, level, face):
    client = setup(sorcerer=sorcerer)
    before = slots(level)
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("rolled at evocation"))
        checkpoint(monkeypatch, live()[0], lambda: use(client, spellSlotLevel=level))
    assert blade().present and blade().level == level and blade().remaining == 100
    assert slots(level) == before - 1 and not live()[0].pending_rolls
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 2)
    checkpoint(monkeypatch, live()[0], lambda: use(client, "strike"))
    damage = (level + 1) * (4 if face == 20 else 2) + (1 if sorcerer else 3)
    assert live()[0].hit_points.get(OTHER, 20) == (20 if face == 1 else 20 - damage)
    assert blade().present and blade().revision == 1 and slots(level) == before - 1
    assert use(client, "strike").status_code == 409
    assert advance(client).is_success and advance(client).is_success
    assert blade().remaining == 99 and use(client, "strike").is_success


def test_return(monkeypatch):
    client = setup()
    assert use(client, spellSlotLevel=3).is_success
    original = blade().startedAt
    left = slots(3)
    assert use(client, "evoke").status_code == 409
    checkpoint(monkeypatch, live()[0], lambda: use(client, "release"))
    assert not blade().present and use(client, "strike").status_code == 409
    assert use(client, "evoke").status_code == 409
    assert advance(client).is_success and advance(client).is_success
    assert use(client, "evoke", spellSlotLevel=4).status_code == 409
    checkpoint(monkeypatch, live()[0], lambda: use(client, "evoke"))
    assert blade().startedAt == original and blade().remaining == 99 and slots(3) == left
    assert use(client, "release", revision=0).status_code == 409
    checkpoint(monkeypatch, live()[0], lambda: use(client, "end"))
    assert not blade()


@pytest.mark.parametrize("path", ["expiry", "rest", "replacement", "incapacitated", "zero", "failure", "success"])
def test_concentration(monkeypatch, path):
    client = setup(encounter=path == "expiry")
    room, _ = live()
    assert use(client).is_success
    assert use(client, "release").is_success
    if path == "expiry":
        assert advance(client).is_success
        room.active_concentrations[ACTOR].conjuredWeapon.remaining = 1
        server.save_room_to_disk(room)
    if path in ("failure", "success"):
        from test_lightning import resolve
        monkeypatch.setattr("random.randint", lambda a, b: 1 if path == "failure" and b == 20 else b)
        roll = client.post(PATH + "/rolls/damage?playerKey=player-1&attackId=club").json()["roll"]
        attempt = lambda: resolve(client, roll, ACTOR)
    else:
        attempt = {
            "expiry": lambda: advance(client),
            "rest": lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=short"),
            "incapacitated": lambda: client.post(PATH + "/conditions/incapacitated?playerKey=dm&active=true"),
            "zero": lambda: client.post(PATH + "/hp?playerKey=dm", json={"current": 0}),
            "replacement": lambda: client.post(PATH + "/protection/cast?playerKey=dm&confirmed=true&spellSlotLevel=1&castKey=heroism", json=[ACTOR]),
        }[path]
    checkpoint(monkeypatch, room, attempt)
    assert bool(blade()) == (path == "success")
    if not blade():
        assert use(client, "evoke").status_code == 409


@pytest.mark.parametrize("face", [1, 20])
def test_counterspell(monkeypatch, face):
    client = setup(counter=True)
    room, _ = live()
    before = slots(2)
    monkeypatch.setattr("random.randint", lambda a, b: min(face, b))
    assert use(client).json()["awaitingReaction"] and not blade()
    prompt, = room.pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={OTHER}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert slots(2) == before - int(face == 20)
    assert bool(blade()) == (face == 20)
    if face == 20:
        assert advance(client).is_success and advance(client).is_success
        monkeypatch.setattr("random.randint", lambda a, b: 1)
        assert use(client, "strike").is_success and not live()[0].pending_resolution_prompts


@pytest.mark.parametrize("accept", [True, False])
def test_knockout(monkeypatch, accept):
    client = setup()
    room, _ = live()
    assert use(client).is_success
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 1}).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 17 if b == 20 else 2)
    assert use(client, "strike").is_success
    assert room.pending_save.request.knockout
    url = BASE + "/save-choices/" + room.pending_save.id
    checkpoint(monkeypatch, room, lambda: client.post(url, params=dict(playerKey=ACTOR, knockout=accept)))
    assert live()[0].hit_points[OTHER] == int(accept)
    assert blade().revision == 1


@pytest.mark.parametrize("defense,loss", [("resistance", 4), ("immunity", 0), ("vulnerability", 18)])
def test_defense(monkeypatch, defense, loss):
    client = setup()
    assert client.post(BASE + f"/sheet/player-2/defenses/{defense}/fire?playerKey=dm&active=true").is_success
    assert use(client).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    checkpoint(monkeypatch, live()[0], lambda: use(client, "strike"))
    assert live()[0].hit_points.get(OTHER, 20) == 20 - loss


def test_approval(monkeypatch):
    client = setup()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    before = slots(2)
    def approve(proposal, ruling):
        path = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
        checkpoint(monkeypatch, live()[0], lambda: client.post(path, json=ruling))
    proposal = use(client).json()["proposal"]
    assert not blade() and slots(2) == before
    approve(proposal, {})
    assert blade() and slots(2) == before - 1
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("rolled before approval"))
        proposal = use(client, "strike", targets=json.dumps([ACTOR])).json()["proposal"]
    assert proposal["mode"] == "single" and blade().revision == 0
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    approve(proposal, {"targets": [OTHER]})
    assert live()[0].hit_points[OTHER] == 11 and blade().revision == 1


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review_target(policy):
    client = setup()
    assert use(client).is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    for invalid in [dict(targets=None), dict(targets="[]"), dict(confirmed=False)]:
        assert use(client, "strike", **invalid).status_code == 409
    assert not live()[0].proposals and blade().revision == 0
    assert use(client, "strike").json()["proposal"]["mode"] == "single"


def test_denials(monkeypatch):
    client = setup()
    before = slots(2)
    assert use(client, confirmed=False).status_code == 409
    assert use(client, spellSlotLevel=1).status_code == 400
    for path in ["attack", "damage", "effect"]:
        response = client.post(PATH + "/spells/flameBlade/rolls/" + path,
            params=dict(playerKey=ACTOR, turnId=live()[0].encounter.turnId, spellSlotLevel=2))
        assert response.status_code == 409
    assert slots(2) == before and not blade()
    assert use(client).is_success
    for invalid in [dict(confirmed=False), dict(targets=None), dict(turnId="old"),
                    dict(targets=json.dumps([ACTOR, OTHER])), dict(spellSlotLevel=4)]:
        assert use(client, "strike", **invalid).status_code in (400, 409)
    assert blade().revision == 0 and slots(2) == before - 1


def test_hand(monkeypatch):
    from dnd_board.rules.equipment import EquipmentId, equipment_item
    client = setup(encounter=False)
    room, _ = live()
    room.party.members[0].sheet.equipment.append(equipment_item(EquipmentId.DAGGER))
    server.save_room_to_disk(room)
    start_turns(client)
    equip = PATH + "/equipment/dagger/slot?playerKey=player-1&slot=offHand"
    assert use(client).is_success
    assert client.post(equip).status_code == 409
    grapple = PATH + "/unarmed?playerKey=player-1&turnId=" + live()[0].encounter.turnId
    assert client.post(grapple, json=dict(action="grapple", target=OTHER)).status_code == 409
    checkpoint(monkeypatch, live()[0], lambda: use(client, "release"))
    assert client.post(equip).is_success
    assert advance(client).is_success and advance(client).is_success
    assert use(client, "evoke").status_code == 409
    assert use(client).status_code == 409
    assert not blade().present


def test_preparation(monkeypatch):
    client = setup()
    assert use(client).is_success
    room, _ = live()
    room.party.members[0].sheet.spells[0] = grant(SpellId.FLAME_BLADE, SpellSource.SORCERER)
    server.save_room_to_disk(room)
    assert use(client, "strike").status_code == 409
    checkpoint(monkeypatch, room, lambda: use(client, "end"))
    assert not blade()


def test_self_hit(monkeypatch):
    client = setup()
    assert use(client).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 2)
    assert client.post(PATH + "/hp?playerKey=dm", json={"current": 1}).is_success
    assert use(client, "strike", targets=json.dumps([ACTOR])).is_success
    room, _ = live()
    url = BASE + "/save-choices/" + room.pending_save.id
    checkpoint(monkeypatch, room, lambda: client.post(url, params=dict(playerKey=ACTOR, knockout=True)))
    assert not blade() and ACTOR in live()[0].knockouts


def test_surge(monkeypatch):
    client = setup(encounter=False)
    room, _ = live()
    room.party.members[0].sheet.classes.append(replace(DRUID, name=ClassType.FIGHTER, level=5))
    server.save_room_to_disk(room)
    start_turns(client)
    assert use(client).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert use(client, "strike").is_success
    assert client.post(PATH + "/resources/actionSurge/rolls/actionSurge",
                       params=dict(playerKey=ACTOR, turnId=live()[0].encounter.turnId)).is_success
    assert use(client, "strike").status_code == 409 and blade().revision == 1


def test_private_target():
    from dnd_board.character_sheet import TokenKind
    client = setup()
    assert use(client).is_success
    room, _ = live()
    room.tokens["secret"] = replace(room.tokens[OTHER], id="secret", owner="dm", kind=TokenKind.ASSET)
    server.save_room_to_disk(room)
    for player in (ACTOR, "dm"):
        assert use(client, "strike", targets='["secret"]', playerKey=player).status_code == 400
    assert blade().revision == 0
