"""SRD 5.2.1 pp. 8, 15–16, 90–91. Shared normal and long range bands."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import D20DisadvantageSource as Penalty
from dnd_board.rules.equipment import EquipmentId as Weapon, EQUIPMENT_DEFINITIONS
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_ready_attack import ACTOR, TARGET, left, prepare, strike
from test_unarmed_actions import BASE, client, party, room, sheet
from test_underwater_range import attack
from test_wind import equip, wind


def test_catalog():
    expected = {
        **{key: (20, 60) for key in (Weapon.DAGGER, Weapon.HANDAXE, Weapon.LIGHT_HAMMER,
                                     Weapon.SPEAR, Weapon.TRIDENT)},
        Weapon.JAVELIN: (30, 120), Weapon.LIGHT_CROSSBOW: (80, 320), Weapon.SHORTBOW: (80, 320),
        Weapon.HAND_CROSSBOW: (30, 120), Weapon.HEAVY_CROSSBOW: (100, 400),
    }
    assert {key: (item.normalRangeFeet, item.longRangeFeet) for key, item in EQUIPMENT_DEFINITIONS.items()
            if item.normalRangeFeet or item.longRangeFeet} == expected


@pytest.mark.parametrize("weapon,normal,maximum", [(Weapon.DAGGER, 20, 60), (Weapon.SHORTBOW, 80, 320)])
@pytest.mark.parametrize("band", ["normal", "long", "maximum"])
def test_range(monkeypatch, weapon, normal, maximum, band):
    equip(weapon)
    start()
    options = {} if weapon == Weapon.DAGGER else dict(attackId="shortbow", weaponOption=None)
    for distance in (None, -1, maximum + 1):
        assert attack(distance, **options).status_code == 409
    assert attack(normal, targets=None, **options).status_code == 409
    assert left(ResourceId.ACTION) == 1 and not room().pending_rolls
    monkeypatch.setattr("random.randint", lambda *_: 1)
    feet = dict(normal=normal, long=normal + 1, maximum=maximum)[band]
    active = room()
    checkpoint(monkeypatch, active, lambda: attack(feet, **options))
    result = active.roll_history[-1].resolution
    assert result.targetSheetId == TARGET and not left(ResourceId.ACTION)
    assert result.roll.die == ("d20" if band == "normal" else "2d20kl1")
    assert (result.roll.disadvantageSources or []) == ([] if band == "normal" else [Penalty.LONG_RANGE])
    assert not active.pending_rolls and not active.selection


def test_review(monkeypatch):
    equip(Weapon.DAGGER)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = attack(20).json()["proposal"]
    assert proposal["ranges"] == [20, 60] and not proposal["underwater"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    for invalid in [dict(targets=["player-3"]), dict(distanceFeet=61), dict(distanceFeet=30, withinFiveFeet=True),
                    dict(distanceFeet=21, nearbyEnemy=TARGET)]:
        assert client.post(url, json=invalid).status_code == 409
    active = room()
    ruling = dict(distanceFeet=21, targets=["player-3"], nearbyEnemy=TARGET)
    checkpoint(monkeypatch, active, lambda: client.post(url, json=ruling))
    result = active.roll_history[-1].resolution
    assert result.targetSheetId == "player-3" and result.roll.die == "2d20kl1"
    assert result.roll.disadvantageSources == [Penalty.LONG_RANGE]
    assert any(part.source == "Nearby enemy" for part in result.roll.modifierBreakdown)


def test_readied(monkeypatch):
    equip(Weapon.DAGGER)
    plan = prepare()
    def respond(feet):
        return strike(plan, attackId="dagger", weaponOption="throwStrength", withinFiveFeet=False, distanceFeet=feet)
    assert respond(61).status_code == 409 and sheet(1).readied and left(ResourceId.REACTION)
    active = room()
    checkpoint(monkeypatch, active, lambda: respond(60))
    assert active.roll_history[-1].resolution.roll.die == "2d20kl1"
    assert not left(ResourceId.REACTION)


def test_advantage():
    equip(Weapon.DAGGER)
    assert wind().is_success
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=attackRoll&mode=advantage").is_success
    roll = attack(21).json()["roll"]
    assert set(roll["disadvantageSources"]) == {"longRange", "strongWind"} and roll["die"] == "d20"


def test_inspiration(monkeypatch):
    equip(Weapon.DAGGER)
    room().resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 2)
    assert attack(21).is_success
    active = room()
    pending = active.pending_inspiration
    assert len(pending.roll.dice) == 2 and active.selection.distanceFeet == 21
    url = BASE + "/inspiration/" + pending.id + "?playerKey=" + ACTOR + "&dieIndex=0"
    checkpoint(monkeypatch, active, lambda: client.post(url))
    assert active.roll_history[-1].resolution.roll.disadvantageSources == [Penalty.LONG_RANGE]
