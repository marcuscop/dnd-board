"""SRD 5.2.1 pp. 115, 162–163. Distinct expiry clocks for hit restrictions."""
import pytest

from dnd_board.character_sheet import SpellId
from test_cast_payment import checkpoint
from test_dodge import advance, start
from test_first_aid import B
from test_opportunity import react, remaining
from test_spell_knockout import prepare_spell, cast, prepare, hp, party, room, sheet

CHILL = SpellId.CHILL_TOUCH
SHOCK = SpellId.SHOCKING_GRASP


def setup_hit(spell):
    prepare_spell(spell)
    assert hp(25).is_success
    start()


@pytest.mark.parametrize("spell", [CHILL, SHOCK])
def test_clocks(monkeypatch, spell):
    setup_hit(spell)
    checkpoint(monkeypatch, room(), lambda: cast(spell))
    assert sheet().healingBlocked == (spell == CHILL)
    assert sheet().opportunityBlocked == (spell == SHOCK)
    if spell == SHOCK:
        assert react().status_code == 409
        assert react(control="prone", sizeAllowed=True).status_code == 409
        assert remaining() == 1
        checkpoint(monkeypatch, room(), advance)
        assert not sheet().opportunityBlocked and react().is_success
    else:
        for _ in range(2):
            checkpoint(monkeypatch, room(), advance)
            assert sheet().healingBlocked
        checkpoint(monkeypatch, room(), advance)
        assert not sheet().healingBlocked


@pytest.mark.parametrize("spell", [CHILL, SHOCK])
@pytest.mark.parametrize("path", ["miss", "immune", "temporary", "critical", "knockout"])
def test_hit(monkeypatch, spell, path):
    from dnd_board.character_sheet import DamageType
    from test_knockout import choose

    setup_hit(spell)
    if path == "miss":
        monkeypatch.setattr("random.randint", lambda a, b: 1)
    elif path == "immune":
        room().damage_immunities[B] = [DamageType.NECROTIC, DamageType.LIGHTNING]
    elif path == "temporary":
        room().temporary_hit_points[B] = 12
    elif path == "critical":
        monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 4)
    else:
        assert hp(1).is_success
    if path == "knockout":
        assert cast(spell).is_success
        checkpoint(monkeypatch, room(), choose)
        assert sheet().knockoutResting
    else:
        checkpoint(monkeypatch, room(), lambda: cast(spell))
    assert room().hit_points[B] == {"critical": 9, "knockout": 1}.get(path, 25)
    assert sheet().healingBlocked == (spell == CHILL and path != "miss")
    assert sheet().opportunityBlocked == (spell == SHOCK and path != "miss")


@pytest.mark.parametrize("spell,key", [(CHILL, "chillTouch"), (SHOCK, "shockingGrasp")])
def test_release(monkeypatch, spell, key):
    from test_dodge import FIRST, turn
    from test_first_aid import A, B
    from test_unarmed_actions import client

    setup_hit(spell)
    def post(action, data):
        return client.post(FIRST + "/" + action, params=dict(playerKey=A, turnId=turn()), json=data)
    result = post("hold", dict(castKey=key, protection=False, confirmed=True, trigger="bell"))
    assert result.is_success, result.text
    assert not sheet().healingBlocked and not sheet().opportunityBlocked
    assert advance().is_success
    plan = room().active_concentrations[A].held
    checkpoint(monkeypatch, room(), lambda: post("release", dict(id=plan.id, confirmed=True, targets=[B])))
    assert A not in room().active_concentrations
    assert room().hit_points[B] == 17
    assert advance().is_success
    assert sheet().healingBlocked == (spell == CHILL)
    assert sheet().opportunityBlocked == (spell == SHOCK)
    assert advance().is_success
    assert not sheet().healingBlocked and not sheet().opportunityBlocked


@pytest.mark.parametrize("path", ["normal", "long", "dice", "death", "stable"])
def test_healing(monkeypatch, path):
    from test_first_aid import B, PATIENT
    from test_knockout import card, rest, choose
    from test_ordered_hp import heal, temporary
    from test_unarmed_actions import BASE, client

    setup_hit(CHILL)
    dying = path in ("death", "stable")
    if dying:
        assert hp(1).is_success
    assert cast(CHILL).is_success
    if dying:
        assert choose(False).is_success
    assert sheet().healingBlocked
    if path in ("long", "dice"):
        spend = [{"sheetId": B, "resourceId": "hitDieD10", "count": 1}]
        def attempt():
            if path == "long":
                return rest("long")
            return client.post(BASE + "/sheet/rest?playerKey=dm&rest=short", json=spend)
        assert attempt().status_code == 409
        checkpoint(monkeypatch, room(), lambda: client.delete(BASE + "/encounter?playerKey=dm"))
        assert not sheet().healingBlocked and attempt().is_success
        assert room().hit_points[B] > 17
        return
    else:
        checkpoint(monkeypatch, room(), card(heal(4), temporary(3)))
        assert sheet().hp.temporary == 3
    if dying:
        assert advance().is_success
        if path == "death":
            monkeypatch.setattr("random.randint", lambda a, b: b)
            checkpoint(monkeypatch, room(), lambda: client.post(PATIENT + "/rolls/death-saving-throw?playerKey=" + B))
            assert sheet().deathSaves.successes == 1
        else:
            checkpoint(monkeypatch, room(), lambda: client.post(PATIENT + "/stabilize?playerKey=dm"))
            assert sheet().deathSaves.stable
        assert room().hit_points[B] == 0
    else:
        assert room().hit_points[B] == 17
        if path == "normal":
            for _ in range(3):
                assert advance().is_success
            assert room().hit_points[B] == 17
            assert card(heal(4))().is_success and room().hit_points[B] == 21


@pytest.mark.parametrize("second", [CHILL, SHOCK])
def test_overlap(monkeypatch, second):
    import json
    from copy import deepcopy

    from dnd_board.character_sheet import enum_key
    from dnd_board.rules.spells import wizard_spell_entry
    from test_dodge import ENCOUNTER, ORDER, turn
    from test_first_aid import C
    from test_unarmed_actions import BASE, client

    prepare_spell(CHILL)
    other = deepcopy(room().party.members[0].sheet)
    other.spells = [wizard_spell_entry(second)]
    room().party.members[2].sheet = other
    assert hp(30).is_success
    order = [ORDER[0], dict(participantId=C, initiative=18), dict(participantId=B, initiative=17)]
    assert client.post(ENCOUNTER + "?playerKey=dm", json=order).is_success
    assert cast(CHILL).is_success and advance().is_success
    url = BASE + "/sheet/" + C + "/spells/" + enum_key(second) + "/rolls/damage"
    checkpoint(monkeypatch, room(), lambda: client.post(url, params=dict(
        playerKey=C, turnId=turn(), targets=json.dumps([B]))))
    assert sheet().healingBlocked and sheet().opportunityBlocked == (second == SHOCK)
    assert advance().is_success
    assert sheet().healingBlocked and not sheet().opportunityBlocked
    assert advance().is_success and advance().is_success
    assert sheet().healingBlocked == (second == CHILL)
    assert advance().is_success and not sheet().healingBlocked


def test_drain_and_correction(monkeypatch):
    import json
    from copy import deepcopy

    from dnd_board.rules.spells import wizard_spell_entry
    from test_dodge import turn
    from test_first_aid import A, PATIENT
    from test_unarmed_actions import client

    prepare_spell(CHILL)
    other = deepcopy(room().party.members[0].sheet)
    other.spells = [wizard_spell_entry(SpellId.VAMPIRIC_TOUCH)]
    room().party.members[1].sheet = other
    assert hp(25).is_success
    start()
    assert cast(CHILL).is_success and advance().is_success
    assert hp(11).is_success and sheet().healingBlocked
    checkpoint(monkeypatch, room(), lambda: client.post(PATIENT + "/spells/vampiricTouch/rolls/damage",
        params=dict(playerKey=B, turnId=turn(), targets=json.dumps([A]))))
    assert room().hit_points[A] == 18 and room().hit_points[B] == 11


def test_refresh(monkeypatch):
    setup_hit(CHILL)
    assert cast(CHILL).is_success
    assert advance().is_success and advance().is_success
    checkpoint(monkeypatch, room(), lambda: cast(CHILL))
    for _ in range(3):
        assert sheet().healingBlocked
        assert advance().is_success
    assert not sheet().healingBlocked


def test_untracked(monkeypatch):
    prepare_spell(CHILL)
    assert hp(25).is_success
    from test_spell_knockout import drop
    response = drop(cast(CHILL, None).json()["roll"]["id"])
    assert "track at the table" in response.json()["resolution"]["outcome"]
    assert not sheet().healingBlocked
    start()
    assert not sheet().healingBlocked


def test_second_wind(monkeypatch):
    from test_dodge import turn
    from test_first_aid import PATIENT
    from test_unarmed_actions import client

    setup_hit(CHILL)
    assert cast(CHILL).is_success and advance().is_success
    before = next(r.currentUses for r in sheet().resources if r.id == "secondWind")
    checkpoint(monkeypatch, room(), lambda: client.post(
        PATIENT + "/resources/secondWind/rolls/secondWindHeal", params=dict(playerKey=B, turnId=turn())))
    assert room().hit_points[B] == 17
    assert room().resource_uses[B]["secondWind"] == before - 1


def test_other_reaction(monkeypatch):
    from test_dodge import ENCOUNTER, ORDER, turn
    from test_first_aid import A, PATIENT
    from test_unarmed_actions import client

    prepare_spell(SHOCK)
    assert hp(25).is_success
    assert client.post(ENCOUNTER + "?playerKey=dm", json=[ORDER[1], ORDER[0]]).is_success
    def ready(data):
        return client.post(PATIENT + "/ready", params=dict(playerKey=B, turnId=turn()), json=data)
    assert ready(dict(response="attack", trigger="A bell rings", perceivable=True)).is_success
    assert advance().is_success and cast(SHOCK).is_success
    assert react().status_code == 409 and remaining() == 1
    key = sheet().readied[0].id
    checkpoint(monkeypatch, room(), lambda: ready(dict(id=key, finished=True, attack=dict(
        target=A, attackId="unarmedStrike", confirmed=True, withinFiveFeet=True))))
    assert sheet().opportunityBlocked and remaining() == 0


@pytest.mark.parametrize("remove", [1, 2])
def test_roster(monkeypatch, remove):
    from test_dodge import ENCOUNTER, ORDER
    from test_unarmed_actions import client

    setup_hit(CHILL)
    assert cast(CHILL).is_success and sheet().healingBlocked
    order = [row for row in ORDER if row["participantId"] != f"player-{remove}"]
    checkpoint(monkeypatch, room(), lambda: client.put(ENCOUNTER + "?playerKey=dm", json=order))
    assert client.put(ENCOUNTER + "?playerKey=dm", json=ORDER).is_success
    assert not sheet().healingBlocked


def test_bound_opportunity(monkeypatch):
    from dnd_board.character_sheet import enum_key
    from dnd_board.rules.feats import GeneralFeatType, general_feat_feature
    from test_dodge import turn
    from test_first_aid import PATIENT
    from test_unarmed_actions import client

    owner = room().party.members[1].sheet
    owner.feats = [general_feat_feature(enum_key(GeneralFeatType.SENTINEL))]
    for item in owner.equipment:
        item.inventoryManaged = True
    setup_hit(SHOCK)
    def controls():
        data = client.get(PATIENT + "?playerKey=" + B).json()["sheet"]
        return next(a["controls"] for a in data["abilities"] if a["id"] == "sentinelGuardian")
    def use():
        return client.post(PATIENT + "/abilities/sentinelGuardian/rolls/club",
                           params=dict(playerKey=B, turnId=turn()))
    assert controls() and cast(SHOCK).is_success and not controls()
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("rolled a blocked attack"))
        assert use().status_code == 400 and remaining() == 1
    assert advance().is_success and controls()
    assert use().is_success and remaining() == 0


@pytest.mark.parametrize("face,hits", [(8, False), (13, True)])
def test_final_hit(monkeypatch, face, hits):
    from test_shield import WIZARD, SHIELD
    from test_unarmed_actions import BASE, client

    room().party.members[1].sheet.classes = [WIZARD]
    room().party.members[1].sheet.spells = [SHIELD]
    room().party.members[1].sheet.armorClass = 10
    setup_hit(CHILL)
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 3)
    assert cast(CHILL).is_success
    prompt, = room().pending_resolution_prompts.values()
    assert not sheet().healingBlocked
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice=shield-1"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet().healingBlocked == hits


@pytest.mark.parametrize("spell", [CHILL, SHOCK])
def test_approval(monkeypatch, spell):
    from test_unarmed_actions import BASE, client

    setup_hit(spell)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("premature roll"))
        proposal = cast(spell, "player-3").json()["proposal"]
    assert not sheet().opportunityBlocked and not sheet().healingBlocked
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={"targets": [B]}))
    assert sheet().healingBlocked if spell == CHILL else sheet().opportunityBlocked
    assert not sheet(3).healingBlocked and not sheet(3).opportunityBlocked
