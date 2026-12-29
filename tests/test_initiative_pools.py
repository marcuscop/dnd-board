"""SRD pp. 31–33, 41–43. Automatic recovery at the end of an Initiative check."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import AbilityScores, CharacterClassLevel, ClassType, ResourceTracker, TimeEconomy
from dnd_board.rules.shared.resources import ResourceId, ResourceRecovery, ResourceRecoveryTrigger
from test_cast_payment import checkpoint
from test_dodge import start
from test_initiative_features import A, B, ROLL
from test_unarmed_actions import BASE, client, party, room, sheet

BARD = "bardicInspiration"
DRUID = "wildShape"
REST = BASE + "/sheet/rest?playerKey=dm&rest="


def configure(bard=18, druid=20, charisma=18, uses=(0, 0)):
    first, second, _ = room().party.members
    first.abilityScores = AbilityScores(10, 10, 10, 10, 10, charisma)
    for member, kind, level, key, remaining in (
        (first, ClassType.BARD, bard, BARD, uses[0]), (second, ClassType.DRUID, druid, DRUID, uses[1]),
    ):
        member.sheet.classes = [CharacterClassLevel(kind, level)]
        if level < 20:
            member.sheet.classes.append(CharacterClassLevel(ClassType.FIGHTER, 20 - level))
        room().resource_uses[member.id] = {key: remaining}
    server.save_room_to_disk(room())
    server.rooms.clear()


def balances():
    return tuple(next((r.currentUses, r.maxUses) for r in sheet(i).resources if r.id == key)
                 for i, key in enumerate((BARD, DRUID), 1))


@pytest.mark.parametrize("bard,druid,cha,uses,expected", [
    (18, 20, 18, (0, 0), ((2, 4), (1, 4))),
    (18, 20, 18, (1, 1), ((2, 4), (1, 4))),
    (20, 20, 18, (2, 2), ((2, 4), (2, 4))),
    (19, 20, 18, (3, 4), ((3, 4), (4, 4))),
    (18, 20, 8, (0, 1), ((1, 1), (1, 4))),
    (18, 20, 12, (1, 0), ((1, 1), (1, 4))),
    (17, 19, 18, (0, 0), ((0, 4), (0, 4))),
])
def test_thresholds(bard, druid, cha, uses, expected):
    configure(bard, druid, cha, uses)
    assert client.post(ROLL + "&fixed=true", json=[A, B]).is_success
    assert tuple(x[0] for x in balances()) == uses
    rows = client.post(ROLL, json=[A, B]).json()["initiatives"]
    for row, before, (after, maximum), label in zip(rows, uses, expected, ("Bardic Inspiration", "Wild Shape"), strict=True):
        assert row.get("recovered", []) == ([f"{label} ({after}/{maximum})"] if after > before else [])
    start()
    server.rooms.clear()
    assert balances() == expected


@pytest.mark.parametrize("bard,druid,capacity", [(1, 2, 2), (4, 5, 2), (5, 6, 3), (18, 16, 3), (20, 17, 4)])
def test_rests(bard, druid, capacity):
    configure(bard, druid)
    for count in (1, 2):
        assert client.post(REST + "short").is_success
        server.rooms.clear()
        assert balances() == ((4 if bard >= 5 else 0, 4), (count, capacity))
    assert client.post(REST + "long").is_success
    server.rooms.clear()
    assert balances() == ((4, 4), (capacity, capacity))


def test_table_roll(monkeypatch):
    configure()
    table = dict(tableTotals={A: 16, B: 9}, rolled=[B])
    checkpoint(monkeypatch, room(), lambda: client.post(ROLL, json=table))
    assert balances() == ((0, 4), (1, 4))


def test_final_roll(monkeypatch):
    configure()
    assert client.post(BASE + "/sheet/player-2/inspiration-award?playerKey=dm").is_success
    choice = client.post(ROLL, json=[A, B]).json()["inspiration"]
    assert balances() == ((0, 4), (0, 4))
    url = BASE + "/inspiration/" + choice["id"] + "?playerKey=" + B + "&dieIndex=0"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert balances() == ((2, 4), (1, 4))


def test_adjustment(monkeypatch):
    configure(druid=1)
    assert DRUID not in [r.id for r in sheet(2).resources]
    url = BASE + "/sheet/player-1/resources/bardicInspiration?currentUses=1&playerKey="
    assert client.post(url + B).status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    assert next(r.currentUses for r in sheet(1).resources if r.id == BARD) == 1


@pytest.mark.parametrize("target,amount", [(0, None), (-1, None), (True, None), (2, 1)])
def test_bad_policy(target, amount):
    with pytest.raises(ValueError):
        ResourceRecovery(ResourceRecoveryTrigger.INITIATIVE, amount=amount, restoreTo=target)


def test_authored_pools():
    configure()
    for member, resource in zip(room().party.members, (ResourceId.BARDIC_INSPIRATION, ResourceId.WILD_SHAPE)):
        member.sheet.resources = [ResourceTracker(
            "custom", "Custom", 0, 5, TimeEconomy.SPECIAL, "Manual only", resource, recoveries=(),
        )]
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert client.post(ROLL, json=[A, B]).is_success
    assert client.post(REST + "long").is_success
    server.rooms.clear()
    for i, resource in enumerate((ResourceId.BARDIC_INSPIRATION, ResourceId.WILD_SHAPE), 1):
        assert [(r.id, r.currentUses, r.maxUses) for r in sheet(i).resources if r.resource == resource] == [
            ("custom", 0, 5)]
        assert [a.description for a in sheet(i).abilities if a.resourceId == resource] == ["Manual only"]


def test_custom_id_collision():
    configure()
    room().party.members[0].sheet.resources = [ResourceTracker(
        BARD, "Points", 0, 5, TimeEconomy.SPECIAL, "Manual only", ResourceId.SORCERY_POINTS, recoveries=(),
    )]
    server.save_room_to_disk(room())
    server.rooms.clear()
    pool = next(r for r in sheet(1).resources if r.resource == ResourceId.BARDIC_INSPIRATION)
    assert pool.id != BARD and pool.currentUses == 4
    assert client.post(f"{BASE}/sheet/{A}/resources/{pool.id}?playerKey=dm&currentUses=0").is_success
    assert client.post(ROLL, json=[A]).is_success
    server.rooms.clear()
    assert {r.id: r.currentUses for r in sheet(1).resources if r.id in (BARD, pool.id)} == {BARD: 0, pool.id: 2}


def test_pending_check():
    from dnd_board.rules.feats import general_feat_feature

    configure()
    room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    assert client.post(BASE + "/sheet/player-1/rolls/ability-check?ability=strength&playerKey=player-1").is_success
    before = server.save_path(room().id).read_bytes()
    for actor, key in ((A, BARD), (B, DRUID)):
        assert client.post(f"{BASE}/sheet/{actor}/resources/{key}?playerKey=dm&currentUses=1").status_code == 409
    assert room().pending_resolution_prompts and balances() == ((0, 4), (0, 4))
    assert server.save_path(room().id).read_bytes() == before
