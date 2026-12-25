"""SRD 5.2.1 pp. 65–66 and 105. Exercise both directions on the live sheet."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, enum_key
from dnd_board.rules.metamagic import metamagic_grants
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId, spell_slot_resource_id
from test_quickened_spell import ACTOR, BASE, advance, cast, left, live, setup

POINTS = ResourceId.SORCERY_POINTS
FIRST = spell_slot_resource_id(1)
PATH = f"{BASE}/sheet/{ACTOR}"


def exchange(client, source, target, *, actor=ACTOR, turn=None):
    key = f"fontOfMagic-{enum_key(source)}-{enum_key(target)}"
    params = {"playerKey": actor}
    if live().encounter:
        params["turnId"] = turn or live().encounter.turnId
    return client.post(f"{PATH}/exchange/{key}", params=params)


def adjust(client, resource, amount):
    response = client.post(f"{PATH}/resources/{enum_key(resource)}?playerKey=dm&currentUses={amount}")
    assert response.is_success, response.text


def slot_tracker():
    room = live()
    sheet = server.token_to_sheet(room.tokens[ACTOR], room.id)
    return next(r for r in sheet.resources if r.resource == FIRST)


@pytest.mark.parametrize("paid_first", [True, False])
def test_conversion_and_paid_spell_in_either_order(paid_first):
    client = setup(selected=False)
    adjust(client, POINTS, 0)
    if paid_first:
        assert cast(client, "fireball").is_success
    server.rooms.clear()
    result = exchange(client, FIRST, POINTS)
    assert result.is_success, result.text
    assert exchange(client, spell_slot_resource_id(2), POINTS).is_success
    server.rooms.clear()
    assert left(POINTS) == 3 and left(FIRST) == 3
    assert left(ResourceId.ACTION) == int(not paid_first)
    assert left(ResourceId.BONUS_ACTION) == 1
    if not paid_first:
        state = participant_state(live().encounter, ACTOR)
        assert not state.interactionUsages and state.levelledCastTurn is None
        assert cast(client, "fireball").is_success
    assert left(spell_slot_resource_id(3)) == 1
    assert client.post(BASE + "/encounter/participants/player-1/resources/action?playerKey=dm&current=1").is_success
    denial = cast(client, "burningHands", spellSlotLevel=1)
    assert denial.status_code == 409 and "spell slot" in denial.text
    assert left(FIRST) == 3
    assert len(participant_state(live().encounter, ACTOR).interactionUsages) == 1


@pytest.mark.parametrize("rank,minimum,cost", [(1, 2, 2), (2, 3, 3), (3, 5, 5), (4, 7, 6), (5, 9, 7)])
def test_creation_minimum(rank, minimum, cost):
    # Inspect the grant independently of missing slots and insufficient points.
    for level in (minimum - 1, minimum):
        grants, _ = metamagic_grants([CharacterClassLevel(ClassType.SORCERER, level),
                                       CharacterClassLevel(ClassType.WIZARD, 9)], None)
        costs = [rule.cost.amount for grant in grants for rule in grant.mechanics.exchanges
                 if rule.cost.resource == POINTS and rule.gain == spell_slot_resource_id(rank)]
        assert costs == ([cost] if level == minimum else [])
    assert exchange(setup(minimum - 1), POINTS, spell_slot_resource_id(rank)).status_code == 409


@pytest.mark.parametrize("rank,minimum,cost", [(1, 2, 2), (2, 3, 3), (3, 5, 5), (4, 7, 6), (5, 9, 7)])
def test_creation_table_and_bonus_cost(rank, minimum, cost):
    pool = spell_slot_resource_id(rank)
    client = setup(minimum, selected=False)
    before = left(pool)
    response = exchange(client, POINTS, pool)
    assert response.is_success, response.text
    server.rooms.clear()
    assert left(POINTS) == minimum - cost
    assert left(pool) == before + 1
    assert left(ResourceId.BONUS_ACTION) == 0
    assert left(ResourceId.ACTION) == 1
    assert not participant_state(live().encounter, ACTOR).interactionUsages
    assert exchange(client, POINTS, FIRST).status_code == 409
    assert left(POINTS) == minimum - cost


def test_caps_ownership_stale_turn_and_unavailable_slots():
    client = setup(11)
    assert exchange(client, POINTS, spell_slot_resource_id(6)).status_code == 409
    assert exchange(client, FIRST, POINTS).status_code == 409
    assert exchange(client, POINTS, FIRST, actor="player-2").status_code in (403, 404)
    assert exchange(client, POINTS, FIRST, turn="stale").status_code == 409
    assert left(ResourceId.BONUS_ACTION) == 1 and left(POINTS) == 11
    adjust(client, POINTS, 10)
    adjust(client, FIRST, 0)
    assert exchange(client, FIRST, POINTS).status_code == 409
    assert exchange(client, spell_slot_resource_id(3), POINTS).is_success
    assert left(POINTS) == 11 and left(spell_slot_resource_id(3)) == 2
    advance(client)
    assert exchange(client, POINTS, FIRST).status_code == 409
    assert left(POINTS) == 11 and left(FIRST) == 0
    adjust(client, POINTS, 7)
    assert exchange(client, spell_slot_resource_id(2), POINTS).is_success
    assert left(POINTS) == 9 and left(ResourceId.REACTION) == 1
    assert not participant_state(live().encounter, ACTOR).interactionUsages


@pytest.mark.parametrize("spend", [True, False])
def test_created_slot_recovery_and_paid_cast(spend):
    client = setup()
    if spend:
        adjust(client, FIRST, 0)
    assert exchange(client, POINTS, FIRST).is_success
    server.rooms.clear()
    assert slot_tracker().maxUses == 5
    if spend:
        assert cast(client, "burningHands", spellSlotLevel=1).is_success
        assert left(FIRST) == 0
    assert client.post(PATH + "/rolls/clear?playerKey=player-1").is_success
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=short").is_success
    server.rooms.clear()
    assert left(FIRST) == (0 if spend else 5)
    assert left(POINTS) == 3
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=long").is_success
    server.rooms.clear()
    assert left(FIRST) == slot_tracker().maxUses == 4
    assert left(POINTS) == 5
    assert ACTOR not in live().long_rest_capacity


def test_conversion_does_not_trigger_counterspell_or_block_quickening():
    client = setup(ward=True)
    adjust(client, POINTS, 1)
    assert exchange(client, FIRST, POINTS).is_success
    assert not live().pending_resolution_prompts
    assert cast(client, "quickened-fireBolt").json()["awaitingReaction"]
    assert exchange(client, FIRST, POINTS).status_code == 409
    assert left(FIRST) == 3 and left(POINTS) == 2


def test_failed_exchange_checkpoint_restores_points_slot_and_action(monkeypatch):
    client = setup()

    def fail(*args):
        raise OSError("disk full")
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert exchange(client, POINTS, FIRST).status_code == 503
    assert left(POINTS) == 5 and left(FIRST) == slot_tracker().maxUses == 4
    assert left(ResourceId.BONUS_ACTION) == 1
    assert not any(e.kind == "exchange" for e in live().events)
    assert exchange(client, POINTS, FIRST).is_success
    server.rooms.clear()
    assert left(FIRST) == slot_tracker().maxUses == 5
    assert sum(e.kind == "exchange" for e in live().events) == 1


def test_authored_exchange_uses_its_own_cost_gain_and_activation():
    from dnd_board.character_sheet import SheetFeature, TimeEconomy
    from dnd_board.rules.shared.effects import FeatureMechanics, ResourceExchange
    from dnd_board.rules.shared.resources import ResourceCost

    client = setup()
    rule = ResourceExchange(ResourceCost(ResourceId.HIT_DIE_D6, 2), ResourceId.MAGIC_INITIATE_FREE_CAST,
                            1, TimeEconomy.ACTION)
    live().party.members[0].sheet.features = [SheetFeature(
        "custom", "Custom exchange", "Fixture", TimeEconomy.ACTION, "Test a non-slot pool",
        mechanics=FeatureMechanics(exchanges=(rule,)),
    )]
    adjust(client, ResourceId.MAGIC_INITIATE_FREE_CAST, 0)
    server.rooms.clear()
    options = client.get(PATH + "?playerKey=player-1").json()["sheet"]["exchanges"]
    option, = [o for o in options if o["key"].startswith("custom-")]
    assert option["activation"] == "action" and not option["temporary"]
    before = left(ResourceId.HIT_DIE_D6)
    url = PATH + "/exchange/" + option["key"]
    params = {"playerKey": ACTOR, "turnId": live().encounter.turnId}
    assert client.post(url, params=params).is_success
    server.rooms.clear()
    assert left(ResourceId.HIT_DIE_D6) == before - 2
    assert left(ResourceId.MAGIC_INITIATE_FREE_CAST) == 1
    assert left(ResourceId.ACTION) == 0 and left(ResourceId.BONUS_ACTION) == 1
    assert client.post(url, params=params).status_code == 409
