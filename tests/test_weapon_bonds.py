"""SRD 5.2.1 pp. 70–74, 89–91. Live bond, attack and failure boundaries."""
from copy import deepcopy

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityType, ConditionType, EquipmentSlot, attack_is_proficient,
)
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId
from test_eldritch_smite import ACTOR, BASE, BLADE, PACT, SMITE, answer, left, live, pact, sheet

PATH = f"{BASE}/sheet/{ACTOR}"
OTHER = "player-2"


def config():
    return live().party.members[0].sheet


def setup(monkeypatch, *, encounter=False, choices=(BLADE, SMITE), level=5):
    client = pact(monkeypatch, weapon=None, level=level, choices=choices)
    bow = equipment_item(EquipmentId.SHORTBOW)
    bow.magicWeapon = True
    config().equipment = [bow, equipment_item(EquipmentId.CLUB)]
    server.save_room_to_disk(live())
    if not encounter:
        assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    return client


def change(client, key="dagger", action="conjure", user=ACTOR, **kw):
    params = dict(playerKey=user, key=key)
    if live().encounter:
        params["turnId"] = live().encounter.turnId
    return client.post(f"{PATH}/weapon-bond/{action}", params={**params, **kw})


def touch(client, key="shortbow", holder=ACTOR):
    return change(client, key, "touch", holder=holder, confirmed=True)


def expire(client, user="dm"):
    return change(client, config().pactWeaponId, "separated", user, confirmed=True)


def control(client):
    return client.get(PATH + "?playerKey=player-1").json()["sheet"].get("weaponBond")


def test_forms(monkeypatch):
    client = setup(monkeypatch, choices=(BLADE,), level=1)
    forms = control(client)["forms"]
    expected = ("Club,Dagger,Greatclub,Handaxe,Javelin,Light Hammer,Mace,Quarterstaff,Sickle,Spear,"
                "Battleaxe,Flail,Glaive,Greataxe,Greatsword,Halberd,Lance,Longsword,Maul,Morningstar,"
                "Pike,Rapier,Scimitar,Shortsword,Trident,Warhammer,War Pick,Whip")
    assert len(forms) == 28 and {f["name"] for f in forms} == set(expected.split(","))
    assert change(client, "shortbow").status_code == 409
    assert change(client, "rations").status_code == 409
    for form in forms:
        result = change(client, form["key"])
        assert result.is_success, result.text
        server.rooms.clear()
        current, = [i for i in sheet().equipment if i.conjuredBy]
        assert current.name == form["name"] and current.equipped and current.id == config().pactWeaponId
        attack, = [a for a in sheet().attacks if a.id == current.id]
        assert attack_is_proficient(sheet(), attack)


def test_budget(monkeypatch):
    client = setup(monkeypatch, encounter=True)
    assert change(client, user=OTHER).status_code == 403
    assert change(client, turnId="old").status_code == 409
    assert change(client).is_success
    server.rooms.clear()
    assert left(PACT) == 2
    state = participant_state(live().encounter, ACTOR)
    assert not state.interactionUsages and not state.levelledCastTurn
    assert next(r.current for r in state.resources if r.resource == ResourceId.BONUS_ACTION) == 0
    assert touch(client).status_code == 409
    assert change(client).status_code == 409
    assert expire(client, ACTOR).status_code == 403
    assert change(client, config().pactWeaponId, "separated", "dm").status_code == 409
    assert expire(client).is_success
    server.rooms.clear()
    assert not config().pactWeaponId and len(sheet().equipment) == 2


@pytest.mark.parametrize("choices", [(), (SMITE,), (BLADE, BLADE)])
def test_missing_or_duplicate(monkeypatch, choices):
    client = setup(monkeypatch, choices=choices)
    assert not control(client)
    assert change(client).status_code == 409


def test_touch_and_attunement(monkeypatch):
    client = setup(monkeypatch)
    assert touch(client, "club").status_code == 409
    assert change(client, "shortbow", "touch", holder=ACTOR).status_code == 409
    config().equipment[0].attunedTo = OTHER
    assert touch(client).status_code == 409
    config().equipment[0].attunedTo = ACTOR
    live().party.members[1].sheet.pactWeaponId = "shortbow"
    assert touch(client).status_code == 409
    live().party.members[1].sheet.pactWeaponId = None
    assert touch(client).is_success
    server.rooms.clear()
    assert config().pactWeaponId == "shortbow"
    assert client.post(PATH + "/equipment/shortbow/slot?playerKey=player-1&slot=twoHands").is_success
    assert attack_is_proficient(sheet(), next(a for a in sheet().attacks if a.id == "shortbow"))
    assert expire(client).is_success
    server.rooms.clear()
    assert not config().pactWeaponId
    bow = next(i for i in sheet().equipment if i.id == "shortbow")
    assert bow.attunedTo == ACTOR and bow.equipped


def test_touch_does_not_transfer(monkeypatch):
    client = setup(monkeypatch)
    live().party.members[1].sheet.equipment = [config().equipment.pop(0)]
    assert touch(client).status_code == 409
    assert touch(client, holder=OTHER).is_success
    server.rooms.clear()
    assert config().pactWeaponId == "shortbow" and len(config().equipment) == 1
    assert live().party.members[1].sheet.equipment[0].id == "shortbow"


def attack(client, key, option):
    extra = dict(targets=f'["{OTHER}"]', distanceFeet=10) if key == "shortbow" or "-throw-" in option else {}
    response = client.post(PATH + "/rolls/attack", params=dict(attackId=key, playerKey=ACTOR, weaponOption=option, **extra))
    assert response.is_success, response.text
    return response.json()["roll"]


@pytest.mark.parametrize("damage", ["necrotic", "psychic", "radiant", "piercing"])
def test_attack_options(monkeypatch, damage):
    client = setup(monkeypatch)
    assert change(client).is_success
    server.rooms.clear()
    key = config().pactWeaponId
    roll = attack(client, key, "bond-throw-charisma-" + damage)
    assert roll["attackRange"] == "ranged" and roll["damageType"] == damage
    assert roll["modifier"] == 6 and roll["damageComponents"][0]["total"] == 4
    response = answer(client, {"id": next(iter(live().pending_resolution_prompts))}, "damage")
    assert response.json()["resolution"]["targetHp"]["current"] == 92
    assert left(PACT) == 1
    roll = attack(client, key, "bond-attack-strength-piercing")
    assert roll["modifier"] == 3 and roll["damageType"] == "piercing"
    assert roll["damageComponents"][0]["total"] == 1


@pytest.mark.parametrize("case", ["conjure", "replace", "touch", "expire", "death"])
def test_failed_checkpoint(monkeypatch, case):
    client = setup(monkeypatch, encounter=case == "conjure")
    if case != "conjure":
        assert change(client).is_success
    old = config().pactWeaponId
    def attempt():
        if case == "touch":
            return touch(client)
        if case == "expire":
            return expire(client)
        if case == "death":
            return client.post(PATH + "/conditions/dead?playerKey=dm&active=true")
        return change(client, "greatsword")
    def state():
        room = live()
        return deepcopy((room.party, room.equipment_slots, room.encounter, room.events, room.resource_uses,
                         room.ongoing_effects, room.condition_overrides, room.pending_resolution_prompts))
    def fail(*args):
        raise OSError("disk full")
    sent = []
    async def notify(*args):
        sent.append(args)
    before = state()
    data = server.save_path(live().id).read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        patch.setattr(server, "broadcast_sheet_state", notify)
        patch.setattr(server, "broadcast_room_state", notify)
        assert attempt().status_code == 503
    assert state() == before and not sent and server.save_path(live().id).read_bytes() == data
    response = attempt()
    assert response.is_success, response.text
    assert len(live().events) == len(before[3]) + 1
    assert all(i.id != old for i in sheet().equipment)
    assert bool(config().pactWeaponId) == (case not in {"expire", "death"})
    after = state()
    server.rooms.clear()
    assert after == state()


def test_hands_and_heavy(monkeypatch):
    client = setup(monkeypatch)
    config().equipment[1].slot = EquipmentSlot.MAIN_HAND
    assert change(client, "greatsword").is_success
    key = config().pactWeaponId
    assert next(i.slot for i in sheet().equipment if i.id == key) == EquipmentSlot.OFF_HAND
    for kind in ("attack", "damage"):
        for option in (None, "bond-attack-charisma-radiant"):
            params = dict(attackId=key, playerKey=ACTOR)
            if option:
                params["weaponOption"] = option
            assert client.post(f"{PATH}/rolls/{kind}", params=params).status_code == 409
    assert client.post(f"{PATH}/equipment/{key}/slot?playerKey={ACTOR}&slot=twoHands").is_success
    roll = attack(client, key, "bond-attack-charisma-necrotic")
    assert roll["disadvantageSources"] == ["heavyWeapon"]
    assert len(roll["dice"]) == 2


def test_free_hand_and_incapacitation(monkeypatch):
    client = setup(monkeypatch)
    config().equipment[0].slot = EquipmentSlot.TWO_HANDS
    assert change(client).status_code == 409
    assert touch(client).is_success
    assert client.post(PATH + "/conditions/incapacitated?playerKey=dm&active=true").is_success
    assert touch(client).status_code == 400
    assert config().pactWeaponId == "shortbow"


def test_versatile_and_expiry(monkeypatch):
    client = setup(monkeypatch, choices=(BLADE,))
    assert change(client, "trident").is_success
    key = config().pactWeaponId
    assert client.post(f"{PATH}/equipment/{key}/slot?playerKey={ACTOR}&slot=twoHands").is_success
    for mode, die in (("attack", "d10"), ("throw", "d8")):
        assert attack(client, key, f"bond-{mode}-charisma-psychic")["damageComponents"][0]["diceType"] == die
    assert change(client, "longsword").is_success
    assert change(client, key, "separated", "dm", confirmed=True).status_code == 409
    assert client.post(f"{PATH}/rolls/attack?playerKey={ACTOR}&attackId={key}").status_code == 404


@pytest.mark.parametrize("cause", ["deathSave", "inspiration", "exhaustion", "damage"])
def test_death_cleanup_retry(monkeypatch, cause):
    from dnd_board.rules.dying import DeathSaves
    client = setup(monkeypatch)
    assert change(client).is_success
    key = config().pactWeaponId
    room = live()
    if cause == "exhaustion":
        url = PATH.replace(ACTOR, ACTOR.upper()) + "/exhaustion?playerKey=dm&level=6"
    elif cause == "damage":
        weapon = live().party.members[1].sheet
        weapon.attacks = deepcopy(config().attacks)
        weapon.attacks[0].damageBonus = 100
        result = client.post(f"{BASE}/sheet/{OTHER}/rolls/attack?playerKey=dm&attackId=blade")
        url = f"{BASE}/rolls/{result.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId={ACTOR}"
        choice = client.post(url).json()["saveChoice"]
        assert choice["knockout"] and config().pactWeaponId == key
        url = f"{BASE}/save-choices/{choice['id']}?playerKey=dm&knockout=false"
    else:
        assert client.post(PATH + "/hp?playerKey=dm", json={"current": 0}).is_success
        assert config().pactWeaponId == key
        room.death_saves[ACTOR] = DeathSaves(failures=2)
        monkeypatch.setattr("random.randint", lambda a, b: 3)
        url = PATH + "/rolls/death-saving-throw?playerKey=player-1"
        if cause == "inspiration":
            room.resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
        server.save_room_to_disk(room)
        if cause == "inspiration":
            assert client.post(url).is_success
            url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey={ACTOR}"
    def snapshot():
        return deepcopy((room.party, room.events, room.hit_points, room.condition_overrides, room.pending_save, room.knockouts,
                         room.pending_rolls, room.death_saves, room.pending_inspiration, room.ongoing_effects,
                         room.resource_uses, room.equipment_slots, room.roll_history, room.exhaustion_levels))
    def fail(*args):
        raise OSError("no space")
    sent = []
    async def notify(*args):
        sent.append(args)
    for name in ("broadcast", "broadcast_room_state", "broadcast_sheet_state"):
        monkeypatch.setattr(server, name, notify)
    before = snapshot()
    data = server.save_path(room.id).read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert client.post(url).status_code == 503
    assert not sent and data == server.save_path(room.id).read_bytes() and snapshot() == before
    response = client.post(url)
    assert response.is_success, response.text
    assert sent and not config().pactWeaponId
    assert ConditionType.DEAD in sheet().conditions and not any(i.id == key for i in sheet().equipment)
    server.rooms.clear()
    assert not config().pactWeaponId and not any(i.id == key for i in sheet().equipment)


@pytest.mark.parametrize("kind", ["attack", "damage", "inspiration"])
def test_attack_retry(monkeypatch, kind):
    client = setup(monkeypatch, encounter=True, choices=(BLADE,))
    assert change(client).is_success
    room = live()
    key = config().pactWeaponId
    action = "attack" if kind == "inspiration" else kind
    url = (f"{PATH}/rolls/{action}?playerKey={ACTOR}&attackId={key}"
           f"&turnId={room.encounter.turnId}&weaponOption=bond-throw-charisma-radiant")
    if action == "attack":
        url += f'&targets=["{OTHER}"]&distanceFeet=10'
    sent = []
    async def notify(*args):
        sent.append(args)
    for name in ("broadcast", "broadcast_room_state", "broadcast_sheet_state"):
        monkeypatch.setattr(server, name, notify)
    if kind == "inspiration":
        room.resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
        server.save_room_to_disk(room)
        assert client.post(url).is_success
        url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey={ACTOR}"
    def state():
        return deepcopy((room.party, room.encounter, room.events, room.pending_inspiration,
                         room.roll_history, room.pending_rolls, room.resource_uses, room.ongoing_effects))
    def fail(*args):
        raise OSError("disk full")
    before = state()
    data = server.save_path(room.id).read_bytes()
    sent.clear()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert client.post(url).status_code == 503
    assert not sent and state() == before and server.save_path(room.id).read_bytes() == data
    response = client.post(url)
    assert response.is_success and sent
    assert response.json()["roll"]["damageType"] == "radiant"
    assert len(room.events) == len(before[2]) + (2 if action == "attack" else 1)
    assert len(room.pending_rolls) == (0 if action == "attack" else 1)
    server.rooms.clear()
    assert live().events == room.events and live().encounter == room.encounter
    assert config().pactWeaponId == key


def test_bonded_club_keeps_spell_choices_and_cleans_up(monkeypatch):
    from dnd_board.character_sheet import SpellId, SpellSource
    from test_spell_sources import grant
    client = setup(monkeypatch)
    config().spells = [grant(SpellId.SHILLELAGH, SpellSource.MAGIC_INITIATE, AbilityType.WISDOM)]
    assert change(client, "club").is_success
    key = config().pactWeaponId
    cast = client.post(f"{PATH}/spells/shillelagh/rolls/effect?playerKey={ACTOR}&equipmentInstanceId={key}")
    assert cast.is_success, cast.text
    result = client.post(f"{BASE}/rolls/{cast.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId={ACTOR}")
    assert result.is_success, result.text
    server.rooms.clear()
    data = client.get(PATH + "?playerKey=player-1").json()["sheet"]
    row = next(a for a in data["attacks"] if a["id"] == key)
    options = {o["id"] for o in row["weaponAttackOptions"]}
    force = "spellcastingAbilityAndAlternateDamageType"
    assert force in options and "bond-attack-charisma-radiant" in options
    assert attack(client, key, force)["damageType"] == "force"
    assert attack(client, key, "bond-attack-charisma-radiant")["damageType"] == "radiant"
    assert sheet().ongoingEffects
    assert client.post(PATH + "/conditions/dead?playerKey=dm&active=true").is_success
    server.rooms.clear()
    assert not sheet().ongoingEffects


def test_magic_weapon_custom_ability(monkeypatch):
    client = setup(monkeypatch)
    assert touch(client).is_success
    assert client.post(PATH + "/equipment/shortbow/slot?playerKey=player-1&slot=twoHands").is_success
    bow = next(a for a in sheet().attacks if a.id == "shortbow")
    bow.ability = AbilityType.INTELLIGENCE
    config().equipment.append(equipment_item(EquipmentId.ARROWS))
    config().attacks = [bow]
    roll = attack(client, "shortbow", "bond-attack-intelligence-radiant")
    assert roll["damageType"] == "radiant"
    assert client.post(PATH + "/rolls/attack", params=dict(
        attackId="shortbow", playerKey=ACTOR, weaponOption="bond-attack-charisma-radiant",
    )).status_code == 409


def test_identical_magic_weapons_need_distinct_instances(monkeypatch):
    client = setup(monkeypatch)
    second = deepcopy(config().equipment[0])
    second.attunedTo = OTHER
    config().equipment.append(second)
    assert touch(client).status_code == 409
    second = config().equipment[-1]
    second.id = "second-bow"
    assert touch(client, second.id).status_code == 409
    assert touch(client).is_success
    assert touch(client).is_success
    server.rooms.clear()
    assert config().pactWeaponId == "shortbow"
    assert next(i for i in config().equipment if i.id == second.id).attunedTo == OTHER
