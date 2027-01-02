from types import SimpleNamespace

import pytest

from dnd_board.character_sheet import (
    ConditionType, ProficiencyLevel, condition_d20_roll, proficiency_bonus_for_level, proficiency_multiplier,
)
from dnd_board.rules.shared.character_effects import attack_hits


def test_attack_kept_die_precedes_armor_class():
    assert not attack_hits(SimpleNamespace(automaticMiss=True, dice=[], total=0), 0)
    assert not attack_hits(SimpleNamespace(automaticMiss=False, criticalMinimum=20, die="2d20kl1", dice=[20, 1], total=25), 10)
    assert attack_hits(SimpleNamespace(automaticMiss=False, criticalMinimum=20, die="2d20kh1", dice=[1, 20], total=17), 22)
    assert attack_hits(SimpleNamespace(automaticMiss=False, criticalMinimum=20, die="d20", dice=[10], total=15), 15)
    assert not attack_hits(SimpleNamespace(automaticMiss=False, criticalMinimum=20, die="d20", dice=[10], total=15), 16)


def test_advantage_and_disadvantage_cancel_without_stacking(monkeypatch):
    dice = iter([2, 17, 6, 11, 19])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice))
    positive = [ConditionType.INVISIBLE, ConditionType.HASTED]
    negative = [ConditionType.POISONED]
    assert condition_d20_roll(positive)[1] == 17
    assert condition_d20_roll(None, negative)[1] == 6
    assert condition_d20_roll(positive, negative)[:2] == ([19], 19)


def test_proficiency_tiers_and_expertise():
    assert [proficiency_bonus_for_level(i) for i in range(1, 21)] == [b for b in range(2, 7) for _ in range(4)]
    assert proficiency_multiplier(ProficiencyLevel.NONE) == 0
    assert proficiency_multiplier(ProficiencyLevel.PROFICIENT) == 1
    assert proficiency_multiplier(ProficiencyLevel.EXPERTISE) == 2


@pytest.fixture
def trace():
    return {"history": [], "checks": []}


@pytest.fixture
def party(monkeypatch, trace):
    from fastapi.testclient import TestClient
    from dnd_board import server

    client = TestClient(server.app)
    from dnd_board.character_sheet import (
        AbilityScores, AbilityType, AttackAction, CharacterClassLevel, ClassType,
        DamageType, DiceType, PartyManifest, PartyMemberConfig, PartyMemberSheet,
    )
    campaign = server.get_or_create_room("core-session")
    campaign.party = PartyManifest(members=[
        PartyMemberConfig(id=f"player-{i}", name=f"Fighter {i}", maxHp=20,
            abilityScores=AbilityScores(14, 12, 14, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 4 if i == 2 else 1)],
                attacks=[AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4,
                                      damageType=DamageType.BLUDGEONING)]))
        for i in (1, 2)
    ])
    server.save_room_to_disk(campaign)
    server.rooms.clear()
    room = "/api/rooms/core-session"
    first = room + "/sheet/player-1"
    second = room + "/sheet/player-2"

    def verify(label, actual, expected):
        trace["checks"].append(dict(label=label, actual=actual, expected=expected))
        assert actual == expected, label

    def events():
        response = client.get(room + "/events?playerKey=dm")
        response.raise_for_status()
        records = response.json()
        trace["history"] = [event["summary"] for event in records]
        return records

    def act(label, path, method="POST", **kwargs):
        response = client.request(method, path, **kwargs)
        verify(label, response.status_code, 200)
        events()
        return response

    def sheet():
        response = client.get(second + "?playerKey=player-1")
        response.raise_for_status()
        return response.json()["sheet"]

    def reload_room():
        before = events()
        server.rooms.clear()
        verify("History survives a disk reload in order", events() == before and bool(before), True)

    def hp(value):
        act(f"DM sets Fighter 2 to {value} HP", second + "/hp?playerKey=dm", json={"current": value})
        verify("HP visible to Fighter 1", sheet()["hp"]["current"], value)

    def training():
        url = second + "/choices/fighterAbilityScoreImprovement?playerKey=player-2"
        denied = client.post(url, json={"values": ["feat:actor"]})
        verify("Charisma 10 cannot qualify for Actor", denied.status_code, 400)
        act("Select Durable", url, json={"values": ["feat:durable"]})
        ability = second + "/choices/featAbilityScoreIncrease?playerKey=player-2"
        verify("Reject unrelated ability", client.post(ability, json={"values": ["strength"]}).status_code, 400)
        act("Increase Constitution", ability, json={"values": ["constitution"]})
        reload_room()
        verify("Saved history names the feat", any("Durable" in e["summary"] for e in events()), True)
        trained = sheet()
        verify("Constitution after training and reload", trained["abilityScores"]["constitution"], 15)
        verify("One copy of Durable", sum(f["id"] == "durable" for f in trained["features"]), 1)
        verify("Cannot spend the same choice again", client.post(ability, json={"values": ["constitution"]}).status_code, 400)

    def merchant():
        def trade(label, path, who, action, **options):
            act(label, path + "/inventory?playerKey=" + who, json=dict(action=action, **options))

        trade("DM funds the purse", first, "dm", "set", quantity=300)
        endpoint = room + "/interactions/trade?playerKey=dm"
        npc = act("Add Mira to the map", room + "/npcs?playerKey=dm", json={"name": "Mira"}).json()["id"]
        act("Open shop", endpoint, json={"npc": npc, "opened": True})
        trade("Buy dagger", first, "player-1", "buy", merchant=npc, item="dagger")
        trade("Buy two rations", first, "player-1", "buy", merchant=npc, item="rations", quantity=2)
        one = client.get(first + "?playerKey=player-1").json()["sheet"]
        verify("Spent exactly 3 GP", [one["purse"][k] for k in ("gold", "silver", "copper")], [0, 0, 0])
        dagger, food = one["equipment"]
        for item in (dagger, food):
            trade("Give " + item["name"], first, "player-1", "give", target="player-2", item=item["id"])
        act("Close shop", endpoint, json={"npc": npc, "opened": False})
        reload_room()
        verify("One ration retained", client.get(first + "?playerKey=player-1").json()["sheet"]["equipment"][0]["quantity"], 1)
        received = sheet()["equipment"]
        verify("Two items received", len(received), 2)
        act("Wield received dagger", second + "/equipment/" + dagger["id"] + "/slot?playerKey=player-2&slot=mainHand")
        trade("Eat ration", second, "player-2", "use", item=received[1]["id"])
        reload_room()
        after = sheet()
        verify("Only wielded dagger remains", [[i["id"], i["slot"]] for i in after["equipment"]], [[dagger["id"], "mainHand"]])
        verify("Weapon attack available", any(a["id"] == dagger["id"] for a in after["attacks"]), True)
        with monkeypatch.context() as practice:
            practice.setattr("random.randint", lambda low, high: 2)
            roll = act("Practice with the gifted dagger", second + "/rolls/attack", params={
                "playerKey": "player-2", "attackId": dagger["id"], "weaponOption": "dexterity",
            }).json()["roll"]
            verify("Dexterity and proficiency on attack", roll["modifier"], 3)
            verify("Only Dexterity on damage", roll["damageComponents"][0]["modifier"], 1)
            result = act("Resolve the practice swing", f"{room}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-1")
            verify("Practice swing misses Fighter 1", result.json()["resolution"]["outcome"], "misses")
        merchant = client.get(room + "/sheet/" + npc + "?playerKey=player-1").json()["sheet"]
        verify("Shop stays closed", merchant["tradeOpen"], False)
        verify("Merchant can fight", bool(merchant["attacks"] and merchant["hp"]["current"]), True)
        denied = client.post(first + "/inventory?playerKey=player-2", json={"action": "pay", "target": "player-2"})
        verify("Cannot spend another player’s coins", denied.status_code, 403)
        return dagger["id"]

    def grapple():
        monkeypatch.setattr("random.randint", lambda low, high: 1)
        act("Fighter 1 attempts a grapple", first + "/unarmed?playerKey=player-1",
            json={"action": "grapple", "target": "player-2"})
        choice, = client.get(room + "/sheet?playerKey=player-2").json()["pendingSaveChoices"]
        verify("Defender can choose either save", choice["abilities"], ["strength", "dexterity"])
        act("Fighter 2 rolls Dexterity", room + "/save-choices/" + choice["id"],
            params={"playerKey": "player-2", "fail": False, "ability": "dexterity"})
        reload_room()
        verify("Grappled after reload", sheet()["speed"], 0)
        verify("Original escape DC", sheet()["grapples"][0]["dc"], 12)
        monkeypatch.setattr("random.randint", lambda low, high: high)
        act("Fighter 2 escapes with Athletics", second + "/unarmed?playerKey=player-2",
            json={"action": "escapeAthletics", "target": "player-1"})
        verify("Free to move again", sheet()["speed"] > 0 and not sheet().get("grapples"), True)

    def sentries():
        monkeypatch.setattr("random.randint", lambda low, high: min(4, high))
        check = act("Strength check", first + "/rolls/ability-check?playerKey=player-1&ability=strength")
        verify("Strength die", check.json()["roll"]["dice"], [4])
        hp(1)
        damage = act("Club damage", first + "/rolls/damage?playerKey=player-1&attackId=club").json()["roll"]
        outcome = act("Resolve hit", f"{room}/rolls/{damage['id']}/resolve?playerKey=dm&targetSheetId=player-2")
        verify("Unconscious after hit", "unconscious" in outcome.json()["resolution"]["targetConditions"], True)
        verify("HP after hit", sheet()["hp"]["current"], 0)

    def recovery(trained=False):
        verify("Fighter 2 starts at zero HP", sheet()["hp"]["current"], 0)
        order = [{"participantId": "player-1", "initiative": 16}, {"participantId": "player-2", "initiative": 9}]
        start = act("Start encounter", room + "/encounter?playerKey=dm", json=order).json()["encounter"]
        act("Advance turn", room + "/encounter/advance?playerKey=dm&turnId=" + start["turnId"])
        reload_room()
        monkeypatch.setattr("random.randint", lambda low, high: high)
        save = act("Death save", second + "/rolls/death-saving-throw?playerKey=player-2")
        verify("Death save dice after reload", save.json()["roll"]["die"], "2d20kh1" if trained else "d20")
        recovered = sheet()
        verify("HP after natural 20", recovered["hp"]["current"], 1)
        verify("Conscious again", "unconscious" not in recovered["conditions"], True)
        act("End encounter", room + "/encounter?playerKey=dm", "DELETE")

    def camp(trained=False):
        verify("HP after recovery", sheet()["hp"]["current"], 1)
        if trained:
            monkeypatch.setattr("random.randint", lambda low, high: min(5, high))
            act("Spend a Hit Die with Durable", second + "/abilities/durable/rolls/hitDieD10?playerKey=player-2")
            reload_room()
            verify("Heal by the die alone", sheet()["hp"]["current"], 6)
            verify("Hit Die stays spent", next(r["currentUses"] for r in sheet()["resources"] if r["id"] == "hitDieD10"), 3)
        act("Long rest", room + "/sheet/rest?playerKey=dm&rest=long")
        reload_room()
        rested = sheet()
        verify("HP after rest and reload", rested["hp"]["current"], rested["hp"]["max"])
        verify("Death saves cleared", bool(rested.get("deathSaves")), False)

    def fatal():
        hp(0)
        monkeypatch.setattr("random.randint", lambda low, high: min(5, high))
        for i in range(3):
            act(f"Death save {i + 1}", second + "/rolls/death-saving-throw?playerKey=player-2")
        reload_room()
        verify("Dead after three failures", "dead" in sheet()["conditions"], True)

    def check_weapon(weapon):
        verify("Dagger remains dropped after waking and resting",
               [(i["id"], i["slot"]) for i in sheet()["equipment"]], [(weapon, "carried")])
        attack = client.post(second + "/rolls/attack", params={
            "playerKey": "player-2", "attackId": weapon, "weaponOption": "dexterity",
        })
        verify("Cannot attack with the dropped dagger", attack.status_code, 409)
        act("Recover the dagger with DM confirmation", second + "/equipment/" + weapon + "/slot?playerKey=player-2&slot=mainHand")
        reload_room()
        verify("Recovered dagger remains equipped",
               [(i["id"], i["slot"]) for i in sheet()["equipment"]], [(weapon, "mainHand")])

    return SimpleNamespace(grapple=grapple, training=training, check_weapon=check_weapon, merchant=merchant, hp=hp, sentries=sentries, recovery=recovery, camp=camp, fatal=fatal)


def test_campaign_check_damage_turn_recovery_and_rest(party):
    party.training()
    weapon = party.merchant()
    party.grapple()
    party.sentries()
    party.recovery(trained=True)
    party.camp(trained=True)
    party.check_weapon(weapon)


def test_escape_at_the_gate(party):
    party.grapple()


def test_sentries(party):
    party.sentries()


def test_fallen_companion(party):
    party.hp(0)
    party.recovery()


def test_camp(party):
    party.hp(1)
    party.camp()


def test_fatal_outcome(party):
    party.fatal()


def test_merchant(party):
    party.merchant()


def test_training(party):
    party.training()
