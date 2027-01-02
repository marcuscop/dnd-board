"""Ordinary ammunition. SRD 5.2.1 pp. 89, 91, 94, 96."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentSlot as Slot, enum_key
from dnd_board.rules.equipment import EquipmentId as Id, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_loading import shot, other, blocked
from test_ready_attack import ACTOR, left, prepare, strike
from test_unarmed_actions import BASE, client, party, room, sheet


def stock(weapon=Id.SHORTBOW, arrows=0, bolts=0):
    grip = Slot.MAIN_HAND if weapon == Id.HAND_CROSSBOW else Slot.TWO_HANDS
    items = [replace(equipment_item(weapon), slot=grip, inventoryManaged=True)]
    items.extend(equipment_item(k, quantity=n) for k, n in [(Id.ARROWS, arrows), (Id.BOLTS, bolts)] if n)
    room().party.members[0].sheet.equipment = items
    server.save_room_to_disk(room())


def count(key=Id.ARROWS):
    return sum(i.quantity for i in sheet(1).equipment if i.definitionId == key)


def command(action, who="dm", **kw):
    return client.post(FIRST + "/inventory?playerKey=" + who, json=dict(action=action, **kw))


def end():
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success


@pytest.mark.parametrize("weapon", [Id.SHORTBOW, Id.LIGHT_CROSSBOW, Id.HAND_CROSSBOW, Id.HEAVY_CROSSBOW])
def test_supply(monkeypatch, weapon):
    bow = weapon == Id.SHORTBOW
    stock(weapon, int(not bow), int(bow))
    start()
    fire = lambda: shot(enum_key(weapon))
    assert fire().status_code == 409 and left(ResourceId.ACTION) == 1
    key = Id.ARROWS if bow else Id.BOLTS
    assert command("grant", item=enum_key(key)).is_success
    assert count(key) == 20
    assert next(i.weight for i in sheet(1).equipment if i.definitionId == key) == (1 if bow else 1.5)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), fire)
    assert count(key) == 19 and sheet(1).ammunitionSpent == {enum_key(key): 1}
    if not bow:
        blocked(fire())
        assert count(key) == 19 and other().is_success
    else:
        assert fire().is_success and count() == 18


def test_last_piece_and_approval(monkeypatch):
    stock(arrows=1)
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = shot("shortbow").json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json=dict(distanceFeet=321)).status_code == 409
    assert count() == 1 and not sheet(1).ammunitionSpent
    monkeypatch.setattr("random.randint", lambda a, b: b)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert count() == 0 and client.post(url, json={}).status_code == 404
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=automatic").is_success
    assert shot("shortbow").status_code == 409
    assert other().is_success


def test_free_hand():
    stock(Id.HAND_CROSSBOW, bolts=1)
    room().party.members[0].sheet.equipment.append(replace(equipment_item(Id.CLUB), slot=Slot.OFF_HAND))
    server.save_room_to_disk(room())
    start()
    result = shot("handcrossbow")
    assert result.status_code == 409 and "hand" in result.text and count(Id.BOLTS) == 1
    assert client.post(FIRST + "/equipment/club/slot?playerKey=player-1&slot=carried").is_success
    assert shot("handcrossbow").is_success and count(Id.BOLTS) == 0


def test_reaction(monkeypatch):
    stock()
    plan = prepare()
    def fire():
        return strike(plan, attackId="shortbow", distanceFeet=20, withinFiveFeet=False)
    assert fire().status_code == 409 and left(ResourceId.REACTION) == 1
    assert command("grant", item="arrows").is_success
    checkpoint(monkeypatch, room(), fire)
    assert count() == 19 and left(ResourceId.REACTION) == 0


def test_recovery(monkeypatch):
    stock(arrows=2)
    start()
    fight = room().encounter.encounterId
    assert shot("shortbow").is_success and shot("shortbow").is_success
    args = dict(revision=fight, minute=True, recovered=dict(arrows=1))
    assert command("recover", **args).status_code == 409
    end()
    server.rooms.clear()
    assert not count() and sheet(1).ammunitionSpent == {"arrows": 2}
    assert command("recover", ACTOR, **args).status_code == 403
    for bad in [dict(minute=False), dict(revision="old"), dict(recovered=dict(arrows=2)),
                dict(recovered=dict(bolts=1)), dict(recovered=dict(arrows=-1))]:
        assert command("recover", **(args | bad)).status_code == 409
    checkpoint(monkeypatch, room(), lambda: command("recover", **args))
    assert command("recover", **args).status_code == 409
    assert count() == 1 and not sheet(1).ammunitionSpent


def test_mixed_recovery():
    from test_improvised import proposal, approve
    from test_extra_attack import build
    stock(arrows=2, bolts=1)
    build(FIGHTER=11)
    start()
    assert shot("shortbow").is_success and shot("shortbow").is_success
    assert approve(proposal("shoot", "Launcher"), "lightCrossbow-dexterity-two", 10).is_success
    fight = room().encounter.encounterId
    end()
    assert not count() and not count(Id.BOLTS)
    assert command("recover", minute=True, revision=fight, recovered=dict(arrows=1, bolts=1)).status_code == 409
    assert command("recover", minute=True, revision=fight, recovered=dict(arrows=0, bolts=1)).is_success
    assert not count() and count(Id.BOLTS) == 1


@pytest.mark.parametrize("arrows", [0, 1])
def test_spell_tracker(monkeypatch, arrows):
    from dnd_board.character_sheet import (
        AbilityType, AttackAction, CharacterClassLevel, ClassType, DiceType, ResourceTracker, SpellId,
        SpellSource, TimeEconomy,
    )
    from dnd_board.rules.shared.resources import ResourceCost, ResourcePaymentScope
    from test_spell_sources import PATH, grant, live, setup_caster, start_turns

    tracker = ResourceTracker("arrows", "Arrows", arrows, 1, TimeEconomy.SPECIAL, "", ResourceId.ARROWS)
    caster = setup_caster([grant(SpellId.TRUE_STRIKE, SpellSource.WIZARD)], resources=[tracker])
    game, _ = live()
    config = game.party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.FIGHTER, 1), CharacterClassLevel(ClassType.WIZARD, 3)]
    config.equipment = [replace(equipment_item(Id.SHORTBOW), slot=Slot.TWO_HANDS), equipment_item(Id.ARROWS)]
    cost = ResourceCost(ResourceId.ARROWS, paymentScope=ResourcePaymentScope.PART)
    config.attacks = [AttackAction("shortbow", "Shortbow", AbilityType.DEXTERITY, 1, DiceType.D6, resourceCosts=(cost,))]
    start_turns(caster)
    game, _ = live()
    args = dict(playerKey=ACTOR, equipmentInstanceId="shortbow", choiceIndex=0, turnId=game.encounter.turnId,
                targets='["player-2"]', distanceFeet=10)
    def fire():
        return caster.post(PATH + "/spells/trueStrike/rolls/weapon-attack", params=args)
    if arrows:
        checkpoint(monkeypatch, game, fire)
        assert game.resource_uses[ACTOR]["arrows"] == 0
    else:
        before = game.encounter
        assert fire().status_code == 409 and not game.pending_rolls and game.encounter == before
    assert game.party.members[0].sheet.equipment[-1].quantity == 1


def test_damage_only_tracker():
    from dnd_board.character_sheet import AbilityType, AttackAction, DiceType, ResourceTracker, TimeEconomy
    from dnd_board.rules.shared.resources import ResourceCost, ResourcePaymentScope

    stock()
    config = room().party.members[0].sheet
    config.resources = [ResourceTracker("arrows", "Arrows", 1, 1, TimeEconomy.SPECIAL, "", ResourceId.ARROWS)]
    cost = ResourceCost(ResourceId.ARROWS, paymentScope=ResourcePaymentScope.PART)
    config.attacks = [AttackAction("shortbow", "Shortbow", AbilityType.DEXTERITY, 1, DiceType.D6, resourceCosts=(cost,))]
    server.save_room_to_disk(room())
    assert client.post(FIRST + "/rolls/damage?playerKey=player-1&attackId=shortbow").is_success
    assert shot("shortbow").is_success
    assert room().resource_uses[ACTOR]["arrows"] == 0
    assert shot("shortbow").status_code == 409
