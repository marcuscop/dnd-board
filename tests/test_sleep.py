"""SRD pp. 17–18, 184–186, 191. Natural sleep and posture are independent."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import ConditionType as C, SpellId, EquipmentSlot
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, start, take
from test_first_aid import hp
from test_held_gear import ROD, MAIN, setup
from test_initiative_features import A, B, ROLL
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room, sheet


def sleep(active=True, owner="dm", actor=A):
    return client.post(BASE + "/sheet/" + actor + "/natural-sleep", params=dict(playerKey=owner, active=active))


def change(monkeypatch, active):
    def attempt():
        assert sheet(1).naturalSleep != active
        result = sleep(active)
        if result.is_success:
            assert result.json()["sheet"]["naturalSleep"] == active
        return result
    checkpoint(monkeypatch, room(), attempt)
    assert sheet(1).naturalSleep == active


def test_sleep_and_stand(monkeypatch):
    setup((ROD, MAIN, A))
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(room())
    change(monkeypatch, True)
    assert set(sheet(1).conditions) == {C.UNCONSCIOUS, C.PRONE}
    assert A not in room().active_concentrations
    assert sheet(1).equipment[0].slot == EquipmentSlot.CARRIED
    assert condition("prone", False).status_code == condition("unconscious", False).status_code == 409
    assert sleep().status_code == 409
    start()
    assert take().status_code == 400 and travel("stand").status_code == 409
    change(monkeypatch, False)
    assert sheet(1).conditions == [C.PRONE]
    assert travel("stand").is_success and sheet(1).movementSpent == 15
    assert not sheet(1).conditions and take().is_success


@pytest.mark.parametrize("first", ["heal", "wake"])
def test_dying_overlap(monkeypatch, first):
    assert sleep().is_success and hp(0, A).is_success
    if first == "heal":
        assert hp(5, A).is_success
    else:
        change(monkeypatch, False)
    assert C.UNCONSCIOUS in sheet(1).conditions and C.PRONE in sheet(1).conditions
    if first == "heal":
        change(monkeypatch, False)
    else:
        assert hp(5, A).is_success
    server.rooms.clear()
    assert sheet(1).conditions == [C.PRONE] and not sheet(1).naturalSleep


def test_authority():
    assert sleep(owner=A).status_code == sleep(owner=B).status_code == 403
    assert sleep(False).status_code == 409
    assert condition("unconscious").is_success and sleep().status_code == 409
    assert condition("unconscious", False).is_success
    assert sleep().is_success and condition("unconscious").is_success
    assert sleep(False).is_success and C.UNCONSCIOUS in sheet(1).conditions
    assert condition("unconscious", False).is_success
    assert sleep().is_success and condition("dead").is_success
    server.rooms.clear()
    assert not sheet(1).naturalSleep and C.DEAD in sheet(1).conditions


def test_pending():
    from dnd_board.rules.feats import general_feat_feature
    room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    assert client.post(FIRST + "/rolls/ability-check?ability=strength&playerKey=player-1").is_success
    assert room().pending_resolution_prompts and sleep().status_code == 409
    assert condition("unconscious", actor=2).status_code == 409
    assert client.post(FIRST + "/exhaustion?playerKey=dm&level=6").status_code == 409
    assert not room().natural_sleep and not sheet(1).conditions and not sheet(2).conditions


def test_initiative(monkeypatch):
    from test_circumstance import fixed
    assert sleep().is_success
    assert client.post(ROLL + "&fixed=true", json=[A]).json()["initiatives"][0]["total"] == 5
    fixed(monkeypatch, 17, 2)
    assert client.post(ROLL, json=[A]).json()["initiatives"][0]["total"] == 2
    assert sheet(1).naturalSleep and sleep(False).is_success
    assert client.post(ROLL + "&fixed=true", json=[A]).json()["initiatives"][0]["total"] == 10


@pytest.mark.parametrize("mode", ["condition", "zero", "legacy", "initial"])
def test_posture(monkeypatch, mode):
    if mode == "initial":
        room().party.members[0].sheet.conditions = [C.UNCONSCIOUS]
        server.write_room_save(room(), server.save_path(room().id))
    elif mode == "legacy":
        room().condition_overrides[A] = [C.UNCONSCIOUS]
        server.write_room_save(room(), server.save_path(room().id))
    elif mode == "condition":
        checkpoint(monkeypatch, room(), lambda: condition("unconscious"))
    else:
        checkpoint(monkeypatch, room(), lambda: hp(0, A))
    server.rooms.clear()
    assert sheet(1).conditions == [C.UNCONSCIOUS, C.PRONE]
    assert not sheet(1).naturalSleep
    if mode == "zero":
        checkpoint(monkeypatch, room(), lambda: hp(3, A))
    else:
        checkpoint(monkeypatch, room(), lambda: condition("unconscious", False))
    assert sheet(1).conditions == [C.PRONE]


@pytest.mark.parametrize("protection", [C.UNCONSCIOUS, C.PRONE])
@pytest.mark.parametrize("suppressed", [True, False])
def test_protected(protection, suppressed):
    if suppressed:
        room().suppressed_conditions[A] = [protection]
    else:
        room().party.members[0].sheet.conditionImmunities = [protection]
    server.save_room_to_disk(room())
    assert condition("unconscious").is_success
    assert C.PRONE not in sheet(1).conditions
    assert condition("unconscious", False).is_success
    assert C.PRONE not in sheet(1).conditions


def test_same_sequence():
    from test_ordered_hp import start as prepare, resolve, damage, heal
    prepare(4)
    target = resolve(damage(4), heal(3))
    assert target["conditions"] == ["prone"] and target["hp"]["current"] == 3


def test_npc(monkeypatch):
    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Scout"}).json()["id"]
    assert sleep(actor=npc).status_code == 409
    assert client.post(BASE + "/interactions/trade?playerKey=dm", json={"npc": npc, "opened": False}).is_success
    checkpoint(monkeypatch, room(), lambda: sleep(actor=npc))
    state = client.get(BASE + "/sheet/" + npc + "?playerKey=" + A).json()["sheet"]
    assert state["naturalSleep"] and "prone" in state["conditions"]
    import asyncio
    current = room()
    asyncio.run(server.delete_token(current, server.Player("dm", "DM", "dm", None, current.id), npc))
    server.rooms.clear()
    assert npc not in room().tokens and npc not in room().natural_sleep and npc not in room().condition_overrides


def test_sleep_and_rest():
    from test_knockout import rest
    assert sleep().is_success
    assert rest("long").is_success and sheet(1).naturalSleep
    assert C.UNCONSCIOUS in sheet(1).conditions
    assert sleep(False).is_success and sheet(1).conditions == [C.PRONE]


def test_knockout_overlap(monkeypatch):
    from dnd_board.rules.dying import Knockout
    from test_first_aid import aid
    assert sleep(actor=B).is_success
    room().knockouts[B] = Knockout(addedUnconscious=False)
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: sleep(False, actor=B))
    assert C.UNCONSCIOUS in sheet().conditions and sheet().knockoutResting
    monkeypatch.setattr("random.randint", lambda a, b: 15)
    assert aid().is_success
    assert sheet().conditions == [C.PRONE]


@pytest.mark.parametrize("stage", ["manual", "awake", "dying"])
def test_level_change(monkeypatch, stage):
    assert sleep().is_success
    if stage == "manual":
        assert condition("unconscious").is_success
    else:
        assert hp(0, A).is_success and sleep(False).is_success
        assert condition("unconscious", False).status_code == 409
        if stage == "awake":
            assert hp(5, A).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(FIRST + "/level?playerKey=dm&delta=-1"))
    if stage == "manual":
        assert sleep(False).is_success and C.UNCONSCIOUS in sheet(1).conditions
        assert condition("unconscious", False).is_success
    elif stage == "dying":
        assert room().hit_points[A] == 0 and C.UNCONSCIOUS in sheet(1).conditions
        assert hp(5, A).is_success
    server.rooms.clear()
    assert sheet(1).conditions == [C.PRONE]


def test_manual_cause_while_dying():
    assert sleep().is_success and hp(0, A).is_success and sleep(False).is_success
    assert condition("unconscious").is_success and hp(5, A).is_success
    server.rooms.clear()
    assert set(sheet(1).conditions) == {C.UNCONSCIOUS, C.PRONE}
    assert condition("unconscious", False).is_success and sheet(1).conditions == [C.PRONE]
