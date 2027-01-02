import asyncio
import json
import random
from dataclasses import replace
from io import BytesIO

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from dnd_board import server
from dnd_board.application.action_service import append_roll_log_entry
from dnd_board.application.character_state_service import (
    reset_applies_to_rest,
    reset_character_for_rest,
    set_equipment_slot,
    valid_equipment_slots,
)
from dnd_board.application.progression_service import (
    apply_member_progression_rule,
    set_member_class_levels,
)
from dnd_board.application.persistence import load_room as load_room_save
from dnd_board.application.room_state import ActiveConcentration, ActiveMaxHitPointIncrease, ActiveMaxHitPointReduction
from dnd_board.application.resource_service import reset_sheet_resources
from dnd_board.application.rest_service import prepare_rest
from dnd_board.rules.classes.fighter.archetypes import eldritch_knight_catalog_spell
from dnd_board.rules.classes.fighter.base import FighterSubclassType
from dnd_board.rules.classes.rogue.archetypes import RogueSubclassAbilityType, RogueSubclassAttackType, RogueSubclassRollActionType
from dnd_board.rules.classes.rogue.base import RogueSubclassType
from dnd_board.rules.classes.wizard.base import WizardSubclassType
from dnd_board.rules.feats import GeneralFeatType, general_feat_feature
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.sources import RuleSource, rule_source_label
from dnd_board.rules.spells import spell_entry, wizard_spell_entry
from dnd_board.rules.progression import (
    AbilityScoreGrant,
    FeatGrant,
    HitPointChoiceOption,
    HitPointGrant,
    ProgressionChoiceId,
    ProgressionGrantRecord,
    ProgressionGrantSource,
    class_hit_die,
)
from dnd_board.rules.shared.effects import (
    AbilityScoreAdjustment,
    ActiveOngoingEffect,
    ActiveScheduledEffect,
    AmountCalculation,
    ApplyEffect,
    AttackRoll,
    AttackRollEffect,
    AttackRollType,
    CalculatedAmount,
    CombinedAmount,
    ConditionChangeEffect,
    ConditionOperation,
    DamageEffect,
    DiceAmount,
    DifficultyClass,
    DifficultyClassType,
    EffectDuration,
    EffectDurationType,
    EffectNodeId,
    FixedAmount,
    Interaction,
    InteractionDecision,
    InteractionDecisionType,
    InteractionTiming,
    ModifyPendingDamage,
    OngoingEffect,
    OngoingEffectId,
    OccurrenceLimit,
    PendingDamageModificationType,
    PromptResponder,
    ResolutionEventType,
    ScheduledEffect,
    ScheduledEffectId,
    SavingThrow,
    SavingThrowEffect,
    SequenceEffect,
    WeaponAttackOptionId,
)
from dnd_board.rules.shared.resources import ResourceCost, ResourceId, ResourceKind, ResourcePaymentScope, ResourceRecovery, ResourceRecoveryTrigger
from dnd_board.rules.shared.tool_types import ToolType
from dnd_board.character_sheet import (
    AbilityScores,
    AbilityType,
    ArcaneShotType,
    ArmorCategory,
    AttackAction,
    AttackActionType,
    AttackKind,
    AttackRangeType,
    BattleMasterManeuverType,
    CharacterClassLevel,
    ClassOptionKind,
    ClassOptionSelection,
    ClassType,
    ConditionDuration,
    ConditionType,
    CreatureType,
    DamageType,
    DiceType,
    EquipmentItem,
    EquipmentSlot,
    EquipmentType,
    FightingStyleType,
    PartyManifest,
    PartyMemberConfig,
    PartyMemberSheet,
    ProficiencyLevel,
    ResourceTracker,
    RollLogEntry,
    RollPayload,
    RollAction,
    RollLogEntryType,
    RollResolutionMode,
    RollSource,
    RestType,
    SheetSectionType,
    SkillType,
    SpellId,
    SpellSaveOutcome,
    SpellSource,
    SpellStatus,
    TimeEconomy,
    WeaponCategory,
    WeaponProperty,
    enum_key,
    enum_label,
    typed_json_from_value,
)


def setup_function() -> None:
    server.rooms.clear()


def hit_point_grants(class_type: ClassType, *amounts: int) -> list[ProgressionGrantRecord]:
    return [ProgressionGrantRecord(
        source=ProgressionGrantSource(ProgressionChoiceId.HIT_POINT_INCREASE, class_type),
        grants=tuple(
            HitPointGrant(
                characterClass=class_type,
                minimumClassLevel=level,
                choice=HitPointChoiceOption.FIXED,
                amount=amount,
                hitDieResult=class_hit_die(class_type) // 2 + 1,
            )
            for level, amount in enumerate(amounts, start=2)
        ),
    )]


def ability_score_grants(
    class_type: ClassType,
    class_level: int,
    ability: AbilityType,
    amount: int,
) -> list[ProgressionGrantRecord]:
    choice_id = {
        ClassType.FIGHTER: ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
        ClassType.ROGUE: ProgressionChoiceId.ROGUE_ABILITY_SCORE_IMPROVEMENT,
        ClassType.WIZARD: ProgressionChoiceId.WIZARD_ABILITY_SCORE_IMPROVEMENT,
    }[class_type]
    return [ProgressionGrantRecord(
        source=ProgressionGrantSource(choice_id, class_type),
        grants=(AbilityScoreGrant(class_type, class_level, AbilityScoreAdjustment(ability, amount, maximum=20)),),
    )]


def feat_grants(
    class_type: ClassType,
    class_level: int,
    feat: GeneralFeatType,
) -> list[ProgressionGrantRecord]:
    choice_id = {
        ClassType.FIGHTER: ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
        ClassType.ROGUE: ProgressionChoiceId.ROGUE_ABILITY_SCORE_IMPROVEMENT,
        ClassType.WIZARD: ProgressionChoiceId.WIZARD_ABILITY_SCORE_IMPROVEMENT,
    }[class_type]
    return [ProgressionGrantRecord(
        source=ProgressionGrantSource(choice_id, class_type),
        grants=(FeatGrant(class_type, class_level, feat),),
    )]


def write_party_campaign(tmp_path, campaign_id: str, *members: PartyMemberConfig) -> None:
    campaign_id = server.sanitize_room_id(campaign_id)
    campaign = tmp_path / campaign_id
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text(json.dumps({"id": campaign_id, "name": campaign_id}), encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(typed_json_from_value(PartyManifest(members=list(members)))),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "campaign_id",
    (
        "greatWeaponMaster-damage-test",
        "hew-secondWind-15-test",
        "dualWielder-follow-up-test",
        "polearmMaster-follow-up-test",
    ),
)
def test_party_campaign_fixture_uses_canonical_directory_name(tmp_path, campaign_id) -> None:
    write_party_campaign(tmp_path, campaign_id)
    canonical_id = server.sanitize_room_id(campaign_id)
    # Path.exists() alone hides casing mistakes on case-insensitive filesystems.
    assert [path.name for path in tmp_path.iterdir()] == [canonical_id]
    config = json.loads((tmp_path / canonical_id / "campaign.json").read_text(encoding="utf-8"))
    assert config["id"] == canonical_id


def resolve_rogue_level_choices(client: TestClient, room_id: str) -> dict:
    sheet = client.get(f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1").json()["sheet"]
    while sheet["pendingChoices"]:
        choice_ids = {choice["id"] for choice in sheet["pendingChoices"]}
        if "hitPointIncrease" in choice_ids:
            response = client.post(f"/api/rooms/{room_id}/sheet/player-1/choices/hitPointIncrease?playerKey=player-1", json={"values": ["fixed"]})
        elif "rogueSubclass" in choice_ids:
            response = client.post(f"/api/rooms/{room_id}/sheet/player-1/choices/rogueSubclass?playerKey=player-1", json={"values": [enum_key(RogueSubclassType.SOULKNIFE)]})
        elif "rogueAbilityScoreImprovement" in choice_ids:
            response = client.post(f"/api/rooms/{room_id}/sheet/player-1/choices/rogueAbilityScoreImprovement?playerKey=player-1", json={"values": ["dexterity", "dexterity"]})
        elif "rogueExpertise" in choice_ids:
            response = client.post(
                f"/api/rooms/{room_id}/sheet/player-1/choices/rogueExpertise?playerKey=player-1",
                json={"values": [enum_key(SkillType.SLEIGHT_OF_HAND), enum_key(SkillType.STEALTH), enum_key(SkillType.PERCEPTION), enum_key(SkillType.INVESTIGATION)]},
            )
        else:
            raise AssertionError(f"Unhandled Rogue level choice: {choice_ids}")
        assert response.status_code == 200
        sheet = response.json()["sheet"]
    return sheet


def test_health_endpoint_returns_ok() -> None:
    client = TestClient(server.app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.text == "ok"


def test_room_starts_with_four_owned_player_characters() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as websocket:
        hello = websocket.receive_json()
        assert hello["type"] == "hello"

        websocket.send_json({"type": "join_room", "roomId": "unit-test", "playerKey": "player-1"})
        state = websocket.receive_json()

    assert state["type"] == "room_state"
    assert [token["id"] for token in state["tokens"][:4]] == ["player-1", "player-2", "player-3", "player-4"]
    assert [token["owner"] for token in state["tokens"][:4]] == ["player-1", "player-2", "player-3", "player-4"]
    assert all(token["kind"] == "character" for token in state["tokens"])
    assert [token["avatarUrl"] for token in state["tokens"][:4]] == [
        "/campaigns/test-campaign/party/ex1.png",
        "/campaigns/test-campaign/party/ex2.png",
        "/campaigns/test-campaign/party/ex3.png",
        "/campaigns/test-campaign/party/ex4.png",
    ]
    assert all(token["inScene"] is False for token in state["tokens"])
    assert state["fog"] == {"hideMode": False, "brushSize": 120, "revealedAreas": []}
    assert state["board"]["id"] == "-"
    assert state["board"]["width"] == 1200
    assert state["board"]["height"] == 720
    assert state["boards"][0]["id"] == "-"
    assert any(board["id"] == "store-basement" and board["width"] == 1000 and board["height"] == 700 for board in state["boards"])
    assert all(board["id"] != "green" for board in state["boards"])
    assert any(asset["kind"] == "asset" and asset["id"] == "npc1" for asset in state["assets"])
    assert any(asset["kind"] == "asset" and asset["id"] == "aboleth" for asset in state["assets"])
    assert any(asset["kind"] == "asset" and asset["id"] == "black-greatwyrm" for asset in state["assets"])


def test_player_can_lock_and_move_only_their_own_character() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as player_one:
        player_one.receive_json()
        player_one.send_json({"type": "join_room", "roomId": "permission-test", "playerKey": "player-1"})
        player_one.receive_json()

        player_one.send_json({"type": "request_token_lock", "tokenId": "player-2"})
        denied = player_one.receive_json()
        assert denied["type"] == "token_lock_denied"
        assert denied["tokenId"] == "player-2"
        assert denied["reason"] == "not_owner"

        player_one.send_json({"type": "request_token_lock", "tokenId": "player-1"})
        locked = player_one.receive_json()
        assert locked["type"] == "token_updated"
        assert locked["token"]["id"] == "player-1"
        assert locked["token"]["lockedBy"] == "player-1"

        player_one.send_json({"type": "set_token_scene", "tokenId": "player-1", "inScene": True, "x": 300, "y": 320})
        placed = player_one.receive_json()
        assert placed["type"] == "token_updated"
        assert placed["token"]["inScene"] is True
        assert placed["token"]["x"] == 300
        assert placed["token"]["y"] == 320

        player_one.send_json({"type": "move_token", "tokenId": "player-1", "x": 450, "y": 480})
        moved = player_one.receive_json()
        assert moved["type"] == "token_updated"
        assert moved["token"]["x"] == 450
        assert moved["token"]["y"] == 480


def test_player_can_join_with_configured_character_name() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as marina:
        marina.receive_json()
        marina.send_json({"type": "join_room", "roomId": "name-identity-test", "playerKey": "Marina"})
        marina.receive_json()

        marina.send_json({"type": "request_token_lock", "tokenId": "player-1"})
        locked = marina.receive_json()

    assert locked["type"] == "token_updated"
    assert locked["token"]["id"] == "player-1"
    assert locked["token"]["lockedBy"] == "player-1"


def test_room_uses_campaign_specific_boards_and_party() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "join_room", "roomId": "test-campaign-2", "playerKey": "dm"})
        state = websocket.receive_json()

    assert state["type"] == "room_state"
    party_tokens = [token for token in state["tokens"] if token["kind"] == "character"]
    assert [token["id"] for token in party_tokens] == ["player-1", "player-2"]
    assert [token["name"] for token in party_tokens] == ["Marina", "Edward"]
    assert [token["avatarUrl"] for token in party_tokens] == [
        "/campaigns/test-campaign-2/party/ex1.png",
        "/campaigns/test-campaign-2/party/ex2.png",
    ]
    assert any(board["id"] == "village" and board["url"] == "/campaigns/test-campaign-2/boards/village.png" for board in state["boards"])
    assert all(board["id"] not in {"store-basement", "windmill"} for board in state["boards"])


def test_campaign_specific_player_name_resolution() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as marina:
        marina.receive_json()
        marina.send_json({"type": "join_room", "roomId": "test-campaign-2", "playerKey": "Marina"})
        marina.receive_json()

        marina.send_json({"type": "request_token_lock", "tokenId": "player-1"})
        locked = marina.receive_json()

    assert locked["type"] == "token_updated"
    assert locked["token"]["id"] == "player-1"
    assert locked["token"]["lockedBy"] == "player-1"


def test_other_players_see_owned_character_lock_but_cannot_take_it() -> None:
    room = server.get_or_create_room("lock-test")
    player_one_socket = FakeSocket()
    player_two_socket = FakeSocket()
    player_one = server.Player(id="connection-1", name="Player 1", player_key="player-1", websocket=player_one_socket, room_id=room.id)
    player_two = server.Player(id="connection-2", name="Player 2", player_key="player-2", websocket=player_two_socket, room_id=room.id)
    room.players[player_one.id] = player_one
    room.players[player_two.id] = player_two

    asyncio.run(server.lock_token(room, player_one, "player-1"))
    assert player_two_socket.messages[-1]["type"] == "token_updated"
    assert player_two_socket.messages[-1]["token"]["lockedBy"] == "player-1"

    asyncio.run(server.lock_token(room, player_two, "player-1"))
    denied = player_two_socket.messages[-1]
    assert denied["type"] == "token_lock_denied"
    assert denied["tokenId"] == "player-1"
    assert denied["reason"] == "not_owner"


def test_dm_lock_can_preserve_current_radius() -> None:
    room = server.get_or_create_room("lock-radius-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.lock_token(room, dm, "player-1", {"radius": 96}))

    assert room.tokens["player-1"].radius == 96
    assert dm_socket.messages[-1]["token"]["radius"] == 96
    assert dm_socket.messages[-1]["token"]["lockedBy"] == "dm"


def test_dm_resize_then_grab_and_move_preserves_radius_through_websocket() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as dm:
        dm.receive_json()
        dm.send_json({"type": "join_room", "roomId": "resize-grab-test", "playerKey": "dm"})
        dm.receive_json()

        dm.send_json({"type": "set_token_radius", "tokenId": "player-1", "radius": 96})
        resized = dm.receive_json()
        resized_state = dm.receive_json()
        assert resized["type"] == "token_updated"
        assert resized["token"]["radius"] == 96
        assert resized_state["type"] == "room_state"
        assert token_by_id(resized_state, "player-1")["radius"] == 96

        dm.send_json({"type": "request_token_lock", "tokenId": "player-1", "radius": 96})
        locked = dm.receive_json()
        assert locked["type"] == "token_updated"
        assert locked["token"]["radius"] == 96
        assert locked["token"]["lockedBy"] == "dm"

        dm.send_json({"type": "move_token", "tokenId": "player-1", "x": 500, "y": 400, "radius": 96})
        moved = dm.receive_json()

    assert moved["type"] == "token_updated"
    assert moved["token"]["radius"] == 96
    assert moved["token"]["x"] == 500
    assert moved["token"]["y"] == 400


def test_player_can_upload_image_avatar_for_their_character(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "UPLOAD_DIR", tmp_path)
    client = TestClient(server.app)
    image = make_image("JPEG")

    response = client.post(
        "/api/rooms/avatar-test/tokens/player-1/avatar?playerKey=player-1",
        files={"file": ("hero.jpg", image, "image/jpeg")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token"]["id"] == "player-1"
    assert body["token"]["avatarUrl"].startswith("/uploads/avatar-test/player-1/")
    assert "?v=" in body["token"]["avatarUrl"]
    avatar_path = tmp_path / "avatar-test" / "player-1" / "avatar.png"
    assert avatar_path.exists()
    with Image.open(avatar_path) as converted:
        assert converted.format == "PNG"


def test_replacing_avatar_changes_avatar_url_version(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "UPLOAD_DIR", tmp_path)
    client = TestClient(server.app)

    first = client.post(
        "/api/rooms/avatar-version-test/tokens/player-1/avatar?playerKey=player-1",
        files={"file": ("hero.png", make_image("PNG"), "image/png")},
    )
    second = client.post(
        "/api/rooms/avatar-version-test/tokens/player-1/avatar?playerKey=player-1",
        files={"file": ("hero.png", make_image("PNG"), "image/png")},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["token"]["avatarUrl"] != second.json()["token"]["avatarUrl"]


def test_player_cannot_upload_avatar_for_another_character(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "UPLOAD_DIR", tmp_path)
    client = TestClient(server.app)
    image = make_image("PNG")

    response = client.post(
        "/api/rooms/avatar-test/tokens/player-2/avatar?playerKey=player-1",
        files={"file": ("hero.png", image, "image/png")},
    )

    assert response.status_code == 403


def test_avatar_upload_rejects_non_image_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "UPLOAD_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post(
        "/api/rooms/avatar-test/tokens/player-1/avatar?playerKey=player-1",
        files={"file": ("hero.txt", b"not-png", "text/plain")},
    )

    assert response.status_code == 400


def test_avatar_upload_rejects_missing_token_and_oversized_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(server, "MAX_AVATAR_BYTES", 3)
    client = TestClient(server.app)

    missing = client.post(
        "/api/rooms/avatar-error-test/tokens/not-a-token/avatar?playerKey=dm",
        files={"file": ("hero.png", make_image("PNG"), "image/png")},
    )
    oversized = client.post(
        "/api/rooms/avatar-error-test/tokens/player-1/avatar?playerKey=player-1",
        files={"file": ("hero.png", b"1234", "image/png")},
    )

    assert missing.status_code == 404
    assert missing.json()["detail"] == "Token not found"
    assert oversized.status_code == 400
    assert oversized.json()["detail"] == "Avatar image is too large"


def test_only_dm_can_save_room_state(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    client = TestClient(server.app)

    forbidden = client.post("/api/rooms/save-test/save?playerKey=player-1")
    assert forbidden.status_code == 403

    saved = client.post("/api/rooms/save-test/save?playerKey=dm")
    assert saved.status_code == 200
    assert (tmp_path / "save-test.json").exists()


def test_save_round_trips_suppression_ongoing_and_scheduled_effects(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    room = server.get_or_create_room("effect-save-test")
    ongoing = ActiveOngoingEffect(
        id=OngoingEffectId(123, EffectNodeId((2, 1))),
        sourceSheetId="player-1",
        targetSheetId="player-2",
        sourceLabel="Test Effect",
        effect=OngoingEffect(EffectDuration(EffectDurationType.UNTIL_LONG_REST)),
    )
    room.suppressed_conditions["player-2"] = [ConditionType.FRIGHTENED]
    room.ongoing_effects["player-2"] = [ongoing]
    scheduled = ActiveScheduledEffect(
        id=ScheduledEffectId(456, EffectNodeId((3,))),
        sourceSheetId="player-1",
        targetSheetId="player-2",
        sourceLabel="Delayed Effect",
        effect=ScheduledEffect(
            ResolutionEventType.DAMAGE_APPLIED,
            ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
            OccurrenceLimit(1),
        ),
        remainingOccurrences=1,
    )
    room.scheduled_effects["player-2"] = [scheduled]
    source = RollSource(SheetSectionType.ABILITIES, "fortifyingFeature", "apply")
    increase = ActiveMaxHitPointIncrease(5, source, "Fortifying Feature")
    reduction = ActiveMaxHitPointReduction(3, source, "Weakening Feature", RestType.LONG_REST)
    room.max_hit_point_increases["player-2"] = [increase]
    room.max_hit_point_reductions["player-2"] = [reduction]

    server.save_room_to_disk(room)

    loaded = load_room_save(server.save_path(room.id))
    assert loaded is not None
    assert loaded.suppressed_conditions == {
        "player-2": [ConditionType.FRIGHTENED]
    }
    assert loaded.ongoing_effects == {"player-2": [ongoing]}
    assert loaded.scheduled_effects == {"player-2": [scheduled]}
    assert loaded.max_hit_point_increases == {"player-2": [increase]}
    assert loaded.max_hit_point_reductions == {"player-2": [reduction]}


def test_default_save_path_is_campaign_scoped() -> None:
    assert server.save_path("save-test") == server.CAMPAIGN_DIR / server.DEFAULT_CAMPAIGN_ID / "saves" / "save-test.json"


def test_campaign_save_path_uses_matching_campaign_folder() -> None:
    assert server.save_path("test-campaign-2") == server.CAMPAIGN_DIR / "test-campaign-2" / "saves" / "test-campaign-2.json"


def test_saved_room_state_loads_when_room_is_recreated(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as player_one:
        player_one.receive_json()
        player_one.send_json({"type": "join_room", "roomId": "reload-test", "playerKey": "player-1"})
        player_one.receive_json()
        player_one.send_json({"type": "request_token_lock", "tokenId": "player-1"})
        player_one.receive_json()
        player_one.send_json({"type": "set_token_scene", "tokenId": "player-1", "inScene": True, "x": 333, "y": 444})
        player_one.receive_json()
        room = server.rooms["reload-test"]
        dm = server.Player(id="http-dm", name="DM", player_key="dm", websocket=None, room_id=room.id)
        asyncio.run(server.set_token_radius(room, dm, "player-1", 88))

        saved = client.post("/api/rooms/reload-test/save?playerKey=dm")
        assert saved.status_code == 200
        saved_data = json.loads((tmp_path / "reload-test.json").read_text(encoding="utf-8"))
        saved_player_one = next(token for token in saved_data["tokens"] if token["id"] == "player-1")
        assert saved_player_one["radius"] == 88

    server.rooms.clear()

    with client.websocket_connect("/ws") as player_one:
        player_one.receive_json()
        player_one.send_json({"type": "join_room", "roomId": "reload-test", "playerKey": "player-1"})
        state = player_one.receive_json()

    player_one_token = next(token for token in state["tokens"] if token["id"] == "player-1")
    assert player_one_token["inScene"] is True
    assert player_one_token["x"] == 333
    assert player_one_token["y"] == 444
    assert player_one_token["radius"] == 88
    assert player_one_token["avatarUrl"] == "/campaigns/test-campaign/party/ex1.png"


def test_saved_character_metadata_is_replaced_by_static_party_manifest(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    saved_data = {
        "roomId": "static-party-test",
        "boardId": "green",
        "fog": {"hideMode": False, "brushSize": 120, "revealedAreas": []},
        "tokens": [
            {
                "id": "player-1",
                "kind": "character",
                "name": "Old Saved Name",
                "owner": "player-1",
                "color": "#000000",
                "x": 333,
                "y": 444,
                "radius": 88,
                "inScene": True,
                "avatarUrl": "/uploads/static-party-test/player-1/avatar.png",
            }
        ],
    }
    (tmp_path / "static-party-test.json").write_text(json.dumps(saved_data), encoding="utf-8")

    room = server.get_or_create_room("static-party-test")

    token = room.tokens["player-1"]
    manifest_member = server.load_party_members()[0]
    assert token.name == manifest_member.name
    assert token.avatarUrl == manifest_member.avatarUrl
    assert token.color == server.DEFAULT_TOKEN_COLOR
    assert token.x == 333
    assert token.y == 444
    assert token.radius == 88
    assert token.inScene is True


def test_room_state_uses_blank_board_when_no_campaign_boards(monkeypatch) -> None:
    monkeypatch.setattr(server, "list_boards", lambda campaign_id=None: [])

    room = server.get_or_create_room("no-board-test")
    state = server.room_state_message(room)

    assert room.board_id == "-"
    assert state["board"] == {"id": "-", "name": "-", "width": 1200, "height": 720}
    assert state["boards"] == []


def test_dm_can_load_saved_room_state_without_restart(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    room = server.get_or_create_room("manual-load-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    room.tokens["player-1"].inScene = True
    room.tokens["player-1"].x = 111
    room.tokens["player-1"].y = 222
    room.board_id = "windmill"
    room.fog.hideMode = True
    room.fog.revealedAreas.append(server.RevealedArea(x=200, y=300, radius=80))
    server.save_room_to_disk(room)

    room.tokens["player-1"].x = 900
    room.tokens["player-1"].y = 600
    room.board_id = ""
    room.fog.hideMode = False
    room.fog.revealedAreas = []

    asyncio.run(server.load_room_from_disk(room, dm))

    assert room.tokens["player-1"].x == 111
    assert room.tokens["player-1"].y == 222
    assert room.board_id == "windmill"
    assert room.fog.hideMode is True
    assert room.fog.revealedAreas == [server.RevealedArea(x=200, y=300, radius=80)]
    assert dm_socket.messages[-1]["type"] == "room_state"
    assert dm_socket.messages[-1]["board"]["id"] == "windmill"


def test_saved_large_board_token_positions_load_without_green_board_clamp(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    room = server.get_or_create_room("large-board-position-load-test")
    room.board_id = "windmill"
    room.tokens["player-1"].inScene = True
    room.tokens["player-1"].x = 2500
    room.tokens["player-1"].y = 1200
    server.save_room_to_disk(room)

    server.rooms.clear()
    loaded = server.get_or_create_room("large-board-position-load-test")

    assert loaded.board_id == "windmill"
    assert loaded.tokens["player-1"].x == 2500
    assert loaded.tokens["player-1"].y == 1200


def test_saved_large_board_fog_positions_load_without_default_board_clamp(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    room = server.get_or_create_room("large-board-fog-load-test")
    room.board_id = "windmill"
    room.fog.hideMode = True
    room.fog.brushSize = 120
    room.fog.revealedAreas = [server.RevealedArea(x=2200, y=1400, radius=120)]
    server.save_room_to_disk(room)

    server.rooms.clear()
    loaded = server.get_or_create_room("large-board-fog-load-test")

    assert loaded.board_id == "windmill"
    assert loaded.fog.hideMode is True
    assert loaded.fog.revealedAreas == [server.RevealedArea(x=2200, y=1400, radius=120)]


def test_non_dm_cannot_load_saved_room_state(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/manual-load-test/load?playerKey=player-1")

    assert response.status_code == 403


def test_only_dm_can_update_fog_state() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as player_one:
        player_one.receive_json()
        player_one.send_json({"type": "join_room", "roomId": "fog-permission-test", "playerKey": "player-1"})
        player_one.receive_json()

        player_one.send_json({"type": "set_fog_mode", "hideMode": True})
        player_one.send_json({"type": "reveal_fog", "x": 100, "y": 120, "radius": 80})

        room = server.rooms["fog-permission-test"]
        assert room.fog.hideMode is False
        assert room.fog.revealedAreas == []


def test_dm_can_update_and_save_fog_state(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as dm:
        dm.receive_json()
        dm.send_json({"type": "join_room", "roomId": "fog-save-test", "playerKey": "dm"})
        dm.receive_json()

        dm.send_json({"type": "set_fog_mode", "hideMode": True, "brushSize": 90})
        fog_mode = dm.receive_json()
        assert fog_mode["type"] == "fog_updated"
        assert fog_mode["fog"]["hideMode"] is True
        assert fog_mode["fog"]["brushSize"] == 90

        dm.send_json({"type": "reveal_fog", "x": 222, "y": 333, "radius": 90})
        revealed = dm.receive_json()
        assert revealed["type"] == "fog_updated"
        assert revealed["fog"]["revealedAreas"] == [{"x": 222, "y": 333, "radius": 90}]

        saved = client.post("/api/rooms/fog-save-test/save?playerKey=dm")
        assert saved.status_code == 200

    server.rooms.clear()

    with client.websocket_connect("/ws") as dm:
        dm.receive_json()
        dm.send_json({"type": "join_room", "roomId": "fog-save-test", "playerKey": "dm"})
        state = dm.receive_json()

    assert state["fog"]["hideMode"] is True
    assert state["fog"]["brushSize"] == 90
    assert state["fog"]["revealedAreas"] == [{"x": 222, "y": 333, "radius": 90}]


def test_reveal_fog_skips_redundant_nearby_points() -> None:
    room = server.get_or_create_room("fog-dedupe-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.fog.hideMode = True

    asyncio.run(server.reveal_fog(room, dm, {"x": 100, "y": 100, "radius": 80}))
    asyncio.run(server.reveal_fog(room, dm, {"x": 104, "y": 104, "radius": 80}))
    asyncio.run(server.reveal_fog(room, dm, {"x": 140, "y": 100, "radius": 80}))

    assert room.fog.revealedAreas == [
        server.RevealedArea(x=100, y=100, radius=80),
        server.RevealedArea(x=140, y=100, radius=80),
    ]
    assert [message["type"] for message in dm_socket.messages] == ["fog_updated", "fog_updated"]


def test_only_dm_can_switch_boards() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as player_one:
        player_one.receive_json()
        player_one.send_json({"type": "join_room", "roomId": "board-permission-test", "playerKey": "player-1"})
        player_one.receive_json()

        player_one.send_json({"type": "set_board", "boardId": "windmill"})

        room = server.rooms["board-permission-test"]
        assert room.board_id == "-"


def test_dm_can_switch_board_and_broadcast_update() -> None:
    room = server.get_or_create_room("board-switch-test")
    dm_socket = FakeSocket()
    player_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    player_one = server.Player(id="connection-2", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.players[player_one.id] = player_one

    asyncio.run(server.set_board(room, dm, "windmill"))
    dm_update = dm_socket.messages[-1]
    player_update = player_socket.messages[-1]

    assert dm_update["type"] == "board_updated"
    assert dm_update["board"]["id"] == "windmill"
    assert dm_update["board"]["width"] == 2500
    assert dm_update["board"]["height"] == 1618
    assert player_update["type"] == "board_updated"
    assert player_update["board"]["id"] == "windmill"


def test_dm_can_switch_to_blank_board() -> None:
    room = server.get_or_create_room("blank-board-switch-test")
    room.board_id = "windmill"
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.set_board(room, dm, "-"))

    assert room.board_id == "-"
    assert dm_socket.messages[-1]["type"] == "board_updated"
    assert dm_socket.messages[-1]["board"] == {"id": "-", "name": "-", "width": 1200, "height": 720}


def test_dm_switches_board_within_room_campaign() -> None:
    room = server.get_or_create_room("test-campaign-2")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.set_board(room, dm, "village"))

    assert room.board_id == "village"
    assert dm_socket.messages[-1]["type"] == "board_updated"
    assert dm_socket.messages[-1]["board"]["url"] == "/campaigns/test-campaign-2/boards/village.png"


def test_switching_boards_while_hidden_resets_fog_reveals() -> None:
    room = server.get_or_create_room("board-fog-reset-test")
    dm_socket = FakeSocket()
    player_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    player = server.Player(id="connection-2", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.players[player.id] = player
    room.fog.hideMode = True
    room.fog.revealedAreas.append(server.RevealedArea(x=100, y=120, radius=80))

    asyncio.run(server.set_board(room, dm, "windmill"))

    assert room.board_id == "windmill"
    assert room.fog.hideMode is True
    assert room.fog.revealedAreas == []
    assert [message["type"] for message in dm_socket.messages] == ["board_updated", "fog_updated"]
    assert dm_socket.messages[-1]["fog"] == {"hideMode": True, "brushSize": 120, "revealedAreas": []}
    assert [message["type"] for message in player_socket.messages] == ["board_updated", "fog_updated"]


def test_switching_boards_while_unhidden_does_not_reset_fog() -> None:
    room = server.get_or_create_room("board-fog-unhidden-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.fog.hideMode = False
    room.fog.revealedAreas.append(server.RevealedArea(x=100, y=120, radius=80))

    asyncio.run(server.set_board(room, dm, "windmill"))

    assert room.board_id == "windmill"
    assert room.fog.revealedAreas == [server.RevealedArea(x=100, y=120, radius=80)]
    assert [message["type"] for message in dm_socket.messages] == ["board_updated"]


def test_saved_room_state_loads_selected_board(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as dm:
        dm.receive_json()
        dm.send_json({"type": "join_room", "roomId": "board-save-test", "playerKey": "dm"})
        dm.receive_json()
        dm.send_json({"type": "set_board", "boardId": "windmill"})
        dm.receive_json()

        saved = client.post("/api/rooms/board-save-test/save?playerKey=dm")
        assert saved.status_code == 200

    server.rooms.clear()

    with client.websocket_connect("/ws") as dm:
        dm.receive_json()
        dm.send_json({"type": "join_room", "roomId": "board-save-test", "playerKey": "dm"})
        state = dm.receive_json()

    assert state["board"]["id"] == "windmill"


def test_only_dm_can_load_registry_asset() -> None:
    room = server.get_or_create_room("asset-permission-test")
    player_socket = FakeSocket()
    player = server.Player(id="connection-1", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[player.id] = player

    asyncio.run(server.load_asset_token(room, player, "asset", "aboleth"))

    assert all(token.kind != server.TokenKind.ASSET for token in room.tokens.values())
    assert player_socket.messages == []


def test_dm_can_load_shared_asset_tokens() -> None:
    room = server.get_or_create_room("asset-load-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.load_asset_token(room, dm, "asset", "npc1"))
    asyncio.run(server.load_asset_token(room, dm, "asset", "aboleth"))
    asyncio.run(server.load_asset_token(room, dm, "asset", "black-greatwyrm"))

    npc = room.tokens["asset-1"]
    monster = room.tokens["asset-2"]
    second_monster = room.tokens["asset-3"]
    assert npc.kind == server.TokenKind.ASSET
    assert npc.owner == "dm"
    assert npc.avatarUrl == "/shared/assets/npc1.png"
    assert monster.kind == server.TokenKind.ASSET
    assert monster.owner == "dm"
    assert monster.avatarUrl.startswith("/shared/assets/aboleth.")
    assert second_monster.kind == server.TokenKind.ASSET
    assert second_monster.owner == "dm"
    assert second_monster.avatarUrl == "/shared/assets/black-greatwyrm.png"
    assert [message["type"] for message in dm_socket.messages[-3:]] == ["token_updated", "token_updated", "token_updated"]


def test_shared_files_are_available_as_global_assets() -> None:
    assets = server.list_assets()

    aboleth = next(asset for asset in assets if asset.kind == server.TokenKind.ASSET and asset.id == "aboleth")
    assert aboleth.avatarUrl == "/shared/assets/aboleth.png"


def test_dm_loaded_asset_uses_active_board_center() -> None:
    room = server.get_or_create_room("asset-board-size-test")
    room.board_id = "windmill"
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.load_asset_token(room, dm, "asset", "aboleth"))

    monster = room.tokens["asset-1"]
    assert monster.x == 1250
    assert monster.y == 809
    assert monster.radius == 70


def test_dm_can_move_any_token() -> None:
    room = server.get_or_create_room("dm-move-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.lock_token(room, dm, "player-1"))
    asyncio.run(server.move_token(room, dm, "player-1", {"x": 600, "y": 500}))

    assert room.tokens["player-1"].x == 600
    assert room.tokens["player-1"].y == 500


def test_dm_move_can_preserve_current_radius() -> None:
    room = server.get_or_create_room("dm-move-radius-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm
    token = room.tokens["player-1"]
    token.lockedBy = "dm"

    asyncio.run(server.move_token(room, dm, "player-1", {"x": 600, "y": 500, "radius": 88}))

    assert token.radius == 88
    assert token.x == 600
    assert token.y == 500
    assert dm_socket.messages[-1]["token"]["radius"] == 88


def test_only_dm_can_clear_scene() -> None:
    room = server.get_or_create_room("clear-permission-test")
    room.tokens["player-1"].inScene = True
    player_socket = FakeSocket()
    player = server.Player(id="connection-1", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[player.id] = player

    asyncio.run(server.clear_scene(room, player))

    assert room.tokens["player-1"].inScene is True
    assert player_socket.messages == []


def test_dm_can_clear_scene_without_resetting_fog_or_board() -> None:
    room = server.get_or_create_room("clear-scene-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.board_id = "windmill"
    room.fog.hideMode = True
    room.fog.revealedAreas.append(server.RevealedArea(x=20, y=30, radius=40))
    room.tokens["player-1"].inScene = True
    room.tokens["player-1"].lockedBy = "player-1"

    asyncio.run(server.clear_scene(room, dm))

    assert all(token.inScene is False for token in room.tokens.values())
    assert all(token.lockedBy is None for token in room.tokens.values())
    assert room.board_id == "windmill"
    assert room.fog.hideMode is True
    assert room.fog.revealedAreas == [server.RevealedArea(x=20, y=30, radius=40)]
    assert dm_socket.messages[-1]["type"] == "room_state"
    assert all(token["inScene"] is False for token in dm_socket.messages[-1]["tokens"])


def test_dm_can_clear_scene_through_websocket() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as dm:
        dm.receive_json()
        dm.send_json({"type": "join_room", "roomId": "clear-scene-ws-test", "playerKey": "dm"})
        dm.receive_json()
        dm.send_json({"type": "request_token_lock", "tokenId": "player-1"})
        dm.receive_json()
        dm.send_json({"type": "set_token_scene", "tokenId": "player-1", "inScene": True, "x": 300, "y": 320})
        dm.receive_json()

        dm.send_json({"type": "clear_scene"})
        state = dm.receive_json()

    assert state["type"] == "room_state"
    assert all(token["inScene"] is False for token in state["tokens"])
    assert all("lockedBy" not in token for token in state["tokens"])


def test_dm_can_resize_token() -> None:
    room = server.get_or_create_room("resize-token-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.set_token_radius(room, dm, "player-1", 72))

    assert room.tokens["player-1"].radius == 72
    assert dm_socket.messages[-1]["type"] == "room_state"
    assert token_by_id(dm_socket.messages[-1], "player-1")["radius"] == 72


def test_dm_resize_broadcasts_radius_to_player() -> None:
    room = server.get_or_create_room("resize-broadcast-test")
    dm_socket = FakeSocket()
    player_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    player = server.Player(id="connection-2", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.players[player.id] = player

    asyncio.run(server.set_token_radius(room, dm, "player-1", 72))

    assert dm_socket.messages[-2]["type"] == "token_updated"
    assert dm_socket.messages[-2]["token"]["radius"] == 72
    assert player_socket.messages[-2]["type"] == "token_updated"
    assert player_socket.messages[-2]["token"]["radius"] == 72
    assert token_by_id(dm_socket.messages[-1], "player-1")["radius"] == 72
    assert token_by_id(player_socket.messages[-1], "player-1")["radius"] == 72


def test_dm_resize_visible_to_player_through_websocket() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as dm, client.websocket_connect("/ws") as player:
        dm.receive_json()
        player.receive_json()
        dm.send_json({"type": "join_room", "roomId": "resize-visible-test", "playerKey": "dm"})
        dm.receive_json()
        player.send_json({"type": "join_room", "roomId": "resize-visible-test", "playerKey": "player-1"})
        player.receive_json()
        dm.receive_json()

        dm.send_json({"type": "request_token_lock", "tokenId": "player-1"})
        dm.receive_json()
        player.receive_json()
        dm.send_json({"type": "set_token_scene", "tokenId": "player-1", "inScene": True, "x": 300, "y": 320})
        dm.receive_json()
        player.receive_json()

        dm.send_json({"type": "set_token_radius", "tokenId": "player-1", "radius": 96})
        dm_resized = dm.receive_json()
        player_resized = player.receive_json()
        # Resize publishes both a token update and the authoritative room state.
        # Keep both connections open until the second broadcast reaches each client.
        for socket in (dm, player):
            state = socket.receive_json()
            assert state["type"] == "room_state"
            assert token_by_id(state, "player-1")["radius"] == 96

    assert dm_resized["type"] == "token_updated"
    assert dm_resized["token"]["radius"] == 96
    assert player_resized["type"] == "token_updated"
    assert player_resized["token"]["radius"] == 96


def test_dm_http_resize_visible_to_player_websocket() -> None:
    client = TestClient(server.app)

    with client.websocket_connect("/ws") as player:
        player.receive_json()
        player.send_json({"type": "join_room", "roomId": "http-resize-visible-test", "playerKey": "player-1"})
        player.receive_json()

        response = client.post("/api/rooms/http-resize-visible-test/tokens/player-1/radius?playerKey=dm&radius=104")
        player_resized = player.receive_json()

    assert response.status_code == 200
    assert response.json()["token"]["radius"] == 104
    assert player_resized["type"] == "token_updated"
    assert player_resized["token"]["radius"] == 104


def test_dm_http_resize_is_saved(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/http-resize-save-test/tokens/player-1/radius?playerKey=dm&radius=104")
    saved = client.post("/api/rooms/http-resize-save-test/save?playerKey=dm")

    saved_data = json.loads((tmp_path / "http-resize-save-test.json").read_text(encoding="utf-8"))
    saved_player_one = next(token for token in saved_data["tokens"] if token["id"] == "player-1")
    assert response.status_code == 200
    assert saved.status_code == 200
    assert saved_player_one["radius"] == 104


def test_room_state_endpoint_includes_resized_radius() -> None:
    client = TestClient(server.app)

    resized = client.post("/api/rooms/state-radius-test/tokens/player-1/radius?playerKey=dm&radius=104")
    state = client.get("/api/rooms/state-radius-test/state")

    assert resized.status_code == 200
    assert state.status_code == 200
    assert token_by_id(state.json(), "player-1")["radius"] == 104


def test_non_dm_cannot_resize_token() -> None:
    room = server.get_or_create_room("resize-permission-test")
    player_socket = FakeSocket()
    player = server.Player(id="connection-1", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[player.id] = player

    asyncio.run(server.set_token_radius(room, player, "player-1", 72))

    assert room.tokens["player-1"].radius == 70
    assert player_socket.messages == []


def test_http_resize_rejects_missing_token() -> None:
    client = TestClient(server.app)

    response = client.post("/api/rooms/resize-missing-test/tokens/not-a-token/radius?playerKey=dm&radius=72")

    assert response.status_code == 404
    assert response.json()["detail"] == "Token resize failed"


def test_resize_token_clamps_position_to_active_board() -> None:
    room = server.get_or_create_room("resize-clamp-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm
    token = room.tokens["player-1"]
    token.x = 1195
    token.y = 715

    asyncio.run(server.set_token_radius(room, dm, "player-1", 80))

    assert token.radius == 80
    assert token.x == 1120
    assert token.y == 640


def test_dm_can_resize_token_above_old_fixed_limit_on_large_board() -> None:
    room = server.get_or_create_room("resize-large-board-test")
    room.board_id = "windmill"
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.set_token_radius(room, dm, "player-1", 320))

    assert room.tokens["player-1"].radius == 320
    assert token_by_id(dm_socket.messages[-1], "player-1")["radius"] == 320


def test_non_dm_cannot_delete_tokens() -> None:
    room = server.get_or_create_room("delete-permission-test")
    player_socket = FakeSocket()
    player = server.Player(id="connection-1", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[player.id] = player

    asyncio.run(server.delete_token(room, player, "player-1"))

    assert "player-1" in room.tokens
    assert player_socket.messages == []


def test_dm_cannot_delete_party_characters() -> None:
    room = server.get_or_create_room("delete-character-test")
    dm_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[dm.id] = dm

    asyncio.run(server.delete_token(room, dm, "player-1"))

    assert "player-1" in room.tokens
    assert dm_socket.messages == []


def test_dm_can_delete_loaded_asset() -> None:
    room = server.get_or_create_room("delete-asset-test")
    dm_socket = FakeSocket()
    player_socket = FakeSocket()
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    player = server.Player(id="connection-2", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)
    room.players[dm.id] = dm
    room.players[player.id] = player

    asyncio.run(server.load_asset_token(room, dm, "asset", "aboleth"))
    asyncio.run(server.delete_token(room, dm, "asset-1"))

    assert "asset-1" not in room.tokens
    assert dm_socket.messages[-1] == {"type": "token_deleted", "tokenId": "asset-1"}
    assert player_socket.messages[-1] == {"type": "token_deleted", "tokenId": "asset-1"}


def test_sheet_endpoint_returns_party_sheets_for_player(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "sheet-player-test",
        PartyMemberConfig(
            id="player-1",
            name="Marina",
            maxHp=31,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                race="Human",
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=7)],
                attacks=[
                    AttackAction(
                        id="longsword",
                        name="Longsword",
                        ability=AbilityType.STRENGTH,
                        damageDiceCount=1,
                        damageDiceType=DiceType.D8,
                    )
                ],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Edward"),
        PartyMemberConfig(id="player-3", name="Hal"),
        PartyMemberConfig(id="player-4", name="Valarie"),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.get("/api/rooms/sheet-player-test/sheet?playerKey=Marina")

    assert response.status_code == 200
    body = response.json()
    assert body["type"] == "sheet_state"
    assert body["playerKey"] == "player-1"
    assert [sheet["id"] for sheet in body["sheets"]] == ["player-1", "player-2", "player-3", "player-4"]
    marina = body["sheets"][0]
    assert marina["name"] == "Marina"
    assert marina["hp"]["current"] == marina["hp"]["max"]
    assert marina["characterClass"] == {"name": "fighter", "nameLabel": "Fighter", "level": 7}
    assert marina["race"] == "Human"
    assert marina["resources"][0]["id"] == "secondWind"
    assert any(resource["id"] == "actionSurge" for resource in marina["resources"])
    assert set(marina["abilityScores"]) == {"strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"}
    assert marina["attacks"][0]["id"] == "longsword"
    assert marina["attacks"][0]["damageDie"] == "1d8"
    assert body["pendingRolls"] == []
    assert body["rollHistory"] == []


def test_durable_hit_die_action_and_death_save_endpoint(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "durable-action-test",
        PartyMemberConfig(
            id="player-1",
            name="Fighter",
            maxHp=40,
            abilityScores=AbilityScores(14, 10, 14, 10, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.FIGHTER, 4)],
                feats=[general_feat_feature(enum_key(GeneralFeatType.DURABLE))],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("durable-action-test")
    room.hit_points["player-1"] = 20
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda _minimum, _maximum: 5)

    used = client.post(
        "/api/rooms/durable-action-test/sheet/player-1/abilities/durable/rolls/hitDieD10?playerKey=player-1"
    )
    assert used.status_code == 200
    sheet = client.get("/api/rooms/durable-action-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    assert sheet["hp"]["current"] == 25
    assert next(resource for resource in sheet["resources"] if resource["id"] == "hitDieD10")["currentUses"] == 3

    living = client.post("/api/rooms/durable-action-test/sheet/player-1/rolls/death-saving-throw?playerKey=player-1")
    assert living.status_code == 409
    room.hit_points["player-1"] = 0
    death_save = client.post("/api/rooms/durable-action-test/sheet/player-1/rolls/death-saving-throw?playerKey=player-1")
    assert death_save.status_code == 200
    assert death_save.json()["roll"]["die"] == "2d20kh1"
    assert death_save.json()["roll"]["dice"] == [5, 5]


def test_dm_sheet_endpoint_includes_loaded_asset_sheets() -> None:
    client = TestClient(server.app)
    room = server.get_or_create_room("sheet-dm-test")
    dm = server.Player(id="connection-1", name="DM", player_key="dm", websocket=FakeSocket(), room_id=room.id)
    asyncio.run(server.load_asset_token(room, dm, "asset", "aboleth"))

    dm_response = client.get("/api/rooms/sheet-dm-test/sheet?playerKey=dm")
    player_response = client.get("/api/rooms/sheet-dm-test/sheet?playerKey=player-1")

    assert dm_response.status_code == 200
    assert any(sheet["id"] == "asset-1" and sheet["name"] == "Aboleth" for sheet in dm_response.json()["sheets"])
    assert all(sheet["kind"] == "character" for sheet in player_response.json()["sheets"])


def test_sheet_roll_permissions_and_payload(tmp_path, monkeypatch) -> None:
    longsword = AttackAction("longsword", "Longsword", AbilityType.STRENGTH, 1, DiceType.D8, damageType=DamageType.SLASHING)
    write_party_campaign(
        tmp_path,
        "sheet-roll-test",
        PartyMemberConfig(
            id="player-1",
            name="Player 1",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Player 2",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 12)
    client = TestClient(server.app)
    room = server.get_or_create_room("sheet-roll-test")
    dm_socket = FakeSocket()
    player_socket = FakeSocket()
    room.players["connection-1"] = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players["connection-2"] = server.Player(id="connection-2", name="Player 1", player_key="player-1", websocket=player_socket, room_id=room.id)

    own_roll = client.post("/api/rooms/sheet-roll-test/sheet/player-1/rolls/attack?playerKey=player-1")
    forbidden = client.post("/api/rooms/sheet-roll-test/sheet/player-2/rolls/attack?playerKey=player-1")
    dm_roll = client.post("/api/rooms/sheet-roll-test/sheet/player-2/rolls/attack?playerKey=dm")

    assert own_roll.status_code == 200
    own_roll_body = own_roll.json()["roll"]
    assert own_roll_body["sheetId"] == "player-1"
    assert own_roll_body["resolution"] == "attackVsArmorClass"
    assert own_roll_body["source"] == {
        "section": "attacks",
        "sectionLabel": "Attacks",
        "sourceId": "longsword",
        "actionId": "attackVsArmorClass",
    }
    assert own_roll_body["sourceLabel"] == "Longsword"
    assert own_roll_body["label"] == "Longsword"
    assert "iconUrl" not in own_roll_body
    assert own_roll_body["dice"] == [12]
    assert own_roll_body["die"] == "d20"
    assert own_roll_body["total"] == 12 + own_roll_body["modifier"]
    assert own_roll_body["damageComponents"][0]["damageType"] == "slashing"
    assert forbidden.status_code == 403
    assert dm_roll.status_code == 200
    assert dm_roll.json()["roll"]["roller"] == "dm"
    assert dm_socket.messages[0]["type"] == "roll_created"
    assert dm_socket.messages[0]["roll"] == own_roll_body
    assert dm_socket.messages[0]["logEntry"]["roll"] == own_roll_body
    assert player_socket.messages[0] == dm_socket.messages[0]


def test_sheet_roll_logs_and_pending_rolls_are_room_visible_to_everyone(tmp_path, monkeypatch) -> None:
    longsword = AttackAction("longsword", "Longsword", AbilityType.STRENGTH, 1, DiceType.D8, damageType=DamageType.SLASHING)
    write_party_campaign(
        tmp_path,
        "shared-log-test",
        PartyMemberConfig(
            id="player-1",
            name="Player 1",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Player 2",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Player 3",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 12)
    client = TestClient(server.app)

    player_roll = client.post("/api/rooms/shared-log-test/sheet/player-1/rolls/saving-throw?playerKey=player-1&ability=strength")
    dm_roll = client.post("/api/rooms/shared-log-test/sheet/player-2/rolls/attack?playerKey=dm")

    dm_state = client.get("/api/rooms/shared-log-test/sheet?playerKey=dm").json()
    player_state = client.get("/api/rooms/shared-log-test/sheet?playerKey=player-3").json()

    assert player_roll.status_code == 200
    assert dm_roll.status_code == 200
    assert [entry["roll"]["id"] for entry in player_state["rollHistory"]] == [entry["roll"]["id"] for entry in dm_state["rollHistory"]]
    assert [roll["id"] for roll in player_state["pendingRolls"]] == [roll["id"] for roll in dm_state["pendingRolls"]]
    assert player_roll.json()["roll"]["id"] in [entry["roll"]["id"] for entry in dm_state["rollHistory"]]
    assert dm_roll.json()["roll"]["id"] in [entry["roll"]["id"] for entry in player_state["rollHistory"]]


def test_resolved_attack_log_contains_target_condition_roll_breakdown(tmp_path, monkeypatch) -> None:
    longsword = AttackAction("longsword", "Longsword", AbilityType.STRENGTH, 1, DiceType.D8, damageType=DamageType.SLASHING)
    rolls = iter([15, 5, 5])
    write_party_campaign(
        tmp_path,
        "resolved-roll-breakdown-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], conditions=[ConditionType.INVISIBLE]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    attack = client.post("/api/rooms/resolved-roll-breakdown-test/sheet/player-1/rolls/attack?playerKey=player-1")
    resolution = client.post(
        f"/api/rooms/resolved-roll-breakdown-test/rolls/{attack.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    log_entry = client.get("/api/rooms/resolved-roll-breakdown-test/sheet?playerKey=dm").json()["rollHistory"][-1]

    assert attack.status_code == 200
    assert resolution.status_code == 200
    assert "disadvantageConditions" not in log_entry["roll"]
    assert log_entry["resolution"]["roll"]["die"] == "2d20kl1"
    assert log_entry["resolution"]["roll"]["disadvantageConditions"] == ["invisible"]
    assert log_entry["resolution"]["roll"]["disadvantageConditionsLabel"] == ["Invisible"]


def choose_inspiration(client, response, player="player-1", index=0):
    assert response.status_code == 200, response.text
    data = response.json()
    choice = data["inspiration"]
    params = {"playerKey": player}
    if index is not None:
        params["dieIndex"] = index
    return client.post(f"/api/rooms/{data['roomId']}/inspiration/{choice['id']}", params=params)


@pytest.mark.parametrize(
    ("dice", "expected_attack_die", "expected_damage_die"),
    [([1, 4, 15], 15, 4), ([15, 1, 6], 15, 6)],
)
def test_post_roll_inspiration_rerolls_one_eligible_die_and_spends_once(
    tmp_path, monkeypatch, dice, expected_attack_die, expected_damage_die,
) -> None:
    attack = AttackAction("longsword", "Longsword", AbilityType.STRENGTH, 1, DiceType.D8, damageType=DamageType.SLASHING)
    write_party_campaign(
        tmp_path,
        "prepared-inspiration-test",
        PartyMemberConfig(
            id="player-1", name="Attacker", maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                attacks=[attack],
                resources=[ResourceTracker(
                    enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                    1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
                )],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Target", maxHp=20, sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)])),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolled_dice = iter(dice)
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: next(rolled_dice))
    client = TestClient(server.app)
    resource_key = enum_key(ResourceId.HEROIC_INSPIRATION)

    armed = client.post(
        f"/api/rooms/prepared-inspiration-test/sheet/player-1/resources/{resource_key}/prepare?playerKey=player-1&prepared=true"
    )
    assert armed.status_code == 400
    offer = client.post("/api/rooms/prepared-inspiration-test/sheet/player-1/rolls/attack?playerKey=player-1")
    assert [option["value"] for option in offer.json()["inspiration"]["dice"]] == dice[:2]
    created = choose_inspiration(client, offer, index=dice.index(1))
    assert created.status_code == 200

    resolved = client.post(
        f"/api/rooms/prepared-inspiration-test/rolls/{created.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    assert resolved.status_code == 200
    result = resolved.json()["resolution"]
    assert result["roll"]["dice"] == [expected_attack_die]
    assert result["roll"]["damageComponents"][0]["dice"] == [expected_damage_die]
    assert result["targetHp"]["current"] == 20 - expected_damage_die - 3
    spent = [item for item in result["roll"]["resourcesSpent"] if item["resource"] == resource_key]
    assert len(spent) == 1 and spent[0]["current"] == 0
    resources = client.get("/api/rooms/prepared-inspiration-test/sheet/player-1?playerKey=player-1").json()["sheet"]["resources"]
    assert next(item for item in resources if item["resource"] == resource_key)["currentUses"] == 0


def test_post_roll_inspiration_uses_declared_check_dc(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "prepared-check-test",
        PartyMemberConfig(
            id="player-1", name="Checker", maxHp=12,
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)],
                resources=[ResourceTracker(
                    enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                    1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
                )],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    dice = iter([2, 18])
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: next(dice))
    client = TestClient(server.app)
    resource_key = enum_key(ResourceId.HEROIC_INSPIRATION)

    result = client.post("/api/rooms/prepared-check-test/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=strength&difficultyClass=15")

    result = choose_inspiration(client, result)
    assert result.status_code == 200
    assert result.json()["roll"]["dice"] == [18]
    assert result.json()["roll"]["dieReplacements"][0]["original"] == 2
    assert result.json()["roll"]["resourcesSpent"][-1]["current"] == 0
    assert client.get("/api/rooms/prepared-check-test/sheet?playerKey=dm").json()["rollHistory"][-1]["roll"]["dieReplacements"][0]["replacement"] == 18


def test_post_roll_inspiration_without_check_dc_does_not_spend(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path, "inspired-unknown-dc-test",
        PartyMemberConfig(
            id="player-1", name="Checker", maxHp=12,
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)],
                resources=[ResourceTracker(
                    enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                    1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
                )],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: 1)
    client = TestClient(server.app)
    resource_key = enum_key(ResourceId.HEROIC_INSPIRATION)

    result = client.post("/api/rooms/inspired-unknown-dc-test/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=strength")

    result = choose_inspiration(client, result, index=None)
    assert result.status_code == 200
    assert result.json()["roll"]["dice"] == [1]
    assert result.json()["roll"].get("dieReplacements") is None
    sheet = client.get("/api/rooms/inspired-unknown-dc-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    assert next(item for item in sheet["resources"] if item["resource"] == resource_key)["currentUses"] == 1


def test_post_roll_inspiration_rerolls_failed_death_save(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path, "inspired-death-save-test",
        PartyMemberConfig(
            id="player-1", name="Downed", maxHp=12,
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                resources=[ResourceTracker(
                    enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                    1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
                )],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    dice = iter([2, 16])
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: next(dice))
    client = TestClient(server.app)
    room = server.get_or_create_room("inspired-death-save-test")
    room.hit_points["player-1"] = 0
    resource_key = enum_key(ResourceId.HEROIC_INSPIRATION)

    result = client.post("/api/rooms/inspired-death-save-test/sheet/player-1/rolls/death-saving-throw?playerKey=player-1")

    result = choose_inspiration(client, result)
    assert result.status_code == 200
    assert result.json()["roll"]["dice"] == [16]
    assert result.json()["roll"]["dieReplacements"][0]["original"] == 2
    assert result.json()["roll"]["resourcesSpent"][-1]["current"] == 0


def test_post_roll_inspiration_rerolls_target_owned_spell_save(tmp_path, monkeypatch) -> None:
    tasha = wizard_spell_entry(SpellId.TASHA_S_HIDEOUS_LAUGHTER)
    assert tasha is not None
    write_party_campaign(
        tmp_path,
        "inspired-spell-save-test",
        PartyMemberConfig(
            id="player-1", name="Caster", maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[tasha]),
        ),
        PartyMemberConfig(
            id="player-2", name="Target", maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                resources=[ResourceTracker(
                    enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                    1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
                )],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    dice = iter([1, 20])
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: next(dice))
    client = TestClient(server.app)
    resource_key = enum_key(ResourceId.HEROIC_INSPIRATION)

    effect = client.post("/api/rooms/inspired-spell-save-test/sheet/player-1/spells/tashaSHideousLaughter/rolls/effect?playerKey=player-1")
    resolved = client.post(f"/api/rooms/inspired-spell-save-test/rolls/{effect.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2")

    resolved = choose_inspiration(client, resolved, "player-2")
    assert resolved.status_code == 200
    resolution = resolved.json()["resolution"]
    assert resolution["responseRolls"][0]["dieReplacements"][0]["replacement"] == 20
    assert resolution["roll"]["resourcesSpent"][-1]["ownerSheetId"] == "player-2"
    assert resolution["targetConditions"] == []
    target = client.get("/api/rooms/inspired-spell-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    assert next(item for item in target["resources"] if item["resource"] == resource_key)["currentUses"] == 0


def test_ad_hoc_dice_roll_is_logged_for_everyone(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: maximum)

    response = client.post("/api/rooms/ad-hoc-dice-test/dice?playerKey=player-1&dice=d8&count=3")
    invalid = client.post("/api/rooms/ad-hoc-dice-test/dice?playerKey=player-1&dice=d100&count=1")
    dm_state = client.get("/api/rooms/ad-hoc-dice-test/sheet?playerKey=dm").json()
    player_state = client.get("/api/rooms/ad-hoc-dice-test/sheet?playerKey=player-2").json()

    assert response.status_code == 200
    assert response.json()["roll"]["source"]["section"] == "diceRoller"
    assert response.json()["roll"]["label"] == "3d8"
    assert response.json()["roll"]["dice"] == [8, 8, 8]
    assert response.json()["roll"]["total"] == 24
    assert response.json()["logEntry"]["roll"]["id"] == response.json()["roll"]["id"]
    assert invalid.status_code == 400
    assert invalid.json()["detail"] == "Invalid dice type"
    assert dm_state["pendingRolls"] == []
    assert player_state["rollHistory"] == dm_state["rollHistory"]
    assert response.json()["roll"]["id"] in [entry["roll"]["id"] for entry in dm_state["rollHistory"]]


def test_untrained_armor_blocks_spells_without_spending_a_slot(tmp_path, monkeypatch) -> None:
    burning_hands = wizard_spell_entry(SpellId.BURNING_HANDS)
    assert burning_hands is not None
    write_party_campaign(
        tmp_path,
        "untrained-armor-spell-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=20,
            abilityScores=AbilityScores(8, 14, 12, 16, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.WIZARD, 4)],
                equipment=[EquipmentItem(
                    id="leather", name="Leather Armor", itemType=EquipmentType.ARMOR,
                    slot=EquipmentSlot.ARMOR, armorCategory=ArmorCategory.LIGHT, armorClass=11,
                )],
                spells=[burning_hands],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    url = "/api/rooms/untrained-armor-spell-test/sheet/player-1"
    before = client.get(f"{url}?playerKey=player-1").json()["sheet"]

    blocked = client.post(f"{url}/spells/burningHands/rolls/damage?playerKey=player-1")
    after = client.get(f"{url}?playerKey=player-1").json()["sheet"]
    blocked_entry = server.rooms["untrained-armor-spell-test"].roll_history[-1]

    assert blocked.status_code == 409
    assert blocked.json()["detail"] == "Untrained armor prevents spellcasting"
    assert blocked_entry.entryType == RollLogEntryType.ROLL_BLOCKED
    assert blocked_entry.roll.label == "Spell Cast blocked: Untrained armor prevents spellcasting"
    assert {resource["resource"]: resource["currentUses"] for resource in before["resources"]} == {
        resource["resource"]: resource["currentUses"] for resource in after["resources"]
    }


def test_player_can_roll_fire_bolt_spell_attack_and_scaled_damage(tmp_path, monkeypatch) -> None:
    fire_bolt = spell_entry(SpellId.FIRE_BOLT)
    burning_hands = wizard_spell_entry(SpellId.BURNING_HANDS)
    assert fire_bolt is not None
    assert burning_hands is not None
    write_party_campaign(
        tmp_path,
        "spell-roll-test",
        PartyMemberConfig(
            id="player-1",
            name="Evoker",
            maxHp=44,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[fire_bolt, burning_hands]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Dodger",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=5)], savingThrowProficiencies=[AbilityType.DEXTERITY]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 4 if maximum in (6, 10) else 12)
    client = TestClient(server.app)

    attack = client.post("/api/rooms/spell-roll-test/sheet/player-1/spells/fireBolt/rolls/attack?playerKey=player-1")
    damage = client.post("/api/rooms/spell-roll-test/sheet/player-1/spells/fireBolt/rolls/damage?playerKey=player-1")
    burning_hands_damage = client.post("/api/rooms/spell-roll-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1&spellSlotLevel=3")
    unavailable_slot = client.post("/api/rooms/spell-roll-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1&spellSlotLevel=4")
    too_low_slot = client.post("/api/rooms/spell-roll-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1&spellSlotLevel=0")
    missing_spell = client.post("/api/rooms/spell-roll-test/sheet/player-1/spells/missing/rolls/damage?playerKey=player-1")

    assert attack.status_code == 200
    assert damage.status_code == 200
    assert burning_hands_damage.status_code == 200
    assert unavailable_slot.status_code == 400
    assert too_low_slot.status_code == 400
    assert missing_spell.status_code == 404
    attack_roll = attack.json()["roll"]
    damage_roll = damage.json()["roll"]
    assert attack_roll["source"] == {
        "section": "spells",
        "sectionLabel": "Spells",
        "sourceId": "fireBolt",
        "actionId": "attackVsArmorClass",
    }
    assert attack_roll["label"] == "Spell Attack"
    assert attack_roll["modifier"] == 7
    assert attack_roll["total"] == 19
    assert attack_roll["damageType"] == "fire"
    assert damage_roll["source"] == {
        "section": "spells",
        "sectionLabel": "Spells",
        "sourceId": "fireBolt",
        "actionId": "damage-0",
    }
    assert damage_roll["label"] == "Fire Bolt"
    assert damage_roll["die"] == "d20"
    assert damage_roll["damageComponents"][0]["die"] == "2d10"
    assert damage_roll["damageComponents"][0]["total"] == 8
    assert damage_roll["damageType"] == "fire"
    burning_hands_roll = burning_hands_damage.json()["roll"]
    assert burning_hands_roll["source"]["sourceId"] == "burningHands"
    assert burning_hands_roll["source"]["actionId"] == "damage-0-slot-3"
    assert burning_hands_roll["die"] == "5d6"
    assert burning_hands_roll["total"] == 20
    assert burning_hands_roll["damageType"] == "fire"
    assert burning_hands_roll["damageSavingThrow"] == "dexterity"
    assert burning_hands_roll["damageSaveDc"] == 15
    assert burning_hands_roll["damageSaveOutcome"] == "halfDamage"
    assert burning_hands_roll["resourcesSpent"] == [{
        "resource": "thirdLevelSpellSlots",
        "resourceLabel": "Third Level Spell Slots",
        "label": "Third Level Spell Slots",
        "current": 1,
        "maximum": 2,
    }]

    resolution = client.post(f"/api/rooms/spell-roll-test/rolls/{burning_hands_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    dodger = client.get("/api/rooms/spell-roll-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    resolution_body = resolution.json()["resolution"]

    assert resolution.status_code == 200
    assert dodger["hp"] == {"current": 20, "max": 30, "temporary": 0}
    assert "passes DC 15 Dexterity save for half damage" in resolution_body["outcome"]
    assert resolution_body["responseRolls"][0]["label"] == "Dexterity Save"
    assert resolution_body["responseRolls"][0]["total"] == 18


def test_effect_spell_can_consume_selected_higher_level_slot(tmp_path, monkeypatch) -> None:
    mage_armor = wizard_spell_entry(SpellId.MAGE_ARMOR)
    assert mage_armor is not None
    write_party_campaign(
        tmp_path,
        "effect-spell-slot-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=24,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[mage_armor]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    before = client.get("/api/rooms/effect-spell-slot-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    response = client.post(
        "/api/rooms/effect-spell-slot-test/sheet/player-1/spells/mageArmor/rolls/effect"
        "?playerKey=player-1&spellSlotLevel=3"
    )
    after = client.get("/api/rooms/effect-spell-slot-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    before_resources = {resource["resource"]: resource["currentUses"] for resource in before["resources"] if "resource" in resource}
    after_resources = {resource["resource"]: resource["currentUses"] for resource in after["resources"] if "resource" in resource}

    assert response.status_code == 200
    assert response.json()["roll"]["resourcesSpent"][0]["resource"] == "thirdLevelSpellSlots"
    assert after_resources["firstLevelSpellSlots"] == before_resources["firstLevelSpellSlots"]
    assert after_resources["thirdLevelSpellSlots"] == before_resources["thirdLevelSpellSlots"] - 1


def test_spell_damage_resolves_save_and_damage_as_one_action(tmp_path, monkeypatch) -> None:
    burning_hands = wizard_spell_entry(SpellId.BURNING_HANDS)
    assert burning_hands is not None
    write_party_campaign(
        tmp_path,
        "staged-spell-save-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=10, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[burning_hands]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Dodger",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=12, intelligence=10, wisdom=10, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 16 if maximum == 20 else 4)
    client = TestClient(server.app)

    damage = client.post("/api/rooms/staged-spell-save-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1")
    damage_resolution = client.post(f"/api/rooms/staged-spell-save-test/rolls/{damage.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    dodger = client.get("/api/rooms/staged-spell-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert damage.status_code == 200
    assert "damageSaveSucceeded" not in damage.json()["roll"]
    assert damage_resolution.status_code == 200
    assert "passes DC 15 Dexterity save for half damage" in damage_resolution.json()["resolution"]["outcome"]
    assert damage_resolution.json()["resolution"]["responseRolls"][0]["label"] == "Dexterity Save"
    assert dodger["hp"]["current"] == 24


def test_indomitable_prompts_on_failed_damage_save_and_can_reroll(tmp_path, monkeypatch) -> None:
    harm = spell_entry(SpellId.HARM)
    assert harm is not None
    write_party_campaign(
        tmp_path,
        "indomitable-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=11)], spells=[harm]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Fighter",
            maxHp=60,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=9)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 2)
    rolls = iter([1, 20])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls) if maximum == 20 else 2)
    client = TestClient(server.app)

    damage_roll = client.post("/api/rooms/indomitable-interceptor-test/sheet/player-1/spells/harm/rolls/damage?playerKey=player-1").json()["roll"]
    prompt_response = client.post(f"/api/rooms/indomitable-interceptor-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    prompt = prompt_response.json()["prompt"]
    final_response = client.post(f"/api/rooms/indomitable-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true")
    fighter = client.get("/api/rooms/indomitable-interceptor-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert prompt["label"] == "Indomitable"
    assert final_response.status_code == 200
    assert "uses Indomitable" in final_response.json()["resolution"]["outcome"]
    assert "rerolls with Indomitable and passes" in final_response.json()["resolution"]["outcome"]
    assert fighter["resources"][2]["id"] == "indomitable"
    assert fighter["resources"][2]["currentUses"] == 0
    assert prompt["interaction"]["resourceCosts"][0]["resource"] == "indomitable"
    assert any(
        entry.roll.label == "Resources spent: Indomitable 0/1"
        for entry in server.rooms["indomitable-interceptor-test"].roll_history
    )


def test_resolution_prompt_can_only_be_claimed_once(tmp_path, monkeypatch) -> None:
    harm = spell_entry(SpellId.HARM)
    assert harm is not None
    write_party_campaign(
        tmp_path,
        "resolution-prompt-race-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=11)], spells=[harm]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Fighter",
            maxHp=60,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=13)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 2)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1 if maximum == 20 else 2)
    client = TestClient(server.app)

    damage_roll = client.post(
        "/api/rooms/resolution-prompt-race-test/sheet/player-1/spells/harm/rolls/damage?playerKey=player-1"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/resolution-prompt-race-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]

    async def yielding_broadcast(_room) -> None:
        await asyncio.sleep(0)

    monkeypatch.setattr(server, "broadcast_room_state", yielding_broadcast)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 20 if maximum == 20 else 2)

    async def respond_twice():
        return await asyncio.gather(
            server.respond_to_resolution_prompt(
                "resolution-prompt-race-test", prompt["id"], "player-2", True
            ),
            server.respond_to_resolution_prompt(
                "resolution-prompt-race-test", prompt["id"], "player-2", True
            ),
            return_exceptions=True,
        )

    responses = asyncio.run(respond_twice())
    failures = [response for response in responses if isinstance(response, HTTPException)]
    fighter = client.get(
        "/api/rooms/resolution-prompt-race-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]
    indomitable = next(resource for resource in fighter["resources"] if resource["id"] == "indomitable")

    assert len(failures) == 1
    assert failures[0].status_code in {404, 409}
    assert indomitable["currentUses"] == 1


def test_mage_slayer_prompts_on_failed_spell_int_wis_cha_save(tmp_path, monkeypatch) -> None:
    synaptic_static = spell_entry(SpellId.SYNAPTIC_STATIC)
    mage_slayer = general_feat_feature(enum_key(GeneralFeatType.MAGE_SLAYER))
    assert synaptic_static is not None
    assert mage_slayer is not None
    write_party_campaign(
        tmp_path,
        "mage-slayer-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=50,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=9)], spells=[synaptic_static]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Slayer",
            maxHp=50,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=8, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=4)], feats=[mage_slayer]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 3)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    client = TestClient(server.app)

    damage_roll = client.post("/api/rooms/mage-slayer-interceptor-test/sheet/player-1/spells/synapticStatic/rolls/damage?playerKey=player-1").json()["roll"]
    prompt_response = client.post(f"/api/rooms/mage-slayer-interceptor-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    prompt = prompt_response.json()["prompt"]
    final_response = client.post(f"/api/rooms/mage-slayer-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=dm&use=true")
    slayer = client.get("/api/rooms/mage-slayer-interceptor-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert prompt["label"] == "Mage Slayer"
    assert "turns the failed save into a success" in final_response.json()["resolution"]["outcome"]
    assert "muddled" not in slayer["conditions"]
    assert next(resource for resource in slayer["resources"] if resource["id"] == "mageSlayer")["currentUses"] == 0


def test_mage_slayer_intercepts_failed_condition_spell_save(tmp_path, monkeypatch) -> None:
    tasha = wizard_spell_entry(SpellId.TASHA_S_HIDEOUS_LAUGHTER)
    mage_slayer = general_feat_feature(enum_key(GeneralFeatType.MAGE_SLAYER))
    assert tasha is not None
    assert mage_slayer is not None
    write_party_campaign(
        tmp_path,
        "mage-slayer-condition-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[tasha]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Slayer",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=14, intelligence=10, wisdom=8, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=4)], feats=[mage_slayer]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    client = TestClient(server.app)

    effect_roll = client.post("/api/rooms/mage-slayer-condition-interceptor-test/sheet/player-1/spells/tashaSHideousLaughter/rolls/effect?playerKey=player-1").json()["roll"]
    prompt_response = client.post(f"/api/rooms/mage-slayer-condition-interceptor-test/rolls/{effect_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    prompt = prompt_response.json()["prompt"]
    final_response = client.post(f"/api/rooms/mage-slayer-condition-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true")
    slayer = client.get("/api/rooms/mage-slayer-condition-interceptor-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert prompt["label"] == "Mage Slayer"
    assert "failed a DC 15 Wisdom save" in prompt["description"]
    assert "turns the failed save into a success" in final_response.json()["resolution"]["outcome"]
    assert slayer["conditions"] == []


def test_counterspell_prompt_can_cancel_spell_resolution(tmp_path, monkeypatch) -> None:
    fireball = spell_entry(SpellId.FIREBALL)
    counterspell = spell_entry(SpellId.COUNTERSPELL)
    assert fireball is not None
    assert counterspell is not None
    write_party_campaign(
        tmp_path,
        "counterspell-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Evoker",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[fireball]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Abjurer",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[counterspell]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 4)
    client = TestClient(server.app)

    base = "/api/rooms/counterspell-interceptor-test"
    declared = client.post(base + "/sheet/player-1/spells/fireball/rolls/damage?playerKey=player-1")
    assert declared.json()["awaitingReaction"]
    prompt = client.get(base + "/sheet?playerKey=player-2").json()["pendingResolutionPrompts"][0]
    final_response = client.post(f"{base}/resolution-prompts/{prompt['id']}/respond?playerKey=dm&use=true&choice={prompt['interruptSlots'][0]['id']}")
    target = client.get("/api/rooms/counterspell-interceptor-test/sheet/player-3?playerKey=player-3").json()["sheet"]

    assert prompt["label"] == "Counterspell"
    assert "counters Fireball" in final_response.json()["resolution"]["outcome"]
    assert target["hp"]["current"] == 40


def test_uncanny_dodge_prompts_before_attack_damage_and_halves_it(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "uncanny-dodge-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Fighter",
            maxHp=40,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Rogue",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=18, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 8)
    client = TestClient(server.app)

    damage_roll = client.post("/api/rooms/uncanny-dodge-interceptor-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=longsword").json()["roll"]
    prompt_response = client.post(f"/api/rooms/uncanny-dodge-interceptor-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    prompt = prompt_response.json()["prompt"]
    final_response = client.post(f"/api/rooms/uncanny-dodge-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true")
    rogue = client.get("/api/rooms/uncanny-dodge-interceptor-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert prompt["label"] == "Uncanny Dodge"
    assert "halves the incoming damage" in final_response.json()["resolution"]["outcome"]
    assert rogue["hp"]["current"] == 35


def test_protection_fighting_style_can_impose_disadvantage_on_attack_against_ally(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "protection-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Protector",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.PROTECTION)],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)],
            ),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Ally",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 1])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls, 1))
    client = TestClient(server.app)

    attack_roll = client.post(
        "/api/rooms/protection-interceptor-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/protection-interceptor-test/rolls/{attack_roll['id']}/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["prompt"]
    final = client.post(
        f"/api/rooms/protection-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()["resolution"]

    assert prompt["label"] == "Protection"
    assert prompt["ownerSheetId"] == "player-2"
    assert final["roll"]["dice"] == [15, 1]
    assert final["roll"]["die"] == "2d20kl1"
    assert "misses" in final["outcome"]


@pytest.mark.parametrize("inspired", [False, True])
def test_lucky_can_impose_disadvantage_on_attack_against_owner(tmp_path, monkeypatch, inspired) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    lucky = general_feat_feature(enum_key(GeneralFeatType.LUCKY))
    assert lucky is not None
    write_party_campaign(
        tmp_path,
        "lucky-attack-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Lucky Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)], feats=[lucky]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 1])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls, 1))
    client = TestClient(server.app)

    base = "/api/rooms/lucky-attack-interceptor-test"
    if inspired:
        for key in ("player-1", "player-2"):
            assert client.post(f"{base}/sheet/{key}/resources/heroicInspiration?playerKey=dm&currentUses=1").is_success
    created = client.post(
        "/api/rooms/lucky-attack-interceptor-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    )
    if inspired:
        created = choose_inspiration(client, created, index=None)
    attack_roll = created.json()["roll"]
    prompt = client.post(
        f"/api/rooms/lucky-attack-interceptor-test/rolls/{attack_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    answer = client.post(
        f"/api/rooms/lucky-attack-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    )
    if inspired:
        assert answer.json()["pendingInspiration"] == []
        pending = client.get(base + "/sheet?playerKey=player-1").json()["pendingInspiration"][0]
        assert pending["sheetId"] == "player-1"
        answer = client.post(f"{base}/inspiration/{pending['id']}?playerKey=player-1&dieIndex=1")
        assert server.rooms["lucky-attack-interceptor-test"].resource_uses["player-1"]["heroicInspiration"] == 0
    final = answer.json()["resolution"]
    target = client.get(
        "/api/rooms/lucky-attack-interceptor-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]

    if inspired:
        assert next(r for r in target["resources"] if r["id"] == "heroicInspiration")["currentUses"] == 1
    assert prompt["label"] == "Lucky"
    assert prompt["ownerSheetId"] == "player-2"
    assert final["roll"]["dice"] == [15, 1]
    assert final["roll"]["die"] == "2d20kl1"
    assert "misses" in final["outcome"]
    assert next(resource for resource in target["resources"] if resource["id"] == "luckPoints")["currentUses"] == 1


def test_savage_attacker_rerolls_only_weapon_damage_and_keeps_higher_result(tmp_path, monkeypatch) -> None:
    savage_attacker = general_feat_feature(enum_key(GeneralFeatType.SAVAGE_ATTACKER))
    assert savage_attacker is not None
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "savage-attacker-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                attacks=[longsword],
                feats=[savage_attacker],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d8_rolls = iter([1, 8, 4])

    def fixed_roll(_minimum: int, maximum: int) -> int:
        return 15 if maximum == 20 else next(d8_rolls) if maximum == 8 else 1

    monkeypatch.setattr(random, "randint", fixed_roll)
    client = TestClient(server.app)
    encounter = client.post(
        "/api/rooms/savage-attacker-test/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]

    attack = client.post(
        f"/api/rooms/savage-attacker-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword&turnId={encounter['turnId']}"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/savage-attacker-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    resolved = client.post(
        f"/api/rooms/savage-attacker-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["resolution"]

    assert prompt["label"] == "Savage Attacker"
    assert resolved["targetHp"]["current"] == 19
    assert resolved["roll"]["damageComponents"][0]["dice"] == [8]
    assert "rerolls the weapon damage" in resolved["outcome"]

    second_attack = client.post(
        f"/api/rooms/savage-attacker-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword&turnId={encounter['turnId']}"
    ).json()["roll"]
    second_result = client.post(
        f"/api/rooms/savage-attacker-test/rolls/{second_attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()

    assert "prompt" not in second_result
    assert "hits" in second_result["resolution"]["outcome"]


def test_piercer_rerolls_damage_and_adds_a_matching_die_on_critical(tmp_path, monkeypatch) -> None:
    piercer = general_feat_feature(enum_key(GeneralFeatType.PIERCER))
    assert piercer is not None
    spear = AttackAction(
        id="spear",
        name="Spear",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.PIERCING,
    )
    write_party_campaign(
        tmp_path,
        "piercer-test",
        PartyMemberConfig(
            id="player-1",
            name="Piercer",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                attacks=[spear],
                feats=[piercer],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20s = iter([20])
    d8s = iter([2, 3, 4])
    monkeypatch.setattr(
        random,
        "randint",
        lambda _minimum, maximum: next(d20s) if maximum == 20 else next(d8s),
    )
    client = TestClient(server.app)

    attack = client.post(
        "/api/rooms/piercer-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=spear"
    ).json()["roll"]
    first_prompt = client.post(
        f"/api/rooms/piercer-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    second_response = client.post(
        f"/api/rooms/piercer-test/resolution-prompts/{first_prompt['id']}/respond?playerKey=player-1&use=false"
    ).json()
    second_prompt = second_response["prompt"]
    final = client.post(
        f"/api/rooms/piercer-test/resolution-prompts/{second_prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["resolution"]

    assert first_prompt["label"] == "Piercer"
    assert first_prompt["interceptorType"] == "rerollPendingDamage"
    assert second_prompt["label"] == "Piercer"
    assert second_prompt["interceptorType"] == "modifyPendingDamage"
    assert final["roll"]["damageComponents"][0]["dice"] == [2, 3, 4]
    assert final["roll"]["damageComponents"][0]["die"] == "3d8"
    assert final["targetHp"]["current"] == 18


def test_piercer_puncture_replaces_only_one_weapon_damage_die(tmp_path, monkeypatch) -> None:
    piercer = general_feat_feature(enum_key(GeneralFeatType.PIERCER))
    assert piercer is not None
    piercing_attack = AttackAction(
        id="piercing-attack",
        name="Piercing Attack",
        ability=AbilityType.STRENGTH,
        damageDiceCount=2,
        damageDiceType=DiceType.D6,
        damageType=DamageType.PIERCING,
    )
    write_party_campaign(
        tmp_path,
        "piercer-puncture-test",
        PartyMemberConfig(
            id="player-1",
            name="Piercer",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                attacks=[piercing_attack],
                feats=[piercer],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d6s = iter([1, 6, 5])
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else next(d6s))
    client = TestClient(server.app)

    attack = client.post(
        "/api/rooms/piercer-puncture-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=piercing-attack"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/piercer-puncture-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    final = client.post(
        f"/api/rooms/piercer-puncture-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["resolution"]

    assert final["roll"]["damageComponents"][0]["dice"] == [5, 6]
    assert final["targetHp"]["current"] == 16


def test_crusher_critical_grants_advantage_against_the_target(tmp_path, monkeypatch) -> None:
    crusher = general_feat_feature(enum_key(GeneralFeatType.CRUSHER))
    assert crusher is not None
    hammer = AttackAction(
        id="hammer",
        name="Hammer",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D6,
        damageType=DamageType.BLUDGEONING,
    )
    write_party_campaign(
        tmp_path,
        "crusher-test",
        PartyMemberConfig(
            id="player-1",
            name="Crusher",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                attacks=[hammer],
                feats=[crusher],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20s = iter([20, 10, 18])
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: next(d20s) if maximum == 20 else 3)
    client = TestClient(server.app)

    critical = client.post(
        "/api/rooms/crusher-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=hammer"
    ).json()["roll"]
    client.post(
        f"/api/rooms/crusher-test/rolls/{critical['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    target = client.get("/api/rooms/crusher-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert any(effect["sourceLabel"] == "Crusher: Enhanced Critical" for effect in target["ongoingEffects"])

    followup = client.post(
        "/api/rooms/crusher-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=hammer"
    ).json()["roll"]
    resolved = client.post(
        f"/api/rooms/crusher-test/rolls/{followup['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["resolution"]

    assert resolved["roll"]["dice"] == [10, 18]
    assert resolved["roll"]["die"] == "2d20kh1"


def test_slasher_hamstrings_target_and_critical_imposes_disadvantage(tmp_path, monkeypatch) -> None:
    slasher = general_feat_feature(enum_key(GeneralFeatType.SLASHER))
    assert slasher is not None
    sword = AttackAction(
        id="sword",
        name="Sword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "slasher-test",
        PartyMemberConfig(
            id="player-1",
            name="Slasher",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                attacks=[sword],
                feats=[slasher],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                attacks=[sword],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20s = iter([20, 15, 5])
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: next(d20s) if maximum == 20 else 4)
    client = TestClient(server.app)

    attack = client.post(
        "/api/rooms/slasher-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=sword"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/slasher-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    final = client.post(
        f"/api/rooms/slasher-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["resolution"]
    target = client.get("/api/rooms/slasher-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert prompt["label"] == "Slasher"
    assert final["targetHp"]["current"] == 19
    assert target["speed"] == 20
    assert {effect["sourceLabel"] for effect in target["ongoingEffects"]} >= {
        "Slasher: Hamstring",
        "Slasher: Enhanced Critical",
    }

    counterattack = client.post(
        "/api/rooms/slasher-test/sheet/player-2/rolls/attack?playerKey=player-2&attackId=sword"
    ).json()["roll"]
    counter_resolution = client.post(
        f"/api/rooms/slasher-test/rolls/{counterattack['id']}/resolve?playerKey=dm&targetSheetId=player-1"
    ).json()["resolution"]

    assert counter_resolution["roll"]["dice"] == [15, 5]
    assert counter_resolution["roll"]["die"] == "2d20kl1"


def test_speedy_increases_speed_and_hinders_opportunity_attacks(tmp_path, monkeypatch) -> None:
    speedy = general_feat_feature(enum_key(GeneralFeatType.SPEEDY))
    assert speedy is not None
    opportunity_attack = AttackAction(
        id="opportunity-attack",
        name="Opportunity Attack",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
        attackKind=AttackKind.OPPORTUNITY,
    )
    write_party_campaign(
        tmp_path,
        "speedy-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                attacks=[opportunity_attack],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Speedy Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=4)],
                feats=[speedy],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20s = iter([15, 5])
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: next(d20s) if maximum == 20 else 4)
    client = TestClient(server.app)

    target = client.get("/api/rooms/speedy-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    attack = client.post(
        "/api/rooms/speedy-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=opportunity-attack"
    ).json()["roll"]
    resolution = client.post(
        f"/api/rooms/speedy-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["resolution"]

    assert target["speed"] == 40
    assert resolution["roll"]["dice"] == [15, 5]
    assert resolution["roll"]["die"] == "2d20kl1"
    assert any(part["source"] == "Speedy" for part in resolution["roll"]["modifierBreakdown"])


def test_sharpshooter_and_spell_sniper_bypass_cover(tmp_path, monkeypatch) -> None:
    sharpshooter = general_feat_feature(enum_key(GeneralFeatType.SHARPSHOOTER))
    spell_sniper = general_feat_feature(enum_key(GeneralFeatType.SPELL_SNIPER))
    fire_bolt = spell_entry(SpellId.FIRE_BOLT)
    assert sharpshooter is not None
    assert spell_sniper is not None
    assert fire_bolt is not None
    bow = AttackAction(
        id="bow",
        name="Bow",
        ability=AbilityType.DEXTERITY,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.PIERCING,
        attackRange=AttackRangeType.RANGED,
    )
    write_party_campaign(
        tmp_path,
        "sniper-cover-test",
        PartyMemberConfig(
            id="player-1",
            name="Sharpshooter",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                attacks=[bow],
                feats=[sharpshooter],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Spell Sniper",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=4)],
                spells=[fire_bolt],
                feats=[spell_sniper],
            ),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Covered Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                conditions=[ConditionType.THREE_QUARTERS_COVER],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 10 if maximum == 20 else 4)
    client = TestClient(server.app)

    weapon_roll = client.post(
        "/api/rooms/sniper-cover-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=bow"
    ).json()["roll"]
    weapon_resolution = client.post(
        f"/api/rooms/sniper-cover-test/rolls/{weapon_roll['id']}/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["resolution"]
    spell_roll = client.post(
        "/api/rooms/sniper-cover-test/sheet/player-2/spells/fireBolt/rolls/attack?playerKey=player-2"
    ).json()["roll"]
    spell_resolution = client.post(
        f"/api/rooms/sniper-cover-test/rolls/{spell_roll['id']}/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["resolution"]

    sharpshooter_bonus = next(
        part for part in weapon_resolution["roll"]["modifierBreakdown"]
        if part["source"] == "Sharpshooter"
    )
    spell_sniper_bonus = next(
        part for part in spell_resolution["roll"]["modifierBreakdown"]
        if part["source"] == "Spell Sniper"
    )
    assert sharpshooter_bonus["value"] == 5
    assert spell_sniper_bonus["value"] == 5
    assert "Three Quarters Cover" in sharpshooter_bonus["description"]
    assert "Three Quarters Cover" in spell_sniper_bonus["description"]

    for degree, bonus in [("clear", 0), ("half", 2)]:
        roll = client.post(
            "/api/rooms/sniper-cover-test/sheet/player-2/spells/fireBolt/rolls/attack?playerKey=player-2"
        ).json()["roll"]
        result = client.post(
            f"/api/rooms/sniper-cover-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-3&cover={degree}"
        ).json()["resolution"]
        assert sum(part["value"] for part in result["roll"]["modifierBreakdown"]
                   if part["source"] == "Spell Sniper") == bonus


def test_defensive_duelist_turns_hit_into_miss_and_installs_melee_defense(tmp_path, monkeypatch) -> None:
    defensive_duelist = general_feat_feature(enum_key(GeneralFeatType.DEFENSIVE_DUELIST))
    assert defensive_duelist is not None
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    rapier = AttackAction(
        id="rapier",
        name="Rapier",
        ability=AbilityType.DEXTERITY,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        properties=[WeaponProperty.FINESSE],
    )
    write_party_campaign(
        tmp_path,
        "defensive-duelist-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Duelist",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=4)],
                armorClass=20,
                attacks=[rapier],
                equipment=[EquipmentItem(id="rapier", name="Rapier", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)],
                feats=[defensive_duelist],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else 4)
    client = TestClient(server.app)
    encounter = client.post(
        "/api/rooms/defensive-duelist-test/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]

    attack = client.post(
        f"/api/rooms/defensive-duelist-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword&turnId={encounter['turnId']}"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/defensive-duelist-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    resolved = client.post(
        f"/api/rooms/defensive-duelist-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()["resolution"]
    duelist = client.get(
        "/api/rooms/defensive-duelist-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]

    assert prompt["label"] == "Defensive Duelist"
    assert "misses" in resolved["outcome"]
    assert resolved["roll"]["modifierBreakdown"][-1]["source"] == "Defensive Duelist"
    assert len(duelist["ongoingEffects"]) == 1
    assert duelist["ongoingEffects"][0]["sourceLabel"] == "Defensive Duelist"

    second_attack = client.post(
        f"/api/rooms/defensive-duelist-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword&turnId={encounter['turnId']}"
    ).json()["roll"]
    second_resolution = client.post(
        f"/api/rooms/defensive-duelist-test/rolls/{second_attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["resolution"]

    assert "misses" in second_resolution["outcome"]
    assert second_resolution["roll"]["modifierBreakdown"][-1] == {
        "source": "Defensive Duelist",
        "value": -2,
        "description": "Defensive Duelist AC bonus against melee attacks.",
    }
    advanced = client.post(
        f"/api/rooms/defensive-duelist-test/encounter/advance?playerKey=dm&turnId={encounter['turnId']}"
    )
    after_turn_start = client.get(
        "/api/rooms/defensive-duelist-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]

    assert advanced.status_code == 200
    assert after_turn_start["ongoingEffects"] == []


def test_war_caster_grants_advantage_on_concentration_saves(tmp_path, monkeypatch) -> None:
    bless = spell_entry(SpellId.BLESS)
    war_caster = general_feat_feature(enum_key(GeneralFeatType.WAR_CASTER))
    assert bless is not None
    assert war_caster is not None
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "war-caster-test",
        PartyMemberConfig(
            id="player-1",
            name="War Caster",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=16, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.CLERIC, level=5)],
                spells=[bless],
                feats=[war_caster],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Ally",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20_rolls = iter([15, 4, 16])

    def fixed_roll(_minimum: int, maximum: int) -> int:
        return next(d20_rolls) if maximum == 20 else 4

    monkeypatch.setattr(random, "randint", fixed_roll)
    client = TestClient(server.app)

    bless_roll = client.post(
        "/api/rooms/war-caster-test/sheet/player-1/spells/bless/rolls/effect?playerKey=player-1"
    ).json()["roll"]
    client.post(
        f"/api/rooms/war-caster-test/rolls/{bless_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    attack = client.post(
        "/api/rooms/war-caster-test/sheet/player-3/rolls/attack?playerKey=dm&attackId=longsword"
    ).json()["roll"]
    resolution = client.post(
        f"/api/rooms/war-caster-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-1"
    ).json()["resolution"]
    concentration = next(
        roll for roll in resolution["responseRolls"]
        if roll["label"] == "Concentration Save"
    )

    assert concentration["die"] == "2d20kh1"
    assert concentration["dice"] == [4, 16]
    assert concentration["modifierBreakdown"][-1]["source"] == "War Caster"


@pytest.mark.parametrize(
    ("feat_type", "properties", "bonus", "expected_label"),
    (
        (GeneralFeatType.CHARGER, [], 6, "Charger"),
        (GeneralFeatType.GREAT_WEAPON_MASTER, [WeaponProperty.HEAVY], 3, "Great Weapon Master"),
    ),
)
def test_martial_feat_interactions_add_damage_on_the_owner_turn(
    tmp_path,
    monkeypatch,
    feat_type,
    properties,
    bonus,
    expected_label,
) -> None:
    feat = general_feat_feature(enum_key(feat_type))
    assert feat is not None
    weapon = AttackAction(
        id="heavy-blade",
        name="Heavy Blade",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
        properties=properties,
    )
    write_party_campaign(
        tmp_path,
        f"{enum_key(feat_type)}-damage-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                attacks=[weapon],
                feats=[feat],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    damage_rolls = iter([4, bonus])

    def fixed_roll(_minimum: int, maximum: int) -> int:
        return 15 if maximum == 20 else next(damage_rolls)

    monkeypatch.setattr(random, "randint", fixed_roll)
    client = TestClient(server.app)
    room_id = f"{enum_key(feat_type)}-damage-test"
    encounter = client.post(
        f"/api/rooms/{room_id}/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]
    if feat_type == GeneralFeatType.CHARGER:
        projected_sheet = client.get(
            f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1"
        ).json()["sheet"]
        charger_ability = next(
            ability for ability in projected_sheet["abilities"]
            if ability["id"] == "charger"
        )
        assert len(charger_ability["controls"]) == 1
        charger_control = charger_ability["controls"][0]
        assert charger_control["kind"] == "boundWeaponAttack"
        assert charger_control["label"] == "Charge Attack Heavy Blade"
        assert charger_control["attackId"] == "heavy-blade"
        attack_response = client.post(
            f"/api/rooms/{room_id}/sheet/player-1/abilities/charger/rolls/heavy-blade"
            f"?playerKey=player-1&turnId={encounter['turnId']}"
        ).json()
        attack = attack_response["roll"]
        resolve_response = client.post(
            f"/api/rooms/{room_id}/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
        ).json()
        assert "prompt" not in resolve_response
        resolution = resolve_response["resolution"]
        sheet = client.get(
            f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1"
        ).json()["sheet"]
        charger_resource = next(resource for resource in sheet["resources"] if resource["resource"] == "charger")
        assert charger_resource["currentUses"] == 0
        next_encounter = client.post(
            f"/api/rooms/{room_id}/encounter/advance?playerKey=dm&turnId={encounter['turnId']}"
        ).json()["encounter"]
        refreshed_encounter = client.post(
            f"/api/rooms/{room_id}/encounter/advance?playerKey=dm&turnId={next_encounter['turnId']}"
        ).json()["encounter"]
        assert refreshed_encounter["currentParticipantId"] == "player-1"
        refreshed_sheet = client.get(
            f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1"
        ).json()["sheet"]
        refreshed_charger = next(
            resource for resource in refreshed_sheet["resources"]
            if resource["resource"] == "charger"
        )
        assert refreshed_charger["currentUses"] == 1
    else:
        attack_response = client.post(
            f"/api/rooms/{room_id}/sheet/player-1/rolls/attack?playerKey=player-1&attackId=heavy-blade&turnId={encounter['turnId']}"
        )
        assert attack_response.status_code == 200, attack_response.text
        attack = attack_response.json()["roll"]
        prompt = client.post(
            f"/api/rooms/{room_id}/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
        ).json()["prompt"]
        resolution = client.post(
            f"/api/rooms/{room_id}/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=true"
        ).json()["resolution"]
        assert prompt["label"] == expected_label

    assert resolution["targetHp"]["current"] == 30 - (7 + bonus)
    if feat_type == GeneralFeatType.GREAT_WEAPON_MASTER:
        assert "increases the incoming damage" in resolution["outcome"]


@pytest.mark.parametrize(
    ("next_action", "target_hp", "attack_roll"),
    (("hew", 4, 15), ("secondWind", 4, 15), ("hew", 30, 20), ("knockout", 4, 15), ("knockout", 4, 20)),
)
def test_great_weapon_master_hew_grants_bound_bonus_attack_until_next_action(
    tmp_path,
    monkeypatch,
    next_action,
    target_hp,
    attack_roll,
) -> None:
    great_weapon_master = general_feat_feature(enum_key(GeneralFeatType.GREAT_WEAPON_MASTER))
    assert great_weapon_master is not None
    heavy_blade = AttackAction(
        id="heavy-blade",
        name="Heavy Blade",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
        properties=[WeaponProperty.HEAVY],
    )
    write_party_campaign(
        tmp_path,
        f"hew-{next_action}-{attack_roll}-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                attacks=[heavy_blade],
                feats=[great_weapon_master],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=target_hp,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: attack_roll if maximum == 20 else 4)
    client = TestClient(server.app)
    room_id = f"hew-{next_action}-{attack_roll}-test"
    encounter = client.post(
        f"/api/rooms/{room_id}/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]
    attack_response = client.post(
        f"/api/rooms/{room_id}/sheet/player-1/rolls/attack"
        f"?playerKey=player-1&attackId=heavy-blade&turnId={encounter['turnId']}"
    )
    assert attack_response.status_code == 200, attack_response.text
    attack = attack_response.json()["roll"]
    prompt = client.post(
        f"/api/rooms/{room_id}/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    client.post(
        f"/api/rooms/{room_id}/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=false"
    )

    if target_hp == 4:
        state = client.get(f"/api/rooms/{room_id}/sheet?playerKey=player-1").json()
        choice, = state["pendingSaveChoices"]
        assert choice["knockout"]
        response = client.post(f"/api/rooms/{room_id}/save-choices/{choice['id']}",
                               params=dict(playerKey="player-1", knockout=next_action == "knockout"))
        assert response.is_success, response.text

    sheet = client.get(
        f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    if next_action == "knockout" and attack_roll != 20:
        assert all(ability["id"] != "hew" for ability in sheet["abilities"])
        return
    hew = next(ability for ability in sheet["abilities"] if ability["id"] == "hew")
    assert hew["activation"] == "bonusAction"
    assert len(hew["controls"]) == 1
    assert hew["controls"][0]["attackId"] == "heavy-blade"

    if next_action == "hew":
        response = client.post(
            f"/api/rooms/{room_id}/sheet/player-1/abilities/hew/rolls/heavy-blade"
            f"?playerKey=player-1&turnId={encounter['turnId']}"
        )
    else:
        response = client.post(
            f"/api/rooms/{room_id}/sheet/player-1/resources/secondWind/rolls/secondWindHeal"
            f"?playerKey=player-1&turnId={encounter['turnId']}"
        )
    assert response.status_code == 200
    after = client.get(
        f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    assert all(ability["id"] != "hew" for ability in after["abilities"])


@pytest.mark.parametrize(
    ("feat_type", "primary", "secondary", "granted_id", "expected_attack_id", "expected_die", "expected_total", "expected_damage_type"),
    (
        (
            GeneralFeatType.DUAL_WIELDER,
            AttackAction(
                id="club",
                name="Club",
                ability=AbilityType.STRENGTH,
                damageDiceCount=1,
                damageDiceType=DiceType.D4,
                damageType=DamageType.BLUDGEONING,
                properties=[WeaponProperty.LIGHT],
            ),
            AttackAction(
                id="spear",
                name="Spear",
                ability=AbilityType.STRENGTH,
                damageDiceCount=1,
                damageDiceType=DiceType.D6,
                damageType=DamageType.PIERCING,
                properties=[WeaponProperty.THROWN, WeaponProperty.VERSATILE],
            ),
            "dualWielder",
            "spear",
            "1d6",
            3,
            "piercing",
        ),
        (
            GeneralFeatType.POLEARM_MASTER,
            AttackAction(
                id="quarterstaff",
                name="Quarterstaff",
                ability=AbilityType.STRENGTH,
                damageDiceCount=1,
                damageDiceType=DiceType.D6,
                damageType=DamageType.BLUDGEONING,
                properties=[WeaponProperty.VERSATILE],
            ),
            AttackAction(
                id="club",
                name="Club",
                ability=AbilityType.STRENGTH,
                damageDiceCount=1,
                damageDiceType=DiceType.D4,
                damageType=DamageType.BLUDGEONING,
                properties=[WeaponProperty.LIGHT],
            ),
            "poleStrike",
            "quarterstaff",
            "1d4",
            6,
            "bludgeoning",
        ),
    ),
)
def test_weapon_feats_grant_bound_bonus_attacks(
    tmp_path,
    monkeypatch,
    feat_type,
    primary,
    secondary,
    granted_id,
    expected_attack_id,
    expected_die,
    expected_total,
    expected_damage_type,
) -> None:
    feat = general_feat_feature(enum_key(feat_type))
    assert feat is not None
    equipment = [
        EquipmentItem(
            id=primary.id,
            name=primary.name,
            definitionId=EquipmentId.QUARTERSTAFF if primary.id == "quarterstaff" else EquipmentId.CLUB,
            itemType=EquipmentType.WEAPON,
            slot=EquipmentSlot.MAIN_HAND,
        ),
        EquipmentItem(
            id=secondary.id,
            name=secondary.name,
            definitionId=EquipmentId.SPEAR if secondary.id == "spear" else EquipmentId.CLUB,
            itemType=EquipmentType.WEAPON,
            slot=EquipmentSlot.OFF_HAND,
        ),
    ]
    room_id = f"{enum_key(feat_type)}-follow-up-test"
    write_party_campaign(
        tmp_path,
        room_id,
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                attacks=[primary, secondary],
                equipment=equipment,
                feats=[feat],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else 3)
    client = TestClient(server.app)
    encounter = client.post(
        f"/api/rooms/{room_id}/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]

    attack_response = client.post(
        f"/api/rooms/{room_id}/sheet/player-1/rolls/attack"
        f"?playerKey=player-1&attackId={primary.id}&turnId={encounter['turnId']}"
    )
    assert attack_response.status_code == 200, attack_response.text
    attack = attack_response.json()["roll"]
    response = client.post(
        f"/api/rooms/{room_id}/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    assert response.status_code == 200

    sheet = client.get(
        f"/api/rooms/{room_id}/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    granted = next(ability for ability in sheet["abilities"] if ability["id"] == granted_id)
    assert granted["activation"] == "bonusAction"
    assert [control["attackId"] for control in granted["controls"]] == [expected_attack_id]
    follow_up = client.post(
        f"/api/rooms/{room_id}/sheet/player-1/abilities/{granted_id}/rolls/{expected_attack_id}"
        f"?playerKey=player-1&turnId={encounter['turnId']}"
    )
    assert follow_up.status_code == 200
    component = follow_up.json()["roll"]["damageComponents"][0]
    assert component["die"] == expected_die
    assert component["total"] == expected_total
    assert component["damageType"] == expected_damage_type


def test_sentinel_guardian_reaction_applies_halt(tmp_path, monkeypatch) -> None:
    sentinel = general_feat_feature(enum_key(GeneralFeatType.SENTINEL))
    assert sentinel is not None
    spear = AttackAction(
        id="spear",
        name="Spear",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D6,
        damageType=DamageType.PIERCING,
        properties=[WeaponProperty.THROWN, WeaponProperty.VERSATILE],
    )
    write_party_campaign(
        tmp_path,
        "sentinel-guardian-test",
        PartyMemberConfig(
            id="player-1",
            name="Sentinel",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                attacks=[spear],
                equipment=[EquipmentItem(
                    id="spear",
                    name="Spear",
                    definitionId=EquipmentId.SPEAR,
                    itemType=EquipmentType.WEAPON,
                    slot=EquipmentSlot.MAIN_HAND,
                )],
                feats=[sentinel],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else 3)
    client = TestClient(server.app)
    encounter = client.post(
        "/api/rooms/sentinel-guardian-test/encounter?playerKey=dm",
        json=[
            {"participantId": "player-2", "initiative": 20},
            {"participantId": "player-1", "initiative": 10},
        ],
    ).json()["encounter"]
    sheet = client.get(
        "/api/rooms/sentinel-guardian-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    guardian = next(ability for ability in sheet["abilities"] if ability["id"] == "sentinelGuardian")
    assert guardian["activation"] == "reaction"
    assert guardian["controls"][0]["attackId"] == "spear"

    attack = client.post(
        "/api/rooms/sentinel-guardian-test/sheet/player-1/abilities/sentinelGuardian/rolls/spear"
        f"?playerKey=player-1&turnId={encounter['turnId']}"
    ).json()["roll"]
    resolution = client.post(
        f"/api/rooms/sentinel-guardian-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    assert resolution.status_code == 200
    target = client.get(
        "/api/rooms/sentinel-guardian-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]
    assert target["speed"] == 0
    assert any(effect["effect"]["label"] == "Sentinel: Halt" for effect in target["ongoingEffects"])


def test_light_weapon_property_requires_wielded_distinct_weapon_and_grants_bonus_attack(tmp_path, monkeypatch) -> None:
    club = AttackAction(
        id="club",
        name="Club",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D4,
        damageType=DamageType.BLUDGEONING,
        properties=[WeaponProperty.LIGHT],
    )
    sickle = AttackAction(
        id="sickle",
        name="Sickle",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D4,
        damageType=DamageType.SLASHING,
        properties=[WeaponProperty.LIGHT],
    )
    write_party_campaign(
        tmp_path,
        "light-weapon-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                attacks=[club, sickle],
                equipment=[
                    EquipmentItem(
                        id="club",
                        name="Club",
                        definitionId=EquipmentId.CLUB,
                        itemType=EquipmentType.WEAPON,
                        slot=EquipmentSlot.MAIN_HAND,
                    ),
                    EquipmentItem(
                        id="sickle",
                        name="Sickle",
                        definitionId=EquipmentId.SICKLE,
                        itemType=EquipmentType.WEAPON,
                        slot=EquipmentSlot.CARRIED,
                    ),
                ],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else 3)
    client = TestClient(server.app)
    encounter = client.post(
        "/api/rooms/light-weapon-test/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]

    initial_sheet = client.get(
        "/api/rooms/light-weapon-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    initial_sickle = next(attack for attack in initial_sheet["attacks"] if attack["id"] == "sickle")
    assert initial_sickle["available"] is False
    blocked = client.post(
        "/api/rooms/light-weapon-test/sheet/player-1/rolls/attack"
        f"?playerKey=player-1&attackId=sickle&turnId={encounter['turnId']}"
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == "Sickle is not currently wielded"

    equipped = client.post(
        "/api/rooms/light-weapon-test/sheet/player-1/equipment/sickle/slot"
        "?playerKey=player-1&slot=offHand"
    )
    assert equipped.status_code == 200
    equipped_sickle = next(attack for attack in equipped.json()["sheet"]["attacks"] if attack["id"] == "sickle")
    assert equipped_sickle["available"] is True

    attack = client.post(
        "/api/rooms/light-weapon-test/sheet/player-1/rolls/attack"
        f"?playerKey=player-1&attackId=club&turnId={encounter['turnId']}"
    ).json()["roll"]
    resolved = client.post(
        f"/api/rooms/light-weapon-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    assert resolved.status_code == 200
    sheet = client.get(
        "/api/rooms/light-weapon-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    light_attack = next(ability for ability in sheet["abilities"] if ability["id"] == "lightWeaponAttack")
    assert light_attack["activation"] == "bonusAction"
    assert [control["attackId"] for control in light_attack["controls"]] == ["sickle"]

    follow_up = client.post(
        "/api/rooms/light-weapon-test/sheet/player-1/abilities/lightWeaponAttack/rolls/sickle"
        f"?playerKey=player-1&turnId={encounter['turnId']}"
    )
    assert follow_up.status_code == 200
    component = follow_up.json()["roll"]["damageComponents"][0]
    assert component["die"] == "1d4"
    assert component["total"] == 3


def test_heavy_armor_master_reduces_physical_attack_damage(tmp_path, monkeypatch) -> None:
    heavy_armor_master = general_feat_feature(enum_key(GeneralFeatType.HEAVY_ARMOR_MASTER))
    assert heavy_armor_master is not None
    weapon = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    plate = EquipmentItem(
        id="plate",
        name="Plate",
        itemType=EquipmentType.ARMOR,
        slot=EquipmentSlot.ARMOR,
        armorCategory=ArmorCategory.HEAVY,
        armorClass=18,
    )
    write_party_campaign(
        tmp_path,
        "heavy-armor-master-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)], attacks=[weapon]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Armored Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                equipment=[plate],
                feats=[heavy_armor_master],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else 4)
    client = TestClient(server.app)

    attack = client.post(
        "/api/rooms/heavy-armor-master-test/sheet/player-1/rolls/attack?playerKey=dm&attackId=longsword"
    ).json()["roll"]
    resolution = client.post(
        f"/api/rooms/heavy-armor-master-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["resolution"]

    assert resolution["targetHp"]["current"] == 26
    assert "Heavy Armor Master reduces damage by 3" in resolution["outcome"]


def test_medium_armor_master_raises_medium_armor_dexterity_cap(tmp_path, monkeypatch) -> None:
    medium_armor_master = general_feat_feature(enum_key(GeneralFeatType.MEDIUM_ARMOR_MASTER))
    assert medium_armor_master is not None
    half_plate = EquipmentItem(
        id="half-plate",
        name="Half Plate",
        itemType=EquipmentType.ARMOR,
        slot=EquipmentSlot.ARMOR,
        armorCategory=ArmorCategory.MEDIUM,
        armorClass=15,
    )
    write_party_campaign(
        tmp_path,
        "medium-armor-master-test",
        PartyMemberConfig(
            id="player-1",
            name="Armored Character",
            maxHp=30,
            abilityScores=AbilityScores(strength=14, dexterity=16, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                equipment=[half_plate],
                feats=[medium_armor_master],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    sheet = client.get(
        "/api/rooms/medium-armor-master-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]

    assert sheet["armorClass"] == 18


def test_lucky_attacker_can_gain_advantage(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    lucky = general_feat_feature(enum_key(GeneralFeatType.LUCKY))
    assert lucky is not None
    write_party_campaign(
        tmp_path,
        "lucky-attacker-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Lucky Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                attacks=[longsword],
                feats=[lucky],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([1, 1, 20, 1])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls, 1))
    client = TestClient(server.app)

    attack_roll = client.post(
        "/api/rooms/lucky-attacker-interceptor-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/lucky-attacker-interceptor-test/rolls/{attack_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    final = client.post(
        f"/api/rooms/lucky-attacker-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["resolution"]
    attacker = client.get(
        "/api/rooms/lucky-attacker-interceptor-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]

    assert prompt["label"] == "Lucky"
    assert prompt["ownerSheetId"] == "player-1"
    assert final["roll"]["dice"] == [1, 20]
    assert final["roll"]["die"] == "2d20kh1"
    assert "hits" in final["outcome"]
    assert next(resource for resource in attacker["resources"] if resource["id"] == "luckPoints")["currentUses"] == 1


def test_lucky_advantage_can_turn_failed_spell_save_into_success(tmp_path, monkeypatch) -> None:
    tasha = wizard_spell_entry(SpellId.TASHA_S_HIDEOUS_LAUGHTER)
    lucky = general_feat_feature(enum_key(GeneralFeatType.LUCKY))
    assert tasha is not None
    assert lucky is not None
    write_party_campaign(
        tmp_path,
        "lucky-save-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[tasha]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Lucky Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=14, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)], feats=[lucky]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([1, 20])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls, 1))
    client = TestClient(server.app)

    effect_roll = client.post(
        "/api/rooms/lucky-save-interceptor-test/sheet/player-1/spells/tashaSHideousLaughter/rolls/effect?playerKey=player-1"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/lucky-save-interceptor-test/rolls/{effect_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    final = client.post(
        f"/api/rooms/lucky-save-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()["resolution"]
    target = client.get(
        "/api/rooms/lucky-save-interceptor-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]

    assert prompt["label"] == "Lucky"
    assert final["responseRolls"][-1]["dice"] == [1, 20]
    assert final["responseRolls"][-1]["die"] == "2d20kh1"
    assert target["conditions"] == []
    assert next(resource for resource in target["resources"] if resource["id"] == "luckPoints")["currentUses"] == 1


@pytest.mark.parametrize("face", [20, 19])
def test_protection_removes_critical_damage_when_disadvantage_selects_noncritical_roll(tmp_path, monkeypatch, face) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "protection-critical-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(
                name=ClassType.FIGHTER, level=3 if face == 19 else 1,
                subclass=FighterSubclassType.CHAMPION if face == 19 else None,
            )], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Protector",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.PROTECTION)],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)],
            ),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Ally",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([face, 3, 15])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    attack = client.post(
        "/api/rooms/protection-critical-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/protection-critical-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["prompt"]
    resolution = client.post(
        f"/api/rooms/protection-critical-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()["resolution"]
    ally = client.get(
        "/api/rooms/protection-critical-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    assert resolution["roll"]["dice"] == [face, 15]
    assert resolution["roll"]["criticalHit"] is False
    assert resolution["roll"]["damageComponents"][0]["dice"] == [3]
    assert resolution["roll"]["damageComponents"][0]["total"] == 6
    assert ally["hp"]["current"] == 24


def test_critical_attack_does_not_double_independent_scheduled_damage(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "critical-scheduled-damage-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([20, 1, 1, 1])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)
    room = server.get_or_create_room("critical-scheduled-damage-test")
    room.scheduled_effects["player-2"] = [ActiveScheduledEffect(
        id=ScheduledEffectId(40, EffectNodeId((0,))),
        sourceSheetId="player-1",
        targetSheetId="player-2",
        sourceLabel="Independent Fire",
        effect=ScheduledEffect(
            ResolutionEventType.DAMAGE_APPLIED,
            ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D6), DamageType.FIRE)),
        ),
    )]

    attack = client.post(
        "/api/rooms/critical-scheduled-damage-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    resolution = client.post(
        f"/api/rooms/critical-scheduled-damage-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["resolution"]
    target = client.get(
        "/api/rooms/critical-scheduled-damage-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]

    assert resolution["roll"]["criticalHit"] is True
    assert resolution["roll"]["damageComponents"][0]["total"] == 5
    assert target["hp"]["current"] == 34
    assert resolution["outcome"].count("deals 1 damage") == 1


def test_interception_fighting_style_reduces_damage_to_ally(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "interception-interceptor-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Interceptor",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.INTERCEPTION)],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)],
            ),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Ally",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 8, 4])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    damage_roll = client.post(
        "/api/rooms/interception-interceptor-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/interception-interceptor-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["prompt"]
    final = client.post(
        f"/api/rooms/interception-interceptor-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()["resolution"]
    ally = client.get(
        "/api/rooms/interception-interceptor-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    assert prompt["label"] == "Interception"
    assert prompt["ownerSheetId"] == "player-2"
    assert isinstance(prompt["effectExecutionId"], int)
    assert "Interceptor modifies the incoming damage" in final["outcome"]
    assert ally["hp"]["current"] == 35
    assert server.get_or_create_room("interception-interceptor-test").pending_effect_executions == {}


def test_post_roll_inspiration_rerolls_engine_rolled_damage(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "inspired-runtime-damage-test",
        PartyMemberConfig(
            id="player-1", name="Source", maxHp=20,
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=1)],
                resources=[ResourceTracker(
                    enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                    1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
                )],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Target", maxHp=20, sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)])),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    dice = iter([1, 5])
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: next(dice))
    client = TestClient(server.app)
    room = server.get_or_create_room("inspired-runtime-damage-test")
    room.scheduled_effects["player-2"] = [ActiveScheduledEffect(
        id=ScheduledEffectId(50, EffectNodeId((0,))),
        sourceSheetId="player-1", targetSheetId="player-2", sourceLabel="Delayed Fire",
        effect=ScheduledEffect(
            ResolutionEventType.CONDITION_APPLIED,
            ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D6), DamageType.FIRE)),
        ),
    )]
    trigger = RollPayload(
        id="inspired-runtime-trigger", sheetId="player-1", tokenId="player-1", roller="player-1",
        source=RollSource(SheetSectionType.ABILITIES, "trigger", "effect"), sourceLabel="Trigger",
        resolution=RollResolutionMode.NONE, label="Trigger", iconUrl=None, dice=[], diceType=DiceType.D20,
        die="", modifier=0, modifierBreakdown=[], total=0, createdAt=50,
        pendingEffect=ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
    )
    room.pending_rolls[server.roll_queue_key(trigger)] = trigger

    response = client.post(
        "/api/rooms/inspired-runtime-damage-test/rolls/inspired-runtime-trigger/resolve?playerKey=dm&targetSheetId=player-2"
    )

    response = choose_inspiration(client, response)
    assert response.status_code == 200
    resolution = response.json()["resolution"]
    assert resolution["targetHp"]["current"] == 15
    assert resolution["roll"]["dieReplacements"][0]["replacement"] == 5
    assert resolution["roll"]["resourcesSpent"][-1]["current"] == 0


def test_multiple_reductions_stack_against_one_stable_runtime_damage_roll(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "runtime-damage-interception-test",
        PartyMemberConfig(
            id="player-1",
            name="Source",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Interceptor",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.INTERCEPTION)],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)],
            ),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolled_sides: list[int] = []
    rolls = iter([6])

    def fixed_roll(minimum: int, maximum: int) -> int:
        rolled_sides.append(maximum)
        return next(rolls)

    monkeypatch.setattr(random, "randint", fixed_roll)
    client = TestClient(server.app)
    room = server.get_or_create_room("runtime-damage-interception-test")
    room.scheduled_effects["player-3"] = [ActiveScheduledEffect(
        id=ScheduledEffectId(30, EffectNodeId((0,))),
        sourceSheetId="player-1",
        targetSheetId="player-3",
        sourceLabel="Delayed Fire",
        effect=ScheduledEffect(
            ResolutionEventType.CONDITION_APPLIED,
            ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D6), DamageType.FIRE)),
        ),
    )]
    reduction_interaction = Interaction(
        trigger=ResolutionEventType.DAMAGE_PENDING,
        timing=InteractionTiming.BEFORE_EVENT,
        decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
        operations=[ModifyPendingDamage(
            PendingDamageModificationType.REDUCE,
            amount=FixedAmount(3),
        )],
    )
    room.ongoing_effects["player-2"] = [ActiveOngoingEffect(
        id=OngoingEffectId(31, EffectNodeId((0,))),
        sourceSheetId="player-2",
        targetSheetId="player-2",
        sourceLabel="First Reduction Ward",
        effect=OngoingEffect(
            EffectDuration(EffectDurationType.MANUAL),
            interactions=[reduction_interaction],
        ),
    )]
    room.ongoing_effects["player-3"] = [ActiveOngoingEffect(
        id=OngoingEffectId(31, EffectNodeId((0,))),
        sourceSheetId="player-3",
        targetSheetId="player-3",
        sourceLabel="Second Reduction Ward",
        effect=OngoingEffect(
            EffectDuration(EffectDurationType.MANUAL),
            interactions=[reduction_interaction],
        ),
    )]
    roll = RollPayload(
        id="condition-trigger",
        sheetId="player-1",
        tokenId="player-1",
        roller="player-1",
        source=RollSource(SheetSectionType.ABILITIES, "conditionTrigger", "effect"),
        sourceLabel="Condition Trigger",
        resolution=RollResolutionMode.NONE,
        label="Condition Trigger",
        iconUrl=None,
        dice=[],
        diceType=DiceType.D20,
        die="",
        modifier=0,
        modifierBreakdown=[],
        total=0,
        createdAt=30,
        pendingEffect=ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
    )
    room.pending_rolls[server.roll_queue_key(roll)] = roll

    prompt = client.post(
        "/api/rooms/runtime-damage-interception-test/rolls/condition-trigger/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["prompt"]
    reply = client.post(
        f"/api/rooms/runtime-damage-interception-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    )
    assert reply.is_success and "prompt" not in reply.json()
    second_prompt, = client.get(
        "/api/rooms/runtime-damage-interception-test/sheet?playerKey=player-3"
    ).json()["pendingResolutionPrompts"]
    assert second_prompt["id"] not in reply.text and second_prompt["ownerPlayerKey"] == "player-3"
    resolution = client.post(
        f"/api/rooms/runtime-damage-interception-test/resolution-prompts/{second_prompt['id']}/respond?playerKey=player-3&use=true"
    ).json()["resolution"]
    target = client.get(
        "/api/rooms/runtime-damage-interception-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    assert prompt["label"] == "First Reduction Ward"
    assert second_prompt["label"] == "Second Reduction Ward"
    assert target["hp"]["current"] == 40
    assert "deals 0 damage" in resolution["outcome"]
    assert rolled_sides.count(6) == 1


def test_weapon_damage_stacks_each_eligible_interceptor_before_committing(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    interceptor_sheet = PartyMemberSheet(
        classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.INTERCEPTION)],
        equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)],
    )
    write_party_campaign(
        tmp_path,
        "multiple-interceptors-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="First Interceptor",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=interceptor_sheet,
        ),
        PartyMemberConfig(
            id="player-3",
            name="Ally",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-4",
            name="Second Interceptor",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=interceptor_sheet,
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 8, 3, 3])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    attack = client.post(
        "/api/rooms/multiple-interceptors-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    first_prompt = client.post(
        f"/api/rooms/multiple-interceptors-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-3"
    ).json()["prompt"]
    second_response = client.post(
        f"/api/rooms/multiple-interceptors-test/resolution-prompts/{first_prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()

    assert first_prompt["ownerSheetId"] == "player-2"
    assert second_response["type"] == "sheet_state" and "prompt" not in second_response
    second_prompt, = client.get(
        "/api/rooms/multiple-interceptors-test/sheet?playerKey=player-4"
    ).json()["pendingResolutionPrompts"]
    assert second_prompt["id"] not in str(second_response)
    assert second_prompt["ownerSheetId"] == "player-4"
    assert second_prompt["effectExecutionId"] == first_prompt["effectExecutionId"]

    final = client.post(
        f"/api/rooms/multiple-interceptors-test/resolution-prompts/{second_prompt['id']}/respond?playerKey=player-4&use=true"
    ).json()["resolution"]
    ally = client.get(
        "/api/rooms/multiple-interceptors-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    assert ally["hp"]["current"] == 39
    assert "First Interceptor uses Interception" in final["outcome"]
    assert "Second Interceptor uses Interception" in final["outcome"]
    assert "deals 1 damage" in final["outcome"]


@pytest.mark.parametrize("direct", [False, True])
def test_paused_effect_execution_does_not_overwrite_newer_participant_state(tmp_path, monkeypatch, direct) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "stale-effect-execution-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Interceptor",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.INTERCEPTION)],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)],
            ),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 8])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    base = "/api/rooms/stale-effect-execution-test"
    room = server.get_or_create_room("stale-effect-execution-test")
    server.save_room_to_disk(room)
    params = {"playerKey": "player-1", "attackId": "longsword"}
    if direct:
        params["targets"] = '["player-3"]'
    attack = client.post(f"{base}/sheet/player-1/rolls/attack", params=params).json()["roll"]
    if not direct:
        client.post(f"{base}/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-3").raise_for_status()
    prompt, = room.pending_resolution_prompts.values()
    assert (room.selection is not None) == direct
    room.hit_points["player-3"] = 35
    url = f"{base}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=false"
    notices = []

    async def notify(*args):
        notices.append(args)

    def fail(*args):
        raise OSError("disk full")

    before = server.save_path(room.id).read_bytes()
    monkeypatch.setattr(server, "broadcast", notify)
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert client.post(url).status_code == 503
    assert not notices and server.save_path(room.id).read_bytes() == before
    assert prompt.id in room.pending_resolution_prompts and prompt.effectExecutionId in room.pending_effect_executions
    assert (room.selection is not None) == direct

    response = client.post(url)
    assert room.selection is None
    target = client.get(
        "/api/rooms/stale-effect-execution-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    assert response.status_code == 409
    assert "participant state changed" in response.json()["detail"]
    assert target["hp"]["current"] == 35
    assert room.pending_effect_executions == {}
    assert room.pending_resolution_prompts == {}
    assert room.casting_notifications is None


def test_damage_event_executes_bound_scheduled_and_recurring_children(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "effect-dispatch-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Bound Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=9)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 8, 1, 4])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)
    room = server.get_or_create_room("effect-dispatch-test")
    room.scheduled_effects["player-2"] = [ActiveScheduledEffect(
        id=ScheduledEffectId(10, EffectNodeId((0,))),
        sourceSheetId="player-1",
        targetSheetId="player-3",
        sourceLabel="Scheduled Prone",
        effect=ScheduledEffect(
            ResolutionEventType.DAMAGE_APPLIED,
            SavingThrowEffect(
                SavingThrow(AbilityType.WISDOM, DifficultyClass(DifficultyClassType.FIXED, fixedValue=30)),
                onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
            ),
        ),
    )]
    room.ongoing_effects["player-2"] = [ActiveOngoingEffect(
        id=OngoingEffectId(11, EffectNodeId((0,))),
        sourceSheetId="player-1",
        targetSheetId="player-2",
        sourceLabel="Recurring Fire",
        effect=OngoingEffect(
            EffectDuration(EffectDurationType.UNTIL_LONG_REST),
            recurringEffects=[ScheduledEffect(
                ResolutionEventType.DAMAGE_APPLIED,
                ApplyEffect(DamageEffect(
                    CombinedAmount([
                        DiceAmount(1, DiceType.D6),
                        CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS),
                    ]),
                    DamageType.FIRE,
                )),
            )],
        ),
    )]

    attack = client.post(
        "/api/rooms/effect-dispatch-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    child_prompt = client.post(
        f"/api/rooms/effect-dispatch-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    assert len(room.scheduled_effects["player-2"]) == 1
    resolution = client.post(
        f"/api/rooms/effect-dispatch-test/resolution-prompts/{child_prompt['id']}/respond?playerKey=player-3&use=false"
    ).json()["resolution"]
    target = client.get(
        "/api/rooms/effect-dispatch-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]
    bound_target = client.get(
        "/api/rooms/effect-dispatch-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    assert target["hp"]["current"] == 23
    assert child_prompt["label"] == "Indomitable"
    assert child_prompt["targetSheetId"] == "player-3"
    assert resolution["targetSheetId"] == "player-2"
    assert "prone" not in target["conditions"]
    assert "prone" in bound_target["conditions"]
    assert "deals 6 damage" in resolution["outcome"]
    assert room.scheduled_effects.get("player-2") is None


def test_dispatched_attack_rolls_against_its_bound_target(tmp_path, monkeypatch) -> None:
    longsword = AttackAction(
        id="longsword",
        name="Longsword",
        ability=AbilityType.STRENGTH,
        damageDiceCount=1,
        damageDiceType=DiceType.D8,
        damageType=DamageType.SLASHING,
    )
    write_party_campaign(
        tmp_path,
        "dispatched-attack-test",
        PartyMemberConfig(
            id="player-1",
            name="Source",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)], attacks=[longsword]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Initial Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Attack Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([15, 8, 2])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)
    room = server.get_or_create_room("dispatched-attack-test")
    room.scheduled_effects["player-2"] = [ActiveScheduledEffect(
        id=ScheduledEffectId(20, EffectNodeId((0,))),
        sourceSheetId="player-1",
        targetSheetId="player-3",
        sourceLabel="Triggered Attack",
        effect=ScheduledEffect(
            ResolutionEventType.DAMAGE_APPLIED,
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON, AbilityType.DEXTERITY),
                onHit=ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
            ),
        ),
    )]

    attack = client.post(
        "/api/rooms/dispatched-attack-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longsword"
    ).json()["roll"]
    resolution = client.post(
        f"/api/rooms/dispatched-attack-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["resolution"]
    attack_target = client.get(
        "/api/rooms/dispatched-attack-test/sheet/player-3?playerKey=player-3"
    ).json()["sheet"]

    triggered_roll = next(roll for roll in resolution["responseRolls"] if roll["label"] == "Attack Roll")
    assert triggered_roll["dice"] == [2]
    assert triggered_roll["total"] == 4
    assert "prone" not in attack_target["conditions"]


def test_true_strike_roll_endpoints_use_selected_weapon_and_damage_type(tmp_path, monkeypatch) -> None:
    true_strike = wizard_spell_entry(SpellId.TRUE_STRIKE)
    assert true_strike is not None
    write_party_campaign(
        tmp_path,
        "true-strike-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)],
                spells=[true_strike],
                attacks=[AttackAction("longsword", "Longsword", AbilityType.STRENGTH, 1, DiceType.D8, damageType=DamageType.SLASHING)],
                equipment=[EquipmentItem(id="longsword", name="Longsword", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(armorClass=10),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([10, 5, 3])
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    sheet_response = client.get("/api/rooms/true-strike-test/sheet/player-1?playerKey=player-1")
    attack = client.post("/api/rooms/true-strike-test/sheet/player-1/spells/trueStrike/rolls/weapon-attack?playerKey=player-1&equipmentInstanceId=longsword&choiceIndex=0")
    invalid_weapon = client.post("/api/rooms/true-strike-test/sheet/player-1/spells/trueStrike/rolls/weapon-attack?playerKey=player-1&equipmentInstanceId=club&choiceIndex=0")
    resolution = client.post(
        f"/api/rooms/true-strike-test/rolls/{attack.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )

    assert sheet_response.status_code == 200
    assert [control["label"] for control in sheet_response.json()["sheet"]["spells"][0]["controls"]["actions"]] == [
        "Cast Longsword",
    ]
    assert attack.status_code == 200
    assert attack.json()["roll"]["source"]["sourceId"] == "trueStrike"
    assert attack.json()["roll"]["label"] == "True Strike"
    assert attack.json()["roll"]["boundAttackId"] == "longsword"
    assert attack.json()["roll"]["damageType"] == "slashing"
    assert [component["damageType"] for component in attack.json()["roll"]["damageComponents"]] == ["slashing", "radiant"]
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"]["current"] == 18
    assert invalid_weapon.status_code == 400


def test_shillelagh_persists_bound_weapon_and_selects_attack_modification(tmp_path, monkeypatch) -> None:
    shillelagh = spell_entry(SpellId.SHILLELAGH)
    assert shillelagh is not None
    shillelagh = replace(
        shillelagh,
        status=SpellStatus(
            source=SpellSource.MAGIC_INITIATE,
            castingAbility=AbilityType.WISDOM,
        ),
    )
    write_party_campaign(
        tmp_path,
        "shillelagh-test",
        PartyMemberConfig(
            id="player-1",
            name="Caster",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=5)],
                spells=[shillelagh],
                attacks=[AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4, damageType=DamageType.BLUDGEONING)],
                equipment=[EquipmentItem(id="club", name="Club", definitionId=EquipmentId.CLUB, itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 5)
    client = TestClient(server.app)

    cast = client.post(
        "/api/rooms/shillelagh-test/sheet/player-1/spells/shillelagh/rolls/effect?playerKey=player-1&equipmentInstanceId=club"
    )
    resolved = client.post(
        f"/api/rooms/shillelagh-test/rolls/{cast.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-1"
    )
    sheet = client.get("/api/rooms/shillelagh-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    option = enum_key(WeaponAttackOptionId.SPELLCASTING_ABILITY_AND_ALTERNATE_DAMAGE_TYPE)
    attack = client.post(
        f"/api/rooms/shillelagh-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=club&weaponOption={option}"
    )
    active = sheet["ongoingEffects"][0]
    removed = client.post(
        "/api/rooms/shillelagh-test/sheet/player-1/ongoing-effects/remove?playerKey=player-1",
        json={
            "resolutionSeed": active["id"]["resolutionSeed"],
            "effectNodePath": active["id"]["effectNodeId"]["path"],
        },
    )

    recast = client.post(
        "/api/rooms/shillelagh-test/sheet/player-1/spells/shillelagh/rolls/effect?playerKey=player-1&equipmentInstanceId=club"
    )
    client.post(
        f"/api/rooms/shillelagh-test/rolls/{recast.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-1"
    )
    released = client.post(
        "/api/rooms/shillelagh-test/sheet/player-1/equipment/club/slot?playerKey=player-1&slot=carried"
    )
    client.post(
        "/api/rooms/shillelagh-test/sheet/player-1/equipment/club/slot?playerKey=player-1&slot=mainHand"
    )
    rest_cast = client.post(
        "/api/rooms/shillelagh-test/sheet/player-1/spells/shillelagh/rolls/effect?playerKey=player-1&equipmentInstanceId=club"
    )
    client.post(
        f"/api/rooms/shillelagh-test/rolls/{rest_cast.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-1"
    )
    rested = client.post(
        "/api/rooms/shillelagh-test/sheet/rest?playerKey=dm&rest=shortRest"
    )

    assert cast.status_code == 200
    assert resolved.status_code == 200
    assert sheet["attacks"][0]["activeSpellConditions"] == ["shillelagh"]
    assert len(sheet["attacks"][0]["weaponAttackOptions"]) == 4
    assert attack.status_code == 200
    assert attack.json()["roll"]["damageType"] == "force"
    assert attack.json()["roll"]["damageComponents"][0]["die"] == "1d10"
    assert attack.json()["roll"]["modifierBreakdown"][0] == {
        "source": "Wisdom",
        "value": 4,
        "description": "",
    }
    assert removed.status_code == 200
    assert removed.json()["sheet"]["ongoingEffects"] == []
    assert released.status_code == 200
    assert released.json()["sheet"]["ongoingEffects"] == []
    rested_sheet = next(sheet for sheet in rested.json()["sheets"] if sheet["id"] == "player-1")
    assert rested_sheet["ongoingEffects"] == []


def test_weapon_spell_requirement_failures_are_logged(tmp_path, monkeypatch) -> None:
    true_strike = wizard_spell_entry(SpellId.TRUE_STRIKE)
    shillelagh = spell_entry(SpellId.SHILLELAGH)
    assert true_strike is not None
    assert shillelagh is not None
    write_party_campaign(
        tmp_path,
        "weapon-spell-block-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)],
                spells=[true_strike, shillelagh],
                attacks=[
                    AttackAction("longsword", "Longsword", AbilityType.STRENGTH, 1, DiceType.D8, damageType=DamageType.SLASHING),
                    AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4, damageType=DamageType.BLUDGEONING),
                ],
                equipment=[
                    EquipmentItem(id="longsword", name="Longsword", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.CARRIED),
                    EquipmentItem(id="club", name="Club", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.CARRIED),
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    true_strike_blocked = client.post("/api/rooms/weapon-spell-block-test/sheet/player-1/spells/trueStrike/rolls/weapon-attack?playerKey=player-1&equipmentInstanceId=longsword&choiceIndex=1")
    shillelagh_blocked = client.post("/api/rooms/weapon-spell-block-test/sheet/player-1/spells/shillelagh/rolls/effect?playerKey=player-1&equipmentInstanceId=club")
    history = client.get("/api/rooms/weapon-spell-block-test/sheet?playerKey=player-1").json()["rollHistory"]

    assert true_strike_blocked.status_code == 400
    assert shillelagh_blocked.status_code == 400
    assert [entry["entryType"] for entry in history] == ["rollBlocked", "rollBlocked"]
    assert history[0]["roll"]["label"] == "Bound Weapon Attack blocked: Selected weapon is not eligible for this spell"
    assert history[1]["roll"]["label"] == "Spell Effect blocked: Selected weapon is not eligible for this spell"


def test_hasted_target_rolls_dexterity_spell_saves_with_advantage(tmp_path, monkeypatch) -> None:
    burning_hands = wizard_spell_entry(SpellId.BURNING_HANDS)
    assert burning_hands is not None
    write_party_campaign(
        tmp_path,
        "hasted-save-test",
        PartyMemberConfig(
            id="player-1",
            name="Evoker",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[burning_hands]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Hasted Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)], conditions=[ConditionType.HASTED]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20_rolls = iter([5, 16])

    def fixed_roll(minimum: int, maximum: int) -> int:
        if maximum == 20:
            return next(d20_rolls)
        if maximum == 6:
            return 4
        return 1

    monkeypatch.setattr(random, "randint", fixed_roll)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/hasted-save-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/hasted-save-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    response_roll = resolution.json()["resolution"]["responseRolls"][0]

    assert damage_response.status_code == 200
    assert resolution.status_code == 200
    assert response_roll["die"] == "2d20kh1"
    assert response_roll["dice"] == [5, 16]
    assert response_roll["advantageConditions"] == ["hasted"]
    assert response_roll["total"] == 16
    assert "passes DC 14 Dexterity save with Advantage for half damage" in resolution.json()["resolution"]["outcome"]


def test_paralyzed_target_forces_dexterity_spell_save_failure(tmp_path, monkeypatch) -> None:
    burning_hands = wizard_spell_entry(SpellId.BURNING_HANDS)
    assert burning_hands is not None
    write_party_campaign(
        tmp_path,
        "paralyzed-save-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=3)], spells=[burning_hands]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=20, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)], conditions=[ConditionType.PARALYZED]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 20 if maximum == 20 else 2)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/paralyzed-save-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/paralyzed-save-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    body = resolution.json()["resolution"]

    assert damage_response.status_code == 200
    assert resolution.status_code == 200
    assert body["responseRolls"][0]["total"] == 25
    assert "fails DC 13 Dexterity save due to Paralyzed" in body["outcome"]
    assert body["targetHp"] == {"current": 24, "max": 30, "temporary": 0}


def test_damage_triggers_concentration_save_and_clears_sourced_conditions(tmp_path, monkeypatch) -> None:
    bless = spell_entry(SpellId.BLESS)
    assert bless is not None
    write_party_campaign(
        tmp_path,
        "concentration-save-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=16, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=5)], spells=[bless], conditions=[ConditionType.SYNAPTIC_STATIC]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Ally",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Attacker",
            maxHp=30,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                attacks=[AttackAction("main-hand", "Maul", AbilityType.STRENGTH, 4, DiceType.D6, damageType=DamageType.BLUDGEONING)],
                feats=[general_feat_feature(enum_key(GeneralFeatType.MAGE_SLAYER))],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 3)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 4)
    client = TestClient(server.app)

    bless_effect = client.post("/api/rooms/concentration-save-test/sheet/player-1/spells/bless/rolls/effect?playerKey=player-1")
    bless_roll = bless_effect.json()["roll"]
    bless_resolution = client.post(f"/api/rooms/concentration-save-test/rolls/{bless_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    cleric_after_bless = client.get("/api/rooms/concentration-save-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    ally_after_bless = client.get("/api/rooms/concentration-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    saved_data = json.loads((tmp_path / "concentration-save-test" / "saves" / "concentration-save-test.json").read_text(encoding="utf-8"))
    server.rooms.clear()
    cleric_after_reload = client.get("/api/rooms/concentration-save-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    damage = client.post("/api/rooms/concentration-save-test/sheet/player-3/rolls/damage?playerKey=dm&attackId=main-hand")
    damage_roll = damage.json()["roll"]
    damage_resolution = client.post(f"/api/rooms/concentration-save-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-1")
    cleric_after_damage = client.get("/api/rooms/concentration-save-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    ally_after_damage = client.get("/api/rooms/concentration-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    concentration_roll = next(roll for roll in damage_resolution.json()["resolution"]["responseRolls"] if roll["label"] == "Concentration Save")

    assert bless_effect.status_code == 200
    assert bless_resolution.status_code == 200
    assert bless_resolution.json()["resolution"]["concentrationUpdates"] == [
        {"sheetId": "player-1", "activeConcentration": {"spellId": "bless", "spellIdLabel": "Bless", "spellName": "Bless"}}
    ]
    assert cleric_after_bless["activeConcentration"] == {"spellId": "bless", "spellIdLabel": "Bless", "spellName": "Bless"}
    assert saved_data["activeConcentrations"]["player-1"]["spellId"] == "bless"
    assert saved_data["activeConcentrations"]["player-1"]["conditionSources"] == [
        {
            "targetSheetId": "player-2",
            "condition": "blessed",
            "spellId": "bless",
            "casterSheetId": "player-1",
            "wasAlreadyActive": False,
        }
    ]
    assert cleric_after_reload["activeConcentration"] == {"spellId": "bless", "spellIdLabel": "Bless", "spellName": "Bless"}
    assert "blessed" in ally_after_bless["conditions"]
    assert damage.status_code == 200
    assert damage_resolution.status_code == 200
    assert concentration_roll["sourceLabel"] == "Bless"
    assert concentration_roll["die"] == "2d20kl1"
    assert concentration_roll["dice"] == [4, 4]
    assert concentration_roll["total"] == 2
    assert {entry["source"] for entry in concentration_roll["modifierBreakdown"]} == {
        "Concentration Save",
        "Synaptic Static",
        "Mage Slayer",
    }
    assert "fails DC 10 Concentration save with Disadvantage; Bless ends and removes Blessed" in damage_resolution.json()["resolution"]["outcome"]
    assert damage_resolution.json()["resolution"]["concentrationUpdates"] == [{"sheetId": "player-1"}]
    assert "activeConcentration" not in cleric_after_damage
    assert "blessed" not in ally_after_damage["conditions"]


def test_outgoing_attack_damage_or_spell_cast_clears_invisibility(tmp_path, monkeypatch) -> None:
    mage_armor = wizard_spell_entry(SpellId.MAGE_ARMOR)
    assert mage_armor is not None
    attack = AttackAction("dagger", "Dagger", AbilityType.DEXTERITY, 1, DiceType.D4, damageType=DamageType.PIERCING)
    write_party_campaign(
        tmp_path,
        "invisibility-clear-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=3)], attacks=[attack], conditions=[ConditionType.INVISIBLE]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Damager",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=3)], attacks=[attack], conditions=[ConditionType.INVISIBLE]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Caster",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=12, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=3)], spells=[mage_armor], conditions=[ConditionType.INVISIBLE]),
        ),
        PartyMemberConfig(
            id="player-4",
            name="Checker",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=3)], attacks=[attack], conditions=[ConditionType.INVISIBLE]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 10)
    client = TestClient(server.app)

    attack_response = client.post("/api/rooms/invisibility-clear-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=dagger")
    damage_response = client.post("/api/rooms/invisibility-clear-test/sheet/player-2/rolls/damage?playerKey=player-2&attackId=dagger")
    spell_response = client.post("/api/rooms/invisibility-clear-test/sheet/player-3/spells/mageArmor/rolls/effect?playerKey=player-3")
    check_response = client.post("/api/rooms/invisibility-clear-test/sheet/player-4/rolls/ability-check?playerKey=player-4&ability=dexterity")

    assert attack_response.status_code == 200
    assert damage_response.status_code == 200
    assert spell_response.status_code == 200
    assert check_response.status_code == 200
    assert client.get("/api/rooms/invisibility-clear-test/sheet/player-1?playerKey=player-1").json()["sheet"]["conditions"] == []
    assert client.get("/api/rooms/invisibility-clear-test/sheet/player-2?playerKey=player-2").json()["sheet"]["conditions"] == []
    assert client.get("/api/rooms/invisibility-clear-test/sheet/player-3?playerKey=player-3").json()["sheet"]["conditions"] == []
    assert client.get("/api/rooms/invisibility-clear-test/sheet/player-4?playerKey=player-4").json()["sheet"]["conditions"] == ["invisible"]


def test_player_can_roll_tashas_hideous_laughter_effect_and_dm_can_preserve_roll(tmp_path, monkeypatch) -> None:
    tasha = wizard_spell_entry(SpellId.TASHA_S_HIDEOUS_LAUGHTER)
    assert tasha is not None
    write_party_campaign(
        tmp_path,
        "tasha-effect-test",
        PartyMemberConfig(
            id="player-1",
            name="Enchanter",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)],
                spells=[tasha],
                attacks=[
                    AttackAction(
                        "staff",
                        "Quarterstaff",
                        AbilityType.STRENGTH,
                        1,
                        DiceType.D6,
                        damageType=DamageType.BLUDGEONING,
                    )
                ],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=8, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    server_rolls = iter([1, 2, 20])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(server_rolls) if maximum == 20 else 4)
    client = TestClient(server.app)

    effect_response = client.post("/api/rooms/tasha-effect-test/sheet/player-1/spells/tashaSHideousLaughter/rolls/effect?playerKey=player-1")

    assert effect_response.status_code == 200
    effect_roll = effect_response.json()["roll"]
    assert effect_roll["source"]["sourceId"] == "tashaSHideousLaughter"
    assert effect_roll["source"]["actionId"] == "condition-0"
    assert effect_roll["label"] == "Spell Effect"
    assert effect_roll["damageSavingThrow"] == "wisdom"
    assert effect_roll["damageSaveDc"] == 15
    assert "pendingEffect" in effect_roll

    resolution = client.post(
        f"/api/rooms/tasha-effect-test/rolls/{effect_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2&preserveRoll=true"
    )
    target = client.get("/api/rooms/tasha-effect-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    pending = client.get("/api/rooms/tasha-effect-test/sheet?playerKey=dm").json()["pendingRolls"]
    resolution_body = resolution.json()["resolution"]

    assert resolution.status_code == 200
    assert set(target["conditions"]) >= {"prone", "incapacitated"}
    assert "Target fails DC 15 Wisdom save" in resolution_body["outcome"]
    assert "gains Prone; gains Incapacitated" in resolution_body["outcome"]
    assert len(resolution_body["responseRolls"]) == 1
    assert resolution_body["responseRolls"][0]["label"] == "Wisdom Save"
    assert resolution_body["responseRolls"][0]["total"] == 0
    assert effect_roll["id"] in {roll["id"] for roll in pending}
    assert any(roll["label"] == "Wisdom Save" for roll in pending)

    damage_response = client.post("/api/rooms/tasha-effect-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=staff")
    damage_roll = damage_response.json()["roll"]
    damage_resolution = client.post(f"/api/rooms/tasha-effect-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    cleared_target = client.get("/api/rooms/tasha-effect-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    damage_resolution_body = damage_resolution.json()["resolution"]

    assert damage_response.status_code == 200
    assert damage_resolution.status_code == 200
    assert set(cleared_target["conditions"]).isdisjoint({"prone", "incapacitated"})
    assert "passes DC 15 Wisdom save with Advantage after taking damage and ends Prone, and Incapacitated" in damage_resolution_body["outcome"]
    assert damage_resolution_body["responseRolls"][0]["dice"] == [2, 20]
    assert damage_resolution_body["responseRolls"][0]["die"] == "2d20kh1"
    assert damage_resolution_body["responseRolls"][0]["total"] == 19
    assert "advantageConditions" not in damage_resolution_body["responseRolls"][0]


def test_condition_spell_resolves_save_and_effect_as_one_action(tmp_path, monkeypatch) -> None:
    tasha = wizard_spell_entry(SpellId.TASHA_S_HIDEOUS_LAUGHTER)
    assert tasha is not None
    write_party_campaign(
        tmp_path,
        "staged-condition-save-test",
        PartyMemberConfig(
            id="player-1",
            name="Enchanter",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[tasha]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=8, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    client = TestClient(server.app)

    effect = client.post("/api/rooms/staged-condition-save-test/sheet/player-1/spells/tashaSHideousLaughter/rolls/effect?playerKey=player-1")
    effect_resolution = client.post(f"/api/rooms/staged-condition-save-test/rolls/{effect.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/staged-condition-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert effect.status_code == 200
    assert effect.json()["roll"]["damageSavingThrow"] == "wisdom"
    assert effect_resolution.status_code == 200
    assert set(target["conditions"]) == {"prone", "incapacitated"}


def test_calm_emotions_suppresses_existing_charmed_and_frightened_conditions(tmp_path, monkeypatch) -> None:
    calm_emotions = spell_entry(SpellId.CALM_EMOTIONS)
    assert calm_emotions is not None
    calm_emotions = replace(
        calm_emotions,
        status=SpellStatus(source=SpellSource.CLERIC, castingAbility=AbilityType.WISDOM),
    )
    write_party_campaign(
        tmp_path,
        "calm-emotions-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.CLERIC, level=3)],
                spells=[calm_emotions],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)],
                conditions=[ConditionType.CHARMED, ConditionType.FRIGHTENED],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    client = TestClient(server.app)

    effect_response = client.post(
        f"/api/rooms/calm-emotions-test/sheet/player-1/spells/{enum_key(SpellId.CALM_EMOTIONS)}/rolls/effect?playerKey=player-1"
    )
    effect_roll = effect_response.json()["roll"]
    resolution = client.post(
        f"/api/rooms/calm-emotions-test/rolls/{effect_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    target = client.get("/api/rooms/calm-emotions-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert effect_response.status_code == 200
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetConditions"] == ["charmed", "frightened", "calmEmotionsImmunity"]
    assert "gains Calm Emotions Immunity" in resolution.json()["resolution"]["outcome"]
    assert target["conditions"] == ["charmed", "frightened", "calmEmotionsImmunity"]
    assert target["suppressedConditions"] == ["charmed", "frightened"]


def test_spell_damage_saves_can_negate_and_damage_can_apply_conditions(tmp_path, monkeypatch) -> None:
    acid_splash = wizard_spell_entry(SpellId.ACID_SPLASH)
    ray_of_sickness = wizard_spell_entry(SpellId.RAY_OF_SICKNESS)
    assert acid_splash is not None
    assert ray_of_sickness is not None
    write_party_campaign(
        tmp_path,
        "spell-save-condition-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[acid_splash, ray_of_sickness]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=20, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)], savingThrowProficiencies=[AbilityType.DEXTERITY]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Protected Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=20, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                conditions=[ConditionType.PROTECTION_FROM_POISON],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 15 if maximum == 20 else 5)
    client = TestClient(server.app)

    acid_damage = client.post("/api/rooms/spell-save-condition-test/sheet/player-1/spells/acidSplash/rolls/damage?playerKey=player-1")
    acid_roll = acid_damage.json()["roll"]
    acid_resolution = client.post(f"/api/rooms/spell-save-condition-test/rolls/{acid_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target_after_acid = client.get("/api/rooms/spell-save-condition-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    acid_resolution_body = acid_resolution.json()["resolution"]

    assert acid_damage.status_code == 200
    assert acid_roll["damageSavingThrow"] == "dexterity"
    assert acid_roll["damageSaveOutcome"] == "negates"
    assert acid_resolution.status_code == 200
    assert target_after_acid["hp"] == {"current": 30, "max": 30, "temporary": 0}
    assert "passes DC 15 Dexterity save and takes no damage" in acid_resolution_body["outcome"]
    assert acid_resolution_body["responseRolls"][0]["label"] == "Dexterity Save"

    ray_damage = client.post("/api/rooms/spell-save-condition-test/sheet/player-1/spells/rayOfSickness/rolls/damage?playerKey=player-1&spellSlotLevel=2")
    ray_roll = ray_damage.json()["roll"]
    ray_resolution = client.post(f"/api/rooms/spell-save-condition-test/rolls/{ray_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target_after_ray = client.get("/api/rooms/spell-save-condition-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert ray_damage.status_code == 200
    assert ray_roll["die"] == "d20"
    assert ray_roll["damageComponents"][0]["die"] == "3d8"
    assert ray_roll["damageType"] == "poison"
    assert ray_roll["pendingEffect"]["onHit"]["effects"][1]["effect"]["condition"] == "poisoned"
    assert ray_resolution.status_code == 200
    assert target_after_ray["hp"] == {"current": 15, "max": 30, "temporary": 0}
    assert "poisoned" in target_after_ray["conditions"]

    protected_ray_damage = client.post("/api/rooms/spell-save-condition-test/sheet/player-1/spells/rayOfSickness/rolls/damage?playerKey=player-1&spellSlotLevel=2")
    protected_ray_roll = protected_ray_damage.json()["roll"]
    protected_ray_resolution = client.post(f"/api/rooms/spell-save-condition-test/rolls/{protected_ray_roll['id']}/resolve?playerKey=dm&targetSheetId=player-3")
    protected_target_after_ray = client.get("/api/rooms/spell-save-condition-test/sheet/player-3?playerKey=player-3").json()["sheet"]
    protected_ray_resolution_body = protected_ray_resolution.json()["resolution"]

    assert protected_ray_resolution.status_code == 200
    assert protected_target_after_ray["conditions"] == ["protectionFromPoison"]
    assert "resists Poisoned due to Protection From Poison" in protected_ray_resolution_body["outcome"]
    assert "gains Poisoned" not in protected_ray_resolution_body["outcome"]


def test_slow_applies_condition_penalties_and_blocks_reactions(tmp_path, monkeypatch) -> None:
    slow = wizard_spell_entry(SpellId.SLOW)
    assert slow is not None
    write_party_campaign(
        tmp_path,
        "slow-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[slow]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Guard",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=14, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                savingThrowProficiencies=[AbilityType.DEXTERITY],
                resources=[
                        ResourceTracker(
                        "reactionDice",
                        "Reaction Dice",
                        1,
                        1,
                        TimeEconomy.REACTION,
                            "A reaction roll.",
                            ResourceId.ILLUSORY_SELF,
                        rollActions=[RollAction(BattleMasterManeuverType.PARRY, BattleMasterManeuverType.PARRY, 1, DiceType.D8)],
                    )
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1 if maximum == 20 else 4)
    client = TestClient(server.app)

    effect_response = client.post("/api/rooms/slow-test/sheet/player-1/spells/slow/rolls/effect?playerKey=player-1")
    effect_roll = effect_response.json()["roll"]
    applied = client.post(f"/api/rooms/slow-test/rolls/{effect_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/slow-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    dexterity_save = client.post("/api/rooms/slow-test/sheet/player-2/rolls/saving-throw?playerKey=player-2&ability=dexterity")
    reaction_roll = client.post("/api/rooms/slow-test/sheet/player-2/resources/reactionDice/rolls/parry?playerKey=player-2")

    assert effect_response.status_code == 200
    assert effect_roll["pendingEffect"]["savingThrow"]["ability"] == "wisdom"
    assert effect_roll["pendingEffect"]["onFailure"]["effect"]["condition"] == "slowed"
    assert applied.status_code == 200
    assert target["conditions"] == ["slowed"]
    assert target["armorClass"] == 10
    assert ("Slowed", -2) in [(part["source"], part["value"]) for part in dexterity_save.json()["roll"]["modifierBreakdown"]]
    assert reaction_roll.status_code == 400
    assert reaction_roll.json()["detail"] == "Slowed creatures cannot take Reactions"
    blocked_entry = server.rooms["slow-test"].roll_history[-1]
    assert blocked_entry.entryType == RollLogEntryType.ROLL_BLOCKED
    assert blocked_entry.roll.sourceLabel == "Reaction Dice"
    assert blocked_entry.roll.label == "Parry blocked: Slowed prevents Reactions"


def test_incapacitated_condition_blocks_action_rolls_and_logs(tmp_path, monkeypatch) -> None:
    attack = AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4, damageType=DamageType.BLUDGEONING)
    write_party_campaign(
        tmp_path,
        "incapacitated-block-test",
        PartyMemberConfig(
            id="player-1",
            name="Target",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)], attacks=[attack], conditions=[ConditionType.INCAPACITATED]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/incapacitated-block-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=club")
    blocked_entry = server.rooms["incapacitated-block-test"].roll_history[-1]

    assert response.status_code == 400
    assert response.json()["detail"] == "Incapacitated creatures cannot take Actions, Bonus Actions, or Reactions"
    assert blocked_entry.entryType == RollLogEntryType.ROLL_BLOCKED
    assert blocked_entry.roll.sourceLabel == "Club"
    assert blocked_entry.roll.label == "Attack Roll blocked: Incapacitated prevents Actions, Bonus Actions, and Reactions"


def test_incapacitated_condition_breaks_concentration(tmp_path, monkeypatch) -> None:
    bless = spell_entry(SpellId.BLESS)
    assert bless is not None
    write_party_campaign(
        tmp_path,
        "incapacitated-concentration-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=24,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=16, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=3)], spells=[bless]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Ally",
            maxHp=24,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    bless_effect = client.post("/api/rooms/incapacitated-concentration-test/sheet/player-1/spells/bless/rolls/effect?playerKey=player-1")
    bless_roll = bless_effect.json()["roll"]
    client.post(f"/api/rooms/incapacitated-concentration-test/rolls/{bless_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    applied = client.post("/api/rooms/incapacitated-concentration-test/sheet/player-1/conditions/incapacitated?playerKey=player-1&active=true")
    caster = client.get("/api/rooms/incapacitated-concentration-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    ally = client.get("/api/rooms/incapacitated-concentration-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert bless_effect.status_code == 200
    assert applied.status_code == 200
    assert "activeConcentration" not in caster
    assert caster["conditions"] == ["incapacitated"]
    assert ally["conditions"] == []
    assert server.rooms["incapacitated-concentration-test"].active_concentrations == {}


def test_shield_applies_temporary_armor_class_condition(tmp_path, monkeypatch) -> None:
    shield = wizard_spell_entry(SpellId.SHIELD)
    assert shield is not None
    write_party_campaign(
        tmp_path,
        "shield-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=4)], spells=[shield]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    before = client.get("/api/rooms/shield-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    effect_response = client.post("/api/rooms/shield-test/sheet/player-1/spells/shield/rolls/effect?playerKey=player-1")
    effect_roll = effect_response.json()["roll"]
    applied = client.post(f"/api/rooms/shield-test/rolls/{effect_roll['id']}/resolve?playerKey=dm&targetSheetId=player-1")
    after = client.get("/api/rooms/shield-test/sheet/player-1?playerKey=player-1").json()["sheet"]

    assert effect_response.status_code == 200
    assert "pendingEffect" in effect_roll
    assert applied.status_code == 200
    assert after["conditions"] == ["shielded"]
    assert after["armorClass"] == before["armorClass"] + 5


def test_condition_based_spell_bonuses_project_on_character_sheet(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "spell-bonus-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=16, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)],
                armorClass=12,
                speed=30,
                conditions=[ConditionType.HASTED, ConditionType.LONGSTRIDER, ConditionType.MAGE_ARMOR, ConditionType.SHIELD_OF_FAITH],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Armored Wizard",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=16, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)],
                armorClass=12,
                speed=30,
                equipment=[
                    EquipmentItem(
                        id="leather",
                        name="Leather Armor",
                        itemType=EquipmentType.ARMOR,
                        slot=EquipmentSlot.ARMOR,
                        armorCategory=ArmorCategory.LIGHT,
                        armorClass=11,
                    )
                ],
                conditions=[ConditionType.HASTED, ConditionType.LONGSTRIDER, ConditionType.MAGE_ARMOR, ConditionType.SHIELD_OF_FAITH],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    unarmored = client.get("/api/rooms/spell-bonus-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    armored = client.get("/api/rooms/spell-bonus-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert unarmored["armorClass"] == 20
    assert unarmored["speed"] == 70
    assert armored["armorClass"] == 16
    assert armored["speed"] == 70


def test_slowed_somatic_spell_check_applies_once_to_attack_spells_and_to_cast_damage_spells(tmp_path, monkeypatch) -> None:
    chromatic_orb = wizard_spell_entry(SpellId.CHROMATIC_ORB)
    thunderwave = wizard_spell_entry(SpellId.THUNDERWAVE)
    assert chromatic_orb is not None
    assert thunderwave is not None
    write_party_campaign(
        tmp_path,
        "slow-somatic-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=4)],
                spells=[chromatic_orb, thunderwave],
                conditions=[ConditionType.SLOWED],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    somatic_checks = iter([2, 4])

    def fixed_roll(minimum: int, maximum: int) -> int:
        if maximum == 4:
            return next(somatic_checks)
        if maximum == 20:
            return 10
        return 6

    monkeypatch.setattr(random, "randint", fixed_roll)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/slow-somatic-test/sheet/player-1/spells/chromaticOrb/rolls/damage?playerKey=player-1")
    thunderwave_response = client.post("/api/rooms/slow-somatic-test/sheet/player-1/spells/thunderwave/rolls/damage?playerKey=player-1")

    history_labels = [entry.roll.label for entry in server.rooms["slow-somatic-test"].roll_history]
    assert damage_response.status_code == 200
    assert thunderwave_response.status_code == 200
    assert "Slowed somatic check succeeds on 1d4 (2); spell continues" in history_labels
    assert "Slowed somatic check succeeds on 1d4 (4); spell continues" in history_labels
    assert sum(1 for label in history_labels if label.startswith("Slowed somatic check succeeds")) == 2


def test_slowed_somatic_spell_failure_logs_and_blocks_spell(tmp_path, monkeypatch) -> None:
    thunderwave = wizard_spell_entry(SpellId.THUNDERWAVE)
    assert thunderwave is not None
    write_party_campaign(
        tmp_path,
        "slow-somatic-fail-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=20,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=4)],
                spells=[thunderwave],
                conditions=[ConditionType.SLOWED],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    client = TestClient(server.app)

    response = client.post("/api/rooms/slow-somatic-fail-test/sheet/player-1/spells/thunderwave/rolls/damage?playerKey=player-1")
    blocked_entry = server.rooms["slow-somatic-fail-test"].roll_history[-1]

    assert response.status_code == 400
    assert response.json()["detail"] == "Slowed somatic spell failed"
    assert blocked_entry.entryType == RollLogEntryType.ROLL_BLOCKED
    assert blocked_entry.roll.sourceLabel == "Thunderwave"
    assert blocked_entry.roll.label == "Spell Cast blocked: Slowed somatic delay fails on 1d4 (1)"


def test_prayer_of_healing_grants_short_rest_to_resolved_target(tmp_path, monkeypatch) -> None:
    prayer = spell_entry(SpellId.PRAYER_OF_HEALING)
    assert prayer is not None
    write_party_campaign(
        tmp_path,
        "prayer-rest-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=16, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=5)], spells=[prayer]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)],
                conditions=[ConditionType.PRONE],
                    resources=[ResourceTracker("short", "Short", 0, 2, TimeEconomy.SPECIAL, "short", ResourceId.ACTION_SURGE)],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 4)
    client = TestClient(server.app)
    room = server.get_or_create_room("prayer-rest-test")
    room.active_concentrations["player-2"] = ActiveConcentration(
        "player-2", SpellId.HUNTER_S_MARK, "Hunter’s Mark", [], markedTargetId="player-1", markHours=1,
    )
    room.hit_points["player-2"] = 5
    room.condition_durations["player-2"] = {ConditionType.PRONE: ConditionDuration.UNTIL_SHORT_REST}

    healing_response = client.post("/api/rooms/prayer-rest-test/sheet/player-1/spells/prayerOfHealing/rolls/healing?playerKey=player-1")
    healing_roll = healing_response.json()["roll"]
    resolution = client.post(f"/api/rooms/prayer-rest-test/rolls/{healing_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/prayer-rest-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert healing_response.status_code == 200
    assert "pendingEffect" in healing_roll
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"] == {"current": 16, "max": 30, "temporary": 0}
    assert "gains the benefits of a Short Rest" in resolution.json()["resolution"]["outcome"]
    assert target["activeConcentration"]["markSeconds"] == 3600
    assert room.rest_progress.trackedSeconds == 0
    assert target["resources"][0]["currentUses"] == 2
    assert target["conditions"] == []


@pytest.mark.parametrize("starting_hp", [1, 0])
def test_heal_removes_blinded_deafened_and_poisoned_from_resolved_target(tmp_path, monkeypatch, starting_hp) -> None:
    heal = spell_entry(SpellId.HEAL)
    assert heal is not None
    write_party_campaign(
        tmp_path,
        "heal-condition-removal-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=11)], spells=[heal]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=11)],
                conditions=[ConditionType.BLINDED, ConditionType.DEAFENED, ConditionType.POISONED, ConditionType.PRONE],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("heal-condition-removal-test")
    assert client.post("/api/rooms/heal-condition-removal-test/sheet/player-2/hp?playerKey=dm", json={"current": starting_hp}).is_success

    healing_response = client.post("/api/rooms/heal-condition-removal-test/sheet/player-1/spells/heal/rolls/healing?playerKey=player-1")
    healing_roll = healing_response.json()["roll"]
    resolution = client.post(f"/api/rooms/heal-condition-removal-test/rolls/{healing_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/heal-condition-removal-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert healing_response.status_code == 200
    assert "pendingEffect" in healing_roll
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"] == {"current": 60, "max": 60, "temporary": 0}
    assert "loses Blinded; loses Deafened; loses Poisoned" in resolution.json()["resolution"]["outcome"]
    assert target["conditions"] == ["prone"]
    assert "player-2" not in room.death_saves


def test_aid_increases_current_and_max_hit_points_until_long_rest(tmp_path, monkeypatch) -> None:
    aid = spell_entry(SpellId.AID)
    assert aid is not None
    write_party_campaign(
        tmp_path,
        "aid-max-hp-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=3)], spells=[aid]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("aid-max-hp-test")
    room.hit_points["player-2"] = 23

    healing_response = client.post("/api/rooms/aid-max-hp-test/sheet/player-1/spells/aid/rolls/healing?playerKey=player-1")
    healing_roll = healing_response.json()["roll"]
    resolution = client.post(f"/api/rooms/aid-max-hp-test/rolls/{healing_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/aid-max-hp-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    saved_data = json.loads((tmp_path / "aid-max-hp-test" / "saves" / "aid-max-hp-test.json").read_text(encoding="utf-8"))
    rest_response = client.post("/api/rooms/aid-max-hp-test/sheet/rest?playerKey=dm&rest=long")
    rested_target = next(sheet for sheet in rest_response.json()["sheets"] if sheet["id"] == "player-2")

    assert healing_response.status_code == 200
    assert healing_roll["total"] == 5
    assert "maxHitPointIncrease" not in healing_roll
    assert healing_roll["pendingEffect"] is not None
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"] == {"current": 28, "max": 45, "temporary": 0}
    assert "increases Hit Point maximum by 5" in resolution.json()["resolution"]["outcome"]
    assert target["hp"] == {"current": 28, "max": 45, "temporary": 0}
    assert saved_data["maxHitPointIncreases"]["player-2"] == [{
        "amount": 5,
        "source": typed_json_from_value(RollSource(SheetSectionType.SPELLS, "aid", "healing-0")),
        "sourceName": "Aid",
    }]
    assert rest_response.status_code == 200
    assert rested_target["hp"] == {"current": 40, "max": 40, "temporary": 0}


def test_heroism_applies_temp_hp_and_blocks_frightened_condition(tmp_path, monkeypatch) -> None:
    heroism = spell_entry(SpellId.HEROISM)
    fear = spell_entry(SpellId.FEAR)
    assert heroism is not None and fear is not None
    write_party_campaign(
        tmp_path,
        "heroism-fear-test",
        PartyMemberConfig(
            id="player-1",
            name="Bard",
            maxHp=24,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=16),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.BARD, level=3)], spells=[heroism, fear]),
        ),
        PartyMemberConfig(
            id="player-3",
            name="Fear Caster",
            maxHp=24,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=16),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.BARD, level=3)], spells=[fear]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=8, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    client = TestClient(server.app)

    temp_response = client.post("/api/rooms/heroism-fear-test/sheet/player-1/spells/heroism/rolls/temporary-hit-points?playerKey=player-1")
    assert temp_response.status_code == 409
    heroism_response = client.post(
        "/api/rooms/heroism-fear-test/sheet/player-1/protection/cast?playerKey=player-1&castKey=heroism&spellSlotLevel=1&confirmed=true",
        json=["player-2"],
    )
    assert heroism_response.is_success, heroism_response.text
    fear_response = client.post("/api/rooms/heroism-fear-test/sheet/player-3/spells/fear/rolls/effect?playerKey=player-3")
    fear_roll = fear_response.json()["roll"]
    fear_resolution = client.post(f"/api/rooms/heroism-fear-test/rolls/{fear_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/heroism-fear-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert target["hp"]["temporary"] == 0
    assert target["protections"] == ["Heroism · Immune to Frightened · 3 temporary HP at turn start"]
    assert fear_response.status_code == 200
    assert fear_resolution.status_code == 200
    assert "resists Frightened" in fear_resolution.json()["resolution"]["outcome"]
    assert target["conditions"] == []


def test_lesser_restoration_has_separate_condition_removal_rolls(tmp_path, monkeypatch) -> None:
    lesser_restoration = spell_entry(SpellId.LESSER_RESTORATION)
    assert lesser_restoration is not None
    write_party_campaign(
        tmp_path,
        "lesser-restoration-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=3)], spells=[lesser_restoration]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)],
                conditions=[ConditionType.BLINDED, ConditionType.DEAFENED, ConditionType.PARALYZED, ConditionType.POISONED, ConditionType.PRONE],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    healing_response = client.post("/api/rooms/lesser-restoration-test/sheet/player-1/spells/lesserRestoration/rolls/healing?playerKey=player-1&effectIndex=2")
    healing_roll = healing_response.json()["roll"]
    resolution = client.post(f"/api/rooms/lesser-restoration-test/rolls/{healing_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/lesser-restoration-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert healing_response.status_code == 200
    assert "pendingEffect" in healing_roll
    assert resolution.status_code == 200
    assert "loses Paralyzed" in resolution.json()["resolution"]["outcome"]
    assert target["conditions"] == ["blinded", "deafened", "poisoned", "prone"]


def test_harm_failed_save_reduces_max_hit_points_until_long_rest(tmp_path, monkeypatch) -> None:
    harm = spell_entry(SpellId.HARM)
    assert harm is not None
    write_party_campaign(
        tmp_path,
        "harm-max-hp-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=11)], spells=[harm]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=11)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 1 if maximum == 20 else 2)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/harm-max-hp-test/sheet/player-1/spells/harm/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/harm-max-hp-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    if "prompt" in resolution.json():
        resolution = client.post(f"/api/rooms/harm-max-hp-test/resolution-prompts/{resolution.json()['prompt']['id']}/respond?playerKey=dm&use=false")
    target = client.get("/api/rooms/harm-max-hp-test/sheet/player-2?playerKey=player-2").json()["sheet"]
    saved_data = json.loads((tmp_path / "harm-max-hp-test" / "saves" / "harm-max-hp-test.json").read_text(encoding="utf-8"))
    rest_response = client.post("/api/rooms/harm-max-hp-test/sheet/rest?playerKey=dm&rest=long")
    rested_target = next(sheet for sheet in rest_response.json()["sheets"] if sheet["id"] == "player-2")
    saved_after_rest = json.loads((tmp_path / "harm-max-hp-test" / "saves" / "harm-max-hp-test.json").read_text(encoding="utf-8"))
    server.rooms.clear()
    reloaded_target = client.get("/api/rooms/harm-max-hp-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert damage_response.status_code == 200
    assert "pendingEffect" in damage_roll
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"] == {"current": 32, "max": 32, "temporary": 0}
    assert "reduces Hit Point maximum by 28" in resolution.json()["resolution"]["outcome"]
    assert target["hp"] == {"current": 32, "max": 32, "temporary": 0}
    assert saved_data["maxHitPointReductions"]["player-2"] == [
        {
            "amount": 28,
            "source": typed_json_from_value(RollSource(SheetSectionType.SPELLS, "harm", "damage-0")),
            "sourceName": "Harm",
            "reset": "longRest",
        }
    ]
    assert rest_response.status_code == 200
    assert rested_target["hp"] == {"current": 60, "max": 60, "temporary": 0}
    assert saved_after_rest["maxHitPointReductions"] == {}
    assert reloaded_target["hp"] == {"current": 60, "max": 60, "temporary": 0}


def test_harm_successful_save_does_not_reduce_max_hit_points(tmp_path, monkeypatch) -> None:
    harm = spell_entry(SpellId.HARM)
    assert harm is not None
    write_party_campaign(
        tmp_path,
        "harm-save-test",
        PartyMemberConfig(
            id="player-1",
            name="Cleric",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=14, intelligence=10, wisdom=18, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CLERIC, level=11)], spells=[harm]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=60,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=11)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda minimum, maximum: 20 if maximum == 20 else 2)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/harm-save-test/sheet/player-1/spells/harm/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/harm-save-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/harm-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert damage_response.status_code == 200
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"] == {"current": 46, "max": 60, "temporary": 0}
    assert "Hit Point maximum is reduced" not in resolution.json()["resolution"]["outcome"]
    assert target["hp"] == {"current": 46, "max": 60, "temporary": 0}
    assert server.get_or_create_room("harm-save-test").max_hit_point_reductions == {}


def test_shatter_rolls_disadvantage_for_construct_targets(tmp_path, monkeypatch) -> None:
    shatter = wizard_spell_entry(SpellId.SHATTER)
    assert shatter is not None
    write_party_campaign(
        tmp_path,
        "shatter-construct-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[shatter]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Construct",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)], creatureTypes=[CreatureType.CONSTRUCT]),
        ),
    )
    rolls = iter([18, 2])
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls) if maximum == 20 else 4)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/shatter-construct-test/sheet/player-1/spells/shatter/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/shatter-construct-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    body = resolution.json()["resolution"]

    assert damage_response.status_code == 200
    assert damage_roll["damageSaveDisadvantageCreatureTypes"] == ["construct"]
    assert resolution.status_code == 200
    assert body["responseRolls"][0]["die"] == "2d20kl1"
    assert body["responseRolls"][0]["dice"] == [18, 2]
    assert "Constitution save with Disadvantage" in body["outcome"]


def test_damage_save_can_force_failure_for_creature_type(tmp_path, monkeypatch) -> None:
    blight = wizard_spell_entry(SpellId.BLIGHT)
    assert blight is not None
    write_party_campaign(
        tmp_path,
        "blight-plant-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=7)], spells=[blight]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Plant",
            maxHp=80,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=20, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.CREATURE, level=1)], creatureTypes=[CreatureType.PLANT]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 20 if maximum == 20 else 4)
    client = TestClient(server.app)

    damage_response = client.post("/api/rooms/blight-plant-test/sheet/player-1/spells/blight/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/blight-plant-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    body = resolution.json()["resolution"]

    assert damage_response.status_code == 200
    assert damage_roll["damageSaveForcedFailureCreatureTypes"] == ["plant"]
    assert resolution.status_code == 200
    assert body["responseRolls"][0]["dice"] == [20]
    assert "fails DC 14 Constitution save due to Plant" in body["outcome"]
    assert body["targetHp"]["current"] == 48


def test_vampiric_touch_heals_source_for_half_final_damage(tmp_path, monkeypatch) -> None:
    vampiric_touch = wizard_spell_entry(SpellId.VAMPIRIC_TOUCH)
    assert vampiric_touch is not None
    write_party_campaign(
        tmp_path,
        "vampiric-touch-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[vampiric_touch]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 15 if maximum == 20 else 4)
    client = TestClient(server.app)
    room = server.get_or_create_room("vampiric-touch-test")
    room.hit_points["player-1"] = 10

    damage_response = client.post("/api/rooms/vampiric-touch-test/sheet/player-1/spells/vampiricTouch/rolls/damage?playerKey=player-1")
    damage_roll = damage_response.json()["roll"]
    resolution = client.post(f"/api/rooms/vampiric-touch-test/rolls/{damage_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    caster = client.get("/api/rooms/vampiric-touch-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    target = client.get("/api/rooms/vampiric-touch-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert damage_response.status_code == 200
    assert "sourceHealing" not in damage_roll
    assert damage_roll["pendingEffect"] is not None
    assert damage_roll["label"] == "Vampiric Touch"
    assert damage_roll["die"] == "d20"
    assert damage_roll["damageComponents"][0]["die"] == "3d6"
    assert resolution.status_code == 200
    assert target["hp"] == {"current": 18, "max": 30, "temporary": 0}
    assert caster["hp"] == {"current": 16, "max": 30, "temporary": 0}
    assert "Wizard heals 6 hit points" in resolution.json()["resolution"]["outcome"]


def test_combined_vampiric_touch_attack_respects_uncanny_dodge_before_source_healing(tmp_path, monkeypatch) -> None:
    vampiric_touch = wizard_spell_entry(SpellId.VAMPIRIC_TOUCH)
    assert vampiric_touch is not None
    write_party_campaign(
        tmp_path,
        "vampiric-touch-uncanny-dodge-test",
        PartyMemberConfig(
            id="player-1",
            name="Wizard",
            maxHp=30,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=5)], spells=[vampiric_touch]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Rogue",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=18, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 15 if maximum == 20 else 4)
    client = TestClient(server.app)
    room = server.get_or_create_room("vampiric-touch-uncanny-dodge-test")
    room.hit_points["player-1"] = 10

    combined_roll = client.post(
        "/api/rooms/vampiric-touch-uncanny-dodge-test/sheet/player-1/spells/vampiricTouch/rolls/damage?playerKey=player-1"
    ).json()["roll"]
    prompt_response = client.post(
        f"/api/rooms/vampiric-touch-uncanny-dodge-test/rolls/{combined_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    prompt = prompt_response.json()["prompt"]
    final_response = client.post(
        f"/api/rooms/vampiric-touch-uncanny-dodge-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    )
    caster = client.get(
        "/api/rooms/vampiric-touch-uncanny-dodge-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    target = client.get(
        "/api/rooms/vampiric-touch-uncanny-dodge-test/sheet/player-2?playerKey=player-2"
    ).json()["sheet"]

    assert prompt["label"] == "Uncanny Dodge"
    assert final_response.status_code == 200
    assert target["hp"]["current"] == 24
    assert caster["hp"]["current"] == 13
    assert "halves the incoming damage" in final_response.json()["resolution"]["outcome"]


def test_player_can_roll_ability_check_and_saving_throw(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "ability-roll-test",
        PartyMemberConfig(
            id="player-1",
            name="Roll Fighter",
            maxHp=31,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=7)],
                savingThrowProficiencies=[AbilityType.STRENGTH, AbilityType.CONSTITUTION],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 11)

    check = client.post("/api/rooms/ability-roll-test/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=strength")
    save = client.post("/api/rooms/ability-roll-test/sheet/player-1/rolls/saving-throw?playerKey=player-1&ability=strength")

    assert check.status_code == 200
    check_roll = check.json()["roll"]
    assert check_roll["label"] == "Strength Check"
    assert check_roll["sourceLabel"] == "Strength"
    assert check_roll["source"] == {
        "section": "abilityScores",
        "sectionLabel": "Ability Scores",
        "sourceId": "strength",
        "actionId": "check",
    }
    assert check_roll["modifierBreakdown"] == [{"source": "Strength", "value": 3, "description": ""}]
    assert check_roll["total"] == 14

    assert save.status_code == 200
    save_roll = save.json()["roll"]
    assert save_roll["label"] == "Strength Save"
    assert save_roll["sourceLabel"] == "Strength"
    assert save_roll["source"]["actionId"] == "save"
    assert save_roll["modifierBreakdown"] == [{"source": "Strength", "value": 3, "description": ""}, {"source": "Proficiency", "value": 3, "description": ""}]
    assert save_roll["total"] == 17


def test_lucky_modifies_standalone_ability_checks_and_saving_throws(tmp_path, monkeypatch) -> None:
    lucky = general_feat_feature(enum_key(GeneralFeatType.LUCKY))
    assert lucky is not None
    write_party_campaign(
        tmp_path,
        "lucky-d20-test",
        PartyMemberConfig(
            id="player-1",
            name="Lucky Rogue",
            maxHp=20,
            abilityScores=AbilityScores(
                strength=10,
                dexterity=14,
                constitution=12,
                intelligence=10,
                wisdom=10,
                charisma=10,
            ),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)],
                feats=[lucky],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([4, 18, 3, 17])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)

    check_prompt = client.post(
        "/api/rooms/lucky-d20-test/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=dexterity"
    ).json()["prompt"]
    check = client.post(
        f"/api/rooms/lucky-d20-test/resolution-prompts/{check_prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["roll"]
    save_prompt = client.post(
        "/api/rooms/lucky-d20-test/sheet/player-1/rolls/saving-throw?playerKey=player-1&ability=wisdom"
    ).json()["prompt"]
    save = client.post(
        f"/api/rooms/lucky-d20-test/resolution-prompts/{save_prompt['id']}/respond?playerKey=player-1&use=true"
    ).json()["roll"]

    assert check_prompt["continuation"] == "storeRoll"
    assert check["d20TestType"] == "abilityCheck"
    assert check["dice"] == [4, 18]
    assert check["die"] == "2d20kh1"
    assert save["d20TestType"] == "savingThrow"
    assert save["dice"] == [3, 17]
    assert save["die"] == "2d20kh1"
    sheet = client.get("/api/rooms/lucky-d20-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    assert next(resource for resource in sheet["resources"] if resource["id"] == "luckPoints")["currentUses"] == 0


def test_ability_roll_rejects_unknown_ability() -> None:
    client = TestClient(server.app)

    response = client.post("/api/rooms/unknown-ability-test/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=luck")

    assert response.status_code == 404
    assert response.json()["detail"] == "Ability not found"


def test_player_can_update_owned_sheet_resource(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "resource-test",
        PartyMemberConfig(
            id="player-1",
            name="Resource Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            baseAbilityScores=AbilityScores(strength=14, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4, fightingStyles=[FightingStyleType.DEFENSE])],
                progressionGrants=[
                    *hit_point_grants(ClassType.FIGHTER, 8, 8, 8),
                    *ability_score_grants(ClassType.FIGHTER, 4, AbilityType.STRENGTH, 2),
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/resource-test/sheet/player-1/resources/actionSurge?playerKey=player-1&currentUses=0")
    sheet = client.get("/api/rooms/resource-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    action_surge = next(resource for resource in sheet["resources"] if resource["id"] == "actionSurge")

    assert response.status_code == 200
    assert action_surge["currentUses"] == 0


def test_sheet_resource_update_rejects_missing_resource(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "missing-resource-test",
        PartyMemberConfig(
            id="player-1",
            name="Resource Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyles=[FightingStyleType.DEFENSE])]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/missing-resource-test/sheet/player-1/resources/notAResource?playerKey=player-1&currentUses=0")

    assert response.status_code == 404
    assert response.json()["detail"] == "Resource not found"


def test_attack_resource_costs_are_validated_and_consumed_atomically(tmp_path, monkeypatch) -> None:
    ammunition_attack = AttackAction(
        id="ammunition-test",
        name="Ammunition Test",
        ability=AbilityType.DEXTERITY,
        damageDiceCount=1,
        damageDiceType=DiceType.D6,
        damageType=DamageType.PIERCING,
        attackRange=AttackRangeType.RANGED,
        weaponCategory=WeaponCategory.RANGED,
        resourceCosts=(
            ResourceCost(ResourceId.ARROWS, paymentScope=ResourcePaymentScope.PART),
            ResourceCost(ResourceId.BOLTS, paymentScope=ResourcePaymentScope.PART),
        ),
    )
    write_party_campaign(
        tmp_path,
        "atomic-ammunition-test",
        PartyMemberConfig(
            id="player-1",
            name="Archer",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                attacks=[ammunition_attack],
                resources=[
                    ResourceTracker("arrows", "Arrows", 1, 1, TimeEconomy.SPECIAL, "Arrow ammunition.", resource=ResourceId.ARROWS, kind=ResourceKind.AMMUNITION),
                    ResourceTracker("bolts", "Bolts", 0, 1, TimeEconomy.SPECIAL, "Bolt ammunition.", resource=ResourceId.BOLTS, kind=ResourceKind.AMMUNITION),
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: maximum)
    client = TestClient(server.app)

    blocked = client.post(
        "/api/rooms/atomic-ammunition-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=ammunition-test"
    )
    blocked_sheet = client.get(
        "/api/rooms/atomic-ammunition-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    assert blocked.status_code == 409
    assert "Bolts requires 1, but only 0 remain" in blocked.json()["detail"]
    assert {resource["id"]: resource["currentUses"] for resource in blocked_sheet["resources"]} == {
        "arrows": 1,
        "bolts": 0,
        "hitDieD10": 1,
        "heroicInspiration": 0,
    }

    client.post(
        "/api/rooms/atomic-ammunition-test/sheet/player-1/resources/bolts?playerKey=player-1&currentUses=1"
    )
    rolled = client.post(
        "/api/rooms/atomic-ammunition-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=ammunition-test"
    )
    spent_sheet = client.get(
        "/api/rooms/atomic-ammunition-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]

    assert rolled.status_code == 200
    assert {spend["resource"] for spend in rolled.json()["roll"]["resourcesSpent"]} == {"arrows", "bolts"}
    assert {
        resource["id"]: resource["currentUses"]
        for resource in spent_sheet["resources"]
        if resource["id"] in {"arrows", "bolts"}
    } == {"arrows": 0, "bolts": 0}


def test_sheet_endpoint_rejects_missing_visible_sheet() -> None:
    client = TestClient(server.app)

    response = client.get("/api/rooms/missing-sheet-test/sheet/not-a-sheet?playerKey=player-1")

    assert response.status_code == 404
    assert response.json()["detail"] == "Sheet not found"


def test_player_can_update_owned_sheet_conditions(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "condition-test",
        PartyMemberConfig(
            id="player-1",
            name="Condition Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Other Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    denied = client.post("/api/rooms/condition-test/sheet/player-1/conditions/prone?playerKey=player-2&active=true")
    applied = client.post("/api/rooms/condition-test/sheet/player-1/conditions/prone?playerKey=player-1&active=true")
    cleared = client.post("/api/rooms/condition-test/sheet/player-1/conditions/prone?playerKey=player-1&active=false")

    assert denied.status_code == 403
    assert applied.status_code == 200
    assert applied.json()["sheet"]["conditions"] == ["prone"]
    assert cleared.status_code == 200
    assert cleared.json()["sheet"]["conditions"] == []


def test_player_can_update_exhaustion_level_and_long_rest_reduces_it(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "exhaustion-level-test",
        PartyMemberConfig(
            id="player-1",
            name="Tired Fighter",
            maxHp=40,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Other Fighter",
            maxHp=40,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=5)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    denied = client.post("/api/rooms/exhaustion-level-test/sheet/player-1/exhaustion?playerKey=player-2&level=4")
    applied = client.post("/api/rooms/exhaustion-level-test/sheet/player-1/exhaustion?playerKey=player-1&level=4")
    dead = client.post("/api/rooms/exhaustion-level-test/sheet/player-1/exhaustion?playerKey=player-1&level=6")
    revived = client.post("/api/rooms/exhaustion-level-test/sheet/player-1/conditions/dead?playerKey=player-1&active=false")
    saved_data = json.loads((tmp_path / "exhaustion-level-test" / "saves" / "exhaustion-level-test.json").read_text(encoding="utf-8"))
    rest_response = client.post("/api/rooms/exhaustion-level-test/sheet/rest?playerKey=dm&rest=long")
    rested = next(sheet for sheet in rest_response.json()["sheets"] if sheet["id"] == "player-1")

    assert denied.status_code == 403
    assert applied.status_code == 200
    assert applied.json()["sheet"]["conditions"] == ["exhaustion"]
    assert applied.json()["sheet"]["exhaustionLevel"] == 4
    assert applied.json()["sheet"]["hp"] == {"current": 40, "max": 40, "temporary": 0}
    assert applied.json()["sheet"]["speed"] == 10
    assert dead.status_code == 200
    assert dead.json()["sheet"]["conditions"] == ["dead", "exhaustion"]
    assert revived.status_code == 200
    assert revived.json()["sheet"]["conditions"] == ["exhaustion"]
    assert saved_data["exhaustionLevels"] == {"player-1": 6}
    assert rest_response.status_code == 200
    assert rested["conditions"] == ["exhaustion"]
    assert rested["exhaustionLevel"] == 5
    assert rested["hp"] == {"current": 40, "max": 40, "temporary": 0}
    assert rested["speed"] == 5


def test_player_can_update_generated_sheet_conditions_without_manifest(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    applied = client.post("/api/rooms/generated-condition-test/sheet/player-1/conditions/prone?playerKey=player-1&active=true")
    sheet = client.get("/api/rooms/generated-condition-test/sheet/player-1?playerKey=player-1").json()["sheet"]

    assert applied.status_code == 200
    assert applied.json()["sheet"]["conditions"] == ["prone"]
    assert sheet["conditions"] == ["prone"]


def test_dm_can_update_generated_sheet_damage_defenses_without_manifest(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    denied = client.post("/api/rooms/generated-defense-test/sheet/player-1/defenses/resistance/fire?playerKey=player-1&active=true")
    applied = client.post("/api/rooms/generated-defense-test/sheet/player-1/defenses/resistance/fire?playerKey=dm&active=true")
    sheet = client.get("/api/rooms/generated-defense-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    cleared = client.post("/api/rooms/generated-defense-test/sheet/player-1/defenses/resistance/fire?playerKey=dm&active=false")

    assert denied.status_code == 403
    assert applied.status_code == 200
    assert applied.json()["sheet"]["damageResistances"] == ["fire"]
    assert applied.json()["sheet"]["damageResistancesLabel"] == ["Fire"]
    assert sheet["damageResistances"] == ["fire"]
    assert cleared.status_code == 200
    assert cleared.json()["sheet"]["damageResistances"] == []


def test_dm_can_update_sheet_damage_defenses(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "defense-test",
        PartyMemberConfig(
            id="player-1",
            name="Defense Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    denied = client.post("/api/rooms/defense-test/sheet/player-1/defenses/resistance/fire?playerKey=player-1&active=true")
    applied = client.post("/api/rooms/defense-test/sheet/player-1/defenses/resistance/fire?playerKey=dm&active=true")
    cleared = client.post("/api/rooms/defense-test/sheet/player-1/defenses/resistance/fire?playerKey=dm&active=false")

    assert denied.status_code == 403
    assert applied.status_code == 200
    assert applied.json()["sheet"]["damageResistances"] == ["fire"]
    assert applied.json()["sheet"]["damageResistancesLabel"] == ["Fire"]
    assert cleared.status_code == 200
    assert cleared.json()["sheet"]["damageResistances"] == []


def test_damage_defense_update_does_not_persist_condition_based_resistance(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "temporary-defense-test",
        PartyMemberConfig(
            id="player-1",
            name="Protected Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                conditions=[ConditionType.PROTECTION_FROM_POISON],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    applied = client.post("/api/rooms/temporary-defense-test/sheet/player-1/defenses/resistance/fire?playerKey=dm&active=true")
    cleared_condition = client.post("/api/rooms/temporary-defense-test/sheet/player-1/conditions/protectionFromPoison?playerKey=dm&active=false")

    assert applied.status_code == 200
    assert applied.json()["sheet"]["damageResistances"] == ["fire", "poison"]
    assert cleared_condition.status_code == 200
    assert cleared_condition.json()["sheet"]["damageResistances"] == ["fire"]


def test_sheet_conditions_are_loaded_from_party_manifest(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "condition-load-test",
        PartyMemberConfig(
            id="player-1",
            name="Condition Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                conditions=[ConditionType.FRIGHTENED, ConditionType.PRONE],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    sheet = client.get("/api/rooms/condition-load-test/sheet/player-1?playerKey=player-1").json()["sheet"]

    assert sheet["conditions"] == ["frightened", "prone"]


def test_only_dm_can_level_sheet(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "level-permission-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/level-permission-test/sheet/player-1/level?playerKey=player-1&delta=1")

    assert response.status_code == 403


def test_level_sheet_rejects_invalid_class(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "level-invalid-class-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Rogue",
            maxHp=10,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=14, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/level-invalid-class-test/sheet/player-1/level?playerKey=dm&delta=1&className=bard")

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid class"


def test_dm_cannot_level_up_with_unresolved_level_choices(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "level-gate-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/level-gate-test/sheet/player-1/level?playerKey=dm&delta=1")

    assert response.status_code == 400
    assert response.json()["detail"] == "Resolve pending level choices before leveling up: Hit Points, Ability Score Improvement, Fighter Skill Proficiencies, Martial Archetype, Fighting Style"


def test_level_one_fighter_must_choose_starting_fighting_style_before_level_up(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "level-one-style-gate-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/level-one-style-gate-test/sheet/player-1/level?playerKey=dm&delta=1")

    assert response.status_code == 400
    assert response.json()["detail"] == "Resolve pending level choices before leveling up: Fighter Skill Proficiencies, Fighting Style"


def test_player_can_apply_own_level_choice_but_not_other_sheets(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "player-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Choice Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Other Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    other_player = client.post('/api/rooms/player-choice-test/sheet/player-1/choices/fighterFightingStyles?playerKey=player-2', json={"values": ["defense"]})
    owner = client.post('/api/rooms/player-choice-test/sheet/player-1/choices/fighterFightingStyles?playerKey=player-1', json={"values": ["defense"]})

    assert other_player.status_code == 403
    assert owner.status_code == 200
    assert owner.json()["sheet"]["classes"][0]["fightingStyles"] == ["defense"]


def test_progression_choice_rejects_non_list_values(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "choice-values-test",
        PartyMemberConfig(
            id="player-1",
            name="Choice Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/choice-values-test/sheet/player-1/choices/fighterFightingStyles?playerKey=player-1', json={"values": "defense"})

    assert response.status_code == 400
    assert response.json()["detail"] == "Choice values must be a list"


def test_progression_choice_rejects_invalid_choice_id(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "invalid-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Choice Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/invalid-choice-test/sheet/player-1/choices/notAChoice?playerKey=player-1', json={"values": []})

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid progression choice"


def test_player_can_apply_fighter_ability_score_improvement(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="ASI Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/asi-choice-test/sheet/player-1/choices/fighterAbilityScoreImprovement?playerKey=player-1', json={"values": ["strength", "dexterity"]})
    sheet = response.json()["sheet"]

    assert response.status_code == 200
    assert sheet["abilityScores"]["strength"] == 17
    assert sheet["abilityScores"]["dexterity"] == 15
    assert "fighterAbilityScoreImprovement" not in {choice["id"] for choice in sheet["pendingChoices"]}


def test_player_can_apply_feat_ability_score_increase(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "feat-ability-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Defensive Duelist",
            maxHp=36,
            abilityScores=AbilityScores(strength=12, dexterity=16, constitution=14, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                progressionGrants=feat_grants(
                    ClassType.FIGHTER,
                    4,
                    GeneralFeatType.DEFENSIVE_DUELIST,
                ),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    before = client.get(
        "/api/rooms/feat-ability-choice-test/sheet/player-1?playerKey=player-1"
    ).json()["sheet"]
    choice = next(
        choice
        for choice in before["pendingChoices"]
        if choice["id"] == "featAbilityScoreIncrease"
    )
    response = client.post(
        "/api/rooms/feat-ability-choice-test/sheet/player-1/choices/featAbilityScoreIncrease?playerKey=player-1",
        json={"values": ["dexterity"]},
    )
    sheet = response.json()["sheet"]

    assert choice["choiceType"] == "featAbilityScoreIncrease"
    assert choice["options"] == [{"value": "dexterity", "label": "Dexterity"}]
    assert response.status_code == 200
    assert sheet["abilityScores"]["dexterity"] == 17
    assert "featAbilityScoreIncrease" not in {
        pending["id"] for pending in sheet["pendingChoices"]
    }


def test_fighter_ability_score_improvement_can_apply_plus_two_and_caps_at_twenty(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-cap-test",
        PartyMemberConfig(
            id="player-1",
            name="ASI Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=19, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/asi-cap-test/sheet/player-1/choices/fighterAbilityScoreImprovement?playerKey=player-1', json={"values": ["strength", "strength"]})
    sheet = response.json()["sheet"]

    assert response.status_code == 200
    assert sheet["abilityScores"]["strength"] == 20


def test_fighter_ability_score_improvement_updates_hp_when_constitution_modifier_changes(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-constitution-test",
        PartyMemberConfig(
            id="player-1",
            name="ASI Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            baseAbilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8, 8, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/asi-constitution-test/sheet/player-1/choices/fighterAbilityScoreImprovement?playerKey=player-1', json={"values": ["constitution", "constitution"]})
    sheet = response.json()["sheet"]

    assert response.status_code == 200
    assert sheet["abilityScores"]["constitution"] == 17
    assert sheet["hp"]["max"] == 40


def test_player_can_choose_feat_for_fighter_ability_score_improvement(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-feat-test",
        PartyMemberConfig(
            id="player-1",
            name="Feat Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=13),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/asi-feat-test/sheet/player-1/choices/fighterAbilityScoreImprovement?playerKey=player-1', json={"values": ["feat:actor"]})
    sheet = response.json()["sheet"]
    feats = {feature["id"]: feature for feature in sheet["features"]}

    assert response.status_code == 200
    assert feats["actor"]["name"] == "Actor"
    assert feats["actor"]["source"] == rule_source_label(RuleSource.PLAYERS_HANDBOOK_2024)
    assert "fighterAbilityScoreImprovement" not in {choice["id"] for choice in sheet["pendingChoices"]}


def test_ability_score_improvement_rejects_non_general_feat(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-origin-feat-test",
        PartyMemberConfig(
            id="player-1",
            name="Feat Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/asi-origin-feat-test/sheet/player-1/choices/fighterAbilityScoreImprovement?playerKey=player-1', json={"values": ["feat:alert"]})

    assert response.status_code == 400
    assert response.json()["detail"] == "That feat is not available from this progression choice"


def test_fighter_ability_score_improvement_rejects_duplicate_feat(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-duplicate-feat-test",
        PartyMemberConfig(
            id="player-1",
            name="Feat Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=13),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=6)],
                progressionGrants=feat_grants(ClassType.FIGHTER, 4, GeneralFeatType.ACTOR),
                feats=[
                    general_feat_feature("actor")
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post('/api/rooms/asi-duplicate-feat-test/sheet/player-1/choices/fighterAbilityScoreImprovement?playerKey=player-1', json={"values": ["feat:actor"]})

    assert response.status_code == 400


def test_tough_origin_feat_adds_hit_points_on_level_up(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "tough-level-up-test",
        PartyMemberConfig(
            id="player-1",
            name="Tough Fighter",
            maxHp=14,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyles=[FightingStyleType.DEFENSE])],
                baseSkills={
                    enum_key(SkillType.ATHLETICS): ProficiencyLevel.PROFICIENT,
                    enum_key(SkillType.PERCEPTION): ProficiencyLevel.PROFICIENT,
                },
                feats=[general_feat_feature("tough")],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    level_response = client.post("/api/rooms/tough-level-up-test/sheet/player-1/level?playerKey=dm&delta=1&className=fighter")
    hp_response = client.post("/api/rooms/tough-level-up-test/sheet/player-1/choices/hitPointIncrease?playerKey=dm", json={"values": ["fixed"]})

    assert level_response.status_code == 200
    assert hp_response.status_code == 200
    assert hp_response.json()["sheet"]["hp"]["max"] == 24


def test_dm_level_up_exposes_pending_fighter_choices_and_applies_them(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "level-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=2, fightingStyles=[FightingStyleType.DEFENSE])],
                baseSkills={
                    enum_key(SkillType.ATHLETICS): ProficiencyLevel.PROFICIENT,
                    enum_key(SkillType.PERCEPTION): ProficiencyLevel.PROFICIENT,
                },
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    leveled = client.post("/api/rooms/level-choice-test/sheet/player-1/level?playerKey=dm&delta=1")
    sheet = leveled.json()["sheet"]
    choices = {choice["id"]: choice for choice in sheet["pendingChoices"]}

    assert leveled.status_code == 200
    assert sheet["characterClass"]["level"] == 3
    assert {"hitPointIncrease", "fighterSubclass"} <= choices.keys()

    hp = client.post('/api/rooms/level-choice-test/sheet/player-1/choices/hitPointIncrease?playerKey=dm', json={"values": ["fixed"]})
    archetype = client.post('/api/rooms/level-choice-test/sheet/player-1/choices/fighterSubclass?playerKey=dm', json={"values": ["champion"]})
    final_sheet = archetype.json()["sheet"]

    assert hp.json()["sheet"]["hp"]["max"] == 20
    assert archetype.json()["sheet"]["classes"][0]["subclass"] == "champion"
    assert "fighterSubclass" not in {choice["id"] for choice in final_sheet["pendingChoices"]}


def test_level_down_prunes_unavailable_fighter_choices_and_hp(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "level-down-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=28,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[
                    CharacterClassLevel(
                        name=ClassType.FIGHTER,
                        level=3,
                        subclass=FighterSubclassType.CHAMPION,
                        fightingStyles=[FightingStyleType.DEFENSE],
                    )
                ],
                baseSkills={
                    enum_key(SkillType.ATHLETICS): ProficiencyLevel.PROFICIENT,
                    enum_key(SkillType.PERCEPTION): ProficiencyLevel.PROFICIENT,
                },
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/level-down-test/sheet/player-1/level?playerKey=dm&delta=-1")
    sheet = response.json()["sheet"]

    assert response.status_code == 200
    assert sheet["characterClass"]["level"] == 2
    assert "subclass" not in sheet["classes"][0]
    assert sheet["hp"]["max"] == 20

    releveled = client.post("/api/rooms/level-down-test/sheet/player-1/level?playerKey=dm&delta=1")
    releveled_sheet = releveled.json()["sheet"]

    assert releveled.status_code == 200
    assert "subclass" not in releveled_sheet["classes"][0]
    assert "fighterSubclass" in {
        choice["id"] for choice in releveled_sheet["pendingChoices"]
    }


def test_level_down_prunes_fighter_ability_score_improvements(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "asi-level-down-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=18, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            baseAbilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                progressionGrants=ability_score_grants(
                    ClassType.FIGHTER,
                    4,
                    AbilityType.STRENGTH,
                    2,
                ),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/asi-level-down-test/sheet/player-1/level?playerKey=dm&delta=-1")
    sheet = response.json()["sheet"]

    assert response.status_code == 200
    assert sheet["characterClass"]["level"] == 3
    assert sheet["abilityScores"]["strength"] == 16


def test_level_down_prunes_fighter_feat_improvements(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "feat-level-down-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
                progressionGrants=feat_grants(ClassType.FIGHTER, 4, GeneralFeatType.ACTOR),
                feats=[general_feat_feature("actor")],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/feat-level-down-test/sheet/player-1/level?playerKey=dm&delta=-1")
    sheet = response.json()["sheet"]

    assert response.status_code == 200
    assert sheet["characterClass"]["level"] == 3
    assert "actor" not in {feature["id"] for feature in sheet["features"]}


def test_wizard_level_up_preserves_existing_cantrips_before_new_cantrip_choice(tmp_path, monkeypatch) -> None:
    cantrip_ids = [SpellId.FIRE_BOLT, SpellId.LIGHT, SpellId.MAGE_HAND]
    prepared_ids = [SpellId.BURNING_HANDS, SpellId.SHIELD, SpellId.MAGIC_MISSILE, SpellId.CHARM_PERSON, SpellId.SLEEP, SpellId.FIND_FAMILIAR]
    spellbook_ids = [
        SpellId.BURNING_HANDS,
        SpellId.SHIELD,
        SpellId.MAGIC_MISSILE,
        SpellId.CHARM_PERSON,
        SpellId.SLEEP,
        SpellId.FIND_FAMILIAR,
        SpellId.ALARM,
        SpellId.COLOR_SPRAY,
        SpellId.CHROMATIC_ORB,
        SpellId.IDENTIFY,
    ]
    write_party_campaign(
        tmp_path,
        "wizard-cantrip-level-up-test",
        PartyMemberConfig(
            id="player-1",
            name="Level Wizard",
            maxHp=24,
            abilityScores=AbilityScores(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.WIZARD, level=3, subclass=WizardSubclassType.ABJURER)],
                baseSkills={
                    enum_key(SkillType.ARCANA): ProficiencyLevel.PROFICIENT,
                    enum_key(SkillType.HISTORY): ProficiencyLevel.PROFICIENT,
                },
                spells=[spell for spell_id in [*cantrip_ids, *prepared_ids] if (spell := wizard_spell_entry(spell_id)) is not None],
                spellbook=[spell for spell_id in spellbook_ids if (spell := wizard_spell_entry(spell_id)) is not None],
                progressionGrants=hit_point_grants(ClassType.WIZARD, 4, 4),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    leveled = client.post("/api/rooms/wizard-cantrip-level-up-test/sheet/player-1/level?playerKey=dm&delta=1&className=wizard")
    sheet = leveled.json()["sheet"]
    cantrip_choice = next(choice for choice in sheet["pendingChoices"] if choice["id"] == "wizardCantrips")

    assert leveled.status_code == 200
    assert cantrip_choice["selected"] == ["fireBolt", "light", "mageHand"]

    applied = client.post(
        "/api/rooms/wizard-cantrip-level-up-test/sheet/player-1/choices/wizardCantrips?playerKey=player-1",
        json={"values": [*cantrip_choice["selected"], "minorIllusion"]},
    )
    sheet = applied.json()["sheet"]
    cantrips = [spell["id"] for spell in sheet["spells"] if spell["source"] == "wizard" and spell["level"] == 0]

    assert applied.status_code == 200
    assert cantrips == ["fireBolt", "light", "mageHand", "minorIllusion"]
    assert "wizardCantrips" not in {choice["id"] for choice in sheet["pendingChoices"]}


def test_player_can_choose_eldritch_knight_spells(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "eldritch-spell-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Spell Fighter",
            maxHp=28,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=14, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3, subclass=FighterSubclassType.ELDRITCH_KNIGHT, fightingStyles=[FightingStyleType.DEFENSE])],
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post(
        '/api/rooms/eldritch-spell-choice-test/sheet/player-1/choices/eldritchKnightSpells?playerKey=player-1',
        json={"values": ["fireBolt", "mageHand", "shield", "magicMissile", "findFamiliar"]},
    )
    sheet = response.json()["sheet"]
    spells = {spell["id"]: spell for spell in sheet["spells"]}

    assert response.status_code == 200
    assert spells["fireBolt"]["level"] == 0
    assert spells["shield"]["castingAbility"] == "intelligence"
    assert spells["shield"]["source"] == "eldritchKnight"
    assert spells["findFamiliar"]["school"] == "conjuration"
    assert "eldritchKnightSpells" not in {choice["id"] for choice in sheet["pendingChoices"]}


def test_player_can_choose_arcane_trickster_spells(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "arcane-trickster-spell-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Spell Rogue",
            maxHp=24,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=14, intelligence=14, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=3, subclass=RogueSubclassType.ARCANE_TRICKSTER)],
                progressionGrants=hit_point_grants(ClassType.ROGUE, 7, 7),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post(
        '/api/rooms/arcane-trickster-spell-choice-test/sheet/player-1/choices/arcaneTricksterSpells?playerKey=player-1',
        json={"values": ["fireBolt", "mageHand", "mindSliver", "shield", "magicMissile", "charmPerson"]},
    )
    sheet = response.json()["sheet"]
    spells = {spell["id"]: spell for spell in sheet["spells"]}

    assert response.status_code == 200
    assert spells["mageHand"]["level"] == 0
    assert spells["shield"]["castingAbility"] == "intelligence"
    assert spells["charmPerson"]["source"] == "arcaneTrickster"
    assert "arcaneTricksterSpells" not in {choice["id"] for choice in sheet["pendingChoices"]}


def test_rogue_levels_into_soulknife_and_uses_homing_strikes(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "soulknife-journey-test",
        PartyMemberConfig(
            id="player-1",
            name="Journey Rogue",
            maxHp=10,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=14, intelligence=12, wisdom=12, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.ROGUE, level=1)],
                baseSkills={
                    enum_key(SkillType.SLEIGHT_OF_HAND): ProficiencyLevel.EXPERTISE,
                    enum_key(SkillType.STEALTH): ProficiencyLevel.EXPERTISE,
                    enum_key(SkillType.PERCEPTION): ProficiencyLevel.PROFICIENT,
                    enum_key(SkillType.INVESTIGATION): ProficiencyLevel.PROFICIENT,
                },
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 4)
    client = TestClient(server.app)

    sheet = None
    for _ in range(8):
        leveled = client.post("/api/rooms/soulknife-journey-test/sheet/player-1/level?playerKey=dm&delta=1&className=rogue")
        assert leveled.status_code == 200
        sheet = resolve_rogue_level_choices(client, "soulknife-journey-test")

    assert sheet is not None
    assert sheet["characterClass"]["name"] == "rogue"
    assert sheet["characterClass"]["level"] == 9
    assert sheet["abilityScores"]["dexterity"] == 20
    assert "rogueAbilityScoreImprovement" not in {choice["id"] for choice in sheet["pendingChoices"]}
    resources = {resource["id"]: resource for resource in sheet["resources"]}
    abilities = {ability["id"]: ability for ability in sheet["abilities"]}
    attacks = {attack["id"]: attack for attack in sheet["attacks"]}
    assert resources["psionicEnergyDice"]["maxUses"] == 8
    assert abilities[enum_key(RogueSubclassAbilityType.HOMING_STRIKES)]["resourceId"] == "soulknifePsionicEnergyDice"
    assert attacks[enum_key(RogueSubclassAttackType.PSYCHIC_BLADE)]["id"] == enum_key(RogueSubclassAttackType.PSYCHIC_BLADE)
    assert attacks[enum_key(RogueSubclassAttackType.PSYCHIC_BLADE)]["damageType"] == "psychic"

    roll = client.post(
        f"/api/rooms/soulknife-journey-test/sheet/player-1/abilities/{enum_key(RogueSubclassAbilityType.HOMING_STRIKES)}/rolls/{enum_key(RogueSubclassRollActionType.HOMING_STRIKES)}?playerKey=player-1"
    )
    updated_sheet = client.get("/api/rooms/soulknife-journey-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    psionic_energy = next(resource for resource in updated_sheet["resources"] if resource["id"] == "psionicEnergyDice")

    assert roll.status_code == 200
    assert roll.json()["roll"]["label"] == "Homing Strikes"
    assert roll.json()["roll"]["die"] == "1d8"
    assert roll.json()["roll"]["dice"] == [4]
    assert roll.json()["roll"]["resourcesSpent"] == [{
        "resource": "soulknifePsionicEnergyDice",
        "resourceLabel": "Soulknife Psionic Energy Dice",
        "label": "Psionic Energy Dice",
        "current": 7,
        "maximum": 8,
    }]
    assert psionic_energy["currentUses"] == 7


def test_eldritch_knight_spell_choice_rejects_wrong_counts(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "eldritch-spell-count-test",
        PartyMemberConfig(
            id="player-1",
            name="Spell Fighter",
            maxHp=28,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=14, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3, subclass=FighterSubclassType.ELDRITCH_KNIGHT, fightingStyles=[FightingStyleType.DEFENSE])],
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post(
        '/api/rooms/eldritch-spell-count-test/sheet/player-1/choices/eldritchKnightSpells?playerKey=player-1',
        json={"values": ["fireBolt", "mageHand", "minorIllusion", "shield", "magicMissile"]},
    )

    assert response.status_code == 400


def test_eldritch_knight_spell_choice_rejects_too_many_flexible_spells(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "eldritch-spell-school-test",
        PartyMemberConfig(
            id="player-1",
            name="Spell Fighter",
            maxHp=28,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=14, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3, subclass=FighterSubclassType.ELDRITCH_KNIGHT, fightingStyles=[FightingStyleType.DEFENSE])],
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post(
        '/api/rooms/eldritch-spell-school-test/sheet/player-1/choices/eldritchKnightSpells?playerKey=player-1',
        json={"values": ["fireBolt", "mageHand", "shield", "findFamiliar", "sleep"]},
    )

    assert response.status_code == 400


def test_level_down_prunes_eldritch_knight_spells(tmp_path, monkeypatch) -> None:
    from dnd_board.rules.classes.fighter.archetypes import eldritch_knight_catalog_spell

    write_party_campaign(
        tmp_path,
        "eldritch-spell-level-down-test",
        PartyMemberConfig(
            id="player-1",
            name="Spell Fighter",
            maxHp=58,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=14, wisdom=12, charisma=8),
            baseAbilityScores=AbilityScores(strength=14, dexterity=14, constitution=15, intelligence=14, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=7, subclass=FighterSubclassType.ELDRITCH_KNIGHT, fightingStyles=[FightingStyleType.DEFENSE])],
                progressionGrants=[
                    *hit_point_grants(ClassType.FIGHTER, 8, 8, 8, 8, 8, 8),
                    *ability_score_grants(ClassType.FIGHTER, 4, AbilityType.STRENGTH, 2),
                ],
                spells=[
                    eldritch_knight_catalog_spell("fireBolt"),
                    eldritch_knight_catalog_spell("mageHand"),
                    eldritch_knight_catalog_spell("shield"),
                    eldritch_knight_catalog_spell("magicMissile"),
                    eldritch_knight_catalog_spell("thunderwave"),
                    eldritch_knight_catalog_spell("absorbElements"),
                    eldritch_knight_catalog_spell("shatter"),
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    response = client.post("/api/rooms/eldritch-spell-level-down-test/sheet/player-1/level?playerKey=dm&delta=-1")
    sheet = response.json()["sheet"]
    spell_ids = {spell["id"] for spell in sheet["spells"]}

    assert response.status_code == 200
    assert sheet["characterClass"]["level"] == 6
    assert len(sheet["spells"]) == 6
    assert "shatter" not in spell_ids


def test_only_dm_can_rest_sheet_resources() -> None:
    client = TestClient(server.app)

    response = client.post("/api/rooms/rest-permission-test/sheet/rest?playerKey=player-1&rest=short")

    assert response.status_code == 403


def test_rest_sheet_resources_rejects_invalid_rest_type() -> None:
    client = TestClient(server.app)

    response = client.post("/api/rooms/rest-invalid-test/sheet/rest?playerKey=dm&rest=nap")

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid rest type"


def test_short_rest_resets_only_short_rest_resources(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "short-rest-test"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"short-rest-test","name":"Short Rest Test"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Rest Fighter",
                            maxHp=31,
                            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=9)]),
                        ),
                        PartyMemberConfig(
                            id="player-2",
                            name="Second Rest Fighter",
                            maxHp=31,
                            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=9)]),
                        ),
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("short-rest-test")
    for token_id in ("player-1", "player-2"):
        sheet = server.token_to_sheet(room.tokens[token_id], room.id)
        room.resource_uses[sheet.tokenId] = {resource.id: 0 for resource in sheet.resources}
        room.temporary_hit_points[sheet.tokenId] = 7

    response = client.post("/api/rooms/short-rest-test/sheet/rest?playerKey=dm&rest=short")
    sheets = {sheet["id"]: sheet for sheet in response.json()["sheets"]}
    resources = {resource["id"]: resource for resource in sheets["player-1"]["resources"]}
    second_resources = {resource["id"]: resource for resource in sheets["player-2"]["resources"]}

    assert response.status_code == 200
    assert resources["secondWind"]["currentUses"] == 1
    assert resources["secondWind"]["key"]["id"] == "secondWind"
    assert resources["secondWind"]["key"]["kind"] == "featureUse"
    assert resources["secondWind"]["state"]["resource"] == "secondWind"
    assert resources["secondWind"]["state"]["current"] == 1
    assert resources["secondWind"]["state"]["maximum"] == 3
    assert [recovery["trigger"] for recovery in resources["secondWind"]["recoveries"]] == ["shortRest", "longRest"]
    assert [recovery.get("amount") for recovery in resources["secondWind"]["recoveries"]] == [1, None]
    assert resources["actionSurge"]["currentUses"] == resources["actionSurge"]["maxUses"]
    assert resources["indomitable"]["currentUses"] == 0
    assert sheets["player-1"]["hp"]["temporary"] == 7
    assert second_resources["secondWind"]["currentUses"] == 1
    assert second_resources["actionSurge"]["currentUses"] == second_resources["actionSurge"]["maxUses"]
    assert second_resources["indomitable"]["currentUses"] == 0
    assert sheets["player-2"]["hp"]["temporary"] == 7
    assert any(
        entry.roll.label.startswith("Resources recovered: Second Wind 1/3")
        for entry in room.roll_history
    )


def test_short_rest_spends_multiclass_hit_dice_and_long_rest_restores_hp(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "hit-die-rest-test",
        PartyMemberConfig(
            id="player-1",
            name="Multiclass",
            maxHp=40,
            abilityScores=AbilityScores(10, 10, 14, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[
                CharacterClassLevel(ClassType.FIGHTER, 4),
                CharacterClassLevel(ClassType.ROGUE, 2),
            ]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("hit-die-rest-test")
    room.hit_points["player-1"] = 5
    room.resource_uses["player-1"] = {"hitDieD10": 2, "hitDieD8": 1}
    room.active_concentrations["player-1"] = ActiveConcentration("player-1", SpellId.BLESS, "Bless", [])
    rolls = iter([2, 4])
    monkeypatch.setattr("dnd_board.rules.rest.random.randint", lambda _minimum, _maximum: next(rolls))
    request = [
        {"sheetId": "player-1", "resourceId": "hitDieD10", "count": 1},
        {"sheetId": "player-1", "resourceId": "hitDieD8", "count": 1},
    ]

    invalid = client.post(
        "/api/rooms/hit-die-rest-test/sheet/rest?playerKey=dm&rest=short",
        json=[{"sheetId": "player-1", "resourceId": "hitDieD8", "count": 2}],
    )
    assert invalid.status_code == 400
    assert room.hit_points["player-1"] == 5
    assert room.resource_uses["player-1"] == {"hitDieD10": 2, "hitDieD8": 1}

    short = client.post("/api/rooms/hit-die-rest-test/sheet/rest?playerKey=dm&rest=short", json=request)
    assert short.status_code == 200
    sheet = short.json()["sheets"][0]
    resources = {resource["id"]: resource for resource in sheet["resources"]}
    assert sheet["hp"] == {"current": 15, "max": 40, "temporary": 0}
    assert resources["hitDieD10"]["currentUses"] == 1
    assert resources["hitDieD8"]["currentUses"] == 0
    assert "player-1" in room.active_concentrations
    assert any("4 healing" in entry.roll.label and entry.roll.dice == [2] for entry in room.roll_history)
    assert any("6 healing" in entry.roll.label and entry.roll.dice == [4] for entry in room.roll_history)

    long = client.post("/api/rooms/hit-die-rest-test/sheet/rest?playerKey=dm&rest=long")
    assert long.status_code == 200
    sheet = long.json()["sheets"][0]
    resources = {resource["id"]: resource for resource in sheet["resources"]}
    assert sheet["hp"] == {"current": 40, "max": 40, "temporary": 0}
    assert resources["hitDieD10"]["currentUses"] == 4
    assert resources["hitDieD8"]["currentUses"] == 2
    assert "player-1" not in room.active_concentrations
    server.rooms.clear()
    reloaded = client.get("/api/rooms/hit-die-rest-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    assert reloaded["hp"]["current"] == 40


def test_serialized_tracker_recovery_rules_override_definition_defaults() -> None:
    room = server.get_or_create_room("tracker-recovery-test")
    sheet = server.token_to_sheet(room.tokens["player-1"], room.id)
    sheet.resources = [
        ResourceTracker(
            "customActionSurge",
            "Custom Action Surge",
            0,
            3,
            TimeEconomy.SPECIAL,
            "Recover one use on a Short Rest.",
            resource=ResourceId.ACTION_SURGE,
            kind=ResourceKind.FEATURE_USE,
            recoveries=(ResourceRecovery(ResourceRecoveryTrigger.SHORT_REST, 1),),
        )
    ]

    recovered = reset_sheet_resources(room, sheet, RestType.SHORT_REST)

    assert room.resource_uses[sheet.tokenId] == {"customActionSurge": 1}
    assert recovered[0].resource == ResourceId.ACTION_SURGE
    assert recovered[0].current == 1


def test_long_rest_resets_short_and_long_rest_resources(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "long-rest-test"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"long-rest-test","name":"Long Rest Test"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Rest Fighter",
                            maxHp=31,
                            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=9)]),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("long-rest-test")
    sheet = server.token_to_sheet(room.tokens["player-1"], room.id)
    room.resource_uses[sheet.tokenId] = {resource.id: 0 for resource in sheet.resources}
    room.temporary_hit_points[sheet.tokenId] = 9

    response = client.post("/api/rooms/long-rest-test/sheet/rest?playerKey=dm&rest=long")
    rested_sheet = response.json()["sheets"][0]
    resources = {resource["id"]: resource for resource in rested_sheet["resources"]}

    assert response.status_code == 200
    assert all(
        resource["currentUses"] == resource["maxUses"]
        for resource in resources.values()
        if resource["id"] != enum_key(ResourceId.HEROIC_INSPIRATION)
    )
    assert resources[enum_key(ResourceId.HEROIC_INSPIRATION)]["currentUses"] == 0
    assert rested_sheet["hp"]["temporary"] == 0


def test_musician_rest_prompt_grants_shared_heroic_inspiration(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "musician-rest-test"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"musician-rest-test","name":"Musician Rest Test"}', encoding="utf-8")
    (party / "party.json").write_text(json.dumps(typed_json_from_value(PartyManifest(members=[
        PartyMemberConfig(
            id="player-1", name="Musician", maxHp=12,
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.ROGUE, 1)],
                feats=[general_feat_feature(enum_key(GeneralFeatType.MUSICIAN))],
                proficiencies=[ToolType.LUTE.value],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Ally Two", maxHp=12, sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.ROGUE, 1)])),
        PartyMemberConfig(id="player-3", name="Ally Three", maxHp=12, sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.ROGUE, 1)])),
    ]))), encoding="utf-8")
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("musician-rest-test")
    sheets = server.visible_sheets(room, server.Player("test-dm", "DM", "dm", None, room.id))
    untrained = [replace(sheet, proficiencies=[]) if sheet.id == "player-1" else sheet for sheet in sheets]
    assert prepare_rest(untrained, RestType.SHORT_REST, "dm", {}).prompts == {}
    wrong_tool = [replace(sheet, proficiencies=[ToolType.SMITHS_TOOLS.value]) if sheet.id == "player-1" else sheet for sheet in sheets]
    assert prepare_rest(wrong_tool, RestType.SHORT_REST, "dm", {}).prompts == {}

    staged = client.post("/api/rooms/musician-rest-test/sheet/rest?playerKey=dm&rest=short")
    assert staged.status_code == 200
    assert room.pending_rest is not None
    assert len(staged.json()["pendingRestPrompts"]) == 1
    prompt = staged.json()["pendingRestPrompts"][0]
    assert prompt["maximumTargets"] == 2
    assert {target["sheetId"] for target in prompt["targets"]} == {"player-2", "player-3"}
    assert client.post("/api/rooms/musician-rest-test/sheet/rest?playerKey=dm&rest=short").status_code == 409
    owner_view = client.get("/api/rooms/musician-rest-test/sheet?playerKey=player-1")
    assert len(owner_view.json()["pendingRestPrompts"]) == 1
    other_view = client.get("/api/rooms/musician-rest-test/sheet?playerKey=player-2")
    assert other_view.json()["pendingRestPrompts"] == []

    response_path = f"/api/rooms/musician-rest-test/sheet/rest/prompts/{prompt['id']}/respond"
    assert client.post(f"{response_path}?playerKey=player-2", json={"targetSheetIds": ["player-2"]}).status_code == 403
    assert client.post(f"{response_path}?playerKey=player-1", json={"targetSheetIds": ["player-2", "player-2"]}).status_code == 409
    answered = client.post(f"{response_path}?playerKey=player-1", json={"targetSheetIds": ["player-2", "player-3"]})
    assert answered.status_code == 200
    assert room.pending_rest is None
    resources_by_sheet = {
        sheet["id"]: {resource["id"]: resource for resource in sheet["resources"]}
        for sheet in answered.json()["sheets"]
    }
    for target_id in ("player-2", "player-3"):
        assert resources_by_sheet[target_id][enum_key(ResourceId.HEROIC_INSPIRATION)]["currentUses"] == 1
    assert resources_by_sheet["player-1"][enum_key(ResourceId.HEROIC_INSPIRATION)]["currentUses"] == 0
    assert client.post(f"{response_path}?playerKey=dm", json={"targetSheetIds": []}).status_code == 404
    assert any("grants Heroic Inspiration" in entry.roll.label for entry in room.roll_history)


def test_rest_clears_only_conditions_with_matching_durations(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    room = server.get_or_create_room("condition-rest-test")
    room.condition_overrides["player-1"] = [ConditionType.BLINDED, ConditionType.FRIGHTENED, ConditionType.PRONE]
    room.condition_durations["player-1"] = {
        ConditionType.BLINDED: ConditionDuration.UNTIL_SHORT_REST,
        ConditionType.FRIGHTENED: ConditionDuration.UNTIL_LONG_REST,
        ConditionType.PRONE: ConditionDuration.MANUAL,
    }

    short_rest = client.post("/api/rooms/condition-rest-test/sheet/rest?playerKey=dm&rest=short")
    after_short = client.get("/api/rooms/condition-rest-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    long_rest = client.post("/api/rooms/condition-rest-test/sheet/rest?playerKey=dm&rest=long")
    after_long = client.get("/api/rooms/condition-rest-test/sheet/player-1?playerKey=player-1").json()["sheet"]

    assert short_rest.status_code == 200
    assert after_short["conditions"] == ["frightened", "prone"]
    assert long_rest.status_code == 200
    assert after_long["conditions"] == ["prone"]


def test_sheet_roll_queue_keeps_one_pending_roll_per_source_and_resolves(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 10)
    room = server.get_or_create_room("sheet-roll-queue-test")
    dm_socket = FakeSocket()
    room.players["connection-1"] = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)

    attack = client.post("/api/rooms/sheet-roll-queue-test/sheet/player-1/rolls/attack?playerKey=player-1")
    damage = client.post("/api/rooms/sheet-roll-queue-test/sheet/player-1/rolls/damage?playerKey=player-1")
    pending = client.get("/api/rooms/sheet-roll-queue-test/sheet?playerKey=dm").json()["pendingRolls"]
    resolution = client.post(
        f"/api/rooms/sheet-roll-queue-test/rolls/{damage.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )

    assert attack.status_code == 200
    assert damage.status_code == 200
    assert damage.json()["roll"]["resolution"] == "applyDamage"
    assert damage.json()["roll"]["label"] == "Damage Roll"
    assert "iconUrl" not in damage.json()["roll"]
    assert {roll["id"] for roll in pending} == {attack.json()["roll"]["id"], damage.json()["roll"]["id"]}
    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["roll"]["id"] == damage.json()["roll"]["id"]
    assert [roll["id"] for roll in client.get("/api/rooms/sheet-roll-queue-test/sheet?playerKey=dm").json()["pendingRolls"]] == [attack.json()["roll"]["id"]]
    assert dm_socket.messages[-1]["type"] == "roll_resolved"


def test_player_can_clear_owned_sheet_pending_rolls(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 10)

    player_roll = client.post("/api/rooms/sheet-clear-rolls-test/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=strength")
    other_roll = client.post("/api/rooms/sheet-clear-rolls-test/sheet/player-2/rolls/ability-check?playerKey=player-2&ability=dexterity")
    denied = client.post("/api/rooms/sheet-clear-rolls-test/sheet/player-2/rolls/clear?playerKey=player-1")
    cleared = client.post("/api/rooms/sheet-clear-rolls-test/sheet/player-1/rolls/clear?playerKey=player-1")
    pending = client.get("/api/rooms/sheet-clear-rolls-test/sheet?playerKey=dm").json()["pendingRolls"]

    assert player_roll.status_code == 200
    assert other_roll.status_code == 200
    assert denied.status_code == 403
    assert cleared.status_code == 200
    assert [roll["tokenId"] for roll in pending] == ["player-2"]


def test_sheet_roll_history_keeps_duplicate_rolls_and_caps_at_ten(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 10)

    first_roll_ids = []
    for _ in range(11):
        response = client.post("/api/rooms/sheet-roll-history-test/sheet/player-1/rolls/attack?playerKey=player-1")
        assert response.status_code == 200
        first_roll_ids.append(response.json()["roll"]["id"])

    sheet_state = client.get("/api/rooms/sheet-roll-history-test/sheet?playerKey=dm").json()
    pending = sheet_state["pendingRolls"]
    history = sheet_state["rollHistory"]

    assert len(pending) == 1
    assert pending[0]["id"] == first_roll_ids[-1]
    assert len(history) == 10
    assert [entry["roll"]["id"] for entry in history] == first_roll_ids[1:]
    assert all(entry["entryType"] == "rollCreated" for entry in history)


def test_sheet_roll_history_logs_resolution_after_roll_creation(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 10)

    damage = client.post("/api/rooms/sheet-roll-resolution-history-test/sheet/player-1/rolls/damage?playerKey=player-1")
    resolution = client.post(
        f"/api/rooms/sheet-roll-resolution-history-test/rolls/{damage.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    )
    history = client.get("/api/rooms/sheet-roll-resolution-history-test/sheet?playerKey=dm").json()["rollHistory"]

    assert resolution.status_code == 200
    assert [entry["entryType"] for entry in history] == ["rollCreated", "rollResolved"]
    assert history[-1]["resolution"]["id"] == resolution.json()["resolution"]["id"]


def test_tactical_mind_roll_consumes_second_wind_and_has_own_pending_slot(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "tactical-mind-roll-test",
        PartyMemberConfig(
            id="player-1",
            name="Tactical Fighter",
            maxHp=36,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 7)

    attack = client.post("/api/rooms/tactical-mind-roll-test/sheet/player-1/rolls/attack?playerKey=player-1")
    tactical_mind = client.post("/api/rooms/tactical-mind-roll-test/sheet/player-1/abilities/tacticalMind/rolls/tacticalMind?playerKey=player-1")
    sheet = client.get("/api/rooms/tactical-mind-roll-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    pending = client.get("/api/rooms/tactical-mind-roll-test/sheet?playerKey=dm").json()["pendingRolls"]
    second_wind = next(resource for resource in sheet["resources"] if resource["id"] == "secondWind")

    assert attack.status_code == 200
    assert tactical_mind.status_code == 200
    roll = tactical_mind.json()["roll"]
    assert roll["label"] == "Tactical Mind"
    assert roll["sourceLabel"] == "Fighter"
    assert roll["resolution"] == "none"
    assert roll["die"] == "1d10"
    assert roll["diceType"] == "d10"
    assert roll["dice"] == [7]
    assert roll["resourcesSpent"] == [{
        "resource": "secondWind",
        "resourceLabel": "Second Wind",
        "label": "Second Wind",
        "current": 2,
        "maximum": 3,
    }]
    assert second_wind["currentUses"] == 2
    assert {pending_roll["id"] for pending_roll in pending} == {attack.json()["roll"]["id"], roll["id"]}


def test_fighter_sheet_exposes_tactical_mind_roll_action(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "tactical-mind-action-test",
        PartyMemberConfig(
            id="player-1",
            name="Tactical Fighter",
            maxHp=28,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=2, fightingStyles=[FightingStyleType.DEFENSE])],
                progressionGrants=hit_point_grants(ClassType.FIGHTER, 8),
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    sheet = client.get("/api/rooms/tactical-mind-action-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    tactical_mind = next(ability for ability in sheet["abilities"] if ability["id"] == "tacticalMind")

    assert tactical_mind["resourceId"] == "secondWind"
    assert any(action["id"] == "tacticalMind" and action["nameLabel"] == "Tactical Mind" for action in tactical_mind["rollActions"])


def test_superior_technique_roll_consumes_superiority_die(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "superior-technique-roll-test"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"superior-technique-roll-test","name":"Superior Technique Test"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Superior Technique Fighter",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=15, intelligence=10, wisdom=12, charisma=8),
                            sheet=PartyMemberSheet(
                                classes=[
                                    CharacterClassLevel(
                                        name=ClassType.FIGHTER,
                                        level=7,
                                        fightingStyle=FightingStyleType.SUPERIOR_TECHNIQUE,
                                    )
                                ]
                            ),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 5)

    response = client.post("/api/rooms/superior-technique-roll-test/sheet/player-1/abilities/ambush/rolls/ambush?playerKey=player-1")
    sheet = client.get("/api/rooms/superior-technique-roll-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    superiority_die = next(resource for resource in sheet["resources"] if resource["id"] == "superiorityDice")

    assert response.status_code == 200
    roll = response.json()["roll"]
    assert roll["label"] == "Ambush"
    assert roll["sourceLabel"] == "Battle Master"
    assert roll["die"] == "1d6"
    assert roll["diceType"] == "d6"
    assert roll["dice"] == [5]
    assert roll["resourcesSpent"] == [{
        "resource": "superiorityDice",
        "resourceLabel": "Superiority Dice",
        "label": "Superiority Dice",
        "current": 0,
        "maximum": 1,
    }]
    assert superiority_die["currentUses"] == 0


def test_cavalier_warding_maneuver_roll_consumes_resource(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "cavalier-campaign"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"cavalier-campaign","name":"Cavalier Campaign"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Cavalier",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=12, constitution=14, intelligence=10, wisdom=10, charisma=10),
                            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=7, subclass=FighterSubclassType.CAVALIER)]),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 6)
    client = TestClient(server.app)

    response = client.post("/api/rooms/cavalier-campaign/sheet/player-1/abilities/wardingManeuver/rolls/wardingManeuver?playerKey=player-1")
    sheet = client.get("/api/rooms/cavalier-campaign/sheet/player-1?playerKey=player-1").json()["sheet"]
    warding_maneuver = next(resource for resource in sheet["resources"] if resource["id"] == "wardingManeuver")

    assert response.status_code == 200
    roll = response.json()["roll"]
    assert roll["label"] == "Warding Maneuver"
    assert roll["sourceLabel"] == "Cavalier"
    assert roll["die"] == "1d8"
    assert roll["dice"] == [6]
    assert roll["resourcesSpent"][0]["current"] == 1
    assert warding_maneuver["currentUses"] == 1


def test_damage_roll_resolution_reduces_target_hp(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 8)
    room = server.get_or_create_room("sheet-damage-hp-test")
    target_starting_hp = server.token_to_sheet(room.tokens["player-2"], room.id).hp.max

    damage = client.post("/api/rooms/sheet-damage-hp-test/sheet/player-1/rolls/damage?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-damage-hp-test/rolls/{damage['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target_sheet = client.get("/api/rooms/sheet-damage-hp-test/sheet/player-2?playerKey=player-1").json()["sheet"]

    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"]["current"] == max(0, target_starting_hp - damage["total"])
    assert target_sheet["hp"]["current"] == max(0, target_starting_hp - damage["total"])


def test_damage_drops_character_unconscious_and_allows_death_saves(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "sheet-death-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=20,
            abilityScores=AbilityScores(strength=16, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)],
                attacks=[AttackAction("club", "Club", AbilityType.STRENGTH, 1, DiceType.D4, damageType=DamageType.BLUDGEONING)],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 8)
    client = TestClient(server.app)
    room = server.get_or_create_room("sheet-death-test")
    room.hit_points["player-2"] = 5

    damage = client.post("/api/rooms/sheet-death-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=club").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-death-test/rolls/{damage['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target_sheet = client.get("/api/rooms/sheet-death-test/sheet/player-2?playerKey=player-1").json()["sheet"]

    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetHp"]["current"] == 0
    assert "unconscious" in resolution.json()["resolution"]["targetConditions"]
    assert "dead" not in target_sheet["conditions"]
    assert "unconscious" in target_sheet["conditions"]
    assert target_sheet["speed"] == 0
    assert client.post("/api/rooms/sheet-death-test/sheet/player-2/rolls/death-saving-throw?playerKey=player-2").status_code == 200
    server.rooms.clear()
    assert server.get_or_create_room("sheet-death-test").death_saves["player-2"].failures == 1


def test_damage_roll_resolution_consumes_temporary_hp_first(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 6)
    room = server.get_or_create_room("sheet-temp-damage-test")
    room.temporary_hit_points["player-2"] = 4
    target_starting_hp = server.token_to_sheet(room.tokens["player-2"], room.id).hp.max

    damage = client.post("/api/rooms/sheet-temp-damage-test/sheet/player-1/rolls/damage?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-temp-damage-test/rolls/{damage['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target_sheet = client.get("/api/rooms/sheet-temp-damage-test/sheet/player-2?playerKey=player-1").json()["sheet"]

    assert resolution.status_code == 200
    expected_current = target_starting_hp - max(0, damage["total"] - 4)
    assert resolution.json()["resolution"]["targetHp"] == {"current": expected_current, "max": target_starting_hp, "temporary": 0}
    assert target_sheet["hp"] == {"current": expected_current, "max": target_starting_hp, "temporary": 0}


def test_damage_roll_resolution_applies_resistance_vulnerability_and_immunity(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "damage-defense-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                attacks=[
                    AttackAction(
                        id="acid",
                        name="Acid",
                        ability=AbilityType.STRENGTH,
                        damageDiceCount=1,
                        damageDiceType=DiceType.D10,
                        damageType=DamageType.ACID,
                    ),
                    AttackAction(
                        id="cold",
                        name="Cold",
                        ability=AbilityType.STRENGTH,
                        damageDiceCount=1,
                        damageDiceType=DiceType.D10,
                        damageType=DamageType.COLD,
                    ),
                    AttackAction(
                        id="fire",
                        name="Fire",
                        ability=AbilityType.STRENGTH,
                        damageDiceCount=1,
                        damageDiceType=DiceType.D10,
                        damageType=DamageType.FIRE,
                    ),
                ],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Defender",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                damageResistances=[DamageType.ACID],
                damageVulnerabilities=[DamageType.COLD],
                damageImmunities=[DamageType.FIRE],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 9)
    client = TestClient(server.app)

    acid_roll = client.post("/api/rooms/damage-defense-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=acid").json()["roll"]
    acid_resolution = client.post(f"/api/rooms/damage-defense-test/rolls/{acid_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    cold_roll = client.post("/api/rooms/damage-defense-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=cold").json()["roll"]
    cold_resolution = client.post(f"/api/rooms/damage-defense-test/rolls/{cold_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    fire_roll = client.post("/api/rooms/damage-defense-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=fire").json()["roll"]
    fire_resolution = client.post(f"/api/rooms/damage-defense-test/rolls/{fire_roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    defender = client.get("/api/rooms/damage-defense-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert acid_resolution.status_code == 200
    assert acid_resolution.json()["resolution"]["targetHp"]["current"] == 36
    assert "Acid resistance" in acid_resolution.json()["resolution"]["outcome"]
    assert cold_resolution.status_code == 200
    assert cold_resolution.json()["resolution"]["targetHp"]["current"] == 18
    assert "Cold vulnerability" in cold_resolution.json()["resolution"]["outcome"]
    assert fire_resolution.status_code == 200
    assert fire_resolution.json()["resolution"]["targetHp"]["current"] == 18
    assert "Fire immunity" in fire_resolution.json()["resolution"]["outcome"]
    assert defender["hp"]["current"] == 18
    assert defender["damageResistances"] == ["acid"]
    assert defender["damageVulnerabilities"] == ["cold"]
    assert defender["damageImmunities"] == ["fire"]


def test_damage_resistance_reduces_temporary_hp_loss(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "damage-defense-temp-test",
        PartyMemberConfig(
            id="player-1",
            name="Attacker",
            maxHp=20,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                attacks=[
                    AttackAction(
                        id="acid",
                        name="Acid",
                        ability=AbilityType.STRENGTH,
                        damageDiceCount=1,
                        damageDiceType=DiceType.D10,
                        damageType=DamageType.ACID,
                    )
                ],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Defender",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(damageResistances=[DamageType.ACID]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 9)
    client = TestClient(server.app)
    room = server.get_or_create_room("damage-defense-temp-test")
    room.temporary_hit_points["player-2"] = 6

    roll = client.post("/api/rooms/damage-defense-temp-test/sheet/player-1/rolls/damage?playerKey=player-1&attackId=acid").json()["roll"]
    response = client.post(f"/api/rooms/damage-defense-temp-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")

    assert response.status_code == 200
    assert response.json()["resolution"]["targetHp"] == {"current": 40, "max": 40, "temporary": 2}


def test_second_wind_roll_immediately_heals_source(monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 5)
    room = server.get_or_create_room("sheet-healing-test")
    room.hit_points["player-1"] = 10
    starting_sheet = server.token_to_sheet(room.tokens["player-1"], room.id)

    response = client.post("/api/rooms/sheet-healing-test/sheet/player-1/resources/secondWind/rolls/secondWindHeal?playerKey=player-1")
    healed_sheet = client.get("/api/rooms/sheet-healing-test/sheet/player-1?playerKey=player-1").json()["sheet"]
    pending = client.get("/api/rooms/sheet-healing-test/sheet?playerKey=dm").json()["pendingRolls"]

    assert response.status_code == 200
    roll = response.json()["roll"]
    second_wind = next(resource for resource in starting_sheet.resources if resource.id == "secondWind")
    assert roll["resolution"] == "healSelf"
    assert roll["resourcesSpent"] == [{
        "resource": "secondWind",
        "resourceLabel": "Second Wind",
        "label": "Second Wind",
        "current": second_wind.currentUses - 1,
        "maximum": second_wind.maxUses,
    }]
    assert response.json()["resolution"]["targetSheetId"] == "player-1"
    assert response.json()["logEntry"]["entryType"] == "rollResolved"
    assert healed_sheet["hp"]["current"] == min(starting_sheet.hp.max, 10 + roll["total"])
    assert pending == []

    client.post("/api/rooms/sheet-healing-test/sheet/player-1/resources/secondWind?playerKey=player-1&currentUses=0")
    blocked = client.post("/api/rooms/sheet-healing-test/sheet/player-1/resources/secondWind/rolls/secondWindHeal?playerKey=player-1")
    assert blocked.status_code == 409
    assert "Second Wind requires 1, but only 0 remain" in blocked.json()["detail"]


def test_reclaim_potential_roll_resolution_adds_temporary_hp(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 4)
    write_party_campaign(
        tmp_path,
        "sheet-temporary-healing-test",
        PartyMemberConfig(
            id="player-1",
            name="Echo",
            maxHp=40,
            abilityScores=AbilityScores(strength=14, dexterity=14, constitution=16, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=15, subclass=FighterSubclassType.ECHO_KNIGHT)]
            ),
        ),
    )

    roll = client.post("/api/rooms/sheet-temporary-healing-test/sheet/player-1/resources/reclaimPotential/rolls/reclaimPotential?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-temporary-healing-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-1")
    sheet = client.get("/api/rooms/sheet-temporary-healing-test/sheet/player-1?playerKey=player-1").json()["sheet"]

    assert resolution.status_code == 200
    assert roll["resolution"] == "applyTemporaryHitPoints"
    assert sheet["hp"] == {"current": 40, "max": 40, "temporary": 11}


def test_battle_master_rally_roll_resolution_adds_temporary_hp_to_ally(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 5)
    write_party_campaign(
        tmp_path,
        "sheet-rally-drop-test",
        PartyMemberConfig(
            id="player-1",
            name="Commander",
            maxHp=40,
            abilityScores=AbilityScores(strength=14, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=16),
            sheet=PartyMemberSheet(
                classes=[
                    CharacterClassLevel(
                        name=ClassType.FIGHTER,
                        level=3,
                        subclass=FighterSubclassType.BATTLE_MASTER,
                        classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.RALLY)],
                    )
                ],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Ally", maxHp=22, abilityScores=AbilityScores(10, 10, 10, 10, 10, 10), sheet=PartyMemberSheet()),
    )

    roll = client.post("/api/rooms/sheet-rally-drop-test/sheet/player-1/resources/superiorityDice/rolls/rally?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-rally-drop-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    ally = client.get("/api/rooms/sheet-rally-drop-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert roll["resolution"] == "applyTemporaryHitPoints"
    assert roll["total"] == 6
    assert roll["modifierBreakdown"] == [{"source": "Modifier", "value": 1, "description": ""}]
    assert ally["hp"] == {"current": 22, "max": 22, "temporary": 6}


def test_condition_roll_resolution_applies_condition_on_failed_save(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([4, 4, 1])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    write_party_campaign(
        tmp_path,
        "sheet-condition-drop-test",
        PartyMemberConfig(
            id="player-1",
            name="Archer",
            maxHp=40,
            abilityScores=AbilityScores(strength=10, dexterity=14, constitution=12, intelligence=18, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[
                    CharacterClassLevel(
                        name=ClassType.FIGHTER,
                        level=3,
                        subclass=FighterSubclassType.ARCANE_ARCHER,
                        classOptions=[ClassOptionSelection(ClassOptionKind.ARCANE_SHOT, ArcaneShotType.SHADOW_ARROW)],
                    )
                ]
            ),
        ),
        PartyMemberConfig(id="player-2", name="Target", maxHp=30, abilityScores=AbilityScores(10, 10, 10, 10, 8, 10), sheet=PartyMemberSheet()),
    )

    roll = client.post("/api/rooms/sheet-condition-drop-test/sheet/player-1/abilities/shadowArrow/rolls/shadowArrow?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-condition-drop-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    sheet = client.get("/api/rooms/sheet-condition-drop-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert "conditionEffects" not in roll
    assert roll["damageSaveDc"] == 14
    assert resolution.json()["resolution"]["responseRolls"][0]["label"] == "Wisdom Save"
    assert resolution.json()["resolution"]["responseRolls"][0]["sourceLabel"] == "Shadow Arrow"
    assert resolution.json()["resolution"]["targetConditions"] == ["blinded"]
    assert sheet["conditions"] == ["blinded"]
    pending = client.get("/api/rooms/sheet-condition-drop-test/sheet?playerKey=dm").json()["pendingRolls"]
    assert any(response_roll["tokenId"] == "player-2" and response_roll["label"] == "Wisdom Save" for response_roll in pending)


def test_resolution_records_and_resolves_each_reachable_saving_throw_node(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "nested-save-node-test",
        PartyMemberConfig(
            id="player-1",
            name="Source",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.WIZARD, level=1)]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([2, 3])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    client = TestClient(server.app)
    room = server.get_or_create_room("nested-save-node-test")
    pending = RollPayload(
        id="nested-save-roll",
        sheetId="player-1",
        tokenId="player-1",
        roller="player-1",
        source=RollSource(SheetSectionType.ABILITIES, "nestedSave", "effect"),
        sourceLabel="Nested Save",
        resolution=RollResolutionMode.NONE,
        label="Nested Save",
        iconUrl=None,
        dice=[],
        diceType=DiceType.D20,
        die="",
        modifier=0,
        modifierBreakdown=[],
        total=0,
        createdAt=1,
        pendingEffect=SequenceEffect([
            SavingThrowEffect(
                SavingThrow(AbilityType.DEXTERITY, DifficultyClass(DifficultyClassType.FIXED, fixedValue=20)),
                onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
            ),
            SavingThrowEffect(
                SavingThrow(AbilityType.CONSTITUTION, DifficultyClass(DifficultyClassType.FIXED, fixedValue=20)),
                onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.POISONED, ConditionOperation.ADD)),
            ),
        ]),
    )
    room.pending_rolls[server.roll_queue_key(pending)] = pending

    response = client.post(
        "/api/rooms/nested-save-node-test/rolls/nested-save-roll/resolve?playerKey=dm&targetSheetId=player-2"
    )
    resolution = response.json()["resolution"]

    assert [roll["label"] for roll in resolution["responseRolls"]] == ["Dexterity Save", "Constitution Save"]
    assert resolution["targetConditions"] == ["prone", "poisoned"]
    assert [entry["effectNodeId"]["path"] for entry in resolution["roll"]["effectInputs"]["rolls"]] == [[0], [1]]


def test_condition_roll_resolution_survives_sheet_poll_without_manifest(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    room = server.get_or_create_room("generated-condition-drop-test")
    roll = RollPayload(
        id="test-prone-roll",
        sheetId="player-1",
        tokenId="player-1",
        roller="player-1",
        source=RollSource(section=SheetSectionType.ABILITIES, sourceId="test-trip", actionId="test-trip"),
        sourceLabel="Test Trip",
        resolution=RollResolutionMode.NONE,
        label="Test Trip",
        iconUrl=None,
        dice=[1],
        diceType=DiceType.D6,
        die="1d6",
        modifier=0,
        modifierBreakdown=[],
        total=1,
        createdAt=1,
        damageSavingThrow=AbilityType.STRENGTH,
        damageSaveDc=30,
        damageSaveOutcome=SpellSaveOutcome.NEGATES,
        pendingEffect=SavingThrowEffect(
            SavingThrow(AbilityType.STRENGTH, DifficultyClass(DifficultyClassType.FIXED, fixedValue=30)),
            onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
        ),
    )
    room.pending_rolls[server.roll_queue_key(roll)] = roll

    resolution = client.post("/api/rooms/generated-condition-drop-test/rolls/test-prone-roll/resolve?playerKey=dm&targetSheetId=player-2")
    sheet = client.get("/api/rooms/generated-condition-drop-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert resolution.json()["resolution"]["targetConditions"] == ["prone"]
    assert sheet["conditions"] == ["prone"]


def test_protection_from_poison_grants_advantage_against_poisoned_condition(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([2, 19])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    room = server.get_or_create_room("poison-protection-save-test")
    room.condition_overrides["player-2"] = [ConditionType.PROTECTION_FROM_POISON]
    poison_roll = RollPayload(
        id="test-poison-roll",
        sheetId="player-1",
        tokenId="player-1",
        roller="player-1",
        source=RollSource(section=SheetSectionType.SPELLS, sourceId="test-poison", actionId="test-poison"),
        sourceLabel="Test Poison",
        resolution=RollResolutionMode.NONE,
        label="Test Poison",
        iconUrl=None,
        dice=[],
        diceType=DiceType.D20,
        die="",
        modifier=0,
        modifierBreakdown=[],
        total=0,
        createdAt=1,
        damageSavingThrow=AbilityType.CONSTITUTION,
        damageSaveDc=15,
        damageSaveOutcome=SpellSaveOutcome.NEGATES,
        pendingEffect=SavingThrowEffect(
            SavingThrow(AbilityType.CONSTITUTION, DifficultyClass(DifficultyClassType.FIXED, fixedValue=15)),
            onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.POISONED, ConditionOperation.ADD)),
        ),
    )
    room.pending_rolls[server.roll_queue_key(poison_roll)] = poison_roll

    resolution = client.post("/api/rooms/poison-protection-save-test/rolls/test-poison-roll/resolve?playerKey=dm&targetSheetId=player-2")
    body = resolution.json()["resolution"]
    sheet = client.get("/api/rooms/poison-protection-save-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert body["responseRolls"][0]["die"] == "2d20kh1"
    assert body["responseRolls"][0]["dice"] == [2, 19]
    assert body["targetConditions"] == ["protectionFromPoison"]
    assert "Constitution save with Advantage" in body["outcome"]
    assert sheet["damageResistances"] == ["poison"]
    assert sheet["damageResistancesLabel"] == ["Poison"]


def test_pushing_attack_triggers_visible_strength_save_without_condition(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([4, 1])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    write_party_campaign(
        tmp_path,
        "sheet-pushing-drop-test",
        PartyMemberConfig(
            id="player-1",
            name="Pusher",
            maxHp=40,
            abilityScores=AbilityScores(strength=18, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[
                    CharacterClassLevel(
                        name=ClassType.FIGHTER,
                        level=3,
                        subclass=FighterSubclassType.BATTLE_MASTER,
                        classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.PUSHING_ATTACK)],
                    )
                ],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Target", maxHp=30, abilityScores=AbilityScores(8, 10, 10, 10, 10, 10), sheet=PartyMemberSheet()),
    )

    roll = client.post("/api/rooms/sheet-pushing-drop-test/sheet/player-1/resources/superiorityDice/rolls/pushingAttack?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-pushing-drop-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    pending = client.get("/api/rooms/sheet-pushing-drop-test/sheet?playerKey=dm").json()["pendingRolls"]

    assert resolution.status_code == 200
    assert "conditionEffects" not in roll
    assert roll["damageSavingThrow"] == "strength"
    assert "Target fails DC 14 Strength save" in resolution.json()["resolution"]["outcome"]
    assert resolution.json()["resolution"]["targetConditions"] == []
    assert resolution.json()["resolution"]["responseRolls"][0]["label"] == "Strength Save"
    assert resolution.json()["resolution"]["responseRolls"][0]["sourceLabel"] == "Pushing Attack"
    assert any(response_roll["tokenId"] == "player-2" and response_roll["label"] == "Strength Save" for response_roll in pending)


def test_post_roll_inspiration_rerolls_losing_contested_check(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path, "inspired-contest-test",
        PartyMemberConfig(
            id="player-1", name="Grappler", maxHp=30,
            abilityScores=AbilityScores(strength=18, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(
                name=ClassType.FIGHTER, level=3, subclass=FighterSubclassType.BATTLE_MASTER,
                classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.GRAPPLING_STRIKE)],
            )]),
        ),
        PartyMemberConfig(
            id="player-2", name="Escaper", maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(resources=[ResourceTracker(
                enum_key(ResourceId.HEROIC_INSPIRATION), ResourceId.HEROIC_INSPIRATION.value,
                1, 1, TimeEconomy.SPECIAL, "Post-roll reroll", ResourceId.HEROIC_INSPIRATION,
            )]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    dice = iter([3, 10, 4, 19])
    monkeypatch.setattr(random, "randint", lambda _minimum, _maximum: next(dice))
    client = TestClient(server.app)
    resource_key = enum_key(ResourceId.HEROIC_INSPIRATION)

    roll = client.post("/api/rooms/inspired-contest-test/sheet/player-1/resources/superiorityDice/rolls/grapplingStrike?playerKey=player-1").json()["roll"]
    resolved = client.post(f"/api/rooms/inspired-contest-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")

    resolved = choose_inspiration(client, resolved, "player-2")
    assert resolved.status_code == 200
    resolution = resolved.json()["resolution"]
    assert resolution["responseRolls"][1]["dice"] == [19]
    assert resolution["responseRolls"][1]["dieReplacements"][0]["original"] == 4
    assert resolution["targetConditions"] == []
    assert resolution["roll"]["resourcesSpent"][-1]["ownerSheetId"] == "player-2"


def test_grappling_strike_resolves_contested_check_and_applies_grappled(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([3, 10, 4])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    write_party_campaign(
        tmp_path,
        "sheet-grapple-drop-test",
        PartyMemberConfig(
            id="player-1",
            name="Grappler",
            maxHp=40,
            abilityScores=AbilityScores(strength=18, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                baseSkills={enum_key(SkillType.ATHLETICS): ProficiencyLevel.PROFICIENT},
                classes=[
                    CharacterClassLevel(
                        name=ClassType.FIGHTER,
                        level=3,
                        subclass=FighterSubclassType.BATTLE_MASTER,
                        classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.GRAPPLING_STRIKE)],
                    )
                ],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Escaper",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=16, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(baseSkills={enum_key(SkillType.ACROBATICS): ProficiencyLevel.PROFICIENT}),
        ),
    )

    roll = client.post("/api/rooms/sheet-grapple-drop-test/sheet/player-1/resources/superiorityDice/rolls/grapplingStrike?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-grapple-drop-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    sheet = client.get("/api/rooms/sheet-grapple-drop-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert "conditionEffects" not in roll
    assert roll["pendingEffect"]["contest"]["sourceCheck"]["skill"] == "athletics"
    strength_athletics = f"{enum_label(AbilityType.STRENGTH)} ({enum_label(SkillType.ATHLETICS)})"
    dexterity_acrobatics = f"{enum_label(AbilityType.DEXTERITY)} ({enum_label(SkillType.ACROBATICS)})"
    assert {response_roll["label"] for response_roll in resolution.json()["resolution"]["responseRolls"]} == {
        strength_athletics,
        dexterity_acrobatics,
    }
    assert f"Grappler wins {strength_athletics}" in resolution.json()["resolution"]["outcome"]
    assert f"Escaper {dexterity_acrobatics}" in resolution.json()["resolution"]["outcome"]
    assert resolution.json()["resolution"]["targetConditions"] == ["grappled"]
    assert sheet["conditions"] == ["grappled"]


def test_grappling_strike_does_not_apply_grappled_when_target_wins_contest(tmp_path, monkeypatch) -> None:
    client = TestClient(server.app)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    rolls = iter([1, 2, 18])
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: next(rolls))
    write_party_campaign(
        tmp_path,
        "sheet-grapple-fail-drop-test",
        PartyMemberConfig(
            id="player-1",
            name="Grappler",
            maxHp=40,
            abilityScores=AbilityScores(strength=14, dexterity=10, constitution=12, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(
                classes=[
                    CharacterClassLevel(
                        name=ClassType.FIGHTER,
                        level=3,
                        subclass=FighterSubclassType.BATTLE_MASTER,
                        classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.GRAPPLING_STRIKE)],
                    )
                ],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Escaper",
            maxHp=30,
            abilityScores=AbilityScores(strength=10, dexterity=18, constitution=10, intelligence=10, wisdom=10, charisma=10),
            sheet=PartyMemberSheet(baseSkills={enum_key(SkillType.ACROBATICS): ProficiencyLevel.PROFICIENT}),
        ),
    )

    roll = client.post("/api/rooms/sheet-grapple-fail-drop-test/sheet/player-1/resources/superiorityDice/rolls/grapplingStrike?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/sheet-grapple-fail-drop-test/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    sheet = client.get("/api/rooms/sheet-grapple-fail-drop-test/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert "Grappler fails" in resolution.json()["resolution"]["outcome"]
    assert resolution.json()["resolution"]["targetConditions"] == []
    assert sheet["conditions"] == []


def test_sheet_endpoint_uses_party_manifest_stats(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "stat-campaign"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"stat-campaign","name":"Stat Campaign"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Configured Hero",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=13, intelligence=12, wisdom=10, charisma=8),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)

    response = TestClient(server.app).get("/api/rooms/stat-campaign/sheet?playerKey=player-1")

    assert response.status_code == 200
    sheet = response.json()["sheets"][0]
    assert sheet["name"] == "Configured Hero"
    assert sheet["hp"] == {"current": 31, "max": 31, "temporary": 0}
    assert sheet["abilityScores"]["strength"] == 16
    assert sheet["attacks"][0]["damageDie"] == "1d8"


def test_close_quarters_shooter_bonus_is_exposed_in_sheet_roll_payload(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "close-quarters-campaign"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"close-quarters-campaign","name":"Close Quarters Campaign"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Configured Fighter",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=13, intelligence=12, wisdom=10, charisma=8),
                            sheet=PartyMemberSheet(
                                classes=[
                                    CharacterClassLevel(
                                        name=ClassType.FIGHTER,
                                        level=1,
                                        fightingStyle=FightingStyleType.CLOSE_QUARTERS_SHOOTER,
                                    )
                                ],
                                attacks=[
                                    AttackAction(
                                        id="longbow",
                                        name="Longbow",
                                        ability=AbilityType.DEXTERITY,
                                        damageDiceCount=1,
                                        damageDiceType=DiceType.D8,
                                        damageType=DamageType.PIERCING,
                                        attackRange=AttackRangeType.RANGED,
                                        weaponCategory=WeaponCategory.RANGED,
                                        properties=[WeaponProperty.AMMUNITION, WeaponProperty.TWO_HANDED],
                                    )
                                ],
                            ),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 4)

    response = TestClient(server.app).post("/api/rooms/close-quarters-campaign/sheet/player-1/rolls/attack?playerKey=player-1&attackId=longbow")
    roll = response.json()["roll"]

    assert response.status_code == 200
    assert roll["modifier"] == 5
    assert [(part["source"], part["value"]) for part in roll["modifierBreakdown"]] == [("Dexterity", 2), ("Close Quarters Shooter", 1), ("Proficiency", 2)]


def test_equipment_slot_update_recalculates_fighting_style_armor_class(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "equipment-slot-campaign"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"equipment-slot-campaign","name":"Equipment Slot Campaign"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Configured Fighter",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=13, intelligence=12, wisdom=10, charisma=8),
                            sheet=PartyMemberSheet(
                                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.DEFENSE)],
                                equipment=[
                                    EquipmentItem(
                                        id="chain-mail",
                                        name="Chain Mail",
                                        itemType=EquipmentType.ARMOR,
                                        slot=EquipmentSlot.ARMOR,
                                        armorCategory=ArmorCategory.HEAVY,
                                        armorClass=16,
                                    ),
                                    EquipmentItem(
                                        id="shield",
                                        name="Shield",
                                        itemType=EquipmentType.SHIELD,
                                        slot=EquipmentSlot.OFF_HAND,
                                        armorClassBonus=2,
                                    ),
                                ],
                            ),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    starting_sheet = client.get("/api/rooms/equipment-slot-campaign/sheet/player-1?playerKey=player-1").json()["sheet"]
    unwield_shield = client.post("/api/rooms/equipment-slot-campaign/sheet/player-1/equipment/shield/slot?playerKey=player-1&slot=carried")
    unworn_armor = client.post("/api/rooms/equipment-slot-campaign/sheet/player-1/equipment/chain-mail/slot?playerKey=player-1&slot=carried")

    assert starting_sheet["armorClass"] == 19
    assert unwield_shield.json()["sheet"]["armorClass"] == 17
    assert unworn_armor.json()["sheet"]["armorClass"] == 12


def test_equipment_slot_update_rejects_missing_item_and_invalid_slots(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "equipment-slot-errors",
        PartyMemberConfig(
            id="player-1",
            name="Equipment Fighter",
            maxHp=12,
            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=13, intelligence=12, wisdom=10, charisma=8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.DEFENSE)],
                equipment=[
                    EquipmentItem(
                        id="chain-mail",
                        name="Chain Mail",
                        itemType=EquipmentType.ARMOR,
                        slot=EquipmentSlot.CARRIED,
                        armorCategory=ArmorCategory.HEAVY,
                        armorClass=16,
                    )
                ],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    missing = client.post("/api/rooms/equipment-slot-errors/sheet/player-1/equipment/missing/slot?playerKey=player-1&slot=armor")
    invalid_slot = client.post("/api/rooms/equipment-slot-errors/sheet/player-1/equipment/chain-mail/slot?playerKey=player-1&slot=leftPocket")
    invalid_for_item = client.post("/api/rooms/equipment-slot-errors/sheet/player-1/equipment/chain-mail/slot?playerKey=player-1&slot=mainHand")

    assert missing.status_code == 404
    assert missing.json()["detail"] == "Equipment item not found"
    assert invalid_slot.status_code == 400
    assert invalid_slot.json()["detail"] == "Invalid equipment slot"
    assert invalid_for_item.status_code == 400
    assert invalid_for_item.json()["detail"] == "Invalid slot for equipment item"


def test_unarmed_fighting_damage_die_updates_after_equipment_slot_changes(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "unarmed-slot-campaign"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"unarmed-slot-campaign","name":"Unarmed Slot Campaign"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Configured Fighter",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=13, intelligence=12, wisdom=10, charisma=8),
                            sheet=PartyMemberSheet(
                                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.UNARMED_FIGHTING)],
                                equipment=[
                                    EquipmentItem(id="longsword", name="Longsword", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND),
                                    EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND, armorClassBonus=2),
                                ],
                            ),
                        )
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 5)
    client = TestClient(server.app)

    starting_sheet = client.get("/api/rooms/unarmed-slot-campaign/sheet/player-1?playerKey=player-1").json()["sheet"]
    client.post("/api/rooms/unarmed-slot-campaign/sheet/player-1/equipment/shield/slot?playerKey=player-1&slot=carried")
    empty_hands = client.post("/api/rooms/unarmed-slot-campaign/sheet/player-1/equipment/longsword/slot?playerKey=player-1&slot=carried").json()["sheet"]
    damage_roll = client.post("/api/rooms/unarmed-slot-campaign/sheet/player-1/rolls/damage?playerKey=player-1&attackId=unarmedStrike").json()["roll"]

    assert next(attack for attack in starting_sheet["attacks"] if attack["attackType"] == "unarmedStrike")["damageDiceType"] == "d6"
    assert next(attack for attack in empty_hands["attacks"] if attack["attackType"] == "unarmedStrike")["damageDiceType"] == "d8"
    assert damage_roll["diceType"] == "d8"
    assert damage_roll["die"] == "1d8"


def test_unarmed_fighting_grapple_rider_roll_resolves_as_damage(tmp_path, monkeypatch) -> None:
    campaign = tmp_path / "unarmed-rider-campaign"
    party = campaign / "party"
    party.mkdir(parents=True)
    (campaign / "campaign.json").write_text('{"id":"unarmed-rider-campaign","name":"Unarmed Rider Campaign"}', encoding="utf-8")
    (party / "party.json").write_text(
        json.dumps(
            typed_json_from_value(
                PartyManifest(
                    members=[
                        PartyMemberConfig(
                            id="player-1",
                            name="Grappler",
                            maxHp=31,
                            abilityScores=AbilityScores(strength=16, dexterity=14, constitution=13, intelligence=12, wisdom=10, charisma=8),
                            sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=1, fightingStyle=FightingStyleType.UNARMED_FIGHTING)]),
                        ),
                        PartyMemberConfig(id="player-2", name="Target", maxHp=20, abilityScores=AbilityScores(10, 10, 10, 10, 10, 10), sheet=PartyMemberSheet()),
                    ]
                )
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 3)
    client = TestClient(server.app)

    roll = client.post("/api/rooms/unarmed-rider-campaign/sheet/player-1/abilities/unarmedFighting/rolls/unarmedFighting?playerKey=player-1").json()["roll"]
    resolution = client.post(f"/api/rooms/unarmed-rider-campaign/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId=player-2")
    target = client.get("/api/rooms/unarmed-rider-campaign/sheet/player-2?playerKey=player-2").json()["sheet"]

    assert resolution.status_code == 200
    assert roll["resolution"] == "applyDamage"
    assert roll["damageType"] == "bludgeoning"
    assert target["hp"]["current"] == 17


def test_server_endpoint_guard_paths_for_sheet_mutations(tmp_path, monkeypatch) -> None:
    write_party_campaign(
        tmp_path,
        "guard-path-test",
        PartyMemberConfig(
            id="player-1",
            name="Guard Fighter",
            maxHp=12,
            abilityScores=AbilityScores(16, 14, 13, 12, 10, 8),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)],
                equipment=[EquipmentItem(id="rope", name="Rope", itemType=EquipmentType.GEAR, slot=EquipmentSlot.CARRIED)],
            ),
        ),
        PartyMemberConfig(id="player-2", name="Other"),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    client = TestClient(server.app)

    assert client.post("/api/rooms/guard-path-test/sheet/not-a-sheet/rolls/clear?playerKey=player-1").status_code == 404
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/rolls/clear?playerKey=player-2").status_code == 403
    assert client.post("/api/rooms/guard-path-test/sheet/not-a-sheet/resources/actionSurge?playerKey=player-1&currentUses=0").status_code == 404
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/resources/secondWind?playerKey=player-2&currentUses=0").status_code == 403
    assert client.post("/api/rooms/guard-path-test/sheet/not-a-sheet/level?playerKey=dm&delta=1").status_code == 404
    assert client.post("/api/rooms/guard-path-test/sheet/not-a-sheet/choices/fighterSubclass?playerKey=player-1", json={"values": ["champion"]}).status_code == 404
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/choices/fighterSubclass?playerKey=player-2", json={"values": ["champion"]}).status_code == 403
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/choices/fighterSubclass?playerKey=player-1", json={"values": "champion"}).status_code == 400
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/choices/not-a-choice?playerKey=player-1", json={"values": ["champion"]}).status_code == 400
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/equipment/rope/slot?playerKey=player-1&slot=armor").status_code == 400
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/equipment/rope/slot?playerKey=player-1&slot=bad-slot").status_code == 400
    assert client.post("/api/rooms/guard-path-test/sheet/player-1/conditions/not-a-condition?playerKey=player-1&active=true").status_code == 400


def test_handle_message_dispatches_websocket_routes(monkeypatch) -> None:
    room = server.get_or_create_room("dispatch-test")
    socket = FakeSocket()
    player = server.Player(id="connection-1", name="Player", player_key="player-1", websocket=socket, room_id=room.id)
    room.players[player.id] = player
    calls: list[tuple[str, tuple]] = []

    async def record(name):
        async def inner(*args):
            calls.append((name, args))
        return inner

    async def join(*args):
        calls.append(("join_room", args))

    monkeypatch.setattr(server, "join_room", join)
    for name in [
        "lock_token",
        "move_token",
        "release_token",
        "set_token_scene",
        "set_token_radius",
        "set_fog_mode",
        "reveal_fog",
        "set_board",
        "load_asset_token",
        "delete_token",
        "clear_scene",
    ]:
        monkeypatch.setattr(server, name, asyncio.run(record(name)))

    asyncio.run(server.handle_message(player, {"type": "join_room", "roomId": "next", "playerName": "Ana", "playerKey": "dm"}))
    asyncio.run(server.handle_message(player, {"type": "request_token_lock", "tokenId": "player-1"}))
    asyncio.run(server.handle_message(player, {"type": "move_token", "tokenId": "player-1"}))
    asyncio.run(server.handle_message(player, {"type": "release_token", "tokenId": "player-1"}))
    asyncio.run(server.handle_message(player, {"type": "set_token_scene", "tokenId": "player-1"}))
    asyncio.run(server.handle_message(player, {"type": "set_token_radius", "tokenId": "player-1", "radius": 88}))
    asyncio.run(server.handle_message(player, {"type": "set_fog_mode"}))
    asyncio.run(server.handle_message(player, {"type": "reveal_fog"}))
    asyncio.run(server.handle_message(player, {"type": "set_board", "boardId": "windmill"}))
    asyncio.run(server.handle_message(player, {"type": "load_asset", "assetKind": "asset", "assetId": "aboleth"}))
    asyncio.run(server.handle_message(player, {"type": "delete_token", "tokenId": "asset-1"}))
    asyncio.run(server.handle_message(player, {"type": "clear_scene"}))
    player.room_id = None
    asyncio.run(server.handle_message(player, {"type": "move_token", "tokenId": "player-1"}))

    assert [name for name, _args in calls] == [
        "join_room",
        "lock_token",
        "move_token",
        "release_token",
        "set_token_scene",
        "set_token_radius",
        "set_fog_mode",
        "reveal_fog",
        "set_board",
        "load_asset_token",
        "delete_token",
        "clear_scene",
    ]


def test_server_state_helpers_cover_rest_equipment_and_room_edges(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    room = server.get_or_create_room("helper-path-test")
    dm_socket = FakeSocket()
    player = server.Player(id="connection-1", name="DM", player_key="dm", websocket=dm_socket, room_id=room.id)
    room.players[player.id] = player
    sheet = server.token_to_sheet(room.tokens["player-1"], room.id, current_hp=5)
    short_resource = ResourceTracker("short", "Short", 0, 2, TimeEconomy.SPECIAL, "short", ResourceId.ACTION_SURGE)
    long_resource = ResourceTracker("long", "Long", 0, 1, TimeEconomy.SPECIAL, "long", ResourceId.ARCANE_RECOVERY)
    none_resource = ResourceTracker("none", "None", 0, 1, TimeEconomy.SPECIAL, "none", ResourceId.ARROWS, recoveries=())
    sheet.resources = [short_resource, long_resource, none_resource]
    sheet.conditions = [ConditionType.PRONE, ConditionType.FRIGHTENED, ConditionType.CHARMED]
    room.condition_durations[sheet.tokenId] = {
        ConditionType.PRONE: ConditionDuration.UNTIL_SHORT_REST,
        ConditionType.FRIGHTENED: ConditionDuration.UNTIL_LONG_REST,
        ConditionType.CHARMED: ConditionDuration.MANUAL,
    }
    room.temporary_hit_points[sheet.tokenId] = 7

    reset_character_for_rest(room, sheet, RestType.SHORT_REST, server.character_state_persistence())
    assert room.resource_uses[sheet.tokenId] == {"short": 2}
    assert room.condition_overrides[sheet.tokenId] == [ConditionType.FRIGHTENED, ConditionType.CHARMED]
    assert room.temporary_hit_points[sheet.tokenId] == 7

    reset_character_for_rest(room, sheet, RestType.LONG_REST, server.character_state_persistence())
    assert room.resource_uses[sheet.tokenId] == {"short": 2, "long": 1}
    assert sheet.tokenId not in room.temporary_hit_points
    assert server.parse_rest_type("short-rest") == RestType.SHORT_REST
    assert server.parse_rest_type("long") == RestType.LONG_REST
    assert reset_applies_to_rest(RestType.NONE, RestType.LONG_REST) is False

    armor = EquipmentItem(id="chain", name="Chain Mail", itemType=EquipmentType.ARMOR, slot=EquipmentSlot.ARMOR, armorCategory=ArmorCategory.HEAVY, armorClass=16)
    sword = EquipmentItem(id="sword", name="Sword", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)
    shield_item = EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.OFF_HAND)
    sheet.equipment = [armor, sword, shield_item]
    set_equipment_slot(room, sheet, "new-armor", EquipmentSlot.ARMOR)
    set_equipment_slot(room, sheet, "greatsword", EquipmentSlot.TWO_HANDS)
    set_equipment_slot(room, sheet, "dagger", EquipmentSlot.MAIN_HAND)
    assert room.equipment_slots[sheet.tokenId]["chain"] == EquipmentSlot.CARRIED
    assert room.equipment_slots[sheet.tokenId]["sword"] == EquipmentSlot.CARRIED
    assert valid_equipment_slots(EquipmentItem(id="gear", name="Gear", itemType=EquipmentType.GEAR, slot=EquipmentSlot.CARRIED)) == {EquipmentSlot.CARRIED}
    assert valid_equipment_slots(EquipmentItem(
        id="heavy-crossbow",
        name="Heavy Crossbow",
        definitionId=EquipmentId.HEAVY_CROSSBOW,
        itemType=EquipmentType.WEAPON,
    )) == {EquipmentSlot.CARRIED, EquipmentSlot.TWO_HANDS}
    assert valid_equipment_slots(EquipmentItem(
        id="spear",
        name="Spear",
        definitionId=EquipmentId.SPEAR,
        itemType=EquipmentType.WEAPON,
    )) == {EquipmentSlot.CARRIED, EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS}
    assert valid_equipment_slots(EquipmentItem(
        id="club",
        name="Club",
        definitionId=EquipmentId.CLUB,
        itemType=EquipmentType.WEAPON,
    )) == {EquipmentSlot.CARRIED, EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}

    history_roll = RollPayload("roll", "sheet", "token", "player", RollSource(SheetSectionType.ATTACKS, "a", "b"), "A", RollResolutionMode.NONE, "Roll", None, [], DiceType.D20, "d20", 0, [], 0, 1)
    room.roll_history = [RollLogEntry(str(index), RollLogEntryType.ROLL_CREATED, index, history_roll) for index in range(server.ROLL_HISTORY_LIMIT + 3)]
    append_roll_log_entry(
        room,
        RollLogEntry("last", RollLogEntryType.ROLL_CREATED, 999, history_roll),
        server.ROLL_HISTORY_LIMIT,
    )
    assert len(room.roll_history) == server.ROLL_HISTORY_LIMIT
    assert room.roll_history[-1].id == "last"

    player.room_id = "missing-room"
    asyncio.run(server.leave_room(player))
    assert player.room_id is None


def test_member_progression_helper_error_and_pruning_paths(monkeypatch) -> None:
    monkeypatch.setattr(random, "randint", lambda minimum, maximum: 1)
    no_asi_member = PartyMemberConfig(id="player-1", name="No ASI", sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=3)]))
    with pytest.raises(Exception) as unavailable:
        apply_member_progression_rule(
            no_asi_member,
            ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
            ["strength"],
        )
    assert unavailable.value.status_code == 400
    assert unavailable.value.detail == "Unsupported progression rule"

    member = PartyMemberConfig(
        id="player-1",
        name="ASI Fighter",
        maxHp=20,
        abilityScores=AbilityScores(19, 10, 13, 10, 10, 10),
        sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]),
    )
    apply_member_progression_rule(
        member,
        ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
        ["strength"],
    )
    assert member.abilityScores.strength == 20
    assert member.baseAbilityScores == AbilityScores(19, 10, 13, 10, 10, 10)
    assert member.sheet.progressionGrants is not None
    assert any(
        grant == AbilityScoreGrant(
            ClassType.FIGHTER,
            4,
            AbilityScoreAdjustment(AbilityType.STRENGTH, 1, maximum=20),
        )
        for record in member.sheet.progressionGrants
        for grant in record.grants
    )

    for values, detail in [
        (["strength", "dexterity", "constitution"], "Choose one ability twice or two abilities once"),
        (["luck"], "Invalid ability score or no selected score can be increased"),
        ([], "Choose one ability twice or two abilities once"),
    ]:
        with pytest.raises(Exception) as error:
            apply_member_progression_rule(
                PartyMemberConfig(id="player-1", name="Bad ASI", sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)])),
                ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
                values,
            )
        assert error.value.status_code == 400
        assert error.value.detail == detail

    maxed = PartyMemberConfig(id="player-1", name="Maxed", abilityScores=AbilityScores(20, 20, 20, 20, 20, 20), sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]))
    with pytest.raises(Exception) as max_error:
        apply_member_progression_rule(
            maxed,
            ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
            ["strength"],
        )
    assert max_error.value.detail == "Invalid ability score or no selected score can be increased"

    feat_member = PartyMemberConfig(id="player-1", name="Feat", abilityScores=AbilityScores(14, 12, 14, 10, 10, 13),
                                    sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=4)]))
    with pytest.raises(Exception) as invalid_feat:
        apply_member_progression_rule(
            feat_member,
            ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
            ["feat:not-real"],
        )
    assert invalid_feat.value.detail == "Invalid feat"
    apply_member_progression_rule(
        feat_member,
        ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
        ["feat:actor"],
    )
    with pytest.raises(Exception) as duplicate_feat:
        apply_member_progression_rule(
            PartyMemberConfig(id="player-1", name="Feat", sheet=PartyMemberSheet(classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=8)], feats=feat_member.sheet.feats)),
            ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT,
            ["feat:actor"],
        )
    assert duplicate_feat.value.detail == "Feat is already selected"

    pruning_member = PartyMemberConfig(
        id="player-1",
        name="Pruning Fighter",
        abilityScores=AbilityScores(12, 10, 10, 10, 10, 10),
        baseAbilityScores=AbilityScores(10, 10, 10, 10, 10, 10),
        sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(name=ClassType.FIGHTER, level=6)],
            feats=[general_feat_feature("actor")],
            progressionGrants=[
                *ability_score_grants(ClassType.FIGHTER, 4, AbilityType.STRENGTH, 2),
                *feat_grants(ClassType.FIGHTER, 6, GeneralFeatType.ACTOR),
            ],
        ),
    )
    set_member_class_levels(
        pruning_member,
        [CharacterClassLevel(name=ClassType.FIGHTER, level=4)],
    )
    assert pruning_member.abilityScores == AbilityScores(12, 10, 10, 10, 10, 10)
    assert pruning_member.sheet.feats is None


def test_saved_state_and_asset_parsing_fallbacks(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(server, "SAVE_DIR", tmp_path / "saves")
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path / "campaigns")
    save_dir = tmp_path / "saves"
    save_dir.mkdir()
    bad_path = save_dir / "bad.json"
    bad_path.write_text("{bad", encoding="utf-8")

    assert load_room_save(save_dir / "missing.json") is None
    assert load_room_save(bad_path) is None

    resources_path = save_dir / "resources.json"
    resources_path.write_text(json.dumps({"tokens": [], "resources": {" Player 1! ": {"Second Wind": "2", "bad": "x"}, "bad": []}}), encoding="utf-8")
    loaded = load_room_save(resources_path)
    assert loaded is not None
    assert loaded.resource_uses == {"player1": {"secondWind": 2}}

    party_dir = tmp_path / "campaigns" / "party-fallback" / "party"
    party_dir.mkdir(parents=True)
    assert server.load_party_members_from_manifest(party_dir / "missing.json") == []
    (party_dir / "bad.json").write_text("{bad", encoding="utf-8")
    assert server.load_party_members_from_manifest(party_dir / "bad.json") == []

    duplicate_manifest = PartyManifest(
        members=[
            PartyMemberConfig(id="player-1", name="First"),
            PartyMemberConfig(id="player-1", name="Duplicate"),
            PartyMemberConfig(id="not-player", name="Fallback"),
        ]
    )
    (party_dir / "party.json").write_text(json.dumps(typed_json_from_value(duplicate_manifest)), encoding="utf-8")
    members = server.load_party_members_from_manifest(party_dir / "party.json", "party-fallback")
    assert [member.id for member in members] == ["player-1", "player-3"]

    images = tmp_path / "images"
    images.mkdir()
    (images / "not-image.png").write_text("bad", encoding="utf-8")
    (images / "notes.txt").write_text("skip", encoding="utf-8")
    assert server.image_dimensions(images / "not-image.png") is None
    assert server.list_assets_from_dir(server.TokenKind.ASSET, images) == [server.Asset(id="not-image", kind=server.TokenKind.ASSET, name="Not Image", avatarUrl="/shared/assets/not-image.png")]
    assert server.get_asset("asset", "missing") is None
    assert server.board_to_dict(server.Board("-", "-", None, 1, 1)) == {"id": "-", "name": "-", "width": 1, "height": 1}
    assert server.fog_from_dict({"hideMode": True, "brushSize": "bad", "revealedAreas": [{"x": 9999, "y": -1, "radius": "bad"}, "skip"]}, server.Board("-", "-", None, 100, 50)).revealedAreas == [
        server.RevealedArea(x=100, y=0, radius=20)
    ]
    assert server.next_dynamic_token_number(
        [
            server.Token("player-1", server.TokenKind.CHARACTER, "Character", "player-1", server.DEFAULT_TOKEN_COLOR, 0, 0, 70, False),
            server.Token("asset-bad", server.TokenKind.ASSET, "Bad", "dm", server.DEFAULT_TOKEN_COLOR, 0, 0, 70, False),
            server.Token("asset-7", server.TokenKind.ASSET, "Seven", "dm", server.DEFAULT_TOKEN_COLOR, 0, 0, 70, False),
        ]
    ) == 8


def test_shield_bash_resolves_post_save_choice(tmp_path, monkeypatch) -> None:
    shield_master = general_feat_feature(enum_key(GeneralFeatType.SHIELD_MASTER))
    assert shield_master is not None
    write_party_campaign(
        tmp_path,
        "shield-bash-choice-test",
        PartyMemberConfig(
            id="player-1",
            name="Defender",
            maxHp=30,
            abilityScores=AbilityScores(16, 12, 14, 10, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.FIGHTER, 5)],
                feats=[shield_master],
                equipment=[EquipmentItem(
                    id="shield",
                    name="Shield",
                    itemType=EquipmentType.SHIELD,
                    slot=EquipmentSlot.OFF_HAND,
                    armorClassBonus=2,
                )],
            ),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(10, 10, 14, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d20_rolls = iter([15, 1])
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: next(d20_rolls) if maximum == 20 else 4)
    client = TestClient(server.app)
    encounter = client.post(
        "/api/rooms/shield-bash-choice-test/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]
    attack = client.post(
        f"/api/rooms/shield-bash-choice-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId=main-hand&turnId={encounter['turnId']}"
    ).json()["roll"]
    bash = client.post(
        f"/api/rooms/shield-bash-choice-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    assert bash["label"] == "Shield Master"
    choice = client.post(
        f"/api/rooms/shield-bash-choice-test/resolution-prompts/{bash['id']}/respond?playerKey=player-1&use=true"
    ).json()["prompt"]
    assert [option["id"] for option in choice["choiceOptions"]] == ["push", "prone"]
    invalid = client.post(
        f"/api/rooms/shield-bash-choice-test/resolution-prompts/{choice['id']}/respond?playerKey=player-1&choice=invalid"
    )
    assert invalid.status_code == 400
    resolved = client.post(
        f"/api/rooms/shield-bash-choice-test/resolution-prompts/{choice['id']}/respond?playerKey=player-1&choice=prone"
    ).json()["resolution"]
    assert "prone" in resolved["targetConditions"]


def test_tavern_brawler_unarmed_reroll_then_push(tmp_path, monkeypatch) -> None:
    tavern_brawler = general_feat_feature(enum_key(GeneralFeatType.TAVERN_BRAWLER))
    assert tavern_brawler is not None
    write_party_campaign(
        tmp_path,
        "tavern-brawler-test",
        PartyMemberConfig(
            id="player-1",
            name="Brawler",
            maxHp=30,
            abilityScores=AbilityScores(16, 12, 14, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 5)], feats=[tavern_brawler]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Target",
            maxHp=30,
            abilityScores=AbilityScores(10, 10, 14, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 1)]),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    d4_rolls = iter([1, 3])
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 15 if maximum == 20 else next(d4_rolls) if maximum == 4 else 4)
    client = TestClient(server.app)
    encounter = client.post(
        "/api/rooms/tavern-brawler-test/encounter?playerKey=dm",
        json=[
            {"participantId": "player-1", "initiative": 20},
            {"participantId": "player-2", "initiative": 10},
        ],
    ).json()["encounter"]
    attack_id = enum_key(AttackActionType.UNARMED_STRIKE)
    attack = client.post(
        f"/api/rooms/tavern-brawler-test/sheet/player-1/rolls/attack?playerKey=player-1&attackId={attack_id}&turnId={encounter['turnId']}"
    ).json()["roll"]
    reroll = client.post(
        f"/api/rooms/tavern-brawler-test/rolls/{attack['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    assert reroll["label"] == "Tavern Brawler"
    push = client.post(
        f"/api/rooms/tavern-brawler-test/resolution-prompts/{reroll['id']}/respond?playerKey=player-1&use=true"
    ).json()["prompt"]
    assert push["label"] == "Tavern Brawler"
    resolved = client.post(
        f"/api/rooms/tavern-brawler-test/resolution-prompts/{push['id']}/respond?playerKey=player-1&use=true"
    ).json()["resolution"]
    assert resolved["roll"]["damageComponents"][0]["dice"] == [3]
    assert "5 feet" in resolved["outcome"]


def test_shield_master_interposes_after_successful_dex_save_for_half_damage(tmp_path, monkeypatch) -> None:
    burning_hands = wizard_spell_entry(SpellId.BURNING_HANDS)
    shield_master = general_feat_feature(enum_key(GeneralFeatType.SHIELD_MASTER))
    assert burning_hands is not None and shield_master is not None
    write_party_campaign(
        tmp_path,
        "shield-master-interpose-test",
        PartyMemberConfig(
            id="player-1",
            name="Caster",
            maxHp=20,
            abilityScores=AbilityScores(8, 12, 12, 16, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 4)], spells=[burning_hands]),
        ),
        PartyMemberConfig(
            id="player-2",
            name="Shield Bearer",
            maxHp=30,
            abilityScores=AbilityScores(16, 14, 14, 10, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.FIGHTER, 4)],
                feats=[shield_master],
                equipment=[EquipmentItem(
                    id="shield", name="Shield", itemType=EquipmentType.SHIELD,
                    slot=EquipmentSlot.OFF_HAND, armorClassBonus=2,
                )],
            ),
        ),
    )
    monkeypatch.setattr(server, "CAMPAIGN_DIR", tmp_path)
    monkeypatch.setattr(random, "randint", lambda _minimum, maximum: 20 if maximum == 20 else 4)
    client = TestClient(server.app)
    cast = client.post(
        "/api/rooms/shield-master-interpose-test/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1"
    ).json()["roll"]
    prompt = client.post(
        f"/api/rooms/shield-master-interpose-test/rolls/{cast['id']}/resolve?playerKey=dm&targetSheetId=player-2"
    ).json()["prompt"]
    assert prompt["label"] == "Shield Master"
    resolved = client.post(
        f"/api/rooms/shield-master-interpose-test/resolution-prompts/{prompt['id']}/respond?playerKey=player-2&use=true"
    ).json()["resolution"]
    assert resolved["targetHp"]["current"] == 30


def make_image(image_format: str) -> bytes:
    image = Image.new("RGBA", (8, 8), (255, 0, 0, 255))
    output = BytesIO()
    if image_format == "JPEG":
        image = image.convert("RGB")
    image.save(output, format=image_format)
    return output.getvalue()


def token_by_id(message: dict, token_id: str) -> dict:
    return next(token for token in message["tokens"] if token["id"] == token_id)


class FakeSocket:
    def __init__(self) -> None:
        self.messages = []

    async def send_text(self, text: str) -> None:
        self.messages.append(json.loads(text))
