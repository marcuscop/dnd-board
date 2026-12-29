"""SRD 5.2.1 p. 110. The object has no independent creature turn or action pool."""
import json
import pytest

from dnd_board import server
from dnd_board.character_sheet import AbilityType, CreatureSize, SpellId, build_saving_throw_roll_payload
from test_arcane_attacks import prepare
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_first_aid import A, B, hp
from test_knockout import choose
from test_repeated_attacks import THIRD, slots, state, use
from test_unarmed_actions import BASE, answer, client, party, room, sheet

HAND = SpellId.BIGBY_S_HAND


def play(mode, target=B, level=5, **kwargs):
    params = dict(hand=mode, playerKey=A, confirmed=True)
    if target:
        params["targets"] = json.dumps([target])
    if room().encounter:
        params["turnId"] = turn()
    if s := state():
        params.update(startedAt=s.startedAt, revision=s.revision)
        action = "strike"
    else:
        params.update(castKey="bigbySHand", spellSlotLevel=level)
        action = "open"
    return client.post(FIRST + "/repeat/" + action, params={k: v for k, v in (params | kwargs).items() if v is not None})


def adjust(**kwargs):
    s = state()
    return client.post(FIRST + "/hand", params=dict(playerKey="dm", startedAt=s.startedAt, revision=s.revision) | kwargs)


def escape(method="athletics", **kwargs):
    s = state()
    params = dict(playerKey=B, confirmed=True, startedAt=s.startedAt, revision=s.revision)
    if room().encounter:
        params["turnId"] = turn()
    return client.post(BASE + "/sheet/" + B + "/repeat/" + method, params={k: v for k, v in (params | kwargs).items() if v is not None})


@pytest.fixture(autouse=True)
def setup_hand(party, monkeypatch):
    prepare(HAND)
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)


def test_fist(monkeypatch):
    start()
    before = slots(6)
    checkpoint(monkeypatch, room(), lambda: play("fist", level=6))
    assert state().hand.current == sheet(1).hp.max and room().hit_points[B] == 16
    assert play("fist").status_code == 409
    assert advance().is_success and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 2)
    checkpoint(monkeypatch, room(), lambda: play("fist", THIRD))
    assert room().hit_points[THIRD] == 2 and slots(6) == before - 1


def test_grasp(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: play("grasp", level=6))
    assert state().hand.victim == B and sheet().speed == 0 and sheet().handHolds
    assert play("crush", THIRD).status_code == 409
    checkpoint(monkeypatch, room(), lambda: play("crush"))
    assert room().hit_points[B] == 21 and state().hand.victim == B
    assert play("crush").status_code == 409
    assert advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: b)
    checkpoint(monkeypatch, room(), escape)
    assert not state().hand.victim and sheet().speed > 0


def test_interpose(monkeypatch):
    def dex():
        return build_saving_throw_roll_payload(sheet(1), A, AbilityType.DEXTERITY).total
    initial = dex()
    ac = sheet(1).armorClass
    checkpoint(monkeypatch, room(), lambda: play("interpose", None))
    assert sheet(1).armorClass == ac
    checkpoint(monkeypatch, room(), lambda: adjust(cover=True))
    assert sheet(1).armorClass == ac + 2 and dex() == initial + 2
    assert condition("threeQuartersCover").is_success
    assert sheet(1).armorClass == ac + 5 and dex() == initial + 5
    assert condition("threeQuartersCover", False).is_success
    assert play("fist").is_success and sheet(1).armorClass == ac
    assert adjust(cover=True).status_code == 409
    checkpoint(monkeypatch, room(), lambda: adjust(hp=0))
    assert not state()


@pytest.mark.parametrize("mode,ability", [("push", "Strength"), ("grasp", "Dexterity")])
@pytest.mark.parametrize("fail", [False, True])
def test_save(monkeypatch, mode, ability, fail):
    assert client.post(BASE + "/sheet/player-2/save-preference?playerKey=dm&enabled=true").is_success
    monkeypatch.setattr("random.randint", lambda a, b: b)
    before = slots(5)
    assert play(mode).is_success
    info = room().pending_save.public()
    assert ability in info["label"] and info["dc"] == 17
    assert answer(key=3).status_code == 403
    checkpoint(monkeypatch, room(), lambda: answer(f"fail={str(fail).lower()}"))
    assert slots(5) == before - 1 and not room().selection
    assert bool(sheet().handHolds) == (mode == "grasp" and fail)
    text = "resisted" if not fail else "Grappled" if mode == "grasp" else "push up to 20 feet"
    assert any(text in e.summary for e in room().events)
    assert room().hit_points.get(B, 30) == 30


@pytest.mark.parametrize("mode", ["grasp", "push"])
def test_size(monkeypatch, mode):
    room().party.members[1].sheet.creatureSize = CreatureSize.GARGANTUAN
    server.save_room_to_disk(room())
    assert play(mode).status_code == 409 and not state()
    assert play("fist").is_success


def test_review(monkeypatch):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    proposal = play("grasp").json()["proposal"]
    assert "Huge" in proposal["label"] and not state()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={"targets": [THIRD]}))
    assert sheet(3).handHolds and not sheet().handHolds
    proposal = play("crush", THIRD).json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).status_code == 409
    assert use("release").is_success and not sheet(3).handHolds
    assert client.post(url, json={}).status_code == 409


@pytest.mark.parametrize("path", ["manual", "release", "destroy", "concentration", "escape", "end"])
def test_hold(monkeypatch, path):
    from dnd_board.character_sheet import build_attack_roll_payload, attack_roll_with_target_condition_modifiers
    from dnd_board.application.unarmed import free_hands
    hands = free_hands(sheet(1))
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert play("grasp").is_success
    assert free_hands(sheet(1)) == hands and sheet().handHolds
    assert play("grasp", THIRD).status_code == 409
    assert escape("acrobatics").is_success and sheet().handHolds
    roll = build_attack_roll_payload(sheet(), B, sheet().attacks[0])
    assert attack_roll_with_target_condition_modifiers(roll, sheet(1), sheet()).d20Disadvantage
    assert attack_roll_with_target_condition_modifiers(roll, sheet(3), sheet()).d20Disadvantage
    if path == "manual":
        checkpoint(monkeypatch, room(), lambda: condition("grappled", False, 2))
    elif path == "release":
        checkpoint(monkeypatch, room(), lambda: use("release"))
    elif path == "destroy":
        checkpoint(monkeypatch, room(), lambda: adjust(hp=0))
    elif path == "concentration":
        assert condition("incapacitated").is_success
    elif path == "escape":
        monkeypatch.setattr("random.randint", lambda a, b: b)
        checkpoint(monkeypatch, room(), lambda: escape("acrobatics"))
    else:
        checkpoint(monkeypatch, room(), lambda: use("end"))
    assert not sheet().handHolds and sheet().speed > 0
    assert bool(state()) == (path in ("release", "escape", "manual"))


@pytest.mark.parametrize("opening", [True, False])
def test_fist_knockout(monkeypatch, opening):
    if not opening:
        assert play("interpose", None).is_success
    assert hp(1).is_success and play("fist").is_success
    assert room().pending_save.public()["knockout"]
    checkpoint(monkeypatch, room(), choose)
    assert adjust(hp=0).is_success and sheet().knockoutResting


def test_crush_lethal(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert play("grasp").is_success and hp(1).is_success
    assert play("crush").is_success
    assert not room().pending_save and not room().knockouts and room().hit_points[B] == 0


def test_denials(monkeypatch):
    before = slots(5)
    assert play("crush").status_code == 409
    assert play("push", None).status_code == 409
    assert play("interpose").status_code == 400
    assert play("fist", confirmed=False).status_code == 409
    assert play("fist", hand=None).status_code == 409
    assert not state() and slots(5) == before
    assert play("interpose", None).is_success
    assert adjust(hp=5, playerKey=A).status_code == 403
    assert adjust(hp=31).status_code == 400
    assert adjust(hp=-1).status_code == 400
    assert use().status_code == 409 and play("crush").status_code == 409
    checkpoint(monkeypatch, room(), lambda: adjust(hp=9))
    assert adjust(hp=0, revision=0).status_code == 409
    assert state().hand.current == 9 and sheet(1).hp.current == 30 and state().remaining == 10


def test_private(monkeypatch):
    from dataclasses import replace
    from dnd_board.character_sheet import TokenKind
    room().tokens["secret"] = replace(room().tokens[B], id="secret", owner="dm", kind=TokenKind.ASSET)
    server.save_room_to_disk(room())
    assert play("grasp", "secret", playerKey="dm").status_code == 400 and not state()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert play("grasp").is_success and sheet().handHolds
    room().tokens[B] = replace(room().tokens[B], owner="dm", kind=TokenKind.ASSET)
    server.save_room_to_disk(room())
    assert not state().hand.victim


def test_counterspell(monkeypatch):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType
    from dnd_board.rules.spells import wizard_spell_entry
    other = room().party.members[1].sheet
    other.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
    other.spells = [wizard_spell_entry(SpellId.COUNTERSPELL)]
    server.save_room_to_disk(room())
    start()
    before = slots(5)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert play("grasp").json()["awaitingReaction"] and not state()
    prompt, = room().pending_resolution_prompts.values()
    path = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert slots(5) == before and not state() and not sheet().handHolds


def test_duration_and_miss(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert play("fist").is_success and room().hit_points.get(B, 30) == 30
    for _ in range(9):
        assert advance().is_success and advance().is_success
    assert state().remaining == 1 and play("grasp").is_success and sheet().handHolds
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not state() and not sheet().handHolds


def test_unchanged_corrections():
    assert play("interpose", None).is_success
    count, revision = len(room().events), state().revision
    assert adjust(hp=state().hand.current).json()["unchanged"]
    assert adjust(cover=False).json()["unchanged"]
    assert len(room().events) == count and state().revision == revision


@pytest.mark.parametrize("mode", ["push", "fist"])
def test_bound_target(monkeypatch, mode):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert play("grasp").is_success
    assert play(mode, THIRD).status_code == 409
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert play(mode, THIRD).status_code == 409
    proposal = play(mode).json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [THIRD]}).status_code == 409
    assert client.post(url, json={}).is_success and sheet().handHolds
    assert use("release").is_success
    assert play(mode, THIRD).json()["proposal"]
