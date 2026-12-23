"""SRD 5.2.1 pp. 16–17, 26, 72–74, 105, 125."""
import pytest
from dnd_board import server
from dnd_board.character_sheet import (
    CharacterClassLevel, ClassType, ConditionType, CreatureSize, DamageType, EquipmentItem,
    EquipmentSlot, EquipmentType, Invocation, SpellId, SpellSource,
)
from dnd_board.rules.shared.resources import ResourceId
from test_hit_spells import ACTOR, BASE, answer, attack, left, live, setup, sheet, slot_allowed
from test_spell_sources import grant

PACT = ResourceId.PACT_MAGIC_SLOTS
BLADE = Invocation.PACT_OF_THE_BLADE
SMITE = Invocation.ELDRITCH_SMITE


def pact(monkeypatch, level=5, choices=(BLADE, SMITE), weapon="blade", paladin=False,
         size=CreatureSize.HUGE, immune=False, force=False, **kwargs):
    client = setup(monkeypatch, **kwargs)
    actor, target = (m.sheet for m in live().party.members)
    actor.classes = [CharacterClassLevel(ClassType.WARLOCK, level)] + (actor.classes if paladin else [])
    actor.invocations = list(choices)
    actor.pactWeaponId = weapon
    actor.equipment = [EquipmentItem("blade", "Blade", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)]
    target.creatureSize = size
    if immune:
        target.conditionImmunities = [ConditionType.PRONE]
    if force:
        target.damageImmunities = [DamageType.FORCE]
    server.save_room_to_disk(live())
    server.rooms.clear()
    return client


@pytest.mark.parametrize("case", [dict(level=4), dict(choices=(BLADE,)), dict(choices=(SMITE,)),
                                  dict(choices=(SMITE, BLADE, BLADE)), dict(weapon="other"), dict(face=1)])
def test_prerequisites(monkeypatch, case):
    client = pact(monkeypatch, **case)
    assert "prompt" not in attack(client)
    assert left(PACT) == 2


@pytest.mark.parametrize("level,face,damage", [(5, 14, 5), (7, 14, 6), (9, 20, 14)])
def test_damage(monkeypatch, level, face, damage):
    client = pact(monkeypatch, level, face=face)
    prompt = attack(client)["prompt"]
    assert prompt["label"] == "Eldritch Smite"
    result = answer(client, prompt, "condition")
    assert result.is_success, result.text
    assert result.json()["resolution"]["targetHp"]["current"] == 100-damage
    assert left(PACT) == 1 and slot_allowed()
    server.rooms.clear()
    assert ConditionType.PRONE in server.token_to_sheet(live().tokens["player-2"], live().id).conditions
    assert left(PACT) == 1


@pytest.mark.parametrize("size,immune,force", [(CreatureSize.GARGANTUAN, False, False),
                                               (CreatureSize.HUGE, True, False), (CreatureSize.HUGE, False, True)])
def test_optional_condition(monkeypatch, size, immune, force):
    client = pact(monkeypatch, size=size, immune=immune, force=force)
    prompt = attack(client)["prompt"]
    response = answer(client, prompt, "condition")
    if not force:
        assert response.status_code == 409 and left(PACT) == 2
        response = answer(client, prompt, "damage")
    assert response.json()["resolution"]["targetHp"]["current"] == (99 if force else 95)
    server.rooms.clear()
    assert (ConditionType.PRONE in server.token_to_sheet(live().tokens["player-2"], live().id).conditions) == force


@pytest.mark.parametrize("payment", ["free", "1", "pact-3", "skip"])
def test_same_hit(monkeypatch, payment):
    client = pact(monkeypatch, paladin=True)
    result = answer(client, attack(client)["prompt"], "damage")
    prompt = result.json()["prompt"]
    assert prompt["label"] == "Divine Smite"
    result = answer(client, prompt, "divineSmite-" + payment if payment != "skip" else payment)
    assert result.is_success, result.text
    assert result.json()["resolution"]["targetHp"]["current"] == 95 - {"free": 2, "1": 2, "pact-3": 4, "skip": 0}[payment]
    server.rooms.clear()
    assert left(PACT) == (0 if payment == "pact-3" else 1)
    assert slot_allowed() == (payment in {"free", "skip"})


@pytest.mark.parametrize("first", [True, False])
def test_paid_spell_in_either_order(monkeypatch, first):
    client = pact(monkeypatch, paladin=True)
    live().party.members[0].sheet.spells = [grant(SpellId.HEALING_WORD, SpellSource.CLERIC)]
    def cast():
        result = client.post(BASE + "/sheet/player-1/spells/healingWord/rolls/healing",
                             params=dict(playerKey=ACTOR, turnId=live().encounter.turnId, spellSlotLevel=1))
        assert result.is_success, result.text
        server.rooms.clear()
    if first:
        cast()
    response = answer(client, attack(client)["prompt"], "damage")
    if not first:
        assert answer(client, response.json()["prompt"], "skip").is_success
        assert slot_allowed()
        cast()
    server.rooms.clear()
    assert not slot_allowed() and left(PACT) == 1 and left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 3


def test_another_turn_and_decline(monkeypatch):
    from dnd_board.character_sheet import TimeEconomy, AttackKind
    client = pact(monkeypatch)
    def restore():
        assert client.post(BASE + "/encounter/participants/player-1/resources/action?playerKey=dm&current=1").is_success
    assert answer(client, attack(client)["prompt"], "skip").is_success
    assert left(PACT) == 2
    restore()
    assert answer(client, attack(client)["prompt"], "damage").is_success
    server.rooms.clear()
    restore()
    assert "prompt" not in attack(client)
    assert client.post(BASE + "/encounter/advance", params={"playerKey": "dm", "turnId": live().encounter.turnId}).is_success
    weapon = live().party.members[0].sheet.attacks[0]
    weapon.activation = TimeEconomy.REACTION
    weapon.attackKind = AttackKind.OPPORTUNITY
    response = answer(client, attack(client)["prompt"], "damage")
    assert response.is_success, response.text
    server.rooms.clear()
    assert left(PACT) == 0 and slot_allowed()


@pytest.mark.parametrize("resume", ["direct", "divine", "interrupt", "resist", "standalone"])
def test_failed_hit_checkpoint(monkeypatch, resume):
    from copy import deepcopy
    client = pact(monkeypatch, paladin=resume != "direct", counter=resume in {"interrupt", "resist"},
                  choices=(BLADE,) if resume == "standalone" else (BLADE, SMITE))
    sent = []
    async def notify(*args):
        sent.append(args)
    for name in ("broadcast", "broadcast_room_state", "broadcast_sheet_state"):
        monkeypatch.setattr(server, name, notify)
    prompt = attack(client)["prompt"]
    player, choice = ACTOR, "condition"
    if resume == "standalone":
        choice = "divineSmite-pact-3"
    elif resume != "direct":
        prompt = answer(client, prompt, choice).json()["prompt"]
        choice = "divineSmite-1"
    if resume in {"interrupt", "resist"}:
        if resume == "resist":
            monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 1)
        assert answer(client, prompt, choice).is_success
        prompt, = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"]
        player, choice = "player-2", "3-15"
    room = live()
    def snapshot(r):
        return deepcopy((r.encounter, r.events, r.resource_uses, r.hit_points, r.condition_overrides,
                         r.active_concentrations, r.ongoing_effects, r.party))
    def fail(*args):
        raise OSError("disk full")
    before = snapshot(room)
    data = server.save_path(room.id).read_bytes()
    sent.clear()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert answer(client, prompt, choice, player).status_code == 503
    assert not sent and snapshot(room) == before and server.save_path(room.id).read_bytes() == data
    assert prompt["id"] in room.pending_resolution_prompts and room.pending_effect_executions
    result = answer(client, prompt, choice, player)
    assert result.is_success, result.text
    assert result.json()["resolution"]["targetHp"]["current"] == (93 if resume in {"divine", "resist"} else 95)
    assert left(PACT) == 1 and server.checkpoint_ready(room) and sent
    after = snapshot(room)
    server.rooms.clear()
    assert snapshot(live()) == after


@pytest.mark.parametrize("counter", [True, False])
def test_spell_first_with_last_pact_slot(monkeypatch, counter):
    client = pact(monkeypatch, paladin=True, counter=counter)
    live().resource_uses.setdefault(ACTOR, {})["pactMagicSlots"] = 1
    prompt = answer(client, attack(client)["prompt"], "spell-first").json()["prompt"]
    response = answer(client, prompt, "divineSmite-pact-3")
    if counter:
        interrupt, = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"]
        response = answer(client, interrupt, "3-15", "player-2")
        assert response.is_success and "prompt" not in response.json()
        prompt, = client.get(BASE + "/sheet?playerKey=" + ACTOR).json()["pendingResolutionPrompts"]
        assert prompt["id"] not in response.text and prompt["ownerPlayerKey"] == ACTOR
        assert all(o["id"] != "spell-first" for o in prompt["choiceOptions"])
        assert left(PACT) == 1
        response = answer(client, prompt, "damage")
    assert response.json()["resolution"]["targetHp"]["current"] == 95
    server.rooms.clear()
    assert left(PACT) == 0 and slot_allowed() == counter


def test_authored_weapon_benefit(monkeypatch):
    from dnd_board.character_sheet import DiceType, SheetFeature, TimeEconomy
    from dnd_board.rules.shared.effects import DamageEffect, DiceAmount, FeatureMechanics, WeaponHitBenefit
    from dnd_board.rules.shared.resources import ResourceCost
    from dnd_board.rules.encounter import UsageScope
    client = pact(monkeypatch, choices=())
    actor = live().party.members[0].sheet
    actor.features = [SheetFeature(
        "frost", "Frost", "Fixture", TimeEconomy.SPECIAL, "Blind on a hit.",
        mechanics=FeatureMechanics(weaponHitBenefit=WeaponHitBenefit(
            "blade", ResourceCost(ResourceId.HIT_DIE_D8), ResourceId.HIT_DIE_D8,
            UsageScope.ONCE_PER_ROUND, DamageEffect(DiceAmount(2, DiceType.D6), DamageType.COLD),
            ConditionType.BLINDED, CreatureSize.HUGE,
        )),
    )]
    prompt = attack(client)["prompt"]
    assert prompt["label"] == "Frost"
    response = answer(client, prompt, "condition")
    assert response.json()["resolution"]["targetHp"]["current"] == 97
    server.rooms.clear()
    assert left(ResourceId.HIT_DIE_D8) == 4 and left(PACT) == 2
    assert ConditionType.BLINDED in server.token_to_sheet(live().tokens["player-2"], live().id).conditions


def test_empty_pool_and_unarmed(monkeypatch):
    client = pact(monkeypatch, paladin=True)
    assert attack(client, "unarmedStrike")["prompt"]["label"] == "Divine Smite"
    server.rooms.clear()
    live().resource_uses.setdefault(ACTOR, {})["pactMagicSlots"] = 0
    assert client.post(BASE + "/encounter/participants/player-1/resources/action?playerKey=dm&current=1").is_success
    prompt = attack(client)["prompt"]
    assert prompt["label"] == "Divine Smite"
    assert not any("pact" in o["id"] for o in prompt["choiceOptions"])
    assert answer(client, prompt, "damage").status_code == 409
    assert left(ResourceId.SECOND_LEVEL_SPELL_SLOTS) == 2


@pytest.mark.parametrize("reroll", [False, True])
def test_damage_inspiration_retry(monkeypatch, reroll):
    client = pact(monkeypatch)
    room = live()
    room.resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    assert client.post(BASE + "/sheet/player-1/rolls/attack",
        params=dict(attackId="blade", playerKey=ACTOR, turnId=room.encounter.turnId)).is_success
    def url():
        return f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey={ACTOR}"
    roll = client.post(url()).json()["roll"]
    prompt = client.post(f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2").json()["prompt"]
    assert answer(client, prompt, "damage").is_success
    keep = url()
    spend = keep + "&dieIndex=0"
    attempt = spend if reroll else keep
    data = server.save_path(room.id).read_bytes()
    events = list(room.events)
    def fail(*args):
        raise OSError("disk full")
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        for _ in range(2):
            assert client.post(attempt).status_code == 503
            assert url() == keep and left(ResourceId.HEROIC_INSPIRATION) == 1
            assert room.events == events and server.save_path(room.id).read_bytes() == data
    assert client.post(keep if reroll else spend).status_code == 409
    # Board operations can allocate a token between the failed save and retry.
    room.next_token_number += 1
    expected_counter = room.next_token_number
    result = client.post(attempt)
    assert result.is_success, result.text
    assert result.json()["resolution"]["targetHp"]["current"] == 95
    assert not room.pending_inspiration and not room.retry_decision
    server.rooms.clear()
    assert live().next_token_number == expected_counter
    assert left(PACT) == 1 and left(ResourceId.HEROIC_INSPIRATION) == 1-reroll


@pytest.mark.parametrize("first", [True, False])
def test_quickening_and_recall_are_independent(monkeypatch, first):
    from dnd_board.character_sheet import MetamagicOption
    from dnd_board.rules.feats import general_feat_feature
    from dnd_board.rules.spells import sorcerer_spell_entry
    from dnd_board.rules.encounter import participant_state
    client = pact(monkeypatch, ranged=True)
    config = live().party.members[0].sheet
    config.classes.append(CharacterClassLevel(ClassType.SORCERER, 14))
    config.metamagic = [MetamagicOption.QUICKENED_SPELL]
    config.spells = [sorcerer_spell_entry(SpellId.FIRE_BOLT)]
    config.feats = [general_feat_feature("boonOfSpellRecall")]

    def quicken():
        response = client.post(BASE + "/sheet/player-1/spells/quickened-fireBolt/rolls/damage",
                               params=dict(playerKey=ACTOR, turnId=live().encounter.turnId))
        assert response.is_success, response.text
        server.rooms.clear()

    if first:
        quicken()
    assert answer(client, attack(client)["prompt"], "damage").is_success
    assert not any("Spell Recall" in e.roll.label for e in live().roll_history)
    assert participant_state(live().encounter, ACTOR).levelledCastTurn is None
    if not first:
        quicken()
    assert left(PACT) == 1 and left(ResourceId.SORCERY_POINTS) == 12 and slot_allowed()
